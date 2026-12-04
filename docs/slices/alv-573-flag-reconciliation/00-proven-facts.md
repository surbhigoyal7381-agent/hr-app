# ALV-573 — what is PROVEN, before any analysis

Written 4 Dec 2026 from production reads on `dtc.alvoraa.co` and from source in this
checkout (branch `dev`). Every line below is **proven** unless marked otherwise.
Do not re-derive these. Do not contradict them without reading the same source.

## The fault, in one sentence

A punch can carry Frappe's "already handled" flag (`skip_auto_attendance = 1`) while
being linked to **no** Attendance record. Frappe's own marking job then skips it for
ever, so the stored Attendance row is wrong — but our pay engine and the portal day card
**do** count it, because they deliberately ignore the flag. The two sides disagree and
nothing detects it.

## The two readers — proven, source read 4 Dec 2026

| Reader | File | Reads the flag? |
|---|---|---|
| Frappe HR auto-attendance | `hrms/hrms/hr/doctype/shift_type/shift_type.py:252-259` — `get_employee_checkins()` filters `skip_auto_attendance: 0`, `attendance: is not set`, `offshift: 0` | **Yes** — a flagged punch is invisible for ever |
| Our day/pay reader | `alvoraa_portal/alvoraa_portal/held_day.py:289-312` — `_day_logs()`; its docstring says `skip_auto_attendance` and `offshift` "are not read, so a real punch Frappe flagged no longer drops out of the day" (the ALV-355 fix) | **No** |
| Our pay engine | `alvoraa_portal/alvoraa_portal/payroll_rules_apply.py:499-520` — `_punches()`; same rule, same reason (`:469`, `:521`) | **No** |

That divergence is deliberate on our side and was the right call for ALV-355. The defect
is that **nothing reconciles the two**, so a day can sit wrong indefinitely.

## Three things write the flag — all three proven in source

1. **`hrms/.../employee_checkin.py:461-467` `handle_attendance_exception`** — on a
   `frappe.ValidationError` while creating Attendance it does
   `frappe.db.rollback(save_point="attendance_creation")`, then
   `skip_attendance_in_checkins(log_names)` → flag = 1, **no link**, plus a Comment
   naming the reason. Called from `mark_attendance_and_link_log` (`:281`).
2. **Same file, `:249-251`** — `attendance_status == "Skip"` → flag = 1, no link, **no
   Comment**.
3. **Ours: `alvoraa_portal/alvoraa_portal/punch_dedupe.py:77-90` `skip_repeat_scan`**,
   hooked `before_insert` (ALV-337). A repeat scan inside
   `payroll_rules.DUPLICATE_PUNCH_MINUTES` (= 2, `payroll_rules.py:136`) is flagged, never
   deleted, **no Comment**. This is by design and must not be changed — the module's
   docstring explains why the row is kept as evidence.

**Correction, 4 Dec 2026** (found by the engineer, verified by grep): the list above is
incomplete. The flag is ALSO set by `field_app_access.py:108` (a machine date out of
range), by `punch_fix.py:1285` and `:1499` (an HR set-aside), by
`alv291_attendance_fix.py:1205`, and by `punch_dedupe`'s manual flag/unflag helpers
(`:253`, `:273`). So "flagged with no Comment" is **not** one cause, and nothing should be
built on the assumption that it is.

**Also proven, 4 Dec 2026:** a wrongly stored row is not cosmetic. The pay engine reads
`attendance.status` into `marked_absent` / `marked_on_leave`
(`payroll_rules_apply.py:646-647`), so a day stored Absent that really had punches feeds
the engine as Absent.

Frappe's Comment is the only discriminator for mechanism (1) specifically. Our own
`alvoraa_portal/alvoraa_portal/alv291_attendance_fix.py:355-381` `_free_punches` already
uses exactly that test — reuse it, do not invent a second one.

## The production numbers — proven, read 4 Dec 2026, dtc.alvoraa.co

