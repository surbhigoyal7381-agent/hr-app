# ALV-782 test report: the full CI test set, run on the Mac (25 Dec 2026)

Branch `slice/alv-782-narrow-cache-clear`, HEAD `58c234c3`, base `origin/dev` `f8ad2925`.
Local stack `a194-bench` only. Nothing was pushed. Dev and production were not touched. No code or test was changed.

## Verdict: Pass with known defects (two weak tests, neither caused by this branch)

The full run showed 19 failures. Both files that held them passed when run again on the same branch code, and the cause of each is known (below).

## Python tests (CI order, CI's runner, empty site)

| Group | Test files | Run | Passed | Failed | Errors | Skipped |
|---|---|---|---|---|---|---|
| Portal part 1 | 116 | 2380 | 2364 | 0 | 0 | 16 |
| Portal part 2 | 74 | 1575 | 1565 | 0 | 0 | 10 |
| Portal part 3 | 24 | 609 | 589 | **18** | 0 | 2 |
| Portal part 4 | 119 | 2346 | 2331 | **1** | 0 | 14 |
| Portal part 5 | 19 | 680 | 680 | 0 | 0 | 0 |
| Portal part 6 | 81 | 1563 | 1549 | 0 | 0 | 14 |
| alvoraa_goals | - | 50 | 48 | 0 | 0 | 2 |
| Frappe HR payment and payroll (6 doctypes) | - | 67 | 67 | 0 | 0 | 0 |

Portal total: 433 files, 9,153 tests.

The tests of this change passed inside the full run: `test_employee_cache_782` 14, `test_employee_save_speed_724` 6,
`test_mark_left_speed_197` 7, `test_web_push_201` 92.
Modules that errored or did not start on the older `ui194` site (implementation notes) passed here on an empty site.

## The failures

| Failures | Cause | Caused by this branch? | Proof |
|---|---|---|---|
| 18 in `test_joiner_http_182_qa` (part 3) | The file has `SITE = "test_site"` written into it. My site was `ci782.localhost`, so the requests went to another site and sign-in was refused. CI uses `test_site`, so CI does not see this. | No | Run again with `SITE` set to my site: 25 of 25 passed. |
| 1 in `test_kra_scoring_178_review.TestReview.test_who_may_open_the_goal_score` (part 4) | The test reads the current `security.log` from a saved position. The log file is capped at 100 KB and rolled over at the moment of the test. | No | The two expected lines (10:32:36) are the first two lines of `logs/security.log.20`, so they were written and the test looked past them. The file run alone: 35 of 35 passed. |

The A/B run with `origin/dev`'s `employee.py` was **not** run: no failure remained on the branch code to compare.
Both reruns were of the failing file alone, not of the whole part.

**Owner and level.** The log test is P3: it can also fail in CI, by chance, depending on how full the log is.
The fix is test-only (read the rolled-over file too, or capture the logger in memory). The fixed site name is P4
(use `frappe.local.site`). Neither is made or committed. Owner: `hrms-fullstack-engineer` or a later test ticket.

## Other CI jobs

| Check | Result |
|---|---|
| Lint job script checks (API paths, app integrity, design, portal buttons, trays, undefined names, rating bands, nginx, passwords, preview flag, tag balance, assets gate, app version, brand spelling, email overrides, scope traps, event alert) | All pass. Two failed only because of the Mac's old Python 3.9 and BSD `date`; both pass inside the bench. |
| Portal DOM tests (jsdom) | 82 run, 0 not run, 0 failed |
| Key guard: tracked key files | Pass |
| Version pins, the two Frappe patches, app integrity with a bench, email upstream shape | Pass |
| Frontend build (PWA and roster), built in a throwaway copy in the bench | Both pass |

## Not run

- gitleaks secret scan, Semgrep and ruff: not installed on this machine. Semgrep and ruff do not block CI. gitleaks does.

## How this differs from CI

- MariaDB 10.8.8 here, 10.11.20 in CI.
- Each part started from a restored copy of one empty installed site, not from a new install.
- The portal test script used my site name instead of `test_site` (a copy of `scripts/ci_test_part.py` with only the name changed).
- Parts 2 to 6, goals and payroll ran with the database set to flush less often, for speed. Set back afterwards.

## Something that went wrong during the run

I first ran three parts at once. The `a194-db` database ran out of memory and was stopped by Docker (about 07:23 UTC).
Those three results were thrown away and the parts were run again one at a time. I restarted `a194-db`; its log shows
a normal recovery, rolling back the unfinished test transactions. `dtc194` was not being written to and was not opened
or checked afterwards. No other container stopped. Lesson: one test run at a time on this machine.

## Clean-up

Dropped `ci782`, `ci782b`, `ci782c` and `hrms782`, emptied the Redis databases 7 to 12 that they used, and put the
database setting back. `ui194.localhost` and `bench serve --port 8000` were left running. The test runs rolled over the
bench's shared log files.
