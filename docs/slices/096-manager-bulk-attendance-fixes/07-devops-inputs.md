# 07 DevOps inputs, slice 096 (manager fixes attendance in bulk)

## §1 Brief, first look (2026-12-04)

**Read:** `origin/dev` 4fa61064 (fetched 4 Dec 2026; shared checkout is stale, so I read with `git show`). Files: `held_team.py`, `attendance_correction.py` (`raise_for_report`), `overrides/attendance_request.py`, `held_day.py`, `data_review.py`, `hooks.py`, `deploy/nginx.conf`; slice 086 `05-review.md` and `07-devops-inputs.md`. No live site, bench or server was touched. Nothing below is measured. Labels: **proven** = I read it in code; **inferred** = follows from code; **not checked** = I could not check it.

**Answer first.** No new container, queue, job or volume is needed. **The risk is not load. It is the size of HR's queue, and anything that turns one filing into many rows.** I found no P0 or P1.

### What it adds to run

- **New code only in the existing request path.** 086 added no DocType, setting or job, and this should not either. Proven (086 notes, `held_team.py` header).
- **Endpoints:** one more POST like `send_held`. Rate limit today is 30 sends per hour per user (`held_team.py:149`, proven). The cap is per send, not per row, so 30 x 50 = 1,500 requests per manager per hour is allowed. Inferred. That is far above any real need.
- **DB load per row:** a lock on the day row, one plain duplicate read, an overlap read, one insert, one commit. Per-row cost is flat. Inferred from code. Not timed.
- **Index:** **still true from code that `Attendance Request` has no index on `employee` or `from_date`.** `data_review.py` lists the nine indexes we add and none is on this table (proven by reading). Live schema on dev and production: **not checked.** The 086 review showed it on its own bench (proven then, 24 Nov). It matters more here: the overlap check (`attendance_request.py`, filters on employee and from/to dates) runs on every insert, and 40 people means 40 scans of a table that only grows. Estimate: fine at today's size. Recommend `EXPLAIN` on a copy before choosing; do not add an index on suspicion (`no-over-engineering.md`).
- **Locking:** 086's deadlock fix (plain duplicate read, commit per row, day-row lock) is in the code (proven, `held_team.py:~262`). Any new bulk path must reuse it. A new locking read on this table would bring the deadlock back.

### Rough run cost

Estimate (not measured): zero new infrastructure, so zero new monthly cost. A 40-row send runs inside one web request, one commit per row. 086 targeted about 50 rows per send; the 40-row case is inside that. The nginx request timeout and gunicorn timeout for a 50-row send: **not checked.** Time a 50-row send on a copy; the budget is a whitelisted call p95 under 500 ms, and anything over 2 s should not be one blocking request (`nfr-budget.md`). If 50 rows miss that, the fix is a smaller cap, not a new queue.

### HR's queue if a manager files 40 people x 1 day

- **40 requests, each one HR decision.** Proven: `raise_for_report` makes one Attendance Request per call, in Waiting, and HR decides each (`decide` unchanged). There is no "approve all" today. **Not checked:** whether the HR review screen has a bulk approve.
- Approving one request does real work: `on_submit` runs `punch_fix.apply` and, for a held day, queues one `refresh_slip_job` on the `short` queue per request (`held_day.py:455`, proven for the punch path; the HR-approve path calls the same refresh, inferred). 40 approvals means 40 slip saves, one at a time. A reader outage on a Monday at DTC (442 staff) could mean several managers x 40 = a few hundred in a morning. That is a human-time problem for HR, not a server one. Estimate.
- **Recommend:** the same fix for all 40 should be one reason typed once and one "decide together" for HR. Whether HR needs bulk decide is a product question for the PM. If HR must click 40 times, managers will use the feature and HR will stop reading each reason. That is a control weakness, not only an annoyance.

### Red flags

