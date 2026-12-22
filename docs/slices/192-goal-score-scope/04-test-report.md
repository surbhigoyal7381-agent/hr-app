# Slice 192 (ALV-748): test report

**Verdict: PASS, with three small known test gaps (P3) and one message defect (P3). No P0, P1 or P2.**
Risk tier 1. Nothing pushed, nothing deployed. 21 Dec 2026.

**What I ran on.** Stack `192-bench / 192-db / 192-redis`, site `test_site`. Mounted: this worktree, branch `slice/192-goal-score-scope`, started at head 577dec43 (rebased on slice 190 4211d9bf, on origin/dev 0cc943fa). I ran `bench --site test_site migrate` on 192-bench only, so the schema is now slice 189's (this is why the "not from this slice" failures cleared). Container IPs matched `common_site_config.json`; no fix needed. I did not touch any other container. Tree was clean before and after every break-test.

Labels: **Ran it** = I ran it and read the output. **Proven** = I watched it fail without the fix and pass with it.

## 1. Acceptance items and the test that proves each

Every item below is **Ran it** and **Proven**: I broke the guard in the code, watched the named test fail, and restored with `git checkout`. 36 breaks in all (below), plus 3 on the JavaScript.

| Item | Test (in `test_goal_score_scope_192.py` unless named) | Break I made | Result of the break |
|---|---|---|---|
| B1 report uses the permission rules | `b1_hr_of_one_company_sees_no_other_company_no_own_row_and_nothing_before_hr_review` | `get_list` back to `get_all` | red: another company's appraisal in the report |
| B1 no row cap | `b1_administrator_still_sees_every_row_and_more_than_twenty` | `limit=20` | red: 20 != 25 |
| B2 `hr_save_kpi` new owner | `b2_hr_cannot_create_update_or_move_a_measure...` | check removed | red |
| B2 `hr_save_kpi` saved owner | same test | saved-owner check removed | red |
| B2 `_require_manages` | same test | HR passes everywhere | red |
| B2 `_require_can_edit_kpi` | `b2_hr_cannot_retarget_leave_the_cycle_relink_or_delete...` | HR early return back | red |
| B2 `_require_can_review` | `hr_cannot_pass_the_review_guard_for_another_company...` | any HR role passes | red |
| B3 other company's goals | `b3_a_manager_sees_no_goal_of_another_company`, `b3_hr_sees_their_company...` | tree companies = all; non-HR returns all | red (each) |
| B3 department scope | `b3_an_employee_in_my_department_...` | company filter off; blanking off | red (each) |
| B3 numbers blanked (goal, measure) | `b3_numbers_outside_the_line_are_blank_and_inside_it_are_kept` | goal blanking off; measure blanking off | red (each) |
| B3 HR keeps numbers in their scope | `b3_hr_sees_their_company_with_numbers...` | HR scope removed from `numbers_ok` | red |
| B3 number filters skip hidden rows | `b3_a_number_filter_cannot_find_a_hidden_number` (goals + `progress_min` on measures) and my new `b3_a_measure_filter_cannot_find_a_hidden_low_measure` (measure `progress_max` and measure trajectory) | each of 6 filter lines removed alone | red (each, see defect T1) |
| B3 cascade cut at company line | `b3_a_parent_goal_in_another_company_is_not_pulled_in` | ancestor drop off | red |
| B3 screen: dash and "Not shown" | `alvoraa_portal/tests/portal_tree_test.js` | goal row dash off; measure row dash off; target text shown again | red each time: `hidden objective: 0%`, `a hidden objective still draws a bar`; `hidden KPI: 0.0%`; `a hidden objective still shows its target`. **The engineer's open gap (DOM test never seen red) is now closed.** |
| M1 measures count through their objective | `m1_..._another_cycle_is_copied_with_its_objective`, `m1_..._no_cycle_counts_in_the_review...` | copy by cycle again | red (both) |
| M1 future-plan skipped | `m1_a_future_plan_objective_counts_nowhere_live` | filter off | red |
| M1 named objective cannot hit `KeyError` | `m1_the_single_objective_writer_does_not_fail_on_a_future_plan_goal` | filter applied to named goals too | red |
| M3 leaver is not a manager | `m3_..._is_nobodys_manager_and_has_no_record` | `_employee_id` and `_is_manager_of` Active check removed (two breaks) | red (each) |
| M3 clear PermissionError message | `m3_..._cannot_act_in_a_review_or_through_the_direct_report_paths` | leaver branch removed | red |
| M3 measure move by leaver | `m3_..._cannot_move_a_measure_in_or_out_of_a_cycle` | leaver guard in `_require_manages` removed | red |
| M3 Desk line | `m3_the_desk_line_of_a_leaver_is_empty` | Active check removed | red |

Note on two early "not caught" results: I had pointed two breaks at the wrong test. Re-run against the right test, both went red. Not defects.

## 2. The five failures the engineer listed as "not from this slice"

All five **clear** on the rebased base after migrate. **Ran it:**

| Failure | Now |
|---|---|
| Joiner static checks (`TestR2NoUnguardedWritesToLockedFields` in `test_review_screens_010d`; `test_sec16...` in `test_portal_security_010`) | **pass** (39 OK; 45 + 5 OK) |
| `test_review_copies_010d` stand-in test | **pass** (37 OK) |
| `test_review_outside_010d` query count | **pass** (28 OK) |
| `test_kra_scoring_178_review.ac62` | **pass** (35 OK) |
| `test_r9` in the full-module run | **pass** (28 OK, same module run) |

