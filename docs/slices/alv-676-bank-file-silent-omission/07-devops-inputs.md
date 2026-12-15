# ALV-676 - DevOps inputs

Author: hrms-devops-engineer. Advice only. Every Decision cell is blank for the user.

## Section 0 - what is missing (written 2026-12-15)

**§1 Brief, §2 Design, §3 Requirements and §4 Strategy were never written for this change.** Only §5 is here. What matters from those stages is folded into §5 below. Nothing in them changes the rollout: no new app, no new container, no new queue, no new file or public page.

What I read (all in worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`):
- The diff `5fd8ce43e`, `e4fa66b91`, `13bd97ce2`, `1ca0c816e` (bank_remittance.py and .json). Fact.
- `.github/workflows/deploy.yml` and `build-image.yml`. Fact.
- `frappe/modules/import_file.py` and `core/doctype/report/report.py` inside container `hrlocal-bench` (frappe 16.33.1, local, not the production image). Fact.
- I did **not** read dev or production. I did not run a migrate, copy, push or deploy. Production is unknown to me.

## Section 1 - 2026-12-15 - §5 Release readiness

### 1.1 Answer first

**Verdict: no blocker for dev. Four things to know before you say go.**

1. **The migrate is already in the pipeline.** Every automatic push to `dev` or `main` sets `migrate=true` (deploy.yml line 159) and runs `bench --site all migrate` (line 570). You do not add a step. You only must not use the manual "Run workflow" route with `run_migrations` off. Fact.
2. **The "site field" is `prepared_report` on the Report `Bank Remittance`**, one tick-box per site. See 1.2.
3. **The branch is not on the tip of dev any more.** After `git fetch` today it is ahead 5, behind 36 of `origin/dev`. It needs another rebase before a fast-forward push. Fact (`git status -sb`).
4. **A main push ships far more than ALV-676.** `origin/main..origin/dev` is 160 commits (fetch of `main` printed an error once, so recount before relying on it). This change reaches production only inside that bigger release.

### 1.2 The migrate and the site field, spelled out (your question 1)

What the change does to the Report record:
- `bank_remittance.json` gains `"disable_prepared_report_automation": 1`.
- Why: Frappe starts a 15-second timer on each script-report run. If one run takes longer, it sets `prepared_report = 1` on that Report for good (`report.py` line 192 starts the timer only when `prepared_report` is 0 **and** the new flag is 0). Once `prepared_report = 1`, the report page does not draw the new message at all. So one slow run on a 494-person payroll would silently bring back the exact silence this change removes.

What the migrate does:
- On `bench migrate`, Frappe re-reads each standard report's JSON when the file's hash changes, and copies its values into the Report record, **except** three fields it never overwrites: `disabled`, `prepared_report`, `add_total_row` (`import_file.py` line 28-30, read in `hrlocal-bench`). Fact.
- So the migrate **does** set `disable_prepared_report_automation = 1` on every site. Without a migrate the flag never lands. Fact for the ignore list; inference for the hash-triggered re-import (standard Frappe behaviour, not tested here).
- The migrate does **not** create tables, run patches or touch data. It is the same `migrate --site all` every deploy already runs. Nothing extra is added.

The site field:
- `prepared_report` is never overwritten by a migrate. If the 15-second timer has **ever** fired on a site, that site keeps `prepared_report = 1` and the warning stays hidden there, even after the flag lands.
- **Local reading (my only reading):** site `ppj.localhost` in `hrlocal-bench`, before this change: `prepared_report = 0`, flag `= 0`. Measured 2026-12-15. That site is a demo and says nothing about production.
- **Dev and every production tenant: I could not check that.** The commit author was also refused SSH. Fact for the author's note, taken from the commit message.
- Risk is highest on **DTC**: its December run (494 people) is the first real payroll the report will run, and your impact analysis says DTC has had no Salary Slips before. The timer probably has not fired there. "Probably" is not a reading, so read it (command in 1.5).

### 1.3 Migration dry run (your question 3)

**Not needed beyond what dev already is. Recommend skipping `REHEARSAL.md`.** Reasons: no schema change, no patch, no new data, one JSON flag on a standard report, and dev runs the same `migrate --site all` first. A rehearsal restoring a production dump costs hours and tests nothing this change adds. Rung on the ladder: dev deploy is the dry run.

If you want one extra check cheaply: on your own slice stack (not the shared `hrlocal-bench`, which mounts stale code), run `bench --site <site> migrate` once and read the two fields back. **For the user to approve**; I have not run it.

### 1.4 Rollout - every command is FOR THE USER TO APPROVE. I ran none of them.

**Timing.** Recommend deploying to dev now and to production **before** DTC's December payroll run, and not in the month-end window (roughly 28 Dec to 5 Jan, an estimate). A deploy restarts the app and nginx for about 7 minutes of wait plus restarts (lesson 22: 6 min 54 s dev, 7 min 09 s production, from run logs of 22 Sep).

**Step A - local (no push).** Already done: full suite, 7,411 tests, 1 failure (ALV-694, unrelated). Not re-run.

**Step B - bring the branch onto the tip of dev.** For the user to approve:
```
cd /Users/mac/hr-app/.claude/worktrees/slice-104
git fetch origin dev
git rebase origin/dev
git log --oneline origin/dev..HEAD      # expect exactly the 4 ALV-676 commits + the ALV-664 doc commit
git diff --stat origin/dev...HEAD       # expect the same 5 files
```
Say aloud which of the 36 incoming commits touch payroll or the deploy workflow (CLAUDE.md §1).

**Step C - push to dev. Only when you say "push to dev".** For the user to approve:
```
git push origin HEAD:dev
```
Do not push the branch name `slice/104-held-days-month-end` (misleading). Wait for CI, then Build Image, then Deploy; do not push again meanwhile (a new push cancels the running one).

**CI note (your question on the red test).** Deploy fires on **Build Image** finishing, not on `ci.yml` (deploy.yml `workflow_run: ["Build Image"]`; build-image.yml has no needs on CI). Fact. So the one red test (ALV-694) **will not stop the dev deploy**, and it will not protect you either. Recommend writing "1 red = ALV-694, known" on the push note so nobody reads it as new. It will be red on main as well.

**Step D - production. Only when you say "push to main".** There is no approval prompt (lesson 18; I did not re-check the environment rules today, so confirm in GitHub: Settings, Environments, production). The human starting the push is the only gate. Recommend a fast-forward of `main` to the tested `dev` SHA at your night window, after you have tested on dev. Command shape, for the user to approve, with `<SHA>` the dev commit you tested:
```
git fetch origin
git push origin <SHA>:main
```
Before it, record the rollback tag: `docker inspect compose-backend-1 --format '{{.Config.Image}}'` (runbook section 4).

### 1.5 Checks after each deploy (your question 4). Read-only, for the user to approve.

Replace `DEVSTACK` with the dev project (`devstack-backend-1`) or production (`compose-backend-1`). Capture stderr too (`2>&1`), because `bench execute` hides real errors (lesson 8).

| # | Check | Command | Expect |
|---|---|---|---|
| 1 | Pin file | `cat .image.dev.env` (dev) / `.image.env` (prod) | the new `dev-<sha>` / `prod-<sha>` |
| 2 | Container | `docker ps --format '{{.Names}} {{.Image}}'` | every app container same tag. Also `docker top` on workers; never `docker ps` alone (lesson 15) |
| 3 | File landed | `docker exec DEVSTACK grep -c disable_prepared_report_automation /home/frappe/frappe-bench/apps/hrms/hrms/payroll/report/bank_remittance/bank_remittance.json` | `1` |
| 4 | Database, per site | `docker exec DEVSTACK bench --site <site> execute frappe.db.get_value --args '["Report","Bank Remittance",["prepared_report","disable_prepared_report_automation"]]' 2>&1` | `[0, 1]` |
| 5 | Warning shows | open the report in the browser for one company with a payroll entry | message box appears if anyone is left out |

Sites: dev `dev.alvoraa.co`; production `dtc.alvoraa.co`, `grace.alvoraa.co`, `alvoraa.co` (names taken from the commit message; confirm against the container's site list).

- **If check 4 prints `[1, 1]` on any site:** the warning is hidden there. Fix, for the user to approve, per site: `bench --site <site> execute frappe.db.set_value --args '["Report","Bank Remittance","prepared_report",0]'`, then `frappe.db.commit` is needed, so prefer the Desk: Report list, Bank Remittance, untick Prepared Report, save, then re-run check 4 and **say the value you read**.
- **Quick test that the report is right for a real company (your question 4, second half).** Pick one Payroll Entry and compare three numbers: rows in the file + people named in the message = Salary Slips on that Payroll Entry. All three are countable in the Desk (Salary Slip list filtered by Payroll Entry). If they do not add up, the report is wrong. This is the only check that proves correctness; checks 1-4 prove only that the code landed.
- Which dev tenant has a payroll entry with submitted slips: **I could not check that.** On production, DTC has had no Salary Slips (your impact analysis, and my memory notes), so on DTC check 5 shows nothing until December's slips exist. Run the reconciliation again the first time DTC's December slips are submitted. Grace is the likelier tenant to have slips today; I did not check.
- Column caveat: the IFSC warning only appears where Employee has an `ifsc_code` field (impact analysis, ALV-678). A site without it shows no IFSC warning. That is by design, not a failure.

### 1.6 Rollback (your question 5)

- Nothing is written to data: no schema, no patch, no records. A rollback cannot corrupt or lose payroll data. Inference from the diff.
- **Method:** Actions, Deploy, "Run workflow", environment, the previous `image_tag`, `image_package = alvoraa-app`, and `run_migrations` **off**. Production pulls an image only in a deploy, so the previous tag must exist in `alvoraa-app` (lesson 20). **I could not check that it does**; list it before you push to main: `gh api` on the package versions, or look at the Packages page.
- **What a rollback leaves behind:** the DB keeps the flag `= 1` (harmless: old code ignores it, and only the new migrate would reset it). Old code goes back to returning no message, so the silent omission returns.
- **Is there a window where rolling back is worse than rolling forward?** Yes, one. **Once someone has relied on the warning for a payroll run, rolling back removes the only thing naming the unpaid people.** And a rollback costs about 7 minutes plus an nginx restart that production also feels. So during a live payroll export: **fix forward, do not roll back**, unless the report crashes. If the report errors (an exception, not a wrong list), then a rollback is right and quick. The runbook agrees: cosmetic problems are not rollback triggers (DEPLOYMENT_RUNBOOK section 7).
- Note the rollback itself is not part of what the 7,411-test run covered. Estimate: low risk, because it is the same pipeline as every deploy.

### 1.7 Monitoring (your question 6)

**Recommend adding nothing.** No new job, alert or dashboard is justified: there is no measured problem. The warning is the monitor. The one risk it can have, the timer hiding it, is removed by the flag; check 4 above is the read-back. Subtract pass: I deleted a "nightly prepared_report check" idea and an "alert on omissions count" idea; both are new moving parts for a one-field risk. If `prepared_report` ever flips to 1 again, check 4 finds it.

Only existing monitoring to keep an eye on: `worker-health.yml` after the deploy (the deploy restarts workers; lesson 15).

### 1.8 Findings table

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | After the deploy, read `prepared_report` and the flag on every site (check 4) and fix any `[1, x]` | A migrate never resets `prepared_report` | The warning is hidden on that site with no sign | P2, Recommend | |
| OPS-2 | Rebase onto the new `origin/dev` (36 commits ahead) before any push, and push `HEAD:dev` not the branch name | Branch is behind; name is misleading | Non-fast-forward push refused, or wrong branch name on origin | P2, Recommend | |
| OPS-3 | Treat the one red CI test (ALV-694) as known; the deploy will not stop for it | Deploy waits on Build Image, not CI | Someone reads a red run as caused by ALV-676, or assumes red blocks deploy | P3, FYI | |
| OPS-4 | Before pushing to main, confirm the previous prod tag exists in `alvoraa-app`, and record the running tag | Rollback is a redeploy of that tag | A rollback that cannot pull | P1 before main, Recommend | |
| OPS-5 | Deploy before DTC's December payroll and outside 28 Dec-5 Jan | First real 494-person run is when the timer would fire | Release lands in the middle of a payroll export | P2, Recommend | |
| OPS-6 | Skip `REHEARSAL.md`; use dev as the dry run | No schema or data change | Hours spent testing nothing new | P4, Consider | |
| OPS-7 | A main push carries ~160 commits, not only ALV-676 | `origin/main..origin/dev` count | Reviewing this change alone misjudges the release | P2, FYI | |
| OPS-8 | No new monitoring | No measured need | New thing to maintain | P4, FYI | |

### 1.9 Labels and gaps

- **Fact:** deploy trigger and `migrate=true` (deploy.yml); ignore list and 15-second timer (frappe in `hrlocal-bench`); the diff; branch ahead 5 / behind 36; local `ppj.localhost` reading `[0, 0]`.
- **Inference:** that the JSON hash change triggers the re-import on migrate; that the production image has the same frappe version as `hrlocal-bench` (16.33.1).
- **Not checked:** dev and all production values; whether the previous prod tag is in `alvoraa-app`; the `production` environment protection rules today; the exact count of 160 after the `main` fetch error; which tenant has submitted slips.
- **Left behind:** nothing. I only read files, ran `git fetch` (updates remote-tracking refs only) and one read-only `bench execute` on local `ppj.localhost`. Then wrote this file.
- **Subtract pass:** removed a Compose/nginx section (no compose change), a rehearsal plan, and two monitoring ideas. Nothing else could go.
