# 180 manager phone actions - DevOps inputs

## §1 Brief - first look, 15 Dec 2026

Read: `origin/dev` at SHA `11035b63e` (fetched 15 Dec 2026), by `git show` and `git grep` only.
No bench, dev site or production touched. Nothing measured at run time: every query and
time figure below is **not checked**, only read from code and tests.

**Bad news first: the "one manager action queue" mostly exists already.** `get_inbox` and
`get_nav_counts` in `alvoraa_portal/alvoraa_portal/inbox_api.py` (1,435 lines) already group
leave, expense, goal, attendance-fix and shift approvals into one list, with counts equal to
the rows. The Approvals page (slice 099) uses it. So the real job is a better phone layout
and ordering on top of this, not a new endpoint. (Proven: file read.)

### What it adds to run

| Item | Finding | Label |
|---|---|---|
| New container, queue, job, volume | None needed for a layout and ordering change | Inferred |
| `portal.js` size on origin/dev | 1,662,278 bytes, 30,891 lines. gzip -5 gives 455,230 bytes (about 445 KB) | Measured, 15 Dec, local file from `git show` |
| 3G cost of that file | About 445 KB at nginx gzip level 5. Rough time on a 3G link is a few seconds on a cold load. Browser cache makes it a first-visit cost | Estimate (link speed assumed, not measured) |
| Page-open queries | `get_inbox` test budget is 25 queries (`test_inbox_parts_042.py`, `BUDGET = 25`), and the test shows more rows do not mean more queries | Proven (test read), not re-run |
| Manager with 100 reports | Queries should not grow with 100 reports: `manager_rows` uses one `reports_to` list and `limit_page_length=0`. Payload is capped at 50 rows per part (`LIST_CAP`) | Inferred from code; not measured on a 100-report tree |
| Bell polling | `ntBellBoot` calls `get_nav_counts` once per page load, and the code comment forbids a timer (a 60 s refresh on 441 handsets is about 15 calls/s) | Proven (comment read) |
| Count caching | None on counts, on purpose (counts must equal lists) | Proven |

### Red flags

1. **P2 - A new "aggregate" endpoint must not be a second filter.** `inbox_api.py` says a
   count and its list share one filter, and a part with no scope raises at import. A new
   endpoint that re-queries each type itself would bring back the old bug: badge differs
   from list. Recommend: extend `Part` in `inbox_api.py`, do not add a parallel endpoint.
2. **P1 for the security agent - bulk actions.** The inbox is read-only. Bulk approve is a
   write across leave, expense and attendance, each with its own permission rule. Each item
   must be checked on the server one by one, with a per-item result, never "approve all ids
   sent". Also an `ignore_permissions` bulk path is not acceptable. Note: slice 096 and the
   `held-is-not-a-pay-cut` memory say bulk fixes already exist for held days; reuse them.
3. **P2 - N+1 risk across types.** The 042 test guards the existing six parts. Any new part
   (for example grooming) needs the same count-stays-flat test at 20 and at 100 reports.
   Grooming reviews are not in `PARTS` (inferred from the visible list; I read only the
   first lines of it). `grooming.pending_reviews` says it is flat, but I did not run it.
4. **P2 - `portal.js` is the cost, not the API.** At about 445 KB gzipped, every extra
   queue screen added here makes every first load heavier for all users. Recommend the new
   queue reuse existing render helpers and add under about 10 KB gzipped of new code. Any
   split of the file is a separate slice, not this one.
5. **P3 - the old second path.** `hr_api.get_pending_approvals` is still called at
   `portal.js` lines 17574 and 17711 beside the inbox. Two sources of "pending" is a drift
   risk. Not checked whether both are still reachable on a phone.
6. **P3 - the cap.** 50 rows per part and "Showing the first 50 of 60" is already honest. A
   branch head with 100 reports in one bad week could hit it. Say so on screen; do not raise
   the cap without a measured query and payload number.

### Rough run cost

Estimate: near zero extra infrastructure cost if it stays a layout and ordering change on
the existing endpoints. Based on: no new container, queue or storage. Extra database load is
a few more reads per page open for the manager only. Not measured. Any bulk write adds
queries per item; unknown until designed.

### What must never be public

- Counts and rows stay behind login. `get_inbox` and `get_nav_counts` refuse Guest twice.
  No `allow_guest` on anything new.
- The bell stays numbers only: no names, reasons or amounts (the code calls this PRIV-4).
- The new queue must not put an employee name or leave reason in a URL, push text or
  lock-screen notification. Grooming "red" status is personal data about a named person.
- No manager sees a person outside `reports_to`. Scope must be the database's, not the
  browser's.

### Priority change

Recommend the PM re-scope: "evaluate all manager actions and design phone-first" is a design
slice. "New endpoint" and "bulk" should wait for the design, and bulk goes to security first.

### Decisions

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Build on `inbox_api.Part`; no parallel aggregate endpoint | One filter for count and list | Badge and list disagree; permission gaps | Recommend (P2) | |
| OPS-2 | Do not add a bell timer | 15 calls/s on shared handsets | Load on 441 handsets | Recommend (P2) | |
| OPS-3 | Cap new `portal.js` code at about 10 KB gzipped | File is already about 445 KB gzipped | Slower first load on 3G | Recommend (P2) | |
| OPS-4 | Any new part gets a flat-query test at 20 and 100 reports | Test budget exists for six parts only | N+1 at month-end | Recommend (P2) | |
| OPS-5 | Bulk writes: per-item server permission check, per-item result | Types have different rules | Approvals outside a manager's scope | Recommend (P1, security to review) | |
| OPS-6 | Measure on a throwaway copy with 100 reports before the design gate | Only code was read | Budget claims unproven | Consider | |

### Not checked

Real query counts and timings; the 100-report case; whether the grooming red items come
through `inbox_api` or another route; nginx cache headers for `portal.js`; live traffic.

Subtract pass: I removed a proposed "cache the counts" row (no measured miss) and a
"split portal.js" row (separate slice). Nothing else removed.

---

## §2 Design - 15 Dec 2026

Read: `origin/dev` at `11035b63e` (fetched 15 Dec 2026), by `git show` and `git grep` only; design `01b-ux-design.md` and the brief's decisions. Files: `grooming.py`, `attendance_correction.py`, `hr_api.py`, `portal.js` (`alvoraa_portal/alvoraa_portal/public/js/ess/portal.js`). No bench, dev site or production touched. **No call was timed.** Every time below is an estimate. Labels: **proven** = read in code or measured on a local file; **inferred** = my reading; **not checked** = I did not look.

**Bad news first**

1. **P2 - the card's "two small calls" are not small on the server.** `grooming.today` works out the whole team (up to 80-100 people) to answer for one person. The Attendance month call builds a full month of attendance, about 45 fields a day, only to hand back a 3-line grooming key. Both fit the existing code; neither is timed. (proven: code read)
2. **P2 - the 3G time is a guess until someone times it.** I cannot give a measured number. See OPS-D1.
3. Good news: I found no new public surface, no new container, no new job. Whole team gets one call fewer (it no longer calls `gmToday`, per 01b).

### 1. Opening the person's card on a 3G phone

| What | Finding | Label |
|---|---|---|
| Calls on card open today | One: `hr_api.get_employee_scorecard` (reads about 6 months of attendance, goals, leave, appraisals) | Proven |
| Calls added by the design | Two: `grooming.today` and `attendance_correction.month` (with `employee=` and the `grooming` key) | Proven (design + code) |
| `grooming.today` payload | One row per **clocked-in** direct report (about 12 fields, roughly 300 bytes of JSON), plus a fixed block (reasons, hints). 80 reports about 20-25 KB raw, about 3-4 KB gzipped | Estimate: field count read from `today()`, bytes counted by eye, not captured |
| `grooming.today` server work | `_facts` for the whole team at once, 3 more reads (marks today, half-day leave, count), one read for names. The code says it is flat in queries for 5 or 400 reports. The **work** still grows with team size, and it runs again on every card open | Proven (code + docstring); not run |
| Month call payload | One entry per day (about 45 possible fields; punches, shift times, reasons) plus leave, holidays, totals. About 31 days: roughly 25-35 KB raw, 4-6 KB gzipped | Estimate: from `_day()`, not captured |
| Month call server work | Attendance, punches, leave, holidays for the month, plus `month_lines`. Many more reads than `today` | Inferred from code; not counted |
| Transfer on 3G for both | About 8-10 KB gzipped, so well under a second of pure transfer. **The cost on 3G is waiting (round trip + server), not bytes** | Estimate: link speed assumed, not measured |
| Budget (`nfr-budget.md` §2) | Employee 3G surface p95 2.5 s, skeleton at 300 ms; core manager view p95 1.5 s; whitelisted call p95 500 ms | Quoted |
| Does it fit? | **Unknown.** Both calls are whitelisted, so each is held to 500 ms p95. I could not check that either meets it at 80-100 reports | Not checked |

**What the card must do to stay fast (advice for the engineer):**
- Send both calls **at the same moment** as the scorecard call, not one after the other. Three waits in a row would triple the 3G delay. (Inference.)
- Draw the skeleton at once (the design already says so). The card must not hold up the stats and the rest of the scorecard.
- The grooming card must work on `grooming.today` alone. If the month call is slow or fails, the card still shows Mark, and only the "You marked Rohit on..." line is missing. That keeps the Mark button off the slow path. (Recommend.)

### 2. New `portal.js` bytes against the 10 KB gzipped budget (OPS-3)

