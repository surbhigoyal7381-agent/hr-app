# Slice 201 - implementation notes (local build only)

Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, cut from origin/dev 99cfc7eb (analysis was written at ba9ba4ad; 16 ALV-768 doc/test commits came in between, none touch my files; nothing new at the last fetch). Nothing pushed.

## Commits (all carry the Fable trailer)
1. 41a50a03 `notices_feed` middle moved unchanged into `notices.bell_rows` (statement counts 12/12/12/13, ceiling 14; page payload hash identical before and after).
2. 47fe5dc6 server half: `web_push.py`, closed DocType Alvoraa Push Subscription, company fields + guard, worker handlers, leaver hooks, en.csv row, `subscription.py` entry, `NOT_ON_DESK`, `announcements.notice_reach.push_on`, tests.
3. 417291e0 the cron line (`*/5 * * * *`), alone, so commit 2 cannot send.
4. c6e44f93 screens: Notifications strip + sheet, Notify-me quiet-hours line, org-settings card, sign-out clean-up, CSS.
5. e8fe3e4f `test_announcements_076` key set gains `push_on`. 6. 94fb6cb1 stale header line.
Deviation: I made 6 commits, not the 7 planned (stages A-F of the Python half are one commit).

## Mechanisms (ladder rung: new code + one closed DocType; nothing cheaper holds a per-browser address)
- No new package: VAPID JWT by PyJWT + cryptography, POST by requests.
- Site config keys: `web_push_stop_all`, `_private_key`, `_public_key`, `_contact`, `_hosts`. Read with `frappe.config.get_site_config()` (re-reads files, so a stop-all set mid-run is seen).
- Zero literal `ignore_permissions` in web_push.py (rows inserted with `set_user_and_timestamp` + `db_insert`).
- Endpoints all POST, rate limited: state 120/h, subscribe 10/h, unsubscribe 10/h, hr_card 120, hr_save 30.
- Company: `alvoraa_web_push_on`, `alvoraa_web_push_last_good` (permlevel 1; Custom DocPerm level-1 read for System Manager only). Fields made in both after_install and after_migrate.
- DevOps section 4 fixes: all four built and each has a test.

## Deviations and gaps (each needs her or the user's eye)
- Allowed push hosts come from config (`web_push_hosts`, empty = refuse all), not code. Real hosts must come from the first real dev subscriptions; I did not type any from memory.
- Retry wait is a fixed 2 s, not min(Retry-After, 10 s). Intentional trade-off.
- OPS-69 error-log stop: not built.
- `web_push.py` is NOT in the endpoint-registry MODULES (its module-level `FIELDS` dict would fail the AC-70 test). Registry test passes as is.
- `state` is POST.
- `notice_reach` gained `push_on` (announcements.py) so the compose line can say phones are reached; its pinned test was updated.
- W-39 not drawn. The "last good send" line is shown to System Manager only.
- DOM/JS test of the new `wp` block: NOT written (jsdom/node_modules not installed here). OPS-77 raw-key test: not added; existing `scripts/check_tracked_keys.py` passes (4572 files).
- CI timing file `scripts/ci_test_timings.json` not updated (new file counts as median).
- Company Custom DocPerm row (permlevel 1) is a migration-rehearsal item.
- 8:52 to 8:59 pm gap (a row made before 9 pm but checked after) is by design: no catch-up.

## New sentences needing her yes
- "Only an HR Manager of this company or a System Manager can change phone notifications." (guard)
- "That company is outside the companies you look after." (`hr_save`)
- W-15 "Could not turn on. Nothing changed." reused as the `hr_save` toast fallback.
- aria-label "Notifications on this phone" (not in the word table).

## Tests (on my own stack, site test_site, empty-site run)
- `test_web_push_201`: 18 + 52 OK. Also OK: test_invoicing (4+20), test_desk_tiles_alv480 4, test_portal_security_010 (45+5), test_portal_pwa_062 (11+12), test_frame_endpoint_registry_034 9, test_notices_076 30, test_announcements_076 59, test_ai_leads_043 38. Earlier OK on the refactor: held_qa_104 15, held_reminders_104 39, held_statement_ceiling_104 2, leaver_report_089 47, advance_na_095 49, goal_checkins 6.
- Static: brand spelling, api paths (0 unresolved), portal handlers, undefined JS, tag balance, design system, tracked keys, app integrity (doctype-shadow check skipped, no bench path): all OK.
- Not run: the full portal suite, `scripts/run_dom_tests.js`.
- Break-tests (commit first, break, watch fail, restore): stop-all read in send (AC-1), Active filter (AC-33), set_user (AC-148), finally restore (AC-150), quiet-hours edge (AC-53), flag-before-log (OPS-78), permlevel (decision d), per-chunk commit, worker `e.data` (AC-25), the page filter (via `test_a_row_the_page_hides_is_not_pushed`), office rule (AC-155), one push per person (AC-110). Not break-tested: AC-120 (body by kind), AC-131 as written (the parity test compares the page with `bell_rows` itself, so it passed with the filter removed; the push-level test above is the one that guards it).
- Two of my own test bugs found and fixed: a `with_config` copy that hid mid-run config changes, and a test that left the world's logins disabled.

## Measured (my stack, 9 people, empty site)
- `count_as` per person: 43-123 ms, 26-59 statements (first call 1.1 s warm-up). At 50 ms a 240 s run covers about 4,800 people (inferred, real data is heavier).
- notices page: 12-13 statements, ceiling 14 held.
- Company frame read count before/after: not measured.

