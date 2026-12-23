# ALV-768 - Longest Break setting: senior architect review

**Verdict: SHIP WITH FIXES.** The setting does what the owner asked and the engine, the portal break and the day-marks ladder agree. But one HR report still shows the uncut gap. A real absence of more than 3 hours in the middle of a day is now paid in full, and the owner must accept that in writing. And one common shape of the false break is still charged.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv-768-false-break`, branch `slice/alv-768-false-break`, HEAD `60195c99`, diff `e6b5af8e..HEAD` (4 commits, all by this slice; nothing incoming). I did not start or use any container, and I ran no bench tests.

**What I ran myself.**
- `scripts/check_app_integrity.py`: 1361 checks, OK. The DocType JSON is valid.
- I loaded the branch's `payroll_rules.py` into a plain Python 3.9 harness with frappe stubbed (no site), and ran the 13 pure tests in `TestFalseBreak`: 13 OK.
- I broke the rule (`split_breaks` keeps every gap) and ran them again: 8 failed and 5 passed. The 5 that passed guard behaviour that should not change, so passing is correct for them.
- I ran 10 edge-case days through `evaluate_day` (shown below).
- The 5 database tests (`TestLongestBreakSetting`) were **not run** by me.

There is no brief, spec or prototype for this ticket. It is a bug fix with an impact analysis (`00`) and implementation notes (`03`). So there are no ACs, SEC, PRIV or OPS items to trace. I judged it against the owner's words of 22 Dec. That is **unreviewable** on the compliance-trace axis, and acceptable for a bug fix of this size.

## Majors

**M1 (P2) - The Daily Attendance Workings report still shows the false break. Proven.**
- `daily_attendance_workings.py:116` takes the gaps from `_punches`, which returns `break_gaps(distinct)` with no limit (`payroll_rules_apply.py:762`).
- `:125` sums them into the Break column, and the totals row (`:190`) adds them up.
- Example day 09:48 / 09:51 / 20:35 / 20:40: the report shows Break **644** minutes and Quarters 0. Its own remarks say "not counted as a break". The portal shows Break 0.
- The comment at `:121` ("the same break_gaps the engine and the portal use") is now false. `00` §5 and `03` both say three readers share the function. There are four.
- **Smallest fix:** at `:125`, use `split_breaks(gaps, ctx["longest_break"])[0]`.

**M2 (P2, owner must accept in writing) - A real absence of more than 3 hours is now paid in full. Proven by running it.**
- Example: 10:30 in, out 11:00, back 16:00, out 20:35.
  - Before: 56.7%, 2 quarters off.
  - Now: 100%, 0 quarters.
- Same result for 09:48 / 09:51 / 13:00 / 17:00 / 20:35 / 20:40 (both gaps are over 180 minutes).
- **The gaming exposure, plainly:** a two-punch day (scan in, leave, come back, scan out) was already paid first to last before this change. `break_gaps` gives no gap for 2 punches (`payroll_rules.py:212`). So the change does not open a new trick. What it does is stop charging people who *did* punch out and back in for a long absence.
- **Where HR can see it:** only as text. The reason line is in `alvoraa_rules_why` (`payroll_rules_apply.py:1015`) and in the report remarks.
  - The portal Break column shows "measured, 0" (`payroll_rules_apply.py:817`, `portal.js:6448`).
  - There is no mark, flag or filter, so HR cannot list these days.
- Q2 in `00` (split shifts, real out-and-backs over 3 hours) and Q4 (a read-only count on DTC first) are both still open (`03` "Known gaps").

**M3 (P2) - A machine-plus-phone double tap, plus a scanned lunch, is still charged. Proven by running it.**
- Example: 09:48 / 09:51 / 12:00 / 12:30 / 20:35 / 20:40.
  - The punches pair wrongly. Work time (09:51-12:00) is read as a break of 129 minutes, which is under 180, so it is still charged.
  - The real 30-minute lunch is read as work.
- Result: 50 minutes deducted, 91.7%, **1 red**, although the real break was inside the 40-minute allowance.
- The reason line also says "paid from the first punch to the last" and then deducts. So `00` §3's "it stops the money loss in every shape" is wrong.
- **Inferred:** this happens whenever a doubled morning tap comes before a scanned lunch less than 3 hours later. How often that happens at DTC is **not checked**.
- The cure is option (b), the root-cause fix, which is out of this scope. The owner should hear about it before relying on this fix.

## Minors

**m1 (P3) - Wording. Proven.**
- The reason line (`payroll_rules.py:366-370`) and the field help text (`.json:142`) say "the day is paid from the first punch to the last". That is not true when other breaks are still charged, as in M3, or when the day is cut to shift hours.
- The help text also says "most likely a repeat tap", which is a guess written into a setting.
- Suggested wording: "...so it is not counted as a break; the time is paid as worked."

**m2 (P3) - Nothing tests the wiring. Inferred.**
- The tests call `evaluate_day` and `break_gaps` directly.
- If `longest_break_minutes=ctx["longest_break"]` were deleted from `judge` (`payroll_rules_apply.py:928`), from `breaks_by_day` (`:817`) or from `day_marks.py:203`, every new test would still pass. `test_alv768_break_gaps_cuts_the_same_way_for_the_screens` tests the helper, not the screens.
- Fix: add one test through `judge` or `breaks_by_day`.

**m3 (P3) - Only the column default is tested.** The default on existing rows rests on the engineer's own migrate run (`03` "Default on existing rule sets"). It is **not checked** by me. It is standard MariaDB behaviour for `ADD COLUMN ... DEFAULT 180` (inferred).

**m4 (P3) - Old days change when they are judged again.** Stored verdicts do not move. But the live salary report and the next Reprocess judge old days with the new rule (`00` §4). I did **not check** `payroll_slip.py:157` myself. DTC runs no payroll from Alvora, so no money moves today.

Nit: `if not longest or longest <= 0` (`payroll_rules.py:217`). The first test already covers the second.

## Edge cases (all run through the branch engine)

| Case | Result | Status |
|---|---|---|
| Gap of exactly 180 minutes | Charged as a break (76.7%, 1 quarter). 181 minutes is not charged. | proven |
| Real 30-min lunch, then a doubled evening tap | Lunch charged correctly, 100% | proven |
| Doubled morning tap + lunch | Still charged, see M3 | proven |
| Night shift 20:30-07:30 with a doubled tap (ALV-679, ALV-402) | 100%; the reason line shows "07:28 next morning" | proven |
| Half-day leave with a 5-hour gap | Reason line present, 100% | proven |
| "Counted 600 of 300" on half-day leave | Comes from older code, not from this diff | inferred |
| Odd count | Still held; the odd-count branch runs before the split (`payroll_rules.py:358-362`) | proven |
| 2-minute fold | Untouched by the diff | proven |
| Value 0 or NULL before migrate | `prepare` reads 0, which means no limit: judged as before (`payroll_rules_apply.py:309`) | proven |
| Saving a rule set before migrate | Refused by `_normalise` (0 is invalid). A normal deploy migrates first. | inferred |
| Category rows | Their allowance must be below the limit (`.py:435`). The limit applies to the whole rule set. | proven |
| Existing seeds or tests with an allowance of 180 or more | None found (grep) | proven |

## Callers (grep of the bare words, Python and JS)

| Caller | Status |
|---|---|
| Engine, full day and half day: `_worked_percent` / `_judge_other_half` | cut |
| `breaks_by_day` (portal break, attendance analytics, attendance correction) | cut |
| `day_marks.py:203` (ladder) | cut |
| `judge` | passes the limit |
| Salary working live judge and ALV-752 doubling | Read `attendance_percent` from the same verdict (`payroll_rules.py:974-1000`), so they agree. Inferred. |
| Daily Attendance Workings Break column | **Not cut (M1)** |
| JS | Has no gap logic. It only shows `break_minutes` / `break_over`. |

## Validation and permission

- The messages name both numbers and what to set (`.py:93-97`, `:436-438`). They are plain enough.
- No field in this DocType has a permlevel (grep). So the new field has the same rights as its neighbours. Proven.

## Throttled errors (test_attendance_correction, AManagersWholeTeamOnOnePage)

- **Not checked.** I could not find where "Throttled" comes from in `alvoraa_portal` (no `rate_limit` on `team_days`), and I had no frappe source to read.
- A throttle error is not an assertion about break minutes, so it is plausibly unrelated (inferred).
- The engineer's run with the old code restored is unverified by me.

## NFR, before vs after

| Dimension | 00 claims | Finding |
|---|---|---|
| Performance | neutral | neutral: one comparison per gap, no query (proven by reading) |
| Security | neutral | neutral: no endpoint, no permlevel change (proven) |
| Reliability | improves | improves for shapes A and B; M3 remains |
| Scalability | neutral | neutral |
| Maintainability | neutral | neutral, but the "all callers share one function" claim missed one (M1) |
| Data integrity | improves, with a caution | improves; **degrades** for real long absences (M2) and leaves one report out of step (M1) |
| Compliance / privacy | neutral | neutral: the reason line holds times and minutes only. A money rule that changes must reach the employee: the reason line does that. |

## What to delete

Nothing material. Only the nit above. The ladder rung is right: a field on our own rule set is the configuration the owner asked for.

## Done well

- 0 means "as before", so an unmigrated site judges days exactly as it did.
- The `modified` bump was found by a real migrate test.
- One reason line per dropped gap, naming the times and the limit.
- The tests were broken on purpose and watched fail.

## Subtract pass

I removed one draft finding about `en.csv`: a field needs no row there, and the integrity check passed. Nothing else removed.
