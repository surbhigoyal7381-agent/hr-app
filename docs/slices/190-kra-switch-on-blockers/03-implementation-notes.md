# Slice 190 - implementation notes (ALV-719 items 1 and 2, ALV-713)

**Built on:** worktree `/Users/mac/hr-app/.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`, rebased on `origin/dev` e68aa469 (my commits c43e8a40 and 0a15e9dc, plus the docs commit). **Not pushed. No deploy.**
**Stack:** own Docker stack `190-db` (mariadb 10.8), `190-redis`, `190-bench` (image `alvoraa-app:dev-52f54cf`, mounts this worktree, checked by the mount list), site `test_site`. The 190net network could not be made (Docker address pools full), so the stack uses the default bridge. Labels: **proven** = run this session, **inferred**, **not checked**.
Risk tier 1.

## What was built (file by file)

| File | Change | Mechanism |
|---|---|---|
| `alvoraa_goals/kra_scoring.py` | New `review_started(employee, cycle)` (an Appraisal for the cycle, `docstatus != 2`). `_after_approval` now locks when it is true OR the 178 reading rule holds; it takes the **saved** owner. `refuse_membership_change` asks the same. Three refusal texts name the cause and the next step ("Your review for this cycle has started ... Ask your manager or HR"); the 178 texts stay when a reading is the reason. | extend (one condition, one helper) |
| `alvoraa_goals/review_items.py` | `_items_for_review`: in a By KRA cycle return this cycle's items before R16 (`_held_by_other_open_reviews`). | extend (one skip) |
| `alvoraa_goals/permissions.py` | New `goal_progress_audit_log_query`, `has_goal_progress_audit_log_permission` (ALV-713). `_history_query` and `has_review_history_permission`: Version rows of Individual Goal and KPI follow the goal's company rule (Version only, not Comment). | extend |
| `alvoraa_goals/hooks.py` | Two entries (query condition, has_permission) for Goal Progress Audit Log. | configure (hook) |
| 3 new test files in `alvoraa_portal/tests/` | `test_kra_scoring_190_lock.py` (9), `..._audit_scope.py` (7), `..._version_scope.py` (5). | |

No `.json`, no `patches.txt`, no field, no flag, no setting, no cache (OPS-2): **proven** by `git diff origin/dev --stat` (7 files, none of them JSON or patches). Rung of the cost ladder: new code in existing files.

## The Version probe (ALV-713)
**Proven leak, on this stack:** a user holding System Manager + HR Manager with a Company permission for A only listed the Version rows of company B's objective **and** B's measure. HR Manager without System Manager has no Version door at all (PermissionError), so the exposure was exactly the HR+SM person. Fixed with a clause (not a pin test). Version rows of a deleted goal stay readable by a System Manager who is not HR (their reach is unchanged).
Note for anyone testing Version rows: Frappe writes none while tests run unless `save(ignore_version=False)` is passed; my first probe saw nothing for that reason.

