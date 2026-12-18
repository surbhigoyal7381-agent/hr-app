# 178 KRA-anchored scoring: test report (step 4)

Tested 16 Dec 2026, local only (nothing pushed, nothing deployed). Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, built on origin/dev cbc714eb8. Stack `a178-*`. Labels: **Ran** = I ran it and read the output. **Proven** = I watched it fail without the fix and pass with it. **Inferred** / **Not run** / **Manual** as said.

## Verdict: PASS, with known gaps (below). One real failure found and fixed (test list, see F1).

## Which site, and why
- The old `test_site` carries goals and people left by earlier `alvoraa_goals` runs. On it, two 178 review tests failed (6 != 2, and a list with "Cascade ..." people), and one access test failed once, then passed on re-run (**cause of that one not found; inferred: the same leftovers**).
- So the numbers below are from a **fresh site `fresh178`**, built on `a178-bench` the way CI builds one (new-site; erpnext, hrms, alvoraa_portal, alvoraa_goals; `allow_tests`; high `throttle_user_limit`). Its schema comes from this branch's code. 178 files were run first.

## Counts (Ran, fresh178)
| Run | Result |
|---|---|
| `alvoraa_goals` whole app | 49 run, OK (2 skipped) |
| `test_kra_scoring` (goals) 31, `_178` 17, `_178_access` 20, `_178_page` 9, `_178_review` 24 | all OK |
| `_178_qa` (mine, new) | 5, OK |
| 35 other alvoraa_portal modules: goals, review, appraisal, approvals, check-ins, security, 179, home, growth, call-paths, kra | all OK after F1 fix. Biggest: goal_checkins 49, qa_176 42, security_010 45+5, 179 42+16, review_screens 39, fixround 38, copies 37 |
| `node scripts/run_dom_tests.js` (full) | 64 run, 0 not run, 0 failed. The 178 file: 75 assertions pass |
| **Not run** | the whole `alvoraa_portal` app (391 test files, hours). Not run on origin/dev either: no failure needed a comparison, F1 is proven absent there by reading (origin/dev portal.js has 0 `get_kra_guide` calls) |

Read both summaries: several modules print two "Ran" blocks (second is a small helper class); every block was OK.