After today's data repair (600 days re-linked), punches since 2026-10-31 with
flag = 1 and no link: **2,611**.

| Source | Punches | Distinct employee-days | Reading correctly today? |
|---|---|---|---|
| Frappe's handler (has the Comment) | 1,265 | **9** | Yes — all nine already read Present with sensible hours |
| Flag set at insert (no Comment) — chiefly `punch_dedupe` plus the `dtc-pitampura-register-2026-11` upload | 1,346 | not counted | mostly by design |

Owners of the uncommented ones: `biometric.sync@dtc.alvoraa.co` 1,326 across six devices,
`Administrator` 144 (the two register/recovery uploads), 7 others.

Every Comment reason read says the same thing: *"Attendance for employee X is already
marked for an overlapping shift…"* — thrown by
`hrms/hrms/hr/doctype/attendance/attendance.py:146-158`
`validate_overlapping_shift_attendance`.

**Zero** DTC employees hold more than one active Shift Assignment overlapping in
November (checked `tabShift Assignment`, docstatus 1, status Active). So that message is
**not** caused by double assignment. It is caused by one day's punches carrying two
different shift tags: 282 of the 1,265 punches are tagged `PPR - 10:30 AM - 08:30 PM`
while the day's Attendance is tagged `DELHI - 10:30 AM - 8:30 PM`. That is the duplicated
punch feed already being taken to DTC HR (Deepak khari, HR-EMP-00472) — a **data/device**
question, not an application defect.

## What today's repair did, and why it is not the fix

600 employee-days, 4,776.4 hours, repaired as **data only**, via the sanctioned path:
`punch_fix.day_state` → `punch_fix.day_row(for_update=True)` → `punch_fix.outcome(row)` →
`punch_fix._write_day` → re-link the punches → `held_day.refresh_draft_slip`.
No slip repriced. **A future rebuild can undo every one of them**, because the flag is
still set and the two readers still disagree.

## Held is not a pay cut — the user's rule, 4 Dec 2026

**Every company fixes its held days before paying salaries.** Held is a review state that
HR clears during the normal payroll run; it is not money taken from an employee.

So a fix that newly holds days is **acceptable**, and a day with an odd punch count
*should* be held — that is the ALV-392 rule working as intended. Of the days the engine
reads differently, 63 would move Present → Held.

Two things still follow:

- **Count and report movements in both directions before any write.** HR needs to know how
  many days land in their queue for that month. This is a workload and communication
  question, not a pay-safety one.
- **Never suppress or defer the Held flip.** Hiding it would hide a real missing punch,
  which is the opposite of what the rule exists for.

The Held rule is in `punch_fix.outcome` (`punch_fix.py:404-416`): an odd punch count plus
the company's switch (DTC's is **ON**) forces Held.

## Related, already known — do not re-investigate

- **ALV-494** — a cancelled day will not rebuild until the "already marked" skip is cleared.
- **ALV-571** — a punch stored outside the shift window keeps no `shift_start`, and
  widening the window later never re-stamps it. Separate fault, separate ticket.
- **ALV-570** — the day card's "Missing scan" pill counts linked punches while the scan
  list counts punches by shift day. Same root disagreement, UI side.
- **ALV-402** — a punch belongs to the day its shift started; a punch with no shift keeps
  its calendar date. Re-stamping a shift therefore **moves a punch between days** and
  changes the next day's odd/even parity. Always re-judge the following day.
- `process_attendance_after` on every DTC Shift Type is **2026-10-31**; nothing before
  that date is ever reprocessed.

## Constraints on the proposal

- CLAUDE.md §4: Frappe-first, no raw SQL where an ORM call exists, no new DocType unless
  nothing existing fits, and **never over-engineer** — smallest thing that fully meets the
  requirement.
- No feature flags, no compatibility shims.
- Nothing may run against production, dev or `main` in this analysis. **No code.**
- The repair path already exists and is tested (`punch_fix`). Prefer reusing it over
  writing a second one.
