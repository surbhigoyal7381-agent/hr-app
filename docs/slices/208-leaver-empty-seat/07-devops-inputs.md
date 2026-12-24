---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 07-devops-inputs
author: hrms-devops-engineer
risk tier: 1
---

# 208 - DevOps inputs

**Release order: not to DTC production before the ALV-791 nightly job is in the same build.** Without it a person marked Left with a last day still to come keeps the seat until somebody frees it by hand.

**§1 Brief, §2 Design, §3 Requirements and §4 Strategy were never written.** This file starts at §5.

## §5 Release readiness - 25 Dec 2026

Read: worktree `alv-793-leaver-empty-seat`, head `0af936a0`, on `origin/dev` `f8ad2925`. No container was started, no server touched, no test run.
Labels: **proven** = I read or ran it today. **inferred** = follows from what I read. **not checked** = said so.

### Verdict

**Ready with conditions for dev. Not ready for DTC production.** The nightly job it depends on is not built.

### The example

Zoya in HR marks Anil as Left. His last day was last week.

1. Today: Anil stays on the chart and his seat reads full.
2. After: the same Save ends his seat (about 11 more database reads and writes). The seat reads Vacant.
3. If Anil's last day is next week, nothing is written. A nightly job must free the seat later. **That job does not exist yet.**

| Who | Today | After |
|---|---|---|
| Zoya (HR) | leaver stays in the seat | seat empties on Save (past last day only) |
| Anil | name and photo stay on the chart | gone; history kept |
| Sunita (joiner) | waits in the "In no seat" tray | seated if exactly one plain seat fits |
| Staff at clients with no positions | - | nothing they see changes |

### Bad news first

1. **No nightly job on dev (proven).** `origin/dev` has only ALV-791's wording changes (`221e8057`, `e6f77bf1`). Nothing there calls `free_seats`. Her ALV-791 decision 3 (read in `e6f77bf1`): the job is "not built; waits for slice 208 on dev".
2. **Once 208 is on dev, the next dev-to-main release carries it to production (inferred from how releases are made).** Either the job lands before that release, or the release leaves 208 out, or she accepts the gap in writing. The gap: a future-dated leaver stays on the chart, which is today's behaviour.
3. **A dangerous old branch exists (proven).** Local branch `alv-791-chart-leavers` (`259b9383`) holds a second, different leaver job and Employee hook in the same two places. It ends seats of Active people with a past last day and writes no history row. It must not be merged.
4. **The job's first run on DTC would do the leaver half of the one-time step by itself (inferred; job not built).** If it calls `free_seats` for Left people, it ends or deletes their links before she reads the sheets, with no undo file. If it selects by date only, it also ends the seats of 2 Active people (24 Dec extract, from `free_seats`' own warning).
5. **The script changed after the reviews (proven by commit order).** The manager-seat rule and the D5-D8 fixes came after `05` and `06`. `04` found D5-D7 failing; I found no independent re-check of `97e6c013` in the slice documents.
6. **Apply must run the same calendar day as the dry run (proven by reading).** The date is part of the fingerprint. Next day, apply is refused.

### Schema, patches, hooks, cost

- No DocType, field, patch, job, queue, asset or setting changes (proven, diff). `bench migrate` is not needed for schema. The automatic deploy runs it anyway and then clears the cache.
- **Hooks are cached. A rollback with migrations off would not clear that cache** (proven in `deploy.yml`: `clear-cache` sits inside `if MIGRATE`). Old code could then be told to call a function it does not have, and Employee saves would fail (inferred). Roll back with migrations **on**.

| Action (engineer and tester, `test_site`, round 1; I did not re-measure) | Queries before / after |
|---|---|
| Ordinary Employee save | 19 / 19 |
| Mark Left, 1 seat / 3 seats | 26 / 37 and 26 / 49 |
| New joiner, client has no seats | 23 / 24 |
| New joiner, one seat fits | 20 / 35 |

- Against `nfr-budget.md`: the cost grows with the seats one person holds, not with headcount, so it meets "no query inside a loop over people". Added time was 28-48 ms on a loaded Mac, far under 500 ms. No performance change recommended.
- Bulk import (estimate): 1,000 Left rows about 11,000 extra queries; 1,000 joiners who each fit a seat about 15,000. Imports run row by row in the background. Joiners take seats first come, first served.
- The hook runs in a savepoint and cannot fail a save (proven, code). A failure shows only as an Error Log row, "Leaver's seats not ended" or "Hire not placed in a seat".

### CI

CI runs on pushes and pull requests to `dev`, `test`, `main`, and by hand (proven, `ci.yml`).

| Test file | Tests (`def test_` count) | CI runs it? |
|---|---|---|
| `test_leaver_seat_208` | 35 | yes |
| `test_leaver_seat_208_qa` | 36 | yes |
| `test_seat_script_alv793` (finds the script through `GITHUB_WORKSPACE`) | 13 | yes |
| `test_seat_script_alv793_qa` | 17 | yes |
| `test_portal_security_010` (changed) | - | yes |

