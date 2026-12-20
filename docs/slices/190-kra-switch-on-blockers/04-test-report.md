# Slice 190 - test report (ALV-719 items 1-2, ALV-713)

Tier 1. Run 21 Dec 2026 on the engineer's own stack `190-bench` / `190-db` / `190-redis`, site `test_site`, schema from this branch (code = origin/dev e68aa469 + slice commits). Nothing pushed, no deploy, no `hrlocal-*` touched. Stack stopped, not removed. Labels: **Ran** = I ran it; **Proven** = failed without the fix, passed with it; **Inference**; **Not run**.

**Verdict: Pass.** No defect found in the slice. Two things were not run to the end (below).

## Not run, or not finished (top, as required)
1. **CI part 4 did not finish.** I started `ci_test_part.py --part 4 --parts 6` and stopped it myself after **851 tests passed, 0 failed, 0 errors** (about 35 of 113 files; the run slowed to about 4 tests a minute). All 5 `test_kra_scoring_178*` files and all 3 `test_kra_scoring_190*` files were inside that portion. The engineer's earlier full part-4 figure (2278 tests, 1 failing, since fixed by e68aa469) is **their number, not mine**.
2. **CI part 2 not run as a whole.** I ran the files in it that matter one by one (table below).
3. Other four portal parts, browser trace of a locked objective on a phone, the CXO login's real Company rows on DTC/Grace: **not run / not checked**.

## Tests added by me (committed 42177e76)
| Test | What it pins |
|---|---|
| `version_scope`: probe test now also lists A's **KPI** | HR+System Manager for A sees A's objective and A's measure history, not B's objective or B's measure |
| `..._with_no_company_permission_reads_no_goal_history` | SM+HR with no Company permission gets nothing, list and single open |
| `..._hr_with_permission_on_both_companies_reads_the_history_of_both` | the "CXO" shape (HR role, Company rows for A and B) sees both. The code has no CXO role; I used this shape [inference] |
| `..._opening_one_version_of_another_company_is_refused` | extended: A's KPI opens, B's objective and measure are refused |
| `audit_scope`: `..._hr_with_permission_on_both_companies_reads_the_rows_of_both` | same for the audit log |

