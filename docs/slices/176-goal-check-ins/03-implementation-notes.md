# 176 Goal check-ins: implementation notes

Built in worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, on top of
`origin/dev` at `bba61277f8d5216ed608f97c62046a64d6d9e501`. Local only. Nothing pushed, nothing deployed.

Commits (three, all mine):

| SHA | What |
|---|---|
| `d36deec7f` | The feature: check-in form, send, waiting list, reply, history, HR page, bells, rhythm, Inbox part, old modal removed |
| `a6ef842f5` | Two statement budgets in `test_approvals_099.py` go up by one (the Inbox read has one more COUNT) |
| `dcd8ff592` | The Photo Access Log option test now reads the JSON file a bad rebase would change |

## What else moved while I worked

`git fetch origin dev` was run before the first edit, before the commit, before the break-tests and at the end. **Every time it showed
0 commits ahead of `bba61277f`.** Nothing came in from anyone else, so there was no rebase and nothing of theirs to prove survived.
The names the rule asked me to grep after a rebase were checked on my own tree: `ciOpenForm`, `ciOpenWaiting`, `ciOpenHr`, `ciHome` are in
`portal.js` (15 hits); `gpSubmitCheckin` and `create_checkin` are in neither `portal.js` nor `goals_api.py` (0 hits).
`git status` shows a clean worktree after each break-test restore.

## What was built, file by file

Ladder rung for the whole slice: **extend**. It reuses the existing `Goal Check-In` DocType, `Notification Log`, the Inbox `Part`
mechanism, the Company doctype and the Photo Access Log. One new Python module, no new DocType, no new app. Cheaper rungs were
rejected in `00-impact-analysis.md`.

