---
slice: alv-573-flag-reconciliation
artifact: 08-release-runbook
author: main session
date: 2026-12-04
status: WRITTEN, NOT RUN. Nothing here has been executed on any server. Every deploy step needs Surbhi's own word.
---

# ALV-573 release runbook — the flag-drift detector

Plain steps for Surbhi or the operator. Each step says what to read back. A step is not
done until the read-back is written down.

**What is being released:** a **read-only** check. It finds days whose stored attendance
disagrees with what the punches say, reports them, and **writes nothing**. Repairs stay
on the existing punch-fix path, one day at a time, with a person deciding each one.

**Not checked when this was written:** the server, free disk, the job queue length, the
image tag names in the package, and the detector's own measured run time. Read each one
on the day.

---

## 0 · THE NO-REBUILD RULE — read this before anything else

**Surbhi's instruction, 4 Dec 2026: this rule lives in the release notes.**

On 4 December 2026, **600 employee-days and 4,776 hours** were repaired by hand on
`dtc.alvoraa.co`. Those repairs are **data only**. The underlying disagreement between
Frappe's marking job and our pay engine is still there. **A rebuild can undo every one of
them, silently.**

There is **no code lock** stopping that, and there will not be one: a lock would be a
feature flag, which CLAUDE.md §4 bans. So this is a written rule, and it only works if
people follow it.

### Until a diff on a copy has been seen and accepted, nobody does any of these on DTC

| # | Do not | Why |
|---|---|---|
| 1 | Change `process_attendance_after` on any DTC Shift Type | It is `2026-10-31` on every shift. Moving it re-opens all of November for reprocessing. |
| 2 | Run **Process Auto Attendance** for a past date | It re-judges days that were repaired by hand and drops the flagged punches again. |
| 3 | Run `payroll_reprocess.apply` for any date before **22 Nov 2026** | The odd-punch hold went live on main on 22 Nov. Days before that were judged under the old rule. |

### Before any of the three is allowed

1. Run it on a **copy**, never on the live tenant.
2. Diff, before and after: `status`, `working_hours`, `alvoraa_held`, `paid_days`, and the
   salary-slip net.
3. Check the **600 repaired days are unchanged**. The list is at
   `/Users/mac/hrlocal-data/alv573/alv573-repaired-2026-12-04.csv` (572 rows) plus
   `alv573-inactive-two-2026-12-04.csv` (28 rows). **Read the handling rule below before
   you copy, send or open these anywhere.**
4. Re-judge the **following day** of every day that moved. A punch moving between days
   changes the next day's odd/even parity (ALV-402).
5. Count the days that move **in each direction** and show Surbhi the counts.
6. Run it a **second** time and confirm nothing changes.

### Handling rule for the repaired-days files — added 4 Dec 2026

**These are personal data. Do not treat them as working notes.**

The three files under `/Users/mac/hrlocal-data/alv573/` name **real DTC employees** and
carry their **biometric device id**, designation and branch. They were created on 4 Dec
2026 as the proof that the repair held.

An earlier version of this runbook said to save the list "somewhere that survives this
machine". **That was wrong and is withdrawn.** Done by reflex — personal cloud storage,
email to self, a chat message — it is an unassessed transfer of named employee data out
of the environment it belongs to.

**TRIMMED 4 Dec 2026, on Surbhi's instruction.** The `Name`, `Device ID` and
`Designation` columns have been removed from all three files, and the files are now mode
`600` (owner only) instead of `644`. Every row was kept — 612, 572 and 28 — and the
before/after figures that prove the repair held are untouched. What is left identifies a
person only by employee id.

Still in force:

- **Do not** copy them to personal cloud storage, email, or any chat or ticket.
- If a copy must outlive this Mac, it goes where tenant data already lives, not anywhere
  else.
- The files still need an **owner** and a **delete date**. Write both here.

Owner: ______________  Delete on: ______________

### What a held day means here

