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

---

## Round 2 (21 Dec 2026): architect F1 and ALV-746 (security M1, M2)

**Built on:** the same worktree and branch, rebased on `origin/dev` 1fe10e67. What came in during the round: 1fe10e67 (slice 188, one test file `test_attendance_waiver_188.py`). Nothing in my files. Stack `190-*`, site `test_site`. Commits: 12b2ad50-equivalent F1, 3a59d076-equivalent ALV-746 and a small subtract commit (hashes changed by the rebase; read `git log`). Not pushed.

### Fix 1 - the lock follows what the score reads (F1)
- `kra_scoring.py`: new `_by_kra_cycles` gives the By KRA cycles an item counts in: its own and, for a measure, its objective's. `_after_approval` locks if the review has started in any of them, or a reading counts. `refuse_changes_after_approval` asks about the **saved** place and the **new** place. `refuse_delete_after_readings` passes the objective. `refuse_membership_change` has a `target_cycle` and checks current, target and objective cycles; its two texts now say "moved into or out of the cycle".
- `performance_api.set_cycle_membership`: passes the target cycle when adding (the only caller; grep: 1 call in non-test code).
- Manager and HR still exempt (`may_change_after_approval` unchanged). Old-model cycles unchanged (the helper returns no cycle for them). A brand-new objective after generation is still allowed (pinned by a test).
- Tests (`test_kra_scoring_190_lock.py`, class `TestWhereTheScoreReadsFrom`): (a) move a goal and a measure into the cycle, (b) cancel and delete a measure with an empty cycle under a By KRA objective, (c) re-parent a measure; plus "before the appraisal she may still add her own work" and "new objective still allowed". **Proven failing before the fix:** with the two files put back to their pre-fix text, (a), (b) and (c) fail with "PermissionError not raised". Narrower breaks: target cycle ignored fails only (a); objective's cycle ignored fails (b) and (c); new place ignored fails only (c).

