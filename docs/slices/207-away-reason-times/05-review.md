# Slice 207 (ALV-789) - senior architect review

**Verdict: BLOCK. Two small faults stop it: one automatic check (CI) fails because of this branch, and on a day HR marked by hand the phone form no longer lets a person ask at all.** Four more should be fixed in the same round. The core, two typed times becoming two real punches after HR approves, reads correctly.

Reviewed 24 Dec 2026. Worktree `.claude/worktrees/alv-789-away-reason-times`, head `ba4c8f16`, against `origin/dev` `f8ad2925` (fetched today), merge base `e272696d`. Tier 1. No bench, no container, no server used.

Labels: **proven** = I read the line or ran the command. **inferred** = follows from what I read. **not checked** = I did not look or could not.

## The example that shows the main fault

Meera visited a client on Thursday. HR had already marked that day Absent by hand, with her shift on it. Her manager is Arjun.

| Step | Today on dev | With this build |
|---|---|---|
| 1. Meera opens the day, presses Something wrong? Tell HR, picks On Duty | No time boxes | Two boxes, both Required |
| 2. She presses Ask HR to fix this day with no times | It goes to HR | Stopped: "Add when you came in and when you left." |
| 3. She adds both times and sends | - | Refused: "HR marked this day by hand ... ask HR to look at it" |
| 4. She tries any other reason | Refused | Refused |
| Result | HR gets her request | **She has no way to ask** |

| Who | Effect of this fault |
|---|---|
| Employee | Cannot ask about a hand-marked Absent day, or one on a final salary slip, when it has a shift |
| Manager | The four reasons are blocked the same way; a reason such as Marked Absent by Mistake still goes |
| HR | Gets no request from the person. HR's own Desk form is not affected |

## Findings

### Must fix before any push (P1)

**R1. CI will go red. Proven.** `alvoraa_portal/alvoraa_portal/tests/test_away_reason_times_alv789_qa.py:266` imports `get_holiday_list_for_employee` from `hrms.hr.utils`. That file only passes the name on; it does not define it. `python3 scripts/check_app_integrity.py` says `FAIL - 1 problem(s)` on this branch and `OK` on an export of `origin/dev`. `ci.yml:115` runs the same command and it blocks.
*Fix:* import it from `erpnext.setup.doctype.employee.employee`, where `hrms/hrms/hr/utils.py:34` gets it.

**R2. A locked day is a dead end on the phone form. Proven in jsdom and by reading.**
- *Input:* an Absent day with no scan and a shift, marked by hand or on a final slip. `day_sheet` sends `blocked` and also `no_punch: true` (`punch_fix.py:957`, which does not look at `blocked`).
- *What happens:* `acAtMode` (`portal.js:8204`) reads only `no_punch`, so it shows the boxes. My probe with `blocked: "hand"`: 2 pickers, 0 calls sent, "Add when you came in and when you left." With times, `punch_fix.validate` refuses through `day_state`.
- *Why wrong:* the server still accepts the no-time request there, and `test_what_was_allowed_before_is_still_allowed` proves it. The notes promise "a hand-marked, final-slip ... day keeps today's behaviour". The page breaks that promise, and no DOM test for this slice uses a locked day.
- *Fix:* in `acAtMode`, return `"none"` when the loaded day sheet has `blocked`. Add one DOM test. The manager's page is not told a day is locked; there the server's sentence is clear and other reasons work, so that part can stay (P3).

### Fix in the same round (P2)

**R3. A lost connection says nothing. Proven in jsdom.** Meera fills both times on a weak signal and presses the button. The spinner goes and no words appear. In `acSubmit`'s `catch`, the box beside the button is filled only for a server answer, and this slice turned the pop-up off whenever times are sent (`if (!times) toast(...)`, `portal.js:8390`). My probe: timed request, no pop-up and an empty box; request with reason Other, "We could not reach the office."
*Fix:* skip the pop-up only when the box was filled.

**R4. HR's card says Present, then the day becomes Work From Home. Proven.** `punch_fix.card` (`punch_fix.py:1161-1168`) shows the status from `outcome`, which never reads the reason. `apply` (`:1892`) then writes Work From Home. The approved prototype's HR scene shows "9:30 AM to 5:45 PM - Work From Home - 8h 15m - paid". The design says the card needs "no change", the tester did not compare that scene, and nobody listed the difference. Hours and pay are the same; the word HR approves is not the word stored.
*Fix:* one small helper that gives the final status, used by both `card` and `apply`, and one test that compares the card with the stored row.

**R5. The form can promise the wrong approver. Proven by reading and in jsdom.** Where the company rule is Manager only, a timed request is stamped Manager then HR (`attendance_levels.py:140`). The form (`portal.js:8137`, `:8173`) still uses the no-time wording, `acState.data.route`: "Nothing changes until Asha Verma says yes." The right words are already sent to the page as `route_punch` and used by Add missing time.
*Fix:* use `route_punch` for the grey line, button and pop-up while the boxes show. Which companies use this rule: not checked.

