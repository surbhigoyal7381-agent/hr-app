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
