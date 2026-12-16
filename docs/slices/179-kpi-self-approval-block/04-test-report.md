# 179 KPI self-approval block (ALV-692): test report

Written 15 Dec 2026 by the test engineer. Risk tier 1. Local only: nothing pushed, nothing deployed, nothing run on dev or production.

## Verdict: PASS, with known defects (none of them in the lock itself)

| | |
|---|---|
| Dev branch `slice/179-kpi-self-approval-block` | **Pass.** 29 modules plus the whole `alvoraa_goals` app, all green except one module that fails for a local-site reason (below). |
| Hotfix branch `hotfix/179-kpi-self-approval-block` | **Pass.** 29 modules plus `alvoraa_goals`, all green, including the main-only test. |
| Main-only change (`create_checkin` no longer moves the goal number) | **Tested and works, but Surbhi has not decided it.** Break-tested: without it, every check-in on main is refused outright (see section 6). |

No stop-the-line finding (no leak, no bypass found). Two things Surbhi should know before main: section 5 (the pending list shows items the new rule then refuses) and section 6 (the main-only behaviour change).

## 1. What I ran, where, on which code

All numbers are from runs I did on 14 to 15 Dec 2026 (container clock, UTC). The runner is `bench --site <site> run-tests --app <app> --module <module>`, one module at a time, one run at a time (own stack, no other session on it).

