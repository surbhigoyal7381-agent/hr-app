# ALV-679 test report

Worktree `.claude/worktrees/alv-679-night-shift-length`, branch `alv-679-night-shift-length`, HEAD `bba61277f` plus the uncommitted fix in `payroll_rules_apply.py`. Nothing committed, pushed or deployed.

## What I ran, and on what (read this first)
- **No Frappe bench ran this branch.** The shared bench mounts stale `main`, and the other `*-bench` stacks mount other slices' worktrees. I did not build a stack.
- The new tests are plain `unittest`, need no site and no rows. I ran them in a throwaway container: `docker run --rm` of image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` with this worktree's `alvoraa_portal` mounted read-only, no database, no redis, no shared state. Command: `python -B -m unittest -v alvoraa_portal.tests.test_night_shift_length_alv679`.
- **`bench run-tests --app alvoraa_portal` was NOT run.** The full app suite needs a site. It is a gap, not a pass. Also run: `test_payroll_rules` (87 tests, pure) in the same container: 87 OK.
- The database is stood in for (mock) in four places. The real `prepare`, `judge`, `evaluate_day`, `evaluate_attendance` and `breaks_by_day` run as written. Shift rows are shaped as the DB returns them (`timedelta`). No fixture differs from real data except that the zero-length shift cannot be saved through Frappe (see test 4).

## Tests: `alvoraa_portal/alvoraa_portal/tests/test_night_shift_length_alv679.py` (13 tests, all pass with both fixes; the first 9 are below, the added 4 are in the round-2 section)

| # asked | Test | With fix | Break-test and the failure seen |
|---|---|---|---|
| 1 | `test_a_night_shift_is_judged_not_held`, `test_a_short_night_is_measured_against_eleven_hours`, `test_the_night_shift_has_a_length_on_the_punch_clock` | pass | Fix removed (mutant A): `True is not false : ['Held: the shift has no length, ...']`; short night same; length test `Tuples differ: (1230, 450) != (1230, 1890)`. Verdict asserted: full night 100.0%, slab_quarters 0, held False; 20:30-02:30 = 54.55%, slab_quarters 2, early_departure True. |
| 2 | `test_leaving_at_shift_end_is_not_early_and_earns_no_night_green_or_overtime` (+ `test_staying_an_hour_past_the_end_does_earn_them` as the other side) | pass | **Mutant B = the fix I was told was nearly shipped** (prepare change removed, `% 1440` on the span in `evaluate_day`): trap test `AssertionError: 1 != 0` (greens). Short-night test also fails on B: `early_departure False is not true`. Under B the approval test and the "stays an hour" test still pass, so only the trap test and the early-departure assertion catch it. Under mutant A the trap test passes (held days return early) - it only has force against B. |
| 3 | `test_a_day_shift_keeps_its_exact_numbers_and_verdict` | pass | Mutant C (`if end < start:` -> `if True:`): `Tuples differ: (570, 2550, None) != (570, 1110, None)`. Compares the whole `vars()` of the verdict against `evaluate_day` called directly with 570/1110. |
| 4 | `test_a_shift_with_no_length_is_still_held` | pass | Mutant D (`<` -> `<=`): `Tuples differ: (600, 2040) != (600, 600)`. The row exists only because Frappe's Shift Type refuses start == end; it is a direct-DB-edit shape. |
| 5 | `test_the_engine_no_longer_holds_a_night_shift_day_so_an_approval_can_pass` | pass | Mutant A: `True is not false : ['Held: the shift has no length, ...']`. **What this asserts:** `evaluate_attendance()` returns `held=False`, and `punch_fix._engine_must_agree(row, {"status": "Present"})` then raises nothing. It is not a full approval (no Attendance Request, no `_write_day`). |
| 6 | `test_breaks_are_measured_on_a_night_shift` | pass | Mutant A: `AssertionError: 0 != 30` (`breaks_by_day` returns `(0, {})`, the day fell out at the guard). With fix: 45-minute break, allowance 30, `{"break_state":"measured","break_minutes":45,"break_over":15}`. |

Mutants were scratch copies of the worktree in the scratchpad (A fix removed; B span-only; C always add; D `<=`). No repo file was edited for break-testing. After the runs, the repo's own fix was untouched (`git diff` unchanged) and the 9 tests passed again: `Ran 9 tests ... OK`.
Counts: fix present 9/9 pass; mutant A 6 fail; B 4 fail; C 2 fail; D 1 fail.

## Gaps and honest limits
- Full `bench run-tests --app alvoraa_portal`: **not run** (no bench on this branch). P2 until someone runs it on a stack built from this branch.
- Full approval path (Attendance Request approve, `_write_day`, `refresh_draft_slip`): **not run**; only the engine verdict that refuses it is asserted.
- Existing test `test_break_and_reason_alv328.test_alv328_leave_and_night_shifts_get_no_break`: its name and docstring say night shifts get no break, but it asserts only a day shift (`SHIFT`), so it neither breaks nor covers the night case. Its docstring is now stale (P4). Not run (needs a site).
- No existing test I grepped asserts the old held-night-shift result. I did not read every test that matches "prepare(".
- `day_marks.py` (home banner ladder) still reads raw strings and was left alone per the impact analysis; no test added.
- No SEC/PRIV/OPS items apply to this slice (no permission, data or query change). The 29 DTC rows: nothing run against production, per instruction.
- Data on DTC: the 29 stale Held rows only change when HR approves the requests; untested here.

## Subtract pass
Removed nothing. Three tests beyond the six asked (`length on the punch clock`, `short night`, `stays an hour past`) each fail under at least one mutant that another test does not catch, so I kept them.

## Verdict
**Pass with known gaps** for the engine change (every asked behaviour is pinned and break-tested), **not release-ready on this evidence alone** until the full app suite is run on a stack built from this branch.


## Round 2: the architect's blocker (HR-confirmed leaving time), added after the coordinator's message
Second fix in `judge()`: `if confirmed_out is not None and shift[1] > 1440 and confirmed_out < shift[0]: confirmed_out += 1440`. Same container and method as above (no bench; DB mocked; real `judge`/`evaluate_day`).

New class `TestHrConfirmedLeavingTime` (4 tests). The day is one punch (20:30) plus `alvoraa_held_confirmed=1`, `alvoraa_confirmed_out_time="07:30:00"`, as the form stores it. The special-day case uses a one-row holiday list for that date and no double-deduction field, so doubling applies.

| Test | With fix | Break-test and failure seen |
|---|---|---|
| Confirmed night day is not early / not 0% / no quarters: held False, early_departure False, percent 100.0, slab_quarters 0, total_quarters 0 | pass | Mutant E (confirmed-time fix off): `AssertionError: True is not false` (early_departure) |
| Same on a special day: total_quarters 0, days_deducted 0 | pass | Mutant E: `AssertionError: 8 != 0` (4 quarters doubled = the extra day of pay) |
| **The guard**: 09:30-18:30 shift, confirmed 08:00 stays 08:00 (no "32:00" in the reasons, early_departure True, no overtime, no green) | pass | Mutant F (`shift[1] > 1440 and` removed): `'32:00' unexpectedly found in 'Check-out missing and confirmed afterwards as 32:00 ... Present 1350 of 540 shift minutes, 100.0% ...'`. Mutant C (`prepare` always adds 1440) also fails it, with `... 68.2% ...`. |
| Night shift, two punches, no confirmation, unchanged: (held, percent, slab, greens, overtime) = (False, 100.0, 0, 0, 0) | pass | Mutant B: `(False, 100.0, 0, 1, 1) != (False, 100.0, 0, 0, 0)`. Mutant A: fails it too (day held). |

**Honest note on the guard test:** a confirmed (typed) time never earns overtime or a green (rule 091), so the `overtime_quarters == 0` and `greens == 0` assertions cannot fail on their own. What actually catches the guard being removed is the `"32:00"` reasons text, the early-departure flag and, in the mutant output, the 100% instead of an early day. Those carry the test. I kept the overtime and green lines only as documentation of what the mistake would look like.

### Re-run, all real numbers (same container, HEAD `bba61277f` + both fixes)
- `test_night_shift_length_alv679`: **13 of 13 pass**.
- `test_payroll_rules`: **87 of 87 pass**.
- Mutants against the 13 tests: A (first fix off) 8 fail; B (span-only `% 1440`) 7 fail; C (`prepare` always adds) 3 fail; D (`<=`) 1 fail; E (confirmed fix off) 2 fail; F (guard removed) 1 fail. Repo files unchanged by these runs.
- Still **not run**: `bench run-tests --app alvoraa_portal` (no bench on this branch), and any real DTC data. DTC facts the coordinator gave (Percent of shift overtime basis, shift-hours-only, break allowance 40, 29 odd-scan night rows, none confirmed yet) are NOT reproduced in these tests: the rule set here uses "Minutes after shift end" overtime and break allowance 30, and shift-hours-only is off. [ASSUMPTION] the confirmed-time bug does not depend on those settings; I did not test it with `count_shift_hours_only` on or percent-of-shift overtime.

## Round 3: DTC's own rule set
Same container method, no bench, DB mocked, real `prepare`/`judge`/`evaluate_day`. Class `TestUnderDtcsOwnRuleSet` (5 tests), run with the settings the coordinator measured on DTC on 13 Dec 2026 (told to me; I did not read or touch production): overtime basis "Percent of shift", `count_shift_hours_only` 1, break allowance 40, late-quarter-after 30, overtime green rule "Replace night green", both late-window fields empty, next-band percent empty.
**[ASSUMPTION] the overtime table itself** (not given): one row, 10% of shift, 1 quarter. Every number below that depends on it (the overtime test) is only as true as that guess. The tests assert `ctx["shift_hours_only"]` is on, so the setting really reached the engine.

**Nothing behaved differently under DTC's settings than under the earlier ones. No finding.** All 5 passed on the first run; nothing was adjusted to fit.

| Test | Asserted | Break-test and failure seen |
|---|---|---|
| Plain worked night, 20:30 to 07:10 | 640 of 660 minutes = 96.97%, reasons say "Counted 640 of 660 minutes, 97.0%" (the architect's 97.0%), slab 0, 1 red, early_departure True, not held | Mutant A (first fix off): `True is not false : ['Held: the shift has no length...']`. Mutant B (span-only `% 1440`): `AssertionError: 0.0 != 96.96969696969697` - the 0% the impact analysis predicted for shift-hours-only |
| Worked night past the end, out 08:40 | 100%, 1 overtime quarter, 0 greens (replaces the green), not early | Mutant A: `0.0 != 100.0`. Mutant B: `0.0 != 100.0` |
| HR-confirmed 07:30 under DTC settings | not held, not early, 100%, slab 0, total 0, no green or overtime | Mutant E (confirmed fix off): `AssertionError: True is not false`. Mutants A and B also fail it |
| Same, special day | total_quarters 0, days_deducted 0 | Mutant E: `AssertionError: Tuples differ` (the doubled quarters). Mutant B also fails |
| Day shift 09:30-18:30 unchanged | tuple `(570, 1110, None)`; 09:30-18:30 = 100%, no quarters; 09:30-17:30 = 480/540 = 88.89%, slab 1, early True | Mutant C (`prepare` always adds): `AssertionError: Tuples differ` |

Mutant F (the `shift[1] > 1440` guard removed) is still caught only by the Round 2 guard test (1 failure); no DTC-settings test covers that guard.

### Final numbers (HEAD `bba61277f` + both fixes, uncommitted)
- `test_night_shift_length_alv679`: **18 of 18 pass**. Failures per mutant: A 11, B 11, C 4, E 4, F 1.
- `test_payroll_rules`: **87 of 87 pass** (run in Round 2; the file did not change since).
- Still not run: `bench run-tests --app alvoraa_portal`; any real DTC data; the actual DTC overtime table.

## Round 4: DTC's real overtime table (corrects Round 3)
**The Round 3 overtime figure came from an invented band table (one row, 10%, 1 quarter) and is not DTC's behaviour. Do not read it as such.** Replaced by DTC's real three rows, read by the coordinator from `tabAlvoraa Overtime Band` on 13 Dec 2026: 25.0, 45.0, 65.0 percent of shift, `next_day` 0, basis "Percent of shift", next-band percent empty. **Their `total_quarters` were not given: 1, 2, 3 is an [ASSUMPTION]** (only the quarter counts depend on it; whether a band is reached does not).

Edges on the 20:30-07:30 shift (660 min, end = minute 1890): 25% = 165 min, so 10:15 (2055); 45% = 297 min, 12:27; 65% = 429 min.

| Test | Result pinned (as the engine produced it) |
|---|---|
| `test_70_minutes_past_the_end_is_below_the_first_overtime_band` (out 08:40, 10.6% past) | **overtime_quarters 0**, as expected. **greens 1**: with no overtime there is nothing to replace the night green, so the green is earned. Not a defect; the old "1 overtime, 0 green" for 08:40 was an artefact of the invented table. |
| `test_165_minutes_past_the_end_earns_the_first_band_and_replaces_the_green` (out 10:15) | overtime_quarters 1 (assumed value of band 1), greens 0. Out 10:14 gives 0, so the 165-minute edge is pinned exactly. |

Break-tests: with the first fix off (mutant A) and with span-only `% 1440` (mutant B) the new tests fail (both on the night-shift verdict). Repo files untouched. Final: `test_night_shift_length_alv679` **19 of 19 pass**.

## Round 5: corrected band quarters, DTC green setting, and a shift ending at midnight
**Naming correction:** the confirmed-time wrap is in **`judge()`** (`payroll_rules_apply.py`, about line 880), not `evaluate_attendance`. Anywhere above that says otherwise for the wrap is wrong.

**1. Fixture corrections (measured by the coordinator on DTC, 13 Dec 2026).** Overtime bands are 25 / 45 / 65 percent with **1 / 2 / 4** quarters (round 4 had assumed 3 for the last row). `overtime_green_rule` = "Replace night green" is **measured**. `night_green_for_everyone` = 0 is measured and is now in the fixture. With no green-eligibility field named in my fixture, the night green stays open to everyone, so the greens assertions (08:40 earns 1 green; 10:15 earns 0) are unchanged. **I do not know DTC's `green_eligibility_field`; if it is set, who earns the night green depends on each employee and those two green numbers are for an eligible employee.** New test `test_each_overtime_band_pays_its_own_quarters`: leaving at 10:15 pays 1, 12:27 pays 2, 14:39 pays 4, 14:38 pays 2 (edges 165 / 297 / 429 minutes after 07:30).

**2. A shift ending exactly at midnight (16:00-00:00), new class `TestShiftEndingAtMidnight`.**
- `prepare()` gives it `(960, 1440)`: pinned.
- HR-confirmed 00:00 (string `"00:00:00"`): not held, not early, 100%, slab 0, total 0. Break-test: guard put back to `>` (mutant G): `AssertionError: True is not false` (early_departure: the 00:00 stayed at minute 0). 
- The day-shift guard still holds: the Round 2 test (09:30-18:30, confirmed 08:00 must not become 32:00) still passes under `>=`; removing the `shift[1]` condition entirely (mutant F) fails it.

**FINDING (not caused by this slice, not fixed, needs a decision): a confirmed leaving time of exactly 00:00 is ignored.** `judge()` reads `attendance.get("alvoraa_confirmed_out_time")` in a truthiness test (that line dates from 15 Oct 2026, commit `5684d114cc`, untouched by ALV-679). The database returns a Time as a `timedelta`, and `timedelta(0)` is falsy, so a confirmed 00:00 is treated as "no confirmation" and the day stays Held ("only one punch ... until somebody confirms the time"). I tested it with a real `timedelta(0)`: the day is held. It affects any shift, and **on DTC's night shift 20:30-07:30 HR confirming "left at midnight" is a realistic entry**. Not live today (no confirmations yet). Severity P3 [my call], one-line fix (`is not None`) that I was told not to make. The test is kept as `@unittest.expectedFailure` (documented in its docstring) so it stays visible and the suite stays green; remove the marker once fixed. [ASSUMPTION] that the form/db hands a `timedelta` for this field in `evaluate_attendance`'s `get_value`; I did not run a real site.

### Final numbers (HEAD `bba61277f` + both fixes, uncommitted; same container method, no bench)
- `test_night_shift_length_alv679`: **22 pass + 1 expected failure = 23 run, OK**.
- `test_payroll_rules` together with it: 87 of 87; together 110 run, OK with 1 expected failure.
- Mutants against the 23: A (first fix off) 15 fail; B (span-only `% 1440`) 15; C (`prepare` always adds) 4; E (confirmed fix off) 5; F (no `shift[1]` condition) 1; G (`>` instead of `>=`) 1.
- Not run: `bench run-tests --app alvoraa_portal`; any real data.

## Round 6 (closing): the `timedelta(0)` fix, DTC's green field, final numbers
**The Round 5 finding is fixed** by the coordinator in `judge()`: `attendance.get("alvoraa_confirmed_out_time") is not None` replaces the truthiness test. The `@unittest.expectedFailure` marker is removed; `test_a_confirmed_midnight_leaving_as_the_database_returns_it` now passes on its merits. Break-test (truthiness put back, mutant H): `AssertionError: True is not false : ['Held: only one punch, so there is no way to tell when the employee left. ...']`. That is the only test that fails.

**DTC's green and double-deduction fields (read from DTC by the coordinator, 13 Dec 2026).** `green_eligibility_field` = `dtc_green_eligibility`, `double_deduction_field` = `dtc_double_deduction`, overtime eligibility field empty, grace 6, special-day multiplier 2. The DTC fixture now names both fields, and every DTC test passes an employee whose `dtc_green_eligibility` is "Night Green" and `dtc_double_deduction` is "Yes" (`ELIGIBLE`). The greens numbers pinned earlier are therefore explicitly **for an eligible employee**. New test `test_the_night_green_needs_dtcs_green_eligibility_field`: an employee whose field is "Morning Green" earns no night green at 08:40 (0 overtime, 0 green) and none at 10:15 (1 overtime quarter, 0 green; overtime has no eligibility field). Break-test (fixture set to `night_green_for_everyone` 1, mutant I): `AssertionError: Tuples differ: (0, 1) != (0, 0)`.
**No number already pinned changed** after naming the fields and the eligible employee. `special_day_multiplier` 2 and grace 6 were already what the fixture used. Not modelled (value not given or not needed): `free_reds_per_month`, `grade_field`, `category_field`/category rows, `leave_class_field`.
Note the mock stands in for `frappe.db.get_value("Employee", ...)`; the employee values are hand-set, not read from a real Employee.

### Final numbers (HEAD `bba61277f` + all fixes, uncommitted; throwaway container, no bench, DB mocked)
- `test_night_shift_length_alv679`: **24 of 24 pass, no expected failures.**
- `test_payroll_rules` + the new file together: **111 run, OK** (87 + 24).
- Mutants against the 24: A first fix off 17 fail; B span-only `% 1440` 17; C `prepare` always adds 4; E confirmed fix off 6; F shift condition removed 1; G `>` instead of `>=` 2; H truthiness back 1; I green-for-everyone fixture 1. Repo files untouched by them.
- **Not run:** `bench run-tests --app alvoraa_portal` (no bench on this branch), anything on a real site, any real DTC data, DTC's category rows and grade/leave-class settings.
- Verdict: **Pass with known gaps** (full-suite run outstanding, P2).

## Round 7 (final): the clause widened for a day shift, two hollow assertions replaced
The wrap in `judge()` is now `confirmed_out is not None and confirmed_out < shift[0] and (shift[1] >= 1440 or confirmed_out == 0)`. The architect found that after the `>=` change an ordinary day shift (09:30-18:30, `shift[1]` 1110) with a confirmed 00:00 left the time at minute 0: **0% and four quarters**, where before the midnight fix it stayed held. I had OFFICE+08:00 and MIDNIGHT+00:00 but never OFFICE+00:00.

1. **New:** `test_a_day_shift_confirmed_midnight_is_not_charged_as_a_zero_day`. OFFICE and a confirmed 00:00, both as the string `"00:00:00"` and as `timedelta(0)`: not held, 100%, slab 0, total 0. Break-test (`or confirmed_out == 0` removed, mutant J): `AssertionError: Tuples differ: (0.0, 4, 4) != (100.0, 0, 0)`, the 0% and four quarters the architect measured.
2. **Corrected:** in `test_a_day_shift_confirmed_time_is_never_pushed_past_midnight` the `overtime_quarters == 0` and `greens == 0` assertions could not fail (`typed_out` refuses both), and the docstring's claim that a bad guard "reads as hours of overtime and a green" was **false for this engine**. Both are gone, the docstring now says a bad guard shows as a wrong percentage and wrong reasons, and `assertNotEqual(v.attendance_percent, 100.0)` replaces them. Break-test (shift condition removed, mutant F): `AssertionError: 100.0 == 100.0`. `assertNotIn("32:00", ...)` kept.
3. **Surviving mutant found by my own re-run, closed:** with `confirmed_out == 0` in the clause, `>=` versus `>` on `shift[1]` was no longer caught by any test (mutant G passed 25 of 25). Added `test_a_confirmed_time_just_after_a_midnight_end_is_still_the_next_morning` (16:00-00:00, confirmed 00:30). Mutant G now fails: `AssertionError: Tuples differ: (0.0, 4, True) != (100.0, 0, False)`.
4. `overtime_green_rule` = "Replace night green" stays marked as measured (coordinator read it twice off DTC); not changed.

### Final numbers (HEAD `bba61277f` + all fixes, uncommitted; throwaway container, no bench, DB mocked)
- `test_night_shift_length_alv679`: **26 of 26 pass**, no expected failures.
- `test_payroll_rules` + this file: **113 run, OK** (87 + 26).
- Failures per mutant against the 26: A first fix off 18; B span-only `% 1440` 16; C `prepare` always adds 5; E confirmed fix off 8; F shift condition removed 1; G `>` for `>=` 1; H truthiness 2; J `or confirmed_out == 0` removed 1. Repo files untouched by them.
- Not run: `bench run-tests --app alvoraa_portal`, anything on a real site, real DTC data, DTC's category rows. Verdict: **Pass with known gaps** (full-suite run outstanding, P2).

---

## Round 8 — ALV-682, the reason text (14 Dec 2026)

Surbhi asked, after the push to `dev`: *"So it is due to your fixes this problem of
extending number beyond 24 hrs is coming i.e. 7:30 am is 31:30?"* — yes, for the text.
Putting the shift end and the confirmed leaving time on the punches' clock (ALV-679)
made three reason lines print an hour past 24.

**Three lines, not the one the review named.** The review recorded only the counted-window
line. Reading every `// 60` in `payroll_rules.py` found that the two **confirmed leaving
time** lines (`payroll_rules.py:783`, `:806`) print the same wrapped number — and those
are the lines HR reads back after confirming a night-shift day, which is the very flow
this slice exists to unblock.

