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

---

## §2 Design - 21 Dec 2026

What I read: worktree `/Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile`, branch `slice/194-absent-without-leave-tile`, HEAD `a7a98bfe` (checked with `git rev-parse` today; my §1 above says `8d4f780c`, which was the HEAD then). Files: `01b-ux-design.md`, `prototype-v1/index.html` (49,475 bytes, **size only; I did not open it in a browser**), `deploy/nginx.conf`, `home_api.py`, `next-home.js`, `next-frame.js`, `hrms-employee.html`, `field_app_pwa.py`. **I touched no bench, dev site, production or container, and timed nothing.** Every size is an estimate and says so.

### Bad news first

1. **P1 - The one way "Could not check" turns into "No one" is already in the code.** `_card(name, fn, default=None)` returns `{"error": True}` only when `default` is `None`. If any default is passed, a failure returns that default silently (`home_api.py:95-107`). If the engineer writes `_card("absent", fn, default=[])` the tile reads **"No one"** the moment the query breaks. OPS-8.
2. **P2 - The employee's own line has no data source in the design.** The UX table says "Loading: none (no call)" for an employee (`01b-ux-design.md` section 5), yet the line only shows when that person is on a list. Something must tell it. If it were the tile's call, every employee Home load would pay a second round trip, and employees are most of the users. OPS-10.
3. **P2 - The portal's own call has no time limit.** `send()` uses `fetch(...)` with no timeout or abort (`next-frame.js:313-318`, read in full for those lines; no `AbortController` or `timeout` string in the file, grep returned nothing). On a bad 3G patch, "Checking who is absent..." can stay on screen for ever. That is neither "names" nor "no one", and a manager will read it as "nothing to see". OPS-9.

### 1. Page weight and load time on a 3G phone

| Item | Size or cost | Label |
|---|---|---|
| Portal page HTML, `/hrms-employee` | about 1.05 MB raw, about 235 KB gzipped, measured 22 Sep 2026 by the file's author | proven only as a quote of that comment (`deploy/nginx.conf:1-4`); **not re-measured** |
| Scripts: `next-home.js` 14,603 B, `next-frame.js` 58,440 B, `portal.js` 1,748,264 B | raw file sizes today | proven (`ls -la` of `public/js/ess/`) |
| Scripts and styles are served from `/assets/` with `Cache-Control: public, immutable` for 30 days | a repeat visit pays nothing for them | proven (`nginx.conf:262-266`) |
| The tile's own code, if it goes into `next-home.js` | estimate 3 to 5 KB raw, 1 to 2 KB gzipped, from the size of the existing card code | **estimate** |
| The tile's own code, if it goes into a **new** script file | the same bytes, plus one more template file the portal page must fetch. The page already counts include files because each one takes a template cache slot (`hrms-employee.html:33-38`) | proven for the comment; the cost of one more is **not checked** |
| Tile answer, Home view: 2 lists x 3 rows, counts, `up to` date | about 1 KB of JSON for a name, id, store, run length and dates per row (about 150 B a row); rows 6 | **estimate** |
| Sheet page, "Show 25 more": up to 25 rows per list | about 4 to 8 KB raw for both lists; about 1.5 to 3 KB gzipped | **estimate** |
| Gzip applies to `application/json` on `/api/` | proven (`nginx.conf:130-154`, `gzip_types` lists it). Answers under 1 KB (`gzip_min_length 1024`, line 136) go uncompressed, which is fine at that size | proven |
| Media, fonts, images, video | **none.** The prototype is one HTML file with no outside scripts (`01b-ux-design.md` header, point 1). The card uses text and a chevron. | proven for the design doc; the prototype file not opened |

**What this means on a 3G phone (inference).** The tile adds no new image or font and adds at most a few KB of script, which the browser keeps after the first visit. The only cost that scales with the slow link is the **extra request**: one round trip plus the server's time. At the 2.5 s budget for employee-facing screens (`nfr-budget.md` section 2), a round trip on a slow mobile link is a few hundred milliseconds, so **it fits only if it does not sit in front of the first paint.** I did not time any of it.

**The timing rule that keeps it inside the budget (recommend):**
- Home draws from `get_home` exactly as today (`next-home.js:76-80`).
- The tile's call starts **when Home draws**, and the card slot shows a slim "Checking who is absent..." row of fixed height, so nothing jumps when the answer lands. That matches the design (01b section 5, step 1).
- Starting it in parallel with `get_home` would hide up to one round trip, but it makes the call for people who are not managers. The best order is below, under "When it fires".

**Assumptions I could not close:** the phone profile. The brief names 360 px DTC handsets, not a network speed. **[ASSUMPTION]** the 2.5 s line means the Lighthouse "slow 4G / fast 3G" throttle. Ask: which profile is the gate? My default: slow 4G, because it is the one the existing tests would use if they existed.

### 2. What the extra call costs per Home load, and when it fires

- **Network:** one more POST to `/api/method/<tile>` for a manager or HR person. The portal's `send()` is always a POST with the CSRF token (`next-frame.js:313-318`). **Proven.**
- **Server:** in my §1 I estimated two statements plus a NOT EXISTS, tens of milliseconds, **not timed**. That stays an estimate until OPS-4 is done on a 600-person fixture.
- **Rate limit:** every `/api/` request is counted per IP at 120 per minute, burst 30 (`nginx.conf:111` zone, `:347-348` use). A shop with many phones on one wifi shares one count. One extra call per manager Home load is small, but "Try again" and "Show 25 more" also count. **How many calls Home makes today at load: not checked.** OPS-9 adds one fix that helps.
- **Who pays:** only a manager or HR login, once per Home open. A plain employee must not call it. Proven pattern: `_scope_filters` returns `"none"` for someone with no reports and no HR role (`home_api.py:384-405`), so the server already knows who is a manager.
- **When it fires, recommended:**
  1. `get_home` returns. It already knows if the person has reports or is HR. **Recommend** one small flag in the Home answer ("show the absent tile: yes/no"), not a new call to find out. `HOME_KEYS` is a closed list, so this is one new key (`home_api.py:64-72`).
  2. Only if the flag is yes, the tile call fires. A plain employee pays nothing.
  3. The server refuses anyone who is not a manager or HR anyway (a second, independent check, same as Guest in `get_home`, `home_api.py:729-746`).
  4. Cost of firing after, not with, `get_home`: the tile appears one round trip later. I judge that fine because the tile is a slim row until then. **Inference.**
