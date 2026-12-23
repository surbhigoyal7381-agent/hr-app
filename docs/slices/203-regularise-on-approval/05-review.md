# Slice 203 (ALV-770) - Senior review, round 3 (re-review after rounds 3 and 4)

**Verdict: SHIP WITH FIXES.** Every finding from my first review is fixed or reduced to an edge case. All three of the owner's 23 Dec decisions are built as she said them. I found nothing that blocks a push to dev. Before main, three small items need an owner on record:
- the night-shift early arrival (R1),
- the false refusal for a range over a day off (R2, the tester's N1),
- the misleading "Ask HR" for a day not marked yet (R3, the tester's N2).

"SHIP" means ready to put in front of her. It is not permission to push.

**What I read and ran.**
- Worktree `/Users/mac/hr-app/.claude/worktrees/alv-770-no-time-request`, branch `slice/alv-770-no-time-request`, HEAD `2828b73a`, merge base `99cfc7eb`.
- The local `origin/dev` ref is now `9c4ceb5b`: 11 newer commits, all slice 197 / ALV-750 / ALV-756 or process docs. None of them touches `punch_fix.py`, `held_day.py`, `register_notice.py`, `attendance_correction.py`, `portal.js` or `run_dom_tests.js` (proven: `git diff --stat 99cfc7eb origin/dev` on those files is empty). The branch needs a rebase before any push. I did not fetch.
- All 22 commits in `origin/dev..HEAD` were made by this slice's engineer and tester sessions. Nobody else's work is in them.
- **I ran no Python test.** No containers were allowed. Every Python test count below is the tester's (`04-test-report.md` §3), and I have not checked it.
- I ran on the host: `portal_no_punch_alv770_test.js` 13 passed, 0 failed; `portal_no_punch_alv770_qa_test.js` 10 passed, 0 failed. The whole `run_dom_tests.js` did **not** finish under me (see Confidence).
- The query counts you sent me (filing 34 vs 32, approving 101 vs 85) do not appear in `03` or `04`. **Not checked.** I could not find which request shape they were measured on.

## Earlier findings: status

| # | Finding (round 1) | Status now | Evidence |
|---|---|---|---|
| F1 | The approval exemption was wider than slice 096 (HR Desk "Missed Punch Both Ways" was approvable) | **Fixed** | `punch_fix.py:1182-1183`: the exemption now needs `alvoraa_raised_by_manager`. Proven by reading. The tester's R16 shows HR, System Manager and Administrator refused at filing (not run by me) |
| F2 | "Add missing time" shown on approved WFH and On Duty days | **Fixed** | `punch_fix.py:937` now needs `status == "Absent"` and no linked request. Proven |
| F3 | A hand-marked day told the person to press a button that is not there | **Fixed** | `punch_fix.py:1196-1200`, its own sentence. Proven. The same branch now also catches a day not marked yet (R3) |
| F4 | The two times had to sit inside the shift, not the punch window | **Fixed as she decided** | `punch_window` at `punch_fix.py:277-284`, used at `:624`. Proven |
| F5 | Night shifts could not use the path | **Mostly fixed.** One edge is left (R1) | `held_day.py:469-472` |
| F6 | The REST door was open for a range or an unmarked day | **Fixed**, with a false refusal left (R2) | `punch_fix.py:1162-1172` |
| F7 | A misleading test name; an assertion that could not fail | **Fixed** (renamed; the assertion was deleted) | `03` round 2 |
| F8 | Wording; the Tell HR form listing reasons that are always refused | **Fixed** | `punch_fix.py:629`; `portal.js` the reason filter at the end of `acPfPaint` |

## Your questions, answered

**Is there any way left to reach Present with 0 hours?** Only these four. Each is labelled.
1. The stamped manager door with one of slice 096's six reasons. She decided this. Proven: `:1182`.
2. On Duty, Work From Home, Field Work or Training with no time. Out of scope (the wider fault). Proven: `:1159`.
3. **A half-day no-time request** (`half_day = 1`) on a no-scan Absent day. It is not refused (`:1159`, `cint(half_day)`), and stock Frappe HR then sets "Half Day" with no punches. The portal's Tell HR form never sends a half day (`portal.js` `acSubmit`), so this is Desk or REST only. P4, backlog. Inferred from code.
4. A request approved before this release. Unchanged history, no new path.

The approval refusal sits at `before_submit` (`:1212`). Every submit passes through it: Desk, REST, Data Import with submit, and `decide`. Proven for the hook (`hooks.py:332-341`).

**Is there any way to get two counted sets of punches on one day?** I found none (inferred from the four points below).
- A replacement's approval first reverses the request it replaces, inside the same transaction, under `day_row(..., for_update=True)` (`punch_fix.py:1787-1800`). Proven by reading.
- `confirm` locks the filed request (`get_doc(..., for_update=True)`, `:1691`). Two Not right presses therefore run one after the other, and the second is refused by "Two times were already sent" (`:631-636`; the exclusion covers only the replaced request). Inferred from code.
- HR cannot file a second pair once the first is approved: the day then has counted scans, so `_hr_on_a_no_scan_day` is false and SEC-4 refuses (`:533-537`). Proven by reading.
- A stale card is refused by the seen token (`attendance_correction.py:2489`) and the outcome re-check (`punch_fix.py:1845`). Proven by reading.

**Can the stamp be forged?** No door I could find (proven for each of the four points).
- `stamp_acting_fields` clears both fields at `before_insert` unless the portal's own flag is set (`attendance_correction.py:1882-1888`). A process flag cannot come from a REST body. That covers REST insert, Desk, Data Import, amend and duplicate.
- `guard_acting_fields` refuses a change on save (`:1891-1899`) and runs again at `before_cancel` (`hooks.py:309`).
- The field is `read_only` and not `allow_on_submit`, so an update after submit is refused by Frappe. Inferred: I did not read the JSON flag.
- There is no workflow on Attendance Request. Inferred: no workflow fixture found by grep (not shown).
- Only `raise_for_report` sets the stamp (`:3110`). One thing to know: that door is open to any caller with direct reports, HR included (ALV-425). So an HR person who manages people can still use the six-reason no-time fix through the portal. That matches her words ("only by the stamped manager door"). It is a little wider than slice 096's D-2, which leaves HR filers out (`punch_fix.py:706-709`). P4, noted only.

**The after-approval Not right path.**
- While the replacement waits, HR's punches count. Approval reverses them and adds the employee's. Proven: `:1795-1800`.
- If HR undoes the original first, the reverse is skipped and the employee's two times are added. Proven: `:1796`.
- If the day is on a final slip, approval of the replacement is refused with the existing slip sentence (`before_submit` `:1223-1225`), and HR's times stay. This is existing behaviour, the same as a one-time dispute.
- If the replacement is withdrawn, HR's change stays. If it was the before-approval case, HR's request is already Declined and the day is Absent again with no request, so the button comes back (`:937`). Inferred.
- Locking is adequate.
- **Not built (the engineer flagged it):** an approved two-time change cannot be disputed without giving times. That is her call, not a defect.

**`held_day.extra_when` (the D1 fix).**
- The double move at approval is fixed: a time already moved to the next day is not moved again. Proven: `held_day.py:470`.
- **R1 below:** the fix is too broad, and it misses a shift that ends exactly at 00:00.
- A shift that starts after midnight (00:30-08:30) is not overnight, so nothing moves. Correct.

**`register_notice._clock`.**
- It has two callers, both in `register_notice.py` (`:523`, `:548`). `time_api.py`, `day_marks.py`, `payroll_rules.py` and the Workings report each have their own `_clock`, so they are not affected. Proven by grep.
- `_content_hash` hashes the raw fields (`CONFIRMED_CONTENT`), or the stored "what" for a punch change, never `_clock`'s output. So pages printed earlier keep their fingerprints. Proven: `:552-565`.
- Input with a day part ("1 day, 2:00:00") would raise an error. A Time field never holds one. Inferred.

## Findings, worst first

### R1 - P3 - Night shift, no-scan day: an early arrival is pushed to the next day and refused
- **Where:** `held_day.py:470` moves **any** time before the shift's start, on an empty day, past midnight.
- **Scenario:** a 22:00-06:00 shift (window 18:00 to 10:00). The person came in at 21:45 and left at 06:00.
  - 21:45 becomes the next day 21:45 and falls outside the window.
  - Refused: "21:45 is outside the shift's punch window, which runs 18:00 to 10:00..."
- That is a true time, inside the window as the person reads it.
- The screen does the same: `portal.js` `pfxPicked` adds 1440 when `t < shift.start`.
- **Proven** by reading. Not run.
- **Smallest fix:** move only when the time is before (shift start minus "begin check-in before"), in both the Python and the JS. Add one test at 21:45.
- **Second, related edge:** a shift ending exactly at 00:00 (e.g. 16:00-00:00).
  - `shift.get("end_time")` is a zero time and reads as false, so nothing is moved at all.
  - A 00:30 departure is refused, while the screen (`pfMin` 960 > 0) treats it as after midnight.
  - Inferred: it rests on Frappe giving a cached Shift Type's 00:00 as `timedelta(0)`. That is why `_as_time` exists, and `held_day._has_time` notes "a zero timedelta is falsy".
  - Fix: test `is not None` instead of truthiness.
- Size on the live tenants (DTC has night shifts, ALV-679): **not checked.**

### R2 - P3 - The tester's N1: a no-time range over a day off is refused with advice that cannot be followed
- **Where:** `punch_fix.py:1168-1171` counts a day with no Attendance row as a no-scan day. A weekly off or holiday has no row (Ambala's Monday, say).
- **Scenario:** HR on the Desk, or an employee by REST, files "Marked Absent by Mistake" for Sun-Tue, where Monday is the weekly off and Sunday and Tuesday have scans.
  - It is refused with "Send each such day on its own with the times". A day off has no shift, so that cannot be done.
- **Proven** by the tester's run (`04` §7) and by my reading.
- **Smallest right fix:** in the loop, skip the days stock Frappe HR will not mark:
  `if not doc.include_holidays and is_holiday(doc.employee, day): continue`
  This is the same test stock uses in `should_mark_attendance` (`hrms/hr/doctype/attendance_request/attendance_request.py:223-226`), with `is_holiday` from `erpnext.setup.doctype.employee.employee`.
  - Do not call `should_mark_attendance` itself, because it prints a message on screen.
  - A holiday is never marked by the approval, so it can never become a 0-hour day. Skipping it is safe.
  - With `include_holidays` ticked, stock **would** mark it, and the refusal stays.
  - Add one test with a holiday in the range.
- It is about 2 lines plus a test. The employee's own screen sends single days only, so this mostly reaches HR on the Desk.

### R3 - P3 - The tester's N2: a day not marked yet says "Ask HR"
- **Where:** `punch_fix.py:1196`. `day_state` returns `"unmarked"` for a day with no Attendance row yet, and the "cannot be fixed from the day sheet... Ask HR" sentence is used for it.
- The product already has the right sentence for that state: `blocked_sentence("unmarked")` = "This day has not been marked yet. You can fix it once it has." (`:356`).
- **Smallest fix:** `code = day_state(...)`, then `frappe.throw(blocked_sentence(code, ...) if code == "unmarked" else <the current sentence>)`. One line.
- **Proven** by reading.

### R4 - P3 - A query inside a loop on the filing and approval path
- **Where:** `_no_time_on_no_punch_day` (`punch_fix.py:1165-1171`) asks `day_row` + `counted` for each day of a no-time, non-away request, and does it at filing and again at approval.
- `nfr-budget.md:64` says "no query inside a loop".
- It stays bounded in practice, because the loop stops at the first no-scan day:
  - a future day has no row, so it stops there;
  - the employee window limits how far back a request can start;
  - stamped manager ranges skip the loop (`:1182`).
- Inferred.
- An accepted, written-down **acceptable simplification** is enough. If it is fixed later: one `get_all` on Attendance and one on Employee Checkin for the range.
- Your 101 vs 85 approval figure: I cannot tie it to a request shape (not checked). A two-time approval adds a second punch insert, which on its own explains a rise. Inferred.

### R5 - P4 - Small items
- **The tester's N3:** `portal.js` sends `time2: null` on a one-time Not right. The server ignores it (`confirm` reads `time2` only when two were filed, `:1712-1716`). Harmless. Proven.
- **Approval sentence on a range or an unmarked day:** it tells HR to ask the employee to "press Add missing time". On an unmarked day the panel shows no button (`portal.js` `acOwnPanel` needs `x.attendance`). Wording only.
- **The label swap** in `pfxConfirmBlock` uses a regular expression on the HTML string built so far. It works because the prefix `pfx-nr-time-` is unique, but it is fragile. No change needed now.

### Older tests changed: was a real guard weakened? **No.**
- `predated()` in `test_bulk_fix_096.py:73-78` patches out **only** the filing branch and calls the real function at approval.
- It is used only where the test is about something else: the Confirm mark, Ask HR, the HR count.
- The stamped-door tests (all six reasons through the real `raise_for_report`) do not use it.
- `TestRangeRules` now asserts the new refusal for a manager's single-day "Other" (`:155-158`), which is her rule.
- The "manager posting straight to the document keeps the Confirm" test (security F1) still asserts `needs == 1`.
- The On Duty swaps in `test_punch_fix_simplify_qa.py` and `test_held_day_085.py` are for requests that only have to count toward a limit.
- Proven by reading the diff. I agree with the tester's §6.

## AC verification (the owner's decisions)

| Decision | Result | Evidence |
|---|---|---|
| (a) A no-scan day takes two times through the punch-fix path | Met. Night-shift early arrival is partial (R1) | `punch_fix.py:614-636`; tester R-tests and QA15 |
| (b) The day panel shows the two-time form only on an Absent day with no request | Met | `:937`; JS 13/13 run by me |
| (c) No-time missed punch refused at filing and approval, except the stamped manager door | Met. A range over a day off is falsely refused (R2) | `:524-525`, `:1182-1206`, `:1212` |
| 23 Dec #1: HR may enter the two times | Met. HR only, two times only, nothing set aside | `:574-583`, `:562-565` |
| 23 Dec #2: the punch window, as for one time | Met. Short days are widened too (one function, stated in `03`) | `:277-284`, `:624` |
| 23 Dec #3: on Not right, the employee gives both corrected times | Met | `:1712-1724`, `_replacement` `:1747-1772`; `portal.js` `pfxConfirmBlock`, `acPfConfirm` |
| Out of scope stays unchanged: the four away reasons, slice 096 bulk, no setting, flag or DocType | Met | diff |

## NFR, seven dimensions (round-2 state, then now)

| Dimension | Before this round | Now |
|---|---|---|
| Performance | neutral | Slightly worse: +2 queries at filing, a per-day loop (R4). The 101 vs 85 figure is not checked |
| Security | exemption keyed on `owner` | **Better.** Keyed on the server-stamped field. Filing refused for every filer. No new endpoint, no `ignore_permissions`. HR's new two-time right is limited to HR roles and no-scan days (`:578-583`) |
| Reliability | refused button on WFH days | Better. One edge left: night-shift early arrival (R1) |
| Scalability | neutral | Neutral (R4 is bounded) |
| Maintainability | neutral | Neutral. `refuse_no_time_on_no_punch_day` now has five sentence branches. They are readable, and each one is tested |
| Data integrity | residual 0-hour days via HR and REST | Better. Only the decided and out-of-scope paths are left. Replacement reverses before adding, under a row lock |
| Compliance / privacy | neutral | Neutral. The person or HR types the times, marked "added by request". The notice clock fix does not change printed fingerprints |

**Cross-tenant (inferred):** there is no company switch.
- Grace and PPJ get the change.
- At a company with no pay rule set, a no-time "Marked Absent by Mistake" used to give a plain Present day. It is now refused. She accepted "all tenants".

## What to delete

Nothing.
- `_window_minutes` exists only so the screen can refuse before the send. It is small, and the server still decides.
- The five refusal sentences are each for a different person or state.

## What was done well

- The stamp check reuses a field that every other door already clears, rather than inventing a new marker.
- Approving a replacement reverses before it adds, inside the same lock and savepoint.
- Each fix has a break-tested pin. The tester found that QA28 could not catch a loop cut to one day, and added R1 to cover it.

## Confidence

- **Proven by reading:** the stamp, the two-sets analysis, `_clock` callers, R1 (first part), R2, R3.
- **Ran:** the two ALV-770 DOM tests (13/13, 10/10). The whole DOM runner did **not** finish under me. Another session's copy was running at the same time, and I stopped mine after one bounded wait. So the tester's "80 run, 0 failed" is unverified by me.
- **Inferred:** R1's midnight-end part, R4's bounds, the half-day path, the absence of a workflow.
- **Not checked:**
  - every Python count;
  - the query figures;
  - a real night-shift run;
  - how many DTC shifts end at 00:00 or have early arrivals;
  - a browser or phone run.

**Subtract pass:** I dropped a note on HR two-time filings skipping the filing-time window check (`limited` is false for HR). Apply still enforces the window at approval (`:1828-1829`), and HR has always been outside those filing rules. Nothing else was removed.
