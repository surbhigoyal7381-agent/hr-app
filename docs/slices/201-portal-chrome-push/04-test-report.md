# Slice 201 (ALV-764) phone notifications: test report, ROUND 4

Tester: test engineer, independent of the build engineer. Risk tier 1. Round 4 = the user's seven decisions plus the second rebase.
Code under test: worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, build HEAD `712796ce`, on `origin/dev` `cacd4413` (ALV-770 came in). My test commits: `d00e20bc`, `d39b55be`. Nothing pushed, nothing deployed.
Stack `alv201-*`. Sites `fresh201` (all module runs) and `test_site` (CI part 1). Both carry THIS branch's schema (I ran `migrate` on both; the work_counts column is on neither). Older rounds: `04-test-report-rounds-1-3.md` (full text).

## VERDICT: PASS WITH KNOWN DEFECTS

No P0. No P1. All eight points are proven by a test I watched fail when the code was broken (point 8 is a pin of a known defect, see table). **One new P2 defect (D-25)** and one new P3 (D-26). The CI part status is at the bottom: not everything CI runs has run on this branch.

## Defects, worst first

| # | Sev | What | Failing / pinning test | Suggested fix |
|---|---|---|---|---|
| D-25 | **P2** | After the operator changes the key pair, a person whose phone address did not change keeps a row under the old key. `state` says it is theirs, so the strip says **"On"**. `subscribe` returns `ok` and does not refresh the key. The check skips the row for ever (counted as `skipped_key`, never deleted, by decision 6). **Nothing ever arrives and nothing tells the person.** Proven. Before round 4 the row was deleted and the page asked them to turn on again. | `test_web_push_201_qa_r4::QaRowsKeptNotDeleted::test_defect_d25_...` (pins today's behaviour; it fails once fixed, which I watched by simulating the fix) | In `subscribe`, when the same person sends the same address, set `key_id` to the current one (one line). Or `state` says `mine` only when the row's key is current. |
| D-26 | P3 | New rule "a skip before any send never stops the run" means each bad person writes **one Error Log row per check**, bounded only by how many bad people there are. Measured: 20 bad people, 1 check, **20 rows** (the run halt stayed empty). At one check about every 5 minutes, 07:00-21:00, one bad person = about 170 rows a day. | `..::QaSkipsBeforeAnySend::test_every_bad_person_writes_one_error_row_per_check_...` (a measurement that asserts 20 = 20) | Write one row per run (count the rest in the existing one-line log), or stop writing after `ERROR_STOP` rows. |
| D-27 | P4 | The engineer's "no work_counts column" assertion read Frappe's cached column list. With a real `work_counts` column present it still passed (I added the column by hand and ran it). Not a product defect. My test reads `information_schema` and fails with the column present. | `QaFigures::test_the_meta_the_columns_and_every_row_hold_no_work_counts` | none, test added |
| D-28 | P4 | Known and left (point 8): the employee's own Turn off draws "off" and says "Notifications are off for this phone." although the server call failed. Pinned in the DOM test. When I simulated a fix (let the failure through), the DOM runner **hung instead of failing**, so the pin may hang rather than go red when someone fixes it. | `portal_web_push_201_test.js`, two checks marked `KNOWN DEFECT` | Recommend the same "Could not turn off. Nothing changed." sentence here; when fixed, rewrite those two checks. |
| D-29 | P4 | A wrong host list or a rotated key makes every row "On" and silent (same family as D-25). The only signal is `skipped_host` / `skipped_key` in the one log line. | measured in the tests above | A human should watch those two numbers after any key or host change (see checklist). |
| ENV | P4 | Test runs leave 190 to 700 jobs in the stack's default queue; at 650 the next run fails with `QueueOverloaded` (I hit it). I emptied the stack's own queue between runs. CI builds fresh each run, so not a CI risk. | | none |

Nothing personal or real in any fixture, log or this report (made-up G066 people, throwaway key pair made in memory for tests; for the Chrome check a throwaway pair in `fresh201`'s config, removed afterwards, and a throwaway password, deleted).

## The eight points

| # | Point | Result | Evidence (all Ran it) |
|---|---|---|---|
| 1 | Work figures in Redis only | **Proven** | No field in the DocType (meta), no column on `fresh201`, `test_site` AND on a brand-new site `tmp201.localhost` (installed erpnext, hrms, alvoraa_portal from this branch; dropped afterwards). No figure in any row, the real log file or the Error Log (engineer's `r4` test, ran green). Key life ends at 21:00 **site time** on a zone that is not the server's (my test picks a zone whose hour is 8-19 now: it picked America/Los_Angeles; ttl 38834 s = seconds to 21:00 there). Key name is `<db_name>\|user:<login>:alvoraa_web_push_counts`: **site-scoped** (a second db name finds nothing) and **the login is in the key name** (decided). Break-tests: life forced to 24 h: 2 tests fail; a real `work_counts` column added: 1 test fails (and, as said, the old test did not). |
| 2 | Work dropped only across the night | **Proven** | 20 min, 2 h and 10 h daytime stop: a rise pushes (3 tests). 20:55 rise checked 20:58 pushes with TTL 120 s or less. First seen 21:01: no push, and none at 07:00:00, 07:05, 07:10 next day. A check at exactly 07:00:00 takes the figure and pushes nothing, the next rise pushes. Opt-in at 14:00: first check is the baseline, waiting work is not news, the next rise is. Redis flushed at noon: one rise lost, a notice row made after the flush still pushes. Break-tests: baseline always None: 6 fail; date test removed: 3 fail (the 07:00 pushes with TTL 7200). Other-time-zone day boundary: **inference** (every clock value comes from the one site-time function, which the zone test above proves). |
| 3 | Look-back 30 | **Proven** | 29 min late pushes, 31 does not. 29 rows made 06:31:30 to 06:59:30, six checks 07:00 to 07:29: **zero pushes**; the first row of the day (07:00:01) does push. The 6:31-6:59 rows are kept out by the "daytime" test on the row's own time, not by the 30 minutes. Break-tests: look-back 10: fails; look-back 60: 31-min test fails; **daytime test removed: the night test fails (it leaks)**. Pushed-twice across checks: engineer's `r4` test green. |
| 4 | Nothing deleted for host or key | **Proven** | Host not on list, misspelt list, `[""]`, another key id, bad port 99999: row kept, counted (`skipped_host` / `skipped_key`), `gone` 0, the good neighbour is still pushed. 404, 410 and a disabled login still delete. Leaver and sign-out deletes: the round-3 modules (`_qa_r3` 19) are green; I did not break them again. Break-tests: host delete put back: 4 fail; key delete put back: 1 fails. **New defect D-25 shown by a test.** |
| 5 | F1 file-log line only | **Proven** | On `tmp201.localhost` (developer_mode unset, log_level unset, `_dev_server` 0, like production): a failing endpoint wrote **one** line `ERROR web_push web_push: an endpoint failed: SecretBoom` to `sites/tmp201.localhost/logs/web_push.log`; 0 Error Log rows; none of the login, address or message in the file. Break-tests (engineer's `TestEndpointFailureLog`): logger silenced: fails. Error-Log-row-instead variant failed for the same missing-line reason, so the "no Error Log row" half rests on the engineer's `test_sec_m1` (green): **inference**. |
| 6 | F2/F3 skips and the stop | **Proven** | (a) 3 bad then 56 good and (b) 4 bad then 56 good, three runs each: every good person reached, no place kept (engineer's `r4`, green); mine: 6 faults before any send (deliver step), run goes on, 2 good pushed. (c) fault after the send for everyone: stops after the limit, `halt=error`, place kept. F3: 429 then a failed save: reason stays `rate_limited`. Break-tests: count every skip: (b) and my 6-fault test fail; halt-break removed: F3 fails; limit removed: (c) fails. See D-26 for the cost. |
| 7 | HR card sentences | **Proven (DOM and real Chrome)** | DOM: failed save of turn-on / turn-off read "Could not turn on. Nothing changed." / "Could not turn off. Nothing changed."; a 403 refusal shows the server's own sentence, both ways; Save works again. Real Chrome on the rebuilt assets: 500, dropped connection, 403 refusal, both directions: exactly those sentences. Break-tests: sentence blind to direction: 2 fail; server sentence ignored: 2 fail. |
| 8 | Own turn-off swallows a failure | **Confirmed, pinned (D-28)** | Two checks marked KNOWN DEFECT pass today. |

## Counts (every figure from a run I did, on `fresh201` unless said)

| Module | "Ran N tests" | Result |
|---|---|---|
| test_web_push_201 | 18 and 74 (two runners) | OK |
| _qa 36 and 9; _qa_r2 30; _qa_r3 19; _qa_writers 5; _qa_held 1 | | OK |
| _r4 (engineer) 12; **_qa_r4 (mine) 23** | | OK |
| test_notices_076 30; test_announcements_076 60; test_register_notice_088 82 | | OK |
| test_no_time_request_alv770 34; _qa 31; _qa4 17 | | OK |
| test_mark_left_speed_197 7; test_leavers_alv520 8; test_leaver_report_089 47 and _qa 10 | | OK |
| test_absent_197: real_request 3, footprint 4, note 5, call 26, access 4, budget 1, report 3; test_absent_194_access 14 | | OK |
| test_punch_fix_simplify 40; test_punch_fix_release2_alv490 8 | | OK |
| **test_held_day_085** | 52 | **6 fail, all the same: "the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py"**. Known local-only (the script is not in the stack; round 1 noted it). Not this slice. Not run in an environment that has the script. |
| DOM `portal_web_push_201_test.js` | 98 passed, 0 failed (87 before + 11 mine) | OK |
| **Full DOM runner** | **81 run, 0 not run, 0 failed.** The conflict resolution `EXPECTED_BROWSER_TESTS = 81` is right: 81 files run, and the comment keeps both ALV-770's and slice 201's entries. | OK |

Static checks, ran on the host: api paths 0, app integrity, design system, portal handlers, trays `--static` (38/38), undefined identifiers, rating bands, nginx conf, demo passwords (self-test and real), preview flag, tag balance, assets gate, min app version, brand spelling, email overrides, tracked keys (4595 files): all OK. `check_scope_traps.py`: **OK under the stack's python**; on the host's python 3.9 it fails only because it cannot parse a hrms f-string (environment, not code). `check_event_refusals.sh --self-test`: 4 of 5 on this Mac because the script uses GNU `date -d` (environment: **not run on Linux**). Not run: Semgrep, gitleaks, ruff, `check_event_refusals.sh` proper.

## Measured numbers

| Measure | Budget / claim | Measured (my runs) |
|---|---|---|
| One check, 50 opted-in people | engineer: 910 statements, 1.7-1.8 s | **910 statements warm (two runs), 1637 cold (first run); 2.1 s** (this Mac was busier than the engineer's, same statements) |
| Strip height at 360 wide (Chrome, a 360-px frame; the window cannot go below 606) | | ask strip **63 px**, quiet line **44 px** (frame width 358) |
| Error Log rows, 20 bad people, one check | | 20 (D-26) |

## Real Chrome (the stack's own server, current portal.js)

**Finding on the stack:** its `sites/assets/alvoraa_portal` was a stale copy (1.30 MB, built earlier; the branch's is 1.81 MB), and Chrome also held an old cached `portal.js` under the same `?v=`. I copied the branch's `public` folder into the stack's own volume (as root, inside the container; not `bench build`, not `docker cp`) and forced Chrome to reload. The first HR-card check ran on the OLD file and showed the wrong sentence, so I discarded it. All results above are on the confirmed current file (it contained "Could not turn off").
- Ritika (HR Manager of G066 Co), Rahul (employee), made-up people, throwaway login, throwaway key pair, set only in `fresh201`'s config, removed afterwards.
- Strip, Not now, reload: strip said "Get notifications on this phone / Not now / Turn on" (63 px). After Not now: "Notifications on this phone are off / Turn on" (44 px). **After a full reload it stayed "off", and nothing was written to the browser's storage** (kept on the server).
- HR card ("Phone notifications"): drawn, 342 px, **no "last good send" line**.
- Not done in Chrome: a real Chrome permission box, a real subscription and a real push (no real key pair by your rule); iPhone; TalkBack.
- Put back: portal tab closed, server stopped, config keys removed, the Qa/Qb logins removed (60 had been left on `fresh201`), world fixtures torn down, `tmp201.localhost` dropped.

## Subtract pass
My `_qa_r4` file: removed from my first draft a helper and two dead lines. Kept 23 tests, each of which I broke once. Nothing else to remove.

## CI: what has and has not run on this branch
- **CI Python part 1 (of 6, 115 test modules, `scripts/ci_test_part.py --part 1 --parts 6` on `test_site`): started, NOT finished.** I stopped it after about 40 minutes: 132 tests had passed, 0 failed, and it had only reached the 14th module (`test_acting_for_report_191`, alphabetical). So **part 1 has not run to the end.**
- **CI Python parts 2, 3, 4, 5, 6 and the payroll part (and the alvoraa_goals step): never run on this branch, in any round.** Only the modules named above ran (about 50 modules, picked by what this slice and the rebase touch).
- Not run: Semgrep, gitleaks, ruff, the browser half of the tray check, `check_event_refusals.sh` on Linux.
- Recommendation: let CI run all parts once (after the user says push to dev) and read all seven results; the 6 `test_held_day_085` failures will show there only if the backfill script is missing in CI too (not expected).

## Human phone checklist (updated; Desk or ESS named on every case)

All cases are on the **ESS portal** (`https://dev.alvoraa.co/hrms-employee`), on a real Android phone in Chrome, **unless it says Desk**. Needs: the Company switch on for the tester's company and a real key pair on the dev site; ask the System Manager. Setup for HR cases: someone with HR Manager role. Order matters: do C1 to C4 first.
- **C1. Turn on (ESS, employee).** Sign in. Bottom bar, **Home**, tap the bell (top bar). On the page "Notifications" you should see the strip "Get notifications on this phone" with **Not now** and **Turn on**. Tap **Turn on**, then **Continue**, then **Allow** in Chrome's box. You should see "On for this phone, for <your first name>". It is a Fail if Chrome's box appears before you tap **Continue**.
- **C2. Not now (ESS, same person, needs C1 not done, or tap Turn off first).** Strip, tap **Not now**. You should see "Notifications on this phone are off" and **Turn on**. Close the portal, open it again, bell. It is a Fail if the strip asks again.
- **C3. Work arrives in the daytime (needs C1; ESS manager and employee).** As the employee, file a leave request at 11:00. The manager's phone should buzz within about 10 minutes with a message that shows no names, no amounts, no reason. Wait **an hour**, file a second one: the manager gets a second buzz (a daytime stop no longer hides new work). Fail if no second buzz.
- **C4. Night (ESS).** After 21:00 file a request. Nothing should arrive that night or at 07:00 the next morning for work that came in at night. A new request made after 07:00 does buzz.
- **C5. HR card (ESS, HR Manager).** Open the page titled **Organisation Settings** (menu name not checked: ask the System Manager where it sits), scroll to "Phone notifications". There must be **no "last good send" line**. Switch the tick off, tap **Save**. You should see "Saved. Phones stop showing notifications now...". Switch it on, **Save**: "Saved. People can now choose to turn this on."
- **C6. Failed save (ESS, HR Manager).** On the card, turn airplane mode on, tap **Save**. You should see **"Could not turn on. Nothing changed."** when you were turning it on, **"Could not turn off. Nothing changed."** when turning it off. Fail if the words are "Something went wrong at the office." or if the other direction is named. Airplane mode off afterwards.
- **C7. Own Turn off with no signal (ESS, employee; known defect D-28).** Strip says On. Airplane mode on, tap **Turn off**. Today the strip says "off" although it did not reach the office. Record what you see; this is the known defect, not a new one.
- **C8. After a key change (needs the System Manager; D-25).** Someone who was On before a key change: open Notifications. Today the strip says "On" and nothing arrives. Expected after the fix: asks to turn on again.
- **C9. Whole-site check (Desk, System Manager, monthly).** After any key or host-list change, read `web_push.log` on the server for `skipped_host=` and `skipped_key=`: both must be 0.

Not automated and so a human job: the real push reaching a locked phone, Chrome's permission box, iPhone, TalkBack, a Redis restart in the middle of a day, backups of Redis (not checked; the figures are meant never to be in a backup).
