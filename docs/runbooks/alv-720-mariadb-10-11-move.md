# ALV-720 — move MariaDB from 10.8 to 10.11 LTS (release plan)

Written 21 Dec 2026 by the DevOps agent. **Advice only. Nothing in this file has been run.**
Every command that changes a server needs the user's explicit word first. The Decision
column is for the user.

Labels: **proven** = read in a file or a source this session. **inferred** = follows from
something proven. **estimate** = a guess with its basis. **not checked** = I could not
check it.

What I read: `origin/dev` after `git fetch` (not the shared checkout, which is stale) —
`deploy/compose/docker-compose.app.yml`, `docker-compose.devstack.yml`,
`.github/workflows/deploy.yml`, `scripts/prove_backup_restores.sh`,
`scripts/check_workers.sh`, `docs/runbooks/2026-09-production-release.md` §3.2,
`deploy/Dockerfile`. I did not touch the server.

---

## 0. Answer first

**1. Production will be down about 10–15 minutes, in one break.** (estimate: dev's
measured numbers must replace this, scaled by 2.3 / 1.8 = 1.3.) The cold copy is about
5–8 minutes and the database swap about 4–7 minutes, and they run back to back inside
one window, because the deploy waits for a human to approve it (see point 3). I have not
measured a normal production deploy's own down time.

**2. The rollback is the cold copy, and I adopt your suggestion.** MariaDB does not
support going back a major version once it has opened the data. A copy of the stopped
volume does not depend on the restore path that ALV-720 says is broken. **But a copy is
only a good rollback while few people have written since it was taken.** After that the
rollback is the deploy's own dump, through the old `grep -v` filter (section 7).

**3. A push to `main` does NOT deploy by itself — it waits for a human to approve.**
**Proven** (21 Dec 2026): `gh api repos/surbhigoyal7381-agent/hr-app/environments` lists
the `production` environment with protection rules `required_reviewers,branch_policy`.
(`mobile-pilot` has the same; `dev` and `test` have none.) An earlier draft of this plan
assumed there was no pause and split the work into two outages. That was wrong. The
pause is real, so the cold copy is taken during it, after the push and before approving
the deploy — one window, and no gap in which writes can be lost.

**4. Rolling back the image tag does not roll back the database version.** Both compose
files say `mariadb:10.8` (proven) and the deploy checks out the branch's compose file on
the server. After a volume swap-back, a deploy from `main` would start 10.11 against the
old data and upgrade it again. A real rollback needs a **revert commit on `main`**. Write
it in advance and keep it unpushed.

**5. The filter must stay in `prove_backup_restores.sh` until production has moved and
run on 10.11 for a while** (section 6). Taking it out early can block a production
deploy, or a rollback.

---

## 1. Approach, on the cost ladder

Rung: **configuration.** One word changes in two files (`image: mariadb:10.8` becomes the
10.11 pin). No new container, job, volume or tool. Rejected cheaper rung: do nothing and
keep the `grep -v` filter. That works, but every restore by hand, and `bench restore`
itself, stays broken on an 11.8 client — which is ALV-720.

Rejected as over-engineered: `mariadb-backup` (online physical copy), a replica to
promote, a blue/green second database, `MARIADB_AUTO_UPGRADE`.

| Item | Where | Notes |
|---|---|---|
| Production DB image | `deploy/compose/docker-compose.app.yml:145` | proven. Production overlay `docker-compose.nginx-multienv.yml` defines only `nginx` (proven), so production uses these flags. |
| Dev DB image | `deploy/compose/docker-compose.devstack.yml:40` | proven. The dev overlay **redefines** `mariadb`, so dev uses its own flag list. |
| Pin file | `.image.env`, `.image.dev.env` | proven: hold the app image only. They do not hold the DB version. |

---

## 2. Facts that decide the plan

### 2.1 One hop, no intermediate version — inferred