- **Not on every re-open of Home inside one visit.** If the engineer lets the tile call again on each tab switch, that is the load that grows. **Recommend:** one call per full Home draw, plus the Try again button. The same one-call-per-draw rule applies to the sheet: one call per page of 25.
- **Do not put it in `get_nav_counts` or the Inbox.** Same reason as OPS-5 in §1.

### 3. Caching: store nothing, compute on read

**I agree with the brief. Nothing is stored and nothing is cached by us.** The tile reads Attendance live (OPS-1). What each layer does, read from the files:

| Layer | What happens to the tile's answer | Label |
|---|---|---|
| nginx | `location /api/` has no `proxy_cache`, no `expires`, no `Cache-Control` (`nginx.conf:347-358`). The only cache header in the file is for `/assets/` (`:262-266`). A grep for `proxy_cache` found nothing. | proven |
| Browser | The call is a POST (`next-frame.js:317`). A browser does not store a POST answer for reuse. | proven for POST; browser behaviour is **inference** from the HTTP rules |
| Service worker | The portal's worker handles no fetch events (`self.addEventListener('fetch', function (e) { return; })`) and its page says "the worker caches nothing" (`field_app_pwa.py` worker text; `hrms-employee.html:99`). It is served `no-cache, no-store` (`field_app_pwa.py:427`). | proven |
| Frappe, per call | `get_home` opens a memo that is torn down in a `finally` (`home_api.py:748-756`; `call_cache.py`). The tile should do the same: scope answers live for one call and no longer. | proven for `get_home`; the tile's code is not written |
| Redis | Nothing. Recommend none. A cached list would name a person after HR moved them, regularised a day, or removed the manager's rights. | inference; the same argument as option C in §1 |

**One gap I could not close: the back button after logout.** On a shared phone, a manager logs out and the next person presses Back. Some browsers restore the old page, with names in it, from memory without asking the server. I found no `no-store` on the portal page itself (`www/hrms-employee.py` does not exist; the page is the template `hrms-employee.html`, and a grep for `no_cache`, `no-store` in `hooks.py` found nothing). **Not checked on a real phone.** This is the "no name in browser storage after logout" item the designer asked for (01b section 7). Smallest fix to try first: clear the tile and sheet from the page when the page is hidden or signed out. Owner: `hrms-security-privacy-engineer` to rule on it; engineer to test on a phone.

### 4. What must never be public, cached or logged

Names of absent people are personal data about a person who may not know they are on a list. Rules for the build (each one is a test the test engineer can write):

| # | Rule | Where it bites |
|---|---|---|
| N1 | The tile's method is whitelisted **without** `allow_guest`. `portal_service_worker` is the only call here with `allow_guest=True` and it is not ours (`field_app_pwa.py:~417`). | A guest call returns names |
| N2 | **No name, employee id or date in the URL.** Use POST with the arguments in the body, as `send()` already does. | URLs go into nginx access logs and browser history. The log format called `main` is **not defined in this file**, so I could not read what it records (**not checked**) |
| N3 | No response header that lets a shared cache keep it. Recommend an explicit `Cache-Control: no-store` on the tile's answer, because today's file leaves it to nobody. | An office proxy or a future CDN. `gzip_proxied any` is there because Cloudflare's proxy "is ever switched on" (`nginx.conf:140-145`), so this is not far-fetched |
| N4 | Never put a name into `frappe.log_error` or a log line. `home_api` already does this for its cards (`_card`, docstring, `home_api.py:95-100`, "never the caller's employee id or anything about a person"). Keep it for the tile and for its tests' failure messages. | Error Log rows are readable by System Managers |
| N5 | Never use a name or id as a Redis key, a job argument or a command-line argument (lesson 9). | The tile has no job, so nothing to do. Say it in the spec so nobody adds one |
| N6 | Nothing in `localStorage` or `sessionStorage`. The portal uses `localStorage` only for the theme (`next-frame.js:1053-1058`, grep of `next-*.js` found only those). | Names left on a phone |
| N7 | The sheet and the tile are built with the frame's `esc` helper (`next-home.js:14-19`, AC-60). A name that holds markup shows as text. | Cross-site scripting through a name |
| N8 | The server decides scope in the database from the caller's own login; the browser never sends a company or employee to list. | A manager changing an argument to read another team. The sheet's paging argument (offset only) is the one thing the browser sends |
| N9 | No reason, leave type or punch time is returned, not even hidden in the JSON (01b section 6.1, "no reason is ever shown"). | The browser's developer tools show the whole answer |

### 5. Failure behaviour: "Could not check" must never read as "No one"

Four ways it can fail, and what must happen. **All of these are design rules for the build; the code is not written.**

| Failure | What the screen says | How the server and client must tell it apart |
|---|---|---|
| The request fails, drops or times out | "Could not check who is absent just now. This is not an all-clear." and Try again | The client treats **anything that is not a complete, well-formed answer** as a failure: no `checked_up_to` date, or a list that is not a list. "No one" is drawn only from an answer that contains the date and two lists |
| The server code throws | The same card. | **Do not catch and return empty lists.** Either let the error out, or return `{"error": true}` as `_card` does when `default` is `None` (`home_api.py:107`). Never pass `default=[]` (OPS-8) |
| One list works and the other fails | Draw the list that worked. The failed list says "Could not check" in its own heading. | Return each list with its own state. A single combined empty value hides which half failed |
| The scope lookup fails (company list, reports) | Same as failure one. | The scope must not default to "nobody". `_scope_filters` returns `("none", None)` for a person with no reports (`home_api.py:405`); that is **a normal answer for a plain employee** and must not be what a broken lookup produces for a manager |
| The page hangs | "Could not check..." after a time limit, with Try again | A 10 second abort on this call (OPS-9). **Estimate:** 10 s is my pick, not a measured figure |

