# Slice 179 (ALV-692): production checks, 16 Dec 2026

Run by the test engineer, read only, over Tailscale (100.127.29.62), about 15:55 IST (10:28 UTC). Nothing written, deployed, restarted or pushed. Reads were `docker ps/inspect`, `cat` of pin files, and short read-only Python runs (init, connect, SELECT, destroy) inside `compose-backend-1`. No personal data read.

**Verdict: slice 179 is NOT on production. The check fails at "landing". There is no rollback trigger, because the code is not live.**

Cause (proven): the production half of the 16 Dec Deploy run is still waiting for approval. Run 49695339754 (head `b1ba19e42`, started 01:44 UTC): job "Plan" success, job "Deploy to production" status **waiting**, never started. The run that succeeded at 07:17 UTC (49742424200) did "Deploy to dev" only. The 08:32 UTC run was skipped. So the main release has been built on the dev stack path but not rolled out to production.

## 1. Landing

| Check | Result | Label |
|---|---|---|
| Pin file `/var/www/html/hr-app/deploy/compose/.image.env` | `alvoraa-app:prod-4561ac4`, file changed 16 Dec 01:49 UTC | proven (read) |
| Production app containers (backend, scheduler, worker-default, worker-long, socketio) | all on `prod-4561ac4`, all healthy, all started 16 Dec 02:03 UTC (07:33 IST). nginx restarted 07:41 UTC. | proven |
| Is that image the release? | `prod-4561ac4` = `4561ac46857a45e869d232dfc5b6a95a0e52d7df`, which is two commits BEFORE `f16977dbc` and `b1ba19e42`. `git merge-base --is-ancestor 2ac7825a4 4561ac4` is false; against `b1ba19e42` it is true. No `prod-b1ba19e` or `prod-f16977d` image exists on the server. | proven |
| `approval_lock.py` in backend image | **absent** (`No such file`) in `compose-backend-1`. In the repo it sits at `alvoraa_goals/alvoraa_goals/controllers/approval_lock.py` at `b1ba19e42`, md5 compare not possible, the file is not on the server. | proven (absent); md5 compare not done |
| Hook `refuse_self_approval` in KPI doc_events, per site | **False on all 7 sites** (aahr, alvoraa.co, demo, dtc, grace, teemac, tft). KPI hooks on the five sites that have any: validate, before_validate (enforce_definition_lock, refuse_rating_changes), on_trash, on_update, before_rename, after_rename. teemac and tft have no KPI hooks at all. | proven |
| Patches of alvoraa_goals / alvoraa_portal missing from Patch Log | 0 on aahr, alvoraa.co, demo, dtc, grace. **6 missing on teemac and tft** (rename_module_to_alvoraa, rename_doctypes_to_alvoraa, make_evidence_files_private, take_review_copies, stamp_lock_release_days, stamp_manager_submitted_on). Those two sites also have no recalculate job type, so alvoraa_goals looks not installed there (inferred; not checked further). Not caused by 179. | proven (counts); inferred (reason) |

## 2. H5 / OPS-8 on every site in sites/ (seven)

Frappe stamps IST. "Since" = 16 Dec 07:33:00 IST (container start 02:03 UTC). The hourly job is `alvoraa_goals.scheduled_jobs.recalculate_all_progress`. It is the OLD code's job here, so this is a baseline, not proof of 179.

| Site | Scheduler enabled | recalc job runs since 07:33 | Newest Scheduled Job Log (any) | Lock refusals in Error Log (since, and all time) | Other errors since, by title |
|---|---|---|---|---|---|
| aahr.alvoraa.co | yes | 8, all Complete | 15:04 IST | 0 / 0 | none |
| alvoraa.co | yes | 8, all Complete | 15:04 IST | 0 / 0 | "Session Stopped" 36 |
| demo.alvoraa.co | **no (switched off)** | 0 | 20 Aug 2026 | 0 / 0 | none |
| dtc.alvoraa.co | yes | 8, all Complete | 15:07 IST | 0 / 0 | "Session Stopped" 20; "module has no attribute 'get_roles'" 6; "Report execution failed for: Daily Attendance Workings" 2 |
| grace.alvoraa.co | yes | 8, all Complete | 15:03 IST | 0 / 0 | "Session Stopped" 169 |
| teemac.alvoraa.co | yes | 0 (job type does not exist) | 15:05 IST | 0 / 0 | "('DocType', 'HR Settings')" 1; "DatabaseQuery.execute() got an unexpected keyword argument 'parent'" 1 |
| tft.alvoraa.co | yes | 0 (job type does not exist) | 15:02 IST | 0 / 0 | none |

All proven (SELECT counts). "Session Stopped" bursts are the restart at 07:33 IST (inferred, titles only). The `get_roles` and Daily Attendance errors on dtc are not slice 179 (no 179 text); not investigated.