## Seven dimensions, against the code written
Performance neutral (job off the web path, flag-first cron costs no query when nobody opted in); security improves (stop-all, closed table, no body, no ignore_permissions); reliability neutral (chunk commits, breaker, retries); scalability neutral (240 s cap, 200-person chunks); maintainability improves (one `bell_rows`); data integrity neutral (state written only when changed); compliance/privacy neutral (nothing personal in the push or the log).

## Key
No real key pair was made. No throwaway local key either: tests make keys in memory. A real-push demo was not done. Worktree search for key text: only an old doc (088 security review) matches the PEM pattern; nothing of mine.

## What was not seen in a browser
Nothing was opened in a browser on my stack. Strip states, sheet, worker registration, tap path and sign-out clean-up are traced by code and static checks only. A real push needs a real push service and phone.

## Subtract pass
Removed the stale "built in stages" header line. Nothing else found.

## Fix round 1 (23 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`. My fix commits sit on top of the test engineer's: 209a540e, 6d25ec12, ed522fba, and the D-3 commit after them. Nothing pushed. Tests ran on my own stack, site `fresh201`. Break-tests: commit first, break, watch that exact test fail, restore (all seen, listed below).

| # | Defect | What changed | Test | Break-test seen |
|---|---|---|---|---|
| D-2 | Error Log held addresses and logins | `run_check` catches any error; one Error Log row says the error KIND only (`_withhold`); no traceback with locals. The count step's own `log_error` now uses the same row. Finished work is committed so a failure does not cause a repeat. | qa `test_ac50_*` x2 (markers removed; helper now reads the stored Error Log rows and the log lines); `test_a_failing_count_leaves_no_login_in_the_error_log` | yes (catch removed: error; default log_error in the count step: fail) |
| D-1 | Night rise pushed at 07:05 | A check after a gap of more than 15 minutes (or a clock that went back, or a flushed cache key) re-baselines the work figures and pushes nothing for work. Marker is one cache key holding the last check's site time. Rows are still kept out by their own time. | qa `test_ac56_*` (marker removed) | yes (rebase forced off) |
| D-4 | localStorage on the Notifications page | "Not now" is kept on the server as a per-login default (`state(quiet=)`; the answer gains `quiet`). Nothing is written to the browser. The old 083 test is unchanged. | DOM section 4 rewritten (storage length 0 and 0; server call made once); `test_not_now_is_kept_on_the_server_for_that_login_only` | yes (a setItem put back: both the 201 test and the 083 test fail) |
| D-5 | trays inventory | `.wp-scrim` (dialog, script) and `.wp-sheet` (popover, script) registered, same shape as `#pt-sheet-scrim` / `#pt-sheet`. The sheet meets the rules: scrim tap, Escape and buttons close it, focus moves to its heading, no panel ancestor has a transform. The browser half of the tray check was not run. | `check_portal_trays --static`: 38 found, 38 listed | yes (one entry removed: fails) |
| D-13 | One off-list row stopped everyone | `_deliver` checks the address first: off the list means that row is deleted and the run goes on. An EMPTY host list is "not set up": nothing is deleted and the run stops (so a config slip cannot wipe every subscription). | qa test (marker removed); `test_d13_*` x2 | yes (both) |
| D-6 | OPS-69 | After each chunk, count Error Log rows made since the run began; above 20 the run stops counting work for the rest of the run and writes one warning line. The row count uses the real clock, not the pinned one. | `test_ops69_*` | yes (limit made huge) |
| D-9 | Night hint used the phone clock | `notice_reach` gains `site_hour`; "Send now" reads it. Fixed at the time the form opened (a form left open across 21:00 keeps the old hour: hint only, never blocks a send). `test_announcements_076` key list gains `site_hour`. | DOM (site hour 22 and 12); `test_reach_carries_the_site_hour_*` | yes (browser clock back: DOM fails; constant hour: Python fails) |
| D-12 | Endpoint registry | NOT added to `MODULES`. The registry's own rules say it does not belong: MODULES is typed rows, the AC-70 whole-file rule bans module-level dicts (`FIELDS`), and AC-71's second half wants every `frappe.get_all` declared. Its own comment says team_api and growth_api are guarded by discovery instead (slice 045). Done the same way. | qa `QaEveryEndpointIsDiscovered` (finds the five, refuses Guest, not guest-callable) | yes (a sixth endpoint added: fails) |
| D-10 | Kill mid-chunk repeats up to 200 | Shrunk: state is committed after each person who was pushed. Worst case now: ONE person's browsers (at most 5 pushes) if the process dies between the send and the commit. Plain work with no push is saved at the chunk end only (a kill repeats counting, never a push). | `test_d10_*` | yes (commit removed) |
| D-3 | Office login and Frappe assignment/share/mention rows | Decided by her (B). `_pushable`: an office login (user_type not Website User) counts EVERY fresh row (the Desk bell lists every Notification Log row of its own `for_user`; read in Frappe's `get_permission_query_conditions`). Website Users still follow `notices.bell_rows` only. One push per person per check is unchanged, so a row is never pushed twice. | qa `test_ac152_an_office_login_*` (marker removed) and `test_ac152_a_portal_only_login_is_still_not_pushed_*` | yes (old rule put back: fails) |

Statement counts per check: D-3 makes an office login skip the `bell_rows` work (its gate queries), so the count for office logins with fresh rows goes down or stays level; Website Users unchanged. NOT measured again. The gap marker is a cache read and write (no SQL). OPS-69 adds one `count` statement per chunk (one per 200 people). The per-push commit adds one commit per pushed person (pushes are rare next to people).

### Seven dimensions, where a fix moved one
Security/privacy: improves (nothing personal in Error Log or logs, D-2; no browser storage, D-4). Reliability: improves (D-13, D-10, D-1; OPS-69). Performance and scalability: neutral (above). Data integrity: improves (smaller repeat window). Maintainability: neutral (no new helper beyond `_withhold`). Compliance: improves (D-2).

### Left, and things the test engineer did not list
- `test_a_new_notice_pushes_once_and_the_request_carries_nothing_about_it` (my own earlier test) asserts that "N1" is absent from the JSON of the signed header; the header is random base64, so it fails about 1 run in 10 by chance (seen once this round, green on rerun). Not fixed here (a test edit outside the list). Temporary debt: assert on the URL and TTL only.
- A person whose own data throws every time now stops the whole run at that person every 5 minutes (one Error Log row per run, kind only). Same as before for the stop, but quieter and bounded. Per-person catch was not built (not in the list).
- Rows the inbox part itself writes with `frappe.get_traceback()` (two `log_error` calls, `inbox_api.py`) are the existing code's; without locals but with the exception text. Left.
- `test_frappe_reserved_key_753` (2 failures in the QA run): the stack's Frappe is not patched. `scripts/patch_frappe_reserved_key.py --check` on the container says "NOT applied" (exit 1), and `_action` is not in its `base_document.py`. This branch changes neither the script nor the Dockerfile. So it is the image, not this branch (proven by that check; I did not run a plain origin/dev checkout).
- `check_scope_traps.py` prints "FAIL: 1 unsafe use(s) of permitted_employee_filters" here, with a parse error on an hrms file (f-string; the local Python may be older than the CI one). My diff contains no `permitted_employee_filters`. Not run on origin/dev, so not proven pre-existing.

## Fix round 2 (after review, 23 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`. Built on HEAD `38c9fcc6`; `origin/dev` was still `99cfc7eb` when I fetched (proven: `git fetch origin dev`, `git rev-parse --short origin/dev`). Nothing came in from anyone else. Five commits on top: `d38403e7` (B1), `4bdc231e` (prototype parity), `73a39a46` (the Python fixes and their tests), `871c1def` (two test corrections). Nothing pushed. Tests ran on my own stack, site `fresh201` (neighbour modules on `test_site`). Break-test = commit first, break the fix on purpose, watch that exact test fail, restore with `git checkout -- <file>`; every one below was seen.

| # | Finding | What changed | Test (new unless said) | Break-test seen |
|---|---|---|---|---|
| 1 | B1 / security M1 | `portal.js` `wpStart()`, called once from the portal's boot. It reads this browser's own subscription (a local call; a browser with none sends nothing), asks `state` once with the address, and unsubscribes when the server says the address is not this person's. Draws and says nothing. | DOM section 9b: three cases (not mine: one `state` call with only the address, one unsubscribe, nothing drawn; mine: kept; no subscription: no request). The old section 9 now needs the DOM mock's `unsubscribe` to clear the subscription, as a real browser does. | yes: boot call commented out, 2 FAIL |
| 2a | M2 / D-14 | `_chunk` catches around the person's `_decide`; one Error Log row "web_push: one person skipped" with the error kind only; the run goes on. | `test_m2_one_person_whose_data_throws...` (reads the stored row: no login, address or message text) and the tester's D-14 test, `expectedFailure` removed | yes: both fail with the catch re-raising |
| 2b | M2 / OPS-25 | A run that halts stores the position it reached (cache key `alvoraa_web_push_resume`, 24 h); the next run starts from that login and wraps round. A finished run clears it. A cache flush means "start at the top", as before. The position is kept in `total` as a NUMBER, not a login: a double-fault test showed the first version (login in `total`) put a login into Frappe's error record, because `total` is a local of `run_check`. | `test_m2_a_run_that_stops_early_is_picked_up...` | yes: resume ignored, fails |
| 3 | m1 | `_save` and the commit now come BEFORE the stop. The stop skips the save only when nothing reached the person (a 429 on their first browser), so their news is tried again. | `test_m1_a_stop_between_two_browsers...` and `test_m1_a_stop_before_anything_reached...` | yes: both sides broken separately, each fails |
| 4 | m2 | `_deliver`/`_attempt` lost their `ttl` argument. `_ttl_now()` reads the clock at every send (and again before the one retry); 0, or outside 07:00-21:00, sets `halt = "night"` and nothing is sent. | `test_m2_the_ttl_is_read_at_each_send...` (clock moves two minutes inside the first send; second browser not sent, TTL of the first is 30) | yes: fixed TTL, fails |
| 5 | m3 / security m3 (D-15, first half) | `_hosts()` returns the list only when it is a non-empty list; a string, empty or missing is "not set up": `address_ok` refuses, `_deliver` stops the run and deletes nothing. A real list with a misspelt host is NOT changed (still deletes that row). | `test_m3_..._plain_string...` and `test_m3_a_real_list_with_a_misspelt_host_still_deletes...`. The tester's characterisation test used a string; it now uses a misspelt list (the string case moved to the new test). | yes: string accepted as a list, fails |
| 6 | security m1 | `_no_trace` wraps `state`, `subscribe`, `unsubscribe`: Frappe's own refusals pass through; any other error removes `endpoint` from `frappe.form_dict`, writes one withheld Error Log row, and refuses with "Could not turn on. Nothing changed." **Found while testing: withholding the message was not enough.** Frappe's error row also stores `metadata.form_dict`, and `endpoint` is not on its hide-list (it hides names with password, secret, token, key, pwd), so the address would still have been stored. | `test_sec_m1_a_server_error_in_the_endpoints...` (all three endpoints; reads the stored row's `error` and `metadata`) and `..._frappes_own_refusals_still_pass_through...` | yes: wrapper off, and scrub off, each fail. My first version of the test could not fail the scrub case (`set_user` wipes `form_dict`); fixed. |
| 7 | security m2 | `address_ok`: `urlparse`, `.hostname`, `.port` inside try/except ValueError; the port test is `is not None`, so `:0`, `:99999`, `:abc` all say no. A stored row like that is deleted at the next send, not an error. | `test_sec_m2_...` (the three addresses, and a check with such a row where the next person is still pushed) | yes: old test back, errors |
| 8 | security m5 (PRIV-7) | `_drop_unqualified` per chunk: of the chunk's people who are not eligible, delete the rows of those with a disabled or missing login or no Active Employee record. Rows of people with an Active record in a company whose switch is off are kept. Also rows under an old key id are now deleted (they were skipped and counted). 2 SELECT + 1 DELETE per chunk, only when someone in the chunk is not eligible. | `test_sec_m5_...` (login off, left by direct write, record moved off the login: gone; switched-off company and a normal person: kept) and the old key test now also checks the row is gone | yes: clean-up removed; delete-everything; old-key delete removed: each fails the right assertion |
| 9 | m4 / D-16 | The look is `_watch_errors`, every `ERROR_LOOK = 20` people inside `_chunk`. It counts `Error Log` rows by field `method` (that is where Frappe stores the title; the review wrote "title") in `ERROR_TITLES`: this check's three titles plus the two inbox titles. | `test_the_stop_looks_every_few_people...` (replaces the tester's "per chunk" test), `test_ops69_...` (patches `ERROR_LOOK`), `test_d16_error_rows_made_by_other_jobs...`, `test_d16_the_titles_...` (each title must be written somewhere) | yes: all four. The titles test could not fail at first (the list itself holds the title); fixed and seen. |
| 10 | m6 | NOT changed. The agreed word table has only W-15 "Could not turn on. Nothing changed." for a failed save. There is no sentence for a failed turn-off, and I may not invent one. | none | not applicable |
| 11 | m7 | Built (no new words): title is an `<h2>` and the card a `<section aria-labelledby>`; W-20 is a status line; focus moves to the strip's control after Turn on and to the quiet line's button after Not now and Turn off; stop banner is the prototype's warning box (mark + words); the saved line (W-33/W-34, same words) sits under the tick in a live region, focus stays on the tick, and there is no toast for it; no count line while the switch is off; a count of 5 or more is bold. The failure toast stays. | DOM: 10 new checks | yes: 9 FAIL with the lot taken out |
| 12 | security m6 | Both leaver hooks also call `frappe.defaults.clear_user_default(QUIET, login)`. | `test_sec_m6_...` (disabled login and a leaver) | yes |

Not changed because the user decides: `LOOK_BACK_MINUTES = 10`, the gap rule (D-17), where the work counts are stored, "last good send" and its Company permission row, the two extra refusal sentences, W-39, the delete of a row on a misspelt host in a real list.

One more test change outside the list, because it was red at HEAD for a reason of its own: `test_the_notices_page_stays_inside_its_statement_ceiling_of_14` read 21 statements. Since `a7f6e2cb` `clean()` clears each person's cache at every set-up, so the first call paid 8 cold-cache statements for the User record that a signed-in request never pays. The test now warms it once and measures the second call (9 statements). `notices_feed` itself is unchanged (proven: no diff in `notices.py` this round).

### Seven dimensions, where a fix moved one
- Reliability: improves (one bad person, a stop that resumes, no repeat push, a bad port, a string host list).
- Security / privacy: improves (no address in the Error Log from the endpoints; the next person's clean-up on first load; rows of people who stopped qualifying are deleted; "Not now" cleared for leavers). It also removes a login from `total` that a first draft had put there.
- Performance: neutral to slightly worse. +1 `state` request per portal start, only for a browser that holds a subscription. Per chunk: up to 2 SELECT + 1 DELETE when someone in it does not qualify. The error look is now a COUNT every 20 people (10 per chunk of 200, was 1). Not measured at volume.
- Scalability: improves (a run that stops early no longer starves the same tail). Still O(people) statements per check, as before.
- Maintainability: neutral. Two small helpers (`_hosts`, `_ttl_now`), one decorator used three times, `_watch_errors` replaces inline code. The `ttl` argument is gone from `_deliver` and `_attempt`.
- Data integrity: improves (m1: the saved state matches what was sent).
- Compliance: improves (PRIV-7 deletes, PRIV-6 quiet hours at each send, SEC-12 on first load, SEC-14 for the endpoints). Remaining: an Error Log row made inside a web request is still stamped with the caller's login by Frappe (row owner and `metadata.user`), so an endpoint failure row names the person next to the words "an endpoint failed" and the error name (proven in the test: the row's `metadata` is stored; I did not assert on the user). The check's own rows come from a background job (inferred: its session is not the person's; not checked).

