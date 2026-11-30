---
slice: 094-overtime-settings
artifact: 05-review (CLAUDE.md section 2, step 5 - senior architect review)
reviewer: hrms-technofunctional-reviewer
date: 2026-11-29
risk tier: 1 (pay)
where I looked: worktree /Users/mac/hr-app/.claude/worktrees/094-overtime-settings,
  branch slice-094-overtime-settings, base origin/dev at 3ac90381. Nothing committed,
  so `git diff` plus the two untracked test files are the whole change. I read nothing
  from the shared checkout /Users/mac/hr-app. No bench, no site, no container started.
---

# Verdict: SHIP WITH FIXES

The defaults really do reproduce slice 091, and I proved that myself rather than taking
it from the notes. Two fixes should land before this goes to dev (M2, M3), and two
things need Surbhi's word rather than code (M1, M4). Nothing here is a P0 or P1: no new
endpoint, no permission change, no personal data, no cross-tenant path, and no default
that moves pay on a rule set nobody has touched.

**What I ran, myself, in this worktree:**

| Command | Result |
|---|---|
| `python3 -m unittest alvoraa_portal.tests.test_overtime_settings_094` | 23 tests, OK |
| `python3 -m unittest ...test_payroll_rules ...test_overtime_091` | 115 tests, OK |
| three forced-wrong defaults (runtime, no source edit) | 5 / 26 / 23 failures - see Q1 |
| `python3 scripts/check_app_integrity.py` | 1081 checks, OK |
| `python3 scripts/check_scope_traps.py` | FAIL, in `hrms/.../employee_ctc_break_up.py` - a file this slice does not touch, so the notes' "pre-existing" claim is confirmed by the filename |

**Not run:** `test_overtime_settings_094_db.py` (20 tests). I did not start a stack, per
the brief. See M3.

**Process note, before the findings.** The slice folder holds two documents: the
strategy and the implementation notes. There is no product brief, no UX artifact, no
security and privacy requirements, no functional spec with numbered ACs, no test report
and no devops inputs. For a change that sets pay that is a thinner gate set than
`change-process.md` asks for. The impact analysis is present, inside the strategy
(section 4), so step 1 is satisfied in substance - I have checked it against the code
below. The AC table is therefore built from the strategy's C1-C3 and Surbhi's decision
table, not from a spec. **The slice is unreviewable on the compliance axis**: no
compliance sub-analysis was written, and I will not improvise one.

---

## Findings, worst first

### M1 - Major, P2. "Replace night green" can pay LESS for staying longer

**Nobody has shown Surbhi this number.** It follows from her 29 Nov decisions, so it may
well be fine - but it should be accepted knowingly, not discovered on a payslip.

*Inputs / state.* A company sets `overtime_green_rule = Replace night green`. DTC's band
table pays 1 quarter at 23:00. An employee on Basic Rs 15,000 in a 30-day month, mark
rate Rs 200, shift ending 20:30.

*What happens.* `payroll_month.py:261` pays a green as `greens * mark_rate` = Rs 200.
`payroll_month.py:252` pays overtime as `overtime_quarters / 4 * daily_rate`, and the
daily rate is 15000/30 = Rs 500, so one quarter is Rs 125.

- Leaves 22:00 - night green, no band reached: **+Rs 200**.
- Leaves 23:00 - band 1 reached, so under Replace the green is dropped: **+Rs 125**.

*Why that is wrong.* Staying one hour longer costs the employee Rs 75. It is exactly the
non-monotonic cliff the rule set's own save guard exists to prevent inside the band
table ("staying later would pay less",
`alvoraa_payroll_rule_set.py:379`), now reappearing across the green/overtime boundary
where no guard can see it. The strategy dropped "whichever is larger" because `judge`
holds no rates - that reasoning is sound, and this is its price.

