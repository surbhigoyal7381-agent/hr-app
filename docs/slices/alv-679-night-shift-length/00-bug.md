# ALV-679 — the pay engine cannot measure an overnight shift

**Status:** impact analysis and strategy. No code written. Nothing deployed.

## What is wrong

`alvoraa_portal/alvoraa_portal/payroll_rules.py:720`

```python
shift_minutes = shift_end - shift_start
if shift_minutes <= 0:
    v.held = True
    v.reasons.append(
        "Held: the shift has no length, so attendance cannot be measured as a "
        "percentage of it. Fix the shift before this day can be judged.")
    return v
```

No wrap past midnight. For `NOIDA - 8:30 PM - 7:30 AM` this is `450 - 1230 = -780`, so the
engine declares the shift has no length and holds the day. The shift is correct; the
subtraction is not.

## How it was proven (production, container `compose-backend-1`, site `dtc.alvoraa.co`)

`evaluate_attendance("HR-ATT-2026-44890")` (Updesh Guard, 1 Nov 2026) returned:

```
DayVerdict(held=True, absent=False, ..., reasons=['Held: the shift has no length, so
attendance cannot be measured as a percentage of it. Fix the shift before this day can
be judged.'])
```

Read from the engine's own verdict, not inferred from the screen.

## Why it blocks HR

`punch_fix._engine_must_agree()` (punch_fix.py:1758) refuses an approval when the engine's
verdict disagrees with what the approval would write. The approval would write Present, the
engine says Held, so HR sees:

> The pay engine would still hold this day. Decline it and ask HR to look at it in the Desk.

That guard is correct. The shift-length calculation under it is not.

## Scale on DTC (measured 13 Dec 2026)

- `NOIDA - 8:30 PM - 7:30 AM` is the **only** overnight Shift Type on the tenant.
- **29 Attendance rows** use it. All 29 Held. All 29 in November 2026.
  **All 29 belong to one person — Updesh Guard, HR-EMP-00402.**
- All 29 have a waiting Attendance Request: **HR-ARQ-26-12-00072 to HR-ARQ-26-12-00100**
  (filed 13 Dec, see ALV-670). Every one refuses on approval today.
- The shift was created 12 Dec 2026 — DTC's first night shift. So this has never worked,
  and had never been hit.

## Candidate fix

`shift_minutes = (shift_end - shift_start) % 1440`, keeping the `<= 0` guard for a
genuinely zero-length shift.

`held_day._day_logs` and `shift_window` already handle the overnight case (ALV-402's
shift-day rule), so this looks like the one place that does not — **that must be checked,
not assumed.**

## Questions the impact analysis must answer

1. Is line 720 the ONLY place a shift span is computed by plain subtraction? Sweep every
   caller and every other shift-span calculation in `alvoraa_portal` and `hrms`.
2. What else does `shift_minutes` feed — attendance percentage, slab quarters, overtime,
   break-over, late/early? What changes for a normal day shift? (Expected: nothing, since
   `% 1440` is identity when end > start — prove it.)
3. What happens to the 29 DTC days after the fix: do they re-evaluate on their own, does
   approving the request do it, or does something have to be re-run?
4. Does any stored value depend on the current wrong answer — a written `working_hours`,
   a draft Salary Slip, an Attendance Deduction row?
5. Does a 24-hour shift (start == end) exist or make sense, and would `% 1440` turn it
   into 0 and hold it? What should it do?