security.log (proven by `ls` and `grep -c`): `/logs/security.log` 5,146 bytes; dtc 7,025 bytes; grace 3,049; teemac 3,853; aahr 169; alvoraa.co 0 bytes. Lines matching "cannot be changed here", "approval" or "KPI": **0 in every file**. Contents not read beyond that match (may hold personal data).

## 3. Rollback trigger

None. No 179 refusal anywhere (Error Log all-time 0 on all seven sites, security.log 0 matches). Expected, because the guard is not installed.

## Not checked

- H1 to H4 on production: nothing to test until the release lands. Not done, and no forged writes made (read only).
- md5 of `approval_lock.py`: file not on the server.
- `docker top` on workers and `rq:workers` registration.
- Why teemac and tft lack alvoraa_goals patches and job type; why demo's scheduler is off; why dtc shows `get_roles` and attendance report errors.

## What to do next (for Surbhi, not done by me)

Production deploy for run 49695339754 is waiting on someone to approve the "Deploy to production" job in GitHub. Until then 179 is on dev only. After approval, re-run these checks (landing, hooks, patches, H5) and run H1 to H4 on a production tenant.

---

# Re-run after deploy, 17 Dec 2026

Run by the test engineer, read only, over Tailscale (100.127.29.62), about 10:20 IST (04:50 UTC). Reads only: `docker ps/inspect/top`, `cat`, `md5sum`, and short SELECT-only Python runs inside `compose-backend-1`. Nothing written, restarted or deployed. No personal data read; `security.log` lines were counted and masked.

**Verdict: slice 179 IS live on production, on 5 of 7 sites. No rollback trigger. Two sites (teemac, tft) do not have it, and did not have the app's goals patches yesterday either.**

## Rollback trigger

None (proven). No 179 refusal on any site: Error Log rows for "cannot be changed here", "approval_lock", "refuse_self_approval" are 0 on all seven sites, all time. `security.log` has 0 lines for those three phrases in every file. It does have lines matching "SEC-3" (see section 3); they are punch-fix refusals on Attendance Request, not KPI.

## 1. Landing

| Check | Result | Label |
|---|---|---|
| Pin file `.image.env` | `alvoraa-app:prod-b1ba19e`, file changed 17 Dec 03:00 UTC | proven |
| Containers backend, scheduler, worker-default, worker-long, socketio | all on `prod-b1ba19e`, all healthy, all started 17 Dec 02:06:28 UTC (07:36 IST). Up about 3 hours at the time. | proven |
| `docker top` worker-default and worker-long | each shows a live parent process plus a running job process (started 03:06 for the parent). RQ registration itself not read. | proven (process); not checked (registration) |
| `approval_lock.py` in `compose-backend-1` | present. md5 `6a6af70628f6dc95c92fce23e206964c`, same as `git show b1ba19e42:alvoraa_goals/alvoraa_goals/controllers/approval_lock.py` after `git fetch origin main` | proven |
| `2ac7825a4` ancestor of `b1ba19e42` | true. (Deployed SHA taken from the tag `prod-b1ba19e`, an inference from the tag name; the image has no git folder to confirm it.) | proven (ancestry); inferred (tag = SHA) |
| KPI doc_events hook lists `refuse_self_approval` | **True on aahr, alvoraa.co, demo, dtc, grace. False on teemac and tft.** | proven |
| Missing alvoraa_goals / alvoraa_portal patches in Patch Log | 0 on the five sites above. **Still 6 missing on teemac and tft, unchanged from yesterday** (rename_module_to_alvoraa, rename_doctypes_to_alvoraa, make_evidence_files_private, take_review_copies, stamp_lock_release_days, stamp_manager_submitted_on). Neither site has the Goal Evidence table, so alvoraa_goals is not installed there (inferred). Not caused by 179. | proven (counts); inferred (reason) |

## 2. H5 / OPS-8 per site (since 17 Dec 07:36 IST)

The job is `alvoraa_goals.scheduled_jobs.recalculate_all_progress`. Now it is the 179 code running it, so this counts as evidence for OPS-8.