*Smallest fix.* No code. Either (a) Surbhi accepts it in writing, and one sentence goes
into the `overtime_green_rule` description - "on a low daily rate a quarter can be worth
less than a green mark" - or (b) the first band's quarters are set high enough that the
cliff cannot occur at that company's rates, which is a configuration answer, not a code
one. **Do not build "whichever is larger" on the strength of this finding.**
Labelled: arithmetic proven from the two named lines; the Rs 100/200 mark rate is from
project memory, and I did not read DTC's own `mark_rates` or any Basic this session.

### M2 - Major, P2. Neither DocType JSON bumps `modified`, so `bench migrate` may not sync the new fields

*Inputs / state.* `alvoraa_overtime_band.json:65` still reads
`"modified": "2026-11-24 12:00:00.000000"` - the same value as its `creation`.
`alvoraa_payroll_rule_set.json:318` still reads `"2026-11-25 10:00:00.000000"`. The diff
changes no `modified` line (`git diff -U0 -- '*.json' | grep -c modified` → 0).

*What happens.* Frappe's DocType import compares the file against what the database
already holds before re-importing. If the timestamp is what governs on this version,
`bench migrate` skips both files: the three settings never appear on the rule set form,
the two band columns are never created, and the slice silently does nothing on the site
it was built for. No money moves and nothing errors - which is why it would not be
noticed.

*Evidence this is the house convention.* Of the last six commits that touched
`alvoraa_payroll_rule_set.json`, five bumped `modified` (`cb7357fd`, `febd98d3`,
`c79510d5`, `7e663d7f`, `8c008290`). The one that did not is `ea3162d6` (ALV-478), which
added `overtime_next_band_percent` - a field nobody has ever set on any tenant, so a
skipped sync there would have left no trace either. That is a reason to treat the
exception as unproven, not as a precedent.

*Not checked.* Whether this Frappe version keys the decision on the timestamp or on a
content hash. Frappe is not vendored in this worktree and I started no bench. Bumping
both to `2026-11-29 ...` is one line each and is correct either way, so the cheapest
route is to stop having the question.

### M3 - Major, P2. The wiring half of the safety case rests on 20 tests that have never run

*State.* `test_overtime_settings_094.py` covers `evaluate_day` and the pure arithmetic -
I ran it. Everything between the saved rule set and `judge` is covered **only** by
`test_overtime_settings_094_db.py`: `overtime_band_basis()`, the basis-aware
`overtime_bands()`, the three new ctx keys, `_employee_flags`'s blank-means-no, the
controller's per-basis column checks, and the daily report's Remarks. That is precisely
the layer where a blank value could silently change pay on a live tenant, and it has
never executed.

*What I did instead, and what it is worth.* I read the file against its helpers and
found no static breakage: `_rule_set(**overrides)` in `test_payroll_flags.py:58` takes
arbitrary kwargs and calls `doc.insert()`, so the seven `assertRaises(ValidationError)`
tests will really reach `validate`; `night_green_for_everyone` exists
(`alvoraa_payroll_rule_set.json:271`); `daily._day(d, emp, att, ctx, holidays, fines)`
matches the six arguments passed
(`daily_attendance_workings.py:100`); and `row["overtime"]`, `row["green"]`,
`row["remarks"]` are all set (lines 165, 169, 175), with `green` becoming `None` at 0 as
the test expects. **A static read is not a run.** Treat the 20 tests as unverified until
CI or a branch stack reports them.

### M4 - Major, P2. Overtime eligibility is read as it is today, not as it was on the day being judged

*Inputs / state.* A company names an Employee field in `overtime_eligibility_field`. A
month is reprocessed later (`payroll_reprocess.py:116,201`, or any report, which calls
`judge` live).

*What happens.* `_employee_flags` reads the field through `raw()`, which reads the
Employee record **now** (`payroll_rules_apply.py:308-310, 389`). So if HR ticks somebody
in December, re-running October pays them October overtime. Untick, and October's
overtime disappears. Nothing stores which value was used.