## Failures found
- **F1 (P1, fixed, committed 984c739c7).** `test_kra_dropdown_666` pins the exact list of `kra_api` calls in `portal.js`. 178 added `get_kra_guide`, so it failed (2 expected, 3 found). The engineer's run list did not include this module. I added the third name; the same test still checks each call is a real whitelisted method. Now 6 OK.
- **F2 (P2, pre-existing, not 178's, report to org-structure owner).** `hrms/.../dotted_line.request_dotted_line_feedback` inserts an Employee Performance Feedback with `feedback: ""`, but `feedback` is required in that DocType. My AC-88 test hit `MandatoryError` on the real call after the manager submits. Same line on origin/dev. With the org-structure feature on and a dotted-line manager, the request cannot be created. 178's only change there (wait until the manager submits) works; my test stubs `insert` and says why.
- **F3 (P3, gap).** AC-90 (Desk description "Used only by cycles scored by item weights...") is **not built**: the string is nowhere in the repo.
- **Weak, noted:** the engineer's `test_ac85_no_score_code_reads_the_check_in_table` is a source grep; I added a behavioural test (below). Query-count tests use 1 vs 6 people (ready list) and 2 vs 5 areas (guide); spec says 20 vs 200 and 3 vs 10. They prove "not per person", not the exact budget.

## Tests I added (`test_kra_scoring_178_qa.py`, 5 tests) and break-tests
Each committed first, then the fix switched off in-process (script on stdin, no repo edit); each failed for its own reason.
| Test | Break | Failed with |
|---|---|---|
| AC-82/87 check-in of 100% or 0% moves no figure, stored % or score | a writer that copies the check-in % into `progress_pct` | stored 100.0 != 77.5 (first version failed for a wrong reason, list order; fixed with a sorted compare) |
| AC-88 dotted-line request waits for `manager_submitted_on` in By KRA | guard lines removed | `insert` called before submission |
| AC-81 submit works with unrated areas | `is_by_kra` false inside `submit_appraisal` | "Rate every KPI before submitting..." |
| AC-94 no figure in security.log or Error Log (log proved reachable: it holds 178-SEC-1) | a log line carrying 77.5 | "77.5 unexpectedly found" |
| OPS-36 failed recalculation: approval not stopped, Error Log row, names only | `frappe.log_error` made a no-op | 1 != 2 rows |

The engineer's own break-tests (listed in 03-implementation-notes) I **did not repeat**; I trust them as **reported, not re-proven**.

## Interlock, personas, no-regression (Ran, named tests)
- Score moves only via approved readings: `_178 test_ac32_ac61...`, `_review test_ac85...`, `test_ac23...` (pending shows no figure). 179's lock holds: `test_interlock_with_179_the_writer_sets_the_approval_flag` and 179's 42+16 all OK.
- Personas: employee (own score only after release, `who_may_open_the_goal_score`), manager (approve card, no per-measure rating), HR in scope (ready list, generate, role change), HR of another company and System Manager with no HR role refused (`_access`, `_review`).
- Item-weights cycle unchanged: `test_ac73_an_old_cycle_generates_as_before...`, `test_the_hourly_job_still_works_in_an_old_cycle`, `test_the_lock_does_not_reach_an_old_cycle`, `test_an_old_cycle_reading_has_no_card_figures`, `test_ac51...`, plus the old suites (review 010d, goal_checkins, growth) all OK.

## Traceability
Tests: G = goals `test_kra_scoring`; A = `_178`; X = `_178_access`; P = `_178_page`; R = `_178_review`; Q = `_178_qa`; D = DOM `portal_kra_178_test.js` (by its PASS line); 179 = slice 179 files.
| AC | Proof | Status |
|---|---|---|
| 9, 10, 11 | 179 files (`alv692_wrong_people`, `suspended_manager`, `hr_who_has_left`, `hr_of_another_company`) | Ran, OK. Read by name, not individually broken here |
| 12, 13 | X `ac12`, `ac13`, SM-no-HR, HR own line | Ran |
| 14 | G default-and-no-blank-mark tests; engineer proved a dropped column re-reads "Item weights". **Full before/after snapshot of all cycles, appraisals, copies, KPIs on a demo copy: not automated, not run** | Partial |
| 15, 16, 17 | G TestCycleMark; A `ac16_both_cycle_makers`, `ac17_guard_registered` | Ran |
| 18 | release check (count of By KRA cycles = 0 on dev and production) | Manual |
| 19 | A `ac19_hourly_job...`, `hourly_job_still_works_in_an_old_cycle` | Ran |
| 20-30 | G compute tests (worked example, cap, waiting, rejected, lower-is-better, R6); A TestLiveFigures; X TestGoalsPageAnswer | Ran |
| 31, 32, 22, 61 | A TestTheWriter | Ran |
| 24 | G `no_objectives...`; D "a measure with no reading says so" | Ran |
| 33 | D "two decimals, never rounded" | Ran |
| 34, 36, 37, 40 | D (no weight sent; add-a-measure sends name, target, objective, cycle, person; empty-name and target messages; the one sentence) | Ran |
| 35, 38, 39 | A `ac35`, `ac38`, TestRefusals; old goal without measures: `ac39` in G/A | Ran |
| 41, 49 | X `ac49_ac41_keys_are_exact...` | Ran |
| 42, 45, 46, 47, 50 | D (nothing pre-picked; last pick wins; failure + Try again; refused words; empty-area line). Loading grey rows wording: **not asserted** | Ran, partial |
| 43 | save with no area chosen ("Pick the area...") | **Gap** (no test found) |
| 44 | D asserts manager hint names the person. Reload-on-"Goal for" and "own areas never under her name": **not asserted** | Partial |
| 48 | X `ac48_the_guide_matrix`, `leaver_subject_and_suspended_manager_and_hr_leaver` (reads security.log) | Ran |
| 51 | A `ac51` (server); D "item weights has no area page" | Ran |
| 52-56 | X `ac52_ac54_ac53`, `ac55_ac56` (Version row) | Ran |
| 57, 58, 59 | X `ac57`, `ac58`, `ac59`, `hr_cancel_kpi`, `q_n1` | Ran |
| 60, 61, 62 | R TestTheCard (4 tests) | Ran |
| 63 | D "Reject and Approve sit on the row", "Reject is one tap", toast | Ran |
| 64 | D intro line | Ran |
| 65 | empty approvals text | **Gap** |
| 66, 67, 69, 70, 71, 72, 73 | R TestReadyList and TestGenerate; TestRoleChange (5); D ready-list screens | Ran |
| 68 | R `ac68` and `ops_18` (1 vs 6 people, same queries). Spec budget 20 vs 200 not used | Ran, weaker than spec |
| 74 (loading and failure) | D has the ready list success path only | **Gap** |
| 75 (50 rows cap) | no test | **Gap** |
| 76-79 | R `ac76_to_ac79`, `score_is_in_no_other_answer`, `who_may_open` | Ran |
| 80 | R `ac80` | Ran |
| 81 | Q `ac81` | Proven |
| 82, 87 | Q `ac82_ac87` | Proven |
| 83 | R `ac85...` and A `ac23` (pending changes nothing) | Ran, inferred |
| 84 (old cycle review label, not shut) | no test names it | **Gap** |
| 85 | R `ac85_the_stored_score_follows_an_approval_until_frozen` | Ran |
| 86 | D check-in history header | Ran |
| 88 | Q `ac88` | Proven (see F2) |
| 89 | R `ac89` | Ran |
| 90 | not built | **Gap, F3** |
| 91 | `portal.js` line 22875 read; no test | Inferred |
| 92 | A/X/R "no score key" tests | Ran |
| 93 | follows from 48 and 12 | Inferred |
| 94 | Q `ac94`; `log_error` calls read in the diff: names only | Proven |
| 95 | diff read: one JSON field (`kra` on review item) plus one Custom Field in `after_migrate`; no new DocType; no `frappe.cache` | Manual (read, not a test) |
| 96 | A `r3_ac96` (owner's average unaffected). Asha seeing the name but not the progress: not asserted | Partial |
| 97, 98, 99, 100 | 363-person generate time, 3G page time, response headers, post-release reads and rollback timing | **Not run, Manual** (need a demo copy, a browser on 3G, dev) |

| SEC / PRIV | Proof |
|---|---|
| SEC-1, SEC-2 | X guide matrix, keys, cost |
| SEC-3 | slice 179's tests (42 + 16 OK, plus interlock test here) |
| SEC-4 | 179 and R/A approver tests |
| SEC-5 | X TestTheLockAfterApproval |
| SEC-6 | A `ac38`, R `ac80` (logs 178-SEC-6) |
| SEC-7, SEC-8 | R scope, anyway, `fix_first_cannot_be_forced`, `ac70_ac71` |
| SEC-9 | R TestTheCard, `who_may_open` (logs 178-SEC-9) |
| SEC-10 | X TestHrReadsFollowTheCompany |
| PRIV-1 | R `ac76_to_ac79`, no-other-answer |
| PRIV-2 | Q `ac94`, OPS-36 test. **Not covered:** exports, bells, print formats (none added, read from the diff; AC-94 "Notification Log / Dashboard Chart" absence is a diff read only) |
| PRIV-3 | R `ac76_to_ac79` (sum = stored score), Q `ac82` |
| PRIV-4 | diff read (see AC-95) |

| OPS | Proof |
|---|---|
| 15, 26 | G default tests (mark never blank). Snapshot version: not run |
| 16 | A `ac19` |
| 17 | R `ac68` (weaker numbers) |
| 18 | R `ops_18` |
| 19 | D last-pick-wins |
| 20 | X `ops_20` (2 vs 5 areas, not 3 vs 10) |
| 21 | **Not run** (no demo copy) |
| 22 | partly R "no score in other answers"; page-source and headers check: Manual |
| 23 | Manual release check |
| 24, 25, 31-35 | Manual release steps (rollback timing, switch read-back, three-way landing proof, migration on a copy) |
| 27, 28, 29 | Manual release process (two-release plan, drift check, CI on candidate) |
| 30 | A `TestHookEntriesSurvive`, `ac17_guard_registered` (pin test for hook entries). Break not repeated here |
| 36 | Q `ops_36` | Proven |

## Not automated: the human checklist (the human runs these on Desk or the ESS portal at dev, with the written steps added when the tester is named)
Real browser on a phone (360 px sideways scroll of 17-19 px is reported by the engineer as the existing tab strip; I did not re-measure), 200% zoom and a screen reader; a person-by-person walk through the review screen after release; AC-14 snapshot, AC-97/98/99/100, OPS-22/23/24/25/31-35 on a demo copy and dev.

## Subtract pass
Removed from my own tests: a duplicate cycle-summary line and an unneeded import in the first draft. Added nothing outside the five tests. `node_modules` was linked for the DOM run and removed (git status clean apart from my commits).

## Left behind
`fresh178` site stays in the a178 volume (my own, safe to drop with `bench drop-site`). a178 containers were already running; I did not start or stop them. Nothing under `hrlocal-*`, `a176-*`, `a179-*`, `a180-*` was touched.


---

# Fix round 1 (16 Dec 2026): re-run after the review fixes

Same site (`fresh178`, `a178-*`), branch tip after the fixes, rebased on origin/dev 123183205. Ran = I ran it.

| Run | Result |
|---|---|
| 178 files: `_178` 17, `_access` 25 (was 20), `_page` 9, `_review` 28 (was 24, **and 3 of the old 24 no longer fail**), `_qa` 5, erpnext_integration_178 15 | all OK |
| 33 other portal modules (list in 03, "Final runs") and `alvoraa_goals` (50, 2 skipped) | all OK, 0 FAILED lines |
| DOM runner full | 64 run, 0 not run, 0 failed. 178 file now 92 assertions (was 74) |
| ci.yml static checks (10 scripts) | all OK. Semgrep not run. App integrity's doctype-shadowing part skipped (no bench found) |

## Traceability changes
| AC / finding | Before | Now |
|---|---|---|
| AC-43 | Gap | DOM: error words, no call, No area creates it |
| AC-51 | server only, Goals page only | plus server (guide says by_kra 0, no areas) and DOM on the Create New Goal form |
| AC-65, AC-84, AC-75 (wording) | Gap | one DOM test each (the AC-75 link target is the engineer's choice, needs her yes) |
| M1 isolation | 3 of 24 failed on fresh178 | 28 OK |
| M2 tree, M-1, M-2, M-3, m2, m4, m-1 | open | each has a test, each broken once and seen failing (table in 03, fix round 1) |
| AC-74, AC-44, AC-96 | partial or untested | unchanged, still not asserted |

Not run: the whole alvoraa_portal app, a real browser or phone, 363-person generate time, Semgrep.

## Follow-up: AC-51 in old cycles (no loading line, no error)
DOM only (`portal_kra_178_test.js`, 98 assertions): "old cycle while the guide call runs" and "old cycle with a failed call" each assert today's select with today's options is showing and the guide box has no text. Break-tested after commit: 7 and 4 assertions failed, restored. Full DOM runner 64 run, 0 failed; static checks OK. A refusal is still spoken (see 03).

## Fix round 2 (17 Dec 2026)

Run on site `fresh178`, own stack, after the rebase onto `origin/dev` 193f1c26f. All real runs.

- 178 server files: `test_kra_scoring_178` 17+1, `_access` 27, `_page` 9, `_review` 29, `_qa` 5, `test_erpnext_integration_178` 15. All OK.
- 33 other portal modules: all OK (largest: goal_checkins 49, review_fixround 38, review_screens 39, portal_security_010 45). `test_review_render_027` 2 skipped, `test_preview_page_034` 4 skipped.
- `alvoraa_goals` app: 50 tests, 2 skipped, OK.
- DOM runner `scripts/run_dom_tests.js`: 64 run, 0 not run, 0 failed (`EXPECTED_BROWSER_TESTS` = 64). `portal_kra_178_test.js` alone: 103 assertions.
- Static checks, all exit 0: check_api_paths, check_app_integrity, check_design_system, check_portal_handlers, check_portal_trays --static, check_undefined_js, check_rating_bands, check_nginx_conf, check_no_demo_passwords, check_tracked_keys. Semgrep not run.
- New tests: N1 (System Manager and branch-limited HR in an old cycle: no refusal, 0 log lines; same two refused in By KRA with 2 lines), N-1/N-2 (owner refused, manager allowed), `kra_on` values, AC-84 both cases, N2 DOM, refusal keeps select hidden, N3. Each break-tested (see 03).

## Fix round 3 (17 Dec 2026)

Site `fresh178`, tip after the code `645dc81dd`. All real runs.

- 178 files: `test_kra_scoring_178` 17+1, `_access` 28, `_page` 9, `_review` 30, `_qa` 5, `test_erpnext_integration_178` 15. All OK.
- 179: `test_self_approval_block_179` 42, `_qa` 17 (one new, ALV-716). OK. Also `test_evidence_and_updates` 8 OK.
- The 33 other portal modules and `alvoraa_goals` (50, 2 skipped): no FAILED line in any.
- DOM runner: 64 run, 0 not run, 0 failed (`EXPECTED_BROWSER_TESTS` still 64). `portal_kra_178_test.js` alone: 108 assertions.
- Ten static checks incl. `check_app_integrity.py`: all exit 0. Semgrep not run.
- Break-tests: see 03, Fix round 3.

## Fix round 4 (17 Dec 2026)

Site `fresh178`, code `e254f0711`. All real runs.

- 178 files: `test_kra_scoring_178` 17+1, `_access` 32 (four new), `_page` 9, `_review` 30, `_qa` 5, `test_erpnext_integration_178` 15. All OK.
- 179: `test_self_approval_block_179` 42, `_qa` 17. OK.
- Other portal modules and `alvoraa_goals` (50, 2 skipped): no FAILED line in any.
- `test_endpoint_entitlement` (the only existing test that names `update_goal_status`): 13 tests OK.
- DOM runner: 64 run, 0 not run, 0 failed (`EXPECTED_BROWSER_TESTS` 64; no JS changed).
- Ten static checks incl. `check_app_integrity.py`: all exit 0. Semgrep not run.
- Break-tests: see 03, Fix round 4. Each of the five new checks failed for its reason, then was restored.

## Fix round 5 (17 Dec 2026)

Site `fresh178`, code `cd62e6903`. All real runs.

- 178 files: `test_kra_scoring_178` 17+1, `_access` 32, `_page` 9, `_review` 35 (five new), `_qa` 5, `test_erpnext_integration_178` 15. All OK.
- 179: `test_self_approval_block_179` 42, `_qa` 17. OK.
- Existing review-item tests: `test_review_copies_010d` 37, `test_review_fixround_010d` 38, `test_review_fixround2_010d` 12, `test_review_screens_010d` 39, `test_review_outside_010d` 28, `test_review_line_hr_010d` 9, `test_review_page_010d` 26, `test_send_self_review_045` 33, `test_manager_release_audit` 20, plus run alone: `test_alv589_independent_audit` 51, `test_alv603_autosave_pin` 1, `test_personas_012` 17. All OK.
- The other portal modules and `alvoraa_goals` (50, 2 skipped): no FAILED line.
- DOM runner: 64 run, 0 not run, 0 failed (`EXPECTED_BROWSER_TESTS` 64, no file added). `portal_kra_178_test.js` alone: 114 assertions. The ALV-589 button tests, which cover `items_locked`, are in the runner and pass.
- Ten static checks incl. `check_app_integrity.py`: all exit 0. Semgrep not run.
- Break-tests: see 03, Fix round 5.

## Fix round 6 (N10) and two more items (17 Dec 2026)

R5-2 and R5-1 moved to the switch-on readiness ticket by Surbhi, 17 Dec 2026.

### AC-14: old cycles look and behave as today

**Method (proven, run on my own local stack, made-up people only).** Site `fresh178` on `a178-*`. I seeded one Item-weights cycle ("AC14 Old Cycle": two goals, three KPIs with weights 40/10/50, two approved readings and one waiting) with `ac14/ac14_seed.py`, took a `mysqldump`, and ran `ac14/ac14_capture.py` twice from the same restored database: once from a second container (`a178dev-bench`, same image and site volume) whose three apps are mounted from a git worktree of `origin/dev` at 193f1c26f, and once from the branch. Each run does the same 58 steps: the employee, manager and HR reads (my goals, my KPIs, the performance tree, cycle items, team KPIs, pending approvals, HR KPI list, cycle summary and config), HR generates the appraisals, then the review is walked through every stage to Completed (self-review, Employee Review, Manager Review with item ratings, action item and overall rating, Employee Final Review, HR Review, Completed with write-back), HR submits the appraisal, and the payloads are read again. It also snapshots every cycle, goal, KPI, appraisal and review record (all fields) before and after. Scripts and README: `docs/slices/178-kra-anchored-scoring/ac14/`. Result: `ac14/ac14_result.diff`.

**Result.**
- Snapshot before: identical. Snapshot after: identical. That covers every cycle, goal, KPI, Appraisal row (total_score 4.0 and the final score 1.333 on both), review extension and review copy, once the random child-row names are masked.
- The only differences are in what the screens read, and all are new, additive keys or new endpoints:

| Difference (branch only) | Count | Why it is expected |
|---|---|---|
| `"scored_by_kra": 0` on goal and KPI rows (`get_my_goals`, `get_performance_tree`) | 7 | the goal and KPI lists now say which model a row is scored by (AC-49 area); 0 is the old model |
| `"by_kra": 0` in `get_my_review` and `get_manager_review` (and the new ready list) | 8 | the review screens read the cycle's model (AC-51, AC-84, N6) |
| `"kra_on": 0` | 7 | whether the switch is on (AC-84, round 2 and 3) |
| `"manager_name": ""` in `get_my_review` | 5 | the review answer names the manager for the goal-score card; empty in an old cycle |
| `"scored_by": "Item weights"` in the HR cycle summary | 1 | the cycle label (AC-73) |
| `get_goal_score`: old code has no such endpoint; the branch refuses an old cycle with "This cycle is scored by item weights, so it has no goal score of this kind." | 1 | new endpoint (AC-76 to 79) |
| `hr_ready_list`: old code has no such endpoint; the branch answers `{by_kra: 0, kra_on: 0}` for an old cycle | 1 | new endpoint (AC-62 to 66); round 6 gates its line on `kra_on` |

No value that existed before changed. No differences were left unexplained.

**The harness can fail.** With `is_by_kra` forced to return True on the branch, the same capture came back with 51 of 58 entries different and the "after" snapshot different. Restored.

**What this run does not cover (said plainly).**
- It has no cancelled objective, no second company, no By KRA cycle on the same site and no HR user from another company, so the effects of ALV-718 (a cancelled objective stays cancelled), the HR company scope on `update_goal_status` (ALV-717) and the By KRA locks were not exercised here. They are covered by their own tests.
- The migration step itself was not re-run. The column reads "Item weights" on all 3 cycles on this site, but the site was already migrated.
- Real tenant data and the 363-person timing were not used.
- The HR generation scope (Q-3) is the same company here, so it shows no difference.
- The ready-list wording gate (A) is a screen change; this run captures server answers only.

### Counts (final, after the rebase onto b2c8757d4)

Full server run after the rebase (log run178_fix7.log, one site, all modules in one go): every module OK except three. I did not hide them.
- test_kra_scoring_178_access (4 failures, 4 errors) and test_kra_scoring_178_page (6 errors): failed inside the long run, passed when run alone straight after (32 OK and 9 OK). Cause not proven; the errors were missing goal names and missing keys, which looks like data left behind by an earlier module in the same run. Not seen in the pre-rebase full run.
- test_review_fixround_010d (2 failures, "hr_user does not look after company_b" and "HR's own pending update"): a pending KPI reading (KPI-2026-00062, made 17 Dec 23:19, during my AC-14 seed) was left on my own site and counted for HR. Proven: after deleting that one row the module ran 38 OK, 6 OK. Test data on my site, not code.
Counts (OK): 178 files 17+1, 32, 9, 35, 5, 15; 179 files 42, 17; 010d review modules 37, 38, 12, 39, 28, 9, 26; send_self_review_045 33; manager_release_audit 20; portal_security_010 45; approvals_099 26, http 16, personas 8; slice 185 modules test_require_hr_log_185 3, test_request_field_lock_185 7; test_endpoint_entitlement 13; test_alv589_independent_audit 51; alvoraa_goals 50. DOM runner 64 run, 0 not run, 0 failed. Ten static checks all exit 0 after the rebase.