Still **not run**: `hrms.hr.report.appraisal_overview.test_appraisal_overview`. Test discovery stops on a Fiscal Year overlap (`TEST-2025-2026`) on this site, as before. B1 rests on the 192 tests above and my break of `get_list`. The existing hrms test is not run (inference: it uses Administrator, so it should still pass).

## 3. Suites (Ran it, one at a time, on the 192 stack)

| Command (all `bench --site test_site run-tests ...`) | Result |
|---|---|
| `--app alvoraa_goals` | Ran 50, OK, 2 skipped |
| `test_goal_score_scope_192` | **Ran 30, OK** (25 engineer's, 1 + 4 mine) |
| `test_kra_scoring_190_lock` / `_portal_scope` / `_audit_scope` / `_version_scope` | 14 / 9 / 8 / 7, all OK |
| `test_goal_company_scope_045` | 14 OK |
| `test_portal_security_010` | 45 OK + 5 OK (second batch; read both) |
| `test_review_screens_010d` | 39 OK + 1 OK |
| `test_review_copies_010d` / `test_review_page_010d` / `test_review_outside_010d` | 37 / 26 / 28, OK |
| `test_endpoint_entitlement` / `test_portal_call_paths` / `test_erpnext_integration_178` | 13 / 7 / 15, OK |
| `test_kra_scoring_178_review` / `_access` / `_178` | 35 / 32 / 17 (+1), OK |
| `test_manager_release_audit` | 20 OK |
| `hrms ... test_appraisal_overview` | **not run** (see above) |
| `node scripts/run_dom_tests.js` | **72 run, 0 not run, 0 failed** (a `SyntaxError` is printed by jsdom during some page loads; exit is still 0; it was there before my change - inferred) |
| `python3 scripts/check_app_integrity.py` | OK, 1346 checks (doctype-shadowing part skipped, no bench on the host) |

Not run: `bench run-tests --app alvoraa_portal` (the whole app) and the other CI groups. Only the modules listed.

## 4. Persona checks

I added `TestPersonaProbes192` (4 tests, calling the endpoints directly). Two were break-tested (marked *).

| Persona | What I checked | Result |
|---|---|---|
| CXO / HR of two companies * | tree sees both companies with numbers; `_require_manages` passes for both | pass; red when the tree is limited to one company |
| HR of one company | sees own company with numbers, not the other; cannot save a measure for the other | pass (existing tests, broken above) |
| HR + System Manager, no Company rows | tree shows every company with numbers; may act for the other company | pass. **Heads-up:** this is not the "sees no goals" behaviour the 00-STATUS note describes for By KRA scoring. In this slice System Manager means every company (inferred from `permitted_companies`). Not a defect of 192; it is the M2 question. |
| Manager | sees own company only; numbers kept for self and line, blank for others; cross-company report kept | pass |
| Employee, no line * | refused the organisation view; refused `hr_save_kpi`; "mine" shows own goals only | pass; red when the organisation check is removed |
| Manager who has left | refused review, direct-report paths, measure moves; Desk line empty | pass |

Not tested: HR limited by branch (no branch fixture; engineer's known gap). Both sites have 0 such logins (00-STATUS count).

## 5. Numbers (Ran it)

- Tree query count: **18** (manager, organisation scope, 4 people with goals). Same as the engineer's 18 before and after.
- I did not repeat the 1,464-appraisal timing; the engineer's figures stand as theirs (not re-run by me).

## 6. Defects and gaps

| # | Level | What | Where |
|---|---|---|---|
| T1 | P3, **fixed by me** | Two measure filters (`progress_max` and trajectory) were never tested. All set-up measures sit at 60%, so those filters could not reach a hidden one. The break passed. I added `b3_a_measure_filter_cannot_find_a_hidden_low_measure` (30% measures); both breaks now go red. | test file |
| T2 | P3, open | `hr_cannot_suggest_ratings_or_open_the_team_appraisal_of_another_company` does **not** prove the `_require_can_review` guard. It passed with that guard broken (another check refuses first). The direct test `hr_cannot_pass_the_review_guard...` does prove it. Keep both; do not read the first as proof. | test file |
| T3 | P3, open | `b3_the_tree_costs_a_bounded_number_of_queries` caps at 120 while the real number is 18. It would catch a large N+1, not a small one. | test file |
| D1 | P3, open | A leaver who calls `get_performance_tree` gets "No Employee record is linked to your account." (a plain error), not the new clear message ("Your Employee record is no longer Active..."). The tree uses `_employee_id` directly, not `_require_employee`. Access is still refused. A leaver who also holds an HR role still gets through the tree as HR with no record: that is the existing behaviour, left out on purpose by decision 5. | `performance_api.get_performance_tree` |
| Known | for her | An employee also sees their manager's parent goal and organisation-wide goals without numbers (decision 2 trade-off, engineer's note section 7). | needs her eye |
| Known | P3 | Branch-limited HR in the tree has no test. `test_appraisal_overview` not runnable here. | |

## 7. Human checklist (not automated)

1. Open the goals tree on a phone as a colleague outside your line: you should see the goal names and a dash with "Not shown", never "0%". The DOM test covers the markup, not how it looks.
2. After HR+System Manager logins on DTC and Grace get Company rows (or not), look at what they see (M2 decision).
3. Appraisal Overview as HR of one company on dev once a By KRA cycle reaches HR Review.

## 8. Subtract pass

I removed nothing. I kept my 5 added tests; each is the only proof of something (two measure filters, four personas). Break-test files stayed in the scratchpad, not the repo.

## 9. Left behind

`192-*` containers are stopped again (not removed). Commits on the branch: b24421db (T1 test), 9dc5ea80 (personas), plus this report.