| | Dev branch | Hotfix branch |
|---|---|---|
| Container | `a179-bench` | `a179m-bench` |
| Site | `test_site` | `test_main` |
| Code on the site | worktree `.claude/worktrees/179-kpi-self-approval-block`, HEAD `601b6581b` (code `c2c0e6be2`, engineer's tests `51c43b86b`, my tests `c5a639b24` and `601b6581b`) | worktree `.claude/worktrees/hotfix-179-kpi-self-approval-block`, HEAD `bb7fcd92f` (main `c9c4c3c2d` + `a920e556d`, `fa2c6f759`, `a729bd997`, `fa6139a65`, and my two tests cherry-picked clean as `571a363bb` and `bb7fcd92f`) |
| Database / redis | `a179-db` / `a179-redis` (shared by the two benches, so I ran them one after the other, never together) | same |

I did not touch `hrlocal-*`, `a176-*`, `a178-*`, `alv659-*`, `gci-*`, no `docker cp` into `hrlocal-bench`. I did `docker cp` three small scratch scripts into my own `a179-bench` / `a179m-bench` (`/tmp/*.py`), nothing into the apps. No push, no migrate, no deploy.

### Result per module

Format: tests run, result. A module with two lines had two batch summaries (the second is the small "old frappe test class" batch); I read both.

| Module | Dev | Hotfix |
|---|---|---|
| `alvoraa_goals` (whole app) | 18 OK (2 skipped) | 18 OK (2 skipped) |
| test_evidence_and_updates | 8 OK | 8 OK |
| test_portal_security_010 | 45 + 5 OK | 45 + 5 OK |
| test_alv589_independent_audit | 51 OK | 51 OK |
| test_growth_screen_045 | 23 OK | 23 OK |
| test_send_self_review_045 | 33 OK | 33 OK |
| test_goal_cycle_035 | 12 OK | 12 OK |
| test_numbers_match_035 | 6 + 7 OK | 6 + 7 OK |
| test_review_copies_010d | 37 OK | 37 OK |
| test_review_fixround_010d | 38 + 6 OK (see 3) | 38 + 6 OK |
| test_review_fixround2_010d | 12 + 3 OK | 12 + 3 OK |
| test_review_outside_010d | 28 OK | 28 OK |
| test_review_page_010d | 26 OK | 26 OK |
| test_review_screens_010d | 39 + 1 OK | 39 + 1 OK |
| test_review_line_hr_010d | 9 + 1 OK | 9 + 1 OK |
| test_goal_company_scope_045 | 14 OK | 14 OK |
| test_home_076 | 6 + 18 OK | 6 + 18 OK |
| **test_self_approval_block_179** (engineer) | **26 OK** | **26 OK** |
| **test_self_approval_block_179_qa** (mine) | **16 OK** | **16 OK** |
| test_self_approval_block_179_main (main only) | not on dev | 1 OK |
| test_goal_checkins, test_goal_checkins_qa_176, test_goal_checkin_rows_663 (176, dev only) | 49 + 6, 42, 7 OK | not on main |
| test_desk_tiles_alv480 | 4 OK | 3 OK |
| test_count_matches_list_045 | 2 OK | 2 OK |
| test_inbox_parts_042 | 32 OK | 32 OK |
| test_notices_076 | 30 OK | 30 OK |
| test_replacement_plan_065 | 74 OK | 74 OK |
| test_kra | 21 OK | 21 OK |
| test_proof_file_guards_alv636 | 15 OK | 15 OK |
| test_expense_evidence_081 | **51 run, 1 ERROR** (see 3) | 51 OK |

I added six modules the engineer did not list, because they read goals, KPIs or the pending-approvals count: test_count_matches_list_045, test_inbox_parts_042, test_notices_076, test_replacement_plan_065, test_kra, test_goal_checkin_rows_663 (dev). All green.

**Not run:** the whole `alvoraa_portal` app (CI splits it in six parts of about 19 minutes; I ran the 29 modules that touch these fields, not the other roughly 250). Left to CI. `scripts/check_app_integrity.py` not re-run by me (the engineer reported OK on both). JS and DOM tests: none touched, none run.

## 2. Requirement coverage (R1 to R10 in the impact analysis, section 9)

"Proven" means I watched the test fail with the fix switched off and pass with it on (method in section 4).

| Req | What it must do | Test(s) | Result | Proof |
|---|---|---|---|---|
| R1 | Employee cannot approve own reading | engineer: `test_alv692_employee_cannot_approve_own_reading`, HTTP `put_cannot_approve_own_reading_or_set_the_number`, `frappe_client_set_value_and_save…`; mine: `desk_savedocs…`, `client_set_value_on_the_child_row…`, `bulk_update…`, `frappe_client_insert…` | pass | Proven for mine (hook off: 6 of the 8 HTTP and in-process refusal tests fail). Engineer's file not break-tested by me with the hook off [not run] |
| R2 | Cannot set own number; new KPI cannot arrive scored or approved | engineer `employee_cannot_set_own_kpi_number`, `a_new_kpi_cannot_arrive_scored_or_approved`; mine `frappe_client_insert…`, `bulk_update…` | pass | Proven for mine |
| R3 | Goal progress and goal rows, draft and submitted | engineer `goal_progress_and_goal_rows_are_locked_draft_goal`, `goal_is_locked_when_submitted_too`, HTTP `put_cannot_set_goal_progress…`; mine `put_cannot_approve_an_evidence_row_on_a_goal`, `put_on_a_submitted_goal_cannot_set_progress` | pass | Proven for the draft goal and the evidence row. **The submitted-goal PUT is refused by Frappe itself, not by our hook** (it still passed with the hook off). It proves the number does not move; it does not prove our hook. Label: framework protection, as the plan predicted |
| R4 | Approved row cannot change value, date, or leave; a Pending row still can | engineer `an_approved_reading_cannot_change…`, `a_pending_reading_can_still_be_edited…`; mine `an_approved_evidence_row_cannot_change_value_date_or_leave`, `a_pending_evidence_row_can_still_be_added` | pass | Proven for the evidence rows (mine) |
| R5 | Approval still works; a missing flag fails loudly | engineer `manager_approves_and_the_live_number_moves`, `in_scope_hr_approves`, `q1_…`, `the_server_flag_lets_the_server_write` | pass | **Proven.** I made the guard ignore the flag only while `approve_kpi_update` was on the call stack: 2 tests fail. Same for `approve_goal_update`: 1 fails |
| R6 | Other writers still work | engineer `logging_a_reading_still_works…`, `evidence_approval_recalculation_and_the_hourly_job_still_work`, `q2_…` | pass | **Proven.** Flag ignored inside `recalculate_progress`: 1 fails. Inside `set_goal_progress`: 1 fails |
| R7 | Approver rule: subject, manager, HR | engineer `the_wrong_people_cannot_approve`, `a_suspended_manager…`, `hr_who_has_left…`, `goal_update_approval_by_the_subject_or_a_stranger…`, `the_screen_flag_matches_the_server_rule`; mine `a_manager_who_has_left…`, `a_suspended_manager_cannot_approve_a_goal_update_or_evidence`, `evidence_approve_and_reject_refuse_the_wrong_people…`, `system_manager_with_hr_role_is_held_to_their_company_permissions`, `branch_limited_hr_approves_only_inside_their_branch`, `hr_whose_role_is_revoked_mid_flow…`, `administrator_is_refused_without_the_flag…` | pass | **Proven.** With the old rule (no Active check, System Manager counts, no scope) put back: 6 of my 16 fail and 4 of the engineer's 26 fail. The "role revoked mid-flow" test did not fail with the old rule, because the old rule also read the roles fresh. It is a regression guard, not a proven test |
| R8 | Q1 and Q2 outcomes | engineer `q1_a_pending_goal_update_does_not_move…`, `q2_the_goals_own_person_cannot_type…` | pass | Proven (flag removal fails them) |
| R9 | No personal data in the refusal log | engineer `the_refusal_log_line_carries_no_name_or_value` | pass | Not break-tested by me [not run]. It asserts on the captured log arguments, not on intent |
| R10 | Pin: hook wired in `hooks.py` | engineer `pin_the_guard_is_wired_into_the_hooks` | pass | **Proven.** I removed the KPI hook entry in-process: the pin test fails. Limit: it reads `alvoraa_goals.hooks.doc_events`. The HTTP tests are what show Frappe really resolves the hook |

### OPS items

| Item | Result |
|---|---|
| OPS-2 pin test in the normal run | Covered by R10. No new CI job. |
| OPS-3 flag sweep across tests and seeds | All 29 modules green on both branches. The three demo scripts are not run by any test [not run]. |
| OPS-4 the flag cannot come from a request, over HTTP | `a_request_cannot_carry_the_server_flag` and `frappe_client_set_value_and_save…` (flag in the body): both return 403. Proven: with the hook off they fail. I also saw that a request which does carry `"flags"` is simply ignored by Frappe (read in source by the engineer, confirmed by these tests) |
| OPS-1, OPS-5 to OPS-8 | Release and data actions, not testable here. See the human checklist. |

### Other writers over HTTP (what you asked for)

| Door | Test | Result with the lock | Result with the hook off |
|---|---|---|---|
| `PUT /api/resource/KPI/<n>` | engineer | 403 | fails (engineer's test; I did not re-break it) |
| `frappe.client.set_value` on KPI and on the child row | engineer + mine | 403 | mine fails |
| `frappe.client.save` | engineer | 403 | [not run] |
| `frappe.client.insert` (scored KPI, KPI with an approved row) | mine | 403, nothing created; harmless insert still 200 | fails |
| `frappe.client.bulk_update` | mine | Frappe answers 200 and lists the row in `failed_docs`, stored value unchanged; harmless change succeeds | fails |
| `frappe.desk.form.save.savedocs` | mine | 403 | fails |
| `run_doc_method` | mine | refused by Frappe (`save` is not a whitelisted method, and KPI has none) | passes with the hook off: **framework reachability only**, not our hook |
| Individual Goal PUT, draft goal, evidence row Approved | mine | 403 | fails |
| Individual Goal PUT, submitted goal | mine | refused (4xx) | passes with the hook off: Frappe's own rule |

Cannot do from a request, by reading the code (not tested): `frappe.db.set_value`, SQL, `db_set`. Data Import of KPIs with an `actual_value`: **not checked**; it goes through `insert`, so the hook should refuse it, which would also stop HR bulk-loading scored KPIs. Worth one line to Surbhi.

## 3. The failures the engineer saw on dev

Engineer: `test_review_fixround_010d` 2 failures and `test_proof_file_guards_alv636` 3 errors, with and without 179, CI green. I checked both.

**`test_review_fixround_010d`: a local-site artefact, proven.** On a clean copy of the run it still failed ("2 != 0" and "1 != 0" in the two pending-approvals count tests). The captured payload showed one pending goal update on an old goal `GD-IG-2026-0001` ("S010 Goal g2", submitted, created 14 Dec 22:01, before my first run). It was left on the site by an earlier run of the 179 tests (the name matches the engineer's `goal_is_locked_when_submitted_too` test, which submits a goal; the test now puts it back in a `finally`, so I think an earlier draft or an interrupted run left it: inferred). The count tests see it because the test HR user looks after that company. I deleted that one goal (own stack) and both tests passed alone (2 OK). On the full file afterwards: 38 + 6 OK. A fresh CI site has no such goal, so CI is green. My own break runs created a similar leftover once (see defect D3); I cleaned it before every official run.

**`test_proof_file_guards_alv636`: not reproduced.** 15 OK alone, and 15 OK in the full sequence, on both branches. The engineer's "no Fiscal Year for 2026-11-20" error did not appear. This stack's Fiscal Years `TEST-2025-2026` and `TEST-2026-2027` cover that date. **Cause not proven**: probably the site state at that time. Nothing here points at 179.

**New on dev, found by me: `test_expense_evidence_081`, 1 error** (`test_a_day_fix_sends_with_no_file_and_says_nothing_about_it`, "Your company needs proof for this fix"). It passed 51/51 on the hotfix site, in the same module order. Cause, proven from the site: the test switches proof off on `ensure_company()`, which returns the **newest** company. Another module (`Second Co 064` from `test_replacement_plan_065`, plus the `G066` companies) created a newer company without back-dating it, while the employee in the test stays in `Alvoraa Test Company`. Order- and state-dependent fixture, not 179 (nothing in it touches KPIs or goals). Severity P3, owner: whoever owns 065 and G066 (back-date the company creation, as `_second_company()` does).

## 4. The five old tests the engineer changed: do they still prove what they did?

| Test | Verdict |
|---|---|
| `test_goal.py` (three trajectory tests, flag added to the insert) | **Same intent.** They test trajectory arithmetic on a seeded number; the flag only lets the seed in. |
| `test_growth_screen_045.py` (seeded approved KPI figure, flag added) | **Same intent.** Seed only. |
| `test_review_screens_010d.py` (flag added on the "facts are not locked by the review" save) | **Same intent**, with one note: it now proves the review's definition lock does not stop a *flagged* number change. That is what the test was about (the review lock, not the approval lock). |
| `test_review_outside_010d.py` ("a fact still saves" changed from `actual_value` to `description`) | **Intent kept, one claim dropped, rightly.** The test is about rating changes ("a save that leaves the old ratings alone passes"). A KPI number can no longer be saved without the flag, so `description` is the honest "a fact" now. No other test was lost: `a_pending_reading_can_still_be_edited…` covers that normal saves still work. |
| `test_evidence_and_updates.py` (source-string checks) | **Weaker than the code but no weaker than before.** It was string-matching source (`reports_to`, `HR Manager`) and still is (`approver_kind`, `HR_ROLES`, `refuse_unless_approver`). It would pass even if the rule were wrong. The real rule is now proven by behaviour in the 179 files (R7, Proven). Leave it; do not rely on it. P4. |

## 5. Defects and notes

| ID | Level | What | Where | Owner |
|---|---|---|---|---|
| D1 | **P3** | **The pending list shows items the new rule refuses.** `goals_api.get_pending_approvals` lists a pending KPI reading for a System Manager who has no HR role, and for a System Manager with an HR role and no Company permission. The approve call then answers 403. A suspended manager (Employee Inactive) still gets the list too (2 rows). I ran this on the dev stack; the tests are not committed because they would assert the wrong behaviour. Not fixed, as you asked. The portal's own card uses `hr_api.get_pending_approvals` (evidence only); I did not probe that one [not checked]. | `goals_api._is_hr` uses `FULL_ACCESS_ROLES`, `approver_kind` does not | `hrms-fullstack-engineer` (next slice) |
| D2 | P3 | Old tests leave committed rows if a run is interrupted or a test fails mid-way (the leftover goal in section 3). `tearDown` rolls back and deletes by name, but cannot delete a submitted goal. Not wrong on CI (fresh site). | engineer's `goal_is_locked_when_submitted_too` already restores in `finally`; no fix needed unless runs keep being killed | note |
| D3 | P4 | My own first break-test attempts used a script without the test flag; that filled the queue (550 jobs) and left one KPI. I cleaned both and fixed the HTTP insert test to delete what a failing guard would commit (`601b6581b`). | mine | done |
| D4 | P3 | `test_expense_evidence_081` fails on a site that has a newer un-back-dated company (section 3). | 065 / G066 fixtures | whoever owns them |
| D5 | P4 | Data Import of scored KPIs would now be refused (not checked). Existing forged rows in tenant databases are not found by the lock (impact analysis Q7, a separate query). | | Surbhi to know |

No test fixture here differs from what the app writes, with two honest notes: the engineer's helper `kpi()` sets `owner` to the employee's user after insert so that Desk and REST allow the write (a plain portal-created KPI is owned by whoever created it, so this matches `create_kpi`; I read, did not diff, that function). Employees in these tests have no auto "Employee = self" User Permission, as in the older 010 fixtures. Real tenants usually have it. This makes the tests stricter on the refusal side, not looser.

## 6. The main-only change (needs Surbhi's yes or no)

`fa2c6f759` stops `goals_api.create_checkin` copying the typed % complete onto the goal on main. Break test, hotfix branch (everything committed first): I restored `goals_api.py` to the version before `fa2c6f759`, ran `test_self_approval_block_179_main`: **it fails with the lock's PermissionError** ("An approved reading or score cannot be changed from here…"). So without the main change, with the lock on, **every goal check-in on main would be refused for every user**. I then restored the file (`git diff HEAD` empty, 1 test OK before and after). The test therefore proves the change is needed, not only that it works. The behaviour change itself (a typed percentage on a check-in no longer moves the goal; note and outlook still save) is still her decision.

## 7. Break-tests (all in-process, nothing edited in the code files except the one hotfix file in section 6, restored)

Method: a script piped into the container patches the function in memory and runs the same test module; the repo files are untouched.

| Switch-off | New tests (mine) | Engineer's tests |
|---|---|---|
| Guard `refuse_self_approval` turned into a no-op | 7 of 16 fail (the other 9 are refusals that come from the approver rule, the framework, or allowed-case controls) | not run |
| Old approver rule put back | 6 of 16 fail | 4 of 26 fail |
| Flag ignored inside `approve_kpi_update` | not applicable | 2 of 26 fail |
| Flag ignored inside `approve_goal_update` | | 1 fails |
| Flag ignored inside `recalculate_progress` | | 1 fails |
| Flag ignored inside `set_goal_progress` | | 1 fails |
| KPI hook entry removed from `hooks.doc_events` | | pin test fails (1 of 1) |
| `create_checkin` change reverted (hotfix) | | main-only test fails (1 of 1) |

Without the fix the failures are assertion failures on the stored value or a missing refusal, not setup errors. The first attempts that "passed" were invalid (queue full); I discarded them and re-ran.

## 8. Extra cases I added beyond the engineer's file (file `test_self_approval_block_179_qa.py`, 16 tests)

Other whitelisted HTTP writers (insert, bulk_update, savedocs, run_doc_method, child set_value); evidence approval fields over HTTP and the evidence value, date and removal freeze; Administrator refused without the flag and never an approver; a manager who has Left, a suspended manager on goal updates and evidence (approve and reject); HR whose role is revoked mid-flow; evidence approve and reject by employee, System Manager alone, System Manager with HR role, HR of another company; System Manager with an HR role held to Company permissions (company B only: refused; add company A: allowed); branch-limited HR (subject with no branch: refused; subject in the branch: allowed). Each refusal has an allowed case next to it.

**Subtract pass:** I wrote no helper, base class or fixture factory; the file reuses the engineer's `Base`. I deleted one assertion I had drafted against the traceback text of `bulk_update` beyond a single phrase. The two framework-only tests (`run_doc_method`, submitted-goal PUT) stay because they are the only proof that those doors do not move the number, but they are labelled as not proving the hook. Nothing else removed.

## 9. Not automated: the human checklist

These need a person on **dev** after Surbhi decides to push and the deploy is done, and on production after her main decision. Navigation words below were read from the code (`portal.js`, `performance_api.py`, `goals_api.py`) except where marked **not checked**: I did not open a live screen, and I did not find the menu name of the Team panel. Ask the System Manager for the exact menu path before giving this to the testing team. Use made-up people only.

**How to reach the Team approvals card (used in H2 and H3).** ESS portal (not Desk): `https://dev.alvoraa.co/hrms-employee`, sign in as the manager. Open the **Team** panel (menu name **not checked**). The card of waiting progress updates has the buttons **Approve** and **Reject**.

| ID | Where | Signs in | Steps | You should see | It is a Fail if |
|---|---|---|---|---|---|
| H1. A reading waits for the manager | **ESS portal**, screen: the KPI or goal where an employee logs progress (menu path **not checked**) | Employee with a manager, an active KPI and goal | 1. Log a KPI reading of 3. 2. Log a goal update of 60. 3. Open the KPI and the goal. | The reading is listed as waiting for approval. The KPI's live number and the goal's % are still the old ones (0). | The goal's % or the KPI's number moved before anyone approved. (Why it matters: this is the self-scoring hole being closed. This is also a change people will see, so tell HR first.) |
| H2. The manager approves | **ESS portal**, Team panel (see above), needs the reading from H1 | The employee's direct manager (Active) | 1. In the waiting card, find the reading from H1. 2. Click **Approve**. 3. Open the KPI and goal. | A toast "Approved". KPI number 3 (as the reading says), goal 60%. The card for that reading is gone. | The approve is refused, or the number does not move. |
| H3. The wrong people cannot approve | **ESS portal**, Team panel | (a) the employee from H1 on their own reading, (b) a user who is System Manager only, (c) a manager whose Employee record was set to Inactive | Try to open the card and click **Approve** for the reading from H1 (make a second reading first). | (a) and (c) no Approve button, or a refusal sentence "Only this person's manager, or HR for their company, can approve or reject this." (b) the same. Nothing changes in the KPI. | Any of them approves. Put back: set the manager Active again. |
| H4. A forged save is refused on the real server | **Desk**, `https://dev.alvoraa.co/app/kpi/<name>` as the Employee who owns it (they need Desk access, **not checked**) | Plain Employee | 1. Open their own KPI. 2. In the Progress Log table set a row Approval Status to Approved. 3. Click Save. | A red box: "An approved reading or score cannot be changed from here, and nobody can approve or score their own. To correct a reading, ask the manager or HR to reject it from the approvals list, then log a new one." Row still Pending after reload. | The save works. |
| H5. The hourly job (OPS-8) | Server, not a screen | System Manager | After deploy, read the Error Log and the job's last run once. | No refusals mentioning the lock from the job. | A refusal every hour. |
| H6. Existing forged rows (OPS-5, Q7) | Server, read-only query | System Manager, with Surbhi's word per tenant | Count approved readings whose approver is the subject's own login. | A number per tenant. | Not run by me, no data was read. |

Cadence: H1 to H4 once per release that touches these files, H5 after each deploy, H6 once now.

## 10. Housekeeping

Stopped at the end: `a179-bench`, `a179m-bench`, `a179-db`, `a179-redis`. Sites and volumes remain. My row in `.claude/work-in-progress.md` removed. Nothing pushed.

Commits made by me: dev `c5a639b24`, `601b6581b` (tests); hotfix `571a363bb` and `bb7fcd92f` (cherry-picks of the same two, clean, no conflict); plus this report.