*Why that is wrong.* The night green had this exact fault and it was deliberately fixed:
`_green_on` (`payroll_rules_apply.py:398-419`) reads a dated grant, and the comment at
line 312-316 spells out why - *"Without this, re-running October in December would apply
December's eligibility to October."* Overtime now carries the fault the green was cured
of, on money that can be larger than a green.

*Smallest fix.* Not code, yet. This is a decision: accept it in writing (reasonable
while nobody is paid overtime), and say it in the field description. If Surbhi wants it
dated later, the mechanism already exists - `green_windows` in ctx - and should be
reused rather than reinvented. **Do not build a dated grant on spec**; she did not ask
for one and the slice is right to be small.

### m1 - Minor, P3. The band grid has never been opened on a screen, and two things on it look wrong on paper

*State.* Five fields in `alvoraa_overtime_band.json` now carry `in_list_view: 1` with
`"columns": 3` each - 15 column units. Frappe's editable grid works to a budget of about
10 and drops the overflow, so at least one threshold column is likely to be missing from
the grid. Separately, the three `depends_on` expressions use a `parent.` prefix that
appears in **one** JSON file in this whole repository - the new one
(`grep -rl '"depends_on": "eval:[^"]*parent\.' --include=*.json .` → that file alone).
There is no precedent here to say it fires.

*Why it matters.* If the wrong column shows, HR fills the wrong column, the controller
refuses the save, and the refusal names a column they cannot see. On an admin-only form
that is friction, not money - hence P3, not higher.

*Smallest fix.* One look at the form, which needs a site. Failing that, drop
`in_list_view` from `after_shift_minutes` and `percent_of_shift` (they stay editable in
the expanded row) so the grid cannot overflow whatever `depends_on` does.
Labelled: the 15 units are proven by reading the JSON; the 10-unit grid budget and the
`parent.` behaviour are **inferred** from Frappe's documented behaviour, not read in
frappe source this session.

### m2 - Minor, P3. The basis is called "Hours after shift end" and the column takes minutes

*Inputs / state.* HR picks `Hours after shift end` and types `2` in a column they read
as "two hours".

*What happens.* The label is "Minutes After Shift End" and the description says 150
minutes, so the column is clear - but the basis name is not, and validation only asks
for `> 0` (`alvoraa_payroll_rule_set.py:357`). A value of 2 makes the band edge
shift_end + 2 minutes, which the 60-minute floor turns into "1 quarter for staying one
hour", for everybody, every day, with no refusal anywhere.

*Smallest fix.* Two cheap ones, both one line. Rename the option to **"Minutes after
shift end"** (nothing is stored anywhere yet, so renaming costs nothing - it is a string
in the JSON options and `OVERTIME_BASIS_AFTER_SHIFT`), and refuse a value below
`OVERTIME_AFTER_SHIFT_MINUTES` (60), because nothing under it can ever mean what it says.

### m3 - Minor, P3. The 60-minute floor breaks the "same effort, same money" promise at the bottom end

`overtime_band_edges`'s docstring (`payroll_rules.py:472-481`) says the two new bases
"pay the same money for the same extra effort". That is true above the floor only. 25%
of a 4-hour shift is 60 minutes, so a part-timer reaches band 1 after exactly one hour,
while the 10-hour shift needs 150 minutes - for the same 1 quarter. The behaviour is
correct and tested (`test_the_sixty_minute_gate_holds_under_every_basis`); the sentence
in the docstring and the field description is what overclaims. Worth a clause, because
HR will be asked about it by the first part-timer who notices.

### m4 - Minor, P3. The notes' "an unknown basis falls back to the clock" is not what production does

The implementation notes say *"An unknown basis falls back to the clock rather than
inventing a threshold, and is refused at save."* Both halves exist, but not on the same
path. `overtime_band_basis()` **raises `ValueError`** for an off-list value
(`payroll_rules_apply.py:127`), and it is called from `prepare()` (line 259) - so a
corrupt value makes every payroll run and both reports for that company fail with a bare
`ValueError`, not a plain-words message. The fallback inside `overtime_band_edges` is
unreachable through `prepare`. Consequently `test_an_unknown_basis_falls_back_to_the_clock`
is testing a branch production cannot reach, and its docstring - *"called from the
reports too"* - is wrong, because the reports go through `prepare`. The behaviour is
defensible (it matches `overtime_next_band_percent`, which is pre-existing); the claim
is what needs correcting. Where the brief and the source disagree, the source wins.

