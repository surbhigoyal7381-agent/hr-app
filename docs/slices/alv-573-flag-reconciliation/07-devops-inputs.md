# 07 DevOps inputs: ALV-573 flag reconciliation

## §4 Strategy — 4 Dec 2026

Read: checkout `/Users/mac/hr-app`, branch `dev`, SHA `a33888b9`. Also `00-proven-facts.md`,
`hooks.py:715-790` (scheduler), `data_review.py:205-290`, `alv291_attendance_fix.py:355-381`,
`.github/workflows/ci.yml` (matrix at 436-447, test step at 683-700), `REHEARSAL.md` (headings and
restore steps only), and the memory notes named below.
**Nothing was run on any bench, dev, or production.** I have not seen the engineer's impact analysis.
Labels: **proven** = I read it in a file this session · **inferred** = follows from what I read ·
**not checked**. The Decision column is blank for the user.

**Rung on the ladder:** the cheapest thing that works is **new code, one rule, in a job that already
runs** (rung 4). Configuration and customisation cannot do it: nothing in Frappe compares a punch flag
with a stored day. A new DocType, new app, new queue or new worker is rejected — see §4.6.

---

### 4.1 Where the check should run

**Answer: inside the existing 06:30 morning check. Not a new scheduled job. No separate on-demand report.**

| Fact | Label |
|---|---|
| `data_review.enqueue_morning_checks` is a cron entry at `30 6 * * *`; it queues one job on the **long** queue, `timeout=900` (15 min), `job_id` plus `deduplicate=True` (`hooks.py:~771`, `data_review.py:228-230`) | proven |
| It commits per company, so one company failing keeps the others; it stamps `last_checks_run_on` only if **every** company finished (`data_review.py:233-265`) | proven |
| It never deletes and writes only what changed; findings that stop firing become Cleared (`data_review.py:219-226`) | proven |
| New findings are emailed to HR by `tell_hr_about(created)`, added after the Pitampura feed sat dead for a week with nobody told (ALV-440) | proven |
| Frappe's scheduler wakes every 4 minutes by default; "every minute" crons run every 3-4 min. Dev was changed to 60 s on 25 Sep. Production **not checked today** | proven in memory note, production value not checked |

**Why 06:30 and not every tick.** The fault does not need minute-level detection. A wrong day sits wrong
for days today. Next-morning detection is a large gain at no extra moving part. A tick-based check would
run 360 times a day to find what changes about once a day.

**Why no separate report.** The findings already appear in HR's Data Review screen and email. A second
surface is a new screen to build, permission-check and translate. Not needed to meet the requirement.

**Queue, timeout, overrun.**
- Queue: **long** (already where the morning job lives). Timeout: keep the existing **900 s**.
- Overrun: Frappe's worker kills the job at 900 s. Companies already committed stay saved; the one
  being worked on rolls back. `last_checks_run_on` is **not** stamped, so the Data Review screen shows
  the checks as stale. That is the overrun signal, and a human already looks at that screen
  (inferred from the code; I did not open the screen).
- **Not checked:** what a killed job does to the `deduplicate` job id the next morning. Ask the
  engineer to read `frappe.enqueue` dedupe handling before relying on it.

**Can this repeat the 1,780-delete trap? No, on the numbers.**
- That trap was **1,780 writes, each of which queued its own background job**, until the queue hit its
  750-job limit and `bench migrate` stopped at DTC (5 Nov 2026, memory `migrate-queue-overload-trap`).
  The cause was *jobs queued per write*, not rows read.
- A read-only detector queues **0 extra jobs**. The whole morning check queues 1.
- The work to read: **2,611** flagged, unlinked punches since 31 Oct on DTC (proven, `00-proven-facts.md`).
  That is one grouped query, plus one Comment lookup for the **1,265** Frappe-handler punches
  (proven). Both counts are far below 750 and neither queues anything.
- The naive shape to avoid: one query per employee-day. 600 employees x 29 days = **17,400 queries**
  (arithmetic from your figures). The existing `_free_punches` takes a Python list of employees
  (`alv291_attendance_fix.py:355-381`) and sends it back as `IN (...)`. At about 600 ids that is one
  statement, so the count stays flat. But `nfr-budget.md` §2 says the scope must stay in the database.
  Recommend the detector select flagged punches by date and company with a subquery, then check
  Comments only for those names. **Measured query count and run time: not checked.** The engineer
  should record both on a copy of DTC data.
- **If the detector also auto-repairs**, each repaired day goes through `punch_fix._write_day` and
  `refresh_draft_slip`. At the proven **9** Frappe-handler days that is nothing. Even at the 600 days
  repaired today it is about one write per day. Whether that is safe unattended is a money question,
  not a queue one. See OPS-3.

---

### 4.2 Migration risk

