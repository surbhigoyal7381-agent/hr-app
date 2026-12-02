# Release 2 test report (ALV-490 plus ALV-507 to 511)

Tested 30 Nov 2026 by the test engineer. Local only: no push, no deploy command. Risk tier 1.
**Code tested:** worktree `.claude/worktrees/alv-punchfix-r2`, branch `slice/alv-punchfix-r2`, engineer's head `a3ee2ebf` (level with `origin/dev` bb9918dc; origin/dev is now one commit ahead, touching `deploy/nginx.conf` only, not read here). **Stack:** `pfr2-bench` / `pfr2-db` / `pfr2-redis`, site `test_site`, schema from this branch (the bench mounts this worktree: checked with `docker inspect`). No hrlocal-* or other session's container was used. One module at a time.

## Verdict: FAIL (one P2 blocks release; fix is small)

**P2-1. The employee's Confirm block still shows 24-hour times in the 12-hour default.** `pfxConfirmBlock` (portal.js ~6884) prints the server's "HH:MM" raw. Drawn with the default setting: "Add a punch at 18:00", "and at 17:30", "Set aside your punch at 09:33", "You confirmed this at 14:20", "18:00 was sent.", "HR will not add 18:00", the Not-right box placeholder "I was back by 14:15, not 14:40", and `pfFit` refusals ("12:30 is not after 13:00"). This breaks AC-30/AC-32 ("every time in the portal follows the setting") and the instruction to check the Confirm text. The engineer's swept list (notes section 3) does not name this block. Six tests in `portal_punchfix_release2_qa_test.js` fail on it, each printing what was drawn. Fix: route `it.time`, `it.time_2`, `confirmed_at`, the typed time in `pfxNrLine`, the `pfFit` messages and the placeholder through `ptStr`. HR's card, the notice text, and the manager's confirm sheet are fine (below).

## What I ran (all by me, today)

| Run | Result |
|---|---|
| py `test_org_attendance_switches` | 33 run, 33 OK (47 s). The engineer's "not finished" was not reproduced. (A traceback after the OK came from my new test file appearing mid-run; harmless.) |
| py `test_punch_fix_release2_alv490` | 6 / 6 OK |
| py `test_punch_fix_simplify` | 41 / 41 OK |
| py `test_punch_fix_simplify_qa` | 20 / 20 OK |
| py `test_punch_fix_simplify_r2` | 4 / 4 OK |
| py `test_held_day_085` | 45 / 45 OK |
| py `test_held_team_086` | 33 / 33 OK on the second run. The first run was killed by SIGTERM (exit 143) after 8 tests, by my own background wrapper, not a test result; re-run alone |
| py `test_attendance_correction` | 148 run, 145 OK, **3 fail**: `test_a_holiday_pushes_the_boundary_further_back`, `test_a_holiday_in_the_range_pushes_the_reach_further_back`, `test_a_weekly_off_counts_the_same_way` (dates off by one day: filing-window holiday maths). The engineer reports the same 3 on clean origin/dev. **Not verified by me** (no clean stack built). They test `_refuse_outside_filing_window`, which release 2 did not touch (inference from the diff) |
| py `test_punch_fix_release2_qa` (new, mine) | 8 / 8 OK |
| `node scripts/run_dom_tests.js` | 35 files run, 0 not run, **1 failed** (my new QA file, P2-1). The other 34 pass |
| `check_app_integrity.py` | 1,083 checks OK (doctype-shadowing check skipped: no BENCH_APPS_PATH) |
| `check_design_system.py` / `check_undefined_js.js` / `check_portal_handlers.js` | all OK |