**Held is not a pay cut.** Surbhi's rule, 4 Dec 2026: *every company fixes its held days
before paying salaries.* Held parks a day in HR's queue; HR clears it in the normal
payroll run. A day with an odd punch count **should** be held — that is ALV-392 working as
designed.

So **do not** suppress, defer or soften a Held flip to make a reprocess look tidier. That
would hide a real missing punch. Report the counts, and let HR work the queue.

### Two lessons from 5 Dec 2026 — proven, not theory

**1. A `modified` stamp is not a selector.** Another session deleted 378 paper-register
punches on `dtc.alvoraa.co` and recomputed 267 November days. It then checked for overlap
with the 4 Dec hand repairs **by `modified` date** and reported zero. The real overlap was
**102 of the 600 repaired days**, because its own write had replaced the 4 Dec stamp, so
those rows stopped looking like 4 Dec repairs. Select by **Attendance record name**, from
the lists above. Never by a time window.

**2. Deleting a "duplicate" punch can delete the day's only evidence.** Of those 102 days,
89 lost under 0.25 h — correct, a true duplicate going away. But **3 days lost 16.45 h
between them**, because the deleted register punch had no machine punch anywhere near it:

| Employee | Date | Hours lost | Now reads | Why |
|---|---|---|---|---|
| HR-EMP-00477 | 2026-11-13 | 7.44 | Present 2.69 | register 10:27 deleted; earliest surviving punch 17:53 |
| HR-EMP-00358 | 2026-11-06 | 6.00 | Present 2.82 | register 08:54 deleted; earliest surviving punch 14:54 |
| HR-EMP-00453 | 2026-11-04 | 3.01 | Present 9.19 | register 22:43 deleted; last surviving punch 19:42 |

So before deleting any register punch, check for a machine punch **within a few minutes of
it**. No neighbour means it is not a duplicate, it is the record.

**WIDENED, same day: it is 40 days and 216 hours, not 3.** The other session re-ran the test
positionally across all the days it touched, and this session verified it independently on
production, read-only:

| | Verified here | Reported by the other session |
|---|---|---|
| Employee-days a deletion touched | 268 | 267 |
| Days where every deleted punch sat inside or within an hour of the surviving machine span — correct | 228 | 227 |
| **Days where a deleted punch lay OUTSIDE that span — wrong** | **40** | **40** |
| **Hours nothing else corroborates** | **216.14** | **216.32** |
| Of the 40, falling on 13 Nov | 20 | 20 |

Worst: HR-EMP-00355 16 Nov 11.47 h → stored 1.02; HR-EMP-00489 16 Nov 11.22 → 1.68;
HR-EMP-00461 13 Nov 9.96 → 1.20. All 40 still read **Present**, on an hour or two.

**THE RULE THIS BREAKS: an even punch count is not a complete day.** The deletion's
"safe to delete" test was *the machine alone already forms a complete even pair*. Proven
here: `DTCPITAMPURA` recorded **nothing at all on 12 Nov**, and on 13 Nov its first punch
is **16:21:36** — the reader came up mid-afternoon. So it logged a tidy evening in/out, the
even-pair test passed, and the register's morning arrival was deleted as surplus. The test
has to be **positional**: never delete a punch that lies outside the surviving span.

**CORRECTED AGAIN, 5 Dec 2026. The Pitampura reader was not dead for three days — it did
not exist until 13 November.** Both sessions first called this a 3-day outage. Measured on
production: the **earliest `DTCPITAMPURA` punch of all time is 2026-11-13 16:21:36**, and the
device has **zero** punches on every day from 1 to 12 November. It was commissioned
mid-afternoon on the 13th. So there was no outage to recover from; before that date the
machine simply was not there.

That makes the exposure bigger than the 40 days, and it is **currently intact — nothing was
deleted from it** (checked: 0 deleted punches fall on one of these days):

| 1-12 Nov, Durga Trading Company | |
|---|---|
| Employee-days with any punch | 4,265 |
| **Employee-days where the paper register is the ONLY record** | **293** |
| People affected | 258 |
| Hours those days carry today | **2,884.62** |
| Their statuses | 280 Present, 13 Held |
| Heaviest single day | 2 Nov, 238 of the 293 |

