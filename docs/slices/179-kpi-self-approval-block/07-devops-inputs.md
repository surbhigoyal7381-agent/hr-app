# 07 · DevOps inputs — slice 179 (ALV-692, KPI self-approval block)

Author: `hrms-devops-engineer`. Advice only. Every Decision cell is blank for Surbhi.
Risk tier: 1 (who can change what; scores that feed reviews).

## §4 Strategy — 14 Dec 2026

**What I read:** `origin/dev` at `0476d26a1` and `origin/main` at `c9c4c3c2d` (fetched 14 Dec), with `git show`
and `git ls-tree`. The engineer's `00-impact-analysis.md` and `00-STATUS.md`. I touched no bench, dev site
or production. I ran no tests. I changed only this file.

Labels: **proven** = I read it or ran the git command. **inferred** = follows from what I read. **not checked** = said so.

### Headline

**No ops blocker. I agree with the engineer's plan.** One thing the plan does not say, and it matters more
than the code: **`main` is 124 commits behind `dev`** (proven: `git rev-list --count origin/main..origin/dev`).
Merging `dev` to `main` for 179 would ship slice 176 and everything else with it. See OPS-6.

### Where I agree or disagree with the engineer

| Point | My view |
|---|---|
| Hook guard, no permlevel | **Agree.** The engineer's reasoning (permlevel skipped for `ignore_permissions`, resets silently) is a Frappe fact they read at v16.33.1. I did not re-read it. Not a deployment risk either way: code only. |
| No migration, no field | **Agree** on 179's own diff (inferred: they list no JSON or patch). But see OPS-1: the deploy runs a migrate anyway. |
| Copy the 176 approver rule, do not import | **Agree.** Proven: `goal_checkins.py` is missing on `origin/main` (git cat-file fails; the file lives at `alvoraa_portal/alvoraa_portal/goal_checkins.py` on dev only). An import would crash approval on main. Copying is the right trade. Label it temporary debt, as they do. |
| 0.4 HR company scope not in 179 | **Agree.** Different mechanism (who sees rows, not which fields change), different rollback, and it can change what multi-company HR sees today. Ship 179 small; 0.4 next. State plainly to Surbhi that 179 closes self-approval, not cross-company editing. |
| Fixes inside `submit_goal_update` and `set_goal_progress` (Q1, Q2) | **Agree**, because a hook cannot police them (engineer proved `ignore_validate` skips `before_update_after_submit`). Q1 changes what users see (a goal's number moves only after approval). That is a product call, not mine. Tell the tenants' HR before it reaches main. |
| Evidence approval fields included | **Agree.** Three more field names, same hook. |

### Items

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Install order: nothing to install.** Plain image deploy. Expect no schema change from 179. Still read the migrate log after the dev deploy for "no changes" on KPI and Individual Goal. | Proven: `deploy.yml` sets `migrate=true` on every automatic run (line 159), so a migrate runs regardless. 179 adds no field, patch or JSON (inferred from the plan). | Low. A surprise sync would show as a doctype listed in the log. | Recommend | |
| OPS-2 | **CI gate: add one pin test that reads the hook dict and fails if the guard is missing from `hooks.py`** (the engineer's R10). Keep it in the normal test run; add no new CI job. | A merge conflict in `hooks.py` is the likeliest way to lose the guard silently (178 edits the same lines). | A bad rebase drops the guard; every test that does not check the hook still passes. | Recommend, P2 | |
| OPS-3 | **Test and demo flag sweep.** About 13 test files and 3 demo scripts must set `doc.flags.alvoraa_approval_write`. Count is the engineer's grep. The exact set that breaks is **not checked** until the build. Run each file once, one at a time on the shared bench, and say the count that passed. The 3 demo scripts are under `demo/` (`merge=ours`): add the matching empty stub on `main` if any file is new. Run `scripts/check_app_integrity.py` before commit. | A guard with no exemption fails every unflagged insert. That is mechanical, but a missed seed fails later, on someone's demo. | CI red on dev, or a demo seed that dies mid-run. | Recommend, P2 | |
| OPS-4 | **Prove the flag cannot arrive from a request**, over HTTP, in CI. The engineer proved in source that `flags` is a reserved key (`base_document.py`). Keep the HTTP test: it is the one that fails if a forged request can set it. Break-test it once (commit, remove the hook, watch that test fail, restore). | Source reading is not a test. A green guard test that never fails proves nothing (CLAUDE.md §0, habit 5). | Guard looks present, is bypassable. | Recommend, P1 | |
| OPS-5 | **Existing data stays as it is.** Approved rows written earlier are not touched, not found and not re-checked by the guard (engineer, section 9). I agree. Run the engineer's read-only "approved by own subject" query on the demo site (19 KPIs, from 178's count), and on aahr, teemac and tft **only with Surbhi's word** (not checked, each is a live tenant). DTC and Grace: 0 KPIs and 0 goals per 178's 14 Dec read-only count; I did not re-count. | A forged row already in a database keeps feeding scores after 179 ships. Do not repair by hand: Administrator is refused too, so a repair script must set the flag, and Surbhi must approve each. | Old forged scores stay silently. | Recommend (query), Consider (repair) | |
| OPS-6 | **Release path. Decide this before the build is finished.** Options: (a) release `dev` to `main` whole: 179 plus the other 123 commits, including 176 (Goal Check-In doctype, a patch `held_reminders_start_104`, a new `Alvoraa Photo Access Log` doctype, a loan slip print format; proven from `git diff --name-only`). That means real migrations on production. (b) a hotfix: cherry-pick the 179 commits onto a branch off `main`, deploy that. Smaller blast radius, but needs a second test pass, because 179's hooks edit lines that differ on dev. Recommend **(b) if Surbhi wants the hole closed before the next planned release; (a) if main is going out soon anyway**, with `REHEARSAL.md` migration dry run on a copy. I did not read `REHEARSAL.md` this stage. | Production has the hole today (inferred: same code on main). No client data at risk found. DTC and Grace have no KPIs. So there is no emergency that justifies skipping the dry run. | (a) without a dry run: surprise migrations on a live tenant. (b) done sloppily: a guard tested only on dev code. | Recommend, P2 | |
| OPS-7 | **Order against 178.** 179 lands first, then 178 rebases. Both edit `alvoraa_goals/hooks.py`, `controllers/goal.py` (`recalculate_progress`), `performance_api.py` and `goals_api.py` (proven from the impact analysis, section 7.5; I did not diff them). Do not run both builds in the same worktree. After 179 reaches dev, 178 must rebase and re-run 178's own AC-19 and AC-32, which need 179 present. Check the work board before editing `hooks.py` (the board shows no goals row today per the engineer; I did not re-read it). | The flag line in `recalculate_progress` is the line 178 rewrites. Lose it and the hourly job and approvals start getting refused. | A silent break at 02:00: the hourly `recalculate_all_progress` refused for every goal. | Recommend, P2 | |
| OPS-8 | **Watch the hourly job after the dev deploy.** One read-only look at the job's last run and the error log for `SEC-3` lines that are NOT from a test. | The loudest failure for a missed writer is the scheduler, which no one is watching. Refusals are loud only if someone reads them. | A writer I missed refuses every hour, unseen. Note: the security log may be 0 bytes on main (ALV-391 fix is on dev; from memory, not re-checked today). Check the Error Log doctype too. | Recommend, P2 | |

### Rollback

**Proven:** `deploy.yml` has `workflow_dispatch` with `image_tag` and `run_migrations`, so a rollback is redeploy the previous tag with migrations off (lesson 20). **Not checked:** that the previous prod tag still exists in the package we pull from. Check it before the release, not after.

- 179 has no schema change, so rollback is **code only and clean** (inferred). Nothing to undo in the database. Data written during the window stays valid.
- Real time cost: lesson 22 measured about 7 minutes per deploy or rollback because of the `bench version` wait. Plan for 7 to 8 minutes.
- Rollback trigger: approvals or the hourly job being refused (OPS-8), or a forged-save test that no longer fails. If 179 is rolled back, the hole is back and Surbhi must be told so in the same message.
- If (a) in OPS-6 ships and a 176 migration misbehaves, rolling back the image does not undo that migration. That is a reason to prefer (b) or a dry run.

### Checks after the deploy (each for the user to approve on dev; production needs its own word)

Name the site, container and image tag in the result. Confirm the pin file, the container image and the file itself, not the green run (all containers in the stack on the same tag, lesson 2). Confirm a worker is alive with `docker top` and `rq:workers`, not `docker ps` (lesson 15).

1. **Forged save refused, over real HTTP.** With a plain Employee login on the dev test site (made-up person, never a real tenant user), `PUT /api/resource/KPI/<name>` setting their own Pending row to Approved. Expect 403, row still Pending in the database, one `SEC-3` line (if the log fix is deployed). Read the row back after.
2. **A real manager approval still works.** A manager approves a report's reading in the portal. Expect row Approved, the KPI's live number moved, the score moved. Read back the stored values. A silent reset passes a test that only checks refusal.
3. **Pending paths still work:** `log_kpi_progress`, `upload_evidence`.
4. **The hourly job** runs once and refuses nothing (OPS-8).
5. **Approver rule:** self, suspended manager, System Manager without an HR role are refused. Done in tests; one live spot check is enough.

### Release path (the user decides each step)

| Step | Who | Gate |
|---|---|---|
| Build and test locally (the engineer's worktree, not the shared bench branch) | engineer | Surbhi approves strategy and the Q1 to Q7 answers first |
| Push to `dev` | Surbhi's word | Wait for CI to finish before any second push (a new push cancels the running one) |
| Dev check, the five checks above | Surbhi | She tests on dev |
| `main` | **Surbhi's word, and the night window (IST)** | OPS-6 decides what goes. The workflow that runs is the one on `main`, so a `deploy.yml` change on `dev` does nothing for it (lesson 14). Check disk headroom before the pull (lesson 16). |
| The DPA line 658 wording | Surbhi | Correct only after this is live on main, not before |

### Subtract pass

Removed from my own draft: a new alert or dashboard for refusals (the existing log and Error Log are enough at this size); a load test (one compare per save, the engineer's reading; **not measured**, nothing here misses the NFR budget on suspicion). Nothing else removed. I added no container, queue, job or cache.

### What I could not check

Production's Frappe version (engineer read v16.33.1 on the local bench). Whether any tenant has tenant-made permission rows on KPI or Individual Goal. Whether `REHEARSAL.md` covers a hotfix branch. The size of the Q1 behaviour change for tenant users.

---

## §5 Release readiness — 15 Dec 2026 (hotfix to `main`, by Surbhi's choice)

Author: `hrms-devops-engineer`. Advice only; every Decision cell is blank for Surbhi. Risk tier 1.

**What I read (all read-only git and `gh`; no bench, dev site or production touched; I ran no tests):**
`origin/main` `c9c4c3c2d`, `origin/dev` `847ed447f` (both fetched 15 Dec); dev branch `slice/179-kpi-self-approval-block` tip `a209be4da` (6 commits above `847ed447f`); hotfix branch `hotfix/179-kpi-self-approval-block` tip `bb7fcd92f` (6 commits above `c9c4c3c2d`); `03-implementation-notes.md`, `04-test-report.md`; `.github/workflows/build-image.yml`, `deploy.yml`, `ci.yml`. I did **not** re-read `DEPLOYMENT_RUNBOOK.md`, `REHEARSAL.md` or `deploy/server.env`.
`git merge-tree --write-tree` wrote tree objects into the object store (no branch, no file, no worktree changed). One scratch commit `fec00038b` exists as a loose object; `git gc` removes it.

### Verdict: READY WITH CONDITIONS

Nothing blocks a hotfix. Seven conditions are in "Conditions before the push" below. The two that matter most: **(1) Surbhi must say yes to the main-only `create_checkin` change, because without it the lock refuses every goal check-in on main** (proven by the test engineer's break test, 04 section 6); **(2) CI must be run by hand on the hotfix branch and be green before anything is pushed to `main`**, because a push to `main` deploys when Build Image ends, not when CI ends.

### What the hotfix changes on production (proven from `git diff --name-only origin/main hotfix/...`)

15 files: 6 app files (`approval_lock.py` new, `hooks.py`, `controllers/goal.py`, `controllers/evidence.py`, `goals_api.py`, `performance_api.py`), 7 test files, `demo/seed_goals.py`. **No** JSON, patch, CSV, `patches.txt`, Dockerfile, compose, workflow or nginx file (checked with a grep over both diffs: only `hooks.py` matched, and that is Python). **No JS**, so no `bench build` and no assets to compare. **Proven.**

### Migration: none from 179

- No DocType JSON, no Custom Field, no patch in either branch's diff (proven). `hooks.py` changes only `doc_events` (adds the guard to KPI and Individual Goal). **Proven.**
- The automatic deploy still runs `bench --site all migrate` (`deploy.yml` plan step sets `migrate=true` for every automatic run; proven). Expect "nothing to change" for KPI and Individual Goal. **Inferred**, because I did not run it. Read the migrate log after the dev deploy.
- Production has had no schema difference from main for 179, so **no `REHEARSAL.md` dry run is needed for 179 alone** (my judgement; Surbhi may still want it). It is needed for Release A (176 has real migrations).

### How the hotfix reaches `main`

| Question | Answer | Label |
|---|---|---|
| Fast-forward or merge? | **Fast-forward.** `git merge-base --is-ancestor origin/main hotfix/...` is true: the hotfix branch is `main` plus 6 commits, and `main` has not moved since. No merge commit, no PR. Push the exact SHA: `git push origin <sha>:refs/heads/main`. A plain push refuses if `main` moved; never force. | proven |
| What does the push start? | Build Image fires on a push to `dev`, `test` or `main` (`build-image.yml`), builds `prod-<first 7 of the SHA>`. Deploy fires when Build Image **completes with success** (`workflow_run`), and for `main` deploys to production with `migrate=true`. | proven |
| Will Build Image skip it? | No. It skips only when every changed file is under `docs/**`, `.claude/**`, `mobile/**` or root `*.md`. The hotfix changes `.py` files. | proven |
| The timing trap | Build Image does not wait for CI. A push to `main` starts both at the same moment; the deploy finishes first (about 17 min against 30 min, measured by the 178 notes on 21 Nov; I did not re-measure). So CI after the push is too late to stop anything. | proven (workflow) / measured earlier (times) |
| Does the workflow that runs come from the hotfix branch? | No. A deploy's workflow file is the one on `main` (lesson 14). The hotfix touches no workflow, so this does not matter here. | proven |
| Does pushing the hotfix branch itself deploy anything? | No. Build Image and CI `push:` triggers list only `dev`, `test`, `main`. A `hotfix/*` branch push starts nothing. | proven |

### Running CI on the hotfix first (OPS-29, which Surbhi agreed)

`ci.yml` has `workflow_dispatch` (proven). A manual run needs the branch to exist on `origin`, so the hotfix branch must be pushed once (step 2 below). That push builds and deploys nothing. Wait for green on the exact SHA you will push to `main`. If the SHA changes (for example the `-x` rewrite below), CI must run again on the new SHA.

Local result so far: 29 modules plus `alvoraa_goals` green on the hotfix branch, the main-only test green (04 section 1). The test engineer did **not** run the rest of `alvoraa_portal` (about 250 modules, six CI shards). **CI by hand is the only run of those.** One module, `test_proof_file_guards_alv636`, failed 3 errors for the engineer and passed 15 for the test engineer on the same code: cause not proven (04 section 3). If it fails in CI, read the error before calling it noise.

### Will Release A conflict on the 179 files? (reasoned from the real diff, then tested with `git merge-tree`)

**Yes, once, on one file, and only because of the main-only commit. It is not a problem with the 179 code itself.**

- 12 of the 14 shared files are **byte-identical** between the hotfix tip and the dev branch tip (proven file by file with `git diff <hotfix>:<file> <dev>:<file>`): `approval_lock.py`, `evidence.py`, `goal.py`, `performance_api.py`, all test files, `seed_goals.py`. Git merges identical changes on both sides without conflict even though the SHAs differ.
- `hooks.py` differs only by two lines slice 176 adds (`Goal Check-In` permission hooks). `git merge-tree` of hotfix + dev branch reports "Auto-merging hooks.py", no conflict. Proven.
- `goals_api.py` **conflicts**: `merge-tree` reports `CONFLICT (content)`. Cause: `fa2c6f759` edits three lines inside `create_checkin`; slice 176 on dev **deletes the whole function**. Proven.
- **Control run:** I built a scratch commit that is the hotfix **without** `fa2c6f759` and `fa6139a65`, and ran `merge-tree` against the dev branch: **no conflict at all.** Proven. So the single conflict is the main-only commit.
- **Resolution at Release A (inferred, simple):** take dev's version of `goals_api.py` (function gone) **and delete `test_self_approval_block_179_main.py`**. That test calls `goals_api.create_checkin`, which will no longer exist, so it would fail in CI if left. **The merge will not warn about that file; git merges it cleanly because dev never touched it.** This is the likeliest silent trap: write it into the Release A plan.
- `demo/pp_jewellers/seed_performance.py`: the dev commit edits it, `main` holds an empty stub under `merge=ours`. `merge-tree` ignores the driver and says "auto-merging". The real merge needs `git config merge.ours.driver true` (CLAUDE.md section 5) so the stub stays. Not 179-specific. Not run with the driver.
- **OPS-28 check:** no `-x` trailer on the hotfix commits (proven: 0 of 6 carry "cherry picked from"). Git does not need it to merge. The trailer only helps a human find the original. See OPS-12.

### Items

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-9 | **Surbhi decides the main-only `create_checkin` change (`fa2c6f759`, `fa6139a65`) before any push.** Recommend yes. | Break test: with the lock and the old `create_checkin`, every check-in on main is refused (04 section 6; proven by that test failing, not by me). It also changes what users see: a typed % no longer moves the goal. Tell tenant HR first. | Yes: ships a visible change she has not seen. No: every portal check-in on production fails with a refusal. | Recommend, P1 | |
| OPS-10 | **Run CI by hand on the pushed hotfix branch, green on the exact SHA, before the push to `main`.** | Whole `alvoraa_portal` suite never ran locally. Deploy does not wait for CI. | Production deploys code CI would have rejected. | Recommend, P1 | |
| OPS-11 | **Push to dev first and test there (checks below), then hotfix.** Dev carries 176; the hotfix does not, so dev proves the code, not the hotfix bundle. CI on the hotfix branch is the proof of the bundle. | Say this plainly to Surbhi: a green dev does not prove main's version. | A hotfix passes dev and fails on main code. | Recommend, P2 | |
| OPS-12 | **Optional: reword the 4 cherry-picked hotfix commits with `-x`** (OPS-28). Costs new SHAs, so CI must be run **after** the reword. Skip if Surbhi prefers. The merge works without it (proven). | Only a human reading aid. | Slightly harder to trace which commit is which at Release A. | Consider, P4 | |
| OPS-13 | **At Release A: before the merge, run `git diff origin/main origin/dev -- <179 files>` and expect only 176/178 differences; resolve `goals_api.py` to dev's; delete `test_self_approval_block_179_main.py`; set the `merge.ours` driver.** | Reasoned and tested above. | Main-only test fails Release A CI, or the hotfix `create_checkin` edit sneaks back. | Recommend, P2 | |
| OPS-14 | **Check the previous production image tag exists before the push.** Expected: `prod-c9c4c3c`. | See Rollback. I could not check. | Rollback fails when needed. | Recommend, P1 | |
| OPS-15 | **Do not push to `main` in working hours.** Plan the push for the night window (midnight or early morning IST; memory `feedback-main-push-window`). Do not push the hotfix branch to `main` early and rely on "disabling Deploy" to hold it: a disabled workflow is not a reliable hold (lesson). Hold = do not push. | The deploy restarts the backend, and production's last deploy took about 7 minutes of waiting for `bench version` (lesson 22). | Users see a restart mid-day. | Recommend, P2 | |
| OPS-16 | **Read the dev and prod image tags on every container, not the green run** (lessons 2, 3, 15). Commands below. | A green deploy is not a landing. | A worker left on the old image, or a no-op deploy reported as success. | Recommend, P1 | |

### Conditions before the push to `main`

1. Surbhi's yes on `fa2c6f759` (OPS-9).
2. Dev push done and the dev checks below pass.
3. CI by hand green on the hotfix branch on the exact SHA (OPS-10).
4. Previous prod tag confirmed to exist (OPS-14).
5. Disk headroom: the deploy has its own gate before the image pull (`deploy.yml` around the `df -BG` step; proven that it exists, not that it passes today). I could not check production disk.
6. The night window (OPS-15), on Surbhi's explicit word.
7. Nothing else pushed to `main` or `dev` in between (a new push cancels CI; `main` moving makes the fast-forward fail, which is the safe outcome).

### Deploy commands — ALL MARKED FOR SURBHI TO APPROVE. I have not run any of them.

Placeholders: `<WT-DEV>` = `/Users/mac/hr-app/.claude/worktrees/179-kpi-self-approval-block`, `<WT-HF>` = `/Users/mac/hr-app/.claude/worktrees/hotfix-179-kpi-self-approval-block`.

**Step 1 — push to dev [FOR SURBHI TO APPROVE; CLAUDE.md section 1: only on her word].**
```
cd <WT-DEV>
git fetch origin dev
git log --oneline origin/dev..HEAD          # expect the 6 ALV-692 commits, no others
git merge-base --is-ancestor origin/dev HEAD && echo fast-forward-ok
git push origin slice/179-kpi-self-approval-block:dev
```
Then wait for Build Image, CI and Deploy to finish. Do not push again while they run (a new push cancels CI). Build Image makes `dev-<7 chars of the SHA>`. `origin/dev` was `847ed447f` when I read it, so this is a fast-forward unless someone pushed since.

**Step 2 — push the hotfix branch (starts nothing) and run CI by hand [FOR SURBHI TO APPROVE].**
```
cd <WT-HF>
git fetch origin main
git merge-base --is-ancestor origin/main HEAD && echo fast-forward-ok
git rev-parse HEAD                                    # note this SHA
git push origin hotfix/179-kpi-self-approval-block
gh workflow run CI --ref hotfix/179-kpi-self-approval-block
gh run list --workflow CI --branch hotfix/179-kpi-self-approval-block --limit 3
```
Read the result of the run that carries the SHA you noted. Check that the run was found: an empty list is not a pass.

**Step 3 — production [FOR SURBHI TO APPROVE, night window IST, only after steps 1 and 2 are green].**
```
cd <WT-HF>
git fetch origin main
git merge-base --is-ancestor origin/main <SHA-that-CI-passed> && echo fast-forward-ok
git push origin <SHA-that-CI-passed>:refs/heads/main      # never --force
```
Expected: Build Image builds `prod-<first 7 of that SHA>`; Deploy "to production" runs with migrations on. Watch with `gh run list --workflow "Build Image" --branch main --limit 2` and `gh run list --workflow Deploy --limit 3`. A Deploy run for `workflow_run` shows `headBranch main` and main's HEAD even when it is a dev deploy (read from run `49339032072` on 15 Dec: head SHA `c9c4c3c2d` with a job named "Deploy to dev"), so **read the job name ("Deploy to production") and the tag in the log, not the list's SHA column**.

### Checks after the deploy

**Prove the landing three ways (lesson 2, 3, 16). Each command for Surbhi to approve; on prod, read-only and only on her word. Use `<server>` from your own notes; I did not read `deploy/server.env`.**

| Stack | Pin file | Container | File itself |
|---|---|---|---|
| dev (`devstack-*`) | `.image.dev.env` holds `dev-<sha>` | `docker ps --format '{{.Names}} {{.Image}}'` for `devstack-`: every app container (backend, scheduler, each worker) on the same tag | `docker exec devstack-backend-1 find / -name approval_lock.py -path '*alvoraa_goals*'` returns one hit [path inside the image not checked by me] |
| production (`compose-*`) | `.image.env` holds `prod-<sha>` | same, for `compose-` | same, `compose-backend-1` |

Also: `docker top` on each worker and the `rq:workers` registration, not `docker ps` alone (lesson 15). No JS changed, so there is no `assets.json` comparison to do. nginx file untouched (no `deploy/` change, proven), so no nginx test is needed beyond Deploy's own gate.

**The four HTTP checks (OPS-8's partner; made-up person on a demo or test site only, never a real tenant user; each should be 403 and the stored value read back unchanged):**
1. `PUT /api/resource/KPI/<name>` setting the employee's own Pending reading to Approved.
2. `PUT /api/resource/Individual Goal/<name>` setting `progress_pct` on a draft goal.
3. `frappe.client.set_value` on the KPI's `actual_value`.
4. `frappe.client.save` with a forged `Approved` row.
Evidence: these four map to the test engineer's HTTP tests (04 section 2). Test-engineer note: for a **submitted** goal, Frappe itself refuses the PUT, so check 2 must use a draft goal or it proves nothing about our guard. **Danger on production:** if the guard were missing, these requests would write. So on production run them only on a throwaway KPI on a demo site, and only if Surbhi names the site. I have **not checked** which production site is a demo.

**Behaviour checks (human, 04 section 9, H1 to H4):** reading waits, number does not move; manager approves and the number moves (this is the check that proves nothing silent broke); wrong people refused; forged Desk save refused.

**OPS-8 hourly job.** After the first hourly run following the deploy: read the Scheduled Job Log for `recalculate_all_progress` (name not re-checked in the code; look it up in `alvoraa_goals/hooks.py` `scheduler_events`) and the Error Log for lock refusals not from a test. Do it on dev first, then on production. The security log has been 0 bytes on some stacks (memory ALV-391; fix on dev, not re-checked); the Error Log is the safer place to look. If the job shows a refusal, roll back (below) and tell Surbhi the hole is open again.

**Old data:** the lock does not find forged rows already stored (OPS-5). That query is separate and needs her word per tenant.

### Rollback

- **Previous production tag:** inferred `prod-c9c4c3c`. Evidence: Build Image succeeded on `main` at `c9c4c3c2d` on 12 Dec 17:33 UTC, and a Deploy run with job "Deploy to production" succeeded on 12 Dec 17:52 UTC (read with `gh run list` and `gh run view`); `main`'s HEAD is still `c9c4c3c2d`, so nothing newer has deployed to production. **Proven that the build and deploy succeeded. Not checked: that the tag still sits in the `alvoraa-app` package.** `gh api user/packages/container/alvoraa-app/versions` answered 403 "need at least read:packages scope" for the current login. Options: Surbhi runs `gh auth refresh -s read:packages` and then I list the tags, or she looks at the package page on GitHub. Production pulls only during a deploy (lesson 20), so a tag missing from the package means the rollback pull fails.
- **Command [FOR SURBHI TO APPROVE]:**
  `gh workflow run Deploy --ref main -f environment=production -f image_tag=prod-c9c4c3c -f run_migrations=false` (input names read from `deploy.yml`: `environment`, `image_tag`, `image_package` default `alvoraa-app`, `run_migrations`). Then run the same three-way landing check, expecting `prod-c9c4c3c`.
- **Time:** plan about 7 minutes (6 min 54 s on dev, 7 min 09 s on production, read from run logs on 22 Sep; not re-measured today). Not instant.
- **Data:** no schema change, so nothing to undo in the database. Rows written during the window stay valid.
- **The cost of rolling back:** the self-approval hole is open again. Say so in the same message to Surbhi.
- **A git revert is the slower path** (needs a new push and a build). Use the redeploy.
- **Roll back if:** the hourly job or a real manager approval is refused; any container left on the old tag; forged-save check returns 200.

### Monitoring and capacity

- No new alert, dashboard or container. The guard logs one `SEC-3` line per refusal with no name or value (R9, proven for the arguments passed to the logger, not for the file). Existing logs and Error Log are enough at this size.
- Capacity: one compare per KPI or goal save, 3 to 4 single-row reads per approval (engineer's reading; **not measured**, nothing here misses the NFR budget on suspicion). Do not deploy at month-end close for payroll if avoidable: not an ops reason, a "fewer things moving at once" reason. **Estimate.**
- Watch for a flood of 403s from the portal in the first day (a writer nobody walked). The engineer walked W1 to W5, `create_checkin` (main-only fix) and the hourly job. Anything else that writes `progress_pct` or `actual_value` without the flag will be refused loudly.

### What I could not check

- Whether `prod-c9c4c3c` exists in the package (token scope).
- Production's Frappe version, production disk headroom, which production site is a demo.
- Whether any other main-only code writes `actual_value`, `progress_pct` or approval fields (the engineer walked the writers; I did not grep `origin/main` myself). **Recommend the reviewer or engineer confirms with one grep on the hotfix tree.**
- The real merge at Release A (I tested with `merge-tree` and a scratch commit, not with `git merge`).
- CI result on the hotfix branch (not run).

### Subtract pass

Removed from my own draft: a separate "dry run on a production copy" step for the hotfix (no schema change, so it adds nothing; kept for Release A); a new alert for refusals; a load test; a nginx test run (no `deploy/` file touched). Kept the three-way landing check and the CI-by-hand step because each guards a failure that has cost a day before.