### Subtract pass
Deleted: the per-chunk Error Log look in `_run`, and the `ttl` argument of `_deliver`/`_attempt`. Left out on purpose: no new setting, no new field, no new sentence. Nothing else found to remove.

### What ran after the fixes (stack `alv201-*`, last commit `871c1def`)
- Push modules on `fresh201`: `test_web_push_201` 18 + 72 OK; `_qa` 37 + 10 OK; `_qa_r2` 32 OK (D-14 now a normal pass); `_qa_writers` 5 OK; `_qa_held` 1 OK.
- Required neighbours on `fresh201`: `test_notices_076` 30 OK; `test_announcements_076` 60 OK; `test_portal_security_010` 45 + 5 OK; `test_portal_pwa_062` 11 + 12 OK; `test_frame_endpoint_registry_034` 9 OK; `test_desk_tiles_alv480` 4 OK.
- Neighbours on `test_site`, one at a time, to the end: `test_register_notice_088` 82, `test_loan_reminders_inbox_175` 10, `test_levels_177_fixes` 36, `_http` 7, `_qa` 27, `test_scale_flatness_044` 15 (1 skipped by its own rule), `test_no_repeat_queries_044` 11, `test_team_payload_045` 6, `test_usage` 5 + 21, `test_punch_feed_alv440` 40, `test_leaver_report_089` 47, `_qa` 10, `test_levels_177_spike` 9: all OK (13 modules, 326 tests). Stopped by me, not run: `test_levels_177_views`, all `test_slice_100_*` (14), all `test_joiner_*` (19), all `test_leave_*` (10), all `test_kra_*` (9). These tests take 10 to 15 seconds each here; the 13 above took about 2 hours.
- Full DOM runner: 79 run, 0 not run, 0 failed (201 file: 85 checks).
- Static checks of `.github/workflows/ci.yml` this diff can reach, all exit 0: api_paths (--max 0), app_integrity, design_system, portal_handlers, portal_trays --static, undefined_js, rating_bands, tag_balance (+ self-test), portal_assets_gate, brand_spelling, tracked_keys; `check_scope_traps.py --self-test`. `ruff` is not installed on this Mac: not run. Semgrep: not run.
- CI Python parts 1 to 6 and payroll: NOT run in this round.
- Loan modules (`test_advance_change_659_qa` 2 errors, `test_advance_opening_174_qa` 1 error): re-run, same three failures. They stop inside the tests' own fixture helpers (`_holidays`, `_real_slip`; a Fiscal Year overlap and a duplicate Holiday List) before any push code runs. Not proven to fail the same way without this branch: a detached checkout of origin/dev in this worktree was refused by the permission system, so "not checked".
- origin/dev moved after I started (99cfc7eb to 9c4ceb5b: slice 197 Mark-left speed fix, ALV-756 tests, process docs). I did not rebase. No file I changed is in that diff (grep of the 22 changed paths for my files: none). `overrides/employee.py` (Employee save) is in it, and my leaver hook runs on the same save: re-run the leaver tests after the rebase.