**So 1-12 November is untouchable.** For those 293 days the register is not a duplicate of
anything — it is the only attendance evidence that exists. Any future clean-up of that import
must exclude the whole period, not just test punch-by-punch. The 2 Nov figure of 238 looks
like a bulk muster import and has not been explained; do not clean it up on the assumption
that it is noise.

**How both mistakes were made, because it is one shape.** A `modified` window could not find
a row the searcher had itself written to. A `10-16 Nov` window could not find where an
absence began, because it started inside it. Both are a **selector that cannot see what it
is being used to rule out**. Select by record name, and ask for `min(time)` over all time
before describing an absence. (Also added to `.claude/context/verify-before-you-say-it.md`,
habit 2.)

**The one-hour offset is real but is not a pattern.** Measured across 1,541 surviving
November register punches sharing a day with a machine punch: 1,000 same-minute, 108 at
3-10 min, **2** at about 60 min. Among the 378 deleted: 103 same-minute, 196 at 3-10 min,
9 at about 60 min, 4 at about 120 min, 31 far. So it is nine cases, not an import offset to
correct for. Proving it is what turned up the 40.

**Reload, not reconstruct.** All 378 deleted rows have a Deleted Document row and a
37-column export at `~/hrlocal-data/alv-579-register-repair/`; the 40-day list is
`dtc-40-days-wrongly-stripped-2026-12-05.csv`. Nothing has been reloaded: it waits on
Surbhi.

**3. SETTLED, 5 Dec 2026: there is no one-hour import offset. The register books a wider
day.** This was first written up as a suspected clock offset on 4 of the 7 largest losers
(HR-EMP-00567 01 Nov out 22:34 vs 21:34:41; HR-EMP-00490 05 Nov in 10:20 vs 11:20:24;
HR-EMP-00469 05 Nov in 10:19 vs 11:20:04). Measured properly, it is not an offset:

- The morning cases have the register **earlier** than the machine; the evening cases have
  it **later**. An offset would push both the same way. This pushes them apart.
- The register times also sit **outside the rostered shift** (08:15 and 08:48 against a
  10:30 start; 21:40 and 22:45 against a 20:30 end) while the machine times sit close to it.

So the register was written generously around the real day. **There is nothing to subtract.**

**How the count of conflicts was got wrong first, and it is habit 2 again.** A first pass
tested `2700 <= abs(gap) <= 4500` seconds against **any** machine punch on the day and
returned 18 conflicts. On a day with several punches that manufactures an hour-shaped gap
out of a plain duplicate. Re-measured against the **nearest** punch, it is **6**, matching
the other session's independent count exactly. **Measure a disagreement to the nearest
record of the same event, never to any record on the day.**

**4. A late punch never re-holds a day.** `held_day.hold_odd_punch_day` returns early on
`if not doc.is_new()`, so the odd-count test runs only on an Attendance row's first save.
A punch arriving afterwards cannot put the day back on hold. That is how 154 DTC November
days sat odd and reading Present. Raised as **ALV-581**. The D21 detector may be the only
thing that ever sees such a day.

### THE MACHINE-WINS RULE — Surbhi's decision, 5 Dec 2026

Her words: **"go with what machine says in case of conflict."** This is the standing rule
for DTC attendance from now on.

**Its limit, and the limit is the whole of it.** A conflict needs **two records of the same
event**. Where the machine recorded nothing, the register is not in conflict with anything —
it is the only evidence there is. That is why the 293 register-only days of 1-12 November
above are untouchable, and why this rule did **not** license the 378 deletions that caused
the 40-day loss. Deleting a register punch the machine never duplicated is not applying this
rule; it is destroying the record.

**The whole measured conflict population at DTC for November is six days.** All six on the
same shift, `PPR - 10:30 AM - 08:30 PM`, rostered 10:30 to 20:30, window opening 240 min
before and closing 510 min after:

