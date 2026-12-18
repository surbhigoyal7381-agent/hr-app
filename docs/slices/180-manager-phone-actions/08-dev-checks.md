# Slice 180 (ALV-706): post-deploy checks on dev, 16 Dec 2026

Run by the test engineer on Surbhi's word ("run the 180 content checks on dev"). Items 1 to 6 of `07-devops-inputs.md` "Post-deploy checks on dev". Items 7 and 8 are hers and were not run. Read only: no write to any site, no restart, no migrate, no push. Dev stack `devstack-*`, over Tailscale. Production `compose-*` never touched. Reads at 11:46 to 12:06 UTC.

**Verdict: items 1, 2, 3, 4, 5 pass. Item 6 is borderline: see its section. No stop condition hit (`?v=` changed; no stale container; no missing string).**

## Which build is on dev
Tag `dev-6d026a6` (SHA `6d026a6dc`, "Tests: two more borrowed records..."), deployed by Deploy run 49787326414 (started 11:36 UTC, finished success 12:04 UTC). 180's feature code is in it: `git merge-base --is-ancestor 9df083e16 6d026a6dc` true (local, after `git fetch origin dev`). Proven. The earlier `dev-1231832` (123183205) was replaced by this deploy.

## 1. Pin file: pass (proven)
`/var/www/html/hr-app/deploy/compose/.image.dev.env` (read only) = `KINEXUS_IMAGE=ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-6d026a6`. Read at 11:46 (while the deploy was running) and again at 12:05 after it finished: same.

## 2. Containers: pass (proven)
`docker ps` at 12:05: backend, scheduler, worker-default, worker-long, socketio of `devstack-*` all on `dev-6d026a6`, healthy, started 11:46:26 UTC. `docker top` at 11:50: backend 6 processes, scheduler, worker-default, worker-long, socketio 1 each (live). Not read: `rq:workers` registration; the deploy's own "Background workers must be working" step passed (success).

## 3. Content served from dev.alvoraa.co (devstack): pass (proven)
Fetched `https://dev.alvoraa.co/assets/alvoraa_portal/js/ess/portal.js` (HTTP 200, 1,670,416 bytes) and `.../css/ess/panels.css` (200, 272,408 bytes). `grep -c -F`:

| File | String | Found | Expected |
|---|---|---|---|
| portal.js | `Nobody in your team has that name` | 1 | 1 |
| portal.js | `Could not load grooming for` | 1 | 1 |
| portal.js | `gmPaintToday` | 0 | 0 |
| panels.css | `tv-find` | 2 | 2 |

Re-read `Nobody in your team...` at 12:05 after the deploy ended: 1. The deploy's own step reported the same byte sizes.

## 4. `?v=`: changed (proven for how it is built; before value inferred)
- `hrms_employee.py` and `hrms_employee_next.py` set `context.asset_version = get_build_version()`. Frappe's `get_build_version()` (read in `frappe/utils/__init__.py` line 942 in `devstack-backend-1`) is `str(os.path.getmtime(sites/assets/assets.json))`. It hashes nothing: it is the file's modification time.
- Now: `assets.json` mtime = 2026-12-16 11:28:42 UTC, so `?v=1797420522.0`. Proven (read in container, `os.path.getmtime`). It is the image build time (the image `dev-6d026a6` was created 11:28:50 UTC).
- So it changes with every new image, no `bench build` needed. Inference: it is baked into the image.
- Before: **not recorded**. Inferred only: the previous image `dev-1231832` was created 10:27:39 UTC, so its value was about 1797416850, clearly different. I did not read that file (that needs a container from the old image). The page itself was not read (needs a login).

## 5. Migrate output: pass (proven)
Read `gh run view 49787326414 --log`. Migrate ran (`MIGRATE: true`) on 4 sites (amata, dev, ppj, test_site; "Updating DocTypes for alvoraa_portal" appears, as in every deploy). No "Executing <patch>" line, no "Applying patch" line: the only "Executing" lines are `after_migrate hooks`. Same in the earlier run 49776302549 (dev-1231832). Static check: from the first 180 commit to `origin/dev`, no `patches.txt`, no DocType JSON and no fixtures file changed (`git diff --name-only f873ab130~1 origin/dev`, filtered). All 13 steps succeeded except "Rollback instructions" (skipped, normal).

## 6. Re-time, in-process (NOT over HTTP): borderline, inferred only
Site `ppj.dev.alvoraa.co`, stack devstack, code `dev-6d026a6`. Manager: the one "Vikram Yadav" Employee, Active, user enabled, **12 active direct reports** (413 active employees on the site). Method: python inside `devstack-backend-1` (script at `/private/tmp/claude-501/s/474549855806/scratchpad/chk180b.py`), `frappe.set_user(manager)`, then `grooming.today()` and `attendance_correction.month(employee=<a report>)`, one after the other, 20 repeats. These are the two calls `gcLoad` makes (portal.js ~line 18874). The browser sends them together, so the sum below is the cautious figure.

| Run | today p50 / p95 | month p50 / p95 | pair (sum) p50 / p95 / max |
|---|---|---|---|
| A (11:5x, while migrate ran on other sites) | 64 / 120 ms | 165 / 252 ms | 245 / 346 / 353 ms |
| B (12:05, deploy finished) | 71 / 169 ms | 169 / 376 ms | 283 / **502** / 504 ms |

- Reports in reply: 12 (`not_in` 12, `rows` 0: nobody clocked in at that moment). Budget (AC-50): under 500 ms for the pair.
- Run B's summed p95 is 502 ms, 2 ms over. Not a clean pass and not a clear fail: n=20, the box is shared (load average about 5.4 on the host), the calls are summed though the browser sends them together (the larger one alone has p95 376 ms), and the figure is 12 reports, not 100. Her local figure was 136.9 ms for 100 reports on a quiet bench, so dev is slower per call.
- The first call in a fresh process took 1.0 to 1.4 s (cold: not a warm gunicorn worker). Not representative; not measured over HTTP.
- Writes: none. Row counts and newest `modified` of Grooming Mark, Grooming Review, Error Log, Activity Log, Access Log, Version, Comment, Notification Log, Employee Checkin, Attendance, Attendance Request, Employee were identical before and after; `frappe.db.transaction_writes` = 0; then `rollback`. Proven.

## Not checked
`rq:workers` registration. The old `?v=` value. Over-HTTP timing and a 100-report manager (dev has none; I did not look for a bigger manager). The page source. Items 7 and 8.