**How the two "No one" cases differ in the design** (01b section 5): manager with nobody draws **nothing**; HR with nobody draws "No one ... Checked up to Tue 15 Dec." That makes **the manager's silent empty the dangerous one** - a failure that draws nothing would look exactly like an all-clear. So for a manager the error card is the only thing that tells the failure apart. **Recommend** the test pins it: with the server code made to throw, the manager's Home shows the error card, never nothing. That test must be seen to fail first (rule 5 of the verify file).

The prototype cannot prove any of this; it draws the error card but has no server (**not checked** beyond reading the section text).

### OPS rows - §2

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-8 | Never pass a default to `_card` for the tile. Failure returns `{"error": True}`; the client draws "No one" only from an answer that holds the `checked up to` date and two lists. Add a test that makes the query throw and asserts the manager's Home shows the error card. | `_card` returns the default silently when one is given (`home_api.py:107`). | A broken query reads as an all-clear for a manager. It looks identical to a clean day. | **P1 - Recommend** | |
| OPS-9 | Put a 10 second limit on the tile's call, so a stuck request becomes "Could not check". `send()` has none today (`next-frame.js:313-318`). Also keep Try again to one press at a time. | A hung request on 3G stays on "Checking..." for ever. | The manager reads silence as nothing to see. Repeated presses add to the per-IP count (120 a minute, `nginx.conf:347`). | P2 - Recommend | |
| OPS-10 | Give the employee's own line **its own data path**: one small, indexed statement for the person's own days, inside `get_home` (no extra round trip), not a second call. Settle this before the spec. | The UX doc says an employee makes no call, but the line needs data. The tile's call is for managers and HR only. | Either the line never shows, or every employee Home load gets a second request on a slow phone. | P2 - Recommend (owner: engineer and BA) | |
| OPS-11 | Fire the tile call **after** `get_home` returns and only when the Home answer carries a flag saying this login is a manager or HR. One new key. | A plain employee pays nothing; the first paint is unchanged. | Every login pays a call, or Home waits on the tile. | P2 - Recommend | |
| OPS-12 | Put the tile's code in `next-home.js`, not a new script file. Measure the real size after the build. | One fewer file for the portal page to fetch (`hrms-employee.html:33-38`). | One more template slot used on a page that already counts them. | P3 - Consider | |
| OPS-13 | The tile's answer carries `Cache-Control: no-store`, travels by POST, and carries no name in a URL or a log line. Test the response header. | Nothing in nginx stops a shared cache today; the only cache rule in the file is for `/assets/` (`nginx.conf:262-266`). | A name on an office proxy or a future CDN. | P2 - Recommend | |
| OPS-14 | Rule on the back button after logout with a test on a real phone; the smallest fix is to clear the tile and sheet when the page is hidden. | No `no-store` on the portal page found. Names on a shared phone. | A second person sees a list after the first logs out. | P2 - Recommend (owner: security, then engineer) | |
| OPS-15 | Add a test for the Home size and the first-paint rule: the first Home answer (`get_home`) holds no names from this tile. | Brief section 15 and UX 7: "Home's first paint stays names-free". | A later change moves names into `get_home` quietly. | P3 - Recommend | |
| OPS-16 | State the 3G profile that counts as the gate (slow 4G or fast 3G, throttled), then time Home once with the tile on a throttled phone profile on the local bench, read-only. | `nfr-budget.md` gives ≤ 2.5 s but no profile. Everything in section 1 is an estimate until then. | A guess read as proof (the exact trap `nfr-budget.md` warns of). | P3 - Recommend | |

### Not checked

