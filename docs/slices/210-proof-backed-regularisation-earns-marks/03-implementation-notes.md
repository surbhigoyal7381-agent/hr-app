---
slice: 210-proof-backed-regularisation-earns-marks
artifact: 03-implementation-notes
ticket: ALV-823
author: hrms-fullstack-engineer
date: 2026-12-25
status: built and tested locally. Not pushed.
tier: 1 (changes pay)
---

# Corrected days are judged like any other day, when the company ticks it

Built on `origin/dev` `410be5ea`, branch `slice/210-proof-backed-regularisation-earns-marks`.

## One example

Meena forgets to scan out, asks for 21:40, and Anil approves.

| | Box unticked (default) | Box ticked |
|---|---|---|
| Meena | no night green, no overtime (as today) | night green or overtime, if she qualifies |
| Her day's reason | "No night green: the leaving time was confirmed by a person" | "The leaving time was entered by a person, not punched. It counts like a punch." |
| Anil | approves | same screen, same press |
| HR | - | if they type a Confirmed Out Time outside the shift's window, the day is judged but pays nothing, and the reason says so |

## What changed

| File | Change |
|---|---|
| Payroll Rule Set JSON | one tick, `judge_typed_times_like_punches`, "Judge corrected days like any other day", default off |
| `payroll_rules.py` | `evaluate_day` takes `typed_times_count` and `confirmed_out_can_earn` |
| `payroll_rules_apply.py` | `prepare` reads the tick and each shift's punch window; `judge` applies the guard |
| `tests/test_typed_punch_pay_alv492.py` | 17 new tests |

Rung 4 of the cost ladder: one field on an existing DocType plus a few lines.
No new query (two more fields on the Shift Type read), DocType, endpoint or screen.

## The guard on the Desk "Confirmed Out Time"

**It is judged but does not earn.** The save is not refused and the time is not changed.

A confirmed time earns only if both are true:

1. It is inside the shift's punch window (start minus "begin check-in before", end plus
   "allow check-out after"), the same window a correction request is held to.
2. It is not 00:00 on a shift that does not run past midnight. On a day shift with a wide
   window, 00:00 is inside the window, so the window alone would not stop it.

When it bites, the day is measured from that time exactly as today. No night green and no
overtime. The day's reason reads: "No night green and no overtime from the confirmed leaving
time 20:00 next day: it is outside the shift's punch window. If it is a typing mistake, HR
should correct Confirmed Out Time." The morning green from a real arrival scan still pays.

The 00:00 case shows the same "outside the shift's punch window" sentence, although on some
shifts 00:00 is technically inside it. Accepted to keep one sentence.

**What the guard cannot catch:** a wrong time that is inside the window. A 17:00 finish typed
as 22:00 on a day ending 18:30 (window to 22:30) will pay. There is no approval and no proof on
this field. Whoever can edit Attendance can create green and overtime pay at a ticked company.

## Break tests (code committed first, one change at a time, then restored)

All in `test_typed_punch_pay_alv492.py`.

| Broken | Failing test (one of them) | Message |
|---|---|---|
| tick ignored | `a_typed_out_earns_night_green_and_overtime` (10 fail) | `Tuples differ: (0, 0) != (1, 1)` |
| arrival flag not cleared | `a_typed_in_earns_the_morning_green` | `0 != 1` |
| default on | `the_same_time_earns_nothing_with_the_tick_off` | `Tuples differ: (1, 1) != (0, 0)` |
| no window check | `a_night_time_typed_just_before_the_start_never_pays` | `Tuples differ: (1, 1) != (0, 0)` |
| no midnight rule | `midnight_on_a_day_shift_never_pays` (only this one) | `Tuples differ: (1, 1) != (0, 0)` |
| engine ignores the guard | `a_refused_confirmed_time_sets_the_day_and_pays_nothing` | `Tuples differ: (1, 1) != (0, 0)` |
| judge does not pass the guard | `the_window_comes_from_the_shift_type` | `1 != 0` |
| judge does not pass the tick | `an_added_punch_earns_only_when_ticked` | `0 != 1` |
| Shift Type window field not used | `a_time_inside_the_window_earns` | `Tuples differ: (0, 0) != (1, 1)` |
| reason line changed | `a_typed_out_earns_night_green_and_overtime` | `'The leaving time was entered by a person, not punched. It counts like a punch.' not found in ...` |
| refusal said twice | `a_refused_confirmed_time_sets_the_day_and_pays_nothing` | `'No night green: the leaving time' unexpectedly found in ...` |

## Non-functional, against the code

| Dimension | Verdict |
|---|---|
| Performance | neutral: no new query |
| Security | degrades: a typed time can create pay at a ticked company; off by default |
| Reliability | neutral: with the tick off no verdict changes |
| Scalability | neutral |
| Maintainability | neutral |
| Data integrity | degrades slightly: live reports for old months move as soon as the box is ticked; stored chips move only on re-judging |
| Compliance / privacy | neutral: no new personal data |

## For the release

- `bench migrate` is needed (new field).
- Only a System Manager can tick it (the Rule Set's existing permissions).
- Today's past days show old stored chips until they are worked out again.

## Known limits

- Acceptable simplification: reason sentences are not translated, like the other engine reasons.
- Intentional trade-off: the in-window typo above.

## Tests run

Own stack (`s210-*`, image `dev-52f54cf`, MariaDB 10.11.20), mounting this worktree.

| Module | Result |
|---|---|
| `test_typed_punch_pay_alv492` | 25 + 7 OK |
| `test_overtime_091` / `_db` | 28 OK / 23 OK |
| `test_overtime_settings_094` / `_db` | 23 OK / 21 OK |
| `test_payroll_flags`, `_rules`, `_month`, `_reprocess` | 16, 87, 42, 12 OK |
| `test_night_shift_length_alv679`, `test_midnight_punch_alv402`, `test_odd_punch_held_alv351` | 31, 7, 15 OK |
| `test_punch_fix_087` | 134 OK |
| `test_held_day_085`, `test_attendance_waiver_188` | 52 OK, 59 + 3 OK |
| `test_green_eligibility`, `test_overtime_dated_eligibility_alv516` | 7 + 10 OK, 26 + 10 OK |
| `test_slip_attendance_lines_alv752`, `test_pay_slip_marks_067` | 58 OK, 22 + 2 OK |

The first runs of `held_day_085` (6 failures) and `attendance_waiver_188` (2 errors) were my
stack's fault: `scripts/` was not mounted and `alvoraa_goals` was not installed. Both pass
once fixed. `check_app_integrity.py`: 1375 checks, OK.

**Not run:** the whole `alvoraa_portal` suite (CI runs it), no screen opened in a browser,
`bench migrate` on an existing site. `ruff` reports old-style string formatting in these files,
as it did before; CI does not block on it.
