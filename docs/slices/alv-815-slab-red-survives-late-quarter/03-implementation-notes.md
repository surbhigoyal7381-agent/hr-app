# ALV-815: implementation notes

25 Dec 2026. Risk tier 1 (changes pay). Branch `slice/alv-815-slab-red-survives`, built from
`origin/dev` `f8ad2925`. Local only: not pushed, no deploy command, nothing written to dev or
production.

## The rule now

Same shift, 10:30 AM to 8:30 PM.

1. **Ravi** (made up) scans in at 11:01 and out at 20:30: 94.8%. The band takes no quarter.
   Result: 1 quarter, no red. Same as before.
2. **Meena** (made up) scans in at 13:55 and out at 22:10: 65.8%. The band takes its own quarter and has a red.
   Result: 1 quarter and 1 red. Before: 1 quarter, no red.

| Who | Before | After |
|---|---|---|
| Over 30 min late, band takes no quarter | quarter, no red | same |
| Over 30 min late, band takes quarters and has a red | no red | 1 red |
| 7 to 30 min late, on time, two-red rule | unchanged | unchanged |

## Decision on past days

No effective date, no new field, no data patch. The change applies to every day, November included,
wherever a day is judged live (salary report, daily workings report). Surbhi, 25 Dec: November
salaries were not produced by this system. The coordinator counted 0 Salary Slips on live DTC
(not re-checked by me). This replaces the recommendation in section 4 of the impact analysis.

**Stored records do not change by themselves.** The employee's month screen reads the stored red
count. The affected days need a reprocess after release, or screen and report will differ. That is
a production write and needs Surbhi's word. The preview shows Rs 0 for this change, because its
money counts quarters only: read the red columns.

## What changed

All paths under `alvoraa_portal/alvoraa_portal/`. Ladder rung: change existing code.

| File | Change |
|---|---|
| `payroll_rules.py` | `charge_for()`: a late quarter keeps the band's red if the band charged quarters. The "No red" line shows only where no red is left. New wording for the arrival line. Docstrings and comments. |
| `day_marks.py` | `_ladder()` takes the red from `charge_for`. |
| `public/js/ess/portal.js` | One sentence on the Your day card. |
| `tests/test_shift_hours_alv326.py` | 5 new tests named ALV-815. |
| `tests/test_day_marks.py` | 1 new test. 1 old assertion changed: at 40 minutes late it expected no red window anywhere. Surbhi has revised that rule; 65-68% now shows its window. |

The asset version needs no edit: it is the modified time of `assets.json` (`get_build_version`),
so a build at deploy changes it.

## Non-functional, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | one condition, no new query |
| Security | neutral | no new endpoint, permission or input |
| Reliability | neutral | arithmetic only |
| Scalability | neutral | same work per day |
| Maintainability | improves slightly | the card takes its red from the engine for this case |
| Data integrity | degrades until reprocessed | stored red count differs from the live one on affected days |
| Compliance and privacy | privacy neutral; compliance degrades | adds a red on past days where the screen said "no red". A question for counsel |

## Tests

Run on a stack of my own (`a815-*`, image `dev-52f54cf`, MariaDB 10.11.20, site `test_site`),
mounting this worktree. `hrlocal-bench` mounts the shared checkout, so it could not test this branch.

| Module | Result |
|---|---|
| `test_day_marks` | 52 + 2 OK |
| `test_shift_hours_alv326` | 34 OK |
| `test_payroll_rules`, `test_overtime_091`, `test_overtime_091_db`, `test_leave_063_engine` | 87, 28, 23, 23 OK |
| `test_payroll_flags`, `test_grace_independent_alv502`, `test_grace_one_rule_alv502` | 16, 10, 18 OK |
| `test_longest_break_alv768` (+ `_qa`) | 17 + 6, 23 OK |
| `test_night_banner_alv690`, `test_night_shift_length_alv679`, `test_org_label_469` | 19, 31, 24 OK |
| `scripts/run_dom_tests.js` (on the Mac) | 82 run, 0 failed |

Not run: the full app suite, and no screen was traced in a browser.

### Each new test was made to fail

