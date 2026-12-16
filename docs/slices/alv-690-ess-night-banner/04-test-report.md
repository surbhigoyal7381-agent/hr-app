# ALV-690 — test report

19 new tests in `test_night_banner_alv690.py`, site-free. Run with the 169 engine
tests that pin the refactor: **188 tests, OK, 0.274s.**

## What the tests cover

| Class | Pins |
|---|---|
| `TestShiftSpan` | the wrap itself: a night shift, a day shift, a shift ending at midnight, a zero-length shift, a missing time |
| `TestPunchesOnTheSameClock` | `_mins` with a day: a next-morning punch past 1440, a same-day punch untouched, a Shift Type time never moved, garbage in returns None |
| `TestTheNightGreen` | the regression the fix exists to avoid, both ways round |
| `TestTheLadder` | the consumer that gave up outright, and that a zero-length shift still has no ladder |

## Break tests — each failed for the right reason, then was restored

| What was broken | Result |
|---|---|
| `shift_span` stops wrapping the end | **23 of 50 failed** across the banner and engine tests |
| `_mins` stops offsetting the punch day | **2 failed**, and exactly the right two: the punch clock, and the night green |
| `shift_span` uses `<=` so a zero-length shift becomes 24 hours | **2 failed**: the zero-length test, and ALV-679's own `test_a_shift_with_no_length_is_still_held` |
| `_ladder` loses its `length <= 0` guard | **the run hung** — see below |

After each one the file was restored from the worktree and the suite re-run green.

**The fourth break test found something worth keeping.** Removing `_ladder`'s
`length <= 0` guard does not produce a wrong ladder; it **hangs**. The rung walk
never terminates on a non-positive length. So that guard is load-bearing against a
hang, not only against a silly answer, and it must stay. It is unreachable for a
negative length now — `shift_span` guarantees `end >= start` — but it still catches
the zero case.

## A real defect the tests caught in the fix itself

The first version of `_mins` used `getdate()` to read the punch's calendar date.
**`getdate` throws** on a value it cannot read — it calls `frappe.throw`, which
raises `ValidationError`, so the `except (ValueError, TypeError)` around it caught
nothing. A single malformed punch row would have stopped the banner drawing its
marks, where before the change it quietly returned `None`.

Found by `test_nothing_in_nothing_out`. Fixed by reading the date with
`date.fromisoformat`, which raises `ValueError` and is caught.

Two test expectations were also wrong and the code was right:
`MORNING_GREEN_EARLY_MINUTES` is **120**, not 30, so a morning green needs an
arrival two hours before the shift. Corrected in the tests.

## Not run, and still not proven

- `test_day_marks.py` and `test_overtime_091_db.py` both reach this code and both
  need a real site. The shared bench mounts a checkout months stale, so they run
  first in CI.
- **Whether the screen draws the right ladder.** These tests prove the numbers.
  Nobody has yet opened the portal as a night-shift employee and looked. That
  needs a person, and it is the one thing this report cannot stand in for.