| Person | Date | Register (disputed) | Nearest machine | Gap | Stored before |
|---|---|---|---|---|---|
| HR-EMP-00478 | 6 Nov | in 08:48 | 09:52:59 | −65.0 min | Present 13.55 h |
| HR-EMP-00478 | 8 Nov | in 09:17 | 10:28:07 | −71.1 min | Present 8.73 h |
| HR-EMP-00488 | 15 Nov | in 10:17 | 11:16:36 | −59.6 min | Present 17.00 h |
| HR-EMP-00470 | 16 Nov | out 21:40 | 20:39:19 | +60.7 min | Present 12.17 h |
| HR-EMP-00472 | 16 Nov | out 22:45 | 21:59:43 | +45.3 min | Present 14.75 h, **held 1** |
| HR-EMP-00478 | 16 Nov | in 08:15 | 09:27:22 | −72.4 min | Present 13.33 h |

**Four of the six are HR-EMP-00478 alone.** That is one person's reader or routine, not a
data rule. Treat it as a question for DTC HR about him, not as a correction to apply.

**Applying the rule mechanically backfires, and this is why it was not applied.** Every
disputed punch is currently the day's stored `in_time` or `out_time`, so removing it both
shortens the day and changes the punch parity:

| | Counted punches now | After removal | Result |
|---|---|---|---|
| The five morning/evening cases | 4 | 3 | **Present → Held** |
| HR-EMP-00472, 16 Nov | 5 | 4 | **Held → Present** |

So five of the six would go to HR's queue instead of being corrected. **Surbhi's decision,
5 Dec 2026: do HR-EMP-00472's 16 November only — the one case where the rule releases a
held day — and leave the other five alone.** Verified on production against
`punch_fix.outcome` before any write: that day goes from Held 14.75 h out 22:45:00 to
Present 13.97 h out **21:58:03**, and zero submitted salary slips cover November for DTC.

**Parity must come from `_punches`, never a raw count.** A first pass here read the row
count and reported all six going Held, HR-EMP-00472 included. `collapse_duplicate_punches`
in `payroll_rules.py` folds any punch within `DUPLICATE_PUNCH_MINUTES = 2` of the previous
one, and that day carries pairs 2-4 seconds apart (08:14:01/08:14:03, 21:58:03/21:58:07).
Fold first, then count. See also `hold-count-must-come-from-punches`.

**Also note:** the surviving out time is **21:58:03**, the biometric scan, not the field
app's 21:59:43 — the fold keeps the **first** of a cluster. Which is the right answer under
this rule anyway, but do not assume the app's time survives.

**DONE, 6 Dec 2026.** On her word, `EMP-CKIN-11-2026-030841` was deleted and the day
rebuilt. `HR-ATT-2026-54465` now reads:

| | Before | After |
|---|---|---|
| Status | Present | Present |
| Working hours | 14.75 | **13.97** |
| Out | 22:45:00 | **21:58:03** |
| `alvoraa_held` | **1** | **0** |
| **Greens** | **0** | **2** |
| Attendance percent | 0.0 | **100.0** |
| Counted punches | 5 (odd) | **4 (even)** |

The engine's reason went from *"Held: 5 punches, an odd number, so one is missing and there
is no way to tell when the employee left"* to *"Counted 600 of 600 minutes, 100.0%"*.

**It earned 2 green marks, and that is not a side effect to hide.** With the false punch the
day was odd and held, so it was never judged at all; a clean even day is a full 600-minute
shift and the engine pays for it. **Marks are money**, so a correction became a small pay
rise. No salary slip of any kind covers 16 Nov for this employee, so nothing downstream
needed refreshing — check that before repeating this on anyone else. The Deleted Document
row is kept, so the punch is restorable. The other five are untouched.

### REPAIR MECHANICS — lock the day BEFORE you touch a punch

**A delete-then-lock order deadlocks on a live DTC site, and MariaDB rolls back the whole
transaction.** Hit on 6 Dec 2026: error 1213, and the savepoint itself was gone
(`SAVEPOINT dry does not exist`), so nothing could be unwound by hand either. Nothing was
lost, but only because the whole transaction went.