Not run: the full suite (VM is 7.75 GB), a real browser or phone, any real tenant. `test_punch_fix_087`, `_088c`, `register_notice_088` and `org_settings_allowlist_012` were not re-run by me (the engineer's counts for them are theirs, not mine).

## Coverage: release-2 ACs

| AC / issue | Proof | Result |
|---|---|---|
| AC-27 | py `test_ac27` (engineer); JS 4 checks | pass |
| AC-28 | py `test_ac28` x2 (engineer); JS ticking sends `alvoraa_time_24h` 1/0 | pass |
| AC-29 | py `test_ac29` (engineer): stored times unchanged | pass |
| AC-30, AC-31 | JS panel, strip, Home redraw (engineer). **QA: Confirm block, HR card** | panel pass; **Confirm block FAIL (P2-1)**; HR card pass |
| AC-32 | JS: no `toLocaleTimeString` in `public/js/ess`; helper in both modes | pass for the sites driven; **Confirm block not covered by the engineer's list: FAIL** |
| AC-33 | server sentences left 24-hour (code read, not asserted) | inference |
| AC-39 | py `test_ac39` (engineer). **QA: manager (non-HR) refused; log line holds neither the key nor the value; HR Manager succeeds and next read follows** | pass |
| AC-40 to AC-47 | `portal_held_team_086_test.js` (47 checks, engineer), in the DOM run | pass |
| AC-41 payload | same file: five keys, 12:05 AM = 00:05 etc. | pass |
| AC-48 | py `test_an_in_or_out_that_disagrees...` (086 module) | pass |
| AC-49 | JS (engineer): body keys and values. **QA py `test_ac49`: the request created has the report, Waiting, 18:30, OUT, no second time, "Raised by" stamp** | pass |
| AC-50 to AC-52 | the 33 tests of `test_held_team_086` | pass |
| ALV-507, 508, 509, 510 | JS release 2 file (engineer), in the DOM run | pass (drawn in jsdom only) |
| ALV-511 | py `test_alv511...` (engineer). **I broke it: removing `order_by="creation asc"` in-process makes it fail (`...01721 != ...01722`, the withdrawn request shows)**. JS race guard: engineer's break test, not repeated by me | pass |
| AC-53, AC-54 | deploy checks (OPS-4, OPS-8) | **not testable locally; human checklist** |

## Permission and SEC / PRIV tests (the point of this round)

All in `test_punch_fix_release2_qa.py`, called straight at the server functions, not through the screen.

| Control | Test | Result |
|---|---|---|
| SEC-1 manager sends only for direct reports | `test_sec1_a_manager_cannot_send_for_somebody_two_levels_down` (refusal "does not report directly", 0 requests; control: the real manager succeeds) | pass |
| Another manager / a stranger refused | `test_sec1_another_manager_and_a_stranger...` | pass |
| An employee cannot file for a colleague; `raise_correction` takes no employee name | `test_sec1_an_employee_cannot_send_for_a_colleague...` | pass |
| HR outside their own line refused (ALV-425) | `test_hr_filing_for_somebody_outside_their_own_line...` | pass |
| D-B: a manager cannot file two times, on the right door | `test_db_a_manager_cannot_file_two_times...` asserts the sentence "Only the employee can ask to add two times" | pass |
| SEC-4/SEC-18: who may change `alvoraa_time_24h`, refusal logged | engineer's `test_ac39` plus mine | pass |
| PRIV (log carries no key or value) | mine: the SEC-18 line has no key name and no value | pass |

**Defect found in an old test (P3).** The engineer's `test_a_manager_cannot_ask_for_two_times` (in `test_punch_fix_simplify.py`) takes the manager off the employee (`reports_to=None`) and accepts any refusal. On a day that is not held, the earlier "only the employee can send a punch fix for an ordinary day" refusal fires first, so the test never reaches D-B (inference from `punch_fix.py:520-547` and from my first attempt hitting that sentence). It would pass with D-B deleted. My D-B test above fixes this and is the one to trust.

## Break tests (each new test failed for the right reason, then restored)

Commit first (`dfbb000f`), then broken in-process (script on stdin, no repo file edited) for Python, and a one-line edit of `portal.js` restored with `git checkout -- portal.js` for JS.

| Test | How broken | Seen |
|---|---|---|
| `test_ac49...` | request field `alvoraa_missing_time` dropped | fails: `('None','OUT') != ('18:30','OUT')` |
| the three SEC-1 tests and the HR one | reporting-line check, `_subject` and the document permission switched off | each fails: "not raised" |
| `test_db_a_manager_cannot_file_two_times...` | D-B condition disabled | fails: sentence not found (a second guard, "would leave a scan missing", catches the call; two layers) |
| SEC-18 log test | refusal made silent | fails: no log line |
| HR Manager succeeds test | key removed from the allow-list | errors: PermissionError |
| JS HR card | `ptStr` removed from the asks line | fails: "raw found: 18:00" |
| JS payload (SEC-3) | `pfHH` shifted an hour | fails: body time wrong |
| JS Confirm-block checks | not broken: they already fail on the real code, printing the raw times | red for the right reason |
| Weak: JS "control: 24-hour says 18:00" | passes with or without the helper, because the block never uses it. It becomes a real control once P2-1 is fixed | note |
Dropped on the subtract pass: a bulk-row "extra key is ignored" test (086 already has it, and my break reached it only through a second guard).

## Fixtures

Synthetic people from the 085/086 suites (invented names, example.com logins). No real data. The 086 base case's `_wipe` removes only rows its own people created; my file adds none of its own except through that base. The new tests run on an empty `test_site` (no data from earlier runs needed).

## Not automated: human checklist

- A real browser and phone look at 12-hour times on Home, My attendance, HR's card, the Confirm block (after the fix) and the manager's list (cadence: once before release).
- ALV-507 (row highlight) and ALV-510 (scroll up): judged in jsdom only.
- Which of ALV-511's two causes Surbhi saw: not proven (engineer's note).
- Release checks AC-53/AC-54 (assets.json, `?v=`, rollback tag): at deploy time.
- Counsel's line on the manager's reason (D3): with counsel.
- HR must be told before release: every tenant that never set the switch flips from 24-hour to 12-hour on the day this ships.

## Other findings

- P3: the Not-right box placeholder is a fixed 24-hour example (part of P2-1).
- P4: `window.acKind` and `scripts/087_kind_table_check.js` kept unused (engineer's own note).
- Untested control: server sentences staying 24-hour (AC-33) is read from code, not asserted.

## Subtract pass

Removed one weak test (bulk extra key). Added: 8 Python tests, 9 JS checks, one runner line and the file count 34 to 35 in `run_dom_tests.js`.
