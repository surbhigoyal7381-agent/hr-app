# 179 KPI self-approval block (ALV-692): implementation notes

Built 14 Dec 2026 from the plan in `00-impact-analysis.md` and Surbhi's decisions in `00-STATUS.md`. Local only. Nothing pushed, nothing deployed.

**Risk tier 1.** Rung of the ladder: customisation of an existing hook (a new function on `before_validate` and `before_update_after_submit`, same shape as `kpi.refuse_rating_changes`). No new field, DocType, patch, permlevel, cache or job.

## Where it is built

| | Worktree | Branch | Based on | Commits |
|---|---|---|---|---|
| Dev | `.claude/worktrees/179-kpi-self-approval-block` | `slice/179-kpi-self-approval-block` | `origin/dev` `847ed447f` (rebased from `0476d26a1`; two 176 commits came in: a Desk-tile test and a docs line, neither touches my files) | `c2c0e6be2` code, `51c43b86b` tests and demo flags, then one docs commit (this file) |
| Hotfix | `.claude/worktrees/hotfix-179-kpi-self-approval-block` | `hotfix/179-kpi-self-approval-block` | `origin/main` `c9c4c3c2d` | `a920e556d` code (cherry-pick, clean), `fa2c6f759` main-only check-in change, `a729bd997` tests and demo flags (cherry-pick, clean), `fa6139a65` main-only test |

The hotfix commits `a920e556d` and `a729bd997` were cherry-picked from the dev commits before the rebase; the content of my files is the same as `c2c0e6be2` and `51c43b86b`.

## What was built, file by file

| File | Change | Why |
|---|---|---|
| NEW `alvoraa_goals/alvoraa_goals/controllers/approval_lock.py` | `refuse_self_approval` hook; `approver_kind`; `refuse_unless_approver` | The lock and the one approver rule |
| `alvoraa_goals/alvoraa_goals/hooks.py` | hook added to KPI `before_validate`, Individual Goal `before_validate` and `before_update_after_submit` (the last two became lists) | Wires the lock |
| `alvoraa_goals/alvoraa_goals/controllers/goal.py` | one flag line in `recalculate_progress` | The hourly job and `approve_evidence` still write the live number |
| `alvoraa_goals/alvoraa_goals/controllers/evidence.py` | `can_validate_evidence` uses `approver_kind` (Q4 approver rule) | Same manager-or-HR rule for evidence |
| `alvoraa_portal/alvoraa_portal/performance_api.py` | `approve_kpi_update` uses `refuse_unless_approver` and sets the flag; `get_kpi_update_log` `can_action` uses `approver_kind` | One rule; screen agrees with the server |
| `alvoraa_portal/alvoraa_portal/goals_api.py` | `submit_goal_update` no longer moves the goal (Q1); `approve_goal_update` moves it to the latest approved value, uses the shared rule, sets the flag; `set_goal_progress` refuses the goal's own person (Q2) and sets the flag; `get_goal_update_log` `can_action` uses `approver_kind` | Q1, Q2 |
| Tests | NEW `test_self_approval_block_179.py` (26 tests); flag or intent fixes in `test_goal.py`, `test_growth_screen_045.py`, `test_review_outside_010d.py`, `test_review_screens_010d.py`, `test_evidence_and_updates.py` | Proof, and old fixtures that wrote a score directly |
| Demo | `demo/seed_goals.py`, `demo/pp_jewellers/seed_performance.py` set the flag | Seeds write approved numbers. No new demo file, so no stub is needed on main. (`seed_performance.py` is an empty stub on main under `merge=ours`, so the cherry-pick correctly left it alone. `seed_goals.py` is real on main and got its two lines.) |
| Hotfix only: `goals_api.create_checkin` | stops copying the typed % complete onto the goal; note and outlook still save | See "Found on main" below |
| Hotfix only: `test_self_approval_block_179_main.py` | proves the above | |

## How the lock works

