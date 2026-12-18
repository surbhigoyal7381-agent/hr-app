# 07 DevOps inputs - slice 186 (hide HR notes on the Salary Slip from the employee)

## §1 Brief - 17 Dec 2026

Read: worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, SHA a4fca9c82. No bench, container, dev or production access used by me. The production facts (Employee reads Salary Slip on 7 sites, 0 notes) come from the brief and are **not checked by me**.

**Headline: no migrate, no data change, no new container or job. Run cost is close to nothing. One red flag matters: the existing Employee Advance Comment guard probably would NOT stop the getdoc / docinfo paths, so copying it alone may leave the leak open.**

### What I read (proven, from files)

- `hooks.py` already has `permission_query_conditions["Comment"]` and `has_permission["Comment"]`, both pointing at `advance_access.py` (lines ~783 and ~821 at this SHA). `comment_query_conditions` adds an SQL filter on `tabComment` for Employee Advance only and leaves other doctypes alone. `comment_has_permission` is the one-row version.
- `Salary Slip` already has `doc_events.onload` (`recovery_limit.slip_onload`) and `on_update` (`payroll_slip.post_slip_notes`, which calls `doc.add_comment("Comment", text)`).
- The Comment hook has one owner today. Frappe allows one function per doctype in these two dicts (not checked: whether it accepts a list here). So slice 186 must **extend the Advance functions**, not add a second entry.

### Red flags - paths that return comments (all INFERRED from Frappe v15 behaviour; Frappe source is not in this repo and I did not open it this session. The engineer must read it on the bench before trusting any row)