### m5 - Minor, P4. A NULL `last_punch_at` is now storable, and `overtime_bands()` would crash on it

Removing `reqd: 1` is right - with the two new bases a mandatory clock time would make
the form unsavable, and the controller still refuses a blank time under the clock basis
(`alvoraa_payroll_rule_set.py:371-373`), which `test_the_column_the_basis_needs_is_required`
pins. So **existing rows cannot be left unvalidated by this change**: removing `reqd`
only loosens, and the server-side check covers the same ground.

The new hole is narrow. Rows saved under `Hours after shift end` legitimately hold
`last_punch_at = NULL`. If the basis were later changed to `Clock time` **without
`validate` running** - `frappe.db.set_value`, a patch, a direct edit - then
`overtime_bands()` does `_minutes(None)` → `None`, and `sorted()` over a mix of `None`
and ints raises `TypeError` for that company's whole payroll. Nothing in the repo writes
that field that way today (grep: the only writers are the form and the readers listed
above), so this is defensive, P4.

### Nits (P4)

- `test_the_reasons_still_read_in_clock_order`: `assertEqual(order, sorted(order))`
  **cannot fail** - `order` is built by a comprehension over `enumerate`, so it is always
  ascending. The second assertion does all the work, and it did fail under all three of
  my forced breaks, so the test as a whole is sound. Delete the first line.
- `overtime_eligibility_field` is not stripped in `_normalise()` beside `grade_field` and
  `late_window_employee_field` (`alvoraa_payroll_rule_set.py:76-77`). Both readers strip,
  so nothing breaks; it is an inconsistency, not a defect.
- `ctx.get("overtime_field")` and `ctx.get("overtime_replaces_night")` use `.get` where
  every neighbour uses `ctx[...]`. Every ctx comes from `prepare`, so the defensiveness
  guards nothing and hides a real KeyError if a key is ever dropped.
- `int(round(float(v)))` in the after-shift branch: `v` is already an Int from a `cint`'d
  field.
- `round()` is banker's rounding, so 25% of a 450-minute shift is 112, not 113 - one
  minute in the employee's favour. Deterministic, and worth knowing if anyone audits a
  single punch.
- Three different conventions now read an Employee flag in one function: `bool(...)` for
  the late window, word sets for the green, `NOT_ELIGIBLE_WORDS` for overtime. A later
  reader will assume overtime follows the green.

---

## The seven questions in the brief

**Q1 - does an untouched rule set behave exactly as today?** Yes at the engine level,
proven three ways. (a) The 23 new and 115 pre-existing tests pass under me, unchanged.
(b) I forced each default to the wrong value at runtime without editing any source -
`evaluate_day.__kwdefaults__` - and the suite failed loudly every time: Replace as the
default → 5 failures, not-eligible as the default → 26, percent-of-shift as the default
→ 23, including slice 091's own `TheBandEdges`, `TheMonthMoney` and `TheNextBandPercent`.
The defaults are load-bearing and guarded. (c) `overtime_bands()`'s branch is the answer
to your specific worry: for the clock basis `overtime_band_edges` returns
`[(v, q) for v, q in sorted(bands)]`, which is what 091's `ordered = sorted(bands)` did,
and the reader's clock branch is the untouched `_minutes(row.last_punch_at) + 1440·next_day`.
On the reader side blank → `Clock time`, blank → Stack, no field named → everybody: I
traced each by reading, and the only tests that exercise it are the ones that have never
run (M3). The single default that can change pay is eligibility, and only once a tenant
names a field - which is Surbhi's decision and is asserted in both test files.