- On every save of a KPI or an Individual Goal, with no exemption for any role (Administrator included): `actual_value` (KPI), `actual_progress` and `progress_pct` (goal) must equal the stored values; a new row in `progress_log`, `progress_updates` or `evidence_items` must arrive Pending with no decision fields; an existing row's decision fields must equal the stored ones; once a row is Approved its `value` and date (`log_date`, or `extracted_date` for evidence) cannot change and the row cannot be removed.
- The server's own approve and recalculate code sets `doc.flags.alvoraa_approval_write`. A request cannot carry a flag (proved over HTTP, see below).
- On a breach: one refusal, HTTP 403, one security-log line (rule `SEC-3`, endpoint `approval lock`, doctype, document name). No names, values or comments.
- Approver rule (one place): the person's current manager (Active), or HR Manager or HR User in company and branch scope, not a leaver. Never the person themselves. System Manager alone is refused. System Manager with an HR role is held to their Company User Permissions. Copied from `goal_checkins.who_may_read` (slice 176); `goal_checkins.py` is not imported (it is not on main). **Temporary debt:** remove the copy when 176 is on main.

## Acceptance (the plan's R1 to R10)

| # | Result | Test |
|---|---|---|
| R1 own reading approve refused | proven | `test_alv692_employee_cannot_approve_own_reading`; HTTP `test_alv692_put_cannot_approve_own_reading_or_set_the_number` |
| R2 own KPI number | proven | `..._cannot_set_own_kpi_number`, `..._a_new_kpi_cannot_arrive_scored_or_approved` |
| R3 goal progress, goal rows, evidence rows (draft and submitted goal) | proven | `..._goal_progress_and_goal_rows_are_locked_draft_goal`, `..._goal_is_locked_when_submitted_too`, HTTP `..._put_cannot_set_goal_progress_or_approve_goal_rows` |
| R4 approved row value, date, removal; Pending row still editable | proven | `..._an_approved_reading_cannot_change_its_value_date_or_leave`, `..._a_pending_reading_can_still_be_edited_and_a_new_one_added` |
| R5 approval still works | proven | `..._manager_approves_and_the_live_number_moves`, `..._in_scope_hr_approves` |
| R6 other writers | proven | `log_kpi_progress` stays Pending; `approve_evidence`, `recalculate_progress` and the hourly job run and refuse nothing |
| R7 approvers | proven | own, other-company HR, System Manager alone, System Manager with HR role and no Company permission, suspended manager, HR who left: all refused. Manager and in-scope HR approve. Screen flag agrees (`..._the_screen_flag_matches_the_server_rule`) |
| R8 Q1 / Q2 | proven | `..._q1_a_pending_goal_update_does_not_move_the_goal_and_approval_does`, `..._q2_the_goals_own_person_cannot_type_their_progress_but_the_manager_can` |
| R9 no personal data in the log line | proven for the arguments passed to `log_refusal` (not read from the log file) | `..._the_refusal_log_line_carries_no_name_or_value` |
| R10 pin test | proven | `..._pin_the_guard_is_wired_into_the_hooks` |

Not met or not done: item 0.4 (HR company scope in Desk) is out of this slice by decision. The read-only "approved by the subject" check on aahr, teemac, tft and demo (Q7) is the orchestrator's, not run by me. The DPA line 658 is not edited.

## Break tests

Code was committed first.
1. Removed only the three hook lines from `hooks.py`, ran `test_self_approval_block_179`: 11 failures and 1 error out of 26. All four HTTP forged-save tests got 200 instead of 403 (the hole open again), and the in-process lock tests said "PermissionError not raised". Restored.
2. Reverted all 179 code (kept the tests): 16 failures and 1 error. Restored.
3. Hotfix: reverted only the `create_checkin` change, ran the main-only test: it failed (the old call is refused by the lock). Restored, passes. (That test first failed after restore because check-in rows survive deleted goals and the goal name is reused; the test now counts what the call adds and cleans up.)

## NFR re-assessment against the code written

