# ALV-752 - Attendance deductions as real lines on the DTC salary slip

Impact analysis and strategy. **No code written. Waiting for the owner's approval.**
Risk tier: **1** (pay and money). Written 21 Dec 2026 by the engineer agent (read-only).

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`,
branch `slice/alv-752-double-deduction-column`, HEAD `afef7c19` (on top of origin/dev `18691441`).
origin/dev is now `5744f4da` (two ALV-720 commits). `git diff --stat 18691441 origin/dev` for
`payroll_slip.py`, `payroll_month.py` and `payroll_rules.py` printed nothing, so those three are
unchanged upstream (proven). Frappe HRMS source read from the same worktree (`hrms/hrms/payroll/...`).

Labels: **proven** = I read the line. **inferred** = follows from lines I read. **not checked** = I did not look.

---

## 0. The owner's requirement, in her words and as I understand it

- "The impact of these and all the deductions, after considering the waiver off, needs to be shown in
  the Salary slip under other deductions (itemized) for DTC."
- She chose **B**: the slip shows Basic for the full month. Each attendance deduction is taken off as
  its own line under deductions, after waive-offs.
- "These" = the special-day and weekend double deduction. "All the deductions" = absence, short hours,
  the 11 AM quarter, red marks, grooming reds.

**Bad news first.** B is not a display change. It moves money-bearing numbers that other rules read:
Provident Fund, ESI, Professional Tax, tax, Gross, and the legal 50% cap on deductions. I cannot
tell how far, because **I could not read DTC's salary structure formulas** (no production access).
That read, plus a counsel answer, gates switch-on. It does not gate building locally.

---

## 1. What exists today (proven unless marked)

### 1.1 How pay reaches the slip now

| Step | File and line | What it does |
|---|---|---|
| Judge each day | `payroll_rules_apply.py` `judge` -> `_apply_waiver` line 967 | Waive-offs are applied to the verdict here. Every figure after this is already "after waive-off". |
| Day credit | `payroll_rules.py` `DayVerdict.day_credit` line 408, `_credit_for` line 443 | Held = 0. On leave = 0 (funded by a leave credit at month level). Absent = 0, and only quarters above four are charged (negative). Worked = 1 minus quarters/4. |
| Add up the month | `payroll_month.py` `summarise_month` | `paid_days = day_credits + leave credits` (line 244-ish: `m.paid_days = ...`). `earning_basic = sum(paid x rate)` per month divisor. |
| Put it on the slip | `payroll_slip.py` `on_salary_slip_validate` lines 371-373 | `total_working_days = _slip_working_days(...)`, `payment_days = summary.paid_days`, `absent_days = days_absent`. Then `calculate_net_pay()` again. |
| Marks money | `payroll_slip.py` `ENGINE_LINES` lines 54-61 | Four Additional Salary records: Red Value, Green Value, Grooming Red Value, Overtime Pay. Replace-never-add in `_set_additional_salary` (line 209). |
| Submit | `payroll_slip.py` `restore_draft_pay_before_submit` line 405 (fields at 442); `check_grooming_before_submit` | Puts the saved draft's three day-fields back. Refuses a draft older than a waive-off. |

So **today**: lost quarters and absent days make Basic smaller (Frappe prorates Basic as
base x payment_days / total_working_days - proven, `salary_slip.py` lines 2126-2152). Only
red, grooming, green and overtime are separate lines. **There is no line for absence,
short hours, the 11 AM quarter or the double deduction.** The 11 AM and double figures exist
only as report columns (`MonthSummary.late_window_deduction`, `double_deduction`).

### 1.2 Who reads each figure (grep, non-test code, this worktree)

I searched `alvoraa_portal` and `alvoraa_goals` for `payment_days|total_working_days|absent_days|ENGINE_LINES|earning_basic|month_summary|summarise_month|payroll_slip`.

| Figure | Readers (file:line) | Count |
|---|---|---|
| `payment_days` / `absent_days` / `total_working_days` written | `payroll_slip.py` 371-373, 442-446 (restore at submit); `held_day.py` 746-747 (only for companies **without** a rule set, line 740, so not DTC) | 2 files |
| same, read | `hr_api.py` 2251-2254 (portal payslip payload; `pay_api.py` shares it); `payroll_correction.py` 61-63, 200-206 (hrms); hrms `salary_register.py` 49-50; hrms `attendance_deduction.py` 127-132 (`gross_pay / total_working_days`); hrms print formats (Working Days, Payment Days) | 5 readers |
| `month_summary(` callers | `payroll_slip.py` (validate, `check_grooming_before_submit`); `leave_rules.py` 554, 593/636 (leave credit card); `daily_attendance_workings.py` 90; `salary_components_and_workings.py` 54 | 4 files, 6 call sites |
| `MonthSummary` money fields read | `payroll_slip.py` 337-339 (`earning_basic`, `paid_days`, `daily_rate`); report `_row` lines 272-291 (`earning_basic`, `gross`, `net`); `daily_attendance_workings.py` 204 (`paid_days`) | 3 files |
| `ENGINE_REF` readers | `pay_api.py` 62 and 179 (the "Why?" control answers `from_attendance` for any engine Additional Salary); `payroll_slip.py` | 2 files |
| Tests touching the above | `payment_days`: 13 test files; `month_summary` or `summarise_month`: 16; `earning_basic` or `.gross` or `.net`: 11 | counts from `grep -l` |

Hot tests I know will be touched: `test_pay_slip_marks_067.py`, `test_alv734_slip_submit_paid_days.py`,
`test_salary_report.py`, `test_payroll_month.py`, `test_advance_hr_payroll_095.py` (asserts `s.net`),
`test_grooming_cap_066.py` (asserts `s.net == s.gross - 300`), `test_attendance_waiver_188.py` line 710.

### 1.3 Things computed from Basic earned or Gross (the money consequences)

| Thing | Where | Moves under B? |
|---|---|---|
| Provident Fund, Professional Tax, Income Tax, HRA, Incentive formulas | DTC Salary Structure. **Not checked: formulas and flags unread.** | **Yes if they read Basic or depend on payment days.** See 4. |
| Frappe's proration of every row with `depends_on_payment_days` | `salary_slip.py` 1284-1290, 2126-2152 | Only if `payment_days` changes (design B1 below). |
| Tax-exempt deductions reduce taxable pay | `salary_slip.py` 2060-2072 (`exempted_from_income_tax` on a deduction row) | A new deduction line can be flagged this way. Tax adviser to say if it should. |
| Advance limit (50% of monthly base) | `advance_loans.py` `limit_for` 465-473 uses the Salary Structure Assignment `base`, not the slip | **No.** |
| Loans and advances on the slip match the report | `advance_loans.py` `check_slip_matches_report` 1888, `loan_amounts` 1840 count only the two loan components | **No.** |
| Recovery-limit warning (slice 181, on origin/dev) | `recovery_limit.py` `result(gross, parts, limit)` compares loan and advance parts to `gross_pay` | **Yes, loosens.** Gross gets bigger, so the same loan is a smaller share. Warn-only today. |
| 3% grooming cap | `payroll_month.py`: `limit = 0.03 * m.earning_basic` | No, if I keep `earning_basic` as it is (recommended). |
| Year to date, month to date | recomputed by `compute_year_to_date` after `calculate_net_pay` (`payroll_slip.py` 377-379) | Yes: Gross and tax year totals show full Basic. Net does not move. |
| Leave encashment | `payroll_month.py` folds credits into `paid_days`. There is **no separate encashment earning** today (docstring lines 8-14 of `payroll_slip.py`). The structure has a component "Leave Encashment"; its formula is **not checked**. | See 2. |
| Full and final | **Not checked.** I found no full-and-final code path in `alvoraa_portal` for slips; a leaver gets an ordinary final slip (ALV-520 in the report `_employees`). | Same as any slip. |
| Portal payslip screen | `hr_api.py` 2200-2260 `lines()` shows every non-zero earning and deduction row, and a `Why?` link for rows with `additional_salary`. | New lines appear by themselves. The `Why?` control already answers "from attendance" for engine rows (`pay_api.py` 179). |
| Salary Components and Workings report | `salary_components_and_workings.py` `_row` | Needs columns, see 7. |
| Print format | hrms `salary_slip_standard` prints Working Days, Leave Without Pay, Payment Days, then Earnings and Deductions tables | Prints new rows automatically. "Payment Days" would say 27 beside a full Basic. See 2. |

---

## 2. What "Basic for the full month, deductions as lines" means for each kind of day

The one rule that makes the lines add up:

> **Basic shown - lines taken off = Basic earned today.** Net stays the same.

Money in each shape (all per day-rate = Basic / days in that month, from `summarise_month`):

| Day shape | Today | Under B | Ambiguity? |
|---|---|---|---|
| Worked, full day | paid 1 | no line | none |
| Worked, short hours | paid 1 - quarters/4 | line "Short hours": quarters/4 x rate | none |
| 11 AM late-window quarter | inside quarters; report split exists (`late_window_deduction`) | own line | none |
| Special-day double | inside quarters; split exists (`doubled_days`, commit `afef7c19`) | own line | none |
| **Absent, ordinary** | paid 0 | line "Absence": 1 day x rate | **Yes, Q1**: a deduction, or "unpaid days"? Same money. |
| Absent on special day | paid -1 (4 quarters above its own four) | "Absence" 1 day + "Double deduction" 1 day | none; matches `doubled_days` docstring (`payroll_rules.py` 431-441) |
| **Held** (missing check-out) | paid 0, "neither paid nor deducted" (`payroll_month.py` docstring; `payroll_slip.py` `_held_note`) | To keep Net the same it must be **a line**, or Basic cannot be "full" | **Yes, Q2.** A line that says "deducted" contradicts the promise "not deducted". Needs plain words: "Held days, not paid yet". |
| Approved Paid Leave | paid by a month-level credit | no line while credits cover it | none |
| Approved leave beyond credits (unpaid) | not paid (`approved_leave_unpaid`) | line "Unpaid leave" | none, but it is a **new figure** to expose |
| Day with no attendance record | not paid ("seven-day week", `summarise_month` docstring) | part of the same shortfall | **Yes, Q3**: where does it show? |
| Joiner or leaver part month | Basic only for days with a record | "Full month" is wrong for them. Frappe prorates joiners by `payment_days`. | **Yes, Q3** |
| Credits beyond the days worked | `paid_days` can exceed days worked, even exceed the month (e.g. 30 worked + 2 credits). Inferred from `m.paid_days = m.day_credits + leave_credits_earned`. | Shortfall goes **negative**: an earning, not a deduction | **Yes, Q4** |
| Overtime | own earning line already | no change | none |
| Red marks, grooming reds | own deduction lines already (`ENGINE_LINES`) | no change | none |

### Where B is ambiguous (needs her answer)

- **Q1 Absence.** I recommend yes: a plain deduction line named "Absence". Same money.
- **Q2 Held days.** I recommend a separate line, named so nobody reads it as a fine: "Held days - not paid yet". It goes away when HR approves the missing time and the slip is saved again.
- **Q3 Days with no record, and joiners and leavers.** Frappe cannot show "full month Basic" for a person employed 12 days without a line that cancels the other days. I recommend one more line, **"Days not on payroll"**, for days before joining, after leaving, and days with no record. Otherwise a joiner's slip shows a full month of Basic. This is the least pretty part of B and she should see it before agreeing.
- **Q4 Leave credits beyond the month.** Recommend: if the shortfall is negative, the extra is an earning on the existing "Leave Encashment" component, not a negative deduction. (That component's formula is **not checked**.)

**The "Payment Days" field.** Under the design I recommend (below), `payment_days` stays the engine's
paid days, so the slip header says e.g. "Payment Days 27" while Basic is full and lines take it
down. The money is right. The header is now only information. Say so in the slip note.

---

## 3. The smallest set of lines, and where each figure comes from

All from `MonthSummary`. **No second calculation**: the lines are the pieces of the one loss that `summarise_month` already computes.

| Slip line (deduction) | Figure | Source | New work |
|---|---|---|---|
| Absence | days absent (and the absent half of a half-leave) x rate | `summarise_month` loop already splits absent days (`m.days_absent`) but not money | add one accumulator per divisor, like `doubled_days` |
| Short hours | quarters on worked days, not 11 AM, not double | `total_quarters` less the two pieces below, on worked days only | one accumulator (absent-day quarters are *above four* only; see `_credit_for`) |
| 11 AM late quarter | `late_window_deduction` | already there (line 247 area) | none |
| Double deduction | `double_deduction` | already there, commit `afef7c19` | none |
| Held days (Q2) | `days_held` x rate | `days_held` exists; money not | one multiplication |
| Unpaid leave | `approved_leave_unpaid` x rate | exists | one multiplication |
| Days not on payroll (Q3) | the remainder (see below) | derived | none |
| Red Value | `red_deduction` | **already a slip line** | none |
| Grooming Red Value | `grooming_deduction` | **already a slip line** | none |

**Exactness.** Frappe rounds each row to 2 places, and its Basic is `flt(default x payment_days / working_days, 2)`.
The engine's `earning_basic` is not rounded the same way (the docstring at `payroll_slip.py` 329-336 admits "under a rupee" difference on a two-month slip).
So: compute every named line, round each to 2 places, and make the **last** line the remainder:

    Days not on payroll (or Absence) = Basic shown - slip's own Basic today - every other line

That makes **Net identical to today to the paisa** (a test can assert it). Cost: one line carries the
rounding. I recommend that, and say so on the slip note. **Net can stay identical: yes.** Gross and the printed "Basic" change by design.

**Basic shown** = the Salary Structure Assignment `base` for one calendar month. DTC's periods
are calendar months (existing `[ASSUMPTION]` in `payroll_slip.month_summary`). A slip over two
months (the code supports it, ALV-518) has no single "full Basic": for those I recommend the engine
falls back to **one** line "Attendance deductions" for the whole shortfall, with a note. Not checked: whether DTC ever makes such a slip.

---

## 4. Statutory and money consequences (flag for counsel and the payroll adviser; I am not deciding law)

1. **PF, ESI, PT, TDS bases.** Under B, anything that reads Basic or Gross reads a bigger number.
   In India these normally follow wages **actually earned**. I read how Frappe works:
   a row with `depends_on_payment_days` is prorated by `payment_days / total_working_days`
   (`salary_slip.py` 2126-2152); an Additional Salary line is added **after** the structure rows
   (`calculate_component_amounts` 1230-1240), so no structure formula can see the new deduction
   lines. So PF and friends cannot "net off" the lines by themselves. **Not checked:** which of
   these DTC's structure has, their formulas, or their payment-days flags. **I need that read first.**
   (Inferred risk: PF is taken on full Basic, which is wrong.)
2. **Is an attendance deduction a "deduction" in law?** Under the Payment of Wages Act and the
   Code on Wages, deductions are limited to listed heads, and total deductions are capped at 50%
   of wages. "Absence from duty" is a permitted head (my understanding; counsel to confirm).
   Fines are a restricted head with their own limits. Two consequences to ask counsel:
   (a) a **double** deduction on a special day is more than the absence itself, so it may be read as a fine;
   (b) once attendance losses are deductions, they count **toward the 50% cap** alongside PF, loans and
   advances, which they did not before (before, they simply reduced wages earned). A heavy-absence month
   could cross the cap. The code already treats the 3% grooming limit as a legal limit
   (`payroll_month.py`, `m.grooming_deduction`), so the product has a precedent for a cap in code.
3. **Tax.** Full Basic raises taxable earnings; the new deduction lines reduce nothing unless the components are flagged
   `exempted_from_income_tax` (`salary_slip.py` 2060-2072). Tax adviser decides. Not checked: whether DTC has a payroll period or any taxable staff.
4. **Recovery-limit warning** (slice 181): Gross rises, so the warning is looser. It is warn-only, so no pay moves, but the limit is quietly easier to pass.

**Recommendation:** do not switch B on for real pay until items 1 and 2 are answered.

---

## 5. Cheapest design on the ladder

Ladder: already there -> configuration -> customisation -> new code -> new DocType -> new app.

- **No new DocType.** Salary Component + Additional Salary + the existing `_set_additional_salary` already do this for four lines. Proven. **Rung: configuration (components) plus a small extension of `ENGINE_LINES`.**
- **One component per item, not one "Other Deduction" row.** A Frappe slip shows one row per component. `Salary Detail` has no description field and neither has `Additional Salary` (field lists read from the two JSON files), so one row cannot be itemised inside. Her words "under other deductions (itemized)" are met by separate rows. If she wants a heading "Other deductions", it is a **print format** job only (rung: customisation). Q5.
- Proposed component names (plain, for her to confirm): `Absence`, `Short Hours Deduction`, `Late Window Deduction`, `Double Deduction`, `Held Days (Not Paid Yet)`, `Unpaid Leave`, `Days Not On Payroll`. Seven new, plus the two that exist (`Red Value`, `Grooming Red Value`). **I would not reuse the existing "Other Deduction"**: HR may hand-enter against it and I have not read how it is used.
- Each new component: type Deduction, **`depends_on_payment_days = 0`** (the same check `advance_loans.component_problem` line 321-324 makes for its components, so Frappe never scales our amount).
- Made by the same route as the loan components (`advance_loans.make_components`, `after_migrate` line 349 is the pattern), or by hand like "Overtime Pay". I recommend the code route so a missing component is not a silent hole. Rung: new code, small.

### The one design choice the code cannot postpone (Basic must be "full")

| | **B1: raise `payment_days` to the full month** | **B2: switch Basic's own `depends_on_payment_days` off, leave `payment_days` as it is** |
|---|---|---|
| Basic row | full, because Frappe's ratio is 1 | full, because Frappe skips proration for that one component |
| Other rows (HRA, PF, PT...) | **also full**, because they share the same ratio | **unchanged**: still prorated by the engine's paid days |
| PF/ESI base | rises with Basic (4.1 risk, wide) | rises only if the formula reads Basic and the row is not prorated (4.1 risk, narrow) |
| Joiner, leaver | Frappe's own proration does the right thing if `payment_days` = employed days | needs the "Days not on payroll" line (Q3) |
| Code change | small, in `on_salary_slip_validate`; per slip fallback possible | **no code change for the Basic row**; one Salary Component flag on the DTC site |
| Danger | wide: every dependent row moves | the flag is **site-wide for that component**: any other company's slip on the DTC site would also get full Basic. **Not checked:** how many companies the DTC site holds |
| `restore_draft_pay_before_submit` | must also restore the new `payment_days` | unchanged (the three fields stay as now) |

**Recommendation: B2**, because it touches the fewest figures. It needs the missing-component guard in
section 7. B1 is the fallback if the structure read shows HRA and PF should also be full.

---

## 6. Architecture (figures flow from the day verdict to the slip row)

```mermaid
flowchart TD
  A[Attendance rows + punches] --> J[judge each day<br/>payroll_rules_apply.judge]
  W[Approved waive-offs] -->|_apply_waiver removes quarters and reds| J
  J --> V[DayVerdict per day<br/>slab, 11 AM, doubled quarters, reds, held, absent]
  V --> S[summarise_month<br/>one pass, same loop]
  S --> F1[Absence, Short hours, 11 AM,<br/>Double, Held, Unpaid leave<br/>money = days x day rate]
  S --> F2[red_deduction, grooming_deduction]
  S --> F3[earning_basic, paid_days<br/>UNCHANGED]
  F3 -->|payment_days stays| SL[Salary Slip validate]
  F1 -->|_set_additional_salary, one record per line| AS[Additional Salary<br/>ref = Rule Set]
  F2 -->|already today| AS
  AS --> SL
  B[SSA base = full Basic] --> SL
  SL --> R[slip rows: Basic full,<br/>deduction rows, Net unchanged]
  S -->|same MonthSummary| REP[Salary report columns]
  R --> P[Portal payslip, PDF, Why? control]
```

---

## 7. Reprocess, cancel, amend, late waive-off, and "report must agree"

| Event | What happens with Additional Salary lines | Break risk |
|---|---|---|
| Draft slip saved again | `_set_additional_salary`: same amount = nothing written; changed = old one cancelled, new one amended from it (line 209-263) | up to 7 more records per person per month. 534 assignments x 7 is about 3,700 records a month at most (inferred, not measured). Needs a timing test on a copy (see NFR). |
| Reprocess (`payroll_reprocess.py`) | re-judges days; the slip is only refreshed when saved again | no new path; same as red and green today |
| Waive-off approved after a draft exists | `held_day.refresh_draft_slip` re-saves the draft (proven, lines 701-715); `_refuse_a_draft_older_than_a_waiver` blocks submit | the new lines refresh in the same save. A **submitted** slip is never touched (docstring). |
| Slip cancelled / amended | Additional Salary stays live, so a new slip picks it up | same as today for four lines |
| Missing component | `_overtime_line_is_on` pattern skips the line and leaves a note. **Under B2 skipping is dangerous**: Basic is full but the deduction is missing = overpay. | **Must fail closed:** extend `check_grooming_before_submit`'s style check so submit is refused if any needed line is missing or stale, and the draft carries a plain note naming the missing component. |
| Submit | Frappe re-validates; engine lines come back from Additional Salary as today | add the same "line equals engine's record" check the grooming line has |
| Report vs slip | Report `gross` and `basic` differ from slip Gross and Basic **by design** under B | **Existing agreement tests break** where they compare Gross (e.g. `test_grooming_cap_066.py` line 106). Fix: keep `earning_basic`, `gross`, `net` untouched (so all 16 `month_summary` test files and `leave_rules` stay valid), add the new `MonthSummary` fields and report columns, and make the agreement test compare **Net** and **Basic shown - lines = Basic earned** per person. |

---

## 8. Tenant scope (DTC only)

Everything keys off `rule_set_for(company)`, which returns None for any company without an enabled
`Alvoraa Payroll Rule Set` (`payroll_slip.py` 360-365). So non-DTC tenants are untouched with **no flag**. Proven for the code path.

- **Grace:** the moment Grace's rule set is enabled it inherits B, and its structure needs the new components. I recommend we **do not add a switch** (the no-over-engineering rule bans a flag for a second company that does not exist yet) and tell her Grace gets it automatically. Q7.
- The B2 flag on Basic is **per site**, not per company: see the table above.
- Deploy order on a site: components and flag first, then code, in one step, or the first slip is wrong. **DTC production has 0 Salary Slips (read by the owner today)**, so there is no history to convert. Pushing to dev or production needs her word.

---

## 9. The seven non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Neutral to slightly degrades** | `month_summary` still runs once per slip. New cost: up to 7 more `_set_additional_salary` reads per slip save, and writes only when a figure changed. Not measured. Budget check: save 534 draft slips on a copy and report the time before and after. Report: no new queries, a few more accumulators in the same loop. |
| Security | **Neutral** | No new endpoint. Engine writes use `ignore_permissions` exactly as `_set_additional_salary` does today (line 245). New rows are visible to whoever may read the slip. Portal payload already shows only the caller's own slip (`hr_api` `_own_payslip`). |
| Reliability | **Improves if the guard is built, degrades if not** | Today a missing line leaves Basic reduced (safe). Under B2 a missing line overpays. The submit-time check and the plain note are not optional. Existing savepoint in `_apply_engine_lines` is reused. |
| Scalability | **Neutral to slightly degrades** | About 3,700 Additional Salary records a month for DTC at most (inferred). Fine at 534 people; scales linearly with headcount. |
| Maintainability | **Improves** | Seven lines come from one summary object. One pattern (`ENGINE_LINES`) extended, not a second one. Cost: the slip's Gross and the report's Gross now differ on purpose, and that must be written in the code and the report footer. |
| Data integrity | **Improves** | Every rupee of Basic lost is a named record with a link back (`Why?` control). Risk: rounding remainder line, handled by Net-identical test. A late waive-off already refreshes the draft. |
| Compliance and privacy | **Degrades until counsel answers** | Section 4: PF/ESI/PT/TDS bases, the 50% cap, and whether double deduction is a fine. Privacy: lines show only amounts and a component name; no reasons, names or punch times (same as red and grooming today). A held-day line says "not paid yet", never why. |

Persona impact: **CXO** sees Gross bigger on every DTC slip and total deductions bigger; Net the same.
**HR Manager** gets itemised lines to explain a pay query, and must now watch for the "missing component" note.
**Employee** sees full Basic and each loss by name. This is the point of B. It is also the first time a DTC employee sees "Double Deduction" as a rupee amount, so the wording must be agreed (Q5).

---

## 10. Recommended strategy

1. **Read first (owner, production, read-only):** DTC Salary Structure rows: for each of Basic, HRA, Incentive, Leave Encashment, Provident Fund, Professional Tax, Income Tax, Other Deduction, Red Value, Grooming Red Value, Green Value, Overtime Pay: its formula, condition, `depends_on_payment_days`, `is_tax_applicable`, `exempted_from_income_tax`; the Payroll Period; and how many companies the DTC site holds.
2. **Build locally on B2.** In `payroll_month.py` add the missing accumulators (absence, short hours, held, unpaid leave) beside the two already added. In `payroll_slip.py` add the new lines to `ENGINE_LINES`, create the components, set Basic's flag in the same setup step. Make the last line the remainder.
3. **Fail closed** at submit if a needed line is missing or stale.
4. **Report:** add the new columns (Absence, Short hours, Held, Unpaid leave, Days not on payroll) and a "Basic shown" column; keep Basic earned, Gross and Net. Footer says the slip's Gross is Basic shown plus extras.
5. **Tests**, each broken once to prove it can fail: Net identical to the paisa on seven day shapes; lines sum to Basic shown minus Basic earned; waive-off reduces the right line; reprocess does not stack; missing component refuses submit; Grace/non-rule-set slip untouched; report vs slip agreement on Net.
6. **Stop** for her review on the dev tenant. No push without her word.

**Rung:** configuration (components, one flag) plus a small extension of one existing pattern. No new DocType, no flag in code, no new module.

**Subtract pass (planned):** I will not add a per-company switch; I will not make an eighth component for "doubled absence"; I will not touch `payment_days`, `restore_draft_pay_before_submit`, `held_day.py`, or `earning_basic`.

**Rough size:** about 120 lines of engine and slip code, one setup routine, about 40 lines of report, about 400 lines of tests. Two to three days of engineer time at Tier 1, then one independent review and a security check. Add half a day if B1 is chosen. Read-first and counsel are calendar time, not build time.

**Risks:**
- Structure formulas read Basic (PF etc.): wrong deductions on every slip. Mitigation: the read in step 1 before switch-on.
- Basic flag is site-wide: another company's slips on the site get full Basic. Mitigation: the company count in step 1.
- Counsel says doubling is a fine or the 50% cap bites: lines may need a ceiling in code.
- The remainder line hides a real error. Mitigation: a test that the remainder is always under a rupee except where Q3 applies.

**Nothing here is parallel-work blocked:** `payroll_slip.py`, `payroll_month.py`, `payroll_rules.py` unchanged upstream between `18691441` and `5744f4da`. The 188 waiver slice owns `payroll_rules_apply.py`. **Corrected in round 2: the build did edit it, by one line in `_apply_waiver` (`v.doubled_quarters = min(v.doubled_quarters, v.slab_quarters)`), because a waive-off that removes quarters must also lower the doubled part. The 188 owner should read that line.** My slice already holds `afef7c19` in `payroll_month.py`, `payroll_rules.py` and the report; the work board (`.claude/work-in-progress.md`) has no row for ALV-752 (not checked: a row added after my read).

---

## 11. Open questions for the owner

| # | Question | Choice | My recommendation |
|---|---|---|---|
| Q1 | An ordinary absent day: show as a deduction line "Absence"? | yes / no (leave Basic reduced for it) | yes |
| Q2 | Held days: show as a line "Held days - not paid yet"? | yes / no | yes (the only way Basic can be full and Net unchanged) |
| Q3 | Joiners, leavers and days with no record: one extra line "Days not on payroll"? | yes / show full-month Basic only for people who were there all month | yes |
| Q4 | If leave credits pay more than the month, show the extra as an earning on "Leave Encashment"? | yes / net it into Absence | yes |
| Q5 | Row names, and a heading "Other deductions" on the printed slip? | accept the 7 names / give names; heading yes / no | accept; heading is a print-format job, later |
| Q6 | Must Net stay identical to today to the paisa? | yes / no | yes |
| Q7 | Grace gets the same lines when its rules are switched on? | yes / no | yes |
| Q8 | PF, ESI, PT and tax stay on wages actually earned (as today)? | yes / no | yes. Needs the structure read and the payroll adviser. |
| Q9 | May counsel review before switch-on: is the double deduction a fine, and do attendance deductions count toward the 50% cap? | yes | yes. This gates switch-on. |
| Q10 | Two-month slips: one lump line "Attendance deductions"? | yes / never make them | yes |

## 12. What looks like a blocker

1. **DTC Salary Structure formulas and flags are unread.** Without them I cannot say whether PF, ESI, PT or tax move. Owner read needed. Blocks switch-on, not the local build.
2. **Counsel on the 50% cap and the double deduction as a possible fine.** Blocks switch-on.
3. **Basic's flag is site-wide** under B2. Need to know how many companies the DTC site holds.
4. **"Payment Days" on the slip header** will no longer match the Basic shown. Cosmetic, but staff will ask.
