# ALV-620 - Potential once per review: senior review (step 5)

**Verdict: SHIP WITH FIXES.** The change is small and the privacy gate holds, but the HR calibration list shows the wrong number for an old review that has both an average and a review score. That breaks the user's decision 3. The fix is one line and one test assert.

`SHIP WITH FIXES` is advice. It is not permission to push or deploy. The user decides.

Where I looked: worktree `/Users/mac/hr-app/.claude/worktrees/potential-once`, branch `slice/potential-once`, diff `213da2b1..d16004f5` (5 commits, all by the same author, nothing from anyone else came in). Tests ran on container `e2e603-bench`, site `e2e603.localhost`, which mounts worktree `alv602-603-e2e` at `e60e000b`. That commit has the same code as `d16004f5` (`git diff d16004f5 -- alvoraa_goals alvoraa_portal hrms` is empty). Proven.

Artifacts: there is no 01/01c/02/04 for this change. It is a user decision (8 Dec 2026) inside slice 097, with an impact analysis and build notes. I reviewed it against the four decisions and the impact analysis. That is enough for a Tier 2 change of this size; I name it so nobody reads this as a full-slice review.

## Tests I ran myself

| Run | Result | Label |
|---|---|---|
| `node scripts/run_dom_tests.js` | 46 run, 0 not run, 0 failed | Proven (matches the notes) |
| `bench run-tests --module alvoraa_portal.tests.test_review_copies_010d` | 36 tests, OK (215 s) | Proven (matches the notes) |
| test_review_screens_010d (39), test_manager_release_audit (20), outside/render/fixround | not run by me | Not checked; the counts are the author's |
| Break-tests in the notes | not repeated by me | Not checked |

## Major

**M1 (P2) - The HR list's Potential number is review-first, but the category is average-first. Old reviews change, and the number and word can disagree.**

- Code: `performance_api.py:3805` sets `row["potential_rating"] = flt(potential_rating) or flt(avg_potential_rating)`. The category comes from `alvoraa_appraisal_extension.py:42`, which takes `avg_potential_rating` first. Proven by read.
- Scenario: an old review has `avg_potential_rating = 3.5` (from item potentials) and `potential_rating = 4.5` (the Rate & Submit picker). Before this change the HR calibration table (`portal.js:23655`, column "Potential") showed **3.50**. Now it shows **4.50**, next to the word **"High Potential"** (the 3.5 band). 4.5 is in the "Exceptional" band.
- Why it is wrong: decision 3 says old reviews stay exactly as they are, and the build notes say "a stored avg_potential_rating above 0 wins over the review score". This line does the opposite. HR calibrating with this table sees a number and a word that contradict each other.
- Who meets it: only cycles where `show_potential` was on AND managers typed item potentials. The impact analysis says only the PP Jewellers seed turns `show_potential` on (`seed_performance.py:124`), and that seed writes both values (lines 345 and 412). Live tenants: not checked. Inferred: low reach, but it is a direct miss of a user decision, and it is HR-facing.
- Smallest fix: swap the order to `flt(avg_potential_rating) or flt(potential_rating)`, and add one assert to `TestAlv620PotentialOncePerReview` that the calibration row of the old review shows 3.5 and "High Potential". Break-test it by swapping back.

## Minor

**m1 (P3) - The two privacy tests for calibration rows do not name the new key.** `test_review_outside_010d.py:434-435` and `:479` check that `avg_potential_rating`, `avg_potential` and `potential_category` are absent from a row the caller may not see. The row now carries `potential_rating` instead, and neither set lists it. Today the gap is covered by luck: `potential_category` is written in the same `if` block (`performance_api.py:3803-3806`), so removing the gate still fails the test. Moving the one line outside the block would leak with all tests green. Inferred from read. Fix: add `"potential_rating"` to both sets.

**m2 (P3) - Item potentials already typed in open reviews are kept, but nothing shows or uses them any more.** The only portal reader was the box that is now removed, and `_sync_potential_to_extension` is deleted. A review that was in Manager Review at deploy time keeps its item values in the copies. It gets no average, so its category comes only from the Rate & Submit score - and when `show_potential` is off it gets no category at all. This matches decisions 1 and 4, and no data is lost. Inferred from read; live data not checked. Record it as an **intentional trade-off** so HR is not surprised.

**m3 (P4) - The cycle CSV export still has per-item "Potential Rating" and "Potential Comment" columns** (`performance_api.py:3605`). For new reviews they are always blank, and the export has no review-level potential. HR could read blank as "not given". Proven by read. Backlog: either drop the two columns or add the review score.

## Nits

