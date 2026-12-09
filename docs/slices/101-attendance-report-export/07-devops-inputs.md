# Slice 100 — DevOps inputs

Author: `hrms-devops-engineer`. Advice only. The Decision column is Surbhi's.

## §1 Brief / first look — 8 Dec 2026

**Read:** `00-idea.md`; `deploy/nginx.conf` (the `:443` server block, lines ~165-180 and `/api/` ~310); `deploy/compose/docker-compose.app.yml` (backend ~261, workers ~303-313); `deploy/compose/docker-compose.devstack.yml` (grep only); `alvoraa_portal/alvoraa_portal/attendance_correction.py` `team_days` (2321-2460); `held_team.py` (caps); `performance_api.py` `export_cycle_kpis_csv` (3533-3630); `field_app_limits.py` `_limited`; `.claude/context/nfr-budget.md` (grep). Read on the shared checkout `/Users/mac/hr-app`, branch `dev`, whatever SHA it sits at (not re-checked against c78d8117).
**Ran (read-only):** one SQL read on the local bench, container `hrlocal-bench` (image `ghcr.io/surbhigoyal7381-agent/hr-app:dev-3830ed3`), site `ppj.localhost`. I sent the Python on stdin, so no file was written into the container. My first try used `docker cp`, which was denied, and I did not retry it.
**Not touched:** dev, production, `deploy/server.env`, any code.

### Headline

**No red flag that blocks the slice. The cheapest honest design is: CSV, built on the server, returned in the response, never stored as a file, no queue.** It needs no new container, job, volume or dependency. Two things need a decision before design: a cap on the date range, and whether "Excel" really means `.xlsx` (see OPS-2 and OPS-4).

**The one thing to flag loudly:** the obvious "generate it in the background and attach a File" design would leave a file of staff attendance on disk, served by URL, with no clean-up (OPS-5). Do not take that route.

### 1. Size of the thing exported

| Fact | Value | Label |
|---|---|---|
| Site read | `ppj.localhost`, local bench (a demo tenant, not DTC) | proven |
| Attendance rows | 24,390, all submitted (`docstatus` 1) | proven (SQL, 8 Dec) |
| Of which PPJ | 24,264 rows, 11 May to 9 Sep 2026 (about 122 days, so about 199 rows a day) | proven |
| Active employees (PPJ site) | 410 | proven |
| Columns on the table | 52; average stored row 330 bytes; table data 7.9 MB | proven |
| Fields `team_days` actually reads | 9 (`name, employee, attendance_date, status, working_hours, shift, in_time, out_time, late_entry, early_exit`) | proven (source) |
| DTC | **I could not check that.** There is no DTC data on the local bench. | not checked |

**DTC estimate** (500 people x one row per day, no holidays removed): about 15,000 rows a month, about 45,000 a quarter, about 180,000 a year. This is the arithmetic you gave, and it matches the PPJ rate (about 200 rows a day for about 200 people on the roll that day). Treat it as an upper bound. A branch or department filter cuts it by the share of staff in that branch.

**Important fact about the screen today (proven, `attendance_correction.py:2438-2444`):** `team_days` already reads **every** row in the date range (`limit_page_length=0`), plus every punch (`_punches_by_day`), and only then cuts out 50 for the page. So a page click already costs a full-range read. An export that reuses that same server function costs about **one page load**, not a new kind of load. It is not a new risk of an order of magnitude. The existing weakness is that nothing caps the date range. I did not check whether the screen caps it.

### 2. Synchronous or queued

- **Limits, proven:** nginx `proxy_read_timeout 120s` (`deploy/nginx.conf:177`); gunicorn `--timeout 120`, 4 workers x 2 threads, `gthread` (`docker-compose.app.yml:261-263`). Whichever is first wins, so **a request over 120 s dies and the user sees a 502 or a dropped download with no explanation.** gunicorn kills the worker, so a slow export also drops whatever else that worker was serving.
- **Where the line is: I have not measured it.** The only honest number I have is "roughly the cost of one `team_days` call over the same range". NFR budget (`nfr-budget.md:60`) says an export must finish in **under 30 s, or go async with a notification**. My **estimate** is that CSV stays well inside 30 s up to about 50,000 rows (a quarter at DTC). Past that I do not know. I can time `team_days` on the local bench with seeded rows if you want a measured line (OPS-1). I will not give you a number I made up.
- **Recommend: cap the date range, do not build a queue.** A cap (for example 92 days) bounds the export to about 46,000 rows at DTC, which sits inside the line, and removes the need for a queue. "A year at once" can be asked for as four exports. This is a scope decision (OPS-2).
- **If it were queued anyway:** the user clicks Export, sees "we will tell you when it is ready", waits behind other jobs on `worker-default` (one container, queue `default,short`, `docker-compose.app.yml:305`), then must come back and fetch it. That needs a stored file (OPS-5), a notification and a clean-up. It is four new moving parts to avoid a problem a date cap solves. Frappe's queue timeouts: I believe 300 s for `default`/`short` and 1500 s for `long`; **not checked in this image**.

### 3. Memory

- **No memory limit is set on any container in either compose file** (proven: grep for `mem`/`cpus` in `deploy/compose/*.yml` found only the redis `maxmemory-policy` line). So a heavy export cannot be "killed politely" at a limit. It can only grow until the host runs short. The host's RAM on the server: **I could not check that.**
- **Per-row cost, all estimates, none measured:**

| Form | Rough bytes per row | Why |
|---|---|---|
| CSV text, 10 columns | about 100-150 B | the file itself |
| Python dict per row while building | about 1-2 KB | 10 keys, strings, dates; this is what `team_days` already holds |
| `.xlsx` via Frappe's own `make_xlsx` / openpyxl, 10 columns | about 5-15 KB | one cell object per value; it is not the streaming write-only mode |

  At 46,000 rows: CSV about 6 MB of output; the working dicts about 50-90 MB (and `team_days` already pays that); `.xlsx` about 230-700 MB. **Estimate only.** The `.xlsx` figure is the one that could hurt, with 8 gunicorn threads sharing 4 processes and no limit. That, not the query, is the real argument for CSV first.
- **Frappe-first (rung 1):** `frappe.utils.xlsxutils.make_xlsx` exists and CSV is plain `csv.writer`. Whether openpyxl is in our image: **not checked** (Frappe depends on it, so I infer yes). No new dependency in either case.
- **Excel opens CSV.** For a branch-and-date table, a CSV opens in Excel with a double click. The one catch: Excel mangles Hindi text and leading zeros without a UTF-8 BOM. Write the BOM (3 bytes) and the problem goes away (OPS-4).

### 4 and 5. Where the file goes, and the stored-file trap

- **Design that needs no file at all (rung 4, the cheapest that works):** a whitelisted endpoint returns the CSV text in the JSON response and the browser saves it as a download. **This is already the pattern in this repo:** `export_cycle_kpis_csv` (`performance_api.py:3537`) returns `{"csv": ...}`, guards formula-injection cells with `_csv_cell` (`=`, `+`, `-`, `@` get an apostrophe), and writes one security-log line with counts only. Nothing lands on disk, so there is nothing to back up, nothing to expire, nothing to leak by URL.
- **If someone builds "generate, attach as File, give a link" instead — P1:**
  - It lands in the `File` doctype and under `sites/<site>/public/files` or `private/files`. A file created from code takes Frappe's default of **public unless `is_private=1` is set** (inference from how `File` behaves; the local bench has 2 public and 4 private Files, proven). nginx serves `/files/` straight through to Frappe (`nginx.conf:236`), so a public attendance file is **fetchable by anyone who has or guesses the URL, with no login.**
  - Nothing cleans it up by default (**not checked** whether any scheduled job in our apps deletes exports). Whether `bench backup` in our deploy includes files: **not checked**. If it does, the personal data is then in every backup too, beyond any retention rule.
  - Every attempt (five clicks) would make five files.
- **Recommend:** state in the spec that the export is never written to disk. (OPS-5)

### 6. Rate limiting and abuse today

- **What protects the box now (proven):** nginx `/api/` limit 120 requests a minute per IP, burst 30 (`nginx.conf:82, 310-311`). That counts requests, not weight. **Five exports in five seconds all get through**, and each one holds a gunicorn thread for its full run. Four processes x two threads = 8 threads for the whole tenant stack, so five heavy exports can slow every other user, and there is no memory ceiling behind them (section 3).
- **What already exists to reuse (rung 2/3):** `_limited(SELF_KEY, "user", limit=N, window=S)` in `field_app_limits.py:59`, used on other endpoints (for example 10 sends an hour, `held_team.py:384`). Per signed-in user, refuses with `TOO_MANY_TRIES` and a wait time. Note it is keyed `methods=["POST"]`, so the export call must be a POST. Something like 5 exports in 10 minutes per person is plenty for a real HR user. The numbers are the user's call (OPS-3).
- **Disable the button while a request runs** is a one-line client change and stops the honest double-click. It is not protection against abuse.

### 7. Rows for the user

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Build the export as **CSV returned in the response, built on the server, no stored file, no queue**, on the existing `export_cycle_kpis_csv` pattern. Reuse the same server function and the same scope code as `team_days`. | It is on the lowest rung that works (rung 4: one whitelisted endpoint; rungs 1-3 do not give a filtered, scoped file). Zero new containers, volumes or packages. Scope stays on the server, as the screen's own rule requires. | A queue plus stored file adds four moving parts and a personal-data file on disk. | Recommend | |
| OPS-2 | **Cap the date range** of one export (suggest 92 days; the number is yours) and say so on screen. | Bounds rows to about 46,000 at DTC (estimate) so one request stays inside 120 s and 30 s. Replaces the queue. | A "whole year" click is about 180,000 rows, no memory ceiling, and a 502 at 120 s with no message. | Recommend. P2 if left open near release | |
| OPS-3 | **Rate-limit the export per user** with the existing `_limited` (POST, per user), for example 5 in 10 minutes. | nginx limits requests, not weight. | One person, or a stuck script, can hold all 8 web threads. | Recommend | |
| OPS-4 | Ship **CSV with a UTF-8 BOM first**. Add `.xlsx` only if Surbhi says CSV in Excel is not enough, and then via `make_xlsx` with the same row cap. | `.xlsx` costs an estimated 5-15 KB a row against 100-150 B for CSV, with no memory limit on the container. Excel opens CSV directly. | At 46,000 rows an `.xlsx` could take 230-700 MB in one request (estimate). | Consider | |
| OPS-5 | Spec rule: **the export file is never saved as a File or to disk.** | A stored file is public by default, served by URL, never cleaned, possibly in backups (last two not checked). | A personal-data file outliving its need, and DPDP exposure. | **P1 if the stored design is chosen**; otherwise FYI | |
| OPS-6 | One security-log line per export, counts only (user, endpoint, filters, row count, no names), as `export_cycle_kpis_csv` does through `security_logger()`. The test engineer should prove the line is written. | Counsel's rule: every export logged. Memory note ALV-391 says security logs were once 0 bytes because of the logger level. | A log line that is silently dropped means the export is not logged. | Recommend | |
| OPS-7 | Held filter and branch group-by cost nothing to run: they are filters on rows `team_days` already reads. The held view (`held_team.py`) already caps at 2,000 / 20,000 rows. Nothing needed beyond tests on a seeded site. | No new tables, jobs or indexes. No measured miss, so no index (no-over-engineering). | None. | FYI | |
| OPS-8 | Before design, **time `team_days` on the local bench** with a seeded range of about 15,000 and 45,000 rows, so the cap in OPS-2 rests on a measurement. I can do it when asked. | Today the line is an estimate. | A cap set by guess. | Consider | |

### Rough run cost