- Real Home weight, any timing, and the number of calls Home makes today: **not checked**. No login, no bench.
- The `main` access-log format: **not checked** (not in `deploy/nginx.conf`; probably the image's base file).
- Whether Frappe adds a `Cache-Control` header of its own to `/api/method/` answers: **not checked** (no live request made). N3 asks for an explicit one so this does not matter.
- Browser Back-after-logout behaviour: **not checked**.
- Prototype timings and the first-screen figures in 01b section 3 are the designer's drawn numbers; I did not re-run them.

### Subtract pass

Removed from my draft: a CDN suggestion for the tile, a "prefetch the tile in the Home call" idea (it undoes the names-free first paint), a request to add `Cache-Control` rules to `deploy/nginx.conf` (a change there touches the live site's proxy, lesson 13; the header belongs in the tile's own response instead), and a separate load test. Kept nothing that adds a container, job, table or setting. **Nginx, Compose, the Dockerfile, the pin files and migrate are all unchanged by this design.**

Left behind by me: nothing. No container, site, setting or commit. One file edited: this one.

---

## §3 Requirements - 21 Dec 2026

Worktree `/Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile`, branch `slice/194-absent-without-leave-tile`. Read this session: §1 and §2 above and `01b-ux-design.md` including "Her decision on the design". **I ran no command against any bench, site, container or server, and measured nothing.** The only file I edited is this one. Labels: **proven** = read in a file; **inferred** = drawn from what I read; **not checked** = I did not look.

### Bad news first

1. **P1 - No number in this slice is measured yet.** Page weight, query time and the 3G figure are all estimates from §1 and §2. R3, R4 and R19 are the three measurements that turn them into facts. Until they are done the build cannot claim the NFRs are met.
2. **P1 - A failed query can read as "No one".** `_card` returns its default silently when one is passed (`home_api.py:95-107`, proven in §2). For a manager the card is hidden when empty, so a failure that draws nothing looks exactly like an all-clear. R1 closes this.
3. **P2 - The employee's own line has no data source yet** (R9). Her call is needed on where it comes from.

### Her design decisions these requirements assume (read from 01b, "Her decision")

Tile above "Pending for you" (After 1). 3 rows per list on a phone. No strip. Agency staff on neither list. Managers see direct reports only. Still at defaults: Q5 (multi-company HR scope) and Q6 (no "HR is handling this" mark). **Q5 changes the query's scope clause, so the spec should settle it before the build.**

### What is NOT needed (each is a requirement that nothing is added)

| Area | Requirement | Label |
|---|---|---|
| Queues and workers | None. No background job, no scheduled job, no new queue, no worker change. A job argument or Redis key never holds a name or id. | Inferred from OPS-1 (live read). If the 500 ms test (R4) fails, a job is the fallback and this section reopens. |
| Backups and retention | Nothing new is stored: no table, no DocType, no file, no field. Backup size, retention and restore are unchanged. | Inferred: design stores nothing. |
| Secrets | None. No key, token or setting is added. | Inferred. |
| Image, Compose, pins | No change to Dockerfile, `deploy/compose/*.yml`, pin files or `deploy/nginx.conf` (touching it changes the live proxy, lesson 13). | Proven for the files named in §2 not needing a change; the build must confirm by diff. |
| Migrate | None, unless R4 fails and an index is the measured fix. A new field or DocType in this slice is a scope change and goes back to her. | Inferred. |

### Final requirement list

"Her decision" is blank where she must rule. "Test" says how someone other than me can prove it.

| ID | Requirement | From | Test (how it is proven) | Level | Her decision |
|---|---|---|---|---|---|
| R1 | Failure never reads as "No one". The tile passes **no default** to `_card`. A failure returns `{"error": true}`. The screen draws "No one" only from an answer that holds the checked-up-to date and both lists. A manager whose query fails sees the error card, never nothing. | OPS-8 | Make the query throw. Assert the manager's Home shows the error card. **Watch this test fail first** with a default put back. | P1 | |
| R2 | One list may fail alone. Each list carries its own state, and the failed one says "Could not check" in its own heading. | §2 table | Fail list B only. List A draws, B shows the message. | P2 | |
| R3 | **Statement count is flat.** Home with the tile runs the **same number of statements for 20 and for 1,000 people**, for a manager, an HR and a CXO login (CXO with several companies). There is no Home budget today, so this test is new. | OPS-3 | Seed 20 and 1,000 people; count with the repo's existing statement counter; assert equal. Record the number in the test. | P1 | |
| R4 | **Time on real-sized data before any index.** Time the tile's call on a 600-person fixture, local bench first, then dev read-only: p95 within 500 ms (the whitelisted-call line in `nfr-budget.md`). If it misses, the measured fix is one index on Attendance `(attendance_date, status)`, which needs a migrate rehearsal per `REHEARSAL.md`. No index and no job without this number. | OPS-4, OPS-7 | Run 20 timed calls; write the median and p95, the date and the site into the spec. | P1 | |
| R5 | The tile's reads live in Home or its own call. **Not in the Inbox, the bell or `get_nav_counts`.** | OPS-5 | `test_inbox_parts_042` (BUDGET 25) and `test_approvals_099` (PAGE_BUDGET 65) pass unchanged, with no number raised. | P2 | |
| R6 | A plain employee makes **no call**. `get_home` returns one new flag ("show the absent tile") for a manager or HR login. The tile call fires only when the flag is yes, once per Home draw, plus Try again. The server also refuses a caller who is neither manager nor HR. | OPS-11, §2 | Employee login: zero tile calls. Manager and HR: one. Call the method as an employee: refused. | P2 | |
| R7 | **Names stay out of the first paint.** `get_home` carries the flag but no name, id or date from this tile. | OPS-15 | Assert `get_home`'s JSON holds none of the seeded names. | P2 | |
| R8 | Scope is decided in the database from the caller's own login: manager = direct reports only (her Q4), HR = permitted companies, agency staff on neither list (her Q9). The browser sends no company or employee. The one argument is the paging offset. | N8 | Manager sees only direct reports. A forged company argument is ignored or refused. Agency employee on neither list. | P1 | Q5 open |
| R9 | **The employee's own line has a data path inside `get_home`:** one small indexed statement for that person's own days, no second call. Settle the source before the spec. | OPS-10 | Employee on a list sees the line; employee not on a list triggers no extra request (count the network calls). | P2 | **Needs her:** (a) the line comes from the same Home answer (my recommendation), or (b) from a separate call (costs every employee a second round trip on a slow phone), or (c) drop the line. |
| R10 | The method is whitelisted **without** `allow_guest`. | N1 | Call as Guest: refused. | P1 | |
| R11 | **Nothing identifying in a URL or a log.** POST only; no name, id or date in the URL. No name or id in `frappe.log_error`, any log line, test failure message, Redis key or job argument. | N2, N4, N5 | Grep the new code for those calls. Force an error and read the Error Log row: no name. | P1 | |
| R12 | The answer carries `Cache-Control: no-store`. Nothing is stored in `localStorage` or `sessionStorage` (the theme key stays the only one). Nothing is added to nginx. | N3, N6, OPS-13 | Read the response header from a real call. Grep `next-*.js` for storage use. | P2 | |
| R13 | Names are drawn through the frame's `esc` helper. | N7 | A name containing `<img onerror=...>` shows as text. | P1 | |
| R14 | The answer returns no reason, leave type or punch time, not even hidden in the JSON. | N9 | Compare the JSON keys with an allow-list in the test. | P2 | |
| R15 | **Back after logout.** After a manager logs out, pressing Back on a phone shows no names. Smallest fix to try first: clear the tile and sheet when the page is hidden or the user signs out. | OPS-14 | Real phone, two browsers if possible: log out, press Back. Write what was seen. | P2 | **Needs her and security:** is a real-phone check required before dev, or is the clear-on-hide fix enough on its own? My recommendation: do both, the phone check takes minutes. |
| R16 | The call has a **10 second limit** after which the screen says "Could not check" with Try again. Try again accepts one press at a time. The 10 s is my estimate, not a measured figure. | OPS-9 | Block the request in the browser's tools: after 10 s the error card shows. Press Try again 5 times fast: one request goes out. | P2 | |
| R17 | **Rate limit.** `/api/` is limited per IP at 120 a minute, burst 30 (`nginx.conf:111`, `:347-348`, proven in §2). A shop's wifi shares one count. The tile adds at most one call per manager or HR Home open, one per Try again, one per "Show 25 more". No change to the limit. | §2 | Count the calls one manager's Home makes before and after the tile; write both numbers. The number of calls Home makes today is **not checked**. | P2 | |
| R18 | Tile code goes into `next-home.js`, not a new script file. Measure raw and gzipped size after the build. | OPS-12 | `ls -la` before and after; the added size is written in the review. | P3 | |
| R19 | **3G gate.** One named profile is the pass line for the 2.5 s employee-facing budget. Time Home once with the tile on that throttled profile on the local bench (read-only), at 360 px. | OPS-16 | Write the profile name, the figure and the date. | P3 | **Needs her:** which profile. I recommend slow 4G (my assumption, per §2). The brief names 360 px handsets, not a network speed. |
| R20 | No change to `deploy/nginx.conf`, Compose, the Dockerfile or the pin files. | §2 subtract pass | `git diff --stat` against `origin/dev` shows none of them. | P2 | |

### Monitoring after release, without names

What to watch, who looks, and what it reads. No step stores or prints a person's name.

| What | How | Healthy | Label |
|---|---|---|---|
| The tile's call failing | Count Error Log rows for this method for the first week. Read the count and the error type, never the traceback's data. | Zero, or a handful with a known cause | Inferred: depends on R11 keeping names out of the row. |
| Slow calls | Read the call's time from the existing request log on dev after the release, and compare with the R4 median. | p95 within 500 ms | Not checked: whether a per-method timing is already logged. I did not look. |
| Rate-limit hits | Count 429 answers on `/api/` in the nginx log for the first week. A rise at shop opening times would point at shared wifi. | No new rise | Not checked: the `main` log format is not in `deploy/nginx.conf`. |
| Home size | After release, read the Home answer size for one manager login. | Within a few KB of before | Estimate until measured. |
| Workers (every release) | The usual post-deploy checks: same image tag on every app container, `docker top`, `rq:workers` and heartbeats, not `docker ps` alone (lesson 15). This slice adds no worker, but the check is free. | All match | Lesson, not run. |

**Alert:** I recommend **no new alert**. A one-week read of the Error Log by the engineer is enough for a tile with no job. A new alert needs a new moving part. **Her decision:** none needed unless she wants an alert.

### Release path (for the release-readiness stage, not decided here)

Local, then dev, then main, each on her word. Rollback is the previous image tag with migrations off (lesson 20); this slice has no migration, so rollback is code-only. The previous tag must exist in the package the server pulls from: **not checked**, I did not read the registry. All deploy commands will be written at §5 for her to approve. I write none now.

### Questions for her (smallest set)

1. **R9:** where does the employee's own line get its data (a), (b) or (c)? Default: (a).
2. **R19:** which 3G profile is the gate? Default: slow 4G.
3. **R15:** is a real-phone Back test required before dev? Default: yes.
4. **Q5:** multi-company HR scope. Default: the HR's permitted companies only, as the existing team card does.

### Not checked

Any timing; the Home call count today; per-method timing in logs; the nginx log format; Back-after-logout on a phone; registry contents; Leave Application indexes. None was run in this stage.

### Subtract pass

Removed: a separate alert rule, a dashboard, a dedicated load test and a "per-user rate limit" idea. Each adds a part to run and no measured need exists. Kept: the 20-vs-1,000 test (R3) and the timing (R4), because without them every number in this file is a guess. Left behind: nothing; no container, site, setting or commit.

---

## Her decisions on §3 (21 Dec 2026)

Her words: "yes to all four, go with your recommendations".

- **R9:** the absent employee's own line gets its data inside the normal Home load (`get_home`). No separate call.
- **R19:** the 2.5-second load gate is measured on a slow 4G profile.
- **R15:** Back after logout is checked on a real phone before dev, and the tile is cleared when the page is hidden.
- **Q5:** an HR person who covers more than one company sees only the companies they are permitted to see.

---

## §4 Strategy - 21 Dec 2026

**Read:** worktree `.claude/worktrees/194-absent-without-leave-tile`, branch `slice/194-absent-without-leave-tile`, HEAD `18a83957`; `00-impact-analysis.md`; my §1-§3; `origin/dev` at `18691441` (fetched today); the 191 worktree `191-acting-for-a-report` (branch `slice/191-acting-for-a-report`). **Ran:** `git fetch`, `git log`, `git diff --stat`, `grep`, `docker ps`, `docker stats --no-stream`, `docker inspect` (all read only). **Did not:** touch any container, site, setting or file outside this one. `docker system df` timed out and was moved to the background; I did not use its result.

### Bad news first

1. **The engineer's "origin/dev did not move" is out of date. (proven)** `origin/dev` is now `18691441`, two commits ahead of this branch's base `8d4f780c`: `6cef748e` and `18691441`, both ALV-720. They change `deploy/compose/docker-compose.app.yml` and `docker-compose.devstack.yml` (database moves from MariaDB 10.8 to `mariadb:10.11.20`, pinned by digest) and add a 649-line runbook. **Nobody has to touch these for slice 194, but when 194 is rebased and pushed to dev, it carries that database swap with it unless ALV-720 has already been deployed. Whether it has: not checked.** The runbook has a step that waits for a human to approve the deploy job. A tile release must not be the thing that triggers a database swap by accident. Recommend: ALV-720 goes out on its own first. (OPS-21)
2. **Her R20 check ("git diff --stat shows no compose file") will show the ALV-720 files after the rebase.** Run it against the merge base, or against `origin/dev` after the rebase; either way the two compose files appear as "not ours". Say so in the review, or the check looks like a failure. (OPS-26)
3. **Slice 191 has already raised the browser-test count to 73 in its own branch** (`scripts/run_dom_tests.js:272`, 191 worktree, 30 commits ahead of `origin/dev`). Mine adds one file. Whoever lands second must write 74. See OPS-23.
4. **D-3 is a real gap, not wording.** See the D-3 section. My view is below.

### How the §2 and §3 items map now that the tile is on the live Home

The engineer's claim, which the coordinator re-checked: `get_home` is called only by `next-home.js`, which loads only on the preview page. I read the engineer's grep result in `00-impact-analysis.md` section 1; I did not re-run it. **Inferred:** correct, and it means my §2/§3 items were aimed at a page nobody ordinary opens. That was my error, not the engineer's: I wrote "inside `get_home`" without checking who calls it.

| My item | What it said | Now | Still meets the point? |
|---|---|---|---|
| OPS-10 / R9 | Own line comes inside the Home answer, no second round trip | One extra key `absent_line` in `get_employee_dashboard`. That call already runs on every Home load (`portal.js:12861`, the engineer's count: 1 browser caller) | **Yes.** Same intent: no extra request for an employee. Her R9 wording ("inside `get_home`") needs her yes on D-1 |
| OPS-11 / R6 | A flag in the Home answer says "manager or HR"; the tile call fires only then | `loadPortalContext` already returns `is_manager`, `is_hr`, `is_system_manager` (`portal.js:15507-15520`, engineer's reading). No new flag, no change to `get_portal_context` | **Yes, and simpler (one less field).** One caution below: that answer is cached an hour per user |
| OPS-12 / R18 | Code goes in `next-home.js`, not a new script file | Code goes in `portal.js` (the live page's one script). Still no new static file | **Yes.** The size check moves to `portal.js` raw and gzipped, before and after |
| OPS-15 / R7 | `get_home` holds no name from this tile | The tile is a separate call; `get_home` is not touched. The test becomes: `get_employee_dashboard` holds only the caller's own line, no other name | **Yes, rewritten.** The engineer lists this as OPS-10/15 in section 10 |
| OPS-8 / R1 (`_card` default trap) | Never pass a default to `_card` | `_card` is no longer used. The same rule is now "the new function has no `try` that returns an empty list; a failure raises" | **Yes.** Keep the test that makes the query throw and expects the error card |
| OPS-9 / R16 (10 s limit) | `send()` has no timeout | `gpFetch` has 15 s (`CALL_LIMIT_MS`, engineer, `portal.js:14`); the tile races its own 10 s timer | **Yes** |
| OPS-13 / R12, OPS-14 / R15 | `no-store`, POST, clear on hide | Unchanged; now in `portal.js` | **Yes** |
| OPS-3 / R3 (flat statements), OPS-4 / R4 (500 ms), OPS-5 / R5 (not in Inbox) | | Unchanged in substance. R5's two budgets (25 and 65) must still pass with no number raised | **Yes** |
| R20 | No nginx, Compose, Dockerfile or pin change | Still true for **our** change (see bad news 2) | **Yes** |

**New point from the move:** `get_portal_context` is cached for an hour per user (`hr_api.py:326-331`, engineer's reading; I did not open it). So the role hint can be up to an hour stale. **Inferred effect:** a person made a manager this morning sees no tile until the cache turns over, and a person who lost the role still makes the call and is refused with nothing drawn. The refusal is the real control; the hint only saves a call. Acceptable. (FYI, no row.)

**New point 2:** `get_employee_dashboard` now carries a name-free but person-specific line for every employee. It is already a per-user call, so no shared-cache risk. **Not checked:** whether anything caches that function's answer (`call_cache.py` exists; I did not look for it in the dashboard path). If the dashboard answer is cached for even a few minutes, a fixed day would keep showing the line. The engineer should read this before writing the test for "the fix shows on the next call". (OPS-24)

### Install order, image, Compose, migration

| Question | Answer | Label |
|---|---|---|
| Install order | **None.** No new app, no new dependency, no new requirement. Existing `alvoraa_portal` only | inferred from the engineer's file list (1 new `.py`, edits to existing files); I did not read the code, none exists yet |
| Image and Compose changes | **None from this slice.** Plan names no `deploy/`, `Dockerfile` or pin file. (The two compose files that will differ are ALV-720's, not ours) | proven for the plan; the build must prove it with `git diff --stat` against the merge base |
| Migration risk | **None.** No DocType JSON, no custom field, no patch, no `patches.txt`, no `hooks.py` entry, no index (the index stays a fallback only if the 500 ms number fails). Translation rows go in `en.csv`/`hi.csv`-style files and load at run time (the engineer defers the Hindi rows, D-4). `bench migrate` still runs on deploy but has **nothing new to run** | inferred from the plan; confirm at §5 by listing `patches.txt` and the DocType JSON in `git diff --stat` (expected: none) |
| Rollback | Redeploy the previous image tag with migrations off. Nothing was stored, so nothing is left behind; the rollback is clean. The previous tag must exist in the package the deploy pulls from (lesson 20). **Real time to measure: about 7 min because of the `bench version` wait (lesson 22).** | inferred; time not measured for this release |
| Assets | This slice changes `portal.js`, `panels.css` and a template. **The sites volume hides the image's assets (my standing lesson).** At §5 compare `assets.json` / the served `portal.js` in the volume against the image before saying it landed. Whether the portal reads `portal.js` through `assets.json` or straight from the app folder: **not checked** | not checked |
| Rate limit | One extra call per manager or HR Home open. `/api/` is limited at 120 a minute per IP, burst 30 (`nginx.conf:111,347-348`, proven in §2). Not changed | proven (§2) |

### CI gates and pinned lists (read from `ci.yml`, `run_dom_tests.js`, and the engineer's table)

I agree with the engineer's table in section 8. Additions and corrections from me:

| Gate | My view |
|---|---|
| `EXPECTED_BROWSER_TESTS` (72 on `origin/dev` today, proven; 73 in the 191 branch, proven) | Both slices edit **one line**. Git will report a conflict, not a silent wrong number, because both change the same line. **Recommend:** whoever pushes second rebases, sets the number to 72 plus every new file actually in the tree, and counts the files. Do not "resolve" by taking either side. The test itself fails with the wrong number (`run_dom_tests.js:279`), so a wrong value cannot reach green. (OPS-23) |
| Rate of conflicts on `portal.js` | The engineer measured 191 at 93 lines in the `acPf*` / `acHeldForm` blocks, mine in a separate `aw*` block. Git should merge them cleanly; **not tested**. |
| `check_scope_traps.py` | The engineer's rule is right: list conditions, never `dict(...)`/`{**...}`. Run it in a container with a newer Python (Mac Python 3.9 trap, memory ci-traps) |
| `check_preview_flag.py` | Guards that production files do not turn `portal_preview` on. **Unaffected, and a reminder:** the preview flag was a lock on the old surface; the live Home has no such lock. D-3 is why I mention it |
| `check_tag_balance.py` | `home.html` pinned depth 0; the engineer's new `<section>` is balanced. Run it |
| `check_design_system.py` | Design tokens only; the 096 limit was hit once already |
| `check_portal_assets_gate.py` | "Deploy checks every file the portal loads". No new static file, so nothing to add. Run it |
| `check_tracked_keys.py`, `check_brand_spelling.py` | Run. The tile's wording must not misspell the brand (one trailing "a": "Alvora"). Cheap |
| Budgets (`BUDGET = 25`, `PAGE_BUDGET = 65`) | Must pass **with no number raised**. If one has to move, the tile has leaked into the Inbox and the design is wrong |
| `ENDPOINT_REGISTRY` | Add the row. It also puts the new file under the "no module-level state" and "no `ignore_permissions`" rules for free. Agree |
| New gate to add? | **No.** The engineer's tests (flat statements at 20 and 1,000, error card, `no-store`, allow-list keys) cover what a new CI gate would. Do not add a script check on top |
| CI group cuts | `scripts/ci_test_part.py` splits tests by file time; three new Python files move the cut. Run every group locally on an empty site before asking to push (memory: slice 188 kept dev red 7 h). Agree |

### The local stack: `a194-bench`, `a194-db`, `a194-redis`

**Measured today, 21 Dec 2026, `docker stats --no-stream` on this Mac:** Docker's memory limit is 8,320,897,024 bytes (7.75 GiB, `docker info`). The 25 running containers use about **4.2 GB** (sum of the figures: a188-db 1.13 GB, a187-db 1.13 GB, a176-db 0.70 GB, 190-db 0.23 GB, a191-db 0.15 GB, hrlocal 0.29 GB across five containers, the rest small). That leaves about **3.5 GB**. Most benches are idle, so these numbers will rise when tests run.

**Estimate:** my lesson 24 puts a bench, database and redis at about 975 MB. A194 fits, and leaves about 2.5 GB. **It is not "eight stacks exhaust the machine" yet**, but the 188 and 187 databases at 1.1 GB each are the real weight, and a test run or a dump restore will spike a194-db. Slices 188 and 189 are on dev (memory), so their stacks may be finished; **the owners decide, I do not stop them.**

- **Agree** with the engineer: build a separate stack. a191-bench, read with `docker inspect`, mounts `a191-sites` and its own worktree; a189-bench mounts the 189 worktree (the engineer's reading). Mine must mount **this** worktree.
- **Image tag:** a191-bench runs `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` (proven by `docker inspect`). The engineer says they will check it against 194. Fine. **Two cautions:** (a) the compose pin for MariaDB on `origin/dev` is now `10.11.20`, but every local `a*` stack runs `mariadb:10.8` (a191-db, proven). Match the local stack to **10.8** for now (it is what the dump workaround below was proven on); do not switch local to 10.11 mid-slice. (b) `a194-db` memory: no limit is set on a191's containers (`HostConfig.Memory` is 0). Leave unlimited; do not invent a limit.
- **Stop what you started** when done (usage-discipline §6). I will not start or stop anything.

### D-3: no switch, so `main` turns it on everywhere before counsel's Q-C1

**Bad news first: yes, this is a real gap, and "do not switch on" cannot be a control without a switch.** On `main` the tile is live for every manager and HR user at DTC, Grace and every other tenant on the first deploy. The engineer is right to flag it.

**My view (a recommendation, her decision):**

1. **Do not add a switch by default.** A DocType field means a migrate and a test set; this tile has no migration and the rollback is a clean redeploy. Adding a switch is the opposite of "no migration". Rung check: the cheaper rung is a **gate on the release**, not on the code.
2. **The gate that already exists is her word before `main`** (CLAUDE.md §1). Make it explicit in the release plan (§5): **no push to `main` until counsel answers Q-C1, or she writes that she accepts the risk.** That is a process control, and the engineer is right that it is only a promise. But every `main` push in this repo is controlled the same way, and she is the only person who can push there.
3. **The real cost is not the promise; it is the branch.** `main` takes everything on `dev`. If counsel is slow and she wants other slices on `main` meanwhile, the tile rides along. At that point you either revert it or add a hold. **That is the moment a switch becomes worth its cost, and it is not today.** If she says "other work will go to `main` before counsel answers", then the cheapest hold is a **site-config flag** (the way `portal_preview` is held in `frappe.conf`, one line read in the new function, default off, no DocType, no migrate), with the browser told nothing. The cost: setting it on a production tenant is a production change that needs her approval each time, and a config change takes a restart to be read reliably, so it is not an instant undo. **Not checked** whether `frappe.conf` is re-read without a restart. I would not build it now.
4. **Conflict named:** reversibility (priority 3) against security/privacy of what runs (priority 2). Privacy outranks it, which is why the gate must be written down and not left as "we know".

**Smallest question for her:** "Will anything else go to `main` before counsel answers Q-C1?" If no, no switch. If yes, a site-config flag. **Default if she wants me to keep moving: no switch, written acceptance before `main`.**

### Step 0: where the data comes from

- **No DTC or Grace copy is on this Mac (proven by `ls`):** `/Users/mac/hrlocal-data/backups` holds `allabouthr-dev-20261121`, `ppj.localhost`, `sargam-dev-20261121`, `test_site`. I listed the folders; I did not open them. PPJ is a demo, not real attendance (memory). `allabouthr-dev` and `sargam-dev` are dev tenants dated 21 Nov: **whether they hold seven-day absent runs: not checked.** They are the only candidates for a local rehearsal, and the data is a month old.
- **Restore on the local stack (10.8):** a backup written by the 11.8 client needs the `grep -v NOTE_VERBOSITY` workaround, run **from the backend container**, not the database container (memory `backup-restore-broken-version-mismatch`, proven 18 Dec). **Agree** with the engineer. Never mount a dump into a shared container.
- **ALV-720 status:** on `origin/dev`, it moves dev and production to 10.11.20, where the runbook says the filter is no longer needed. **Whether it is deployed anywhere: not checked.** It does not change the local stack, which stays on 10.8. After it lands, a new dump may restore without the workaround; the runbook still lists "10.11 still rejects NOTE_VERBOSITY" as a risk it has not ruled out (runbook row R1).
- **Recommend the engineer's option (a):** restore a named dump into their own `a194-db`, read only, count per list per tenant with no names, hand-check 30. **I do not recommend option (b) (query dev) before the user says so.** The production wall holds: no probing of production, ever.
- **Step 0 fails safe only if the result is 0.** If no tenant reaches seven, the engineer's plan marks every counting control "not proven on real data". **Agree.** The release note must say so in those words. (OPS-27)

### Where I agree and disagree with the engineer

| # | Point | Verdict |
|---|---|---|
| 1 | Tile on the live Home, not the preview page; own line as one dashboard key | **Agree.** I was wrong to point at `get_home` in §2/§3; the correction is in the mapping table above |
| 2 | One new file, one whitelisted function, no DocType, no job, no cache, no index | **Agree.** Same rung as my OPS-1, OPS-7 |
| 3 | Own 10 s timer, single-flight retry, `no-store`, POST, clear on hide | **Agree** |
| 4 | "Ids in Python" for the candidate reads, uncapped, chunked above 1,000 | **Agree, with one condition.** Time it. `nfr-budget.md` bans an id list for a **scope**; this is a database-derived candidate list, so the rule's reason (a silently capped list) does not apply, as the engineer says. The 500 ms test is the proof. If it misses, join to the narrowing subquery (the engineer's fallback). |
| 5 | Reading `_doubtful_days` with a new `start` keyword | **Agree.** One keyword, default unchanged, 1 production and 1 test caller (engineer's count) |
| 6 | "Origin/dev did not move" | **Disagree, now corrected (proven):** it moved by two ALV-720 commits |
| 7 | D-3 default "no switch" | **Agree with the default, conditional on a written acceptance (above).** I do not agree it is "just a process promise": it is one, and it is the one this repo already relies on |
| 8 | Hindi deferred (D-4) | **Agree.** An unreviewed machine translation about being absent is a privacy and tone risk |
| 9 | Shorter phone hero (D-2) on the live hero | **Agree, but it is the riskiest edit for a non-slice reason:** the hero ids are read by four tests and by two other slices' views (field-phone WebView, "My HR"). The engineer says "not checked". **Recommend a screenshot at 360 and 390 px of each of the three modes before dev.** (OPS-25) |

### OPS rows - §4

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-21 | Release ALV-720 (database 10.11) **on its own, first**, and prove it landed, before slice 194 is pushed. If it has already been deployed to dev, say so in §5. | `origin/dev` now carries its compose change. Pushing 194 to dev would otherwise trigger that deploy as a side effect, with a database swap inside a tile release. Deployed state: **not checked.** | A database swap and a tile fail together; the cause is unclear and the rollback is two things. | P2 - Recommend | |
| OPS-22 | Put "no push to `main` until counsel's Q-C1 is answered or she accepts in writing" in the §5 release plan, at the top. Ask her: will anything else go to `main` first? If yes, consider a site-config flag. | D-3. Without a switch this is the only control. | The tile goes live at DTC and Grace before the privacy question is answered. | P1 for the release plan (Recommend) | |
| OPS-23 | Final `EXPECTED_BROWSER_TESTS` = 72 plus the number of new files actually in the tree. Slice 191's branch says 73; mine adds one. The second to land sets 74 by counting, not by taking a side. | Both edit one line; git will conflict; either "take mine" result fails the count check in `run_dom_tests.js:279`. | A red CI on `dev` for hours (memory: slice 188 kept dev red 7 h). | P2 - Recommend | |
| OPS-24 | Before writing the "fix shows on the next call" test, read whether the `get_employee_dashboard` answer is cached anywhere (`call_cache.py`, any decorator). If it is, the own line is stale for the cache's lifetime and the spec must say how long. | Not checked here. The tile's own call is live; the own line is not, if the dashboard is cached. | A person who has filed leave still reads "No leave application on record" and wonders. | P2 - Recommend (owner: engineer) | |
| OPS-25 | Take a screenshot of the new phone hero at 360 and 390 px in all three modes (normal Home, field-phone WebView, "My HR") and keep every hero id. Run `portal_home_076_test.js`, `browser_check_home_076.js`, `check_day_widget.js`, the 187 "My HR" test. | The hero is shared by other slices; "not checked" in the engineer's section 6. | Check In breaks on a field phone. | P2 - Recommend | |
| OPS-26 | In the review, run `git diff --stat` against the **merge base** (not `origin/dev`) to prove the slice touches no `deploy/`, no `Dockerfile`, no pin file, no `patches.txt`, no DocType JSON, no `hooks.py`. | After the rebase `origin/dev`'s own ALV-720 compose files show up as differences. | The check is read as a failure, or someone hides a real change among the ALV-720 ones. | P3 - Recommend | |
| OPS-27 | If Step 0 finds nobody at 7 on any tenant, write that in the release note and the PM review: "controls proven on fixtures only." If any dev tenant dump from 21 Nov is used, say its date. | The 21 Nov dumps are a month old; real attendance may differ. | A rule proven only on made-up people is read as proven on real people. | P2 - Recommend | |
| OPS-28 | Assets: at §5, compare `assets.json` and the served `portal.js` in the sites volume with the image before saying the tile landed. | The sites volume hides the image's assets (standing lesson). Not checked how `portal.js` is served. | A green deploy with the old tile code. | P2 - Recommend | |

### Not checked

- Whether ALV-720 is deployed to dev or production.
- Whether `get_employee_dashboard`'s answer is cached.
- Whether `frappe.conf` is re-read without a restart (only matters if a flag is chosen).
- Whether `allabouthr-dev` or `sargam-dev` (21 Nov) hold anyone at seven absent working days.
- How `portal.js` is served in the volume (assets path).
- Any query time, page weight or slow-4G figure: no number exists until the build.
- `docker system df`: the command timed out and I did not read it, so I make no disk claim today.

### Subtract pass

Removed from my first draft: a proposed "tile on/off" setting (kept only as a fallback option, not built); a request to add a statement-count gate to CI (the engineer's tests already carry it); a request for a new alert (the one-week Error Log read stays). Left in: the ALV-720 ordering, because it is the one thing that can hurt the release without anyone changing the tile's code. Left behind: nothing. No container, site, setting or commit. Only this file was edited.
