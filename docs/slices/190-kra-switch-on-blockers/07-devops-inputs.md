# Slice 190 - DevOps inputs

## §4 Strategy - 20 Dec 2026

**Read:** worktree `.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`, base `origin/dev` fec82d63; `00-impact-analysis.md`; slice 178 `07-devops-inputs.md` (switch lines 461-465); `.github/workflows/` and `scripts/` names. **Not read:** any site, container, `deploy/server.env`. Nothing run. Advice only; Decision column is the user's.

**Correction to the engineer's analysis (line 57).** "Administrator without a Company permission is accepted (her 20 Dec word)" is wrong. Her 20 Dec word was about Grace's Data to review page, not KRA or appraisals. Under 178 Administrator cannot open the ready list or generate appraisals. **This is an open decision, not accepted.** Decision 3 in the analysis (who generates appraisals) stays open too.

### Rows

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Install order: nothing to install.** No new app, image, volume, Compose or nginx change. Ships as a normal dev-then-main deploy of the existing app image. [Fact: analysis names only `kra_scoring.py`, `permissions.py`, `hooks.py`, tests; I did not diff the tree.] | Smallest change | none | FYI | |
| OPS-2 | **Migration: agree "none", with one check.** No DocType JSON, no field, no `patches.txt`. Before dev push, run `git diff origin/dev --stat` and confirm no `.json` or `patches.txt` is in it. Migrate still runs in the deploy and that is fine. | Analysis says none [inferred from its file list] | A stray DocType change would migrate on production | Recommend, P2 | |
| OPS-3 | **hooks.py hot file.** Two added lines (audit log query and has_permission). Fetch and rebase on `origin/dev` right before commit and again before push; read the incoming `hooks.py` diff. A wrong dotted path is the real risk: it fails at import, on every request, on every site. So the CI gate must import both functions by their hook path. | A bad path in `permission_query_conditions` breaks list views everywhere, not only this feature | Site-wide permission errors after deploy | Recommend, P1 | |
| OPS-4 | **CI gates:** (a) the existing `ci.yml` static checks and `scripts/check_app_integrity.py` before commit; (b) the engineer's tests must be break-tested (relax the lock, watch the test fail, restore); (c) a test that the audit-log hook returns `1=0` for a user with no scope. Add no new workflow. | A green test is not evidence until it failed for the right reason | Lock that never locks | Recommend, P1 | |
| OPS-5 | **Performance.** The lock adds one `exists` per cancel, restore or delete; the audit-log filter adds a subquery. Both are rare writes or admin reads. **Not measured.** I ask for one timing of the audit-log list as HR with a scope, on the local bench, against the 2.5 s page budget before dev. Do not add an index unless it misses. | Rule: no index on suspicion | none | Consider, P3 | |
| OPS-6 | **Switch-on sequence, per site, only after this is on main and deployed (three-way proof of the tag: pin file, container, file).** For DTC, then Grace separately, each on her word: (1) re-run the access-loss count (the 178 doc 09 method) on that site; non-zero means stop. (2) Run Appendix A read-only reads; she says yes per site first. (3) Her word for that site. (4) Set `kra_scoring_new_cycles` to 1 with the command pattern from 178 (`bench --site <site> set-config -p kra_scoring_new_cycles 1`, **for the user to approve**). (5) Read the key back, printing that key only (the file holds the DB password). (6) Wait over 60 s (web config cache) and check from outside. Never both sites in one step. Other tenants stay unset. | Her 17 Dec rule and her choice of DTC and Grace | A site on before its count is re-read | Recommend, P1 | |
| OPS-7 | **Before switch-on: backup is not restorable (ALV-720).** The 18 Dec finding says MariaDB 11.8 client against 10.8 server breaks restore. So a data rollback is **not available**. The switch is a config key, so reverting is cheap, but anything written under it is not recoverable by restore. | Priority 1 and 3 | Believing a rollback exists | Recommend, P1 | |
| OPS-8 | **Rollback.** Code: redeploy the previous tag with migrations off; confirm that tag exists in the package pulled from (not checked). Plan on about 7 min of wasted wait (lesson 22). Switch: `set-config -p kra_scoring_new_cycles 0`, read back, wait 60 s. Setting 0 stops new By KRA cycles; it does not undo cycles already made. | Reversibility | | Recommend, P2 | |
| OPS-9 | **Watch after deploy (first day):** error log for permission and import errors; Audit Log list opens for an HR user in each company; a cancel by an employee in a By KRA cycle refuses with the clear message; HR and manager can still cancel. After switch-on: first generated appraisal on that site, by a named HR login. | Change you cannot see working is not finished | | Recommend, P2 | |
| OPS-10 | **Open decision for the user: Administrator has no Company permission.** Options: (a) leave it, and name who generates appraisals; (b) give Administrator a Company permission per site (config, no code); (c) accept that Administrator cannot generate. Recommend (a) with a named HR login checked per site in the OPS-6 count. | Her 20 Dec word does not cover it | Nobody can generate appraisals on the day | Recommend, P2 | |
| OPS-11 | **Version rows (ALV-713).** Agree with the "probe first, change only if it leaks" plan. Probe on the engineer's own stack, not the shared bench. | Rule: measure before building | | FYI | |