| Path | Does the Comment permission hook cover it? | Label |
|---|---|---|
| `frappe.desk.form.load.getdoc` / `get_docinfo` (the slip form's comment timeline) | **Probably not.** I believe `get_comments` there reads with `frappe.get_all`, which skips permission checks. If so the Advance guard never protected this path either. | inferred, must test |
| `/api/resource/Salary Slip?fields=["_comments"]` and any list/report read | Not covered by a Comment hook at all. `_comments` is a text column on the slip row itself (first ~97 chars of each comment). Needs its own rule, e.g. blank it for non-HR on read. | inferred (from brief) |
| `frappe.client.get`, `/api/resource/Salary Slip/<name>` | Returns the document; `_comments` column comes with it. Same fix as the row above. | inferred |
| `/api/resource/Comment` and `frappe.client.get_list("Comment")` | Covered by `permission_query_conditions` and `has_permission` if extended to Salary Slip. | inferred |
| reportview `get`, `export_query`, Report Builder export | `_comments` can be a requested column. Same as list row. | inferred |
| Print, PDF, email of the slip | Comments are not in the stock print format. Not checked against our custom formats. | not checked |
| Realtime `doc_update` / `docinfo_update` events | Frappe sends a "docinfo changed" ping to the doc's viewers; I believe the payload names the doc, not the note text. When HR adds a comment, the employee's open slip may refetch via getdoc. | not checked |
| Version history (`Version` doctype, docinfo `versions`) | Comments are not Version rows. But a Version row for the slip may hold changed fields; any text copied from a note into a field would leak. | inferred |
| `Comment` rows of type other than "Comment" (Info, Edit, Label, Assignment, Shared) | The Advance guard filters by reference doctype, not comment type. A Salary Slip guard would hide the "Info"/"Edit" timeline entries too. Decide whether that is wanted. | proven for the Advance code; the choice is open |
| Mobile app / portal slip page | The portal may build its own slip view. Not checked whether it calls getdoc. | not checked |

**Why this matters:** the same trap is already possible for Employee Advance. If getdoc leaks there, that is a second finding for the security agent. I did not test it.

### What this adds to run

- **Hooks:** extend two existing functions (Comment query condition, Comment has_permission). If a hook is also needed for `_comments`, that is one more `doc_events` / `onload`-style function on Salary Slip (or a small override of the read path). No scheduler job, queue, worker, nginx, image or compose change. (proven for the files above)
- **Per-request cost (estimate, not measured):**
  - Comment list reads: one extra `or`-condition in SQL, plus for Salary Slip a sub-select on `tabSalary Slip` by the user's employee. Comment is indexed on `reference_doctype, reference_name` in stock Frappe (not checked). Negligible on one slip.
  - getdoc on a slip: if a filter is added, one more `frappe.db.get_value` for the slip's employee; the doc is already loaded. Sub-millisecond.
  - List and report reads: if `_comments` is blanked in Python for each row, cost grows with rows. A payroll register of ~2,000 slips is a loop of 2,000 cheap string assignments. Fine. **Avoid an extra query per row.**
  - Budget: `nfr-budget.md` not re-read for this brief; no number here is a measurement. Measure `getdoc` before and after on the local bench once built; ask for the budget line then.
- **Run cost in money:** nil. No new container, storage or paid service.

### Migrate or data changes

- **Migrate:** none expected. No new field, DocType or fixture. (inferred - depends on the engineer's design)
- **Existing `_comments` values:** 0 notes on production today (from the brief, not checked by me). So there is nothing to clear. **Recommend:** do NOT write a clearing patch. A guard that hides on read makes it unnecessary, and a patch that overwrites `_comments` is a one-way data step. If one is ever needed, it must be a separate approved step.
- **Dev and local tenants:** not checked. Dev and the demo sites may already hold held-day notes (post_slip_notes has run since slice 067). Hiding on read covers them with no data change.

### CI gates that should stop this regressing

| Gate | Why | Cost |
|---|---|---|
| A test as an Employee user: slip with a Comment, then call getdoc, get_docinfo, `/api/resource/Salary Slip` with `_comments`, `frappe.client.get`, and `Comment` get_list. Assert the note text is in none of them, and that the employee still reads own slip. Plus HR still sees the note. | One test per path is the only way to catch the hole in the row above. A test that only checks the Comment list would pass while getdoc leaks. It must be shown to fail before the guard is added. | small, runs in the normal app test job |
| A test that the held-day note really is posted on a fresh slip (so the guard is not hiding an empty set). | An empty result is not a finding. | small |
| `scripts/check_app_integrity.py` (already in ci.yml) | catches a duplicate hook key | already there |

No new script or workflow is recommended. Not recommended: a generic "no comments leak on any doctype" scanner (over-engineering for one doctype).

### Rollout shape (brief level)

local -> dev -> main, each on the user's word. Rollback is "redeploy the previous tag with migrations off" (no migration to undo). Nothing needs a rehearsal copy. After the deploy, read back as an Employee on dev (see the test above) rather than trusting a green run.

### Subtract pass

Removed from my first draft: a data-clearing patch, a realtime-event filter, an index on Comment, and a CI scanner. Kept only what the three open risks above need.

### Decisions needed (rows)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Recommend:** engineer reads Frappe's `get_comments` / `get_docinfo` on the bench and shows, with a failing test, whether the Advance Comment guard stops getdoc. Do not copy it blind. | A guard that covers the list but not the form leaves the leak open. | Employees keep reading HR notes on their own slip. | P1 | |
| OPS-2 | **Recommend:** also cover the `_comments` column on Salary Slip reads (form, list, reportview, export). | It is a separate leak of the first ~97 characters, outside the Comment doctype. | Part of each note still leaks. | P1 | |
| OPS-3 | **Recommend:** extend the existing Comment hook functions; no second hook entry. | One owner per doctype in `hooks.py`. | A duplicate or overridden hook silently drops the Advance guard. | P2 | |
| OPS-4 | **Recommend:** no patch to clear `_comments`; hide on read. | 0 notes today; a data overwrite is one-way. | None. | P3 | |
| OPS-5 | **Consider:** decide whether "Info"/"Edit" timeline rows on the slip are hidden from the employee too. | Guard by doctype hides them all. | An employee sees an odd, empty timeline. | P3 | |
| OPS-6 | **FYI:** check the same getdoc gap for Employee Advance (security agent). | Same code, same doubt. | A second live exposure. | P2 | |

## §2 Design - 18 Dec 2026

Read: worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`; files `01b-ux-design.md`, `prototype-v1/index.html`, `alvoraa_portal/alvoraa_portal/public/js/salary_slip_recovery.js`, `recovery_limit.py` (`slip_onload`), `hooks.py` (`doctype_js`, line ~141). No bench, container, dev or production touched. Frappe's own source was **not opened**, so every Frappe-behaviour row is **inferred**.

**Headline: no page-weight or load change. No bench build. One catch in the design: the hint text must not be written into the JS file, and hiding must never be the only guard.**

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-7 | **Recommend:** send the hint wording from the server, inside the HR-only onload value, not as a string in `salary_slip_recovery.js`. | The JS file is sent to every user who opens a slip, employees too. A string in it reaches the employee's browser and tells them hidden notes exist. (proven: `doctype_js` is not role-gated, and `slip_onload` is.) | Employee can read the hint in the page source. Small, but it is the exact thing the brief says must not happen. | P2 | |
| OPS-8 | **Recommend:** the server flag must be set for HR on every slip status, including cancelled and not over limit. Today `slip_onload` returns early for a cancelled slip and sets nothing when not over limit. | Hint is meant for draft, submitted and cancelled. New flag needs its own early-return rules. (proven from `recovery_limit.py` lines 76-89) | Hint missing on cancelled or normal slips; or the code is tied to the over-limit result. | P2 | |
| OPS-9 | **Recommend:** treat hiding the Activity area as cosmetic only. The real block is OPS-1 and OPS-2 (server stops note text and `_comments` leaving the server). | CSS or JS hiding leaves the data in the browser's network response. Anyone can read it in the browser tools. | Leak stays open while the screen looks clean. | P1 | |
| OPS-10 | **Recommend:** the test must read the raw server answer as an employee (getdoc, docinfo, `_comments`), not look at the page. | A page test passes while the data is still sent. | False pass. | P1 | |
| OPS-11 | **FYI:** after the dev deploy, open one slip as an employee and view the raw getdoc response. | See above; checks the landing, not the green run. | Unverified release. | P2 | |

### Page weight and load (3G budget)

- **No new file, route, image, font or request.** One existing JS file gains a few lines (inferred: well under 1 KB). The hint is plain text. (Fact: prototype has one `<script>` block, no external link, image or font; it is a review page, not shipped.)
- **Measured:** nothing. I did not time the form. `nfr-budget.md` was not re-read for this section, so I quote no budget figure. For a few JS lines I expect no visible change; **not measured**.
- **Server side:** adding a flag to the existing onload is a role check on values already loaded. Estimate: no extra query. If the engineer adds a database lookup for the employee link, that is one query per slip open. Say so then.

### Caching and what a deploy needs

- **No `bench build`, no assets step.** `doctype_js` files are read by Frappe from the app folder and sent inside the form's doctype answer, not built into a bundle. (**Inferred**, from how Frappe 15/16 works; not read in source this session.) This matters because `frappe-conventions.md` warns `bench build` can take portals offline.
- **Likely needs a restart and `bench clear-cache` on the dev and production sites.** The form definition is cached in Redis, so old JS may keep being sent. (**Inferred**; slice 181 added to this same file the same way.) Both are commands that need the user's approval. Whether the engineer's change also needs a migrate: none expected.
- **Browser cache:** an employee or HR with the slip open may keep the old script until a reload. **Not checked** how Frappe keys it. Harmless: old script just means no hint and no hiding. The server guard does the protecting, so no cache-bust is needed.
- Post-deploy proof (three ways, per the deploy lessons): image tag on every container, the file inside the container has the new lines, and the raw getdoc as an employee. For the JS line: the file in the app folder in the container, since assets are not involved.

### What must never be public or reach the employee's browser

| Item | Must the employee's browser receive it? | Label |
|---|---|---|
| Hint wording | No. Server sends it to HR only (OPS-7). | proven risk, fix inferred |
| Comment text (held-day note etc.) | No. In getdoc/docinfo, Comment list, `_comments`. Server stops it (OPS-1, OPS-2). | inferred, must be tested |
| Version / change-history rows | No. docinfo carries Version rows; if hidden only by JS the old values and who changed what are still in the response. Needs the same server cut. | inferred |
| Name of the person who wrote a note | No. Same rows. | inferred |
| A flag such as "hide_activity: true" | Harmless to send. It carries no data. | inferred |
| Realtime "doc updated" ping when HR adds a note | Employee's open slip may refetch. Payload believed to be name only, no text. | not checked |
| Print / PDF / email of the slip | Not checked against our custom print formats. | not checked |
| ESS portal Pay screen | Not checked whether it calls getdoc. | not checked |

### Subtract pass

Removed from my draft: a CDN or asset-versioning note (no asset added), a Redis cache design (none needed), a separate "version rows" patch (data is not changed). Removed nothing from the table above after the check.

## §3 Requirements - 18 Dec 2026

Read: worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, SHA 67bad8c3d. Files read: `01-product-brief.md`, `01b-ux-design.md`, this file §1-2, `hooks.py` (grep only), `scripts/check_app_integrity.py` (grep only), `nfr-budget.md` (grep only), `DEPLOYMENT_RUNBOOK.md` (grep for clear-cache only). No bench, container, dev or production touched. No Frappe source opened, so every Frappe-behaviour line is **inferred**; the brief's "Frappe v16.35.0 uses `get_all`" is **given**, not rechecked by me.

**Headline: no queue, worker, rate limit, backup change, secret, nginx, image or compose change. No migrate. The only deploy step that needs her approval is a restart plus `clear-cache`. Two things must be true before the release is called ready: the employee read-path test failed first, and the raw getdoc as an employee on dev is clean.**

### Proven from files this run

- `hooks.py` has `"Comment"` in three dicts: `doc_events` (line ~679, `grooming.refuse_side_record`), `permission_query_conditions` (~783) and `has_permission` (~821), the last two pointing at `advance_access.py`. (proven: grep)
- `check_app_integrity.py` checks that hook handlers resolve to real functions (line ~210). **A grep for "duplicate" found no duplicate-key check.** A repeated `"Comment"` key in one Python dict literal does not error; the last silently wins. (proven: grep. Not checked: whether another script does it.)
- The runbook clears the cache with `bench --site all clear-cache` (lines 229, 540). (proven: grep)
- NFR lines I can quote: whitelisted API p95 <= 500 ms; Desk HR view p95 <= 1.5 s; queries per request must be the same for 20 and 1,000 people. (proven: `nfr-budget.md` lines 54-64)

### Requirements

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-12 | **Recommend (CI gate, fail first):** one test as a real Employee user over real HTTP, on a slip that carries a held-day Comment. It asserts the note text, the author name and any Version rows are absent from: `getdoc`, `get_docinfo`, `/api/resource/Salary Slip` and `/api/resource/Salary Slip/<name>` with `_comments`, `frappe.client.get`, reportview `get`, and `Comment` get_list. Same test asserts the employee still gets own slip figures. Before the guard is written, run it and show it **red on each path** (commit first, then run). Restore, show green. | Brief's kill criterion and OPS-1/2/10. A test that only checks the Comment list passes while getdoc leaks. | False pass; the leak ships under a green run. | P1 | |
| OPS-13 | **Recommend (CI gate):** a "positive control" in the same file: HR in scope reads the note on every path above, a branch-scoped HR user still reads it, and a fresh slip really gets the held-day note. | An empty result is not a finding. Without it, a guard that hides everything also passes. | Guard hides from HR too; "HR cannot see the note" tickets. | P1 | |
| OPS-14 | **Recommend (CI gate, hooks):** a test that loads the app's `hooks` module and asserts `permission_query_conditions["Comment"]` and `has_permission["Comment"]` are each a single value, that the Employee Advance guard still works (an Advance comment is still filtered for a non-owner) and `doc_events["Comment"]["validate"]` is still `grooming.refuse_side_record`. Also assert no new second `"Comment"` literal in `hooks.py` (a short AST count, a few lines, in the existing test file). **No new script or workflow.** | A repeated dict key does not fail and `check_app_integrity.py` does not look for it (proven above). The Advance guard would drop silently. | Advance comments become readable and nobody is told. | P1 | |
| OPS-15 | **Recommend (query count):** assert the query count of a getdoc on a slip, and of the slip list, is the same for 20 slips and 200 slips as an employee and as HR. Record the number in the test as a note. | `nfr-budget.md` gate: no query inside a loop. `_comments` blanking must not add one lookup per row. | Payroll register slows with headcount. | P2 | |
| OPS-16 | **Recommend (timing, once):** time `getdoc` on a slip on the local bench before and after, as HR, and report both numbers with the date and bench name. Budget to quote: HR view p95 <= 1.5 s, API p95 <= 500 ms. **Not measured by me.** | Per-request cost in §1 was an estimate. | An unnoticed slowdown on the slip form. | P3 | |
| OPS-17 | **Recommend (post-deploy read-back on dev, as an employee):** sign in as a real employee on a dev tenant with a slip holding a note. Open DevTools, Network, and read the raw `getdoc` reply (`frappe.desk.form.load.getdoc`). Confirm and write down: (a) `docinfo.comments` is empty or absent; (b) `docinfo.versions` holds none of HR's edits; (c) the slip row has `_comments` empty; (d) `docs[0].__onload` holds no hint wording and no flag text; (e) no note text anywhere in the reply (search for the first words of the note). Then the same as HR on the same slip: note, hint flag and hint wording **are** present. Name the tenant, the image tag and the time. | A green deploy is not a landing. The page can look clean while the reply still carries the data (OPS-9, OPS-10). | Unverified release; the leak sits in the response. | P1 | |
| OPS-18 | **Recommend (post-deploy, three ways):** (1) every app container in the dev stack reports the same image tag and `.image.dev.env` holds it; (2) inside the container, `salary_slip_recovery.js` and `advance_access.py` contain the new lines; (3) OPS-17. Same three for production after main. No `assets.json` comparison needed (no bundle change, **inferred**). | `deploy-pipeline-traps` lesson 2 and 3: tags can differ per container. | Worker or backend left on old code. | P2 | |
| OPS-19 | **Recommend (also read back):** on dev, as the employee, open another employee's slip by URL and by `frappe.client.get`. Expect a plain "not found / not permitted" naming no person or amount. Also, as an Employee Advance owner, confirm the Advance comment guard still behaves as before. | Brief section 14: refusals must name nothing; Advance rule must be unchanged. | A refusal that leaks the thing hidden. | P2 | |
| OPS-20 | **Recommend (deploy steps - FOR THE USER TO APPROVE; I run none):** after the new image is live on the stack: restart the backend and workers (the compose `up -d`, bare, never a hand-list), then `bench --site <dev site> clear-cache`. For production the same on the user's separate word. Re-read: open the slip form as HR and see the hint; as employee see no Activity block. Why both: the Python hook is loaded at process start, the form's JS comes from the cached doctype answer (inferred). **Not needed:** `bench build`, `bench migrate`, nginx reload, `docker cp`. | Slice 181 changed this same JS file the same way (§2). A restart without cache clear may leave the old script. | Old script still served: no hint, empty Activity box. Harmless to data, wrong on screen. | P2 | |
| OPS-21 | **Recommend (rollback):** redeploy the previous image tag, migrations off, then the same restart and `clear-cache` as OPS-20. No data to undo (no patch, no field). Before the deploy, name the previous tag and confirm it exists **in the package the stack pulls from** (lesson 20). Time it from the run log; expect about 7 min of wasted wait from the `bench version` loop (lesson 22; **measured 22 Sep, not today**). | Production pulls only during a deploy. A rollback tag that does not exist is no rollback. | Longer exposure while the leak is open. | P2 | |
| OPS-22 | **Recommend (timing of release):** ship to production **before** DTC runs its first payroll or Grace turns held days on, because no production slip holds a note today (**given** by the brief, 7 of 7 sites; **not checked by me**). Do not deploy during a payroll run or a Deploy workflow already running. Check `gh run list` for a Deploy already in progress first. | The leak becomes real on the first note. A mid-run restart interrupts a slip job. | A note written before the guard lands. | P2 | |
| OPS-23 | **Recommend (monitoring after deploy):** no new alert. For one week, the person releasing reads the existing error log on the stack for `PermissionError` or tracebacks mentioning `advance_access` or `salary_slip`, and the "HR cannot see the note" ticket tag. Note: our own SEC-391 finding says security refusals were never logged, so **absence of a log line is not proof of no refusal** (not rechecked). | One new failure mode (the guard throwing for HR). Existing logs cover it; a new stack would not be proportionate. | HR hits an error and tells support first. | P3 | |
| OPS-24 | **Recommend (guard must fail closed, not break HR):** an error in the new Comment or `_comments` hook for a non-HR user hides the data; for HR it must not raise. A slip with no employee link defaults to hide. Test both. | Brief section 16. A hook that raises on every Comment read breaks the whole Desk timeline for every doctype, not only slips. | Timeline errors on every document type in Desk. | P1 | |
| OPS-25 | **Consider:** the hint wording is read from the server for HR only (OPS-7). Add one assertion to OPS-12: the string "visible to HR only" appears in the employee's getdoc reply **zero** times and in the shared JS file zero times. A plain text search of the file, no new script. | Keeps OPS-7 from regressing. | Hint wording reaches the employee's browser. | P3 | |

### Queue, rate limit, backup, secret, retention

| Need | Answer | Label |
|---|---|---|
| Queue or worker | **None.** Read-time hooks only. | inferred (depends on the design) |
| Rate limit | **None.** No new endpoint. The existing endpoints keep their limits. | inferred |
| nginx route rule | **None.** | inferred |
| Backup or retention for new data | **None.** No new data. The stored Comments and `_comments` stay exactly as they are (hide-on-read, no clearing patch, OPS-4). Existing retention rules are untouched. | inferred |
| Secret or credential | **None.** No outbound call, no key. | inferred |
| Image or compose change | **None.** Code change inside the existing app. | inferred |
| Disk headroom check | Standard pre-pull gate only (lesson 16). Nothing extra. | n/a |

### Open points for the engineer (not blocking this section)

1. OPS-1 and OPS-2 stand: show, with a failing test, whether the form loader skips the Comment hook. If it does, the fix is a server-side cut in the form-load path, not the Comment hook alone. **How** is the engineer's call, not mine.
2. If the cut has to override a whitelisted method, `override_whitelisted_methods` (hooks line ~1161) is a one-owner dict too. Same single-owner test as OPS-14.
3. Realtime ping, print/PDF, and the ESS Pay screen remain **not checked**; the engineer to read them at the strategy gate.

### Subtract pass

Removed from my first draft: a new alert or dashboard, a script that scans every doctype for comment leaks, a migration-rehearsal copy (no migrate), an nginx test (no nginx change), and a separate `assets.json` comparison (no bundle). Merged the three "read the raw reply" ideas into OPS-17. Removed nothing else; each kept row guards a path where a green run could still hide the leak.

## §4 Strategy - 18 Dec 2026

Read: worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, HEAD be2194595. Files read: `00-impact-analysis.md` (whole), this file §1-3, `deploy/Dockerfile` (grep), `.github/workflows/ci.yml` (grep), `scripts/ci_test_part.py` (head), `scripts/check_app_integrity.py` (grep), `hooks.py` (grep: `override_whitelisted_methods` at line 1171, `doctype_js`). **No bench, container, dev or production touched. No Frappe source opened by me this run.** Frappe-behaviour lines rest on the engineer's reading (a176-bench, v16.35.0) and are **given**, not re-run by me.

**Headline: no image, Compose, nginx, queue, patch or migrate change. Safe to build. Three things the release plan must carry: (1) every app container, workers included, must be on the new tag, because a worker on the old image keeps writing `_comments`; (2) old `_comments` values are no longer covered by "hide on read", so they must be counted before each deploy; (3) a Frappe upgrade can break the wrappers without failing a signature test.**

### Proven this run (files)

- Frappe is pinned in two places, both `v16.35.0`: `deploy/Dockerfile` line 50 (`ARG FRAPPE_TAG`) and `ci.yml` line 475 (`FRAPPE_TAG`; line 596 runs `bench init --frappe-branch "$FRAPPE_TAG"`). A bump must change both. The CI cache key includes the tag (line 511), so a bump forces a cold 15-25 min build (ci.yml comment, line ~502).
- `hooks.py` already has one `override_whitelisted_methods = {` (line 1171) with a "ONE dict" warning. `check_app_integrity.py` checks that handler paths **resolve** (line 210 onward). It does not check duplicate keys (my §3 grep). Not checked: whether it reads `override_whitelisted_methods` entries; it names hooks "handlers" and I did not open the loop.
- A new test file needs no CI edit: `ci_test_part.py` gives an unlisted file the median weight (its docstring). Not checked: that `test_slip_notes_186.py` is picked by discovery; one `--list` run proves it.
- The Docker image holds more apps than a176-bench may: `deploy/Dockerfile` line 4 lists frappe, erpnext, india_compliance, crm, frappe_whatsapp, payments, lms and ours.

### Install order

1. **Local** (own test stack, engineer asks first): commit failing tests, show red, build, green. Nothing to install.
2. **dev**, on her word: normal Deploy. Order that matters, all **for the user to approve, I run none**: image built and tag in `.image.dev.env` -> bare `docker compose up -d` (never a hand-list) -> `bench --site <dev site> clear-cache` -> read-back (OPS-17).
3. **main**, on her separate word, outside a payroll run and with no Deploy already running (OPS-22).

No migrate is needed. **Inferred:** the plan writes nothing at deploy. The three new `doc_events` and the wrappers run only when a request or job arrives. The one runtime write (`db.set_value(... "_comments" ...)`) happens per Comment or Communication, inside the caller's own transaction. If the deploy runs `migrate` as it does today, it does nothing new for this slice.

### Image and Compose

None. No new container, volume, env var, secret, port, queue or worker. Rollback is the previous tag with migrations off (OPS-21), and there is nothing to undo in data.

### What the deploy must still get right (specific to this slice)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-26 | **Recommend:** after deploy, show **every** app container (backend, all workers, scheduler, socketio) on the same tag, and `docker top` shows the process alive (lessons 2, 15). Write the tags down. | The `_comments` clear runs in whichever process saves the Comment. The held-day note is posted by a job (`held_day.refresh_draft_slip`, per the engineer), so a **worker on the old image keeps writing `_comments`**, and the employee can read it. The backend alone being new is not enough. | One stale worker re-opens D4 for every machine-written note. | P1 | |
| OPS-27 | **Recommend:** count Salary Slips with a non-empty `_comments`, **read-only, before each deploy** (dev tenants now, production on the release day), and write the number. Do not rely on "0 on 7 of 7" from 08. | D-6(a) stops new copies. It does not hide old ones, so an old value is still readable by the employee through a list read. 08 is dated; a note can be written before release. Not checked by me: dev and local counts. | An old note leaks under a green run. OPS-17(c) would show it only for the slip you happen to open. | P1 | |
| OPS-28 | **Recommend:** if OPS-27 is not 0 anywhere, a one-time clear of `_comments` on those slips is a **separate data step for her word**, not a patch in this slice. **Inferred:** it loses nothing, because the Comment rows stay and `_comments` is only a copy of the first ~97 characters. Say so to her; she decides. | A data write on a live tenant. Engineer's Q-5 already asks this for dev. | Leak stays, or an unapproved overwrite. | P2 | |
| OPS-29 | **Recommend:** the restart + `clear-cache` of OPS-20 also covers the wrappers: Python overrides load at process start (inferred). The employee with the slip open keeps a live room until reconnect (engineer's risk row); the restart drops sockets. Do it in a quiet hour. | Overrides are read once per process. | Old behaviour served by a process that never restarted. | P2 | |

### CI gates

| Gate | View | Label |
|---|---|---|
| **10 wrappers, signature pin** (`inspect.signature` of each wrapper equals Frappe's original) | **Keep. It is the right size** (one loop). It runs against the Frappe that CI installs, which is the pinned `v16.35.0`, so it fails only when someone bumps `FRAPPE_TAG`. That is the point: the bump goes red *before* deploy. | inferred |
| **Wrapper path really ours** (new, ~5 lines): for each of the 10 dotted paths, `frappe.get_hooks("override_whitelisted_methods")[path]` is a list of exactly one entry and it is ours | Needed. A second app in the image (crm, lms, payments, whatsapp) setting the same name would silently win or lose. The engineer proved this only in a176-bench; the image has more apps. | inferred; **a176-bench app list not compared with the image list: not checked** |
| **Hooks single dict** (AST): one literal each for `override_whitelisted_methods`, `doc_events`, `permission_query_conditions`, `has_permission`, `doctype_js`; inside `doc_events`, one literal each of `"Salary Slip"`, `"Comment"`, `"Communication"`, `"Document Follow"`; `doc_events["Comment"]["validate"]` still `grooming.refuse_side_record`; each `Comment` guard key a single value | Agree with the engineer's plan (AC-27). **Add the `doc_events` key counts**: the new `on_update` on Comment is a second key in an existing nested dict, and a repeated `"Comment"` literal drops `grooming.refuse_side_record` silently. | proven risk (file comments at line 152, 1169 show it has bitten before) |
| **Employee read-path tests** (OPS-12/13/17, AC-11 to AC-18, over real HTTP, red first, positive control) | Agree entirely. This is the control. Run through `ci_test_part.py --list` once to prove the file is in a part. | given |
| **Other doctypes unchanged** (AC-16, AC-29) | Agree. A bug in a wrapper hits every Desk form (engineer's own reliability row). | given |
| **A log line really lands** | Engineer moves AC-50 to `access.log_refusal`. Agree, with one condition: our memory says every `security.log` was 0 bytes (ALV-391). The test must read the written line back, not call the function. Not checked whether that is fixed. | not checked |

No new script, workflow or scanner.

### Frappe upgrade: what happens to the wraps

- **Signature changes:** the pin test fails in CI. Good.
- **Body changes with the same signature** (a new key in `docinfo`, a new timeline reader, a new route that calls `get_docinfo`): **the pin test stays green and the leak can reopen.** The engineer's allow-list scrub drops unknown `docinfo` keys, which covers the first case. A new reader is the "R1 family" the engineer already lists as accepted. Honest limit, not a defect in the plan.
- **Recommend (Consider, P3):** one sentence in the comment beside `ARG FRAPPE_TAG` in `deploy/Dockerfile` and `ci.yml`: "slice 186 wraps 10 Frappe methods; re-read `slip_notes.py` against `load.py`, `save.py`, `activity.py`, `realtime.py` on any bump, and re-run the employee read-path tests." Cost: two comment lines. It beats a new process. I would not add a version-equals assertion; the comment and the pin test are enough.
- **Version pinning:** nothing new to pin (no new app). Frappe stays `v16.35.0` in both places. A bump is a separate slice.

### Where I agree and disagree with the engineer

| Point | Engineer | DevOps view |
|---|---|---|
| Rung: new code extending existing hooks; no field, DocType, patch, job | Build it | **Agree.** Cheaper rungs rejected correctly. Matches my §1. |
| D-6(a): stop writing `_comments` on Salary Slip | Recommend (a) | **Agree**, and it **supersedes my OPS-4 and OPS-2** ("hide on read"). (b) needs 8 wrappers and a list hole. **But** (a) leaves old values readable; that is OPS-27/28, which the engineer notes but does not gate. |
| 10 wrappers, 4 new doors (D8-D11) | In, pin test | **Agree.** Each door carries the note to someone who must not have it. The pin test is not enough alone; add the path-is-ours check above. |
| Test stack is its own, not a176-bench | Will ask first | **Agree.** Shared bench mounts stale main. |
| No cache of the rule, no clearing patch, no scanner | Removed | **Agree.** |
| Clear fails -> whole save rolls back ("fails closed") | Same-transaction write, unlikely | **Partly agree.** Fine for one slip. A rollback inside a batch job that posts notes for many slips is how the Grace draft-slip job once stalled silently (memory, not re-checked). Test AC-43 must cover a batch where one clear fails, and the failure must be visible. |
| Timing | AC-56 measure before/after | **Agree**; OPS-16 stays. Not measured by anyone yet. |
| Release | Steps left to Surbhi | **Agree.** I add OPS-26 to OPS-29. |

I disagree with nothing in the design. The two additions are about the **release**, not the code.

### Not checked (so nobody reads silence as a pass)

- Dev and local `_comments` counts. Production count only as given by 08.
- Whether other apps in the image override the 10 names.
- Whether `check_app_integrity.py` reads `override_whitelisted_methods`.
- Which process posts the held-day note on each stack.
- That `access.log_refusal` writes anything today.
- `getdoc` timing.

### Subtract pass

Removed from my draft: a Frappe version-equals assertion, a CI job that greps Frappe's source on every run, a pre-deploy script for the `_comments` count (one read-only count by hand is enough), and a Compose or worker-count note (no change). Kept OPS-26 to OPS-29 because each names a way a green deploy still leaves the leak open.

---

## §5 Release readiness - 18 Dec 2026

**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, HEAD `2211d35ab` (round 2 PASS). `origin/dev` = `7ee584dbf`, `origin/main` = `c32980dca` (fetched today). Merge-base with `origin/dev` = `b11d421a5`. Deploy workflow read from `origin/dev:.github/workflows/deploy.yml` (a copy in the scratchpad). Frappe source read on container `a176-bench` (v16.35.0, same as the `FRAPPE_TAG` pin). **I touched no deploy, no push, no site. I did not rebase the slice branch.** No dev or production server was read by me; production facts below are from `08-production-checks.md` and are **given, not re-checked**.

### The answer first

**Ready to go to dev once she says so. No P0 or P1 from me.** Three things she should know before saying it, in order of weight:

1. **The dev push will also carry an unrelated nginx change onto the shared nginx.** `origin/dev` holds commit `45cb539e2` ("grace.alvoraa.co answers 410", +29 lines in `deploy/nginx.conf`). It is **not in `main`** and not part of slice 186. The dev deploy writes that file and restarts the one nginx that also serves production. The deploy's nginx parse gate runs first (`check_nginx_parses.sh`), so a bad file would stop the deploy, not break the proxy. But the change goes live on the production proxy at the dev deploy, not at the main release. **P2: she should know that, because it is her own 18 Dec change and it may be meant to wait.** (OPS-30)
2. **No migrate is needed by this slice, but the pipeline runs one anyway** (automatic deploys always do: `migrate=true` in the Plan job, then `bench --site all migrate` and `clear-cache`, with every site in maintenance mode). It does nothing for this slice. Every dev tenant is at 503 for the length of that migrate. Normal for this repo; it is not new.
3. **The rollback has no data to undo, but backups cannot be restored (ALV-720, 18 Dec).** That does not matter here because rollback is "previous image, migrations off". It matters only if someone suggests "restore the backup" instead. Do not.

### What I checked (proven = I ran it today)

| Check | Result | Label |
|---|---|---|
| Files changed outside `docs/` (slice vs merge-base) | 6: `advance_access.py`, `hooks.py`, `overrides/salary_slip.py`, `public/js/salary_slip_recovery.js`, `slip_notes.py`, `tests/test_slip_notes_186.py`; plus one line in `.claude/context/ux-learnings.md` | proven (`git diff --name-only`) |
| Schema, DocType JSON, fixture, `patches.txt`, Dockerfile, workflow, compose, nginx | **None changed.** `git diff` of `patches.txt` is empty | proven |
| Hooks added | `override_doctype_class["Salary Slip"]` (1 new key), 10 `override_whitelisted_methods`, `doc_events` on Comment, Communication (a new `on_update` each) and Document Follow (new key `validate`), `Salary Slip.onload` turned into a 2-item list | proven (read the diff) |
| Trial merge, slice tip into `origin/dev` | **Clean, no conflict** (`git merge-tree --write-tree`, exit 0, tree `64cff2d4c`) | proven |
| Trial merge into `origin/main` | **Clean** (tree `78fa98c78`) | proven |
| Do the 7 commits that `origin/dev` has and the slice lacks touch `hooks.py`, `advance_access.py`, `salary_slip_recovery.js` or `overrides/`? | **No.** They are tests, a docs/decisions commit, a joiner-link UI tweak and the nginx change | proven (`git diff --stat`) |
| "Other sessions changed `on_login` and System Settings `validate` in `hooks.py`" | **I could not find that anywhere that matters here.** Both entries (`on_login` line 27, `"System Settings"` line 170 on `origin/dev`) already exist unchanged between the merge-base and `origin/dev`. No unmerged branch dated 15-18 Dec changes `hooks.py` against `origin/dev`, and none of the 141 worktrees has an uncommitted `hooks.py` change. If a session holds that edit somewhere I did not look, it is unpushed; when it lands, it needs its own trial merge | proven for what I listed; **not checked:** anything not committed or in a registered worktree |

**Caveat on the trial:** `merge-tree` merges the two tips. A real `git rebase` replays the six slice commits one at a time. With no incoming change to any file the slice edits, I expect the same result, but that is **inferred**, not run.

### CI gates on the merged tree (a copy of tree `64cff2d4c` exported into `/private/tmp/claude-501/s/491756322270/scratchpad/trial`; I read each exit code and last lines, because my first attempt ran nothing and printed exit 127)

| Gate | Result |
|---|---|
| `check_app_integrity.py` (1291 checks; handler paths resolve, so all `slip_notes.*` hook strings exist) | pass. It skipped the doctype-shadowing part: no bench here |
| `check_api_paths.py --max 0`, `check_design_system.py`, `check_undefined_js.js`, `check_brand_spelling.py`, `check_min_app_version.py`, `check_email_template_overrides.py`, `check_version_pins.py` (Frappe still `v16.35.0`), `check_portal_assets_gate.py` | all pass |
| `check_tracked_keys.py` | pass (run on the slice worktree, since the export is not a git repo): 4369 files, no key |
| `check_scope_traps.py` | **fails here, and fails the same on a plain export of `origin/dev`.** Cause: this Mac's Python 3.9 cannot parse one hrms file. Not caused by the slice. Not run on a newer Python (none on this Mac). CI will give the real answer |
| **Override uniqueness** (my own AST pass over the merged `hooks.py`, same idea as the test's gate) | one literal each of `override_whitelisted_methods`, `doc_events`, `permission_query_conditions`, `has_permission`, `doctype_js`, `override_doctype_class`; **no duplicate key** in `override_whitelisted_methods` or `override_doctype_class` |
| **`doc_events` key gate** (same pass) | `Salary Slip`, `Comment`, `Communication`, `Document Follow` each appear **once**; `Comment.validate` is still `grooming.refuse_side_record`; `Salary Slip.onload` is the two-function list |
| The slice's own pin and hooks tests (`test_slip_notes_186`), the neighbours | **Not re-run on the merged tree.** They need a bench. 04 round 2 has them green on a176 on the pre-merge code (53 of 53 plus neighbours). **They must run once on the merged code before the push** (step 2 below) |
| Does CI pick up the new test file? | **Not checked** by me. `ci_test_part.py --list` would prove it (my §4 note). Cheap; the engineer can run it |

A gate that cannot fail is not a gate: my AST pass and the scripts are static reads of the file as merged. I did not break-test them. The slice's own tests were break-tested by the engineer and the tester (03, 04).

### Does it need `bench migrate`? Does it need `bench build`?

- **Migrate: no.** Nothing it adds needs the database changed (no field, DocType, patch, fixture). **Proven** from the file list and the empty `patches.txt` diff. The pipeline will run `migrate` regardless; nothing in the slice depends on it. **No dry run on a copy is needed for this slice.** `REHEARSAL.md` exists for patches and schema; there are none. A dry run would cost a restore from a backup that cannot be restored today (ALV-720) and would prove nothing about this change. **Recommend: skip it, and say so in the release note.** One caution: the only runtime write is `db.set_value("Salary Slip", ..., "_comments", ...)` for a note on a slip, in the caller's own transaction. That is forward-only row work, not a migration.
- **Build: no.** `salary_slip_recovery.js` is a `doctype_js` file (`hooks.py` line 135 area: `"Salary Slip"`). Frappe v16.35.0 reads such a file **at request time** from the app folder inside the image (`frappe/desk/form/meta.py`, `get_code_files_via_hooks` -> `get_app_path` -> `read_file`, read on a176-bench) and sends it inside the `getdoctype` reply. It is **not** a built bundle and **not** served from `/assets/`. So the sites-volume `assets.json` trap does not apply to this file. **What it does need:** `clear-cache`, because the doctype's `__js` is cached in Redis; the deploy already runs `bench --site all clear-cache`. Browser side: **not checked** whether Desk caches `getdoctype` in the browser; an employee or HR tab already open keeps the old JS until reloaded. A hard refresh settles it.
- The image's own assets step (`refresh_bench_files.sh`, `materialise_assets.sh`, the portal asset gate) run as usual and are unaffected.

### Rollout, local -> dev -> main

Each step forward is **her explicit word**. I run none of it.

**Step 0 - local, before any push (engineer, no server)**

1. `git fetch origin dev`, then rebase the slice onto `origin/dev` (`7ee584dbf` at time of writing). Say aloud that seven commits and `deploy/nginx.conf` came in; read the incoming diff (CLAUDE.md §1).
2. On the engineer's own test stack, not a176's shared state: run `test_slip_notes_186`, `test_recovery_limit_181`, `test_advance_access_095`, `test_salary_slip_history_487` once on the rebased code. Run `scripts/ci_test_part.py --list` and look for `test_slip_notes_186`. **Recommend** also running `check_app_integrity.py` with a bench (`BENCH_APPS_PATH` set), so the doctype-shadowing check runs.

**Step 1 - read-only counts on dev, before the push (FOR THE USER TO APPROVE; she said dev reads only when she asks)**

Per dev tenant, SELECT only, counts only, from `docker exec devstack-backend-1` (the container name is from the deploy's own comment, **not re-checked by me**):

```
bench --site <dev site> mariadb -e "SELECT COUNT(*) AS slips_with_note_copy FROM `tabSalary Slip` WHERE IFNULL(`_comments`,'')<>'';"
bench --site <dev site> mariadb -e "SELECT COUNT(*) AS follow_rows_on_slips FROM `tabDocument Follow` WHERE ref_doctype='Salary Slip';"
```

(OPS-27 and AC-35, rows.) The `ref_doctype` column name on Document Follow is **inferred from Frappe, not read by me**; if the query fails, read the column list first.

**Step 2 - push to dev (her word, "push to dev")**

- A push to `dev` runs **Build Image**, then the **Deploy** workflow automatically. **Deploy runs the copy of `deploy.yml` on `main`, not on `dev`** (lesson 14). This slice does not edit the workflow, so it does not matter here.
- The deploy does, in this order (read from the file): nginx config gate, fetch and `git checkout --detach origin/dev` on the server, nginx parse test of the file on disk, pin file `.image.dev.env` written, pull, `refresh_bench_files.sh`, bare `up -d --remove-orphans`, wait for `bench version` (the 60-turn loop; **about 7 min wasted, measured 6 min 54 s on 22 Sep, not re-measured**, lesson 22), maintenance on, `premigrate_rename` per site, `bench --site all migrate`, `bench --site all clear-cache`, maintenance off, nginx restart, `materialise_assets.sh`, smoke test, portal asset check. **Expect about 15 to 25 min end to end; estimate, from the 7-min loop plus the migrate, not timed today.**
- Do not stack a second push on a running deploy (the deploy group never cancels, but CLAUDE.md says one push at a time). Do not "pause" by disabling the Deploy workflow: a failed deploy still writes nginx and restarts it (lesson in my brief).
- **Nothing to type by hand.** The commands the workflow runs are the ones above; I list no `docker cp`, `bench build`, `nginx -s reload`. If she wants a manual re-run: `gh workflow run Deploy --ref dev` with environment `dev` and the tag. **For the user to approve.**

**Step 3 - post-deploy checks on dev (read-only; FOR THE USER TO APPROVE the ones that read a tenant)** - see the table below.

**Step 4 - her test on dev, then her word "push to main"**

- Release outside a payroll run, no Deploy already running, and **before DTC runs its first payroll or Grace turns held days on** (OPS-22). Both facts are from memory (DTC runs no payroll from Alvora as of 11 Dec; held-day switch status not re-read). **Not checked today.**
- `main` is `c32980dca` today, which already holds the 18 Dec release (the four Deploy runs for that SHA on `main` all finished green today, read with `gh run list`). **A green deploy is not a landing**, so I do not claim the production image tag. I **infer** production runs `prod-c32980d` and I **have not seen it**. Read the real tag from `deploy/compose/.image.env` on the day.
- Before the main deploy, repeat the step-1 counts on **each of the 7 production sites** and write the numbers. 08 says 0 on 7 of 7 (dated 18 Dec, on image `prod-b1ba19e`).
- Production's deploy is the same workflow, with `ENV_NAME=production`, pin file `.image.env`, project `compose`. There is **no human approval prompt** unless the `production` environment has one (lesson 18). Starting it is the gate.
- The nginx file is shared: if the dev deploy already put it live, the main deploy re-applies the same file. Nothing new, but the parse gate runs again.

### Post-deploy checks (dev first, again on production)

| # | Check | How | Expect |
|---|---|---|---|
| 1 | **One tag everywhere.** Every app container (backend, every worker incl. `worker-long`, scheduler, socketio) reports the **same tag** | `docker ps --format '{{.Names}} {{.Image}}'` for the stack, then `docker top <container>` for each worker; `rq:workers` registration and heartbeat | one tag; each worker has a live process. A worker on the old image **keeps writing `_comments` and keeps the held-day note readable by the employee** (OPS-26) |
| 2 | **Three-way landing.** Pin file, container, file | pin file holds the new tag (`.image.dev.env` on dev, `.image.env` on production); `docker inspect` of the backend names the same image; inside the container `grep -c slip_notes /home/frappe/frappe-bench/apps/alvoraa_portal/alvoraa_portal/hooks.py` is above 0 and `salary_slip_recovery.js` contains `alvoraa_slip_notes_wrapped` | all three agree. **The path inside the image is inferred from a176's layout, not read on the server** |
| 3 | **Employee raw read** (OPS-17, OPS-19): sign in as a real employee with a slip that holds a note; read the raw reply of `frappe.desk.form.load.getdoc` in DevTools, then `frappe.client.get` for another employee's slip | no note text, no author, no history in the reply; second call refused with no name or amount; `_comments` empty or absent | pass = all three. **A page that looks clean proves nothing** (OPS-9) |
| 4 | **HR positive control**: sign in as HR in scope, open the same slip | notes and history visible; the line "Notes here are visible to HR only. The employee cannot see them." shown once | an empty result for HR is a **fail**, not a pass |
| 5 | **A new held-day note really lands**, and is HR-only | on dev, let the job post one (or HR add a note); read it as employee (check 3) and as HR | HR sees it, the employee does not |
| 6 | **Payroll run does not stop** for a payroll-role user | on dev, a made-up payroll user with "Auto follow documents that you create" on runs a Payroll Entry | slips created, Payroll Entry Submitted. Round 2 proved this on a176; this is the real-stack repeat. **Needs her word to create test data on dev** |
| 7 | **Existing guard unchanged**: an Employee Advance note is still hidden from the employee | same raw read on an Advance (`advance_access.py` was edited) | same as before the deploy |
| 8 | **AC-35 / OPS-27 counts again after deploy** (read-only, per tenant), see next section | | same or lower than before |
| 9 | Error log | Desk Error Log, last hour, filter `slip_notes`, `advance_access`, `FollowRefused`, `PermissionError` | none that name a slip or person |

### AC-35: users with auto-follow on, per tenant (read-only, FOR THE USER TO APPROVE; I run none)

Why it matters: a user with Document Follow and "Auto follow documents that you create" on, and a payroll role but no HR role, would **stop a payroll run** without the override. With the override, the follow is refused and the slip still saves. So the count is a **risk size**, not a blocker. 08 already shows 0 Document Follow **rows** on slips on 7 of 7 sites; this asks the other question: **how many people are set up to create one**.

The user-setting names are real, read from `frappe/core/doctype/user/user.json` on a176-bench: `document_follow_notify`, `follow_created_documents`, `follow_commented_documents`. That they are plain columns on `tabUser` is **inferred**, not read in a database.

```
# one tenant at a time, SELECT only, counts only (no names)
bench --site <site> mariadb -e "SELECT
  SUM(document_follow_notify=1) AS follow_on,
  SUM(document_follow_notify=1 AND follow_created_documents=1) AS follow_on_and_auto_on_create,
  SUM(document_follow_notify=1 AND follow_commented_documents=1) AS follow_on_and_auto_on_comment
FROM tabUser WHERE enabled=1 AND user_type='System User';"
```

On dev: container `devstack-backend-1`, every dev tenant. On production: container `compose-backend-1`, the 7 sites in 08 (alvoraa.co, dtc, grace, aahr, demo, teemac, tft), and say the date. **The user setting is on by default only if a tenant's admin switched it on; I do not know the default on these tenants.** Reading the number first costs one query per site. Non-zero is **not a stop**: the override handles it (round 2 proof) and the Document Follow guard refuses an unsuitable follow. Write the numbers into 08.

### Rollback

- **What it is:** redeploy the previous image tag with **migrations off**. Read it from `.image.dev.env` / `.image.env` **before** the deploy and write it down. The workflow keeps `$PIN_FILE.before-deploy` during the run (read in the file); it is removed on success, so do not rely on it afterwards.
- **Exact command, FOR THE USER TO APPROVE (I run none):** `gh workflow run Deploy --ref main` with inputs `environment` = `dev` or `production`, `image_tag` = the previous tag, `image_package` = `alvoraa-app`, `run_migrations` = `false`. (`--ref main`, since the workflow that runs is main's.)
- **Does the tag exist where it is pulled from?** I tried to list `alvoraa-app` versions with `gh api` and got nothing back (no permission or no listing; I **could not check** it). **Inferred** to exist for production: four Deploy runs on `main` at `c32980dca` finished green today, and a green deploy pulled that tag. **Check on the day** that the tag you name is in `alvoraa-app`, not `hr-app` (the old public package, lesson 17, 20).
- **Time:** about 7 min of the `bench version` wait, plus restart. **The last measured figures are 6 min 54 s (dev) and 7 min 09 s (production) on 22 Sep; not re-measured today** (lesson 22).
- **What stays after a rollback:** the `_comments` values cleared since the deploy stay cleared (the Comment rows are the source of truth, per the engineer; nothing is lost). Slips saved with the new class are plain Salary Slips after rollback. No row needs to be put back.
- **If rollback itself is slow:** the nginx file is separate. If the nginx change (OPS-30) is the problem, roll back the file by a commit on `dev`, not by touching the container.
- **Do not** restore a backup (ALV-720: backups cannot be restored).

### Monitoring and capacity

- **No new alert, container, queue, job or worker.** Nothing new to run at 2am. Run cost: none measurable. **Measured (04, her tester, a176, in-process, 40 calls, 18 Dec):** HR `getdoc` median/p95 35.8 / 39.6 ms stock, 39.4 / 43.7 ms ours (about +4 ms); budget 1.5 s. Query count 16 (employee), 21 (HR), **equal at 21 and 201 slips**. In-process, not HTTP, not production data. The engineer's own run was 27.3/29.2 and 30.6/33.0 ms.
- Month-end: the new code adds one role test per `getdoc`, `Comment` list and `Communication` list. For an employee the role test fails first, no extra query (03). For month-end payroll, the extra work is one `_comments` clear per note posted, inside the existing save. **Estimate: negligible**, not measured under a real payroll run.
- For one week after the production deploy, whoever releases reads the Error Log daily for the strings in check 9 (OPS-23). If a worker log shows `FollowRefused` more than once per payroll run, someone has an auto-follow setting worth looking at; it is handled, not a fault.
- **A Frappe upgrade can silently reopen this.** The pin test fails if a wrapped method's signature changes, but not if a body changes. Comment lines beside `ARG FRAPPE_TAG` in `deploy/Dockerfile` and `ci.yml` remain my P3 recommendation (§4). **Still open.**

### New rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-30 | **Recommend:** tell her before the dev push that `origin/dev` holds the unreleased `grace.alvoraa.co -> 410` nginx change (`45cb539e2`) and that the dev deploy makes it live on the shared nginx, which serves production too. Ask whether it should go now. If not, the dev push for slice 186 waits, or the nginx commit is moved off `dev`. | One nginx serves both environments (lesson 13). The parse gate stops a broken file; it does not stop a valid file that is not yet wanted. The commit says Grace's sync computer keeps `/api/` through one allowed address; whether the machine really posts from it is **not checked by me**. | Production's proxy changes at a dev deploy, not at a release she chose. | P2 | |
| OPS-31 | **Recommend:** before the push, rebase, then run the slice's own tests and the four neighbours once on the rebased code on a clean stack, and run `ci_test_part.py --list` to see the test file is in a CI part. | I proved the merge is clean and the static gates pass; I did not run the bench tests on merged code. | A pin test or hook gate that was green before the rebase and red after, found by CI instead of locally. | P2 | |
| OPS-32 | **Recommend:** skip the migrate rehearsal for this slice and write that in the release note, with the reason (no schema, no patch, no fixture, `patches.txt` unchanged, backups unrestorable). | A rehearsal here proves nothing and needs the broken restore. | Time. | P3 | |
| OPS-33 | **Recommend:** run the AC-35 counts above on dev now and on the 7 production sites on release day, and add the dated numbers to `08-production-checks.md`. | Sizes the number of people who rely on the `Salary Slip` override. | Not knowing how many payroll users this change is quietly protecting. | P3 | |
| OPS-34 | **FYI:** this change is `Tier 1` (permissions, personal data). Per `usage-discipline.md` the reviewer and security verification are separate steps; I am neither. The release is not "ready" until `05` (review) and the security verification exist. **Proven by `ls` today:** the slice folder holds `04-test-report.md` and `08-production-checks.md` but no `05-*` (review) or `06-*` (security) file. They may live elsewhere; I did not search. | The folder listing has no review or security artifact. | Releasing past a gate. | P1 if truly absent | |

### Not checked (so nobody reads silence as a pass)

- Server state of dev or production: current image tags, disk headroom, container health, worker registration. I read no server.
- Whether `alvoraa-app` holds the rollback tag.
- Whether Desk caches `getdoctype` in the browser.
- Whether anything unpushed in a session I cannot see changes `hooks.py`.
- Bench tests on the merged code.
- `check_scope_traps.py` on a Python that can parse hrms.
- Whether other apps in the image override the 10 wrapped names (a176 check only; image has crm, lms, payments, whatsapp).
- `AC-37` and `AC-39` in a real production-like browser: 04 round 2 passed the 12-load gate on a176; Hindi, dark theme, phone width not checked.

### Subtract pass

Removed from this section: a migrate rehearsal (nothing to rehearse), a separate `bench build` step (not needed for a doctype JS file), a new alert, a new rollback script, a pre-deploy count script (the SQL by hand is enough), and a re-statement of the engineer's tests. Kept every row above because each one names a way a green run still leaves the leak open or the proxy changes unannounced. Nothing else removed.