| Approach | Needs a patch or backfill? |
|---|---|
| **A. Detector only.** Reads the flag, the Comment and the stored day. Writes only a Data Review finding. | **No.** No schema change, no `patches.txt` entry, nothing touches the 2,611 punches. Inferred from the design; not built. |
| **B. Change how a reader treats the flag.** | **No patch, but a silent pay change on the next rebuild.** The 2,611 DTC punches carry the flag. 1,346 are uncommented (dedupe, uploads), 1,265 Frappe-handler. Making our readers honour the flag would drop punches the pay engine counts today. |
| **C. Clear the flag on the Frappe-handler punches so Frappe rebuilds.** | **Yes, a data patch on live pay data.** Runs against `process_attendance_after = 2026-10-31`, so all of November is re-judged. Highest risk. |

**Recommend A.** It is the only one that leaves the 600 repaired days alone and needs no dry run of
a data change. I cannot name what B or C buys that A does not; the fault is "nothing detects it",
not "the readers are wrong" (proven: our side is deliberately flag-blind per ALV-355).

**What the three other tenants hold: not checked.** The only count I have is DTC's 2,611. Counts for
Grace, aahr and PPJ were not read today. If the user picks B or C, those counts are a must-know first.

**What a dry run on a copy must prove, before B or C touches a live tenant.** Use `REHEARSAL.md`
(restore a fresh backup into a throwaway site; never rehearse on the live site). Then show:
1. Days that change status, **counted in both directions**. The known figure is **63 Present to Held**
   (proven). Report the opposite direction too.
2. Diff of `alvoraa_held`, `paid_days`, and each draft slip's net before and after, for November.
3. **Re-run the whole thing a second time** and show zero further changes. Migrations here must be
   safe to run twice (`nfr-budget.md` §9).
4. The 600 repaired days (4,776.4 h) are **byte-for-byte unchanged**, or each change is listed.
5. The next day's odd or even parity re-judged after any punch moves (ALV-402).
6. The same counts for the other three tenants.
A dry run on **approach A** only needs to prove: the detector finds the 9 known days, finds nothing it
should not, writes only Data Review rows, and a second run changes nothing.

---

### 4.3 The rebuild hazard — guard rails

**What I proved:** `process_attendance_after` is 2026-10-31 on every DTC Shift Type (proven in
`00-proven-facts.md`), so a rebuild reaches all of November. **What I did not prove:** that a rebuild
flips days to Held. The memory note says that is *inferred*, and 321 November days have an odd count
against 3 held. Treat it as likely, not demonstrated.

**There is no guard today.** I grepped `alvoraa_portal/alvoraa_portal/*.py`. The only code that
mentions `process_attendance_after` or "reprocess" is `alv291_attendance_fix.py`, `payroll_reprocess.py`,
`payroll_fields.py`, `payroll_slip.py`, `payroll_rules_apply.py`, `shift_standard.py`. I did not read
them all for a guard. `payroll_reprocess.py` has `preview` and `apply(..., confirmed=0)`, which looks
like a preview-then-confirm shape — inferred from signatures only.

Guard rails I recommend for the release (all procedural except the first, which is the detector):

1. **Ship the detector before anyone rebuilds.** It tells you which days a rebuild would disagree on.
2. **A written "do not rebuild" note in the release steps for DTC**: no change to a Shift Type's
   `process_attendance_after`, no Frappe "Process Auto Attendance" run for a past date, and no
   `payroll_reprocess.apply` for a month before 22 Nov, until the diff in §4.2 has been shown on a copy.
3. **Any rebuild of a past month runs on a copy first** and its `alvoraa_held` and `paid_days` diff
   goes to the user (memory `reprocessing-a-month-now-holds-odd-days`).
4. **Snapshot the 600 days before any rebuild**: record which Attendance rows were repaired and their
   hours. Today's repair has no stored list that I know of (**not checked**), so without it nobody can
   say afterwards what was undone. Ask whoever ran the repair where the list is.
5. **Gate by decision, not by code.** A code lock on `process_attendance_after` is a feature flag and
   is banned unless the user decides otherwise (`no-over-engineering.md` §2). A written rule is cheaper.

---

### 4.4 CI gates and monitoring

**Gates that should fail a build** (all inside the existing `ci.yml`, no new job):
1. **A test that fails for the right reason.** Build a day with a Frappe-commented flagged unlinked
   punch, and one with an uncommented (dedupe) flagged punch. The detector must report the first and
   **not** the second. Break the Comment filter, watch the test fail, restore it (CLAUDE.md §0 habit 5).
2. **A test that the detector writes nothing but Data Review rows**: count rows in Attendance,
   Employee Checkin and Salary Slip before and after; all unchanged.
