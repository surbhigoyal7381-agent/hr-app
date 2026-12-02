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

---

# ALV-519 - leave credits cover absent days first (commit 8dd016bc)

**Rule (Surbhi, 2 Dec 2026):** the month's credits are used first for every day not worked, applied for or not. Only what is left is encashed.

**Change:** `payroll_month.summarise_month`. Days to cover = approved Paid Leaves days + `total_quarters / 4`. `leave_used_for_approved = min(credits, days to cover)`, `leave_encashed = credits - used`. I kept the field name (3 readers, all in this file and the report) and changed the report column label to **"Leave used (absences and leave)"**.

**What `total_quarters` holds (read in `payroll_rules.py`):** slab quarters plus late-window quarters. A full absent day is 4 (8 on a special day). A held day is 0 (it returns before any quarter is set). An approved-leave day is 0. A half-leave day carries quarters for its OTHER half only, at most 2. So an approved day and its quarters never overlap and nothing is counted twice.

**Money (proven):** `paid_days = day_credits + leave_credits_earned` is untouched, and `earning_basic`, gross and net are built from it, not from used or encashed. `test_no_rupee_figure_moves` checks paid days, Basic, gross and net are equal across different approved-cover inputs and match their formulas. 41 existing `test_payroll_month` tests that price money still pass.

**Not changed:** the 15-day gate (absent days still do not count), agency credit tables (used stays on approved leave, encashed 0), and `approved_leave_unpaid`, which is still approved days minus credits that covered them (computed from approved leave alone).

**Readers of used/encashed:** only the Salary Components and Workings report (two columns: shows the new split). The Salary Slip hook, Daily Attendance Workings, the Leave card and payroll_reprocess do not read either field. No slip component or Additional Salary uses `leave_encashed` as money (grepped: 0 uses outside `payroll_month.py` and the report). Slip has no Leave Encashment line.

**HR-EMP-00043 shape:** class B, 30 days, 23 worked (2 a quarter short), 6 absent, 1 held, 26 quarters off = 6.5 days, 3 credits. Before: used 0, encashed 3. After: used 3, encashed 0. Paid days stay 25.5 and net stays 25.5 x the daily rate (the test asserts both; I did not have the live Basic, so the live net of 19,483.33 is not reproduced here).

**Tests:** `test_leave_cover_alv519` 9 pass. One existing assertion moved (`test_a_complete_month_end_to_end`: used 1 -> 4, encashed 3 -> 0, paid days still 26.5). Break check: `approved + quarter_days` back to `approved` made 4 of the 9 fail; restored.

---

# ALV-520 - leavers are on the salary report (commit fd284a74)

Report `_employees` now lists Active people OR anyone with `relieving_date >= from_date` (any status), AND `date_of_joining <= to_date`, still through `frappe.get_list` with the same branch/department/employee filters and the `_days_scope` check. A Left person with no relieving date is counted (`_leavers_without_date`, same scoping) and the message says how many, no names. Days after the relieving date have no Attendance row, so they are not paid; a test attaches attendance for 10 days only and asserts exactly 10 days and 10 days of Basic.

Daily Attendance Workings: no Active-only filter (takes one employee and already handles `relieving_date`). `payroll_reprocess`: reads Attendance by company and dates, no status filter. Neither needed a change.

Tests: `test_leavers_alv520` 8 pass. Break checks: Active-only filter fails 3; ignoring the joining date fails 1; removing the message fails 1. **One break did not fail:** swapping `get_list` for `get_all` still passes the branch test, because `_days_scope()` (Alvora's own HR scope) also removes the other branch's people. The scoping holds through that second layer; the test proves the behaviour, not that `get_list` alone does it.

---

# ALV-521 - the slip carries overtime (commit 73c2b7a9)

## Where each report money column lands on the slip
| Report column | On the slip |
|---|---|
| Basic earned | Frappe's Basic: base x payment_days / total_working_days. Our hook sets `payment_days = paid_days` and `total_working_days` (see ALV-518). Carried via payment days. |
| 11 AM deduction | Already inside Basic: the late-window quarters are part of `total_quarters`, which lowers each day's `day_credit`, so it is already out of `paid_days` (`summarise_month` header comment and `late_window_quarters` field). Shown on the report only to split it out. |
| Overtime pay | **Was missing.** Now the earning line "Overtime Pay" (new `ENGINE_LINES` entry). |
| Green pay | Carried: "Green Value" engine line. |
| Red deduction | Carried: "Red Value" engine line. |
| Grooming red deduction | Carried: "Grooming Red Value" engine line. |
| Incentive, Other deductions | Not engine lines on either side; the report always has 0 (`summarise_month` is never given them). Slip uses Frappe's own (Employee Incentive, Additional Salary typed by HR). |
| Gross, Net | Worked out by Frappe from the lines. Report: gross = Basic + green + overtime + incentive; net = gross - red - grooming - other. |

## Change
`payroll_slip.py`: `OVERTIME_COMPONENT = "Overtime Pay"`, one `ENGINE_LINES` entry, the same Additional Salary function, `ENGINE_REF` and savepoint. **The line is skipped while the Salary Component does not exist or is disabled** (grooming does the same). Otherwise the Additional Salary would be refused and the savepoint would undo the red, green and grooming lines too. In that case HR gets a comment on the slip saying the overtime is not on it and why.

## STOP: DTC needs a decision from Surbhi
The three existing components (Red Value, Green Value, Grooming Red Value) are **made by hand in the desk**: no patch, fixture, `after_install` or setup script in the repo creates them (grepped; only test set-up code does). The 067 notes record DTC's live structure as 13 components, Basic (formula `base`, by payment days) plus zero rows for green, incentive, red, grooming and others. **There is no Overtime Pay component or row.** I did not invent a patch. **Until someone creates a Salary Component "Overtime Pay" (type Earning, remove-if-zero on, NOT by payment days) on DTC, the code does nothing new there** and a slip with overtime carries the note. That is a DTC data change Surbhi must approve. The new test shows the line lands even when the component is not a row of the salary structure (only the Salary Component is needed); this is proven on the test site, not on DTC.

## What the slip assumes about DTC's structure (not checked on DTC)
From the 067 impact doc (read 22 Oct, not rechecked) and the test fixture: Basic is a formula `base`, "Depends on Payment Days" ticked; engine components are fixed (not by payment days). If DTC's Basic differs, slip Basic will not match the report. I cannot read DTC's live structure: **not checked**.

## Test
`test_gross_and_net_on_the_slip_equal_the_report_row`: a month with late quarters, overtime, greens, reds and grooming, slip built through the hook, each line equals the report row, Basic, Gross and Net within 2 paise (Frappe rounds each component to 2 places, the report rounds each figure). Second test: component disabled, red and green still land, overtime does not, HR note exists. Break checks: overtime entry removed fails test 1; note removed fails test 2. Not break-checked: the guard in `push_marks_to_additional_salary` on its own (the disabled-component test would catch a missing line, not a refused insert).