MariaDB's own docs say a trivial upgrade from any earlier version to the latest is
expected: swap the binaries, then run `mariadb-upgrade`
(<https://mariadb.com/docs/server/server-management/install-and-upgrade-mariadb/upgrading/platform-specific-upgrade-guides/upgrading-on-linux/upgrading-between-major-mariadb-versions>).
I could not open a 10.8-to-10.11 page; the search found the 10.6-to-10.11 page for the
list of incompatible changes. 10.8 and 10.11 share the new InnoDB redo-log format
(from 10.8), so no log conversion is needed. **Inferred** — the dev rehearsal is the
proof. **Not checked:** the 10.6-to-10.11 incompatible-changes list against our tables.

### 2.2 `mariadb-upgrade` — run it by hand, once, right after the first start

- The official image does not run it unless `MARIADB_AUTO_UPGRADE` is set (Docker Hub
  page, read 21 Dec; it says the variable "will run the mariadb-upgrade, if needed", and
  is unset by default).
- Recommend the explicit command, not the env var. It is one visible step, it prints its
  result, and it adds no new setting to the compose file.
- It runs against a live server, table by table. Estimate 1–3 minutes at 2.3 GB.
- Docs: after `mariadb-upgrade` an in-place downgrade is not possible; MariaDB's fallback
  is a logical dump (downgrade guide, search result 21 Dec). Our rollback is the cold
  copy, so this does not hurt us.

### 2.3 Flags in the `command:` — each one checked

| Flag | Still valid on 10.11? | Still needed? | Action |
|---|---|---|---|
| `--character-set-server=utf8mb4` | yes (inferred, long-standing) | yes, Frappe needs it | keep |
| `--collation-server=utf8mb4_unicode_ci` | yes (inferred) | yes | keep |
| `--skip-character-set-client-handshake` | yes (inferred) | yes, it is what makes the first two bite | keep |
| `--skip-innodb-read-only-compressed` (production only) | the variable exists on 10.6+; a 10.11 default **not checked** | **not checked.** 10.6 made COMPRESSED tables read-only by default and MDEV-27736 proposed changing that default | keep. Do not change flags in the same move. |
| `--innodb-large-prefix=1` (dev only) | **a 10.6 changelog lists this variable as removed** (MDEV-23397, search result). Dev runs 10.8 today, so the server evidently starts with it | no | keep for the move. Read `docker logs devstack-mariadb-1` for "unknown variable" before and after. Removing it is a separate clean-up. |

Why keep unknown flags: the smallest move is one change, the version. If a flag is
unknown, MariaDB prints a warning and starts (inferred from dev surviving on 10.8 with a
variable removed in 10.6). The rehearsal in 4.5 tests this directly.

**The gap:** the dev rehearsal exercises dev's flag list, not production's. Step 4.5
closes it.

### 2.4 Which patch to pin — recommend a tag plus a digest

- Must be **10.11.6 or newer** for `NOTE_VERBOSITY` (your fact). Pick the newest 10.11
  patch the registry offers on rehearsal day. I did not look it up, so I name no number.
- Recommend `image: mariadb:10.11.20@sha256:c337adf7a93246ddfda55015e45c8c7a0c7cb04674e4fcde7f8c471dd4f1cf71`. Same reason as the bench image
  pinned this week (`deploy/Dockerfile` line 49 is `frappe/bench:v5.32.0@sha256:…`,
  proven): what you rehearsed is what runs.
- It matters more here than for the bench image. **The deploy runs `$DC pull` every time
  (proven: `deploy.yml` ~line 520).** With a floating `10.11` tag, a new patch arrives on
  some ordinary deploy, `up -d` recreates the database for it, and nobody planned it.
- Cost: a manual bump for security patches. One line in two files, a few times a year.
  Not a programme.
- Read the digest on the server after pulling it for the rehearsal:
  `docker image inspect --format '{{index .RepoDigests 0}}' mariadb:10.11.20`.
  Write that value into both files. Read the files back afterwards.

### 2.5 Two things in the deploy that bite this move

1. **One checkout serves both stacks.** `deploy.yml:417` runs `git checkout --detach
   origin/<branch>` in `/var/www/html/hr-app`. A dev deploy leaves the checkout on dev's
   commit. The "Prove the backup" step runs the script **from the checkout as the last
   deploy left it, before the new checkout** (proven: the step at ~line 361–369 reads
   `/var/www/html/hr-app/scripts/prove_backup_restores.sh`; the checkout is at line 417).
   So a production deploy can run the script version from a *dev* commit.
2. **The backup step needs the stack running** (it execs into `backend`). So the cold
   copy cannot be slipped between the backup and the swap *inside* the workflow. It goes
   in the approval pause instead: push, let Build Image finish, take the copy while the
   Deploy job is still waiting for a reviewer, bring the stack back up, then approve. The
   copy therefore sits immediately before the swap, with no window of lost writes.

---

## 3. Order of work

| # | Stage | Who | Needs the user's word |
|---|---|---|---|
| 1 | Edit both compose files on a slice branch, locally. Do not push. | engineer | no (local) |
| 2 | Prepare the revert commit for `main`, unpushed. | engineer | no |
| 3 | Dev rehearsal (section 4). Includes the push to `dev`. | user decides; steps below | **yes — push to dev** |
| 4 | Release go/no-go on dev's numbers. | user | yes |
| 5 | Production (section 5). | user | **yes — each step** |
| 6 | Wait, then remove the filter (section 6). | engineer | yes — a later push |

Do the move as **its own release.** If it rides with other work and something breaks, you
cannot tell the database from the code. Recommend a branch holding the one compose commit
on top of what `main` already has. Whether that is a cherry-pick or a dev merge is the
user's call. **Decision: ______**

---

## 4. Dev rehearsal — the gate before production

Stack: **devstack**, container `devstack-mariadb-1`, volume `devstack_mariadb-data`,
site `dev.alvoraa.co` (proven: `deploy.yml` plan job), pin file `.image.dev.env`,
overlay `docker-compose.devstack.yml`. Run on the server over Tailscale
(`root@100.127.29.62`). Dev shares the host and the shared nginx with production, so
**do not touch `compose-*` containers.**

Every command below that changes something is **FOR THE USER TO APPROVE**. Lines marked
"read only" can run on request.

Set up once per shell:

```bash
cd /var/www/html/hr-app/deploy/compose     # read the checkout, never edit it
DC="docker compose -p devstack -f docker-compose.app.yml -f docker-compose.devstack.yml --env-file ../envs/dev.env --env-file .image.dev.env"
```

### 4.0 Before anything (read only)

```bash
df -h /                                           # need well over 10 GB; 115 GB reported free
docker image ls mariadb                           # the 10.8 image must be on the host: it is the rollback image
docker exec devstack-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb -uroot -N -e "select version()"'   # expect 10.8.8
docker logs devstack-mariadb-1 2>&1 | grep -i "unknown variable"                                                   # note what is there today
bash /var/www/html/hr-app/scripts/check_workers.sh devstack                                                        # baseline: must be green first
```

Record the table count as the baseline (all non-system schemas):

```bash
docker exec devstack-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb -uroot -N -e "select count(*) from information_schema.tables where table_schema not in (\"mysql\",\"information_schema\",\"performance_schema\",\"sys\")"'
```

Do **not** run `docker image prune -a` or any prune before this (lesson 23).

### 4.1 Cold copy of dev — FOR THE USER TO APPROVE

This is also the rehearsal of the production copy. **Time each line** (`time …`) and write
the figures in section 9.

```bash
$DC stop -t 60 backend socketio scheduler worker-default worker-long    # apps first; never stop nginx
docker exec devstack-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb -uroot -e "SET GLOBAL innodb_fast_shutdown=0"'
$DC stop -t 300 mariadb                                                 # 300 s: the default 10 s can kill it mid-flush
docker logs --tail 5 devstack-mariadb-1                                 # must say shutdown complete; if not, STOP and read it
mkdir -p /root/db-moves
docker run --rm -v devstack_mariadb-data:/v:ro -v /root/db-moves:/b alpine \
  tar cf /b/devstack_mariadb-data-10.8-$(date +%Y%m%d-%H%M).tar -C /v .
ls -l /root/db-moves/                                                   # size should be near 1.8 GB
docker run --rm -v /root/db-moves:/b:ro alpine sh -c 'tar tf /b/devstack_mariadb-data-10.8-*.tar | wc -l'   # a file count, not 0
$DC start mariadb && $DC start backend socketio scheduler worker-default worker-long
```

(`start` of named services is fine here: lesson 1 is about hand-listing on `up -d`.)
Plain `tar`, no gzip: faster, and 115 GB is free.

### 4.2 Prove the copy can be used — FOR THE USER TO APPROVE

A copy nobody has opened is not a rollback. Open it in a throwaway container, with no
published port, on a scratch volume. It uses the 10.8 image and does not touch the stack.

```bash
docker volume create scratch_rb
docker run --rm -v scratch_rb:/v -v /root/db-moves:/b:ro alpine sh -c 'tar xf /b/devstack_mariadb-data-10.8-*.tar -C /v'
docker run -d --name scratch-mariadb-rb -v scratch_rb:/var/lib/mysql mariadb:10.8 --skip-grant-tables --skip-networking
sleep 30; docker logs --tail 5 scratch-mariadb-rb
docker exec scratch-mariadb-rb mariadb -N -e 'select version(); select count(*) from information_schema.tables where table_schema not in ("mysql","information_schema","performance_schema","sys")'
docker rm -f scratch-mariadb-rb && docker volume rm scratch_rb
```

Pass: version 10.8.8 and the **same table count as 4.0.** Stop if not. (Whether the image
entrypoint accepts an existing data directory with no password variable is **inferred**;
this step proves it. If it refuses, add `-e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1`.)

### 4.3 Close the flag gap — FOR THE USER TO APPROVE

Production's flag list is not what dev runs. Start the **new** image with
**production's exact flags** on a second copy of the data, and read the log.

```bash
docker volume create scratch_prodflags
docker run --rm -v scratch_prodflags:/v -v /root/db-moves:/b:ro alpine sh -c 'tar xf /b/devstack_mariadb-data-10.8-*.tar -C /v'
docker run -d --name scratch-prodflags -v scratch_prodflags:/var/lib/mysql mariadb:10.11.20@sha256:c337adf7a93246ddfda55015e45c8c7a0c7cb04674e4fcde7f8c471dd4f1cf71 \
  --skip-grant-tables --skip-networking --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci \
  --skip-character-set-client-handshake --skip-innodb-read-only-compressed
sleep 45; docker logs scratch-prodflags 2>&1 | grep -iE "unknown|error|ready for connections"
docker rm -f scratch-prodflags && docker volume rm scratch_prodflags
```

Pass: "ready for connections", no `[ERROR]`. A "[Warning] unknown variable" line is not a
stop, but write it down: it means that flag does nothing on 10.11 and can be dropped later.
Stop on any `[ERROR]`.

### 4.4 The swap on dev — FOR THE USER TO APPROVE (this is the push to dev)

1. Slice branch has both compose files on the pinned 10.11 (tag plus digest). Read both
   files back and say the line you read. Run the CI groups first (memory: slice 188 kept
   dev red for 7 hours).
2. User says "push to dev". Dev deploys itself. The compose change makes `$DC pull` fetch
   the 10.11 image and `up -d --remove-orphans` recreate only `mariadb` (and anything
   whose config changed). Note the start time.
3. Watch: one `gh run watch` only, never two (memory).
4. Immediately after the new database is up:

```bash
docker exec devstack-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb-upgrade -uroot'
$DC restart mariadb      # new system tables take effect
```

Why `MYSQL_PWD` and not `-p…`: lesson 9, the password must not sit in an argument list.
If `mariadb-upgrade` is not found (inferred present, as the 10.5+ names), use
`mysql_upgrade` and note it.

### 4.5 Checks after the swap — all must pass

| Check | Command | Pass |
|---|---|---|
| Server version | `docker exec devstack-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb -uroot -N -e "select version()"'` | 10.11.N, N at least 6, exactly the tag pinned |
| Image actually used | `docker inspect --format '{{.Config.Image}} {{.Image}}' devstack-mariadb-1` | the digest pinned |
| Pin file untouched | `cat .image.dev.env` | still only the app pin (proven that it holds only that) |
| Every app container, same image tag | `docker ps --format '{{.Names}} {{.Image}}' \| grep ^devstack-` | one app tag across backend, socketio, scheduler, workers (lesson 2) |
| Database health | `docker inspect --format '{{.State.Health.Status}}' devstack-mariadb-1` | healthy |
| A real read through the app | `$DC exec -T backend bench --site dev.alvoraa.co execute frappe.client.get_count --kwargs '{"doctype":"User"}' 2>&1` | a number, no traceback. Capture stderr too (lesson 8). `frappe.client.get_count` is a standard Frappe function but I did not read it in this repo: **not checked.** |
| Table count | same query as 4.0 | equal to the baseline |
| Workers | `bash scripts/check_workers.sh devstack` | exit 0. Workers that held a connection to the old server may need a restart; if they do not heartbeat in 10 minutes, restart them and say so. |
| Serving | open `https://dev.alvoraa.co/` and sign in; smoke step in the workflow is green | loads, logs in |
| **The test this move exists for** | below | exit 0, no error |
| Log read | `docker logs devstack-mariadb-1 2>&1 \| grep -iE "error\|unknown variable\|corrupt"` | nothing new against 4.0 |

The unfiltered restore (this is the ALV-720 proof). Take a fresh dump, then restore it
into a throwaway database with **no `grep -v`**:

```bash
$DC exec -T backend bench --site dev.alvoraa.co backup
# then, using the same shape as scripts/prove_backup_restores.sh but without the filter:
$DC exec -T backend bash -c 'cd /home/frappe/frappe-bench/sites && \
  D=$(ls -t dev.alvoraa.co/private/backups/*-database.sql.gz | head -1) && \
  export MYSQL_PWD="$DB_ROOT_PASSWORD" && mariadb -h mariadb -uroot -e "CREATE DATABASE rehearse_nofilter" && \
  gzip -dc "$D" | mariadb -h mariadb -uroot rehearse_nofilter; echo "restore exit=$?"; \
  mariadb -h mariadb -uroot -N -e "select count(*) from information_schema.tables where table_schema=\"rehearse_nofilter\""; \
  mariadb -h mariadb -uroot -e "DROP DATABASE rehearse_nofilter"'
```

(`$DB_ROOT_PASSWORD` is read from the container's environment, as
`prove_backup_restores.sh` does — proven. I assume it is set in the `backend` container;
**not checked** beyond that script using it.) Pass: exit 0 and a table count near 1,000+
(dev's last proven restore was 1,242 tables per the comment in `deploy.yml`).

A real `bench --site <site> restore` into a site is the same reader as this, but it
overwrites a tenant. I do not recommend running it on dev: the throwaway database tests
the same server behaviour.

**If the unfiltered restore still fails with `NOTE_VERBOSITY`:** the inference behind the
whole move is wrong. Stop. Do not go to production. The cold copy from 4.1 puts dev back
(section 7). The remaining options, in order of cost: keep the 10.8 server and the
filter (nothing to do, the filter works today, proven); or pin the dump client in the
app image to a 10.11 `mariadb-dump`. Bring that to the user. The move is then no longer
the fix for ALV-720.

### 4.6 What on dev means stop

- 4.1: shutdown not clean, or the tar is smaller than the volume by more than a few percent.
- 4.2: wrong version or table count.
- 4.3: any `[ERROR]`.
- 4.4: `mariadb-upgrade` reports an error on any table (it prints per-table results; read
  all of them). The mariadb container restarts in a loop. Backend never becomes healthy.
- 4.5: any row fails, above all the unfiltered restore.

On a stop: do not push to main. Section 7 restores dev.

---

## 5. Production

Stack: **compose** (production), container `compose-mariadb-1`, volume
`compose_mariadb-data`, site `alvoraa.co` (health smoke via `admin.alvoraa.co`), pin file
`.image.env`, overlay `docker-compose.nginx-multienv.yml` (all proven from `deploy.yml`).
Never touch `alvoravector` or `tci`. **The shared nginx belongs to project `compose`:
never run a bare `$DC stop` on it, because that also takes dev down.**

```bash
cd /var/www/html/hr-app/deploy/compose     # read only, never edit
DC="docker compose -p compose -f docker-compose.app.yml -f docker-compose.nginx-multienv.yml --env-file ../envs/production.env --env-file .image.env"
```

### 5.0 Go/no-go — the user signs each line

- [ ] Dev rehearsal passed every row in 4.5, including the unfiltered restore.
- [ ] Dev times written in section 9; the outage figure below is rewritten from them.
- [ ] `/root/db-moves` free space at least 3x the volume; `df -h /` well above the 25 GB
      the deploy itself needs (`deploy.yml` disk check).
- [ ] `docker image ls mariadb` on the host shows 10.8 (rollback image). No prune has run.
- [ ] Revert commit for `main` written, unpushed. Tag `prod-<sha>` of the current
      production release written down: the rollback target.
- [ ] Night window (memory: main pushes at midnight or early morning IST), and a human
      is watching the whole time.
- [ ] **The user has said, in words, that production may be taken down for the figure
      below.** CLAUDE.md §3: never without that. Decision: ______

### 5.1 Step one: push, then take the cold copy in the approval pause (about 5–8 minutes down, estimate) — FOR THE USER TO APPROVE

Push the one-commit release to `main` first. Build Image runs, then the Deploy job stops
at the `production` environment's reviewer gate and waits. Take the copy during that wait.

Same as 4.1 with `compose` names. Time it.

```bash
bash /var/www/html/hr-app/scripts/check_workers.sh compose            # baseline, read only
docker exec compose-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb -uroot -N -e "select version(); select count(*) from information_schema.tables where table_schema not in (\"mysql\",\"information_schema\",\"performance_schema\",\"sys\")"'
$DC stop -t 60 backend socketio scheduler worker-default worker-long    # NOT nginx
docker exec compose-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb -uroot -e "SET GLOBAL innodb_fast_shutdown=0"'
$DC stop -t 300 mariadb
docker logs --tail 5 compose-mariadb-1                                  # must say shutdown complete
docker run --rm -v compose_mariadb-data:/v:ro -v /root/db-moves:/b alpine \
  tar cf /b/compose_mariadb-data-10.8-$(date +%Y%m%d-%H%M).tar -C /v .
ls -l /root/db-moves/                                                   # near 2.3 GB
docker run --rm -v /root/db-moves:/b:ro alpine sh -c 'tar tf /b/compose_mariadb-data-10.8-*.tar | wc -l'
$DC start mariadb && $DC start backend socketio scheduler worker-default worker-long
bash /var/www/html/hr-app/scripts/check_workers.sh compose
```

Then the same open-the-copy proof as 4.2 (a scratch volume and a throwaway container; it
can run while the site is back up). **Do not approve the waiting Deploy job until it
passes.** If it does not pass, cancel the run and nothing has changed.
While nginx is up and the backend is stopped, visitors see a 502 from nginx (inferred).

### 5.2 Step two: approve the waiting deploy, which swaps the database — FOR THE USER TO APPROVE

1. Approve the Deploy job only once 5.1 has passed. Because the copy was taken during
   the pause, there is no gap in which writes can be lost — which is what an earlier
   draft of this plan got wrong.
2. The deploy's own steps run as normal: disk check, **backup of every site** (this is
   the second, later rollback point), prove step (still the old script with the filter,
   against 10.8, so it passes), `$DC pull` (fetches 10.11), `up -d` (recreates `mariadb`).
3. As soon as `compose-mariadb-1` is on 10.11 and answers, run the upgrade. **Do not
   wait for the deploy to finish.** On dev (21 Dec) the container came up healthy and
   was serving before `mariadb-upgrade` ran, so for a short while the database answered
   real queries on its old system tables. Nothing broke on dev, but the gap should be as
   small as possible on production. Have the command already typed and waiting, and
   watch for the container with
   `until docker exec compose-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb -uroot -N -e "select version()"' 2>/dev/null | grep -q 10.11; do sleep 3; done`
   rather than watching the workflow page:

```bash
docker exec compose-mariadb-1 sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mariadb-upgrade -uroot'
$DC restart mariadb
```

   Race to be aware of: the deploy's migrate step may start before `mariadb-upgrade`
   finishes. Migrate on an un-upgraded system schema is not known to fail, but I have not
   checked it. **Dev shows it:** in the rehearsal, read the order of the migrate lines and
   the upgrade finish in the run log. If dev shows trouble, dispatch the first release
   with migrations off (`gh workflow run Deploy` with `run_migrations=false`, same image
   tag — proven: the `run_migrations` input exists) and migrate afterwards by a second
   run. Decision after dev: ______
4. Expected: the site is broken from when `mariadb` is recreated until the backend is
   healthy again. DB-specific part: start with recovery about 1 min, `mariadb-upgrade`
   1–3 min, restart about 1 min. **4–7 minutes plus the normal deploy outage (estimate).**
5. The deploy also restarts nginx at its end (lesson 4). Do not do it by hand.

### 5.3 Checks after, production

Run the section 4.5 table with `compose-` names, `$DC` for production and `alvoraa.co`,
plus:

- Every app container reports the same image tag (lesson 2). Prove three ways (lesson:
  "a green deploy is not a landing"): `.image.env` content, `docker ps --format
  '{{.Names}} {{.Image}}'`, and `docker exec compose-mariadb-1 … select version()`.
- `bash scripts/check_workers.sh compose` exit 0, also 10 minutes later (heartbeat age).
- Look at `docker logs compose-mariadb-1` for errors since the start.
- Do **not** run an unfiltered restore into anything on production. The deploy's prove
  step on the *next* deploy covers it (section 6).
- Keep `/root/db-moves/*.tar` until the filter removal (section 6) has shipped and a
  week has passed. They are 2.3 GB and 1.8 GB: free to keep, expensive to need and not
  have.

### 5.4 Rollback decision point

Decide inside the first hour, in this order. The user decides each.

| Situation | Action |
|---|---|
| Fails before `mariadb-upgrade` and few writes since 5.1 | Volume swap (section 7.1) |
| Fails after, nothing written that matters, inside the hour | Volume swap (section 7.1) |
| Fine for hours, then a problem | **Do not swap.** Writes since the copy would be lost. Fix forward, or restore the deploy's own dump per site through the filter path (section 7.2) |
| Whole stack will not start and there is no other path | Volume swap, then tell the people who lost writes |

---

## 6. When the filter comes out, and how that is proven

**Not in this release. Not on dev yet either.** Because one checkout serves both stacks
(2.5), a dev deploy can leave a filter-less script in the checkout that a production
deploy then runs against a 10.8 production server. It would fail the prove step and stop
the deploy. A rollback deploy would be blocked the same way.

Order:

1. The move ships to dev, then production. Production runs on 10.11.
2. Wait. Recommend at least one ordinary production deploy on 10.11 *with the filter
   still in* (it passes, proving the filter is harmless) and a week of quiet.
3. One small commit removes `grep -v NOTE_VERBOSITY` from the three places that carry it:
   - `scripts/prove_backup_restores.sh` line 53, and its header comment (its own text says
     to delete the filter first when the server moves)
   - `docs/runbooks/2026-09-production-release.md` §3.2 (lines ~440–457)
   - the comment in `.github/workflows/deploy.yml` near line 356–360, which says what
     happens "by removing the filter"
4. **Proof it works:** the next deploy's "Prove the backup can be restored" step restores
   the smallest fresh dump with no filter and passes ("restore exit 0, tables
   counted"). Then break it on purpose once on dev (put the filter-needing condition
   back, or point the script at a dump with a `NOTE_VERBOSITY` line) and watch it fail
   for the right reason — the same discipline that line 357–361 of `deploy.yml` records
   from 20 Dec.

Until step 3 ships, the filter stays. It is harmless on 10.11 (inferred; step 2 proves it).

---

## 7. Rollback, written out

### 7.1 Swap the volume back — fast, loses writes since the copy — FOR THE USER TO APPROVE

Needs three things: the cold copy, the 10.8 image still on the host, and a `main` that
says `mariadb:10.8` again.

```bash
# 1. Stop apps and the database (not nginx)
$DC stop -t 60 backend socketio scheduler worker-default worker-long
$DC stop -t 120 mariadb
# 2. Keep the failed 10.11 state for later reading (1-2 min, optional but cheap)
docker run --rm -v compose_mariadb-data:/v:ro -v /root/db-moves:/b alpine tar cf /b/FAILED-10.11-$(date +%Y%m%d-%H%M).tar -C /v .
# 3. Empty the volume and put the copy back
docker run --rm -v compose_mariadb-data:/v -v /root/db-moves:/b:ro alpine sh -c 'find /v -mindepth 1 -delete && tar xf /b/compose_mariadb-data-10.8-<STAMP>.tar -C /v'
```

Step 3 deletes the volume's contents. It is one-way, so step 2 comes first and the
volume name is typed with care. Then the 10.8 server must be what starts:

4. User says "push to main": push the **rollback commit** so `main` says `mariadb:10.8`
   again. It cannot be written before the release commit exists, so what is prepared in
   advance is the patch, saved next to this file as
   `docs/runbooks/alv-720-rollback-production-to-10.8.patch` and **proven to apply and
   reverse cleanly on 21 Dec 2026**. At rollback time, on a branch off `main`:

   ```bash
   git apply --reverse --check docs/runbooks/alv-720-rollback-production-to-10.8.patch   # must pass first
   git apply --reverse docs/runbooks/alv-720-rollback-production-to-10.8.patch
   grep -n 'image: mariadb' deploy/compose/docker-compose.app.yml                        # must read 10.8
   git commit -m 'ALV-720 rollback: production database back to MariaDB 10.8' \
              deploy/compose/docker-compose.app.yml
   ```

   The patch covers `docker-compose.app.yml` only, which is the file production uses.
   Dev's overlay is deliberately left on 10.11.

   Note the direction: the patch holds the **forward** change, so rolling back applies it
   **in reverse**. Run the `--check` line first; if it fails, the file has moved on and
   the line must be edited by hand instead.

   The deploy then needs the user's approval at the `production` environment gate; it is
   a normal deploy of the old database image and the previous app code is not required. If the user wants the old
   app tag too, dispatch with `image_tag=prod-<previous sha>` and `run_migrations=false`
   (proven inputs).
5. After it is up, run the 4.5 table with the expected version 10.8.8.

Estimate: 2–3 minutes for steps 1–3, plus the deploy. **The deploy waits about 7 minutes
for a check that cannot succeed** (lesson 22: 6 min 54 s on dev, 7 min 09 s on
production). So allow **10–12 minutes** from the decision to a working site. I have not
measured this on the new compose; dev will.

**Does the rollback target exist?** The 10.8 image is on the host today (check 4.0). The
registry still has `mariadb:10.8` (**not checked**; do not rely on it, rely on the local
image, and do not prune it before the whole move is closed).

### 7.2 No swap — restore the deploy's dump, per site — slower, loses nothing

The deploy writes a full backup of every site before it changes anything. After a
swap-back to 10.8 (or if the cold copy is too old), restore each site's database through
the filter. The exact commands are `docs/runbooks/2026-09-production-release.md` §3.2
(proven on dev: 1,038 tables, exit 0). Files are separate (§3.2 says so). This needs
the old filter path, which is why the filter stays until section 6.

### 7.3 What rollback cannot undo

Writes since the copy, on the volume-swap path. Every notification or email sent. Any
data written by users in the gap. Say the figure to the user at decision time:
`docker exec compose-mariadb-1 … ` last-write times are the cheapest way to see how
much would be lost (not designed here — **not checked**).

---

## 8. Risks — what each looks like when it happens

| # | Risk | What you will see | Likelihood | Fix |
|---|---|---|---|---|
| R1 | **The inference is wrong: 10.11 still rejects `NOTE_VERBOSITY`** | The unfiltered restore in 4.5 stops at about line 23 with `Unknown system variable 'NOTE_VERBOSITY'` | Low. It exists since 10.11.6 per the brief, **not checked here**. | Stop. Section 4.5 plan B. The move has no value; leave production on 10.8. |
| R2 | **A main push starts the production deploy without a pause** | Deploy starts a minute or so after Build Image, with no approval prompt | Real (lesson 18). I did not check the environment. | Take the cold copy *before* the push (5.1). Accept the gap. |
| R3 | **Rollback looks done but the database is 10.11 again** | After the volume swap, `select version()` says 10.11, and the data has just been upgraded a second time | High unless the revert commit is pushed | Keep the revert commit ready; check the version after rollback |
| R4 | **`mariadb-upgrade` reports a table error, or takes far longer than 3 min** | Per-table lines other than `OK` | Low (estimate) | Read all output. Decide at the 25-minute mark of break two: swap back (7.1) |
| R5 | **Disk fills during the copy** | `tar` exit non-zero; `df` low | Low: 115 GB free, copies total about 4.1 GB, doubled if a failed-state copy is added | Check `df` first (5.0). A full disk breaks redis and workers (lesson 16). |
| R6 | **Workers left dead after the database restart** | `docker ps` says Up; `check_workers.sh` exits 1; jobs queue | Medium (lessons 15, 2) | Run `check_workers.sh compose` right after and again at 10 minutes. Restart workers on the user's word. |
| R7 | **Production's flags fail on 10.11 but dev's passed** | `[ERROR]` in `compose-mariadb-1` log; container restarting | Low, closed by 4.3 | 4.3 before production |
| R8 | **A floating tag moves the engine later** | Database restarted during an unrelated deploy | Avoided by the digest pin | Pin tag plus digest |
| R9 | **The prove step blocks a deploy after the move** | "Prove the backup can be restored" red | Only if the filter is removed too early | Section 6 order |
| R10 | **A lost write window** | Someone's punch or leave application made between copy and swap is gone after a rollback | Real, small at night | Night window; rollback decision inside an hour; 7.2 for later |
| R11 | **`tci` or `alvoravector` touched by mistake** | n/a | Low | Every command above names `compose-` or `devstack-` explicitly. Never `docker ps -q \| xargs`. |

---

## 9. Numbers to fill in from dev (replace every estimate above)

Measured on dev, 21 Dec 2026, 09:37-09:43 UTC. **Proven unless the row says otherwise.**

| Step | Dev measured | Production = dev x 1.3 (estimate) |
|---|---|---|
| Apps stopped to database stopped | 61 s + 2 s | about 1.5 min |
| Cold copy (tar), 1.8 GB, 9437 files | 25 s | about 35 s |
| Copy proof (4.2): unpack + open on 10.8 | 15 s + 35 s | about 65 s |
| Database recreated to healthy | 15 s | about 20 s |
| `mariadb-upgrade` on the real data | 21 s | about 27 s |
| Backend healthy again | 20 s | about 26 s |
| **Dev total outage, stop to all-healthy** | **1 min 53 s** (09:37:29-09:39:22) | **about 2.5 min** |
| Normal deploy outage with no DB change (for the comparison) | not measured | not measured |
| Swap-back rehearsed? (optional, section 10) | no | - |

**The 15-minute estimate in section 0 is far too pessimistic.** The measured dev outage
was under two minutes. Production is 2.3 GB against dev's 1.8 GB. The honest production
figure is the deploy's own normal outage plus about 2.5 minutes, and the deploy's own
outage is still not measured.

## 9a. What the dev rehearsal proved (21 Dec 2026)

The data-touching steps ran on dev with Surbhi's word. Dev was down 1 min 53 s and is
back on **10.8.8** - the swap itself (4.4) has NOT run. Everything below is **proven by
running it**, not inferred. Every scratch container, volume and network was removed
afterwards; the only thing kept is the dev rollback copy at
`/root/db-moves/devstack_mariadb-data-10.8-20261221-1038.tar`.

1. **The pin resolves.** `mariadb:10.11.20@sha256:c337adf7a93246ddfda55015e45c8c7a0c7cb04674e4fcde7f8c471dd4f1cf71`
   pulls on the server. 10.11.20 was pushed 16 Dec 2026 and is well above the 10.11.6 floor.
2. **`note_verbosity` exists on 10.11.20 and does not exist on 10.8.** Read from
   `mariadbd --help --verbose` in both images. This is the whole justification for the move.
3. **Both flag sets start cleanly on 10.11.20.** Production's four flags and dev's
   `--innodb-large-prefix=1` each reached "ready for connections" with no `[ERROR]` and no
   "unknown variable". Dev's running 10.8 container already passes a flag 10.8 does not
   list, read from `docker inspect`, so MariaDB accepts and ignores it.
4. **The cold copy is a real rollback.** The copy was opened in a throwaway 10.8
   container: version 10.8.8, **4589 tables, the same count as before the copy**.
5. **One hop works, on our own data.** 10.11.20 started on that copy of dev's real data,
   `mariadb-upgrade` ran every table OK through "Phase 8/8", and after a restart the
   count was still **4589**. The entrypoint said the upgrade was "required, but skipped
   due to $MARIADB_AUTO_UPGRADE setting" - confirming it must be run by hand.
6. **The restore fix works, and the test can fail.** One real dev dump
   (`20261221_134601-amata_dev_alvoraa_co`, carrying
   `/*M!100616 SET @OLD_NOTE_VERBOSITY=... */;` at line 23), restored by the same 11.8
   client over the same command:

   | Server | Filter | Result |
   |---|---|---|
   | 10.11.20 | none | **exit 0, 1243 tables** |
   | 10.8.8 | none | **fails: `ERROR 1193 at line 23: Unknown system variable 'NOTE_VERBOSITY'`** |
   | 10.8.8 | `grep -v NOTE_VERBOSITY` | exit 0, 1243 tables |

   So ALV-720 reproduces exactly as described, and 10.11.20 fixes it.

   **A wrong turn worth recording:** the first attempt at the 10.8 half used the 10.8
   image's *own* client and failed at line 7 with `Unknown command '\-'`, a client-side
   parse error and not ALV-720 at all. A matching failure is not the same as the right
   failure. The table above was re-run with the 11.8 client throughout, and the 11.8
   client needs `--skip-ssl` against these servers.

## 9b. The dev swap, as it actually ran (21 Dec 2026)

Pushed `6cef748e` and `18691441` to dev. The deploy (run 50783663401) recreated
`devstack-mariadb-1` on the pinned digest and finished **success**. All figures below
are **proven by running them**.

| Check | Result |
|---|---|
| Server version | 10.11.20-MariaDB-ubu2204 |
| Image in use (`docker inspect`) | the exact pinned digest |
| Start-up flags in use | unchanged from the overlay |
| `mariadb-upgrade` | 24 s, phases 1/8 to 8/8, every table OK |
| Table count | 4589, same as the pre-swap baseline |
| `[ERROR]` lines in the database log | 0 |
| Containers | all seven devstack containers healthy |
| `check_workers.sh devstack` | PASSED |
| App read | `bench --site dev.alvoraa.co` returns 364 Employee records |
| **Unfiltered restore, bench's own 11.8.9 client, 10.11.20 server** | **exit 0, 1243 tables** |

The restore test ran inside `devstack-backend-1` against a real dev dump that still
carries the `NOTE_VERBOSITY` line, with the `grep -v` removed. This is the live-stack
version of the scratch-container proof in section 9a, and it is the whole point of the
move. The scratch database was dropped afterwards.

**Still not measured:** a normal production deploy's own outage, and Build Image
duration. Neither matters now that the copy is taken during the approval pause.

## 10. Subtract pass

I removed: `mariadb-backup`, a replica, blue/green, `MARIADB_AUTO_UPGRADE`, a scripted
wrapper around the copy (the commands above are short enough to run by hand), and a
separate "test every flag individually" matrix (one scratch start with production's
flags covers it). I kept the copy proof (4.2) and the flag gap test (4.3), because they
are what make the cold copy a rollback and not a hope.

One optional extra: rehearse the full swap-back on dev (7.1 on `devstack_`, then redeploy
dev). It costs about 15 minutes and one more dev push. **Recommend only if the user wants
the 10–12 minute figure measured rather than estimated.** Decision: ______

## 11. Not checked

- ~~Environment protection rules on `production`~~ - **checked 21 Dec: `required_reviewers,branch_policy`.** A push to `main` waits for a human.
- ~~Whether the 10.8 image is on the server today~~ - **checked: it is.**
- ~~The newest 10.11 patch number and its digest~~ - **checked: 10.11.20, digest pinned above.**
- ~~Whether `mariadb-upgrade` exists under that name~~ - **checked: it ran, Phases 1/8 to 8/8.**
- ~~Production's and dev's start-up flags on 10.11~~ - **checked: both sets start cleanly.**
- MariaDB's 10.6-to-10.11 incompatible-changes list against our tables.
- Build Image duration, and a normal production deploy's down time.
- Which sites exist on production beyond `alvoraa.co`, `admin.alvoraa.co`, and the
  dumps `prove_backup_restores.sh` mentions.