## Fix round 3 (23 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`. Built on `c6d1210c`
(the tester's round 3); origin/dev was still `9c4ceb5b` when I fetched (it had not moved). Code commit
`7d775cd3`. Not pushed. Each fix below was seen failing before the fix (on the old `web_push.py`), passing after,
and failing again when the fix was taken out (`git checkout --` of one file in my own worktree after the commit).

### A. "Last good send" removed (her answer, 23 Dec)
- Removed from `web_push.py`: `LAST_GOOD`, `LAST_GOOD_LEVEL`, `LAST_GOOD_EVERY`, the Custom Field, the
  `add_permission(Company, System Manager, 1)` call, `_note_last_good` (the write on each check), `_is_system_manager`,
  the `reached` list that only fed it, and the `last_good` key of `hr_card`. `after_migrate` now only calls
  `create_custom_fields` (section and switch). Both hook lists still list it (a fresh install runs no migrate).
- Removed from the screen: the `org-push-last` line (template) and its block in `orgPushPick` (`portal.js`).
  The card for everything that stays is unchanged. No sentence added. The three strings it used (W-37..W-39) are now
  gone from the code. They were never in `en.csv` (checked: the file has one 201 row, the table name), so no CSV change.
- Nothing else relied on permlevel 1 on Company in this slice: the only `permlevel` in `web_push.py` was that field.
- Tests changed: `test_web_push_201.py` (field count 3 -> 2; `clean()` no longer sets it; the "not readable by HR" test
  became "there is no such field and `after_migrate` touches no Company permission row"; the card test now pins four
  keys for a System Manager too), `_qa.py` (two removed, the per-role card test pins four keys), `_qa_r2.py` (a comment),
  DOM test (the two `last_good` boots removed; one new check: no `org-push-last` element and no "reached a phone" text).
- Grep, bare word too, case-insensitive: `last_good|last good|last-good|lastgood|LAST_GOOD|_is_system_manager|see_time|
  org-push-last|reached a phone` over `alvoraa_portal/` and `scripts/` leaves only the new absence test (its own name
  and the field name it asserts is not there). Proven (grep, run at the end).
- **What a site that already ran this branch's migrate is left with** (the local `alv201` sites; nothing was ever
  pushed or deployed, so no removal patch): the Custom Field `Company-alvoraa_web_push_last_good` and its database
  column `tabCompany.alvoraa_web_push_last_good`, one Custom DocPerm row (Company, System Manager, permlevel 1), and
  14 Custom DocPerm rows that `add_permission` copied from Company's standard rows (same rights as before). None of it
  is read by any code now. On `fresh201` I deleted the Custom Field and the level-1 row by hand so the new test sees a
  site like a fresh one; the column and the 14 copies stay (harmless).