**Q2 - the reordering.** Clean. Between the overtime computation and
`v.overtime_quarters = overtime`, the only writes are `v.greens` and `v.reasons`, there
is no `return v`, and nothing reads `v.overtime_quarters`. Reason order is unchanged -
morning green, night green, overtime - and pinned by a test. `typed_out` is still handled
first inside the night-green branch, and still suppresses overtime. Everything that used
to return before the overtime block still does: a shift with no length, an approved
leave, a one-punch or odd-punch day with no confirmation, a missing slab row, no punches
and not marked absent, `earns_marks=False`, and `first_in is None or last_out is None`
(`payroll_rules.py:940-941`) - which is also why the new `last_out >= shift_end + 60`
comparison in the "No overtime" line cannot meet a `None` and raise a `TypeError`. I
checked that specifically. `half_day_leave` still returns through `_judge_other_half`,
which pays no overtime, exactly as before. One behaviour change beyond the settings:
`v.overtime_quarters` is now assigned on the typed-out path too, as 0 - the dataclass
default is already 0, so nothing differs.

**Q3 - does the "later row must earn more" guard still hold?** Your claim holds, with one
caveat. Clock is the identity. After-shift is `shift_end + v`, strictly increasing in
`v`. Percent is `shift_end + round(shift_minutes·v/100)`, non-decreasing because
`shift_minutes >= 1` is guaranteed - a shift of zero or negative length is held and
returns at `payroll_rules.py:705-711`, before any band is read. So checking the order of
the row values is enough, and `test_a_bigger_number_is_always_a_later_time_under_every_basis`
exercises it over four shift lengths. **Caveat:** rounding can land two different
percents on the same minute (25.0% and 25.5% of a 60-minute shift are both +15). The
save guard still refuses equal *values*, so it does not fire; at judge time `reached[-1]`
picks the last of the tied rows, which is the higher-paying one, so the result is
deterministic and in the employee's favour. The guard also only proves order *within the
current basis* - but switching basis forces the new column to be filled, so a switch
cannot quietly reorder a table unless all three columns were filled, in which case
validate re-checks the order it will actually use.

**Q4 - `day_credit` and `paid_days`.** Proven unmoved. `total_quarters` is a property,
`slab_quarters + extra_quarters` (`payroll_rules.py:340-342`); `overtime_quarters` is a
separate field read by neither it nor `day_credit`; `paid_days = day_credits +
leave_credits_earned` (`payroll_month.py:244`). The diff adds nothing above the greens
block, so no slab or window quarter can change, and 091's
`OvertimeIsEarnedNotLost.test_a_day_that_lost_a_quarter_and_earned_two_is_worth_one_and_a_quarter`
still passes under me.

**Q5 - the eligibility read.** Right answer for every type I can construct. A Check
reads 0/1; `values.get(f) or ""` turns 0, `0.0`, `Decimal("0.00")` and `None` all into
`""`, which is in `NOT_ELIGIBLE_WORDS`; a Link or Data with any real value lowercases to
something outside the set. **The gap is the other direction:** any text that is not one
of the six words means **eligible**, so a Data field holding "N/A", "pending" or "TBD",
or a Date field, all pay. One more clause in the description would cover it. The
never-created-field case reading as not-eligible is acceptable, not a trap, for two
reasons I checked: it fails toward not paying new money, and the day's reasons say why
rather than going silent.

**One thing worth saying out loud, because it is a win and it came free.**
`rule_set_fields()` (`employee_field_rights.py:195-203`) collects every rule-set setting
whose fieldname **ends in `_field`** and locks the Employee field it names to permlevel
2 on every rule set save. `overtime_eligibility_field` ends in `_field`, so the moment a
company names a field, only HR can tick it, and
`refuse_own_locked_change` stops an HR person ticking their own record. Nobody can grant
themselves overtime. That is the single most important security question this slice
raises and it is answered, by a naming convention, with no new code. Proven by reading;
not exercised by a test in this slice.