| File | Mechanism | Why |
|---|---|---|
| `alvoraa_goals/.../goal_check_in/goal_check_in.json` | extend | New fields (`completion_pct`, `trajectory`, reply fields, `reply_owed`, `nudged_on`, `manager_at_write`, `client_key`), `employee` and `goal` indexed, `note` no longer required. The file was re-saved with indent 1, so the diff looks large (196 lines). Permissions unchanged: System Manager only (ALV-663). |
| `.../goal_check_in/goal_check_in.py` | extend | `validate` on a new row only: trims and limits the note, checks the outlook and percent, needs a note when "Needs Help", sets `reply_owed`. |
| `alvoraa_portal/goal_checkins.py` (new, 854 lines) | build | All endpoints, the one read rule `who_may_read`, the due rule, the daily job, the Company guard. One module so the read rule lives once. |
| `alvoraa_portal/hooks.py` | configure | `after_migrate` and `after_install` create the Company field; Company `validate` hook; one cron entry `15 7 * * *`. |
| `alvoraa_portal/inbox_api.py` | extend | New `checkin_replies` part (the manager's waiting count). Added to `PARTS`, `ROW_KEYS` and the `get_nav_counts` total. |
| `alvoraa_portal/notices.py` | extend | `Goal Check-In` joins the own-copy bell classes. Without this the bell feed hides every check-in bell (see break-test 8). |
| `.../alvoraa_photo_access_log.json` | configure | New `source` option "Check-in history". |
| `goals_api.py` | delete | `create_checkin` and `get_checkins` removed. |
| `goals_&_performance.json` (Desk sidebar) | delete | The Desk link to Goal Check-In removed. |
| `portal.js`, `growth-modals.html`, `panels.css` | replace | Old modal and its functions removed. New "Goal check-ins" block: form, send, history, waiting list, HR page, Home card, settings card. `.ci-*` styles use the existing tokens. |
| `frame.html`, `parts/home.html`, `parts/org-settings.html` | extend | HR nav link (hidden until the server says HR), Home card (placed after Leave balance so the 076 card order holds), the rhythm card. |
| Tests | see below | |

A check-in writes nothing to `Individual Goal`. Nothing reads `Goal Check-In` for a score (`test_ac85`).
No cache anywhere: the rhythm and the manager are read from the database each time (no invalidation to define).

## Security and privacy requirements, and the line that meets each

| Requirement | How |
|---|---|
| One read rule | `who_may_read`: self, manager (live `reports_to`, both Active, no chain, no skip-level), HR. |
| HR role comes first | A System Manager has `employee_in_scope` true for everyone, so the role is tested before the scope. Break-test 1. |
| All-or-none, safe to send twice | Row lock on the Employee, `client_key` checked after the lock. Break-test 2. |
| The reply is final | Re-read under `for_update=True` before the write. Break-test 3. |
| HR read is logged first, fail closed | `_log_read` runs before any words are returned; if it cannot be written, no words come back. Break-test 4. |
| No score moves | Break-test 5. |
| Only HR of that company sets the rhythm | Company `validate` guard reusing `held_day._may_change_settings`. Break-test 6. |
| Bells never email | Type "Alert" never emails (Frappe `hooks.py`), and a test asserts the `Email Queue` count is unchanged. |
| No words in logs or bells | `test_ac76`: the words never leave the row. Bells carry a count, never text. |
| Phone draft | Key `ci-draft:<Employee id>`, 7-day expiry, others swept on load. DOM test. |
| Notes drawn as text | `esc()` or `textContent` only. DOM test with an `<img onerror>` note, goal name and reply. |
| `ignore_permissions` | Three uses in `goal_checkins.py`, each commented in `CEILINGS` in `test_portal_security_010.py`. `goals_api.py` goes 13 to 11. |

## AC list

The tests in `test_goal_checkins.py` carry the AC number in the method name (`acNN`); I did not build a table that maps all 17 stories to
tests, so a full traceability check is **not done** and is left to the test engineer. I know of no AC I could not satisfy. Two things I did not or could not check:

- **Real browser.** All screen checks are jsdom against the real page and the real `portal.js`. I did not drive a real browser or a real
  phone. The feature video (a separate step) will be the first real-browser run. **Not checked.**
- **200% zoom and a narrow phone viewport** were not looked at by eye. The CSS has one `max-width:480px` rule. **Not checked.**

## The seven dimensions, against the code as written

| Dimension | Before | After | Evidence |
|---|---|---|---|
| Performance | Old modal wrote one goal at a time | **neutral to improves** | Inbox COUNT 10 ms at 400,000 rows. `get_checkin_form` 24 statements, 51 ms; `get_checkin_home` 17 statements, 28 ms (measured on a site with 1,000 seeded people). Budget is 500 ms. |
| Security | `create_checkin` trusted a goal id | **improves** | One read rule, role first, server side everywhere; every refusal is logged through `access.refuse`. |
| Reliability | No job | **neutral** | Daily job is one job per company, a failure in one cannot stop the next (`test_ac33`), a second run does nothing (0.06 s, 0 belled). Send is safe to send twice. |
| Scalability | n/a | **neutral** | Statement count is the same for 5 and 30 reports (`test_ac41`). The job is linear in people due: 1,000 people, 20.2 s, 4,362 statements, inside the 900 s timeout. |
| Maintainability | Logic split in `goals_api` | **improves** | One module, one rule. Cost: 854 new lines in one file. |
| Data integrity | A check-in could overwrite a goal score | **improves** | A check-in touches no goal row (break-test 5). Indexes added on `employee` and `goal`. |
| Compliance / privacy | Any employee could read notes (ALV-663, already closed) | **improves** | HR reads are logged first; words never reach logs, bells or lists. |

## Measured numbers

All on my own stack (`gci-bench`, `gci-db`, `gci-redis`), site `test_site`, MariaDB.

**Index on `employee` (the Inbox COUNT).** A scratch copy of `tabGoal Check-In` with 400,000 rows, 5,000 people, a manager with 25 reports;
the real statement from `_WAITING`, best of 7:

| | time | EXPLAIN |
|---|---|---|
| with the `employee` index | **10.2 ms** | `c` type ref, key `employee`, rows 34 |
| without it | **1,542.8 ms** (median 2,352 ms) | `c` type ALL, 342,506 rows |

The index stays. **Index on `goal` (the history read for one goal):** 0.46 ms with it, 1,990 ms without. It stays too.
The scratch tables were dropped afterwards. Result count was 1,334 in both runs.

**Job at 1,000 people (one company, all due):** 20.2 s, 4,362 statements, 1,000 bells written; second run 0.06 s, 0 belled. About 20 ms per
person, so the 900 s timeout holds to roughly 45,000 due people in one company. The seeded rows were removed (0 employees left).

**Inbox budget:** `get_inbox` is 61 statements with 5 waiting and 61 with 40. The count is one statement, so two budgets in
`test_approvals_099.py` went from 60 to 61 and from 25 to 26. That is a deliberate change, not drift. `get_nav_counts` stayed under 25 (23).

## Tests

Run on my stack (`bench --site test_site run-tests --app alvoraa_portal --module ...`). Counts are the tests each module ran:

| Module | Ran | Result |
|---|---|---|
| `test_goal_checkins` (new) | 56 (50 + 6) | OK (final run after the last edit) |
| `test_goal_checkin_rows_663` (rewritten for `send_checkin`) | 7 | OK |
| `test_portal_security_010` | 50 (45 + 5) | OK |
| `test_notices_076` | 30 | OK |
| `test_home_076` | 24 (6 + 18) | OK |
| `test_loan_reminders_inbox_175` | 10 | OK |
| `test_inbox_parts_042`, `test_inbox_counts_034`, `test_count_matches_list_045`, `test_no_repeat_queries_044`, `test_scale_flatness_044` | 32, 19, 2, 11, 15 (1 skipped) | OK |
| `test_approvals_099` | 26 | OK after the budget change (failed 2 before it) |
| `test_approvals_personas_099`, `test_announcements_076`, `test_held_reminders_104`, `test_held_statement_ceiling_104`, `test_expense_birthdays_076` | 10, 59, 39, 2, 35 | OK |
| `test_slice_100_documents`, `test_slice_100_ac86`, `test_frame_endpoint_registry_034`, `test_ess_parts_034`, `test_panel_source_042` | 53, 2, 9, 8, 7 | OK |

Static checks (all OK): `check_app_integrity.py` (1,220 checks), `check_api_paths.py` (0 unresolved), `check_scope_traps.py` (**run in the
bench image's Python 3.14; the Mac's 3.9 cannot parse one HRMS file, so on the Mac it fails on an unrelated file**), plus
`check_portal_handlers.js`, `check_portal_trays.js --static`, `check_undefined_js.js`, `check_design_system.py`, `check_tag_balance.py`,
`check_portal_assets_gate.py`, `check_brand_spelling.py`, `check_tracked_keys.py`, `check_no_demo_passwords.py`. `assets.json` is not in the diff.
**Not run:** `ruff` (not installed on this Mac), `check_event_refusals.sh` (needs a compose project name).

DOM tests: `node scripts/run_dom_tests.js` gave **61 run, 0 not run, 0 failed** (my file `portal_goal_checkins_176_test.js`: 42 checks,
registered in the runner; `EXPECTED_BROWSER_TESTS` 60 to 61). The first full run had one failure, `portal_home_076_test.js` "card order",
because my Home card sat third. I moved it after Leave balance and it passed.

## Failures I met and what they were

- `test_goal_checkins` first run: three failures, all mine. `ac33` called the job on a day outside the bell window so the mock never fired
  (fixed to use the 1st of the month); `ac41` had an arithmetic slip (27, not 26); `ac80` needed the old modal deleted.
- `test_loan_reminders_inbox_175` said the loan part is last. It is now second from last, so the test says that.
- Many modules died in `setUpClass` with "Throttled". Frappe stops creating more than 60 Users an hour (`throttle_user_creation`) and I had
  run enough tests to hit it. I set `throttle_user_limit` to 100000 in **my own** `test_site` config only. It is not in any commit.

## Break-tests

Each was run after the commit: apply one deliberate break, run the one test, watch it fail, restore with `git checkout --`.
Result of each, with the failure text:

| # | Break | Test | Failed with |
|---|---|---|---|
| 1 | HR check without the role (scope only) | `test_ac71_the_actor_matrix` | `'hr' != None : sm` |
| 2 | Same-key check always says "none yet" | `test_ac9_ac10_...` | `False is not true` |
| 3 | Reply re-read without the lock | `test_ac47_the_re_read_is_under_a_lock` | `'for_update=True' not found` |
| 4 | HR read not logged first | `test_prive1_when_the_log_cannot_be_written_...` | `ValidationError not raised` |
| 5 | Send writes progress onto the goal | `test_ac84_a_check_in_never_touches_the_goal` | `(90.0, ...) != (30.0, ...)` |
| 6 | Company guard returns at once | `test_ac36_...` | `PermissionError not raised` |
| 7 | Waiting count drops `reply_owed = 1` | `test_ac39_ac40_...` | `(3, 2, 15) != (1, 1, 15)` |
| 8 | `Goal Check-In` removed from the own-copy bell classes | `test_the_notice_feed_shows_the_managers_bell` | `[] is not true` |
| 9 | `create_checkin` put back in `goals_api` | `test_ac80_the_old_door_is_gone` | `'def create_checkin' unexpectedly found` |
| 10 | Any employee counts as the manager | `test_a_previous_manager_loses_everything_...` | `'manager' != None` |
| 11 | Cron entry removed | `test_cron_job_is_registered_once_on_the_long_queue` | `enqueue_daily not found` |
| 12 | Photo log option removed | `test_both_photo_log_options_exist` | `'Check-in history' not found` |
| D1-D7 | DOM: note drawn raw; gaps do not stop a send; send leaves the draft; others' drafts kept; Needs help without a note; old modal name back; HR link shown to all | `portal_goal_checkins_176_test.js` | each failed the check named for it (41 of 42 or fewer passing) |

**Two of my tests were too weak and I fixed them.** The first bell break (making the row filter `True`) did not fail the feed test, so that
test was not protecting the line I thought; the real protection is the own-copy class, which is break 8. The first photo-log test read the
database, which a bad rebase does not change; it now reads the JSON file, and fails when the option is removed.

## Known gaps

| Gap | Label |
|---|---|
| Not driven in a real browser or on a phone; 200% zoom not looked at | **temporary debt**: the feature video step is the first real-browser run |
| HR link on the left menu appears only after the Home call, which needs an Active Employee record. An HR person with no Employee record has no link (the page itself works by URL) | **acceptable simplification** |
| `get_waiting` reads every report's group, then slices 20 people a page in Python. Bounded by the number of direct reports, not by history | **acceptable simplification** |
| A manager's waiting count includes every old unanswered note, with no age limit (the spec says a note waits until answered or Seen) | **intentional trade-off** (spec) |
| The Inbox COUNT is run for every employee, even one with no reports, because there is no cheaper signal without a query. One statement, 10 ms at 400,000 rows | **intentional trade-off** |
| `goal_check_in.json` was re-saved with a different indent, so the diff is big and will conflict with anyone else editing that file | **temporary debt**: rebase first if another session touches it |
| `ruff` not run | **temporary debt**: CI runs it |
| Nothing measured on a real tenant (local `test_site` had 0 check-in rows before I started) | **not checked** |

## Subtract pass

I read my own output asking what could go. I removed: the walrus alias and three awkward assertions in my tests, the tautological bell
assertion, and the old `checkin-traj-btn` CSS with its modal. I kept every endpoint, because each is named by a story. No flag, no shim,
no cache.

## Environment and clean-up

Stack `gci-*` (`gci-bench`, `gci-db`, `gci-redis`) was mine; I did not touch `a176-*` or `alv659-*`. I stopped it at the end.
Scratch files (seed scripts) are in the session scratchpad, not in the repo.

---

## Fix round 1 (13 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, built on the tester's commit `22c436919`. `git fetch origin dev` brought in nothing new. Stack: `gci-bench`, `gci-db`, `gci-redis` only (a temporary `gci-proxy` for the browser run, removed). Commit: `767b10f97`.

Rung on the ladder: configuration and small edits to code that already exists. No new file, DocType, field, flag or patch.

| Defect | Fixed? | What I did | Proof |
|---|---|---|---|
| QA-1 (P1, PRIV-1) | Yes | `get_history` is now `@frappe.whitelist(methods=["POST"])`. It is the only endpoint that writes an audit row (`_log_read` has one caller). The portal already POSTs it (`gpSend` POSTs any call that has arguments; the browser run saw `POST .../get_history`). A GET is refused with 403 and returns no words and writes no row. | `test_priv1_an_hr_read_by_get_is_logged_too_or_refused` is a normal test now. Break-test: with POST-only removed it fails ("200 not found in (403, 405)"). The other matrix tests in the file now call it by POST. |
| QA-3 (P1, AC-35) | Yes | The rhythm box now calls `orgCiChosen()`, which changes only the button label. `orgCiPick()` (company change or load) still shows the saved value. Button reads "Save: Weekly, 2 people". | The 2 red DOM checks are green. Break-test: switching the box back to `orgCiPick()` fails both. Browser, 390 px: picked Weekly stayed Weekly, button "Save: Weekly, 2 people". |
| D-1 (P1, AC-57) | Yes | A "Check-in history" button on each direct report's card in Team View (it stops the click so the scorecard does not open). Server rules unchanged. | Browser, 390 px, as the manager: 2 buttons, click opens the history by POST, no sideways scroll. No automated test of the button itself (the Team panel is not driven in jsdom). |
| D-2 (P2, AC-53) | Yes | An "All my check-ins" button in the Objectives & KPIs toolbar. It opens the existing paged history for the person's own id with no goal filter, titled "All my check-ins" (50 per page, "Show older"). | DOM test `fix round 1 AC-53` (two checks; break-tested). Browser, 390 px, as the employee: opens with her notes. |
| QA-2 (P2, AC-2) | Yes, by reading | The column is NOT NULL (Frappe makes every Int NOT NULL; Float and Percent too), so no field type fixes it. `_pct()` in `goal_checkins.py` returns `null` when a row has no outlook, which is exactly an old row; used in the four selects that read the percent. Every row sent through `send_checkin` has an outlook. | `test_ac2_old_rows_without_percent_or_outlook_load_as_blank` is a normal test now. Break-test: without `_pct` it fails `(0,'',0) != (None,'',0)`. |
| D-4 (AC-59) | Yes | `get_history` adds the person's current manager to `managers` when notes exist and the current manager is not the latest writer. Its date is the day of their first reply, or empty. The marker reads "Ravi Sharma until 29 Nov 2026, Sunil Kumar now" (or "from <date>" once they replied). | `test_ac59_the_marker_names_the_new_manager_...` (python) and the DOM marker check; both break-tested. |
| D-5 (AC-70) | Yes | `get_checkin_home` returns `hr_no_manager` for HR (the same `_no_manager_count` the HR page uses, summed over the HR person's companies and branches). Home shows the bell's sentence with an "Open" button. 0 for non-HR. | `test_ac70_hr_home_carries_...` and a DOM check; both break-tested. |
| D-6 (AC-35, AC-19, AC-52) | Yes, with one note | AC-35: count on the button. AC-19: timeout and lost-answer shows the spec sentence and a "Check if it went through" button; it asks `checkin_sent` (never resends); "It did not go through. What you wrote is still here. Try again." then "Try again". AC-52: a reply reads "Ravi Sharma (your manager until 30 Nov) · 29 Nov 2026" (your manager since / now for the new one; "manager ..." for a viewer who is not the writer's employee). **Not done:** the dropdown stays a dropdown, not radios, with no "every Monday" help text (the instruction named only the count). | DOM checks for AC-19 and AC-52, break-tested. |
| P4 copy | Yes | "1 person" / "1 note" (waiting list, HR list, Org card), form title "{label} check-in", button "Send to Ravi". Not touched: "Reply sent.", date format by browser locale, "The manager changed." text, Home card layout. | DOM copy check, break-tested. |
| `_no_store()` | **Kept** | `test_history_sets_no_cache` in `test_goal_checkins.py` pins it (header set in-process). I removed it, that test failed, I put it back. Something depends on it, so by your rule it stays. | The test passes again. |

### The three spec conflicts, decided by Surbhi (added later in round 1; commit `8d86f4bb0`)
- **S-1 cancelled goal (AC-8 / AC-91): kept as built, with a message.** A goal that was closed or cancelled meanwhile is skipped and the rest save. `send_checkin` now returns `skipped` and `skipped_message` ("1 goal was closed, so it was not sent" / "{n} goals were closed, so they were not sent") and the done screen shows it. Refusals are unchanged and still logged (colleague's goal, leaver, no Employee, no session). Tests: `test_ac91_a_closed_goal_is_skipped_the_rest_save_and_the_person_is_told` (skip, both wordings, nothing-said case, and a colleague's goal still refused) and a DOM check for the message. Break-tested: with the message blanked, the test fails (`'' != '1 goal was closed...'`).
- **S-2 first load (AC-97): no code change.** One `get_checkin_home` call stays. Timed on `gci-bench`, `test_site`, 4 made-up people, MariaDB, on a busy laptop (other sessions running, so treat as upper-ish):

  | Who | In process, first call in a fresh process | In process, warm (30 calls) | Over HTTP, first / warm median | Payload |
  |---|---|---|---|---|
  | Employee | 888 ms (includes first-use caches) | median 10.8, p95 11.6 ms | 61 ms / 45 ms | 271 bytes |
  | Manager | 16.7 ms | median 10.5, p95 14.2 ms | not timed | 158 bytes |
  | HR | 27.7 ms | median 12.8, p95 15.4 ms | 39 ms / 32 ms | 154 bytes |
  | HR with no Employee | 2.9 ms | median 2.2 ms | not timed | 129 bytes |

  Against `nfr-budget.md` (whitelisted API call p95 at most 500 ms; employee action p95 at most 1.5 s): within it warm and over HTTP. The 888 ms is the first call in a brand new Python process (imports and cache fill), not a request a user waits for after the worker is up; I did not time a cold worker over HTTP. 3G profile: not measured; payload is under 300 bytes. Sample is one tenant of 9 people, not the 1,000-person volume.
- **S-3 HR with no Employee record: link now shown.** *What I found:* `permitted_companies` (in `hrms/hrms/alvoraa_hr_core/access.py`) does not need an Employee for HR. HR Manager / HR User get the companies in their Company User Permissions; with none it falls back to their own Employee's company; with neither it returns nothing (fails closed). System Manager and Administrator get every company, but `_hr_gate` still refuses a System Manager who has no HR role. `org_figures.hr_scope` just calls `permitted_companies`, then narrows by Branch permission. So an HR user with no Employee but a Company permission already could open the HR page; only the menu link was missing because `get_checkin_home` needed an Active Employee. *Change:* when the caller has no Active Employee, `get_checkin_home` runs the same `_hr_gate` as `hr_checkins` and returns `{employee: None, hr: True, ..., hr_no_manager}`; anyone failing the gate is refused and logged as before. Nothing HR can see was widened: the scope is the same function. The Home card stays hidden unless there is a no-manager row. Tests: `test_hr_with_no_employee_record_gets_the_link_and_only_their_companies` (HR user with a Company A permission: link, only A, company B refused; a user with the Employee role and nothing else, and an HR user with no permission and no Employee: both refused) and a DOM check. Break-tested (early branch removed: the test errors with "Only an active employee can do this"). Browser at 390 px with an HR user who has no Employee: link shown, page opens, only "QB Company A". *Side effect:* a person with no Employee and no HR role now gets "Only HR can open this page." instead of "Only an active employee can do this." from `get_checkin_home`; both are refusals and both are logged.

### Other things to know
- AC-59 new manager "from" date: with no reply yet there is no date on record, so it says "now", not a date. That is still the D-D difference from the drawn sentence.
- Old rows keep a stored 0. Only the reading hides it. If a row is ever written without an outlook by some other door, its real percent would also read blank.
- The browser run used a copy of `portal.js` put into `sites/assets/alvoraa_portal` of `gci-bench` (the assets folder there is a copy, not a link; without this the browser served the old file). That is the local test stack only.
- Counts of work: 1 python file for the server (`goal_checkins.py`, about 35 lines in the first commit and about 20 more in the second), `portal.js`, two template lines.

### Tests run (all on `gci-bench`, `test_site`)
- `test_goal_checkins_qa_176`: 35 run, OK (33 after the first commit) (was 31 with 2 expected failures; I added 2 and removed both expected-failure marks).
- `test_goal_checkins`: 50 run, 49 OK first time; the one failure was the `_no_store` removal, reverted, test re-run alone: OK.
- DOM `portal_goal_checkins_176_test.js`: 80 passed, 0 failed (52 checks before this round, 67 after the first commit, 80 now).
- Full `scripts/run_dom_tests.js`: 61 run, 0 not run, 0 failed (re-run after the last change: see the line at the end).
- Break-tests, one at a time after committing: python 4 (QA-1, QA-2, AC-59, AC-70), DOM 7 (rhythm box, All my check-ins title, HR Home row, AC-19 check button, marker "now", reply label, form title and Send label). Each failed with the message I expected, then I restored the file with `git checkout --`.
- Not re-run: the other 20-odd neighbour modules the tester ran. I changed `get_checkin_home` (HR only adds queries) so the Inbox and Home budget tests are worth one more pass in CI.
- Full DOM suite after the last change: 61 run, 0 not run, 0 failed.

## Fix round 2 (14 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, built on `db5c1ea40`. `git fetch origin dev`: nothing came in (0 commits). Stack: `gci-bench`, `gci-db`, `gci-redis` and a temporary `gci-proxy`, all stopped at the end. Code commit: `065d91c17`. Rung: small edits to code that exists; no new file, field, flag or patch.

| Item | Fixed? | What I did | Proof |
|---|---|---|---|
| N-1 (P2) HR with no Employee: "Open history" refused | Yes | `get_history` now does what `get_checkin_home` does: with an Active Employee it runs `_gate`; without one it runs `_hr_gate` (HR role, a company in scope, no System Manager alone). `who_may_read` is unchanged and still decides per person, so Company B and non-HR callers are refused. Audit row and POST-only are untouched. | New test `test_n1_hr_with_no_employee_record_can_open_history_inside_their_company_only`: Company A person allowed and one log row; Company B person refused and no log row; Employee-only user refused. Break-tests (committed first, then undone): put `_gate` back, so the test fails ("Only an active employee can do this"); drop the `employee_in_scope` check, so it fails ("PermissionError not raised"). Browser, 390 px and 200% zoom, HR user with no Employee: Check-ins, Checked in, Open history shows "Your opening of this history is recorded." and no sideways scroll |
| D-6 (P2) rhythm control | Yes | Three radio rows as drawn in prototype-v2: Weekly "every Monday", Monthly "on the 1st of the month", Quarterly "on 1 Jan, 1 Apr, 1 Jul and 1 Oct", in a fieldset with a legend, each row 44 px or more. A choice stays until Save, and the button reads "Save: Weekly, N people". Company change or load shows the saved value again. `portal.js` (`orgCiRadios`, `orgCiValue`) and `org-settings.html`. | DOM checks: three radios, help text, saved one ticked, choice stays, button label, Save sends the ticked radio. Break-tests: Save sending a fixed value fails; removing a help line fails. Browser at both widths: rows 65 px high, Weekly stays, button "Save: Weekly, 2 people", arrow key moves the radio |
| P3 Home card | Yes | The check-in block is now inside the "Pending for you" card (`home.html`), under a small "Goal check-in" sub-heading. The separate card is gone. Same server call, same ids. | DOM check that `home-pending-card` contains it; break-test (card moved out) fails. Browser: Mona (HR) and Imran at both widths, `closest('#home-pending-card')` true, no separate section, no sideways scroll |
| duplicate "replied on" lines | Yes, my reading | I read it as one line per answered note, so two notes answered on one goal gave two identical "X replied on Goal" lines. The Home card now shows one line per goal (newest). The server list is unchanged. **[ASSUMPTION]** if you meant something else, tell me | DOM check: 3 replies on 2 goals give 2 lines; break-test (dedupe off) fails "got 3 want 2" |

### Tests run (gci-bench, test_site; one at a time)
- `test_goal_checkins_qa_176`: 36 run, OK (35 + the new N-1 test).
- `test_goal_checkins`: 50 + 6, OK. `test_goal_checkin_rows_663`: 7, OK.
- Neighbours: `test_inbox_parts_042` 32, `test_inbox_counts_034` 17 + 2, `test_home_076` 6 + 18, `test_no_repeat_queries_044` 11, `test_loan_reminders_inbox_175` 10: all OK.
- DOM `portal_goal_checkins_176_test.js`: 87 passed, 0 failed (80 before). Full DOM suite: see the line at the end.
- Break-tests: 2 Python (N-1) and 4 DOM (dedupe, card placement, Save value, help text); each failed for the expected reason and was undone with `git checkout --`.
- Browser (Playwright, headless Chromium, 390 px and 683 px = 200% zoom; `sites/assets` copy confirmed equal to the worktree `portal.js` by md5): 22 of 22 checks pass after I fixed my own selector (a text match on "Checked in" picked "Not checked in yet" first).

### Not checked / limits
- Not run: the whole `alvoraa_portal` app and the other neighbours the tester ran last round (the files I changed are only `goal_checkins.py` get_history, `portal.js`, two templates).
- Browser: Save of the rhythm was not pressed (company data unchanged); the "Check-in history" sheet for Company B by HR-no-Employee was proven in Python only.
- Subtract pass: removed the separate Home card section and the `<select>`; nothing else to delete.
- Full DOM suite after the last change: 61 run, 0 not run, 0 failed.

## Review fixes, round 1 of 2 (14 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, built on `065d91c17`. `git fetch origin dev`: nothing came in (`HEAD..origin/dev` empty, `origin/dev` still `bba61277f`). Commits: `a5cf3fe00` (code, tests, CSS, JS) and `323df15de` (DOM test reads the stylesheet). Stack: `gci-bench`, `gci-db`, `gci-redis` and a temporary `gci-proxy` plus `bench serve` inside `gci-bench` for the browser; all stopped at the end. `sites/assets` in `gci-bench` is a copy, so I copied `portal.js` and `panels.css` in and checked the md5 sums matched the worktree. Rung: small edits to code that exists. No new file, field, flag or patch.

| Item | Fixed? | What I did | Proof |
|---|---|---|---|
| B-1 leaver HR (Blocker) | Yes | New `_leavers(users)`: users with Employee records and none Active. `_hr_gate` refuses such a caller with the same plain message as `_gate`. "No Employee record at all" still passes (S-3). The no-manager bell drops them. | New test `test_b1_a_leaver_with_an_hr_role_...`: HR Manager, Employee status Left, Company permission; `get_history`, `hr_checkins`, `get_checkin_home` all refused, no access-log row, bell goes to the HR who is still here but not to the leaver, and a control (same person set Active) is let in. Break-tests: gate line off, fails "PermissionError not raised"; bell filter off, fails "hrleft unexpectedly found". Browser (390 px and 200%): all three refused with "Only an active employee can do this...", no note text in the answers, no Check-ins menu link |
| M1 | Yes | Deleted the old timeline block in `panels.css` (`.checkin-timeline`, `.ci-item`, `.ci-dot*`, `.ci-type`, `.ci-time`). Grep first: the only users of those classes were this slice's own `ci-item` markup; `ci-dot` in `home.html` and `portal_punchfix_release2_test.js` is an element id, not the class | Browser, both widths: every `.ci-item` is `display:block` at full width; the Reply box opens under the note at full width. DOM test reads the CSS; break-test (flex rule put back) fails |
| M2 | Yes | `.ci-ol[aria-pressed=true]` with the prototype-v2 fill, border and text colour | Browser: pressed button background `rgb(239,245,243)`, other transparent. DOM CSS check; break-test fails |
| m1 AC-83 | Yes | `checkin_settings` returns `[]` when goals is off (the card already hides itself on an empty list); `save_checkin_settings` refuses. The Team View "Check-in history" button is drawn only when `window._features.goals` is true (fails closed before the features reply lands) | Test extended (`test_ac83_...`): both break-tested. DOM: button count 1 / 0 / 0 for goals true / false / missing; break-test fails. Browser of the Team View not taken (DOM only) |
| m3 | Yes | AC-92/93 go through `due_people` (the job's rule) and `get_checkin_home` (Home's rule). The always-true line is now a real `assertNotIn`. `is_due()` deleted (0 callers after the test changed; grep) | Break-tests: due rule ignoring old check-ins fails the new assertion; Home never due fails the Home assertion |
| m4 | Yes | Marker is a neutral dashed block with the swap icon, placed between the newer and the older manager's notes, as drawn. Wording unchanged | Browser: dashed, grey border, svg, sequence group / marker / group. DOM check; two break-tests (pill, end placement) fail |
| m5 | Yes | `#home-checkin-body` has the card's 16 px side padding and its heading line can wrap. When something is waiting in the check-in block, the Pending card gets class `ci-busy` and its own "Nothing waiting on you." is hidden | Browser: heading and text start at the same x (33 and 33), empty line not visible, due text not cut off. DOM check; break-test fails |
| Deletions | Yes | `_no_store()` and `test_history_sets_no_cache`; `CI_REPLY` and its sweep branch plus the one DOM check that pinned it (nothing ever wrote `ci-reply:` keys: grep) | Neighbour tests green; DOM 96 checks |
| ruff | Yes | ruff 0.6.9 (CI's) `check` on `goal_checkins.py` and the two test files: 0 findings (was 19 new). `ruff format` applied to `goal_checkins.py` only, so its diff against the last commit is large and is formatting, not logic | `ruff check` All checks passed; `ruff format --check` already formatted |

Left alone, as told: M-1 (System Manager with an HR role sees every company; Surbhi is deciding) and m2 (the HR no-manager count differs between the bell and Home). One thing to say about m2: it is unchanged, so the same words can still carry two numbers.

A test of mine failed once on the way: the AC-94 test (every sentence goes through `drT`) caught two of my own code comments with quoted sentences in them. I reworded the comments.

### Tests run (gci-bench, test_site; one at a time, after the last code change)
- `test_goal_checkins_qa_176`: 37 run, OK (36 + the leaver test). `test_goal_checkins`: 49 + 6, OK (50 minus the deleted no-store test). `test_goal_checkin_rows_663`: 7, OK.
- Neighbours: `test_inbox_parts_042` 32, `test_inbox_counts_034` 17 + 2, `test_home_076` 6 + 18, `test_no_repeat_queries_044` 11, `test_loan_reminders_inbox_175` 10: all OK.
- DOM `portal_goal_checkins_176_test.js`: 96 passed, 0 failed. Full DOM suite: 61 run, 0 not run, 0 failed.
- Browser (Playwright headless Chromium; 390 px and 683 px = 200% zoom): leaver, M1, M2, m4, m5 checks pass at both widths, no sideways scroll. Screenshots `r3-*` (`r3-home-asha`, `r3-form-pressed`, `r3-waiting-ravi`, `r3-waiting-reply`, `r3-marker`, `r3-leaver`, each `-m` and `-z`) in `/private/tmp/claude-501/s/474549855806/scratchpad/b/shots/`. The older `r3-hrhome-*` and `r3-hrnoemp-*` files are from an earlier round.

### Not checked / limits
- The whole `alvoraa_portal` app and the other neighbours the tester ran in earlier rounds. CI runs them.
- The Team View card in a real browser (DOM only). The Org Settings card on a tenant without goals (Python only).
- The leaver HR user in the browser was made on the local stack only (user `s010.qb.hrleft@example.com`, local `gci-sites`).
- Marker position: the prototype puts it between the two managers' notes. It is by date, using the old manager's last note on the page, so on a page that holds only newer notes it appears at the end.
- Subtract pass: removed `_no_store`, `is_due`, `CI_REPLY` and the dead timeline CSS (net about 40 lines). Nothing else to delete.

## M-1 decided: option (a) (14 Dec 2026)

Same worktree and branch, on top of `323df15de`. Commits `59a8ee59f` (code and test) and the one after it (test hygiene). `access.py` is untouched, as told. Stack `gci-*` only, stopped at the end.

- **What it does.** New `hr_companies(user)` in `goal_checkins.py`: an ordinary HR Manager or HR User gets `access.permitted_companies` (unchanged). A System Manager or Administrator gets only the companies in their own Company User Permissions (children included unless hidden, same helper Frappe uses), and nothing when they have none. `_in_hr_scope` does the same per person (plus Branch permissions). Used by `who_may_read` (the `user == "Administrator"` shortcut is gone), `_hr_gate`, the Home HR count and flag, and the no-manager bell recipients (the scope for each System Manager is replaced). So a System Manager with an HR role and no Company permission gets no names, no history, no Home count, no HR menu link and no bell.
- **Not changed.** The rhythm card (`checkin_settings`, `save_checkin_settings`) still lists every company to a System Manager: it holds head-counts only and `_may_change_settings` is the product-wide rule. Say if you want that narrowed too. m2 left alone.
- **Test.** `test_m1_a_system_manager_with_an_hr_role_is_held_to_their_company_permissions`: SM+HR with Company B only reads B (one log row), is refused on A with no log row, sees only B's card; SM+HR with no permission is refused on all three endpoints, with no log row; Administrator reads nothing; an ordinary HR Manager is unchanged; the bell reaches HR and the SM with Company A, not the SM with only B nor the SM with none. Break-tests (each failed for its reason): hr_companies back to "every company"; scope check back to `access`; bell override off; Administrator shortcut back; ordinary HR narrowed to nothing.
- **Runs after the change:** `test_goal_checkins_qa_176` 38 OK, `test_goal_checkins` 49 + 6 OK, rows_663 7 OK, inbox_parts_042 32, inbox_counts_034 17 + 2, home_076 6 + 18, no_repeat_queries_044 11, loan_reminders_inbox_175 10: all OK. ruff 0.6.9 clean; format clean. No JS change, so the DOM suite was not re-run (last run: 61 run, 0 failed).
- A test of mine left the leaver set Active for later tests; the leaver test now puts them back to Left.

## m2 and the rhythm card (14 Dec 2026)

Same worktree and branch, on top of `bd34f73c2`. Commit `0a35e3eb4`. `git fetch origin dev` brought in 24 commits of **another slice** (loan gates: `advance_*.py`, `inbox_api.py`, `hr_api.py`, `portal.js`, `next-home.js`, `hooks.py`, `Dockerfile`, tests). None touch `goal_checkins.py` or the check-in files; I did not rebase, so the branch still needs one rebase before any push, and `portal.js` and `inbox_api.py` are the files to watch.

- **m2.** One shared function pair in `goal_checkins.py`: `no_manager_count` and `no_manager_people`, built from one SQL (`_no_manager_sql`). The HR card, the Home row and the bell all use them, and so does the "No manager on record" list. They count every Active person in the HR user's scope with no manager on record, with no condition on goals or notes. The bell marker now carries a short hash of the company (`checkin-nomanager::<hash>::<due date>`), so it is once per HR user per company per period and HR over two companies hears about both. The job's old "only when a waiting note exists" gate is gone with the old definition. `_no_manager_count` is gone.
- **[ASSUMPTION] to confirm.** "No manager on record" keeps its old meaning from `_manager_gap`: reports_to empty, the person themselves, or a manager who is not Active or has no login. A literal "reports_to empty" would stop counting people whose manager has left, so HR would no longer hear that their notes wait for HR (AC-90). It is one line to narrow. Tell me if you want it literal.
- **Rhythm card.** `checkin_settings` and `save_checkin_settings` use `hr_companies()`. A System Manager sees and saves only the companies in their Company permissions, none with none; ordinary HR unchanged. The Desk door (Company save) still follows `_may_change_settings`, as before.
- **Test changes.** `test_ac36` used a System Manager with no Company permission to save a rhythm; that is now refused by design, so I changed the line to expect a refusal.
- **Tests.** New `test_m2_the_no_manager_number_is_one_number_in_the_bell_home_and_the_hr_card` (bell, Home and card the same; a person with no manager and no goal is counted and listed; a leaver is not; HR over two companies is told about both once each; a rerun tells nobody twice) and `test_the_rhythm_card_follows_hr_companies`. Break-tests, each failed for its reason: needs a goal again; leaver counted; bell marker without company; Home differs from the card; rhythm list on `access` scope; rhythm save on `access` scope.
- **Runs:** `test_goal_checkins_qa_176` 40 OK, `test_goal_checkins` 49 + 6 OK, rows_663 7, inbox_parts_042 32, inbox_counts_034 17 + 2, home_076 6 + 18, no_repeat_queries_044 11, loan_reminders_inbox_175 10: all OK. DOM suite 61 run, 0 failed (no JS change). ruff 0.6.9 check and format clean.
- **Browser, 390 px** (`portal.js` md5 equal to the worktree): HR "Mona" Home row says 2 people, card "No manager on record: 2"; HR "Hirab" says 1 and 1. No sideways scroll. Screenshots `r4-home-*` and `r4-hrcard-*` in the shots folder.

## Review fixes, round 2 (14 Dec 2026)

Rebased onto `origin/dev` `b22ddc30a` first. What came in: ALV-682 `83be77b17` (`payroll_rules.py`, `test_night_shift_length_alv679.py`, a slice doc) and `b22ddc30a` (a fix to `test_alv625_627_js.py`). None touch check-in files. My 13 commits were replayed on top with no conflict. Commit: `684ba3208`.

| Item | What I did | Proof |
|---|---|---|
| n1 bell timing | The no-manager bell goes out only when at least one in-scope person with no manager on record has a note waiting (a second query, `waiting`). It still carries the full `no_manager_count`. Once per HR user, per company, per period stays | `test_m2_...` extended: silent with a non-zero number and no waiting note; fires with the full number once one waits. Break-test (condition off) fails `[4] != []` |
| n2 leavers on the rhythm card | `_refuse_leaver()` (the `_hr_gate` message) is called by `_hr_gate`, `checkin_settings` and `save_checkin_settings` | New `test_a_leaver_hr_manager_is_refused_on_both_rhythm_endpoints`; each endpoint break-tested alone |
| n3 branch on the bell | A System Manager's bell scope now carries their Branch permissions, as Home and the card do | New `test_system_manager_with_hr_company_and_branch_permissions_...`: bell, Home and card all say 1 (only Branch X). Break-test (branch off) fails: the bell said 5 |
| n4 | `_leavers(hr_users)` is worked out once before the loop (it was run for each user) | Refactor; neighbours green |
| n5 | `ruff format` on the two new test files and `goal_checkins.py` (ruff 0.6.9) | `ruff check` and `format --check` clean |

Runs after the last change: `test_goal_checkins_qa_176` 42, `test_goal_checkins` 49 + 6, rows_663 7, inbox_parts_042 32, inbox_counts_034 17 + 2, home_076 6 + 18, no_repeat_queries_044 11, loan_reminders_inbox_175 10: all OK. Full DOM suite 61 run, 0 failed. No JS or CSS changed, so no new browser run; `portal.js` in the `gci-bench` assets copy matches the worktree by md5.
