# Slice 201 (ALV-764) phone notifications: test report, ROUND 3 (then rounds 2 and 1 as history)

Tester: test engineer, independent of the build engineer. Risk tier 1 (personal data, who sees what).
Code under test: worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, build HEAD `dfce3121`, rebased on `origin/dev` `9c4ceb5b` (slice 197 came in: `overrides/employee.py`, `advance_access.py`, two test files). My round-3 test commits: `c7cc77c9`, `66cffedd`, `c6d1210c`. Nothing pushed, nothing deployed.
Stack `alv201-*` (stopped at the end). Sites `fresh201` (targeted runs) and `test_site` (CI-style runs); both carry this branch's schema (the bench mounts the worktree). No migrate was needed for the incoming dev commits (Python only, no DocType, no patch).

## VERDICT: PASS WITH KNOWN DEFECTS

No P0, no P1. All five groups of modules you named (levels_177_views, slice_100, joiner, leave, kra: 53 modules) ran to the end and are green. Every fix-round item is proven: I broke each one (in memory, one at a time) and saw the named test fail. Two things are NOT as the engineer's account says (D-20, D-22). **The release claim is still not complete:** the CI-coverage table below says exactly which modules ran to the end and which did not.

## Defects, worst first (round 3)

| # | Sev | What | Test | Suggested fix |
|---|---|---|---|---|
| D-20 | P3 (reliability, same shape as the closed D-14) | The per-person catch added in round 2 wraps `_decide` only. If one person's row makes `_deliver` (or `_save`) raise, the run ends at that person, an error is stored with no resume place, so the next run starts at the top and stops at the same person again. Everyone sorted after them is never pushed, every run, until the data is mended. (Proven by a test that passes today, i.e. the defect is pinned.) | `test_web_push_201_qa_r3::QaRound3Probes::test_one_person_whose_send_step_throws_stops_the_people_after_them_on_every_run` | Put the `_deliver`/`_save` step inside the same try, or store the resume place on an error too |
| D-21 | P4 | No lock in `run_check`. A second run that starts while the first is sending pushes the same person twice (proven in-process). In life only Frappe's one-job-per-scheduled-event rule prevents it; I did not run that rule, so: inference. | `..::test_a_second_run_that_starts_while_the_first_is_still_sending_pushes_the_same_person_twice` (pins it) | Accept, or a cache lock around `run_check` |
| D-22 | P4 (a hollow spot I found by breaking) | `drop_for_leaver`'s own "Not now" clear can never fail in a real Employee save, because ERPNext switches a leaver's login off and the User hook clears it too. The engineer's `test_sec_m6_...` passes with the Employee hook's clear removed. I added direct tests so each hook can fail alone (both seen failing). | `QaEachLeaverHookOnItsOwn` (3 tests) | none, tests added |
| D-23 | P4 | The "last good send" line hidden while the switch is off (HR card) has no DOM test: with `r.on &&` removed all 85 DOM checks still pass. Count line while off IS pinned (2 FAIL when removed). | not pinned | add one DOM check |
| D-24 | P4 (still true from round 2) | Open spec items for her: D-15 (misspelt host in a real list still deletes the row for good), D-17 (20-minute stop drops the work rise). Unchanged by design. | | her call |

No new privacy or permission defect. Nothing personal in any test, log or this report (made-up G066 people).

## 1. Rebase safety (slice 197 came in on the same Employee save)

| Run (all by me, `fresh201`, one at a time, queue emptied between) | Result |
|---|---|
| `test_mark_left_speed_197` | 7 tests OK |
| `test_absent_197_real_request` | 3 tests OK (real web request, live session, later hook fails: Left stays) |
| `test_absent_197_footprint` 4, `_note` 5, `_call` 26, `test_absent_194_access` 14, `test_leavers_alv520` 8, `test_leaver_report_089` 47, `_qa` 10 | all OK |
| push modules: `test_web_push_201` 18 + 72, `_qa` 37 + 10, `_qa_r2` 32, `_qa_writers` 5, `_qa_held` 1 | all OK, 0 expected failures left |
| NEW `test_web_push_201_qa_r3` | **17 tests OK** (last run, whole file) |

New test, as asked: Mark an employee Left through the real `Employee.save` with a subscription and a "Not now" present.
- No session: Left, rows gone, "Not now" gone, save does not raise. 
- With a live session (a Sessions row and Frappe's own `clear_sessions`, which commits in the middle of the save, as slice 197's tests do): same result. Login is switched off, session gone.
- **Save that fails part-way, after the sign-out commit:** Left and the login-off STAY (committed mid-save); our Employee hook never ran, so **one stale subscription row and the "Not now" remain**. It is harmless: `eligible()` says nobody can push to it, and the next check's clean-up deletes it (seen in the test). 
- Save that fails part-way with no session: everything rolls back; still Active, still subscribed (one consistent state).
Break-test: both leaver hooks switched off in memory: 2 of the 4 fail; clean-up switched off: the "next check removes it" test fails. Leaver hook alone off: the real-save tests still pass (D-22), so the direct tests were added and each fails when its hook is broken.

