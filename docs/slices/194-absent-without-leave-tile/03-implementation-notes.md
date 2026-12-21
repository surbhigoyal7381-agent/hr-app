---
slice: 194-absent-without-leave-tile
ticket: ALV-750
artifact: 03-implementation-notes (written as the build goes; finished at the end)
author: hrms-fullstack-engineer
worktree: /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile
branch: slice/194-absent-without-leave-tile, rebased on origin/dev 18691441
---

# 03 · Implementation notes

## A. The own local stack (written BEFORE running, as asked)

Local only. Own network, database, redis, sites volume. Test passwords only (`a194test`), nobody else's value read.
Modelled on `docker inspect a191-bench` (mounts and image only; I did not `docker exec` into any container that is not mine).

```
docker network create a194net            # if "no address pools left": add --subnet 172.31.194.0/24
docker run -d --name a194-db --network a194net -e MYSQL_ROOT_PASSWORD=a194test mariadb:10.8 \
  --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci --skip-character-set-client-handshake
docker run -d --name a194-redis --network a194net redis:alpine
docker volume create a194-sites
docker run -d --name a194-bench --network a194net -p 8194:8000 \
  -v a194-sites:/home/frappe/frappe-bench/sites \
  -v /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile/alvoraa_goals:/home/frappe/frappe-bench/apps/alvoraa_goals \
  -v /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile/alvoraa_portal:/home/frappe/frappe-bench/apps/alvoraa_portal \
  -v /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile/hrms:/home/frappe/frappe-bench/apps/hrms \
  ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf bash -lc "sleep infinity"
# inside a194-bench:
bench set-config -g db_host a194-db ; bench set-config -g redis_cache redis://a194-redis:6379 (and redis_queue, redis_socketio)
bench new-site test_site --mariadb-root-password a194test --admin-password admin \
  --install-app erpnext --install-app hrms --install-app alvoraa_portal --no-mariadb-socket
bench --site test_site set-config allow_tests true
```

What actually differed from the lines above (proven, I ran them): `docker network create --subnet 10.194.94.0/24 a194net` (the pools were used up); I removed and re-created my own half-made containers once; the MariaDB image is the one the stack on this branch pinned (10.8). The ALV-720 swap to 10.11 came in with the rebase and is not mine. A second site `ui194.localhost` (made-up people) was added for the screenshots and a third, `dtc194`, holds the Step 0 copy of real data (see section F). Nothing was run against any other stack, dev or production. Nothing was pushed.

Worktree `/Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile`, branch `slice/194-absent-without-leave-tile`, last commit `830e5e17`, built on origin/dev `18691441`. Two more ALV-720 commits (`5f3552c4`, `5744f4da`, CI and local bench to MariaDB 10.11) arrived on origin/dev after; I have not rebased onto them. They touch deploy and CI files only, none of mine.

## B. What I built (file by file)

Rung on the ladder: **new code on existing surfaces**, plus (Amendment 1, section L) one Custom Field on Company and one hook line. No new DocType, no patch, no scheduled job. Every cheaper rung was rejected in 00 section 6: nothing on Home or in Frappe HR lists "absent N days in a row with no leave"; configuration cannot express the day rules.

| File | What | Why this rung |
|---|---|---|
| `alvoraa_portal/absent_without_leave.py` (new) | One POST-only whitelisted function `absent_without_leave(which, start)` plus `lists_for` (shared) and `own_line`. Reads, never writes. `Cache-Control: no-store`. | New code; nothing existing computes it |
| `alvoraa_portal/data_review.py` | `_doubtful_days` takes `start` and `only_branches`; defaults unchanged. 1 production caller, 1 test caller. | Reuse the existing "doubtful branch day" rule instead of a copy |
| `alvoraa_portal/hr_api.py` | `get_employee_dashboard` returns one more key, `absent_line`; failure is logged and the key is None | Reuse the call Home already makes (no extra request for the own line) |
| `templates/includes/ess/parts/home.html` | two sections (card, own line) and the `Today` button | Live Home (D-1) |
| `public/js/ess/portal.js` | `aw*` block (+12.6 KB raw, +3.5 KB gzip), hooks in `loadHome`, `homeDashboard`, `loadPortalContext`, the click dispatcher | Live Home (D-1) |
| `public/css/ess/panels.css` | card rules, short phone hero at 768 px and below; tokens only | D-2 |
| 4 Python test files, 1 JS test, registry test edit, `portal_home_076_test.js` edit, `run_dom_tests.js` count | see section C | |

