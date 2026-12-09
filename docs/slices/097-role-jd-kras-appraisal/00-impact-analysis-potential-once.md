# 097 - Potential once per review (impact analysis, no code written)

Worktree `.claude/worktrees/potential-once`, branch `slice/potential-once`, built on origin/dev `213da2b1`. Tier: 2 (screen and report logic), but `potential_rating` is PRIV-5/PRIV-1 sensitive, so the review must also check that.
Decision (Surbhi, 8 Dec 2026): remove the per-item Potential box; the manager gives ONE potential score per review (the picker already on Rate & Submit).

## Where per-item potential lives today (all PROVEN by grep and read in this worktree)
| Place | What it does |
|---|---|
| portal.js `riManagerRatingHtml` ~25945-25970 | draws the `ri-p-<row>` box, saves it with field `potential` (`PR_ARG` ~24763, `prSaveRatingField` ~24886) |
| performance_api.py `save_review_item_rating` 4775 -> review_items.set_item_rating (goals) | saves `potential_rating`/`potential_comment` on the item copy; subject is refused (SEC-10) |
| review_items.py 847, 1169, 1316, 1385 | field list, who may see it, `is_rated`, the write |
| performance_api.py `_sync_potential_to_extension` 1222 | averages item potential into `ext.avg_potential_rating`. Only callers: `sync_appraisal_from_kpis` (1211) and demo/pp_jewellers/seed_performance.py |
| alvoraa_appraisal_extension.py 40-49 | `potential_category` from `avg_potential_rating` (<=2 Low, <=3 Moderate, <=4 High, else Exceptional; assumes a 1-5 scale) |
| performance_api.py 2707, 3170, 3819 | reads avg + category into lists / review payload. 3817 also builds `avg_potential` live from items |
| portal.js 23647-23655 (table), 24307 (Completed card) | show avg and category |
| KPI doctype, `controllers/kpi.py` 115, review_backfill.py 64/284/544 | old live KPI fields and the repair/rollback copy of them |
| NOT per-item (already review level) | Performance Distribution 21292-21477, calibration/9-box 4019 + 21771-21947, Rate & Submit 26512-26620, `_set_manager_ratings` 3097. These read `ext.potential_rating`, not the average and not the category. PROVEN: 9-box and bell curve do NOT use the average. |

Correction to your list: `suggest_ratings` ("Fill empty ratings from attainment") does not write potential (no hit in its body, 1144-1190, read). Submit (`submit_manager_review` 5408) does not require any potential, per item or overall. No server code requires per-item potential. PROVEN by read.

## Gap that must be decided: the category
After the box goes, `avg_potential_rating` is never filled for new reviews, so `potential_category` stays empty. The table (23655) and Completed card (24307) would show a dash. Nothing else breaks, but those two places lose their value unless category comes from the review-level score.

## Proposed approach (smallest; rung = removal plus one derivation, no new field, no new DocType)
1. portal.js: delete the Potential block in `riManagerRatingHtml`, the `potential` entry in `PR_ARG`, and its dirty/validate branch. Rate & Submit untouched.
2. performance_api.py `save_review_item_rating`: stop accepting `potential_rating`/`potential_comment` for managers (refuse or ignore, one line). `set_item_rating` loses its potential arguments. `_sync_potential_to_extension` is deleted (its only product caller does not need it) and the seed script call is changed.
3. alvoraa_appraisal_extension.validate: derive `potential_category` from `self.potential_rating` when set; keep the current average rule only when `potential_rating` is empty (so old reviews are untouched). Table column "avg potential" at 23655 and the `avg_potential` payload at 3817-3819 are dropped or show the one score.
4. No patch, no migration: old stored averages, categories and old per-item values stay as stored. INFERRED (not run on data). Old per-item values stay readable by HR through the old fields; nothing deletes them.
5. Size: about 5 files (portal.js, performance_api.py, review_items.py, the extension .py, the seed script) plus tests; roughly 60 lines removed, 10 added.

## show_potential off (PROVEN in code, local data NOT checked)
`show_potential` and `potential_rating_scale` live in the cycle's `Alvoraa Cycle Config.page_settings["manager-feedback"]`, one per cycle, not per company. Default is off when absent (3918, JS 26513). Only the PP Jewellers seed turns it on (seed_performance.py:124). Off means no picker, so no potential score, no category, and no 9-box. This is the same as today for the overall picker; per-item potential today shows even when it is off (the item box is not guarded by `show_potential`). So the change makes behaviour more consistent. I did not read any local database; bench containers exist but I did not query them.

## Tests that would change (counts from grep)
- Python: test_review_screens_010d.py (371-392, per-item potential saved and read back), test_manager_release_audit.py (310-380 per-item potential marker), test_review_copies_010d.py (820-840 the avg/category visibility, keep, add one for derivation from the review score), test_review_render_027.py, test_review_outside_010d.py and test_review_fixround_010d.py (old KPI field: keep as is).
- JS: portal_review_wizard_097b1_test.js lines 541-546 (A603-3 asserts `ri-p-` box and its save), 097b1_char_test.js (potential_rating: 0 in the Rate & Submit payload: keep).
- New: item box not drawn; item save with potential is refused; category comes from the review score; old review keeps old category. Each break-tested.

## NFR (seven dimensions)
Performance improves (fewer saves, one fewer averaging pass). Security/privacy improves slightly (less sensitive data written; PRIV-1 hiding from the subject unchanged and must be re-tested for the category). Reliability neutral. Scalability neutral. Maintainability improves (one potential path). Data integrity: improves for new reviews, neutral for old; risk is mixed old/new in one list column. Compliance: no widening of who sees potential.

## Decisions for Surbhi (plain words)
1. Should the "Potential category" word (Low / Moderate / High / Exceptional) now come from the one score the manager gives on Rate & Submit? Recommended: yes. If no, the word disappears for new reviews.
2. The word bands assume a 1-5 score. If a company's potential scale is not 1-5 (for example 1-3), the word will be wrong. OK to keep 1-5, or should the band follow the scale? (Not checked what scales exist locally.)
3. Old reviews keep their old averaged number and word. OK to leave them as they were, even though they were built differently?
4. When Potential is switched off for a cycle, the manager gives no potential at all. OK?
