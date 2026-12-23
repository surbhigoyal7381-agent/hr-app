# ALV-752 - DevOps inputs

Advice only. I ran no deploy command, pushed nothing, touched nothing on dev or production, did not rebase.
Everything below was read from this worktree (`/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`,
branch `slice/alv-752-double-deduction-column`, HEAD `4f65c4ba`) or from read-only `git` and `gh` calls.
Labels: **proven** = I ran it or read the line this session. **inferred** = follows from what I read.
**not checked** = I did not look. Every Decision cell is blank for the owner.

## §5 Release readiness - 22 Dec 2026

**Verdict: READY WITH CONDITIONS.** The code is safe to take to dev; three things must be true before main (see the end).
Risk tier 1 (pay).

### 0. State of the branches today (proven, `git fetch` + `gh run list`, 22 Dec)

| Fact | Value |
|---|---|
| Build base | `81186b6c` (a dev commit, slice 191). It is an ancestor of `origin/main` (proven: `merge-base --is-ancestor`). |
| `origin/dev` now | `1eb3735d` (slice 192). **22 commits ahead of the base**, none of them ours. |
| Do incoming commits touch `payroll_slip.py`, `payroll_month.py`, `payroll_rules.py`, `payroll_rules_apply.py`, `hooks.py` or the salary report? | **No.** I listed all 72 incoming file names and filtered for them: nothing. They are slice 192/198 goals code, the One-app mobile work, `ci.yml`, `mobile.yml`, docker `.env` files and `check_no_demo_passwords.py`. A rebase should be clean (inferred from file names; not tried). |
| `origin/main` now | `17e66780` ("Production stays on MariaDB 10.8", the revert after release `a67c92db`). Dev has one commit main lacks (`1eb3735d`). Main also carries rewritten copies of some dev commits, so compare by content, not by count. |
| CI on dev | `81186b6c`: **failure** (run 50845838019, 21 Dec 16:26Z), Build Image green. `f6a29226` and `1eb3735d`: CI **success** (runs 50914178319, 50937818766). So dev's red was on the base commit only, and it is green again. |
| CI on main | `17e66780`: success (run 50924141347, 56 min). The first release run `a67c92db` was cancelled by the revert commit, not failed. |
| Deploys | Dev: "Deploy to dev" job, success, 00:57-01:17Z 22 Dec (run 50939979921). Production: "Deploy to production" job, success, 00:17-00:40Z (run 50926704867). Which exact SHA each one pulled: **not checked** (needs the run log and the pin files; a green job is not a landing). |
| Anything running or queued right now | **None** (`gh run list --status in_progress` and `--status queued` both empty). Nothing of anybody's was cancelled. |
| Production approval gate | **Exists.** `gh api .../environments/production` shows a required-reviewer rule (the owner's own login, `prevent_self_review: false`) and a branch policy. So a push to main waits for her to approve in GitHub. (Lesson 18 is therefore not true today for this repo; I read the rule, so it is proven, but it can be changed.) |

### 1. Rollout, local to dev to main

Every command is **for the owner to approve**. I ran none of them.

| Step | What | Command / action | Rollback of this step |
|---|---|---|---|
| 0 | Local is done when the tester's re-run on the final commit is green (item 8). | none | n/a |
| 1 | Bring the branch onto current dev. | `git fetch origin dev && git rebase origin/dev` in the slice worktree. Read the 22 incoming diffs first (CLAUDE.md §1). | `git rebase --abort` |
| 2 | Re-run the pay modules on the rebased tip (item 8). | `bench ... run-tests --module ...` one at a time | n/a |
| 3 | **For the owner to approve:** push to dev. | `git push origin HEAD:dev` (after `git fetch origin dev` shows nothing new). One push only; a second push cancels the running CI. | redeploy the previous dev tag (item 5) |
| 4 | Dev deploy starts by itself after Build Image. **It is not gated on CI**, and dev is down about 25 to 30 minutes. Do not push anything else meanwhile. | none from us | n/a |
| 5 | Dev checks (item 4). | read-only | n/a |
| 6 | **Migrate rehearsal on a copy of real data** (item 3, `REHEARSAL.md`). Recommended before main, because the migrate runs on every site. | per `REHEARSAL.md` sections 3 to 7 | throw the rehearsal stack away |
| 7 | **For the owner to approve:** main, in the night window, on her word. | her usual release merge, then she approves the `production` environment in GitHub | item 5 |
| 8 | Production checks (item 4). | read-only | n/a |

Do not hand-list services on `docker compose up`; the deploy uses the bare `up -d` (lesson 1). Nothing in this slice changes a compose file, a Dockerfile, nginx, a workflow, or the app list (proven: the diff names 14 files, none of those).

### 2. What `after_migrate` and `after_install` do (read the code, `payroll_slip.make_line_components`)

| Question | Answer | Label |
|---|---|---|
| What runs? | For each of eight names: `if not frappe.db.exists("Salary Component", name)` then insert a component of the right type with "Depends on Payment Days" off. Nothing else. | proven (code) |
| Every production site, even with no rule set? | Yes: the hook is in `after_migrate` and `after_install` for the whole app. **Harmless:** an unused Salary Component is not in any Salary Structure, so no slip reads it; the Salary Component's own `on_update` only copies condition and formula text and its `clear_cache` drops two cached lists. The eight names do show in the component picker for HR on every tenant. Slice 095 already ships the same pattern. | proven (code of both files); the "no slip reads it" half is inferred |
| Name clash: "Absence" or "Leave Encashment" (or any of the eight) already exists with other settings? | **Left exactly as it is.** The code only checks that the name exists; it never edits, renames or disables. Nothing is lost and nothing is overwritten. The consequence shows later, at a slip: only when that month needs that line, the slip keeps the old pricing, posts a note naming the component, and **cannot be submitted** until HR fixes the component (`_line_problems`, `check_attendance_lines_before_submit`; the tester's `test_each_wrong_component_blocks_submit_names_person_and_component` passes). A wrong component that this month does not need blocks nothing. | proven (code + the tester's run) |
| Name match is case-insensitive? | The check is a database lookup, so on MariaDB's usual collation "absence" counts as existing. Collation not read on a tenant. | inferred |
| Abbreviation clash (`ATABS` etc. already used)? | Frappe's own `validate_abbr` appends a number if an abbreviation exists (read in `salary_component.py`), so the insert does not fail. | proven (code) |
| Can the hook fail and stop `bench --site all migrate` halfway? | **Low chance, not zero.** `deploy.yml` runs one `bench --site all migrate`; an exception on one tenant ends the run and later sites are left behind (the 1,780-delete lesson). The insert needs: Salary Component DocType present (guarded), unique name (guarded), valid abbreviation (handled). Not proven on a tenant with real data. | inferred |
| Runs as Administrator? | The engineer read `frappe.connect()` and says migrate and install-app connect as Administrator; the `ignore_permissions` word was removed because of it (CI's SEC-16 ceiling). I did not re-read Frappe's source. If a site ever ran migrate as another user the insert would raise. | inferred (engineer's read; not re-read) |

**OPS-1 (P2, Recommend).** Count the sites the migrate ran on and read the eight components on each, after dev and again after main. A green deploy is not a landing. Decision: ______

### 3. Migrate dry run on a copy

**Not run. Reason: the container is busy and out of memory.** Read at the time of asking: `a188-bench` was running the tester's `run-tests` (pid 112299, module `test_slip_attendance_lines_alv752_qa`); `free -m` inside it showed 121 MB free, 561 MB available, swap 1023 of 1023 MB used; the Docker VM has 7.75 GB and `a194-db` was at 2.5 GB and 90% CPU. A second process would risk killing `a188-db` again (it was killed once, exit 137, on 22 Dec 20:38). The sites `test_site` to `test_site6` already hold the components from a fresh install, so they cannot show an upgrade.

What I could prove without running anything: the install path creates all eight (the tester read them on every fresh site). What is **not proven** is the upgrade path on a tenant that already had data.

Exact dry run, one process at a time, **for the owner to approve** (all in a throwaway container, never dev or production):

1. Wait until no `run-tests` shows in `docker exec a188-bench ps -eo pid,args`. Check `free -m` shows more than 1 GB available.
2. Pick an existing scratch site that has the branch schema, for example `fresh748.localhost` (it is the tester's working site, so ask first) or a new one made by `bench new-site`.
3. Make it look like a tenant before the change: remove the eight components (`bench --site <scratch> execute frappe.delete_doc --args '["Salary Component","Absence"]'` and so on for each name; capture stdout and stderr, lesson 8). To prove the clash case, instead leave "Absence" and "Leave Encashment" in place and change their type or flag first.
4. `bench --site <scratch> migrate 2>&1 | tail -40`.
5. Read back with `bench --site <scratch> execute frappe.get_all --kwargs '{"doctype":"Salary Component","filters":{"name":["in",[<the eight names>]]},"fields":["name","type","depends_on_payment_days","disabled"]}'`. Expect eight rows; the two you altered still carry the altered values.
6. Run it again. Expect no change (safe to run twice).

The better proof is a migrate on a real copy of DTC data (`REHEARSAL.md` sections 3 to 7): it also tells you how long `bench --site all migrate` takes. Not run.

### 4. Checks after each deploy (all read-only; nothing here is run yet)

**After dev** (site `dev.alvoraa.co` and every dev tenant; name the image tag you read):

| # | Check | How | Pass |
|---|---|---|---|
| 1 | The deploy landed three ways (lesson, `deploy-pipeline-traps.md`) | `.image.dev.env` holds the new `dev-<sha>`; `docker ps` shows the same tag on every app container; `payroll_slip.py` inside the container contains `check_attendance_lines_before_submit` | all three agree with `1eb3735d`-plus-ours |
| 2 | Workers alive, not just "Up" | `scripts/check_workers.sh`; `docker top`; `rq:workers` heartbeats | both workers registered |
| 3 | The migrate log | read the deploy log for the migrate lines of each site; count sites migrated against the site list | every site named, no traceback |
| 4 | Eight components on every site | `frappe.get_all` as in item 3 step 5, per site | 8 rows each, right type, depends_on_payment_days 0 |
| 5 | Hook registered | `bench --site <site> execute frappe.get_hooks --kwargs '{"hook":"doc_events"}'` and look for `check_attendance_lines_before_submit` under Salary Slip `before_submit` | present |
| 6 | A rule-set tenant slip on dev (human checklist in `04-test-report.md`, items 1 to 4): full Basic, an Absence line, Net equal to the old figure; the report columns equal the slip lines | Desk, as the tester wrote it | Net unchanged |
| 7 | A tenant with no rule set | save a slip; rows identical to before; no Additional Salary with the eight names | none written |
| 8 | Error Log | list Error Log titles starting "Attendance lines not applied to" since the deploy | zero (each one is the guard firing) |
| 9 | Slip save time | open and save one slip, read the time in the network tab or the access log | under 1.5 s (`nfr-budget.md`, core HR view p95 1.5 s); tester measured 0.45 to 0.49 s on a busy Mac |
| 10 | HR notes | open a few saved slips: any note starting "This slip could not show Basic..." or "Another pay line... worked out from Basic" or "no Basic row equal to the monthly Basic" | none on a clean tenant |

**After main** (production, `compose-*`): the same checks 1 to 5 and 8 to 10, read only, on the site that exists in that stack. DTC has 0 slips, so check 6 cannot run there; do not make a DTC slip just to test (item 6 below). Name the tag; use `HEALTH_HOST` for a site that exists on that stack. Watch for 24 hours: Error Log titles above, `worker-health` runs (every 15 minutes), and the disk figure before the next build.

### 5. Rollback

**Short answer: a code revert is enough ONLY while no slip has been saved by the new code on a rule-set tenant. After that, a code revert alone can price a draft slip twice. Proven from the code, below.**

Evidence (all read in this worktree):

1. Frappe HR picks up Additional Salary records by **employee, type, date and `docstatus = 1` only**. `get_additional_salaries` in `hrms/hrms/payroll/doctype/additional_salary/additional_salary.py` (line 292 on) has no filter on component name or on `ref_doctype`; `add_additional_salary_components` (`salary_slip.py` line 1610) then adds a row for every record it returns. (proven)
2. The new code writes up to eight such records per person per month, submitted, with `ref_doctype = "Alvoraa Payroll Rule Set"` (`_set_additional_salary`). They stay submitted when code is reverted. (proven)
3. The old code's stale-row cleanup (`_apply_engine_lines` before the change) only looked at `ENGINE_LINES` (Red Value, Grooming Red Value, green and overtime). It never touches the eight new names, and it never cancels them (diff: the old inline cleanup was moved, not widened). (proven)
4. The old Basic row is prorated by payment days. So on a **draft** re-saved under old code, or a **new** slip for a month that already has the lines, Basic comes out prorated **and** Frappe adds the leftover "Absence", "Short Hours Deduction" and so on as deductions: **the loss is taken twice**. A leftover "Leave Encashment" earning would be paid on top of Basic that already carries the leave credit: paid twice. Nothing in the old before-submit checks compares those names, so the doubled slip would submit. (inferred from 1 to 3; I did not run old code against leftover records. The tester has a harness for it, `BASEMOD`, and can run it in minutes on `fresh748.localhost`, one process.)
5. Not exposed: **submitted** slips (Frappe does not price them again), and slips for a month with no records. A record is dated inside its own month (`payroll_date between start and end`), so it cannot leak into the next month. (proven for the date filter; submitted-slip behaviour inferred)

What stays after a revert, and whether it hurts:

| Thing | Stays? | Harm |
|---|---|---|
| Eight Salary Components | yes (no code deletes them) | none: in no Salary Structure |
| Additional Salary records (the eight names, engine-made) | yes, still submitted | **yes: the double pricing above** for drafts and new slips of that month |
| Slip rows already on submitted slips | yes | none, they are the history |
| `before_submit` hook | gone with the code | none |

Rollback recipe, **for the owner to approve**:

1. Before reverting, count the exposure (read-only). Per site: `bench --site <site> execute frappe.db.count --kwargs '{"dt":"Additional Salary","filters":{"ref_doctype":"Alvoraa Payroll Rule Set","docstatus":1,"salary_component":["in",[<the eight names>]]}}' 2>&1` (capture stderr; confirm the output is a number, not a fallback). **Not run.** On production today I expect 0, because the owner read DTC at 0 slips, but I did not check it.
2. Count **0**: redeploy the previous tag with migrations off (`gh workflow run Deploy --ref main -f environment=production -f image_tag=<previous prod tag> -f run_migrations=false`; the inputs are `environment`, `image_tag`, `run_migrations` per `deploy.yml`). Dev: the same with `--ref dev` for dev's copy of the file (lesson 14).
3. Count **above 0**: first cancel those Additional Salary records that belong to **draft** slips (Desk, Additional Salary list, filter on the reference type and the eight components, select, Cancel; labels read from standard Frappe, not seen on dev), then redeploy, then save each draft again. Leave the records of submitted slips alone. No code is needed for this, and I did not check that Frappe lets you cancel a record linked to a submitted slip.
4. Redeploy waits on `bench version` for 60 turns: **about 7 minutes lost on each deploy and rollback** (6 min 54 s dev, 7 min 09 s production, read from the 22 Sept run logs; not re-measured). Whole dev deploy is 25 to 30 minutes of downtime.
5. The previous prod tag exists on the server only while it is one of the two most recent prod tags that the deploy keeps (read in `deploy.yml` clean-up). Whether it also exists in the `alvoraa-app` package: **I could not check that** (`gh api` for package versions returned 403, needs `read:packages`). The 22 Dec Build Image runs for it were green, so I infer it was pushed.
6. A rollback does not need a database restore; no table or column is added (no DocType, no patch, proven: the diff has none). Take the usual fresh backup before main anyway; the restore is as unproven as before (ALV-720, production's MariaDB 10.8 mismatch).

**OPS-2 (P2, Recommend).** Have the tester run old code against a leftover record once (the `BASEMOD` harness) to turn item 4 above from inferred into proven, before main. Cost: a few minutes, one process. Decision: ______

### 6. Switch-on for DTC (separate from deploy)

There is **no switch** in the code (no feature flag, by design). The change is live for DTC the moment it deploys, for the **first slip DTC saves**. Today DTC has 0 slips (owner's reading, not verified by me). So the deploy to main is safe, and the "switch-on" is a decision to start making DTC slips. Do none of these in the deploy:

| # | Step | Why | Who |
|---|---|---|---|
| S1 | Read DTC's "Leave Encashment" component (read-only). It has "Depends on Payment Days" on (owner's reading). Before changing it, list what uses it: Salary Structure rows and any Leave Encashment documents. If nothing, tick it off. If something does, stop and ask. | A slip that needs the leave line is refused while it is on. Only a slip with leave credits worth more than leave taken needs it. | owner / HR, Desk edit on production, her word |
| S2 | Read DTC's whole Salary Structure: any pay line that reads Basic (PF, ESI, tax, house rent)? | The guard falls back to the old pricing with a note when Net would move (D2), so pay stays right, but the slip then shows prorated Basic and no lines. Better to know before 500 slips. | owner, with the payroll adviser |
| S3 | Create the seven deduction components? Not needed: the deploy makes them. Confirm they exist after the deploy (OPS-1). | | |
| S4 | Counsel's answers (50% cap, double deduction as a fine, held days as a line) | Gates DTC switch-on already; unchanged | owner |
| S5 | First payroll rehearsal on a copy of DTC data (`REHEARSAL.md`): a Payroll Entry for one finished month, all employees. Compare each slip's Net to the old pricing and to the report, count slips that fell back (notes), count slips refused at submit, count Additional Salary records. Time it (item 7). Confirm `mute_emails` is on in the copy so nobody is emailed. | A copy is the only place the real structure, real 500 people and real attendance meet this code | owner approves; engineer and tester run |
| S6 | Then, and only then, the first real DTC slip, by HR, with one person checked line by line against the report | | owner |

### 7. Performance against the budget

| Item | Number | Label |
|---|---|---|
| Insert, SQL queries per slip | 145 to 192 (+47) | measured by the tester, local `fresh748.localhost`, 22 Dec, busy machine |
| Re-save, queries | 119 to 136 (+17) | same |
| Time per slip | +0.1 to 0.2 s insert, +0.06 s re-save | same; rough |
| 500 slips, creation | +50 to +100 s on top of about 3 minutes | estimate (tester's, 500 x the per-slip figures) |
| `nfr-budget.md` | core HR view p95 1.5 s; no payroll-run figure exists | read |
| Queue and timeout | Payroll Entry queues creation and submission above 30 slips with `timeout=3000` (50 minutes) (`payroll_entry.py` lines 321-331, 366-376; proven). 500 slips at the estimate is roughly 4 to 6 minutes, well inside it. The queue is `default` unless Frappe says otherwise there; I did not confirm which worker serves it, and `worker-long` exists (`docker-compose.app.yml`). | inferred |
| **Not measured: submit.** | The submit path now runs `month_summary` again in `check_attendance_lines_before_submit` with no shared context, so the slab table, holiday list and shift hours are rebuilt for every slip. I warned of exactly this in slice 095 (OPS-32, "do not call `month_summary` again"). With Frappe's own re-validate at submit, a slip can run it two or three times. The tester timed insert and re-save, not submit. | proven (code); cost unknown |
| Records written | up to 8 per person per month: at most about 4,000 submitted Additional Salary records a month at 500 people, plus cancelled ones when a figure changes. Trivial for the database and the backup. | estimate |
| Disk and memory | no new container, volume, job or queue | proven (diff) |

**OPS-3 (P2, Recommend).** Time the submit of 30 slips with the new check on and off, on a copy, before main. If it misses, pass the existing `ctx` or compare only the engine records and the slip rows, not the whole month (the slice 095 answer). No cache or index on suspicion. Decision: ______

**OPS-4 (P3, FYI).** The guard's `frappe.log_error` writes the traceback, which holds rupee figures, under a title that names the slip. It is readable by System Manager only. No employee name or number. Acceptable; noted. Decision: ______

### 8. CI

Moved by this change (proven from the diff and the tester's report):

| Thing | Moved? |
|---|---|
| `test_portal_security_010` SEC-16 ceiling for `payroll_slip.py` (2) | Touched by the first build (3), **fixed**: the ceiling is back at 2 and the engineer reports the test green. I did not re-run it. |
| Three older tests edited: `test_pay_slip_marks_067`, `test_leave_credit_rows_063` (and the engineer's two new modules plus the tester's QA module: `test_slip_attendance_lines_alv752`, `test_double_deduction_column_alv752`, `test_slip_attendance_lines_alv752_qa`) | yes |
| `scripts/ci_test_timings.json` | not edited; a new file counts as the median, which the script says is fine |
| `ci.yml`, workflows, `check_*` scripts, compose files, the app list | **not touched** by us. `ci.yml` **was** changed by an incoming dev commit; read it after the rebase. |
| Pinned test-count or hook-order tests that read Salary Slip hooks (`test_held_day_085`, the one that hung 88 minutes once) | the new `before_submit` entry sits in the list they read; both the engineer and tester report it green (52 tests, base and branch) |

The tester ran all six parts on empty sites in round 1 (8,446 tests, 50 goals); the only failure caused by the change was the ceiling, now fixed. Pre-existing or environmental failures there: waiver `designation` column (same on base), `test_frappe_reserved_key_753` (same on base), `test_joiner_http_182_qa` (site name typed in), log-count tests under parallel load. Dev was red on the base commit `81186b6c` for a reason I did not read.

**What must be re-run after the FINAL commit (the rebased tip, whatever it is).** Slice 188 kept dev red for seven hours by skipping this. One part per fresh site, at most two at a time:

1. `test_portal_security_010` (ceiling) and the three ALV-752 modules.
2. The pay neighbours: `test_payroll_rules`, `test_payroll_month`, `test_salary_report`, `test_pay_slip_marks_067`, `test_leave_credit_rows_063`, `test_alv734_slip_submit_paid_days`, `test_held_slip_085`, `test_daily_rate_alv518`, `test_leave_063_engine`, `test_held_day_085`, `test_grooming_cap_066`.
3. The CI part that holds each of those (`scripts/ci_test_part.py --parts 6`) on a freshly built site named as CI names it, since the rebase brings 22 commits and a changed `ci.yml`. Parts 4 and 6 must be clean; the others only need re-running if the rebase touched their files (it should not: none of the 72 incoming files is a pay file).
4. The static checks: `check_app_integrity.py`, `check_api_paths.py --max 0`, `check_no_demo_passwords.py` (an incoming commit widened it), `check_nginx_conf.py`.
5. Read the exit status and the "Ran N tests" line of each run, not the exit code alone (lesson 19; "Ran 0 tests" is a run that never ran).

### Items for the owner

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | After each deploy, count sites migrated and read the eight components on each | A green migrate is not a landing; one failed site stops `--site all` | A tenant without the lines, found at the first slip | P2 Recommend | |
| OPS-2 | Prove the double-pricing on rollback by running old code over a leftover record (tester, one process) | The strongest rollback risk is inferred, not run | A rollback that doubles a draft slip | P2 Recommend | |
| OPS-3 | Time 30 slip submits on and off on a copy before main | New unmeasured `month_summary` per submit; OPS-32 from slice 095 | A slower payroll run for 500 people | P2 Recommend | |
| OPS-5 | Rehearse the migrate and one DTC payroll on a copy of real data before main (S5) | Only a copy has the real structure and the real 500 | Surprises on the first real run | P2 Recommend | |
| OPS-6 | Do not make any DTC slip until S1 and S2 are done; there is no switch, so "deployed" means "live" for DTC | Fail-closed protects pay, but a refused or fallen-back slip is a bad first day | A confusing first payroll | P2 Recommend | |
| OPS-7 | Keep the rollback cleanup as a Desk step, not a script | Smallest thing; only needed if slips exist | A new script to maintain | P4 Consider | |
| OPS-8 | Read `ci.yml` after the rebase (an incoming commit changed it) | Pinned lists live there | A red CI that dev's deploy does not wait for | P3 Recommend | |

### Conditions for READY (and what is NOT ready)

1. The tester's re-run on the final commit is green (item 8).
2. OPS-3 measured, or the owner accepts the risk in writing.
3. OPS-5 and OPS-2 done before main (dev alone is fine without them).

Not checked at all: DTC's real Salary Structure, DTC's Leave Encashment component, any second rule-set company, how the new lines print on the payslip PDF and portal, the package registry for the previous tag, concurrent Payroll Entry runs, and the real migrate time on production data.

### Subtract pass

Removed from my draft: a recommended "wrap `make_line_components` in try/except per site" (adds code for a risk that rehearsal can rule out), a recommendation to add a feature flag for DTC (the guard and the written switch-on steps do the job), an alert on Error Log titles (a human look at 24 hours is enough for a first release), and a cleanup script for rollback (a Desk step covers it). Left: nothing else could go.

### Left behind

Nothing. I started no container or process, wrote no file except this one, changed no site setting, and did not rebase or push. I did run `git fetch origin dev main` (updates remote-tracking refs only).