**Q6 - can the new tests pass for the wrong reason?** One half-assertion cannot fail and
one test's rationale is wrong - both written up above (Nits, m4). Everything else earns
its place: the three forced breaks produced the right failures, the typed-time test uses
a real odd-punch-plus-confirmation path rather than setting a flag, and
`test_nothing_is_said_on_a_day_that_would_have_earned_nothing_anyway` is the kind of
negative case that usually goes missing. The DB file is unverified (M3).

**Q7 - over-engineering.** Nothing to delete. I argued each one down and each survived:

| Thing | Verdict |
|---|---|
| `overtime_band_edges` as its own function | **Keep.** It is the unit the ordering claim in Q3 is about, and two tests assert on it directly. Inlining it would make the claim untestable. |
| The 200% percent cap | **Keep, as one condition.** It catches a fat-finger (2500 instead of 25) that would otherwise be a band nothing ever reaches and a silent zero. The number itself is a guess nobody asked for - say so in the description rather than defend it. |
| The three `depends_on` expressions | **Keep.** Without them HR sees three threshold columns and can fill the wrong one, and that is money. But see m1 - they have never been seen working. |
| "No overtime: not marked eligible" | **Keep.** It is the only thing that tells a deliberate zero from a bug, and it is correctly suppressed on days where no money was lost. |
| The `Clock time` basis itself | **Keep.** Removing it would change DTC's live bands. |

The subtract pass on my own review removed a would-be finding about the extra Employee
field read in `_employee_flags` (it joins the single `get_value` already made - no new
query, so there is nothing to report) and a would-be finding about the home banner not
reporting overtime eligibility (nobody asked for it; adding it would be the scope creep
this file forbids). What is left is 4 Majors, 5 Minors and 6 Nits.

Equally, the **under**-engineering check: I looked for a missing permission check, a
missing index, a missing migration for existing tenants, and a missing guard on money.
The permission answer is above and it is good. There is no index to add - no new filter
or join column. The migration question is M2. The money guard that is genuinely absent
is a floor on `after_shift_minutes` (m2).

---

## AC verification

Built from the strategy's C1-C3 and Surbhi's decision table of 29 Nov, because no
functional spec with numbered ACs exists.

| # | What was asked | Met? | Evidence |
|---|---|---|---|
| C1 | `overtime_eligibility_field` (Data) on the rule set, resolved beside the green flags, passed into `judge` | **met** | `payroll_rules_apply.py:262, 389-391`, `payroll_rules.py:682, 957` |
| C1a | Blank value on the Employee = NOT eligible | **met** | `NOT_ELIGIBLE_WORDS` (line 47) + line 389; `test_a_person_not_marked_eligible_earns_nothing`, and the DB test `test_a_blank_value_on_the_employee_means_no` (not run) |
| C1b | Naming no field still means everybody | **met** | the `if ctx.get("overtime_field") else True` tail, line 390; `test_nobody_needs_a_tick_until_a_tenant_names_the_field` |
| C1c | Say it in the day's reasons when a band was reached but the person is not eligible | **met** | `payroll_rules.py:985-991`; two tests, including the negative case |
| C1d | Say it in the field description | **met** | `alvoraa_payroll_rule_set.json:309` - and it shouts BLANK ON THE EMPLOYEE MEANS NO, which is right |
| C2 | `overtime_green_rule` Select, Stack default, Replace drops the night green only | **met** | `payroll_rules.py:968-973`; `test_replace_never_touches_the_morning_green` |
| C2a | One line in the reasons says why the green is absent | **met** | line 971-973; asserted, and the daily report's Remarks carries it (`daily_attendance_workings.py:175`) - statically verified, the DB test for it has not run |
| C2b | No rates enter `judge`; `payroll_month` untouched | **met** | `payroll_month.py` is not in the diff |
| C3 | `overtime_band_basis` Select with three options; `after_shift_minutes` and `percent_of_shift` on the row; converted per employee from their own shift | **met** | `overtime_band_edges`, `payroll_rules.py:467-490`; five tests |
| C3a | Both the save guard and `next_band_percent` still work under the new bases | **met** | guard: `alvoraa_payroll_rule_set.py:376-384`, see Q3 for the caveat. `next_band_percent`: computed from converted edges, `payroll_rules.py:519-524`, `test_the_next_band_rule_still_works_on_a_shift_based_basis` |
| C3b | "Say so on the form" - that the guard can only check row order | **partial** | the explanation is in the controller docstring and in the basis description, but the form never tells the person saving the table that the clock times now differ per employee. One sentence on `overtime_band_basis` would close it. P4. |
| D | Quarters only; no fixed amount, no "whichever is larger", no new DocType, no report change | **met** | nothing of the kind in the diff; two existing DocTypes, five code files |
| - | Defaults reproduce 091 exactly | **met, and independently proven** | see Q1 |

