# ALV-815: a late quarter keeps the band's red only where the band itself took quarters

Impact analysis and strategy (CLAUDE.md §2, steps 1 and 2). Risk tier 1 (changes pay).
25 Dec 2026. **Later the same day: approved, built (see `03-implementation-notes.md`), and past days are
included (option A). When this analysis was written: no code was changed. Nothing was written to dev or production. Waiting for approval.**

Read: worktree `.claude/worktrees/alv-815-slab-red-survives-late-quarter`, branch
`slice/alv-815-slab-red-survives`, from `origin/dev` `f8ad2925`; live `dtc.alvoraa.co` (SELECT only).
The live copies of `payroll_rules.py` and `day_marks.py` are identical to this checkout (md5, proven).
Paths are under `alvoraa_portal/alvoraa_portal/`.

Labels: **proven** = read in code, run, or counted on a live site. **inferred** = worked out from
code or stored fields. **not checked** = I did not look, or could not.

---

## Read this first

### The example

Shift 10:30 AM to 8:30 PM (10 hours). Grace ends 10:36. The quarter line is 11:00.

**Ravi** (made up)

1. Scans in at 11:01, 31 minutes late. The arrival costs a quarter.
2. Stays to 20:30: 569 of 600 minutes, 94.8%.
3. The 90-98.9% band takes **no** quarter and has a red.
4. Result: 1 quarter, 0 reds. **Same as today.**

**Meena** (made up)

1. Scans in at 13:55, 205 minutes late. The arrival costs a quarter.
2. Shift time worked is 13:55 to 20:30: 395 of 600, 65.8%.
3. The 65-68% band takes **its own** quarter and has a red.
4. Quarters: the bigger of 1 and 1 is 1. Never added.
5. Result today: 1 quarter, 0 reds. **After: 1 quarter, 1 red.**

(On a weekend the doubling of quarters, ALV-752, still applies. Unchanged.)

| Who | Today | After |
|---|---|---|
| Ravi (31+ min late, stayed) | quarter, no red | same |
| Meena (band took quarters) | quarter(s), no red | quarter(s) + 1 red |
| 7 to 30 min late | 1 red | same |
| On time | band decides | same |
| Late in and early out, two-red rule | as now | same, not touched |

### The decided rule (Surbhi, 25 Dec 2026)

1. Quarters: the bigger of the arrival quarter and the band's quarters. "Bigger one wins, don't
   add them up." Unchanged.
2. The arrival red (7 to 30 minutes late): unchanged.
3. On a day charged the arrival quarter, the band's red stays **only if the band itself charged
   quarters**. Otherwise no red, as today.

In her words, the late quarter is a separate rule on top of the slab, and nobody may pay both a
red and a quarter for the same lateness.

**This replaces her earlier "the second red comes back" decision of the same day.** The second red
can only land in a band with a red and no quarters (90-98.9%), and that case now keeps no red.
The two-red rule is not touched.

What drove this: the first draft of this analysis showed that most new reds would fall on people
like Ravi (178 of the 196 days sit in 90-98.9%, counting 3 Contract days that earn no marks).

### How big (live DTC, 1 Nov to 24 Dec, stored fields)

| | Nov | Dec so far | Total |
|---|---|---|---|
| Days that gain a red (65-68%: 14, 40-44%: 3, 20-24%: 1) | | | **18 days, 15 people** |
| Money, after 2 free reds a month (16 charged reds) | Rs 200 | Rs 2,100 | **Rs 2,300** |


### Two questions for Surbhi

1. **Should this charge November and December, or only days from a date you pick?** See section 4.
2. **If past days: may the stored records of those 15 people be re-worked (a "reprocess") after
   you have seen the preview?** If you do not, their screen keeps saying no red while the salary
   report charges one.

---

## The rule in plain words

```mermaid
flowchart TD
  A[Person scans in] --> B{How late?}
  B -- within grace --> C[Arrival costs nothing]
  B -- 7 to 30 min --> D[Arrival costs 1 red]
  B -- over 30 min --> E[Arrival costs 1 quarter]
  C & D & E --> F[Find the band from how much of the shift was worked]
  F --> G[Quarters: the bigger one wins]
  G --> H{Arrival charge?}
  H -- red --> I[1 red]
  H -- nothing --> J[Band red, if the band has one]
  H -- quarter --> K{Did the band itself take quarters? NEW}
  K -- yes --> J
  K -- no --> L[No red]
  I & J & L --> M[Two-red rule - unchanged]
  M --> N[No-marks category: reds 0. Then any waive-off]
```

## Where it sits

```mermaid
flowchart LR
  CF[charge_for - CHANGES] --> EV[evaluate_day] --> JU[judge + waive-off]
  HALF[half-day leave - no change] --- EV
  JU --> SUB[submit / reprocess / waive-off approval] --> ST[(stored fields on Attendance)]
  JU --> LIVE[month_summary, worked out live] --> REP[Salary report - DTC pays from this]
  LIVE --> SLIP[Salary Slip - DTC has none]
  JU --> DAW[Daily workings report, live]
  ST --> ESS[Employee attendance month screen]
  CF --> DM[day_marks._ladder - CHANGES] --> PJS[portal.js Your day card - one sentence]
```