## Acceptance (the approved 00-impact-analysis, items 1, 2, ALV-713)
- Lock starts when the Appraisal exists: met. Test `..._after_the_appraisal_exists_the_person_cannot_cancel_restore_retype_move_or_delete` covers cancel and restore (portal `update_goal_status`), cancel of a measure (Desk-style save), retype and move (`update_goal`), take out of cycle (`set_cycle_membership`), delete a measure and an objective; before the Appraisal exists she can still tidy (own test); manager and HR can, HR of another company cannot; a cancelled Appraisal opens the lock; an old-model cycle is unchanged; changing the owner on the save does not escape; a refused cancel leaves the area figure unchanged (and the manager's cancel does move it).
- R16 skipped in By KRA, still on in the old model (pin test, calls `_items_for_review` with the held set patched).
- ALV-713: HR sees own company's rows only, Administrator and non-HR System Manager see all, HR with no scope gets `1=0` (hook output asserted literally, OPS-4c), single-row open refused, orphan row Administrator only, portal reader and our own `ignore_permissions` writes still work, both hook paths imported by `frappe.get_attr` (OPS-3).
- Not done by me, as agreed: item 3 (config), item 4 (read-only tenant reads, run at switch-on), item 5 (fresh independent security review). CXO audit-log sight: **not checked** (needs the CXO login's Company permission rows on the real sites; same count method as 178 doc 09).

## Break-tests (each: committed first, code broken, that test watched failing, file restored by `git checkout --`)
| Break | Failed (right reason) |
|---|---|
| `_after_approval` ignores the Appraisal | 3 lock tests |
| saved owner replaced by the edited one | owner-change test only |
| R16 skip removed | the R5-1 test only |
| membership ignores the Appraisal | the big refusal test ("PermissionError not raised" at the membership step) |
| `refuse_delete_after_readings` returns at once | the big refusal test, "PermissionError not raised" |
| audit query returns open | 3 audit tests |
| no-scope branch returns a subquery not `1=0` | the `1=0` test |
| `has_permission` returns True | single-row-open test |
| hook path misspelt | 5 audit tests incl. the import test |
| Version clause off | the HR+SM test |
| Version `has_permission` returns True | single-version-open test |
All eleven: **proven**. Tree clean afterwards (`git status`, diff against origin/dev = my 7 files).

## Test runs (stack 190-bench, site test_site)
| Run | Result |
|---|---|
| 3 new modules, alone, before commit and again after the rebase | 9 + 7 + 5 tests, all OK |
| `ci_test_part.py --app alvoraa_portal --part 4 --parts 6` at c43e8a40/0a15e9dc-before-rebase (9031c2f0). Holds `test_kra_scoring_178*` (5 files), my 3 files and 105 more | **2278 tests, 1 failing:** `test_portal_split_034...static_files_not_templates` (slice 188 files not on its allow list). Fixed upstream by e68aa469, which I then rebased on; the module is 12/12 OK after the rebase. 178 tests: all green in the part. |
| `ci_test_part.py ... --part 2 --parts 6` (holds `test_erpnext_integration_178`), after the rebase | **1445 tests, 11 failing, none in my area**: `test_frame_endpoint_registry_034` (1), `test_held_day_085` (6), `test_held_gaps_085` (3), `test_home_076` (1). **The same 11 fail with my four source files reset to origin/dev** (proven, re-run of those four modules). The held-day ones read repo scripts that are not in the container (inferred); not investigated further. |
| `bench run-tests --app alvoraa_goals` (CI's own step, goals tests) | 50 tests OK, 2 skipped |
Order independence: the new files ran alone (fresh state) and inside part 4 after the 178 files; both green. I did **not** re-order the part to run them literally first and last (not done, said so).
Not run: the other four portal parts, `hrms_test_site` doctype runs, any browser trace. Existing 178 tests needed no change.

## Seven dimensions, re-read against the written code
| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral/degrades slightly | One `exists` on Appraisal per locked-field save, cancel or delete (not per read). Audit log list as HR with scope: **118 ms for 1000 of 2000 rows vs 29 ms unscoped** (one run, local, proven); budget 2.5 s. No index added. Version list gains one subquery per goal doctype only for callers with a scope. |
| Security | improves | The proven score-lowering door is closed from the day the Appraisal exists; the audit log and the goal history no longer cross companies. Fails closed (no scope = `1=0`). |
| Reliability | neutral | No new exception path; orphan rows hide from HR, not Administrator. |
| Scalability | neutral | Bounded subqueries, same shape as the 178 goal rule. |
| Maintainability | improves | One more reason inside the one lock function; R16 clash removed. Cost: three refusal texts. |
| Data integrity | improves | No score input moves by the owner after the review exists; no cache, no migration, nothing to invalidate. |
| Compliance / privacy | improves | Audit rows and goal history hold old/new figures of named people, now company-scoped. Refusals log document names only (the existing `refuse` path). |

## What else moved
Two commits came in from others during the build: ddfc6b8f (ALV-743 KPI approve screen) and e68aa469 (slice 188 DocType in Desk, allow-list). Neither touches `hooks.py`, `kra_scoring.py`, `permissions.py` or `review_items.py` (read from `git diff --stat HEAD...origin/dev`). My 7 files are intact after the rebase (diff against origin/dev).

## Known gaps, labelled
- **Acceptable simplification:** an item taken **into** a By KRA cycle by the person after generation is not held (not in her five verbs). Creating a new objective after generation is also open (`is_new` returns early, as in 178). Say if she wants either closed.
- **Acceptable simplification:** `delete_kpi` for a manager with no reading still goes through `_require_can_edit_kpi` first (creator or HR); only the existing reading case has the manager bypass. Unchanged behaviour.
- **Intentional trade-off:** before HR generates the appraisals the person can still cancel an objective, and that cancelled objective is not copied into the review (her decision 1).
- **Intentional trade-off:** Version rows of a deleted goal are hidden from HR (not from Administrator or a non-HR System Manager). Goal comments (`Comment`) are not scoped; not a score input; not in scope.
- **Temporary debt:** the stack `190-*` is stopped, not removed, so a fix round needs no rebuild (volume `190-sites`); remove it after the review.
- **Not checked:** the portal screens for a locked objective on a phone (no browser trace; the refusal text reaches the page through the existing error path); CXO audit-log sight; the 11 failing tests above beyond showing they fail without my change.
