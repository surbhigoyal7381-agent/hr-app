# Slice 100 — Attendance report: export, held filter, branch group-by

## What Surbhi asked, verbatim

**8 Dec 2026, first message:**
> Add a possibility to export report as per the currently applied filters and
> group by from Attendance page into an excel or csv format.

**8 Dec 2026, second message:**
> Also add a filter of held days of employees in the Attendance report. as well
> as a group by and filter of branch, should be available to the HR manager and
> system manager.

## The screen this is about

The **Attendance Record** panel, `att-record`, in its team view — the sub-heading
on screen reads "Whole team · days that need a look".

- Nav item: `templates/includes/ess/frame.html:33`
- Opened by `acOpen()`; the team view is `trOpen()` / `trBar()` in
  `public/js/ess/portal.js`, around 17546-17740.

## What is already there — PROVEN, read 8 Dec 2026

**Correction (8 Dec 2026).** The line numbers first written here came from the
SHARED CHECKOUT `/Users/mac/hr-app` at `9ab39cee`, which is ~70 commits behind
dev — not from dev at `c78d8117` as this file originally claimed. On
`origin/dev` the same block sits about 310 lines lower (`trState` is at 17856,
not 17546). The code itself is unchanged between the two: the UX agent diffed
`team_days` and the `trState`-to-`hdlLoad` block against `origin/dev` and found
no difference. **Cite function names, not line numbers.**

`trState` (portal.js:17546) is the single place the applied view lives:

```js
var trState = {
  from, to, employee, only, depth, department, branch, group, start, size,
  data, open
};
```

- **Branch FILTER already exists** (portal.js ~17672). It is drawn only when
  `branches.length > 1` — "One department is not a filter, it is a control that
  does nothing."
- **Group by exists but offers only Person and Date** (portal.js ~17678).
  There is **no branch group-by**.
- **A Held chip already exists** (portal.js:17719-17725, slice 086). It is drawn
  only when `hd.hold_on && !hd.nobody && (hd.total || trState.only === "held")`,
  and selecting it routes to `hdlLoad()`, a separate held view, not the normal
  row list.
- `depth` ("direct" / "all") is hidden for HR because the server returns
  `d.everybody`.
- Paging is in `trState`: `start`, `size: 50`.
- `TR_FLAGS` (portal.js:17553) is the row vocabulary, worst first: no_clock_out,
  absent_not_counted, absent_short, absent, short, ok.

**NOT CHECKED:** whether an HR Manager or System Manager sees the Held chip
today. It depends on what the server returns for `hdl.data` for a non-manager
HR caller. Establish this before designing — her second message implies they do
not, but that is her impression, not a verified fact.

## The rule this screen is built on

portal.js:17540-17545, verbatim in the source:

> THE SERVER DECIDES WHO MAY BE SEEN AND ACTED ON. `can_raise` comes back per
> row, because acting stops at the direct reports while the whole line may be
> viewed - so the button is simply absent where it would refuse. This screen
> never works the reporting line out for itself.

Any export endpoint must obey the same rule and must not widen what a caller
can see.

## Binding context

- **Frappe-first.** Check what Frappe/ERPNext already gives for exports before
  building anything. Apply `.claude/context/no-over-engineering.md`.
- **Every export must be logged** — counsel's rule
  (`legal-joiner-form-rules-2026-10`, `counsel-answers-nov24`). Attendance is
  personal data.
- **An exported file leaves our controls entirely.** The security agent must say
  plainly what that means under DPDP and what we tell the customer.
- **Branch scoping fails closed.** A location-scoped HR person is restricted by
  `permitted_branches`; an employee with an empty branch is outside their scope.
  Neither the export nor a new branch group-by may become a way around that.
- **Held is not a pay cut** (`held-is-not-a-pay-cut`), and the hold feature is
  switched on per company (`held-odd-punch-requirement-alv392`).

## Open questions for the brief gate — do not assume

1. Excel or CSV or both? She said "excel or csv".
2. The whole filtered set, or only the page on screen (50 rows)?
3. Does Group by change the SHAPE of the file (grouped sections) or only the
   sort order?
4. The held filter: is the ask to make the EXISTING chip reach HR Manager and
   System Manager, or a different filter? Her wording suggests the former.
5. "Available to the HR manager and system manager" — does that apply to all
   three asks (export, held filter, branch group-by) or only the branch ones?
6. Does the branch group-by replace Person/Date, or join them?

## Status

Not in any priority review — `docs/product/priorities/` does not exist on dev.
