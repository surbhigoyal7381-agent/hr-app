# 07 - DevOps inputs, slice 099 approvals page

Read: worktree `.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`, origin/dev 3a2fb816. Nothing run on a bench, dev or production. Labels: **Proven** (read in code) / **Inferred** / **Not checked**.

## §1 Brief - 6 Dec 2026

**Red flag first: an approvals Inbox and a nav badge already exist.** Proven: `inbox_api.get_inbox` and `get_nav_counts` (alvoraa_portal/inbox_api.py) already list leave, expense, goal updates, attendance fixes, shift requests and policies, with the bell count, built in slices 034 and 042. portal.js calls them at ~8125, 8308, 8691 and 8813. The new page may be a re-route of this Inbox, not new code.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Reuse `get_nav_counts` / `get_inbox`. Add held days (`held_team.held_days`, 4 queries) as a part only if missing. No new count endpoint. | Proven: one filter serves both count and list (inbox_api docstring). A second badge query is the exact way the number stops matching the list. | A second code path; badge and list disagree | Recommend (P2) | |
| OPS-2 | Stay on one call per page load. No timer, no polling. | Proven: portal.js ~8680 says a 60 s refresh over 441 DTC handsets is ~15 calls/s. Refresh is on navigation. | Constant background load | Recommend (P2) | |
| OPS-3 | Measure `get_nav_counts` for an HR user on a copy of DTC data before approving a count that runs on every load. | Proven: the 18 Sep "11-16 s" cost was the old goals walk, one employee at a time; Wave 0d added a cheap `get_pending_approvals_count`, and 042 replaced both for the portal. **Not checked:** the current timing. Inferred risk: `_part_attendance_fixes` loads the whole queue (`limit_page_length=0`) and checks approver permission per row, so cost grows with queue size, not capped like the screen. | A slow badge on every page for HR; NFR 2.5 s budget missed | Recommend (P2) | |
| OPS-4 | Gate the page and the nav entry on the server (`_may_review` / role), not only by hiding the link. | Proven: attendance review rights are a submit permission, not a role. "HR and Manager only" must match that, or a Shift Supervisor with the permission is locked out. | Wrong people in or out | Recommend (P2, with security) | |
| OPS-5 | If a count is ever cached: key by user, short TTL (<=60 s), clear on request save/submit/cancel. Recommend **no cache** for now. | Proven: the Inbox deliberately does not cache (inbox_api ~242). Not measured as slow, so a cache is suspicion. | Stale badge after someone acts | Consider | |
| OPS-6 | Release step: after deploy, compare `sites/assets/assets.json` in the sites volume with the image, then reload the page. | Proven: the page's `?v=` is `get_build_version()` from assets.json (www/hrms_employee.py:29), and deploys do not refresh the volume's assets. A green deploy can serve old portal.js. | Page route exists on server, link missing in browser | Recommend (P1 at release) | |

**What it adds to run:** no new container, queue, volume or dependency. New whitelisted calls: none if OPS-1 holds, at most one for held days. Run cost: estimate near zero; the only cost is the count query on each load.

**Scale (inferred, not measured):** DTC ~440 employees. Held days are bounded by 2,000 rows and 4 queries. Multi-company HR: counts use `permitted_companies()` filters; the risk is the unbounded attendance queue, see OPS-3.

**Priority:** low effort if it is a route plus a nav change; it should wait for OPS-3's measurement, not for new build.

**Question for Surbhi (default shown):** Is the existing Inbox page not what she means, or is it hard to find? Default: treat 099 as "make the Inbox findable for HR and managers, and add held days", not a new page.

Subtract pass: removed a cache design, a new count endpoint and a polling option. Left behind: nothing; no commands run.

## §2 Design - 6 Dec 2026

