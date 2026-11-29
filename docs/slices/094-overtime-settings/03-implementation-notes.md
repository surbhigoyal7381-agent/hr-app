---
slice: 094-overtime-settings
artifact: 03-implementation-notes (CLAUDE.md section 2, steps 3-4)
date: 2026-11-29
branch: slice-094-overtime-settings, worktree .claude/worktrees/094-overtime-settings
base: origin/dev at 3ac90381 ("ALV-495: a second emergency contact on the joiner form")
status: built and unit-tested locally. NOT committed. NOT pushed. DB tests NOT run.
review: 05-review.md - SHIP WITH FIXES. The fixes inside this slice are applied (below).
---

# Correction to an earlier claim in this file

**I wrote that an unknown band basis "falls back to the clock rather than inventing a
threshold". That is wrong as a description of the app.** `overtime_band_basis()` raises
`ValueError` out of `prepare()`, so a stored basis outside the three never reaches the
fallback; the controller also refuses to save one. The fallback branch is a seatbelt on
the function for a direct caller, nothing in the app depends on it, and the test that
pins it now says exactly that instead of claiming the reports rely on it.

# What was built

Three settings on `Alvoraa Payroll Rule Set`, each defaulting to exactly what
slice 091 does today, because 091 is live on `main`.

| Setting | Field | Default | What it does |
|---|---|---|---|
| Band basis | `overtime_band_basis` (Select) | `Clock time` | which column of the band table is the threshold |
| Green rule | `overtime_green_rule` (Select) | `Stack` | whether overtime is paid on top of the night green or instead of it |
| Eligibility | `overtime_eligibility_field` (Data) | empty | names an Employee field; a blank value there means NOT eligible |

Two new columns on `Alvoraa Overtime Band`: `after_shift_minutes` (Int) and
`percent_of_shift` (Float). `last_punch_at` is no longer `reqd` at field level -
the controller now asks for whichever column the chosen basis reads. All three
columns carry a `depends_on` on `parent.overtime_band_basis` so the grid shows
only the one in use. **That `depends_on` is inferred from Frappe's documented
child-table behaviour and has NOT been seen on a screen this session.** If it
does not fire, the only consequence is three visible columns instead of one.

## Files changed

| File | Change |
|---|---|
| `payroll_rules.py` | three basis constants; new `overtime_band_edges()`; `overtime_quarters_for()` takes `basis` and `shift_minutes`; `evaluate_day()` takes `overtime_band_basis`, `overtime_eligible`, `overtime_replaces_night_green`; the greens/overtime block reordered |
| `payroll_rules_apply.py` | `overtime_band_basis()` reader; `overtime_bands()` now basis-aware; three new ctx keys; `overtime_eligible` and `overtime_replaces_night_green` in `_employee_flags()`; `judge()` passes the basis |
| `alvoraa_payroll_rule_set.json` | three fields, placed in the existing Overtime section |
| `alvoraa_overtime_band.json` | two fields; `last_punch_at` no longer `reqd`; `depends_on` on three columns |
| `alvoraa_payroll_rule_set.py` | `_check_overtime_bands()` validates the basis and the right column per basis |
| `tests/test_overtime_settings_094.py` | new, 23 tests, no database |
| `tests/test_overtime_settings_094_db.py` | new, 20 tests, needs a site |

**Neither report was changed.** Both already carry `overtime_quarters` and
`overtime_earning`, and the daily report's Remarks column is built from the day's
reasons - so both new explanations reach HR with no code change. A DB test asserts
that for the Replace case rather than assuming it.

## The one reordering worth reviewing

The night green used to be awarded before overtime was worked out. Under Replace
the green has to know whether overtime applies, so overtime is now computed into a
local variable FIRST, the green is settled, and only then is `v.overtime_quarters`
written and its reason appended. A test pins the reason order (morning green,
night green, overtime) so the reordering cannot quietly change what a payslip
question reads like.