**One line deliberately NOT changed.** The overtime line (`:1009`) already carried its own
`% 24`, so it never printed a bad hour. Putting `_clock` there too changed the wording on
every day-shift overtime day that already read correctly, and `test_overtime_091`'s
`test_the_reason_line_says_what_was_paid` failed on the exact words. Reverted. That it
says "09:00" with no hint of which morning is a fair complaint, but it is a separate
wording decision and Surbhi's to make.

| Test | Mutant it was broken against | Result |
|---|---|---|
| `test_the_clock_helper_names_the_day_a_time_falls_on` | suffix dropped; suffix always "next morning"; suffix on every time | fails on all three |
| `test_a_confirmed_night_leaving_time_is_told_back_as_0730` | suffix dropped | fails |
| `test_a_confirmed_time_on_an_odd_punch_night_day_reads_the_same` | suffix dropped | fails |
| `test_the_counted_window_is_told_back_as_a_clock` | suffix dropped | fails |
| `test_the_overtime_line_was_already_a_clock_and_is_left_alone` | `% 24` removed | fails |
| `test_a_day_shift_says_exactly_what_it_said_before` | suffix on every time | fails |

Verified in the container, not taken on report: **176 engine tests OK** across
`test_payroll_rules`, `test_shift_hours_alv326`, `test_overtime_091` and this file.
`check_app_integrity.py` 1215 checks OK. `ruff 0.6.9` clean on both changed files.

Nine errors in `test_held_day_085`, `test_midnight_punch_alv402`,
`test_punch_fix_simplify`, `test_typed_punch_pay_alv492` and part of
`test_odd_punch_held_alv351` need a real site. Proven not mine: the same nine, listed
identically, with `payroll_rules.py` checked back out at `3d383b54f`.