## Break-tests (committed first, source edited, test watched, `git checkout --` restored; tree clean after)
| Break | Failed, and why |
|---|---|
| Version clause off (`for dt in ()`) | **Proven.** 2 fail: the probe test (B's rows appear: "Items in the first set but not the second") and the no-scope test. 5 pass (they do not depend on it). Version suite: 7 pass with the fix, 2 fail without |
| Version `has_permission` returns True | 2 fail: single-open refusal ("PermissionError not raised") and no-scope open |
| Lock ignores the Appraisal (`_after_approval`) | 3 lock tests fail |
| Lock uses the **edited** owner, not the saved one | only the owner-change test fails |
| R16 skip off (`if False and ...`) | only `..._r51_an_objective_held_by_an_old_review_is_not_copied...` fails |
| `refuse_membership_change` ignores the Appraisal | the big refusal test fails at the membership step |
| Audit-log query returns `""` (open) | 3 audit tests fail incl. the literal `'' != '1=0'` |
These are 7 of the engineer's 11 plus the new Version ones. The other engineer break-tests I did not repeat.

## Coverage of the asked points
| Point | Test(s) | Result |
|---|---|---|
| Employee cannot cancel, restore, delete, retype, move, take out of cycle once Appraisal exists | `test_alv719_r52_after_the_appraisal_exists_...` | Ran, pass |
| Same save changing the owner does not escape | `..._saved_owner_decides...` | Proven (break above) |
| Manager and HR still can; HR of another company cannot | `..._manager_and_hr_still_can...` | Ran, pass |
| Before the Appraisal exists, employee can | `..._before_the_appraisal_exists_...` | Ran, pass |
| Cancelled Appraisal opens the lock; old model unchanged | two tests | Ran, pass |
| Refused cancel leaves the area figure unchanged | `..._leaves_the_area_figure...` | Ran, pass |
| R16 skipped in By KRA; old model still copies | `r51_...` x2 (the old-model one is the pin) | Proven for the skip; pin passes |
| ALV-713 audit log: own company, none gives `1=0`, both-company HR sees both, Administrator/non-HR SM see all, single open, orphan row | 8 audit tests | Ran, pass |
| ALV-713 Version rows | 7 version tests | Proven |

**Gap in one test (P4):** the "cannot cancel, restore, retype, move, delete" assertions are one test run in sequence, so a break in an early step hides the later ones. I broke the membership step and it was caught; I did not break each verb alone. Inference: each verb goes through the same `_after_approval`, which break 1 covers.
**CXO:** no CXO role exists in the code; the two-company HR test stands in. Real DTC/Grace CXO rows: **not checked**.

## Runs
| Command | Result |
|---|---|
| `bench --site test_site run-tests --app alvoraa_goals` | **Ran 50, OK, 2 skipped** |
| the three 190 modules, final state | 8 + 9 + 7 = **24 pass** |
| part 4 (stopped) | **851 pass, 0 fail, 0 error**, not finished |
| neighbours that call the changed code: test_endpoint_entitlement 13, test_portal_call_paths 7, test_portal_security_010 45 (+5 second batch), test_review_page_010d 26, test_review_screens_010d 39 (+1), test_review_copies_010d 37, test_goal_company_scope_045 14, test_erpnext_integration_178 15 | **all OK** (both batch summaries read) |
| `python3 scripts/check_app_integrity.py` | **OK, 1323 checks** (the doctype-shadowing check was skipped: no bench on the host) |

## The 11 part-2 failures: confirmed on clean origin/dev code
I put the four source files (`hooks.py`, `kra_scoring.py`, `permissions.py`, `review_items.py`) back to origin/dev, re-ran the four modules, then restored (tree clean, diff against origin/dev is my files only). **Same 11 fail with and without the slice. Ran.** With the slice: same 11.
| Module | Failing | Reason (read from the output) |
|---|---|---|
| test_frame_endpoint_registry_034 | `test_every_other_way_past_the_permission_layer_is_declared` | list of declared bypasses differs (`frappe.get_all` count). Cause not investigated |
| test_held_day_085 (6) | `test_it_refuses_any_other_site_and_a_repo_undo_file`, `test_undo_puts_back_only_rows_that_are_still_held`, `test_a_day_in_a_submitted_slip_is_not_held_by_the_backfill`, `test_backfill_end_to_end_dry_run_then_apply_then_undo`, `test_hold_then_rerun_finds_nothing_then_undo_restores`, `test_the_test_hook_still_refuses_every_other_site` | "the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py": the container has no `scripts/` folder. Local-only, not a code fault |
| test_held_gaps_085 (3) | `test_a_company_with_the_switch_off_is_never_touched`, `test_a_one_punch_absent_day_from_the_real_job_is_a_candidate_and_only_november_is`, `test_ac62_a_day_inside_a_submitted_slip_is_skipped` | same missing script |
| test_home_076 | `test_the_part_list_did_not_change` | list of portal parts now has `waiver_requests` that the test does not expect. Inference: slice 188's page; not checked against 188's commit |
CI has `scripts/` on disk, so the 9 script ones should pass there [inference, not run]. The frame-registry and home_076 ones may fail in CI too; they are not caused by this slice.

## Parallel work
`git fetch origin`: nothing new on origin/dev beyond e68aa469. Files touched by the slice: `hooks.py` (hot file), `kra_scoring.py`, `permissions.py`, `review_items.py`. Own stack only; no other session's bench used.

## Subtract pass
I did not add a file; I extended the engineer's two. Removed nothing; the existing tests are each tied to a promised behaviour.

## Human checklist (not automated)
Phone-width Goals page for a locked objective (refusal text shows); switch-on reads Appendix A and the access-loss count on DTC and Grace, each on her word; CXO audit-log sight on the real sites.