### Where I agree and disagree with the engineer
- **Agree:** rung 4, no flag, no patch, no new field; switch stays site config and a separate act on her word; no new helper.
- **Agree:** Appendix A is read-only and waits for her yes per site.
- **Disagree:** the "accepted" claim about Administrator (above). Also the analysis does not say how the HR-without-scope and CXO cases are counted before switch-on; OPS-6 step 1 covers it.
- **Add:** the hook-path import check (OPS-3) and the no-restore warning (OPS-7).

**Subtract pass:** I removed a proposed extra workflow, a migration rehearsal (none needed with no schema change) and a cache or index. Nothing else to delete.

**Left behind:** this file only. No container, no config change.

---

## §5 Release readiness - 21 Dec 2026

**Read:** worktree `.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`, HEAD `c086410d`, after `git fetch`: `origin/dev` = `e68aa469`, `origin/main` = `61cca705`. I read `git diff origin/dev...HEAD`, `00-impact-analysis.md` (her 20 Dec decisions), `03-implementation-notes.md`, `04-test-report.md`, my §4 and `.github/workflows/deploy.yml`. **Not read, not run:** any server, container, site, `deploy/server.env`. Advice only. Every command below is **FOR SURBHI TO APPROVE**; I ran none of them. Labels: **proven** (I ran it or read it today), **inferred**, **not checked**.

### Bad news first

1. **The slice is small, but "dev to main" is not.** Proven: `origin/dev` is **64 commits ahead of `origin/main`**, and that gap contains **three new DocType files** (`alvoraa_attendance_waiver`, `alvoraa_field_device`, `alvoraa_photo_access_log`), a workspace file, and changes to **`.github/workflows/deploy.yml` and `deploy/Dockerfile`** (ALV-720). Slice 190 itself has no JSON and no patch (proven below). A normal "merge dev into main" would carry all of that onto production, with a migrate, in one release. **Her call, before any main word: release everything on dev, or only the slice?** My default: merge the named dev SHA the usual way (that is how 178 went), **but then the release needs its own migrate rehearsal for slice 188's DocTypes, and the nginx and Dockerfile checks, none of which are about 190.** Level **P1** for the release, not for this slice.
2. **No data rollback exists (ALV-720, 18 Dec finding).** Code and the switch can be reverted. Rows written while the switch was on cannot be restored from backup. [Inferred from my §4 and the memory note; I did not re-test a restore.]
3. **CI part 4 was only partly run locally.** Proven from `04-test-report.md`: 851 tests, 0 failed, about 35 of 113 files; all five 178 files and all three 190 files were inside that portion. The engineer's own earlier full part-4 run is their number, not proven by me. **CI on dev is the full proof.** Not a gate I can waive.
4. **Part 2 has 11 known failures that are not this slice** (proven same 11 with the four source files reset to dev). So a red CI on dev needs the failing names compared with that list before anyone blames 190. Nine are the missing `scripts/` folder in the local container (inference: CI has it); `test_frame_endpoint_registry_034` and `test_home_076` may fail in CI too. If CI is red on those two, it is **someone else's red** and still blocks the push until she says so.

