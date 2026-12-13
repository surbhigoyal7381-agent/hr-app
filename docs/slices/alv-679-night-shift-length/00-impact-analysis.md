# ALV-679 — Impact analysis and strategy

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-679-night-shift-length`, branch `alv-679-night-shift-length`, built on `origin/dev` `bba61277f`. Risk tier: **1** (it decides which days are held and so what is paid). No code written. No bench run, no server touched, no commit.

Label key: **[read]** = I read the line in this worktree this session. **[inferred]** = follows from what I read, not run. **[not checked]** = said plainly.

## 1. The short answer

**The one-line fix in `00-bug.md` (`% 1440` on line 720) is NOT enough. It would turn a held day into a wrongly paid day.** The right fix is still one small change, but in a different place: where the shift's end time is read, not where it is subtracted.

Why `% 1440` alone is wrong **[read]**:

- Punch times are measured from midnight of the *shift day*. A punch after midnight runs on past 1440 (`punch_minutes`, `payroll_rules.py:204-215`; the docstring says so, ALV-402). For Updesh's shift, a 7:30 AM leave is minute **1890**.
- The shift end stays as `450` (7:30 AM as minutes from midnight), read at `payroll_rules_apply.py:272`.
- With only `% 1440`, `shift_minutes` becomes 660, which is right. But every other line still compares the 1890 punch to the 450 end:
  - `payroll_rules.py:824` `last_out < shift_end` is never true, so nobody on this shift is ever "early", even if they leave at 2 AM.
  - `payroll_rules.py:987` and `:1011` `last_out >= shift_end + N` is always true, so every night-shift day would earn the **night green** and **overtime**, whatever time they left.
  - `payroll_rules.py:279` (rule set "count shift hours only") clips the end to `min(1890, 450) = 450`, which is before the start, so the span is 0 and the day scores **0%**: a full day's deduction.
  - Overtime band edges (`payroll_rules.py:486-488`) are built from the 450.

So `% 1440` trades "held, HR blocked" for "paid the wrong amount, silently". That is worse.

**Recommended fix (one condition, in `prepare()`):** when the shift's end is *earlier* than its start, add 1440 to the end.

```python
# payroll_rules_apply.py ~line 272, inside prepare()
start, end = _minutes(s.start_time), _minutes(s.end_time)
if start is not None and end is not None:
    if end < start:          # a night shift ends the next morning: same clock the punches use
        end += 1440
    shifts[s.name] = (start, end, shift_grace_of(s))