## 2. The engineer's edits to my tests

| Edit | Can it still fail for the right reason? |
|---|---|
| `_deliver(rows, total)` signature, `_attempt` (no `ttl`), `die_on_second(rows, total)` | Yes. Mechanical. The calls now pin `now_datetime` to 10:00, needed because the TTL is read at each send. The kill test and the 429 and 5xx tests are in the break table below. |
| Mistyped host list now a misspelt REAL list (`["push.misspelt.test"]`) | Yes, and it is the honest version: with the list accepted as a string (`_hosts` broken) the NEW string test fails; the misspelt-list test still pins the D-15 hard delete. The string case moved to a test of its own. |
| Old-key test now also asserts the row is gone | Yes. Old-key delete removed: that test fails ("deleted for good, not kept"). |
| `clean()` clears the resume key | Right and needed: without it one test's stopped run leaks into the next. Not hiding a defect (my stale-key and flush tests set the key themselves). |
| `test_the_notices_page_stays_inside_its_statement_ceiling_of_14` warms first, reads 9 | **Yes, still a real ceiling, and the engineer is right.** I measured (QaTheNoticesCeilingColdAndWarm): **cold 22 (first call after the user's cache was cleared, in a warm process), 64 once in a cold process, 12 the second time cold, warm 9.** With the two cache clears in `clean()` switched off in memory, in a fresh process the first call costs **10**. So **the 21 was my own `clean()` change** (commit `a7f6e2cb`: `frappe.defaults.clear_user_default` clears the user's cache at every set-up), not the product: `notices.py` has no diff. The spec's "ceiling of 14" is the number in `test_notices_076.py` line 187, which itself calls the feed once to warm and then measures. So 14 means WARM. The edit makes my test follow the same convention. What is lost: no test pins the cold figure. Cold is what a person pays on the first page load after any Employee save or user edit clears their cache (ALV-724 already says an Employee save empties the whole site cache). I print it and assert only warm. |

## 3. Break-tests of the fix round (each in memory or on a scratch copy, one at a time; nothing in the repo was edited)

Python: `brk.py` re-defines one function from its own source with one change, then runs the named test.