### Fix 2 - ALV-746 (M1, M2)
- `hr_api.get_employee_goals_for_manager`, `get_goal_comments`, `add_goal_comment`: HR outside the direct line goes through `_hr_target_employee`, as `get_goal_detail` does. Direct reports and the owner work as before.
- `permissions._history_query` now applies the goal clause to **Comment** as well as Version; `has_review_history_permission` applies the goal rule to Comment rows about goals and measures (Version writes still refused; Comment writes follow the goal's scope rule, so a Desk comment on a goal you can read still works). Comment about any other doctype: unchanged (a test lists an Employee comment for the HR+SM user).
- **Hooks on Comment in other apps (proven by grep of every `hooks.py` in the container's apps and the worktree):** `alvoraa_portal` has its own `comment_query_conditions` and `comment_has_permission` (`advance_access`); `hrms` has a doc_event only. Frappe applies each app's query conditions together (all must hold) and every `has_permission` hook must allow, so mine only narrows further. I did not read `advance_access` itself: **not checked** how its rule reads for goal comments (it can only narrow).
- Tests (`test_kra_scoring_190_portal_scope.py`, 7): HR of A refused for a B employee, B goal comment read and add; allowed for A; direct report allowed; no-scope HR gets nothing; HR+SM lists A's goal comments only, single B comment refused, other-doctype comment unchanged, Administrator and plain SM see all. **Break-tests, each failing for the right reason:** all of fix 2 reverted (4 fail); M1 line only; `get_goal_comments` only; `add_goal_comment` only; Comment scope back to Version-only; Comment `has_permission` off. My first extra guard for a goal that does not exist turned out redundant (the company check already refuses it), so I deleted it; that test stays as a pin and fails only when the check is missing altogether (proven in the all-reverted run).

### Runs (stack 190-bench, site test_site, after the rebase)
All proven: the 4 slice 190 modules (14 + 8 + 7 + 7) OK; `bench run-tests --app alvoraa_goals` 50 OK, 2 skipped; `test_kra_scoring_178` (17), `_access` (32), `_page` (9), `_qa` (5), `_review` (35), `test_endpoint_entitlement` (13), `test_review_page_010d` (26), `test_review_screens_010d` (39), `test_review_copies_010d` (37), `test_portal_security_010` (45): all OK. `scripts/check_app_integrity.py`: OK (1323 checks). **Not run:** the full CI parts again (part 4 held the 178 files in round 1 and the changed files since are only the ones above); the browser.

### Seven dimensions for round 2
Performance: neutral for the lock (a measure's save now reads its objective's cycle once, only when a locked field changed); **degrades slightly** for Desk Comment lists: each list call by a non-Administrator now builds the goal scope (descendant walk) for two doctypes, not measured. Security: improves (closes F1 a/b/c and M1/M2). Reliability: neutral. Scalability: neutral. Maintainability: neutral (one helper). Data integrity: improves (the score cannot be raised by moving or cancelling what it reads). Compliance/privacy: improves (goal comments and goal lists stay in their company).

### Known gaps
- **Acceptable simplification:** a new objective or a new measure after generation is allowed (NOT decided by Surbhi yet; open decision D1 in 05p, corrected 21 Dec).
- **Not checked:** how `alvoraa_portal.advance_access.comment_query_conditions` treats goal comments; the m1 (audit rows creatable by a System Manager) and m2 (Audit Trail page) items from the security review, which were not in this round.

---

## Round 3 (21 Dec 2026): security R2-1, the HR + System Manager gap in the three goal calls

**Built on:** the same worktree and branch, rebased on `origin/dev` 45d413dc. **What came in:** about 100 commits of slice 189 (joiner hand-over, ALV-733) and two CI commits (c81a1912, d63a378a). Among the files they touch are `alvoraa_portal/hooks.py` and `hr_api.py`; neither collided with my lines (rebase was clean, proven by the rebase result and the tests below). Not pushed.

**Cause (proven by reading `approval_lock._in_hr_scope` and `access.py` 322-323):** `_hr_target_employee` goes through `employee_in_scope`, which lets any System Manager reach every employee. So an HR login that also holds System Manager, with a Company permission for A only, passed for company B in `get_employee_goals_for_manager`, `get_goal_comments` and `add_goal_comment`.

**Fix:** one small helper in `hr_api.py`, `_hr_goal_target(employee_id, endpoint)`. It runs the old check first, then `approval_lock._in_hr_scope(employee_id, user)` (name and signature read: `(subject, user)`), which holds HR + System Manager to their Company permissions and Branch limits. Administrator is skipped, as before, because `_in_hr_scope` would refuse an Administrator with no Company permission rows. The three calls use it. `_hr_target_employee` and `access.py` are untouched; their other callers (grep: 6 in `hr_api.py`) behave as before.

**Tests (`test_kra_scoring_190_portal_scope.py`, class `TestHrWhoIsAlsoSystemManager`, 2 new):** HR + System Manager with Company permission for A only is refused for company B in all three calls (and nothing is written by the add), and allowed for company A in all three. The plain-HR, direct-report and no-scope tests from round 2 are unchanged and still green.
**Break-tests (proven):** scope check in the helper off, and each of the three calls put back to `_hr_target_employee` one at a time: the new refusal test fails each time with "PermissionError not raised".

**Runs (stack 190-bench, after the rebase, all proven):** the four 190 modules 14 + 8 + 7 + 9, all OK; `bench run-tests --app alvoraa_goals` 50 OK, 2 skipped; `scripts/check_app_integrity.py` OK. `test_portal_security_010`: 45 OK, plus one failure, `test_sec16_ignore_permissions_does_not_grow`, which counts `ignore_permissions` per file and names `joiner_housekeeping.py` (7, ceiling 6). That file belongs to the incoming slice 189 and none of my commits touch it; **not run on a clean origin/dev** (inferred pre-existing).

**Her decisions D1 and D3** (new objectives stay allowed; the stricter move-in rule accepted): no code change, as asked.