### B. Small findings
| # | Finding | What changed | Test (seen failing first, then after) | Break-test |
|---|---|---|---|---|
| 1 | D-20 | `_chunk`: `_decide`, the send, `_save` and the commit are inside one `try`; the `except` writes one kind-only row and goes on to the next person. | `test_web_push_201_qa_r3`: the tester's test turned round (`..._send_step_throws_does_not_stop_the_people_after_them`), and a new `_save` twin | `raise` in the `except`: both fail |
| 1b | New, because of #1 | A fault that hits everybody (a lock, a broken library) would now write one row and one repeat push for every person on every run. New `SKIP_STOP = 3`: a fourth skipped person ends the run (`halt=error`), at the place it reached (the resume key is kept). `run_check`'s result has `skipped`. | `test_a_fault_that_hits_everybody_ends_the_run_after_a_few_skips_and_keeps_the_place` | bound removed: fails |
| 2 | N1 | One clock read (`time.monotonic`, no query) before every push; over 240 s ends the run as `out_of_time` with the place saved. The look at the stop-all key and the night stays every 50 sends. | `test_n1_slow_sends_stop_the_run_before_the_next_push_not_fifty_sends_later` (each send "takes" 130 s: two pushed, third not, next run reaches the third) | check removed: fails (3 pushed, no halt) |
| 3 | N5 / n4 | `portal.js`: `wpStart()` now comes after `addEventListener("hashchange", routeFromAddress)`, and its body is in `try/catch`, so a browser that throws at once on `navigator.serviceWorker.getRegistration` cannot stop the portal's start. | DOM test section 1b (a boot whose service-worker call throws: same count of `hashchange` listeners as a normal start, and the throw does not escape) | old order and no `try`: 2 DOM checks fail |
| 4 | N3 | `_forget_not_now(user)`: clears only when a `DefaultValue` row exists (one indexed read). Both leaver hooks use it. | `test_n3_the_not_now_is_cleared_only_when_there_is_one` (both hooks, with and without) | always clear: fails |
| 5 | N2 / D-22 | My `test_sec_m6` lost the Employee-left half (ERPNext switches the login off in the same save, so it could not fail). It keeps the disabled-login half, which can fail. The tester's `QaEachLeaverHookOnItsOwn` is the proof for each hook. | `test_sec_m6_a_disabled_login_loses_its_not_now` | clear removed: fails |
| 6 | n1 | `_withhold(..., keep=True)` from `_no_trace` only: `frappe.log_error(defer_insert=True)`. The row is queued in Redis and written by the scheduler, so the request's rollback cannot remove it. Frappe's `deferred_insert` was read in the installed source. | `test_sec_m1_...`: no row in the table at once, one row after `deferred_insert.save_to_db()`, no push address, no `"endpoint"` in `metadata` | `defer_insert=False`: fails |
| 7 | D-21 | **Left as it is.** Frappe's `enqueue(deduplicate=True, job_id=...)` already does not queue a second job while the first is queued or started (`background_jobs.py:119-125`, read). A lock inside `run_check` would add a stale-lock risk to cover a case Frappe already covers; the tester's overlap test still pins what a hand-started second run does. | none new | n/a |
| 8 | nits | `hooks.py`: "the four handlers above" -> "the handlers above". The OPS-69 test says in its docstring that the next run writes the same rows again. | n/a | n/a |