| Dimension | Before | After | Note |
|---|---|---|---|
| Performance | n/a | neutral | One compare per KPI or goal save, using the copy Frappe already loaded. Approver rule adds 3 to 4 single-row reads per approval. Query count not measured with a profiler: **not checked** |
| Security | open | improves | Hole closed on REST, `frappe.client`, Desk, and the portal writers. No `ignore_permissions` added |
| Reliability | n/a | neutral, one risk | A server writer I missed would be refused loudly (403 and a log line), not silently. Writers walked: W1 to W5 and the hourly job ran in tests. 178's new writers must set the flag |
| Scalability | n/a | neutral | Per document, no loop over headcount |
| Maintainability | n/a | improves, with debt | One lock, one flag name, one approver rule replacing three copies. Debt: the copied 176 rule |
| Data integrity | drift possible | improves | Approved readings are immutable except by Reject and re-log; the live number moves only on approval. Existing data is not changed or found by the lock |
| Compliance / privacy | line 658 false | improves | No new personal data stored or logged |

## Found on main, not in the plan

`goals_api.create_checkin` exists on main (the portal calls it) and copies the typed % complete onto `goal.progress_pct`. It is the same hole and, with the lock, would have been refused for every check-in. On dev it was removed by slice 176. **On the hotfix branch only** I stopped it moving the goal's number (the note and outlook still save). This is a behaviour change on main that Surbhi did not decide; she should say yes or no before main.

## Other things that changed behaviour

- Old tests that wrote a score or an approved reading directly now set the flag, or (two cases) changed what they save: `test_review_outside_010d` saved `actual_value` to show "a fact still saves", now saves `description`; `test_review_screens_010d` saved `actual_value` as a fact, now sets the flag. These are intent-preserving but the test engineer should look at them.
- `test_evidence_and_updates.py` held string checks of the old role code; they now check the shared function.
- Administrator with no Company User Permission can no longer approve through the portal (CXO rule, same as 176).
- `get_pending_approvals` (the list of things waiting) was not changed. It may list an item that the new approver rule then refuses (for example for a suspended manager). **Not checked.**

## Tests run (the container is `a179-bench`, site `test_site`, built from the worktree; hotfix on `a179m-bench`, site `test_main`)

Dev branch (counts are "Ran N, result"):
`alvoraa_goals`: test_goal 6 OK; test_evidence 3 OK (2 skipped).
`alvoraa_portal`: test_evidence_and_updates 8; test_portal_security_010 45; test_alv589_independent_audit 51; test_growth_screen_045 23; test_send_self_review_045 33; test_goal_cycle_035 12; test_numbers_match_035 6; test_review_copies_010d 37; test_review_fixround2_010d 12; test_review_outside_010d 28; test_review_page_010d 26; test_review_screens_010d 39; test_review_line_hr_010d 9; test_goal_company_scope_045 14; test_home_076 6; **test_self_approval_block_179 26**; test_goal_checkins 49; test_goal_checkins_qa_176 42; test_desk_tiles_alv480 4: all OK.
Two modules fail on dev with and without my code (counts identical when I ran them with the 179 code removed): `test_review_fixround_010d` 38 run, 2 failures (pending-approvals counts); `test_proof_file_guards_alv636` 15 run, 3 errors (no Fiscal Year for 2026-11-20 in the test company). Not caused by 179.
`test_expense_evidence_081` 51 OK (it matched my field grep only by the word "Approved").

Hotfix branch (`fa6139a65`): the same 19 modules plus the main-only test, all OK except `test_proof_file_guards_alv636` 3 errors (same fiscal-year cause). `test_review_fixround_010d` passes 38 of 38 on main. 179's own file: 26 OK. Main-only file: 1 OK.

`scripts/check_app_integrity.py`: OK on both branches (1229 checks dev, 1213 main). JS tests: none touched.

## What else moved

Two 176 commits came in on rebase (`95d4a8db3`, `847ed447f`): a docs line and `test_desk_tiles_alv480.py`. Neither touches my files. I ran that test: 4 OK. The work board `.claude/work-in-progress.md` has no row for goals or KPIs. I did not edit any 178 file.

## Known gaps

- Doors with no hook (`frappe.db.set_value`, SQL, `db_set`) are not covered. A request cannot reach them for these doctypes (read in `frappe/client.py`, proven in the plan); other whitelisted Frappe methods (Data Import, workflow) **not checked one by one**; the HTTP tests tried `PUT`, `frappe.client.set_value` and `frappe.client.save`. **intentional trade-off**
- Existing forged rows in any tenant database are not found or fixed. Q7 covers that.
- Frappe version: the bench runs 16.35.0 in my stack; production version not checked.
- Hotfix site schema comes from the main-based code (`test_main`), so the second pass is a real main pass.
- Test containers were started by me and stopped at the end; the volumes remain.