- The new refusal reuses rule code `SEC-10` (`performance_api.py:4774`), which means "you cannot rate your own potential". A manager now trips it too, so the security log will label a stale-tab manager save as a self-rating attempt.
- `get_appraisal_extension` still returns `avg_potential_rating` (`performance_api.py:3157`). No portal code reads it (grep, proven); a test does (`test_review_copies_010d.py:840`). Harmless.
- The PPJ seed still writes item potential on live KPIs (`seed_performance.py:345`). Demo only.

## Questions you asked me to check hardest

**1. Readers of `avg_potential_rating`, `potential_category`, item `potential_rating`/`potential_comment`.** I grepped every `.py/.js/.json/.html` file outside tests in `alvoraa_goals`, `alvoraa_portal`, `hrms` and `demo`. Proven:
- 9-box (`get_calibration_matrix`, `performance_api.py:4005`) and the bell curve read `ext.potential_rating` only. Unchanged.
- HR calibration list: changed; see M1.
- Completed card (`portal.js:24307`): reads `potential_category` from `get_appraisal_extension`, which sends it only when the viewer is not the subject (3156-3158). Works for new reviews because the category now fills from the review score.
- Rate & Submit and the read-only summaries (`portal.js:26547-26754`): read the review-level score. Unchanged.
- `review_items.py:1169` still sends item potential to manager/HR viewers; no screen draws it now. `is_rated` (1316) still counts it; harmless.
- `hrms/pms/calibration.py` and `pms_review_record` read their own `PMS Review Record`, not the Alvoraa extension. Not affected.
- KPI controller `RATING_FIELDS` (`controllers/kpi.py:113-116`) is a lock list for the old live fields, not a sender.
- Desk reports: no report file reads these fields (grep empty, in the three apps). Proven for the grep; I did not open Desk.

**2. Anything that still sends item potential.** Proven by read:
- `suggest_ratings` (1144-1164) returns suggestions only, no potential.
- `growth_api.py:942` calls `set_item_rating` with keyword `rating`/`comment` only, so the narrowed signature does not break it.
- `save_kpi_manager_review` (1138) was already retired and refuses everything.
- The portal's only sender is `prSaveRatingField` through `PR_ARG`, which no longer has a potential key.
- A manager whose tab was open across the deploy still has the old box. A save from it is refused and the box shows the error; a reload fixes it, because `hrms-employee.html:84` loads `portal.js?v=<asset_version>`. Inferred. Very short window; no data harm.

**3. Privacy of the HR list row.** Proven from code. `get_calibration_overview` calls `_hr_cycle_reviews`, which starts with `_require_hr()` (2671) and lists only people in the caller's companies/store (`permitted_employees`), their own line, and themselves (2682-2684). The key is added only when `"potential_rating" in rating_fields_for(viewer, status)` (3803). `rating_fields_for` (`review_items.py:866-872`) gives the subject SELF and MANAGER fields only, never potential, and gives "none" (someone outside the line before HR Review) nothing. So the subject employee cannot read it, and another company's HR never gets the row. This is the same gate the old `avg_potential_rating` key sat behind, so nothing is widened. The 9-box already exposed the same `ext.potential_rating` to the same viewers.

**4. The `demo/` change.** Proven: `git diff --stat 213da2b1..d16004f5 -- demo` touches only `demo/pp_jewellers/seed_performance.py`. `git check-attr merge` on it gives `ours`; `demo/.gitattributes` is `* merge=ours`; `merge.ours.driver` is `true` in this repo. On `origin/main` the file is an empty stub. Note: `merge=ours` only protects a real merge, not a fast-forward of `dev` into `main`. That is the existing rule, not new here.

**5. Can the tests fail?** Read, not re-broken:
- `TestAlv620...` saves the extension as Administrator and reads `potential_category`. It would fail if the derivation or the average-first order broke. The author reports a break-test for each.
- `test_review_screens_010d` now asserts a `PermissionError` for `potential_rating` and for `potential_comment` alone, and that the copy keeps 0. It would fail if the refusal were removed.
- The DOM test asserts `ri-p-GOAL-1` is `null`. It would fail if the box came back.
- Gap: no test covers the calibration row number (M1) or names the new key in the privacy tests (m1).

## AC verification (the user's four decisions)

| Decision | Status | Evidence |
|---|---|---|
| 1. No item Potential box; category from the one review score | Met | `portal.js` box removed (proven, DOM test); `validate` uses `potential_rating` when there is no average (proven, my run of test_review_copies 36 OK) |
| 2. Keep the 1-5 bands | Met | bands unchanged in `alvoraa_appraisal_extension.py:44-51` (proven) |
| 3. Old reviews stay as they are; stored average wins | **Partial** | the category keeps the average (proven); the HR list number does not (M1) |
| 4. `show_potential` off: no potential asked | Met | item box gone in all cases; picker needs `potentialScale && inManagerReview`, and `potentialScale` needs `show_potential` (`portal.js:26505-26548`, proven by read) |

## NFR and the seven dimensions