---

## 1. Callers (grep, proven)

`charge_for()` has two callers:

| Where | Effect |
|---|---|
| `payroll_rules.py:1011` (`evaluate_day`) | gives the new red where the band took quarters |
| `payroll_rules.py:1016` (doubled part) | uses only the quarters; no change |
| `day_marks.py:272` (`_ladder`) | today throws the red away and works it out again at line 278 |

`evaluate_day` has one outside caller, `payroll_rules_apply.judge`. `judge` is reached by: the
submit hook and `evaluate_attendance` (used by `punch_fix.py`), `payroll_slip.month_summary`
(slip hook, salary report), the daily attendance workings report, `payroll_reprocess`, the
waive-off controller, and the one-off `alv291_attendance_fix` check. All take the new figure with
no code change of their own.

**Half-day leave** (`_judge_other_half`): not affected (proven). It never calls `charge_for`.

No reference to `alvoraa_reds` found by grep in `alvoraa_goals` or `hrms`. No appraisal or goal
code reads reds (inferred).

## 2. Interactions

- **Weekend doubling (ALV-752):** reds are never multiplied (proven). The new condition reads the
  band quarters after doubling; 0 doubled is still 0, so the answer is the same either way.
- **Contract and other no-marks staff:** reds are still set to 0 afterwards. They gain nothing.
- **Waive-off (slice 188):** the new red can be waived like any other. DTC has 0 waive-off records
  (proven), so none is disturbed; re-check before release. The window is 10 days (DTC setting is
  0, so the default). Of the 18 days, **5 are dated 15 Dec or later**; the other 13 can no longer
  be asked for in the portal.
- **Other tenants:** `aahr`, `alvoraa`, `demo`, `grace`, `teemac`, `tft`, and dev's `dev` and
  `amata.dev` have no rule set (proven). Only DTC on production. On dev test data,
  AK Jewellers on `ppj.dev` has the same bands.

## 3. Strategy

**Rung on the cost ladder: change existing code.** A setting cannot do it: removing the red from a
band would remove it for everyone. No new DocType, no flag, no shim, no migrate.

### `payroll_rules.py`, `charge_for()`

```python
# today
if late == "quarter":
    return max(1, band_quarters), 0
# proposed
if late == "quarter":
    return max(1, band_quarters), 1 if band_red and band_quarters > 0 else 0
```

`band_quarters > 0` is the same as `row.quarters_off > 0`. Its docstring changes to match.

### `payroll_rules.py`, `evaluate_day()`

- The "No red" sentence must only appear where no red is left:
  `if late == "quarter" and slab_red:` becomes
  `if late == "quarter" and slab_red and not int(row.quarters_off or 0):`
- One reason string (below), and the comment above the two-red block and the module docstring
  (lines 86-92), which say a late quarter never has a red.
- **The two-red block's code is not touched.** `late != "quarter"` stays.

### `day_marks.py`, `_ladder()`

Take the red from `charge_for` so the condition lives in one place:

```python
quarters, reds = charge_for(late, int(r.quarters_off or 0), bool(r.raises_red))   # was: quarters, _
...
else:
    raises_red = bool(reds)        # was: bool(r.raises_red) and late != "quarter"
```

The `marks` off and `late == "red"` branches stay as they are.

### The "Your day" card: the earlier problem is gone

The first draft found that one card step could not hold two red windows. Under this rule a late
quarter has at most one red window per step, because the 90-98.9% window no longer shows. Run in a
throw-away copy (proven):

| Arrives | Step | Red window shown |
|---|---|---|
| 11:01 | 1 quarter | 17:31-17:48 (the 65-68% band) |
| 11:01 | 2 quarters | 15:01-15:24 |
| 13:55 | 1 quarter | 20:25-20:30 |

No change to `dmWhere` or the card layout is needed.

### Words that change

| Where | Today | Proposed |
|---|---|---|
| `payroll_rules.py` ~953 | "Arrived N minutes after shift start, more than 30: at least a quarter of a day, and no red." | "Arrived N minutes after shift start, more than 30: at least a quarter of a day. Being late adds no red of its own." |
| `payroll_rules.py` ~1023 | "No red: the late quarter replaces the band's red." | same words, now only where the band took no quarters |
| `portal.js` ~13968 | " Arriving after 11:00 costs a quarter of a day and no red. Staying late does not win it back." | " Arriving after 11:00 costs a quarter of a day, with no red mark for being late. Staying late does not win it back." |
| `day_marks.py` | comments only | no words the employee sees |

The first change is needed because Meena's line would otherwise say "no red" and then "1 red".
`portal.js` needs a build and the asset version bump. No Hindi entry for these sentences was
found (grep). Old stored lines keep the old words until re-worked.

### Files

`payroll_rules.py`, `day_marks.py`, `public/js/ess/portal.js` (one string), the asset version,
and tests.

## 4. Past days (question 1)

The salary report and daily report work days out live. So the code change alone reaches back to
1 November.