3. **A second run changes nothing.**
4. **Reuse the existing Comment test**, `FRAPPE_SKIP_COMMENT` in `alv291_attendance_fix.py:52`. A new
   copy of that string is a second discriminator (`00-proven-facts.md`: "do not invent a second one").
   Cheap gate: a test that imports it from one place.
5. `scripts/check_app_integrity.py` already runs twice in `ci.yml` (lines 115 and 674); no new work.

**Do not add:** a query-count gate set to a guessed number. `nfr-budget.md` says a fixed number on its
own is not a test. Assert the count is **the same for 20 employees as for 600**.

**What to watch after release, and where a human sees it**
Not `security.log` (0 bytes everywhere, ALV-391 — proven in memory, read 20 Nov, fix on dev only).
Not `docker ps`. The signals:

| Signal | Where a human sees it | Label |
|---|---|---|
| New Data Review finding for this rule | HR's Data Review screen, plus the HR email from `tell_hr_about` | proven the mechanism exists. **Whether production email is on: not checked** — memory says production email was muted at go-live (Oct 2026); confirm |
| "Last checked" date older than yesterday | Data Review screen | inferred from `last_checks_run_on` logic |
| Morning job failure | `frappe.log_error` with title `FAILED_TITLE` (company, stage, error type only) in the Error Log | proven it is written; **who reads Error Log: not checked** |
| Dead worker or queue | `worker-health.yml` exists in `.github/workflows` | proven the file exists; I did not read what it checks. Remember `docker ps` alone is not proof (lesson 15) |

Recommend the user names **one person who opens the Data Review screen the morning after the release
and the morning after that**, because a detector nobody reads repeats the ALV-391 failure.

---

### 4.5 Container, image, pinning, test memory

- **Image and Compose: no change for approach A.** No new package, container, volume, queue or worker.
  No `deploy/compose/*.yml` or `Dockerfile` edit. Inferred from the design; I read no compose file today.
- **Pinning: nothing new.** No new dependency, so nothing to pin. If the engineer proposes one, I
  would want its cost to run, patch and upgrade stated first.
- **Assets:** a Python-only change builds no assets. If the Data Review screen needs a JS change, a
  green deploy still proves nothing; compare `assets.json` in the sites volume against the image,
  and prove the landing three ways (pin file, container, file).
- **Do not run `bench build` on a server or a shared bench** (`frappe-conventions.md`).
- **Where the full suite runs: CI, not this Mac.** The Docker VM is 7.75 GB; a full-suite run
  OOM-kills other sessions, and exit 137 means memory (memory `docker-vm-7gb-oom-trap`, proven there).
  CI already splits `alvoraa_portal` into six parts plus a `payroll` part (`ci.yml:436-447`).
  Locally, the engineer runs **only the detector's own test module and its direct neighbours** — the
  day/pay readers (`held_day`, `payroll_rules_apply`), `alv291_attendance_fix` and `data_review`
  tests — one at a time, in **their own stack** (about 975 MB, own redis), not `hrlocal-bench`
  (it mounts stale main).
- Needs a **fresh site built the way CI builds one** (lesson 6), and a test that runs on an empty site.

**Release path.** local, then dev (user says push), then main (user says push). **Rollback for A:**
the detector adds findings and writes nothing else, so rollback is a redeploy of the previous tag
with migrations off. **Not checked:** that the previous tag exists in the package production pulls
from (lesson 20) — confirm before the release. Expect about 7 minutes of wasted waiting in the deploy
(lesson 22). For A there is no data to restore; for B or C the backup must be restored on a copy first.

---

### 4.6 Agree or disagree with a reconciliation detector

| | Detector (approach A) | Change how the flag is read (B) / clear and rebuild (C) |
|---|---|---|
| **View** | **I agree.** | **I disagree for now.** |
| Why | Smallest change that meets "nothing detects it". Reuses the 06:30 job, the Data Review screen, the HR email, and the existing Comment test. No patch, no new moving part. Cannot change anyone's pay. | Changes pay silently. 63 days known to move Present to Held. C re-judges all of November. |
| Cost to run | One more rule in a job that already runs once a day. Reads about 2,611 punches on DTC. | A dry run on every tenant, a data patch, and a pay diff sent to the user. |
| Weakness | **It does not fix the 600 days or stop a rebuild undoing them.** It only tells you the next morning. The rebuild guard in §4.3 is still a person following a note. | Fixes the cause, but the proven cause of the 1,265 Frappe-handler flags is a **duplicated punch feed with two shift tags** (282 punches tagged PPR vs DELHI) — a device/data question for DTC HR, not a flag-reading one. |

Where I **partly disagree with a pure detector**: it leaves the rebuild hazard as a human rule. If the
user will not accept a procedural guard, the next-cheapest step is to make the detector part of the
rebuild path (run it and refuse on any disagreement). That is new code on the rebuild path and I
would only recommend it after the engineer's analysis says where that path starts. **Not checked.**