**Nothing recurring that I can see: no new service, storage or dependency.** The cost is CPU and memory for a few seconds per export on the existing 4 x 2 gunicorn stack. A queued, stored-file design would add disk growth and a clean-up job. I did not price either, because the cheapest design does not need them.

### Release notes for later stages (not decisions)

- No compose, nginx or Dockerfile change is needed by OPS-1 to OPS-7, so **no `nginx -t` gate and no nginx restart should be in this slice's deploy** (lesson 13). If anyone proposes a longer nginx timeout for the export, stop and raise it: the file is shared by production and dev.
- Test at DTC size on a seeded site, not three rows (`nfr-budget.md`).

### Not checked

- DTC's real row counts, and production host RAM.
- Whether the screen caps the date range today, and which `trState` dates the screen can reach.
- Whether any job deletes old Files, and whether production backups include files.
- Whether openpyxl is in the image.
- Frappe queue timeouts on our image.
- Whether `acApi` calls are POST (needed for `_limited`).
- That the shared checkout is at c78d8117.

### Subtract pass

Removed: a planned per-queue worker recommendation, a CDN/object-storage note, and a "scheduled clean-up job" for stored files. None is needed if no file is stored. Kept: the date cap, the rate limit, and the log line, because each guards a failure I can name.

---

## §2 Design — 8 Dec 2026

Author: `hrms-devops-engineer`. Advice only. The Decision column is Surbhi's. IDs continue from §1 (OPS-1 to OPS-8 stay as written there).

**Read this run:** `00-decisions.md`, `01b-ux-design.md`, §1 above; `.claude/context/usage-discipline.md`, `no-over-engineering.md`, `nfr-budget.md` (sections 1-2); `deploy/nginx.conf` (gzip block 94-127, `:443` block 165-185, `/files/` 236, `/api/` 310); `deploy/compose/docker-compose.app.yml` (261-264); `alvoraa_portal/alvoraa_portal/attendance_correction.py` (`team_days`, 2321-2530); `field_app_limits.py`; `held_team.py` (27, 153, 384); `public/js/ess/portal.js` (`acApi` 5585, `gpSend` 19009, `gpFetch` 19040, `gpErr` 18949, `CALL_LIMIT_MS` 14); `tests/test_leaver_report_089.py` (671); and, inside the container `hrlocal-bench`, Frappe's own `app.py`, `rate_limiter.py`, `utils/__init__.py`, `utils/error.py`, `core/doctype/access_log/`.
**Read on:** checkout `/Users/mac/hr-app`, branch `dev`, HEAD `9ab39cee`. `attendance_correction.py` there has the same md5 (`4a95f403...`) as the copy the bench `hrlocal-bench` runs (the app folder is a bind mount), so the timings below ran the code I read. Bench image tag `dev-3830ed3`, site `ppj.localhost`.
**Not touched:** dev, production, `deploy/server.env`, any code. Nothing written to the bench database. One `curl` of `/api/method/ping` to the local bench, to read headers.

### Bad news first

1. **P2: the portal client would show a failure at 15 seconds while the server is still working, and then let the user click again.** (OPS-10.) Proven by reading `gpFetch` and `CALL_LIMIT_MS`; not run in a browser.
2. **P2: a connection that drops during the download can look like a success with an empty file.** (OPS-9.) Proven by reading `gpSend` and `gpFetch`; not run in a browser.
3. Everything else on this path is fine as designed.

### Corrections to my own §1 (the earlier claim, then the correction)

| §1 said | Now | Label |
|---|---|---|
| "I did not check whether the screen caps the date range" | It does: `team_days` refuses when `(to_date - from_date).days > 92`, so **93 calendar days, both ends counted, pass**. Text says "three months or less". | proven (source line 2421) |
| Working dicts "about 50-90 MB at 46,000 rows" | **Too low, about 3 times.** Measured: one full read plus CSV adds about **127 MB** to the process at 24,259 rows, so **about 5.2 KB a row**. 46,000 rows is about 240 MB. | measured, below |
| "Whether `acApi` calls are POST: not checked" | **They are POST.** `acApi` passes `args || {}`; `gpSend` sends POST whenever `args !== undefined`. | proven (source) |
| CSV "about 100-150 B a row" | Holds: measured **130 B a row at 15 columns** (PPJ names are English; Hindi and Punjabi take 3 bytes a letter, so DTC may run 140-160 B, estimate). | measured |

### 1. Bytes per row with 15 columns

**Measured, 8 Dec 2026, `ppj.localhost`, local bench:** the 15-column file is **130 B a row**, the same at 24,259, 48,518, 97,036 and 194,072 rows (my CSV builder, same column order and formula guard as the design, plus the BOM). The two new columns add about 6 B a row (`Yes`/`No` and two commas), so the 13-column figure is about 124 B. **The sizes in §1 barely move.**

| Rows | Raw file | After nginx gzip | Label |
|---|---|---|---|
| 1,200 (one month, one 40-person store) | about 0.16 MB | about 0.02 MB | estimate from the measured ratio |
| 24,259 (PPJ, the 93-day maximum) | 3.14 MB | 0.38 MB | measured (8.3 times smaller) |
| about 33,800 (DTC: 363 people x 93 days, upper bound) | about 4.4 MB | about 0.5-0.9 MB | estimate; 0.5 uses the PPJ ratio, 0.9 assumes Hindi names compress about 5 times |
| 46,000 (500 people, 93 days) | about 6 MB | about 0.7-1.2 MB | estimate |

nginx compresses `application/json` above 1 KB (`nginx.conf:101-125`, proven), so the file crosses the network gzipped. Nothing in the file is a secret that gzip could leak (the BREACH comment at `nginx.conf:~300` is about the CSRF token; the reply carries none).

### 2. A 3G phone

**What pressing the button does, in order (inference from the code I read):** the click sends one POST; the server reads every row for the period, builds the file, and replies once; the browser then parses the JSON, makes a file in memory and saves it. **Nothing arrives until the server has finished.** So the wait is server time plus transfer time, and the design's "Preparing..." state must show at once, which it does.

| Step | One month, one store (about 1,200 rows) | DTC, 93 days, whole company (about 34,000 rows) |
|---|---|---|
| Server | under 1 s (measured at 2,418 rows: 0.4 s) | about 4-6 s on a quiet machine (estimate, from the curve in OPS-8) |
| Transfer, Fast 3G (about 1.6 Mbit/s) | under 1 s | about 3-5 s (estimate) |
| Transfer, Slow 3G (about 0.4 Mbit/s) | about 1 s | about 11-18 s (estimate) |

- **Against the budget** (`nfr-budget.md:60`, "report or dashboard, 3 s, or a visible progress state"): the whole-company case misses 3 s, so it **meets the budget only through the Working state**. That is the design as drawn. The 2.5 s phone figure is for employee-facing screens; this is an HR download. Say so in the spec so nobody tests it against 2.5 s.
- **If the connection drops part-way.** The browser reads the reply as a whole; a cut reply cannot be parsed, so no file is saved. **But `gpSend` swallows a parse failure** (`res.json().catch(function(){return {}})`), and `gpFetch` then sees `res.ok` true and no `exc_type`, and **resolves with `data.message`, which is `undefined`.** Whether `fetch` marks a cut 200 reply as failed before that point I did not run. (Inference; not run in a browser.)
- **Does the browser hold the whole file in memory?** Yes. It holds the JSON text, the parsed string and the file Blob together: about 3 copies. For the DTC worst case (4.4 MB) that is roughly 15-30 MB (estimate), fine on a phone. A streamed file would avoid it, but would need a second route. Not recommended: nobody has measured a problem.

### 3. Caching