```

That is the single place the engine builds its shift numbers **[read: `ctx["shifts"]`, `payroll_rules_apply.py:263-275`]**. Every consumer reads that tuple, so each of the lines above becomes correct at once, on the same clock as the punches. `evaluate_day` is **not edited**; its "no length" guard stays for a real zero-length shift. Plus one stale comment to correct (see section 3, `breaks_by_day`).

## 2. The five questions

### Q1. Is line 720 the only place a shift span is computed by plain subtraction? **No.**

What I searched: `start_time`, `end_time`, `shift_start`, `shift_end`, `shift_window`, `_shift_minutes`, `_shift_line`, `shift\[0\]`, `shift\[1\]`, `shift_len`, `expected_hours`, across `alvoraa_portal` (py, js, html, vue; tests and patches excluded). Then I read each hit that computes a span. I did not grep inside `hrms/` for the app's own use; I read `hrms/hrms/hr/doctype/shift_type/shift_type.py` for the rule on start == end only.

| File:line | What it does | Wraps past midnight? |
|---|---|---|
| `payroll_rules.py:720` | `shift_end - shift_start`, then holds if `<= 0` | **No. The bug.** |
| `payroll_rules.py:824, 851, 987, 1003, 1011` | `last_out` against raw `shift_end` (early, night green, overtime) | **No.** Wrong on the punch clock for a night shift. Fixed by the `prepare()` change, not by line 720 |
| `payroll_rules.py:279` | `min(end, shift_end)` when "shift hours only" | **No.** Same reason |
| `payroll_rules.py:467-490` (`overtime_band_edges`) | `shift_end + band` | **No.** Same reason |
| `payroll_rules.py:612` (`_judge_other_half`) | `(shift_end - shift_start) / 2.0` | **No** (half-day leave on a night shift). Fixed by the `prepare()` change |
| `payroll_rules_apply.py:272-274` (`prepare`) | reads `start_time`/`end_time` into minutes | Reads raw. **This is where the fix goes** |
| `payroll_rules_apply.py:777` (`breaks_by_day`) | skips the day if `shift[1] <= shift[0]`; comment says "the engine holds ... a night shift ending after midnight" | **No.** Skips break display on night shifts. After the fix the condition is only true for a zero-length shift; the comment becomes false and must be corrected |
| `payroll_rules_apply.py:789` | `min(distinct[-1], shift[1])` | **No.** Right after the fix |
| `report/daily_attendance_workings/...:100` | `shift[1] - shift[0]` if `shift[1] > shift[0]` else None | **No.** Shows blank length for night shifts. Right after the fix |
| `day_marks.py:96-97, 227` | home-banner ladder; raw `start`/`end` strings from `home_api._shift_today`; returns None if `end - start <= 0` | **No.** Fails safe (no ladder shown), not wrong money. **Separate bug, see section 7** |
| `punch_fix.py:276-281` `shift_window` | adds a day if `end <= start` | Yes |
| `punch_fix.py:605` `_shift_minutes` | uses `shift_window` | Yes |
| `punch_fix.py:824-830` `_shift_line` | `(span % 1440) / 60` | Yes |
| `attendance_analytics.py:285-293` `_shift_minutes` | `if end <= start: end += 24*60` | Yes |
| `attendance_correction.py:2437` | `if shift.end_time <= shift.start_time: closes += 1 day` | Yes |
| `attendance_correction.py:931, 952-955` | reuses `attendance_analytics._shift_minutes` | Yes |
| `org_figures.py:186-188` | SQL `+ case when end_time <= start_time then 86400` | Yes |
| `shift_standard.py:183-188` | `if length < 0: length += 24*60` | Yes |
| `held_day.py:436-437` | `shift.start_time > shift.end_time` | Yes |
| `held_team.py:139-140`, `time_api.py:139-140`, `home_api.py:174-175` | only show start/end as text | No span; nothing to wrap |
| `hrms/.../shift_type.py:77-109` | refuses start == end; adds a day when start > end | Yes (this is the standard Frappe rule) |

Result: **two other places in `alvoraa_portal` read the payroll shift tuple wrongly** (`breaks_by_day` and the Daily Attendance Workings length), and both are fixed by the same `prepare()` change. One place reads raw strings and is a different feature (`day_marks.py`). Everything else already wraps. **[read]** for every row above. I did not run anything.

### Q2. What else consumes `shift_minutes`, and does a normal day shift change?

`shift_minutes` is a local in `evaluate_day`. It feeds **[read]**:

1. the no-length guard (`:721`);
2. `_worked_percent(... shift_minutes ...)` as the denominator (`:846`), so attendance % and then the **slab quarters** (`find_slab`);
3. `overtime_quarters_for(... shift_minutes)` for percent-based overtime bands (`:983-985`, `overtime_band_edges :488`).

`_judge_other_half` has its own `(shift_end - shift_start) / 2.0` (`:612`).

Late, early, night green, morning green and break-over do not use `shift_minutes`. They use `shift_start`/`shift_end` and the punch clock.

**Proof that a day shift does not change (with the `prepare()` fix).** The new line runs only when `end < start`. For every shift with `end > start` the tuple is byte-for-byte the same, so every downstream number is the same. That is stronger than "`% 1440` is identity", and it also covers the numbers `% 1440` would not.

And the other direction: today every shift with `end <= start` reaches line 721 with `shift_minutes <= 0` and is **held with no other output**, so no pay figure has ever been produced from a night shift. Nothing "depends on" the old answer except the held flag itself. **[inferred from reading `:720-726`; not run.]**

I will add a pin test that runs `evaluate_day` on a 09:30-18:30 shift before and after and compares the whole verdict.

### Q3. After the fix, what re-evaluates the 29 DTC days?

**Nothing does by itself.** Reading **[read]**:

- The stored verdict (`alvoraa_held` etc.) is written only by `write_verdict`, called from `on_attendance_submit` (`:972`), `evaluate_attendance` (`:918-920`) and `payroll_reprocess.apply` (`:211`). None runs on deploy or on a timer for old days.
- **Approving the request does re-evaluate.** `punch_fix.py:1517` and `:1740` call `_engine_must_agree(row, actual)` after `_write_day`; that calls `evaluate_attendance(row.name)`, which judges and **writes** the verdict. After the fix it returns not-held, the guard passes, and the approval goes through. It then calls `held_day.refresh_draft_slip` (`:1745`) so a draft slip is priced again. So HR just approves the 29 requests (HR-ARQ-26-12-00072 to 00100) once the fix is live.
- **Pay does not wait for the stored flag.** `payroll_slip.month_summary` (`:130`) calls `judge` live on every day, so a slip built after the fix already treats these days correctly. The stored `alvoraa_held` is what the Desk and portal screens show.
- Days nobody approves (if any request is declined) would keep a stale `alvoraa_held = 1` and the old "no length" text on screen until `payroll_reprocess.preview` then `apply` (company, Nov 2026, Updesh) is run. Reprocess skips anyone with a submitted slip (`_paid_employees`).

Recommendation: no data repair script. Approve the 29 requests; if any remain without a request, run reprocess for that one person. **Run on production only on Surbhi's word.**

### Q4. Does any stored value depend on the current wrong answer?

- **`working_hours`**: no. `_write_day` writes it from the punches (`punch_fix.outcome`), not from the engine's shift length **[read call sites, `punch_fix.py:1517, 1740`; I did not read `outcome` itself, [not checked]]**.
- **Stored `alvoraa_*` verdict fields on the 29 rows** (held = 1, the "no length" text, percent 0): yes, they are stale until the approval or a reprocess rewrites them (Q3). They are display only; they are not priced from.
- **Draft Salary Slip**: pay is computed live from `judge` (`payroll_slip.py:130`), so a draft slip is not storing the wrong answer. A draft is re-saved by `refresh_draft_slip` on approval. A **submitted** slip would have priced these 29 days as held; `refresh_draft_slip` reports "final" and does not touch it. My memory notes say DTC has issued zero Salary Slips (`dtc-runs-no-payroll-from-alvora`, 11 Dec). **[not checked in the database; Surbhi should confirm before approval]**
- **Attendance Deduction**: `pay_api.py` mentions a submitted Attendance Deduction being skipped by later runs. I did not read how a deduction is created or whether it copies a held flag. **[not checked.]** Ask: does any Attendance Deduction exist for Updesh for Nov 2026? One read-only query on production would settle it; I was told not to contact production.

### Q5. Is a 24-hour shift (start == end) possible?

- **Not through the normal path.** Frappe's `ShiftType.validate_same_start_and_end` refuses it ("Start time and end time cannot be same", `hrms/.../shift_type.py:84-89`), and `shift_standard.py:184` says the same **[read]**. It could only exist through a direct database edit.
- With `% 1440` it would become 0 and be held "no length". That is the right outcome, and it is also what happens today.
- With my `end < start` condition it is untouched: `end == start` stays 0 length and is held with the existing message. **Deliberately `<`, not `<=`**, so the guard keeps meaning "a broken shift". Several wrapping places use `<=` (e.g. `punch_fix.py:280`, `attendance_analytics.py:290`), which would read it as 24 hours. Nobody can create one, so I am not adding a 24-hour reading for a shift Frappe forbids.

## 3. What changes, file by file

| File | Change | Rung of the ladder |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/payroll_rules_apply.py` (~272) | `if end < start: end += 1440` in `prepare()` | Code, 2 lines. Cheaper rungs: nothing exists that does it; configuration cannot (the shift is correct, the arithmetic is not) |
| same file (~776) | correct the comment that says the engine holds a night shift ending after midnight | comment only |
| `alvoraa_portal/alvoraa_portal/tests/test_payroll_rules.py` (or a small new test) | see section 6 | test |

