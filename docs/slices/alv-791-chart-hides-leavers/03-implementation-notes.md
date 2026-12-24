# ALV-791 - implementation notes (RE-SCOPED after slice 208)

Worktree `/Users/mac/hr-app/.claude/worktrees/alv791-chart-leavers`. Built on `alv-790-panel-head` 2f2fda8a (= origin/dev 469c9f97 + ALV-790). origin/dev had not moved when I fetched at the start. Nothing pushed. Stack `alv791-*`, site `fresh201` (clone of the alv201 volumes, so another session cannot disturb it).

## Two branches
- `alv-791-chart-leavers` @ 259b9383: everything I built before the stop message (my own seat-ending function, nightly line, Employee hook, 15 tests, sentences, DOM tests, date fixes). **Overlaps slice 208. Do not build on it.** Kept as reference only.
- `alv-791-sentence` (this branch, from 2f2fda8a): only what 208 does not cover: (b) the sentences in `mpfLeftLine` + DOM tests, and (c) the two fixed-date tests in `test_register_fill_194.py` (208 does not touch that file; checked with `git diff --stat`).

## (b) What changed
`portal.js` `mpfLeftLine`: Active + last day before today: "{0}'s last day was {1}. Their record has not been marked Left yet."; Left: "{0} left on {1}." (the "how the seat was" sentence is gone); last day today or later: "{0} leaves on {1}." unchanged. Compared with `localToday()`, strictly before today. No en.csv row (that file only holds brand-name swaps).
Worked example (made-up): Sona, Active, last day 2 Nov, today 24 Dec. Before: "Sona leaves on 2 Nov 2026." After: "Sona's last day was 2 Nov 2026. Their record has not been marked Left yet." A last day of 24 Dec still reads "leaves on".

## Tests (all figures from runs I did)
- DOM `portal_faces_078_test.js` on 259b9383's copy of the file: **197 passed, 0 failed** (6 new ALV-791 checks). Break-tests seen: `<` changed to `<=` -> "a last day of TODAY still reads leaves on" failed; past sentence removed -> 2 checks failed; restored -> 197/0.
- `test_register_fill_194`, site fresh201, at 259b9383: **Ran 62 tests, OK (skipped=2)**.
- Neighbours on fresh201 at 259b9383, all OK: test_cover_policy 25, test_org_structure 33, test_register_194 (OK; count line lost in my filter, 38 `def test_`), test_company_scope_194 8, test_metrics 24, test_reach 13, test_hiring_064 26, test_replacement_plan_065 74. Stopped by me, NOT run: test_positions_064, test_reports_to_072, test_unseated_071, test_register_notice_088 (python), test_leaver_report_089, test_leavers_alv520, test_mark_left_speed_197, test_absent_197_real_request, test_mini_profile_078.
- DOM neighbours (node, jsdom): portal_register_notice_088 29/0, portal_leaver_report_089 39/0; portal_positions_test and portal_wall_chart_test printed their summary line with no failure text (exit codes not recorded).
- My module `test_seats_of_leavers_791` (overlapping branch only): **Ran 15 tests, OK, fresh201**. Break-tests seen on that code: `<=` (today ends seat), a day early, nightly line removed, hook first line removed, approvals not handed back, rehire guard removed.
- Statics: `check_app_integrity.py` OK (1375 checks); check_api_paths, design_system, portal_handlers, `check_portal_trays.js --static` (38/38, 0 problems), undefined_js, rating_bands, tag_balance, brand_spelling, tracked_keys, portal_assets_gate OK. `check_scope_traps.py` FAILS identically on the ALV-790 base under local Python 3.9 (cannot parse an f-string in an unrelated file); not mine, not run under 3.14.
- A first run of my module hit deadlock/lock-wait errors: the shared alv201 db/redis were stopped by someone else mid-run. I rebuilt my own stack; the rerun was clean.

## Where my approved rules differ from 208's code (714da458)
1. **Future last day on a Left person.** 208 `free_seats(emp, relieving_date)` writes `to_date` = that future date. Mine ended nothing before the day had passed. A stored future `to_date` can be read by anyone who can read the assignment, so it can reveal a notice the chart hides (`_may_see_who_is_leaving`). **Needs her call / 208's owner.**
2. Link that began after the last day: 208 **deletes** it; mine left it alone. Fine for a Left person; **dangerous for an Active person with a stale relieving date after a rehire.**
3. Left with no last day: both end it as of yesterday. Same.
4. Inactive: 208 does not free the seat; mine never looked at Inactive. Same.
5. Plans erased once the seat ends: same.

## (a) What would be added on top of 208 (not built; needs 208's code as the base)
- Function `register.free_seats_of_people_past_their_last_day()`: Employees with `status = 'Active'` and `relieving_date < today` that own an open link (`to_date` null or after the last day, and `from_date <= relieving_date`), then call 208's `free_seats(employee, relieving_date)` for each. **Do not call `free_seats` as it stands for a link that began after the last day: it deletes it.** Filter those out first, or add a flag (default = today's behaviour). Strictly `< today`; future dates untouched.
- One line in `hrms/hooks.py` `scheduler_events["daily"]`, before `plans.erase_due_plans`. Daily = `0 0 * * *` (read in scheduled_job_type.py), so a person with last day D leaves the seat in the early hours of D+1. Tenant time zone not checked.
- One Error Log line per run with assignment names only. `frappe.log_error` takes `title` first.
- Tests (each break-tested): last day yesterday -> seat open and as_at last day still shows; today -> kept; future -> nothing stored; rehire link -> untouched; run twice -> no change; cover row hands approvals back; daily line registered. My 15 tests on 259b9383 adapt by swapping the function name.
- Findings that hold either way: `AUDITED` is the permission-change audit on Custom DocPerm only; `db_set`/`set_value` write no Version row even though the doctype has `track_changes` (same as "Take out"), so the trail is `modified`/`modified_by` plus the Error Log line. A system job needs no `_position_in_scope`: 208's `_end` has no permission check.

## Seven dimensions (this branch: wording and test dates only)
Performance neutral; security neutral (no new endpoint; `left_on` is already returned; ALV-792 untouched); reliability neutral; scalability neutral; maintainability improves (test dates no longer break on 1 Jan 2027); data integrity neutral; privacy neutral.

## Not proven
Nightly timing on a tenant; behaviour at DTC volume; the neighbour modules listed as not run; whether 208's future-dated `to_date` is readable by someone it should not be (inferred).