Note on a name: the argument is called `which`, not `list` (which hides a Python built-in). Security engineer to nod to the rename. The endpoint path and the registry row use the real name.

## C. Tests, and proof they can fail

All on my own `test_site` (own stack). Real counts below. 

| Run | Result |
|---|---|
| `test_absent_194_rules` | 19 run, 19 OK |
| `test_absent_194_access` | 13 run, 13 OK |
| `test_absent_194_own_line_and_budget` | 7 run, 7 OK |
| `test_frame_endpoint_registry_034` | 9 run, 9 OK (after I declared my calls; before it failed, as it should) |
| `test_portal_security_010` (the `ignore_permissions` ceilings) | 45 run, OK (5 more OK in the same file) |
| `test_browser_call_args_045` | 6 OK |
| `test_endpoint_guards_045` | 10 OK |
| `test_portal_call_paths` | 7 OK |
| `test_home_api_042` | 27 OK |
| `test_home_076` | 6 + 18 OK |
| `test_punch_feed_alv440` | 40 OK |
| `node alvoraa_portal/tests/portal_absent_194_test.js` | 63 passed, 0 failed |
| `node scripts/run_dom_tests.js` | 73 run, 0 not run. First full run: 3 failed (two order checks in `portal_home_076_test.js` that did not know my two new cards, one wait in my own test). All three fixed and re-run singly: 91/0 and 63/0. Full runner re-run, see section G |

Break-tests (the same rule as the brief: commit first, undo, watch the test fail, restore):
- Rule tests: 14 mutations of `absent_without_leave.py` (skip off days, joining/leaving, doubtful, held, punch, leave, request, no row, today, agency, window, seven, B-once, read-only). Each failed its own test. Two tests could NOT fail at first (the candidate narrowing hid the "present types" mutation; the order test sorted alphabetically anyway). I fixed the fixtures and both now fail.
- JS test: three mutations of `portal.js`. "403 shows an error card" failed 4 asserts; "no 10 s timer" failed 4; "always-complete answer" made the test crash (a TypeError, no summary line), which is a failure but not a clean assert.
- Access tests (run on my made-up site `ui194.localhost`, so they did not wait for the long suite): three mutations of `absent_without_leave.py`. "System Manager allowed" failed `test_cxo_gets_no_tile`; "team scope = anyone" failed 4 tests; "HR sees own row" failed `test_hr_own_row_hidden`. The file was restored from git after each.

## D. Acceptance criteria

I did not renumber the spec's list. The ones I can speak to from what I ran:

| Area | Status |
|---|---|
| Day rules (holiday, leave, request, punch, held, doubtful, joining/leaving, today) | Proven by the 19 rules tests and by Step 0 on real data (counts in F) |
| Scope: manager = direct reports; HR = permitted employees minus own row; CXO/System Manager/Administrator/Guest/leaver refused | Proven by the 13 access tests (403 path also in the JS test) |
| Own line and the Apply leave limit | Proven by the 7 own-line tests |
| POST only, no cache, no storage, names escaped | Proven (access tests; JS test greps the code and the DOM) |
| Phone 360/390 and desktop 1440 first screen | Measured, section E |
| AC-49 (no deploy, Dockerfile, pin, hooks.py, patches.txt, DocType JSON in the diff) | Proven: `git diff --name-only` against the merge base, filtered for those, returned nothing |
| AC-52 (Back after logout on a real phone) | NOT done. A real phone was not available. |
| 200 percent zoom | NOT checked |
| Hindi | Not shipped (D-4). English only |

## E. Measurements

Screens: real Home, iframes at 360 and 390 wide in a Chrome window (Chrome would not go below 786), and one at 1440, on `ui194.localhost` as a made-up manager with 4 people on list A and none on B. Screenshots were taken by the browser tool and are not kept in the repo.

