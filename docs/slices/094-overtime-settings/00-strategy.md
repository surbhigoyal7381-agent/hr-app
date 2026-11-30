---
slice: 094-overtime-settings
artifact: 00-strategy (CLAUDE.md section 2, steps 1-2)
author: coordinator session
date: 2026-11-29
status: REVISED after Surbhi's answers of 29 Nov. Awaiting approval. No code written.
base: read from origin/dev (fetched 29 Nov 2026). The shared checkout /Users/mac/hr-app
      is 373 commits behind and diverged; nothing here was read from it.
---

# 094 Overtime settings: make 091's fixed rules configurable

Slice 091 (`091-dtc-overtime-bands`) is built and on **dev and main**. This slice adds
settings to it. It does not rebuild it.

## 1. What exists today (proven - read on origin/dev this session)

| Thing | Where |
|---|---|
| `OVERTIME_AFTER_SHIFT_MINUTES = 60` | `payroll_rules.py:115` - nothing counts before shift end + 60 min |
| `overtime_quarters_for(last_out, shift_end, bands, next_band_percent)` | `payroll_rules.py:454` |
| Band row = `last_punch_at` (Time), `next_day` (Check), `total_quarters` (Int) | `Alvoraa Overtime Band` |
| `overtime_bands` table + `overtime_next_band_percent` | `Alvoraa Payroll Rule Set` |
| `overtime_earning = overtime_quarters / 4 * daily_rate`, added to gross | `payroll_month.py:252,281` |
| Report columns, both reports | already present |

Band edges are **minutes from the shift day's midnight** - absolute clock times. The
largest band reached wins. The rule set already refuses a table where a later band pays
less. A **typed** leaving time (HR-entered) pays neither green nor overtime. Contract
staff return before both blocks. **Greens and overtime both accrue: today they STACK.**

**Overtime has no per-person gate at all.** The only gate is `earns_marks` on the
category. The night green, by contrast, has `green_eligibility_field` and
`night_green_for_everyone`.

**Nobody is paid overtime anywhere today.** All six production sites have the rule set
disabled, and DTC's rule set holds zero bands with `overtime_next_band_percent` empty.
That is why the decisions below carry no money risk on the day they ship.

## 2. Surbhi's decisions - 29 Nov 2026

| | Decision | Effect |
|---|---|---|
| Eligibility | **Blank = NOT eligible** | nobody earns overtime until HR ticks them. Safe: nobody earns it today |
| Green rule | **Default Stack. DTC sets Replace** | main's behaviour is the default; Replace is a per-company choice |
| Replace scope | **Night green only.** The morning green is untouched | they are different ends of the day |
| "Whichever is larger" | **Dropped** | not built until somebody asks |
| Payout | **Quarters only.** Fixed amount dropped | |

**Dropping "larger" removes the only ugly change in the plan.** Comparing a green with
overtime needs the grade rate and the daily rate inside `judge`, which holds neither.
Replace needs no money at all - it just drops the night green when a band applies.

## 3. The three changes

### C1 - Overtime eligibility per employee
Add `overtime_eligibility_field` (Data) to the rule set, naming a field on Employee -
**exactly the existing `green_eligibility_field` pattern**, resolved in
`payroll_rules_apply.py` beside the green flags and passed into `judge` as
`overtime_eligible`. Gate the overtime block on it.

**Blank = not eligible** (Surbhi, 29 Nov). Say so in the field description, and in the
day's `reasons` when a band was reached but the person is not marked eligible - otherwise
HR will read the missing money as a bug.

### C2 - Green-vs-overtime rule
Add `overtime_green_rule` (Select) to the rule set: **Stack** (default) / **Replace night
green**. When Replace is set and `overtime_quarters > 0`, the night green is not awarded.
The morning green is unaffected. One line in the reasons says why the green is absent.

No rates enter `judge`. No change to `payroll_month`'s arithmetic.

### C3 - Thresholds by hours past shift end or % of shift
This is the one from your handwritten note: slabs set by **fixed hours** or by
**percent of shift hours**, not only by the clock.

Add `overtime_band_basis` (Select) to the rule set: **Clock time** (default, what is
live) / **Hours after shift end** / **Percent of shift**. Add `after_shift_minutes` (Int)
and `percent_of_shift` (Float) to the band row. `overtime_quarters_for` converts the
chosen basis into an effective edge **per employee**, from that person's own shift end
and shift length.

Why it matters, in one line: a band pinned to 11 pm pays the same quarter to someone who
stayed 2.5 hours and someone who stayed 4 hours, because their shifts end at different
times. The other two bases pay the same money for the same extra effort.

**Main risk:** the "a later band must not pay less" save guard and the
`next_band_percent` arithmetic both assume one fixed set of edges. Under the new bases
the edges differ per shift, so both must be computed per employee at judge time, and the
save guard can only check the *order* of the rows, not the clock times. Say so on the
form.

## 4. Non-functional assessment

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **neutral** | per-employee edge conversion is arithmetic inside a loop that already runs per day; no new query |
| Security | **neutral** | no new endpoint; the rule set is already System Manager only |
| Reliability | **degrades slightly** | three new settings, each with a wrong-default failure mode. Mitigated by defaults that reproduce today's behaviour, plus a test proving an unconfigured tenant is byte-identical. The eligibility default is the exception and is deliberate - see below |
| Scalability | **neutral** | no new documents, no new rows per day |
| Maintainability | **degrades** | `overtime_quarters_for` gains a basis mode. Smaller than the first draft, because "larger" and the fixed amount are gone |
| Data integrity | **neutral** | nothing stored twice; the money is still derived at month level |
| Compliance / privacy | **neutral** | no new personal data. Counsel's position on band schemes is recorded in 091 and overruled by Surbhi; not re-opened |

**The one default that changes behaviour:** blank eligibility = not eligible. On a tenant
that was paying overtime, this would stop it. No tenant is. The test must assert this
explicitly so the choice is visible, not accidental.

## 5. What I am NOT proposing

No statutory floor, no hours cap, no consent gate (decided out in 091). No change to
`day_credit`. No use of Frappe's Overtime Slip. No "whichever is larger". No fixed-amount
payout. No new DocType - fields on the two that exist. No change to the two reports: they
already carry overtime quarters and overtime pay.

## 6. Still to confirm

1. **C3 - build all three bases, or only the two new ones you asked for?** Your note
   asked for fixed hours and percent of shift. I am keeping Clock time as well, because
   it is what is live on main and removing it would change DTC's bands. Say if you want
   it gone.
2. Nothing else. Everything in section 2 is recorded as decided.