## NFR verification

The strategy's and the notes' claims, beside what I found.

| Dimension | Claimed | My finding | Pass? |
|---|---|---|---|
| Performance | neutral | **Agreed, proven.** The conversion is a comprehension over a handful of rows inside a loop that already runs per employee-day. The extra Employee field joins the single `get_value` already made (`payroll_rules_apply.py:308-310`) - no new query, no new round trip. | pass |
| Security | neutral | **Better than neutral.** No new endpoint, no whitelist, no `ignore_permissions`, no permission change; and the field a company names is auto-locked to permlevel 2 by `rule_set_fields()`, so nobody can tick their own eligibility. | pass |
| Reliability | degrades slightly | **Agreed, and the mitigation is real** - I broke all three defaults and the suite caught each. Two reservations: the corrupt-basis path raises a bare `ValueError` out of `prepare` (m4), and a NULL clock time is now storable (m5). | pass, with m4/m5 |
| Scalability | neutral | **Agreed.** No new document, no new row per day, no new query. | pass |
| Maintainability | degrades | **Agreed, and smaller than it could have been.** Two extra arguments and one helper. Against it: a third convention for reading an Employee flag in one function, and `.get` where neighbours use `[...]`. | pass |
| Data integrity | neutral | **Agreed, proven.** `overtime_quarters` stays out of `total_quarters` and `day_credit` (Q4). Nothing is stored twice; the money is still derived at month level. | pass |
| Compliance / privacy | neutral | **Unreviewable as written.** No personal data is added or exposed - that much I can confirm from the diff. But "counsel's position on band schemes is recorded in 091 and overruled by Surbhi; not re-opened" is an assertion, not an analysis, and 094 adds a per-person eligibility tick that 091 did not have - a new decision about an individual's pay, with no stored record of who ticked it or when. See the compliance table. | not assessed |

Against `nfr-budget.md`: no budget in it is engaged by this change - no new endpoint, no
new query, no new page, no payload change. **Not measured**, because measuring would
need a stack; the reasoning above is why I think nothing needs measuring.

## Compliance verification

| Obligation | Mechanism in the diff | Test that proves it | Status |
|---|---|---|---|
| Only HR may change a field that sets pay (ALV-215) | `overtime_eligibility_field` ends in `_field`, so `rule_set_fields()` locks the named Employee field to permlevel 2 on rule set save; `refuse_own_locked_change` stops self-edits | none in this slice (the mechanism is covered by the pre-existing employee-field-rights tests, which I did not run) | **discharged**, untested here |
| A pay decision can be replayed from stored inputs | none. The eligibility value is read as of now, so a reprocess can produce a different answer for the same month | none | **not discharged** - see M4 |
| An eligibility decision names an accountable human | none. Nothing records who ticked the Employee field or when; the Employee record's `modified_by` is the nearest thing and it is overwritten by the next edit | none | **not discharged**. Whether it must be is Surbhi's call, not mine - but the slice should not ship with nobody having asked. |
| The employee can see why money is absent | the two new reason lines, which reach the daily report's Remarks | asserted in the unit tests; the report assertion is in the DB file (not run) | **partial** - the reason reaches HR's report. I did not check whether it reaches the employee's own day card. Not checked. |
| Everything else the spec named | - | - | **unreviewable**: no compliance sub-analysis was written for this slice |