| Figure | Value | Label |
|---|---|---|
| `portal.js` at `origin/dev` 11035b63e | 1,662,278 bytes; **455,235 bytes** at gzip -5 | Measured today, local file from `git show` |
| The grooming block that exists (lines 18780-19300) | 27,893 bytes raw; 7,823 gzipped on its own | Measured today |
| The Whole-team-only render part (about lines 18787-18924: `gmCard`, `gmPaintToday`, `gmRow` and friends) | 6,557 raw; 2,404 gzipped on its own. **Not all of it can go**, because `gmIsNet` and others are reused | Measured; "how much goes" not checked |
| New code the design needs: a card renderer, the 16 states, the search box and its filter | About 4-7 KB raw, about 1.5-2.5 KB gzipped | **Estimate** from the size of the code it copies. Not written yet |
| Verdict | **Under the budget by a wide margin**, and net near zero if the Whole team grooming code is deleted. The 15 acceptance item "reuse `gmOpen`, `gmReview`, `GM_WORDS`" is what keeps it small | Inference |

CSS: the design adds five small rules (section 9 of 01b). Under 1 KB. Not measured.

### 3. Caching

- **Recommend: no cache for grooming.** A mark moves pay, and the Mark button must match the server. Keep the answer in the page's memory for the one open card only, throw it away when the card closes, and reload it after Mark, Undo or Raise. The server re-checks every write anyway, so a stale button is refused, not obeyed. (Recommend; the server-side re-check is proven in 01b, section 4e.)
- **Nothing in `localStorage`, `sessionStorage`, a service-worker cache or the URL.** Shared handsets, and a grooming state about a named person is personal data. (Recommend. Whether `portal.js` already caches API replies anywhere: **not checked**.)
- **Browser and nginx cache of the two calls:** **not checked.** I did not read `deploy/nginx.conf` or the response headers. Ask the engineer to confirm that `/api/method/...` replies for these two calls are not cacheable by the browser or a proxy (`Cache-Control: no-store` or `private`), because a shared handset would otherwise show the last manager's card.
- **The search box:** browser only, no call, nothing stored (as 01b says). The cost is the 80-100 tile elements the page already holds. Proven only by the design; not run.
- `portal.js` itself: already a first-visit cost, the browser keeps it afterwards (estimate; headers not checked).

### 4. Decision 3: two calls (A) or add `month_lines` to `get_employee_scorecard` (B)

| | A. Two existing calls | B. One extra key in the scorecard call |
|---|---|---|
| Server code changed | None | One line in `hr_api.py`, plus a test |
| Calls on card open | 3 | 1 (plus `grooming.today` for the button, still 2 for the Mark button, so 2 in total) |
| Payload added | about 8-10 KB gz (estimate) | about 4 KB gz for `today` + under 1 KB for the key (estimate) |
| Server work added | Whole team (`today`) + a **full attendance month** for one person | Whole team (`today`) + about 6 small reads (`month_lines`) |
| Failure modes | One more call that can fail; card must survive it (advice above) | One call fewer |
| Who gets the key | Month call: whoever `_subject` lets in. Manager: deep reports too (`deep=True`). Grooming key: only where `month_lines` allows it | `get_employee_scorecard` lets in the **effective manager** and **HR in scope**. For HR, `month_lines` also loops the whole month with `_decide` per day. That is **extra cost on every HR scorecard open** unless the key is added for managers only |
| Review burden | None new | Security must re-read the scorecard's gate |

- **Performance view: B is cheaper.** A pays for a month of attendance that the card never draws. (Inference; neither timed.)
- **Security view: A is safer today.** The month call's grooming key and `grooming.today` are already tested, and the "no grooming key unless the gate allows" rule is proven in `month_lines`' docstring. B puts grooming data inside a call that HR and CXO also use, and it changes shape for them. (Inference.)
- **Recommend A for the first build, and time it.** That is the cheaper rung (nothing to change, nothing to re-review). **Switch to B only if the timing misses 500 ms p95 for the month call at 80-100 reports on a throwaway copy**, and then add the key for the direct manager only. This is the measured-first rule in `no-over-engineering.md`. The decision stays with the engineer and the user.
- **One smaller trim to consider, not to do now:** give `grooming.today` an optional `employee` argument so it answers for one person. That cuts the payload and the work, but it is a server change and a new input to validate. Do it only if the timing misses. (Consider.)

### 5. Scope on the server: only the manager's own reports

| Check | Finding | Label |
|---|---|---|
| `grooming.today` | Builds the team from `Employee` where `reports_to` = the caller's employee id and status Active. Everything after reads that list. No `employee` argument comes from the browser. No `ignore_permissions` (the module docstring says SEC-12) | Proven: code read |
| Not a manager, or grooming off | Returns `{"show": False}` | Proven |
| `month_lines` | Looks at the person's own company rule set; `is_manager` is true only when the person's `reports_to` equals the caller. Returns `None` (no key at all) for anybody else | Proven |
| Month call opening someone else | `_subject` refuses a non-reviewer unless the person is in `_reports_to(me.name, deep=True)`. That is **wider than grooming** (it includes deep reports), but the grooming key is still gated by `month_lines` | Proven |
| The scorecard call | Allows the effective manager (`get_effective_manager`), or HR in scope. A person who is not in the caller's `today` rows gets **no card**, so it fails closed | Proven; "who is an effective manager but not `reports_to`" not checked |
| Writes: `mark`, `undo`, `raise_with_hr` | Not changed by this slice. They have their own checks (`may_mark`, `mark_has_permission`, `may_raise`) | Proven: functions exist and are read; not re-tested here |
| **Gap: the browser receives the whole team's rows** to draw one card | Not a leak, because the caller may see them. It does mean the network reply holds up to 80-100 people's grooming state while the screen shows one. Anyone watching the browser's network tab sees it | Inference |
| **Gap: not-clocked-in people are names only** (`not_in`) | A card for a person not in `rows` is matched by name. Two people with one name could get the wrong sentence (design item GM1). This is a correctness risk, and a small privacy one, on a pay-affecting screen | Proven (code); impact inferred |
| **Test needed** | A manager asks for another manager's report, a deep report and a stranger: no card, no key, a logged refusal. And `today` returns no row for a person outside `reports_to` | Recommend: a Tier 1 test even though the slice is Tier 2 |

Recommend: **fix GM1 by adding the employee id to each `not_in` entry** (design decision 4). It is a one-line server change with no new surface. It removes the only place the card has to guess.

### 6. What must never be public