| Item | Measured |
|---|---|
| Hero (phone) | 138 px tall, from 150 to 288 |
| Card, 390 wide, 3 rows shown | starts 312, ends 771 (459 px) |
| Pending card top, 390 / 360 | 787 / 798, so on an 844 px phone only its heading shows, and **its first row is below the fold** |
| Desktop 1440 | hero 190-350, card 374-701, two columns side by side, Pending at 717 |
| Calls on Home open | 5 `/api/method` calls, one of them mine |
| `portal.js` | 1,748,264 to 1,760,846 bytes raw (+12,582); 473,542 to 477,071 gzip (+3,529) |

**Deviation from the prototype, for her yes or no.** The prototype drew (manager, 1 person per list, 390 wide) the tile at 220-525 and the first Pending row at 594-655, above the fold. In the real page the tile starts at 312 (the live Home puts a top bar, greeting and a 138 px hero above it; the prototype had less above) and in my test case it is taller because it shows three rows. My estimate for the same 1 and 1 case is a tile of roughly 330 px and the first Pending row near 710, which is on a 844 px screen but cut off on a 760 px one. That is an estimate, not a measurement: I did not seed the 1 and 1 case. I moved "See all" onto the group line, which removed one wasted line. I did not shrink the hero any further because the spec fixes the 52 px button and the 44 px status row. If she wants Pending's first row above the fold at 390, the next lever is the hero padding or showing only two rows on a phone.

One thing I saw and did not chase: the Pending card on this sparse test site shows "Something went wrong at the office". `get_inbox` is not a function I changed. I did not check why. Not checked.

Tile call cost. Statements are counted with the tile's own counter.

| Case | Statements | Time |
|---|---|---|
| Nobody has 7 or more Absent rows | 1 | not timed separately |
| Test data, 3 vs 25 candidates | equal (the budget test) | n/a |
| Real DTC copy (286 candidates) manager scope, heaviest manager | 10 | median 0.41 s, p95 0.67 s |
| Real DTC copy, whole company ("HR-like" scope) | 12 | median about 1.47 s, p95 2.6 to 3.8 s |

The whole-company figure **misses the 500 ms budget** here. The machine was running about 8 stacks at the time, so it is inflated, but not by a factor of three, in my judgement (inferred, not proven). I did not build 1,000 people through the ORM; the 1,000 and 1,001 chunk edge is tested with a small cut, and the real copy gives 286 candidates. Where the time goes (warm, whole company): candidate query 0.07 s, Attendance read 0.3 s, check-ins 0.25 s, doubtful-day rule 0.45 to 0.6 s. I tried one throwaway composite index on `tabAttendance`: no clear gain, dropped again. Any new index needs a patch, which AC-49 forbids in this slice, so the decision is hers: (a) accept for HR on a large company, (b) a follow-up slice with a patch and an index, (c) cheaper reads (skip the doubtful-day rule unless a branch day is in play). I recommend (a) for now and measuring on dev with no other load.

## F. Step 0 on a copy of real DTC data (counts and shapes only; no name, id or date from it is in any repo file)

Her yes on 21 Dec 2026. Restored the 21 Dec dump into my own database inside `a194-db` as its own site; mail muted, scheduler paused, no worker, no migrate, no outgoing call. The dump and the restored database are still there for her to say when to delete. The 30-person sample for her own check is `/Users/mac/hrlocal-data/step0-194/sample-30.csv` (mode 600, names inside, never committed).

| Item | Result |
|---|---|
| People | 654 employee rows, 498 Active, 62,567 Attendance rows |
| Whole company | list A 77, list B 48 |
| Candidates (7 or more Absent rows) | 286 |
| Managers with someone on A / B | 10 of 13 / 6 of 13 |
| Listed with no manager | 2 on A, 0 on B |
| Most on one manager | A 23, B 16 |
| Absent rows of candidates, by what dropped them | counted 5,049; own holiday or weekly off 199; outside employment 11; punch 6; open fix request 2; leave application 1; doubtful branch day 1; held 0 |
| My own recount of the 30 | 0 of 30 differ. This checks the rules against the records. It does not apply the doubtful-day rule and it is not a check against real life: her hand check is still the real test |

The stop rule (0 people, or more than 3 of 30 wrong) was not triggered by my count.