**Subtract pass.** Removed from my first draft: a separate on-demand report, a new alert channel, a
query-count number, and a code lock on `process_attendance_after`. Each is either a second surface for
the same finding, a guessed gate, or a banned feature flag.

---

### OPS rows for the user

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Run the check as one new rule inside the existing 06:30 morning job (long queue, 900 s). No new job, report, queue or worker. | Already commits per company, never deletes, emails HR on new findings. | A new job is one more thing to break at 2am. | Recommend (P2) | |
| OPS-2 | Detector is read-only. Approach A; do not change how readers treat the flag in this slice. | The 600 repaired days and 63 Present-to-Held days make B/C a pay change. | Silent pay movement on a live tenant. | Recommend (P1 if B/C chosen) | |
| OPS-3 | Auto-repair, if wanted, is a separate decision: it is a money write. Default: detect and tell HR, repair by hand through `punch_fix`. | Repair path exists and is tested; today's 600 used it. | An unattended job moving pay. | Consider (P2) | |
| OPS-4 | Written "do not rebuild" rule for DTC until a copy-diff is shown (no `process_attendance_after` change, no Process Auto Attendance on a past date, no `payroll_reprocess.apply` before 22 Nov). | Rebuild is the one thing that can undo the 600 days and flip days to Held. No code guard exists that I found. | 4,776 hours of repair undone, and held pay with no warning. | Recommend (P1) | |
| OPS-5 | Ask where today's list of the 600 repaired days is kept; if nowhere, save it before the release. | Without it nobody can say what a rebuild undid. | Cannot prove damage or restore. | Recommend (P2) | |
| OPS-6 | Name one person to open Data Review the morning after release and the morning after that. Confirm production email is on. | ALV-391 shows a signal nobody reads is no signal. | Detector finds the fault; nobody sees it. | Recommend (P2) | |
| OPS-7 | Run the full suite in CI only; run the detector's own tests locally in a private stack. | 7.75 GB Docker VM; OOM kills other sessions. | Another session's run killed. | Recommend (P3) | |
| OPS-8 | Before release, confirm the previous image tag exists in the package production pulls from. | Rollback is a redeploy of that tag (lesson 20). | A rollback that cannot pull. | Recommend (P2) | |

**Must-know before the stage can close:** the flagged-punch counts for Grace, aahr and PPJ
(**not checked**), and whether the 600-day list exists (OPS-5).

**Left behind:** nothing. I ran no command that changed anything, and created only this file.

---

## §5 Release readiness — 4 Dec 2026

Read: worktree `/Users/mac/hr-app/.claude/worktrees/alv-573-flag-detector`, branch `alv-573-flag-detector`, HEAD `070a2958`, on `origin/dev` `4fa61064` (`git rev-parse` both; `origin/main` is `d2ebb83b`). Diff read in full: `flag_drift.py`, `data_review.py`, `portal.js`, the DocType JSON. Also `.github/workflows/deploy.yml` (plan job, migrate block, rollback summary), `scripts/refresh_bench_files.sh` (head), `REHEARSAL.md` (headings), and Frappe's own `import_file.py` inside the stopped `alv573-bench` image (`ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf`, Frappe 16.35.0).
**Nothing was deployed, pushed, migrated, or started.** Read-only Docker calls on this Mac only (`docker ps -a`, `docker system df`, a throwaway `--rm` container that only read a source file and sized a volume).
Labels: **proven** = I read it or ran it today. **inferred** = follows from what I read. **not checked**.

### 5.0 Bad news first

1. **My §4 advice is out of date. "No patch, no migration" was wrong for the built shape.** This release needs `bench migrate`. **Proven**: the JSON adds `Flag drift` to the `item_type` options.
2. **The runbook's rollback line is wrong now.** Section 4 says "the detector writes nothing, so there is no data to unwind". It writes **one Data Review row per company**. After a rollback the old code would draw that row as a **Leavers card** (the exact bug the engineer fixed in `_line`, `data_review_items` and `portal.js`). **Proven** by the diff; the rollback steps are in 5.4.
3. **The "128 newly held days" are not held yet.** The detector writes nothing, so no day changes status on release. Each day flips only when a person repairs it through `punch_fix`. HR sees a count, not a changed day. Please do not tell HR "128 days were held".
4. **I could not check the package tags.** `gh auth status` says the keyring token is invalid (HTTP 401). OPS-8 stays open.
5. **Wall time and query count on DTC-size data are not measured. They must be, before main.** See 5.3.

### 5.1 Rollout, local → dev → main

Each step needs Surbhi's own word. **Commands below are for her to approve; I ran none.**