Known cost of #1 (acceptable simplification): a person whose send worked but whose save then failed is pushed again on
the next run. [Corrected in fix round 4, review F4: the first version of this line said the repeat is "bounded by
`SKIP_STOP` per run". That holds only inside ONE run. Across runs: a repeat caused by a new notice stops after the
look-back (30 minutes now, so about 6 runs); a repeat caused by a rise in work repeats on every run for as long as the
count stays above the stored one and the save keeps failing (up to about 168 runs in a day). No plausible cause for one
person's save to fail again and again was found (`_save` is one UPDATE), so the real case is a passing lock and gives
one repeat. Inferred, not seen.]

### Seven dimensions, where this round moved one
- Performance: improves slightly (no write to Company per check; the clock check is free). Neutral otherwise.
- Security: improves (`n1` record kept; no permission row on Company; no System Manager-only field). Nothing widened.
- Reliability: improves (one bad person's send no longer starves the rest; the clock stops slow runs before the kill;
  Back/Forward cannot be broken by the service-worker call).
- Scalability: neutral. Error rows per run are bounded (at most `SKIP_STOP + 1` skip rows).
- Maintainability: improves (a field, a permission row, a write and a screen line fewer). One new constant.
- Data integrity: neutral. The saved state still matches what was sent, except the one repeat push above.
- Compliance / privacy: neutral to better (nothing new is stored; no personal data in the kept row, proven in the test).

### Subtract pass
Removed: everything under A. Added the one constant `SKIP_STOP` only because the broader catch needed a bound.
Nothing else found to remove.

## Fix round 4 (23 Dec 2026, her seven decisions)

Built in worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, on top of
`7d775cd3`. Commits `1f158800` and `227f0e8e`. Local only, not pushed. `origin/dev` was `9c4ceb5b` when I started and
`cacd4413` when I finished (slice ALV-770 came in: it changes `portal.js` and `scripts/run_dom_tests.js`, neither in the
same lines as mine). I did not rebase. Stack `alv201-*`, site `fresh201`.

Rung on the ladder: new code on the existing check; no new DocType, no new job, no new setting. Cheaper rungs rejected:
the figures in the cache (not a new table) because she said so; the gap rule by a date test on what the cache holds (not
a new marker key).

