# ALV-518 - the daily rate used the length of the range, not the month

Worktree `.claude/worktrees/alv-dtc-daily-rate`, branch `slice/alv-dtc-daily-rate`, built on `origin/dev` `8d84d2cb`. Not pushed. Risk tier 1 (pay).

## The bug
`payroll_slip.month_summary` set `month_days = date_diff(to, from) + 1` and `summarise_month` divided Basic by it. For 1-2 Nov a Basic of 22,000 gave 11,000 a day (should be 733.33). Day pay, the late-window cut and overtime all use that rate.

## Surbhi's decisions (2 Dec 2026)
1. The divisor is the real calendar length of the month (30 Nov, 31 Dec, 28/29 Feb).
2. A range over two months: each day at its own month's rate.

## What changed
| File | Change |
|---|---|
| `payroll_month.py` | New `days_in_month(day)`. `summarise_month` takes two optional arguments, `day_dates` and `pay_date`. Day credit, late-window quarters and overtime quarters are grouped by the days in each day's month and priced at Basic over that. Leave credits paid out take the pay month (the month `pay_date` is in). Callers that pass no dates get the old arithmetic. A range over more than one month adds one note. |
| `payroll_slip.py` | `month_summary` passes the attendance dates and `to_date`. `month_days` (period length) still feeds `credit_rows_for`, the 28-31 day gate and the "period is N days" note. Nothing else touched. |
| `payroll_reprocess.py` | The preview's money column had the same fault. It now divides each day's quarters by its own month. |
| tests | New `test_daily_rate_alv518.py` (14 tests: 10 pure, 4 on the site). Three old `test_salary_report.py` tests asserted the bug (rate = Basic / length of range) and were corrected. |

Rung of the ladder: new code in the one function that owns the sum. No new field, doctype, flag or setting.

## Cross-month choices (my decisions, say if you disagree)
- **Daily rate column:** the rate of the month the range ends in. The report's "why" column carries one sentence when a range crosses months: each day is priced at its own month's rate, and the shown rate is the end month's. Basic is not rate times paid days in that case, which is why the sentence is there.
- **Leave credits paid out:** priced at the end month's rate, and the sentence says so when any are paid.
- **Rate is by month of the attendance date**, not the month the range ends in. A range with a day in a month that has no attendance simply adds nothing for that month.

## Every caller after the change
| Caller | Effect |
|---|---|
| Salary Components and Workings report | Fixed. Rate and Basic, late-window and overtime money now per month. |
| Salary Slip validate hook (`on_salary_slip_validate`) | Uses `paid_days`, absent, held and grooming only. For a whole calendar month nothing moves. `total_working_days` now comes from `_slip_working_days`: the pay month's length for one month (same as before for a calendar month), or, for a slip over two months, the divisor that gives the engine's Basic (3 decimal places, under a rupee out on 22,000). Grooming cap is 3% of earned Basic, so it moves only if Basic moves. |
| `check_grooming_before_submit` | Same `month_summary`, same figures as the hook, so the two still agree. |
| Leave page card, `leave_rules.table_summary`, `_card` | Read `days_for_gate`, `leave_credits_earned`. Unchanged. |
| Daily Attendance Workings report | Reads quarters, no rupees. Unchanged. |
| Home cards | Grep found no use of `daily_rate` or money fields outside the two reports. |
| `payroll_reprocess.preview` | Fixed as above. `apply` calls `preview` and does not read the money for any write (only records it). |
| `summarise_month` unit callers (`test_payroll_month` etc.) | No dates passed, identical results. |

Counts: `month_summary` is called from 7 places (3 in `payroll_slip.py`, 2 in `leave_rules.py`, one each in the two reports). `summarise_month` is called once outside tests.

## What did NOT change (proven by tests)
- A whole single month: all fields and notes equal, with and without dates (`test_a_whole_month_is_identical_to_before`, two leave settings).
- Leave credits and the gate: a 26 Nov - 25 Dec (30 days) and a 26 Oct - 25 Nov (31 days) cycle still earn the 4 credits (`test_a_26th_to_25th_cycle_still_earns_its_leave_credit`). `credit_rows_for` is not edited.
- Mark rupees, grooming rupees, incentive: no code touched.

## Numbers, 1-2 Nov, Basic 22,000, two full days
| | Before | After |
|---|---|---|
| Daily rate | 11,000.00 | 733.33 |
| Basic earned (2 days) | 22,000.00 | 1,466.67 |

25 Nov - 5 Dec, one day in each month: Nov day 733.33, Dec day 709.68 (22,000 / 31).

## Seven dimensions
| | Before | After |
|---|---|---|
| Performance | one pass | one pass; one dict of at most 2-3 groups. Neutral. |
| Security | no change | no change. Neutral. |
| Reliability | wrong money for part-month ranges | right. Improves. |
| Scalability | n/a | no new queries. Neutral. |
| Maintainability | divisor named after the period | two optional arguments, one helper. Neutral to slightly worse (more arguments). |
| Data integrity | slip and report could disagree for a part month | both read the same function. Improves. |
| Compliance / privacy | none | none; no personal data added to logs or notes. Neutral. |

## Tests (own stack `dtcrate-*`, site `test_site`, image `dev-52f54cf`, run one module at a time)
| Module | Result |
|---|---|
| test_daily_rate_alv518 | 14 tests OK (10 pure, 4 on the site) |
| test_salary_report | 24 OK (before my fix to 2 old assertions and 1 other: 1 failed on the crossing month, corrected) |
| test_payroll_month | 41 OK |
| test_payroll_flags | 16 OK |
| test_typed_punch_pay_alv492 | 16 OK |
| test_grace_one_rule_alv502 | 18 OK |
| test_payroll_reprocess | 12 OK |
| test_daily_workings_alv358 | 6 + 23 OK |
| test_overtime_091_db | 23 OK |
| test_pay_slip_marks_067 | 20 OK |
| test_grooming_cap_066 | 42 OK (20 skipped, they skip the same way without my change - not checked on the old code) |
| test_leave_063_engine | 23 OK |
| test_leave_credit_rows_063 | 19 OK (5 skipped) |
| test_overtime_091 | 28 OK |
| scripts/check_app_integrity.py | OK, 1090 checks |

## Break checks (commit `ac86a217` made first, then broken and restored)
1. Slip stopped passing the dates: 2 end-to-end tests failed (two-day range, two-month range).
2. `days_in_month` ignored in the loop (divisor = period length): 4 pure tests and the same 2 end-to-end tests failed.
3. Reprocess divisor put back to 1: the preview test failed. First attempt used a `sed` that did nothing and the test still passed; redone with Python and it failed correctly.
All restored with `git checkout --`; `git status` clean.

## Known gaps
- Tests dated relative to today (last month and the month before) so they run any day. Intentional.
- Cross-month slip divisor is rounded to 3 places, so slip Basic can differ from the report by under a rupee. Acceptable simplification. Not checked on a real Payroll Entry slip.
- Reprocess preview still reads the newest salary record ever (`order_by from_date asc`, last wins); noted, not changed (separate decision).
- Grooming cap is 3% of earned Basic, so it moves whenever Basic moves (cross-month ranges only; a whole month is identical).
- Left alone as told: leavers missing from the report, mid-month raise, free reds per range, slip overtime line, holidays, overtime from last punch, evening-only held day.
- Not tested: a real Payroll Entry slip over a cross-month period. Not checked.
- The shared 7.75 GB Docker VM ran my stack beside alv516 and hrlocal; no OOM seen.