---

# Fix round 1 (15 Dec 2026)

Review verdicts: security Block (F1 P0), code review ship-with-fixes. All fixes use the approved hook mechanism. No new decision.

## Commits

| Branch | Code | Tests and demo |
|---|---|---|
| Dev `slice/179-kpi-self-approval-block` | `9dcc4751d` | `e5c16be6a` |
| Hotfix `hotfix/179-kpi-self-approval-block` | `5fa9ec32a` (cherry-pick, no conflict) | `cc9e8ae9a` (cherry-pick, no conflict) |

Base for the dev round: `a209be4da`. Base for the hotfix round: `bb7fcd92f`. The `demo/pp_jewellers/seed_performance.py` edit is on dev only: it is an empty stub on main under `merge=ours`, and the cherry-pick correctly left it alone.

## What changed

| Finding | Fix | File |
|---|---|---|
| F1 (P0): a row saved on its own skipped the parent's lock | New `refuse_row_save`, registered as `before_validate` and `on_trash` on KPI Progress Log, Goal Progress Update and Goal Evidence. It refuses unless the server flag is set. Rows saved with their parent do not run these hooks, so the parent lock still checks them. | `approval_lock.py`, `hooks.py` |
| F2 / P2-1: a Pending value could be swapped before approval | Value and date (`extracted_date` for evidence) are frozen on every existing row, not only Approved ones. To correct, log a new reading. | `approval_lock.py` |
| F3: `set_goal_progress` had its own gate | Now `refuse_unless_approver`, the same rule as approving. System Manager alone, a leaver and a former manager are refused. | `goals_api.py` |
| P2-2: the "Save progress" box showed for the person's own goal | `get_goal_detail` now returns `can_set_progress` (the approver rule). The screen reads it instead of `can_edit`. Same lines on main. | `goals_api.py`, `portal.js` |
| P3-2: refusal text pointed at a Reject button that does not exist | Reworded: a logged reading's value and date cannot be changed here, log a new one, and tell HR if an approved reading is wrong. | `approval_lock.py` |

Demo: the two standalone `Goal Evidence` inserts in `demo/pp_jewellers/seed_performance.py` now set the flag.

## Tests

New in `test_self_approval_block_179.py` (now 38 tests; was 26): every row door over HTTP as the employee (v1 PUT, v2 PUT, `client.save`, `bulk_update`, `savedocs`, `set_value`), an Approved reading's value edit, POST of a new Approved row that names the manager, DELETE of an Approved row, goal update and evidence rows, HR Manager of another company at the row door, the portal still logging and approving, deleting a whole KPI still working, the row-hook pin test, Pending value and date frozen (flipped from "allowed"), Pending evidence value frozen, the refusal wording, the `set_goal_progress` rule (System Manager alone, System Manager with HR role and no Company permission, other-company HR, former manager, HR who left; the real manager still can), and the screen flag.

Per module, Ran (all OK unless noted):
- Dev (`a179-bench`, `test_site`): test_goal 6; test_evidence 3 (2 skipped); test_evidence_and_updates 8; test_portal_security_010 45; test_alv589 51; test_growth_screen_045 23; test_send_self_review_045 33; test_goal_cycle_035 12; test_numbers_match_035 6; test_review_copies_010d 37; test_review_fixround_010d 38 with 2 failures (the same 2 as before 179, not caused by it); test_review_fixround2_010d 12; test_review_outside_010d 28; test_review_page_010d 26; test_review_screens_010d 39; test_review_line_hr_010d 9; test_goal_company_scope_045 14; test_proof_file_guards_alv636 15; test_home_076 6; **test_self_approval_block_179 38**; test_self_approval_block_179_qa 16; test_goal_checkins 49; test_goal_checkins_qa_176 42.
- Hotfix (`a179m-bench`, `test_main`): the same list without the two 176 modules, plus the main-only check-in test: all OK, including `test_review_fixround_010d` 38 and `test_proof_file_guards_alv636` 15. 179 file 38, qa file 16, main-only 1.
- `scripts/check_app_integrity.py` OK on both branches.