| # | Her decision | What changed | Test (all in the commit) | Break-test (fix undone, test failed for that reason) |
|---|---|---|---|---|
| 1 | 2: counts leave the database | `web_push.py`: the `work_counts` field is gone from the DocType file and every read and write of it is gone. `_remember()` keeps `{"at": check time, "counts": {part: number}}` in the site cache under `COUNTS`, per login (`user=` form of the cache key), until 21:00 site time that day, never over 24 h (`life = min(max(seconds to 21:00, 1), 86400)`). `_save` writes it; `subscribe` no longer copies figures (they are per login now, so a new browser shares them). DocType `modified` bumped so a migrate re-syncs. | `test_web_push_201_r4.TestTheFiguresLiveInTheCacheOnly` (no column, no figure in any row, the file has no `work_counts`, key life at 10:00 / 20:59:30 / 07:00, and no figure or part name in the real log file or the Error Log after a real check); `test_the_table_holds_only_the_agreed_fields` | life removed: fails ("ttl -1"); field put back in the file: fails; (first try of the field break passed because the test read the DB meta, so the test now also reads the file) |
| 2 | 5: work dropped only across the night | Gap rule, `GAP_MINUTES`, `LAST_CHECK` and `total["rebase"]` removed. `_baseline(person, now)` returns the kept figures only when they were kept today and not later than now. No baseline (first check of the day, expired at 21:00, Redis flushed, clock went back) = take the figures, push nothing for work. A rise with a baseline from today pushes, however long the daytime stop. Rewrote the gap tests in `_qa_r2`; kept the night tests. | `_qa_r2.test_decision_5_a_daytime_stop_of_any_length_still_pushes_the_rise` (10:16, 10:20, 11:00, 13:05, 20:58), the flush test, the clock-back test, the 07:00:00 night test, `r4.TestWorkIsDroppedOnlyAcrossTheNight` | date test removed: 2 night tests fail; baseline always None: the daytime-stop test fails ("0 != 1"); clock test removed: fails |
| 3 | 4: look-back 30 minutes | `LOOK_BACK_MINUTES = 30`. | `r4.TestTheLookBack`: seven checks inside the 30 minutes give one push each; rows made 06:45 and 06:59:59 never push at 07:00 or 07:05 and a row at 07:00 does; `_qa.test_the_look_back_is_thirty_minutes` | 10: fails; last_pushed ignored: 12 pushes instead of 2; daytime test on the row removed: the night row pushes |
| 4 | 6: nothing deleted for a host or a key | `_deliver`: a row whose address is not acceptable is skipped, counted in `skipped_host` (new, also in the one log line, which still holds counts only), never deleted. `_chunk`: a row under another key id is skipped, counted in `skipped_key`, never deleted. Still deleted: 404/410, sign-out, leaver, disabled login, "stopped qualifying". No host list at all still stops the run ("not set up"). Includes an unreadable address (bad port): skipped too, see "Found" below. | `test_m3_a_misspelt_list_an_empty_name_and_a_dropped_host_...` (misspelt, `[""]`, dropped host), `_qa_r2` misspelt-list and dropped-host tests, `test_a_row_made_under_another_key_...`, the bad-port test | delete put back (host): 4 tests fail; delete put back (key): fails |
| 5 | 3 (F1) | `_no_trace` no longer writes an Error Log row. One file-log line, `web_push: an endpoint failed: <ErrorType>`, at ERROR, through the module's logger. The `form_dict.pop("endpoint")` and the `keep=` argument of `_withhold` are gone (nothing left to protect). | `TestFixRound2.test_sec_m1_...`: no Error Log row, nothing queued for later, exactly one line, no address, login or message in it. `r4.TestEndpointFailureLog`: the real file, with `frappe.log_level = ERROR` and a fresh logger, one line ending in the error name | line removed: fails; Error Log row put back: fails |
| 6 | 3 (F2, F3) | `_chunk` except: a skip counts toward `SKIP_STOP` (new counter `failed_after_send`) only when a request was tried for that person in this run (`total["attempts"]` moved). If a stop reason is already set the loop breaks and the reason stays. `skipped` still counts every skip. | `r4.TestSkipsAndTheStop`: (a) 3 bad then 56 good, (b) 4 bad then 56 good (each three runs in a row: every good person reached each time, no place kept), (c) a fault after the send hits everyone: stops after the limit, `halt=error`, place kept; F3: 429 then a failed save, the next person is not pushed and the reason stays `rate_limited`. `_qa_r3` fault test changed to fault after the send | counting every skip: (b) fails; the break line removed: F3 fails ("error" != "rate_limited"); limit removed: (c) fails |
| 7 | 7: sentences | `portal.js` `orgPushSave`: a failure that is not a server refusal now says `Could not turn on. Nothing changed.` or `Could not turn off. Nothing changed.` by direction (before: always the connection words, because `e.message` was never empty). A server refusal still shows the server's own sentence (the two accepted refusal sentences). | DOM test section 13: one failed save per direction | sentence made direction-blind: the turn-off check fails |
| 8 | PM point | **Left, reason below.** | none | n/a |
| 9 | "Not now" on the server | No change. | existing test | n/a |
| 10 | Notes | F4 line corrected above (look for "Corrected in fix round 4"); F6 edge below. | n/a | n/a |

### Found while building (for her or the reviewer)

- **en.csv:** it holds only brand-name rows (60 lines, DocType names). None of the sentences in this slice, nor the
  identical "That company is outside the companies you look after." in four other files, has a row there, and the
  brand check reads `_()` strings without needing one. So I added no row for the three sentences. The one row this slice
  needs (`Alvoraa Push Subscription`) is already there. The two refusal sentences are wrapped in `_()` in `web_push.py`.
  If she wants Hindi rows, that is `hi.csv` and a separate decision.
- **Point 8 is true, and I left it.** `wpTurnOff` swallows the failure of the server call and of the browser's own
  unsubscribe, then draws "off" and the toast "Notifications are off for this phone." If the server call fails the row
  stays and is removed at its next 404/410 (harmless, the browser address is dead). If the browser's unsubscribe also
  fails (offline), the phone can still receive pushes while the screen says off. The agreed table has no failure line for
  a personal turn-off (W-15 is for turning on). The new sentence was agreed for the HR card. Recommend she lets the
  same sentence be used here too; then it is one line in `wpTurnOff`.
