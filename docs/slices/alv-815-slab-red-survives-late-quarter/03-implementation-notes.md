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

No effective date, no new field, no migrate. The change applies to every day, November included,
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

## Not changed, and now out of date

The help text of the `late_quarter_after_minutes` field on Alvoraa Payroll Rule Set
(`alvoraa_payroll_rule_set.json`, line 128) still says "Later: at least a quarter of a day and no
red." Changing it needs a migrate, which was ruled out for this change. Suggested text: "Later: at
least a quarter of a day. Being late adds no red of its own." For Surbhi to decide.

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