**Two findings she should hear.**
1. **Correction (21 Dec 2026, her words: only Ambala has Monday off, every other day is a working day at DTC).** I first wrote that the lists were too long because 248 of 286 candidates have no weekly-off list. That was wrong. For everyone outside Ambala, Sunday Absent rows are real working days, so the count is right and no off lists are to be added. The counting rule is unchanged. Ambala: 64 Active, 61 have the Monday-off assignment (from 9 Nov), 3 have none. Checked read-only on my copy: **none of those 3 is on list A or list B**, so skipping their Mondays would drop nobody. (Mondays before 9 Nov count for all of Ambala; that is by the data and I did not change it.)
2. 26 listed people (23 on A, 3 on B) have no punch at all in 50 days and no leave application; 5 on A have no device id. They may be leavers not yet closed, unmapped devices, or real absentees. The tile will show them as absent without leave, which may be right.

## G. Static checks (run in a throwaway container of my image, worktree read-only)

check_api_paths (0 unresolved), check_app_integrity (1,654 checks), check_design_system, check_tag_balance (+ self-test), check_scope_traps (+ self-test), check_preview_flag, check_portal_assets_gate, check_brand_spelling, check_no_demo_passwords, check_min_app_version, check_email_template_overrides, check_portal_handlers.js, check_portal_trays.js --static, check_undefined_js.js, check_rating_bands.js: all OK. check_tracked_keys: failed in the container because a worktree's git folder is not mounted there; run on the host instead: OK, 4,477 files.

ruff 0.6.9 (the CI pin; the CI step is non-blocking): the whole repo reports 1,796 errors that predate this slice. In my new files: `absent_without_leave.py` 5 (import order, one `%` format), my 4 test files 8 (import order, `%` format, one lambda). `ruff format --check` would reformat 5 files of mine. I did not format them: the rest of the repo is not formatted to it either. Intentional trade-off.

## H. The seven dimensions, against the code I wrote

| Dimension | Verdict | Why (what I wrote) |
|---|---|---|
| Performance | neutral for most, **degrades for HR on a large company** | One POST per Home open for eligible people; 1 statement when nobody qualifies; 10 to 12 on real data; whole company p95 above 500 ms here |
| Security | improves the proposal's own bar | POST only; scope as a DB condition, not a UI hide; refuses System Manager, Administrator, Guest, leavers; declared `get_all`/`sql` bypasses in the registry test; names through `esc`; no-store |
| Reliability | neutral | An unreadable list shows an error card, never an all-clear; each list fails alone; own line failure returns None and logs title and traceback only; 10 s timer; single flight |
| Scalability | neutral | Candidates narrowed in the DB first, reads in chunks of 1,000; no loop of queries per person; not built at 1,000 through the ORM |
| Maintainability | neutral | One module; the day rule reused from `data_review`; the own line shares `lists_for` with the tile so they cannot disagree |
| Data integrity | neutral | Nothing stored, nothing cached, computed live from submitted rows; today never counts |
| Compliance / privacy | neutral | Names shown only to the caller's own scope; no personal data in logs; no storage in the browser; tap goes to the same record route approvals uses |

## I. Subtract pass

Looked for something to delete. Removed: nothing in this pass beyond what I dropped while building (the throwaway index; the scratch seed file I copied into the app folder for the screenshots, which I deleted and which never reached git). I considered deleting the own-line `can_apply` logic and kept it: the spec requires it.

## J. What else moved

- Rebased once onto origin/dev `18691441` (ALV-720: MariaDB 10.11 in `deploy/compose/*.yml` and a runbook). Not mine, not touched.
- Fetched again at the end: two more ALV-720 commits (`5f3552c4`, `5744f4da`). Not rebased in; they change CI and the local bench setup only. The coordinator should rebase before any push.
- I edited another slice's test file: two order checks in `alvoraa_portal/tests/portal_home_076_test.js`, to ignore my two new card ids. Slice 189 and 191 may touch the same lines.
- `scripts/run_dom_tests.js`: `EXPECTED_BROWSER_TESTS` is 73 with mine. Slice 191 also moves it to 73; whoever lands second sets 74 (OPS-23).

## K. Known gaps and what I would do with more time