Not proposed: a setting, a flag, a helper, a new DocType, or editing `evaluate_day`. If a future caller passes raw `shift_end` to `evaluate_day` it will still hold; the only production caller is `judge` (below), and it goes through `prepare()`.

### Callers (counted) **[read, grep]**

- `evaluate_day(`: **1** production caller, `payroll_rules_apply.py:846` (inside `judge`). Plus the tests.
- `judge(`/`evaluate_attendance(`: reached from `on_attendance_submit`, `evaluate_attendance`, `payroll_slip.month_summary`, `payroll_reprocess` (preview and apply), `alv291_attendance_fix` (`:1085`), the Daily Attendance Workings report, and `punch_fix._engine_must_agree`.
- `prepare(`: **15** grep hits in `alvoraa_portal` (tests and patches excluded; one is in `alvoraa_overtime_eligibility.py` and may be a comment, not read): `payroll_rules_apply` (6), `leave_rules` (2), `payroll_reprocess` (2), `payroll_slip` (1), `alv291_attendance_fix` (1), two reports (2), the overtime-eligibility doctype (1). Every one that I read uses `ctx["shifts"]` from `prepare()`; none rebuilds its own shift numbers. The `ctx["shifts"]` readers: `payroll_rules_apply.py:774, 809` and `daily_attendance_workings.py:102`.
- Nobody else calls `overtime_quarters_for` or `overtime_band_edges` outside `payroll_rules.py` (grep).

