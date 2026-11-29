# Missing-scan fix, simpler (release 1): senior architect review

**Verdict: SHIP WITH FIXES.** The server rules hold up. One screen gap needs fixing first: on a day with an odd number of scans that is not marked Held, the panel says "Nothing to do on this day." and gives the employee no way to add the missing scan. Before this slice, they could. This is P1 until Surbhi answers Q1 below. **SHIP is never permission to deploy.**

Reviewed by `hrms-technofunctional-reviewer`, 29 Nov 2026. Risk tier 1.
**Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-simplify`, branch `slice/alv-punchfix-simplify` at `8cef4042`. Diff against `origin/dev` `3ac90381`, which is also the merge-base: 24 commits and 17 files. The spec is the copy in the main checkout (untracked there). The other upstream files (00, 01b-agreed-design-v4, 01c, 07) are also in the main checkout only. I read 03 and 04 in the worktree.
**Incoming work:** `3ac90381` (ALV-495, second emergency contact, by the same agent account). It touches `portal.js` and `hooks.py`, which this slice also touches. It sits in the base, so the slice diff applies cleanly on top of it. The JS tests below ran on the combined file.

## What I ran (proven)

| Command | Result | Claimed in 03 |
|---|---|---|
| `node portal_punchfix_simplify_test.js` | 56 passed, 0 failed | 56 |
| `node portal_punchfix_simplify_qa_test.js` | 39 / 0 | 39 |
| `node portal_correction_test.js`, `portal_held_team_086_test.js`, `portal_register_notice_088_test.js` | 80/0, 27/0, 29/0 | same |
| `check_undefined_js.js` / `check_app_integrity.py` | none / OK, 1081 checks | 1079 (the incoming commit added checks) |
| `bench --site test_site run-tests --module ...test_punch_fix_simplify_r2` on `pfs-bench` | Ran 4, OK | 4 |
| same, `...test_punch_fix_simplify` | Ran 28, OK | 26 + 2 from round 2 = 28 |

**Not re-run by me (the figures are the engineer's, not verified):** `test_punch_fix_087` (134), 086, 085, 088 register notice (82), payroll_rules (87), the other modules in 03 §00, and the three pre-existing `test_attendance_correction` failures. When I started, another session was running a `migrate` on `pfs-bench`. I waited until it stopped, then ran only the two modules above. I stopped the containers afterwards.

## Blockers / P1

### P1-1. An odd-scan day that is not Held has no fix button, and the panel says "Nothing to do on this day." (provisional, see Q1)
- **Where:** `portal.js:6667`: `canAdd = ... (d.held || d.short_day)`. `d.held` is `row.status == "Held"` (`punch_fix.py:829`). `short_day()` is False for any odd count (`punch_fix.py:264`). `portal.js:6743` then draws "Nothing to do on this day." for any day that is not held, not short and has a status.
- **What happens:** take a company whose slice-085 hold switch is off (`held_day._switch_on`, `held_day.py:97`), or any odd-scan day marked before the switch was turned on. One scan at 09:33 gives the status Present or Absent, not Held. The employee opens the day. The panel says "Nothing to do on this day." and shows no "Add missing time" button.
- **Why it is wrong:**
  - On `origin/dev` the employee could add a missing punch on any day that was not locked (`acPfPaint`: `canTap = !locked && !waiting`, gap rows).
  - The server still accepts it: one time on an odd count passes R1 (`punch_fix.py:565`), and an employee may file for an ordinary day.
  - So only the screen takes the fix away, and the sentence it shows is false. That is rung 3, correctness for the persona who asked.
- **Smallest fix:** offer the one-time button when the counted scans are odd: `(d.held || d.short_day || pfxScans(d).length % 2)` at `:6667`, and the same test at `:6743`. Add one JS test with a non-held 1-scan day, and break-test it.
- **Q1 (must know):** which live companies have the hold switch off today? DTC and Grace were meant to be on; I could not check aahr. If every company the portal serves has it on, and no odd day before switch-on is still inside the filing window, this drops to P3. I rank it P1 until someone answers.

## Majors / P2

### P2-1. A second time filed by HR or Administrator is missing from the Confirm, the notice and the Confirm reset
- **Where:**
  - R1 to R5 run only for "limited" filers (`punch_fix.py:519`).
  - HR and Administrator may file two times. The tests do this on purpose (`hr_two`, `test_hr_may_file_two_times...`).
  - Three places only know the first time:
    1. `CONFIRMED_CONTENT` (`punch_fix.py:67-68`) has no `alvoraa_missing_time_2`.
    2. `_filed_item` (`:895-900`, the employee's Confirm block) shows `alvoraa_missing_time` only.
    3. `register_notice._request_changes` (`register_notice.py:227`) and `_added_sentence` (`:496`) read the first time only.
- **What happens:**
  - HR files 13:30 + 17:30 on the Desk. The employee's Confirm shows one punch, and the employee confirms. HR then edits the second time to 16:00, which is a cut. The Confirm is not cleared, because `:705` compares only `CONFIRMED_CONTENT`. HR approves: two punches are written, the second one the employee never saw.
  - The monthly notice lists one added punch, not two.
  - Separately: the employee, or the manager, can PUT a second time onto a request a manager or HR filed. `_refuse_edit_by_others` misses it, and an edit skips R1 to R5 (`limited` needs `is_new()`). This flips the parity, so the day ends Still held: no pay gain, but a broken request reaches HR.
- **Why it is wrong:** counsel (21 and 27 Nov) makes HR-added punches valid evidence only with Confirm and the notice. Rung 2, legal.
  - `00-impact-analysis.md:138` says "A two-time request is only the employee's own (R5)". The code does not match: `:93` exempts HR, and nobody traced the effect on Confirm and the notice. **This is an impact-analysis claim that is wrong for the code as written.**
- **Smallest fix:**
  - (a) Add `SECOND` to `CONFIRMED_CONTENT`. This is one token. It closes the edit door and resets the Confirm.
  - (b) Refuse `SECOND` on any new request not filed by the employee (R5 for everyone). Then neither the Confirm nor the notice needs to learn two times. The SEC-10 test needs a new way to make the second insert fail.
  - The other route is to teach `_filed_item` and `register_notice` the second time. That is bigger.
  - **Recommended: (a) + (b).** Owner: `hrms-fullstack-engineer`. The scope call (does HR need two-time filing at all?) is Surbhi's.

## Minors / P3

- **P3-1. A half-day-leave day is offered as a short day.**
  - `short_day` ignores leave (`punch_fix.py:258`, `attendance_correction.py:939`).
  - Example: a Half Day with leave, shift 9 h, scans 09:00 to 13:00. The day is 300 min short, so the button asks "When did you come back?" for the half the person was on leave.
  - HR still decides each request, so pay is not at risk without HR. But it invites false requests.
  - Q2 (should know): should a day with `leave_type` set be excluded? The test fixture's short day uses status "Half Day" (`test_punch_fix_simplify.py:25`), so nobody tested a leave day.
- **P3-2. The month list and the panel can disagree on "Short day".** The list uses `att.shift or me.default_shift` and repeat scans that are not folded (`attendance_correction.py:863`, `:939`). The server uses `row.shift` and `fold_repeat_scans`. The row can say "Short day" while the panel or the server refuses. 03 §6.6 owns this. Logged here so it does not drop out.
- **P3-3. A test name claims more than the test checks.** `test_hr_may_file_two_times_outside_the_shift_but_the_approval_still_refuses_outside_the_punch_window` (`test_punch_fix_simplify.py:176`) inserts 13:30 and 17:30. Both are inside the 09:00 to 18:00 shift, and the test never approves. The behaviour is covered by `test_approval_writes_both_check_ins_or_neither`, so the fix is a rename or delete, not new code.
- **P3-4. "you worked 3h ." when minutes are 0** (`portal.js` short-day line: `worked % 60 ? ... : ""` leaves "3h "). Nit-level wording, but staff read it.

## AC and decision table (release 1 scope)

| Item | Result | Evidence |
|---|---|---|
| D11 (a) two times stored IN/OUT, two pairs | Met | `test_two_times_on_a_short_day_are_sent_stored_and_approved_together` (ran, OK); QA `test_d11_a_...` (not re-run) |
| D11 (b) 1 time on a short day refused / (c) 2 on a held day refused | Met | ran, OK |
| D11 (d) Say no writes nothing | Met | ran, OK |
| Mid-day and morning-IN flips | Met (server and JS) | `test_a_held_day_missing_the_morning_in_flips_every_scan` ran OK; JS 56/0 |
| Short-day rule, 120 min, even scans | Met | `short_day` `:258-267`; boundary test at 120/119 ran OK |
| Odd-result refusal (R1) | Met for new requests; **not on edits of HR/manager-filed requests** | P2-1 |
| SEC-1 employee set-aside refused, every door | Met | `validate :519-521`; QA REST-insert test (not re-run) |
| SEC-7 bounds / future, SEC-8 one two-time per day | Met | ran, OK (r2 + simplify) |
| SEC-10 both check-ins or neither | Met | savepoint `:1481`; test ran OK. See "What to delete" |
| Counsel D11.6: no non-employee change to an employee's time | Met | `_refuse_a_changed_time :614`; r2 manager/HR tests ran OK |
| ALV-496 day locked after send | Met | r2 `test_the_employee_cannot_move...` ran OK; break-test claimed in 03, not repeated by me |
| Withdrawn outside the monthly limit | Met | `held_day.py:235`; test ran OK |
| AC-5/6 held panel: one button, removed list | Met for Held days; **not for odd days that are not Held** | P1-1 |
| AC-7 correct day "Nothing to do" | Met, but the same sentence shows wrongly on odd days that are not Held | P1-1 |
| AC-38 notice line hidden | Met | JS test |
| 24-hour until release 2; no manager short days | Met as decided | `PT_12H = false`; `held_team` untouched except `say_time` |
| Prototype parity | Matches v4/v14 plus Surbhi's 28 Nov layout decisions | screenshots `built/held-desktop.png`, `shortfix-phone.png`. **These are jsdom renders, not a live browser** |

## NFR: seven dimensions, analysis vs code

| Dimension | 00 claim | My finding |
|---|---|---|
| Performance | neutral | **Neutral (inferred).** `short_day` is pure, with no query in the month loop. `_second_type` adds up to 5 small derives per day sheet. 98 queries per send is the engineer's figure; I did not re-measure. |
| Security | improves | **Improves, with P2-1 open.** SEC-1, R1-R5 and the counsel lock are real and on the `validate` door. The second time is outside `CONFIRMED_CONTENT`. |
| Reliability | neutral | **Neutral.** The guard before migrate (`second_ready`) follows the existing M2 pattern. |
| Scalability | neutral | Neutral. Nothing grows with headcount. |
| Maintainability | improves | **Improves.** About 330 lines of gap and sheet code are gone. One `short_day`, one `derive_many`. |
| Data integrity | improves | **Improves for new requests; P2-1 for edits.** |
| Compliance / privacy | neutral | **Partial.** Refusals log the document name only (`access.refuse`). The notice and the Confirm miss an HR-filed second time (P2-1). |

## Compliance table

| Obligation | Mechanism | Test | Result |
|---|---|---|---|
| Counsel 27 Nov: employee request approved unchanged stays off the notice | `register_notice.py:243` unchanged + `_refuse_a_changed_time` | r2 + QA D11.6 | Discharged |
| Counsel: HR-added punches go on the notice, with Confirm | first time only | none for a second time | **Partial (P2-1)** |
| SEC-1 employee cannot cut a scan | `validate` | QA REST test | Discharged |
| PRIV-2 hint under Other | JS | JS test | Discharged |

## Regressions (085, 086, 087, 088, payroll)
- **087:** the employee's fix on an ordinary odd day is lost on screen (P1-1). The other changed 087 tests follow approved rules (R1, SEC-1). I did not re-run 087's 134 tests.
- **086:** `held_team` changed only through `say_time`. Manager held-day filing passes R1, because an odd count plus one is even (inferred). The JS 086 tests pass. I did not run the Python 086 tests.
- **088:** the notice reads the first time only (P2-1). The employee's own requests stay off it.
- **085:** the hold rule is unchanged. `enforce_monthly_limit` now skips Withdrawn, as decided.
- **Payroll:** apply writes through the existing `_write_day` path. ALV-492 is already logged.

## What to delete
1. **`say_time`** (`punch_fix.py:238`): a wrapper that does nothing except call `_hhmm`, kept for release 2. Use `_hhmm` until release 2 needs it. P4.
2. **The 12-hour picker path and `PT_12H`** in release 1. It is dead code until release 2. It is small and tested, but it is "for later". P4. Keep it only if Surbhi wants release 2 to be a one-line flip.
3. **The savepoint in `apply`** (`:1481-1502`). `decide` re-raises (`_submit_or_say_why`), so Frappe rolls the whole request back anyway. On the only approval door, deleting it breaks nothing. Its test proves behaviour only inside a test. P4, optional.

## What was done well
- **One rule in one place.** `short_day` is used by the server check, the day sheet and the month list. `derive_many` replaced `derive` without a second order rule.
- **Refusing edits instead of re-running the checks** (`_refuse_a_changed_time`) is the smaller fix. It closed the counsel gap, and P3-5 from QA, at the same time.
- **The test engineer's `expectedFailure` for the day move** became a normal test once fixed. Break tests are recorded for each guard.
- **The engineer checked the 3 `test_attendance_correction` failures on clean dev** before calling them pre-existing.

## Confidence
- **Proven by reading:** P1-1, P2-1 and P3-1 to P3-3, at the lines given.
- **Proven by running:** the two Python modules and five JS files above.
- **Not checked:**
  - The hold switch on live tenants (Q1).
  - The 087, 086, 085, 088 and payroll Python suites on this commit.
  - A real browser session. The screenshots are jsdom renders.
  - Real-tenant query volume.
- **Subtract pass on this review:** I dropped a finding about the employee editing a manager-filed request to add a second time as a separate item. It is part of P2-1, and alone it gives no pay gain. Nothing else removed.