| Dimension | Impact analysis said | What the code does |
|---|---|---|
| Performance | improves | Agree. One less save per item, one averaging pass removed (proven by read) |
| Security | improves slightly | Agree. Server refuses item potential for both roles (proven by read; screens test not re-run by me) |
| Reliability | neutral | Agree |
| Scalability | neutral | Agree. Calibration query count unchanged |
| Maintainability | improves | Agree. Product code is 18 lines added, 44 removed (git numstat, proven); one potential path |
| Data integrity | neutral for old reviews | **Not quite.** The category is neutral; the HR list number for old reviews with both values changes (M1) |
| Compliance / privacy | no widening | Agree. Same gate, same viewers (proven above) |

## Compliance

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| PRIV-1: the subject never sees potential | `rating_fields_for` gives the subject no potential fields; `get_appraisal_extension` drops the category for the subject | `test_priv1_...` in copies (ran, OK); outside_010d:479 (not run by me; does not name the new key) | Discharged, test thin (m1) |
| SEC-26: HR only within their companies | `_hr_cycle_reviews` scope | outside_010d:432-435 (not run by me) | Discharged, test thin (m1) |
| SEC-10: no self-rated potential | refusal now covers both roles | screens_010d (not run by me) | Discharged |

## What to delete

Nothing more. The change is already a net removal. Optional: the dead `avg_potential_rating` output at `performance_api.py:3157` could go, but it needs a test edit and gains nothing now.

## What was done well

- Deleting `_sync_potential_to_extension` and the item box, instead of hiding them behind a flag. One path left.
- Moving the self-only refusal to a both-roles refusal on the server, so a hand-made call cannot write item potential.
- Reading decision 3 as stronger than the literal words of decision 1 in `validate`, and break-testing it.
- No patch, no migration, no new field: stored history is left alone.

## Confidence

- Proven: everything labelled proven above, from reads in this worktree and my two test runs.
- Not checked: any live tenant's data (whether any review has both an average and a review score, which sets M1's real reach); the author's other module counts; the author's break-tests; Desk screens in a browser.
- To settle M1's reach I would need a read-only count on each tenant of extensions with `avg_potential_rating > 0 and potential_rating > 0`.

## Subtract pass

I removed a planned note on the seed's own category bands (`<2` vs `<=2`), because `validate` overwrites the seed's value on save and it is demo only.

---

## Re-review round 1 - `d11d26bd` (8 Dec 2026)

**Verdict: SHIP.** M1 and m1 are fixed, and I found nothing new. This is advice, not permission to push.

Where I looked: `git diff eb6c530b..d11d26bd` in this worktree. It is one commit by the same author and changes 4 files: `performance_api.py` (one line), two test files and the notes. The tests ran on `e2e603-bench`, site `e2e603.localhost`, whose mount `alv602-603-e2e` sits at `d11d26bd`. Proven.

| Finding | Status | Evidence |
|---|---|---|
| M1 | Closed | `performance_api.py:3805` now takes `avg_potential_rating` first and the review score second. That is the same order as the category in `alvoraa_appraisal_extension.py:42` (proven by read). The new test `test_alv620_hr_list_shows_the_average_for_an_old_review_with_both` stores 3.5 and 4.5, then asserts 3.5. Put the order back and the row would read 4.5, so the assert would fail (inferred by read). The author reports the break-test; I did not repeat it. |
| m1 | Closed | `potential_rating` is now named in both privacy sets (`test_review_outside_010d.py:434` and `:479`). |
| m2, m3 | Recorded | Written up as intentional trade-offs in the notes. Accepted. |
| Nit SEC-10 | Kept | No better-fitting rule code exists. Accepted. |

**Every place that shows a potential number now matches the category rule.** Checked by read against `d11d26bd`:
- **HR calibration list:** shows the stored average first, then the review score. This now matches the category.
- **Completed card** (`portal.js:24307`): shows the category word only.
- **Rate & Submit and the read-only summaries** (`portal.js:26547-26754`): show the review score with its scale label, never the category word. No mismatch is possible.
- **9-box** (`get_calibration_matrix`, `performance_api.py:4005`): plots `potential_rating` only. So an old review that has both values is plotted at the review score while its category follows the average. **This was already true before ALV-620; this slice did not change it.** I flag it as a P4 backlog item only, so it is written down. It is outside this slice's scope.
- **`get_appraisal_extension`:** still sends `avg_potential_rating`, but no screen reads it. Unchanged.

**Tests I ran:**
- `test_review_outside_010d`: 28 tests OK.
- `test_review_copies_010d`: 37 tests OK. That is 36 before plus the new test.

I did not re-run the other modules. The only code change was the one line in `get_calibration_overview`, and the two modules I ran are the ones that call it.

**Subtract pass:** I removed nothing from this section.