**R6. The employee is not told at once when a manager adds hours. Proven by reading, not run.** For a Held-day fix, `raise_for_report` calls `tell_employee` straight away, but only `if held:` (`attendance_correction.py:3159`). The new path leaves `held` empty, so nothing is sent. The next morning `_repair_told` (`held_reminders.py:238`) finds the request and sends "Your supervisor added 9:40 AM ... HR will decide", with only the first time, and even if HR has already decided. It runs only where the held reminders are switched on. The owner asked for "same as absence regularization".
*Fix:* tell the employee at filing, with both times, or leave these requests out of the morning job. **Owner to choose; I recommend telling them at filing.**

**R7. Rebase needed. Proven with `git merge-tree`.** One conflict, `scripts/run_dom_tests.js`. The count must become 84. `portal.js` merges by itself; the merged file has not been tested.

### Can ship if written down (P3)

- **R8. The file box follows the wrong setting on a timed request.** It is labelled from `proof_fix`, while the server uses the missing-time setting. With only the missing-time setting on, the box looks optional and the send is refused in words. With only the other one on, it looks required and is not. The day sheet already carries `proof_required`. Proven by reading.
- **R9. The manager's own approval row shows only the first time**, "Asks to add: In 9:40 AM" (`attendance_levels.py:802`, `portal.js:8805`). ALV-770 left it so; away requests now reach it too under the two manager rules. Proven by reading.
- **R10. Night shift, before the day sheet loads:** arriving 9:45 PM for a 10 PM shift reads "You left before you came in". It corrects itself when the sheet loads. If the sheet never loads, the person is stuck. Proven in jsdom.
- **R11. "Not right" loses the Work From Home label.** If Meera corrects the times her manager sent, her replacement becomes "Forgot to Punch In" and the day ends Present. The impact analysis section 10 accepts this, but it was not one of the 14 decisions, and it cuts across decision 10. Owner to accept. Proven by reading.
- **R12. The test patch is wider than it needs to be.** See the next section.

P4: the comment above `acAtRender()` in `acPfPaint` now sits apart from the code it explains. The notes say the four names live in two places; there are also the literal list in `acPfPaint` and the ones inside `held_day.RANGE_REASONS` and `BK_SIX`.

## Is the test-fixture patch safe?

**Yes, safe, but wider than its name. Proven by reading.** `predated()` skips the no-time refusal only at filing; approval still runs the real check, and product code is not touched. It is undone after each test.

Two limits. It also switches off the older ALV-770 refusal for missed-punch reasons, which this slice did not need. And it sits in `ProofCase.setUp` and `CorrectionCase.setUp`, so every test built on those cannot notice a fault in the filing refusal. The refusal is covered by the ALV-770 files and both new files. Narrower and still enough: skip only when `doc.reason in punch_fix.AWAY_REASONS`. I did not run that version.

## The four behaviour changes in the test report

| Change | My view |
|---|---|
| Timed request under Manager only goes to HR too | Right: typed hours should reach HR. The words on the form are wrong (R5) |
| Timed request on a day off is accepted | Same path as a missed punch. Extra-pay effect on a day off: not checked |
| Old waiting no-time requests still approve, with 0 hours | Matches decision 12. Those days stay a known gap (decision 13) |
| One time on a Held day keeps the chosen reason | Only a direct call can do it; the page never sends it. Harmless |

## Callers and reach

| Changed function | Callers I found (tests left out) | Result |
|---|---|---|
| `raise_correction` | `portal.js` `acSubmit`, `next-time.js:36`, `raise_for_report` | New argument is last and optional. `next-time.js` gets the refusal as text |
| `raise_for_report` | `portal.js` 3 places, `held_team.py:310` and `:507` | Bulk sends no times, unchanged |
| `_no_time_on_no_punch_day`, `refuse_no_time_on_no_punch_day` | `validate`, `before_submit` | Both pass the stage |
| `_hr_on_a_no_scan_day`, `_in_order`, `_keep_to_what_can_be_added` | `validate` | Fine |
| `apply` | `hooks.py:298` | See R4 |

`alvoraa_goals` and `hrms/hrms` Python: no file names `punch_fix` or `attendance_correction` (grep). The pay engine gets only "is it Absent" and "is it On Leave" from the status, plus a Half Day check, so the Work From Home label does not change pay (`payroll_rules_apply.py:850, 915-916`).

Personas: **Employee** gets the feature, with R2, R3, R5. **Manager** gets the same boxes for direct reports only. **HR** decides, and the raiser cannot; R4 affects what HR reads. **CXO** has no new screen, and Work From Home days keep counting.

## Requirement and decisions

