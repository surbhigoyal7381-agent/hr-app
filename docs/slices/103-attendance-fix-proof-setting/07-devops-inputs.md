---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635
artifact: 07-devops-inputs
author: hrms-devops-engineer
tier: 1
read_from: worktree .claude/worktrees/103-proof-setting, branch slice/103-proof-setting, SHA e51690c2. Files only. No bench, container, dev or production was touched. Nothing run.
---

# 103 DevOps inputs (advice only; Decision column is Surbhi's)

## §1 Brief (9 Dec 2026)

**Bad news first.** Switch 2 (held-day proof) adds a mandatory upload on the commonest fix, and the six-month clean-up that would delete these files is **OFF**. Files then stay for ever. This is brief Q9, not a build blocker, but it is a switch-on blocker.

| ID | Recommendation | Why (label) | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Do not switch proof on at any tenant until a retention answer exists: either set `alvoraa_dayfix_erase_enabled` for that site (after counsel) or write down that files are kept. | **Proven** (read `expense_evidence.py:206, 906`): the pass returns `switched_on: 0` unless the site config holds the key. **Proven** (`hooks.py:824`): the daily job exists and is one entry already scheduled. | Files pile up with no clock. Legal and disk problem together. | Recommend, P2 | |
| OPS-2 | Disk is not a worry from this slice alone. Measure free disk and the `File` table size on dev before switch-on, to give the real baseline. | **Proven** caps (`expense_evidence.py:118-126`): stored image max 1 MB, stored PDF max 3 MB, accepted raw image 12 MB, then shrunk. **Estimate**: 495 staff x about 4 fixes a month x about 0.5 MB = about 1 GB a year. Basis: DTC headcount from memory notes, my own guess at fixes per month and photo size. **Not checked**: real fix volume, real average file size, free disk. | Low risk. The danger is a surprise, not the size. A full disk once took production down for nine days (10 Sep). | Recommend, P3 | |
| OPS-3 | Backups: expect growth equal to the file growth, about 1 GB a year (estimate, same basis). Do not change backup plans. | **Not checked**: I did not read the backup job, its size or whether it includes private files. | Only matters if private files are left out of backups; then proof would be lost with a restore. | Consider, P3 | |
| OPS-4 | The 60 uploads per hour per user limit is shared with bills. Keep it. | **Proven** (`expense_evidence.py:386`, `limit=60`, POST only). One person raising a fix needs 1 upload, so 60 is far above real use. | None. Do not add a new limit. | FYI | |
| OPS-5 | Bulk approve: keep the 20-row cap; do not raise it. | **Inferred** from the brief: each row is its own `decide()` in its own savepoint, so it is 20 sequential single approvals in one web request. **Not checked**: how long one `decide()` takes (it may rebuild a day's attendance). Not measured on any bench. | A slow request near the web timeout; a failure partway leaves earlier rows done (that is the intended design). | Recommend, P2: time one `decide()` on the local bench, then say the 20-row figure | |
| OPS-6 | Run the bulk approve in the web request, not a background job. | **Inferred**: 20 rows is small, and a background job needs a worker listening and a progress screen (new moving parts). Rung: reuse what exists. | Needless complexity. | Recommend, P3 | |
| OPS-7 | No new container, queue, volume, app or dependency. | **Proven** from the brief: two Custom Fields on Company, a few on Attendance Request, one JS control reused. | None. | FYI | |

**Red flags**
1. Switch-on before the erase decision (OPS-1).
2. Bulk approve timing is unmeasured (OPS-5). Over-run on a slow site is the one new runtime risk.
3. The new Custom Fields reach every tenant on migrate (tenants run the same app). Fields default to 0, so nothing changes until HR ticks a box. **Inferred**, not checked on a copy; the migration dry run in §5 must confirm.

Subtract pass: I removed a proposed "disk alert" and a proposed bulk queue. Nothing else.

## §2 Design (9 Dec 2026)

| ID | Recommendation | Why (label) | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-8 | Add the file control to the held-day panel by calling the existing `evInit` and `upload_evidence`. No new script or library. | **Proven** (`portal.js:13552`): `evInit` is already in the shared portal file, so extra JS weight is about zero. The control is one small block of HTML. | Copying the control creates a second code path to keep right. | Recommend, P3 | |
| OPS-9 | The real 3G cost is the photo, not the page. Test one real 4 MB phone photo over a throttled link on the local bench before sign-off. | **Estimate**: a 4 MB photo on a slow 3G link (about 0.5 to 1 Mbit/s, my assumption) takes about 30 to 60 seconds, longer if the client does not shrink before sending. **Not checked**: whether the browser shrinks first, and the 2.5 s page budget applies to the page, not the upload. | A worker on a weak signal gives up; their fix is never sent. The brief already offers "ask your manager to raise it". | Recommend, P2 | |
| OPS-10 | The error message when the upload fails must say what to do: try again, or ask the manager to raise it. | **Proven** (brief §12): this is the named support-ticket risk. | Tickets. | Recommend, P3 | |
| OPS-11 | Files must stay private files. Held-day files go through `upload_evidence` unchanged, so `is_private = 1`, the name is generated, and the file has no parent until the request exists. Add one test: after raising a held-day fix, the File row has `is_private = 1`, and an unrelated employee gets a refusal on the URL. | **Proven** (`expense_evidence.py:422, 517, 834, 958` all use or check `is_private`). **Not checked**: that the held-day path binds the file the same way; it does not exist yet. | A public `/files/` URL would expose a worker's pay evidence to anyone with the link. | Recommend, P1 for the release | |
| OPS-12 | Never log or return a file's URL in a list endpoint, error line or bulk-approve result. Return the request name and a sentence only. | **Inferred**: bulk approve is a new endpoint that will carry row results. | Leaks to logs. | Recommend, P2 | |
| OPS-13 | nginx needs no change. | **Proven** (`deploy/nginx.conf:176, 405`): the general limit is 50 MB, higher than the 12 MB accepted raw image. The 1 MB limits are on the webhook and field check-in routes only. | Touching nginx.conf has a live-site restart risk (lesson 13). | FYI | |
| OPS-14 | Never make a file public, a CDN or object store is not needed. | **Inferred** at about 1 GB a year (OPS-2). | New cost and a new public-path risk. | FYI | |

Not done in §1 or §2: no timing, no disk reading, no read of backups, no container or site checked. All numbers marked estimate are mine, not measured.

## §3 Requirements (9 Dec 2026)

Read: brief, agreed design (both switches default ON), my §1-§2. Files only. Nothing run, no bench or container touched, so every timing below is a requirement to measure, not a result.

**Correction to my §1 red flag 3 (it said default 0).** Surbhi's 9 Dec decision makes both fields default 1. On release every company on every tenant, DTC included, needs proof at once. So OPS-1 (no retention clock) now bites on release day, not at a later switch-on. **P1 for release: Surbhi with counsel decides retention, or accepts in writing that files are kept.**

| ID | Requirement (testable) | Label | Level | Decision |
|---|---|---|---|---|
| OPS-15 | **Bulk approve stays inside the web request.** No background job, queue or worker. Server refuses more than 20 rows with a plain sentence; test posts 21 and expects the refusal and zero rows decided. | Inferred (OPS-6) | P2 | |
| OPS-16 | **Timing budget.** Before sign-off, time one `decide()` on the local bench (a held-day row and an ordinary row, five runs each) and write the median and worst in the test notes. Pass if 20 sequential rows take under 10 s at the worst figure. The 10 s is `[ASSUMPTION]`, mine. **Not checked**: the real web timeout in nginx and the app server. Read it before fixing the number. If 20 rows miss it, lower the cap, do not add a queue. | Unknown until measured | P2 | |
| OPS-17 | **Upload limit reused.** The held-day file goes through the existing `upload_evidence` and its 60 uploads an hour limit. No new limit, no new route, no nginx change. Test: the held-day path hits the same limit as a bill upload. | Proven (OPS-4, OPS-13) | P3 | |
| OPS-18 | **Private files only.** After a held-day fix with a file, the File row has `is_private = 1`, and an unrelated employee gets a refusal on its URL. The bulk-approve and verify endpoints never return a file URL or file name. | Proven pattern; new path unchecked | P1 | |
| OPS-19 | **Log bulk outcomes as counts only.** One log line per bulk call: approver role, rows asked, approved, left out, and a count per left-out reason. No names, no request ids, no file ids, no note text. Test reads the line and greps for a known employee name: none. A crash inside one row is logged as a count and does not stop the other rows. | Inferred | P2 | |
| OPS-20 | **Migration, existing rows.** The dry run is a copy of a real tenant database (`REHEARSAL.md`), never production. After migrate it must show: (a) every existing Company row has both switches = 1, counted and equal to the Company count, not spot-checked; (b) every existing Attendance Request has the proof-required stamp = 0 and the same status as before, counts equal before and after; (c) a request waiting before migrate can still be approved with no file; (d) a new self-raised request with no file is refused. Say which tenant copy and the counts read. | Not run | P1 | |
| OPS-21 | **Default 1 must reach old Companies, not only new ones.** A Custom Field default does not fill rows that already exist. The dry run must prove existing rows got 1 (OPS-20a), or a patch must set it. Patch must be safe to run twice and must not overwrite a company where HR has already unticked. | Inferred, not checked | P1 | |
| OPS-22 | **Stamp is exempt-by-absence.** The stamp is written only at insert. Re-running migrate, or editing the Company switch later, never changes the stamp of an existing request. Test: tick off then on, existing stamps unchanged. | Inferred from brief §5 | P2 | |
| OPS-23 | **Run on a fresh site built the way CI builds one** (lesson 6), and run `scripts/check_app_integrity.py` (lesson 7): no Frappe doctype redefined. Custom Fields must exist after a fresh install, not only after a migrate. | Not run | P2 | |
| OPS-24 | **Rollback.** (a) Fast hold, no redeploy: HR unticks both switches per company; new requests need no proof. Requests already stamped 1 still need proof or a decline, so state this to Surbhi. (b) Code rollback: redeploy the previous image tag with migrations off (lesson 20). The Custom Fields stay in the database and are harmless. Before any deploy, name the previous tag and confirm it exists in the package we pull from. Expect about 7 minutes for the deploy wait (lesson 22). Not measured for this slice. | Inferred | P1 | |
| OPS-25 | **After deploy, prove it three ways** (lesson 14 and `deploy-pipeline-traps.md`): pin file, container tag on every app container, and the new code in the file. Compare `assets.json` in the sites volume with the image, because the portal JS changed. Then count companies with switch = 1 on that stack. | Plan only | P2 | |
| OPS-26 | **Disk gate before the image pull**, as the deploy already does (lesson 16). Read free disk on dev before switch-on (OPS-2). Files grow about 1 GB a year (estimate). No new alert. | Estimate | P3 | |

**Waiting for Surbhi:**
1. **Retention (brief Q9), now a release-day matter.** Options: set `alvoraa_dayfix_erase_enabled` after counsel, or write down that files are kept. My recommendation: decide before dev-to-main, not before dev.
2. **Default 1 on DTC at release.** All 495 staff need proof from the first day. Option I would offer: release with the default 1 on new companies and set DTC's switches by hand after the release. Her call, as she chose default ON.

Subtract pass: I removed a proposed bulk queue, a bulk-approve alert and a new rate limit. Nothing else.

## §4 Strategy (9 Dec 2026)

Read: `00-impact-analysis.md` (HEAD c3e9b82b), `deploy/nginx.conf`, `deploy/compose/docker-compose.app.yml`, `scripts/` names. Files only. Nothing run, no bench, container or site touched. Every timing is still unmeasured.

**Bad news first.** Bulk approve will probably break the 2 s budget, and nobody has timed it. Twenty `decide()` calls is 20 times one call. The 2 s rule in `nfr-budget.md` is the budget; the 120 s limits below are only a safety net.

| ID | Recommendation | Label | Level | Decision |
|---|---|---|---|---|
| OPS-27 | **Image and Compose: no change.** No new container, volume, app, queue or nginx edit. Same image, same pin files, same bare `up -d`. Do not touch `deploy/nginx.conf` (lesson 13). | Proven: engineer's section 3 lists no Compose or nginx file | FYI | |
| OPS-28 | **Install order.** (1) image lands, (2) `bench migrate` per site, (3) patches run, (4) `held_day.after_migrate` creates the 6 Custom Fields, (5) restart backend and workers on the one tag. Code running before the columns exist would read a missing column. Deploy must migrate every site, and the run log must show the count migrated equals the count of sites (an earlier stuck migrate left sites behind). | Inferred from engineer section 8 and hooks lines | P1 | |
| OPS-29 | **Dry run on a copy of a real tenant DB (`REHEARSAL.md`), counts not spot checks.** Before: Company count N, Attendance Request count R and its count per status. After migrate: (a) Companies with both switches = 1 must equal N; (b) requests with stamp 0 must equal R, same count per status; (c) migrate a second time, then count both again, same numbers, and one Company I unticked beforehand is still 0; (d) a waiting request approves with no file; a new self-raised one without a file is refused. Name the tenant copy and print the numbers. | Not run | P1 | |
| OPS-30 | **Agree with the engineer: no patch for the default.** A patch runs before `after_migrate`, so the column does not exist yet. The Check default 1 is inferred to fill old rows (Frappe builds `NOT NULL DEFAULT 1`; not run). If (a) fails, use the engineer's guarded UPDATE that only runs when the column was created in that run. Also test one more case: migrate on a site with zero Companies must not fail. | Inferred | P1 | |
| OPS-31 | **Migration risk is low in size, high in reach.** The ALTER on Company is a few rows. Attendance Request gets 4 columns; on a big table an ADD COLUMN can lock writes while it runs. Read the row count in the dry run and time the migrate, and write both down. | Unknown: Attendance Request size on DTC not read | P2 | |
| OPS-32 | **CI gates to add: none new.** Use the existing ones: `scripts/check_app_integrity.py`, the fresh-site build, the SEC-1 to SEC-9 tests. Add one test that builds a fresh site and asserts both Company fields exist after install, not only after migrate (OPS-23). A gate that cannot fail is not a gate: break the guard on purpose once and watch the test fail. | Plan | P2 | |
| OPS-33 | **Bulk approve: DISAGREE with the engineer's framing, AGREE with the design.** Agree: stay in the web request, no queue, cap 20 enforced on the server, lower the cap if slow (OPS-15). Disagree: the engineer wrote that the 2 s budget is "knowingly argued" and sets the bar as 10 s. Both numbers are not a decision yet. 10 s is my own guess (OPS-16). Facts: nginx waits 120 s (`nginx.conf:177`) and gunicorn 120 s (`docker-compose.app.yml:263`), so nothing times out, but one request holds one web worker for its whole run. Worker count and what else shares it: not checked. Recommend: time `decide()` first (AC-74). Pick the cap as the largest N where the worst median-times-N stays under the figure Surbhi accepts. If she wants the 2 s rule kept, the cap is probably 2 to 5, and I will not guess it. If she accepts a longer wait for a button the user pressed on purpose, she should say the number in writing (OQ-4). Never raise the cap above 20. | Inferred, unmeasured | P2 | |
| OPS-34 | **Release default is the real risk, not the code.** Everyone is asked for proof on day one. Fast brake: untick both boxes per company (new requests only, stamped ones still need a file or a decline, AC-71). Recommend the DTC boxes are set to 0 by hand straight after migrate only if Surbhi says so, and read back as a count. | Plan | P1 | |
| OPS-35 | **Rollback.** Redeploy the previous tag with migrations off (lesson 20). Custom Fields stay and are harmless. Before the deploy, name that tag and confirm it exists in the package we pull from. Expect about 7 minutes of dead wait (lesson 22). | Inferred | P1 | |
| OPS-36 | **Release path.** Local, then dev on Surbhi's word, then dry run counts above on a dev copy, then main on her word. Retention (brief Q9) blocks main, not dev. Run the deploy-pipeline checks of OPS-25 after each. | Plan | P2 | |

**Where I agree with the engineer:** rung 3 plus 4 and no new DocType; stamp written in `before_insert` only (OPS-22); fields from `after_migrate` and `after_install`; no patch; log counts only (OPS-19); the guard fix for new Companies, with a test that a non-System-Manager can still insert one; moving `decide()`'s gate block into one helper is acceptable if the full `decide` test files (33) pass, but it is the engineer's call, not mine.

**Where I disagree:** only OPS-33, the bulk timing.

Subtract pass: I dropped a proposed extra CI script and a Custom Field size check. Nothing else removed.

## §5 Release readiness - 9 Dec 2026

Read: worktree `103-proof-setting`, HEAD `19c489858`, `03-implementation-notes.md`, `04-test-report.md` (round 2, pass with P3 defects), `deploy.yml`, `refresh_bench_files.sh`, `hrms_employee.py`. Ran no container, deploy or push command. Not read: server state, previous image tag, backup job.

**Verdict: ready with conditions.** No blocker for dev. Main is blocked by C1 and C2.

**The stale portal.js question (answered).** Fact: `hrms-employee.html:46,47,84` carry `?v={{ asset_version }}`; `hrms_employee.py:29` sets it to `get_build_version()`, the mtime of `sites/assets/assets.json`. `refresh_bench_files.sh:55-67` copies bundles first, `assets.json` last, with `cp -p`, so the stamp is the image's own file time. Inference: a real deploy changes the stamp only if the image build rewrote `assets.json`; the local stack did not (tester saw it). nginx serves `/assets/` as `immutable` for 30 days (`nginx.conf:228`), so an unchanged stamp means an old file stays. A phone with the portal already open keeps the old form until reload: it posts no file, and the server refuses it with the proof message (fails closed, no bad data). Not checked: what the service worker caches.

| ID | Item | Label | Decision |
|---|---|---|---|
| OPS-37 | After each deploy, compare `assets.json` mtime in the sites volume with the deploy start time, and read the `?v=` in the served page twice (before, after). Different values or the deploy did not land. | Recommend, P1 | |
| OPS-38 | Tell HR: after release, reload the portal once. Old open tabs get a refusal sentence, not a broken save. | Recommend, P3 | |

**Rollout.** (1) Local: done, 53 of 53 DOM tests, migrate proved on e2e603. (2) Dev, on Surbhi's word only. (3) Dry run on a copy of a real tenant (below). (4) Main, on her word, in the night window, after C1 and C2.

**Dry run counts (OPS-29), on a copy of the DTC database, never production.** Before: Company count N; Attendance Request count R and R per status. After migrate: (a) Companies with both switches = 1 equals N; (b) requests with stamp 0 equals R, same count per status; (c) untick one Company, migrate again, it stays 0 and the other N-1 stay 1; (d) read the migrate time and R (OPS-31: ADD COLUMN on Attendance Request, size on DTC unread); (e) migrated sites = total sites in the run log. Local result (fact, 10/10 and 53 rows) is not a substitute: only 10 companies and 53 requests.

**Deploy commands. FOR SURBHI TO APPROVE. Not run. Placeholders in angle brackets.**
- Dev: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<dev-tag>` (the automatic run uses main's workflow file, lesson 14).
- Main: only after her explicit word: `gh workflow run Deploy -f environment=production -f image_tag=<prod-tag>`. Do not hand-list services; bare `up -d`. No nginx or Compose file changes in this slice (OPS-27).

**Checks after deploy.** (1) Pin file (`.image.dev.env` for dev, `.image.env` for production) shows the new tag. (2) Every app container reports that tag, and `docker top` shows live processes (lesson 15). (3) New code is in the file inside the container. (4) OPS-37 stamp check. (5) Count Companies with switch = 1 on that stack, equal to N. (6) Portal assets step in the run log is green. (7) `rq:workers` registered. (8) Raise one fix with a file on a dev test company, approve it.

**Rollback.** Fast hold, no redeploy: HR unticks both switches per company. New requests then need no proof. Requests already stamped 1 still need a file or a decline (AC-71), so say this to Surbhi. Code rollback: redeploy the previous tag with migrations off; the new columns stay and are harmless. Expect about 7 minutes of dead wait (lesson 22, measured 6 min 54 s dev, 7 min 09 s production). Previous tag and its presence in the package: **I could not check that**; name it before the deploy.

**Monitoring.** No new alert (OPS-26). Watch for 24 h after release: Error Log entries from `attendance_proof`, the count-only bulk-approve log line, free disk, and the count of waiting requests that are stamped 1 (HR's backlog). Timing: worst `decide()` 0.374 s, about 7.5 s for 20 rows (measured, local, cold) against nginx's 120 s wait (OPS-33). Tell HR to expect that pause.

**Open release decisions (not mine).**
- **C1, DTC switches on release day. DECIDED 10 Dec 2026: keep ON (Surbhi).** Default 1 means all 495 DTC staff are asked for proof the moment migrate runs. Options: leave on (Surbhi's 9 Dec decision); or set DTC's two switches to 0 by hand straight after migrate and read the count back. Recommend: she says which before the main deploy, because 0 can be set in a minute and 1 cannot be taken back from stamped rows.
- **C2, retention.** The erase job returns `switched_on: 0` unless the site config key is set (`expense_evidence.py:206,906`), so files are kept for ever. Recommend: she either gets counsel's answer or writes down "kept" before main. Medical papers must not be sent (screen text says so).

**Subtract pass.** Removed a separate background-job plan and any nginx step. Nothing else could go.