### Is a migrate dry run needed for this slice? No.

- **Proven today:** `git diff --name-only origin/dev...HEAD | grep -E '\.json$|patches'` returned nothing (exit 1). The slice is seven files: `hooks.py`, `kra_scoring.py`, `permissions.py`, `review_items.py` and three test files. No field, no DocType, no patch, no fixture.
- Migrate still runs in the deploy (`migrate=true` on the automatic path, read in `deploy.yml`) and will do nothing for this slice. That is fine.
- **A rehearsal (`REHEARSAL.md`) is needed only if the release also carries slice 188** (finding 1). Not for 190.
- The two `hooks.py` lines are the only startup risk: a wrong dotted path fails at import on every request. Mitigated: the engineer's test imports both paths with `frappe.get_attr`, and a misspelt path was break-tested (5 audit tests failed). **Proven** (04-test-report, 03-implementation-notes). Still confirm after the dev deploy (check 3 below).

### Rollout: local, dev, main

| Step | What | Gate |
|---|---|---|
| 0 Local | Done. Stack `190-*` stopped, not removed. Commit `07` only from here. Fetch and rebase on `origin/dev` right before the push; read any incoming `hooks.py` diff (hot file). | done |
| 1 Dev | Push the slice branch to `dev` **on her word only**. Build Image then Deploy start by themselves. **Lesson 14: the automatic Deploy runs `deploy.yml` from `main`**, and ALV-720's changes to it are on dev, not main, so the first dev deploy uses main's older copy. Expect the wasted `bench version` wait (about 7 min on dev, 6 min 54 s measured 22 Sep; not re-measured). | CI green on dev, with the 11 known names understood (finding 4) |
| 2 Dev proof | Run checks 1 to 6 below. Her own test on dev. | her word |
| 3 Main | On her word, **in the IST night window**: nights of 21-22, 22-23 ... **28-29 Dec** (last). **None 30 Dec to 2 Jan.** If dev proof is not finished by the night of 28-29, the release **waits until 3 Jan**; do not squeeze it. | her word, and finding 1 settled |
| 4 Switch-on | Per site, DTC first, then Grace, separately, after main is deployed and proven. Not part of the deploy. | her word per site |

Production's gate is a human pushing to `main`. Lesson 18: required reviewers are a paid feature on a private repository, and `deploy.yml` itself says the approval lives in the `production` Environment, not in the file. **I did not re-read the environment's protection rules today (not checked).** Do not plan on an approval prompt existing.

### Commands (all FOR SURBHI TO APPROVE; none run)

**A. Push to dev** (changes the dev stage; deploys dev when Build Image finishes):
```
cd /Users/mac/hr-app/.claude/worktrees/190-kra-switch-on-blockers
git fetch origin dev && git rebase origin/dev    # say aloud what came in
git push origin slice/190-kra-switch-on-blockers:dev
```
Then **one** `gh run watch` at a time (never two). Wait for Build Image **and** Deploy, not only Build.

