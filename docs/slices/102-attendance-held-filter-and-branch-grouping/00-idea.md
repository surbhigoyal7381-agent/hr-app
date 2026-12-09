---
slice: 102-attendance-held-filter-and-branch-grouping
status: not started
created: 2026-12-09
---

# 102 · Held-days filter and branch grouping on the Attendance report

## The idea, in Surbhi's words

Said on 8 Dec 2026, in the same breath as the export request that became slice 101:

> "Also add a filter of held days of employees in the Attendance report. as well as a
> group by and filter of branch, should be available to the HR manager and system manager."

## Why this is its own slice

At the brief gate for slice 101 (then numbered 100) Surbhi chose to ship the export
first and defer this. The decision is recorded in
`docs/slices/101-attendance-report-export/00-decisions.md`, decision 1.

That deferral pointed at "slice 101". On 9 Dec the export slice was itself renumbered
to 101, because 100 was already taken by `100-employee-documents-and-visibility`. The
deferred work was then pointing at the very slice that deferred it. Surbhi's instruction
on 9 Dec: open this as **102**, and drop "and-filters" from the export folder's name,
because no new filter shipped there.

## What is in scope — to be confirmed at this slice's own brief gate

Three things, two of which do not exist today:

1. **A held-days filter for HR.** Proven on 9 Dec: the Held chip exists but is the
   manager's own — it routes to `hdlLoad()`, a manager's action list, and needs a linked
   Employee with direct reports, so central HR almost never sees it. The export refuses
   `only=held`. Today HR's only route to held days is to download a whole month and
   filter the Status column in a spreadsheet, which puts more personal data in a file
   than the need requires. That cost is the main argument for this slice.
2. **Branch as a Group by.** Proven on 9 Dec: Group by offers only Person and Date
   (`portal.js`, the `trBar` group control). Branch is not an option.
3. **A branch filter.** This one **already exists** — `trBar` draws it where more than
   one branch is in scope. Check before building anything: the likely answer is that
   nothing is needed here, and saying so is the cheapest outcome.

## What is already known, so nobody re-derives it

- The export built in slice 101 honours whatever filters and Group by the screen has
  applied. So if a held filter and a branch Group by are added here, **the export
  follows them for free** — provided the export's chip allow-list is extended, which is
  the one place it would refuse an unknown filter value by design.
- `only=held` is currently refused by the export on purpose. That refusal is tested.
  Whoever builds this must decide deliberately whether to lift it, not trip over it.
- Branch scoping **fails closed**: an employee with an empty branch is outside scope.
  Grouping by branch will therefore need an honest answer for people with no branch,
  rather than a silent omission.
- Slice 101's own release gates G-R1, G-R2, G-R9 and G-R10 are unanswered and need DTC
  data. Some of them bear on this slice too.

## Next step

`/slice-start` — this file is the idea, not a brief. Every gate is Surbhi's.