`punch_fix.apply` takes the day lock **first** (`punch_fix.py:1498`) and only then touches
punches. Copy that order, and retry 2-3 times on `frappe.QueryDeadlockError` anyway,
because the scheduler is live. The sequence that works:

1. `row = punch_fix.day_row(emp, day, for_update=True)` — **lock first**
2. `frappe.delete_doc("Employee Checkin", name)` — keeps a Deleted Document row
3. `a = punch_fix.outcome(row)` — returns a **dict**, not a tuple
4. `punch_fix._write_day(row, (a["status"], a["hours"], a["late"], a["early"], a["in_time"], a["out_time"]))`
   — the conversion is at `punch_fix.py:1721`
5. `evaluate_attendance(att_name)` — **the only thing that recomputes `alvoraa_held`, reds,
   greens and the percent.** `_write_day` does not touch them.

**Three traps in those five lines.** `outcome()` returns a dict. `_punches()` returns
`(first, last, count, break_gaps, typed_in, typed_out)`, so `[0]` is the first punch, not a
list of times. And **`alvoraa_held` is not `status = "Held"`** — `held_day._held_row` finds
rows by status, so it cannot see a row reading Present with `alvoraa_held = 1`, which is
exactly what this day was. Use `held_day._write_release` only on the `was_held` branch
(`punch_fix.py:1723`); otherwise `_write_day` plus `evaluate_attendance`.

**Always dry-run in a savepoint and roll back first**, asserting the expected status, hours,
out time, held flag and counted punch total. That dry run is what caught the lock-order bug
with nothing at stake.

### Who this rule is for

Anyone with System Manager on a DTC site, and anyone running a repair script. It is not
enforced by software. If somebody runs one of the three steps above without the diff,
the 600 repaired days may be lost and **nothing will say so**.

---

## 1 · Before the push

1. Window: **00:30 to 05:30 IST** only, on Surbhi's word. Stop at 05:30 whatever is left.
2. **Disk and queue gate:** read free disk on the server and the length of the job queue.
   Stop if disk is low or the queue is not near empty. A permission clean-up of 1,780
   deletes once filled DTC's queue and stopped a `bench migrate`.
3. **Rollback tags — OPS-8 CLOSED 4 Dec 2026.** The `gh` CLI token is invalid (HTTP 401),
   so the package cannot be listed. Reading the **running containers** answers it anyway:
   a tag that is being pulled and run exists in the registry by definition.

   `docker inspect <container> --format '{{.Config.Image}}'` on the server gives:

   | Stack | Container | Image running |
   |---|---|---|
   | dev | `devstack-backend-1` | `alvoraa-app:dev-4fa6106` |
   | production | `compose-backend-1` | `alvoraa-app:prod-d2ebb83` (since 2 Dec 2026) |

   So the dev rollback target is **`dev-4fa6106`** and the production rollback target is
   **`prod-d2ebb83`**. Re-read both on the day — a later release moves them.

   Also recorded, because it was assumed wrong earlier in this slice: dev and production
   are **separate Compose stacks on the same host**, not one shared backend. `compose-*`
   is production (`dtc`, `grace`, `aahr`, `alvoraa.co`, `demo`); `devstack-*` is dev.
   Production's Deploy has a real approval gate; plan for it.
3a. Before main: the migrate and the timing have been run on a copy of DTC (DevOps §5.3).
4. CI is green on `dev`, and nobody else's push is running — a new push cancels the one
   already running.
5. Confirm the morning check's own job is not mid-run (`30 6 * * *`, long queue, 900 s).

## 2 · What goes live

- One new rule inside the existing **06:30 morning check**
  (`data_review.enqueue_morning_checks`). No new job, queue, worker, DocType, screen or
  report. **It does need `bench migrate`** (corrected 4 Dec, DevOps §5): one word, `Flag drift`,
  was added to the `item_type` options of Alvoraa Data Review Item. **Never deploy this image
  with `run_migrations=false`.** Without the migrate the new step fails every morning and
  "last checked" stops moving for every rule.