## Break tests (code committed first, each restored with `git checkout --`)

1. Removed the six row-hook lines: 38 tests, 6 failures and 1 error. These are the row-door HTTP tests and the row-hook pin test. Proven.
2. Put back the "only Approved rows are frozen" condition: 2 failures (the Pending value test and the Pending evidence test). Proven.
3. Put back `set_goal_progress`'s old gate: 2 failures (the F3 test and the Q2 test). Proven.
Individual test names were not read out of the run output; I counted by group. The run was on the dev branch only. Not repeated on the hotfix branch (same code, `git diff` of the lock files between the branches is empty: inferred).

## Found while doing this, not fixed

- `goals_api.get_goal_detail` reads `e.extracted_amount` for each evidence row, a field Goal Evidence no longer has. It raises AttributeError for any goal that has an evidence row. Proven (my first box test hit it). Not caused by 179. It would make the goal detail panel fail for such goals: inferred. The box test uses a goal with no evidence rows. Needs its own ticket.
- D1 (the pending list) and the main check-in relabel were left alone as instructed.
- Data Import and `Version` history for row changes: still not checked.

## Fix round 2

Built on dev `3f4749c91` and hotfix `cc9e8ae9a`.

Commits, dev: `2b09b3eca` (code), `6b07ea32c` (tests and cleanup), `f443f9bcd` (one `ignore_permissions` flag), `389745643` (ceiling 11 to 12).
Commits, hotfix: `dba7eaf24`, `121c7ec75`, `ae6afab5d`, `6a31e768b` (ceiling 13 to 14), and `9e9c3daa1` (check-in label, main only).

- **N1.** `set_goal_progress` sets `ignore_permissions` once, after the approver rule passes. A manager can now set progress on a goal the employee created. The owner is refused with words. Tests: `..._n1_a_manager_may_set_progress_on_a_goal_the_employee_created`, `..._n1_the_employee_who_owns_the_goal_is_refused_with_words`, `..._n1_no_refusal_on_this_path_has_an_empty_message`.
- **N2.** The `f1g` test now commits its delete. Leftover "S179 KPI f1g" KPIs were deleted: 10 on `test_site`, 2 on `test_main`. A re-check found 0, and a re-run of the test left 0.
- **P4-a.** The refusal now says to ask the manager to reject a wrong waiting reading, then log a new one. Test `..._p4a_a_wrong_pending_reading_can_be_rejected_then_a_new_one_logged`.
- **P4-b.** With the row hooks removed from `hooks.py`: 6 failures and 1 error: `pin_the_row_hooks_are_wired` (error), `f1_a_new_approved_row_naming_the_manager_cannot_be_posted`, `f1_an_approved_readings_value_cannot_be_changed_through_its_row`, `f1_an_approved_row_cannot_be_deleted_on_its_own`, `f1_every_door_to_one_reading_row_is_refused`, `f1_goal_update_and_evidence_rows_are_closed_too`, `f1_hr_of_another_company_is_stopped_at_the_row_too`. The delete test failed with `202 not greater than or equal to 400` (the DELETE went through). With the hook it is 403.
- **Ceiling raised on purpose.** `TestSec16IgnorePermissionsCeiling` for `goals_api.py` went 11 to 12 (dev) and 13 to 14 (main). Its comment says "never raised". Surbhi should know.
- **Check-in label, main only.** `growth-modals.html` now reads "My estimate, % done (optional, does not change the goal)", and the error text in `portal.js` matches. It is template text, not a DocType label, so no patch. Dev has no `gp-checkin` input in that template (176 replaced it). Test: `test_alv692_a_checkin_form_label_says_the_percentage_does_not_change_the_goal`, break-tested.
- **Found, not fixed.** `get_goal_detail` raises `AttributeError: 'GoalEvidence' object has no attribute 'extracted_amount'` for a goal with evidence rows. It is older than 179 and needs its own ticket.
- **Full runs** with nothing else running: all modules OK on both branches. 179 file 42 tests, qa file 16, main-only file 2.
