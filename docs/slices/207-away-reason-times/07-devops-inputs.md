# Slice 207 (ALV-789) - DevOps inputs

**Sections 1 to 4 were not written for this slice at their stages.** Below are a short look back at the strategy actually used (section 4) and the release readiness (section 5). I advise only. Nothing was pushed, deployed or run on a server, and no container was started.

Read on 24 Dec 2026: worktree `.claude/worktrees/alv-789-away-reason-times`, head `ba4c8f16`; `origin/dev` `f8ad2925`; `origin/main` `fcd213bc`; merge base `e272696d`.

## Section 5 - Release readiness (24 Dec 2026)

### Verdict: ready with conditions

**Do this before dev: rebase. There is one conflict, and the branch has not been tested on today's `dev`.**

### What happens, with one example

Meera has a day marked Absent with no scans. She picks On Duty.

| | Today | After |
|---|---|---|
| 1. She fills the form | No time boxes | Two boxes, both required, and a written reason |
| 2. HR approves | Day is Present with no hours | Two punches written, day Present with hours |
| If her tab was open during the deploy | - | The server refuses and points to boxes her old page does not have. A reload fixes it |

| Who | Change |
|---|---|
| Employee | Must type both times on such a day |
| Manager | Can type both times for a direct report |
| HR | Sees the times on the card; on Desk must enter them too |
| Frappe HR's own app (`hrms/frontend`) | Has no time fields, so On Duty on such a day is refused there (read, not run) |

### What the change adds to run (read from the diff)

| Item | Result |
|---|---|
| DocType, field, patch, fixture, hook, setting, scheduled job, container, dependency | **None** (proven: no `.json`, `hooks.py`, `patches.txt`, `deploy/` or `.github/` file in the diff) |
| `bench migrate` | Not needed for this slice. The automatic deploy runs it on every site anyway, with backup and maintenance mode |
| `bench build` | The image build must carry the new `portal.js`. No hand step on a server. The page adds `?v=<build version>`, so browsers fetch the new file |
| Page weight | `portal.js` +7.9 KB raw, +2.4 KB with `gzip -9` (measured on this machine) |
| Server and form | Same image. Never ship one without the other |

### Cost

Filing **30** queries, approving **95** (test report, round 1, `ci_site`; not re-measured after the fix round). The same two times through the older Add missing time door cost 32 and 95. One day, one person, so it does not grow with headcount (inferred from the code). `nfr-budget.md` sets no query figure for this path. Its API budget is p95 500 ms or less, and **wall-clock time was not measured**.

### CI

- `ci.yml` runs six parts of `alvoraa_portal` through `scripts/ci_test_part.py`, plus a payroll part; DOM tests run in the Lint job.
- Both new Python files (19 and 34 tests) are picked up with no edit: a file missing from the timings counts as the median, 7.5 s. Both new DOM files are listed in `scripts/run_dom_tests.js`.
- **The round 1 red is fixed in the code** (proven by reading): `ProofCase.setUp` and the shift 346 `setUp` file as a request that predates the rule; `LevelCase` and `Spike` build on `ProofCase`. The tester ran shift 346 (5) and the six levels files (146) green. I ran no tests.
- Time (measured, last green `dev` run, `f8ad2925`): 49 minutes in all; slowest part 48 min 51 s; parts 1 and 4 took 45 min 45 s and 35 min 5 s. Expect **50 to 60 minutes** (estimate: the new files add a few minutes, most likely to part 1, inferred from a sorted file list). Limit is 120.
- A push to a `ci/...` branch starts **nothing** by itself (CI and Build Image listen to `dev`, `test`, `main`). CI has to be started by hand.

### Other work in flight

| What | Overlap |
|---|---|
| On `dev` since the branch point (5 commits: ALV-791, ALV-802, ALV-720) | `portal.js` merges by itself. `scripts/run_dom_tests.js` **conflicts**: keep all three test entries and set `EXPECTED_BROWSER_TESTS` to **84** (`git merge-tree`). No change to `punch_fix.py` or `attendance_correction.py` |
| Local branches not on `dev`, committed in the last 48 h | `slice/205-leaver-hr-access` (`attendance_correction.py`, `portal.js`, DOM runner); `slice/206-company-scope-gaps` and `slice/209-hr-makes-joiner-employee` (`portal.js`, DOM runner). Whoever lands second fixes the count |
| A dev deploy | Run 51624824862 was **still in its Deploy step** at 17:10 UTC on 24 Dec. Let it finish before any push to `dev` |

### Tenants

- The four reasons are on every site that has run our migrate (`install_reasons` adds Field Work and Training). Nothing to switch on per company.
- **One setting now reaches further:** a timed On Duty request uses the missing-time proof setting. A company with that on will ask for a file where it did not before.
- A manager's timed request needs no employee Confirm (`manager_adds`). One HR files on Desk still does, where the company's Confirm switch is on.
- Which sites and companies use these reasons or have that proof setting on: **not checked** (production not queried).