Read: same worktree and origin/dev 3a2fb816; `01-product-brief.md` (with Surbhi's four gate decisions), `01b-ux-design.md`, `portal.js`, `inbox_api.py`, `deploy/nginx.conf`. Prototype-v1.html only sized (25 KB), not run. Nothing run on a bench, dev or production. Labels: **Proven** (read or measured here) / **Inferred** / **Not checked**.

**No blocker. Three things to settle before the spec: the cap, the double queue read, and the count timing (OPS-3, still unmeasured).**

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-7 | **No lazy loading, no new JS or CSS file.** Build the page inside `portal.js` / existing css. | Proven: portal.js is 1,474,969 bytes raw, 396,288 gzipped (measured today with `gzip -c`); nginx has gzip on (nginx.conf ~101). The page is loaded on every route already. The cards are moved code, so net growth is small (inferred: a few KB, the group drawing only). A split file would add a request and a new cache key. The real 3G cost is the existing ~396 KB, not this slice. Not checked: transfer time on a real phone, and whether the service worker precaches it. | A new file to version and break | Recommend (P3) | |
| OPS-8 | **Calls on open: 3 in total, and only 2 are new work.** (1) `get_nav_counts` already runs at start-up for the badge (`ntBellBoot`, once). (2) `get_inbox` for the groups. (3) the attendance `to_review` call for the cards (`acReviewQueue` asks `limit: 100`). Do not add a fourth. Recommend the page does not call `get_nav_counts` again on open; it can repaint the badge from what `get_inbox` returns. | Proven: the three calls exist today. Inferred: `get_inbox` and `to_review` each walk the same attendance queue, so the server does that work twice per open, plus once in the badge call. Whether `get_inbox` returns counts the badge can use: **not checked**; the spec writer should read the response. Merging (2) and (3) is possible but changes the moved cards' code; not recommended now (rule C1 to C9 must not move). | Slow open for HR with a large queue; a badge and list that disagree | Recommend (P2) | |
| OPS-9 | **Badge on every page load: keep the one existing call, measure it, and cap the count at "99+" or "20+" only if it misses budget.** Measure `get_nav_counts` as an HR user on a copy of DTC data (`REHEARSAL.md` style) and quote the milliseconds. Target: well inside the 2.5 s page budget (`nfr-budget.md`), because it runs after paint, not before. | Proven: this is OPS-3 from §1; it loads the whole attendance queue and checks approver permission per row (inbox_api `_part_attendance_fixes` docstring: "the count is not capped"). The page adds no new load-time count; it reuses the bell's. Not measured. | A slow badge on every page for HR | Recommend (P2, gate on the measurement) | |
| OPS-10 | **Cap each group at 5 rows with "See all N" (reuse `NF_CAP = 5`, portal.js 8801), and cap the attendance cards.** Give the spec a number for the cards, e.g. first 10 with "See all N". | Proven: the Notifications page already caps groups at 5 because 100 uncapped rows measured 6,744 px tall (comment at 8801). Proven: `to_review` is asked for 100 cards, each a full card with a reason box; on a 360 px phone that is the same long page. Cap value is a **proposal, not measured**. A DTC-size HR queue of hundreds would render a very tall DOM. The server count stays uncapped so the badge matches. | A very tall page on a cheap phone; slow scroll | Recommend (P2) | |
| OPS-11 | **No cache, no timer** (confirms OPS-2, OPS-5 and the brief). Page refreshes on navigation and after each decision (it redraws). Do not set `Cache-Control` on the two calls. | Proven: Inbox deliberately does not cache; a decision must clear the badge at once (design "after the last decision"). | Stale badge after a decision | Recommend (P3) | |
| OPS-12 | **Privacy of the route.** (a) The server refuses employees on the data calls; hiding the item is not the gate. (b) The address stays `#approvals` only: no employee id, request name, date or reason in the hash, the query string or `history`. (c) A typed `#approvals` by an employee opens Home (the router already does this for unknown addresses, portal.js ~4818; **the check for a known-but-forbidden panel is not checked**). (d) Cards render the same fields as Attendance does today; no extra field. (e) Do not log reasons or names in browser console or server logs. | Proven: portal routes by `window.location.hash` and a hashchange listener (4779 to 4857). Inferred: a hash is never sent to the server but does land in browser history and in screenshots shared in chat. | Colleagues' absence reasons leak | Recommend (P1, with security; test must be a must-pass) | |
| OPS-13 | **Release: `?v=` stamp.** After deploy compare `sites/assets/assets.json` in the sites volume with the image, then hard-reload; the nav item appearing is not proof. Three-way proof as in `deploy-pipeline-traps.md` (pin file, container, file). | Proven (from §1): `?v=` comes from `get_build_version()` over assets.json; the volume hides the image's assets. This slice is JS and template only, so a stale volume means the server gate exists but the menu item does not, or the reverse. | Half-landed release | Recommend (P1 at release) | |
| OPS-14 | **Server side route first.** Ship the server gate and the page together, never the nav item alone. `frame.html` and `drawers.html` are templates (re-read on deploy); portal.js is the asset. A mix of old JS and new template is possible for minutes after deploy. | Inferred. | A visible dead link | Consider (P3) | |

**Run cost:** no new container, queue, volume or dependency; estimate near zero. **Capacity:** one extra `get_inbox` plus `to_review` per Approvals open; for DTC this is one HR user, so negligible (assumption, as in the brief).

**Not checked:** real 3G timing; the service worker; the actual cost of `get_nav_counts` on DTC data; whether `get_inbox` already returns counts.

Subtract pass: removed a lazy-load design, a separate CSS file, a count cache, and merging the two queue calls. Left behind: nothing; read-only commands only (`gzip -c`, `grep`, `sed -n`).

## §3 Requirements - 6 Dec 2026

Read: worktree `.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`, origin/dev 3a2fb816; §1, §2, brief, `01b-ux-design.md` (incl. "Design agreed"), `inbox_api.py`, `hr_api.py`, `deploy/nginx.conf`, `test_inbox_parts_042.py`. Nothing run on a bench, dev or production. Labels: **Proven** (read in code) / **Inferred** / **Not checked**. OPS-1 to OPS-14 stand; numbering continues. No row is a decision until the Decision column is filled.

**No blocker. One real cost is new: "balance after" (OPS-15). It can break the existing 25-query budget, and the page's 5-row cap is what saves it.**

| ID | Requirement for the spec | Why / evidence | Cost of ignoring | Level | Needs Surbhi? | Decision |
|---|---|---|---|---|---|---|
| OPS-15 | **Balance after: compute only for the leave rows being drawn, once per row, never for the whole queue.** Add `balance_after` to the leave row in `_part_leave_approvals.rows_fn` and to the leave entry in `ROW_KEYS` (inbox_api ~line 118). Value: balance of that type on the start date, minus `total_days`. Unlimited types (leave without pay, `is_lwp`) return `None`, and the page shows no balance. | Proven: `rows()` cuts every row to the `ROW_KEYS` list, so a field not added there is silently dropped. Proven: `_leave_contexts` was made one query per page because a per-row query broke the 25-query budget (`TestTheQueryCountIsBounded`, BUDGET = 25); the leave part's cap today is 50 (`LIST_CAP`). Proven: `hr_api._ledger_leave_balances(employee, date_)` exists and reads Frappe HR's lower functions, but it walks every leave type for one employee and says every caller must check who may see the employee first (an inbox row already passed that check). Inferred: each row costs several queries, so 50 rows would be several hundred. Not measured. | Page opens slowly for a manager with many leaves; the 25-query test fails | Recommend (P2) | No (spec detail); the cap in OPS-16 is hers | |
| OPS-16 | **Cap the leave group at 5 rows with "See all N", and compute the balance only for the rows sent.** Reuse `NF_CAP = 5` (portal.js ~8801); pass the cap as the part's `limit`, not a browser-side cut. "See all" must be a second call that asks for more, or a state the first call already filled; the spec must choose. Same cap idea for other groups; attendance cards stay OPS-10 (first 10). | Proven: `get_inbox` already takes `p.cap` per part and says "Showing the first N of M". Inferred: the balance cost is then 5 x a small constant per group, not 50 x. | Either a slow page or a balance missing on rows past the cap | Recommend (P2) | **Yes**: she decides the number (5 or 10). Default 5 | |
| OPS-17 | **Query-count test for the balance.** Extend the existing budget test: 5 leave rows with balance must stay inside the budget, or the spec states a new budget in writing. Add a measurement on a DTC-sized copy: milliseconds for `get_inbox` as HR with 5, then 50 waiting leaves. | Proven: the test file says it is not the 1,000-employee measurement and that fixture does not exist. Not measured. | A budget silently relaxed | Recommend (P2, gate before dev) | No | |
| OPS-18 | **Batch where it is free: one employee with several waiting leaves is looked up once per (employee, type).** Do not build a new bulk balance query. | Inferred: a repeat person is common at month end. A hand-written bulk query would copy Frappe HR's rules and drift (the 035 incident: 97 people shown days they did not have, per the docstring). | Wrong balances, or a new engine to maintain | Recommend (P3) | No | |
| OPS-19 | **Gate before release: measure `get_nav_counts` (OPS-3 / OPS-9) as an HR user on a copy of DTC data and write the milliseconds in `07`.** If it misses the budget, the fix is the "20+" cap on the attendance count, not a cache. | Proven: counts are uncapped and the attendance part loads the whole queue (`limit_page_length=0`, `_part_attendance_fixes`). Not measured; the figure is still unknown. | A slow badge on every page for HR | Recommend (P1: do not call the release ready without it) | **Yes, only if the fallback "20+" is needed** (it changes the number shown) | |
| OPS-20 | **No polling, no timer, no cache, no new `Cache-Control`.** Page refreshes on navigation and after each decision (it redraws from the response, not a new count call). | Proven (§1, §2): the Inbox deliberately does not cache. | Stale badge, constant load | Recommend (P3) | No (already her decision: brief gate 1) | |
| OPS-21 | **Route rule.** `#approvals` carries nothing else in the hash. The server refuses employees on `get_inbox` and the attendance review call (not the link only). A typed `#approvals` by an employee opens Home. Test: an employee login gets a refusal from both calls and no data. | Proven: the portal routes by `window.location.hash` (§2). Not checked: what the router does for a known-but-forbidden panel; the spec must test it. | Colleagues' reasons leak | Recommend (P1, with security; must-pass) | No (her decision 3: employees never see it) | |
| OPS-22 | **Decide endpoints: add no new rate limit.** `action_leave` has no `rate_limit` (Proven: none in `hr_api.py`); `decide_expense` is POST-only (Proven, line 2590). Both already refuse the raiser and wrong scope on the server. nginx `kinexus_api` is 120 requests a minute with burst 30 per address; **not checked** which routes it covers, or whether DTC's office shares one address. An inline decide is one call per tap, so a person cannot reach 120 by hand. | Proven for the code, not checked for nginx. A new limit is a new thing that breaks at month end. | A limit that blocks a busy HR day | Consider (P3) | No | |
| OPS-23 | **Inline decide must reuse `action_leave` and `decide_expense` as they are.** No new endpoint, no changed argument. The word for a leave decline is `reject`, for an expense `decline`. A decline sends a reason of 1 to 140 characters (leave). | Proven (design doc, hr_api 1077). A second code path is the only way this slice adds a new write route. | Two sets of decision rules | Recommend (P2) | No | |
| OPS-24 | **Monitoring: watch Frappe's Error Log for 7 days after release.** Look for titles containing `inbox`, `get_inbox`, `action_leave`, `decide_expense`, `approvals`. Also check `Scheduled Job Log` and the Email Queue are not growing because of a loop. Add one Error Log write if the balance fails for a row: title `inbox: balance after failed`, row id only, no name, no reason, no days. A failed balance shows no balance, never blocks the row or the buttons. | Proven: the repo writes failures to Error Log (hr_api 1762, 1837). **Proven: `security.log` is empty on production (ALV-391), so do not rely on it.** Exact titles are a proposal, not read from running code. | A balance fails quietly; or the whole list fails because one row did | Recommend (P2) | No | |
| OPS-25 | **Asset stamp check (repeat of OPS-6, OPS-13).** After deploy: compare `assets.json` in the sites volume with the image, then hard-reload; prove it three ways (pin file, container, file). Say the stack: `compose-*` is production, `devstack-*` is dev. | Proven (§1): `?v=` comes from `get_build_version()`; the volume hides the image's assets. | Server sends `balance_after`, old JS ignores it (or the reverse): a half-landed release | Recommend (P1 at release) | No | |
| OPS-26 | **Release order: server and page together, in one deploy.** The server change is harmless to old JS (an extra key). The reverse is not: new JS reading a missing `balance_after` must show no balance, not "NaN" or "undefined". The spec must test that. | Inferred. Templates re-read on deploy; the portal.js asset may lag for minutes (OPS-14). | A visible dead link or a broken row | Recommend (P2) | No | |
| OPS-27 | **Rollback: redeploy the previous tag with migrations off. This slice has no migration, no patch, no new field in the database.** Before release, confirm that tag exists in the package production pulls (`alvoraa-app`). Measure the rollback time; the wait loop is known to run about 7 minutes (lesson 22). Nothing written by this slice needs undoing: decisions made on the page are ordinary leave and expense decisions. | Proven: no DocType or patch is needed (§1). **Not checked:** the previous tag in the package; the exact rollback time for this release. | No way back | Recommend (P1) | No | |

**Run cost:** still no new container, queue, volume or dependency; estimate near zero. The only added work is up to 5 balance lookups per Approvals open (inferred, not measured).

**Waiting for Surbhi's decision (two):** **OPS-16**, the "See all" number (default 5 leaves; attendance cards 10), and **OPS-19** only if the measurement forces a "20+" badge cap. Every other row is a requirement for the spec, with no decision needed from her.

**Not checked:** the milliseconds of `get_nav_counts`, `get_inbox` with balances, and the DTC queue size; nginx `kinexus_api` coverage; the router's behaviour for a forbidden panel; the previous production tag.

Subtract pass: removed a new rate limit, a bulk balance query, a balance cache and a "load more" endpoint (OPS-16 asks the spec to choose the smallest). Left behind: nothing; read-only commands only; this file is the only change.

**OPS-16 decided (Surbhi, 6 Dec 2026):** "5 leaves and 10 attendance is fine" — each group shows at most 5 rows (leave and the other kinds), attendance fixes at most 10, then "See all N". OPS-19 ("20+" badge cap) stays conditional on the get_nav_counts measurement.

## §4 Strategy - 6 Dec 2026

Read: worktree `.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`, HEAD 3a36d13a on origin/dev a9be6d8f. Files: `00-impact-analysis.md`, spec sections 20 and 22 and the answers, `01c`, my §1-§3, `nfr-budget.md`, `change-process.md`, `.github/workflows/deploy.yml` and `ci.yml`, `REHEARSAL.md` (headings), `ess_parts.py`, `shift_request.py`, `test_inbox_parts_042.py` (BUDGET line). Labels: **Proven** (read here) / **Inferred** / **Not checked**. Nothing run on a bench, dev or production. No timing taken today. OPS-1 to OPS-27 stand; numbering continues.

**Bad news first.**
1. **"Flat" is true only for a fixed cap, and the cap on "See all" is 50.** The engineer's 40-60 extra statements is for 5 balance lookups (inferred, 8-12 each). On "See all" it is up to 50 lookups, so **inferred 400-600 statements** in one request. That is not measured, and it may miss the 500 ms call budget. See OPS-30.
2. **The Shift Assignment side effect has no test on a day that already has punches.** Frappe creates the assignment from `from_date`, and `from_date == today` is allowed (Proven: `shift_request.py:65-76`; spec 22, 01c-Q6). Whether today's earlier punches are re-judged is **not checked**. See OPS-33.
3. **A normal push to `main` always migrates.** Proven: `deploy.yml` sets `migrate=true` for every branch-triggered run (line ~159), which turns maintenance mode on, runs `bench --site all migrate`, then `clear-cache`. So this slice has no migration of its own, but production still sees a maintenance window. Time it; do not say "no downtime".

### Answers to the questions asked

| Question | Answer |
|---|---|
| Is a migrate needed? | **No content for it.** Inferred from the engineer's plan (no DocType JSON, no patch, no field, `patches.txt` unchanged). Proven only after the diff check: `git diff origin/dev -- '*.json' '*/patches.txt'` must be empty. The pipeline migrates anyway (above). |
| Install order | One image, one deploy. Server and page ship together (OPS-26). Within the code, the engineer's A-to-F order is right. Nothing to install in a sequence on the server. |
| Image / Compose | **None.** No new container, volume, dependency or worker. A new file `parts/approvals.html` goes inside the image. `deploy/compose/*.yml`, `Dockerfile` and `deploy/nginx.conf` should show no diff. If `nginx.conf` shows a diff, stop: one nginx serves production and dev (lesson 13), and `scripts/check_nginx_parses.sh` becomes mandatory. |
| Version pin | No new app or package. `scripts/check_version_pins.py` must stay green and untouched. Deploy by the image tag `dev-<sha>` then `prod-<sha>`, never a moving tag. |

### Assets and cache-busting

Proven: `get_build_version()` (from `assets.json` in the sites volume) is both the `?v=` of `portal.js` / `panels.css` and part of the `ess_part` cache key (`ess_parts.py`: key `ess_part:<build version>:<name>`, kept 24 h). Proven: the deploy now calls `scripts/refresh_bench_files.sh` to copy the image's assets into the volume (`deploy.yml` ~line 500, since 23 Sep 2026), and runs `clear-cache` after migrate. So the old "deploys never refresh assets" trap is mostly closed. **Mostly**: I have not run it, and a rollback with `run_migrations=false` skips `clear-cache`. Two parts are *edited*, not new (`parts/drawers.html`, `parts/policies.html`, plus `frame.html`), so they can be served from the 24 h cache under an unchanged key if `assets.json` did not move. A new part (`approvals.html`) has a new key and is safe.

### Gates, performance, shift side effect, rollback

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-28 | **Prove the landing three ways, on the right stack.** (1) pin file for that stack (`.image.dev.env` for dev; production's `.image.env`), (2) `docker exec` on every app container shows the same tag, (3) the file: `assets.json` in the sites volume equals the image's, and fetching the portal page returns the Approvals nav item and `/assets/.../portal.js?v=<new>` contains the new `ap*` code. Name `devstack-*` or `compose-*` in every line. Also fetch the page as the page does and grep for the nav item, because edited parts can be cached. | Proven: the volume and the cache key trap above. A green run of an old tag proves nothing. | Server gate live, menu item missing (or reverse) | Recommend (P1 at release) | |
| OPS-29 | **CI: keep every existing static check green, and add none that a test cannot already do.** Must pass: `ruff` on `alvoraa_portal`, `check_app_integrity.py`, `check_api_paths.py --max 0`, `check_design_system.py`, `check_portal_handlers.js` (the new block uses delegated clicks, no inline `onclick` with ids), `check_portal_trays.js --static`, `check_undefined_js.js`, `check_tag_balance.py` (the new HTML part), `check_scope_traps.py`, `check_portal_assets_gate.py`, `check_brand_spelling.py`, `check_tracked_keys.py`. Run them all locally before the push (memory: all `ci.yml` static checks). New tests are the engineer's `test_approvals_099.py`, `test_shift_decide_099.py` and one JS DOM test; each must be break-tested (commit, undo the fix, watch it fail, restore). One addition worth the cost: a test that reads the **real** `security.log` after a refused shift decide (ALV-391: production files are 0 bytes, so a mocked logger can pass while nothing is written). | Proven list from `ci.yml`. Proven ALV-391 from memory index, not re-read. | A gate that cannot fail | Recommend (P1) | |
| OPS-30 | **Performance gate: assert the property, record the numbers, split the two cases.** (a) `get_inbox()` with no argument (Home, Notifications) keeps `BUDGET = 25` unchanged and a spy proves `get_leave_balance_on` is never called there or from `get_nav_counts`. (b) `get_inbox(rows_per_part=5)`: record the real statement count with 5 waiting leaves of 5 different people; it must be **equal** with 5 and with 40 waiting leaves (the cap), and equal for a 20-person and a 400-person company. Set a separate budget from the measured number, written in the test with the date. Do not raise 25 to cover it. (c) `get_inbox(rows_per_part=50)`: measure separately. 40-60 statements is **acceptable for 5 rows** if the milliseconds are inside budget; it is not a number to approve on its own. | `nfr-budget.md`: queries must not grow with headcount; a fixed number alone is "a guess that reads as proof". Inferred 400-600 for "See all" (50 x 8-12). | Silent relaxation of the budget, or a slow "See all" | Recommend (P2; P1 for (c) if over 500 ms) | |
| OPS-31 | **Measure on a throwaway copy, never on production.** Targets, p95 over 20 runs, HR user, each timed with statement count: `get_nav_counts` (budget: whitelisted call 500 ms), `get_inbox(rows_per_part=5)` with 5 balances, `get_inbox(rows_per_part=50)`, `to_review(limit=100)`, and the cold open of `#approvals` end to end (HR view 1.5 s; the badge call runs after paint). Seed to DTC shape: about 440 employees, a queue of several hundred pending attendance fixes (size on production: **not checked**), 5 and 50 pending leaves, 20 shift requests with 5 past-start. Use the REHEARSAL.md stack and a seeded site first. A restore of a real production dump is better data but is a read of production data. | Proven: `REHEARSAL.md` exists and describes the dump and restore. Not checked: the real DTC queue size. | Fallback "20+" cap decided blind | Recommend (P1: no "release ready" without it) | **Yes: may I use a real production dump for the rehearsal (REHEARSAL.md section 3), or seeded data only?** Default: seeded. |
| OPS-32 | **If the measurement misses: cap, not cache.** Order of fixes: (1) balance only for the first 10 rows on "See all" (page it, 10 at a time); (2) "20+" on the attendance count in the badge (needs Surbhi, it changes the number shown); (3) stop calling both whole-queue reads on open. Never a cache or a timer. | Agrees with Surbhi's earlier "20+, never a cache" and `no-over-engineering.md`. | A new moving part | Consider | Only if (2) is needed |
| OPS-33 | **Shift Assignment side effect: test before release, watch after.** **Before (local, throwaway site):** with an employee who already has a punch today, approve a shift request starting today; read the Attendance and Employee Checkin rows before and after, and the shift type's holiday list and 4 h window. Say what changed. Repeat for a request with an end date, and for an overlap (Frappe should refuse and leave Draft). **After release, first 7 days, read-only:** (a) Shift Assignments with a `shift_request` set, created that day, with employee and dates; (b) Attendance for those employees on `from_date` and the next day, compared with the day before; (c) Attendance Absent or Held counts for the company, day on day; (d) Error Log titles containing `shift`. If (b) or (c) move, tell Surbhi before payroll. Ask the first approver on production to name the first real request and watch that one. | Proven: approve creates and submits a Shift Assignment with `ignore_permissions` (`shift_request.py:65-76`). Memory: a shift's holiday list beats the employee's, and shift windows drive attendance. Inferred: a changed shift can change how punches are judged. Not checked: whether DTC uses Shift Requests at all, and how any past one behaved. | Pay inputs change quietly | Recommend (P1 for the local test, P2 for the watch) | **Yes: how many Shift Requests exist on production today?** I could not check. Default: ask for a read-only count by the user's own hand. |
| OPS-34 | **Two things the engineer's plan should add.** (a) F1's early `get_nav_counts` on `#approvals` must be the **same** call the bell then reuses, not a second one at 1.5 s; otherwise a cold reload on this page costs two counts. A DOM test counts calls on cold load. (b) The release note says plainly that approve on the page is final for expense (money posts) and creates an assignment for shift; neither is undone by rolling back the code. | Inferred from the engineer's section 8 F1 and OPS-8. | Doubled cost on reload; a rollback believed to undo decisions | Recommend (P2) | |
| OPS-35 | **Rollout: local, then `dev`, then `main`, each on her word (CLAUDE.md §1).** Hold one dev push until the OPS-31 numbers and the OPS-33 local test are written into this file. On dev, use the dev stack's own site and an HR login that has real pending rows (memory: dev has little data after August, so seed a few). Do not push to `main` until she has tried it on dev, and use the night window she set. Every deploy command below is **for the user to approve; I have run none**: `gh workflow run Deploy --ref dev` only if the automatic run does not carry `deploy.yml` changes (this slice changes none, so the automatic run is correct); for `main` the automatic run follows the push. No hand-listed services on `docker compose up`. | Proven: lessons 1, 2, 14 and the CLAUDE.md gates. | A stage skipped | Recommend (P1) | |
| OPS-36 | **After deploy, checks (all read-only, name the stack):** the three-way proof (OPS-28); as an HR login, open `#approvals`, then reload on `#approvals` and stay (F1); as an employee, `#approvals` opens Home and both data calls refuse; Error Log for `inbox`, `action_leave`, `decide_expense`, `decide_shift_request`, `approvals` for 7 days; Email Queue not growing; a GET to `action_leave` and to `decide_shift_request` is refused. Check workers with `docker top` and `rq:workers`, not `docker ps` (lesson 15). | Proven lessons 15, 19. | A silent half-landing | Recommend (P2) | |
| OPS-37 | **Rollback.** Redeploy the previous tag with migrations **off** (`gh workflow run Deploy --ref main -f environment=production -f image_tag=<previous prod-sha> -f run_migrations=false`, for the user to approve; flag names are from `deploy.yml` `inputs.run_migrations` and `image_tag`, the other input names **not re-read**). Nothing to un-migrate. Time: lesson 22 says about 7 minutes (6:54 dev, 7:09 production, measured 22 Sep), because the wait loop runs its full count. **Before the push to `main`: confirm the previous `prod-<sha>` tag exists in `alvoraa-app`** (**not checked**; lesson 20). After a rollback with migrate off, `clear-cache` does not run: check the portal page is not serving the Approvals nav item against old JS. **What a rollback does not undo:** approved shift requests and their Shift Assignments (reverse by cancelling the Shift Request in Desk; Frappe's `on_cancel` cancels its assignments, Proven `shift_request.py:92+`), approved leave, and expense money posted. | Proven: lessons 20, 22; `deploy.yml` migrate flag. | A rollback that cannot run, or is believed to undo more than it does | Recommend (P1) | |

### Where I agree and disagree with the engineer

**Agree**
- Rung 4, customisation, one new write route, no new DocType, field, patch, cache or timer. Proven against the cost ladder; I would push back on anything bigger.
- Balance only when `rows_per_part` is given (F2). That keeps Home, Notifications and `get_nav_counts` at today's cost. This is the single most important performance decision in the plan.
- "Degrades, bounded but unmeasured" is the honest label. No cache; the fallback is a cap.
- Every decision reuses `action_leave`, `decide_expense`, `attendance_correction.decide` unchanged in signature; the new shift wrapper is POST-only, locked, named-approver-only, with `frappe.clear_messages()`. It is the smallest safe thing, and it is why independent security verification (SEC-15) must happen before merge.
- F1 (cold reload) and F5 (stale rows crowd the cap) are real finds; F1 needs OPS-34(a).
- No `nginx.conf`, compose or Dockerfile change, and no new JS or CSS file.

**Disagree, or want more**
1. **"Count is flat" is incomplete.** Flat at 5 and flat at 50, but 10 times apart. Gate "See all" separately (OPS-30(c)).
2. **Inferred 40-60 statements is not a reason to wave it through.** It is a reason to measure. The 25 budget must stay for the old callers; the new call gets its own measured number.
3. **"No migration" is not "no maintenance window".** The pipeline migrates on every branch push.
4. **The `ess_part` cache is described as safe because "keyed by build version".** True for the new part only. Three edited parts depend on `assets.json` moving or `clear-cache` running; the post-deploy check must fetch the page, not trust the key (OPS-28).
5. **Shift approval "from today" is allowed, and its effect on today's punches is not tested.** The plan's warning line ("days already marked are not changed") is an inferred sentence. Test it on a throwaway site first (OPS-33).
6. **Two whole-queue attendance reads per open for HR** (inbox part and `to_review`) is accepted in the plan. I accept it only until OPS-31 is measured; if the milliseconds miss, remove one read before adding anything.

**Needs Surbhi:** OPS-31 (real production dump or seeded data for the rehearsal), OPS-33 (a count of Shift Requests on production), and OPS-32(2) only if the "20+" badge cap is forced.

**Not checked:** all milliseconds and statement counts; the DTC queue size; whether the previous `prod-` tag is in `alvoraa-app`; the exact `workflow_dispatch` input names beyond `run_migrations`, `image_tag`, `image_package`, `environment`; the JS tests around `NT_SKIP`; whether `next-*` pages are served.

Subtract pass: removed a feature flag, a staged rollout by company, a new CI check script, a balance cache and a query-count dashboard. Kept: the measurements, because they are the only evidence that can change the plan. Left behind: nothing; read-only commands only; this file is the only change.

### OPS-33 answered (6 Dec 2026, read-only count on production, compose-backend-1)

`tabShift Request` has **0 rows on all 7 production sites** (aahr, alvoraa.co, demo, dtc, grace, teemac, tft). Proven by a grouped count by status and docstatus. So no live tenant uses Shift Requests today; the "approve from today on a day that already has punches" risk is real only once a tenant starts using them. The throwaway-site test (AC-82) still runs before merge.

### Decisions at the strategy gate (6 Dec 2026)

- OPS-31: **seeded data only** for the rehearsal (Surbhi).
- OPS-32: "20+" cap only if the measurement forces it, and then her word.
- Engineer to fold in: one whole-queue attendance read removed first; cold reload reuses the single `get_nav_counts` call (OPS-34).

## §5 Release readiness - 6 Dec 2026

Read: worktree `.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`, HEAD 052acbe1. `git fetch origin dev` today: origin/dev is b8c47e9e, equal to the merge-base, so the branch is 0 behind and no rebase is needed. Files read: `git diff origin/dev...HEAD --name-only`, `03-implementation-notes.md`, `04-test-report.md` (incl. re-test), `deploy.yml`, `ci.yml`, `scripts/ci_test_part.py`, `scripts/run_dom_tests.js`, `scripts/refresh_bench_files.sh`, three memory files on assets and the pipeline. **Nothing was run on dev or production. Nothing was changed except this file.** Labels: **Proven** (read or counted here) / **Inferred** / **Not checked**.

**Verdict: SHIP WITH FIXES.** Nothing blocks a push to dev. Two things must be settled before `main`: the D10 check (OPS-40) and Surbhi's written yes to the "See all" timing (OPS-39). Both are on her side of the gate.

### What the diff holds (Proven, `git diff origin/dev...HEAD --name-only`)
- **No migration, no patch.** No `*.json` (DocType), no `patches.txt`, no `hooks.py`, no `deploy/`, `Dockerfile`, `nginx.conf` or `.github/` change. Code: `hr_api.py`, `inbox_api.py`, `attendance_correction.py`, `portal.js`, `panels.css`, three `.html` templates, `www/hrms-employee.html`. Plus tests, two scripts (`run_dom_tests.js`, `check_tag_balance.py`) and docs. So lesson 13 (nginx) does not apply; `check_nginx_parses.sh` is not needed.
- **One new write route:** `decide_shift_request`, POST-only (Proven in the diff: `@frappe.whitelist(methods=["POST"])`). `action_leave` changes only its refusal order and wording.

### Measured numbers (local, seeded data; from the engineer and tester, not re-run by me)
| Call | Result | Against budget |
|---|---|---|
| Approvals page open | 57 statements, flat from 5 to 40 waiting | Inside |
| `get_nav_counts` | 19 statements | Inside; old callers at 25 or below, so `BUDGET = 25` holds |
| "See all" | 327 statements, about 500 ms | **At the 500 ms call budget, on seeded data** |
| Cold reload on `#approvals` | adds 0 calls | Inside |

### OPS-38 - Rollout order, local to dev to main (each step on Surbhi's word)
| Step | What | Level |
|---|---|---|
| 1 | Local: done. Test report is PASS WITH GAPS, no P0/P1 left. | - |
| 2 | **Surbhi decides to push to dev.** One push, not several (a new push cancels the running CI). | Recommend |
| 3 | Wait for CI to be **green**, not merely finished (memory: ci-green-not-just-finished). | Recommend (P1) |
| 4 | Dev deploys by itself. Remember the automatic run uses **main's** `deploy.yml` (lesson 14); it has been fixed since 23 Sep, but read the run log. | Recommend |
| 5 | Run the dev checks below (OPS-41), with seeded rows (dev has little real data after August). | Recommend |
| 6 | **Surbhi tries it on dev**, then says "push to main", in the night window. | Surbhi |
| 7 | Run OPS-40 (D10) on production **before** step 6, read-only, by Surbhi. | Recommend (P1) |

### OPS-39 - "See all" is at the limit, on seeded data only (P2)
**Inferred:** 327 statements and about 500 ms is exactly the whole-call budget in `nfr-budget.md`, on a small seeded site. DTC is 440 people. Surbhi chose seeded data only (OPS-31), so a DTC-size number will **not** exist before release. Not checked: DTC queue size. Who is affected: an HR user pressing "See all" on leave. Everything else on the page is far inside.
Recommend: accept in writing that "See all" may be slow on DTC and is watched after release (OPS-44). If it is slow, the fix is already named: page it 10 at a time (OPS-32 (1)), never a cache. **Decision: ______**

### OPS-40 - D10 pre-release check (P1 for `main`)
**Proven (test report D10, spec AC-52):** an HR login with no Company User Permission **and** no Active Employee record sees **no** attendance fixes. Their queue would look empty with no error. Not checked on any real tenant.
Read-only query, **for Surbhi to run on each of the 7 tenants** (aahr, alvoraa.co, demo, dtc, grace, teemac, tft); I have not run it on production. It lists HR logins that would see an empty queue. An empty result is the pass. A tenant where the command errors is **not** a pass: read the error. Table and column names (`tabHas Role`, `tabUser Permission` with `allow`, `user`; `tabEmployee.user_id`, `status`) are from Frappe, **not re-read in this repo today**; run the first line (`DESCRIBE`) once to confirm.

```
# for Surbhi to run, read-only (SELECT only), one tenant at a time
docker exec compose-backend-1 bench --site <site> mariadb -e "
SELECT u.name FROM \`tabUser\` u
JOIN \`tabHas Role\` r ON r.parent=u.name AND r.parenttype='User'
  AND r.role IN ('HR Manager','HR User')
WHERE u.enabled=1
  AND NOT EXISTS (SELECT 1 FROM \`tabUser Permission\` p WHERE p.user=u.name AND p.allow='Company')
  AND NOT EXISTS (SELECT 1 FROM \`tabEmployee\` e WHERE e.user_id=u.name AND e.status='Active')
GROUP BY u.name;"
```
If a name comes back: add the Company User Permission (a data change, her decision) before `main`, or tell that person. Container name `compose-backend-1` is from my §4 note; confirm it with `docker ps` first.

### OPS-41 - Migrate, maintenance, and assets
- **Migrate is not needed** by this slice (no DocType, patch or field; Proven above). **A push to `main` migrates anyway:** Proven in `deploy.yml` (`migrate=true` for every branch run, line ~159): maintenance mode on, `bench --site all migrate`, `clear-cache`. So production sees a short maintenance window. Not measured. Plus about 7 minutes of the known wait loop (lesson 22). Do not call it "no downtime".
- **Assets:** the volume hides the image's assets (memory: sites-volume-assets-stale). Since 24 Sep every deploy runs `scripts/refresh_bench_files.sh`, which writes `assets.json` **last** (Proven, line 67), so the `?v=` number moves. **Not checked:** that production has had a deploy with that step; compare, do not assume.
- Cache note: the new `approvals` part is cached per build version for 24 h (`ess_parts.py`). A page fetch, not the cache key, is the proof.

### OPS-42 - Deploy commands (none run; **every one: Surbhi approves**)
The normal route is the automatic Deploy after a push. Only if she wants a hand deploy of dev, from dev's workflow copy:
```
# Surbhi approves - dev only. <sha> = the pushed dev commit, 8 characters.
gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<sha> -f image_package=alvoraa-app -f run_migrations=true
```
Input names `environment`, `image_tag`, `image_package`, `run_migrations` are Proven from `deploy.yml` (lines 24-40, 143) and the memory note. Production is the automatic deploy after her push to `main`: **Surbhi approves the push and the deploy.** I give no production command except the rollback below.

### OPS-43 - Checks after deploying (all read-only; name the stack)
**Landing, three ways (OPS-28).** Dev is `devstack-*`, pin file `.image.dev.env`; production is `compose-*`, pin file `.image.env`.
1. **Pin file** names the new tag (`dev-<sha>` or `prod-<sha>`).
2. **Container:** every app container (backend, scheduler, all workers) reports the same tag. `docker top` on workers, not `docker ps` alone (lesson 15).
3. **File:** `assets.json` in the sites volume has a new date and equals the image's; and
```
curl -s https://<site>/hrms-employee | grep -oE 'portal\.js\?v=[0-9.]+'      # the v= must be new
curl -s "https://<site>/assets/alvoraa_portal/js/ess/portal.js?v=<that number>" | grep -c 'apGate'   # must be 1 or more
curl -s https://<site>/hrms-employee | grep -c 'id="nav-approvals"'                                    # must be 1
```
`apGate` and `nav-approvals` are names I read in the diff; the grep count proves the new file is served. **If the count is 0 while the deploy is green, assets are stale:** stop and report; do not touch `assets.json` by hand without her word.

**On the page (browser, sign in as each):**
| Login | Expect |
|---|---|
| HR Manager (with a Company User Permission) | Approvals item and badge show; page loads; badge equals the list |
| Manager named as approver on one Open leave | Item shows; that leave is listed; **Approve** one leave: row leaves the list, badge drops by 1, the leave shows Approved in Desk |
| Plain employee | **No** Approvals item; typing `#approvals` opens Home |
| Employee, address bar | No employee name, id or reason in the URL |

Also: reload while on `#approvals` and stay on it (cold reload); a GET to `decide_shift_request` is refused (the engineer did not run this over HTTP, see notes section 9: Not checked, so run it once on dev).

### OPS-44 - Rollback
- **Redeploy the previous tag with migrations off** (nothing to un-migrate):
```
# Surbhi approves - production. <previous prod-sha> = the tag live before this release.
gh workflow run Deploy --ref main -f environment=production -f image_tag=<previous prod-sha> -f image_package=alvoraa-app -f run_migrations=false
```
- **Not checked:** that `<previous prod-sha>` exists in the `alvoraa-app` package. Read it from the pin file on the server **before** the push and confirm the tag exists (lesson 20). Time: expect about 7 minutes (lesson 22; measured 6:54 dev and 7:09 production on 22 Sep, not for this slice).
- **Decisions already made are not undone.** A leave approved, an expense approved (money posts) and a shift request approved (creates a Shift Assignment) stay as they are. To reverse: cancel the document in Desk (leave application, expense claim, shift assignment). Say this in the release note. Production has 0 Shift Requests on all 7 sites (OPS-33, read-only count 6 Dec), so the shift route has no real use yet.
- After rollback the old JS cannot read `balance_after` and ignores it; nothing breaks (Inferred, OPS-26).

### OPS-45 - Monitoring for 7 days
- **Error Log** (Desk, per tenant): titles containing `inbox`, `get_inbox`, `action_leave`, `decide_expense`, `decide_shift_request`, `approvals`. Also `inbox: balance after failed`.
- **`security.log`: it is empty everywhere (ALV-391, security refusals are never written; production too).** So an empty file proves nothing. Watch refusals through Error Log and HTTP 403 counts in the nginx log instead (**not checked** that nginx logs are readable by Surbhi).
- **Slow query watch on `get_inbox`:** read the call time in the browser Network tab as HR on dev and, once live, on one real HR login; the first-open call should stay under 500 ms and "See all" is the one to look at (OPS-39). **Not checked:** whether the slow query log is on in MariaDB; I do not recommend turning it on for this alone. If the page feels slow, report the milliseconds; do not add a cache.
- Email Queue not growing (OPS-24).

### OPS-46 - Will CI be green? (Inferred yes; not proven until it runs)
- **New Python tests are picked up by themselves.** Proven (`ci_test_part.py` docstring and code): files missing from `ci_test_timings.json` count as the median, so no list edit is needed. Four new modules (`test_approvals_099`, `_http_099`, `_personas_099`, `test_shift_decide_099`; 26+14+9+22 = 71 tests) have no entry in `ci_test_timings.json` (Proven by grep: zero hits). `fixtures_099.py` is a helper, not a test.
- **Shard impact (estimate, from file count not time):** the six `alvoraa_portal` shards get 4 more files at the median weight. The HTTP and persona files are probably slower than the median, so one shard may run a few minutes longer. Not measured. Not a failure risk.
- **DOM tests:** `portal_approvals_099_test.js` is registered in `run_dom_tests.js` (Proven, line 171) and `EXPECTED_BROWSER_TESTS = 44` matches the 44 run, 0 failed in the re-test. Six other JS tests were edited on purpose and are in the same run. `check_tag_balance.py` has the `approvals.html` entry (Proven, line 103).
- **Changed tests listed:** nine existing tests changed on purpose (notes section 5 and B1): `test_expense_birthdays_076`, `test_home_076`, `test_nav_consolidation_060`, `test_punch_fix_087`, and five JS files. Proven all are in the diff.
- **Not run by the tester after fix round 1:** `test_attendance_correction`, `test_inbox_parts_042`, `test_punch_fix_087` and the whole `alvoraa_portal` suite. The fix round did not touch the files they cover, but `attendance_correction.py` and `inbox_api.py` **did** change earlier in the slice and passed in round one (167 and 32 tests). CI is the first full run. Not checked: ruff, `check_api_paths.py --max 0` and `check_design_system.py` on this HEAD; run them locally before the push (memory: integrity-check-before-commit).

### Open items for Surbhi (Decision column blank)
| ID | Item | Level | Decision |
|---|---|---|---|
| OPS-39 | Accept "See all" at about the 500 ms limit, unmeasured on DTC | P2 | |
| OPS-40 | Run the D10 query on all 7 tenants before `main` | P1 | |
| OPS-44 | Confirm the previous `prod-` tag exists in `alvoraa-app` before the push | P1 | |
| D7 | Person-first row replaces the old "day first" rule (test report) | P3 | |
| D4 | Header says "101" as a floor above 100 fixes; badge is exact | P4 | |

### Not checked
All milliseconds on DTC-size data; the maintenance-window length; the previous production tag; whether production has run the asset refresh step; a real GET to `decide_shift_request`; ruff and the static scripts on this HEAD; nginx log access; the MariaDB slow log.

### Subtract pass
Removed: a feature flag, a staged rollout by tenant, a slow-query dashboard, a new alert and a pre-warm of the cache. Kept: the D10 query and the three-way landing proof, because each guards a silent failure. Left behind: nothing; this file is the only change; no container, file or setting touched.

### Round 2 - 7 Dec 2026 (after review fix round 1; worktree `099-approvals-page`, HEAD `58e6f5e9`; read-only, nothing run, nothing deployed)
**Verdict: SHIP WITH FIXES, unchanged.** No new P0 or P1. The fix round adds no migration, patch, nginx, Dockerfile or workflow change (Proven: `git diff 618f7ac9..HEAD --stat` lists only `hr_api.py`, `inbox_api.py`, `attendance_correction.py`, `portal.js`, tests and notes). OPS-38, 41, 42, 43, 45 and the rollback command in OPS-44 stand as written.

**Numbers against `nfr-budget.md`** (engineer's, local seeded data; I did not re-run them):
| Call | Round 1 | Round 2 | Against budget |
|---|---|---|---|
| Page open | 57 | 59 | Inside. The rule is that the count is the same for 20 people as for 1,000; the engineer said it is flat. Re-assert flatness on 5 vs 40 waiting. |
| `get_nav_counts` | 19 | 21 | Inside; `BUDGET = 25` still holds with 4 spare. |
| See all | 327 stmts, ~500 ms | 329 stmts, ~740 ms | **Over the 500 ms call budget (p95)**, on seeded data. |

**See all, 500 to 740 ms.** Inferred: the code does not explain it. Two more statements cannot cost 240 ms, and the diff adds only an `employee_in_scope` check, a `clear_messages()` and a try/except on a balance read. The likely cause is a different machine load or different seed rows, but "same data?" is **not checked**. Recommend: before dev, the engineer re-times it three times on the same seed, with a stated row count. If it still reads about 740 ms, that is a real rise and OPS-39 is updated, not just accepted. No code fix now: the cure is already named (page it 10 at a time, OPS-32 (1)), and I would not build it on one seeded number (`no-over-engineering.md`). **OPS-39 (revised): Recommend Surbhi accepts "See all" at about 740 ms on seeded data, over the 500 ms budget, watched after release (OPS-45). Trigger to page it: above 500 ms for one real HR login on DTC. Decision: ______**

**Still open before `main` (both are Surbhi's, neither blocks dev):**
- **OPS-40 (P1), D10:** run the read-only HR-login query on all 7 tenants. An empty result is the pass. Not run by me; column names still not re-read today.
- **OPS-44 (P1):** read the live `prod-` tag from the production pin file and confirm that tag exists in the `alvoraa-app` package, before the push. Not checked; I will not touch production to check it.

Left behind: nothing. Only this file changed.
