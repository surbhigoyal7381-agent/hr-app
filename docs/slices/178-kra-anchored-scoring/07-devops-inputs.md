# 07 · DevOps inputs — slice 178 (ALV-669, KRA-anchored scoring)

Author: `hrms-devops-engineer`. Advice only. Every Decision cell is left blank for Surbhi.
Risk tier: 1 (changes how the appraisal score is worked out).

## §1 Brief — 14 Dec 2026

**What I read:** `origin/dev` at `d904915fd` (fetched 14 Dec), files read with `git show`, no
checkout and no container touched. Story: `docs/product/stories/ALV-669-kra-weights-and-kpi-rollup-story.md`.
**What I did not read:** any bench, dev or production site. Nothing live was checked.
Nothing was changed on disk except this file.

### Headline

**No red flag stops this slice. It adds no container, queue, job or cache.** The cost to run is
close to zero. Three things need an answer before the build (OPS-1, OPS-2, OPS-3), and two of
them need a read-only look at production that only Surbhi can approve.

### What changes to run (all labelled)

| Question | Answer | Label |
|---|---|---|
| Where does today's single weight pool live? | `_apply_kpis_to_appraisal` (`performance_api.py` line 1517) calls `_scored_items`, then throws unless item weights total 100 (`TOTAL_WEIGHTAGE`). Called from `hr_generate_appraisals` (2860), `sync_appraisal_from_kpis` (1210), `submit_appraisal` (1574), and `demo/pp_jewellers/seed_performance.py:390` | proven (read) |
| Do review copies carry a KRA? | **No.** `Alvoraa Review Item` has `weightage`, `manager_rating`, `attainment_pct`, no `kra`. A new field is needed (story rule 12) | proven (read the doctype JSON) |
| Does a KPI know its KRA? | No. `KPI` has `individual_goal` (link to its objective); `Individual Goal` has `kra`. So KPI → objective → KRA is a join, not a column | proven |
| Does the cycle say which maths it uses? | No such field today. A "cut-over mark" is a new field on `Appraisal Cycle` | proven (hrms cycle JSON has no such field in the base file; I did not check for existing custom fields on a live site — not checked) |
| Template totals | `Appraisal Template.validate` rejects a save unless KRA % totals exactly 100 (`mixins/appraisal.py` line 9-16). So a template saved normally totals 100 | proven (read) |
| Existing `Individual Goal.progress_pct` | Set by `recalculate_progress` (goal.py) from approved evidence only, capped 100 | proven |
| Hourly job | `scheduler_events.hourly` runs `recalculate_all_progress`, which loops every goal with `status Active` and `docstatus 1`, one `get_doc` + `save` + `commit` each | proven (read `hooks.py`, `scheduled_jobs.py`) |

### Run cost

- **New running parts: none.** No container, volume, queue, worker, nginx rule or dependency.
  (Estimate: zero extra monthly cost. Based on the design having no new moving part.)
- **Migration:** adds two fields (review-copy `kra`, cycle model mark). Adding a column to a
  small table is a seconds-long `ALTER`. Estimate, not measured. Tables are small: NFR budget
  volume is 1,000 employees × about 8 items. **Not timed. I would time it on a copy (OPS-6).**
- **Recompute cost per change:** one objective's measures, then that person's objectives under
  one KRA, then that person's KRAs. Roughly 8 to 20 rows per person (NFR budget: 8 median,
  20 ceiling). That is a handful of rows, **if** written as one grouped read. It is
  expensive only if written as a read per row. Estimate.
- **Recompute at about 1,000 employees:** the story says recalculate on approve, reject, add or
  cancel a measure. That touches one person, not 1,000. So a full recompute never happens in
  normal use. **The only 1,000-person loop is HR "Generate appraisals".** Today it runs in the
  web request, one savepoint per person, with a 120 s gunicorn timeout (read, `docker-compose.app.yml:263`).
  Whether it fits 1,000 people in 120 s today is **not measured**. The slice adds a template
  lookup and the empty-KRA check per person. If those are one query per person, that is
  extra queries inside the loop (rule: count must be the same for 20 people as for 1,000).
  Recommend the template and objective-per-KRA counts are read once before the loop (OPS-4).

### Red flags

**RF-1 (P2). The hourly job can fight the new maths.** `recalculate_all_progress` rewrites
`progress_pct` from approved evidence only and sets status `Completed` at 100. Story rule 7 and 8
say an objective with measures takes its % from the measures. If any objective with measures
ever has `docstatus 1`, the hourly job would overwrite it with an evidence number (0 if none).
The code comment in `_aggregate_cascade` says "nothing in the portal submits goals", which
suggests the job matches nothing today. **That is inferred from a comment. I did not count
`docstatus = 1` goals on any site. Not checked.** The story says "no nightly job" but does not
mention this existing hourly one. Recommend the spec says what the hourly job does to an
objective that has measures (skip it), and a test proves it.

**RF-2 (P1 until answered). Open cycles mid-way.** Story rule 11 says old cycles keep the old maths
and only new cycles use the new model, by a mark on the cycle. That is the safe choice for me:
no data migration, no recalculation of in-flight cycles, nothing touches a submitted appraisal.
**The risk is a wrong default on the mark.** If the new field defaults to "new model", every
existing cycle flips on migrate. Recommend the default is "old", and the cycle creation path
(`hr_create_cycle`, line 1676) sets "new" explicitly, so a migrate can never change an old cycle.
A test must read an old cycle back after migrate. (OPS-1)

**RF-3 (P1 until answered). Submitted appraisals must not change.** The review copies
(`_review_copies_for_scoring`) are the stored source for open reviews. A submitted `Appraisal`
(docstatus 1) holds its own `goals` rows. As long as the new code never rewrites a submitted
appraisal and never rewrites copies of an old-model cycle, they stay as they are. `submit_appraisal`
and `sync_appraisal_from_kpis` both already refuse docstatus 1 (read). **Not proven for the new
code, because it does not exist yet.** Recommend a test that snapshots a submitted appraisal and a
copy from an old cycle before and after a migrate, and fails on any difference. (OPS-1)

**RF-4 (P2). Templates whose KRA % does not total 100.** A normal save cannot make one
(validate, above). But a template can still be off if it was changed by a patch, by import with
validation off, or if a KRA row is deleted without re-saving. **Not checked on any live tenant.**
Also: an employee with a KRA on an objective that is **not in their template** (the `kra` field
on a goal is a free Link to KRA). The new score then has no % for that KRA. The story does not say
what happens. Recommend the spec decides (my default: count it nowhere, and say so on the review).
Story section 8 point 3 asks the same question about live data. (OPS-2, OPS-3)

**RF-5 (P2). Role change mid-cycle.** Story section 8 point 5 is open. Not an ops problem, but it
decides which template is read, and the answer must be fixed before the migration-free design is
called safe. Owner: `hrms-business-analyst` / Surbhi.

**RF-6 (P3). Caching.** Nothing in this slice needs a cache. Scores are computed on approve,
not on read, and the review shows them from stored copies. **Recommend no cache.** The
template's KRA % can be read once per request. If a cache is later suggested, it needs a measured
number first (`no-over-engineering.md` §2) and an invalidation rule in the same proposal (CLAUDE.md §2).

**RF-7 (P3). Generation stops for an empty KRA.** Story rule 5 means HR sees a skipped list.
Today skips already come back in `skipped` with a reason (read). So that is the same shape.
Fine. No new job needed.

### Background jobs

**Not needed.** The story says recalculate on approve (one person) and no nightly job. I agree. Generating
for 1,000 people should be **measured first**; only if it misses the NFR "cycle close, 1,000
employees < 10 min" or the 120 s request limit does it need a background job. Evidence, then
the extra. If it must move to a job, that is a new thing to run (`long` queue worker must exist:
lesson 1, `worker-long`), and I will say so at §4.

### Read-only queries for live tenants — NOT CHECKED, need Surbhi's approval

I have not touched production or dev. These are what I would run, read-only, through the usual
server access, one tenant site at a time (DTC, Grace, PPJ). I have not run them against anything;
the table and field names below are read from the JSON files above, but **I have not run the SQL
at all, so a typo here would show as an empty result, not an error**.

1. Open cycles per tenant:
   `SELECT name, status, start_date, end_date FROM \`tabAppraisal Cycle\` WHERE status IN ('Not Started','In Progress') ORDER BY start_date;`
2. Reviews mid-way per open cycle:
   `SELECT appraisal_cycle, docstatus, status, COUNT(*) FROM \`tabAppraisal\` GROUP BY appraisal_cycle, docstatus, status;`
