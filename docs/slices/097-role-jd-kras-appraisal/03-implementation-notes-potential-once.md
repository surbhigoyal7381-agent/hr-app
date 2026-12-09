# ALV-620 - Potential once per review: implementation notes

Worktree `.claude/worktrees/potential-once`, branch `slice/potential-once`, built on origin/dev `213da2b1` (nothing new came in on the rebase). Code commit `9bd83f99`. Not pushed. Rung: removal, plus one changed line of derivation. No new field, no patch, no migration.

## What changed (file: mechanism, why)
- portal.js: removed the item Potential box, its `potential` save key and the `pot` variable (remove). The review list column now reads `row.potential_rating`.
- performance_api.py: `save_review_item_rating` refuses any item potential or potential comment for both roles, code SEC-10 (changed, one block). `_sync_potential_to_extension` and its one product caller in `sync_appraisal_from_kpis` deleted (remove). The HR list row now carries the review's score, or the stored old average when there is none; `avg_potential` (live average of items) dropped.
- review_items.py: `set_item_rating` lost its potential arguments (remove). Its other callers (growth_api, self rating) never passed them. `POTENTIAL_FIELDS` kept so HR and managers still read old item values.
- alvoraa_appraisal_extension.py `validate`: category from `avg_potential_rating` when above 0, else from `potential_rating` (1-5 bands kept, decision 2).
- demo/pp_jewellers/seed_performance.py: removed the import and the one call. The seed already sets the review score and its own category.
- Not touched: Rate & Submit, calibration, 9-box, bell curve, KPI doctype and its legacy fields, review_backfill.py, hrms PMS.

## Decisions met
1 yes (above). 2 bands unchanged. 3 no patch; stored values untouched. 4 the item box never shows now, with `show_potential` on or off; the overall picker still follows `show_potential`.

## Change after review (commit e60e000b)
- Decision 3 (old reviews stay exactly as they are) overrides the literal wording of decision 1. `validate` now takes the category from the stored `avg_potential_rating` when it is above 0, and from `potential_rating` only when there is no average. New reviews have no average (the sync is deleted), so they use the review score. The re-save risk noted earlier is closed.
- New tests: a new review takes its category from the review score; an old review with both an average and a review score keeps the average's category after a save. Break-test: order flipped back -> the old-review test failed ('Exceptional Potential' != 'High Potential'); restored, green.
- Also run now: test_review_outside_010d 28 OK, test_review_render_027 15 OK (2 skipped), test_review_fixround_010d 38 OK, test_review_copies_010d 36 OK. DOM suite 46 run, 0 failed.
- The HR list row `potential_rating` (new key) is inside the existing `"potential_rating" in allowed` check, so the subject still never gets it (PRIV-1).

## Tests (real runs, bench e2e603, site e2e603.localhost, mount alv602-603-e2e left detached on 9bd83f99)
- DOM: `node scripts/run_dom_tests.js` 46 run, 0 failed. 097b1 file alone 208 passed.
- test_review_screens_010d 39 OK. test_review_copies_010d 36 OK (includes the new category tests). test_manager_release_audit 20 OK.
- Changed tests: A603-3 now asserts no `ri-p-` box; screens test asserts the refusal and copy potential 0; audit test no longer writes item potential (two markers removed).
- Break-tests (committed first): category line reverted -> new test failed ('Low Potential' != 'Exceptional Potential'); refusal disabled -> screens test failed (PermissionError not raised); old portal.js restored -> DOM test failed (got element, want null). Each restored and green again.
- Static checks all passed: check_api_paths, check_app_integrity (doctype-shadowing part skipped: no bench path), check_design_system, check_portal_handlers, check_portal_trays --static, check_undefined_js, check_rating_bands, check_no_demo_passwords, check_tracked_keys.

## NFRs against the code written
Performance improves (no per-item potential saves or averaging). Security improves (refusal is server-side, so a hand-made call cannot write item potential; subject still never sees it). Reliability neutral. Scalability neutral. Maintainability improves (one potential path, one function and its caller deleted). Data integrity: neutral for old reviews (a save keeps their category). Compliance/privacy neutral: no field or role newly visible; the only new output is the review score to viewers who already could read the average.

## Debt
None hidden. Old reviews keep the average column and category as stored (intentional trade-off).

## Review fixes (senior review `eb6c530b`)
- M1: the HR calibration row now puts the stored average first, then the review score (`performance_api.py` ~3805), so the number matches the category word for an old review. New test: an old review with average 3.5 and review score 4.5 shows 3.5.
- m1: `potential_rating` added to the two privacy sets in test_review_outside_010d.py (overview row the caller may not see; the HR's own row).
- Nit: the manager's item-potential refusal keeps `SEC-10`. I read every rule code used in performance_api.py (SEC-1, 6, 7, 10, 13, 20, 23, 24, 26, 27, 28); none means "potential is given once on Rate & Submit", so no fitting code exists and I did not invent one. Intentional trade-off.
- m2 (intentional trade-off): item potentials already typed in a review open at deploy time stay stored but are not shown or used. That review gets its category only from the Rate & Submit score, and none when `show_potential` is off. This follows decisions 1 and 4. No data is lost.
- m3 (intentional trade-off): the cycle CSV export keeps its two per-item Potential columns (`performance_api.py` ~3605). For new reviews they are blank, and the export has no review-level potential. Backlog item for HR to decide: drop them or add the review score.
