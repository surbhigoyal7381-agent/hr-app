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
keeps its name, its signature and its behaviour — the fifteen tests that pin it were not
touched. New `_overtime_windows()` and `_overtime_on()`. `_employee_flags()` lets a dated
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
| **Security** | — | Neutral. Same roles as the green grant. The doctype and column names in the SQL are literals in the module; dates and employee are bound parameters |
| **Reliability** | Silent wrong answer on any reprocess | **Improves.** The three-way answer means a tenant with no rows is untouched |
| **Scalability** | — | Neutral. One row per decision, not per day. A standing row per person is one row per person |
| **Maintainability** | One dated-window loader | **Mixed, net better.** A second table that looks like the first — but they now share one loader and one resolver instead of a copy |
| **Data integrity** | A reprocess read today's tick | **Improves. This is the whole point** |
| **Compliance / privacy** | — | Neutral. No new personal data: who earns overtime, which HR already holds as a tick |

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
