# Slice 176 — Goal check-ins: test report

Tester: hrms-test-automation-engineer. Date: 13 Dec 2026.
Code under test: worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, commits d36deec7f, a6ef842f5, dcd8ff592 on origin/dev bba61277f. `git fetch` on 13 Dec: **no new commits on origin/dev**, nothing came in.
Site: `test_site` on my own stack (`gci-bench`, `gci-db`, `gci-redis`), not the shared bench. Schema: this branch's code (the app folder is a bind mount of the worktree).

## Verdict (first round, 13 Dec): **FAIL** (three P1 defects, listed below)

**Current verdict after fix round 1: PASS WITH KNOWN DEFECTS. See section 10 at the end. All three P1 defects are closed; one new P2 (N-1) and one open P2 (D-6, radios) remain.**

Nothing here authorises a push or a deploy.

## 1. What I ran (all "Ran it")

| Command | Result |
|---|---|
| `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_goal_checkins_qa_176` (my new file) | 31 tests, OK, 2 expected failures (the two defects QA-1, QA-2); 32 before I deleted the hollow OPS-9 test |
| Same, for each neighbour module (see section 2) | all OK, figures in section 2 |
| `bench --site test_site run-tests --app alvoraa_goals` | 18 tests, OK, 2 skipped |
| `NODE_PATH=/Users/mac/hr-app/node_modules node scripts/run_dom_tests.js` | **61 run, 0 not run, 1 file failing** (the engineer's check-in file: 2 assertions, defect QA-3) |
| Break-tests, in-process, one test at a time (`/tmp/breaks.py` inside gci-bench) | 29 Python breaks: all fail for the right reason; 9 DOM breaks: all fail |
| Playwright browser run on the gci stack, made-up people only | section 5 |

**Not finished: the full `--app alvoraa_portal` run.** It has 7,283 test methods. I measured about 22 per minute, so it needs about 5.5 hours. I stopped it. A clean 3 min 20 s window gave 74 passed, 0 failed in 6 modules. I cannot say the whole app is green. The neighbour modules in section 2 are the ones this slice touches or shares a query with.

Two traps hit on the way (both mine, both fixed, both worth knowing):
- My first seed left 12 dangling `Expense Claim Account` rows. They broke `setUpClass` in about 7 unrelated modules. I deleted them. A pass or fail seen in that window proved nothing and was re-run.
- The rq "default" queue on the stack filled to 550 jobs (no worker runs there) and Frappe then raises `QueueOverloaded` at 500. That produced wrong-reason failures in one break run. I cleared the queue before each module and re-ran those breaks. Any CI run with no worker could meet the same limit.

Throttle: no test reads `throttle_user_limit`. But the many test users need `throttle_user_limit: 100000` in `test_site`'s own `site_config.json`, otherwise user creation is throttled (the engineer found this too). On a fresh CI site this is a local setting I did not verify; I have only seen it on gci's `test_site`.

## 2. Neighbour modules (one at a time, queue cleared before each)

| Module | Result |
|---|---|
| test_goal_checkins (engineer) | 50 + 6 tests, OK |
| test_goal_checkin_rows_663 | 7, OK |
| test_portal_security_010 | 45 + 5, OK |
| test_notices_076 | 30, OK |
| test_home_076 | 6 + 18, OK |
| test_loan_reminders_inbox_175 | 10, OK |
| test_inbox_parts_042 | 32, OK |
| test_inbox_counts_034 | 17 + 2, OK |
| test_count_matches_list_045 | 2, OK |
| test_no_repeat_queries_044 | 11, OK |
| test_scale_flatness_044 | 15, OK (1 skipped) |
| test_approvals_099 | 26, OK |
| test_approvals_personas_099 | 8 + 2, OK |
| test_approvals_http_099 | 16, OK |
| test_announcements_076 | 59, OK |
| test_held_reminders_104 | 39, OK (674 s) |
| test_held_statement_ceiling_104 | 2, OK |
| **test_expense_birthdays_076** | **35 run, 1 error**, same on a re-run alone. See below |
| test_slice_100_documents | 52 + 1, OK |
| test_slice_100_ac86 | 2, OK |
| test_frame_endpoint_registry_034 | 9, OK |
| test_ess_parts_034 | 8, OK |
| test_panel_source_042 | 7, OK |
| test_goal_checkins_qa_176 (mine) | 31, OK, 2 expected failures |
| `--app alvoraa_goals` (whole app) | 18, OK (2 skipped) |

(The first figure per row is the first batch summary, the second is the second batch; I read both.)

**The one error (test_expense_birthdays_076, `test_the_department_approver_is_used_when_the_employee_has_none`):** `MismatchError: Department C076 Dept - A215O does not belong to company: S044F Flatness Company`. The test takes whichever company `ensure_company()` returns, and on this site that is now "S044F Flatness Company", a company left behind by `test_scale_flatness_044` earlier in my own run (created 13 Dec 19:18). That is **Inference** from the error text and the company's creation time; I did not prove it by removing that company. The file is not changed by this slice (it is not in the diff against origin/dev), and the error is about an Expense Claim department, not check-ins. So I count it as a leak in the older modules (test debt, P3), not a slice defect. I did not run the same module on a clean origin/dev baseline.

## 3. Coverage: every AC, automated or manual

"E" = engineer's `test_goal_checkins.py` / `test_goal_checkin_rows_663.py`; "Q" = my `test_goal_checkins_qa_176.py`; "DOM" = `portal_goal_checkins_176_test.js`; "Browser" = my Playwright run. All Ran it.

| ACs | Proven by | Status |
|---|---|---|
| AC-1 | E `test_ac1_percent_and_outlook_are_kept` | automated, pass |
| AC-2 | Q `test_ac2_old_rows_without_percent_or_outlook_load_as_blank` | **expected failure: defect QA-2** (reads 0, not blank) |
| AC-3 to AC-7 | E `test_ac3` to `test_ac7` | automated, pass |
| AC-8 | E `test_ac8_refusals_and_each_is_logged_in_the_file` | automated, pass. Spec conflict with AC-91 on a cancelled goal (section 4, S-1) |
| AC-9, AC-10 | E `test_ac9_ac10_...` | automated, pass |
| AC-11, AC-12 | E `test_ac11_ac12_...` | automated, pass |
| AC-13 | E `test_ac13_...` | automated, pass. Wording differs on screen (P4) |
| AC-14 | E `test_ac14_...`; Browser | automated + browser, pass |
| AC-15 | DOM; Browser | pass |
| AC-16 | Browser (Last time line) | browser only |
| AC-17 | Q `test_ac17_ac20_ac56_...`; Browser | pass |
| AC-18 | Browser (draft key `ci-draft:<Employee id>`, cleared on send) | browser only |
| AC-19 | Browser (offline message, Try again, draft kept) | pass for offline. Timeout wording differs, no "Check if it went through" button (P3, D-6) |
| AC-20 | Q `test_ac17_ac20_ac56_...` | pass |
| AC-21 | Q `test_ac21_...` | pass |
| AC-22 | Q `test_ac22_ac27_...`; Browser | pass |
| AC-23 | Browser | pass; "Send" not "Send to Ravi" (P4) |
| AC-24 | Browser at 390 px and 320 px | pass |
| AC-25 | E `test_ac25_...` | pass |
| AC-26 | E `test_ac26_...`; Q `test_ac26_a_company_created_now_reads_monthly` | pass |
| AC-27 | Q `test_ac22_ac27_...`; Browser | pass |
| AC-28 | Browser (button on own goals only) | pass |
| AC-29 | E (same function) ; not run with scheduler off | inference only |
| AC-30 to AC-32 | E `test_ac30_ac31_ac32_...` | pass |
| AC-33 | E `test_ac33_...` | pass |
| AC-34 | Q `test_ac34_...` (statement count equal for few and many) | pass |
| AC-35 | DOM pins (red); Browser | **fail: defect QA-3** (cannot choose Weekly or Quarterly). Design differs from prototype (P3) |
| AC-36 to AC-38 | E `test_ac36`, `test_ac37`, `test_ac38` | pass |
| AC-39, AC-40 | E `test_ac39_ac40_...` | pass |
| AC-41 | E `test_ac41_...` | pass |
| AC-42 | E `test_ac42_...` | pass |
| AC-43 | Q `test_ac43_ac58_...`; Browser | pass |
| AC-44, AC-49 | E `test_ac44_ac49_...`; DOM; Browser | pass |
| AC-45 | E `test_ac45_...`; DOM | pass |
| AC-46 | E `test_ac46_seen`; Browser | pass |
| AC-47 | E `test_ac47_a_second_reply_...`, `test_ac47_the_re_read_is_under_a_lock` | pass; the two-connection race is not run (code read: `for_update`) |
| AC-48 | E `test_ac48_...`; Q `test_ac48_nobody_but_the_current_manager_can_reply_over_http` | pass |
| AC-50, AC-51 | E | pass |
| AC-52 | Q `test_ac52_ac57_ac59_...`; Browser | pass. Label lacks "(your manager until ...)" (P3) |
| AC-53 | Q `test_ac53_history_pages_at_fifty_newest_first` | backend pass. **No "All my check-ins" screen: defect D-2** |
| AC-54 | Q `test_ac56_ac54_...` | pass |
| AC-55 | E `test_ac55_...`; Browser | pass |
| AC-56 | Q | pass |
| AC-57 | Q `test_ac52_ac57_ac59_...` (backend) | backend pass. **No "Check-in history" door on Team View: defect D-1** |
| AC-58 | Q `test_ac43_ac58_...`; E `test_a_previous_manager_loses_...`; Browser | pass |
| AC-59 | Q; Browser | pass for the rows; marker appears only once a note exists under the new manager (P3) |
| AC-60 to AC-62 | E `test_ac60_ac61_ac62_...`; Q `test_priv2_...`; Browser | pass |
| AC-63 | E `test_ac63_...`; DOM | pass |
| AC-64, AC-66 | E; Q `test_ac64_ac66_...` (over HTTP POST) | pass |
| AC-65 | E `test_prive1_when_the_log_cannot_be_written_no_words_are_shown` | pass |
| AC-67 | E `test_ac67_...`; Browser (System Manager refused, 403) | pass |
| AC-68, AC-69 | E | pass |
| AC-70 | none | **gap**: no HR Home row, bell only (P3) |
| AC-71 | E `test_ac71_the_actor_matrix`; Q two HTTP tests | pass (12 actors, over HTTP) |
| AC-72 | the seven ALV-663 tests in `test_goal_checkin_rows_663.py` (ran: 7 OK) | pass |
| AC-73, AC-74 | E | pass |
| AC-75 | Q `test_ac75_...` x3 (no session, GET, no CSRF) | pass |
| AC-76 | E `test_ac76_...`; Q `test_priv3_...` | pass |
| AC-77 | Q `test_ac77_...` (settles that a bell does not mail) | pass |
| AC-78 | E `test_ac78_...`; Browser (a bell opens the portal form, not `/app`) | pass |
| AC-79 | none | **not run**: migrate dry run needs the user's approval |
| AC-80, AC-83 | E | pass |
| AC-81 | static check of the diff names (no payroll, leave, attendance, nginx, assets.json) | pass (read) |
| AC-82 | none | **manual**: the rollback sentence in the release note; no release note exists yet |
| AC-84 | E `test_ac84_...`; Q `test_ac84_...` (whole send and reply) | pass |
| AC-85 | E `test_ac85_...`; static grep (only permissions.py and hooks.py in alvoraa_goals mention Goal Check-In) | pass |
| AC-86 | Q `test_ac86_...` | pass |
| AC-87 | Q `test_ac87_...` | pass |
| AC-88 | none | **manual**: release-note sentence |
| AC-89, AC-90 | Q | pass |
| AC-91 | E `test_ac91_...` | pass |
| AC-92, AC-93 | Q `test_ac92_ac93_...` | pass |
| AC-94 | Q `test_ac94_...` (heuristic scan of the block in portal.js) | pass |
| AC-95 | none | **manual**: five-person usability session |
| AC-96 | E `test_ac96_...` | pass |
| AC-97 | Browser (network log) | **literal fail** (P3): `get_checkin_home` fires on first load. Spec and impact analysis disagree. `assets.json` is not in the diff |

Automated: 85 of 97 ACs have an automated test (some backend only, see D-1, D-2). Manual or not run: AC-16 (browser only), AC-18 (browser only), AC-29 (inference), AC-47 race, AC-79, AC-82, AC-88, AC-95 and the AC-70 gap. [Count is by my reading of the table above; I did not script it.]

## 4. Security, privacy and operations items

| Item | Test | Result |
|---|---|---|
| SEC-1 (Desk and REST closed, ALV-663) | E 7 tests; Q `test_sec1_desk_and_rest_stay_closed_to_every_role_over_http` (asha, ravi, imran, hra, hru, sm; control on `get_logged_user`) | pass; break-tested |
| SEC-2 (one read rule, every reader) | E `test_ac71_the_actor_matrix`; Q two HTTP matrices on the payload (12 actors) | pass; break-tested |
| SEC-3 (check-in write path) | E `test_ac6_...`, `test_ac5_...`, `test_ac7_...` | pass |
| SEC-4 (reply: right manager, once, plain text) | E `test_ac44` to `test_ac50`; Q `test_ac48_...over_http` | pass; break-tested |
| SEC-5 (notes render as text) | DOM: hostile text in history, waiting list and HR list | pass |
| SEC-6 (signed in only, no caching, refusals recorded) | Q `test_ac75_...` x3 (no session, GET, no CSRF; AST scan finds 11 endpoints, none allow_guest); refusals read as lines in `security.log`. The no-caching half has no test of its own (see OPS-9 below) | pass |
| PRIV-1 (HR read is logged) | E; Q POST test | pass over POST. **Fails over GET: QA-1** |
| PRIV-2 (HR page names only) | Q `test_priv2_...` | pass |
| PRIV-3 (words never in a bell, mail or log) | Q `test_priv3_...`, `test_alert_bell_control_...`, `test_ac77_...` | pass; the mail oracle was blind at first, now patched at `send_notification_email` with a Mention control |
| PRIV-4 (nudge bell has counts only) | E `test_ac68_...` | pass |
| PRIV-5 (draft key by Employee id) | Browser | browser only |
| PRIV-6 (retention gap written down) | AC-87 test; AC-88 manual | partly manual |
| OPS-9 (no-store on reads) | **no test**. I wrote one and deleted it: Frappe already sends `no-store` on every `/api` response, so the test could not fail when I switched the module's own header off. The module's `_no_store()` is redundant (P4) | satisfied by the framework, not by this code |
| OPS-22 (cap of 50 rows, repeated goal refused) | Q `test_ops22_...` | pass; break-tested |
| OPS-16 to OPS-21, OPS-24 | E bell and job tests; cron on the long queue (`test_cron_job_is_registered_once_on_the_long_queue`); `worker-long` runs `--queue long` in `deploy/compose/docker-compose.app.yml` | pass / read |
| Query counts (AC-34, AC-41) | Q `test_ac34_...`, E `test_ac41_...` | pass; break-tested |
| OPS, rest (OPS-1 to OPS-8, OPS-10 to OPS-15, OPS-23, OPS-25 to OPS-33, OPS-35, OPS-36; I did not map each one) | the engineer's 1,000-person measurements, `check_scope_traps.py`, the migrate dry run | **not re-run by me**; untested controls in this report |

Spec conflicts found (send back to the business analyst):
- **S-1** AC-8 says a cancelled goal is refused; AC-91 says it is ignored and the rest save. The code follows AC-91.
- **S-2** AC-97 says "no new request on first load"; the impact analysis lets the card load on first paint. The code makes one `get_checkin_home` call.
- **S-3** An HR person with no Employee record: `hr_checkins` works, but `get_checkin_home` needs an Active Employee, so there is no left-menu link. The spec only says "User with no Employee: no". Needs a decision. (P3)

## 5. Defects

| ID | Sev | What | Steps | Expected | Actual |
|---|---|---|---|---|---|
| **QA-1** | **P1** (PRIV-1) | An HR read of someone's history by GET shows the notes but leaves no audit row | As HR, send `GET /api/method/alvoraa_portal.goal_checkins.get_history?employee=<id>`, then look in `Alvoraa Photo Access Log` | a log row, or the call refused | words returned, no row (Frappe rolls GET back). The portal itself POSTs, so the screen is fine. Pinned by `test_priv1_an_hr_read_by_get_is_logged_too_or_refused` (expected failure). Fix idea: `methods=["POST"]` on the endpoint |
| **QA-3** | **P1** (US-6, AC-35) | An HR Manager can never pick Weekly or Quarterly | Portal, Org Settings, Goal check-ins card, choose Weekly | box shows Weekly, button "Save: Weekly" | box snaps back to Monthly, button "Save: Monthly". Browser proof plus 2 red DOM assertions. Cause: `onchange="orgCiPick()"` re-draws the card from the saved value |
| **D-1** | **P1** (AC-57, T-10, T-11) | Managers have no "Check-in history" door on Team View | Sign in as a manager, Team View, a report's row | a "Check-in history" button (prototype has it) | none. A manager reaches a report's history only through the waiting list, and only for people with waiting notes |
| D-2 | P2 (AC-53) | No "All my check-ins" screen for the employee | Employee, Objectives & KPIs | a door to all check-ins, newest first | history is per goal only. The backend pages correctly |
| QA-2 | P2/P3 (AC-2) | Old rows read 0%, not blank | open history of a person with a pre-slice row | blank percent and outlook | `completion_pct` is NOT NULL in the database, so it reads 0 and the UI would say "0% done". Pinned (expected failure) |
| D-3 | P3 | AC-97 literal | open the portal, watch the network | no new request on first load | one `get_checkin_home` call |
| D-4 | P3 | AC-59 marker | new manager has not yet replied | marker visible | marker appears only after a note exists under the new manager |
| D-5 | P3 | AC-70 | HR Home | a row with the no-manager sentence | bell only |
| D-6 | P3 | AC-35, AC-19, AC-52 wording | see section 3 | per spec | dropdown not radios; no "214 people" on the button; timeout wording; no "(your manager until 30 Nov)" |
| Copy | P4 | form title "Check in for December" not "December check-in"; "Send" not "Send to Ravi"; "Reply sent."; "From 1 people", "1 notes"; dates follow the browser locale; "The manager changed."; Home card separate from "Pending for you"; duplicate "replied on" Home lines | | | |
| Redundant | P4 | `_no_store()` does what Frappe already does | | | |

Verdict reasons: three P1 (QA-1, QA-3, D-1). Everything else in the slice that I could reach held.

## 6. Break-tests (every added test must fail for the right reason)

Method: switch one thing off in-process (patch a function in a Python script piped in, never editing repo files), run only that test, expect it to fail, restore. All "Proven".

Python (29): no session (guest allowed) · history matrix (System Manager treated as HR) · leaver (status ignored) · reply by non-manager (everyone allowed) · GET can send (POST-only removed) · CSRF off · HR page leaks a note · HR log writer made a no-op · Desk/REST permission hooks opened · bell carries the words (two tests) · mail oracle control (mail off, mail on) · goal written by a send (two tests) · manager always Ravi · due list adds a person with no goals · Home period moved a day · old manager sees waiting · history reads Version · page size 60 · "overdue" word in history · leaver kept in waiting list · manager status ignored · bell window 9 days · cap removed · blank rhythm default · per-row query in job · words copied in a bell (AC-87) · drT removed. Each failed with the message I expected (for example "1 != 0 : Thu is day 3: no bell", "42 != 12 ... extra: {'select 1': 30}", "'overdue' unexpectedly found").

DOM (9 of 9 failed correctly), plus the rhythm pin that is red from the real QA-3 defect.

Found hollow and deleted: the OPS-9 `no-store` test (it passed with the module's header switched off, because Frappe sets it anyway).

## 7. Browser run (Playwright, gci stack, made-up people)

Screenshots: `/private/tmp/claude-501/s/474549855806/scratchpad/b/shots/` (j1 to j8, plus `proto-*.png` from prototype-v2). Compared against prototype-v2 with the live portal names (D-B). All "Ran it".

Passed: employee Home card (due text, tally, gaps, focus, "Tell <manager> what help you need", sent state, draft cleared) · own goals only get "Check in" and "Past check-ins" · manager waiting list, 3 notes with "30% to 50% done", empty reply refused, confirm wording, Seen · new manager sees the old note with "Written before you were their manager" and the whole history · old manager has no waiting row, direct call 403 · HR page: link, card, four counts, names-only list, "Your opening of this history is recorded" line, no Reply control, log row persisted (via POST) · HR of company B sees only B, refused A · System Manager without HR role: no link, 403 · colleague refused, Desk "Not permitted", REST 403 · bell opens the form, job added no mail · offline: "Not sent. There is no signal..." with Try again, draft kept, resend works · 390 px: no sideways scroll, buttons at least 44 px, fields 16 px · 683 px (200% zoom) and 320 px: no sideways scroll.

Failed or differs: QA-3, D-1, D-2 and the P3 and P4 items above.

## 8. What is not automated: the human checklist

Each case: the app is the **ESS portal** (`https://dev.alvoraa.co/hrms-employee`) unless it says Desk. Needs a dev tenant with the Goals feature on, an Employee with a manager and 3 open goals, and an HR Manager. Sample names below are made up. [I have not walked these on dev; the labels come from the live gci screens and the portal code, not from dev.]

Order matters: HC-1 creates the note that HC-2 and HC-3 use.

| ID | App, screen | Who signs in | Steps | You should see | Fail if |
|---|---|---|---|---|---|
| HC-1 | ESS, Home | Employee | 1. Open the portal. 2. Home: click the card "Your December check-in is due". 3. For each goal type a whole number and pick an outlook. Pick "Needs help" on one goal and type a note. 4. Click **Send**. | "Sent to <manager name>" and a next-due date | a goal saves nothing, or a gap is not named |
| HC-2 | ESS, Waiting list | the Employee's manager (needs HC-1) | 1. Open the portal. 2. Left menu, Notifications, open the check-in replies part. 3. Click **Reply** on a person, type a line, click **Review reply**, confirm. | "Sent to <name>" and the note leaves the list | the confirm text is missing |
| HC-3 | ESS, Home | Employee (needs HC-2) | Open Home | "New replies from your manager" | no reply shown |
| HC-4 | ESS, HR Check-ins | HR Manager | Left menu, **Check-ins**. Click **Open history** on a person | names-only list; line "Your opening of this history is recorded" | any note text on the list page |
| HC-5 | Desk, Alvoraa Photo Access Log | System Manager | `https://dev.alvoraa.co/app/alvoraa-photo-access-log`, filter source = "Check-in history" (needs HC-4) | one row for that opening | no row |
| HC-6 | ESS, Org Settings | HR Manager | Open Org Settings, Goal check-ins card, choose **Weekly** | the box keeps Weekly (**today it will fail: QA-3**) | box returns to Monthly |
| HC-7 | ESS, Team View | Manager | Team View, open a report's row | a "Check-in history" button (**today it will fail: D-1**) | no such button |
| HC-8 | Restore / untested controls | DevOps | AC-79 migrate dry run; AC-82 and AC-88 release-note sentences; AC-95 five-person usability session; the OPS items I did not re-run | | |

## 9. Cleanup

Test-data note: all fixtures are invented ("Gci...", "Qb..."); no real employee data. The gci stack and my work-board row are removed at the end of the run (see my hand-back).


---

## 10. Re-test after fix round 1 (14 Dec 2026)

Tester: hrms-test-automation-engineer. Code under test: worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, the engineer's commits `767b10f97` and `8d86f4bb0` on my earlier `22c436919`. `git fetch origin dev`: still `bba61277f`, **nothing came in**. Site: `test_site` on my own stack (`gci-bench`, `gci-db`, `gci-redis`, plus a temporary `gci-proxy` for the browser). Schema: this branch's code (bind mount). I did not touch `a176-*` or `alv659-*`. One run at a time.

### Verdict: **PASS WITH KNOWN DEFECTS**
- All three P1 defects (QA-1, QA-3, D-1) are closed. Proven (see 10.2).
- **New defect N-1 (P2): an HR user with no Employee record gets the Check-ins link and the page, but "Open history" is refused** with "Only an active employee can do this." I would fix this before release (10.3).
- **D-6 (P2) still open: the rhythm control is a dropdown with no "every Monday" help text.** The spec (AC-35) and prototype-v2 draw three big radio rows. The engineer chose not to change it. This needs Surbhi's yes or a fix (10.4).
- Nothing here authorises a push or a deploy.

### 10.1 What I ran (all "Ran it")
| What | Result |
|---|---|
| `test_goal_checkins_qa_176` (mine, 35 tests) | **First run: 1 failure, `test_ac48_nobody_but_the_current_manager_can_reply_over_http`** ("'goal_checkins.send_reply' not found in ''"). The `security.log` here rotates at about 100 KB (`security.log.1` was 99,947 bytes) and had turned over during the run, so my helper `log_since` read from an offset past the end of the new file. **Inference** (the rotation time fits; I did not catch it in the act). I fixed my helper to read the end of `security.log.1` plus the new file; I checked the helper on a made-up rotated log (normal and rotated cases both return the right lines). **Re-run after the fix: 35 run, OK (124 s).** This is test debt in my own file (P3, fixed), not a slice defect |
| `test_goal_checkins` (engineer) | 50 + 6, OK |
| `test_goal_checkin_rows_663` | 7, OK |
| `test_portal_security_010` | 45 + 5, OK |
| `test_notices_076` | 30, OK |
| `test_home_076` | 6 + 18, OK |
| `test_loan_reminders_inbox_175` | 10, OK |
| `test_inbox_parts_042` | 32, OK |
| `test_inbox_counts_034` | 17 + 2, OK |
| `test_count_matches_list_045` | 2, OK |
| `test_no_repeat_queries_044` | 11, OK |
| `test_scale_flatness_044` | 15, OK (1 skipped) |
| `test_approvals_099` / `_personas_099` / `_http_099` | 26 / 8 + 2 / 16, OK |
| `test_announcements_076` | 59, OK |
| `test_held_statement_ceiling_104` | 2, OK |
| `test_held_reminders_104` | 39 (+ the next summary was the goals app, below), OK, 582 s |
| `test_slice_100_documents` / `_ac86` | 52 + 1 / 2, OK |
| `test_frame_endpoint_registry_034`, `test_ess_parts_034`, `test_panel_source_042` | 9, 8, 7, OK |
| **`test_expense_birthdays_076`** | **35 run, 1 error** (same one as last time, `test_the_department_approver_is_used_when_the_employee_has_none`, "Department C076 Dept - A215O does not belong to company: S044F Flatness Company") |
| `--app alvoraa_goals` (whole app) | 18, OK (2 skipped) |
| DOM: `portal_goal_checkins_176_test.js` alone | 80 passed, 0 failed |
| DOM: full `scripts/run_dom_tests.js` | **61 run, 0 not run, 0 failed** |

Inbox and Home (the files that share a query with `get_checkin_home`): `test_inbox_parts_042`, `test_inbox_counts_034`, `test_home_076`, `test_loan_reminders_inbox_175`, `test_no_repeat_queries_044` all OK, so the extra HR work in `get_checkin_home` did not break a query budget there.

**`test_expense_birthdays_076` on a clean origin/dev:** I made a throwaway checkout of `bba61277f` (no slice code), mounted it into a second container on the **same** `test_site` (same leftover companies), and ran that one module. **Same single error, same message.** **Proven: it is not ours.** The cause (the "S044F Flatness Company" left by an earlier test module) stays an inference. It is older test debt (P3). The throwaway container and worktree are removed.

**Not run:** the whole `--app alvoraa_portal` run (about 7,283 test methods, about 5.5 hours at the speed I measured; I did not start it). So I cannot say the whole app is green; the modules above are the ones this slice touches or shares a query with. The migrate dry run (AC-79), AC-82, AC-88 and AC-95 are as before (manual or for Surbhi).

### 10.2 Each earlier defect, checked myself

How I made sure the browser served the new file: `sites/assets/alvoraa_portal/js/ess/portal.js` and the worktree file have the same md5 (`e074808d…`), and in every browser run I first asked the page whether `orgCiChosen` and `ciOpenMine` exist (both did, at 390 px and at 200% zoom). Browser = headless Chromium (Playwright), made-up "Qb…" people, 390 px phone and 683 px (200% zoom of a 1366 px screen).

| ID | Result | Proof (Ran it) |
|---|---|---|
| **QA-1** P1 (PRIV-1: HR GET leaves no audit row) | **Closed. Proven.** | Over HTTP as HR: `GET get_history` = **403**, no words in the body. `POST get_history` = 200 with the words. The access log (`Alvoraa Photo Access Log`, source "Check-in history") holds exactly **one** row for that day: the POST. None for the GET. The portal itself POSTs (browser network log: `POST ...get_history`). Break-test: with the POST-only rule switched off in-process, `test_priv1_an_hr_read_by_get_is_logged_too_or_refused` fails ("200 not found in (403, 405)") |
| **QA-3** P1 (rhythm box snaps back) | **Closed. Proven.** | Browser, 390 px and 683 px: choose Weekly, the box keeps **Weekly** and the button reads "Save: Weekly, 2 people"; choose Quarterly, it keeps Quarterly and reads "Save: Quarterly, 2 people". I did not press Save, so the company rhythm is unchanged. 2 of the DOM checks cover it (80 pass) |
| **D-1** P1 (no "Check-in history" on Team View) | **Closed. Proven.** | Browser, 390 px and 683 px, as the manager: a "Check-in history" button on each of the 2 report cards (44 px high, inside the screen). Click opens the sheet; the network log shows `POST ...get_history`. No sideways scroll. No automated test of the button itself (the Team panel is not driven in jsdom): **untested control (P3)**, covered by this browser run only |
| **D-2** P2 (no "All my check-ins") | **Closed.** | Browser, as the employee: Objectives & KPIs has "All my check-ins"; it opens a sheet titled "All my check-ins" with her notes newest first ("8 Nov 2026 ... 30% done · On track ..."). No sideways scroll at 390 or 683 px. Backend paging test passes. Not tested here: "Show older" with more than 50 rows in the browser (the Python paging test covers 55 rows) |
| **QA-2** P2 (old rows read 0%) | **Closed at read time. Proven.** | `test_ac2_old_rows_without_percent_or_outlook_load_as_blank` is a normal test and passes. Break-test: with `_pct` replaced by the plain column, it fails. See 10.5 for every other reader |
| **D-3 / AC-97** P3 | **Closed by the decision S-2.** | Browser network log on first load, as the employee, the manager and HR: exactly one request, `POST ...get_checkin_home`. `assets.json` is not in the diff against origin/dev (0 matches). Server cost, over HTTP through my proxy, warm, 25 calls each: employee 21 ms median (p95 23), HR 27 ms (p95 29), HR with no Employee 18 ms (p95 20); payloads 271, 154, 126 bytes. Budget: 500 ms. [One small sample on a 9-person tenant, not the 1,000-person volume. First-call cost in a cold worker not measured by me] |
| **D-4** P3 (AC-59 marker) | **Closed. Proven.** | I moved Asha's `reports_to` to Sunil in the database, then (as Asha) opened "All my check-ins": "The manager changed. QbRavi until 14 Dec 2026, QbSunil now". Break-test: with the new-manager entry dropped, `test_ac59_the_marker_names_the_new_manager_...` fails. I put `reports_to` back. The wording is "The manager changed.", not the drawn "Your manager changed." (P4) |
| **D-5** P3 (AC-70 HR Home row) | **Closed. Proven.** | I made one person with no manager send a check-in; as HR, Home shows "1 person has no manager on record. Their check-ins wait for HR until a manager is set." with an **Open** button. Break-test: with the count forced to 0, `test_ac70_...` fails ("0 not greater than or equal to 1"). I put the manager back |
| **D-6** wording (AC-19, AC-35 count, AC-52) | **Mostly closed; the dropdown stays (see 10.4)** | AC-19, browser, 390 and 683 px: I held the send past 15 s and never let it through. The footer then reads exactly "We did not get an answer from the office. Your check-in may have gone through. We check before sending again, so please do not send twice." and the button reads "Check if it went through". Pressing it (nothing was saved) shows "It did not go through. What you wrote is still here. Try again." and the button "Try again", with my numbers still in the boxes. **Not run by me: the "it did go through" half in the browser** (the DOM test covers it). AC-35 count on the button: closed (QA-3 line). AC-52 reply label "(your manager until ...)": DOM-tested by the engineer, not read by me in the browser |
| **S-1** cancelled goal skipped with a message | **Closed. Proven.** | Browser, 390 and 683 px: I opened the form, closed one of three goals in the database meanwhile, pressed Send. The done screen says "1 goal was closed, so it was not sent". Rows before and after: closed goal 6 -> 6 (no new row), an open goal 9 -> 10 (one new row). Break-test: with the message blanked, `test_ac91_a_closed_goal_is_skipped_...` fails. A colleague's goal is still a refusal (that part of the same test passes). I set the goal back to Active |
| **S-3** HR with no Employee gets the link | **Closed for the link; see N-1 for what happens next.** | Over HTTP: HR user with a Company A permission and no Employee: `get_checkin_home` 200 (`employee: null, hr: true`); `hr_checkins` shows only "QB Company A"; asking for Company B = 403 "That company is outside the companies you look after."; history of a Company B person = 403. HR role with no company set: 403 "No company is set for you in HR." A user with only the Employee role: 403 "Only HR can open this page." A System Manager with no HR role: 403 (same). Browser, both widths: the HR-no-Employee user sees the Check-ins link and only QB Company A; the System Manager and the Employee-only user see **no** link. Break-tests (two): early branch removed -> the test errors "Only an active employee can do this"; scope widened to all companies -> the test fails on "only the company they are permitted" |
| P4 copy that was fixed | **Closed.** | Browser: form title "December check-in", button "Send to QbRavi", "1 person" on the HR page and card |
| `_no_store()` kept | Accepted | The engineer's test `test_history_sets_no_cache` pins it. Not re-proven by me |

### 10.3 New defect found in this round

| ID | Sev | What | How to reproduce | Expected | Actual |
|---|---|---|---|---|---|
| **N-1** | **P2** (S-3, AC-60 to AC-62) | An HR user **with no Employee record** can open the Check-ins page (S-3) but can open **no** person's history | Sign in as an HR Manager who has a Company permission and no Employee record. Portal, left menu, **Check-ins**, filter "Checked in", **Open history** on a name. Same over HTTP: `POST get_history` with that person's id | the history opens, with the line "Your opening of this history is recorded", and one access-log row | **403** "Only an active employee can do this. Ask HR if you think your record is wrong." (a red message at the bottom of the page in the browser; the page itself is names only, so the user can do nothing useful). Cause: `get_history` begins with `_gate()`, which needs an Active Employee, before `who_may_read` ever allows HR. `get_checkin_home` and `hr_checkins` got the HR-only branch in round 1b; `get_history` did not. No data leaks (it is a refusal), so this is a missing function, not a privacy problem. Proof of a working HR **with** an Employee: the same call as that HR returns 200. The new test `test_hr_with_no_employee_record_gets_the_link_and_only_their_companies` stops at the page, so nothing pins this. I did not add a failing pin test (the engineer's fix will come with one); owner: `hrms-fullstack-engineer` |

I did not find another new defect. The engineer's side effect (a person with no Employee and no HR role now sees "Only HR can open this page." from `get_checkin_home`) is confirmed over HTTP, and both are refusals.

### 10.4 The two items the engineer left, graded

| Item | Spec / prototype | My grade |
|---|---|---|
| Rhythm control is a dropdown with no help text | AC-35: "offers Weekly 'every Monday', Monthly 'on the 1st of the month', Quarterly 'on 1 Jan, 1 Apr, 1 Jul and 1 Oct'". UX design section: "three big radio rows, 44 px". prototype-v2 line 436 builds those three rows with that text. Surbhi's rule: build it as drawn; any change needs her yes. | **P2 (open).** It works (QA-3 is closed), but a dropdown hides which day each choice means, which is the reason the help text was drawn. The AC is literally not met. Either build it as drawn, or get her written yes to the dropdown and change AC-35 |
| P4 copy left alone | "Reply sent." instead of the drawn wording; dates follow the browser locale; "The manager changed." instead of "Your manager changed."; the Home card is a separate card, not inside "Pending for you" (decision D-B); duplicate "replied on" Home lines; the "now" for a manager who has not replied (D-D, accepted) | **P4**, except the Home card placement, which I grade **P3** because D-B says to use the live "Pending for you" rather than a new strip. None blocks release |

### 10.5 QA-2: every reader of `completion_pct` (grep of the whole worktree: Python, JS, HTML, JSON, reports; not `docs/`)
- `goal_checkin.json` / `goal_check_in.py`: the field and its 0 to 100 check on save. Not a reader.
- `goal_checkins.py`: the four SELECTs that return the number (latest per goal for the Home form, `get_history`, and `get_waiting` twice: the note and the "previous %") all go through `_pct()`. The only other mention is the validation of what a person sends.
- `portal.js`: it sends `completion_pct` and draws `r.completion_pct` from those four answers; line 28923 already shows nothing when it is null.
- `notices.py`, `alvoraa_goals` (hooks, permissions, `goal_api.py`, `scheduled_jobs.py`), `hrms/`: mention the doctype or `progress_pct` of **Individual Goal**, never `completion_pct`. No report, no Inbox query, no HR-page count reads the column. Check-ins have no Desk or REST door (ALV-663) either.
- **Result: no other reader would show 0%.** Limits (by the engineer's own note, and I agree): old rows still hold a stored 0; a row written by any new door without an outlook would also read blank. Today the only writer is `send_checkin`, which always sets an outlook. [Inference from the grep; the test proves the four SELECTs.]

### 10.6 Break-tests for the tests that are new since last report
Method: switch one thing off **in-process** (a script piped in on standard input; no repo file touched), run only that test, expect a failure. All "Proven".

| New test | Break | Result |
|---|---|---|
| `test_priv1_an_hr_read_by_get_is_logged_too_or_refused` | GET allowed on `get_history` | fails: "200 not found in (403, 405)" |
| `test_ac2_old_rows_without_percent_or_outlook_load_as_blank` | `_pct` replaced by the plain column | fails |
| `test_ac59_the_marker_names_the_new_manager_before_they_have_written_anything` | the entry for the new manager dropped | fails ("the marker shows at once...") |
| `test_ac70_hr_home_carries_the_no_manager_count_...` | `_no_manager_count` returns 0 | fails ("0 not greater than or equal to 1") |
| `test_ac91_a_closed_goal_is_skipped_the_rest_save_and_the_person_is_told` | message blanked | fails ("1 goal was closed, so it was not sent" missing) |
| `test_hr_with_no_employee_record_gets_the_link_and_only_their_companies` | (a) the Employee gate put back in front | fails: "Only an active employee can do this" |
| same test | (b) the company scope widened to every company | fails: "only the company they are permitted" |

7 of 7 failed for the reason I expected. The engineer's 7 DOM break-tests I did not repeat (I ran the 80 checks green; the DOM file is the engineer's).

### 10.7 Human checklist changes
HC-6 (Org Settings, Weekly) and HC-7 (Team View history button) now pass in my browser run; re-walk them on dev. Add: **HC-9** (ESS portal, left menu **Check-ins**, as an HR user with no Employee record: the page opens and **Open history** must open a history. **Today it fails: N-1**), and **HC-10** (Org Settings, Goal check-ins card: radios with "every Monday" text. **Today it fails: D-6**). I have not walked these on dev.

### 10.8 Cleanup
The gci containers are stopped at the end of the run; the temporary proxy and the throwaway origin/dev worktree are removed. The made-up "Qb" people stay in `gci-sites` (local only). Asha's and Imran's managers and the closed goal were put back after each browser step.


---

## 11. Re-test after fix round 2, the review fixes and the rebase (14 Dec 2026)

Tester: hrms-test-automation-engineer. Code under test: worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, head `115fbb085`, rebased onto `origin/dev` `bcc069d56` (45 commits of the loan slice came in). `git status` in the worktree is clean; I added no code. **`origin/dev` has moved since: 2 newer commits, `b22ddc30a` and `83be77b17`. This branch is not rebased onto them.** Site: `test_site` on my own stack (`gci-bench`, `gci-db`, `gci-redis`, plus a temporary `gci-proxy` and a throwaway `gci-base`, all removed or stopped). I ran `bench migrate` on `test_site` first, so the schema is this branch's. I did not touch `a176-*` or `alv659-*`. One run at a time.

### Verdict: **PASS.** No new defect in the slice. Everything red in this round is on the loan slice's own tests, and I proved each of those is red on the clean `bcc069d56` too (11.3). Two things I could not finish are listed in 11.2.
Nothing here authorises a push or a deploy.

### 11.1 Things to know first
- **The `sites/assets` copy in `gci-bench` was stale at the start.** `portal.js` there had md5 `53749d6e...`, the worktree's is `ec5d67a4...`. A browser run against it would have tested old code. I copied the file in (as root, inside the container) and checked three ways: the container copy, the file served over HTTP, and the worktree file are all `ec5d67a402a24d95c94324236b11a119`. `panels.css` was already equal (`5de1e1a2...`). [Ran it]
- **Desk could not be drawn on this stack** (no built Desk assets, and I may not run `bench build`). So HC-5 (Desk access log) is **not** checked in a browser. What I did check: after HR opened a history in the browser, the log table holds **1** row with source "Check-in history" (`LOGROWS 1`, both widths). [Ran it]
- `scale_flatness_044` took 2,748 s this time, last round 460 s. It passed. The host load average was about 70 (an Android emulator and other benches). [Inference: load, not code; not proven]

### 11.2 Not finished or not run
- **`test_advance_qa_095` (loan slice) did not finish.** It spun a CPU for 1 h 39 min on the branch. I killed it. On the clean `bcc069d56` (second container, same site) it also did not finish in 400 s. So it is not caused by this slice. [Proven: same on the baseline]. Nobody should read it as green.
- **The whole `alvoraa_portal` app (about 354 test files)** was not run. I ran the modules in 11.3, which are the check-in files, the 23 neighbours from my earlier rounds, and every loan or advance module (grep of `advance_` and `loan_` in tests).
- Desk screens in a browser (above). HC-8 (migrate dry run, release-note sentences, usability session) stays manual.

### 11.3 Commands and numbers (all "Ran it", this session; first and second batch summaries both read)
Command per module: `python -m frappe.utils.bench_helper frappe --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>` (same as `bench run-tests`), queue emptied before each.

| Module | Result |
|---|---|
| `test_goal_checkins` | 49 + 6, OK |
| `test_goal_checkins_qa_176` (mine) | 40, OK |
| `test_goal_checkin_rows_663` | 7, OK |
| `--app alvoraa_goals` | 18, OK (2 skipped) |
| Neighbours: `test_portal_security_010` 45 + 5, `test_notices_076` 30, `test_home_076` 6 + 18, `test_loan_reminders_inbox_175` 10, `test_inbox_parts_042` 32, `test_inbox_counts_034` 17 + 2, `test_count_matches_list_045` 2, `test_no_repeat_queries_044` 11, `test_scale_flatness_044` 15 (1 skipped), `test_approvals_099` 26, `_personas_099` 8 + 2, `_http_099` 16, `test_announcements_076` 59, `test_held_statement_ceiling_104` 2, `test_slice_100_documents` 52 + 1, `_ac86` 2, `test_frame_endpoint_registry_034` 9, `test_ess_parts_034` 8, `test_panel_source_042` 7, `test_held_reminders_104` 39 (813 s) | all OK |
| `test_expense_birthdays_076` | 35, **1 error** (old leak: "Department ... does not belong to company: S044F Flatness Company"). **Same on `bcc069d56`** |
| Loans, all OK: `test_advance_access_095` 27, `test_advance_change_659` 58, `_659_657` 2, `test_advance_hr_payroll_095` 21, `test_advance_na_095` 49, `test_advance_opening_174` 62, `test_advance_payout_175` 31, `_175_qa` 16, `test_alv625_626_deduction` 8, `test_alv627_also_on_positions` 8, `test_erpnext_integration_178` 15, `test_frappe_api_calls` 4, `test_loan_gates_176` 45, `_176_qa` 7, `test_loan_hold_176` 31, `test_manager_release_audit` 20, `test_old_balances_657` 64, `_657_qa` 9, `test_alv589_independent_audit` 51, `test_review_screens_010d` 39 + 1, `_copies_010d` 37, `_line_hr_010d` 9 + 1, `_fixround_010d` 38 + 6, `_fixround2_010d` 12 + 3 | all OK |
| `test_advance_change_659_qa` | 25, **2 errors**: "Year start date or end date is overlapping with Fiscal Year TEST-2026-2027". **Same 2 on `bcc069d56`** |
| `test_advance_opening_174_qa` | 18, **1 error**, the same fiscal-year overlap. **Same on `bcc069d56`**. (It also leaks a Holiday List "T174 no holidays" that makes the next run fail with a duplicate; I deleted it by hand each time) |
| `test_alv625_627_js` | 10, **5 failures**: `ReferenceError: flt is not defined` in the Desk script harness. **Same 5 on `bcc069d56`.** Origin/dev `b22ddc30a` ("fix the Desk-script node test (dev CI failed 5 tests)") defines `flt` and `cint` in that test, so it is already fixed upstream. [Proven: diff read] |
| `test_advance_rules_095` | **First run 34, 1 error** (`test_ess_stock_rights_cannot_delete_or_rewrite_a_request`, PermissionError at `doc.save()`), straight after I had killed the hung module. **Re-run alone: 34 + 10, OK. `bcc069d56`: 34 + 10, OK.** I could not reproduce it and did not find the cause. [Inference: state left by the killed run; not proven]. Test debt (P3) for the loan slice's owner |
| DOM, `node scripts/run_dom_tests.js` | **61 run, 0 not run, 0 failed** |
| DOM, `portal_goal_checkins_176_test.js` alone (copy of HEAD) | 96 passed, 0 failed |

### 11.4 Browser walk (headless Chromium via Playwright, made-up people `Qb...` and `Qc...`)
Script `/private/tmp/claude-501/s/474549855806/scratchpad/b/w.js`, screenshots `.../b/shots/w-m-*` (390 px) and `w-z-*` (683 px = 200% zoom). I reset the made-up data and ran the daily job before each pass. On the phone width I opened the menu with the hamburger, as a person would. **Result: 42 of 42 checks pass at 390 px, 42 of 42 at 200% zoom, no sideways scroll on any screen, every button in the form at least 44 px.** My first 390 px pass had 2 failures that were my script, not the product (I read the pressed colour before the 0.3 s transition ended, and my "manager changed" data put a note from today under the old manager, so the marker sat first). I fixed the script and re-ran all of it from the reset.

| Case | Result |
|---|---|
| HC-1 Employee Home card, form, gaps, Needs-help note naming the manager, send, "Sent to QbRavi... next check-in is due 1 Jan 2027" | Pass |
| NEW Home card sits **inside** "Pending for you"; Pending's own "Nothing waiting on you." is hidden while the card has something | Pass |
| NEW pressed outlook button: pressed `rgb(239,245,243)`, other transparent | Pass |
| HC-2 manager: waiting list shows "30% to 50% done", empty reply refused, confirm wording, "Reply sent." | Pass |
| NEW notes stack: every `.ci-item` is a full-width block (358 of 358 px); Reply box opens under the note at full width | Pass |
| HC-3 employee Home: "New replies from your manager ... replied on ..." | Pass |
| HC-4 HR: four counts, own company only, list has names and no note words, history shows "Your opening of this history is recorded", no Reply control | Pass |
| NEW **no-manager number is 2 on the Home row, the HR card and the bell** (Home, card and the bell text read from the real screens and the Notification Log) | Pass |
| HC-6 and HC-10 rhythm: three radio rows with "every Monday", "on the 1st of the month", "on 1 Jan, 1 Apr, 1 Jul and 1 Oct"; rows 65 px high; Weekly stays chosen; button "Save: Weekly, 2 people" (not pressed, so nothing saved) | Pass |
| HC-7 Team View: "Check-in history" button on both reports; it opens the person's history | Pass |
| HC-9 HR with no Employee record: link shows, only Company A people, Open history works | Pass |
| NEW System Manager + HR, Company B permission only: link shows, page lists Company B only, a Company A person's history is 403 | Pass |
| NEW System Manager + HR, no Company permission: no link, page and history refused ("No company is set for you in HR.") | Pass |
| NEW leaver with an HR role: no link; history, HR page and Home all refused with "Only an active employee can do this." | Pass |
| NEW manager-change marker: dashed block with an icon, "The manager changed. QbRavi until 8 Nov 2026, QbSunil from 2 Dec 2026", between the two managers' notes | Pass |
| **Loans, after the rebase:** HR Home "Pending for you" draws the loan row ("Loan or advance - waiting 4 days", Open button) next to the check-in card; no sideways scroll | Pass, **with a limit**: I edited the `get_inbox` answer in flight to add one made-up `loan_reminders` row, so this proves the incoming `portal.js` draws it, not that the server builds it. The server side is `test_loan_reminders_inbox_175` (10 OK) |
| HC-5 Desk access log | **Not checked in a browser** (11.1). Table row confirmed |
| HC-8 | Manual |

### 11.5 Break-tests for tests added since my last report (in-process, nothing in the repo edited)
**Python: 17 of 17 broke for the right reason** (script `.../scratchpad/breaks3.py`; each failure message read).
- `test_n1_hr_with_no_employee_record_can_open_history_...`: Employee gate put back in front, fails "Only an active employee can do this"; scope check says yes to everyone, fails "PermissionError not raised".
- `test_b1_a_leaver_with_an_hr_role_...`: leaver check off in the gate, fails "PermissionError not raised"; leaver filter off in the bell, fails "'...hrleft' unexpectedly found ... and does not reach the leaver".
- `test_m1_a_system_manager_with_an_hr_role_is_held_...` (5 breaks): every-company scope, per-person scope back to `access`, bell override off, Administrator shortcut back ("'hr' is not None"), ordinary HR narrowed. All fail.
- `test_m2_the_no_manager_number_is_one_number_...` (4 breaks): people need a goal again, leavers counted, bell marker without the company, Home number off by one ("5 != 4"). All fail.
- `test_the_rhythm_card_follows_hr_companies` (2) and the new AC-83 lines in `test_ac83_a_plan_without_goals_gets_nothing` (2): card and save on the wrong scope or ignoring the goals plan. All fail.

**DOM: 10 of 10 broke.** Pressed fill removed; marker solid instead of dashed; old `.ci-item{display:flex}` rule back; `ci-busy` never set; Team View button ignoring the goals plan; check-in card moved out of Pending; "every Monday" help removed; Save sending a fixed rhythm; reply lines not de-duplicated per goal; marker never drawn. One of my own first patterns for the marker hit a different CSS rule and the test did not fail. That was my mistake, not a hollow test: aimed at `.ci-marker{...border:1px dashed` it fails ("the manager-change marker is a dashed line").

### 11.6 Subtract pass and clean-up
Tests added: none. Removed: nothing to remove. Containers: `gci-bench`, `gci-db`, `gci-redis` stopped; `gci-proxy` and `gci-base` removed; the baseline copy of `bcc069d56` in my scratch folder deleted. The made-up users `s010.qb.*` and `s011.qb.smhrb`, `s011.qb.smhrn` stay in the local `gci-sites` volume only. I did not touch any other user.

### 11.7 Findings
| ID | Sev | What | Owner |
|---|---|---|---|
| none | - | No defect found in slice 176 this round. All three earlier P2 items (N-1, D-6, Home card placement) and the new screens behave as the spec and decisions say | - |
| T-1 | P3 | `test_advance_qa_095` does not finish on `gci` (also not on `bcc069d56`) | loan slice owner |
| T-2 | P3 | `test_advance_opening_174_qa` and `test_advance_change_659_qa` fail on a site that already has Fiscal Year `TEST-2026-2027`; the first also leaks "T174 no holidays". On a fresh CI site they may pass; I did not test that | loan slice owner |
| T-3 | P3 | `test_advance_rules_095::test_ess_stock_rights_cannot_delete_or_rewrite_a_request` failed once after a killed run, passes alone | loan slice owner |
| T-4 | P3 | `test_expense_birthdays_076` leak from `test_scale_flatness_044` (known since round 1) | old test debt |
| T-5 | P4 | `test_alv625_627_js` red here; fixed on `origin/dev` by `b22ddc30a`. A rebase onto it will clear it | none |

Human checklist (section 8) changes: HC-6, HC-7, HC-9, HC-10 now pass in my browser run; re-walk them on dev. HC-5 still needs a person at the Desk.
