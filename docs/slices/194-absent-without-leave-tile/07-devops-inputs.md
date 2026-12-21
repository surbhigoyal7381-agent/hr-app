# 07 · DevOps inputs - slice 194, absent-without-leave tile

Author: `hrms-devops-engineer` (advice only; every Decision cell is left blank for Surbhi).
Risk tier: not named in my brief. This reads attendance of other people, so I treat it as **Tier 1** (personal data, who sees what). Sonnet-level brief work is fine; the build and review should follow Tier 1.

What I read: worktree `/Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile`, branch `slice/194-absent-without-leave-tile`, HEAD `8d4f780c` (checked with `git rev-parse`). **I did not touch any bench, dev site or production, and I measured nothing.** Every number below is therefore a read figure or an estimate, labelled.

Labels: **proven** = read in a file this session. **inferred** = drawn from what I read. **estimate** / **not checked** as stated.

## §1 Brief - 21 Dec 2026

### The short answer

**Recommend: no scheduled job, no stored result, no cache. Compute the two lists live, in the database, when Home loads, and prove it with a measurement before the build.** This is the cheapest rung that can meet the need, and it adds no container, queue, table or job to run.

### What the code already does (proven)

| Fact | Where |
|---|---|
| `get_home` builds Home in one call. Each card runs inside `_card(...)` with a default, so a failing card does not break the page. | `alvoraa_portal/alvoraa_portal/home_api.py:729-860` |
| Home already has a manager/HR "team today" card. It finds the group with `_scope_filters`: HR = `permitted_employee_filters()` pushed into the query, manager = `reports_to = me`. | `home_api.py:384-405`, `511-529` |
| That card counts in the database and says why: a name list read into Python and sent back as `IN (...)` cannot be capped honestly, so "the scope stays in the database". It drives from Attendance and its date index (12 ms vs 52 ms on the 981-person fixture, as written in the docstring - a past measurement I did not repeat). | `home_api.py:408-454`; `.claude/context/nfr-budget.md` (query rows, line ~64-65) |
| The Home payload is a closed list, `HOME_KEYS`. A new tile means a new key in that list, or a separate call. | `home_api.py:64-72` |
| `team_today` is **counts only - never names, never reasons.** | `home_api.py:72`, `518-519` |
| Home has a "no question asked twice" test for employee, manager and HR logins, and a one-call memo that dies with the call. | `tests/test_no_repeat_queries_044.py:106-114`; `call_cache.py:1-40` |
| Attendance has single-column indexes on `employee`, `status` and `attendance_date`. `company` and `leave_application` are **not** indexed. No custom index on Attendance exists in our apps (grep of `add_index` found only Attendance Deduction). | `hrms/hrms/hr/doctype/attendance/attendance.json` (read by script); `hrms/.../attendance_deduction.py:263` |
| Absent rows are written by the shift's auto-attendance for working days with no check-in, so a missed day is a real row, not a gap. | `hrms/hrms/hr/doctype/shift_type/shift_type.py:302-314` |
| Attendance is rewritten after submit: hooks on `validate`, `on_update_after_submit`, `on_cancel`, `before_cancel`. | `alvoraa_portal/alvoraa_portal/hooks.py:237-266` |
| The only scheduler lines that exist: `all`, `hourly`, `daily`, plus `cron`. `daily` already carries seven or more jobs. | `hooks.py:864-904` |

### Query budgets - what exists and what does not (proven, with a correction)