| Fix-round item | Break | Named test | Result |
|---|---|---|---|
| Per-person catch | catch narrowed so it catches nothing | `test_m2_one_person_whose_data_throws...`; `QaOneBadPerson::test_defect_one_person...` | both FAIL (Sunil / Ravi not pushed) |
| Resume after an early stop | `start = None` | `test_m2_a_run_that_stops_early...` | FAIL (starts at Rahul, not Ravi) |
| Save before break | old order (stop before save) | `test_m1_a_stop_between_two_browsers...` | FAIL |
| ... and the KEEP side | always save | `test_m1_a_stop_before_anything_reached...` | FAIL (1 != 2) |
| TTL at each send | fixed TTL 30 | `test_m2_the_ttl_is_read_at_each_send...` | FAIL (2 != 1) |
| Nothing after 21:00 | night stop removed | same | FAIL (`stopped` != `night`) |
| Non-list hosts | string accepted as a list | `test_m3_a_host_list_typed_as_a_plain_string...` | FAIL |
| Endpoint Error Log scrub | default `log_error` back | `test_sec_m1_a_server_error_in_the_endpoints...` | FAIL (address in the traceback with variables) |
| ... form_dict scrub only | `pop` made a no-op | same | FAIL (address in `metadata.form_dict`) |
| Bad port | `:0` accepted | `test_sec_m2_...` | FAIL (`:0` True) |
| Bad port | `ValueError` not caught | same | ERROR (ValueError: Port out of range) |
| Clean-up of rows of people who stopped qualifying | clean-up removed | `test_sec_m5_...` | FAIL (Sunil's row stays) |
| KEEP side (company switched off) | delete everyone not eligible | same | FAIL (Deepa's row deleted) |
| Old-key delete | removed | `test_a_row_made_under_another_key...` | FAIL |
| Error stop every 20 | look removed | `test_ops69_...` | FAIL (3 != 2) |
| ... once per chunk of 200 | `% 200` | `QaOps69AsWritten::test_the_stop_looks_every_few_people...` (now in `_qa_r2`) | FAIL (8 != 3) |
| ... own titles only | title filter removed | `test_d16_error_rows_made_by_other_jobs...` | FAIL (1 != 3) |
| Leaver "Not now" clear | Employee hook only / User hook only / both | `test_sec_m6_...` and my direct tests | Employee-only break: engineer's test PASSES (D-22); my direct test FAILS. Both: FAIL |
| B1 portal-start clean-up | `wpStart()` call removed from boot (scratch copy of `portal.js`) | DOM `portal_web_push_201_test.js` | FAIL x2 ("asks the server once about this browser's address: got 0") |
| ... never unsubscribes | | | FAIL ("dropped from the browser at portal start") |
| ... unsubscribes even when mine | | | FAIL x2 |
| ... asks even with no subscription | `if (!sub)` made to still ask | | FAIL ("no request at portal start: got 1"). My first version of this break changed nothing (the code threw before asking) and the test passed; I redid it properly |
| Focus after Turn on | focus call removed | | FAIL |
| Count line while off | display rule removed | | FAIL x2 |
| Last-good line while off | `r.on &&` removed | | **PASSES (D-23): not pinned** |

## 4. Probes the engineer did not write (all in `QaRound3Probes`, all pass; defects pinned as D-20 and D-21)

- Resume key naming nobody (sorts before and after everyone): everybody still pushed, key cleared. OK.
- Cache flushed in the middle of a run (resume and last-check keys deleted): nobody lost, run ends clean, no Error Log rows. OK.
- Flush between a stopped run and the next: the next run starts at the top and covers everybody (at worst one person tried twice). OK.
- Two overlapping runs: D-21.
- A person deleted between runs (a row whose login is gone, and the resume key pointing at it): the row is removed, others pushed, no Error Log row. OK.
- The clean-up delete on a transient error (the User read inside it raises): the run stops with one withheld "check failed" row and **0 of 3 rows deleted**. OK.
- Every company switched off: all rows kept, nothing sent. OK. Active in two companies, one off: not pushed, row kept. OK.
- Per-person catch covers `_decide` only: D-20.

Cost, 50 opted-in people with real counts (`QaFiftyPeople`, run 3 times): **913 statements, 2.6 s, 5.1 s, 2.6 s** (budget 60 s). Round 2 said 1,525 and 3.8 s. I cannot explain the lower statement count (same test, same seed); the clean-up costs nothing when everybody qualifies. So the loop is not dearer than before. [ASSUMPTION: the earlier figure was taken on an earlier build.]

## 5. Real Chrome on the rebased build (localhost, `fresh201`, made-up people)

Served `portal.js` was an old build (md5 `eac782e9...`); I copied this branch's `portal.js` and `panels.css` over it (md5 `eaf92b66...`, `fbc6877d...` match the worktree) and put the originals back (md5 checked). A key pair made in memory in the server process, never written or printed. Chrome's Notification permission is `default`, and no automation can press Chrome's Allow box, so **there is no real subscription**.

- Person A (Rahul) subscribed through the REAL `subscribe` endpoint (server accepted: `{ok:1}`; `state` says `mine:true`). Signed out; person B (Ravi) signed in.
- **Ravi's first normal load of Home** (no Notifications page opened): 8 calls to the server (inbox, notices, birthdays, absent, documents, check-ins and so on), **0 calls to `web_push`**. That is right: this browser holds no subscription, so nothing is asked.
- With a stand-in subscription object that carries A's address, `wpStart()` run as Ravi (the portal's real function, real server): exactly **one** request, `web_push.state`, status 200; the browser's `unsubscribe` was called once; the stand-in is empty afterwards.
- **NOT proven in a real browser:** that the portal calls `wpStart` by itself at start. I tried to build a page that boots with a stand-in subscription (rewriting the page, then loading its scripts): the portal did not boot that way, so that attempt proved nothing and I dropped it. The call is in `DOMContentLoaded` (`portal.js` line 33032 area) and is pinned by the DOM test (call removed: 2 FAIL). On a phone with a real subscription this is the H16 case below.
- HR card (Ritika, Org Settings): a `<section>` labelled by an `<h2>` "Phone notifications"; the words match prototype-v4 (title, explanatory line, "Let people in this company turn on phone notifications", "Not shown: fewer than 5 people have turned this on, which is too few for a fair picture. We never show who.", Save); tick on, count line shown, no stop notice, last-good line hidden (she is not a System Manager). Not seen: the stop warning box, the saved line, bold count 5 or more, System Manager view.
- Strip at 360 x 740 (a same-origin frame; the window cannot be that narrow): **63 px high, 8.5%**, buttons 44 px. Words "Get notifications on this phone", "Not now", "Turn on". Same as round 2 (budget 74 px).
- Cleaned up: signed out, storage cleared, server stopped, served files restored, company switch set to off, all subscription rows deleted, tab closed.

## 6. CI coverage

`ci.yml`: lint (non-blocking), static checks, DOM tests, then Python in six parts by timing (`ci_test_part.py`, about 18 minutes each on CI, over an hour here) plus a payroll part. I did **not** run any part as a part. I ran named modules to the end instead.

| Group | Ran to the end (counts) | Not run |
|---|---|---|
| `test_levels_177_views` | 24 OK | |
| `test_slice_100_*` (14 modules) | all 14 OK: ac86 2, d25 4, d26 8, documents 52+1, http 4, logscope 2, perf 3, proof 18, r2fixes 4, round2 21 (1 expected failure), round3 6, round4 9 (1 expected failure), round5 5, w4 2 | none |
| `test_leave_*` (10) | all 10 OK: card_cancel 17, engine 23, rules 43, cover_alv519 9, credit_rows 19+24, endpoint_access_173 9, ledger_035 9, permissions 12, privacy_045 11, year 3 | none |
| `test_kra_*` (9) | all 9 OK: dropdown_666 6, 178 17, 178_access 32, 178_page 9, 178_qa 5, 178_review 35, 190_audit_scope 8, 190_lock 14, 190_portal_scope 9, 190_version_scope 7 | none |
| `test_joiner_*` (19) | all 19 OK: 078 55, 079 92, 098_files 17, 098_photo 7, 098_pins 8, 098_roles 30, 098b 25, end_sign_in_alv590 4, guard_alv396_399 15, handover_182 70, http_182_qa 25, invited_by 4, joined_189 70, joined_189_proof 22, message_alv428 11, sign_in_alv394 29, sign_out_alv422 13, to_employee_082 33, words_305 2 | none |
| 24 neighbour modules, round 2 | not re-run | (round 2 list stands) |
| CI parts 1 to 6 as parts, payroll part, `alvoraa_goals`, Frappe HR payment tests | NOT run | not run |
| Loan modules `test_advance_change_659_qa` (2 errors) and `test_advance_opening_174_qa` (1 error) | | **Proven NOT from this branch.** Run on `fresh201` with `PYTHONPATH` pointing at a `git archive` copy of plain `origin/dev` `9c4ceb5b` (copy has 0 `web_push` lines in `hooks.py`; the tracebacks name `/tmp/devcopy/...`): the same 3 failures, same causes ("Year start date or end date is overlapping with Fiscal Year TEST-2026-2027" from the test's own `_holidays`; "Duplicate entry 'T174 no holidays'" from its own `holiday_list_for`). Site data and the tests' own fixtures. |

Static checks of `ci.yml` run by me on this HEAD, all exit 0: api_paths (--max 0), app_integrity, design_system, portal_handlers, portal_trays --static (38 found, 38 listed), undefined_js, rating_bands, nginx_conf, tag_balance (+ self-test), portal_assets_gate (+ self-test), brand_spelling (+ self-test), email_template_overrides, tracked_keys (4,582 files), min_app_version, preview_flag (+ self-test), no_demo_passwords (+ self-test), scope_traps `--self-test`. `check_scope_traps.py` itself fails on the Mac's Python 3.9 exactly as on plain `origin/dev` (round 2); not re-run under the stack's Python this round: not checked. `ruff` 0.6.9 is non-blocking in CI; it reports 5 findings in `web_push.py` and many across the apps (2,045 in all): not looked at one by one. Semgrep, gitleaks: not run. `check_event_refusals.sh --self-test`: not re-run (script untouched).

## 7. Full DOM runner

`node scripts/run_dom_tests.js`: **"DOM tests: 79 run, 0 not run, 0 failed"**; the 201 file: **85 passed, 0 failed**. (The output prints jsdom "not implemented" noise; the verdict line is the one above.)

## Fix-round items: proven or not

All 12 items of the engineer's table plus B1 are proven by a break I saw (section 3). Item 10 (m6, no new sentence for a failed turn-off) is a decision, not code. Item 11 (m7 accessibility) is proven in the DOM runner (engineer's 9 FAIL with the lot taken out; I re-broke focus and count line, both fail; the last-good line is D-23).

## Human phone checklist (ESS portal, Android Chrome, dev, made-up people). H1 to H15 stand in the sections below. Added:

All cases start at `https://dev.alvoraa.co/hrms-employee` (the **ESS portal**, not Desk). Setup: the System Manager sets the dev key pair and allowed hosts first (ask the System Manager). Words read from `portal.js` and prototype-v4.

- **H16. The earlier person's push goes on the next person's first load (ESS portal, Android Chrome, two logins on one phone).** Sign in as Anita. Left menu, **Notifications**. Press **Turn on**, then **Allow** in Chrome's box. Sign out (account menu, **Sign out**). Sign in as Kiran. You land on **Home**. Do NOT open Notifications. Wait 10 seconds. Then, as an HR user on Desk, open List **Alvoraa Push Subscription** [name read from the code, not checked on dev] and look for Anita's row. You should see: Anita's row is gone. It is a Fail if it is still there until Kiran opens Notifications. Why it matters: a shared phone must not keep sending the first person's news to the second person. (Not proven in a real browser: no automation can press Allow.)
- **H17. The error-stop does not hide people (Desk, System Manager, dev only).** Skip unless the System Manager agrees: D-20 is open, so one person's bad row can stop everyone after them. There is nothing a tester can safely do to see it; it is covered by the automated test.
- **H18. HR card after Save (ESS portal, HR Manager).** Left menu, **Org Settings**, scroll to **Phone notifications**. Press **Save**. You should see the saved line under the tick, and focus stays on the tick (no pop-up message). Switch the tick off and press **Save**: the count line disappears. It is a Fail if a pop-up message (toast) appears for the saved line.
- **H19. Stop-all box (ESS portal, HR Manager, only when the System Manager sets stop-all on dev).** On **Org Settings** you should see a warning box with an exclamation mark and "Notifications on phones are paused by Alvora. None are shown now; everything is still in the bell. Your setting is kept." Put stop-all back after.

## Not run, and why (round 3)

CI parts as parts, payroll part, `alvoraa_goals`; ruff findings one by one; semgrep; gitleaks; the stack's Python for `check_scope_traps.py`; real Chrome permission, subscription, push; iPhone; TalkBack; dev timing; migration rehearsal; restore and key-rotation drills; OPS-34 egress. A note on the stack: no worker runs, so queued jobs pile up; I emptied the queue between every module. Some modules (`test_joiner_079`: 92 tests, 22 minutes) are very slow here.

## Subtract pass

Added one test file (17 tests). Removed nothing from the engineer's or my earlier tests. Dropped my own failed attempt at a stand-in boot page (never committed). No framework, no helper library. Scratch files (break driver, serve script, copies of `origin/dev`) are in the session scratch folder, none in the repo.

## Housekeeping

No push, no deploy, no server access, no real key (in memory, never printed). Stack containers `alv201-*` only; no throwaway site was made. Left on `fresh201`: made-up G066 people and 50 leftover "Qa00..Qa49" logins from the 50-people test (users only; their Employee rows are deleted).

---

# History

## Round 2 (kept as history)

Tester: test engineer, independent of the build engineer. Risk tier 1 (personal data, who sees what).
Code under test: worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, build HEAD `b0b0793b` (fix commits 209a540e, 6d25ec12, ed522fba, b0b0793b), plus my test commits (`de0375c7`, `94a80b9e` and two small ones after). Origin/dev had not moved (`99cfc7eb`). Nothing pushed.
Stack: `alv201-bench`, `alv201-redis`, `alv201-db` (stopped at the end). The bench mounts the worktree, so the schema is this branch's. Sites: `fresh201` (new-site + install-app, no migrate; all targeted runs) and `test_site` (the CI-style full-suite runs).

## VERDICT: PASS WITH KNOWN DEFECTS

No P0 and no P1 is open. Every round-1 P1 is fixed and I saw it fixed. One P2 is open (D-14, a person whose own data throws stops the run for everyone after them) and four P3s need her call. **The release claim is not complete:** I did not finish the full portal suite (see "Not run").

## Defects, worst first (round 2)

| # | Sev | What | Test | Suggested fix |
|---|---|---|---|---|
| D-14 | **P2** (reliability) | `_chunk` has no per-person catch. If one person's own data makes a step raise (here the notice filter), the run ends at that person, on every run, every 5 minutes. Everyone sorted after them by login is never pushed until the data is mended. Only one Error Log row per run (kind only) says so. The engineer admitted it; I proved it. | `test_web_push_201_qa_r2::QaOneBadPerson::test_defect_one_person_whose_notice_filter_throws_must_not_silence_the_people_after_them` (`expectedFailure`). **Proven both ways:** fails today; with a per-person catch put in memory it reports "unexpected success". | Catch around one person's decision, log the error kind, carry on, count it toward OPS-69. |
| D-15 | P3 (needs her call) | The host allow-list is hand-typed. AC-40 says an off-list row is deleted, and the build does it as a HARD delete (no Deleted Document copy). An EMPTY or missing list is safe (nothing deleted, run stops: tested). But a typo, or the list typed as a plain string instead of a list, makes every address look off-list: everyone who gets news at the next check loses their subscription for good and is not told. | `QaTheAllowListDelete::test_a_mistyped_non_empty_list_deletes_the_rows_of_everyone_who_gets_news_for_good` (pins the behaviour as it is). | Skip, do not delete, when no row in the run is on the list; or delete only on 404/410. |
| D-16 | P3 | OPS-69 is built exactly as written (look after each chunk, above 20 stop counting). But a chunk is 200 people, so one run can still write 200 Error Log rows before the first look, and the next run writes them again. With 8 failing people and the limit at 3, one run wrote 8 rows and the next run wrote 8 more. | `QaOps69AsWritten` | Look inside the chunk (every 10 people), or remember between runs. |
| D-17 | P3 (spec gap) | The gap rule (D-1) also fires for a 20-minute stop in the middle of the working day (a restart, a deploy): the rise in work in that window is dropped, silently. Exactly 15:00 does not fire; 15:01 does. A flushed Redis does the same once (rows are still pushed, only the work rise is lost). AC-151 only speaks of "the first check after a night". | `QaTheGapRule` (5 edge tests, break-tested) | Her decision: accept, or let the rule fire only after a night (stored marker older than the 21:00 close). |
| D-18 | P4 | The loan and joiner parts write their own Error Log row with the exception TEXT (`frappe.get_traceback()`, no variables). The check now calls them every 5 minutes for every person. The engineer left this. I read it; I did not force it. | not tested | Bounded by OPS-69 only after a chunk. |
| D-19 | P4, my own | My round-1 night test (`test_ac56_a_rise_in_work_at_night...`) ran the "morning" check on the same pinned date, so the clock went backwards and it passed through the clock-backwards branch. **With the gap rule switched off it still passed: it was hollow for the real overnight gap.** Replaced by a test on the next day (fails with the rule off). Found only because I broke it. | `QaTheGapRule::test_ac56_ac151_...across_a_real_overnight_gap` | done |

## Round 1 defects

| # | Round 1 | Round 2 result | Proof (run by me) |
|---|---|---|---|
| D-1 night work pushed at 07:05 | P1 | **Fixed and proven** (new overnight test, 15:00 / 15:01 / 07:00:00 / flush / clock-back edges) | Broke 5 ways (gap off, gap 14, gap 16, no clock-back test, no flush rule): each named test failed. Edge findings are D-17 |
| D-2 Error Log held addresses and logins | P1 | **Fixed and proven** | 4 new probes (error in the signing step, in the count, in the commit, in the notice filter) read every Error Log row and every line of the real `web_push.log` (59 lines, grepped by hand for names, hosts, "vapid", "@": 0). With the old default `log_error` back, all four fail with the marker in the text; with the catch removed the rewritten helper tests error. A double fault (the one Error Log write itself failing, then Frappe's job wrapper writing its default row) still leaks nothing. The browser-side worker reads no `e.data` (break seen). RQ failure path: only a `BaseException` (kill) can leave `run_check`; RQ keeps the traceback text without variables; the job has no arguments (inference from reading `execute_job`, plus the existing test) |
| D-3 office login and Frappe rows (her answer B) | P3 | **Fixed and proven.** I read Frappe 16.35's own code: the Desk badge is `count(read=0, for_user=me)` and the bell list is `get_list("Notification Log")` with the `for_user = me` permission query and read role All. No type filter. The build counts exactly that | Old rule put back: 2 tests fail. 25 row shapes (5 types x 5 documents) each give one push; a read row and another person's row give none; a portal-only login still follows the page filter. **Statements, office login, 8 fresh rows, before / after: 8 notices 15 / 14; 8 Employee rows 14 / 14; 4+4 mix 15 / 14; 8 ToDo rows 11 / 14** (the old rule pushed nothing for ToDo or Attendance rows; the 3 extra statements are the push itself). My 6,000-rows-at-03:00 and 308-rows cases re-run inside `QaOnePushPerPerson`: pass |
| D-4 localStorage on the Notifications page | P1 CI red | **Fixed and proven** | Full DOM runner **79 run, 0 not run, 0 failed** (was 1 failed). The 083 file is byte-identical to origin/dev (0 diff lines), and with one `setItem` put in the 201 block it fails ("AC-59: the page writes nothing to client storage"). In a real browser: "Not now" posts `{"quiet":1}`, browser storage holds nothing of ours, it survives a reload, and a second login in the same browser sees the full ask strip. `quiet` endpoint: Guest refused, no row written; the argument list has no way to name a login; Ravi cannot set or clear Rahul's; junk clears; two breaks seen |
| D-5 trays inventory | P1 CI red | **Fixed** (static half run by me) | `check_portal_trays.js --static`: 38 found, 38 listed, 0 problems. I did not break it myself (engineer did). Browser half of the tray check: not run. In my browser trace the sheet opens at the bottom (x 0, y 409 to 740 of 740), focus lands on its heading, a scrim tap and Escape both close it, Chrome's own box is not opened |
| D-6 OPS-69 | P2 | **Built as written; see D-16** | engineer's test + my chunk test (fails if the stop is per person) |
| D-7 raw-key scan | P2 | Mine, still passes | `QaNoRawKeyInTheSource`; `check_tracked_keys.py` OK (4,577 files) |
| D-8 hand-made rows | P2 | **Closed** | Through the REAL writers: `announcements.create_notice` (real send, real rows); `held_reminders.run_company` on a real Held attendance day, for both a System User and a Website User, including the next-morning renewal; a real Shift Request and a real Leave Application counted by the REAL `count_as` as the approver; the filer is not pushed for their own request. Breaks seen (nothing pushable; counter returns nothing; writer never renews). Only the timestamp of the row is moved to a daytime moment so the test does not depend on the hour |
| D-9 night hint used the phone clock | P3 | **Fixed and proven** | `site_hour` constant 12: `test_announcements_076` fails ("12 != 6"); the DOM test with site hour 22 and 12 passes |
| D-10 kill repeats a chunk | P3 | **Fixed and proven** | A real check (real counter, 3 people pushed) with `frappe.db.commit` watched: every commit ran as the original session user (Administrator); a control test where the counter commits while switched shows the watcher can see a person (SEC-19) |
| D-11 AC-115 says 30 minutes | P4 | Still a spec edit for the BA (build and section 8 say 10) | |
| D-12 registry | P3 | **Accepted, judged right.** The registry's own file says MODULES is typed rows; team_api and growth_api are left out the same way and guarded by discovery. `web_push.py` has a module-level `FIELDS` dict that AC-70 would flag. `QaEveryEndpointIsDiscovered` finds the five endpoints, refuses Guest. One break seen in round 1 |
| D-13 one off-list row stopped the run | P2 | **Fixed**, with the hazard D-15 | Break seen both ways (guard removed: empty list deletes all, test fails; guard forced on: dropped-host row halts everyone, test fails) |

The `grep -c expectedFailure` of 1 on `test_web_push_201_qa.py` is the word in the file's header comment. There is no decorator left in that file. (The only live `expectedFailure` is D-14, in my new file.)

## Your three small questions

- **N1 flake.** The test is in the engineer's file (`test_web_push_201.py`), not mine. It searched the whole signed header, which ends in random bytes. Now it searches the address, the TTL and the DECODED header and claims. 60 runs in a row: 60 pass. With the contact line carrying "N1" it fails for the right reason.
- **Leak found in that file:** a "Not now" left behind (by my break runs) made the engineer's `test_not_now_is_kept_on_the_server_for_that_login_only` fail once. `clean()` now clears the default. Proven: with Rahul's quiet default deliberately left set, the file passes.
- **D-2 helper rewrite.** Still can fail (above).

## Measured

| What | Number | Budget |
|---|---|---|
| Office login, 8 fresh rows, statements before / after D-3 | 15/14, 14/14, 15/14, 11/14 (see above) | not worse, except where the old rule sent nothing |
| 6,000 Notification Log rows at 03:00, checks 03:05 to 11:00 | 0 pushes | AC-111 |
| 308 rows, one office login, one check | 1 push | AC-112 |
| Strip height, 360 x 740 (a same-origin frame; Chrome cannot go below 500 px wide) | **63 px (8.5%)**, buttons 44 px | 74 px ceiling |
| Sheet | bottom sheet 331 px high, full width | |
| `notices_feed` statements | 13 (earlier run) | 14 |
| Real log file | 59 lines, no name, address, host or key | |

## Counts I ran myself (fresh201 unless noted)

| Run | Result |
|---|---|
| `test_web_push_201` | 18 + 58 OK |
| `test_web_push_201_qa` | 37 + 10 OK |
| `test_web_push_201_qa_r2` (new) | 32 OK, 1 expected failure (D-14) |
| `test_web_push_201_qa_writers` (new) | 5 OK |
| `test_web_push_201_qa_held` (new) | 1 OK (2 sub-cases) |
| neighbours on fresh201 | notices_076 30, portal_security_010 45+5, portal_pwa_062 11+12, desk_tiles_alv480 4: all OK |
| `test_site`, 24 reachable neighbour modules, one at a time | 24 of 24 OK, 650 tests (advance_na_095, announcements_076, approvals_099, approvals_personas_099, attendance_waiver_188 x7, count_matches_list_045, decide_now_068, event_form_082, expense_birthdays_076, expense_evidence_081, frame_endpoint_registry_034, goal_checkins, grooming_066, held_qa_104, held_reminders_104, held_statement_ceiling_104, home_076, inbox_counts_034, inbox_parts_042) |
| Full DOM runner | 79 run, 0 not run, 0 failed (69 checks in the 201 file) |
| CI part 1 of 6 (`ci_test_part.py`, 114 files) | **stopped by me at 209 classes, partial: 1,265 passed, 3 failed.** The 3: two modules (`test_advance_change_659_qa`, `test_advance_opening_174_qa`), loan salary-slip tests. Re-run alone on fresh201: 2 errors, "Year start date or end date is overlapping with Fiscal Year TEST-2026-2027": data on the site, nothing to do with push. Not proven on plain origin/dev |
| Static CI checks | api_paths, app_integrity, design_system, portal_handlers, portal_trays --static, undefined_js, rating_bands, nginx_conf, tag_balance, portal_assets_gate, min_app_version, brand_spelling, email_template_overrides, tracked_keys: all exit 0. `check_event_refusals.sh --self-test` 4/5 here (script not touched by the diff; macOS shell: local only, not checked on a CI image) |
| `check_scope_traps.py` | **Not caused by the branch.** On the Mac's Python 3.9 it prints "FAIL: 1 unsafe use" plus a parse error (an f-string a newer Python parses), and prints the **same** on a plain `git archive origin/dev` copy. Under the stack's Python 3.14 on this branch: "OK: no use of permitted_employee_filters lets a caller's id replace the scope". Its `--self-test` passes |
| `test_frappe_reserved_key_753` | Environment. `patch_frappe_reserved_key.py --check` on the stack's Frappe: "NOT applied", exit 1. The script and `deploy/` are unchanged against origin/dev. I did not run the test with the patch applied |

## Coverage

About 100 of the roughly 161 numbered ACs have a named passing test (counted by reading test names and docstrings, not by a tool; round 1 said about 90). Round 2 added: AC-40, AC-50, AC-56, AC-93, AC-148 to 152, AC-155, AC-151 and AC-158 edges, and the per-kind rows AC-122 to 143 for four kinds through the real writers. Still needing a phone, dev or her word: AC-6, 24, 26 to 28, 30, 79, 82, 105 to 107, 154, 163, R1 to R17 (list unchanged from round 1). OPS-69, OPS-77, SEC-14, SEC-19, PRIV-8 now each have a test I saw fail.

## Browser trace on the corrected build (real Chrome, localhost, `fresh201`)

First finding: the stack served an old built `portal.js` (21 Nov, no phone block). I copied this branch's `portal.js` and `panels.css` over it for the trace (md5 matches the worktree) and put the originals back (md5 checked). **Chrome had cached a round-1 build of the file, and that old code wrote a `wp-...` key to localStorage.** After a forced reload the corrected code wrote nothing. Real phones with a cached old file will do the same until their file refreshes (inference: the asset URL carries a version stamp, so a normal deploy refreshes it; not checked).
Walked: Rahul (portal-only) Notifications page: strip "Get notifications on this phone", Not now, Turn on, 63 px; Turn on opens the sheet "Get notifications on this phone?", Chrome's box does not open (permission stays "default"); scrim and Escape close it; Not now: strip becomes "Notifications on this phone are off | Turn on" (44 px), nothing in local or session storage, survives a reload; Ravi signed in on the same browser sees the full strip (no leak); Ritika (HR Manager) sees the "Phone notifications" card on Org Settings with the switch, the "Not shown: fewer than 5 people..." line and no last-good line. Throwaway key made in server memory only, never printed or written; the server was stopped, the service worker, storage and cache were cleared, the tab closed, the company switch put back to off.
**Not seen (cannot be pressed by automation):** Chrome's Allow box, a real subscription, a real push, the lock-screen line, the tap target, blocked states, iPhone, TalkBack, sign-out with a real subscription.

## What a human must still check (ESS portal on an Android phone, dev, made-up people only)

All cases start at `https://dev.alvoraa.co/hrms-employee` (the **ESS portal**, not Desk). Setup: the System Manager sets the dev key pair and the allowed push hosts first (ask the System Manager). Words are read from `portal.js` on this branch. The H1 to H12 cases in the round-1 report are unchanged and still stand; read them there. Added for round 2:

- **H13. Not now stays after a reload (ESS portal, Android Chrome, Anita).** Sign in as Anita. Left menu, **Notifications**. On the strip press **Not now**. You should see "Notifications on this phone are off" with **Turn on**. Reload the page. You should see the same line. It is a Fail if the full ask strip comes back. Now sign out, sign in as Kiran on the same phone, open **Notifications**: you should see the full strip "Get notifications on this phone". It is a Fail if Kiran sees "off". Why it matters: a shared phone must not carry one person's choice to the next person.
- **H14. Allow-list typo (Desk, System Manager).** Only with the System Manager, on dev: set the allowed hosts to a wrong name, send a notice, wait one check, then put it back. Expect: people lose their subscription (D-15). Do not do this on a real company. Put things back: set the hosts again and ask each person to press Turn on.
- **H15. A 20-minute stop in the day.** Stop the worker for 20 minutes at 11:00, file a leave request for a manager at 11:05, start the worker. The manager should get no push for that request (D-17). Her decision whether that is acceptable.

## Not run, and why

- **CI parts 2 to 6 and the payroll part (alvoraa_goals, Frappe HR payments):** not run. On this stack a part took more than an hour (CI says about 19 minutes), so six would take most of a working day. Part 1 was stopped at 209 classes. Instead I ran the 24 neighbour modules above. 27 other reachable modules in my list (`test_joiner_*`, `test_kra_*`, `test_leave_*`, `test_levels_177_*`, `test_loan_reminders_inbox_175`, `test_notices_076` (run on fresh201 instead), `test_punch_feed_alv440`, `test_register_notice_088`, `test_scale_flatness_044`, `test_slice_100_*`, `test_team_payload_045`, `test_usage`, `test_no_repeat_queries_044`, `test_leaver_report_089`) were not run on `test_site`.
- Browser half of the tray check; semgrep; ruff; real Chrome permission, subscription and push; iPhone; TalkBack; dev timing; migration rehearsal; restore and key-rotation drills; OPS-34 egress; the old `test_held_day_085` backfill-script failures (image, round 1).
- A note on the stack: with no worker running, every test run adds queued jobs. At about 600 the next run fails in set-up with "Too many queued background jobs", and a module that errors in set-up has not run. I emptied the queue between runs. Once, a file I had just edited showed `errors=58` in 3 seconds: that was my own typo (a function that does not exist, `frappe.defaults.clear_cache`), fixed the same hour, re-run: OK.

## Subtract pass

Removed from my own work: a duplicate test of the 15-minute edge; the throw-away "read rows counted" break that did nothing (redone properly). Added no framework or helper library. Left no stray file in the repo; scratch files are in the session scratch folder.

## Housekeeping

No push, no deploy command, no real key (keys in memory only; the browser key died with the server). Stack stopped at the end. Fixture people are the invented G066 ones; passwords I set on `fresh201` are local to that stack's volume. Remove the stack's volumes when the slice closes.