| Step | What | Read back before moving on |
|---|---|---|
| L1 | Local is done: 17 new tests and neighbours pass on the engineer's own stack (engineer's report, **not re-run by me**). Run the **CI** suite, not the Mac (7.75 GB VM). | CI on the pushed branch is **PASSED**, not just finished. |
| L2 | **Measure on a copy** (5.3). | Wall time, query count, and the same 365 / 128 / 23 / 19 counts as the production read. |
| D1 | Push to `dev` — **for the user to approve**: `git push origin alv-573-flag-detector:dev` (after `git fetch origin dev` and a rebase; say what came in). Wait for Build Image, and do not push again meanwhile (a new push cancels it). | Deploy created after **Build Image** ended; pin file `deploy/compose/.image.dev.env` names the new tag; `docker inspect devstack-backend-1` runs it; `flag_drift.py` exists in the container. |
| D2 | The automatic dev deploy sets `migrate=true` (`deploy.yml` plan job, line ~159, **proven**). **Do not hand-dispatch this image with `run_migrations=false`** (5.2). | Container image tags are the same on every app container of the stack. |
| D3 | On dev, in the container, re-read the DocType: the `item_type` options end in `Flag drift`. Then run `preview` by hand for one company and read the output (5.4). | Value read back, not assumed. |
| M1 | Main, **only on Surbhi's word**: night window **00:30 to 05:30 IST**. Production Deploy has a **real approval gate** (20 Nov; the 3 Dec deploy waited 5 h 12 min for it, release note). **Lesson 18 is out of date here.** Do not write a plan that assumes the deploy runs unattended. | Gate: free disk, queue near empty, previous tag exists (5.4). |
| M2 | After deploy, 5.4 checks in order. | Written down, each. |

Hand dispatch, if ever needed (for the user to approve): `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<sha> -f image_package=alvoraa-app -f run_migrations=true`. Never hand-list services on `docker compose up`.

### 5.2 The migrate

**What it does per tenant. Proven:**
- `deploy.yml` runs `bench --site all migrate` after `up -d` and after `premigrate_rename`, with maintenance switched on per site by name. It is **every site on the bench**, not one.
- For this change, the work is **one DocType re-sync**. Frappe 16.35.0 decides by a **file hash** (`migration_hash`, `import_file.py` lines 114-162), not by the `modified` stamp. So the engineer not bumping `modified` is **fine**: the changed file gives a different hash, so it is re-imported. That is also how `Punch feed` landed in ALV-440.
- `item_type` is a Select, which is a text column. **Inferred**: changing the option list alters no table, so no `ALTER TABLE` and no table lock of note. I did not run it. Ask for the dry run (5.3) to show this.
- **There is no patch and no backfill.** Nothing writes to Attendance, check-ins or slips.

**What the migrate really costs is not new.** Every automatic deploy already runs the whole `migrate` on all sites, including `after_migrate` hooks such as `manager_scope.after_migrate` (the 5 Nov trap). This change adds roughly nothing to it. **Time: not measured.** The wasted 60-turn `bench version` loop is still there, about 7 minutes (lesson 22, read from run logs 22 Sep).

**Order.** The deploy swaps containers first, then migrates, so there is a window of **seconds to minutes** with new code on the old schema. Inside it the new morning step would fail on insert. **Proven** that this is the shape. I do not know if the 06:30 cron can fire in maintenance mode: **not checked**. Do the deploy in the night window, finished well before 06:30.