### Rollout - every command is FOR THE OWNER TO APPROVE

```bash
cd /Users/mac/hr-app/.claude/worktrees/alv-789-away-reason-times
# 1. local: rebase, fix the one conflict, run the DOM tests
git fetch origin dev && git rebase origin/dev
node scripts/run_dom_tests.js          # expect 84 files, 0 failed
# 2. tests only: no image, no deploy
git push origin HEAD:refs/heads/ci/alv-789-away-reason-times
gh workflow run CI --ref ci/alv-789-away-reason-times
# 3. dev, only when green and no deploy is running: the way into dev is CLAUDE.md section 1
git push origin HEAD:dev
# 4. production, on her word only, after testing on dev: the usual release merge of dev into main
```

**A release to `main` carries everything on `dev` that `main` lacks (60 files today), not only this slice.** Plan its checks for all of it. GitHub shows `required_reviewers` on the `production` environment (read today).

### Checks after each deploy (owner approves; all read-only)

1. Deploy run green, and its "Image" line shows the new `dev-<sha>` (or `prod-<sha>`). Match by time and job name, not the run's SHA.
2. All app containers in that stack show that tag.
3. `curl -s https://dev.alvoraa.co/assets/alvoraa_portal/js/ess/portal.js | grep -c ac-at-says` gives 1 or more.
4. Workers step green.
5. Manual tests M1, M3, M5 and M8 from `04-test-report.md`, on a real phone for M1 to M5.
6. Production: the same 1 to 4 with `prod-<sha>`; no test requests on a customer tenant.

### What to watch (first week)

HR approvals that fail with "The day did not come out as the review card showed"; Error Log entries naming Attendance Request; people reporting "This day has no punches" with no boxes (stale tab, or Frappe HR's app).

### Rollback

A code-only revert is safe (inferred from reading `origin/dev`'s `punch_fix.py`; not run): redeploy the previous tag with migrations off.

```bash
# dev - read the tag dev runs BEFORE pushing (expected dev-f8ad292 once run 51624824862 finishes)
gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<previous dev tag> -f image_package=alvoraa-app -f run_migrations=false
# production - expected previous tag prod-fcd213b (Build Image green for fcd213b)
gh workflow run Deploy --ref main -f environment=production -f image_tag=<previous prod tag> -f image_package=alvoraa-app -f run_migrations=false
```

This holds for production only if nothing else in that release needs a schema rollback.

Requests filed with times while the new build was live:

| State | After the revert |
|---|---|
| Approved | Punches and hours stay. Nothing recomputes them |
| Waiting, from the person, a manager or HR | Still approvable from the card; punches are written. The old code checks who may send two times only when the request is new or the second time changes |
| Waiting, Work From Home | **Approves as "Present", not "Work From Home"**. Decide these before reverting, or fix the label after |
| The new refusals | Gone: no-time On Duty on an empty day can be filed again |

To find them: Desk, Attendance Request list, Reason is one of the four, Missing Punch Time is set.

A dev deploy took 23 min 42 s (run 51624650109). A rollback with migrations off should be shorter, but **its time is not measured** and may miss the 15-minute rollback budget. This is how the pipeline works today, not something this slice adds.

### Items

| ID | Level | Recommendation | Why | Cost of ignoring it | Advice | Decision |
|---|---|---|---|---|---|---|
| OPS-1 | P1 | Rebase onto `origin/dev`, set the DOM count to 84, run the DOM tests | One conflict; merged code untested | Cannot fast-forward; red Lint | Recommend | |
| OPS-2 | P1 | Run full CI on `ci/alv-789-away-reason-times` before `dev` | The whole app suite was never run for this slice. New files also move where the six parts are cut, which can surface order-dependent failures (the tester saw leftover drafts break one `test_punch_fix_087` test) | A red `dev` | Recommend | |
| OPS-3 | P2 | Read the previous image tag before each deploy and write it in the release note | It is the rollback | Guessing under pressure | Recommend | |
| OPS-4 | P2 | Tell HR: reload the page after the release; times are entered on the Alvora portal, not Frappe HR's app | Stale tabs and the other app get a refusal | Support calls | Recommend | |
| OPS-5 | P2 | Before production, read which companies have the missing-time proof setting on | They start asking for a file on On Duty | Surprised staff | Recommend | |
| OPS-6 | P3 | Later, add the two new files to `scripts/ci_test_timings.json` from a CI log | They count as 7.5 s each | Uneven CI parts | Consider | |

Subtract pass: I left out a feature switch, a monitoring script and a data query. None is needed to meet the requirement.

### Not checked

Real phone and browser; production and dev data or settings; tenant Server Scripts on Attendance Request; the merged `portal.js` in any test; rollback by running it; wall-clock time; the server's container tags; counsel's view on self-typed working time.