## Fixed after the architect review

| Finding | Fix |
|---|---|
| Neither DocType JSON bumped `modified`, so `bench migrate` could skip the files and the slice would silently do nothing on the site | both bumped to `2026-11-29 12:00:00` |
| The basis was called "Hours after shift end" while the column takes MINUTES - typing 2 for "two hours" would have paid everyone who stayed one hour | the option is now **"Minutes after shift end"**. Nothing is stored anywhere yet, so the rename costs nothing |
| A row below the one-hour gate could be saved as a line that can never pay | refused, naming the gate and giving the right figure ("two and a half hours is 150") |
| `assertEqual(order, sorted(order))` could not fail - `enumerate` is always ascending | replaced by the assertion that was already doing the work |
| The gate test used a row the controller now refuses | uses 60, the smallest it allows, which lands exactly on the gate |

Two further breaks were run after these fixes - the overtime reason appended before the
green was settled, and the gate moved to 30 minutes - each failing the right tests, with
`payroll_rules.py` confirmed byte-identical afterwards.

## Two behaviours worth Surbhi's eye

1. **A typo in the eligibility field name pays nobody.** A field the tenant never
   created reads as blank, and blank means no. That is the fail-safe direction for
   new money, and the day's reasons say "not marked eligible for overtime" rather
   than going silent. Asserted in both test files.
2. **Naming no field at all still means everybody.** There is no tick to be blank,
   so a tenant who set up bands and nothing else behaves exactly as today. Without
   this, shipping would stop overtime for any tenant mid-flight.

## Non-functional, re-checked against the code written

| Dimension | Verdict | Evidence |
|---|---|---|
| Performance | neutral | `overtime_band_edges` is a list comprehension over at most a handful of rows, inside a loop that already runs per employee-day. One extra Employee field joins the single `get_value` already made in `_employee_flags` - no new query |
| Security | neutral | no new endpoint, no new whitelist, no permission change. The rule set is System Manager only and stays so |
| Reliability | degrades slightly | three new settings. Every default reproduces 091, proven by `TheDefaultsRepeatSlice091` and by 115 pre-existing tests passing unchanged. An unknown basis falls back to the clock rather than inventing a threshold, and is refused at save |
| Scalability | neutral | no new documents, no new rows per day, no new query |
| Maintainability | degrades | `overtime_quarters_for` gained two arguments and a helper. Smaller than the first draft: dropping "whichever is larger" kept all money arithmetic out of `judge`, and dropping the fixed amount kept `payroll_month` untouched |
| Data integrity | neutral | nothing stored twice; the money is still derived at month level from `overtime_quarters` |
| Compliance / privacy | neutral | no new personal data. Counsel's position on band schemes is recorded in 091 and overruled by Surbhi; not re-opened here |

## Test results

**Run, and proven able to fail:**

- `test_overtime_settings_094` - 23 tests, pass.
- `test_overtime_091` + `test_payroll_rules` - 115 pre-existing tests, pass unchanged.
- Four deliberate breaks, each failing the right tests and then restored
  (`payroll_rules.py` confirmed byte-identical afterwards):
  default Replace instead of Stack -> 3 failures; default not-eligible -> 12;
  basis ignored -> 3; Replace wiping every green -> 1.
- `scripts/check_app_integrity.py` - 1081 checks, OK. Nine other CI check scripts
  pass. `check_scope_traps.py` fails identically on a pristine `origin/dev` tree,
  so it is pre-existing and not from this change.

**Written but NOT RUN:** `test_overtime_settings_094_db` (20 tests). `hrlocal-bench`
bind-mounts the shared checkout, which is 373 commits behind this branch, so it
would test the wrong code. Four other sessions' Docker stacks were up on a 7.75 GB
VM, and a fifth risks OOM-killing their work (`docker-vm-7gb-oom-trap`). These need
either a stack of this branch's own or a CI run.