- **Home itself has no fixed statement budget in any test I found.** What guards it is "no repeated question" (044) and the flatness idea in `nfr-budget.md`: the count must be the **same for 20 people as for 1,000** (the file's own words, Performance table).
- The "25" is `BUDGET = 25` for **`get_inbox`** in `test_inbox_parts_042.py:474` (class `TestTheQueryCountIsBounded`). It is not a Home budget, and I did not find a separate bell number in that file.
- The approvals page is `PAGE_BUDGET = 65` in `test_approvals_099.py:188`, raised from 62 on 21 Dec 2026, "measured 57 on 6 Dec". It tests `inbox_api.get_inbox` (`:195-206`).
- **Consequence:** put the tile's reads in **Home or its own call, not in the Inbox or bell** (`get_nav_counts`, `inbox_api.py:1425`). The Inbox budget has already been nudged up three times in two months; this tile has nothing to do with it and must not push it again. Inference, from the budget history in the comment at `test_approvals_099.py:178-188`.
- If the tile is added to Home, the build needs a **new Home statement count test** (same number for 20 and for 1,000 people) - there is none to edit. I list this as OPS-3.

### What it adds to run

| Option | Adds to run | Verdict |
|---|---|---|
| **A. Live query on Home load** | Two aggregate statements on Attendance (one per list) plus a NOT EXISTS against Leave Application, no new object. Per Home load, per manager/HR person, not per employee. | **Recommend** |
| B. Nightly job + stored table | New scheduled job, new table or DocType, new retention/backup duty, and invalidation hooks on every Attendance rewrite (reprocessing, regularisation, cancel). Stale until the next run. | Reject unless A misses the budget on a measurement |
| C. Cache in Redis with a timeout | Needs the same invalidation, and a permission change (HR removed from a company) must also clear it. The repo's own rule is that scope answers are never remembered beyond one call. | Reject |

Why B and C lose: **the scheduler ticks about every 4 minutes** (memory note, not re-measured), so "nightly" is easy, but any stored list is wrong the moment HR regularises a day, and the existing code deliberately has no cross-request memory of who may see whom (`call_cache.py` docstring). Wrongness here is a name wrongly on or off a "no leave" list - an HR and pay-adjacent matter, so it costs more than a few ms saved.

### Shape of the live query (advice, not built; the design is the engineer's)

- **List (b), 7 or more days this month:** one `GROUP BY employee HAVING COUNT(*) >= 7` over Attendance where `attendance_date` is in the month, status Absent, docstatus 1, employee in the caller's scope (a sub-select, not an id list). The date index keeps it to this month's rows.
- **List (a), 7 in a row:** the same read, over a short window, then the run length found in one pass. Please keep the window bounded (the current month plus the last 6 days of the previous one, so a streak that crosses the month end is not missed). Inference: that is at most about 37 days of rows per person.
- **"Without a leave application"** is a NOT EXISTS against Leave Application on employee and date range. `leave_application` on Attendance is not indexed (proven above), and I did not read the Leave Application indexes (**not checked**).
- Size estimate (**estimate, not measured**): DTC about 600 people (the figure in the brief) x about 37 days = at most about 22,000 Attendance rows scanned for the widest HR view, and the tile reads only Absent ones. The existing card runs in about 12 ms on 981 people for one day; a month is roughly 30x more rows, so I **expect tens of milliseconds, not hundreds**. That is a guess until it is timed.

### Red flags

1. **P2 - Names on Home break an existing rule.** Home's team card is deliberately "counts only - never names" (`home_api.py:72`). A tile that lists employees is a new kind of Home content: names of people who are absent. Recommend the tile show a **count** (and "see list"), with the names on a permission-checked page or call behind it, so Home keeps its "no names on first paint" property. This is a product and privacy call: owners `hrms-product-manager` and `hrms-security-privacy-engineer`.
2. **P2 - The definition changes the answer and the query.** Absent rows exist only on working days (`shift_type.py:302-314`), and weekly offs and holidays are not Absent rows. So "7 in a row" can mean 7 calendar days or 7 working days, and a weekly off in the middle either breaks the run or not. Ambala's weekly off is Monday (memory note, not re-read), so one rule will not read the same everywhere. Question for the PM: *calendar days or working days, and does a weekly off or holiday inside the run break it?* My default if no answer: working days, weekly off and holiday do not break the run.
3. **P2 - Held days and one-punch days.** The product has "Held" days and a rule "one punch = present, not absent" (memory notes, not re-read this session). Make sure the tile counts only real Absent rows and says what it does with Held. Question for the PM and BA.
4. **P3 - An Absent row with a pending (not yet approved) leave application.** The brief says "without a leave application". Is a *pending* one a leave application? It changes who is named. For the BA.
5. **P3 - Scope for CXO.** HR is `permitted_companies()` (`home_api.py:~800`); CXO "all companies" falls out of the same helper in my reading (inference), so it should need no new rule, but the test must include one CXO login with several companies.
6. **P3 - Month start.** Early in the month list (b) is nearly empty by design; the tile must not read as "nobody is absent". Design question, `hrms-ux-designer`.

### Rough run cost

- **Infrastructure: nil.** No new container, volume, queue, job, table, image or dependency (option A). So no change to Compose, the Dockerfile, nginx, backups or the pin files, and **no migrate is needed unless a new index is added.**
- **Per-load cost: estimate only** - two extra statements on Home for a manager or HR user; none for a plain employee. Staff who are neither manager nor HR should skip the tile's statements entirely (this is what the existing card does with `_scope_filters`, `home_api.py:397-405`). Whether a manager's Home call stays inside `nfr-budget.md` (core HR/manager view p95 <= 1.5 s, whitelisted call p95 <= 500 ms) is **not checked**.
- **A new index is not recommended on suspicion.** Rule: only if the timed query misses the budget. If it does, one composite index on Attendance `(attendance_date, status)` is the likely candidate, and it adds a migrate and a table-wide index build on every tenant (inference; table size on dev and production **not checked**).

### OPS rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Compute both lists live in the database on Home load. No scheduled job, no stored table, no cache. | Smallest rung; repo already counts in the database from the date index and never remembers who may see whom across requests (`home_api.py:408-454`, `call_cache.py`). | A stored list goes stale at every reprocess or regularisation and needs hooks on four Attendance events (`hooks.py:237-266`). | Recommend | |
| OPS-2 | Show a count and a link on Home; keep names on a permission-checked screen or call. | Home's team card is "counts only - never names" (`home_api.py:72`). | Names of absent staff on first paint, for a manager's whole team or an HR company's whole headcount. | Recommend (P2, needs PM and security) | |
| OPS-3 | Add a Home statement-count test: same count for 20 and for 1,000 people, for a manager, an HR and a CXO login. There is no Home budget to edit today. | `nfr-budget.md` makes the **property** the gate; today's tests guard repeats, not the total. | The tile can add a query per person and nothing fails. | Recommend | |
| OPS-4 | Time the query on a copy of real-sized data **before** deciding on any index or job: local bench with a 600-person fixture first, then dev, read-only. | `nfr-budget.md`: never recommend an index or cache on suspicion. | Either an index nobody needed, or a slow Home nobody saw. | Recommend | |
| OPS-5 | Do not put this tile's reads in the Inbox or the bell (`get_nav_counts`). | The Inbox budgets (25 and 65) have already been raised three times; this tile is not an approval. | Another budget bump and a slower Inbox for every user, not only managers. | Recommend | |
| OPS-6 | PM to settle "in a row" (calendar vs working days, weekly off, holiday, Held, pending leave) before the spec. | Changes the query shape and who is named. | A list that is wrong for one tenant and right for another. | Recommend (P2) | |
| OPS-7 | Treat a nightly job as the **fallback only if OPS-4 misses 500 ms**, and say then what removes it. | Keeps a job from arriving on a guess. | n/a | Consider | |

### What I did not check

- Attendance and Leave Application row counts and index state on dev and production, and any query timing. **Not checked.**
- Leave Application's indexes. **Not checked.**
- Whether `permitted_companies()` returns all companies for a CXO. Read only as far as `home_api.py` calls it.
- The exact line of the `is_hr` call (I wrote `~800`); read `home_api.py:793-800` before quoting it.

### Subtract pass

Removed from my first draft: a proposal for a separate "Home counts" cache key, a Redis TTL option with per-user keys, and a suggestion to add a composite index now. Each fails the "measured number first" rule. Kept only the fallback of OPS-7, because the engineer will otherwise be asked "what if it is slow" and should have an answer ready.

Left behind by me: nothing. No container started, no site or setting changed, no commit.