- All sit in `alvoraa_portal`, which CI splits into 6 parts. Which part takes which file: not checked.
- **CI does not run the `hrms` org-structure tests** (proven: for `hrms` it runs 6 pay doctypes only). So `test_company_scope_194`, `test_cover_policy`, `test_metrics`, `test_org_structure`, `test_reach`, `test_register_194` and `test_register_fill_194` must be run locally at the final head.
- Time (measured, last green `dev` run on `f8ad2925`): about 49 minutes wall, about 220 runner-minutes. The new tests add some; not measured.
- A `ci/...` branch does **not** start CI on push. It must be started by hand. It builds no image and deploys nothing (proven: `build-image.yml` lists only `dev`, `test`, `main` and tags). A hand-started run secret-scans only the last commit; the `dev` push scans all of them.

**MARKED FOR THE OWNER TO APPROVE** (tests only):
```
git push origin slice/alv-793-leaver-empty-seat:ci/alv-793-slice208
gh workflow run CI --ref ci/alv-793-slice208
gh run list --workflow ci.yml --branch ci/alv-793-slice208
# after it is green:
git push origin --delete ci/alv-793-slice208
```

Privacy check before any push (proven): 117 full names and 188 employee ids from the 24 Dec DTC sheets, searched in every commit of this branch: 0 found. The name the review flagged is not in the history.

### Rollout

**Local.** (1) CI run above green. (2) `hrms` org tests green at head. (3) Independent re-check of the script fixes.

**Dev.** Push to `dev`; the deploy is automatic. **MARKED FOR THE OWNER TO APPROVE:** the push itself (rebase, then fast-forward). Checks after, read-only, also for approval (`$SERVER` = the Tailscale SSH target):
```
ssh $SERVER 'docker ps --filter name=devstack- --format "{{.Names}} {{.Image}}"'          # all app containers: same dev-<sha>
ssh $SERVER 'cat /var/www/html/hr-app/deploy/compose/.image.dev.env'
ssh $SERVER 'docker exec devstack-backend-1 grep -n free_seats_of_leaver /home/frappe/frappe-bench/apps/hrms/hrms/hooks.py'
```
Then by hand on a dev site with positions, made-up people: mark one Left with a past last day (seat reads Vacant; past date still shows them); mark one with a future date (nothing changes); add one joiner to a plain seat and one to a manager's seat (second waits in the tray); check Error Log for the two titles.

**Rehearsal of the script on a copy of DTC data.** Whether dev holds a DTC-shaped site: not checked. If not, restoring a DTC dump into a throwaway site (`REHEARSAL.md` steps 3-5) moves personal data and needs her yes. Run it with no scheduler and email muted. Then run the script commands below against that container and site: dry run, apply, check, undo, apply again.

**Main.** Only on her word, with the nightly job on the same build. The `production` environment has `required_reviewers` and `branch_policy` (proven, GitHub API today), so the deploy waits for an approval. Same checks with `compose-` and `.image.env`. Note: run `51636949183` (25 Dec release) was still waiting for that approval when I looked.

### One-time script runbook - every command MARKED FOR THE OWNER TO APPROVE

Nothing is copied with `docker cp` or `scp`. The script is fed on stdin, the pattern this repo already uses. The script is not in the image (proven, `Dockerfile`). Run from a Mac checkout at the released commit.

Notes first:
- `--out-dir` must be outside `/home/frappe/frappe-bench`, or it refuses (checked locally: fed on stdin, the script treats the folder above `sites` as "the repository"). Use `/tmp/alv793`.
- **`/tmp` is lost when the container is replaced by any deploy.** Copy the folder off after the dry run and again after apply.
- The dry run needs none of the new code (proven, only apply imports it). She can read sheets before the release. Apply needs a fresh dry run that day.
- `<site>` and `<company>`: not checked. Read them first.
- To leave someone out, use the skip file. The script does **not** read marks made in the sheets.
- Sheets hold real names. In the container: `frappe` user and anyone with docker on the server. On the Mac: her user only (`umask 077`). Proposed, undecided: delete after 30 days.