| Gap | Label |
|---|---|
| Hindi not shipped | intentional trade-off (D-4) |
| Real-phone Back-after-logout (AC-52) not done; 200 percent zoom not checked | temporary debt: a person on a phone must do it |
| Whole-company HR time over 500 ms on this machine | acceptable simplification pending her choice (section E) |
| No 1 and 1 seeded phone measurement | temporary debt; the estimate is labelled |
| DTC data finding: 26 never-punched listed people | not a code gap; her call |
| Release order: ALV-720 first (OPS-21) | reminder |
| **Scope change after this build (21 Dec, her yes, counsel answered):** D-3 is reversed. A per-company setting, OFF by default, must gate the tile, the See-all sheet and the own line on the server, with a privacy-notice reminder and a who/when record; and the own line needs a route to tell HR a day is wrong. **Not built.** This build has no switch, so it must not go to dev or main as it stands. Waiting for the spec's acceptance criteria | open, not started on the coordinator's word |


## L. Amendment 1 (21 Dec 2026): the per-company tick and the wrong-day link

Built exactly as AC-62 to AC-71 in `02-functional-spec.md`. Worktree and branch as above, last code commit `9cdf377f`. The "no switch" lines earlier in this file (B, section I, K) are the first build; this section replaces them.

**What changed (files).** `absent_without_leave.py`: the `SWITCH` name `alvoraa_absence_follow_up_on`, the help text, `after_migrate` (one Custom Field plus its section, built inside the function), `_switch_on`, `_companies_on`, `guard_company_settings`, and the company cut in `_who` and `own_line`. `hooks.py`: one entry in the Company `validate` list and one `after_migrate` in each of the two lists (same place as the payslip entry). `portal.js`: the "A day wrong? Check your attendance" button and the one added sentence on the own line. Tests: new `test_absent_194_setting.py` (6), a company switch in `fixtures_194.py`, two lines in `test_absent_194_access.py`, one declared call in the registry test, and the JS test. Nothing else: no DocType, whitelisted function, JS file, log table, Custom DocPerm or Property Setter (AC-71, checked by `git diff --name-only`).

