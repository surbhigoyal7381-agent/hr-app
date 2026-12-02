# ALV-516 — overtime eligibility is read as of the month being judged

**Her decision, 2 December 2026.** Slice 094 shipped overtime eligibility as a tick on
the Employee record, read as it stands right now. So re-running October in December paid
October on the strength of a tick somebody set in November. She ruled that eligibility
must be read **as of the month being judged**, and approved option B below.

Follow-up to ALV-499. 094 is already live on `main` (`05d63f0d`, 30 Nov 2026) with the
wrong read. Built on branch `slice-ot-dated-eligibility` off `origin/dev` `f52e63cc`.

---

## What changed

**One new table.** `Alvoraa Overtime Eligibility` — employee, from, to, earns overtime
yes/no, why. A dated row per person, exactly the shape `Alvoraa Green Eligibility`
already uses, which in turn is Frappe HR's own shape for anything that changes over time
(Shift Assignment, Salary Structure Assignment). Overlaps are allowed and **the latest
start date wins**, so narrowing somebody is one new row, not three edits.

**Written by HR Manager** (her call). System Manager too, and HR User may read. The
overtime *ladder* stays System Manager only, per the 26 November rule — HR decides who is
eligible, not what a quarter is worth.

**Three answers, not two.** This is the part that matters:

| What the engine finds | What it does |
|---|---|
| A row covering this day saying **Yes** | Earns overtime |
| A row covering this day saying **No** | Earns none |
| **No row at all** | Falls back to the Employee tick, exactly as 094 shipped |

"Nobody has said" and "somebody said no" have to stay different. If a missing row meant
no, every tenant would lose everybody's overtime the day this landed.

**Code.** `payroll_rules_apply.py`: the green loader was generalised into
`_dated_windows()` and the resolver into `_latest_window_value()`, so the two tables share
one query shape and one latest-start-wins rule instead of a second copy. `_green_on()`
keeps its name, its signature and its behaviour — the 17 tests that pin it were not
touched (7 + 10, both batches). New `_overtime_windows()` and `_overtime_on()`. `_employee_flags()` lets a dated
row beat the tick.

Both registrations done: the brand row in `en.csv` and the tenant-side entry in
`subscription.py`. `scripts/check_app_integrity.py` — 1,086 checks, OK.

---

## What was rejected, and why

**Adding an overtime column to the existing green grant table.** Cheaper on the cost
ladder, and wrong. The green record is named after the employee *and* its start date, so
an overtime window with different dates needs a second row — and that row must fill in
`eligibility`, which is required and defaults to "None". Because the latest start wins,
saving an overtime row would **silently cancel that person's green marks**. Making
`eligibility` optional would fix it, at the price of a behaviour change on a live money
path with real DTC rows on it. Not worth saving a table.

**Reading the Employee field's history from `tabVersion`.** No new table at all, and
unusable: history only exists from the moment the field is created, a value nobody ever
edited has no row, and anything written by a patch or `db_set` writes none either.
History is not evidence you can pay people on.

---

## The honest limit

Where no dated row covers a day, the Employee tick is still all there is. Code cannot
invent history for a field nobody has created yet.

**This is why the timing is the point.** DTC's overtime table is empty today and nobody
is marked eligible anywhere. If this table is in place before DTC enter their settings,
no month is ever judged on the wrong value — the gap never opens. Landing it after they
start means every month between now and then is wrong and has to be repaired by hand.

---

## The seven dimensions, against the code actually written

| | Before | After |
|---|---|---|
| **Performance** | — | **One extra query per `prepare()`**, the same shape as the green loader beside it: whole table for a batch, narrowed to one employee for the home page. At most one row per employee. Nothing per-day |
| **Security** | — | **Was not neutral in the first draft, and is now better than what it replaces.** The Employee tick was guarded at permlevel 2, so HR could not tick their own record; the row was guarded by neither. Three guards added after review: nobody grants themselves, one decision per start date, and no writing another company's staff. Reads are scoped by company through both hooks |
| **Reliability** | Silent wrong answer on any reprocess | **Improves.** The three-way answer means a tenant with no rows is untouched |
| **Scalability** | — | Neutral. One row per decision, not per day. A standing row per person is one row per person |
| **Maintainability** | One dated-window loader | **Mixed, net better.** A second table that looks like the first — but they now share one loader and one resolver instead of a copy |
| **Data integrity** | A reprocess read today's tick | **Improves. This is the whole point** |
| **Compliance / privacy** | — | **Not neutral, and the first draft of this table said it was.** This is a new per-employee store of a pay decision plus a free-text `reason` HR types, with no retention rule and no purge. `track_changes` is on, so a grievance can see before and after. See the open decision below |

---

## Tests

22, in `test_overtime_dated_eligibility_alv516.py`:

* **11 pure** (no site) — the three-way answer, boundaries, open-ended rows,
  latest-start-wins **in both directions**, one person's rows never read for another,
  and an unexpected value from Data Import treated as not eligible.
* **7 on a real site** — the tick still deciding when no row exists (094 unchanged),
  a Yes row beating a blank tick, a No row beating a set tick, a row outside the day
  leaving the tick in charge, and **the reprocess case this was built for**: eligible
  last month, switched off this month, last month still pays.
* **2 on the record** — end before start refused, one decision per start date.
* **3 end to end** — real punches on a real shift, judged. Blank tick and no row earns
  nothing; a Yes row pays the quarters the ladder owes; a No row pays nothing and says so.

See `08b-alv516-test-report.md` for the run and the proof they can fail.

---

## What HR has to do

Nothing, until they want somebody to earn overtime. Then one row per person: who, from
when, Yes. **Data Import** for a shift's worth of people. There is no tool screen and no
bulk endpoint, because Data Import already is one — see the subtract pass below.

