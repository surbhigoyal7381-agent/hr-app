# 07 DevOps inputs: alv-punchfix-simplify (§1 to §3, 27 Nov 2026)

Read: `origin/dev` at f771f2cb (fetched 27 Nov), `portal.js` (1,417,258 bytes), `hr_api.py`, `hooks.py`, `patches.txt`; design `01b-agreed-design-v4.md`. Nothing run on any bench, dev or production.
Labels: **proven** = read in the file · **inferred** = follows from what I read · **not checked**.
Decision column is blank for the user.

**Bad news first:** the cache-busting risk below is real, and the old screen on a phone that did not refresh will keep sending `set_aside`.

| ID | Recommendation | Why, and label | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Read the 12/24 setting from `get_available_features` (one site-wide cached answer, key `portal_features_global`), not `get_portal_context`. The portal already calls both on start, so **no extra request**. | Proven: `get_portal_context` is cached per user for 1 hour (`portal_ctx_<user>`, hr_api.py ~316-396) and is cleared only on Employee changes. A setting added there stays stale up to 1 hour per person. Proven: `portal_features_global` is one entry for the whole site and has a clear hook (`invalidate_features_cache`, hooks.py ~435). | Setting flips, half the staff still see old format for an hour. Or an extra call per page. | Recommend, P2 | |
| OPS-2 | Add the setting's own doctype to that same clear hook, so HR's save clears the cache. Say who may change it (System Manager or HR). | Proven: the hook is listed per doctype. Not checked: which doctype holds the setting (cost ladder: an existing settings doctype first, no new DocType). Frappe cannot say "12-hour" itself (design note). | Flip does nothing until the cache expires (up to 1 h). | Recommend, P2 | |
| OPS-3 | The page must read the format once and share it. Do not add a second reader. Today times are drawn in at least five ways (`toLocaleTimeString` at lines ~11258, 15355, 15740, 16294) and the other `next-*.js` files. | Proven: `portal.js` has no `time_format` read. Inferred: "whole portal" means every one of those must use the one helper. Not checked: the `next-*.js` files. | One screen stays 24-hour after HR picks 12-hour. | Recommend, P3 | |
| OPS-4 | **Cache-busting is the main release risk.** After the deploy, prove the new JS is live with the three checks: `assets.json` in the sites volume vs the image, the `?v=` number on the page, and the new function in the served file. | Proven (memory): `?v=` is the mtime of `sites/assets/assets.json`; the sites volume hides the image's assets. Proven: the refresh step `scripts/refresh_bench_files.sh` is on dev since 24 Sep. Not checked: whether it is in the `main` workflow that runs production. | Phones keep old `portal.js`; old screen sends `set_aside` with a pop-up. | Recommend, P1 | |
| OPS-5 | Server keeps accepting `set_aside` (it is unchanged, per design). Do **not** make the server refuse it from the employee in this slice. | Proven: design says the call and its rules are unchanged. Inferred: refusing it would break every phone on the old JS. The old screen only works if the server still accepts it. | Old-JS phones get an error on a punch fix. | Recommend, P2 | |
| OPS-6 | Page weight: roughly neutral to slightly lower. Removing the gap rows, pop-up, timeline bar, numbers block and set-aside code takes JS out. The new time lists add little. No new image, font or library. | Inferred, from the design list only. **Not measured.** `portal.js` is 1.4 MB raw; gzip size and the 3G time were not checked. The ≤ 2.5 s budget (nfr-budget.md) is not met or missed by this slice alone. | None from this slice. | FYI | |
| OPS-7 | Patch or migrate: **none, if the setting reuses an existing settings doctype field.** A new field on an existing doctype needs a migrate (fixture or custom field). A new DocType needs a migrate and two registrations. | Inferred. Not checked: where the field lives, so this is open. | A migrate on a live tenant that was not planned. | Recommend, P2 | |
| OPS-8 | Release order: local, then dev (user's word), then main. No data patch. Default is 12-hour, so there is nothing to back-fill. On the old-JS phone the setting is simply not read. Rollback: redeploy the previous tag with migrations off; confirm that tag exists in the package first. | Inferred. Rollback tag **not checked**. Real rollback time is about 7 minutes (lesson 22, measured 22 Sep). | Wrong rollback tag. | Recommend, P2 | |

**Subtract pass:** I removed a proposed "version the JS file name" idea and a "new cache key" idea. Existing cache and hook are enough. I removed nothing else.

---

# §4 Strategy (27 Nov 2026)

Read: worktree `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-simplify` at `origin/dev` **f771f2cb** (HEAD checked); `origin/main` `deploy.yml` (fetched today); `00-impact-analysis.md`. Nothing run on any bench, dev or production. No image tag exists yet for this change.
Labels: **proven** = read in a file today · **inferred** = follows from it · **not checked**. Decision column is blank for the user.
Threshold: **Surbhi set the short-day threshold to 120 minutes** (coordinator message, 27 Nov; D11 block). Every "60" in the engineer's plan (3.3 R2, 3.8, section 5, risk list) now reads 120.

**Bad news first.**
1. **The migrate is not a new deploy step, but it is a new thing on every tenant.** Proven: the automatic deploy sets `migrate=true` for dev and main (`deploy.yml:159`) and runs `bench --site all migrate` (`:570`) after a pre-deploy backup of every site (`:312`). So my OPS-7 ("no migrate") was right about the *deploy* and wrong about the *change*. Every site, DTC and Grace included, gets one new column.
2. **Between releases A and B, the portal shows two time formats** if the default is 12-hour (see S4-7).
3. **A rollback leaves waiting two-time requests that the old code reads wrongly** (S4-3).

## Install and migrate order (what lands, in what order)

Proven order inside one deploy: disk check, backup of all sites, pull image, `refresh_bench_files.sh` copies assets into the sites volume (`:505`), containers up, maintenance mode, `premigrate_rename`, `bench --site all migrate`, nginx restart, static-file gate (`:770-792`).
- The Custom Field rides `held_day.after_migrate`. Proven: `held_day.FIELDS[REQUEST]` already holds `alvoraa_missing_time` and `alvoraa_missing_log` (`held_day.py:58-63`); `after_migrate` calls `create_custom_fields(FIELDS)` (`:69-90`) and is wired to both `after_migrate` and `after_install` (`hooks.py:853, 962`). Adding a third row is the same path. No new hook, no patch, no `patches.txt` line.
- **Idempotent: proven by reading.** `create_custom_fields` updates a field that exists. Running migrate twice is safe. A fresh CI site gets it through `after_install`.
- **Not measured:** time to add one nullable Time column to `tabAttendance Request` on the biggest tenant. Inferred small (one narrow table; MariaDB adds a nullable column without rewriting rows on current versions, **not checked on our version**). Recommend the dry run below measures it.
- **Between container swap and migrate** the column is missing. The engineer's `columns_ready()` guard is the right fix. Inferred safe because the deploy holds maintenance mode over that window; the guard covers a deploy without a migrate (manual run with `run_migrations` off).

## Image and Compose changes

**None.** No new app, package, container, volume, worker or queue. Proven in the plan: Python and JS only, no hrms edit, no `hooks.py` or `patches.txt` change. No `nginx.conf` change, so lesson 13 does not apply. I removed any idea of a Dockerfile or dependency change.

## Migration risk, tenant by tenant

| Risk | Label | Advice |
|---|---|---|
| Migrate runs on **all sites of the stack**, so production's DTC and Grace get the column the minute main deploys | proven (`migrate --site all`) | Run the dry run on a copy of production data first (`REHEARSAL.md`); say which tenants it covered. |
| The migrate-queue overload trap (1,780 queued deletes once stopped a migrate halfway; later sites were left behind) | proven (memory `migrate-queue-overload-trap.md`) | After the deploy, **count sites that have the column**, do not read "migrate finished" as "all migrated". Query below. |
| Docker VM 7.75 GB OOM on a full suite | proven (memory) | Run the full suite in CI, not on the Mac. Release candidate only. |
| Custom Field changes Attendance Request meta, which `create_custom_fields` clears from cache | inferred | Normal for this app; the same thing happened when the first two fields shipped. |

## Rollback: what happens to the field and the requests

- **Redeploy previous tag, migrations off** (lesson 20). The column stays. **Inferred harmless:** old code never selects it. Do not drop it; a drop is one-way for no gain.
- **Real rollback time: about 7 minutes, measured 22 Sep** (lesson 22, not re-measured). The previous tag must exist in `alvoraa-app`, not `hr-app` (lesson 17). **Not checked**; check before the release.
- **Approved two-time requests: safe.** Both check-ins are real and linked to the request; old `_reverse` loops over every linked check-in (proven by the engineer, `punch_fix.py:1077-1087`, which I did not re-read).
- **Waiting two-time requests: not safe.** Old code reads only `alvoraa_missing_time`. If HR approves one on old code, **one** check-in is written onto an even day, the count goes odd, and the day becomes Held and unpaid if the company hold switch is on (inferred from engineer's `outcome()` reading, `punch_fix.py:348-353`). That is pay lost silently on a rollback.
  Recommend, before any rollback: list waiting requests with the second time set (query below) and have HR decline or hold them. Record this in the rollback line.
- **Old JS on phones against the new server:** SEC-1 and R1 will refuse a set-aside and a one-time request on an even day. That is D7's decision (refuse after cache checks pass); it **supersedes my OPS-5**. The refusal sentence must be plain, because a staff member on an old tab will see it.

Read-only checks for the user to run after the deploy (**for the user to approve, I did not run them**; dev stack names, swap for production only on the user's word):
- Sites with the column vs all sites: per site, `bench --site <site> execute frappe.db.has_column --args '["Attendance Request","alvoraa_missing_time_2"]'`. Capture stdout and stderr (lesson 8). Expect true for every site, and count them.
- Waiting two-time requests (before rollback): per site, a count of Attendance Request rows where `alvoraa_missing_time_2` is not null and `docstatus = 0`. **Not checked: the exact workflow state names that mean "waiting"**; read them from the DocType first.

## CI gates

Proven in `ci.yml`: `check_app_integrity.py` (`:115`), `check_portal_handlers.js` (`:143`), `check_undefined_js.js` (`:161`), `check_portal_assets_gate.py` (`:245`). Proven in `deploy.yml`: a static-file gate that fails on a missing or empty `portal.js` (`:770-792`), but it checks **size, not freshness**: an old `portal.js` passes it.
Recommend, no new scripts:
1. `check_app_integrity.py` must stay green: the new field is a Custom Field on a stock doctype, which is allowed, not a redefinition (lesson 7). Run it with a bench.
2. `check_undefined_js.js` matters most here: the plan deletes about 600 lines (`hdlGap*`, the old pop-up). A leftover caller is a ReferenceError that does nothing until a user taps. Proven it runs in CI.
3. The engineer's own tests are the gate for the rest: the SEC-1 break test (employee set-aside refused over real HTTP), R1/R2, the forced second-insert failure that leaves no first check-in, the payload test for 12:05 AM/PM, and a DOM scan for `\b\d{2}:\d{2}\b` in 12-hour mode. **Each must be seen failing first** (verify-before-you-say-it, habit 5).
4. A fresh-site run built the way CI builds one (lesson 6) is the proof the column appears via `after_install`.
For US-13 only: the grep that `toLocaleTimeString` in `public/js/ess` finds only the helper. Not a gate for release A.

## Assets and cache busting (closes my OPS-4 open item)

- **Proven today:** `origin/main`'s `deploy.yml` runs `refresh_bench_files.sh` at line 505, same as dev. My earlier "not checked: whether main's workflow has it" is closed.
- Still true (memory): the `?v=` number is one timestamp from `assets.json`; a `docker cp` without bumping it leaves browsers on old JS. A normal deploy goes through the refresh script, so this is only a trap for hand-copies.
- Three-way proof after each deploy (lesson on green deploys): (1) the image tag on **every** app container is the same (`docker ps` plus `docker top`, not `docker ps` alone); (2) `assets.json` in the sites volume matches the one in the image; (3) the new function name is in the **served** `portal.js` from the site URL, with the `?v=` the page shows. A green run of an old tag passes all the workflow's gates.
- **Page weight:** `portal.js` is 1,417,258 bytes raw (proven, earlier). Net removal of about 600 lines is expected to lower it; the helper adds little. **Not measured.** Recommend one gzip size before and after, and a 3G timing on the dev site against the 2.5 s budget.

## One release or two

**Recommend two, as the engineer proposes, but I would draw the line a little differently and I disagree on one detail.**
- **Release A** (steps 1-6, 8): server rules, field, setting, employee screens, HR card, attendance-flow times. Agree.
- **Release B**: manager Held rows and the whole-portal sweep. Agree it is separate. The engineer also recommends cutting manager short days; **I agree**, for the reasons in 3.7 and 3.9.
- Why two is safer: a bigger single release puts a 40-60 site time sweep (a guess, **not counted**) in the same deploy as a server rule that can refuse requests. If something is wrong you cannot tell which change caused it, and one rollback undoes both.
- **Order inside A:** server and column first. Phones on old JS then still work for held days with one time; they only fail on a set-aside tap or a one-time request on an even day.

## Where I agree and disagree with the engineer

| # | Point | Position |
|---|---|---|
| 1 | Custom Field, not child table / second request / hidden text | **Agree.** Lowest rung; same path as the field beside it. |
| 2 | "A migrate is needed" | **Agree, with a correction to mine.** Deploys migrate every time, so no new step; the new fact is one column on every tenant. |
| 3 | Cut manager short days | **Agree.** |
| 4 | Read the 12/24 key live, outside the cached block (D5) | **Agree.** Proven: the cached block `portal_features_global` has a 3,600 s expiry (`hr_api.py:1678-1706`), so a cached flag would lag an HR change by up to an hour. This **overrides my OPS-1/2**. Cost: one `get_default` read per `get_available_features` call. **Not checked:** whether `get_default` is itself cached by Frappe; I expect it adds negligible load, and the engineer says it is +1 read. |
| 5 | `localStorage` hint to avoid first-paint flash | **Partly disagree.** The redraw when the flag arrives is the part that is needed. The hint is polish for 24-hour tenants only, and a stale hint after HR flips the setting corrects itself on the next load. Level: Consider, P3. If kept, try/catch and "hint only" as the engineer says. |
| 6 | Read the setting with `frappe.db.get_default`, no hrms edit | **Agree.** Keeps one app out of the release. |
| 7 | US-13 as release B | **Agree, plus a warning.** The engineer says the default is 12-hour. Then release A shows 12-hour on the attendance flow and **24-hour everywhere else** on every tenant, DTC staff included, until B ships. That reads as a bug. Recommend one of: ship A and B close together, or keep the default at 24-hour (today's look) until B and let HR switch it on. **Needs Surbhi's word; D2 and the default are hers.** P2. |
| 8 | 4 server sentences follow the setting | **Agree**, cheap. Still her call (it changes D2). |
| 9 | Short-day request counts against the monthly limit | **Agree** (a brake). With 120 minutes the flag fires less often than at 60, so the pay-raising exposure is smaller. |
| 10 | Threshold 60 | **Superseded: 120.** The engineer's worry that a normal DTC day sits near the line is weaker at 120 (a 40-minute break leaves 80 minutes of margin, inferred). Still worth measuring DTC October's spread once; **not checked**. |
| 11 | Query estimate "+3 reads at send, p95 1.5 s" | **Accept as an estimate only.** Recommend timing `send` on the dev site against the 1.5 s self-service budget (`nfr-budget.md`) before pushing to main. |
| 12 | SEC-1 refuses after OPS-4 checks (D7) | **Agree**, and it means the three-way asset proof is a hard gate, not a nicety. |
| 13 | Whether `security.log` writes on production | **Not checked** (engineer's #10). Recommend reading the file's size on dev after a forced SEC-1 refusal; AC-34 depends on it (memory: ALV-391). |

## Release plan for the user to approve (not run)

1. **Local:** engineer's tests green; `check_app_integrity.py`, `check_undefined_js.js` clean. Stop and report.
2. **Dev, on her word:** push `dev` (one batched push, lesson from 10 Sep). Wait for CI green and the deploy to finish. Prove the landing three ways. Count sites with the column. Time `send`. Test phone and a stale-cache phone.
3. **Dry run on a copy of production data** per `REHEARSAL.md`: migrate time, column present on a DTC-size copy. **Not done.**
4. **Main, on her word, night window IST:** same checks. Disk headroom gate is already in the workflow (`:272-283`).
5. **Rollback line:** previous `prod-<sha>` tag from `alvoraa-app` (confirm it exists first), migrations off, decline waiting two-time requests first.
Monitoring: nothing new. Recommend reading `security.log` and the Error Log for refusals in the first week; no new alert (no new stack).

**Subtract pass:** I removed my own OPS-1/2 cached-key advice (the engineer's live read replaces it), OPS-5 (superseded by D7), the "check workflow has refresh script on main" open item (closed), and a proposed separate migrate gate (the deploy already migrates and backs up). I added no new container, job, script or alert. Remaining deletable: the `localStorage` hint (S4 row 5).

---

# §5 Release readiness (29 Nov 2026), release 1

Read: worktree `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-simplify`, branch `slice/alv-punchfix-simplify` at **8cef4042**, which contains `origin/dev` **3ac90381** (checked: `merge-base --is-ancestor`). Diff vs dev: 17 files, no change to `hooks.py`, `patches.txt`, compose, Dockerfile or nginx (checked with `git diff --stat`). No image tag exists for this branch yet.
Labels: **ran** = I ran it today · **read** = read in a file · **not checked**. Decision column is blank for Surbhi.

## Verdict: READY WITH CONDITIONS (for dev). Not yet for main.

**Bad news first.**
1. **Rollback can cost pay.** A waiting two-time request approved on old code writes one check-in on an even day. The day turns odd and may become Held and unpaid. Decline or hold such requests before any rollback (query below).
2. **The previous production image tag was not checked.** I cannot read the server. Without it the rollback line is a template.
3. **The migration dry run was on an empty test site, not production data.** Column add time on DTC-size data is **not measured**.
4. A known P2 from the test report is Surbhi's call: take back and resend uses the monthly limit twice on a short day (R2-3 item 2). Not an ops risk, but it should be decided before main.

## Dry run (ran, on the pfs stack)
Stack: `pfs-bench`, `pfs-db`, `pfs-redis`, site `test_site`, image `alvoraa-app:dev-52f54cf`, this worktree mounted. Started, used, stopped (all three show Exited at the end, checked with `docker ps -a`).
- Before: I deleted the Custom Field row and dropped the column on `test_site` to put it in the pre-release state; read back: column gone.
- `bench --site test_site migrate`: **34 s, no error or traceback** in the output. Read back after: column `alvoraa_missing_time_2` exists, type `time(6)`, nullable; Custom Field row exists, Time, not hidden.
- Second migrate: **27 s, no error**; exactly **1** Custom Field row for the name. So it is safe to run twice (the deploy runs it every time).
- **Not covered:** a copy of production data, `REHEARSAL.md`, and a count across several sites. `test_site` has 1 Attendance Request row, so the table-size cost is **not measured**. Inferred small (one nullable column), unproven on our MariaDB version.
- Left behind: `test_site` now has the field again (as intended); `/tmp/mig1.txt` and `/tmp/mig2.txt` inside `pfs-bench`.

## Collision check (read-only, ran)
- `origin/dev` = 3ac90381 (ALV-495). Its CI and Build Image were both **success** (28 Nov). `gh run list --status in_progress`: **none running**. Nothing for a dev push to cancel today.
- CI takes about 54 min and Build Image about 21 min on the last run (read from the list). Do not push twice in that window (CLAUDE.md §1, 10 Sep lesson). Batch into one push.
- `deploy.yml` on main already runs `refresh_bench_files.sh` (line 505) and `migrate` (`--site all`, with a backup first). Read via `git show origin/main`.

## Rollout (every step on Surbhi's word)
| Step | Action | Marked |
|---|---|---|
| 1 Local | Done by engineer and test engineer. Remaining: `check_app_integrity.py` and `check_undefined_js.js` clean (CI runs both). Report and stop. | |
| 2 Dev | One batched push of the branch to `dev` (after fetch and rebase; read the incoming diff). | **FOR SURBHI TO APPROVE** |
| 3 Dev checks | The list below, then Surbhi tests on dev, including one phone with a cached old tab. | |
| 4 Main | **Only in the night window IST, only on Surbhi's word.** Production's migrate adds the column on every site in the stack, DTC and Grace included. | **FOR SURBHI TO APPROVE** |

## Commands
For Surbhi to approve. I ran none of these.
1. **MARKED FOR SURBHI TO APPROVE** `cd /Users/mac/hr-app/.claude/worktrees/alv-punchfix-simplify && git fetch origin dev && git rebase origin/dev` (read what came in), then `git push origin HEAD:dev`. Nothing else is needed: the push triggers CI, Build Image, then the automatic Deploy, which backs up, pulls, refreshes assets, migrates all sites and restarts nginx. No hand-listed services, no `docker cp`, no `bench build`, no `clear-cache` (lesson 1).
2. **MARKED FOR SURBHI TO APPROVE** (main, night window): the merge to `main` and push, in the form she names. I do not write it here, because the exact source commit is hers to choose after dev testing.
3. If the automatic dev Deploy fails: `gh workflow run Deploy --ref dev` (lesson 14). **MARKED FOR SURBHI TO APPROVE.**

## Checks after the deploy (dev first; read-only; for Surbhi to approve)
1. **Same tag everywhere:** `docker ps` plus `docker top` for every app container in the dev stack show one image tag, and the worker processes are alive (not `docker ps` alone, lesson 15).
2. **Pin file:** `.image.dev.env` shows the new tag.
3. **Assets, three ways:** (a) `sites/assets/assets.json` in the sites volume equals the image's; (b) the `?v=` number on the served page matches its mtime; (c) the served `portal.js` from the site URL contains a name from this change (for example `pfxRows`, read in the diff) and not `hdlGap`. `portal.js` is about 1.4 MB, so a half-updated cache is easy to miss. The deploy gate checks size only, not freshness.
4. **Column on every site, counted:** for each site, `bench --site <site> execute frappe.db.has_column --args '["Attendance Request","alvoraa_missing_time_2"]'`, stdout and stderr both captured. Expect true on N of N, and write N. Do not trust "migrate finished".
5. **Behaviour:** on a dev tenant, send a held day with one time, then a short day with two times; an employee set-aside is refused with the plain sentence; a one-time request on an even day is refused.
6. **Old tab:** a phone that still has the old `portal.js` sends a set-aside and sees the plain refusal, not a stack trace.
7. **Speed:** time `send` on dev against the 1.5 s self-service budget; one gzip size of `portal.js` before and after against the 2.5 s page budget. Both **not measured yet**.
8. **security.log:** after the forced refusal in step 6, its size is above 0 (ALV-391 says it was 0 bytes everywhere; AC-34 depends on it).

## Rollback
- **How:** redeploy the previous tag, migrations off, through the Deploy workflow's `run_migrations` input. **MARKED FOR SURBHI TO APPROVE.** Real time is about 7 min (6:54 dev, 7:09 production, read from logs on 22 Sep, **not re-measured**).
- **The tag:** the last good `dev-<sha>` / `prod-<sha>` must exist in `alvoraa-app`, not `hr-app` (lesson 17). **Not checked.** Surbhi or I need to list the package's tags before main. Dev's previous tag is the one from the ALV-495 build.
- **The custom field:** stays. Old code never reads it. Do not drop it (one-way, no gain). A later re-deploy finds it and updates it.
- **Waiting two-time requests:** old code reads only `alvoraa_missing_time`. Before rolling back, per site, count and list Attendance Request rows with `alvoraa_missing_time_2` not null and `docstatus = 0`. Have HR decline or hold them. Exact "waiting" state names: **not checked**; read the doctype's workflow first.
- **Approved two-time requests:** safe (both check-ins are real and linked; read in the engineer's notes, not re-read by me).
- **Mid-migration stop:** if a migrate stops halfway (1,780 queued deletes, 2026), later sites miss the column. The server's `second_ready()` guard (read at `punch_fix.py:244`) makes such a site behave as one-time only, so it fails soft. Fix by re-running migrate for that site.

## Monitor (nothing new to install)
First week, on dev then main: the Error Log and `security.log` for refusals and tracebacks from `punch_fix`; the `rq:workers` registration and heartbeats and the queue length (lesson 15); disk headroom (the workflow already gates on it); count of Attendance Requests with the second time set, to see use. Alert: none new; no new stack.
At month-end the HR card is busy; nothing here adds a queue, worker or job.

## Subtract pass
Removed from my draft: a separate load test, a new alert, a migration gate script (the deploy already backs up and migrates), a data patch (none needed). Removed nothing else. No new container, volume, job or dependency is added by this slice.

---
# §5b Release 2 - release readiness (1 Dec 2026)
Read: worktree `alv-punchfix-r2`, branch `slice/alv-punchfix-r2`, HEAD 9707876f, `git diff bb9918dc..HEAD` (bb9918dc = release 1's dev CI/Build, green). Advice only. I ran no deploy, push, server or `hrlocal-*` command and no dry run (none needed, see OPS-1). Decision column is blank for Surbhi.

| ID | Recommendation | Why (label) | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | No patch, no migrate step of its own. `alvoraa_time_24h` is a new allowed value in the existing `ALLOWED_ORG_SETTINGS` allow-list, stored by `frappe.db.get_default` (the same Default Value store as other org settings). | Fact: read `hr_api.py` diff; no field, no patch file, no schema change. Missing key = 12-hour. Read live, so no cache clear. | Writing a patch for it would be pure waste. | FYI | |
| OPS-2 | **User-visible change on release day (P2): every tenant flips from 24-hour (release 1, live) to 12-hour at deploy.** Recommend: tell HR before the main push, in one line: "Times will show as 1:30 PM. To keep 13:30, tick 'Show times in 24-hour form' on the Attendance rules card." Recommend **pre-setting `alvoraa_time_24h = 1` on DTC and Grace after the main deploy only if Surbhi says they want to keep 24-hour**; I recommend asking, not assuming. Do it through the HR Manager's own tick box (it is logged and permission-checked), not by hand on the server. | Fact: default is 12-hour per the diff. Not known: what DTC/Grace staff prefer; ask Surbhi. | HR sees every time change overnight and raises it as a bug. | Recommend | |
| OPS-3 | Asset bump: `portal.js` 1,426,505 to 1,428,802 bytes (+0.2%); gzip -9 381,594 to 382,787 (+1.2 KB). `panels.css` 252,855 to 253,372 (+0.5 KB). | Measured today, local, `wc -c` and `gzip -9` on the worktree vs bb9918dc. Negligible against the 2.5 s page budget. Load time itself: not measured. | none | FYI | |
| OPS-4 | **Assets trap (P1 check, not a code change).** The sites volume hides the image's assets, so a green deploy can still serve old `portal.js`. After each deploy prove it three ways (below). Browsers also keep old JS until the `?v=` stamp in `assets.json` changes; check it moved. | Lessons in deploy-pipeline-traps and `sites-volume-assets-stale`; I did not test the live refresh step. Not checked: whether deploy.yml still compares assets.json after refresh. | Staff on stale JS see 24-hour times or a broken tick box. | Recommend | |
| OPS-5 | CI: DOM runner `EXPECTED_BROWSER_TESTS` is 35; `RUN` gains 2 files (33 + 2 = 35, counted in the diff). Fine. But the `RUN` comment names only one new file; cosmetic. New Python modules `test_punch_fix_release2_alv490` and `test_punch_fix_release2_qa` are **not** in `scripts/ci_test_timings.json` (grep: no "release2"). | Fact: `ci_test_part.py` lines 12-13 say a missing file counts as the median, so they will run; only the split is slightly less even. Nothing to edit. Optional: add real timings after the first CI run. | Nothing breaks. | P4 | |
| OPS-6 | The 3 `test_attendance_correction` holiday failures do **not** make CI red today. Latest dev CI, run 46463261896 (sha 188b4192, 30 Nov): conclusion success. | Fact: `gh run list --branch dev`. In its log the only `test_attendance_correction` lines are ruff lint notes (non-blocking). I did not find those tests failing in that log; I could not tell whether they run in CI at all (Python tests parts 4/5 showed other holiday tests pass). They may fail only on the local bench. Not proven which. | If they do run in CI they would have shown red. | FYI | |

## Rollout, local to dev to main (all for Surbhi to approve; I ran none)
1. **Local:** done by engineer/QA (reports 04b). Report and stop.
2. **Dev, on her word:** `git fetch origin dev && git rebase origin/dev` (read what came in), then `git push origin HEAD:dev`. CI, Build Image, then automatic Deploy. No hand-listed services, no `docker cp`, no `bench build`, no `clear-cache`. If Deploy fails: `gh workflow run Deploy --ref dev`.
3. **Main, on her word, night window.** Warn HR first (OPS-2).

## Checks after deploy (dev first, then main; read-only)
1. One image tag across the stack's app containers, and `docker top` shows live worker processes (not `docker ps` alone). Pin file (`.image.dev.env` for dev) shows the new tag.
2. Assets three ways: `assets.json` in the volume equals the image's; served page `?v=` moved; served `portal.js` contains `ptClock` and not `PT_12H` (names read in the diff; `PT_12H` is gone).
3. On a tenant with no setting: a time shows "1:30 PM". Tick the box as HR Manager, reload: "13:30". Untick and reload: back to 12-hour.
4. As a non-HR user, `set_org_setting alvoraa_time_24h` is refused and `security.log` grows (ALV-391 says it was 0 bytes; check).
5. Capture stdout and stderr on every `bench execute`.

## Rollback
Redeploy the previous tag, migrations off (Deploy `run_migrations` input), about 7 min (not re-measured). Tag must exist in `alvoraa-app`, not `hr-app`: **not checked**. Before rolling back, as with release 1, decline waiting two-time requests (`alvoraa_missing_time_2` set, `docstatus = 0`), per site. The setting row stays; old code ignores it. Nothing to undo in data.

## Monitor
Error Log and `security.log` for refusals and tracebacks; `rq:workers` heartbeats and queue length; disk headroom. First-week signal: HR questions about time format. No new alert, no new container.

## Subtract pass
Removed from my draft: a patch to pre-set the key, a timings edit, a CI gate for it. Nothing else.