| ID | Flag | Label | Level | Recommend | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Date ranges multiply rows.** `raise_for_report` accepts `from_date` to `to_date` with no cap on span (proven). 40 people x a 30-day range is one request per person but covers 1,200 person-days; per-day x 40 is 1,200 requests. Either way the cap must be on person-days, not on rows | proven (no span cap) | P2 | Cap person-days per send and refuse longer spans; keep one request per person-day for held-day style fixes, as 086 does | |
| OPS-2 | **One wide request is harder to roll back.** An Attendance Request over many days, once approved, writes many Attendance rows in one submit (stock behaviour; the 087 override skips this only for punch fixes). Cancelling it later undoes all of them | inferred (stock Frappe HR; not read this session) | P2 | Do not use one request spanning many days for "wrong status"; one per day keeps HR's decision and undo per day | |
| OPS-3 | **Payroll timing.** Manager-raised requests with a missing time never block a salary slip (the slip gate only counts HR-filed or cut changes, `punch_fix.py:1176`, proven). So 40 requests waiting with HR on payroll day leave slips going out with those days unpaid or Absent, then arrears later. A "wrong Absent" fix is money | proven (gate), inferred (effect) | P2 | Tell the PM: a visible count of waiting requests per pay period for HR, and a decision on whether waiting manager requests should warn HR before slips are submitted. Not a gate unless Surbhi decides | |
| OPS-4 | **Notification fan-out.** I found no email or bell call in `held_team.py` or `raise_for_report` (proven by reading those two). Whether the stock Attendance Request or a Notification record emails HR per insert: **not checked** (needs the site's Notification list). If it does, 40 inserts = 40 emails; email on production is muted and queued through Brevo | not checked | P3 | Check the dev site's Notification and Email Queue before design; send one summary, never one per row | |
| OPS-5 | **Rate limit counts sends, not rows** (see above). A 1,500-row hour is allowed | proven | P3 | Limit rows per hour, or accept the risk | |
| OPS-6 | **Hung up on the old index gap.** `Attendance Request` has no `employee` or `from_date` index (code) and the overlap read runs per row | proven (code), live schema not checked | P3 | `EXPLAIN` on a dev copy at DTC size before any change | |
| OPS-7 | **Outage case needs one reason, not 40.** Typing a reason 40 times invites copy-paste of wrong text, and 086 already prints the reason on the employee's notice (D-4) | inferred | P3 | UX to design one shared reason with a clear "One of n" line, as 086 does | |

### Priority view

Run cost is nil and the code reuses the 086 path, so this is cheap to run. **Its cost is HR's time and the pay-period risk (OPS-3).** Recommend the PM settle HR's side (bulk decide, or a smaller cap) before design. Sort: Recommend OPS-1, OPS-2, OPS-3; Consider OPS-4 to OPS-7.

### Subtract pass

Removed from my draft: a recommendation to move sends to a background queue (no measured number shows a miss; rejected on rung "configuration: lower the cap"), and a suggested new index (no `EXPLAIN` yet). Nothing left behind: no file, container or setting changed except this document.

### Questions that change the plan

1. **Must know:** does HR have a bulk decide today? Default: assume no, and flag it to the PM.
2. **Should know:** the live `Attendance Request` indexes and the notification list on dev. Needs a read-only check you must ask for.

## §2 Design (2026-12-04)

**Read:** `origin/dev` 4fa61064 via `git show` (`portal.js`, `held_team.py`, `team_days` in `attendance_correction.py`, `deploy/nginx.conf`, `docker-compose.app.yml`), plus `01b-ux-design.md`, the brief and Surbhi's 4 Dec decision. No bench, dev site, server or live config touched. Nothing was timed on a phone. **Not checked:** live nginx (production has TLS blocks not in git) and the real 3G speed.

**Answer first.** No P0 or P1. The page weight is fine. **The one thing to fix is that a bulk send's cap must count person-days, and the 7-day cap must be on the server (the design already says so, AC-3).**

| ID | Item | Finding | Label | Level | Recommend | Decision |
|---|---|---|---|---|---|---|
| OPS-8 | **Page weight** | `portal.js` is 1,429,821 bytes raw, 383,077 gzipped (measured now, `git show` piped to `gzip -9`). The 086 held view (`hdl*`, 356 lines) is 21 KB raw, about 7 KB gzipped, so M1 + M2 should add roughly 15 to 25 KB raw, 5 to 8 KB gzipped, about 1.5 to 2% of the file. On 3G (about 0.4 Mbit/s, estimate) that is about 0.15 s extra on a cold load; zero on a warm one, since `/assets/` is `immutable` 30 days (nginx.conf:225-229, proven). The existing 383 KB file already costs about 7 s cold on 3G, so it is the old problem, not this one. **Do not split the file for 096.** | estimate from measured neighbours; 3G speed not measured | P3 | FYI | |
| OPS-9 | **Does M2 need a new endpoint?** | `team_days` already returns `people` and `rows` for a date span, with `only=` flag filter and `employee=` narrowing (proven). A person-level list can be built in the browser from those rows, or by a small `only`-style option. **Inferred: no new endpoint is needed to read.** The send is one new POST (like `send_held`). **Query count at 50 people x 7 days: not measured.** From code, `team_days` reads people, attendance, and punches with `IN` lists, so the count should not grow with people; the per-row work in the send does (about 5 queries per person: lock, duplicate read, overlap read, insert, commit). Estimate 250 queries, 50 commits. Measure on a dev copy before design sign-off. | inferred; count not measured | P2 | Recommend: measure query count and time on a dev copy at 50 x 7; budget is p95 under 500 ms for a whitelisted call (`nfr-budget.md`) | |
| OPS-10 | **Caching** | Nothing about another person's attendance may be cached across users. `team_days` has no cache decorator in the part I read (proven for that function; other layers not searched). Do not add one. If the screen keeps picked rows, keep them in page memory only, as the design says. No `Cache-Control: public` on `/api/method/` (the only `public, immutable` block is `/assets/`; proven). The send response must carry only counts and sentences, as `send_held` does. | proven in part | P2 | Recommend: a test that the new methods have no `@cache` and no stored result | |
| OPS-11 | **Never public** | Both the read and the send must stay logged-in only (no `allow_guest`). The send must be POST only (`methods=["POST"]`, as `send_held`). Employee names, who is Absent, and the manager's sentence must never go in a URL, a GET parameter, an error-log title or a notice. A refusal for a person outside the team says one fixed sentence and no name (as `send_held` SEC-1). The row count and the 7-day cap are checked on the server, not the screen. | proven for `send_held`; new code not written | P1 if missed | Recommend: copy the `send_held` decorators and refusal exactly | |
| OPS-12 | **Time of a 50-row send** | Gunicorn `--timeout 120`, 4 workers x 2 threads (`docker-compose.app.yml:261-264`, proven). nginx `proxy_read_timeout 120s` (nginx.conf:177, proven in git; **live file not checked**). **Not timed.** Per row: one commit, plus a lock wait. Estimate: 50 rows at 20 to 60 ms is 1 to 3 s. That is inside both 120 s limits, but over the 2 s line where `nfr-budget.md` says not to block. 086 already accepted a 50-row send. A 7-day request is still one row per person, so M2 is not heavier than 086. One send holds one of 8 threads for its length. | inferred; not measured | P2 | Recommend: time a 50-row send on a dev copy. If over 2 s, lower the cap per send (rung: configuration), never add a queue. | |
| OPS-13 | **Rate limit** | `send_held` allows 30 sends per hour per user, and counts sends, not rows (held_team.py:149, proven). So 30 x 50 = 1,500 requests an hour. nginx has no per-route limit for this path (the `kinexus_api` zone is 120 requests a minute per IP; whether it covers `/api/method` here: **not checked**). **Recommend counting rows:** the manager's real need is a few sends a day. A row-based cap (for example 200 rows per hour per user) stops one stolen login from flooding HR with 1,500 requests; counting sends does not. If the shared limiter cannot count rows, the smallest fix is a lower send limit (say 10 per hour). | proven (send counting) | P2 | Recommend row-based, or lower the send limit | |
| OPS-14 | **Cap means person-days** (builds on OPS-1) | 50 people x 7 days = 350 person-days in one POST if each day became a row. The design sends one request per person for the range, so rows stay 50 (the 7-day cap and the 50-person cap together). Keep it that way. Refuse a span over 7 days on the server. | inferred | P2 | Recommend: test a direct call with a span of 8 days and 51 people | |

### Subtract pass
Removed from my draft: a recommendation to split `portal.js` (the added 5 to 8 KB gzipped does not miss the 2.5 s budget; the existing file does, and that is not this slice's job), and a "new endpoint for the person list" (`team_days` already returns what is needed). Nothing changed or left behind: only this document.

**Question that changes the plan:** may I time a 50-row send and count queries on a dev copy, read-only? Default: leave OPS-9 and OPS-12 as estimates.

## §3 Requirements (2026-12-04)

**Read:** `origin/dev` 4fa61064 via `git show`: `held_team.py` (`send_held`, `_undo_row`, `MAX_ROWS = 50`, limit 30 sends/hour, the fault `log_error`) and the head of `raise_for_report` in `attendance_correction.py`. No bench, dev site or server touched. Nothing here was timed. **Items marked "Surbhi decides" are recommendations, not settled.** No P0.

| ID | Requirement (for the BA to trace into stories) | Label | Level | Surbhi decides? |
|---|---|---|---|---|
| OPS-15 | **Rate limit.** One number: **10 sends per hour per user** on the M2 send (down from 086's 30), plus 20 people per send (lowered from 50 by Surbhi, 4 Dec 2026), so at most 200 requests an hour. Reason: a manager needs a few sends a day; 30 x 50 = 1,500 requests is a flood for HR. Counting rows would be tighter but needs a new counter; the existing `_limited` counts sends, so this stays on the cheapest rung. M1 (`raise_for_report`) keeps its current limit. Test: the 11th send in an hour is refused with one fixed sentence. | recommendation | P2 | **Yes** |
| OPS-16 | **Caps on the server, not the screen.** Span over 7 days: refuse, whole row. More than 20 people (cap lowered from 50 by Surbhi, 4 Dec 2026; 086's `send_held` stays at 50): refuse the whole send before any row is filed (as `send_held` does at line 162). Last day before first day: refuse. Rows not a list, or empty: one fixed sentence. Test with a direct call of 8 days and 21 people. | proven pattern; new code unwritten | P1 if missed | No (agreed scope) |
| OPS-17 | **Query budget.** The send does about 5 queries and 1 commit per person (lock, duplicate read, overlap read, insert, commit). Budget (written for 50; cap lowered to 20 by Surbhi, 4 Dec 2026): 50 people in under 300 queries and under 2 s, p95 under 500 ms per person-row is not needed. **Estimate only.** Measure on a dev copy at 50 people x 7 days and write the count and time in the review. If over 2 s, lower the cap (rung: configuration). No queue, no new worker. | estimate; not measured | P2 | No |

**Accepted by Surbhi, 4 Dec 2026 (relayed by the coordinator): the cap stays at 20 and the measured cost for 20 people (2,349 queries, 3.0 s on the test engineer's stack) is accepted. The OPS-17 budget is missed on purpose. No separate bulk filing path.**

| OPS-18 | **Timeouts.** Keep gunicorn 120 s and nginx 120 s (read from git; live nginx not checked). A lock wait or deadlock stops the send, keeps what already went, and says so for the rest (the 086 pattern, same `_undo_row` that falls back to a plain rollback after error 1305). Row order is sorted by person so two sends take locks in the same order. Test: a forced lock timeout leaves earlier rows filed and the rest "not sent". | proven pattern | P2 | No |
| OPS-19 | **Notifications: one summary, never one per row.** **Not checked:** whether the stock Attendance Request insert, a Notification record, or a doc event emails or rings HR per insert. Before build, read the dev site's Notification list and Email Queue for Attendance Request (read-only, needs the user's word). The review must count Email Queue and Notification Log rows after a 50-person send on a dev copy: expect at most 1 for HR (or 0 if none exists today), and none for the 50 employees (no employee confirm, agreed). If per-insert mail exists, suppress it for this path only, or send one summary. Email is muted on production, so a per-row loop would only show once it is switched on. | not checked | P2 | No |
| OPS-20 | **Error Log shape.** One entry per call, only when a fault happened, as `send_held` does. Title fixed: "Bulk attendance fix send: a fault". Message: manager id, rows, sent, not sent, first fault class name. **Never** an employee name or id, a reason, a date list or the optional copy text. Refusals of a person outside the team use `log_refusal` with a fixed code and no name beyond what 086 already logs. Test: provoke a fault and read the entry. | proven pattern | P2 | No |
| OPS-21 | **Monitoring.** No new tool. Use what exists: the Error Log title above, and one weekly read-only count of sends and refusals (the rate-limit sentence is the alarm). Add to the release checks: Error Log has no new "Bulk attendance fix" entries after the first live day; HR's waiting-request count matches what managers sent. | recommendation | P3 | No |
| OPS-22 | **Backup and rollback.** Code-only change, **no migration, no patch, no new field or DocType** as scoped (confirm in the engineer's impact analysis; if a field appears, this changes). Rollback is "redeploy the previous tag with migrations off" (lesson 20); the tag must exist in the package pulled from. Requests already filed stay in Waiting and are decided or cancelled by HR; rolling back code does not delete them, and that is correct. Backup of the new rows is the nightly one; restore not re-proved here. Do not release in a payroll window (OPS-3). | inferred | P2 | No |
| OPS-23 | **Index on `tabAttendance Request`.** Do not add one. No measured miss. Only if OPS-17's dev-copy run shows the overlap read dominating the time, run `EXPLAIN` on it at DTC size and come back with the number. | no measurement | P3 | No |

### Subtract pass
Removed: a per-row counter for the rate limit (10 sends is cheaper and is on the existing limiter), a background queue for sends, and a monitoring dashboard. Nothing changed or left behind except this section.

**Questions:** (1) Surbhi: is 10 sends/hour (max 500 requests) right? Default: yes. (2) May I read the dev site's Notification list and Email Queue, and time a 50-person send on a dev copy, read-only? Default: leave OPS-17 and OPS-19 as unmeasured gates for the review.

---

**Surbhi's decision on OPS-15 (4 Dec 2026):** "OPS-15: 10 sends an hour is fine". The bulk send is limited to 10 sends an hour per user, each of at most 50 people. M1 keeps its current limit.

## §4 Strategy (2026-12-04)

**Read:** `origin/dev` 4fa61064 via `git show` (`punch_fix.py` FIELDS, `after_migrate`, `hooks.py` after_migrate list, `permission_health.py`, `ci.yml`, `build-image.yml`, `scripts/run_dom_tests.js`), plus `00-impact-analysis.md` and `02-functional-spec.md` with Surbhi's decisions. No bench, site, server or dev tenant touched. Labels: **proven** = read in code; **inferred**; **not checked**.

**Answer first.** No P0 or P1. **I disagree with the engineer's lean on Q13 (A). Recommend (B), a ToDo per HR user, for this slice.** I also think the engineer's query-count figure is too low.

| ID | Item | Finding | Level | Recommend | Decision |
|---|---|---|---|---|---|
| OPS-24 | **Install order, image, Compose** | None. No new app, container, volume, queue, env var or pin. Image and Compose files do not change (spec section 6: no field, DocType, patch). Version pinning: nothing new to pin. Proven for the spec; the diff is not written yet. | FYI | Re-check at review that the diff holds no Custom Field and no patch. | |
| OPS-25 | **Q13: disagree with (A). Choose (B)** | **Proven:** the three dispute fields are Custom Fields made by `create_custom_fields(FIELDS)` in `punch_fix.after_migrate` (every deploy and every install), so a `permlevel` key there would be applied to every site (inferred: Frappe's default is update-in-place; core not in repo). That is not the property-setter trap. **The real cost is permissions, not the field.** `permission_health.py` says one Custom DocPerm row freezes a doctype's standard rows, and production `dtc` already holds 5 on Attendance Request (measured 25 Sep, per that file). A level-1 read row for HR roles needs a Custom DocPerm. On a tenant not yet frozen, `add_permission` copies every standard row in first and freezes it, so later hrms permission fixes stop reaching it. Attendance Request is on the watched list as a core doctype. On DTC it adds a row beside hand-made ones (never tidy those). Also: the permlevel hides `alvoraa_disputed_on` from the manager only if every reader goes through the permission layer; `day_sheet` uses `get_all`, which ignores it (proven, `punch_fix.py:860`), so the employee still sees their own words. **(B) has precedent:** slice 089 already put a Custom Field on ToDo. B costs a weaker audit trail (a ToDo can be closed or deleted by its HR owner; an HR user who leaves takes the query with them). Label that **temporary debt**. Mitigate: ToDo has creator, time and `reference_name`, and the bell rings once. The test must call REST `get_list` on ToDo as the filing manager and see zero rows (ToDo permission rules are Frappe core: **not checked**). Fix 087's existing "Not right" leak later as its own small slice, with a permissions decision and a dev dry run. | P2 | Recommend (B) now. (A) only as a separate, planned change. | |
| OPS-26 | **If Surbhi still picks (A): deploy and rollback** | Deploy migrates on every release, so the migrate itself is no new cost. **Rollback is not clean.** Redeploying the old tag with migrations off leaves the permlevel and the Custom DocPerm rows in the database. Inferred: the old code is harmless against them (readers use `get_all`; old FIELDS has no permlevel key). But it stays frozen until someone undoes it by hand. Needs: a dev dry run on a copy of DTC's permissions, `check_permission_freeze` before and after, and a written undo. Custom Field changes also commit inside a test, so the cleanup needs `frappe.db.commit()` (memory note). | P2 | Do not plan it into 096. | |
| OPS-27 | **50-person send time** | **Disagree in part.** The engineer's "5 queries per person, 1 to 3 s, 300-query budget" is the `send_held` pattern. This send runs `raise_for_report` per row, with stock `validate_request_overlap`, `validate_no_attendance_to_create` (holiday lookup per day, up to 7 days), the new paid-day, held-day and monthly-limit reads, the 087 hooks and a realtime publish. **Inferred: well over 5 queries a row, so 300 is likely missed and 2 to 6 s is more honest than 1 to 3 s.** Not measured. It still fits the 120 s gunicorn and nginx limits (read from git; live nginx not checked) and holds one of 8 threads. No queue. Agree with: no queue, per-row commit, cap by configuration. | P2 | Gate stays: measure on a dev copy before push. Judge by seconds and p95, not the 5-per-row figure. If over 2 s, lower the cap of 50 (configuration). The page must say "keep this page open" (it does, AC-7). | |
| OPS-28 | **CI: app integrity** | `check_app_integrity.py` runs in lint (`ci.yml:115`) and again with a bench (`:674`, `BENCH_APPS_PATH`). Nothing in this slice adds a DocType, so it should pass; run it with a bench before commit. | P3 | As stated. | |
| OPS-29 | **CI: DOM test registration** | **Proven trap.** `run_dom_tests.js` fails if a `*_test.js` file on disk is not in its RUN list, **and** fails if the count differs from `EXPECTED_BROWSER_TESTS = 35` (line 181). Every new JS test needs both edits in the same commit, with a reason on the count line. A test not in the list would otherwise not run, silently. | P2 | Add each new test and bump 35 to 35+n together. | |
| OPS-30 | **CI: docs-only skip (ALV-501)** | **Proven by reading, not run.** The `Changes` job skips Python and front-end only if every changed file is under `docs/`, `.claude/` or a root `.md`, **and** the previous commit has a finished green CI run. Otherwise it runs the full suite (the safe default). `build-image.yml` ignores `docs/**` and root `*.md`, so a slice-docs push builds and deploys nothing. So the slice docs commit is handled correctly. **Caution:** a mixed commit (docs plus any code) is a full run; keep notes and code in separate commits so a notes push does not cancel a code run (CLAUDE.md §1). `key-guard` still runs on every push. | P3 | Commit slice notes on their own. | |
| OPS-31 | **Release** | Still gates: OPS-3 (not in a payroll window), OPS-17 and OPS-19 measurements on a dev copy, which need the user's word. Rollback is redeploy of the previous tag with migrations off (lesson 20; tag must exist in the package pulled from: **not checked**). Rows already filed stay Waiting, which is correct. | P2 | Write the exact commands at §5, marked for the user to approve. | |

### Where I agree and disagree with the engineer

- **Disagree:** Q13 (A) as the lean. Recommend (B). Reason: A edits permissions on a core doctype that is already frozen on DTC and would freeze it on others.
- **Disagree in part:** the 1 to 3 s and 300-query figures are probably low.
- **Agree:** no install order, no image or Compose change, no queue, no index, the 50-person timing as a pre-push gate, `check_app_integrity` before commit.

### Subtract pass
Removed from my draft: a proposal to add an alert on slow sends (no number misses yet) and a separate permission-health run for B (B touches no DocPerm). Nothing changed or left behind except this section.

**Question that changes the plan (must know):** (A) or (B) for Q13. Default: (B).

## §5 Release readiness (2026-12-04)

**Verdict: SHIP WITH FIXES.** No P0, no P1. Two things before any push: rebase, and read the filing-window setting on the dev test site. Nothing below was deployed or run on a server. Advice only; every Decision cell is blank for Surbhi.

**Read:** worktree `.claude/worktrees/096-manager-bulk-attendance-fixes`, branch `slice/096-manager-bulk-attendance-fixes`, tip `4709b53c`, merge-base `2e7169c3`. `origin/dev` is `7de7dcba` and `origin/main` is `d2ebb83b` (both fetched 4 Dec). Files: `deploy.yml`, `build-image.yml`, `refresh_bench_files.sh`, `run_dom_tests.js`, 03, 04, 02 OPS trace. Stack touched: none. `alv096-bench/-db/-redis` were already Exited when I looked (bench Exited 137, which is out of memory, not mine); I did not start them. `hrlocal-bench` not used. `gh` here returns 401, so I could not read the package or Deploy runs.

### Proven (I ran or read it)
- **Rebase needed.** `origin/dev` has one commit this branch lacks: `7de7dcba`, touching only `.claude/agents/portal-video-maker.md` and `CLAUDE.md`. No overlap. `git fetch origin dev && git rebase origin/dev`, then say the incoming commit out loud (CLAUDE.md §1).
- **No migration, patch, DocType, field or hooks change.** `git diff 2e7169c3 HEAD --name-only` outside `docs/`: 12 files, all `.py`, `.js`, `.css` or test files plus `scripts/run_dom_tests.js`. No `patches.txt`, no `hooks.py`, no `.json`, no `Dockerfile`, no `deploy/`, no `.github/`. So **migrate is not needed**. Deploy migrates by default (`run_migrations` defaults true), which is harmless here; `after_migrate` code is unchanged.
- **Caps in code:** `BULK_MAX_ROWS = 20` (`held_team.py:34`); `send_bulk` limit 10 an hour (`:381`); `send_held` stays 30 an hour and 50 rows (`:153`). Error Log title `"Bulk attendance fix send: a fault"` (`:302`).
- **Page weight, measured now:** `portal.js` 1,430,990 to 1,457,083 bytes raw (+26,093, a little over the 25 KB line) and 383,412 to 389,911 gzipped (+6,499, under 8 KB).
- **CI gate:** RUN list holds 37 entries, 37 `*_test.js` files are on disk, `SKIP` is empty, `EXPECTED_BROWSER_TESTS = 37`. They match. Test engineer ran the DOM runner at 37 run, 0 failed (their report). `check_app_integrity.py`: builder ran OK on 1,090 checks. I did not re-run either.
- **Docs-only commits do not build.** `build-image.yml` ignores `docs/**` and `.claude/**`. So `7de7dcba` alone built nothing. The code push will build.
- **Earlier DevOps gates:** OPS-15, 16, 20, 22 to 24, 29 are met in code or tests. **OPS-17 (300 queries, 2 s) is missed, and Surbhi accepted that on 4 Dec: not re-opened.** Measured: 20 people x 7 days = 2,349 queries, 3.02 s (test engineer's stack). Fits gunicorn and nginx 120 s and the page's shared 15 s.

### Inferred (follows from code, not run)
- **Asset trap.** The new JS and CSS are plain files served by path under `/assets/alvoraa_portal/`. nginx marks `/assets/` immutable for 30 days (OPS-8), so the only cache-buster is `?v=` = mtime of `assets.json`. `refresh_bench_files.sh` copies `assets.json` last with `cp -p`, so the stamp becomes the image's build time and should move on every deploy. That is why the "three ways" check below is mandatory. Per the memory, `assets.json` does not list these three files, so a changed `?v=` proves the cache key moved, not that the file landed. Compare bytes too.
- **Old browser, new server is safe:** old JS only calls endpoints that still exist; the new range rules only refuse more. A browser stuck on old JS just does not see the new screens.
- **Rollback caveat.** The "One of N sent together." line is stored as text with the request (`attendance_correction.py:1177`) and cut for the employee only by new code (`_without_batch_line`). After a rollback, an employee could see that line on requests already filed by 096. Low harm, but real. P3.

### Not checked
- Live package: does the previous dev tag and `prod-d2ebb83` exist in `alvoraa-app`? (`gh` 401.) The tag now on dev: read it from `.image.dev.env` before deploying.
- Live nginx and any dev tenant: nothing probed.
- **Filing window on dev.** The manager window is a site setting (`alvoraa_manager_filing_window_days`, `attendance_correction.py:1536`); the test engineer's report says it defaulted small. PPJ's held and absent data is from Nov. **Inference: a manager send for those days may be refused, so a dev test needs either a recent Absent day or a window change, which is a dev-stage config action needing Surbhi's word.** Value on dev: not checked.
- Phone browser, two real simultaneous sends, mail with a real mail setup, the 11 new sentences read by a human.
- **Migration dry run: skipped on purpose.** There is nothing for migrate to apply (above), the stack is stopped, and Docker has 7.75 GB. A dry run would only prove that unchanged migrate code still runs. Say so if you want it anyway.

### Rollout (each step only on Surbhi's word)
1. **Local.** Done to the test report's Pass. Rebase onto `origin/dev`, re-run `check_app_integrity.py` and the DOM runner once after the rebase. Slice docs go in their own commit (OPS-30).
2. **Dev, on her word:** `git push origin slice/096-manager-bulk-attendance-fixes:dev` (or ff-merge to local `dev` first, as §1 says). One push, no revisions in the next hour (§1: pushes cancel running builds). Wait for CI green and build green, not merely finished.
3. **Main, on her word, night IST only.** Not in a payroll window (OPS-3, OPS-22). HR's waiting count (AC-121) is the only guard; nothing blocks payroll. Surbhi picks the night.

### Deploy commands: FOR SURBHI TO APPROVE. I have run none of them.
- **Dev, automatic:** the push above triggers build then Deploy. Remember it runs `main`'s copy of `deploy.yml` (lesson 14); this slice does not change the workflow, so that is fine.
- **Dev, by hand if the automatic run fails:** `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<7-char sha of the pushed tip> -f image_package=alvoraa-app -f run_migrations=false` (migrations off is enough; none to run, and it saves nothing but risk).
- **Production:** only the merge to `main` by Surbhi; the automatic Deploy gives tag `prod-<7 chars>`. No hand copy, no `docker cp`, no `bench build`, no `clear-cache`, no nginx reload: this slice needs none.

### Checks after the dev deploy (prove it landed three ways)
1. **Pin file:** `.image.dev.env` holds the new `dev-<sha>`. 2. **Containers:** every app container in the dev stack reports that same tag (backend, workers, scheduler); `docker top` on the workers, not `docker ps` alone (lessons 2, 15). 3. **The file itself:** `md5sum` of `portal.js` in the sites volume equals the one in the image; it contains `send_bulk`/`bkSend`; the volume's `assets.json` date equals the image's. Then `curl -s https://ppj.dev.alvoraa.co/hrms-employee | grep -oE 'portal\.js\?v=[0-9.]+'` before and after: **the number must change**. If it did not, browsers keep the old JS: stop and tell Surbhi.
4. **Behaviour, on `ppj.dev.alvoraa.co` as Vikram Yadav (PPJ-0049)**, not `dev.alvoraa.co`, which has no data after Aug (memory `dev-attendance-tests-use-ppj`). Open Whole team, pick a recent Absent day, send for one or two people, then as HR check the request is Waiting and the "One of N" line is hidden from the employee. Cancel the test requests after. Choose the day first (filing window, above). This changes dev data: dev-stage, on her word.
5. Smoke: `/api/method/ping` 200; nothing on the deploy log about nginx.

### Rollback
Redeploy the previous tag with migrations off: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<previous dev tag> -f image_package=alvoraa-app -f run_migrations=false` (production: `environment=production`, `prod-d2ebb83`). **Whether those tags exist in `alvoraa-app`: not checked; check before the push, not after.** No schema to undo. Requests already filed stay Waiting for HR to decide or cancel; private To Dos stay and are ignored by old code; see the batch-line caveat above. **Measured time (lesson 22): about 7 min on dev (6 min 54 s) and 7 min 09 s on production, from the 22 Sep logs**; not re-measured.

### Monitoring (no new tool)
- **Error Log:** any entry titled "Bulk attendance fix send: a fault" after day one. Zero is expected.
- **Rate-limit refusals:** the sentence "Too many sends. Please wait a while." For read-only counts use the web log or Error Log; a manager hitting 10 an hour in real use means the cap is wrong, not an attack. Not checked where Frappe records it.
- **ToDo volume:** the private questions are ToDos with no reference, so count by the HR bell, Notification Log subject "sent HR a query about a request filed by". A burst means managers or employees are arguing; it is an HR signal, not a server one.
- **Waiting Attendance Requests** per pay period (AC-121 count) should match what managers say they sent.

### Q9 (not approved, not run): what each read-only check would prove
| Check | Would prove | Worth it? |
|---|---|---|
| Notification list for Attendance Request on dev | Whether a real site rule mails or rings HR per insert (OPS-19). Test engineer proved 0 Email Queue, 0 Notification Log, 0 ToDo on a clean site only | **Recommend**, it is the one unknown with a real downside once mail is on |
| Email Queue count before/after one dev send | Same, from the outcome side | Recommend, cheap |
| Time of a 20-person send on a dev copy | Real server speed vs 3.02 s on a laptop; whether 15 s is far | Consider. Cost already accepted, so only the margin to 15 s |
| `EXPLAIN` of the overlap read at DTC size | Whether the missing `Attendance Request` index matters (OPS-23) | FYI; no number misses |

### Subtract pass
Removed: a migration dry run (nothing to apply), a recommendation to alert on rate-limit refusals, and re-opening OPS-17. Added nothing. Left behind: nothing; only this section changed.

| ID | Item | Level | Recommend | Decision |
|---|---|---|---|---|
| OPS-32 | Rebase on `origin/dev` `7de7dcba` before pushing | P2 | Recommend | |
| OPS-33 | Check the filing-window value on ppj.dev before choosing the test day | P2 | Recommend | |
| OPS-34 | Confirm previous dev tag and `prod-d2ebb83` exist in `alvoraa-app` before pushing | P2 | Recommend | |
| OPS-35 | After deploy, prove `?v=` moved and `portal.js` bytes match | P2 | Recommend | |
| OPS-36 | Q9 notification and Email Queue read on dev | P3 | Recommend | |
| OPS-37 | Rollback shows the "One of N" line to employees on filed rows | P3 | FYI | |
