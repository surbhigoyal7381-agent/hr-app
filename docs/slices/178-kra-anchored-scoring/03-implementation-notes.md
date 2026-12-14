# 178 KRA-anchored scoring: implementation notes

Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, built on `origin/dev` 847ed447f. Own test stack: `a178-bench` / `a178-db` / `a178-redis`, network `a178net`, site `test_site`.

## Part 1 (done before slice 179 is on dev): files that 179 does not touch
Rung: new code (rung 4) plus two fields (rung 3).

| File | What | Why |
|---|---|---|
| `alvoraa_goals/alvoraa_goals/kra_scoring.py` (new) | `compute` (pure maths R2-R9, R11, R13), `is_by_kra`, `new_cycles_on`, `stamp_new_cycle`, `guard_scoring_mark` | the one place the rules live (PRIV-3) |
| `alvoraa_goals/alvoraa_goals/review_items.py` | `after_migrate` also adds Custom Field `Appraisal Cycle.alvoraa_scoring_model` (default Item weights); `kra` added to `_GOAL_FIELDS` and `_goal_copy` | OPS-26; the copy keeps the area (R10) |
| `alvoraa_goals/.../alvoraa_review_item.json` | one field `kra` (Link KRA, read-only) | spec section 6 |
| `alvoraa_goals/alvoraa_goals/tests/test_kra_scoring.py` (new) | maths, mark, copy | |

## Left for after 179 is on dev (shared files, or need 179's HR-scope rule)
hooks.py (register `guard_scoring_mark` on Appraisal Cycle `validate`, KPI hook), controllers/goal.py, goals_api.py, performance_api.py (cycle helper calls, generate, ready list), approval_lock.py (`hr_scope_companies`), inbox_api.py card, permissions.py, portal.js, `get_kra_guide`.
`get_kra_guide` and the ready list both need "HR in scope" (SEC-1, SEC-7). That rule is 179's and is not on dev, so they wait. Nothing half-built is whitelisted.

## Tests (own stack a178, site test_site)
- `alvoraa_goals.tests.test_kra_scoring`: 31 tests, OK.
- Neighbours, all OK: `test_review_copies_010d` 37, `test_review_fixround_010d` 38, `test_portal_security_010` (ceiling test; I add no `ignore_permissions`).
- Proven on the stack: dropping the column then running `after_migrate` leaves an existing cycle reading `Item weights` (Frappe adds the column with `DEFAULT 'Item weights'`). This settles the spec's "not checked" item; no patch needed.

## Break-tests (committed first, restored with `git checkout --`)
| Break | Tests that failed |
|---|---|
| remove the 100 cap on a measure | 6 (worked example, cap test, and four that share the example) |
| guard never refuses a change | AC-15 test |
| new-cycle branch never refuses | AC-17 test |
| rounding set to Banker's | half-up test |
| `_goal_copy` writes no area | copy test |
Found while break-testing: my first AC-17 test passed for the wrong reason (a fresh `get_doc` is not `is_new()` until `insert` sets `__islocal`). Fixed: the test sets it, as insert does, and now fails when the branch is broken. Note: with the site on the default "legacy" rounding, half-up and Commercial agree at 2 decimals; the rounding test only discriminates against Banker's. The code passes the method explicitly so a site setting cannot change a score.
Not yet tested over a real insert: the guard is not registered on the Appraisal Cycle `validate` hook (hooks.py waits for 179), so tests call it directly.