**Is "fails safely and is logged" good enough? Mostly yes, with one sting.**
- Good: the step has its own `try`, so D5/D20/D6/D18 are committed first and never rolled back (diff, **proven**; engineer's isolation test).
- Sting: on failure it sets `failed = True`, so **`last_checks_run_on` is not stamped for any rule of any company**. The Data Review screen then shows every rule as stale, and the error goes to the Error Log (company, stage, error type; no person). **Inferred** that it would repeat every morning until the migrate is run.
- So: **never deploy this image with migrations off.** That is the only path that makes this daily. Put it in the release steps and the Deploy dispatch note. No code change needed. Recommend, no more.
- Also, `doc.insert()` on a Select option not in the DB's DocType meta: that it throws is **inferred** from Frappe's Select validation; the engineer reports it. The dry run should show it once.

**Assets, and what makes browsers get the new `portal.js`. Proven from `deploy.yml` and the two memory notes, not run:**
- The volume hides the image's `sites/assets`. Since ALV-112 the deploy calls `scripts/refresh_bench_files.sh` right after the pull. It copies bundles first and **`assets.json` last**. `materialise_assets.sh` then makes links into real files. A "Portal assets must be served" step curls `portal.js`.
- The `?v=` on `portal.js` is **one number: the mtime of `sites/assets/assets.json`** (memory `asset-version-cache-trap`). If that copy runs, the stamp moves and browsers fetch the new file. If a hand `docker cp` is used instead, **no browser gets the new JS** until `assets.json` is touched.
- **Does `portal.js` change the stamp on its own?** No. Only the copy of `assets.json` moves it. So **after the deploy, prove it three ways**:
  1. The volume's `assets.json` mtime is newer than before the deploy.
  2. `curl -s https://<site>/hrms-employee | grep -oE 'portal\.js\?v=[0-9.]+'` gives a new number, different from the pre-deploy one (write both down).
  3. The served file contains the new branch: `curl -s https://<site>/assets/alvoraa_portal/js/ess/portal.js | grep -c 'flag_drift\|Flag drift'` is at least 1. **I have not run any of these.**
- Do **not** run `bench build` on a server or shared bench. **Do not `docker cp` this file to a live tenant** — use the deploy.
- **Not checked:** production's current `assets.json` date. The 3 Dec release note says "no JS changed, so no asset comparison", so the production volume's state has **not been compared since the ALV-112 fix reached main**. Read it first, so that a stale baseline is not mistaken for this release.

### 5.3 Dry run on a copy, and the measurement

Use `REHEARSAL.md` §3 to §7 (a fresh dump restored into a throwaway site on a rehearsal stack; never on the live site; ~786 MB of disk for the sites volume, **measured** on `alv573-sites`). It must prove, in this order:

1. **The migrate runs** on the copy, finishes, and the options now end `Flag drift`. Record the minutes. **Before the migrate, the new step fails and is logged** (so the claim is tested once, on a copy).
2. **After the migrate, the morning step creates one D21 record per company that has drift**, with counts only.
3. **`preview` on DTC, 31 Oct to 3 Dec, gives 1,424 / 365 / 128 / 23 / 19** (the numbers read from production). If the copy gives different ones, say why before main.
4. **Wall time and query count.** Estimate only: the engineer's note says 5 fixed queries plus about 2 per candidate day, so about **2,850 queries** at 1,424 days (**estimate**, not measured). Measure: `time` the `bench execute` call; count queries the way the test does (`patch.object(frappe.db, "sql", wraps=frappe.db.sql)` around the call). The budget is the **900 s** of the morning job, shared by **all** companies and rules, so the figure to beat is a **fraction** of 900 s, not 900 s. Record for DTC alone and for a full `run_morning_checks`.
5. **Writes nothing.** Row counts of Attendance, Employee Checkin and Salary Slip, and the `modified` stamps of the 600 repaired days (list: `/Users/mac/hrlocal-data/alv573/alv573-repaired-2026-12-04.csv`, 572 rows, plus 28 in the inactive file; **proven present**, 613 / 573 / 29 lines including headers), are identical before and after.
6. **Second run changes nothing and emails no one again.**
7. **The 600 repaired days are not counted as drift** (they are linked, so not candidates). **Inferred**; the dry run proves it.
8. **The sliding window**: see 5.6 point D.
9. **Other tenants.** The 23 and the 365 are DTC's. Grace, aahr, PPJ: **not checked**. A first-morning mail to four tenants' HR with counts nobody expected is a support cost. Run `preview` on each copy, or on each dev tenant, and read the number first.

### 5.4 After the deploy, and rollback

**Checks (for the user to approve each one; read-only except where marked):**
1. Deploy proof, three ways: pin file (`.image.env` for production), `docker inspect compose-backend-1` image tag, and `flag_drift.py` present in the container. **Also**: every app container reports the **same** tag (lesson 2), and `docker top` on each worker shows a live process (lesson 15), not `docker ps` alone.
2. Read the Select back: `frappe.get_meta("Alvoraa Data Review Item").get_field("item_type").options` ends in `Flag drift`. Say the value you read.
3. `preview` by hand for DTC, a **short** range first (for example one week), `bench execute` with stdout **and** stderr captured (lesson 8). Names go to the terminal only.
4. Confirm nothing written: Attendance/check-in counts the same.
5. **Next morning after 06:30 IST**: Data Review shows the new card for each company with drift, **and "last checked" is today**. A missing stamp means the morning job failed somewhere. Read the Error Log for titles starting with the morning-check failure title.
6. The second morning too.
7. Queue and worker check after the deploy (the workflow's own `worker-health` step).
8. Assets: the three checks in 5.2.

**Rollback — the correct version.** The old image is *not* a plain undo, because the D21 rows stay:
1. Redeploy the previous tag with `run_migrations=false`. **For the user to approve.** Takes about 2 minutes plus the 7-minute wait loop.
2. **Then clear the D21 rows**, one per company, or old code draws them as Leavers cards and counts them in "N need review". Old code shows only `Open` rows (`item_filters(..., status="Open")`, **proven**), so setting `status = Cleared` on `rule = "D21"` hides them. A `Cleared` write is reversible; a delete is not. Recommend **Cleared**.
3. The option `Flag drift` remains in the database after rollback until the next migrate of the old code. Harmless to read. **Inferred.**
4. No backup restore is needed: there is no data patch. Whether the deploy's pre-deploy backup ran and can be restored: **not checked**.

**Does the previous tag exist in `alvoraa-app`? Not checked.** The package check failed (invalid GitHub token). **The previous production image is, by the naming in `deploy.yml` and the old `prod-65878e8` note, presumably `prod-d2ebb83`** (**assumption**; `main` is `d2ebb83b`). The user should run `gh auth refresh -h github.com` and then list the package versions. This is OPS-8 and it is a **P2 gate**: no main push until the tag is seen.

### 5.5 Monitoring: the signal and who sees it

| Signal | Where a human really sees it | Status |
|---|---|---|
| New D21 card | HR's **Data Review** screen, one card per company | proven the card exists in code; **not seen in a browser** (engineer: only `node --check` and a data test) |
| Mail to HR on first finding | `tell_hr_about(created)` | **Production email may be muted.** Brevo was set up 18 Sep, and the memory index says email is muted on production, but **I did not read production's mute flag today**. **Not checked.** Treat the screen as the alarm until proven |
| "Last checked" older than yesterday | Data Review screen | inferred from the stamp logic |
| Morning-check failure | Error Log titles, company and stage only | proven written; **who reads it: not checked** |
| `security.log` | **Not used.** Zero bytes on every production site (ALV-391). | |

Recommend **one named person** reads the screen on the first two mornings. Alvoraa's own side should read it too, not only the tenant: otherwise the very test of "does it fire" depends on DTC HR reading a new card.

**No new alert is proposed.** The screen, the stamp and the Error Log are enough for one daily job.

### 5.6 The 128 days, and what to tell HR

**Facts (user's measured numbers, not re-run by me):** 365 days differ. 128 `Present -> Held`, 23 `Absent -> Held`, so **at least 151** of the 365 would go to Held, and 19 cannot be judged (`left`). The first card will read "365 days ... 151 of them would go to Held" if the figures hold.

**What to expect, in plain words for HR (suggested wording; the user decides, and who sends it):**
- "A new card on Data to review says some attendance days do not match their punches. Nothing has changed. About 150 of them have a missing punch, so they will become Held when each one is fixed. Fix them in your normal punch-fix work, before you pay the November salaries."
- **Held is not a pay cut.** Every company clears held days before paying salaries. So this is **workload for the month**, about 150 days at DTC (plus whatever the other tenants show), not pay at risk. I am not proposing to suppress or defer the Held flip, and the code does neither.
- **Who tells them:** Surbhi, or whoever she names, **before** the first 06:30 mail so the card is not a surprise. The DTC contact on the punch-feed question is Deepak Khari (HR-EMP-00472, `00-proven-facts.md`).

**Four things HR and Surbhi should know:**
- **A. It counts; it does not repair.** Bulk fixes exist for held days only (slice 086; slice 096's rules are her decisions). I did not check whether a fix by 096 can handle a D21 day. That is the PM's question.
- **B. The card's button** opens the flagged check-ins list, not the days. HR cannot see which days from the card, because the days name people and the card holds counts only. **So HR cannot act from the card alone**: an administrator must run `preview` and hand over a list. That is a real gap between "alarm" and "workload". **Temporary debt**; the engineer already lists "preview stores no list". **I recommend Surbhi decides who produces the list** (OPS-12).
- **C. Other drift sources.** The 2 Dec "429 worked days stored Absent" (ALV-573 related) overlaps. I did not compare lists.
- **D. The 35-day sliding window makes a finding "clear" without anyone fixing a day.** From about **4 Jan 2027** the 31 Oct days fall out of the window and the card's counts drop and, if none are left, shows Cleared. The days are still wrong. **Dangerous if read as "fixed".** Recommend the runbook says it, and that someone runs `preview` over the whole range monthly until the days are fixed.

### 5.7 Where I agree and disagree with the built shape

| | View |
|---|---|
| Detector, read-only, inside the 06:30 job | **Agree.** Unchanged from §4. |
| One Select option added to the DocType | **Agree**, and I was wrong to say "no schema change". It is the smallest honest way to avoid reusing `Doubtful day`, which `org_figures.py` uses to take days out of leaders' attendance figures. A migrate was running on every deploy anyway. |
| `_line`, `data_review_items`, `portal.js` | **Agree, they are needed.** An unknown rule value had fallen through to a Leavers sentence and card. It is rung 4, not a new screen. |
| Own step, own commit, own `try` | **Agree.** Good fault isolation. |
| Setting `failed = True` on a D21 failure | **Partly disagree, low priority (P3).** One daily detector failing makes the whole screen look stale. But a silent failure is worse, so I would **leave it** and rely on "never deploy without migrate". |
| Not in `DAILY_RULES` / `DAY_RULES` | **Agree.** Keeps the judge out of a web request. |
| 35-day window | **Accept as stated**, with the clearing issue in 5.6 D. **Acceptable simplification** only if the runbook says it. |
| Scope grew, from one rule to four edits across three files | **Accept.** I count each as required by the first. I see no extra file to delete. |
| Counts only on the card | **Agree for privacy; disagree that it is enough for HR to act on** (5.6 B). |

### 5.8 Housekeeping, the `alv573` leftovers

**Read today (proven):** containers `alv573-bench` (Exited 137), `alv573-db` and `alv573-redis` (Exited 0) are stopped; volume `alv573-sites` exists, **786.8 MB measured**; network `alv573net` exists. Docker overall: Images 52.2 GB (12 GB reclaimable), Containers 1.65 GB, **Volumes 43 GB (23 GB reclaimable)**, Build cache 33.8 GB (12.7 GB reclaimable).

- **Memory: no effect.** Stopped containers use no memory; the 7.75 GB VM limit is about running containers (lesson 24).
- **Disk: small.** The volume is under 1 GB, the network is nothing. Exit 137 on the bench is the stop-timeout kill, **inferred**, not a crash.
- **Do not delete yet.** The stopped stack is the one on which the detector's tests ran, and the dry run in 5.3 may want its site. Remove them **after** the dev deploy is proven. Then, for the engineer or user to approve: `docker rm alv573-bench alv573-db alv573-redis`, `docker volume rm alv573-sites`, `docker network rm alv573net`. Read `docker system df` before and after. **Do not run `docker image prune -a`** (lesson 23): `-local` tags cannot be pulled again.
- Worth more than this one: **23 GB of reclaimable volumes and 12.7 GB of build cache** are the real disk cost on this Mac. `docker builder prune` is safe; the volumes need a person to look at each.

### 5.9 Subtract pass

Removed from this draft: a proposal to add an alert for the morning step (the screen, the stamp and the Error Log already exist); a code lock for "never deploy without migrate" (it would be a feature flag; a written line is enough); a per-tenant hold or delay for the Held count (the user's rule forbids it); a separate list endpoint (OPS-12 is an owner question, not a build). Removed nothing from the engineer's shape.

### 5.10 Left behind

Nothing. No container started or stopped, no file in any bench, no setting changed. I wrote this section and edited `08-release-runbook.md` (its four corrections) only.

### OPS rows still needing a decision

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-8 | **Fix the GitHub login (`gh auth refresh -h github.com`) and confirm the previous production tag exists in `alvoraa-app`** before any main push. Presumed `prod-d2ebb83` (assumption). | Rollback is a redeploy of that tag. I could not check. | A rollback that cannot pull. | Recommend (P2, gate for main) | |
| OPS-9 | **Never deploy this image with `run_migrations=false`.** Write it into the dispatch note and the runbook. | Without the migrate the step fails every morning and the whole screen shows stale. | Daily Error Log entries; "last checked" stops moving. | Recommend (P2) | |
| OPS-10 | **Measure wall time and query count on a DTC copy** before main, and run `preview` on the other three tenants (counts, not names). Beat a fraction of the 900 s job, not the whole. | Not measured. Estimate is about 2,850 queries on DTC. | Morning job overruns, no stamp; surprise counts in other tenants' HR mail. | Recommend (P2) | |
| OPS-11 | **Use the rollback in 5.4** (previous tag, migrations off, then set D21 rows to Cleared). Correct the runbook's "nothing to unwind". | The detector now leaves rows that old code draws as Leavers cards. | A wrong card on HR's screen after a rollback. | Recommend (P2) | |
| OPS-12 | **Decide who produces HR's list of days** (an admin running `preview`) and who tells HR what to expect, **before** the first 06:30 mail. | The card has counts only; HR cannot find the days from it. Held is workload, about 150 days at DTC. | HR sees a number and can do nothing with it; the finding then looks like noise. | Recommend (P2) | |
| OPS-13 | **Add the 35-day window sentence to the runbook** and run `preview` monthly until the days are fixed. | From about 4 Jan 2027 the finding can clear without a fix. | Unfixed days read as fixed. | Recommend (P2) | |
| OPS-14 | **Confirm production email is on** (the mute flag, read-only), and treat the screen as the only alarm until then. | Not checked. | The first mail does not arrive; nobody notices. | Recommend (P2) | |
| OPS-15 | Remove `alv573-bench/-db/-redis`, `alv573-sites` and `alv573net` **after** the dev deploy is proven. | Under 1 GB; only worth it as tidiness. | Nothing urgent. | Consider (P3) | |
| OPS-1 to OPS-7 | As in §4, unchanged. OPS-2 (read-only), OPS-4 (no-rebuild) and OPS-6 (name a person) still apply. OPS-5 is **partly closed**: the list is at `/Users/mac/hrlocal-data/alv573/` on this Mac (**not backed up elsewhere, not checked**). | | | | |