| Item | State | Evidence |
|---|---|---|
| Four reasons take two times; day Present with hours after approval | Met | `_away_time_fields`, `apply`; tests read, not run by me |
| Manager does it on their behalf | Met, except notice (R6) | `_hr_on_a_no_scan_day` |
| 1 times a must | Met; over-reaches on locked days (R2) | `_no_time_on_no_punch_day` |
| 2 to 7, 9, 12, 14 | Met | read |
| 8 no shift unchanged | Met | `acAtMode` needs a shift |
| 10 Work From Home kept | Partial (R4, R11) | `apply` |
| 11 late marks as a missed punch | Same code path; **no test** | read |
| 13 existing held days | Not built, by decision | - |
| Reason required on every timed request | Met on page and server | `acSubmit`, `raise_correction` |

## The seven dimensions

| Dimension | Analysis said | I found |
|---|---|---|
| Performance | Neutral | Agree by reading. 30 and 95 queries are the tester's figures, **not re-run**. Time not measured |
| Security | Neutral, one wider door | Agree. The stamp is cleared on every other door (`stamp_acting_fields`, before insert), direct reports only, HR decides. Q08 and Q09 are controls, not proof, as the tester says |
| Reliability | Improves | **Degrades on the page** until R2 and R3 are fixed; the server side improves |
| Scalability | Neutral | Agree: one person, one day |
| Maintainability | Neutral | Slightly worse: more copies of the reasons and of the test patch |
| Data integrity | Improves | Agree, apart from the card and stored word (R4) |
| Privacy | Neutral | No new field. The morning notice (R6) was not traced in the analysis. "No log line carries a name, time or reason" is read, not tested |

**Compliance cannot be fully reviewed.** This slice has no product brief, no `01c` security and privacy requirements and no functional spec. I used the owner's 14 decisions instead. Counsel has not been asked about self-typed working time.

## What to delete

1. The six inner `with predated():` blocks, four in `test_attendance_proof_103.py` and two in `_103_b.py`. Every class there builds on `ProofCase`, whose `setUp` already does it.
2. The copied patch in `test_attendance_correction.py`; import one helper. Five test files now carry their own version.
3. `say.replace(/<[^>]+>/g, "")` in `acSubmit`: every sentence there is already plain text.
4. The literal list of four reasons in `acPfPaint`; use `AC_AWAY4`.

Nothing in the feature itself is over-built: no new DocType, field, setting, hook or patch. My own subtract pass removed a second worked example and three wording nits.

## Done well

- Reusing the ALV-770 path means the preview, approval and undo are one piece of code.
- Refusing at filing only, so nothing already waiting gets stuck.
- Out before in is refused in words, not quietly swapped.
- The engineer deleted a guard after a break test showed it did nothing.

## Built screens against the approved prototype: yes or no for each

| # | Difference | My advice |
|---|---|---|
| 1 | Manager's reason list on one day is the full list, not the four | Yes |
| 2 | Manager's Last day is a date box, not a drop-down, and the line shows the year | Yes |
| 3 | New boxes start at AM / AM as drawn; Add missing time starts at PM | Yes |
| 4 | Hidden names for screen readers | Yes |
| 5 | The page's own proof check is skipped when the boxes show; the server says it | Yes, after R8 |
| 6 | Several days also shows the older long line and a count of Absent days | Yes |
| 7 | Manager's blue line, and the button for several days, use today's product words | Yes |
| 8 | Night shift before the day sheet loads uses the shift start (R10) | Yes |
| 9 | File box is the real one, where the prototype had a placeholder | Yes |
| 10 | **New:** HR's card says Present for Work From Home; the prototype says Work From Home | **No, fix (R4)** |
| 11 | **New:** "Please choose a reason." and the manager's "Write a reason so HR can decide." are pop-ups; the prototype puts both beside the button | Yes, today's behaviour |
| 12 | **New:** after sending, the day closes and the month reloads; the prototype goes straight to the waiting view | Yes, today's behaviour |
| 13 | **New:** the manager's message after sending is longer: "Sent to HR. HR decides. Meera will see it in their own list." | Yes |
| 14 | **New:** at a company with a manager rule, the button and grey line name the manager | Yes, after R5 |
| - | Reason required on a timed request | Already accepted, 24 Dec |

The tester's other two items are not differences: the prototype also skips the window check for a manager, and how the page decides "no scans" is not something a person sees.

## Confidence

**Ran myself:** `check_app_integrity.py` on both trees; the two new DOM files (38 and 40 checks, 0 failed); my own jsdom probe for R2, R3, R4, R5 and R10; `git merge-tree`.

**Read:** the product diff in full, the functions around it, the fixture changes, the prototype and the slice documents. The two new Python test files I read in part: the engineer's opening half and all test names.

**Not checked:** any Python test (needs the bench), so every Python count here belongs to the tester; the whole app suite, which nobody has run; a real phone or browser; the merged code; how many real days are hand-marked with a shift; company settings on dev or production; screen reader and Hindi.