3. Templates not totalling 100:
   `SELECT parent, SUM(per_weightage) t FROM \`tabAppraisal Template Goal\` GROUP BY parent HAVING ROUND(SUM(per_weightage),2) <> 100;`
   (Check the child table name first with `SHOW TABLES LIKE '%Template%'`; I did not read it.)
4. Goals with a KRA not in the person's template, and goals with `docstatus = 1` (for RF-1):
   `SELECT docstatus, COUNT(*) FROM \`tabIndividual Goal\` GROUP BY docstatus;`
5. Goals and KPIs per person (to size the recompute):
   `SELECT employee, COUNT(*) n FROM \`tabIndividual Goal\` WHERE appraisal_cycle IS NOT NULL GROUP BY employee ORDER BY n DESC LIMIT 20;`

### Items for Surbhi (Decision column blank)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Default the cycle model mark to the **old** model; only `hr_create_cycle` sets "new". Prove with a test that an old cycle and a submitted appraisal are byte-for-byte the same after migrate | A wrong default flips every open cycle on migrate; submitted scores must not move | DTC, Grace or PPJ open reviews change on deploy | Recommend, P1 | |
| OPS-2 | Approve the read-only queries 1 and 2 above on DTC, Grace and PPJ before the build | Tells us whether any cycle is open and mid-way when we release; sets the release window | Release into a half-finished review round | Recommend, P1 | |
| OPS-3 | Approve queries 3 and 4. If most templates do not total 100, plan the fix with HR first (the story's own kill criterion) | Story section 8 point 3 | Scores that silently count less than 100% of a role | Recommend, P2 | |
| OPS-4 | In generation, read template KRA % and objective counts per KRA once before the loop, not per person | Query count must be the same for 20 or 1,000 people; the loop runs in a web request with a 120 s limit | A 1,000-person generate times out part way (savepoints keep the earlier ones) | Recommend, P2 | |
| OPS-5 | Say in the spec what the hourly `recalculate_all_progress` does to an objective with measures (skip it) and test it | RF-1 | Evidence-only number overwrites measure-based number | Recommend, P2 | |
| OPS-6 | At §5, time the migrate and one 1,000-person generate on a throwaway copy (`REHEARSAL.md`), and say the number | I have no measured number | Unknown release time | Consider, P3 | |
| OPS-7 | No cache, no queue, no nightly job, no new worker | Nothing measured misses a budget | New things to break at 2am | FYI | |

**Rollback (early view, §5 will make it exact):** old cycles are untouched, so rollback is "redeploy
the previous image tag, migrations off" (lesson 20). New fields on the cycle and review copy would
stay as harmless unused columns. A cycle already created on the new model would then have review
copies with a `kra` and no code to read it; **that is the one case a rollback cannot undo cleanly.**
Recommend the first release creates no new-model cycle until Surbhi chooses to. Not checked: that
the previous tag exists in the package production pulls from (lesson 20).

**Priority advice:** this does not change the slice order. It is cheap to run. The real risk is
data, not infrastructure, and it is answered by OPS-1 to OPS-3.

### Subtract pass

Removed from my first draft: a proposed index on review-copy `kra`, a note about a recompute
job for 1,000 employees, and a caching section beyond "no cache". None is supported by a
measured number. Nothing else removed.

### Not checked (summary)

Any live tenant (open cycles, template totals, `docstatus 1` goals), disk headroom, whether the
previous production image tag exists in the package, the real time of a 1,000-person generate,
whether other custom fields already exist on `Appraisal Cycle` on a live site.

### Results of the read-only production look (OPS-2, OPS-3), run 14 Dec 2026 on Surbhi's approval

Run through `bench --site <site> mariadb` in `compose-backend-1` on the production server, SELECT and SHOW only. One correction to my planned query 2: `tabAppraisal` has no `status` column (it errored), so it was re-run grouped by cycle and docstatus only. The tables exist on every site (SHOW TABLES found them), so an empty result below is a real zero, not a wrong name.

| Site | Appraisal cycles | Appraisals | Templates | Individual Goals | KPIs |
|---|---|---|---|---|---|
| dtc.alvoraa.co | 0 | 0 | 0 | 0 | 0 |
| grace.alvoraa.co | 0 | 0 | 0 | 0 | 0 |
| demo.alvoraa.co (taken to be PPJ, inferred) | 2: "Q3 2026 Performance Review" Not Started (1 Jul–30 Sep), "H2 2026 Performance Review" In Progress (15 Aug–30 Sep) | 363, all draft (docstatus 0), all in Q3 | 0 | 19, all draft (docstatus 0), 12 people, max 3 each | 19 |

What it means:
- **No live client tenant uses appraisals or goals today.** Nothing in flight can be broken by the release, and RF-2 (open cycles flipping) has no live data to hit. The kill-criteria and demand question in the brief stands: nobody is waiting for this yet.
- **RF-1 (hourly job) matches nothing today:** zero submitted goals on all three sites.
- **Templates not totalling 100:** none exist anywhere checked, so there is nothing to fix first.
- The demo has 363 draft appraisals on a cycle with no templates. That is demo seed data, not a client.
- Not checked: aahr, teemac, tft and alvoraa.co sites.

## §2 Design — 14 Dec 2026

**What I read:** `origin/dev` at `d904915fd` with `git show` (portal.js, `kra_api.py`, `performance_api.py`, `hrms/.../role.py`, `deploy/nginx.conf`), plus `01b-ux-design.md` sections 5, 7, 8, 9 and the §1 above. I did **not** open `prototype-v1/index.html` (it is a 54 KB drawing, not shipped code; I used the written design). No bench, dev or production site was touched. Only this file changed.

**Headline: no blocker. The page weight is not the risk; the number of calls and the 1,000-person ready-check are.** Nothing here needs a cache.

### 1. Page weight and 3G (budget: skeleton in 300 ms, finished in 2.5 s)

| Item | Number | Label |
|---|---|---|
| `portal.js` on origin/dev | **1,646,318 bytes raw, 30,696 lines** | proven (`git cat-file -s`) |
| Same file gzipped at nginx's level 5 | **451,448 bytes (about 441 KB)** | measured today with `gzip -5` on a local copy; nginx gzips `application/javascript` (read `nginx.conf` lines 101-125) |
| Of that file, the Goals block (about lines 20940-22400) and the performance block (22400-26500) | about 77 KB and 205 KB raw | proven (byte counts of line ranges); the ranges are my rough edges |
| What the new screens add | about 15-25 KB raw, so **about 4-7 KB gzipped, roughly 1% of the file** | **estimate**: not built. Based on the size of the existing Goals block |
| Time to fetch 441 KB on 3G | about 2 s on "Fast 3G" (1.6 Mbit/s), about 9 s on "Slow 3G" (400 kbit/s), first visit only | **estimate**, arithmetic, not timed on a phone |
| Repeat visits | `/assets/` is sent `expires 30d, public, immutable` (read, line 225-231), so the file is fetched once per deploy | proven (config); that the page URL changes with a version on each build is inferred from `portal_source.py` showing `?v=123` |

What it means: **the new screens do not move the weight in any way a person would notice.** The 2.5 s budget on a first visit is already tight or missed on Slow 3G because of the existing 441 KB, with or without this slice. That is old debt, not caused here. I did not time the current page on a throttled phone profile (not checked). Recommend the test engineer times the Goals page once on the Lighthouse 3G profile before and after the build, so the slice is judged on its own change.

### 2. Extra requests per screen

| Screen | Calls today | Calls after | Label |
|---|---|---|---|
| Goals page | existing goal reads (not counted by me) | **plus 0 if the area figure comes back in the goals call; plus 1 if it is a second call.** Recommend 0: return it in the same response | inferred (design says the figure sits on the page; the endpoint is not written) |
| Create goal, for self | 1 call, `get_my_kras` | 1 call, now with the "N objectives so far" counts | proven (read, `gpLoadKras`) |
| Create goal, manager changes "Goal for" | none today. `get_my_kras` takes **no employee argument on purpose** (ALV-580: it once answered for anyone) | **1 new call per change of person** | proven (read) |
| Add a measure | no KRA call | 0 | inferred |
| Review open | stored copies, no recompute on read (the §1 plan) | 0 extra | inferred from the story, not built |

**The per-person guide call.** Three notes.
1. **It must be a new, separate endpoint that checks the manager's line**, not `get_my_kras` given a free `employee`. ALV-580 is the reason. Owner: `hrms-security-privacy-engineer`. Design section 8 already limits the answer to area names, %, and a count. Proven (read design and `get_my_kras`).
2. **Cost of one call today's code way:** `get_my_kras` reads the person's template **twice** (once for `kras`, once for `template`), each 2 to 4 queries, then 2 `get_value` queries **per KRA** (`kras_for_employee`). For 5 areas that is roughly 15 to 20 queries. **Estimate**: counted from the code, not run. Small, but easy to halve.
3. **Recommend the new call reuses `_kras_of` in `hrms/.../role.py`**, which already reads KRA names in 2 queries however many areas there are (read, its own docstring says so), plus **one grouped count** of the person's objectives by KRA for the cycle. Then the call is about 5 to 7 queries for any number of areas. No new index asked for; nothing measured says one is needed.
4. **Stop a flood from the dropdown.** If the manager flicks through 10 people, that is 10 calls. Recommend the page sends one call per **settled** choice and ignores an answer that arrives after a newer choice (the last pick wins), which is the same rule the design already needs for a slow phone. This is front-end only, no server cache. Estimate that 10 calls at about 7 queries each is not a load problem; the reason is a stale answer showing for the wrong person, which is a privacy slip, not a speed one.

### 3. HR ready-check list (query count, 20 vs 1,000 people, paging)

**Proven:** today's `hr_generate_appraisals` already does per person: a name lookup, `_existing_appraisal`, then `_apply_kpis_to_appraisal` and `insert`. So today's loop is not constant-query. The ready-check is a **read of the same population, before generating**.

Recommended shape, so the count does **not** grow with people:

| Read (once per page, not per person) | Queries | Label |
|---|---|---|
| People in the cycle (distinct `employee` from `KPI` and `Individual Goal` for the cycle) | 2, as `hr_generate_appraisals` does now | proven |
| Each person's designation, name | 1 (`get_all` with `in`) | recommend |
| Role templates and their KRA % (one `get_all` of `Designation` and one of `Appraisal Template Goal` with `in`) | 2 | recommend |
| Objective counts by person and KRA (one grouped `GROUP BY employee, key_result_area`) | 1 | recommend |
| Readings waiting, by manager and person (one grouped read) | 1 | recommend |
| Existing appraisals in the cycle (one `in` read, not `_existing_appraisal` per person) | 1 | recommend |

**About 8 to 10 queries, the same for 20 and 1,000 people**, with the rows then checked in Python from those dicts. **Estimate**; the design is not built. The trap: `template_for_employee` is 2 to 4 queries **per person** (read above). If the ready-check calls it in a loop it is about 3,000 queries at 1,000 people. Recommend the check does **not** call it per person (OPS-4 from §1 says the same). If a person has no designation template, the per-person fallback (`_template_for_same_role`) applies only to that person; that case should be counted and, if it dominates, measured. Not measured.

**Paging.** The names list is the only part that grows. Recommend: **return the two tile counts for everyone, and the row lists "Fix first" and "Your decision" at most 50 rows each, with "N more" and a link**, not a real paged API. A real page of 50 rows is about 5 to 10 KB of JSON (estimate). Reason: HR cannot act on 600 rows at once, and the full list is not needed to press Generate. If the first real tenant has fewer than 50 problems, this costs nothing. I did not measure a 1,000-person list; there are no 1,000-person tenants with appraisals today (§1 results: DTC and Grace have 0 cycles; the demo has 363 draft appraisals, so the demo is the only real size test, **not run**).

**Generate itself:** still in the web request, 120 s gunicorn limit (§1, read). The ready-check only **shrinks** the work if it removes the people who would be skipped. **Not measured. The one test that matters is a timed 363-person generate on a copy of the demo**, which has real size and no clients. Recommend it at §5, and only if it misses 120 s does it become a background job (the `long` queue and `worker-long`, lesson 1). The demo has 0 templates, so that test needs a template made first.

### 4. Caching

**None. Recommend no cache** (nothing measured misses a budget; `no-over-engineering.md`). One thing to prevent, not add: **an API answer must not be cached by a shared cache.** Frappe `/api/method/...` answers are not under `/assets/` (the only `public, immutable` rule I read), so they are not given a long cache by nginx. I did not read the headers Frappe puts on them (**not checked**). Recommend a one-line check at release on dev: `curl -sI` of a signed-in call is not possible without a session, so read the response headers from the browser's network tab, and say what they were.

### 5. What must never be public or cached

| Thing | Rule | Label |
|---|---|---|
| Review sum, area figures, scores | Only in an authenticated `/api/method` answer, read from stored copies. **Never** in the portal HTML, a template, `portal.js`, or any `/assets/` file | recommend; the portal HTML today holds no Jinja for these (approvals page comment, read) |
| `/assets/` rule `public, immutable, 30d` | Must never carry data. Nothing in this slice adds a file there except code | proven (config) |
| The guide for a report | Area names, %, a count. No scores, no goal names (design section 8) | proven (design) |
| HR ready-check | Names and a plain reason, no figures; HR scope only | proven (design) |
| Logs | A call log must not carry a score or a rating. The existing "never 0 bytes security.log" lesson (ALV-391) applies: a refused guide call should be logged by who, when and outcome, not by figures | inferred |
| Prototype and screenshots | No real data in the repo (design section 8) | proven (design) |
| Search engines | The portal is behind sign-in; nothing here adds a public page. **Not checked:** that the Goals page is not reachable as a guest (an existing page, not changed here) | inferred |

### Decision table

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-8 | The per-person guide call is a **new endpoint** that checks the manager's line, built on `_kras_of` plus one grouped count. `get_my_kras` stays caller-only | ALV-580; about 5 to 7 queries instead of about 15 to 20 | A free `employee` argument leaks another person's role and areas | Recommend, P1 | |
| OPS-9 | The page ignores a guide answer that arrives after a newer pick (last pick wins) | A slow phone can show person A's areas on person B's goal | Wrong areas shown; a goal filed under an area not on the role | Recommend, P2 | |
| OPS-10 | The area figure on the Goals page comes in the existing goals response, not a second call | One fewer request on a 3G phone | An extra round trip, about 0.3 to 1 s on 3G (estimate) | Recommend, P3 | |
| OPS-11 | Ready-check reads in grouped queries (about 8 to 10 in total), never `template_for_employee` per person. Add a test that counts queries for 20 and for 200 people and expects the same | OPS-4; per-person is 2 to 4 queries each | About 3,000 queries at 1,000 people; the first screen misses 2.5 s | Recommend, P1 | |
| OPS-12 | "Fix first" and "Your decision" show at most 50 rows each plus "N more" | HR cannot act on more at once; small JSON | A 600-row list on a phone | Consider, P3 | |
| OPS-13 | Before the build is judged, time the Goals page once on the 3G profile, and one 363-person generate on a copy of the demo with a template | I have no measured page time or generate time | Unknown whether 2.5 s and 120 s hold | Consider, P2 | |
| OPS-14 | No cache. No new `/assets/` data. Read the API response headers once on dev at §5 and say what they are | Scores must never sit in a shared cache | A score served to the wrong person | Recommend, P2 | |

### Subtract pass
Removed from my first draft: a proposed paged API with cursors (replaced by "50 rows and a link"), a suggested index on `Individual Goal.kra`, and a note on compressing with brotli. None has a measured number behind it.

### Not checked
The headers Frappe sends on `/api/method` answers; the real time to load the Goals page on a throttled phone; the real time of a 363- or 1,000-person generate; whether `template_for_employee` falls to its per-person fallback often on a real tenant (the demo has 0 templates); `prototype-v1/index.html` itself.

## §3 Requirements — 14 Dec 2026

**What I read:** this file (§1, §2), `01-product-brief.md` and `01b-ux-design.md` with Surbhi's decisions at the end of each. **Nothing live was touched and no code was run.** Every number below is carried from §1 and §2 and keeps its label there. Only this file changed.

**Headline: no blocker. Nothing new runs: no container, queue, worker, job, cache or nginx rule.** Each row below is one testable requirement for the business analyst to trace into a user story. OPS-1 to OPS-14 above stay as written; OPS-15 onward restate them as tests and add the rest.

| ID | Requirement (testable) | Test that proves it | Level | Decision |
|---|---|---|---|---|
| OPS-15 | **Cycle mark defaults to old.** The new field on `Appraisal Cycle` has default "item weights". Only `hr_create_cycle` can set "by KRA". (Extends OPS-1.) | Before migrate, snapshot every cycle, every submitted appraisal and every review copy (all fields) on a copy of the demo. Migrate. Snapshot again. **The two must match exactly; any difference fails.** Break the default on purpose, watch the test fail, restore it. | Recommend, P1 | |
| OPS-16 | **The hourly `recalculate_all_progress` skips any objective that has measures.** It never writes `progress_pct` or status on one. (Extends OPS-5.) | Make an objective with one approved measure and `docstatus 1`. Run the job. Its `progress_pct` and status are unchanged. A second objective with no measures is still updated, so the test proves the skip and not a dead job. | Recommend, P2 | |
| OPS-17 | **HR ready-check uses grouped reads only, never `template_for_employee` per person.** About 8 to 10 queries in all. (Extends OPS-11.) | Count queries for 20 people and for 200. **Both counts must be equal, and at or below 10.** Fails if any read sits inside a per-person loop. | Recommend, P1 | |
| OPS-18 | **The generate loop reads templates and objective counts per KRA once, before the loop.** (OPS-4.) | Same count test on `hr_generate_appraisals`, for the lookups this slice adds. The old per-person reads stay as they are and are out of scope. | Recommend, P2 | |
| OPS-19 | **Guide call: late-answer guard.** The page uses only the answer for the person now chosen. An answer that comes back after a newer pick is dropped. (OPS-9.) | Front-end test: pick A, then B, deliver B's answer, then A's late. The radio list shows B's areas. Reverse the order and it still shows B's. Also: the guide reloads for "Goal for" (design row 12). | Recommend, P2 | |
| OPS-20 | **Guide call is a new endpoint that checks the manager's line. `get_my_kras` stays self-only.** Built on `_kras_of` plus one grouped count; about 5 to 7 queries. (OPS-8.) | A manager outside the line is refused, and the refusal is logged (who, when, outcome, no figures). A permitted call stays at or below 7 queries for 3 and for 10 areas. | Recommend, P1 | |
| OPS-21 | **Generate time measured on a copy, not guessed.** Copy the demo (363 draft appraisals, 0 templates), **make one template first**, time one generate. Say the figure, the date and where. If over 120 s, it becomes a background job on the `long` queue, and `worker-long` must be listening (lesson 1). If under, change nothing. (OPS-6, OPS-13.) | Timed run on a throwaway copy per `REHEARSAL.md`. Also time the migrate. The result goes into §5. | Consider, P2 | |
| OPS-22 | **No cache** of scores, guide answers or ready-check results. **Scores appear only in a signed-in API answer, never in the page, `portal.js` or `/assets/`.** (OPS-7, OPS-14.) | Search the portal HTML and shipped JS for score fields: none. A shut review has no number in the page source (design row 18). At release, read the response headers of one score call in the browser's network tab and write them down. | Recommend, P2 | |
| OPS-23 | **First release creates no new-model cycle.** Nobody, no script and no patch sets "by KRA" on any cycle until Surbhi says so in writing. | After deploy, the count of cycles marked "by KRA" is 0 on dev and on every production site. | Recommend, P1 | |
| OPS-24 | **Monitoring reads after release, read-only, each with its output written down.** (a) cycles by mark: expect all "item weights"; (b) submitted appraisals unchanged against the pre-release snapshot; (c) the hourly job's error log and the error log for the new endpoint: no new errors; (d) all app containers on one image tag, workers alive by `docker top` and `rq:workers`, not `docker ps` alone (lessons 2, 15). Run at release, next day, and after the first new-model cycle exists. | The commands go in §5 and are for Surbhi to approve. | Recommend, P2 | |
| OPS-25 | **Rollback.** While no new-model cycle exists: redeploy the previous image tag with migrations off (lesson 20). The two new fields stay as unused columns. Confirm the previous tag exists in the package production pulls from, and time the rollback; do not assume it (lesson 22: about 7 min today). **Once a new-model cycle exists, rollback cannot cleanly undo it**, so OPS-23 is the real safeguard. | Rehearse the rollback on dev and write down the time. | Recommend, P1 | |

### Conflict to name
**None open.** Speed against safety does not arise: nothing here is on a hot path. If OPS-21 shows generate over 120 s, the answer is a background job, which adds a thing to run. I would then bring that back to Surbhi rather than add it quietly.

### Not checked
The same list as §1 and §2, unchanged: the real generate time, the response headers on `/api/method` answers, whether the previous image tag is in the package, other tenants (aahr, teemac, tft). I ran nothing for this section.

### Subtract pass
Removed from my first draft: a separate alert rule for the hourly job (the log read in OPS-24 is enough while no live client uses appraisals), a query-count test at 1,000 people (20 and 200 show the shape and run fast), and a monitoring dashboard. Nothing else removed.

## §4 Strategy — 14 Dec 2026

**What I read:** `origin/dev` at `847ed447f` and `origin/main` (fetched 14 Dec; `git rev-list --count origin/main..origin/dev` = 126), the engineer's `00-impact-analysis.md`, the spec's closing "Surbhi's decisions on this spec — 14 Dec 2026", my own §1 to §3, slice 179's `07-devops-inputs.md` §4 and `00-STATUS.md`, `.github/workflows/deploy.yml`, `build-image.yml`, `ci.yml` (headers and triggers), `deploy/Dockerfile` (the `ARG` pins). Frappe source: **read-only file reads inside the running container `hrlocal-bench`** (image `hr-app:dev-3830ed3`, Frappe **16.33.1**), plus the same function in Frappe **v16.35.0** (the tag `deploy/Dockerfile` pins) read from GitHub. I ran no command that changes anything, touched no bench database, dev site or production, and changed only this file.

Labels: **proven** = I read the line or ran the command named. **inferred** = follows from what I read. **not checked** = I did not look.

### Headline

**No ops blocker. I agree with the engineer's build plan. It adds no container, queue, job, cache, image change or Compose change.** The risk is not the code. It is the release path, and the engineer's plan does not cut it.

1. **The migrate question is answered: the cycle mark back-fills on migrate. Proven from Frappe source.** Old cycles will read `Item weights`, not blank. Section "Migration" below.
2. **178 cannot go to `main` on its own, and cannot be hot-fixed like 179.** 176 is not on `main` (proven: `goal_checkins.py` is absent from `origin/main`, and 0 files match `goal_checkin` there). So 178 rides a full `dev` to `main` release. **A push to `main` deploys production when Build Image finishes, not when CI finishes** (measured 21 Nov, memory `deploy-pipeline-traps`). So the release must be cut in two on purpose (OPS-27), and CI must be run on the candidate before the push (OPS-29).
3. **Switch off does not mean nothing changes.** Four things reach every tenant the moment 178 deploys, with the switch off (OPS-33). The first-release rule (OPS-23) holds, but "nobody notices" does not.

### Install order and release order

There is nothing to install (no new app, no new dependency; proven from the engineer's file list in section 9: no file under `deploy/` or `.github/`). The order that matters is the order the slices reach `main`:

| Step | What | Gate | Label |
|---|---|---|---|
| 0 | 179 built and reviewed on `dev` | Surbhi's word to push | decided |
| 1 | **179 hot-fix to `main`**: cherry-pick the 179 commits onto a branch off `main` (Surbhi chose this on 14 Dec). Second test pass on that branch. Deploys with `migrate=true`; 179 has no schema change (179's own §4 OPS-1) | Surbhi's word, night window IST | decided by her; 179's §4 holds |
| 2 | **Release A: `dev` up to a named SHA to `main`.** That SHA has 176, 179 and the rest of the 126 commits, and **no 178 commit**. Real migrations (176's Goal Check-In doctype, a patch, a new doctype). `REHEARSAL.md` dry run on a production copy | Surbhi's word, dry run green | recommend (OPS-27) |
| 3 | **Release B: slice 178.** Two columns, no patch, switch off | Surbhi's word, after dev testing | recommend |
| 4 | Switch on, one site at a time | Surbhi only; Q-J (grievance route) gates any client cycle | decided (Q-D, Q-J) |

**Why A is cut at a SHA and not "all of dev".** 178 will sit on `dev` for her testing. If `dev` goes to `main` as it stands after 178 lands, 178 rides with 176 and 125 other commits, and a bad day cannot be rolled back piece by piece. A merge of a named earlier SHA keeps 178 out. That only works if 178 is **one contiguous run of commits** on `dev` (rebased, no interleaving with other people's work). Inferred from how `git merge <sha>` works; I did not try it.

### Migration (the question you asked)

**Question:** does a Custom Field `default` or a DocType JSON `default` back-fill existing rows on migrate?

**Answer, proven for a new column.** Read in Frappe 16.33.1 (container file `frappe/database/schema.py`) and again in v16.35.0 (the pinned tag): `DbColumn.get_definition` appends `DEFAULT <value>` to the column when the field has a non-empty default that is not a shortcut and does not start with `:`. `add_column` in `frappe/database/mariadb/schema.py` line 75 builds `ALTER TABLE ... ADD COLUMN \`<field>\` <definition>`. **Inferred, standard MariaDB, not run by me:** adding a column with a `DEFAULT` gives every existing row that default. **So with a Select Custom Field whose default is `Item weights`, every old cycle reads `Item weights` after migrate.** AC-14 will prove it on the demo copy; that is the run that turns "inferred" into "measured".

What this means:

- **Disagree, mildly, with the engineer's hedge in 4.1** ("blank or `Item weights`"). Keep AC-14's wording exactly: `Item weights` on every cycle. If any cycle reads blank, that is a **test failure to investigate**, not a case to absorb. Keep the exact-match `is_by_kra` anyway; it costs nothing and fails safe.
- **The real danger is the opposite default.** If the field is ever created with default `By KRA`, migrate flips every cycle. AC-14's break-test (set the wrong default, watch it fail, restore) is the guard. Keep it.
- **Not covered by this:** a Custom Field is created in `review_items.after_migrate` (hook `after_migrate` and `after_install`, `hooks.py` lines 101-106, proven). It runs on every site on `bench --site all migrate`. `create_custom_fields` skips a field that already exists (proven, `custom_field.py` line 322 on; the `update=True` default updates it). So the default is applied only when the column is first added.
- **`Alvoraa Review Item.kra`** is a plain new column in a DocType JSON (R-8: the JSON must carry a newer `modified` so migrate applies it; I agree). Old rows read blank. That is right: old copies have no area. Nothing reads `kra` on an item-weights cycle (engineer, 4.1).
- **No patch.** Agree. Nothing to back-fill, and none of the old-cycle numbers may move.
- **Migrate time: not measured.** An `ADD COLUMN` on tables this size is seconds (estimate: tables are small; the demo has 2 cycles; MariaDB 10.8 adds a column with a default cheaply). **Time it on the demo copy** (OPS-21, OPS-34).
- **Frappe version:** the Dockerfile pins **v16.35.0**; my local read was **16.33.1**; I read the same function in 16.35.0 from GitHub, partly (the one branch above). **Not checked:** what Frappe version production's running image actually reports.

### Image, Compose, CI, pinning

| Area | View | Label |
|---|---|---|
| Image and Compose | **No change.** No file under `deploy/` or `.github/` is in the engineer's list. Add one reviewer check: the final 178 diff touches neither folder. If it does, stop and re-read OPS-13 of lesson list (nginx is shared by production and dev) | proven (plan), to be re-checked on the diff |
| Image size and build time | Code only. `portal.js` grows about 15-25 KB raw (my §2 estimate, 1.6 MB today). No new asset type. No measurable build change expected | estimate |
| Version pinning | Nothing new to pin: no new app or library. Existing pins stay (`FRAPPE_TAG=v16.35.0`, read in `deploy/Dockerfile` line 50). Do not use any floating tag | proven |
| New CI job | **None.** The existing run has what is needed. Add tests, not jobs | recommend |
| `test_portal_security_010` ceiling row | New row `kra_scoring.py: 1` with a reason (engineer, bad news 4). Agree. It is a gate that can fail, which is what we want | proven (the test exists) |
| `check_app_integrity.py` | Run before commit (it is a step in `ci.yml` line 115). 178 adds no doctype override, so no new risk | proven (step exists) |

### Where I agree and disagree with the engineer

| Point | View |
|---|---|
| Ladder: rung 4 (new code) plus rung 3 (two fields); no cache, queue, job, snapshot table | **Agree.** Nothing here has a measured number that misses a budget |
| One new module `kra_scoring.py`; thin calls in the hot files | **Agree.** It also keeps the diff reviewable |
| One KPI `on_update` hook instead of four call sites | **Agree.** One place to pin and to test |
| Recalc failure is swallowed and logged with names only | **Agree with a condition.** A swallowed failure is invisible unless it lands somewhere someone reads. It must go to the **Error Log doctype** (`frappe.log_error`, names only), because that is what my OPS-24(c) reads. A plain logger line is not read by anyone. (OPS-36) |
| Stored `progress_pct` may be stale until the next event (R-4) | **Agree.** The page computes fresh. Accepted as a labelled trade-off |
| Hourly job early return | **Agree.** Cost: one cycle-mark read per goal per hour. Today the job loops zero goals (no submitted goal on any checked site, §1). FYI, no action |
| Widened `enforce_definition_lock` | **Agree.** One extra read per Individual Goal save |
| The mark default and exact match | **Agree**, and the back-fill question is now answered (above) |
| `frappe.conf` key as the switch, "inferred standard; confirm at build" | **Confirmed, with two traps the engineer did not name.** (1) **Web requests cache site config in memory for 60 seconds** (proven: `frappe/config.py` lines 147-149, `site_cache(ttl=60)`, used when `cached=is_request`). So a flip takes up to a minute to show on every web process, with no restart; two processes can briefly disagree. Background workers read it fresh (inferred from `cached=is_request`). (2) **`bench set-config` stores the string `"1"` unless `--parse` is used, and then stores the number 1** (proven: `frappe/commands/utils.py` line 897-915). The spec says "anything but `1` is off". The helper must compare after `cint()`, or the test must set both forms. A switch that never turns on is safe; a switch read as on when it was meant off is not (`"0"` is truthy in Python). See OPS-31 |
| Rollback: "redeploy the previous tag with migrations off; two fields stay" | **Agree for B on its own.** Missing: **once the switch is on and a by-KRA cycle exists, the old code does not understand it** (it ignores the mark, then reads item weights that these copies do not carry). So the first rollback lever is the switch (about 60 s), the second is the image. The only safe rule is OPS-23: the switch stays off on `main` until Surbhi decides (OPS-35) |
| "OPS-21: time a 363-person generate" | **Agree.** I add: do it on a copy that has 363 people **and** one template made first (the demo has 0 templates, §1) |
| R-12 (generate scope applies to old cycles too) | **Agree**, and it is one of four live changes with the switch off (OPS-33) |
| Section 5 hot-file table for the 179 overlap | **Agree.** I add one gate, OPS-30 (pin the hook entries) because that is the likeliest silent loss in a rebase |
| Release path | **Not covered by the engineer's plan.** The plan says "176 must be on `main` before 178" (inferred; I confirm it, proven by `git ls-tree`). It does not say how. OPS-27 |

I found nothing I disagree with in the code design.

### New items

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-26 | **Make the cycle mark a Select Custom Field with default `Item weights`, created only through `after_migrate` / `after_install`. No patch.** Keep AC-14 exactly as written ("reads `Item weights` on every cycle"); a blank is a failure, not an allowed state. Keep the break-test. | Proven in Frappe source that a column added with a default is filled on migrate | A wrong default flips every cycle on a production migrate | Recommend, P1 | |
| OPS-27 | **Cut the release in two.** Release A: `dev` merged to `main` **at a named SHA with 176 and 179 and no 178**, with the `REHEARSAL.md` dry run on a production copy. Release B: 178 alone. For this, **178 lands on `dev` as one contiguous run of commits** (rebase, then fast-forward). 178 never goes to `main` by cherry-pick: it needs 176, and a cherry-pick cannot take 176 with it. | 176 has real migrations. One big release hides which change broke what, and cannot be rolled back in parts | 178 rides with 176 and 125 others; a bad migrate cannot be traced; rollback undoes everything or nothing | Recommend, P1 | |
| OPS-28 | **Stop the 179 hot-fix copy and the 179 original on `dev` from drifting.** Cherry-pick with `-x` only after 179's review fixes are final. Any later 179 fix goes to both branches. Before release A, `git diff origin/main origin/dev -- <the 179 files>` must show **no 179 difference** (only 176, 178 and others). If a hot-fix needed a different line, it is written in the commit message and it is the first thing to read in the merge. | `dev` and `main` will hold the same change with different SHAs. A silent difference becomes a merge conflict, or worse, a clean merge that keeps the wrong side | The guard is lost or doubled at release A | Recommend, P2 | |
| OPS-29 | **Run CI on the candidate before it is pushed to `main`.** Make a candidate branch (`main` plus the merge), start CI on it by hand (`gh workflow run CI --ref <branch>`; `ci.yml` has `workflow_dispatch`, proven), and wait for green. **Do not rely on CI running after a push to `main`**: Deploy fires when Build Image ends, and CI takes longer (17 min against 30 min, measured 21 Nov). Do not open a pull request against `main` for this unless Surbhi says so (CLAUDE.md section 1). Command for Surbhi to approve, not run by me. | A push to `main` starts a production deploy before CI has an opinion | Production runs code that CI would have rejected | Recommend, P1 | |
| OPS-30 | **Pin test for hook entries**, extending 179's OPS-2: the hook dict for `KPI` must hold **both** 179's guard and 178's recalc entry, and `Appraisal Cycle` must hold 178's guard. Break-test it once. No new CI job. | `hooks.py` is the file both slices edit within two lines of each other (engineer, section 5) | A bad rebase drops one entry; tests that do not read the hook still pass | Recommend, P2 | |
| OPS-31 | **The switch: read back what you set, and say the value.** Set per site, on dev first, only on Surbhi's word, with `--parse` so the value is the number 1, and have the helper compare after `cint()`. Expect the change to show within about 60 seconds, with no restart; read it back through the app, not the file. **Never print `site_config.json`: it holds the database password.** The exact read-back command is **not yet written**; the engineer must supply one that prints only this key, and I will put it in §5. The key lives in the sites volume, so it survives a deploy and a rollback, and it is **separate on each stack and each site**. | Two traps proven above: 60 s cache and string against number | A switch left on by mistake, or one that looks on and is off | Recommend, P1 | |
| OPS-32 | **Prove the new screens landed three ways, not by a green deploy:** the pin file names the new tag; `docker inspect` of the container runs it; and a string that only the new `portal.js` has is present in the file inside the container **and** in what the site serves. **Compare `assets.json` in the sites volume with the one in the image** (the volume hides the image's assets, memory `sites-volume-assets-stale`). Name the stack, container, site and tag in the result. Never run `bench build` on a server. | `portal.js` is the largest change by bytes. A stale asset shows the old Goals page with the new server rules | New server rules, old screen: a typed-percent box that now refuses, a Goals page with no figure | Recommend, P2 | |
| OPS-33 | **Write the release note for what changes with the switch off.** Four items reach every tenant at deploy: (1) **HR reads of goals and KPIs follow Company** (SEC-10); (2) **Generate appraisals is limited to the caller's HR scope, old cycles included** (R-12, Q-3); (3) **the definition lock widens and the manager gains the right to delete a measure** (Q-A, bad news 5); (4) **the Goals page rounds in three places differently** (AC-33). Before release B, with Surbhi's word, a read-only count of goals, KPIs and cycles on **aahr, teemac and tft** (not checked; the 14 Dec look covered DTC, Grace and demo only), so the note names real effects. | OPS-23 says no new-model cycle. It does not say nothing changes | A multi-company HR user finds their list shorter, with no warning | Recommend, P2 | |
| OPS-34 | **Migration proof on a copy, then on dev.** On a copy of the demo: snapshot before and after (AC-14), read the migrate output and **expect exactly two schema changes** (`Appraisal Cycle` and `Alvoraa Review Item`) and **no** orphaned-doctype line (178 adds no DocType, proven by the plan, so `premigrate_rename` and the orphan sweep are unaffected); time it. After the dev deploy, read both columns back. For production release B a full `REHEARSAL.md` run is **Consider, not Recommend**: two defaulted columns are low risk, and the rehearsal belongs to release A. | The demo is the only real-sized data; DTC and Grace have none | An unmeasured migrate on all sites (`bench --site all migrate`, `deploy.yml` line 570) | Recommend (copy), Consider (production rehearsal), P2 | |
| OPS-35 | **Rollback, in this order, with the time written down.** (1) Switch off (about 60 s, OPS-31). (2) Redeploy the previous tag with migrations off (`workflow_dispatch`, inputs `image_tag` and `run_migrations`, proven in `deploy.yml`). Measure it on dev; lesson 22 gives about 7 minutes (6 min 54 s dev, 7 min 09 s production on 22 Sep; not re-measured today). (3) **Before release B, check that the previous production tag exists in the package production pulls from** (not checked; needs `gh` access to the package, which I did not run). The two columns stay as unused columns. **If a by-KRA cycle exists, rollback does not undo it**, so no by-KRA cycle on `main` until Surbhi decides. | Lesson 20: production pulls an image only at deploy | A rollback to a tag that is not in the package | Recommend, P1 | |
| OPS-36 | **A recalc failure must be visible.** It writes to the Error Log doctype (`frappe.log_error`, document names only, no figure; PRIV-2), with a stable title. My post-release read (OPS-24 c) counts it. Add one test that forces a failure and reads the log row. | A swallowed failure written only to a file nobody reads is the same as no log | Stale stored scores with no signal | Consider, P3 | |

### Checks I will want at §5 (written then, for Surbhi to approve; none run now)

Each names the stack, container, site and image tag in its result: the `bench` error log after the dev deploy; cycles by mark (expect all `Item weights`); the two new columns exist; submitted appraisals against the pre-release snapshot; worker liveness by `docker top` and `rq:workers`, not `docker ps`; disk headroom before any pull (lesson 16); the response headers of one score call (OPS-22). The SQL column name for the mark (`alvoraa_scoring_model` in the engineer's plan) **comes from the plan, not from built code**; I will confirm it in the code first. A wrong name will fail loudly in SQL, which is the safe way.

### Conflicts

None open. One tension, named: **speed against reversibility** on release A. Surbhi wants the self-approval hole shut early (179 hot-fix) and 178 behind 176. The shortest path is one big release; the safest path is two. I recommend two (OPS-27) and ask Surbhi to confirm.

### Not checked

Whether the previous production image tag is in the package. The real Frappe version in production's image. The time of the migrate and of a 363-person generate (OPS-21, OPS-34). Any tenant other than DTC, Grace and demo. Whether the 60-second config cache also applies to the Socket.IO process (irrelevant to scoring). Whether `git merge <sha>` behaves as I expect on 126 commits with the hot-fix copies present (OPS-27, OPS-28). The 178 code (not written).

### Subtract pass

Removed from my draft: a CI job for the migrate check (the AC-14 test on a copy is enough); a full `REHEARSAL.md` run for release B (demoted to "Consider"); a separate alert for the recalc failure (the Error Log read in OPS-24 is enough); a note on an index for `kra` (no number supports it). Nothing else removed. I added no container, queue, job, cache, image change or Compose change.

## §5 Release readiness — 16 Dec 2026

**What I read:** worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip `82fc260af`; after `git fetch` today `origin/dev` = `9c0a5db27` and `origin/main` = `b1ba19e42`. Read with git and file reads only. **No container, SSH, push or deploy. No live site read.** `gh run list` returned nothing I could parse, so **I did not check any CI or Deploy run.** The Frappe `import_file_by_path` rule below was read from v16.35.0 on GitHub through a fetch summary, not as a raw file. Labels: proven = I ran the git or file read named; inferred; not checked.

### Headline (bad news first)

1. **Release A is already done.** `origin/main` `b1ba19e42` (16 Dec) is "dev `f16977dbc` into main": 176, 177, 179, ALV-697. Proven: `git merge-base origin/main origin/dev` = `f16977dbc`; `goal_checkins.py` and `approval_lock.py` are in `origin/main`'s tree. **Not checked:** that its deploy went green, or what tag production runs. So OPS-27's first half is closed; step "179 hot-fix" is moot (179 reached `main` inside A). OPS-28 (drift) is now a plain diff: `git diff origin/main origin/dev` must show 178 and 180 only.
2. **"Release B = 178 alone" is no longer what dev holds.** 180 is already on `dev` below 178: `git log origin/main..origin/dev` = 34 commits (180's run, 177 notes, ALV-690, two test fixes), and 178 is 31 more on top. A merge at 178's tip carries 180. This is the case OPS-S1 allowed ("180 rides B"). Two honest options in OPS-37.
3. **The "modified date not bumped" worry is not a blocker.** The three DocType JSONs still carry old `modified` values (proven by `git show`, `alvoraa_review_item` 2026-09-15, `individual_goal` 2026-07-30, `kpi` 2026-09-15). R-8 said to bump them. In Frappe v16.35.0 a DocType file is skipped only when its stored `migration_hash` equals the file's hash, and the timestamp rule is not applied to DocTypes. A changed file has a changed hash, so it imports. **Inferred from the fetched rule; the proof is the dev read-back of the `kra` column (check 6).**
4. **The deploy workflow's own check is too weak to prove 178 landed.** It checks only that `portal.js`, `panels.css`, `frame.css` answer 200 with more than 0 bytes (lesson in 180's §4). Use the content strings below.
5. **A CI gap, not a code gap:** the whole `alvoraa_portal` app (391 test files) was never run on the 178 branch (04). The first full result is the dev push's CI. Treat that run as the real test.

### What migrates (proven from the diff `origin/dev...HEAD`; 31 files, no file under `deploy/` or `.github/`, no `patches.txt` change)

| Change | How it reaches a site | What an existing row gets |
|---|---|---|
| Custom Field `Appraisal Cycle.alvoraa_scoring_model`, Select, default `Item weights` | `review_items.after_migrate`, on **every** site of `bench --site all migrate`, no patch (`create_custom_fields`, safe to rerun) | `ADD COLUMN ... DEFAULT 'Item weights'`, so every old cycle reads `Item weights`. Engineer proved on stack `a178` that a dropped column re-reads that way (03). **Not yet proven on a copy of the demo** (AC-14 snapshot is not automated, 04) |
| `kra` Link on `Alvoraa Review Item` (DocType JSON, read-only) | normal DocType sync | new nullable column; old copies read blank, which is right |
| Descriptions on `Individual Goal.weightage`, `KPI.weightage`, `KPI.manager_rating` (3 strings in JSON) | normal DocType sync | text only, no column change |
| Hooks: guard on `Appraisal Cycle` validate; KPI `on_update` and `after_delete`; lock entries on Goal and KPI | `hooks.py`, code only | none |

Expected migrate output on dev: **two `ALTER TABLE ... ADD COLUMN` (cycle, review item) and DocType syncs for the three above; no patch line; no orphaned-doctype line.** A third ALTER, or any patch, is a stop. (My §4 said "two schema changes"; the three description-only syncs are metadata and are expected, not a surprise.)

**Migration dry run on a copy.** Recommend (Consider for production, P2): time the migrate on a throwaway copy of the demo (363 draft appraisals, 2 cycles; `REHEARSAL.md`, `COMPOSE_PROJECT_NAME=rehearsal`, site `rehearsal.alvoraa.co`, never the live project name). Snapshot cycles, submitted appraisals, copies, goals and KPIs before and after; the two must match except the two new columns. Break-test once with the default changed to `By KRA` and watch it fail. **Measured time: none; the migrate time is unknown.** Estimate seconds (small tables). Production rehearsal stays "Consider": two defaulted columns, and A's rehearsal has passed (not checked).

### Plan: local to dev to main

**Step 1. Dev push, one batch** [FOR SURBHI TO APPROVE]. Today `HEAD` contains `origin/dev` (proven: `merge-base --is-ancestor` true), so it is a fast-forward of 31 commits. Do not push more than once; a second push cancels the first's build (CLAUDE.md §1).
```
cd /Users/mac/hr-app/.claude/worktrees/178-kra-anchored-scoring
git fetch origin dev && git rebase origin/dev        # expect "up to date"; if it brings anything in, say which commits
git log --oneline origin/dev..HEAD | wc -l            # expect 31 plus the docs commits
git push origin HEAD:dev                              # refuses a non-fast-forward; never add --force
git fetch origin dev && git rev-parse --short origin/dev   # must equal the local HEAD
```
Pre-push: `python scripts/check_app_integrity.py` on a bench (178 adds no doctype override; not run by me), and run the 178 files before the other `alvoraa_goals` modules on any shared site (below).

**Step 2. Wait for CI on that push to finish and be green** (all 7 jobs: parts 1-6 and `payroll`) before anything else is pushed. A red part is read, not re-run blindly (below).

**Step 3. Post-deploy checks on dev** (read-only; Surbhi approves the session; the dev stack is `devstack`, containers `devstack-*`, pin file `.image.dev.env`; the dev site folder name must be read first with `ls sites`, I did not):

| # | Check | Pass looks like |
|---|---|---|
| 1 | Pin file `.image.dev.env` names `dev-<first 7 of the pushed SHA>` | tag matches `git rev-parse --short origin/dev` |
| 2 | `docker inspect` of every `devstack-*` app container (backend, worker-default, worker-long, scheduler, socketio) | **one** tag on all (lesson 2) |
| 3 | Workers alive by `docker top` and `rq:workers`, not `docker ps` (lesson 15); disk headroom read first | both workers listed with a recent heartbeat |
| 4 | **Content proof:** `portal.js` inside the container, and the file the site serves, each hold `gpLoadKraGuide`, `Open my goal score`, `get_kra_guide`, `get_goals_by_area`, `pfLoadReady` (each is **0 in origin/dev's `portal.js`, at least 1 at 178's tip**: proven by `grep -c`). 180's strings too: `Nobody in your team has that name`, `Could not load grooming for`, and **0** of `gmPaintToday` | counts as stated; a count of 0 for any 178 string = old code |
| 5 | `?v=` in the page source **before and after** the deploy; say both. Compare `assets.json` in the sites volume with the image's (an unchanged one is not a failure for plain-file assets, 180's §3) | `?v=` changed; if not, stop |
| 6 | Migrate output from the deploy log: expect only the lines under "What migrates"; then `DESCRIBE` on the cycle table's `alvoraa_scoring_model` and the review item table's `kra` (read-only, `bench --site <dev site> mariadb`) | both exist; mark column default `Item weights` |
| 7 | `SELECT alvoraa_scoring_model, COUNT(*) FROM \`tabAppraisal Cycle\` GROUP BY 1` on **every** dev site | **every existing cycle reads `Item weights`; zero blank; zero `By KRA`** (AC-14, AC-18). Write the counts down |
| 8 | Switch read-back (below), on each dev site | key absent or not `1` |
| 9 | Error Log: no new `kra` or recalculation rows in the hour after; hourly goal job runs without error | none new |
| 10 | Response headers of one signed-in score call, from the browser network tab (OPS-22) | no long public cache; write them down |

Name stack, container, site and tag in every result (lesson 3, hard rule). Never run `bench build` on a server.

**Switch.** The code (`kra_scoring.py` lines 36-38, 173-175, read today) reads the key `kra_scoring_new_cycles` and turns on only when `cstr(value) == "1"`. This **closes the two traps I named in §4**: the string `"1"` and the number 1 both turn it on; `"0"`, `0`, `true`, absent all stay off, which fails safe. The 60-second web cache of site config still applies (flip shows within about a minute, no restart). Read-back that prints only this key, never the whole file (it holds the database password). **Not run by me:**
```
docker exec devstack-backend-1 python3 -c "import json;print(json.load(open('sites/<dev site>/site_config.json')).get('kra_scoring_new_cycles'))"   # [FOR SURBHI TO APPROVE, read-only]
```
Setting it is a separate dev action on Surbhi's word, one site, then read it back: `bench --site <dev site> set-config -p kra_scoring_new_cycles 1` **[FOR SURBHI TO APPROVE, changes a dev tenant's config]**. On `main` it stays unset until she decides (OPS-23 / OPS-35).

**Step 4. Release B to `main`**, only on her word, after her dev testing, in the night window IST.
- Candidate: a branch of `main` plus the merge of the named dev SHA; start CI on it by hand and wait for green before the push (OPS-29): `gh workflow run CI --ref <candidate>` **[FOR SURBHI TO APPROVE]**.
- The release commit follows the existing pattern: `git merge <named dev SHA>` into `main`, message "Release <date>: dev <sha> into main — slice 178 ...", then `git push origin main` **[FOR SURBHI TO APPROVE; this deploys production when Build Image ends, not when CI ends]**. `deploy.yml` runs with `migrate=true` (proven in the workflow).
- Before the push: `git diff --stat origin/main <SHA>` must show only 178 and 180 files, and nothing under `deploy/` or `.github/` (nginx is shared by production and dev, lesson 13). Before naming the SHA: `git merge-base --is-ancestor <first 178 commit> <SHA>` must answer yes, and for 180 the answer decides option (a) or (b) below.
- After the deploy: the same checks 1 to 10 on `compose-*`, pin file `.image.env`, each production site (DTC, Grace, the demo, and aahr, teemac, tft which I have not seen). Check 7 expects `Item weights` on every cycle on every site, and **zero** `By KRA`. Do this on the night, again next morning, and after the first by-KRA cycle ever exists on dev.
- Do not read `deploy/server.env`; do not touch `/var/www/html/hr-app`.

### Order with 180, 179 and the blackout

| Slice | State today | What to do |
|---|---|---|
| 179 | On `main` (inside A, `b1ba19e42`) | Nothing. No hot-fix needed any more. Keep `TestHookEntriesSurvive` (OPS-30): the `KPI` hook list must still hold 179's guard and 178's two entries (the diff shows both, proven) |
| 180 | On `dev`, **below** 178; not on `main` (proven by `git log origin/main..origin/dev`). No migration | Option (a) one Release B carrying 180 and 178, if Surbhi has phone-tested 180 on dev; one fewer night, mixed blame accepted (OPS-S1). Option (b) release 180 first at SHA `9c0a5db27` (before 178's run), then 178 alone: possible only if 178's 31 commits stay a contiguous run above it. (b) costs one more night and one more deploy wait. **Recommend (a) if 180's phone test is done, else (b).** I did not read 180's test result |
| 178 | Local, 31 commits above `origin/dev` | Steps 1 to 4 |

**Blackout 30 Dec to 2 Jan: no push to `main`.** The last window that can start is the night of **28 to 29 Dec** (a deploy and its checks take 7+ minutes of waiting, so 29 to 30 Dec runs into the blackout). Inference from 180's OPS-S2; Surbhi confirms. If dev testing of 178 is not finished by the evening of 28 Dec, **178 waits until after 2 Jan**. It is not worth squeezing; nobody is waiting (no live tenant uses appraisals, §1 14 Dec look). Consider the same quiet for `dev` pushes in that week.

### Rollback (not rehearsed; time not re-measured)

1. **Switch off** first (about 60 s). Only needed if a by-KRA cycle was made; on `main` the switch stays off, so none exists.
2. **Previous image tag, migrations off** [FOR SURBHI TO APPROVE]: `gh workflow run Deploy --ref main -f environment=production -f image_tag=<previous prod tag> -f run_migrations=false` (inputs proven in `deploy.yml`; the exact tag is the one in `.image.env` before B, read it and write it down first). Lesson 14: for a hold or manual run name the ref deliberately. About 7 minutes (7 min 09 s production, 22 Sep; **not re-timed today**). Restart nginx after the backend is replaced (lesson 4).
3. **Before B starts, confirm that previous tag is listed in the package production pulls from** (`alvoraa-app`, not the old public `hr-app`). **Not checked.** A rollback to a tag that is not there is no rollback (lesson 20).
4. **Is the Custom Field harmless on the old code?** Inferred yes, not run: the old code never reads `alvoraa_scoring_model`; Frappe shows an unused Custom Field in the cycle form and ignores it. The new `kra` column is nullable and unread. Neither blocks a save on old code (neither is mandatory; the mark has a default). **Rehearse once on dev:** deploy the previous dev tag with migrations off, open and save an old cycle, and say what happened. **The one thing a rollback cannot undo:** a by-KRA cycle, whose copies carry a `kra` the old code ignores while reading item weights they do not hold. Hence the switch stays off on `main`.
5. The mark is guarded on new code only. After rollback an old-code user could edit the mark in Desk; harmless while no by-KRA cycle exists.

### What reaches every tenant with the switch off (extends OPS-33)

Four items from §4, plus one I found in the notes. **Release note must name all five:** (1) HR reads of goals and KPIs follow Company (SEC-10); (2) Generate appraisals limited to HR's company scope, old cycles included (SEC-7); (3) the lock widens and a manager may delete a measure; (4) the Goals page rounds differently in three places; (5) **`permissions.py`: HR sees Employees by Company and own subtree** (03, Part 2 table). Whether (5) is gated by the switch: **inferred not**; I did not read the code path. A multi-company HR user on a live tenant could see a shorter employee list. Recommend a read-only look at HR users' companies on DTC, Grace and aahr, teemac, tft before B (not run).

### Test-order sensitivity, and what it means for CI shards

Fact (03, 04): the 178 ready-list and review tests count people and goals in a company, so **leftover goals and people from other test modules on the same site change their counts**. On the old `test_site`, two review tests failed (`6 != 2`, a list with "Cascade" people) and passed on a fresh site `fresh178`.

What that means for CI (inferred from `ci.yml` and `ci_test_part.py`, not run):
- Each of the 7 matrix jobs is its own runner with its own fresh `test_site`. **The `alvoraa_goals` tests that left the leftovers run only in the `payroll` job** (`--app alvoraa_goals`), a different site from the 178 tests (which are `alvoraa_portal` files, parts 1 to 6). So that pollution **cannot reach** them in CI.
- **Inside parts 1 to 6**, the 178 files share a site with every `alvoraa_portal` module cut into the same part, in Frappe's file order. Any such module that runs earlier and leaves goals or people in the same company could shift a count. **Not proven either way.**
- The five 178 files are not in `ci_test_timings.json`, so each counts as the median file; which part holds them cannot be known without `ci_test_part.py --list` on a bench (**not run**). Their part may change when timings are refreshed.
- **So the dev CI run is the test.** If one 178 file fails in one part with a count mismatch: re-run that part once, then read the failure, do not keep re-running. If it fails twice, it is pollution: **fix the test to count only its own company's rows** (smallest change; owner `hrms-fullstack-engineer`). No shard rule, no new job.
- **Locally:** run the 178 files before the other modules, or on a fresh site built as CI builds it. Never judge a 178 failure on a reused `test_site`.

### Capacity, monitoring, what to watch
- **Cost to run: about zero.** No container, queue, job, cache, worker, volume or nginx rule (diff has no `deploy/` or `.github/`). `portal.js` grows 479 lines raw (about 4 to 7 KB gzipped, estimate from §2).
- **Not measured:** 363-person generate time against the 120 s request limit (OPS-21), the 3G page time, the migrate time. **If generate passes 120 s, it becomes a background job on `long` and `worker-long` must listen (lesson 1); that comes back to Surbhi, not added quietly.**
- **Watch:** Error Log rows titled for the recalculation (OPS-36; a swallowed failure is only visible there); cycle counts by mark (check 7); submitted appraisals against the pre-release snapshot; worker heartbeats; disk before the image pull (lessons 15, 16). **Never** at month-end close or on the night of a payroll run.
- No new alert. The Error Log read is enough while no live client uses appraisals.

### New items

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-37 | Treat Release A as done. Release B carries 180 and 178 (option a) if Surbhi has phone-tested 180 on dev; else release 180 alone at `9c0a5db27` first (option b). Name the SHA and run the `merge-base --is-ancestor` checks in the release note | 180 is below 178 on dev, so "178 alone" is gone unless 180 goes first | A release that carries code nobody planned for | Recommend, P2 | |
| OPS-38 | Dev push in one batch, wait for the full 7-job CI to finish green, then dev checks 1 to 10. Treat that CI run as the first real test of the whole `alvoraa_portal` app on 178 | The app was never run on this branch (04) | A red part found after production is touched | Recommend, P1 | |
| OPS-39 | Landing proof by content strings (check 4), `?v=` before and after, three-way proof, never the green run | The deploy checks 200 and size only | A green deploy of old code | Recommend, P1 | |
| OPS-40 | Dev check 7: every cycle reads `Item weights`, none blank, none `By KRA`, counted per dev site; the same on each production site after B | Proven in source only; not yet run on a copy | A flipped or blank mark on migrate | Recommend, P1 | |
| OPS-41 | Rehearse the rollback on dev once (previous dev tag, migrations off, open and save an old cycle) and time it; confirm the previous production tag is in the `alvoraa-app` package before B starts | Lesson 20 and 22; both unchecked | A rollback that cannot pull or cannot save | Recommend, P1 | |
| OPS-42 | No push to `main` from 30 Dec to 2 Jan. Last start: night of 28 to 29 Dec. If dev testing is not finished by the evening of 28 Dec, 178 waits | Pay week, shared nginx | Production risk in the busiest week | Recommend, P2 | |
| OPS-43 | Release note names all five live changes with the switch off; look at HR users' companies on the five production sites before B | Item (5) was not in my §4 list | A shorter employee list with no warning | Recommend, P2 | |
| OPS-44 | Test-order sensitivity: read a single-part count failure once, then fix the test to its own company; refresh `ci_test_timings.json` later | Cannot be known before CI runs | Hours lost re-running a shard | Consider, P3 | |
| OPS-45 | Do not bump the DocType `modified` dates; read the `kra` column on dev instead | The hash rule imports changed DocType files | Wasted edit; the real proof is the read-back | FYI, P4 | |

### Conflicts
One, named: **speed against reversibility** on B. One release (a) saves a night and carries 180's layout and 178's scoring together; two releases (b) keep blame clean at the cost of a night, with the blackout close. I lean (a) because neither slice has a migration of weight. It is her call.

### Not checked (this section)
CI and Deploy run state; whether Release A's deploy landed and the tag production runs; the previous tag in the package; any live site (DTC, Grace, demo, aahr, teemac, tft); dev site folder names; Frappe version in production's image; the 363-person generate; the migrate time; the part that holds the 178 test files; 180's phone-test result; whether (5) is switch-gated.

### Leftovers and subtract pass
Left behind: nothing on any container or site. This file was copied from the main checkout's untracked copy into the worktree to add §5 (the main checkout's copy still ends at §4, so the two now differ). Removed from my draft: a full `REHEARSAL.md` run for B (kept "Consider"), a new CI job or shard rule for test order, an index and a cache. Nothing else removed.