**B. Prove the landing on dev, three ways** (read-only; names are from the 178 doc and **not re-checked**; run `docker ps` first and use the names it shows):
```
git rev-parse origin/dev                                     # the SHA you expect
cat <dev stack dir>/.image.dev.env                            # pin file: tag must contain that SHA
docker ps --format '{{.Names}} {{.Image}}'                    # EVERY dev app container: same tag (lesson 2)
docker exec <dev backend> grep -c "goal_progress_audit_log_query" /home/frappe/frappe-bench/apps/alvoraa_goals/alvoraa_goals/hooks.py   # file inside container: expect 1
docker top <dev worker container>                             # process alive, not only "Up" (lesson 15)
```
(`/home/frappe/frappe-bench/apps/...` path is my guess from the test report's `/home/frappe/frappe-bench/scripts/` message; **not checked**.)

**C. Production landing proof**, same five lines, with the production stack's `.image.env` and `compose-*` containers. Read-only. Name the stack in every result.

**D. Push to main** (**deploys production when Build Image ends, not when CI ends**): use the 178 pattern: candidate branch off `main`, merge the **named dev SHA**, start CI by hand and wait for green, then
```
git diff --stat origin/main <SHA>      # must show only what she approved; read deploy/ and .github/ lines (lesson 13)
bash scripts/check_nginx_parses.sh     # only if deploy/nginx.conf is in that diff
git push origin <candidate>:main
```

**E. Switch-on, per site** (run on the production backend container of that one site; the key and read-back pattern from 178 doc `07`, lines 461-465):
```
# 1. FIRST, read-only, her yes for this site: access-loss re-count (178 doc 09-access-loss-count.md method)
#    and the Appendix A read in 00-impact-analysis.md. Any count above zero = STOP.
# 2. Her word for this site. Then, one site only:
bench --site <site> set-config -p kra_scoring_new_cycles 1
# 3. Read it back, printing ONLY that key (the file holds the DB password):
python3 -c "import json;print(json.load(open('sites/<site>/site_config.json')).get('kra_scoring_new_cycles'))"   # expect 1
# 4. Wait 60 s or more (web cache of site config), then check from outside (check 7 below).
```
The code turns on only when `cstr(value) == "1"` (read in 178's note; `"0"`, absent, `true` stay off). Other tenants stay unset. Never DTC and Grace in one step.

### Checks after deploy

| # | Where | Check | Expect |
|---|---|---|---|
| 1 | dev | Image tag identical on every app container; pin file shows the SHA | same tag everywhere |
| 2 | dev | `docker top` on each worker, and the `rq:workers` registration | alive, heartbeats recent |
| 3 | dev | Both hook paths load: open the Goal Progress Audit Log list as an HR user with one Company, as one with no Company, as Administrator | own company only; no rows; all rows. No permission or import error in Error Log |
| 4 | dev | As an HR + System Manager for one company, open the Version list | no row for the other company's objective or measure |
| 5 | dev, only if the key is on for a dev site (**not checked whether any is**) | In a By KRA cycle with an Appraisal generated, employee cancels an objective | refused, message names the next step; manager and HR can still cancel |
| 6 | dev | `df -h /` before the pull, and the Error Log for the hour after | headroom per the deploy's own gate; nothing new |
| 7 | production, after switch-on | First By KRA appraisal generated by a **named HR login with Company permissions** (her decision 3; Administrator is not used) | generated; the person cannot then cancel or delete an objective; no new Error Log rows |

Her 20 Dec decision 3 settles my §4 row OPS-10: Administrator gets no Company permission, an HR login generates. The switch-on count must therefore **name that login on each site and show its Company rows**. That is a step, not a risk, once written.

### Rollback

| What went wrong | Undo | Time | Caveat |
|---|---|---|---|
| Switch-on misbehaves | `bench --site <site> set-config -p kra_scoring_new_cycles 0`, read back, wait 60 s | about 2 min | Stops new By KRA cycles. Does not undo cycles already made or rows written. |
| Code misbehaves | Redeploy the previous tag with migrations off: `gh workflow run Deploy --ref dev -f environment=<dev or production> -f image_tag=<previous tag> -f run_migrations=false` | **plan about 7 min** (lesson 22; 7 min 09 s on production, 22 Sep, not re-measured) | The previous tag **must exist in `alvoraa-app`**: **not checked**. Read it from the pin file before deploying, then confirm it with `gh api` or the package page. Production pulls only during a deploy (lesson 20). |
| Data wrong | **No restore available** (ALV-720; MariaDB 11.8 client against 10.8 server). | n/a | **Say this out loud at the go-ahead.** The slice writes no new data and has no patch, so the rollback of code alone loses nothing. Rows written by people under the lock are ordinary rows. |

### Version-clause query cost: is a production-sized timing needed?

- **Proven (engineer, one run, local):** audit log list as HR with a scope, 1,000 of 2,000 rows: **118 ms vs 29 ms** unscoped. Budget is 2.5 s per page (`nfr-budget.md`). One run on a small local table. **Not a measurement of production.**
- **Who pays:** the audit-log condition runs for an HR user opening that list. The Version clause (`_history_query`) is added only for callers with a Company scope and only on `Version` reads that go through permissions. Both are Desk admin reads, not the ESS pages on a phone. [Inferred from the diff; I did not trace every Version caller, and Frappe's own form timeline may read Version with `get_all`, which skips this condition. **Not checked.**]
- **Is a production-sized timing needed?** **No, not as a gate. Yes as one cheap read.** The Version table is the one place the number could surprise (it grows with every saved goal and KPI on every tenant, and the clause is `docname in (select name from tabIndividual Goal where <scope>)`). I do not know the row count. **Recommend (P3):** before the main word, on **dev** (read-only, on her yes), time one Version list with an HR+System Manager scope on the site with the most rows, and read `count(*)` of Version where `ref_doctype in ('Individual Goal','KPI')`. If it is under 2.5 s and the plan uses the `ref_doctype` index, stop. **Do not add an index on suspicion.** I did not read production, because a count is not essential to the go-ahead and the wall says do not probe it.

### Monitoring (nothing new to build)

- First day on dev, then first day on production: Error Log for permission or import errors; the `worker-health.yml` check stays green; `docker top` on workers.
- After each switch-on: Error Log hourly for `kra` rows; the first generated appraisal (check 7); the goal recalculation job runs. No new alert is proposed: a refused cancel is a normal event, not a fault.
- **Capacity:** no new container, queue, volume or job. The lock adds one `exists` on Appraisal per locked save. Neutral. Disk: the deploy's own headroom gate (`deploy.yml`, `df` at line 288) applies; I did not read the server's free space (not checked).

### Open for her (decision column blank)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-12 | **Settle what goes to main before the night:** the named dev SHA carries slice 188's three DocTypes, ALV-720's `deploy.yml` and `Dockerfile`. Release all of it with a 188 migrate rehearsal, or cherry-pick only 190. | 190 alone is safe; the merge is not | A first-ever migrate of three DocTypes on production inside a "small" release | Recommend, P1 | |
| OPS-13 | **Do not push to dev until the running CI of anything else on dev has ended.** One push cancels another's run (10 Sep lesson). | Parallel sessions | Dev behind what was built | Recommend, P3 | |
| OPS-14 | **Accept that CI on dev is the full proof,** and compare any red to the 11 known names first. | 851 of an unfinished part 4 is a partial | Reading a partial as a full pass | Recommend, P2 | |
| OPS-15 | **One dev read of Version size and one timing** (above), on her yes. | Only unmeasured number | A slow Desk Version list for HR+SM | Consider, P3 | |
| OPS-16 | **Say "no data restore" at the main go-ahead;** switch-on stays DTC then Grace, each after its re-count. | Priority 1 and 3 | Believing a rollback exists | Recommend, P1 | |
| OPS-17 | **Last main window is the night of 28-29 Dec.** If dev proof is not done, wait until 3 Jan. | No release 30 Dec to 2 Jan (her rule) | A release into the freeze | Recommend, P2 | |
| OPS-18 | Remove the stopped `190-*` stack after review (`190-bench`, `190-db`, `190-redis`, volume `190-sites`). Check `docker ps -a` first and name what goes (lesson 23). | Memory, not disk | Clutter | Consider, P4 | |

### Subtract pass
Removed from this section: a migrate rehearsal for 190 (nothing to migrate), a Version index, a new alert, a new workflow, and a separate nginx check unless `deploy/nginx.conf` is in the release diff. Kept: the one cheap Version read, because it is the only number nobody has.

### Left behind
This file only (appended), committed by path. No container, no config, no site touched. I ran read-only git commands in the worktree and nothing on any server.
