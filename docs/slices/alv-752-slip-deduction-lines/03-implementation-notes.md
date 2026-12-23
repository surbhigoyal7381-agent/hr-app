# ALV-752 - implementation notes (option B, variant B2)

Built on the LOCAL instance only. Nothing pushed, nothing deployed.
Worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`, branch
`slice/alv-752-double-deduction-column`. Rebased on `origin/dev` `5744f4da` (two ALV-720 commits:
`5f3552c4`, `5744f4da`; they touch `ci.yml`, one runbook and `hrms/docker/docker-compose.yml`, none
of the pay code). Risk tier 1 (pay and money).

Labels: **proven** = a test I ran or a line I read. **inferred** = follows from lines I read.
**not checked** = I did not look.

## What the slip does now

For a company with pay rules, a slip for exactly one whole calendar month shows Basic in full and
takes each way pay was lost off as its own line. Net pay is the same to the paisa.

| Line | Kind | Figure (from the month summary, after waive-offs) |
|---|---|---|
| Absence | deduction | days absent x daily rate |
| Short Hours Deduction | deduction | quarters lost that are neither the 11 AM quarter nor the doubled part |
| Late Window Deduction | deduction | the 11 AM quarter (same figure as the report's "11 AM deduction") |
| Double Deduction | deduction | what special-day doubling cost (same figure as the report's column) |
| Held Days (Not Paid Yet) | deduction | held days x daily rate |
| Unpaid Leave | deduction | leave days not covered by leave credits |
| Days Not On Payroll | deduction | days of the month with no attendance record (joiner, leaver, gaps) |
| Leave Encashment | earning | leave credits worth more than the leave days taken |
| Red Value, Grooming Red Value | as before | unchanged |

## Mechanism for Basic (B2) and why

`payment_days` is untouched: the engine still sets it. What changes is one flag on one slip row.

I read how Frappe prorates (`salary_slip.py` `get_amount_based_on_payment_days`, read this session):
it uses the flag `depends_on_payment_days` on the slip's own row, and that flag is copied from the
**Salary Structure's** row, not read live from the Salary Component. So the study's "one Salary
Component flag" would not have worked, and a patch on the component would have changed every
tenant on upgrade. Instead, in the slip's validate hook (`payroll_slip.on_salary_slip_validate`),
for a rule-set company only:

1. Price the slip exactly as before (Basic row flag forced on, calculation run). Basic as paid today is read off the row.
2. Work out the lines so that lines = (Basic for the month - Basic paid today).
3. Write each line as an engine Additional Salary (same replace-never-add function as Red Value).
4. Switch the flag off on that one slip row and run the calculation again. Basic is now the month's.

Which row is Basic: the one earnings row that is not from an Additional Salary and whose full
amount equals the monthly Basic the engine priced the days at. If there is not exactly one such
row, or the period is not exactly one calendar month, nothing changes: the slip is priced as today
(proven by `test_a_slip_for_part_of_a_month_is_not_a_whole_month` and
`test_two_rows_that_could_be_basic_means_none_is_changed`).

No Salary Structure, no Salary Component flag on Basic, no `payment_days` change, no feature flag,
no setting. Cost: one more `calculate_net_pay` per slip save.

## Files changed

| File | Change | Rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/payroll_slip.py` | the eight line components, `make_line_components`, `_whole_month_basic_row`, `_split_shortfall`, `_write_lines`, `_show_whole_basic`, `check_attendance_lines_before_submit`; the validate hook calls them | new code, extends the `ENGINE_LINES` pattern |
| `alvoraa_portal/alvoraa_portal/payroll_month.py` | six new money fields on `MonthSummary`, filled in the same loop that already splits the 11 AM and double figures | extends existing |
| `alvoraa_portal/alvoraa_portal/payroll_rules.py` | `DayVerdict.quarters_cost_days` (what a day's quarters cost in pay) | extends existing |
| `alvoraa_portal/alvoraa_portal/hooks.py` | one `before_submit` entry; `make_line_components` in `after_migrate` and `after_install` (the pattern `advance_loans` uses) | configuration |
| `.../report/salary_components_and_workings/salary_components_and_workings.py` | columns Absence, Short hours deduction, Held days (not paid yet), Unpaid leave, Days not on payroll, Leave credit pay, Basic shown; footer sentence | extends existing |
| `.../tests/test_slip_attendance_lines_alv752.py` | 28 new tests | |
| `.../tests/test_pay_slip_marks_067.py`, `test_leave_credit_rows_063.py` | three older assertions updated, see below | |

## Net identical to the paisa

Each line is rounded to the paisa. The few paise by which the rounded lines differ from the exact
loss go on the **largest line** (not the last), because a "Days Not On Payroll" line of 1 paisa on a
full-attendance person would be wrong. If the lines miss the loss by more than today's own rounding of paid days
(`0.005 x daily rate + 0.05`), or a line would change sign, the slip is not changed and says so.
Proven in `TestNetIsTheSameAndBasicIsWhole`: 15 shapes (clean month, absences, short hours, 11 AM,
doubled absence, doubled short day, held, unpaid leave, joiner, leaver, leave credits above the
month, credits with leave and absence, a waived-off doubled day, everything at once, red and grooming).
Each compares the slip against **the same month priced the old way** (`_whole_month_basic_row` made
to return nothing, which is what any slip that cannot show a whole month does).

## Fail closed (rule 4)

* A needed line whose Salary Component is missing, disabled, the wrong kind, or "Depends on Payment
  Days": the slip keeps today's pay (right), a note is posted for HR naming the component, and the
  slip **cannot be submitted** (`check_attendance_lines_before_submit`). A component that is wrong
  but not needed that month blocks nothing.
* A write failure: savepoint rolled back, Error Log entry (slip name only), note, slip refused at submit.
* At submit the check recomputes from the month's attendance: Basic as shown, less the deduction rows,
  plus the leave credit row, must equal Basic earned; the Basic row must not be prorated; the slip
  must carry exactly the live engine lines. Proven: line cancelled, extra live line, Basic prorated
  again, figure changed since the draft: all refused.
* Never overpays silently: a slip that shows Basic whole without every line is refused.

## Deviations from the study - please read

1. **Two-month slips (answer 7).** Owner accepted on 22 Dec that the lump line stays out. The study said one lump line. A slip that covers two calendar
   months has no single "Basic for the month", and the lump could be negative (an earning). I did
   **not** build it. Such a slip, and any part-month slip, is priced exactly as today, with no new
   lines. DTC makes monthly slips; production has 0 slips. Say if you want the lump line anyway.
2. **The largest line carries the rounding**, not the last (reason above).
3. **Held-day note on the slip** keeps its pinned wording ("neither paid nor deducted ... HR approves
   ... paid by hand", pinned by `test_payroll_month`) and gains one sentence saying the held-days line is not a fine.
4. The Basic flag is on the slip row, not on the Salary Component (see the mechanism above). This
   removes the study's "site-wide flag" risk entirely.

## Tests run (site `fresh748.localhost`, container `a188-bench`, one module per command)

| Module | Result |
|---|---|
| `test_slip_attendance_lines_alv752` (new) | 28 OK (also re-run after the final rebase) |
| `test_double_deduction_column_alv752` | 22 OK |
| `test_payroll_rules` | 87 OK |
| `test_salary_report` | 24 + 4 OK |
| `test_daily_rate_alv518` | 10 + 4 OK |
| `test_leave_063_engine` | 23 OK |
| `test_payroll_month` | 42 OK |
| `test_pay_slip_marks_067` | first run 22 + 2: 2 failures, 1 error (the three tests changed below); after the fix 22 + 2 OK |
| `test_leave_credit_rows_063` | first run 1 failure (changed below); after the fix 19 + 24 OK |
| `test_alv734_slip_submit_paid_days` 10, `test_grooming_cap_066` 42, `test_grooming_066` 65+1, `test_held_slip_085` 1+7, `test_slip_notes_186` 12+46, `test_attendance_waiver_188` 59+3, `test_daily_workings_alv358` 6+23, `test_leave_063_card_cancel` 17, `test_odd_punch_held_alv351` 15, `test_attendance_waiver_188_r2` 13 (1 skipped) | all OK |
| `test_advance_hr_payroll_095` 21, `test_advance_qa_095` 49+2, `test_advance_payout_175` 31, `test_advance_opening_174` 62, `test_recovery_limit_181` 51+26, `test_payroll_reprocess` 12, `test_punch_fix_087` 134, `test_held_qa_104` 15, `test_grooming_erase_066` 25, `test_salary_slip_history_487` 9, `test_alv291_attendance_fix` 5, `test_loan_gates_176` 45, `test_bulk_fix_096` 44 | all OK |
| `test_attendance_waiver_188_qa` | 38 run, **1 error**: `MySQLdb.OperationalError 1054 Unknown column 'designation'` inside `inbox_api.get_inbox`. No slip code is on that path. Inferred: unrelated. **Not run against the base commit, so not proven.** |
| `test_held_day_085` | **not finished.** One test (`test_f2_administrator_is_not_the_machine...`) ran 88 minutes and I stopped it. It has no slip code in it (it only reads the Salary Slip hook order). Inferred: unrelated. Not run against the base. |

Static checks run: `check_app_integrity.py` (1353 checks OK, after the rebase), `check_api_paths.py --max 0`,
`check_design_system`, `check_no_demo_passwords`, `check_preview_flag`, `check_tag_balance`, `check_portal_assets_gate`,
`check_min_app_version`, `check_brand_spelling`, `check_email_template_overrides`, `check_tracked_keys`: all OK.
`check_scope_traps.py` prints FAIL on this Mac: the Mac's Python 3.9 cannot read an hrms file (f-string syntax) and the
script counts it as the one "unsafe use". I did not touch that file. Inferred host artefact, not run in CI form.
No new endpoint. **Correction (round 1):** the first build DID add a third `ignore_permissions` word to `payroll_slip.py`
(in `make_line_components`) and wrote here that it did not; `test_portal_security_010` caught it (ceiling 2). It is removed.

## Mutation checks (committed first, then each break undone)

| Break | Tests that failed, for the reason they exist |
|---|---|
| rounding difference not carried (Net off by a paisa) | 3: `test_a_doubled_short_day...`, `test_a_doubled_special_day...`, `test_everything_at_once` |
| Basic not switched to the whole month | 16 (every Basic and Net comparison) |
| submit check removed | 4: missing component, Basic prorated again, figure changed, live line not carried |
| old line rows not dropped from the slip | 2: a loss that goes away, saving twice |
| component problems ignored | 1: the missing-component test |

## Older tests changed

Three older tests changed, each for a reason that is the point of this slice:
`test_a_juniors_reds_...` and `test_gross_and_net_on_the_slip_equal_the_report_row` compared the
slip's Basic and Gross with Basic earned; they now compare with the report's new "Basic shown"
(Gross is the report's plus the lines). `test_a_paid_slip_and_its_lines_are_never_changed` now
submits against the same month it drafted with. `test_paid_days_are_the_days_worked_alone_...` asserted
no Additional Salary exists for a table-credit person; it now asserts no leave credit or leave line.

## Not checked / not done

* DTC's real Salary Structure (formulas of PF, ESI, PT, tax) - still the owner's read before switch-on.
  The build assumes only Basic depends on payment days; a structure with another such row keeps it prorated by payment days.
* Whether DTC's existing "Leave Encashment" component (if any) is an Earning with Depends on Payment Days off. If it is not,
  only a slip that needs that line is blocked, with a message naming it.
* Performance on 534 slips: not measured. Cost is one extra `calculate_net_pay` and one extra
  read per slip save, plus up to 8 Additional Salary reads/writes only when a figure exists or existed.
* Counsel on the 50% cap and on double deduction as a fine: unchanged, still gates switch-on.


## Fix round 1 (22 Dec 2026, after the test report `04-test-report.md`)

Commit `a876bb02` on top of the tester's tip `555f38ce`. The tester's five red tests are now green without any edit to
the tester's file (23 of 23 pass).

| Defect | Cause | Fix |
|---|---|---|
| D1 ceiling | `make_line_components` used `ignore_permissions=True` | Removed. Checked, not assumed: Frappe's `frappe.connect()` sets Administrator by default (`set_admin_as_user=True`, read in `frappe/__init__.py`), and `bench migrate` and `install-app` connect that way; the tests also run it as Administrator. `test_portal_security_010` passes with the ceiling unchanged. |
| D2 Net moves when another row reads Basic | the build assumed no other formula reads Basic | A hard guard in `_show_whole_basic`: after the whole-month repricing, the slip's Net must equal the old pricing's Net to the paisa (`_net_without_lines` takes any earlier lines back out of the old figure). If not, for ANY reason, `_keep_old_pricing`: no lines, Basic scaled again, a plain note ("Another pay line on this slip is worked out from Basic ... keeps the old pricing ... Pay is as before"). The same path now handles a failed write and a wrong component, and also fixes a stale-total bug there (the old code dropped rows but did not price again). |
| D3 nobody present all month: Net -31,000 | Frappe drops a Basic worth 0; the code held the dropped row | `_show_whole_basic` puts the Basic row back, so the month's Basic is shown and "Days Not On Payroll" takes all of it: Net 0, submits (tester's shape passes). |
| D4 negative Short Hours | the 11 AM figure was `quarters / 4` even on an absent day, where those quarters cost nothing | New `DayVerdict.late_days` (asked of the day's own credit rule, after the doubled part is taken out). `late_window_deduction` uses it, so the report column and the slip line are one figure, and Short Hours (quarters lost, less 11 AM, less doubled) can never be below 0. |
| D5 report on part-month ranges | columns described a whole-month slip | The line columns and "Basic shown" are None (blank) unless the dates are exactly one calendar month; the footer says so. Net is unchanged. |
| No-Basic-row note | silent | One line through the same path: a whole-month slip with no unique Basic row gets "no Basic row equal to the monthly Basic ... Pay is as before". |

One change to the submit check, forced by D2: a slip kept on the old pricing (no lines, Basic equal to what the days earned) is
now let through, because its pay is right. It is still refused when a component it needed is wrong, and when it carries lines that
do not match. My earlier note "a write failure is refused at submit" is therefore no longer true: such a slip is priced as before and may be submitted.

### Cost of the guard
None extra on the normal path (the second calculation was already there). Only a slip that falls back pays one more calculation.
I see no reason the guard is wrong: it is the owner's answer 5 as code. Its limit: it protects Net, not Gross, tax base or PF base; a
structure with a formula on Basic will always fall back, with a note, until someone decides what PF should read.

### Tests (round 1)
All on `fresh748.localhost`, one module per command, on commit `a876bb02`: QA module 3+20 OK (23 of 23); `test_slip_attendance_lines_alv752` 30 OK;
`test_double_deduction_column_alv752` 22; `test_portal_security_010` 45+5; `test_salary_report` 24+4; `test_payroll_month` 42;
`test_payroll_rules` 87; `test_pay_slip_marks_067` 22+2; `test_leave_credit_rows_063` 19+24; `test_alv734_slip_submit_paid_days` 10;
`test_held_slip_085` 1+7; `test_daily_rate_alv518` 10+4; `test_leave_063_engine` 23: all OK.
`test_slip_notes_186`: 12 + 46 with **1 error** (`test_ac32_the_live_room_of_an_employee_advance_is_unchanged`, "Choose a reason from the list" inside an
Employee Advance fixture). It passed on this site before the loan test modules ran (first build run) and failed twice after; no slip code is on its path.
Inferred: the site's company loan-policy reasons were changed by the earlier loan modules. Not proven; not run on a clean site.
Mutation checks (committed first, each break undone, file back to committed): D2 guard off -> the PF test fails; Basic not put back (D3) -> the
every-shape test fails; old 11 AM figure (D4) -> `test_summary_figures_are_never_negative` fails; report not blanked (D5) -> the new report test fails;
`ignore_permissions` back (D1) -> `test_sec16_ignore_permissions_does_not_grow` fails (3 > 2).
Two new tests in `test_slip_attendance_lines_alv752.py`: report columns blank for a part
month; the no-Basic-row note.

---

## Fix round 2 (22 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`, branch
`slice/alv-752-double-deduction-column`, built on `3c2c6518`. Local only. Nothing pushed.

| Item | What was wrong | What changed | Proof |
|---|---|---|---|
| Review B1 | Any Additional Salary on one of the eight line components that the engine did not write (HR typed it, or stock Leave Encashment) made the slip fall back on every save and be refused at every submit. | New `_engine_line_rows(doc)`: only rows whose Additional Salary has `ref_doctype = ENGINE_REF` count. Used by `_net_without_lines` and by `carried` in the submit check. A foreign row stays on the slip (Frappe puts it back on every calculation) and its own effect stays in Net. `_drop_stale_rows` is unchanged: a first try at changing it could not be told apart by any test, so I took it out again. | 2 new tests (hand-typed Absence, stock-shaped Leave Encashment): each submits at the old-pricing Net. Break-test: `return rows` instead of the filtered list fails both. |
| Security B1 | The three `ValueError` messages in `_split_shortfall` carried rupee figures and reached the Error Log with the slip name. | Messages carry no figure. | One test asserts no digit in any of the three messages. Break-test: each message put back with a figure fails it. |
| Review M2 | Net was checked only when the draft was saved. A structure changed after the draft, or a failed fallback, could reach submit with a moved Net. | At submit, in state A, the old-pricing Net is worked out again from the structure as it stands, on a COPY of the slip, and must equal the slip's Net. Chosen over comparing with the saved draft because the draft's Net is the very figure that could be wrong. Also `_keep_old_pricing` now runs its cancels inside a savepoint; if they fail the half-writes are rolled back and the save stops with a `LinesStuck` error (before, a swallowing `except` let a draft be saved with a refused Net). | 3 tests (moved Net refuses submit; failed take-back stops; failed take-back through a real save undoes its half-writes). Break-tests: check off, `LinesStuck` not re-raised, rollback removed: each fails its test. |
| Security M1 | A component with "Do Not Include in Total" or "Statistical Component" ticked was not seen as wrong. | `_line_problems` treats both as wrong (slip falls back, HR is told). | 1 test. Break-test: flags removed from the condition fails it. |
| Security m1 | The engine's look-ups counted a disabled Additional Salary as live. | `disabled: 0` added to the three look-ups (`_set_additional_salary`, `_write_lines`, the submit check). | 1 test. Break-test fails. |
| Review note | 067 compared Net to 0 places. | Back to 2 places; it holds. | `test_pay_slip_marks_067` OK. |
| Review m1 | The report shows lines on a slip that fell back. | Not made to agree line by line: that needs the slip rows for every employee in the report. The report footer now says a fallback slip has no lines and a Basic of the days counted, with the same Net. | Report test OK. |
| Review m7 | The impact analysis said `payroll_rules_apply.py` would not be touched. The build adds one line there. | `00-impact-analysis.md` corrected. The 188 owner should read the line. | n/a |

One thing I found myself: my first submit-time Net check worked on the slip itself and broke the
"nobody present all month" shape, because Frappe drops a Basic worth nothing. The tester's two
tests caught it. It now works on a copy.

### Waiting for the owner (not built)

- **(a) Switch on the rule set ("show pay losses as lines on the salary slip", off by default).** One Check field in `alvoraa_payroll_rule_set.json` (a hot file; adds a column on migrate, default 0), one condition at the top of `_whole_month_basic_row` in `payroll_slip.py`, and the same condition where the report works out `whole_month`. About 6 lines and 2 tests. Without it the release itself switches DTC on.
- **(b) Own component "Leave Credit Pay" instead of stock "Leave Encashment".** `LEAVE_CREDIT_COMPONENT` in `payroll_slip.py:95` (one string) plus its abbreviation line 106. Only 3 references outside that file use the constant. Two older tests mention the old name in a comment or assertion (`test_leave_credit_rows_063`, `test_pay_slip_marks_067`). Needs a counsel answer on the label.
- **(c) Slice 181 recovery limit keeps measuring against pay earned.** `recovery_limit.py` reads `gross_pay` at lines 85, 109 and 136. The change is in `slip_onload`: judge against `gross_pay` less the signed line amounts. One function, about 5 lines, 1 test. The list at line 109/136 reads `gross_pay` from the database, so it would need the same subtraction in one query.

### Not done and not checked

- `test_slip_notes_186` was not re-run: it needs a clean CI-style site and I only have `fresh748.localhost`.
- Ledger accounts on the components (review M1), tax history (review M3): out of scope as told.

---

## Fix round 3 (22 Dec 2026): the three owner decisions

Owner said "yes to all three" on 22 Dec. Worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`,
branch `slice/alv-752-double-deduction-column`, on top of `47dc97b2`. Local only, nothing pushed, no rebase.
`origin/dev` is `15dffc80`. `git diff --name-only 81186b6c origin/dev` lists none of: `payroll_slip.py`,
`payroll_month.py`, `recovery_limit.py`, the rule set DocType JSON (proven for these paths only).

### (a) The tick: "Show pay losses as lines on the salary slip"

- New Check field `show_pay_losses_as_lines` on Alvoraa Payroll Rule Set, default 0 (off), with a one-line description.
  The column is added by migrate. On the test site I ran `bench reload-doc` for this DocType only (no migrate).
- `lines_on(rule_set)` in `payroll_slip.py` is the one place that reads it. Off means:
  - validate: Basic is prorated by paid days as before, no lines, no Additional Salary, no note about lines.
    The held-day note drops its one added sentence ("Held Days (Not Paid Yet) ... not a fine").
  - submit: `check_attendance_lines_before_submit` returns first, so there are no new refusals.
  - report: the line columns and "Basic shown" are blank. "Double deduction quarters", "Double deduction" and the
    11 AM column stay filled, with the same figures on or off (tested).
- Turning it off while a draft has lines: the next save takes the lines back (their Additional Salary records are
  cancelled, the Basic row goes back to prorated) and Net does not move. A submitted slip is not touched: nothing
  runs on it (tested).
- A draft saved with lines and then submitted after the tick went off: the submit check no longer runs, Frappe keeps
  the slip as drafted (Basic whole, lines carried, same Net). It is not repriced. Saving first takes the lines back.
- Proof that off is the base: I ran the real base file (`81186b6c:payroll_slip.py`, copied to a throwaway module
  and deleted afterwards) as the validate hook next to the new code with the tick off, for three months (losses and a
  held day; a leave-credit month; a joiner). Rows, amounts, default amounts, flags, Net, Gross, payment days, working
  days, absent days, the comments on the slip and the Additional Salary count were identical in all three. This ad
  hoc check is not in the suite; the suite holds the weaker same-file comparison.
- Not tick-gated: the 11 AM figure is now `late_days` (round 1, D4), a correction to a report figure that was too
  high on an absent day. It does not enter Net.
- Existing ALV-752 and 067 tests switch the tick on in their fixtures (`_switch` in `test_pay_slip_marks_067.py`).

### (b) Leave Credit Pay

- `LEAVE_CREDIT_COMPONENT = "Leave Credit Pay"` (abbr `ATLCP`). `make_line_components` creates it as an enabled
  Earning with Depends on Payment Days, Do Not Include in Total and Statistical Component all off.
- Slice 063's own path writes no component at all. I grepped `alvoraa_portal` for "Leave Encashment": no code writes
  it. The table credit is paid through paid days, and stays so (the 063 tests assert no credit line).
- With the tick on: the extra leave credit is an Additional Salary and a slip row on "Leave Credit Pay". With the
  tick off: nothing is written on either component. Stock "Leave Encashment" is never written by us; DTC's flag on it
  no longer matters to this slice (tested by setting it to 1).

### (c) Recovery limit (slice 181)

- A slip with engine lines has a bigger gross than the pay earned by exactly the deduction lines. The limit is judged
  on `gross_pay` less the engine's deduction lines (Net pay is the same, so this is the old gross).
- `slip_onload`: new `_lines_taken_off(doc)`. `entry_onload`: the existing grouped query now also returns the
  lines as a second column, through a left join to Additional Salary (engine records only). My first version was a
  third query; `test_ac53_ac68...` pins at most 2 slip-table queries, so I folded it in. Still 2.
- Tests: the reviewer's shape (55% of pay earned: over on old pricing) is over on the new slip with the same
  percentage, total, gross and limit; the Payroll Entry line counts it as over.

### Mutation checks (each break undone)

| Break | Test that failed |
|---|---|
| validate always shows lines | the three off tests (priced as before; credit nothing written; switch-off take-back) |
| submit check ignores the tick | `test_off_there_is_no_note_about_lines_and_no_refusal_at_submit` |
| take-back branch removed | `test_switching_the_tick_off_takes_the_lines_back...` |
| report ignores the tick | `test_report_off_has_no_line_columns...` |
| held note sentence always on | `test_off_there_is_no_note_about_lines...` |
| constant back to "Leave Encashment" | 3 tests in `TestRoundThreeLeaveCreditPay` |
| slip recovery uses plain gross | `test_a_recovery_over_the_limit_on_old_pricing_still_shows_over...` |
| entry recovery uses plain gross | `test_the_payroll_entry_line_agrees_with_the_slip` |

### Submit cost, tick on vs off

One slip, same month, same container, SQL statements and wall time for `submit()` (first pair includes warm-up):
off 102 / 0.237 s, then 55 / 0.127 s; on 84 / 0.136 s, then 80 / 0.117 s. So warm: off 55, on 80 statements
(25 more: the month judged again, the Net check on a copy, the line look-ups), time about the same at this size.
One slip, one container: not a 534-slip run.

### Results

All on `fresh748.localhost`, one module at a time: ALV-752 52 OK; `_qa` 3+20 OK; `_qa_round2` 7 OK;
`test_double_deduction_column_alv752` 22; `test_salary_report` 24+4; `test_pay_slip_marks_067` 22+2;
`test_leave_credit_rows_063` 19+24; `test_payroll_month` 42; `test_payroll_rules` 87;
`test_alv734_slip_submit_paid_days` 10; `test_held_slip_085` 1+7; `test_recovery_limit_181` 51+26;
`test_portal_security_010` 45+5; plus modules that name the rule set DocType: `test_org_label_469` 24,
`test_payroll_flags` 16, `test_punch_fix_087` 134, `test_break_and_reason_alv328` 2+16, `test_leave_063_rules` 43,
`test_day_marks` 50+2, `test_grooming_066` 65+1, `test_payroll_reprocess` 12, `test_daily_workings_alv358` 6+23,
`test_alv291_attendance_fix` 5, `test_overtime_091_db` 23, `test_overtime_dated_eligibility_alv516` 26+10,
`test_employee_field_rights_alv215` 20, `test_grace_one_rule_alv502` 18: all OK.
`test_recovery_limit_181` failed once (3 slip queries against a budget of 2), fixed as above, re-run OK.
`scripts/check_app_integrity.py` on the Mac: 1353 checks OK (its doctype-shadowing check is skipped without a bench).
Not run: `check_scope_traps.py` (cannot parse an hrms file on the Mac's Python 3.9), `test_slip_notes_186`.

---

## Fix round 4 (22 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`, branch `slice/alv-752-double-deduction-column`,
built on the tester's tip `1b76a73d` (rebased onto `origin/dev` `15dffc80` by the coordinator). Local only.

| Item | Change | Proof |
|---|---|---|
| 1. D7 / N1 / security n1 | With the tick OFF, `check_attendance_lines_before_submit` refuses a slip that still carries the engine's own lines: "<name>: this slip still carries attendance deduction lines, but the company has switched them off. Save the slip again first, then submit." The tick-off take-back in validate now goes through `_take_lines_back` (savepoint, rollback, `LinesStuck`), the same helper the fallback uses. | The tester's red test `test_a_tampered_draft_cannot_ride_through_the_gap` is green. New tests: refusal then submit after a save at the same Net; a slip with no lines is not refused; a failed take-back with the tick off stops the save and undoes its half-writes. Break-tests: refusal off fails the first; plain `_write_lines` (no savepoint) fails the third. |
| 2. N2 | `_drop_stale_rows` matches on the engine's own records (`_engine_line_rows(doc, components)`), not the component name. | New test: a hand-typed Absence line stays on a part-month draft (no Basic row). Break-test (name match back) fails it. |
| 3. N3 | The report reads the tick with `rule_set.get(...)`. | Read only; no test can run between a deploy and a migrate. |
| 4. P4 | The report uses the slip's own split (`_split_shortfall`), so the paisa lands on the same largest line. Applied only when the tick is on and the range is one whole month; "Basic shown" is then the slip's Basic. Falls back to the raw figures if the split raises. | New test builds a 3 absent + 2 held + 2 short-hours month: slip Absence 3,099.99, report row 3,099.99 (raw 3,100.00). Break-test (split off) fails it. The test skips itself outside a 30-day month. |
| 5. My Leave Encashment test | Used the constant, now "Leave Credit Pay". It now uses the literal stock "Leave Encashment", asserts it is not one of our names, is left alone (700 on the slip) and the slip submits at the old Net. | passes |
| 6. "Why?" wording | **Not done, needs your word.** The text is one shared sentence for every engine line, in `public/js/ess/portal.js` (~15727: "Worked out from your attendance this month...") with the payload built in `pay_api.get_deduction_explanation`, which returns only `{"from_attendance": True}` and no component name. Per-component wording needs a payload change plus an edit in the shared ESS portal file. | n/a |

### One conflict with a tester test

`test_a_draft_with_lines_submitted_after_the_tick_went_off_pays_the_right_net` (in `..._qa_round3.py`) asserts that an
untouched draft submits after the tick goes off. Item 1 makes that submit refuse ("Save the slip again first"), by
decision. The tester's own report says nothing is lost by refusing. The tester's file is not mine to edit; the test
needs to change to "refused, then saved, then submits at 27,900.00". My own test covers exactly that sequence.
