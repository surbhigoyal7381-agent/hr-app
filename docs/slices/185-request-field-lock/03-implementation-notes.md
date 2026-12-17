# Slice 185 - implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/185-request-field-lock`, branch `slice/185-request-field-lock`, built on `origin/dev` `193f1c26f` (fetched again before building: nothing new came in, so no incoming diffs to read on `hr_api.py` or `held_day.py`). Local only. Nothing pushed, no migrate on any real site.
Test stack: my own `a185-bench` / `a185-db` / `a185-redis`, bind-mounting this worktree, with `test_site` cloned from the stopped a177 volumes (a177 itself never started). Frappe v16.35.0.

## What was built

| File | Change | Mechanism |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/held_day.py` | `PROOF_LEVEL = 1`; `"permlevel": PROOF_LEVEL` on the three HR proof fields; `_open_proof_level()` called from `after_migrate` | Configure: Custom Field property + Custom DocPerm read rows through `add_permission` |
| `alvoraa_portal/alvoraa_portal/hr_api.py` | `_require_hr(endpoint)` now calls `access.refuse("Not permitted", "SEC-10", endpoint)`; the 5 callers pass their name | Extend: one existing function |
| `tests/test_request_field_lock_185.py` (new, 7 tests) | ALV-701 | |
| `tests/test_require_hr_log_185.py` (new, 3 tests) | ALV-700 | |
| `tests/test_attendance_proof_103.py` | `test_ac27`: only the stamp case still raises (see below) | |
| `tests/test_frappe_api_calls.py` | the 2 direct `_require_hr` calls pass an endpoint | |

Not touched: `attendance_levels.py` (slice 177 is editing it), `attendance_proof.py`, `attendance_correction.py`, any JS.

## Decisions applied
D1 manager proof fields not locked (test T7 pins that). D2 audit run by the main session. D3 silent reset accepted. D4 rule `SEC-10`, words "Not permitted".

## Red then green
Tests were committed first (`d943340ce`) and run on the unfixed code:
- `test_request_field_lock_185`: 7 run, **T1, T2, T3, T4, T6 failed** for the right reason (fields present in the employee's list and document; filter matched; permlevel 0; hand edit raised). T5 and T7 passed on purpose: they are guards.
- `test_require_hr_log_185`: HR User test **failed** (`got = []`, no line written). The other two passed on purpose (they guard the HR Manager path and the store HR Manager path, which already logged `030-D4`).
After the fix (`6f6be32c7`): 7/7 and 3/3 green.
Break-tests after commit: (a) removed the `add_permission` call, T5 failed ("None != HR login"); (b) set permlevel 1 on `alvoraa_mgr_proof_by` in the DB, T7 failed. Both restored.

## Rehearsal (own stack only)
- Frozen site (the test site had 5 Custom DocPerm rows): `after_migrate` gave the three fields permlevel 1 and added level-1 read rows for HR Manager, HR User, System Manager. The 5 level-0 rows were unchanged.
- Unfrozen site (script deleted the custom rows, then rolled back): standard rows 4; after two migrates, 7 custom rows = the 4 standard rows copied + 3 level-1 rows. Level-0 rows equal the standard ones. No duplicates after the second run. The doctype becomes frozen, as expected.

## Things the build found
1. **DTC's Location Manager and Payroll team hold `submit`, so the rule gives them level-1 read** (from the main session's audit of 17 Dec). Intended: they decide requests, and without it their approval list would show "attached" instead of "verified". They stay limited by their own scope (Branch User Permission). No DTC special case in code. **Please confirm.** If not wanted, the alternative is a fixed list of three roles.
2. An employee's hand edit of `alvoraa_proof_verified_by/on` is now put back silently (decision D3). `test_ac27` kept its stamp case (still raises) and lost the two verified cases; T6 covers them.
3. Three existing tests (`test_attendance_proof_103::test_the_three_row_states...`, two in `_103_b`) failed on the cloned site because it holds 355 old Waiting requests and `to_review` is capped at 50, oldest first. **Not caused by this change**: they failed with the lock reverted in the DB too. After setting the old rows to Withdrawn on my own copy they pass with the lock on.
4. `test_t5` adds a role and user and removes them again; Custom Field creation commits, so it cleans up by hand.

## NFR, against the code written
Performance neutral. Security improves (employee list/REST read, and the filter oracle). Reliability: a role given `submit` later has no level-1 row until the next migrate (shows "attached", never an error). Observability: improves for ALV-700; degrades for an employee's hand edit of a locked field (silent). Compliance improves. Other three neutral.
Queries: no new query on any request path. Migrate adds 3 Custom Field updates and up to 3 DocPerm inserts, once.
Privacy: the new log lines carry user id, endpoint, rule only (test checks the key set).

## Known gaps
- Manager proof fields still readable by the employee through the list API (D1, intentional trade-off). Fix needs the employee's own readers changed (separate slice).
- Decline reasons (R3b) left to the row-scope audit.
- Rollback needs a one-migrate change to permlevel 0 plus deleting the level-1 rows; reverting code alone does not undo it.

## Test runs (one module at a time, `bench --site test_site run-tests --app alvoraa_portal --module ...`)
| Module | Result |
|---|---|
| test_request_field_lock_185 (new) | 7, OK |
| test_require_hr_log_185 (new) | 3, OK |
| test_attendance_proof_103 | 27, OK (after clearing the old queue rows, see finding 3; 1 error before that) |
| test_attendance_proof_103_b | 24, 2 errors before clearing the old queue rows; the two re-run alone, OK |
| test_attendance_proof_103_c | 11, OK |
| test_frappe_api_calls | 4, OK |
| test_org_setting_scope_030 | 6, OK |
| test_levels_177 | 43, OK |
| test_levels_177_fixes | 28, OK |
| test_levels_177_views | 24, OK |
| test_levels_177_http | 7, OK |
| test_levels_177_qa | 26, OK |
| test_attendance_correction | 151 OK (plus a second part, 19 OK) |
| test_decline_scope | 11, OK |
| `scripts/check_app_integrity.py` | 1250 checks, OK |

**Not run, stopped for time (each takes 10-20 minutes here):** test_withdraw_after_decline (started, stopped), test_permission_health_048, test_held_day_085, test_punch_fix_087, test_punch_fix_087_proof, test_punch_fix_simplify, test_punch_fix_simplify_qa, test_admin_call_paths, test_portal_call_paths, test_personas_012, test_leader_settings_012, test_employee_window_084_independent, test_late_minutes_017, test_levels_177_spike. The two modules most likely to be touched (the three 103 files and the 177 files) did run. The 103 and 103_b whole-module runs were made before the old queue rows were cleared; the three failing tests were re-run alone and pass. The whole 103_b module was not re-run after the clearing.
- No JS changed, so no DOM tests.

## Round 2 (after the architect review, 17 Dec)

**m1 and the nit (code).** `_require_hr(endpoint=None)` in `hr_api.py`. A caller that passes an endpoint gets the refusal logged; the four read endpoints (`get_org_setting`, `get_attendance_rule_switches`, `hr_document_compliance`, `get_policy_compliance`) call it with no argument, as they did before, so an HR User who only opens Organisation Settings writes no line (the rule at `frame_api._may_save_settings`). Only `set_org_setting` passes its name. I picked this over "do not call the reads for roles the screen knows are refused" because it is a smaller change (4 call sites go back to the original text) and needs no screen change. Rule id is now `185-SEC-10` (slice-prefixed like `030-D4`; a search for `SEC-10` no longer hits `099-SEC-10`). `test_frappe_api_calls.py` is back to its original text. The test `test_an_hr_user_is_refused_on_all_five_but_only_the_write_is_logged` replaces the old five-lines test; it fails on the previous code (5 lines instead of 1, old rule id). Commit `17f4c688d`.

**m2.** On DTC, HR Manager and HR User both hold `submit` (main session's read-only check), so the two ways of deciding "who is HR" agree there. Noted, no change.

**m3, rollback rehearsal on a185.** Order: permlevel back to 0 first, then delete the level-1 rows.
1. locked: employee sees 0 of the 3 fields, HR Manager sees 3.
2. permlevel back to 0: employee sees 3, HR Manager sees 3.
3. 3 level-1 rows deleted: employee 3, HR Manager 3. The 5 level-0 rows were unchanged.
4. migrate again: relocked, employee 0, HR Manager 3.
HR never loses sight of the fields in this order (the reverse order, rows first, would blind HR while the fields are still locked: inferred, not run).

### Test runs, round 2 (a185, one module at a time; counts are exact)
| Module | Result |
|---|---|
| test_attendance_proof_103_b (whole module) | 24, OK |
| test_withdraw_after_decline | 6, OK |
| test_permission_health_048 | 16, OK |
| test_held_day_085 | 52, **6 failures, not mine** (below) |
| test_punch_fix_087 | 134, OK |
| test_punch_fix_087_proof | 8 of 11 tests pass, run one by one. The 3 AC-81 tests do not finish in 7 minutes (below) |
| test_punch_fix_simplify | 40, OK |
| test_punch_fix_simplify_qa | 20, OK |
| test_admin_call_paths | 13, OK |
| test_portal_call_paths | 7, OK |
| test_personas_012 | 17, OK |
| test_leader_settings_012 | 14, OK |
| test_employee_window_084_independent | 18, OK |
| test_late_minutes_017 | 4 OK, plus a second part of 26 OK |
| test_levels_177_spike | 9, OK |
| test_org_settings_allowlist_012 (added by the review) | 10, OK |
| test_frame_api_034 | 34, OK |
| test_org_attendance_switches (added by the review) | whole module does not finish: class `TestSyncSiteDoesNotHideThem` ran 40 minutes with 75,000 rows modified. The 7 tests that call the changed code (`TestOnlyHrReadsAndChangesThem`, `TestAStoreHrPersonSeesThemGreyedOut`, `test_the_portal_sees_them_on_once_hr_turns_them_on`) were run one by one: 7, OK |
| test_require_hr_log_185 / test_request_field_lock_185 / test_frappe_api_calls / test_org_setting_scope_030 (after the m1 change) | 3 / 7 / 4 / 6, all OK |

**test_held_day_085, 6 failures, proven not mine.** I made a scratch commit that restores the original `held_day.py` and `hr_api.py`, put the Custom Field and DocPerm rows back to permlevel 0 and no level-1 rows, and ran the 6 failing tests alone: **all 6 fail the same way** on the original code. Cause: the tests look for the backfill script at a repo path (`backfill_script_path`, `test_held_day_085.py:37`) that is not inside the container, because only the three app folders are mounted. The scratch commit (`9ea2a0310`) was then reverted (`11c25edd8`); the code is identical to `17f4c688d`.

**AC-81 tests in test_punch_fix_087_proof (3).** They call Frappe's `process_auto_attendance()` for the shared test shift, which here walks the whole cloned site (many employees and check-ins left by earlier runs). None of the three finished in 7 minutes, twice. They touch attendance processing, not these fields or `_require_hr`. I did **not** run them on the baseline code, so "not mine" is **inferred**, not proven.

Also: the m1 commit also removes the `_require_hr("...")` text from `test_frappe_api_calls.py`.