| | A. All days (code only) | B. Only from a date you pick |
|---|---|---|
| Money for past days | Rs 2,300 from up to 15 people | none for days before the date |
| Code | as above | plus one date field on the Payroll Rule Set, read by the engine and the card |
| Migrate | no | yes, every site |
| Reprocess | for the 15 people, so screen and report agree | only if the date is earlier than the release day |

A date written into the code would be company-specific, which the project forbids. Hence a field.

**My recommendation: B.** Those days told the employee "no red", and 13 of the 18 can no longer be
asked for a waive-off. If you accept Rs 2,300 on past days, A is the smallest change.

**If a reprocess is needed (A, or B with an earlier date):**

- Without it, the employee's month screen reads the stored count (0) while the salary report
  charges 1. Money does not read the stored field (proven by grep).
- `payroll_reprocess.apply` accepts a list of employees, so it can be limited to the 15. It
  rewrites every verdict field for their days, so any other drift on those days lands too (**not
  checked**). Read the preview first.
- **The preview shows Rs 0 for this change.** Its money counts quarters only. Read the red columns.
- The on-screen button sits on a Payroll Entry and takes that entry's employees. Whether DTC has
  one to use is **not checked**; if not, it is run from the server.
- It skips submitted slips; DTC has none. It is a production write and needs your word.

With B and a date from the release day on, no reprocess is needed.

Also: DTC has 2 submitted "Red Value" Additional Salary records dated 30 Nov (Rs 200, Rs 400).
This change does not rewrite them; their origin is **not checked**.

## 5. Personas

| Who | Change |
|---|---|
| Employee | may get 1 red on a day over 30 min late **and** short enough that the band takes quarters |
| Manager | same waive-off rules |
| HR Manager | salary report red money slightly higher; under A, past months move |
| CXO | totals: about Rs 2,300 more under A |
| Attendance / payroll | reds only. Quarters, greens, holds, overtime do not move |
| Leaves, appraisals, goals, org | no change found |

## 6. Non-functional

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | one condition; no new query |
| Security | neutral | no new endpoint, permission or input |
| Reliability | neutral | pure arithmetic |
| Scalability | neutral | same work per day |
| Maintainability | improves slightly | the card takes its red from the engine's function for this case |
| Data integrity | A: degrades until reprocessed. B: neutral | stored against live |
| Compliance and privacy | privacy neutral. A: degrades. B: neutral | A adds a deduction after "no red" was shown. A question for counsel; I do not decide it |

## 7. Tests

I applied the proposed change to a throw-away copy and ran the database-free tests (proven):
`test_shift_hours_alv326` 29/29, `test_payroll_rules` 87/87, `test_overtime_091` 28/28,
`test_leave_063_engine` 23/23 all pass. (`test_payroll_month` and `test_odd_punch_held_alv351`
have errors only for tests that need the bench.)

**The four tests that failed under the first proposal all pass now:**

| Test in `test_shift_hours_alv326.py` | Why it passes | Verdict |
|---|---|---|
| `every_invented_day`, "35 late: 1 quarter, no red" | 94.2%, band takes no quarter | rule kept, test stays |
| same, "31 late, stays late" | 94.3% | stays |
| `one_minute_past_the_limit_is_a_quarter_and_no_red` | 94.8% | stays |
| `33_late_with_the_window_off_is_one_quarter` | band takes no red for it | stays |
| `a_late_quarter_on_a_red_band_says_no_red` | 90-98.9% band | stays |

(That is five rows: the first test has two of the failing cases.)

**`test_day_marks.py::test_alv326_forty_minutes_late_is_told_it_is_a_quarter`** will fail at line
522, which asserts no red window on any step (inferred: database test, not run; the throw-away
card run shows windows at 11:10, 17:40-17:57). **This is an intent Surbhi has revised, not a real
problem**: leaving in the 65-68% band now does cost a red, and the card must say so.

**Warning: no database-free test notices this change.** None has a late quarter landing in a band
that takes quarters. New tests are the only proof, all named ALV-815:

- over 30 late, 65-68%: 1 quarter, 1 red; and no "No red" line
- over 30 late, 40-44%: 2 quarters, 1 red
- over 30 late, early out, 90-98.9%: 1 quarter, **0** reds (guards the second red staying off)
- over 30 late, early out, quarter band: 1 red, not 2
- Contract: 0 reds
- the card shows the window in 65-68% and none in 90-98.9%

Each is to be broken on purpose once, to see it fail.

## 8. Parallel-work check

`git fetch` succeeded; `origin/dev` was `f8ad2925`, nothing new. `portal.js` is a hot file, and
unpushed branches since 22 Dec touch it elsewhere (slices 205, 209, ALV-789; inferred from commit
titles). None of the unpushed commits since 18 Dec touches the two Python files. One string only;
rebase just before bringing it in.

## Not checked

- Whether DTC's November salary has been paid. It matters under A.
- Whether DTC itself agrees: "no red" for a late quarter was built from their answers of 11 Nov
  (`docs/slices/alv-326-shift-hours/04-impact-and-strategy.md`).
- Counts come from stored fields; a live re-judge could differ on days edited since.
- No bench test run; no screen traced in a browser.