- One card on the existing Data to review screen, drawn by one new branch in `portal.js`.
  The browser gets it only if `assets.json` in the sites volume moves (see DevOps §5.2).
- The same check is callable by hand for one company and a date range, via
  `bench execute`.
- It reads from **2026-10-31 onward only**. Nothing earlier is ever reprocessed anyway.

## 3 · After the push

1. Run the check **by hand** for DTC first, for a short range, and read the output. Do
   this before trusting the 06:30 run.
2. Confirm it wrote nothing: no Attendance row changed, no punch re-linked, no slip
   touched.
3. Next morning, open **Data Review** and read the new findings. Then the morning after
   that too.
4. Confirm the HR email went out. **Production email may be muted** — check it is on
   before relying on the email as the alarm.
5. Name the one person who does steps 3 and 4. An alarm nobody reads is not an alarm:
   every `security.log` on production is 0 bytes (ALV-391), which is what that looks like.

## 4 · Rollback

**Corrected twice on 4 Dec.** The detector writes no attendance, but it does leave one
Data Review row per company (rule `D21`). On old code that row is a **phantom count**: it
raises HR's badge and the open-count but draws no card at all, so HR sees a number they
cannot open. (An earlier version of this line said "a Leavers card" — wrong; the reviewer
traced the loop. The rollback steps below are unchanged.)

1. Redeploy the previous image tag with `run_migrations=false`.
2. Set every `D21` Data Review Item to `Cleared` (reversible; do not delete). Old code only
   shows `Open` rows.
3. Read the Data to review screen on each tenant and say what you saw.

No backup restore is needed: no data patch ran.

## 4a · The morning finding can clear without a fix

The morning check reads only the last 35 days. From about **4 Jan 2027** the 31 Oct days
fall out of it, so the card's counts drop although those days are still wrong. Until the
days are fixed, an administrator runs `preview` over the whole range once a month.
Also: the card holds counts only, so HR cannot find the days from it; Surbhi decides who
hands HR the list (DevOps OPS-12).

## 5 · Read-through checklist for Surbhi

- [ ] The no-rebuild rule in section 0 has been read by whoever holds System Manager on DTC.
- [ ] The repaired-days files have an owner and a delete date, per the handling rule in section 0.
- [ ] A person is named for the Data Review read-backs in section 3.
- [ ] Production email is confirmed on, or the alarm is understood to be screen-only.
- [ ] The three forbidden actions in section 0 are understood to be forbidden **until**
      the six-step diff has been run on a copy.

## 5a · Grace will see permanent noise until m5 is fixed — found 4 Dec 2026

**Proven by a production read-only run, 4 Dec 2026.** A day whose status came from an
Attendance Request is always reported as drift and **can never clear**, because the
request set the status and the punches will never agree with it.

| Site | Candidate days | From an Attendance Request |
|---|---|---|
| `dtc.alvoraa.co` | 1,424 | **0** |
| `grace.alvoraa.co` | 149 | **14** |
| `aahr.alvoraa.co` | 8 | 0 |
| `alvoraa.co` | 0 | 0 |

So DTC is safe but **Grace would carry 14 findings that never go away**. An alarm that
never clears is an alarm people stop reading. Fix m5 — skip a row linked to an
Attendance Request, or report it in its own bucket — **before this is switched on for
Grace.** Grace's 66 Half Day candidate days have not been judged either.

## 6 · Still open, deliberately not in this release

- **ALV-575** — whether an employee is told when their day becomes Held. Revisit once the
  detector has run for a month.
- **ALV-576** — a punch that vanished from the database on 7 Nov (Rama Pandey, 2.76 h).
  Nobody has counted whether others went the same way in the 30 Nov rebuild.
- **ALV-571** — a punch stored outside the shift window keeps no shift, and widening the
  window later never re-stamps it.
- **ALV-570** — the day card's "Missing scan" pill and its scan list count different
  things.
- A suggestion, not yet decided: before any future bulk rebuild, diff the hours before
  and after and report every day that **lost** time. That would have caught ALV-576 on
  the day.