**Nothing needs adding.** Proven this run: Frappe sets `Cache-Control: no-store,no-cache,must-revalidate,max-age=0` on every response unless an endpoint opts in to caching (`frappe/app.py:283-291`, in the bench image), and I read the same header back from a live call to the local bench (`/api/method/ping`). `deploy/nginx.conf` has **no `proxy_cache` anywhere** (count 0), so nginx will not keep a copy. The only way the file becomes cacheable is if someone sets `Cache-Control: public` or `private,max-age` on it. Not checked: whether anything sits in front of nginx in production (the gzip comment says Cloudflare's proxy "is ever" switched on, so probably not); a `no-store` reply is not kept by Cloudflare's normal rules either.

### 4. What must never be public

- **The `/files/` trap is avoided** by the settled design: the file is built in memory, returned in the reply, and never written, so there is no `File` row and no URL to guess. Nothing in `nginx.conf:236` (`/files/`) is reached.
- **Other things on the path:**
  1. The endpoint must not be `allow_guest`. A plain `@frappe.whitelist(methods=["POST"])` needs a login. **Test it with no session.**
  2. **POST only**, as `send_bulk` does. A GET with the session cookie could be triggered from a link in an email; a POST needs the CSRF token. It also matters for the rate limit (OPS-14), which the Frappe decorator skips for any method not listed (`rate_limiter.py:133-136`, proven).
  3. The file name is built in the browser from the filters, so no server path exists to leak.
  4. **FYI for the security engineer:** an unhandled crash inside the CSV loop is written to Error Log with local variables (`log_error_snapshot` calls `get_traceback(with_context=True)`, which uses `traceback_with_variables`; proven in `frappe/utils/error.py` and `utils/__init__.py`). Rows of names in a local variable could land in Error Log, which System Manager can read. `team_days` already holds the same rows in locals today, so this is not new. How much of a long value Frappe cuts off: not checked.
  5. The `/api/` nginx zone is 120 requests a minute per address, burst 30 (`nginx.conf:82, 310`). It applies here, proven. It counts calls, not weight.

### §2 rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-9 | **Before the browser saves anything, check the reply is a non-empty text that starts with the BOM and header row, and that its line count matches the row count in the same reply.** Otherwise show the Failed state. | `gpFetch` can resolve `undefined` on a cut reply (section 2). | A zero-byte or half file saved as "Downloaded: 1,243 days", then used for payroll. | **P2. Recommend** | |
| OPS-10 | **AMENDED 8 Dec 2026 (see §4): the fix in the first version of this row was WRONG. Do not build from it.** The problem stands: `CALL_LIMIT_MS` is 15,000, `export_team_days_csv` is not a write-named call, so the screen would say "timed out" at 15 s while the server keeps building, and a second click would start a second build. **The agreed fix:** leave `gpFetch` alone; on a `kind: "timeout"` rejection the button stays in Working and waits on `e.late` (the promise of the answer still on its way) and treats that as the answer; any other rejection shows Failed. Keep the button disabled until the real answer or error. **Why the old recipe failed:** it said to pass `{lostAnswerHandled: true}`. `gpFetch` reads that flag only on a line that first tests `WRITE_CALL`, and `WRITE_CALL` lists neither `export` nor `download`, so the flag is never read for this call. Found by the analyst and confirmed by the engineer, who read `gpFetch`. | `CALL_LIMIT_MS` is 15,000. A measured read at 24k rows took 9-19 s when the machine was busy (OPS-8). | A double build; a false failure on a slow day. | **P2. Recommend** | |
| OPS-11 | No header code. **One test over real HTTP:** the reply has `Cache-Control` containing `no-store` and not `public`. | Proven today; a test keeps it so if someone later adds a cache. | A later "performance" change caches personal data. | Consider (P3) | |
| OPS-12 | In the spec: POST only, login required, **no `allow_guest`, nothing written to disk or `File`**. Test the refusal with no session and with a GET. | The `/files/` design is only safe if it stays that way. | A file of staff attendance public by URL. | **P1 if broken; otherwise FYI** | |

### Subtract pass for §2

Removed: a streamed or `frappe.response["type"] = "download"` file route (a second route to avoid a 15-30 MB browser cost nobody has hit); a header-setting step (Frappe already sends `no-store`); a CDN note. Kept: OPS-9 and OPS-10, because each names a failure I can point at in the code.

---

## §3 Requirements — 8 Dec 2026

**Read:** as §2, plus `deploy/compose/docker-compose.app.yml` (workers 303-313), the nginx `log_format` grep (none), and `scripts/` and `deploy/` grep for `monitor` (no match).
**Ran (read-only, local bench `hrlocal-bench`, site `ppj.localhost`, user Administrator):** `team_days` (the real function) and a copy of the design's CSV builder, from a plain Python process fed over stdin, one process per size. Scripts and raw output are in the scratchpad `/private/tmp/claude-501/s/855406635193/scratchpad/` (`time_td.py`, `time_syn.py`, `syn.out`). **Left behind:** nothing in the container or database. I killed one of my own hung python runs with `pkill` inside the container; it matched only my process.

### OPS-8 — the timing run (this closes §1 OPS-8)

**Where, and how unlike production.** Mac (Docker Desktop, 7.75 GB for containers, 16 CPUs shown), shared with at least three other sessions' stacks. **Load average inside the container was 5-8 for the first set and 12-17 for the synthetic set.** The Python is `bench serve` (Werkzeug), not production's gunicorn, and the database is a container on the same machine. **The shape transfers; the seconds do not.** Production hardware, its RAM and its load: **I could not check that.**

**Real rows, `team_days` called for the full range (page size 10,000,000, so every row comes back, which is what the export needs). Median and range of 3 runs, ending 9 Sep 2026, 410 people:**

| Period | Rows | `team_days`, all rows | Same call, page of 50 (the screen today) | CSV build | JSON wrap | File | Peak process memory (starts at 71 MB) |
|---|---|---|---|---|---|---|---|
| 7 days | 2,418 | 0.42 s (0.33-0.46) | 0.72 s | 0.04 s | 0.002 s | 0.31 MB | 130 MB |
| 14 days | 4,782 | 0.64-0.85 s | 0.6-1.2 s | 0.05 s | 0.003 s | 0.62 MB | 140 MB |
| 31 days | 10,515 | 1.1-2.2 s | 1.2-1.8 s | 0.12-0.29 s | 0.01 s | 1.37 MB | 160 MB |
| 62 days | 21,203 | 2.3-4.9 s | 2.8-5.8 s | 0.23-0.40 s | 0.02 s | 2.77 MB | 190 MB |
| **93 days (the cap)** | **24,259** | **2.5-3.6 s** | 3.3-3.9 s | 0.27-0.32 s | 0.02 s | 3.14 MB | **199 MB** |

**Four things the curve says (measured unless marked):**

1. **The read is the cost, and it is straight-line in rows:** about 0.12-0.16 ms a row on a quiet machine. CSV is about 0.012 ms a row, and the JSON wrap is nothing.
2. **The export costs the same as one page click today.** The "page of 50" column is as slow as "all rows" (0.7 against 0.4 s at 7 days; 3.3-3.9 against 2.5-3.6 s at the cap). This confirms what I said in §1 from the source: `team_days` reads everything and slices afterwards. The export adds only the CSV step.
3. **Row count, not days, drives it.** 62 and 93 days are close because PPJ had fewer people on the roll early on (about 200 rows a day, not 410). Judge a cap by people times days.
4. **A busy machine multiplies it by up to 5 (measured).** The same 24k-row read took **9-19 s at load 15-17** against 2.5-3.6 s at load 5-8. I am reporting both because a noisy neighbour on the production host is possible, and **I could not check that.**

**Larger sizes. I have no real rows beyond 24,259**, because PPJ has none. So rows beyond that are **the same 24,259 rows repeated, for the CSV and JSON steps only** (the read was not repeated, and the repeated rows share their objects, so the memory is **understated**). Measured under load 12-17:

| Rows | CSV build | JSON wrap | File | Peak memory (understated) |
|---|---|---|---|---|
| 48,518 | 6.3 s | 0.2 s | 6.3 MB | 205 MB |
| 97,036 | 5.1 s | 0.4 s | 12.6 MB | 254 MB |
| 194,072 | 8.1 s | 0.9 s | 25.1 MB | 327 MB |

These CSV times are inflated by load (quiet, 24k rows took 0.3 s, so 194k should take about 2-3 s, estimate). **Do not read the 48k/97k/194k seconds as a curve; read the 130 bytes a row, which did not move.**

**Projection (estimate: straight line from the real points above; the pieces beyond 24k are not measured):**

| Case | Rows | Quiet machine | Busy machine (x5) | Memory in one request (5.2 KB a row) |
|---|---|---|---|---|
| DTC today: 363 people x 93 days | about 34,000 | 4-6 s | up to about 27 s | about 250 MB |
| 500 people x 93 days | 46,000 | 6-8 s | up to about 37 s | about 310 MB |
| 1,000 people (`nfr-budget.md` design size) x 93 days | 93,000 | 11-15 s | up to about 75 s | about 560 MB |
| 2,000 people (the headroom size) x 93 days | 186,000 | 22-30 s | **over 120 s is possible** | **about 1 GB** |

The 120 s wall (`nginx.conf:177`, `--timeout 120`, `docker-compose.app.yml:263`) is reached at about **150,000 rows on a busy machine** and about 800,000 on a quiet one. **No tenant today is anywhere near it.**

### §3 rows

| ID | Requirement (testable) | Evidence and why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| **OPS-8** | **Numbers asked for: date cap = 92 (the page's own), no second cap. Rate limit = 10 downloads per user per 10 minutes.** The rest of this table says why. | The curve above. | Two placeholders in the design stay unsupported. | Recommend | |
| **OPS-13** | **The export calls `team_days` itself, or the same shared function, so the 92-day refusal and its sentence are inherited, not copied.** A test calls the endpoint for 94 days and expects the same refusal sentence as the page, and for 93 days expects a file. **No separate download cap.** Delete section 4.3 of the design ("period too long" state and the "Use the last N days" button), as its own author suggested. | `team_days` already refuses over 92 (proven). 93 days at PPJ size is 2.5-3.6 s; at DTC size about 4-6 s (estimate), both well inside the 120 s wall and the 30 s audit-export line (`nfr-budget.md:60`). A lower cap would only add a refusal state that is not needed. **Watch, not a requirement (P3):** at about 1,000 people the busy-machine figure passes 30 s, and at 2,000 memory is about 1 GB in one request with no container limit. Re-measure when a tenant reaches about 1,000 active people. | Building and testing a state nobody can reach. | Recommend | |
| **OPS-14** | **Rate limit the new endpoint with the existing `_limited(SELF_KEY, "user", limit=10, window=600)`, below `@frappe.whitelist(methods=["POST"])`, as `held_team.send_bulk` does (line 384).** Tests: the 11th call inside 10 minutes is refused with `TOO_MANY_TRIES` and a wait time; `__alvoraa_limit__` reads `(SELF_KEY, "user", 10, 600)`; `frappe.allowed_http_methods_for_whitelisted_func[fn] == ["POST"]` (the pattern in `test_leaver_report_089.py:671`). **Not on `team_days`** (the page). | **Fits, and the POST worry is closed:** `acApi` posts (see the corrections table in §2). Number: the design's own walk-through is seven stores in a row at month end, plus a retry or two, so 10 an hour (the `send_bulk` setting) would lock a person out mid-job; 10 in 10 minutes does not. Cost side: at DTC size one export is about 4-6 s of one of 8 threads (estimate), so 10 in 10 minutes is at most about a minute of one thread per person, and four HR users at once about a third of one thread. **What this limit does not do:** stop someone taking the data. One export already holds the whole company. That control is the role, the scope and the log. Frappe counts refused calls too, so a script that hammers stays refused. | One person or a stuck loop holds the 8 threads; nginx's 120 a minute counts calls, not weight. | Recommend | |
| **OPS-15** | **Timeouts and what the user sees.** (a) The client call uses the long wait (OPS-10). (b) A reply that is HTML (nginx 504, or 502 when gunicorn kills the worker) shows the design's **Failed** state with the time. (c) The test engineer proves (b) by forcing the endpoint to sleep past a short test timeout, and proves Failed appears, the button is back, filters are kept, and nothing is saved. | At 120 s nginx answers 504 HTML, or the worker is killed first and nginx answers 502 (inference; both are HTML, and `gpSend` already says so at line 19020). `gpErr` then gives a "network" style message, not the server's words. **Saturation:** the backend serves 8 requests at once for the whole stack (4 workers x 2 threads, proven); a killed worker also drops the other request it was serving. No tenant is near 120 s (OPS-8), so this is a safety net, not an expected path. | An export that dies with a blank "something went wrong". | **P2. Recommend** | |
| **OPS-16** | **Monitoring: add rows and elapsed milliseconds to the one log line per export (counts only, no names), written before the reply is returned and on every outcome (made, refused: too many, refused: no permission, failed).** Prove the line is written on a real request (ALV-391: a log can silently be 0 bytes). **Nothing else new.** | **Nothing records this today (proven):** `nginx.conf` has no `log_format`, so it logs the default format with no request time; gunicorn is started with `--access-logfile -` and no format, so its default line has no duration (inference from reading the command); `deploy/` and `scripts/` contain no monitoring (grep, no match). Frappe's request monitor writes durations only if the site setting `monitor` is on: **not checked**. So the log line is the only place a slow tail would show. **Where to look by hand:** backend container log for `WORKER TIMEOUT` (inference: gunicorn's standard message), nginx 502/504 on `/api/method/...`, and `docker stats` for the backend (memory). **For the security engineer's D7 (not mine to decide):** Frappe already has an `Access Log` doctype that `make_access_log(...)` fills with user, time, file type and filters; only System Manager can read it; `Log Settings` does not mention it (so it is probably not auto-cleared; not checked). That is a durable row at rung 1, with no new doctype. | A slow or failing export nobody can see, and a security log that rotates. | Recommend | |
| **OPS-17** | **Release.** (a) No nginx change, so **no `nginx -t` gate for this slice and no change to `deploy/nginx.conf`** (confirmed: the route, the `/api/` zone, the 120 s timeouts and the gzip of JSON are all already right). The deploy will still restart nginx after it replaces the backend (lesson 4); that is its normal behaviour, not a change. (b) **No compose, Dockerfile, volume, queue, worker or dependency change.** The build uses `csv` and `io` from the standard library and the existing `_limited`. (c) **Install order: nothing special, one image.** The Python change is picked up when the backend container is recreated by the deploy. (d) **This slice changes `portal.js` (button, AR1 fix), so the assets trap applies:** after the deploy, compare `assets.json` in the sites volume with the one in the image, and fetch the served `portal.js` and find the new download function in it. (e) No migrate-dependent change is implied by the design as I read it; **the engineer confirms there is no new field, doctype or patch.** (f) Rollback: redeploy the previous image tag with migrations off; the tag must exist in the package the server pulls from (lesson 20). Nothing to undo in data, because the feature writes none. | Design files read; the deploy commands themselves belong in §5. | A green deploy of an old tag; a stale `portal.js` that has no button. | Recommend | |

### Open questions (smallest set)

1. **Must know: production RAM and CPU.** I could not check that, and it is the one number that would turn the "estimate" columns into facts. Default I will use: treat the quiet column as the expectation and the busy column as the worst case.
2. **Should know: does DTC's Hindi data change the file size?** It moves the transfer estimate, not any recommendation. Default: use 0.9 MB at 34,000 rows for the slow-3G wait.

### Not checked

Production host RAM and load; whether Cloudflare proxies production; whether the site setting `monitor` is on; whether Frappe's JSON reply escapes Hindi as `\uXXXX` (would add bytes before gzip); how `gpErr` shows `retry_after_s` for `TOO_MANY_TRIES`; whether `Access Log` is ever deleted by a scheduled job; the cut-reply behaviour of `fetch` in a real browser; any browser timing at all.

### Subtract pass for §3

**Removed:** a separate download cap; a row ceiling; a queue or background export; any nginx timeout change; a new log file or table; container memory limits; a monitoring dashboard. **Kept:** the 10 in 10 minutes limit (it guards the 8 threads, with the number tied to the seven-store walk-through), the two client rules in §2 (each names a failure I can point at in the code), and the elapsed-time field in the log line (the only way to see a slow tail). **Removed from the earlier §1:** the claim that the page's date cap was unknown, and the memory figure.


---

## §4 Strategy — 8 Dec 2026

Author: `hrms-devops-engineer`. Advice only. The Decision column is Surbhi's. IDs continue from §3 (OPS-18 onward). **Every command in this section needs Surbhi's approval. I ran none of them.** Risk tier: 1 (migration and deploy of a data-export feature).

**Read this run:** `00-impact-analysis.md` (all 293 lines), `00-decisions.md`, my §1-§3, `02-functional-spec.md` lines 124, 137, 154-180, 287-304, 548; and, from `origin/dev` at **55ed5ed7** (fetched 8 Dec 2026, via `git show`, so not the stale shared checkout): `.github/workflows/deploy.yml`, `deploy/nginx.conf` (grep), `deploy/compose/docker-compose.app.yml` (grep), the `alvoraa_photo_access_log.json`, `hrms/hrms/alvoraa_hr_core/access.py`, `alvoraa_portal/field_app_limits.py`, `field_app_errors.py`, `scripts/check_api_paths.py` (opening lines). In the local container `hrlocal-bench` I read Frappe's `modules/import_file.py` (read-only).
**Not touched:** dev, production, `deploy/server.env`, any code. Nothing was written except this file.

### Bad news first

1. **P1: my own §3 row OPS-17(e) was wrong.** It said "no migrate-dependent change is implied by the design". There is one: the new `source` option. Without `bench migrate` on the target, **every export refuses** (the audit row cannot be written). Corrected in the table below.
2. **P1: the test the engineer relies on cannot catch the "forgot to bump `modified`" mistake.** AC-26 reads the installed meta, which is right, but CI builds a **fresh** site, and a fresh site imports the DocType for the first time with nothing in the database to compare against, so it always gets the option (proven: `import_file.py` lines 122-128 only skip when a database timestamp exists and the file is not newer). So AC-26 is green in CI even when the release would silently skip the option on dev and production. The guard has to be a migrate on a site that **already has** the DocType (step 3 below) plus one comparison before the push (step 4). (inference from the code I read; I did not run a fresh install)
3. **P2: the engineer's "15:10" does not match the file.** At `origin/dev` 55ed5ed7 the JSON's own `modified` reads **`2026-12-08 12:00:00.000000`**. The commit that last touched the file (`ff7e7750`) is dated 14:54 IST. So the 15:10 may be a later commit not in 55ed5ed7, or a misread. Either way the rule is the same: **our value must be later than whatever is on `origin/dev` the moment we rebase.** Read it then; do not trust either number.
4. Rollback after a migration: `deploy.yml`'s failure summary tells you to "restore the pre-deploy backup". **Do not do that for this slice** (see Rollback). It would throw away a day of real HR work to undo one allowed value.

### Corrections to my own earlier sections (earlier claim, then correction)

| Earlier said | Now | Label |
|---|---|---|
| §3 OPS-17(e): no migrate-dependent change | **There is one.** One option added to a Select in `Alvoraa Photo Access Log`. Needs migrate on every site | proven (engineer's 7.4/7.5; spec line 137) |
| §2 OPS-10: pass `{lostAnswerHandled: true}` | **Wrong, amended in place above.** Wait on `e.late` instead | proven (engineer and analyst read `gpFetch`; I did not re-read it this run) |
| §1 OPS-6 and §3 OPS-16: one security-log line per export, with rows and milliseconds | **Superseded.** Rows and read time go inside the one durable audit row (`reference_name`, spec 6.3, AC-34). No second log line. `01c` and the spec resolved this | proven (spec 6.3) |
| §1 and §3: no nginx, compose, Dockerfile, queue, worker or dependency change | **Confirmed**, with one honest caveat: the deploy still restarts the shared nginx for about two seconds (lesson 4). That is its normal behaviour, not a change | see below |
| §3 OPS-14: rate limit 10 in 600 s | Stands. Confirmed in the code: `_limited` wraps `rate_limit(... methods=["POST"], ip_based=False)` and sets `__alvoraa_limit__`. Its refusal is `TOO_MANY_TRIES`, **HTTP 429** | proven (`field_app_limits.py`, `field_app_errors.py` line 73) |

### 1. Where I agree and disagree with the engineer

| Point | View | Why |
|---|---|---|
| One new module, one endpoint, no queue, no file, no hook, no patch (rung 4) | **Agree** | Matches OPS-1. Nothing new to run, patch or upgrade |
| Frappe's `escape_formula_injection` instead of importing `_csv_cell` from `performance_api` | **Agree** | Smaller dependency. The version risk is loud (their end-to-end test fails if Frappe renames it). One read-only check I want before dev: that the function exists in the **dev and production image**, not just the local container (OPS-19) |
| New Select option, no patch | **Agree** | A Select option is JSON plus migrate. A patch would add a moving part for nothing |
| Not making `can_export` false while the option is missing | **Agree** | Extra code for a window of seconds on a path that fails closed |
| The risk is "seconds on a push deploy", not "every export refuses" | **Agree, with one addition** | Yes for a push deploy. But `deploy.yml` also copies assets **before** it swaps containers (`refresh_bench_files.sh`, then `up -d`, then migrate). So the new `portal.js` can reach a browser a few seconds before the schema is there. Same fail-closed result (the button refuses, nothing leaves). Not worth code |
| AC-26 is the guard for the migrate trap | **Disagree (partly)** | Good test, wrong place to rely on it: green on a fresh CI site regardless (bad news item 2). Keep it, and add the two steps below |
| "Frappe's `import_file` skips a file not newer than the database" | **Agree, and it is exactly the line `<=`** | `get_datetime(file modified) <= get_datetime(db modified)` means **equal also skips**. "Later" means strictly later |
| No audit row for a rate-limit refusal (D-3) | **Agree**, see section 4 | |
| An audit-write failure becomes "a plain sentence, no file, nothing else" | **Add one thing** | That failure leaves no trace at all (no row, by definition, and `frappe.throw` is not logged). See OPS-24 |
| Release note: "never deploy with `run_migrations: false`" | **Agree, and widen it** | See section 2 |

### 2. The migration trap: release steps that make both mistakes impossible

**What breaks, in one line each.**
- *Code before schema:* the new image serves with the old DocType, so the audit insert fails the Select check and **every export refuses**. Fail-closed, no data harm, but the feature is dead until migrate runs.
- *Schema skipped:* a manual deploy with `run_migrations: false` (the default for that input is **true**, so someone must switch it off on purpose; `deploy.yml` line ~46), or a JSON whose `modified` is not later, so migrate "succeeds" and does nothing.

**Release steps. All needing Surbhi's approval where they push, deploy or touch dev/production. Steps 1-4 are local and before any push.**

| # | Step | Where | Approval |
|---|---|---|---|
| 1 | Claim the JSON on the work board before editing it (parallel-work.md). | local | none |
| 2 | `git fetch origin dev`, rebase, **read every incoming diff to the JSON** (section 3 below). | local | none |
| 3 | **Migrate on a site that already has the DocType** (the engineer's own stack, not a freshly created site), then read the installed meta: `frappe.get_meta("Alvoraa Photo Access Log").get_field("source").options` must show **12 options: the 11 from `origin/dev` in their original order, then `Attendance export` last**. Read it from `env/bin/python`, capture stdout and stderr (lessons 8, 19). Say the number you read. | local own stack | none (local) |
| 4 | **Just before the push**, read the file's `modified` on `origin/dev` and on your branch and say both: `git show origin/dev:alvoraa_portal/alvoraa_portal/alvoraa_portal/doctype/alvoraa_photo_access_log/alvoraa_photo_access_log.json \| grep '"modified"'` and the same with `grep` on the working file. **Yours must be strictly later.** Set it to the current clock time at that moment (IST). Reason: Frappe stores the file's value as the database value after import, and a stamp made on a server in UTC would be earlier than an IST stamp, so IST local time is the safe side (inference). | local | none |
| 5 | **One push to `dev`, one CI run, wait for it** (CLAUDE.md §1). | git push | **Needs Surbhi's approval** |
| 6 | After the auto-deploy, prove it landed three ways (lesson: green is not landed): the pin file `deploy/compose/.image.dev.env` names the new tag; every app container in the dev stack reports that same tag (`docker ps --format '{{.Names}} {{.Image}}'`, dev containers are `devstack-*`); and the file itself: the served `portal.js` contains the new download function (`trDl`). Compare `assets.json` in the sites volume with the image's. | dev server | **Needs Surbhi's approval** (read-only, but it is dev) |
| 7 | **Read the installed option on dev, per site, before anyone presses the button:** `bench --site <dev site> execute` is unreliable (lesson 8), so use `env/bin/python` inside the backend container, or read `select options from \`tabDocField\` where parent='Alvoraa Photo Access Log' and fieldname='source'`. Say the value read. | dev server | **Needs Surbhi's approval** |
| 8 | One small export on dev by a System Manager (one day, one store). It writes one permanent audit row; expected. | dev | **Needs Surbhi's approval** |
| 9 | Same three proofs and the option read on production after the release to `main`, **then** tell HR. | production | **Needs Surbhi's approval** (and her own hand for the export, which is a real data pull on a live tenant; the option read first, which writes nothing) |

**What the release note must forbid (suggested wording, Surbhi's to edit):**
1. **Never deploy this release with `run_migrations: false`**, on dev or production, by hand-dispatch or any other way. Switching it off leaves every export refusing, and nothing says so.
2. **Never copy the Python file, the JSON or `portal.js` into a running container to "hurry it"** (`docker cp` is on the approval list anyway). Only the image carries the schema change, and only migrate applies it.
3. **Never cherry-pick this slice's commits to `main`.** Promote `dev` to `main` as a whole. A cherry-pick lands our one option on a JSON that has nine options instead of eleven and re-creates the conflict on the next promote. (main's current state: not checked)
4. **Do not tell HR the button exists until step 7 has been read and step 8 has made a file** on that same site.
5. Rollback is "previous tag, migrations **off**", and never a backup restore (below).

**What I recommend not adding:** a change to `deploy.yml` to block `run_migrations: false`. Seconds of risk on a push deploy, one person who knows, and a fixed note. A workflow edit would also not take effect for the automatic run (lesson 14). Rung 1 (a note and a read-back) is enough.

### 3. The rebase conflict in the DocType JSON

**Why it is likely:** the same JSON was changed by the employee-documents slice (`ff7e7750` at 14:54 IST, `779a4d54`, `7a117f40`). Its `source` options are now **11** (read from `origin/dev` 55ed5ed7 and counted: Check-in photo, Employee document, Expense bill, Day-fix evidence, Joiner export (masked), Joiner export (not masked), Joiner purge, Register signature photo, Joiner sign-in made, Employee document removed, Private detail).

**The danger is not the conflict markers, it is a wrong resolution that parses fine.** If a resolution drops "Employee document removed" or "Private detail", migrate **removes them from the allowed list**, and the other slice's audit writes then fail their Select check, with no error at release time. A JSON file with the wrong list is still valid JSON.

**Safe route (local, no approval):**
1. On conflict, do not hand-edit between markers. Take the incoming file whole: `git show origin/dev:<path> > <path>`.
2. Re-apply our three edits by hand on top: **append** `Attendance export` as the last line of `options` (appending avoids a reorder), the two description sentences, and `modified`.
3. Check, and say the numbers you read: it parses (`python3 -m json.tool <path>`); `options` has **12** entries; the first 11 equal `origin/dev`'s, in order; the last is `Attendance export`; `modified` is strictly later than `origin/dev`'s (step 4 above).
4. Repeat step 3 of the release steps (migrate locally, read the installed meta). A parse check is not enough.
5. Fetch again right before the push. If `origin/dev` moved and touched this file, go back to 1. Another session may add a twelfth option while you wait for CI; the count will tell you.
6. Stage by path, never `git add -A` (CLAUDE.md §1).

This is the existing hot-file rule, applied. No script needed.

### 4. D-3: audit row for a rate-limit refusal (view; Surbhi decides)

**My view: agree with the engineer, do not write the row. Recommend, P3.**

- **Without the row (engineer's proposal).** A script over the limit adds nothing to the table. Every audit row of any kind is bounded by the limiter: at most 10 calls per user per 10 minutes get past it (Frappe counts refused calls too, so a hammering script stays refused; stated in OPS-14). The nginx `/api/` zone is 120 requests a minute per address with a burst of 30 (`nginx.conf` lines 82 and 311, proven). That ceiling is the flood a row-per-refusal would turn into permanent rows, about 7,200 an hour from one address, kept for ever (no purge job, PRIV-5).
- **With the row.** You need a second wrapper outside the limiter, a database write on a request we are refusing **because it is too many**, and a table that is read by System Manager only. The benefit is a record that someone tried 11 times. That adds nothing the 10 earlier rows do not already show: who, when, how many.
- **What you give up, and what replaces it.** The refusal would not be in the audit table. It is still visible: the limiter's refusal is **HTTP 429** on the export path, so it shows in the backend's gunicorn access log (`--access-logfile -`, proven in the compose file) and nginx's. I read the first part of `field_app_errors.refuse`; it does not call the security log (inferred, not the whole file), so it is not in `security.log` either. That is the one place the two choices differ: the 429 count is how monitoring sees it (section 6).
- **Cost of the other choice if Surbhi wants the row:** one wrapper, one test, and the spec's own named implementation risk (AC-29) stays. I would not choose it.
- **Consequence for the spec (for the analyst, not me):** AC-20 and AC-29 lose the `refused: too many` row, and the outcome word stays in the list only if something else can write it (nothing would). Say so in the spec so no test looks for it.

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-18 | **Release as set out in section 2, steps 1-9, and put the five "never" lines in the release note.** | The migrate trap is the one way this release fails silently. | A dead feature on every tenant, said to be shipped. | **P1. Recommend** | |
| OPS-19 | **Before dev, one read-only check that the dev image has `frappe.utils.csvutils.escape_formula_injection`** (and prod after the same image is promoted): `docker exec <dev backend container> /home/frappe/frappe-bench/env/bin/python -c "from frappe.utils.csvutils import escape_formula_injection as f; print(f('=1'))"`. The local container is Frappe v16.33.1; dev and prod are built from the same Dockerfile (inferred, not checked). | A rename would show as a red test in CI, but CI and the server could run different Frappe pins. | A formula-guard failure found by a user. | Consider (P3). **Needs Surbhi's approval** (dev read) | |
| OPS-20 | **Add to the engineer's pre-push list:** `git diff --stat origin/dev..HEAD -- deploy .github Dockerfile deploy/compose` must print nothing. Backed by the engineer's file list (section 8 of their analysis, 8 files, none under `deploy/`). | Confirms "no nginx, compose, Dockerfile, workflow change" from the real diff, not from the plan. | An accidental nginx edit (lesson 13) rides along. | Recommend | |
| OPS-21 | **Run the existing CI gates locally before the push** and say what they printed: `python scripts/check_app_integrity.py` (our own DocType edit, no redefinition of a Frappe doctype) and `python scripts/check_api_paths.py --max 0` (CI runs it with 0 allowed; the new JS call's dotted path must resolve to the new function). **No new CI gate is needed.** | Both already run in `ci.yml` (lines 109 and 115, proven). I did not run them. | A red CI after the push cancels the next deploy. | Recommend | |
| OPS-22 | **Rollback is "redeploy the previous image tag, migrations off", never a backup restore.** Reason: the only schema change is one more allowed value in a Select. I expect no `ALTER TABLE` (a Select is stored as plain text; not checked). The one-way element is the audit rows themselves, which are meant to stay. | A restore throws away every record entered since the deploy to undo something harmless. | A day of HR work lost. | **P1. Recommend** | |
| OPS-23 | **Skip a `REHEARSAL.md` run on a copy for this change.** A migrate that adds one Select option has nothing to rehearse. **But** `bench --site all migrate` runs every pending patch in everything promoted in the same release. If the release carries other slices' patches (143 commits landed since the spec's base), **their** dry run is the one that matters, and it is not mine to size here. | Right-size the rehearsal to what this slice adds. | A rehearsal for nothing, or none for someone else's patch. | Consider (FYI) | |
| OPS-24 | **Make an audit-write failure visible.** When the audit insert raises and the endpoint throws its plain sentence, also call `frappe.log_error` with a fixed title and the exception's **text only**. **Never the traceback with context**, and the insert must sit in its own small function so no rows are in its local variables. | Otherwise the failure leaves nothing: no row (by definition), no Error Log entry (`frappe.throw` is not logged), and only an HTTP status line. My §2 item 4 showed that a crash snapshot in this module would copy the rows held in locals into Error Log. | An export that refuses for days with no record of why. | **P2. Recommend** (engineer's call on form) | |

### 5. Install order, image and Compose, version pinning

- **Install order:** nothing special, one image. Sequence inside the deploy is fixed by `deploy.yml`: pull; copy assets (`refresh_bench_files.sh`); `up -d` (bare, never a hand-listed service, lesson 1); `maint on`; premigrate rename; `bench --site all migrate`; `clear-cache`; `maint off`; restart nginx. The `clear-cache` after migrate is what makes the new option visible to a process that cached the old meta (inference). (proven: read `deploy.yml` lines 500-600)
- **Image and Compose:** no change. No new container, volume, queue, worker, port, environment variable or secret. Both confirmed against the engineer's file list; the final diff check is OPS-20.
- **nginx:** untouched. No `nginx -t` gate for this slice (lesson 13). The shared nginx is still **restarted** by the deploy; that is existing behaviour.
- **Dependencies and version pinning:** no new app or package. `csv` and `io` are standard library; `escape_formula_injection` comes from the Frappe already in the image (OPS-19). Frappe stays on the image's pin. Nothing to pin, patch or upgrade that was not already ours.
- **The date of the migrate window:** the deploy waits a wasted ~7 minutes on every run (lesson 22) and is measured at 6 min 54 s dev and 7 min 09 s production, so the whole deploy is long even though maintenance mode itself is short. Not a reason to change anything. For production, use the night window (memory: main pushes at night IST) and **avoid DTC's payroll-closing days**; payroll is when HR will want this file most.

### 6. Monitoring after release: what to watch, how, and what "gone wrong" looks like

**What exists today (proven in §3):** no request timing in nginx; gunicorn's default log has status but no duration; no monitoring script in `deploy/` or `scripts/`. **So the audit row is the instrument.** Its `reference_name` holds outcome, period, rows and `read=<n>ms` (spec 6.3). Add nothing new. No dashboard, no alert, no job (no-over-engineering). **This is a by-hand check by a named person, with three commands**, once a day on the first three working days, once at the end of week one, and again at the first month-end after release. **Every command below is read-only and needs Surbhi's approval, because it reads dev or production; none was run.** Container names must be read from `docker ps` first (the exact backend name I have not read; production is `compose-*`, dev `devstack-*`).

**Check A, the audit table (per day and outcome, with the slowest read):**
`select viewed_on_date, substring_index(reference_name, ';', 1) as outcome, count(*) as n, max(cast(substring_index(substring_index(reference_name, 'read=', -1), 'ms', 1) as unsigned)) as slowest_ms from \`tabAlvoraa Photo Access Log\` where source = 'Attendance export' group by 1, 2 order by 1;`
(Table and column names are inferred from the spec and the Frappe convention; I did not run it, so a typo fails loudly rather than answering wrongly. It reads no employee data.)

**Check B, what the server answered (status counts on the export path):**
`docker logs --since 24h <backend container> 2>&1 | grep export_team_days_csv | grep -o '" [0-9][0-9][0-9] ' | sort | uniq -c`
Same over `docker logs --since 24h compose-nginx-1` for 502 and 504 (the nginx container name is from `deploy.yml`). Docker log rotation on this host: not checked, so "no lines" may mean "rotated away", not "nothing happened". Say which.

**Check C, workers dying:** `docker logs --since 24h <backend container> 2>&1 | grep -c "WORKER TIMEOUT"` (gunicorn's standard message; inferred, not seen on our image), and `docker stats --no-stream <backend container>` once during a busy hour for memory (no container limit exists, proven).

| Failure | What it looks like | Meaning and what to do |
|---|---|---|
| **Exports timing out** | Any `WORKER TIMEOUT` in Check C. Any 502 or 504 on the export path in Check B. Any `made` row in Check A with `slowest_ms` over **30,000** (the NFR audit-export line, `nfr-budget.md:60`). **Early warning at 15,000**: that is the client's own wait, which now waits on `e.late` instead of failing | Expected DTC read time is **4-6 s quiet** (§3, estimate); 15-30 s means a busy host or a larger tenant, not a bug. 120 s is the wall. Report to Surbhi, do not tune. The `e.late` fix means a slow answer does not become a double build, so a slow row alone is a P3 |
| **A made row for a file that never arrived** | A `made` row whose request shows 502/504 or `WORKER TIMEOUT` at the same minute | By design `made` means prepared, not delivered (spec 6.3). It is a count to watch, not a fault in the audit |
| **Refusals spiking** | (i) 429 count on the export path in Check B (**these rows are not in the audit table under D-3**). A real user cannot reach 10 in 10 minutes in normal use (the seven-store walk-through is 7 plus a retry or two). **More than a handful a week for one person, or any day with many, means a script or a stuck loop.** (ii) `refused: no permission` and `refused: not company-limited` in Check A | `refused: not company-limited` is **expected** from central HR and tenant admin logins (2 of 15 on PPJ, DTC not checked, gate G-R9). A few on day one is the design working. **The same person repeating it every day means they cannot do their job and need a company permission, which is a decision for Surbhi**. A large count of `refused: no permission` on day one means roles do not match what Q1 assumed (gate G-R1) |
| **Audit row failing** | The cross-check: **count of 200 replies on the export path in Check B should equal the count of `made` rows in Check A for the same days.** Fewer rows than 200s is a design break (a file left without a row; page the engineer, P1). More non-200 on the path than refusals explain, with no matching rows, means the audit write is failing and refusing everyone (the migrate trap, or a failed write). Plus any Error Log entry from OPS-24 if adopted | This is the one that must never be silent. The first one-day export on each site (step 8) is the earliest signal |

**One sentence for "it has gone wrong":** any of (a) a 502/504 or `WORKER TIMEOUT` on the export path, (b) a `made` row with `slowest_ms` over 30,000, (c) fewer `made` rows than 200 replies, (d) the same person refused on 3 different days. Anything else in the first week is a note, not an incident.

### 7. Rollback (confirmed and extended)

- **Route:** `Actions → Deploy → Run workflow`, from the right ref: **needs Surbhi's approval.** `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<previous tag> -f image_package=alvoraa-app -f run_migrations=false` for dev; `--ref main` and `environment=production` for production. (Lesson 14: the workflow file comes from the ref you name. The input names are read from `deploy.yml` lines 36-50, except `environment`'s value list, which I did not read; the plan step maps `dev`, `test` and `production`.) Measured time to expect: about 7 minutes on dev and 7 on production (lesson 22).
- **Before the release, write the previous tag down.** Read it from the pin file and the running container: `deploy/compose/.image.dev.env` on dev, `.image.env` on production, and `docker inspect` on a running app container. Then prove the tag exists in the package you will pull from: `gh api user/packages/container/alvoraa-app/versions --paginate --jq '.[].metadata.container.tags[]' | grep <previous tag>`. **Needs Surbhi's approval; not run.** A rollback to a tag that is not in `alvoraa-app` fails before touching a container (lesson 20), which is safe but not a rollback.
- **Effect:** the old image has no export endpoint and its `portal.js` has no button. The extra Select option stays in the database and nothing reads it; audit rows already written stay (wanted). The old image is picked up by every app container together; check they all report the same tag (lesson 2) and that nginx was restarted (lesson 4).
- **What cannot be undone:** a file already downloaded (accepted risk R1) and audit rows. Neither is a reason to roll back.

### 8. Operational checks: unchanged statements, confirmed

| Statement | Status |
|---|---|
| §1: CSV in the response, no file, no queue, no new container, job, volume or package | **Confirmed.** Engineer's design is the same; section 4.2 and 7.1 of their analysis |
| §1/§3: date cap = the page's 92 days, no second cap; 10 in 10 minutes | **Confirmed.** Inherited from `team_days` |
| §2: nothing on disk; `Cache-Control: no-store` | **Confirmed in design** (engineer, SEC-7). One HTTP test pins it (OPS-11) |
| §3: gunicorn 4 x 2 threads, 120 s, no memory limit | **Unchanged** (grep of `docker-compose.app.yml`: `--timeout 120`, `--access-logfile -`) |
| §3: production RAM and load | **Still "I could not check that."** The one number that would turn the estimates into facts |

### Questions for Surbhi (smallest set)

1. **Must know (D-3):** drop the audit row for a "too many downloads" refusal? Default I will assume: **yes, drop it** (section 4).
2. **Should know:** is the production release meant to carry only this slice on top of what is already on `dev`? I cannot see `main`. If other patches ride with it, OPS-23 changes. Default: promote `dev` whole, in the night window.
3. **Nice to know:** is Docker log rotation set on the server? It decides how far back Check B can see.

### Not checked

Production and dev state of any kind (SHA, tag, pin file, installed options, disk, Docker log rotation); main's DocType JSON; whether `frappe.throw` and a plain `refuse` leave nothing in Error Log on our image (read, not run); `gpFetch` itself (I rely on the analyst and engineer); gunicorn's `WORKER TIMEOUT` wording on our image; whether `bench migrate` runs an `ALTER` for a Select option change; that `escape_formula_injection` exists in the dev and production images.

### Subtract pass for §4

**Removed:** a `deploy.yml` edit to block `run_migrations: false`; a new CI gate script for the `modified` trap; an alert or dashboard; a `REHEARSAL.md` run for this change on its own; a feature flag to hide the button until the option is live; a rollback-by-backup route. **Kept:** the two pre-push reads (option count, `modified` comparison), because AC-26 cannot catch the trap in CI; the five "never" lines, because they cost nothing and each prevents a day of silent failure; the 200-vs-`made` cross-check, because it is the only way to see an audit that is quietly not being written.

---

## §5 Release readiness — 9 Dec 2026

Author: `hrms-devops-engineer`. Advice only. The Decision column is Surbhi's. IDs continue from §4 (OPS-1 to OPS-24 stay as written).
**Every command below is FOR THE USER TO APPROVE. I ran none of them against dev or production.** The only things I ran are local and read-only, and they are listed under "What I ran".

**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/attendance-export`, branch `slice/attendance-export`, HEAD `bd2ef831`. Docs read from `/Users/mac/hr-app/docs/slices/101-attendance-report-export/` (they are untracked in the shared checkout, so they are not in the worktree; I only edited this one file). Files read: `attendance_export.py` (whole), `deploy.yml`, `build-image.yml`, `ci.yml` (trigger and gate jobs), `deploy/nginx.conf` (gzip block), `REHEARSAL.md` (head), `portal.js` (`gpFetch`, `trDl`), the spec's gate table G-R1 to G-R10, `04-test-report.md` and `03-implementation-notes.md`.
**What I ran (all local or GitHub read-only, nothing on a server):** `git fetch origin dev` and `origin main` (worked); `git log`, `git diff`, `git merge-tree --write-tree`; `gh run list` and `gh run view` on this repository's CI history. No SSH. No container started or touched. No file written outside this document and the scratchpad.

### Bad news first

1. **The branch is six commits behind `origin/dev` and nothing has been tested on the merge.** Step R1 below. (proven)
2. **CI on `dev` is already red, and has been on every recent `dev` commit. Red CI does not stop a deploy.** So a push will not "turn dev red", and the colour of CI cannot tell you whether this slice is clean. Section "CI" below. (proven from `gh`, see there)
3. **I cannot tell you that the formula guard exists in the dev and production images.** Not checked (OPS-27). If it is missing the export cannot run; if it differs, a spreadsheet could run a cell as a command. Release blocker until read.
4. **At DTC size, nothing has been measured above 2,117 rows in this slice.** My own earlier timing (§3, 24,259 rows on the PPJ data) is the only large measurement. My expectation is that it holds on a quiet machine and may not on a busy one (OPS-28). Not a blocker for dev. A gate before DTC uses it.
5. **Two of the four DTC gates cannot be read by anyone I am allowed to be.** They need Surbhi or whoever holds DTC admin (OPS-31).

No P0 found. P1s: OPS-26 (decide the CI position), OPS-27 (formula guard read), OPS-31 (DTC gates, before DTC).

### Correction to my §4 (earlier claim, then the correction)

**Earlier claim (§4 "migration trap", step 4 and the line "a JSON whose `modified` is not later, so migrate succeeds and does nothing"):** if the DocType file's `modified` is not later than the database's, migrate skips the new `source` option and every export refuses.
**Correction (engineer, 03-implementation-notes, proven by reading `frappe/modules/import_file.py` and three simulations on the engineer's own stack):** this Frappe version re-imports a DocType when its stored `migration_hash` differs from the file's hash. The option came back in all three simulations, including where the database `modified` was equal to or newer than the file's. So a forgotten `modified` bump is a **weak** trap. I have not re-run those simulations (inferred from their report, not re-proven by me).
**What I keep:** the bump is harmless, and the file already carries it. Proven today by reading both: branch file `"modified": "2026-12-08 19:55:00.000000"`; `origin/dev` file `"2026-12-08 12:00:00.000000"`; branch file has 12 `source` options with `Attendance export` last. **What I drop:** "read both `modified` values just before the push" is now a courtesy check, not a gate. **What stays a hard step:** the read-back of the installed option on each site after deploy (step D4), because that is the thing the user's feature actually needs, and `run_migrations: false` still skips everything (the five "never" lines in §4 stand).

### What I read about `origin/dev` today (this answers "read every incoming diff")

`origin/dev` is `41b9d69b`. `git log HEAD..origin/dev`: **six commits**: `16acc7ed` (ALV-574), `9528371b`, `6549868c`, `1cd31d60`, `ffb30a59`, `41b9d69b` (ALV-610 and ALV-601). Merge base is `55ed5ed7`, as the test engineer said.
Files outside `docs/` (8, proven by `git diff --name-only`): `goals_api.py` (+5), `performance_api.py` (+7 lines), `panels.css` (1 line: `border-radius:99px` to `var(--r-full)`), `portal.js` (1 line: `color:var(--green-lt)` to `var(--green)`, inside the appraisal chip table at line ~23800), and four test files. **I read the whole diff of the four source files.** The two Python changes add a "locked once the self-review is sent" check; nothing obfuscated, no long lines. I scanned all added lines over 400 characters: **six, all in two prose files under `docs/slices/097-...`**, none in code. Nothing under `deploy/`, `.github/`, `Dockerfile` or `compose` (stat empty). I did not read the four test files or the three `docs/` files line by line.
`git merge-tree --write-tree HEAD origin/dev` printed a tree id (`620dc913`) and exit 0: **no conflict** (proven today). The slice's `portal.js` edits are near lines 18,862 and 20,351 and the new `origin/dev` edit is at 23,798, so the two do not touch. **That is a clean merge, not a tested one.**

### CI: what it will do, and what Surbhi has to decide

**Proven (read today):**
- `Deploy` is triggered by **`Build Image`** completing, not by CI (`deploy.yml`: `workflow_run: workflows: ["Build Image"]`, and its jobs run when that run's conclusion is `success`). `Build Image` runs on its own on every push to `dev`, `test`, `main`. **So a red CI does not block a deploy to dev, or to production on a push to `main`.**
- `gh run list --workflow ci.yml --branch dev` (9 Dec): the last completed runs on `dev` were **failure** at `41b9d69b`, `16acc7ed`, `55ed5ed7` (the base of this branch) and `9c632edb`; the one before that was `cancelled`, and green only at `213da2b1` and older. At `41b9d69b`, five of the six Python shards (1, 2, 3, 4, 6) and the roll-up `Python tests` job failed. At `55ed5ed7`, `Lint` failed as well. `Build Image` succeeded on all three of the last three. **So `dev` is red today without this slice.** (I could not break the logs down into test names: my attempt to parse the failed-step log found nothing, so I do not know whether the nine modules in the test report are the whole of today's red. Not checked.)
- This slice's own tests are green: 52 + 19 Python, DOM suite 51 run 0 failed (test report, engineer and tester, not re-run by me).
- `ci.yml` job `python-tests` is commented "the name main's branch protection requires". **Whether branch protection on `main` is switched on, and whether it would stop a push or merge when red, I did not check** (OPS-18 lesson: required reviewers need a paid plan on a private repo; the same question applies here).

**What this means in plain words:**
1. A push to `dev` will build and deploy even though CI shows red. CI will show red for reasons that are on `dev` already.
2. The red will hide a new failure caused by this slice unless someone compares **names of failed tests**, not colours. 242 of 318 test modules were never run on this branch. CI is the first place they will run on the merged code.
3. If branch protection on `main` requires `Python tests`, a push to `main` may be refused, or may need the check overridden. Not checked.
4. The project rule applies: a new push cancels the running CI (CLAUDE.md §1, and `ci.yml`'s own comment). **One push, then wait for CI to finish.** A cancelled run is not a pass: a docs-only push after a cancelled code push can skip the tests.

**Decision for Surbhi before any push (OPS-26):** which of these does she want?
- (a) **Recommended:** push this slice, wait for the run, then compare the failed-test names with the run on `41b9d69b` (run id `48103866001`) and accept the push only if no new name appears. The six pre-existing failures that the tester base-proved are not new. `test_joiner_079`, `test_joiner_098b` and the second batch of `test_home_076` were **not base-checked**; if they show up red in the comparison they are the first suspects to settle.
- (b) Ask for the dev red to be cleaned first (the separate tickets the tester asked for). Slower, and it delays a feature on a green-for-this-slice result.
- (c) Skip the comparison. I do not recommend it: it means nobody would see a failure this slice causes in the 242 modules never run here.

Read-only comparison commands (**for the user to approve**, GitHub only, no server):
`gh run list --workflow ci.yml --branch dev --limit 3 --json databaseId,headSha,conclusion` then `gh run view <new run id> --log-failed` against `gh run view 48103866001 --log-failed`, comparing the lines that start `FAIL:` or `ERROR:` (the form of those lines in this CI log I did **not** confirm).

### Rollout, local to dev to main

Legend: **L** = local, none needs approval and none is a push. **D** = dev, needs Surbhi's word. **M** = main, needs her word after she has tested on dev, in the night window (IST).

| # | Step | Where | Approval |
|---|---|---|---|
| R1 | `git fetch origin dev`, then `git rebase origin/dev` in the worktree (rebase, never merge). Say the commits that came in (the six above) and that the diff was read (done today, but read it again if `origin/dev` has moved: `git log --oneline HEAD..origin/dev`). Do **not** use `git stash`; commit first if anything is loose. | L | none |
| R2 | After the rebase, **re-run on the merged result**: `test_attendance_export`, `test_attendance_export_verify`, `test_attendance_correction`, `test_team_scope_259`, the DOM suite, and **`test_alv601_chip_colours`** and `test_alv610_reflections_lock` (the new neighbours that touch the same `portal.js`/`panels.css`). Say the numbers printed. | L, own stack | none |
| R3 | Pre-push checks already in §4: `git diff --stat origin/dev..HEAD -- deploy .github Dockerfile deploy/compose` must print nothing (OPS-20; run today against the pre-rebase branch: **nothing printed**, proven); `python scripts/check_app_integrity.py` and `python scripts/check_api_paths.py --max 0` (OPS-21). Say what they printed. | L | none |
| R4 | Courtesy: read the file's `modified` on `origin/dev` and on the branch again (see Correction above). | L | none |
| D1 | **Surbhi decides OPS-26 (CI), and has OPS-27 read (formula guard in dev's image).** | | **Needs Surbhi's approval** |
| D2 | One push to `dev`: `git push origin slice/attendance-export:dev` (a fast-forward after R1 only; **never force**). Then **wait** for CI and Build Image and Deploy to finish. | git | **FOR THE USER TO APPROVE** |
| D3 | Prove it landed three ways (a green deploy is not a landing): (i) pin file `deploy/compose/.image.dev.env` names the new tag; (ii) every dev app container reports that same tag; (iii) the served `portal.js` contains `trDl`, and `assets.json` in the sites volume matches the image's. Read-only, on the dev host. | dev server | **FOR THE USER TO APPROVE** (container names from `docker ps` first; dev is `devstack-*`) |
| D4 | Read the installed option on each dev site: it must list **12 options, `Attendance export` last**: `select options from \`tabDocField\` where parent='Alvoraa Photo Access Log' and fieldname='source'` (or `env/bin/python` in the backend container; `bench execute` swallows errors). Say the value read. | dev server | **FOR THE USER TO APPROVE** |
| D5 | One small export on dev by a System Manager who has a company permission (one day, one store). Writes one permanent audit row, expected. Then one by a central HR login: expect the refusal sentence and a `refused: not company-limited` row. | dev | **FOR THE USER TO APPROVE** |
| D6 | **Surbhi tests on dev.** The human cases are in the test report section 8 (phone layout, zoom, Hindi). Hindi needs a native read (G-R4). | dev | hers |
| M1 | Before main: **OPS-29 rehearsal on a copy** (below), the four DTC gates (OPS-31), OPS-27 read again for production's image, and the previous production tag written down with proof it exists (Rollback, below). | | **FOR THE USER TO APPROVE** |
| M2 | Promote `dev` to `main` **as a whole** (no cherry-pick), in the night window, one push, wait. Then the three proofs and the option read on production, **then** tell HR. | git, production | **FOR THE USER TO APPROVE**, in her own words |

Release-note lines from §4 stand: never deploy with `run_migrations: false`; never `docker cp` the files in; never cherry-pick this slice to `main`; do not announce the button until D4 and D5 are read on that site; rollback is previous tag, migrations off.

### Migration dry run on a copy (OPS-29, closes the "dry run" question)

- **For this slice's own change:** proven by the engineer on their own stack: `bench --site test_site migrate` left the `source` field with 12 options, `Attendance export` last. That is the dry run for a one-option Select change, done on a site that already had the DocType. I did not re-run it. **A full `REHEARSAL.md` run for this slice alone is not worth its cost (unchanged from OPS-23).**
- **But `main` is not "this slice on top of dev": it is 159 commits behind `origin/dev`** (proven today: `git rev-list --count origin/main..origin/dev` = 159; `origin/main` is `9b204d94`). Promoting `dev` runs everything in it. The patch lists differ by **one** patch (proven by `git diff --name-only origin/main origin/dev`): `alvoraa_portal/patches/v1_0/joiner_rows_get_a_company_d37.py`. It writes data (fills a company on existing joiner access-log rows), calls `reload_doc` on **the same DocType this slice edits**, and says it is safe to run twice. It is another slice's patch, but it shares our DocType and it will run in the same migrate.
- **Recommend (P2): a `REHEARSAL.md` run on a copy of a production database before the push to `main`**, not for our option but for that patch and the 159 commits, with `COMPOSE_PROJECT_NAME=rehearsal`, a spare site name, and no route in nginx (REHEARSAL.md section 1). After it, read the same `source` option on the rehearsal site: 12 options. Production database copy, disk headroom and who restores it: **not checked**. **FOR THE USER TO APPROVE**, and the first thing to settle is whether she wants the rehearsal at all.
- `deploy` and `.github` differ by nothing between `origin/main` and `origin/dev` (empty `git diff --stat`, proven), so promoting `dev` brings no nginx, compose, Dockerfile or workflow change: **no `nginx -t` gate is needed for this promotion** (lesson 13).

### The formula guard in dev's and production's images (OPS-27)

**Proven:** `attendance_export.py` line `from frappe.utils.csvutils import escape_formula_injection`; every cell passes through `_cell`, which calls it. **Proven:** the function exists in the local `attx` image (Frappe v16.33.1, engineer and test engineer). **Not checked:** dev's image, production's image. I was told not to look and I did not.
**Inferred:** nothing else imports `attendance_export` (grep over `alvoraa_portal` and `hrms`, non-test files, found no other reference). So if the name were missing, only the export call would fail on import (a 500, and the button would show the failed state), not the app. That fails safe. **The dangerous case is a version where the function exists but guards fewer characters.**
**If the read is not done, or the result differs from the local one, this is a release blocker for that environment**, because the guard is the whole protection against a spreadsheet running a staff-supplied cell (an employee name, a branch name) as a command.

Read-only command **FOR THE USER TO APPROVE** (or another session with server access). Container name from `docker ps` first (dev `devstack-*`, production `compose-*`); it reads no data and writes nothing:
`docker exec <backend container> /home/frappe/frappe-bench/env/bin/python -c "import frappe, inspect; from frappe.utils.csvutils import escape_formula_injection as f; print(frappe.__version__); print([f(x) for x in ['=1','+1','-1','@x','\t1','\r1','plain']]); print(inspect.getsource(f))"`
The expected answer is **the same version line and the same list as the local `attx` image gives** (each trigger value comes back with a leading `'`, `plain` unchanged). Run the identical line in `attx-bench` to get the local answer to compare against. **Note:** this prints a function's source, which is code, not data. The path `/home/frappe/frappe-bench/...` is the one in OPS-19; the repo rule says never hardcode a bench path in code, but a read-only command on a known container is fine. I did not run it.

### OPS-8 at DTC scale (OPS-28)

All numbers below are **estimates** built on my own measured points (§3, local bench, PPJ data, Docker Desktop on a Mac, quiet and busy). The slice's own largest run is the tester's 2,117 rows (0.2 s in-process); the largest real read was my 24,259 rows. **No run anywhere used 46,000 rows.**

| Quantity | Arithmetic | Result | Label |
|---|---|---|---|
| Rows | DTC estimate about 500 people x 92 days (the page's own three-month limit) | about **46,000** (363 people today: about 33,400) | estimate (DTC's real count not checked) |
| Read plus CSV, quiet | 2,117 rows in 0.2-0.3 s is 0.10-0.14 ms a row; my 24k read was 0.12-0.16 ms a row, CSV 0.012 ms. 46,000 x 0.13 ms | **about 6 s** (5.5-7.4 s) | inferred |
| Read plus CSV, busy host | measured factor 3.6-5.3 (9-19 s against 2.5-3.6 s). 6 s x 3.6-5.3 | **about 22-32 s** | inferred |
| The client's 15 s limit | `CALL_LIMIT_MS = 15000` (read in `portal.js`). A slow call is not cancelled: `gpFetch` rejects with `kind: "timeout"` and `e.late`, and `trDl` waits on `e.late` (read at `portal.js` ~18,990) | quiet: inside it. Busy: **passes it, the button keeps saying "Preparing" and the file still arrives** | proven by reading the code; **not proven in a browser at that size** |
| The server walls | gunicorn `--timeout 120`, nginx `proxy_read_timeout 120s` (§1, proven). The NFR line is 30 s (`nfr-budget.md`) | quiet: 6 s fine. Busy: 22-32 s is **at or over the 30 s NFR line, far from 120 s** | inferred |
| Memory in the one request | measured 5.3 KB a row ((199 MB - 71 MB) / 24,259). 46,000 x 5.3 KB + 71 MB | **about 315 MB** peak for one export | inferred from a measured slope |
| Memory with company | one user can run 10 in 10 minutes; the stack has 4 processes x 2 threads, no memory limit on any container (§1, proven by grep). Two at once is about 560 MB; eight at once about 2.5 GB | host RAM **not checked** | inferred |
| Response size | measured about 130 bytes a row in the file (2.77 MB / 21,203 rows). 46,000 x 130 B | **about 6 MB**, about 6.2 MB as JSON | inferred |
| Over the wire | nginx has `gzip on`, `gzip_min_length 1024`, and `application/json` in `gzip_types` (read in `nginx.conf`). Repetitive CSV text usually shrinks 5x or more | about **1-1.5 MB**, if the `/api/` route is compressed (I did not test it) | estimate |
| 3G phone | 1 Mbps is about 125 KB a second. 1.2 MB / 125 KB | about **10 s** after the server finishes; 6 MB uncompressed would be about 50 s | estimate |

**Does it hold? My answer: it holds on a quiet host, and it is likely to pass the 15 s client limit and the 30 s NFR line on a busy one, without failing.** Nothing here reaches 120 s. The two things that could surprise: (1) **DTC's punch density.** `team_days` also reads every punch in the range, and PPJ's punches per day may be lower than DTC's (DTC staff punch more times, and held odd days exist). I did not measure punches per row. (2) **The host.** I could not check production's RAM or load, and the 3.6-5.3x factor came from a shared Mac, not the server.

**What must be measured before DTC is allowed to use it (P2, a gate before DTC, not before dev):**
1. On the engineer's own local stack, **seed about 46,000 days** (500 people x 92 days, with 4 punches a day for a share of them) and run `export_team_days_csv` once, twice, then with two exports at once. Say time, peak process memory, reply size, and the `read=<n>ms` in the audit row. The tester's `test_attendance_export_verify` seed is the starting point. **Not done.**
2. After dev, with Surbhi's approval: on dev, one real export of the **widest** period the real data supports (the audit row's `read=` is the number). If dev has much less data than DTC, this proves little; say so.
3. On production, **start small**: DTC's first real use is one branch for one week, then a month, then the full 92 days, reading `read=` in the audit row after each (Check A in §4).
Ceiling, if (1) shows trouble: the 92-day limit is `team_days`'s own; do not raise it, and if a lower number is needed, lower it there (one place). Do **not** add a queue.

### What to watch after deploying (all read-only, FOR THE USER TO APPROVE, none run)

The three checks A, B, C and the failure table in §4 section 6 stand. Today's additions:
- **First day:** do D4 and D5 on each site before anyone is told. After that, Check A and the 200-against-`made` cross-check on day 1, 2, 3, end of week one, first month-end.
- **Error Log:** OPS-24 was built. The title to search is exactly `Attendance export: the audit row could not be written` (and `...a refusal could not be recorded`), message = the exception's name only. Proven: both strings are in `attendance_export.py`. In Desk: Error Log, filter on those titles; or `select creation, error from \`tabError Log\` where method like 'Attendance export:%'` (the title column name in this Frappe is `method`: **inferred, not read**; a typo fails loudly).

### If the audit row starts failing (the export refuses by design)

**What the user sees:** the sentence "The file was not made because the download could not be recorded. Nothing was downloaded." (read in `_write_audit_first`). **What it means:** fail closed; no data left the system. **What leaves a trace:** one Error Log entry per failure (title above), the 200-versus-`made` count (a failed write returns a non-200, so 200s should still equal `made`), and the user's report.
**Likely causes, in order, and the first read for each:**
1. **The `source` option is missing on that site** (migrate did not run, or `run_migrations: false`). Read it with D4. Fix: run migrate on that site by the normal deploy with migrations on. **FOR THE USER TO APPROVE.**
2. **Disk full or the database cannot write.** Lessons 15 and 16: a full disk breaks redis and the database, and `docker ps` says "Up". Read `df -h` on the host and `docker top` on the workers (not `docker ps`). If the disk is full, the export is the least of the problems, and that is the incident to handle first.
3. **A permission or a field change in the DocType by someone else** (a new mandatory field on `Alvoraa Photo Access Log`). Read the Error Log text; the exception name says which.
**Do not** switch the audit write off to "get exports moving": Surbhi's rule (19 Nov 2026) is no export without a record. **Interim for HR:** nothing, they wait; or roll back (below). Anyone refused repeatedly gets the sentence, and the first report is the alarm.

### Rollback

- **Route:** redeploy the previous image tag with migrations **off**: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<previous tag> -f image_package=alvoraa-app -f run_migrations=false` for dev; `--ref main -f environment=production` for production (lesson 14: the workflow file is the one on the ref you name). **FOR THE USER TO APPROVE. Not run.** The input names are the ones in `deploy.yml` lines 26-50 read today (`environment`, `image_tag`, `image_package`, `run_migrations`).
- **Before the release, write the previous tag down and prove it exists in the package you will pull from** (lesson 20): read `deploy/compose/.image.dev.env` (dev) or `.image.env` (production) on the server, `docker inspect` on a running app container, then `gh api user/packages/container/alvoraa-app/versions --paginate --jq '.[].metadata.container.tags[]' | grep <previous tag>`. **Not checked, FOR THE USER TO APPROVE.** I do not know the previous tags.
- **Time:** about 7 minutes (6 min 54 s dev, 7 min 09 s production, lesson 22, read from run logs on 22 September; not re-measured since).
- **Effect:** the old image has no export endpoint and no button. The twelfth `source` option stays in the database and nothing reads it. Audit rows already written stay (wanted). **Never a backup restore** (OPS-22): it would throw away everything HR entered since the deploy.
- **After rollback:** every app container reports the same old tag (lesson 2), nginx restarted (lesson 4; dev and production share one `nginx.conf`, but this slice does not change it).
- **One-way and cannot be undone:** a file already downloaded (accepted risk R1) and the audit rows. Neither is a reason to roll back.
- **Is a roll-forward easier?** If only the button is wrong, no. If only the audit write fails, fix the cause (above) rather than roll back.

### DTC release gates (OPS-31). They block the release **to DTC**, not the build. I run none of them.

| Gate | Who runs it | Read-only check (all FOR THE USER TO APPROVE; none run; none touches data beyond counts and role names) | What a bad answer means |
|---|---|---|---|
| **G-R1** HR User without HR Manager | Surbhi, or whoever holds DTC admin | `select count(distinct hr.parent) from \`tabHas Role\` hr join \`tabUser\` u on u.name = hr.parent where u.enabled = 1 and hr.role = 'HR User' and hr.parent not in (select parent from \`tabHas Role\` where role in ('HR Manager','System Manager'))` (table and column names are Frappe's standard, **inferred, not read this session**). Then, for each one, the User Permissions on Company and Branch and whether their Employee is Active (the spec's G-R1 text). | An account with no Company permission is "central" and gets no button (AC-78). A count of zero means the question is moot. |
| **G-R2** a custom role with `submit` on Attendance Request | Surbhi | In Desk, Role Permissions Manager, doctype Attendance Request, look for any role other than System Manager, HR Manager, HR User with Submit ticked. Or `select parent, role, submit from \`tabCustom DocPerm\` where parent = 'Attendance Request' and submit = 1 and permlevel = 0` (inferred names). **Same on grace and aahr** (spec G-R2). | Such a role already sees everyone on the screen today (R3); the export refuses it (AC-16), but the page needs revisiting first. |
| **G-R9** company User Permissions ever set | Surbhi | The spec's own console form in G-R9 (list of enabled HR logins with empty `permitted_companies()`, and write down the count of HR accounts it is compared against). Use `env/bin/python`, not a piped `bench console` (known trap). Cheap pre-screen: `select count(*) from \`tabUser Permission\` where allow = 'Company'` (fieldnames `user`, `allow`, `for_value` were read on a bench by the spec's author). **Zero rows means nobody at DTC is company-limited, so every HR login is "central" and the button reaches nobody.** | Most HR accounts "central" means the feature does nothing at DTC until company permissions are set: a decision for Surbhi, not a defect. |
| **Left early** (`enable_early_exit_marking`) | Surbhi or the engineer with DTC read access | `select name, enable_early_exit_marking from \`tabShift Type\` order by name` and count how many are 1. (Field is real: read in `hrms/hrms/hr/doctype/shift_type/shift_type.json` today.) | If none is ticked, the "Left early" column reads **No for everyone** at DTC. The honesty line on screen says so, but HR will notice. Decide whether to tick it (a pay-adjacent setting, not an export change) before they use the file. |
| G-R10 employee number blanks and duplicates | Surbhi with DTC payroll | `select count(*) from \`tabEmployee\` where status = 'Active' and (employee_number is null or employee_number = '')` and a `group by employee_number having count(*) > 1`. | Informs the customer paragraph only. Record ID is the safe join. |
| G-R11 six server sentences have Hindi rows | Engineer adds; Surbhi confirms | Grep each of the six English strings listed in the spec's AC-70 in `translations/hi.csv`. **Discharged by the architect on 9 Dec 2026** (spec G-R11 holds the full text); the rows are machine-drafted and still join G-R4's native-reader list. | Missing row means that sentence shows in English to a Hindi reader. Not a safety issue. |

All five run on **DTC's site**. Whether DTC's site and its container name can be reached by the person running them: not checked.

### Capacity, and when it must not run

- No new container, volume, queue, job or dependency. The cost is CPU and memory for seconds per export on the existing 4 x 2 gunicorn stack (§1, §3). Disk: one audit row per export, about one line each; nothing else grows (proven by test: nothing written to disk or Redis).
- **Do not deploy during payroll close or a month-end, or while another slice's deploy is running** (the `Deploy` workflow restarts nginx, which serves production and dev). Night window IST for `main`, as the rule says.
- **On a full disk** nothing here is safe to start. Lesson 16: gate on disk headroom before the image pull. Disk free on dev and production: **not checked.**

### New rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-25 | **Rebase onto `origin/dev` (now `41b9d69b`), read the incoming diff, and re-run the slice's tests and the two new ALV-601/610 neighbours on the merged result before any push.** Steps R1-R3. I read the code diff today: clean, no conflict. | Nothing has been tested on the merge. | A merge nobody ran, on the file this slice edits most (`portal.js`). | **P2. Recommend** | |
| OPS-26 | **Decide the CI position before the push:** push once, wait, and compare **failed-test names** with run `48103866001` (dev's `41b9d69b`). Do not judge by colour. | `dev` CI is red on every recent commit; Build Image and Deploy do not wait for CI; 242 modules never ran here. | A failure this slice causes hides inside an old red. | **P1 (decision). Recommend (a)** | |
| OPS-27 | **Read the formula guard in dev's image before the push to dev, and again in production's before `main`.** Command above. | The guard is the whole protection against a cell being run as a command. Only the local image has been read. | A spreadsheet runs a cell from staff-supplied text. | **P1. Release blocker for that environment until read** | |
| OPS-28 | **Measure at DTC size before DTC uses it:** seed about 46,000 days locally, then one small-to-wide ladder on dev, then DTC one branch for one week first. | My §3 numbers stop at 24,259 rows; punch density at DTC is unmeasured; production RAM is unknown. | A slow or memory-heavy first export on a live tenant. | **P2. Gate before DTC** | |
| OPS-29 | **Rehearse the migrate on a copy before `main`** (`REHEARSAL.md`), for the one other patch (`joiner_rows_get_a_company_d37`) and the 159 commits. Skip it for this slice's own option change. | `main` is 159 commits behind `dev`; one patch writes data and reloads our DocType. | A data patch meeting real data for the first time on production. | **P2. Recommend** | |
| OPS-30 | **If the audit row fails: read the three causes in order** (option missing, disk or database, DocType change). Never turn the audit off. | The export refuses by design, and says so only in a sentence and an Error Log row. | A feature dead for days, or a quiet switch-off of the record. | **P2. Recommend** | |
| OPS-31 | **Run the four DTC gates (G-R1, G-R2, G-R9, Left early), plus G-R10, before DTC is told the button exists.** | They decide who the button reaches and whether "Left early" means anything. | A button that reaches nobody, or a column that reads No for everyone. | **P1 before DTC. Recommend** | |
| OPS-32 | **Correct §4:** a forgotten `modified` bump is a weak trap (migration_hash re-imports a changed DocType). Keep the bump and the installed-option read (D4). | Engineer's proof; avoids a false gate. | A false sense that the push depends on a timestamp. | FYI (P3) | |

### Verdict

**Not yet ready to push.** Ready for **dev** once these four are done, in this order: R1 to R3 (rebase, re-run on the merged result, pre-push checks), OPS-27 for dev's image, and Surbhi's OPS-26 decision. **Not ready for `main`**: it also needs a clean dev test by Surbhi, the D4 and D5 reads, the OPS-29 rehearsal decision, the previous production tag proven in the package, OPS-27 for production's image, and (for DTC only) the four gates and the OPS-28 measurement. **No P0. Three P1s (OPS-26, OPS-27, OPS-31), all closed by reads or a decision, none by code.** I found nothing that needs a code change by the engineer.

### Not checked

Dev and production in every respect (SHA, tag, pin file, installed options, image contents, disk, RAM, Docker log rotation, nginx gzip actually applied to this reply); whether branch protection on `main` requires `Python tests`; which tests make up today's red on `dev`; the previous dev and production tags and that they exist in `alvoraa-app`; Frappe's table and column names used in the gate SQL (standard, not read); the `FAIL:`/`ERROR:` line form in this CI's log; punches per day at DTC; whether `team_days` at 46,000 rows behaves as the straight line says; the four test files and three `docs/` files that came in with `origin/dev`.

### Subtract pass for §5

**Removed:** a `deploy.yml` change to read CI before deploying (it would not take effect on the automatic run anyway, lesson 14, and the real issue is a decision not a workflow); a recommended full rehearsal for this slice's own option; a per-environment alert; a script to compare CI failures (one `gh` pair does it); a hard "modified must be later" gate. **Kept:** the rebase and re-run, the failed-name comparison, the two image reads, the DTC-size measurement and the gate list, because each guards a failure I can name and none is a new moving part.

### Left behind

Nothing in any container, database or server. Local git: `git fetch origin dev` and `origin main` updated remote-tracking refs only (no branch, file or commit changed). A scratch log of CI output at `/private/tmp/claude-501/s/855406635193/scratchpad/ci41.log` (public CI log, no secrets read). No secret read or printed.