- **New, from decision 6: a row under an old key stays and looks "On".** After a key change, a person whose browser
  address did not change keeps a row with the old key id. The check now skips it (before: deleted it, so the page asked the
  person to turn on again). `subscribe` returns early for the same address and does not refresh the key id, and `state` says
  `mine`, so the strip says "On" and nothing arrives until the person turns it off and on. A key change is an operator act;
  the fix would be one line in `subscribe` (update `key_id` when the same person subscribes again). Not done: not on her list.
- **Bad address in a row** (a bad port, which only a hand-made row can have) is also skipped, not deleted, because the
  skip is decided by `address_ok` alone. One existing test that expected it to be deleted now expects it kept.
- **The login is in the Redis key name** (`<db>|user:<login>:alvoraa_web_push_counts`), as she decided "keyed per login".
  The value holds numbers and the check time only.
- **Redis persistence and backups: not checked** on dev or production. Bench's own backup does not copy Redis
  (inferred, not run). Whether the production Redis is configured to write to disk: not checked.
- **What a site that already ran the old migrate is left with:** the column `work_counts` (text) stays. Proven here: after
  `reload-doc` on `fresh201` the column was still there, because Frappe does not drop a column when a field leaves the
  DocType. Only the local `alv201` sites ever ran it (`fresh201`, `test_site`); both held 0 rows with figures at that
  moment, and I dropped the column by hand on both so the tests see the real shape. No patch was written. Nothing was ever
  deployed, so no other site has it.
- **F6 edge (written down, no code):** a deadlock rolls back the whole open transaction, so the `last_pushed` saves
  made since the last commit are lost for people not yet committed; the next run works them out again (rows) or
  pushes them again within the 30-minute look-back. The work figures are no longer part of that: they are in Redis, which a
  rollback does not touch, so a rolled-back save cannot repeat a work push. A real deadlock was not seen.
- **Tests that used 100 good people use 56.** The world has a handful of logins; 60 made by the test take 12 s.
  The count does not matter to the rule (a good person never touches the counter), and the break-test proves it: counting
  every skip fails (b).

### Seven dimensions, where this round moved one

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | No SQL added. One cache read and one write per person per check. 50 people: **910 statements, 1.7-1.8 s** (three runs in a row; the first run on a cold site read 1,637) against 913 and 2.6 s in round 3. |
| Security | improves | No per-person figures in the database or a backup; the endpoint failure keeps no login. |
| Reliability | improves, one cost | Bad data no longer starves anyone; the stop reason is kept; a config mistake deletes nothing. Cost: an old-key row stays dead and looks "On" (above). |
| Scalability | neutral | Skipped rows are skipped again each check (no query). Error rows per run are still bounded. |
| Maintainability | improves | Gone: `GAP_MINUTES`, `LAST_CHECK`, `total["rebase"]`, `_loads`, `_counts_text`, the `json` import, the `keep` argument, a column. Added: `_baseline`, `_remember`, one counter. |
| Data integrity | neutral | A Redis flush loses one work rise once (decided). Figures and `last_pushed` no longer commit together; checked above (F6). |
| Compliance / privacy | improves | PRIV-3 met for the figures: nothing about them reaches the database, a log, an Error Log row or a backup (tested). The login sits in the Redis key name. |

### What ran (stack `alv201-*`, site `fresh201`, last code commit `227f0e8e`; "Ran N tests" lines as printed)

| Module | Result |
|---|---|
| `test_web_push_201` | Ran 18 tests OK; Ran 74 tests OK (two runners, both printed) |
| `_qa` | Ran 36 tests OK; Ran 9 tests OK |
| `_qa_r2` | Ran 30 tests OK |
| `_qa_r3` | Ran 19 tests OK |
| `_qa_writers` | Ran 5 tests OK |
| `_qa_held` | Ran 1 test OK |
| `_r4` (new) | Ran 12 tests OK |
| `test_notices_076` | Ran 30 OK; `test_announcements_076` Ran 60 OK |
| `test_portal_security_010` | Ran 45 OK; Ran 5 OK |
| `test_portal_pwa_062` | Ran 11 OK; Ran 12 OK |
| `test_frame_endpoint_registry_034` | Ran 9 OK; `test_desk_tiles_alv480` Ran 4 OK |
| `test_mark_left_speed_197` | Ran 7 OK; `test_leavers_alv520` Ran 8 OK; `test_absent_197_real_request` Ran 3 OK |
| DOM `portal_web_push_201_test.js` | 87 passed, 0 failed (85 before, +2) |
| Full DOM runner `scripts/run_dom_tests.js` | 79 run, 0 not run, 0 failed |

CI static checks run: api paths (0 unresolved), app integrity (1375 checks), design system, tag balance (self-test and real),
brand spelling (self-test and real), portal assets gate, email overrides, preview flag, tracked keys, demo passwords,
portal handlers, trays `--static`, undefined identifiers, rating bands, nginx conf, min app version, and
`check_scope_traps.py` (self-test and real) under the stack's own Python. `ruff check` (CI step is non-blocking and the
two apps already carry about 2,000 findings): `web_push.py` shows the same 5 findings as at `7d775cd3`, none new.
Not run: Semgrep, gitleaks, `check_event_refusals.sh`, the other five CI Python parts and the payroll part.

### Subtract pass
Removed in this round: a database field, the gap rule and its constant and marker, two helpers, an import, an argument, a
form-data pop. Added: two small helpers and one counter. Nothing else found to remove.