| Line broken | Test that failed | Message |
|---|---|---|
| dropped `and band_quarters > 0` in `charge_for` | `band_with_no_quarters_keeps_no_red`, `two_red_rule` | `(1, 1) != (1, 0)` |
| late quarter returns 0 reds (old line) | `band_with_quarters_keeps_its_red`, `two_red_rule` | `(1, 0) != (1, 1)` |
| arrival red returns 0 | `arrival_red_is_unchanged` | `(0, 0) != (0, 1)` |
| no-late day: red only without quarters | `day_with_no_late_quarter_is_unchanged` | `(1, 0) != (1, 1)` |
| two-red block loses `late != "quarter"` | `two_red_rule` | `(1, 2) != (1, 0)` |
| old condition on the "No red" line | `band_with_quarters_keeps_its_red` | `'No red:' unexpectedly found` |
| old arrival sentence | `band_with_no_quarters_keeps_no_red` | `'Being late adds no red of its own.' not found` |
| card: old `late != "quarter"` line | `card_shows_a_red_exactly_where...`, `forty_minutes_late...` | `False is not true : 11:01:00`; `(None, None) != (...)` |
| card: `raises_red = bool(r.raises_red)` | `card_shows_no_red_on_a_band_with_no_quarters` | `[(1, '20:01'), (2, None)] != [(1, None), (2, None)]` |

The last break was not caught at first. With the 12-row table, 90-98.9% and 65-68% share one card
step and the lower window hides the upper one. A test with a three-row table was added.

## Review fixes, 25 Dec (approved by Surbhi)

| Finding | What changed | Why |
|---|---|---|
| Help text was false | `alvoraa_payroll_rule_set.json`, field **Late Minutes Before A Quarter**: rewritten, `modified` bumped | HR reads it to answer staff. The deploy runs migrate, which picks it up (same pattern as `99cfc7eb`). This replaces the earlier "left for Surbhi" note |
| No reason for the new red | `payroll_rules.py`: "1 red: it is for the missing time the slab charged for, not for arriving late." Not added for staff who earn no marks. The two-red block is untouched | The person must be able to read what the red is for |
| Special day not pinned | Test: doubled day gives 2 quarters, 1 red | Doubling must never multiply the red |
| Hidden upper red window | Said in the `_ladder` docstring; long line rewrapped. Not built | No tenant has such a table (per the review; not re-checked) |
| Card test did not check where a window ends | One line: the engine must give the red at `red_to` | Catches a window that runs too long. It does not check the minute after, so a window that ends too early can still pass that test |

Re-run on a fresh stack of my own (same image and versions), all passing: `test_shift_hours_alv326` 35, `test_payroll_rules` 87,
`test_day_marks` 52 (3 skipped: they need a company with no rule set) + 2, `test_attendance_waiver_188` 59 + 3,
`_188_qa` 38, `_188_r5` 6, `_188_screen` 28, `test_payroll_reprocess` 12, `test_payroll_flags` 16,
`test_overtime_091` 28, `_091_db` 23, `test_leave_063_engine` 23, `test_grace_independent_alv502` 10,
`test_grace_one_rule_alv502` 18, `test_longest_break_alv768` 17 + 6, `_qa` 23. App integrity: 1375 checks OK.
Not run: the full suite, waive-off `r2` to `r4`, the night shift and org label modules, the DOM tests (no JavaScript
changed this round), and no screen in a browser.

Break proofs, each restored afterwards:

| Line broken | Failure seen |
|---|---|
| new sentence emptied | `'1 red: it is for the missing time...' not found` |
| `and earns_marks` removed | sentence `unexpectedly found` (no-marks day) |
| `elif` made `if` | sentence `unexpectedly found` (11:01, no-quarter band) |
| doubling also multiplies reds | `(2, 2) != (2, 1)` |
| `red_to` one minute late | `0 != 1 : ('11:01:00', ... 'red_to': '17:49')` (other card tests fail too) |

Migrate check: the old JSON was loaded into a site, then the new file imported without force (the step migrate
uses). It was imported and the description changed. A whole `bench migrate` was not run.
