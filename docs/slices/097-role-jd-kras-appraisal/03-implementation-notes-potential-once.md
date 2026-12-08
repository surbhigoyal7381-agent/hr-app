# ALV-620 - Potential once per review: implementation notes

Worktree `.claude/worktrees/potential-once`, branch `slice/potential-once`, built on origin/dev `213da2b1` (nothing new came in on the rebase). Code commit `9bd83f99`. Not pushed. Rung: removal, plus one changed line of derivation. No new field, no patch, no migration.

## What changed (file: mechanism, why)
- portal.js: removed the item Potential box, its `potential` save key and the `pot` variable (remove). The review list column now reads `row.potential_rating`.
- performance_api.py: `save_review_item_rating` refuses any item potential or potential comment for both roles, code SEC-10 (changed, one block). `_sync_potential_to_extension` and its one product caller in `sync_appraisal_from_kpis` deleted (remove). The HR list row now carries the review's score, or the stored old average when there is none; `avg_potential` (live average of items) dropped.
- review_items.py: `set_item_rating` lost its potential arguments (remove). Its other callers (growth_api, self rating) never passed them. `POTENTIAL_FIELDS` kept so HR and managers still read old item values.
- alvoraa_appraisal_extension.py `validate`: category from `potential_rating` when above 0, else from `avg_potential_rating` (1-5 bands kept, decision 2).
- demo/pp_jewellers/seed_performance.py: removed the import and the one call. The seed already sets the review score and its own category.
- Not touched: Rate & Submit, calibration, 9-box, bell curve, KPI doctype and its legacy fields, review_backfill.py, hrms PMS.

## Decisions met
1 yes (above). 2 bands unchanged. 3 no patch; stored values untouched. 4 the item box never shows now, with `show_potential` on or off; the overall picker still follows `show_potential`.

## Difference from the plan, and one risk
- Plan said "old average rule only when the score is empty". Built exactly that. Risk (proven by reading `validate`, which runs on every save): an old review that has BOTH a review score and an average will get its category recomputed from the review score the next time it is saved. A Completed review is rarely saved. If Surbhi wants old categories frozen strictly, flip the order (average first). Needs her word.
- The list row key `potential_rating` is new on the HR list (it was only the average before). It sits inside the existing `"potential_rating" in allowed` check, so the subject still never gets it (PRIV-1).

## Tests (real runs, bench e2e603, site e2e603.localhost, mount alv602-603-e2e left detached on 9bd83f99)
- DOM: `node scripts/run_dom_tests.js` 46 run, 0 failed. 097b1 file alone 208 passed.
- test_review_screens_010d 39 OK. test_review_copies_010d 35 OK (includes the new category test). test_manager_release_audit 20 OK.
- Changed tests: A603-3 now asserts no `ri-p-` box; screens test asserts the refusal and copy potential 0; audit test no longer writes item potential (two markers removed).
- Break-tests (committed first): category line reverted -> new test failed ('Low Potential' != 'Exceptional Potential'); refusal disabled -> screens test failed (PermissionError not raised); old portal.js restored -> DOM test failed (got element, want null). Each restored and green again.
- Static checks all passed: check_api_paths, check_app_integrity (doctype-shadowing part skipped: no bench path), check_design_system, check_portal_handlers, check_portal_trays --static, check_undefined_js, check_rating_bands, check_no_demo_passwords, check_tracked_keys.
- Not run: the other test files that mention potential (test_review_outside_010d, test_review_render_027, test_review_fixround_010d). They only use the old KPI field or the review score; INFERRED unaffected.

## NFRs against the code written
Performance improves (no per-item potential saves or averaging). Security improves (refusal is server-side, so a hand-made call cannot write item potential; subject still never sees it). Reliability neutral. Scalability neutral. Maintainability improves (one potential path, one function and its caller deleted). Data integrity: neutral for old reviews except the re-save case above. Compliance/privacy neutral: no field or role newly visible; the only new output is the review score to viewers who already could read the average.

## Debt
None hidden. Old reviews keep the average column and category as stored (intentional trade-off).
