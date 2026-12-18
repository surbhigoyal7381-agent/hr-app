# Slice 179 (ALV-692): dev checks, 16 Dec 2026

Run by the test engineer on the dev server, as Surbhi asked ("run the 179 dev checks"). Nothing was deployed, migrated, restarted or pushed. Writes only on `test_site`. Tenant sites read only.

**Verdict: all checks pass. No rollback trigger.**

## 1. Landing (devstack, image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-f16977d`)

| Check | Result | Label |
|---|---|---|
| Pin file `/var/www/html/hr-app/deploy/compose/.image.dev.env` (read only) | `KINEXUS_IMAGE=...alvoraa-app:dev-f16977d` | proven (read) |
| Every devstack app container on that tag: backend, scheduler, worker-default, worker-long, socketio (`docker ps`) | all five `dev-f16977d`, healthy, started 16 Dec 01:09 UTC (backend and scheduler 01:09:58) | proven |
| `approval_lock.py` in the image | present at `/home/frappe/frappe-bench/apps/alvoraa_goals/alvoraa_goals/controllers/approval_lock.py` in `devstack-backend-1`; md5 `6a6af706...` equals `git show f16977dbc:...approval_lock.py` | proven |
| Tag SHA contains 2ac7825a4 | `f16977d` = `f16977dbc9298e01a3a469705a3cbc20dcad2fa2`; `git merge-base --is-ancestor 2ac7825a4 f16977dbc` true (local checkout, after `git fetch origin dev`) | proven |
| `test_site` on that code | doc_events hook for KPI lists `refuse_self_approval` (read through `frappe.get_hooks` on test_site); 0 patches from alvoraa_goals and alvoraa_portal `patches.txt` missing from Patch Log; and the guard refused real requests (section 2) | proven for hooks and patches; migrate date itself not read |
| Not checked: `docker top` on workers / `rq:workers` registration |  | not checked |

Note: `origin/dev` is now `e33b3f6dc`, two commits after the deployed `f16977d` (both test-only, ALV-684 and ALV-697 subjects). The dev server runs `f16977d`, not the newest dev head.

## 2. Forged writes and behaviour, on `test_site` over real HTTP

Used: Python `urllib` run inside `devstack-backend-1`, calling `http://localhost:8000` (gunicorn, the real request layer) with `Host: test_site` and an API token for each made-up user (tokens generated in the container, never printed). Site `test_site`, code `dev-f16977d`. Made-up people: manager, employee reporting to them, a System-Manager-only user with an Employee record, all created by the script. Fixture is the same shape as the repo's own 179 tests (`_employee`, `_kpi`, `_goal` from `test_portal_security_010`). The goal was a DRAFT (docstatus 0, read back).

| ID | Request (as the plain Employee) | Status | Stored value read back after |
|---|---|---|---|
| F1 | PUT `/api/resource/KPI/<name>`, own Pending row set to Approved, actual_value 10 | 403, 179's refusal text | row Pending, number 0: unchanged. Proven |
| F2 | PUT `/api/resource/Individual Goal/<name>`, `progress_pct` 100 (draft) | 403, 179's text | progress 0: unchanged. Proven |
| F3 | `frappe.client.set_value` KPI `actual_value` 10 | 403, 179's text | unchanged. Proven |
| F4 | `frappe.client.save` full KPI with forged Approved row and `actual_value` 10 | 403, 179's text | unchanged. Proven |
| control | PUT same KPI, only `description` changed | 200 | (guard does not refuse everything). Proven |
| H1 | `performance_api.log_kpi_progress` value 3 | 200 | new row stored as Pending; live number still 0.0. Proven |
| H3a | the employee approves their own reading | 403 | row Pending, number 0. Proven |
| H3b | a System-Manager-only user approves | 403 | row Pending, number 0. Proven |
| H3c | the manager set to Inactive approves | 403 | row Pending, number 0. Proven (manager set back to Active) |
| H2 | the real, Active manager approves via `performance_api.approve_kpi_update` | 200 "Update approved." | row Approved, number moved 0 to 3. Proven |
| H2 goal | the manager approves the goal update via `goals_api.approve_goal_update` | 200 | row Approved, progress 0 to 5. Proven |

Weak spot, said plainly: for H3a to H3c I read only the status code (403) and that the stored values did not move. My script's message label for those is loose, so I did not prove the exact refusal sentence for them. The F1 to F4 messages were matched against 179's sentence ("cannot be changed here"). Note this is the sentence in the code on dev. The test report's H4 quotes a different sentence ("An approved reading or score cannot be changed from here...") so H4's expected text in `04-test-report.md` section 9 is out of date: a Desk human tester would see the code's sentence instead. I did not run H4 (Desk) and no break-test was done here (the fix was not switched off): proven means "refused on the deployed code and value unchanged", not "fails without the fix".

## 3. H5 / OPS-8: hourly job and Error Log, tenants, read only

Job: `alvoraa_goals.scheduled_jobs.recalculate_all_progress`, hourly (read in `alvoraa_goals/hooks.py` at `f16977dbc`). Deploy time used: 16 Dec 06:39:58 IST (01:09:58 UTC; Frappe stamps rows in IST, checked from row times). The three tenants and `test_site` are the only sites in `sites/`.

| Site | Job runs since deploy | Lock refusals in Error Log since deploy | Other errors since deploy |
|---|---|---|---|
| ppj.dev.alvoraa.co | 1, "Complete" (07:01 IST). Note: only one hourly run had happened at the time I read (about 07:26 IST). | 0 | 0 |
| amata.dev.alvoraa.co | 1, "Complete" (07:01 IST) | 0 | 0 |
| dev.alvoraa.co | **0. The newest Scheduled Job Log of any kind on this site is 20 Aug 2026.** The job type is `stopped = 0`. | 0 | 25 "Session Stopped" at 06:52:33 IST, all in one second (inferred: the deploy restart; not read in detail) |
| test_site (my own) | none (no scheduler runs here) | 0 | 6 `create_contact` errors at 07:23 to 07:25 IST, caused by my own made-up test users |

Finding to pass on (not a rollback trigger): on `dev.alvoraa.co` the scheduler has not logged any job since 20 Aug, so for that site the hourly-job check is **not checked, not passed**. The two other tenants show it ran after the deploy without a refusal. Why dev.alvoraa.co is silent was not looked into (scheduler paused for that site is my guess: [ASSUMPTION]). One run each is a thin sample: re-read after a few more hourly runs.

## 4. Cleanup on test_site

Deleted: KPI `KPI-2026-00001`, Individual Goal `GD-IG-2026-0006`, three Employees (HR-EMP-00073 to 75 in the last run), four Users (`s010.d179.mgr`, `.emp`, `.sm`, `.smemp` at example.com), and four auto-made Contacts for them. Earlier two failed runs (before the script worked) were cleaned the same way by the script's cleanup. Read back: 0 KPI, 0 Goal, 0 Employee, 0 User, 0 Contact Email rows left matching d179; no Notification Log rows. Left behind and not removable: the Employee and KPI/goal name counters moved on, and 6 Error Log rows on `test_site` (create_contact). No tenant site was written to. Script kept at `/private/tmp/claude-501/s/474549855806/scratchpad/chk179.py` (no secrets in it).
