# Slice 178 (ALV-669): post-deploy checks on dev, 18 Dec 2026

Run on Surbhi's word ("run the 178 dev checks"). Checks 1 to 9 of `07-devops-inputs.md` Step 3. Check 10 needs a signed-in browser and was not run. Read only: no write, no restart, no migrate, no push. Stack `devstack-*`, over Tailscale. Production `compose-*` not touched. Reads 01:03 to 01:08 UTC.

**Verdict: checks 1 to 9 pass. Check 5 is half-proven (see below). Check 10 not run. No stop condition hit.**

## Which build
Pin and all five app containers: `dev-192c14f` (SHA 192c14f01 = `origin/dev` tip, fetched 01:03 UTC). Deploy run 50147442488 (workflow_run; its "headSha" shows main's b1ba19e42 because the workflow file runs from main; the log names `dev-192c14f` 19 times). Proven.

| # | Check | Result |
|---|---|---|
| 1 | Pin `.image.dev.env` | `alvoraa-app:dev-192c14f`. Pass |
| 2 | One tag on backend, scheduler, worker-default, worker-long, socketio | all `dev-192c14f`, healthy, started 2026-12-17 20:25:18 UTC. Pass |
| 3 | Workers alive | `docker top`: backend 5, others 1 each. `rq:workers`: two workers (default+short, long), heartbeats 01:04:25 and 01:03:08 UTC, read 01:04:29. Disk 97 GB free (50%). Pass |
| 4 | Content, in container and served from `https://dev.alvoraa.co/assets/alvoraa_portal/js/ess/portal.js` (200, 1,712,215 bytes) | identical in both: `gpLoadKraGuide` 2, `Open my goal score` 1, `get_kra_guide` 1, `get_goals_by_area` 1, `pfLoadReady` 5; 180: `Nobody in your team has that name` 1, `Could not load grooming for` 1, `gmPaintToday` 0. Pass |
| 5 | `?v=` | `assets.json` mtime 2026-12-17 20:07:15 UTC (≈ `1797538035`), the image build time. Last recorded value (180's check, image dev-6d026a6) was `1797420522`. Changed: proven against that value; any image between them not read. Page source not read (needs a login) |
| 6 | Migrate | 4 sites migrated (amata, dev, ppj, test_site); no patch line; only `after_migrate` hooks. Columns: `tabAppraisal Cycle.alvoraa_scoring_model` varchar(140), default `Item weights`; `tabAlvoraa Review Item.kra` varchar(140), nullable. Custom Field Select, read-only, options `Item weights / By KRA`, on all 4 sites. Three "404 site-configs-*.tgz" lines are old backup files read as sites; the 16 Dec deploy has them too. Pass |
| 7 | Cycles by mark | dev.alvoraa.co: 2 `Item weights`. ppj: 2 `Item weights`. amata: 0 cycles. test_site: 0 cycles. Zero blank, zero `By KRA` anywhere. Review items with a `kra` set: 0 on all 4. Pass |
| 8 | Switch `kra_scoring_new_cycles` (only this key printed) | absent (`None`) on all 4. Pass |
| 9 | Error Log and hourly goal job since 20:25 UTC | No error from `kra_scoring` or `alvoraa_goals` code. One amata row (02:03 IST) is "Scheduled jobs can't run in maintenance mode" for the goal job during the deploy's own migrate; the same error has 320 earlier rows since 4 Dec: not 178. Hourly `recalculate_all_progress`: amata 5 Complete, ppj 5 Complete, none failed. dev.alvoraa.co scheduler off (since Aug), test_site off: no runs, expected. Pass |
| 10 | Response headers of a signed-in score call | Not run: needs Surbhi's browser session |

Note on 9: dev.alvoraa.co's time zone is stored as `Asia/Calcutta`, which my script did not convert, so its window started 5.5 hours early (48 errors counted, none from goals). The answer, "none from goals", holds for the shorter window too.

Writes: `frappe.db.transaction_writes` 0 on every site, then rollback. Scripts: `/private/tmp/claude-501/s/474549855806/scratchpad/chk178.py`, `chk178b.py`, `chk178c.py`.

## Not checked
Check 10. The page source `?v=`. Any image deployed between dev-6d026a6 and dev-192c14f. Timing. Surbhi's own testing.