**The three things she asked me to settle on my own stack (proven on `test_site`, which holds ERPNext's Company as installed).**
1. Does Company keep change history? **Yes.** `track_changes` reads 1 with no Property Setter, so I added none. A real save of the tick as Administrator wrote a Version row with the field, old 0 and new 1, the user and the time (checked on `ui194.localhost`, and by `test_who_and_when_is_recorded`). A test run skips Version by default; the test turns that off for one save.
2. Can an HR Manager open and save Company? **Yes.** Company's own permissions give HR Manager read and write at permission level 0 (listed with `frappe.get_meta("Company").permissions`). The guard decides who may change this one field.
3. Does the day card offer "Marked Absent by Mistake" for an Absent day with no punches (AC-65)? **Yes, with one condition.** As a made-up employee on `ui194.localhost` I opened Home, tapped "A day wrong? Check your attendance", got my own December month, tapped an Absent day, and the card said "Nothing to do on this day. Something wrong? Tell HR". Tapping "Tell HR" opened the form whose reasons include "Marked Absent by Mistake". I pressed Cancel; no request was sent. **The condition:** the first time the day showed "This day cannot be fixed here: this day has no shift". My made-up Absent rows had no shift. Once the Attendance row carried a shift the form appeared. DTC's real Absent rows come from the daily process and I did not check that every one carries a shift. If some do not, the employee on that day sees the "no shift" sentence, not the form. Not checked on real data.
AC-66 (the employee window sentence with no button) was **not traced**; it is existing behaviour, no new code.

**Tests, with proof they fail.** Each new rule was removed in turn on my own site and its test went red: manager company cut removed (2 tests failed), HR company cut removed (1), own line ignoring the tick (1), guard never refusing (1). The help-text and Version tests assert exact values. JS: the link's month and the person's own record were each broken and the test failed (1 and 2 failures); the file was restored from git each time.

## M. Gate results after the amendment (own stack, `test_site`, one group at a time, real counts)

| Group | Result |
|---|---|
| test_absent_194_rules | 19 run, OK |
| test_absent_194_access | 13 run, OK |
| test_absent_194_own_line_and_budget | 7 run, OK |
| test_absent_194_setting (new) | 6 run, OK |
| test_frame_endpoint_registry_034 | 9 run, OK |
| test_install_hooks_parity | 4 run, OK |
| test_portal_security_010 (ceilings) | 45 run OK, and 5 more in the same file OK |
| test_browser_call_args_045 | 6 OK |
| test_endpoint_guards_045 | 10 OK |
| test_portal_call_paths | 7 OK |
| test_inbox_parts_042 (BUDGET 25) | 32 OK |
| test_approvals_099 (PAGE_BUDGET 65) | 26 run, **2 failed**: 66 against 65 and 31 against 30. **Not caused by this slice:** I put the base code (18691441) back for the five changed files, re-ran, and got the same two failures with the same numbers. Then restored my files from git. Cause not found; the budgets were not raised |
| test_home_076 | 6 OK, 18 OK |
| test_punch_feed_alv440 | 40 OK |
| test_leave_ledger_035, test_numbers_match_035 (6 and 7), test_payslips_payload_043 (13), test_home_holidays_035 (8) | all OK |
| test_scale_flatness_044 | 15 run, OK, 1 skipped |
| test_no_repeat_queries_044 | 11 OK |
| test_desk_tiles_alv480, test_portal_split_034 | 4 OK, 12 OK |
| test_payslip_sharing_alv592 | 13 OK, and 2 OK |
| test_held_day_085 | 6 errors, all "the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py": my container does not mount the repo's `scripts/` folder. Environment, not code. Not re-run at base |
| test_home_api_042 | 27 OK |
| `node scripts/run_dom_tests.js` | 73 run, 0 not run, 0 failed |
| `portal_absent_194_test.js` | 66 passed, 0 failed |
| Static checks (same list as section G) | all OK; check_tracked_keys OK on the host (4,479 files) |

**The full alvoraa_portal suite was NOT completed.** I started it, stopped it myself at 395 of about 601 test classes to follow the order to run one group at a time, and it had logged 48 failing lines (on an older commit of this branch, mixed with a competing run). I did not attribute them. The groups above are what I can stand behind. A full suite on a quiet machine is still owed (known cause of some failures in my container: a missing column `alv215_pay_class`, lock waits when two runs overlapped, and the missing `scripts/` folder).

## N. Measurements after the amendment

- Statements and time on my made-up site (cold first call, tiny data): manager call 13 statements, 60 ms; HR call 12, 36 ms. The tick adds one small read (the company names that are on). The own line for a company that is OFF: **1 statement** and returns None (AC-63). The own line, tick on, one person, cold: 52 statements (this includes Frappe loading its metadata the first time; I did not re-measure warm).
- 20 versus 1,000 people: the budget test shows the same count for 3 and 25 candidates; the real DTC copy before the amendment gave 12 statements for 286 candidates. **A 1,000-person group was not built.** The DTC copy could not be re-measured after the amendment: it has no tick column and I was told not to migrate it. Adding one read cannot change the shape (inferred, not measured on real data).
- First screen at 360 and 390 px and 1440 px: **not re-taken after the amendment**; the numbers in section E stand. The amendment adds one sentence and one button to the own line only (an own line makes the Home taller for people on a list, by about two lines on a 390 px screen: inferred, not measured).
- HR whole-company time on the real copy (median 1.47 s, p95 up to 3.8 s on a loaded machine) is unchanged and still above the 500 ms budget; the decision in section E stands.

## O. Prototype differences, and open items

- The prototype (v1) has no wrong-day button and no sentence on the own line; both come from the amendment. They are in the spec's A.4 wording. Her yes was given to the amendment.
- Open: (1) the full suite on a quiet machine; (2) the two approvals budget failures, which exist at base too; (3) real-phone Back-after-logout and 200 percent zoom; (4) AC-66 trace; (5) whether DTC's real Absent rows all carry a shift; (6) release note: every company reads OFF after the migrate, so DTC, Grace and PPJ lose nothing they had (this slice was never on production) but the tile appears only after someone ticks the box on Company; (7) the migrate must be rehearsed (I ran only `after_migrate` by hand on two own sites, not `bench migrate`); (8) slice 191 and ALV-753 arrived on origin/dev after my last rebase (`81186b6c`, `844dad0b`) and slice 191 also edits `EXPECTED_BROWSER_TESTS`: rebase before any push.