---

## The subtract pass

The green table carries two helpers: `eligibility_on()` for a single day and a
whitelisted `grant_window()` for bulk granting. I wrote both here, then **deleted
them** — about seventy lines and one public endpoint.

Neither is called by anything in the product. Checked on 2 December 2026: the only
callers of either green helper are their own tests. The engine never asks about one day
(`prepare()` loads the whole window once, because per-day is a query per employee per
day), and bulk granting is Data Import, which already exists and needs no code. Three
tests went with them.

A note is left in the controller saying why, so nobody adds them back for symmetry.

**Not touched, deliberately:** the green table's own two dead helpers. Deleting those is
a separate change to a live money path, and it is not what was approved here. Worth
doing; worth doing on its own.

---

## The review round, and what it changed

Both reviews came back **no blocker**. Between them they found three things on a money
path that the first draft had wrong, and two claims in this document that were overstated.
All of it is fixed below except the two decisions at the end, which are hers.

**My own process error first:** I launched the architect review against this worktree
while I was still editing the test file in it, and ran suites on the same bench at the
same time. Its report correctly flags "a second agent is live in this worktree" — that
was me. It also means the two flaky first-run failures it saw in untouched modules were
most likely my concurrent runs. **A clean run with nobody else on the bench has since
passed every module** (below).

### Fixed

| # | What was wrong | Fix |
|---|---|---|
| **M1** | **HR could grant themselves overtime money.** The tick this table replaces sits at permlevel 2, so `refuse_own_locked_change` already refused an HR person ticking their own record (ALV-266 R4). The new row was guarded by nothing — a fresh, unguarded route to the same money | `access.refuse_own_decision` in `validate`. No role is exempt |
| **M2** | **Two rows could share a start date, making pay undefined.** Naming runs only at insert, so editing `from_date` on a saved row leaves it under its old name and frees the new date. `_latest_window_value` breaks ties with a strict `>`, so whichever row the database returned first would win | An explicit refusal in `validate`. The record name alone was never enough |
| **M3** | **A company-scoped HR Manager could write another company's staff.** Frappe's Company User Permission does not stop this on create: the permission test runs before the links are filled, so `company` is still empty and an empty link is skipped. Proven on a test site by the security review | A `validate` guard reading the company off the **employee**, plus `permission_query_conditions` and `has_permission` so reads are scoped too |
| **M4** | The permission matrix was proven by hand and by nothing that survives | 4 tests, including one pinning her 26 November rule — HR says *who* earns overtime, never *what a quarter is worth* |
| **m1** | `eligible` defaulted to **Yes**. 094's whole rule is that blank means not eligible, because overtime is new money | Default removed. `reqd:1` now forces an explicit answer |
| **m2** | Judging one attendance record loaded **every** employee's dated rows, twice over | `employee=` passed at both hook call sites. The home banner's docstring corrected: four queries, not three |
| **m3** | The sentence HR reads still pointed only at the tick, though there are now two causes | Reworded to name both places to look. The old wording is kept as a substring, so no existing assertion had to change |
| **m6** | `_dated_windows` builds its SQL with `.format()`. Safe today, but the signature invites a future caller | A module-level `DATED_TABLES` tuple of the only two allowed pairs, and a `ValueError` for anything else |
| **m8** | HR could write the table but not find it — no sidebar link | Four lines of json |
| **m9** | The combination DTC will actually hit was untested: a Yes row on a **Replace night green** company removes a night green | Two tests, one for each direction |
| nits | `index_web_pages_for_search` on a DocType with no web view; this document said "fifteen tests" where there are 17 | Both corrected |

Two of my own fixes were themselves wrong first and caught by running the checks, not by
reading: the `access` import style failed `check_app_integrity.py`, and a refusal's
endpoint id spelt the brand "Alvoraa" where a person could read it, failing
`check_brand_spelling.py` (ALV-149).

### Found, and deliberately not built

* **A Yes row on a category that earns no marks pays nothing and explains nothing**
  (reviewer m4). Contract staff return before the overtime block, so there is no reason
  line at all. Pre-existing from 091, newly reachable by a new HR action. Worth a line;
  it is not this ticket.
* **No warning when `from_date` falls in a month already paid** (reviewer m5). Inherent
  to "as of the month judged" and correct, but silent. Her call.
* **The green table's own three gaps** — self-granting, equal start dates, no company
  scope. Identical to M1, M2 and M3, present since October. Fixing them is a change to a
  live money path and belongs in its own slice. **Deliberately left alone**, so this table
  is now stricter than the one it mirrors.
* **`scripts/check_scope_traps.py` fails** — "1 unsafe use of `permitted_employee_filters`".
  **Pre-existing, not this change:** it fails identically on a clean archive of
  `origin/dev` `f52e63cc`. Reported, not fixed.

### Two decisions for her

1. **Retention.** This is a new per-employee pay-decision record with a free-text reason
   and no purge, so rows are kept for ever. Counsel's rule relayed on 24 November is five
   years, and her decision of 25 November was that five years is a **maximum** — but that
   was said about signature and thumb-impression photos. **Does the five-year maximum
   cover pay-eligibility grants too?** It blocks nothing today; it decides whether the
   eventual retention job touches this table.
2. **The company-scope trade-off.** Where a user has no company scope at all — an HR
   person with no Company permission and no Employee record — the row filter applies **no
   restriction**, rather than hiding everything. `data_review` fails closed instead. I
   chose open because failing closed would blind such a user, and that is a live-tenant
   regression I could not test against DTC. Everyone who can read this table already holds
   an HR role. **If she would rather it failed closed, it is a one-line change** — and
   there is a test pinning the current choice so it is visible rather than implied.
