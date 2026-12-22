# ALV-768 - the false 10-hour break: impact analysis and strategy

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-768-false-break`, branch `slice/alv-768-false-break`,
built on `origin/dev` e6b5af8e (fetched 22 Dec 2026). Risk tier: **1** (pay). Nothing written to product code.
Labels: **proven** = I read it in this worktree; **inferred** = follows from what I read; **not checked**.
Paths below are under `alvoraa_portal/alvoraa_portal/`.

## 1. What the code does today (proven, by reading)

| Claim | Where |
|---|---|
| The fold window is a bare constant, `DUPLICATE_PUNCH_MINUTES = 2`. It is not on the rule set, Shift Type or HR Settings. | payroll_rules.py:136 |
| The fold keeps a punch unless it is within the window of the last KEPT punch (`<=`, whole minutes, seconds dropped). It never looks at `device_id`. | payroll_rules.py:139-151, 204-219 |
| A day's breaks are punch 2 to 3, 4 to 5, ... A day with 4 punches in 09:48, 09:51, 20:35, 20:40 reads 09:51 to 20:35 as the break. | payroll_rules.py:193-201 |
| The break above the allowance is taken off the worked minutes. Odd count: no break measured. | payroll_rules.py:_worked_percent (~line 325-360) |
| The odd-count hold (3 or 5 punches) is in the engine and, separately, sets Attendance status Held when the row is first made. | payroll_rules.py:~880-895; held_day.py:hold_odd_punch_day (~line 408-425) |
| `_punches` (what the engine reads) fetches only `time`, `shift_start` and the typed-punch mark. It does not fetch `device_id`. | payroll_rules_apply.py:698-759 |
| The manager's form refuses a time within 2 min 59 s of a counted punch. The words print the constant. | punch_fix.py:755-766, 1692, 1719 |
| The write-side hook flags a new punch `skip_auto_attendance` when it is within the window of an earlier kept one. The engine deliberately ignores that flag (ALV-355). | punch_dedupe.py:79-125; payroll_rules_apply.py:aside_filter |
| Phone punches carry `device_id` `web-portal` (hr_api.py:1969) or `alvoraa-field-app` (field_checkin.py:677). The list `PHONE_SOURCES` already exists. | branch_geofence.py:30 |
| `break_gaps()` has FOUR non-test callers: payroll_rules_apply.py:759 (`_punches`), :814 (`breaks_by_day`), day_marks.py:203, and the doc line payroll_rules.py:785. Count: 3 real calls, all in 3 files. | grep this session |
| Callers of the fold (time-only): `collapse_duplicate_punches` 4 non-test sites (payroll_rules.py:181 label_punches, :219 punch_minutes, day_marks.py:201, punch_dedupe.py via window); `punch_minutes` sites: payroll_rules_apply.py:678, 746, 801, attendance_correction.py:2568, scripts/087_dry_run.py:30; own copy of the rule in attendance_correction.py:915 and punch_dedupe.py:129-151. `fold_repeat_scans`: held_day.py:461, held_team.py:138, held_reminders.py:179, punch_fix.py:882, 1081, payroll_rules_apply.py:756. | grep this session |
| Stored verdicts change only when a day is judged again: on Attendance submit (payroll_rules_apply.py:1083), by the Reprocess button with a preview first (payroll_reprocess.py:145, 219), and live in the salary report/slip (payroll_slip.py:157). I found no scheduled job that judges. | read; scheduler list read only in part, so **inferred** for "no job" |

HRMS's own working hours (the number the manager's "If approved" card shows) come from the Shift Type's
`get_attendance`, called in held_day.py:worked_out. That is a different calculation from the pay engine's
"Counted 40 of 600 minutes". **Not checked:** what the card shows for the false-break day, because I did not run it.

## 2. The options

The one thing to see first: **a wider fold window alone is unsafe.** A real lunch
"out 13:00, back 13:06" is two punches 6 minutes apart. Widen the window to 7 or more and both fold
into one, the day drops from 4 punches to 3, and it becomes HELD. We would trade 4 false breaks for
many false holds. (Proven by reading `collapse_duplicate_punches`; the count of real short breaks at DTC is **not checked**.)

| Option | What it is | Cost rung | Fixes | Does not fix | Risk |
|---|---|---|---|---|---|
| (a) wider window, one constant | 2 -> 10 | Config-sized code, 1 line, but moves ~15 call sites at once | Shape A, B | stray mid-day taps | **Real short breaks fold and hold the day.** Also wrongly shifts Grace and PPJ. Rejected. |
| (b) source-aware fold | Fold up to 10 min only when one punch is machine and one is phone/portal | New code, reads `device_id` into the fold at ~8 sites in 7 files, and the screens must all agree (ALV-355 lesson) | Shape A, B at the root: the day is not odd, not held, no false break | Stray taps far from any machine scan | Bigger diff; every site that folds by time alone must change or the screens and the engine disagree |
| (c) implausible break is not charged | A gap between punch 2 and 3 (or 4 and 5) longer than a ceiling is ignored as a break; the day is paid first-to-last and the reason line says so | New code, ONE function (`break_gaps`) that all 3 callers share | Shape A, B and the stray-tap variant. Money stops being lost. Engine, day marks and the on-screen break all agree because they share this function | Does not remove the false HOLD in Shape A (3 punches still odd); the manager still has to act | A real 3-hour-plus out-and-back is no longer charged (see Q2) |
| (c2) same, but HOLD instead of ignore | The engine holds an even-count day with an impossible break | New code in `evaluate_day` | Visible to HR | **Dead end**: an even-count hold has no release path (the confirm-time route is only for odd days), and the manager's Held list is keyed on Attendance status, not on this flag. This is the ALV-648 trap. Rejected. |
| (d) warn on the punch-fix form | Card warns "this makes a 10-hour break; set aside the phone tap instead" | New UI text + prototype, user approval | Shape A only, and only if the manager reads it | Shape B (never reaches the form) | Needs a design round; the card's own number comes from HRMS, not the engine |

## 3. Recommendation

**Do (c) now. Hold (b) back until the owner says she wants the held days to stop happening too.**

- (c) is on rung 4 (new code) but is the smallest: one function, one file (payroll_rules.py), plus its
  tests. Rungs 1-3 do not apply: nothing configurable or shipped by Frappe exists for this, and the window is not a setting.
- It stops the money loss in every shape, including the one (3 portal taps mid-day) that (b) would not touch.
- Shape A's first-day hold stays (odd count, 3 punches). That is the engine telling HR a punch is
  doubtful, and the known recipe (set the extra punch aside) still works. After the fix the manager adding a 4th punch no longer costs 4 quarters.
- (b) is the root cause fix. Its cost is 7 files and a screen-versus-engine consistency risk. Worth it only if
  the owner wants the app tap and the machine scan to be one event everywhere. Say so before I size it.
- Ceiling: a constant `LONGEST_BREAK_MINUTES = 180` beside `DUPLICATE_PUNCH_MINUTES`. It is not a rule-set setting. Reason: no company has asked
  for a different one, and a field on the rule set is a migration plus an editor screen. Move it to the rule set the day a second value is needed. Why 180: the observed false breaks are 600+ and DTC's allowance is 40; **I have no data on real long gaps** (see Q2).
- Not changing: `DUPLICATE_PUNCH_MINUTES`, the form's refusal window, the write-side hook.

Subtract pass (planned): no new setting, no new field, no UI, no data patch, no flag. Test file adds only cases.

## 4. What happens to days already judged

- **Nothing is written by deploying (c).** No patch, no migration, no re-judge job.
- Stored Attendance rows keep their old figures until something judges them again: Attendance submit,
  the Reprocess button (which shows the days that move and the money before it writes, and skips paid slips) or the live salary report.
- So: **the live Salary working report and any salary slip prepared after deploy will read old days with the new rule.** That is
  proven for payroll_slip.py:157 (judges live). Old months do not move silently in stored data; they can move on screen. If an old day
  had a gap over 180 minutes that was not hand-repaired, its report line would change from charged to not charged.
- The 7 days / 5 people repaired by hand: after repair there is no false break, so they do not move. **Not checked**; confirm with a read-only count first.
- Held counts do not change (odd-count rule untouched). Greens, reds: unchanged except a gap above the ceiling no longer pushes a day's quarters up (more present minutes -> fewer lost quarters).
- **Before release, one read-only query on DTC production**: even-count days since 1 Oct with any gap between punch 2 and 3 above 180 minutes. If the list is only the known cases, ship. If it holds real people, the owner decides before it ships.

## 5. The four functional dimensions

- **Cross-module:** alvoraa_goals, the compensation app and hrms are not touched. hrms is untouched (no upstream edits). The change is in alvoraa_portal's engine only; the three readers that share `break_gaps` (engine, day marks "ladder", the on-screen break from `breaks_by_day`) all move together, which is wanted.
- **Personas:** CXO and HR Manager see fewer wrongly low days in the Attendance screen and the Salary working report. Employee: a person who tapped twice stops losing a quarter-day-plus. Manager: no change to the form.
- **HRMS domain:** attendance and the pay engine (loss quarters). Leaves, appraisals, org: none.
- **Companies:** the engine runs only where a company has an enabled rule set (`rule_set_for`, payroll_rules_apply.py:1029; the code comment says DTC is the only one). Grace and PPJ: **inferred** unchanged (no rule set), **not checked** on the live tenants. Companies with a rule set but no break allowance: breaks are not read (`break_allowance > 0` only), so no change.

## 6. The seven non-functional dimensions (against option c)

| Dimension | Verdict | One line |
|---|---|---|
| Performance | neutral | One comparison per break pair; no query added |
| Security | neutral | No endpoint, no permission change |
| Reliability | improves | A phone tap near a machine scan no longer costs a day's pay |
| Scalability | neutral | Pure function, same cost on a month-end run |
| Maintainability | neutral | One constant and one condition in the function every caller already shares; but there are 3 copies of the fold rule (attendance_correction.py:915, punch_dedupe.py:129, payroll_rules.py:139), left as they are |
| Data integrity | improves, with one caution | Fewer false deductions; stored rows do not change; the live report can differ from the stored figure for an un-repaired old day (Section 4) |
| Compliance / privacy | neutral | No new data read or logged. The reason line names minutes only, no names. A money rule must be explained to the employee: the "why" line keeps that (a payslip dispute reads it back) |

Degrades: nothing proven. Residual: a genuine absence of over 3 hours in the middle of a day would no longer cost money.

## 7. Parallel-work check

- Files to change: `payroll_rules.py` (break_gaps, plus a line in the reasons) and tests.
- Others in it: ALV-752 recent commits (f4c0f3be, ae9a70e8, e0c24a6c, now on origin/dev) touched `payroll_rules.py`. They are in my base. I found no row on `.claude/work-in-progress.md` for ALV-768 or for `break_gaps`. ALV-752 is also being built from the main checkout branch `slice/alv-752-double-deduction-column` (not checked what it changes).
- Plan: rebase on `origin/dev` before editing, list incoming diffs, keep the diff to `break_gaps` and the reason text, and ask the owner if ALV-752's branch edits that function.

## 8. Tests

Pinned to the 2-minute rule (untouched by option c, so they stay green and prove nothing moved): test_punch_dedupe_alv337.py:170-184,
test_payroll_rules.py:130-170 (10:30, 10:35 stay apart), test_punch_fix_087.py:261-262, 1117, test_punch_fix_simplify.py:137, 369, test_attendance_correction.py:504.
Under option (a) those would all break; under (b) the same ones break for phone/machine pairs only.
Tests that read gaps and may need a number checked: test_break_and_reason_alv328.py, test_shift_hours_alv326.py, test_odd_punch_held_alv351.py,
test_midnight_punch_alv402.py, test_night_shift_length_alv679.py (**not run**; run them first).

New tests (each must fail first, with the ceiling line removed):
1. Shape A: punches 09:48, 09:51, 20:35, 20:40, 40-minute allowance, shift 10:30-20:30 style: no break charged, percent matches first-to-last, reason line says the gap was not counted.
2. Shape B: 09:48, 09:51, 20:35, 20:40 same result from the engine as from `breaks_by_day` and the day-marks ladder (same number everywhere).
3. A real 90-minute lunch with 4 punches is still charged beyond 40 (proves the ceiling does not swallow real breaks).
4. A gap of exactly 180 minutes still counts; 181 does not (edge, both sides).
5. Odd-count day is still Held (untouched).
6. A company with no allowance: unchanged.
Break-test: remove the ceiling, watch 1 and 2 fail; commit before breaking.

## 9. Open questions for the owner (one line each)

1. Do you want me to build only option (c) now (no more money lost) and leave the app-plus-machine double tap, which still holds some days, for later? Recommended: **yes**.
2. Does any DTC role work a split shift or a real out-and-back longer than 3 hours that must still be charged as a break? Recommended: **no** (not checked). If yes, name the longest real gap and I set the ceiling above it.
3. When a gap is over the ceiling, is paying first-to-last with a plain note right, rather than holding the day for HR? Recommended: **yes**, because an even-count hold has no way out (ALV-648).
4. May I run one read-only count on DTC production of even-count days since 1 Oct with a gap over 180 minutes, before this ships? Recommended: **yes**.
5. Do you want the manager's form (and its "If approved" card) to warn when an added punch creates a break over the ceiling? Recommended: **no** for now; needs a design round and a prototype.

## 10. The flow in plain words, with the real day

Worked day: arrived on the machine 09:48, tapped the phone 09:51, left on the machine 20:35. Shift 10:30 to 20:30, 40-minute break allowance.

**Before**
1. Machine scan 09:48 and phone tap 09:51 are 3 minutes apart. Only scans within 2 minutes count as the same one, so both count.
2. With the evening scan that is three punches. An odd number means one is missing, so the day is HELD.
3. The manager adds a missing exit at 20:40, a few minutes after the evening scan.
4. Now four punches. They are read as in, out, in, out. The time between the second and third (09:51 to 20:35) is read as a 10-hour break.
5. 40 minutes are allowed. The rest is taken off. The day shows Present, 40 of 600 minutes, 4 quarters lost.

**After (option c)**
1. Steps 1 to 3 are the same. The day is still held first, and the manager can still set the extra tap aside.
2. With four punches, the 10-hour gap is longer than any break can be (more than 3 hours). It is not counted as a break.
3. The day is paid from first to last: 09:48 to 20:40, worked time counted in full, nothing lost to a break that never happened.
4. The reason line on the day says: the gap between 09:51 and 20:35 was too long to be a break and was not charged.
5. A real lunch of 90 minutes is still charged for the 50 minutes over the allowance.

**If the owner also wants option (b) later:** step 1 changes to "a phone tap within 10 minutes of a machine scan is the same arrival", the day has two punches, is never held and the manager never has to act.