- Both calls and the scorecard stay behind login. **No `allow_guest`** on anything touched. (Recommend; `grooming.today` is a plain `@frappe.whitelist()`, which refuses a Guest. Proven for `today`; not checked for the month call's decorator beyond the line I read.)
- No grooming word, colour or count on a tile, in the URL, in the page title, in a push or a bell, or in the search text. (Matches 01b section 11.)
- The bell stays numbers only (PRIV-4). The design adds no bell. Option C in 01b (a manager bell at 3 marks) would need this checked first.
- No names of employees or reasons in logs. A refusal log line holds the login only, as the existing `refuse(...)` calls do (SEC-17).
- A manager never sees a rupee figure. `month_lines` gives `rate_words` only to the person and HR. If option B is chosen, keep that and test it for a manager.
- The prototype and its pictures hold made-up names only. Keep real names out of `docs/`.

### Decisions

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-D1 | Time `grooming.today` and `attendance_correction.month` on a throwaway copy with 100 reports, before the strategy gate (budget: 500 ms p95 each). Say which site and commit | Every time above is a guess | A 3G card that hangs on Mark | Recommend (P2) | |
| OPS-D2 | Option A (two existing calls) for the first build; move to B only if OPS-D1 misses, and then for the direct manager only | Cheapest rung; no server change to re-review | Wasted server work on every card (A); extra HR cost and a re-review (B) | Recommend (P3) | |
| OPS-D3 | Fire both calls with the scorecard call at once; the card must work on `today` alone | Three waits in a row triple the 3G delay | Slow card; Mark held behind the month call | Recommend (P2) | |
| OPS-D4 | Do not cache grooming data in the browser or any store; confirm the two replies are not cacheable | Shared handsets; pay-affecting data | Stale or someone else's card | Recommend (P2) | |
| OPS-D5 | Add the employee id to `not_in` (design decision 4) | A name match can pick the wrong person | A wrong sentence on a pay screen | Recommend (P2) | |
| OPS-D6 | Add a scope test: stranger, deep report, and non-manager each get no card and no key | Scope is the one thing the browser must never decide | A manager sees someone else's grooming | Recommend (P1 for security to confirm; mine is a P2 ask) | |
| OPS-D7 | Keep new `portal.js` code to the 10 KB cap (OPS-3); report the real gzipped delta at review | The file is already about 455 KB gzipped | Slower first load | Recommend (P3) | |
| OPS-D8 | `grooming.today` with an `employee` argument | Cuts payload and work | A new input to validate | Consider; only if OPS-D1 misses | |

### Not checked

Any real time or payload (no call run, no network capture); the 100-report case on a real copy; nginx cache headers for the two calls and for `portal.js`; whether `portal.js` already stores API replies anywhere; the decorator on `attendance_correction.month` beyond the line read; who an "effective manager" is when not `reports_to`; the Desk. I did not run the tests.

### Subtract pass

Removed from this section: a proposed cache for `grooming.today` (no measured miss); a CDN or asset-split row (a separate slice); a new endpoint for "one person's grooming" (kept only as OPS-D8, marked Consider). Kept a scope test, because it guards the one rule that must never be wrong.

---

## §3 Requirements - 15 Dec 2026

Read: `origin/dev` at `11035b63e` (fetched 15 Dec 2026) by `git show` and `git ls-tree` only, plus `01-product-brief.md`, `01b-ux-design.md` and Surbhi's decisions at the end of each (prototype v2 agreed; decision 3 = two existing calls for v1, revisit if they miss 500 ms p95 at 100 reports). Nothing was run: no bench, no dev site, no production. **Every time or query figure is still not measured.** Labels: **proven** = read in a file today; **inferred** = my reading; **not checked** = I did not look.

Tier: 2 as the design says. Two items (OPS-R2 scope, OPS-R4 not_in id) touch who sees what, so I ask for Tier 1 style proof on those two only.

**Bad news first**

1. **Decision 4 is a server change after all.** Adding the employee id to `not_in` in `grooming.today` changes a reply that is already tested. The "no server change" line for v1 is true only for decision 3. (Proven: 01b decisions 3 and 4.)
2. **No timing exists, so decision 3 is still a bet.** The 500 ms p95 test below is the only thing that can end it.
3. **The shared `.btn` rule reaches the whole portal.** `.btn` is defined in `panels.css` line 226 with `white-space:nowrap`, and `portal.js` mentions `btn` classes about 323 times (grep count of `class="btn` and `btn btn-x`, rough). A wrap rule on a phone changes every one of those buttons, not only the grooming ones. (Proven: file and count read. Which pages break: not checked.)

### Requirements

Each row is one thing the business analyst must trace into a story or acceptance criterion. Level: Recommend or Consider. Decision column is blank for the user.

| ID | Requirement | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-R1 | **Time both calls on a throwaway copy with 100 reports.** Build a site the way CI builds one, with one manager and 100 active direct reports, mixed clocked-in and not, one month of attendance. Call `grooming.today` and `attendance_correction.month` (with `employee=`) 30 times each from a warm cache and 5 times cold. Record p50 and p95, the query count, and the gzipped reply size. Write down the site, container, commit SHA and date. Pass = p95 under 500 ms each (`nfr-budget.md`). If either misses, decision 3 reopens: first `grooming.today` with an `employee` argument (OPS-D8), then option B for the direct manager only. | Only code has been read | A card that hangs on a 3G phone and a manager who stops using Mark | Recommend (P2) | |
| OPS-R2 | **Scope tests, written to fail first.** A manager asks for (a) a direct report, (b) a deep report, (c) a stranger in the same company, (d) a person in another company, (e) a person with no manager. Expected: (a) card and grooming key; (b) no grooming key, and no row in `today`; (c), (d), (e) refused, with a refusal line holding the login only. Also: a user who is not a manager, and a company with grooming off, both get `show:false` and no card. Break the scope check once on purpose, watch the test fail, restore it. | Scope must be the database's, not the browser's. The month call allows deep reports; only its grooming key is gated | A manager sees another team's pay-affecting marks | Recommend (P1 for security to confirm; mine is a P2 ask) | |
| OPS-R3 | **Query count stays flat.** Extend the pattern in `test_inbox_parts_042.py` (it has `BUDGET = 25` for the inbox; proven, not re-run) to `grooming.today` and `attendance_correction.month`: count queries at 20 and at 100 reports and assert the two counts are equal and under a stated budget. Put the budget number in the test, taken from the first measured run, not guessed. Also assert the count does not grow when the number of clocked-in people grows. Same test file for the `not_in` change (OPS-R4). | The code claims flat; a test is what keeps it so. `test_grooming_066.py` and `test_grooming_cap_066.py` exist but I did not read whether they count queries | An N+1 at month-end that only shows with a big team | Recommend (P2) | |
| OPS-R4 | **`not_in` carries the employee id (decision 4).** Test: two people with one name, one clocked in and one not; each card shows its own sentence. Also check the old shape still works for any other caller: `git grep not_in` over `portal.js` and the app before the change, list every reader in the PR. The new field is an id, not a name or a reason. | A name match can show the wrong person's sentence on a pay screen | A wrong sentence; a silent break of another reader of `not_in` | Recommend (P2) | |
| OPS-R5 | **`portal.js` byte budget as a number in the review.** Before and after: raw bytes and `gzip -5` bytes of `portal.js` (gzip level 5 matches `gzip_comp_level 5` in `deploy/nginx.conf`, proven). Baseline at `11035b63e`: **1,662,278 raw, 455,235 gzipped** (measured 15 Dec, §2). Pass = net growth at most about 10 KB gzipped; expected near zero if the old Whole-team grooming code is deleted. Report the delta in the review, in the PR text. Two commands, no new CI job. | The file is every user's first load | Slower first load for all 441 handsets | Recommend (P3) | |
| OPS-R6 | **No stale old code.** After the build, `git grep` that `gmToday` is no longer called from the Whole team page, and that no Whole-team grooming element id survives. Run the existing `scripts/check_undefined_js.js` and `scripts/check_portal_handlers.js` (both exist, proven; whether CI already runs them: not checked) so a deleted helper that is still used cannot ship. | `gmIsNet` and others are shared; a half-delete breaks silently in the browser | A white screen on the Attendance page | Recommend (P2) | |
| OPS-R7 | **Shared `.btn` phone change: catch a regression on other pages.** (a) List the new rule exactly, with its `@media` width, and say it applies only on a phone. (b) Take screenshots at 360 px, 195 px and 200% text of the pages that use `.btn` most: Home, Leave apply, Approvals, Expenses, Payslips, Team View, a person's card, and the Whole team page. Do it before and after, same made-up data. Any button whose text moves from one line to two is listed and accepted by the designer, or the rule is narrowed. (c) Run `scripts/check_design_system.py` (counts colours and rules; exists, proven) and `scripts/check_contrast_rendered.py` (needs a browser; not in CI, proven by its docstring) on the touched pages. (d) Prefer to narrow the rule to the grooming and card buttons (`.gm-btn`, `.bk-open`) if the shared one moves more than a handful of other buttons. | `.btn` is `white-space:nowrap` today; a wrap rule changes 300+ uses | A broken layout on a page no one tested | Recommend (P2) | |
| OPS-R8 | **No cache for grooming data (OPS-D4 made a requirement).** Nothing in `localStorage`, `sessionStorage`, a service-worker cache, a URL or the page title. The in-memory copy is dropped when the card closes and reloaded after Mark, Undo or Raise. Test: a Playwright or jsdom check that storage is empty after a card is opened and closed (the existing `scripts/check_*.js` pattern). Also read the response headers of the two calls on dev and confirm `Cache-Control` is not public. | Shared handsets; pay-affecting data about a named person | Last manager's card on the next person's phone | Recommend (P2) | |
| OPS-R9 | **Route rules.** No new route, no new nginx location, no `allow_guest`. `deploy/nginx.conf` has `location /` and a login regex and an `/assets/` rule with `expires 30d` and `immutable` (proven by grep), and no rule that caches `/api/method/`. So `/api/method/...` goes through the generic proxy. **Do not touch `deploy/nginx.conf` in this slice.** If it is touched, run `scripts/check_nginx_parses.sh` first (lesson 13). Add a test that Guest gets a refusal from `grooming.today`, `attendance_correction.month` and `get_employee_scorecard`. Reuse `scripts/check_guest_rows.sh` or `check_api_paths.py` if they already cover it (not checked). | One nginx serves production and dev | Production proxy changed by a dev deploy | Recommend (P2) | |
| OPS-R10 | **Calls fired together, and the card works on `grooming.today` alone (OPS-D3).** A test or a browser check: block the month call, the card still shows Mark; only "You marked ... on" is missing. | Three waits in a row on 3G | Mark held behind the slow call | Recommend (P2) | |
| OPS-R11 | **Assets landing.** This slice changes `portal.js` and a CSS file, so the classic silent lie applies: a green deploy may hold the old bundle. After the release, compare `assets.json` in the sites volume against the image, and check the new strings "Nobody in your team has that name" and "Could not load grooming for" are present, and that `gmPaintToday` has 0 hits, in the served `portal.js` (curl the file, grep; read-only, on the stack the user names). Never use "Find a person": it is already in the old bundle. Do not run `bench build` on a server. | The sites volume hides the image's assets | A green deploy that shipped old code | Recommend (P1 for the release; this is the proof the code landed) | |
| OPS-R12 | **Monitoring: nothing new.** No new log, alert or metric. Use the existing signals: the error log for the two methods, and the existing `grooming` refusal lines (login only, no names or reasons). Check once after release that a refused scope call writes one line, and that the line has no employee name. Not building a dashboard. | Subtract rule: no new stack | Over-building | Recommend (P3) | |
| OPS-R13 | **Rollback is the previous image tag with migrations off.** No schema change, no patch, no new field (inferred: layout, CSS and one reply field), so there is nothing to undo in data. Confirm the previous tag exists in the package the deploy pulls from before the release (lesson 20). Name the tag in §5. | Production pulls only on deploy | A rollback that cannot be pulled | Recommend (P2) | |
| OPS-R14 | **Release order: local, dev, then main, each on Surbhi's word.** Batch the CSS, `portal.js` and `grooming.py` change into one push to dev (CLAUDE.md §1). Because the browser may hold the old `portal.js` against a new `not_in`, and the new `portal.js` against an old reply, make the new JS tolerate a `not_in` entry with no id for one release (name fallback only, no new server dependency). This is an inference from how the browser caches; not checked how `portal.js` is versioned. | Old tab, new server | A card that errors for people with the tab left open | Consider | |
| OPS-R15 | **Month-end note.** Do not release in the last two working days of a month or in the first two days of payroll prep (inferred from the pay-affecting mark). A mark taken during a deploy window must still be undoable until midnight. | Marks move pay; held days at DTC are already high in December | A manager's mark lost mid-deploy | Consider | |
| OPS-R16 | **Security extras for the security agent to own, not me:** the refusal logs hold no names; the employee notice test still passes (01b criterion 12); nothing in a URL or push. I list them so they are traced, not duplicated. | Avoid a gap between two artifacts | A requirement nobody wrote | FYI | |

### Subtract pass

Removed from this section: a load test tool or a new dashboard (the timing in OPS-R1 is a one-off script on a throwaway copy); a new CI job for the byte budget (two commands in the review do it); a cache for any of the calls (no measured miss); splitting `portal.js` (a separate slice); a service worker or a CDN. Nothing else removed.

### Not checked

Any real time, query count or reply size; whether `test_grooming_066.py` or `test_grooming_cap_066.py` already count queries; whether CI already runs `check_undefined_js.js` and `check_portal_handlers.js`; the response headers of the two calls; every reader of `not_in`; how `portal.js` is version-stamped for browsers; which pages break under the shared `.btn` rule; whether `attendance_correction.month` is `@frappe.whitelist()` without `allow_guest`; the previous image tag and where it lives. I did not run any test.

### Handoff

Open for the user: decide OPS-R7 (shared rule or narrowed rule), OPS-R14 and OPS-R15. Everything else is a recommendation with the Decision column blank.

---

## §3a OPS-R1 measured - 15 Dec 2026

**Bad news first, then the good.** Both calls are fast once warm: the slowest of 60 warm runs was 113 ms, a fifth of the 500 ms budget. **But the very first `grooming.today` call after a worker starts or the cache is cleared took 551-599 ms in all 5 cold runs.** That is over 500 ms. It is a once-per-worker cost, not a per-card cost (inferred, see below). **Verdict: neither call misses 500 ms p95 in normal use. Option A (two existing calls) stands. No server change is needed.**

### What I ran it on (all proven: I ran it and read the output)

| Item | Value |
|---|---|
| Stack | My own throwaway: containers `a180-bench`, `a180-db` (mariadb:10.8), `a180-redis`. Site `a180.local`. Volume `a180-sites`. No `hrlocal-*` or other session's container used. Nothing on dev or production |
| Code | App sources exported with `git archive 11035b63e` (the SHA you named; it is an ancestor of `origin/dev`, which was `2ac7825a4` when I fetched). Mounted over the image's apps |
| Image | `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` (base only: Frappe, ERPNext and the other apps) |
| Site built like CI | `bench new-site`, then `install-app` erpnext, hrms, alvoraa_portal, alvoraa_goals. `mute_emails` on. The Frappe binary-file patch (CI step) was **not** applied, because nothing here reads binary files |
| Server | One gunicorn sync worker (`-w 1`) inside the bench container, on loopback, made-up logins, plain HTTP. No nginx |
| Seed | One manager (`mgr180`, role Employee only) with **100 active direct reports** (made-up names `Emp000`-`Emp099`, last name `G066`). Grooming on: the "Grooming Red Value" component is enabled and the company's rule set is enabled. 70 reports clocked in today, 30 not. 12 grooming marks today and 32 earlier this month, spread over 20 people. 1,200 attendance rows and about 2,500 check-ins for 1-14 Dec. Subject for the month call: `HR-EMP-00040` (clocked in, one report of the manager) |
| Month call asked as | `attendance_correction.month(employee=<subject>)`, the reply carried the `grooming` key (`has_grooming_key` true, 31 days) |
| Today call result | `show: true`, 70 rows, 30 in `not_in`, 12 rows with a mark |

### Timings, over HTTP (milliseconds, wall clock on the Mac, Docker loopback)

| Call | Runs | p50 | p95 | Fastest | Slowest |
|---|---|---|---|---|---|
| `grooming.today` warm | 30, after a 30-call warm-up | 68.0 | 71.1 | 66.3 | 71.2 |
| `attendance_correction.month` warm | 30, after a 30-call warm-up | 92.9 | 112.8 | 90.3 | 113.4 |
| `grooming.today` cold | 5 | 555.4 | 599.4 (the slowest of 5) | 551.3 | 599.4 |
| `attendance_correction.month` cold | 5 | 392.4 | 416.5 (the slowest of 5) | 378.0 | 416.5 |

"Cold" means: site cache cleared, gunicorn restarted, then login, then the first call of each. Only the first call of each was timed. With 5 runs a p95 is just the slowest run; I give it that way, not as a statistic.

### Queries (in-process count, `Database.sql` counted, manager's session, same site)

| Call | First call in a fresh process | Calls 2 and 3 |
|---|---|---|
| `grooming.today` | 156 (call 1 of the first probe) | 20, 19, 19 in the second probe (call 1 was already warm) |
| `attendance_correction.month` | 519 (call 1 of the first probe) | 50, 48, 48 in the second probe |

The warm counts (about 19 and about 48) are the steady cost. The 156 and 519 are the first call in a fresh process, which loads field definitions and rules. These counts leave out the login and session queries an HTTP request adds, so the HTTP number is a little higher. I did not count at 20 reports, so "flat in reports" is **not proven by me** (see not checked).

### Reply size

| Call | Raw | Gzipped (level 5, as `deploy/nginx.conf` uses) |
|---|---|---|
| `grooming.today` (70 rows, 30 names in `not_in`) | 17,041 bytes | 1,780 bytes |
| `attendance_correction.month` (31 days, 12 with data) | 17,198 bytes | 1,378 bytes |

Both are smaller than my §2 estimate (I guessed 3-4 KB and 4-6 KB gzipped). Together they are about 3.2 KB gzipped, so transfer on 3G is not the cost (inference: link speed not measured).

### Verdict (each line labelled)

1. **Neither call misses 500 ms p95 warm.** Worst warm run 113 ms. **Proven** on this stack, for this seed. 
2. **`grooming.today` is over 500 ms on the first call of a fresh worker (551-599 ms, 5 of 5).** **Proven.** The 156 vs 19 queries say that first call is doing one-time loading. **Inferred**, not tested: it is the same for every first request to a worker, whichever endpoint it is. I did not time another endpoint cold to prove that.
3. **So: a deploy, a restart or a cache clear costs the first manager to open a card on each worker about half a second, once.** The same is true of today's Whole team page, because it calls the same function. Inferred from the code path; not checked on any real server.
4. **Smallest fix: none.** The `employee` argument on `grooming.today` (OPS-D8) would shrink the reply, not the one-time loading, and warm time is already 68 ms. Recommend: do not build it. Not tested: whether it would change the cold figure.
5. **OPS-D2 follows: stay on option A (two existing calls); option B is not needed.** The month call is 93 ms warm, not the heavy call I feared.

### Not checked (so do not quote as measured)

- **The real server.** This is a Mac with Docker, one worker, no nginx, no TLS, no 3G. Production's workers, CPU and disk are different. **Not checked.**
- **Real data volume.** 100 reports and one month of made-up punches, not DTC's data. The month call only reads one person, so the rest should not matter, but I did not prove that.
- **Mid-month growth.** The seed holds 1-14 Dec. At month-end the month call carries about twice the days of punches. **Not measured**; the warm 113 ms leaves a lot of room.
- **20 vs 100 reports (OPS-R3).** I measured only 100. The "flat" claim in the code comment is **not re-proven here**. The test OPS-R3 asks for is still needed.
- **Concurrent managers.** One caller at a time. Month-end load is **not checked**.
- **Gunicorn workers in production, and how many are cold after a deploy.** Not checked.
- **A manager who is also HR, or deep reports.** Only the plain manager was timed. HR in scope runs `_facts` over more people in the month call (it loops through every day of the month); **not timed**.

### What I left behind

Containers `a180-bench`, `a180-db`, `a180-redis` are **stopped, not deleted** (as the parallel-work rules say). Volume `a180-sites` holds the site. Scratch files are in the session scratchpad only. Nothing was written to the repo except this section. A first attempt to create a Docker network failed (address pools full), so the three containers use the default bridge with links; the network `a180-net` was never created.

### Decisions

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-R1a | Treat OPS-R1 as met for warm calls. Keep option A. Do not add the `employee` argument | 68 ms and 93 ms warm, worst 113 ms, against 500 ms | A server change nobody needs | Recommend (P3) | |
| OPS-R1b | Accept the first-call-per-worker cost of about 0.55 s after a deploy, or after a clear-cache, as known. Do not add a warm-up job | One-time, once per worker; a warm-up job is a new moving part | Nothing visible beyond one slow first card | FYI (P4) | |
| OPS-R1c | Re-time on dev after the build, with the real card calling both at once, before the push to main | This was a Mac with one worker | A surprise on a different machine | Consider (P3) | |

Subtract pass: I took out a planned "employee argument" row as a Recommend (it is now "do not build") and a cache row (no measured miss). Nothing else removed.

---

## §4 Strategy - 15 Dec 2026

**What I read, and where.** Code: `origin/dev` at `2ac7825a4663c2763e6ef2efde56de7355bc1c47` (the SHA in the engineer's `00-impact-analysis.md`; I did not fetch again), with `git show` and `git grep` only. Slice papers: the main checkout `/Users/mac/hr-app`, files `00-impact-analysis.md`, `02-functional-spec.md` (headings and the AC list only), and my own §1 to §3a. Release plans of other slices: `docs/slices/178-kra-anchored-scoring/07-devops-inputs.md` and `docs/slices/179-kpi-self-approval-block/{00-STATUS.md,07-devops-inputs.md}`. **No bench, container, dev site or production was touched, and no command was run except read-only git and two byte counts.** Labels: **proven** = I read it or counted it today; **inferred** = my reading; **not checked** = I did not look.

### Bad news first

1. **P2 - the release order on `dev` decides what each release carries, and 180 has no slot yet.** A fast-forward to `main` takes everything below the chosen SHA. If 180 lands on `dev` between 176/179 and the (not yet built) 178 run, Release B stops being "178 alone". See OPS-S1. (Inferred from how Release A and B are defined in the 178 papers; proven that 178 has no code yet: its folder has no `03-implementation-notes.md`.)
2. **P1 for the release, not for this gate - a green deploy will not prove the new code landed.** The deploy's "Portal assets must be served" step checks only that `portal.js`, `panels.css` and `frame.css` answer HTTP 200 with more than 0 bytes (`deploy.yml`, read today). An old file passes. The proof has to be a string only the new code has (OPS-S3).
3. **P2 - the shared `.btn` phone rule is the one part of 180 that reaches the whole portal (about 440 buttons by the engineer's grep), and no CI test can see it.** The pixel checks are real-browser only and not in CI. See OPS-S7 and OPS-S8.
4. Good news: **no P0.** No new container, volume, job, queue, nginx rule, workflow change, secret, package or migration is planned (engineer's file list, section 8; I have not seen a diff yet).

### 1. Install order, image and Compose

| Item | Finding | Label |
|---|---|---|
| Install order | **None.** No new app, DocType, field, patch, hook or setting. `hooks.py`, `patches.txt`, DocType JSON, `hi.csv`, `en.csv` and `deploy/nginx.conf` are listed as untouched | Plan (engineer 8); proven there are no such files in my read of the plan, not of a diff |
| Dockerfile, `deploy/compose/*.yml`, workflows, pin files, env files | **No change.** A gate for the push: `git diff --name-only origin/dev...HEAD` must list only the engineer's section 8 files, the new tests, and `docs/`. Anything under `deploy/`, `.github/` or `Dockerfile` stops the push and comes back to me | Recommend |
| Does a push build an image? | **Yes.** Build Image skips only when every changed file is under `docs/**`, `.claude/**`, `mobile/**` or a root `*.md` (read in the 179 papers, `07` section 5). 180 changes `.py`, `.js`, `.css` and `.html`, so it builds. Build time: **not measured** | Proven (rule); not measured |
| New dependency | **None.** The DOM tests use `jsdom`, already in `package.json` (engineer 9). CI runs `npm ci` first (`ci.yml` line 259, proven) | Proven for CI |
| `portal.js` size | origin/dev `2ac7825a4`: **1,662,326 raw, 455,274 at `gzip -5`**. I re-counted today. The engineer's 455,264 is 10 bytes lower; the raw count is identical, so I take that as the gzip header, not a different file. The cap is +10 KB gzipped (OPS-3); the engineer expects about zero net (delete 2.3 KB, add an estimated 1.5 to 2.5 KB) | Measured today on a local copy from `git show`; the new size is an estimate |

### 2. Migration risk

**Expected: none.** One Python line (`not_in` entries become `{employee, employee_name}`), plus JS, CSS and two templates. No schema change, no patch, no data change. (Plan; inferred until the diff exists.)

- Every deploy still runs `bench migrate` unless the run is started with `run_migrations` off (the input exists in `deploy.yml`, lines 46 and 143, proven). So "no migration of ours" is not the same as "the migrate step does nothing". The check is the migrate **output** on dev: no schema line and no patch line that came from 180. Read it, do not assume it.
- The one reply-shape change is the real compatibility risk, and it is covered both ways (see OPS-S10). It is not a migration risk.
- **Reason to keep 180 out of Release A:** A carries 176's real migrations (a new doctype and a patch, per the 178 and 179 papers). If 180 rode along, a layout complaint and a migration problem would arrive on the same night and be hard to tell apart.

### 3. Landing checks (`bench build`, `assets.json`)

- **No `bench build` on any server, at any step.** `portal.js`, `panels.css`, `frame.css` are plain files the page links to directly (`hrms-employee.html` lines 47 and 84, proven: `<script src="/assets/alvoraa_portal/js/ess/portal.js?v=...">`). They reach the sites volume through the deploy's own copy step and `materialise_assets.sh`. The image build runs `bench build --production` per app (`deploy/Dockerfile` lines 299-300 for frappe and erpnext are what I read; the line for `alvoraa_portal` I did not read).
- **`assets.json` compare: do it, but know what it can and cannot show.** The standing rule is to compare `assets.json` in the sites volume against the image. For 180 it may not move at all, because these files are not bundles (**inferred; I did not read `assets.json` or check whether `alvoraa_portal` has a bundle entry**). So an unchanged `assets.json` is **not** a failure here, and a matching one is **not** proof. The proof is the content of the served file.
- **Feature-only strings (proven today on `origin/dev` `2ac7825a4`, `git grep -c -F` over `public/`, `templates/`, `www/`):**

| String | Hits today | Use |
|---|---|---|
| `Nobody in your team has that name` | 0 | Must be in served `portal.js` after the release |
| `Could not load grooming for` | 0 | Second string in `portal.js`, so one typo cannot fool the check |
| `tv-find` | 0 | Must be in served `panels.css` (the engineer names `.tv-find` as the search-box rule; this is a CSS proof, not only a JS one) |
| `gmPaintToday` | **4**, all in `portal.js` | Must be **0** in served `portal.js`. This proves the old block is gone and that the bundle is not half old |
| `Find a person` | 1 in `portal.js`, 1 in `positions.html` | **Do not use.** It is already there. The spec's AC-53 would pass on the old bundle (the engineer found this; I confirm it) |

- **The three-way proof (for §5 to turn into commands for you to approve):** (1) the pin file for the stack (`.image.dev.env` for dev, `.image.env` for production), (2) every app container in that stack reports the same image tag, (3) `curl` the served `portal.js` and `panels.css` and count the strings above. A green run of an old tag passes the deploy; it cannot pass the third.
- **Cache-busting: not checked, and it matters.** The page puts `?v={{ asset_version }}` on both files, and `asset_version` is `get_build_version()` (`www/hrms_employee.py` line 36, proven). I did not read that function. nginx serves `/assets/` with `expires 30d` and `immutable` (my §3, grep, proven). **If the stamp does not change on a deploy that runs no `bench build`, a browser keeps the old `portal.js` for up to 30 days.** Slices have shipped `portal.js` changes before, so it very likely works, but I will not say "very likely" about a pay screen. Check once on dev: read the `?v=` value in the page source before and after the deploy and say both. If it did not change, stop and tell me.

### 4. CI gates

| Gate | What I read | What 180 must do | Label |
|---|---|---|---|
| `scripts/run_dom_tests.js` `EXPECTED_BROWSER_TESTS` | **62** at line 243 of `origin/dev` `2ac7825a4`. Two checks: files on disk must equal the `RUN` plus `SKIP` lists, and the count must equal the number (lines 244-258) | Add `portal_grooming_card_180_test.js` to `RUN`, set 62 to **63** in the same commit. Edit it **last**, then rebase. **The number sits on one very long line that is also a changelog comment**, so every slice that adds a test edits that same line and will conflict. Resolve by recounting (`ls alvoraa_portal/tests/*_test.js | wc -l`, plus `SKIP`), never by picking a side. Slice 176, 178 or another may already have made it 63 | Proven (file read); the conflict is inferred |
| Do not break the 066 entry | `portal_grooming_066_test.js` is on the list (line 120) | The engineer edits it, does not delete it, so the count holds. If a file is renamed or deleted, the count drops and CI says so | Proven |
| `ignore_permissions` ceiling | `test_portal_security_010.py` holds `("alvoraa_portal", "grooming.py"): 0` (around line 897; I read it). The counter blanks docstrings first (engineer, 1123-1131; I did not re-read those lines) | **Ceiling stays 0.** The spec's "stays 1" is wrong, as the engineer says. The `grooming.py` diff must be the one `not_in` line and nothing else. No new `@frappe.whitelist` | Proven for the 0; the counter's blanking is the engineer's reading |
| `test_grooming_066.py:819` | `assertIn("Asha G066", d["not_in"])` reads the old string shape | Must change with the server line, in the same commit. If it is missed, the existing 066 suite goes red in CI, which is the right result | Engineer's reading; not run |
| `check_portal_handlers.js`, `check_undefined_js.js`, `check_design_system.py` | In `ci.yml` at lines 143, 161, 127 (proven) | Run locally before the push. The deleted `gmToday` family must leave no handler name behind. `gmIsNet` stays (4 uses outside the block) | Proven they run in CI |
| `check_portal_trays.js --static`, `check_tag_balance.py` | In `ci.yml` at lines 151 and 231-232 (proven) | Run locally too (the engineer lists them) | Proven they run in CI |
| Not in CI | `check_contrast_rendered.py`, `scripts/browser_check_*.js` (they need a browser installed outside the repo) | Pixel ACs 3, 5, 6, 7, 57, 60, 71 are checked **once, by hand, before the push** and the result goes into `04` | Engineer; header of `browser_check_home_076.js` |
| **New CI gate** | - | **None.** No new job. Two byte counts (above) in the review do the size gate | Subtract rule |
| Full suite | About 250 modules in six shards (179 papers) | The engineer runs only the touched modules and neighbours, as the usage rule says. **CI on `dev` is the full run.** Wait for it to go green before the next push (a new push cancels the one running) | Proven for the shards; rule from memory file |

A test is not evidence until it has failed for the right reason. The engineer plans a break-then-restore for SEC-1, 3, 4 and 5. **Agree**, and I ask that the test report (`04`) also show one break for the **count gate itself**: add a test file without bumping the number and watch CI's script say so. It takes one run.

### 5. The release path - where 180 sits

**Known order (read from the 178 and 179 papers; I did not re-read `DEPLOYMENT_RUNBOOK.md` or `REHEARSAL.md`):**

1. **179 hotfix to `main`** first. Own word, night window (IST), CI run by hand on the exact SHA, push of that SHA to `main`.
2. **Release A:** `dev` up to a named SHA with 176 and 179 and **no 178**. Real migrations, `REHEARSAL.md` dry run on a production copy first.
3. **Release B:** slice 178 alone. Two columns, no patch, switch off.
4. **Blackout: no release between 30 Dec and 2 Jan.** (Surbhi's rule, in the 180 papers.)

Today is Tuesday 15 Dec 2026 (inferred from the calendar). 30 Dec is a Wednesday and 2 Jan a Saturday.

| OPS-S1 | Where 180 sits | Why |
|---|---|---|
| Recommend | **180 is not part of Release A.** It rides **Release B if** it has been on `dev` and phone-tested by Surbhi before B's SHA is named **and** B is not squeezed against the blackout. Otherwise it goes **alone after B** (call it Release C), or after 2 Jan if A and B slip past 29 Dec. **Never jump the queue** | A has the migrations and the dry run, so keep it about data. 180 has no migration, so it is the cheapest to release and the cheapest to roll back. B is already small, so adding 180 costs no extra night. One fewer release is a real saving for a team of this size. **Tension, named:** this is speed (one fewer night) against a clean "178 alone" (my own OPS-27). I accept losing the "alone" wording for B, because 180 adds no schema. If Surbhi wants B strictly 178, choose C |

**The rule that makes any of this work (OPS-S1a, Recommend, P2):** `dev` is a straight line, and the release is "everything below the SHA". So:
- 180's commits must land on `dev` as **one contiguous run**, and **not between 176/179 and the 178 run** unless Surbhi has chosen "180 goes in B".
- Before Release A's SHA is named, run `git merge-base --is-ancestor <first 180 commit> <A SHA>`. It must answer **no** (exit 1). The same check for the 178 run. Say the two SHAs in the release note.
- **Do not cherry-pick 180 onto `main` as a hotfix, the way 179 was.** It would need a second test pass on `main`'s `portal.js`, which differs from dev's (176 and 177 are in dev only). That cost is not worth it for a layout and grooming-card change. (Inferred; I did not diff `main`'s `portal.js` today.)

**Blackout, written so nobody trips on it (OPS-S2, Recommend, P2):**
- **No push to `main`, and no night window that starts or runs past midnight into 30 Dec to 2 Jan.** A push is deployed when Build Image ends, not when CI ends (179 papers), and the deploy plus the checks take about 7 minutes of waiting at least (lesson 22). So the last window that can start is the night of **28 to 29 Dec**; the night of 29 to 30 Dec is **inside** the blackout because it runs past midnight. (Inference from "night window, IST" in the memory file and the 30 Dec date; Surbhi confirms.)
- **Consider (P3): no push to `dev` in the same four days either.** The deploy's "Restore service" step (`if: always()`) restarts `compose-nginx-1` and sleeps 6 s on **every** deploy, and one nginx serves production and dev (comments in `deploy.yml`, read today). So a dev deploy briefly drops production's connections. It is a small blip, but it lands in month-end week with marks that must stay undoable until midnight. The blip is inferred, not measured.
- A mark taken during any window stays undoable until midnight; the existing server rules do not change.

**Order of events for 180 itself (all steps are Surbhi's word):**

| Step | What | Gate |
|---|---|---|
| 1 | Build on `slice/180-manager-phone-actions` from `origin/dev`, in its own worktree, on its own containers. Rebase before every commit | Her approval of the strategy |
| 2 | Local proof: the Python and DOM tests the engineer lists, the CI scripts above, the by-hand pixel run, the two byte counts | Reviewer and security review (06) |
| 3 | Push to **`dev`** as one batch (not several revisions) | **Her explicit word**; CI green on `dev` |
| 4 | On dev: the three-way landing proof (OPS-S3), the `?v=` before and after (OPS-S4), the migrate output (nothing from 180), re-time both calls with the real card (OPS-R1c), Surbhi on a real phone | Her test |
| 5 | **Main:** with B or as C, at the named SHA, in the night window, CI green on that SHA, **after** the blackout check | **Her explicit word to push to main** |

### 6. Rollback

- **Data:** nothing to undo. 180 adds no schema and changes no stored value. A mark made through the new card is an ordinary Grooming Mark, so it stays valid after a rollback. (Inferred from the plan: the server write path is untouched.)
- **Code:** redeploy the previous image tag with migrations off (`workflow_dispatch`, inputs `image_tag` and `run_migrations`; both inputs proven in `deploy.yml`). **Measured time on a real rollback: about 7 minutes on dev and production (6 min 54 s and 7 min 09 s, 22 Sep, lesson 22). I did not re-time it; the wait loop may still be there.**
- **The previous tag must exist in the package the deploy pulls from.** I could not check that (no `gh`, no registry read, by the brief). §5 names the tag, and a release does not start until you have seen it listed (lesson 20).
- **There is no switch to turn the card off.** Rollback is the whole tag. That includes the `.btn` rule, which cannot be reverted alone. I do not recommend a flag: the smallest thing that meets the need is a tag redeploy, and a flag is a second path to test. (Subtract rule; accepted trade-off.)
- **During a rollback:** old `portal.js` against the new server reply (`not_in` objects) prints "[object Object]" for the first not-clocked-in person on the old Whole team page until the browser reloads (engineer R12, cosmetic). New `portal.js` in a tab against the old reply draws no card and does not throw (AC-47). Neither touches money.
- **If 180 rides B:** B's own rollback (switch off 178, then the tag) must say what a tag rollback does to 178's two columns. That is §5 of slice 178, not here. Inferred: the columns stay and are harmless; I did not check.

### 7. Where I agree and disagree with the engineer

| Point | My view | Why |
|---|---|---|
| **D2** - the `.btn` rule in `panels.css` after line 233, wrap only, no centring | **Agree.** Read today: the `.btn` block is lines 225-230 with `white-space:nowrap`, `.btn[hidden]` is 232-233, `.btn-primary` follows. A rule after 233 wins over `.btn` at equal specificity and the later class rules (`.tr-ask`, `.ac-show`) still win. `body .btn` would also beat those. Centring would re-align buttons that are already full width. Three conditions: **(a)** the rule is inside `@media(max-width:640px)` (or the width `frame.css:344` already uses; I did not re-read that line), so desktop cannot change; **(b)** the by-hand screenshots are at **360 px and 195 px only** (I drop the engineer's 1280 px: if (a) holds, desktop has nothing to compare, and one computed-style read proves it); **(c)** the eight pages include the two with table cells, Approvals and Team View, because `.ac-tbl td` is `nowrap` and `white-space:normal` on a button in a cell changes how the column shrinks (**not checked**, the engineer says the same). Also check the tight two-line button against `frame.css:344`'s `padding-top:0` (engineer's own note) | Proven for the file order and the line numbers; the page effect is not checked |
| **D7** - browser script: results only, not kept | **Agree.** `browser_check_*.js` files are not in CI and need `puppeteer-core` installed outside the repo, so a kept script is a file nobody runs and nobody gates on. Two conditions: `04` records the exact widths, the seed, the commit SHA and the stack, so the run can be repeated by someone else; and the gap is named as **acceptable simplification**: the phone layout of Whole team and the `.btn` wrap have **no automatic guard**, so a later slice can break them unseen. **Trigger to revisit:** the first time one of them breaks, keep the script then | Proven that the existing scripts are outside CI (header read by the engineer; not by me); the rest is judgement |
| **D8** - own containers, not `hrlocal-bench` | **Agree**, with five conditions. **(1)** The earlier `a180-*` containers hold code at `11035b63e` (my §3a). Mount the slice branch's code, not that export. **(2)** Name the stack, site, image tag and commit SHA in every result. **(3)** Its base image was `alvoraa-app:dev-52f54cf`. I do **not** know the tag dev runs now (**not checked**); ask Surbhi, or accept that "tested on a different base" is written in `04`. **(4)** Memory, not disk: about 975 MB a stack on a Docker allowance of 7.75 GB (lesson 24, measured 19 Nov). Read `docker stats` and `docker system df` before starting, never stop another session's container, and **stop your own when you finish**. **(5)** One Mac, one worker, no nginx: it proves nothing about production workers. Re-timing on dev is a dev action and needs her word (OPS-R1c) | Rule from lessons 23, 24 and the usage rules |
| **Name fallback for `not_in`** (my OPS-R14 said "Consider: tolerate an entry with no id, name only") | **I withdraw it.** The engineer follows SEC-3: no id, no card, no name match, and AC-47 proves an old reply draws nothing and does not throw. That is safer on a pay screen, and a few hours of "no card" for an old tab costs nothing. My fallback would re-open the same-name bug | The engineer is right |
| Spec AC-42 and §6b say `ignore_permissions` stays 1; AC-53 and OPS-R11 use "Find a person" | **Agree it is wrong, and agree with the fix.** Ceiling is 0 (proven above). "Find a person" is already in `portal.js` and `positions.html` (proven above). Use the strings in section 3 | The BA edits the spec (D3) |
| Card position: straight after the stats row (D1) | **No DevOps view.** Product call, not mine | - |
| D4: commit the slice papers locally | **Agree.** Local commit loses nothing and breaks no rule. Pushing stays her word | Engineer's finding that the folder is untracked on `origin/dev` |
| Commit order: server line first, then the card, then Whole team, then CSS, then the count number last | **Agree.** The server line is the only change that touches who sees what, and the count number is the hot line | - |

### 8. Decisions

Decision column is blank for you. Every row is advice.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-S1 | 180 is not in Release A. It rides B if tested on dev before B's SHA is named and clear of the blackout; otherwise Release C after B; after 2 Jan if A or B slip past 29 Dec. Never jump the queue | A is the migration release; 180 has none, so it is the cheapest to ship and roll back | Mixed blame on one night, or B no longer matching its plan | Recommend, P2 | |
| OPS-S1a | 180's commits are one contiguous run on `dev`, not between 176/179 and the 178 run unless "180 goes in B" is chosen. Before naming A's SHA, `git merge-base --is-ancestor <first 180 commit> <A SHA>` must say no. No cherry-pick to `main` | A fast-forward takes everything below the SHA | A release that carries code nobody planned for | Recommend, P2 | |
| OPS-S2 | No push to `main` and no night window running into 30 Dec to 2 Jan; the last window that can start is the night of 28 to 29 Dec. Consider the same quiet for `dev` pushes | Month-end marks; every deploy restarts the shared nginx | A drop in production during the busiest pay week | Recommend, P2 (dev: Consider, P3) | |
| OPS-S3 | The landing proof is content, not a green run: after each deploy, served `portal.js` holds `Nobody in your team has that name` and `Could not load grooming for`, and holds **0** of `gmPaintToday`; served `panels.css` holds `tv-find`. Plus the pin file and every container on one tag. Never use "Find a person" | The deploy only checks HTTP 200 and more than 0 bytes | A green deploy that shipped old code | Recommend, **P1 for the release** | |
| OPS-S4 | On dev, read the `?v=` value in the page source before and after the deploy and say both. If it did not change, stop | `asset_version` comes from `get_build_version()`, which I did not read; assets are cached 30 days and immutable | Employees keep the old portal on a pay screen for weeks | Recommend, P2 | |
| OPS-S5 | Add the new DOM test to `RUN` and move `EXPECTED_BROWSER_TESTS` 62 to 63 in one commit, last, after a rebase; recount on conflict. Show one failing run of the count gate in `04` | The number is on a long shared comment line that every slice edits | A CI failure at the end, or a wrong number merged silently | Recommend, P3 | |
| OPS-S6 | `grooming.py` diff is the one `not_in` line; ceiling stays 0; update `test_grooming_066.py:819` in the same commit | The only server change touches who sees what | A second bypass slips in, or the 066 suite breaks | Recommend, P2 | |
| OPS-S7 | The `.btn` rule: in `panels.css` after line 233, inside the phone media query, wrap only. Screenshots at 360 and 195 px only, 8 pages including Approvals and Team View | About 440 buttons share it; table cells are `nowrap` | A broken page nobody tested | Recommend, P2 | |
| OPS-S8 | Keep the browser script out of the repo. Record the widths, seed, SHA and stack in `04`. Write the missing guard as an acceptable simplification with a trigger | A script outside CI is a file nobody runs | A maintained file with no gate | Recommend, P3 | |
| OPS-S9 | Own containers (D8) with the five conditions in section 7. Ask which image tag dev runs now | Dev-like proof needs a dev-like base; memory is the limit, not disk | A "green" result on a different base; a stopped neighbour session | Recommend, P3 | |
| OPS-S10 | No name fallback. Old reply: no card, no throw (AC-47). Old tab on new server: cosmetic "[object Object]" for a few hours, named in the release note. Withdraws my earlier OPS-R14 fallback | Fail closed on a pay screen | The same-name bug comes back | Recommend, P3 | |
| OPS-S11 | Rollback is the previous tag with migrations off, about 7 minutes (22 Sep figure, not re-timed). Name the tag and see it listed in the package before the release starts. No flag | No data to undo; a flag is a second path | A rollback that cannot be pulled | Recommend, P2 | |
| OPS-S12 | Read the dev migrate output after the push and say that nothing in it came from 180 | A normal deploy always migrates | A surprise schema or patch line | Recommend, P3 | |

### Not checked

Any real run: no test, no build, no deploy. The diff of 180 itself (it does not exist yet). What `get_build_version()` returns. Whether `assets.json` changes for these files. The Dockerfile line for `alvoraa_portal`'s build. The image tag dev runs now, and whether the previous tag exists in the package. `main`'s `portal.js` (for the cherry-pick point). `REHEARSAL.md` and `DEPLOYMENT_RUNBOOK.md` (I did not re-read them this stage). The state of Release A and B (no dates in the papers I read). The nginx restart blip, measured. Whether anyone else is in `portal.js` now (the engineer's scan was at the moment of their fetch).

### Subtract pass

I read this section once more asking what could go. **Removed:** a 1280 px screenshot row (desktop cannot change if the rule is inside the media query); a request for a new CI job for bytes (two counts do it); a kill-switch flag for the card (a tag redeploy is the rollback); a name-fallback for old replies (my own earlier idea, withdrawn, OPS-S10); a `REHEARSAL.md` dry run for 180 alone (no schema, so nothing to rehearse; it belongs to Release A); a Dockerfile or Compose change. **Kept:** the content proof in OPS-S3 and the `?v=` read, because they are the only checks that can fail when the deploy is green and old.

I left nothing behind: no container, file in the bench or setting. The only file I wrote outside this document is a scratch copy of `portal.js` in the session scratchpad (`/private/tmp/claude-501/s/474549855806/scratchpad/portal_2ac7825a4.js`).

## §5 Release readiness - 16 Dec 2026

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/180-manager-phone-actions`, branch `slice/180-manager-phone-actions`, head `d28770b61`, after `git fetch origin dev` today. `origin/dev` is `e33b3f6dc` (ALV-684, a loans test); the branch sits on `f16977dbc`, 19 commits ahead, 1 behind (proven by `git status -sb`). Read: `00` section 15, `03`, `04`, `.github/workflows/deploy.yml`, `git diff --name-only origin/dev...HEAD`, `git grep` on HEAD. **Nothing was run on any container, dev, production or the server. No push, no deploy.** Every command below is quoted, not run.

### Verdict: READY WITH CONDITIONS (for the push to dev only)

No P0, no P1 open. The code is ready to go to **dev** once Surbhi says so. It is **not** ready for `main`: nothing has been seen on dev yet (OPS-S3, S4, S12, R1c and her phone test are all open), and no Release A/B SHA exists to place it against.

### Bad news first

1. **P2 - the branch is one commit behind `origin/dev`.** Rebase before the push (step 1). The incoming `e33b3f6dc` is one loans test; I did not read its diff, so read it when it comes in and say so.
2. **P2 - slice 178 part 2 is being built in parallel and edits the same `portal.js`.** Worktree `.../worktrees/178-kra-anchored-scoring`, head `feac67ceb`, 5+ commits, `portal.js` +276 / -21 against `origin/dev` (proven, `git diff --stat`). Not pushed yet. Rule below.
3. **P3 - the diff has one test file the engineer's list did not name:** `alvoraa_portal/tests/portal_punchfix_release2_test.js` (updated to drive the card, `03` section 1, row 3). It is a test, so it is fine. Nothing in `deploy/`, `.github/` or `Dockerfile` changed (`git diff --stat` on those: empty, proven). **OPS-R9 holds.**
4. **Rollback tag: not seen.** I cannot read the package. Until Surbhi has seen the previous tag listed, the rollback is a plan, not a path (lesson 20).

### Changed files (proven, `git diff --name-only origin/dev...HEAD`, minus `docs/`)

`grooming.py`; `frame.css`, `panels.css`, `portal.js`; `policies.html`, `team.html`; `test_grooming_066.py`, `test_grooming_card_180.py`; `portal_grooming_066_test.js`, `portal_grooming_card_180_test.js`, `portal_punchfix_release2_test.js`; `scripts/run_dom_tests.js`. No hook, patch, DocType, translation, nginx or deploy file. The push gate: if that list grows by a path under `deploy/`, `.github/`, `Dockerfile`, `hooks.py` or `patches.txt`, stop and come back.

### Feature-only strings on HEAD (proven, `git grep -c` on `d28770b61`)

| String | In `portal.js` now | Before (`2ac7825a4`, my §4) |
|---|---|---|
| `Nobody in your team has that name` | 1 | 0 |
| `Could not load grooming for` | 1 | 0 |
| `gmPaintToday` | **0** | 4 |
| `tv-find` | 2 in `panels.css`, 2 in `portal.js`, 2 in `team.html` | 0 |

The tests also contain the first two strings, which is why I counted the served files only (`alvoraa_portal/alvoraa_portal/public/`), not the test folder.

### Order, and the rule with slice 178 part 2

1. **Whoever pushes second rebases.** Fetch `origin/dev` immediately before the commit and again before the push. Say the incoming commits and files, never absorb them quietly.
2. **Do not run both pushes within one CI run of each other.** A new push cancels the running CI (memory: wait for CI). One batch, wait for green, then the next.
3. **Conflict zones, both slices:** `portal.js` (180 touches `grooming`, `team` and `switchPanel` code; 178 touches the Goals, review and approval code; different regions, so a clean rebase is likely - **inferred**, I did not try a trial merge) and `scripts/run_dom_tests.js` `EXPECTED_BROWSER_TESTS` (180 makes it 63; 178's own new test files will each want a bump). **On a conflict recount**: `ls alvoraa_portal/tests/*_test.js | wc -l` plus the `SKIP` list. Never pick a side.
4. **Re-run after a rebase that brought in `portal.js` changes:** `node scripts/run_dom_tests.js` and the four static checks. A rebase is not a free pass; the 180 DOM test drives `portal.js` as a whole.
5. **Release placement unchanged (OPS-S1/S1a):** 180's commits are one contiguous run on `dev`; not between 176/179 and the 178 run unless Surbhi has chosen "180 goes in B". If 178 part 2 lands first, 180 follows it; if 180 lands first, 178 rebases onto it. Either is fine for the code. What matters is the SHA she names for Release A: `git merge-base --is-ancestor <first 180 commit> <A SHA>` must exit 1 (say the two SHAs).
6. **No main push and no night window into 30 Dec to 2 Jan (OPS-S2).** The last window that can start is the night of 28 to 29 Dec (inferred, as in §4). Today is Wed 16 Dec (inferred from the calendar), so there are roughly 12 days.

### Rollout, step by step

| # | Step | Needs |
|---|---|---|
| 0 | Local: done (`04` verdict PASS). Report and stop | - |
| 1 | **Rebase** onto `origin/dev`: `git -C <worktree> fetch origin dev && git -C <worktree> rebase origin/dev`. Read the incoming diff (`git log --stat ORIG_HEAD..origin/dev` style). Re-run `node scripts/run_dom_tests.js` (expect 63 run, 0 failed; recount if 178 or another slice moved the number) and the four static checks. `[FOR SURBHI TO APPROVE]` only in that it changes the branch's history; no remote effect | Her word to prepare the push |
| 2 | **Push gates (read-only):** `git diff --name-only origin/dev...HEAD` shows only the list above; `git diff --stat origin/dev...HEAD -- deploy .github Dockerfile` is empty; `git diff origin/dev -- alvoraa_portal/alvoraa_portal/grooming.py` is the one `not_in` line | - |
| 3 | **Push to dev, one batch:** `git push origin HEAD:dev` `[FOR SURBHI TO APPROVE]`. Fast-forward only; if refused, rebase again, never force. Then **wait for CI to go green on `dev`** before anything else is pushed | **Her explicit "push to dev"** |
| 4 | Watch Build Image then Deploy for that SHA. Deploy runs the workflow from `main`, not `dev` (lesson 14); nothing in 180 changes it, so no manual run is needed | - |
| 5 | **Post-deploy checks on dev** (below) | Her word for anything run against dev |
| 6 | Surbhi on a real phone | Her |
| 7 | **Main:** with B or as C, at a named SHA, CI green on that SHA, outside the blackout. No cherry-pick | **Her explicit "push to main"**, separate |

### Post-deploy checks on dev (all `[FOR SURBHI TO APPROVE]` before they are run; read-only)

Say the site and stack in every result. Dev stack is `devstack-*`; production is `compose-*` and is never probed.

1. **Pin file (proof 1).** `.image.dev.env` on the dev stack holds the tag of the SHA just built. Read it, say the tag.
2. **Containers (proof 2).** Every app container in the dev stack reports that same tag, and `docker top` shows a live process in each worker (lesson 15). One stale worker is a failed deploy even if the run is green.
3. **Content (proof 3, OPS-S3).** Fetch served `/assets/alvoraa_portal/js/ess/portal.js` and `.../css/ess/panels.css` from the dev site and count with `grep -c -F`:
   - `portal.js` holds `Nobody in your team has that name` (expect 1) and `Could not load grooming for` (expect 1) and `gmPaintToday` **0**;
   - `panels.css` holds `tv-find` (expect 2).
   Do not use "Find a person". The deploy's "Portal assets must be served" step only checks HTTP 200 and more than 0 bytes (`deploy.yml` line 756 onward, read today), so an old file passes it.
4. **`?v=` before and after (OPS-S4).** Read the `portal.js?v=` and `panels.css?v=` values in the dev page source **before** the push and **after** the deploy; say both. Unchanged means a browser can keep the old file for 30 days (nginx `immutable`): stop and tell me. I could not find `get_build_version` in this repo (it is Frappe's); **not checked** what it hashes.
5. **Migrate output (OPS-S12).** Read the deploy log's migrate step; confirm no schema line and no patch line comes from 180. Deploys always migrate unless `run_migrations` is off.
6. **Re-time (OPS-R1c).** Both calls with a real manager's card on dev: the engineer's local figure is pair p95 136.9 ms on 100 reports (`03`; local, 2 workers, not dev). Budget in `nfr-budget.md` and AC-50: under 500 ms. Dev has few real reports, so a pass there is weak (**inferred**). Do it only with her word.
7. **Surbhi's phone test:** Team View, Find a person, open a card, mark, undo, raise; Whole team shows chips then filters; check the three button width changes (Check-in history, Submit Application at narrow widths, Fix for several people) look right on real names (`04` section 6, item 7: real data not checked).
8. **After-release ACs 53, 56, 64** (`04`): the string check above is AC-53; AC-56 and AC-64 need her eyes and a watch count.

### Rollback

- **Data:** none to undo. No schema, no stored value changed. A mark made through the new card is an ordinary Grooming Mark.
- **Code:** run Deploy with `image_tag: <previous tag>` and `run_migrations: false` `[FOR SURBHI TO APPROVE]`, for the stack that took the release (dev first). Inputs exist in `deploy.yml` (lines 29 and 46, proven). **Time: about 7 minutes (6 min 54 s dev, 7 min 09 s production, read 22 Sep; not re-timed)** because the `bench version` loop (line 530) can run its 60 turns.
- **The previous tag must be seen in the package first.** For dev that is the tag in `.image.dev.env` today, **read before the push and written in the release note**. Not checked by me.
- **No switch.** A tag rollback takes the whole slice, including the `.btn` wrap rule. Accepted (OPS-S11).
- **Mixed versions during a rollback:** old `portal.js` against the new reply prints "[object Object]" for the first not-clocked-in person on old Whole team; new `portal.js` against an old reply draws no card, no error (AC-47). Cosmetic, no money.

### What to watch for the first 48 hours (dev, then main)

- Backend error log and the browser console for `grooming` calls failing (a failed card load says "Could not load grooming for" on screen).
- Count of `grooming.today` and `grooming.month` calls: one of each per card opened; a burst on Team View draw or on page load means a regression (AC-13, 48).
- A sideways scroll or clipped button report on a phone: that is the `.btn` rule. Pre-existing 195 px scroll is ALV-703, not 180.
- Marks and undos still work and the person still gets told. Nothing at month-end changes, but the blackout keeps it away from the pay week.
- No new alert, container, queue or job is needed: none is added.

### Decisions

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-F1 | Rebase onto `origin/dev` (`e33b3f6dc`), read the incoming diff, re-run the DOM runner and static checks, then push to dev as one batch on her word | Branch is behind by one commit | A refused push, or an untested rebase on dev | Recommend, P2 | |
| OPS-F2 | With 178 part 2: whoever pushes second rebases; one batch at a time, CI green between; recount `EXPECTED_BROWSER_TESTS` on conflict; re-run the DOM runner after a `portal.js` rebase | Both edit `portal.js` and the count line | A cancelled CI, a wrong count merged silently | Recommend, P2 | |
| OPS-F3 | Run the eight post-deploy checks above on dev, in that order, saying site, stack and tag for each | A green deploy of an old tag looks the same as a landing | Old code on a pay screen | Recommend, P1 for the release to main | |
| OPS-F4 | Before the dev push, read and write down the tag in `.image.dev.env`, and see it listed in the package | Rollback is a tag pull | A rollback that cannot be pulled | Recommend, P2 | |
| OPS-F5 | No push to `main` and no night window into 30 Dec to 2 Jan; no cherry-pick; 180 goes with B or alone after B per OPS-S1 | Month-end and shared nginx | Production blip in pay week | Recommend, P2 | |

### Not checked

Any real run on dev (none done). `get_build_version` and whether `?v=` changes without a `bench build`. The previous tag in the package. The diff of `e33b3f6dc`. A trial merge of 180 with 178 part 2. Build Image duration. The 097b1 DOM-test hang under load (not repeated in three runs, `04`). Real tenant data in the browser.

### Subtract pass

Removed from this section: a `REHEARSAL.md` dry run (no schema; belongs to Release A), a 1280 px check, a feature flag, a new alert or dashboard, a manual `gh workflow run` (the automatic deploy needs nothing from `dev`'s workflow file as 180 changes none). Kept: the content count, the `?v=` read, the pin-file and container check, the rebase rule with 178.

I left nothing behind: no container, file in a bench or setting. The only change is this section.
