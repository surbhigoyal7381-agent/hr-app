# Slice 094 — test report

**Run on 29 November 2026.** Branch `slice-094-overtime-settings`, rebased onto
`origin/dev` at `e1b07c69` with no conflicts. Own stack `alv094-bench` /
`alv094-db` / `alv094-redis`, own site `test_site` built from scratch
(frappe, erpnext, hrms, alvoraa_portal), so the run contends with no other
session. The shared bench `hrlocal-bench` was **not** used: it runs the shared
checkout, which was 415 commits behind and holds another session's unsaved work.

## What ran

| Module | Tests | Result |
|---|---|---|
| `test_overtime_settings_094` (no database) | 23 | **OK** |
| `test_overtime_settings_094_db` (real site) | 21 | **OK**, 17.1 s |

The 21 database tests had never been run before today. This is their first run.

## Proof they can fail

Four mechanisms were broken one at a time, the suite re-run, and the file
restored from git. Each break failed the tests that own that mechanism and no
others.

| Break | Tests that failed | Right reason? |
|---|---|---|
| `overtime_band_basis()` forced to `Clock time`, ignoring the setting | 5 errors: `each_basis_reads_its_own_column`, `the_rows_may_be_typed_in_any_order_under_every_basis`, `minutes_below_the_one_hour_gate_are_refused`, `the_after_shift_basis_pays_the_same_evening_on_this_shift`, `the_percent_basis_pays_the_same_evening_on_this_shift` | Yes. Under the clock basis the controller requires the clock column, so a rule set carrying only `after_shift_minutes` is refused at `doc.insert()` |
| `overtime_replaces_night` forced to false | 3: `replace_night_green_reaches_the_context`, `replace_night_green_drops_the_green_and_says_so`, `the_daily_report_remark_carries_the_reason_hr_needs` | Yes — the green is kept and the explanation HR reads never appears |
| `overtime_eligible` forced to true for everybody | 3: `a_blank_value_on_the_employee_means_no`, `a_field_the_tenant_never_created_pays_nobody`, `an_employee_not_marked_eligible_earns_nothing_and_keeps_the_green` | Yes |
| The 60-minute floor on the minutes column removed | 1: `minutes_below_the_one_hour_gate_are_refused` — `ValidationError not raised : 1` | Yes. A row of 1 minute saved silently, which is the label/unit trap the floor exists to stop |

`a_basis_that_is_not_one_of_the_three_is_refused` survived break 1, correctly:
it pins the **controller's** refusal, not the `ValueError` inside
`overtime_band_basis()`, which production cannot reach.

## Not covered

- No browser has driven the new settings on a screen. The three fields are
  ordinary Select and Data fields in an existing section, so there is no new
  client code, but nobody has typed into them.
- The November re-run risk is untested: DTC has `alvoraa_hold_odd_punch_days`
  on, 321 November days have an odd punch count and only 3 are held today, so
  re-processing November would newly hold days. That is a data question, not a
  code question, and must be tried on a copy of DTC's data first.