```
# 0. which build, which site
ssh $SERVER 'docker ps --filter name=compose- --format "{{.Names}} {{.Image}}"'
ssh $SERVER 'docker exec compose-backend-1 ls /home/frappe/frappe-bench/sites'

# 1. dry run (changes no data)
ssh $SERVER 'docker exec -i -w /home/frappe/frappe-bench/sites compose-backend-1 ../env/bin/python - --site <site> --company "<company>" --out-dir /tmp/alv793' < scripts/alv793_seat_the_unseated.py

# 2. bring the sheets to the Mac
( umask 077; mkdir -p ~/hrlocal-data/alv793-prod; ssh $SERVER 'docker exec compose-backend-1 tar -C /tmp -cf - alv793' | tar -C ~/hrlocal-data/alv793-prod -xf - )

# 2b. only if she leaves people out: one Employee ID per line, then repeat 1 and 2 with --skip-file /tmp/alv793-skip.txt
ssh $SERVER 'docker exec -i compose-backend-1 sh -c "umask 077; cat > /tmp/alv793-skip.txt"' < ~/hrlocal-data/alv793-prod/skip.txt

# 3. backup, straight before apply (database)
ssh $SERVER 'docker exec compose-backend-1 bash -lc "cd /home/frappe/frappe-bench && bench --site <site> backup"'

# 4. apply, same day, same options as the last dry run
ssh $SERVER 'docker exec -i -w /home/frappe/frappe-bench/sites compose-backend-1 ../env/bin/python - --site <site> --company "<company>" --out-dir /tmp/alv793 --apply' < scripts/alv793_seat_the_unseated.py

# 5. step 2 again, at once: this brings back undo.json
#    One folder takes one run: a second apply into /tmp/alv793 is refused. For another run use a new folder (for example /tmp/alv793-b), dry run first.

# UNDO (needs no new code)
ssh $SERVER 'docker exec -i -w /home/frappe/frappe-bench/sites compose-backend-1 ../env/bin/python - --site <site> --company "<company>" --out-dir /tmp/alv793 --undo' < scripts/alv793_seat_the_unseated.py
# if /tmp was lost, put the folder back first:
tar -C ~/hrlocal-data/alv793-prod -cf - alv793 | ssh $SERVER 'docker exec -i compose-backend-1 tar -C /tmp -xf -'

# when accepted: clear the server copy
ssh $SERVER 'docker exec compose-backend-1 rm -rf /tmp/alv793 /tmp/alv793-skip.txt'
```

The backup stays on that server only (ALV-797). The undo file is the way back; the dump is the last resort, and restoring it loses the day's other work.

**Check after apply:** the output line shows `existing_positions_changed_beyond_seats: []`; its counts match `summary.txt`; a second dry run into `/tmp/alv793-check` shows 0 leavers, 0 new positions, 0 to seat; HR opens two branches on the chart; sheet 7 is handed to HR; Error Log has nothing new. Run in a quiet hour. Apply took 3.9 s on invented data of DTC's size (`04`).

### Rollback

- Code: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<previous> -f run_migrations=true` (production: `environment=production`, `prod-<previous>`). **MARKED FOR THE OWNER TO APPROVE.** Read the previous tag from the pin file **before** releasing. Whether that tag is still in the package: not checked.
- Data is not reverted by code. Seat links the hook ended stay ended (reopen by hand in Desk). Never-held links it deleted are in Deleted Documents. Joiner seats stay (their reason reads "Seated on joining by designation and branch (ALV-793)"). The script's positions and links stay until `--undo`. All are ordinary records the old code can read (inferred).

### Overlap with unmerged work (proven for committed and uncommitted files in this repo's worktrees)

| Work | Shared file | Result |
|---|---|---|
| `alv-791-chart-leavers` | `register.py`, `hooks.py` | same places, different behaviour. Do not merge |
| `slice/205-leaver-hr-access` | `register.py` (`_scope`, other lines) | trial merge: `register.py` merges cleanly; its one conflict is `run_dom_tests.js`, which 208 does not touch |
| `slice/202-retire-old-goal-review-parts` | `hooks.py` (other sections) | trial merge clean |
| `alv-789-away-reason-times` | none | - |

Nothing else found touching `hiring.py`. Other machines or sessions not on this Mac: not checked.

### Recommendations (advice; she decides)

| ID | Level | Recommendation | Why | Cost of ignoring | Advice | Decision |
|---|---|---|---|---|---|---|
| OPS-1 | P1 | Keep 208 off `main` until the nightly job is on `dev`, or accept the gap in writing | her rule; shared releases | future-dated leavers stay on DTC's chart | Recommend | |
| OPS-2 | P1 | Tell the ALV-791 author: build on 208's `free_seats`, select **Left** people only, and do not use `259b9383` | items 3 and 4 above | Active people lose seats; DTC links changed before she reads the sheets | Recommend | |
| OPS-3 | P1 | Run the CI branch and the `hrms` org tests at head before the `dev` push | CI skips the `hrms` tests; head not proven by me | a red `dev` blocks everyone | Recommend | |
| OPS-4 | P1 | Independent re-check of `97e6c013` (script, Tier 1) before any production apply | writes production data | a wrong undo or wrong seats | Recommend | |
| OPS-5 | P1 | Roll back with migrations on | cached hooks | Employee saves may fail after rollback | Recommend | |
| OPS-6 | P2 | Follow the runbook: same day, copy sheets and undo file off, backup first | `/tmp` and fingerprint | no undo; refused apply | Recommend | |
| OPS-7 | P3 | Once a week for a month, count Left people with an open seat link, and read the two Error Log titles | hook failures and `db_set` status changes are silent | stale seats unnoticed | Consider | |

Gaps: script sheets in `/tmp` - acceptable simplification (copied off). Backups only on the server - dangerous debt already logged as ALV-797, not new here.

**Subtract pass:** I left out a new alert, a new job, a query budget test, and putting the script in the image. None is needed to meet the requirement.

### Not checked

Any test on this head; CI part placement; dev's site list and whether one has DTC data; DTC site and company names; what is deployed on either stack now; that the previous image tags still exist; that the container's Python treats a stdin script like my Mac's did; the browser; the time the daily scheduler runs on DTC.