| Site | Scheduler | Recalc runs since | Lock refusals in Error Log | Other new errors by title |
|---|---|---|---|---|
| aahr | on | 3, all Complete (08:04 to 10:05 IST) | 0 | none |
| alvoraa.co | on | 3, all Complete (08:07 to 10:02) | 0 | "Session Stopped" 37 |
| demo | **off (System Settings)** | 0, newest job log is 20 Aug | 0 | none |
| dtc | on | 3, all Complete (08:05 to 10:04) | 0 | none (yesterday's `get_roles` and Daily Attendance errors did not recur) |
| grace | on | 3, all Complete (08:04 to 10:05) | 0 | none |
| teemac | on | 0, job type does not exist | 0 | none |
| tft | on | 0, job type does not exist | 0 | none |

All proven (SELECT counts). "Session Stopped" is the container restart (inferred, title only). The hourly job has run on every site that has it, except demo (scheduler off, as yesterday).

## 3. security.log

Bench-wide file 2 lines, dtc 27, grace 3 match "SEC-3". Zero match "cannot be changed here", "approval_lock", "refuse_self_approval", and zero have doctype KPI (proven by grep counts). The lines read are `punch_fix.before_payroll` refusals on Attendance Request (dtc, 16 Dec 13:41 UTC onward, before the new containers started) and `register_notice.list_people`. So "SEC-3" is a different slice's reference code, not 179 (inferred from endpoint and doctype; full text not read). Two lines are stamped 04:53:02 UTC today, during this run; my scripts called no endpoints, so I do not believe I caused them (inferred).

## 4. ALV-716 exposure: approved Goal Evidence with empty `extracted_date`

Counted by SELECT on `tabGoal Evidence` (`validation_status` = 'Approved', `extracted_date` null). Proven.

| Site | Evidence rows | Approved | Approved with empty extracted_date |
|---|---|---|---|
| aahr, alvoraa.co, dtc, grace | 0 each | 0 | **0** |
| demo | 3 | 2 | **0** (both approved rows have an extracted_date; no approved row has an empty upload_date either) |
| teemac, tft | table does not exist | n/a | n/a |

So there is nothing in production today that ALV-716 would affect. The exposure is only future rows.

## Not checked

- H1 to H4 (the refusal behaviours themselves) on production: needs a write, so not done. Only "the guard is installed, and nothing refused wrongly" is shown.
- RQ worker registration in Redis (`rq:workers`); only `docker top`.
- Why teemac and tft lack alvoraa_goals; why demo's scheduler is off.
- Full text of the security.log lines (counted and masked only).
- Which commit the image truly holds beyond its tag and the md5 match of one file.

## Forged-save tests H1 to H4 (and F1 to F4) on demo.alvoraa.co, 18 Dec 2026

On Surbhi's word ("run the 179 forged-save tests on demo"). Production stack `compose-backend-1`, image `prod-b1ba19e`, site `demo.alvoraa.co`, 02:20 to 02:21 UTC. Real HTTP to gunicorn inside the container, API tokens for made-up users (never printed). Made-up people only (`s010.d179.*@example.com`, last name S010), company AllaboutHR. Preflight (read only): email muted, no outgoing Email Account, scheduler off, no earlier S010 records, lock hook present. Script: `/private/tmp/claude-501/s/474549855806/scratchpad/demo179.py`; output `demo179.out`.

**Verdict: every check behaves as designed. No rollback trigger.**

| ID | What the plain employee (or other person) tried | Got | Stored value after |
|---|---|---|---|
| F1 | PUT KPI, own reading set to Approved, actual 10 | 403, 179's sentence | unchanged |
| F2 | PUT draft goal progress 100 | 403, 179's sentence | unchanged |
| F3 | set_value KPI actual 10 | 403, 179's sentence | unchanged |
| F4 | client.save with a forged Approved row | 403, 179's sentence | unchanged |
| H4 | **the Desk form save** (`frappe.desk.form.save.savedocs`) with a forged Approved row | 403, 179's sentence | unchanged |
| control | PUT a harmless description | 200 | unchanged score |
| H1 | log a reading of 3 | 200 | stored Pending; score still 0 |
| H3a | employee approves own reading | 403 "You cannot decide your own request. Someone else must approve it." | Pending, 0 |
| H3b | System-Manager-only user approves | 403 "Only this person's manager, or HR for their company, can approve or reject this..." | Pending, 0 |
| H3c | the manager, set Inactive, approves | 403, same sentence | Pending, 0 (manager set back to Active) |
| H2 | the real Active manager approves | 200 "Update approved." | Approved; score 0 → 3 |
| H2 goal | the manager approves the goal update | 200 | Approved; progress 0 → 5 |

179's sentence as served: "A logged reading's value and date, and anything that approves a reading or sets a score, cannot be changed here. If a reading is wrong and still waiting, ask your manager to reject it, then log a new one. ..." The H4 text in `04-test-report.md` §9 is older wording; this is the real one.

**Demo's real data untouched (proven):** fingerprint of the 19 real KPIs, 19 goals, their reading rows and 363 employees (values, status, manager, modified time) had the same md5 before and after.

**Cleanup (proven):** deleted KPI-2026-00020, GD-IG-2026-0020, HR-EMP-2026-00364 to 00366, the four users, 1 Notification Log. Read back: 0 left of each, 0 Contacts. Error Log rows today: 0.
**Left behind, cannot be removed cleanly:** Deleted Document and Version rows for those records, and the name counters moved on (demo's next employee will be HR-EMP-2026-00367, not 00364).
**Seen in passing (not 179, not new):** `alvoraa_goals/controllers/goal.py:147` calls `frappe.db.commit()` inside a document event; Frappe ignores it and warns. Not looked into.
**Not proven:** a break test (the lock was not switched off to watch these fail). ALV-716 (upload date) is not in production's code yet, so it was not tested here.