## 4. Persona and HRMS domain impact

| Persona | Effect |
|---|---|
| CXO | None directly. Org figures already wrap (`org_figures.py:186`). |
| HR Manager | Can approve the 29 requests. Night-shift days stop appearing as "held: no length". |
| Employee | Updesh's 29 November days can be fixed. Any future night-shift employee is judged on a real percentage. |

Domain: **attendance** (verdict and stored fields), **payroll** (held days are withheld; slab quarters and overtime are priced from the verdict), **leaves** (a half-day leave on a night shift reaches `_judge_other_half`). Appraisals and org structure: not touched. Cross-module: `alvoraa_goals` and `grace_compensation` do not read this (grep not run for them; they do not import `payroll_rules_apply` in the files I searched, **[not checked in those apps]**). `hrms` and `erpnext` are not edited.

Tenancy: the engine only runs where a company has an enabled rule set; the code comment says every tenant but DTC has none **[read comment, `payroll_rules_apply.py:380 area; not counted in the database]**.

## 5. The seven dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | Neutral | One integer compare per shift in a loop over Shift Types. No new query. |
| Security | Neutral | No permission, no endpoint, no `ignore_permissions` change. |
| Reliability | **Improves** | A valid shift no longer blocks approvals. `_engine_must_agree` still guards. |
| Scalability | Neutral | Same single read of Shift Types per `prepare()`. |
| Maintainability | **Improves** | One normalisation where the data enters the engine, instead of a patch at each comparison. Removes a false comment. |
| Data integrity | **Improves, with one watch** | Stops a held flag that was wrong. Watch: stale stored verdicts until re-judged (Q3). Risk I avoided by not using `% 1440`: silent wrong green and overtime. |
| Compliance / privacy | Neutral | No new field, no log line, no personal data. The held-day rule (ALV-351) is unchanged. |

## 6. Tests (to be written after approval)

1. **Night shift judged**: test `prepare()` on the test site with a made-up overnight Shift Type (20:30-07:30) and check `ctx["shifts"]` holds `(1230, 1890, ...)`; and call `evaluate_day` directly with `shift_start=1230, shift_end=1890`. Cases: full shift = 100%, no green issue; leave at 2 AM = early departure and below 100%; with "shift hours only" on, a full shift is 100%, not 0%.
2. **Day shift unchanged**: the whole verdict for 09:30-18:30 is equal before and after.
3. **start == end stays held** with the existing message.
4. **Approval no longer refused**: `_engine_must_agree` does not throw for an overnight day (the real user-facing symptom).
5. **Break-test each**: revert the two-line fix, watch tests 1 and 4 fail for the right reason, restore. Commit before breaking.
6. Existing neighbours to run, one at a time: `test_payroll_rules.py`, `test_midnight_punch_alv402.py`, and the punch-fix tests that call `_engine_must_agree`. **[not run; I was told not to run bench.]**

## 7. Risks, trade-offs, and things I found but am not fixing

- **Trade-off:** I am fixing it at the data entry (`prepare()`), not at the arithmetic the ticket named. The ticket's one-liner is smaller but pays night shifts wrongly. If Surbhi prefers the ticket's literal change, it must be paired with the same end shift anyway.
- **Risk:** the first night shift on this tenant is also the first time the green, overtime and shift-hours-only branches have run on an extended clock. I read them and the arithmetic holds **[inferred]**, but they have no test today. The tests above are the proof; run them before deploy.
- **Late window** (`_window_applies`, `payroll_rules.py:563-584`): compares a clock time to `shift_start + grace`. I did not trace it for a night shift **[not checked]**. DTC's late window is for day shifts as far as I know, which is not verified.
- **Found, not fixed (separate ticket proposed):** `day_marks.py` (the home-page "your day" ladder, greens, reds) reads raw start and end strings and has no wrap. For a night-shift employee the ladder is hidden (`:227`), and `_green`/`_red` compare to a raw end. It affects what the employee is *shown*, not what is paid. Out of scope for ALV-679; I would raise it as its own ticket.
- **Found, not fixed:** `punch_fix.py:280` and `attendance_analytics.py:290` use `<=`, and so read start == end as 24 hours. Harmless today; mentioned so nobody "aligns" my `<` to `<=` later.

## 8. Architecture

```
Shift Type (Frappe)                Employee Checkin (punches)
 start 20:30  end 07:30             20:28 ... 07:34 next day
        |                                   |
        v                                   v
 prepare()  payroll_rules_apply      _punches() / punch_minutes()
 start=1230, end=450                 first_in=1228, last_out=1894   (clock: minutes from
   +-- FIX: end < start -> end=1890       |                          shift-day midnight)
        |                                   |
        +---------------+-------------------+
                        v
                 judge()  ->  evaluate_day()   (shift_minutes = end - start = 660)
                        |
        +---------------+--------------------+----------------------+
        v               v                    v                      v
 write_verdict     payroll_slip           payroll_reprocess     punch_fix._engine_must_agree
 (stored alvoraa_* (judges live,          (re-judge, skips      (refuses approval if the engine
  display only)     priced from verdict)   paid slips)           still says Held)   <-- the symptom
```

The fix sits at the top-left box, so everything under it is already on the same clock as the punches.

## 9. Parallel-work check

- Files I would change: `payroll_rules_apply.py` (a hot, shared engine file) and one test file. **[read: `git log` on `payroll_rules.py` shows slice 104, ALV-516, ALV-492 as recent editors; I did not read `.claude/work-in-progress.md`, [not checked]; I did not fetch `origin/dev` again this session.]**
- Plan: before building, fetch `origin/dev`, read any incoming diff on `payroll_rules_apply.py`, and rebase. The change is two lines, so a clash is cheap to resolve.

## 10. Subtract pass (on this plan)

Removed from the plan: a `% 1440` edit to `evaluate_day`, a 24-hour-shift reading, a data repair script, and any change to `day_marks.py` or the `<=` places. Nothing else is proposed.

## 11. Decisions I need from Surbhi

1. Approve fixing at `prepare()` (recommended) rather than the ticket's `% 1440` at line 720, which is unsafe.
2. Confirm whether any submitted Salary Slip or Attendance Deduction exists for Updesh for Nov 2026 (a read-only check on production; I did not do it).
3. Raise `day_marks.py` night-shift handling as a separate ticket? (yes or no)