## What to delete

Nothing. Each candidate in the brief was argued down and survived - the table under Q7
gives the reason for each. What I removed from **my own** review on the subtract pass:
two findings that turned out to be nothing (the extra Employee field read costs no
query; the home banner's silence on overtime is out of scope and adding it would be
creep).

## What was done well

- **The defaults were made load-bearing and then attacked.** Forcing each one wrong and
  recording which tests fell is exactly the standard
  `verify-before-you-say-it.md` §5 asks for, and when I repeated it independently the
  suite caught all three, including through slice 091's own tests. That is the reason
  this review is "ship with fixes" and not "block".
- **The clock branch was kept byte-equivalent instead of merely equivalent-looking.**
  `[(v, q) for v, q in sorted(bands)]` where 091 had `sorted(bands)` is a deliberate
  choice to make the no-change case readable at a glance.
- **"Whichever is larger" was dropped rather than built.** It would have pulled the
  grade rate and the daily rate into `judge`, which holds neither. Saying no to it is
  the single best decision in this slice - M1 is the honest price of it, and the price
  is smaller than the alternative.
- **The reason lines.** Both new silences explain themselves, and the ineligible line is
  correctly suppressed on days where no money was lost. HR reading "not marked eligible"
  instead of nothing is the difference between a settings question and a bug report.
- **No new DocType, no new report, no change to `payroll_month`.** Five code files, two
  existing DocTypes, three settings. The slice is the size of the requirement.

## Confidence

**Proven** (I ran it or read the line): the 23 new tests and the 115 pre-existing ones;
the three forced-break runs; `check_app_integrity` at 1081 checks; the `check_scope_traps`
failure being in an untouched hrms file; the clock-basis equivalence; every early return
above the overtime block; `total_quarters` and `day_credit` not reading
`overtime_quarters`; `overtime_quarters_for` having exactly one non-test caller; the
`modified` timestamps and the five-of-six convention in git history; `rule_set_fields()`
picking up any `*_field` setting; the five `in_list_view` columns at three units each;
the `parent.` prefix appearing in one JSON file in the repo; the Rs 200 vs Rs 125
arithmetic from `payroll_month.py:252,261`.

**Inferred**: that Frappe's grid will drop columns past a ten-unit budget, and that a
child-row `depends_on` can read `parent.`; both rest on Frappe's documented behaviour,
not on frappe source read this session - frappe is not vendored in this worktree.

**Assumption** `[ASSUMPTION]`: that DTC is the tenant who will set Replace, and that
their mark rate is Rs 100/200. Both come from project memory, not from a tenant read.
M1's arithmetic stands on its own stated inputs either way.

**Not checked, and what it would take:**

- `test_overtime_settings_094_db.py` - 20 tests, never executed. Needs CI or a Docker
  stack carrying this branch. This is M3 and it is the largest hole in the evidence.
- Whether `bench migrate` syncs a DocType whose `modified` has not moved on this Frappe
  version. Needs frappe source or a migrate on a site. This is M2.
- The rule set form on a screen: the `depends_on` behaviour and the grid columns. Needs a
  site. This is m1.
- Any live tenant's data. I read no site and no database. The strategy's claim that all
  six production sites have the rule set disabled and DTC holds zero bands is **not
  verified by me** - and the whole "no money risk on the day they ship" argument rests
  on it, so it is worth one query before the push to main.
- Whether the new reason lines reach the employee's own day card as well as HR's report.

**Must know before this goes to dev** (either would change the verdict if answered
badly): M2 - bump both `modified` lines, it costs nothing and removes the question. M3 -
run the 20 DB tests. **Must know before main:** M1 and M4, which are decisions, not code.
