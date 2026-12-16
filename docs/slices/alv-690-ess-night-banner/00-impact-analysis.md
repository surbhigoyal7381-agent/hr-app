# ALV-690 — impact analysis and strategy

**Bug.** An employee on an overnight shift sees no cost ladder, no green window and
no red window beside the check-in button. A day-shift colleague on the same tenant
sees all three.

**Status of this document.** Step 1 of the change process. No code written yet.

Everything below was read in source this session, on branch `fix/alv684-line704`
at `e33b3f6dc` (= `origin/dev`). Where I have not run something, it says so.

---

## 1. What is actually broken

The banner and the pay engine answer the same question from two different clocks.

```
                    SHIFT NUMBERS                     PUNCH NUMBERS
                    -------------                     -------------

  PAY ENGINE        payroll_rules_apply.prepare()     payroll_rules.punch_minutes()
  (correct)         _minutes(start_time) = 1230       next-morning 07:30 -> 1890
                    _minutes(end_time)   = 450          (adds 1440 per calendar day)
                    ALV-679: end < start -> +1440
                    => (1230, 1890)                   => both on the SHIFT-DAY clock
                                                         and they agree

  ESS BANNER        home_api._shift_today()           day_marks._mins()
  (broken)          returns the RAW strings           strips the date entirely
                    "20:30:00", "07:30:00"            next-morning 07:30 -> 450
                      |                                 |
                    day_marks.marks_today()             |
                    start = _mins(...) = 1230           |
                    end   = _mins(...) = 450  <---------+  both wrong, and wrong
                                                           in DIFFERENT directions
```

With `start = 1230` and `end = 450`:

| Consumer | Line | What happens today |
|---|---|---|
| `_ladder` | `day_marks.py:227` | `length = end - start` = **-780**, `if length <= 0: return None` — the whole ladder is dropped |
| `_green` | `day_marks.py:152` | measured on a backwards clock |
| `_red` | `day_marks.py:154` | measured on a backwards clock |
| `half_day_before` | `day_marks.py:142` | anchored on a backwards clock |

## 2. The trap the ticket did not see

ALV-690 proposed wrapping the shift end and stopping there. **That alone makes the
screen worse, not better.**

`_green` (`day_marks.py:347-351`) computes `after = end + NIGHT_GREEN_LATE_MINUTES`
and compares it with `last_out = _mins(checkin_rows[-1]["time"])`.

- Today: `end` 450, `after` 450+N, `last_out` 450. Wrong, but in range.
- Wrap the end only: `after` 1890+N, `last_out` still **450**. `450 >= 1920` is
  always False — **the night green could never be earned by anybody on a night
  shift.**

That is the exact failure the `prepare()` comment warns about: repairing the span
while leaving every other number on the old clock. Turning "no answer" into a
confidently wrong answer is worse than the bug.

**So the punches have to move onto the same clock as the shift.** The pieces are
already there and this is the good news: `home_api._checkin_rows` already selects
today's punches with `shift_day(r)` (ALV-402), so a night shift's next-morning
punch is **already in the list**. Each row's `time` is a full datetime string
(`"2026-12-16 07:30:00"`). Only `_mins` throws the date away.

## 3. The change

Three parts. One new helper, two call sites.

```
  payroll_rules.py   + shift_span(start, end)          <-- the ONE wrap
                       beside punch_minutes, which is
                       the clock it puts things on
                          |
          +---------------+----------------+
          |                                |
  payroll_rules_apply.prepare()      day_marks.marks_today()
  (replaces the inline wrap           (gains the wrap it never had)
   added by ALV-679)                        |
                                     punches put on the shift-day
                                     clock too, from `date_`
```

**`shift_span(start, end)` does one thing: puts the end on the same clock as the
start.** It does NOT answer "has this shift a length" — each caller keeps its own
guard, exactly as today.

Why not fold the "no length" guard in, as the ticket suggested: `prepare()`
deliberately keeps a zero-length shift at zero so the guard at
`payroll_rules_apply.py:797` still catches it. If the helper returned `None` for
zero length, `prepare()` would have to stop storing that shift at all — a real
behaviour change, in the engine, for no gain here. `<`, never `<=`, stays.

## 4. Cross-module impact

| Area | Reach |
|---|---|
| `payroll_rules.py` | one new function. Nothing existing changes |
| `payroll_rules_apply.py` | `prepare()` calls the helper instead of its own two lines. **Same numbers out** |
| `day_marks.py` | `marks_today` wraps the shift and the punches. This is the fix |
| `home_api.py` | **untouched.** `_shift_today` keeps returning raw strings; the minutes conversion is day_marks' job and that is where the wrap belongs |
| Engine, report, held days, punch fix | untouched |

Personas: **Employee** only — this is their screen. HR and CXO see nothing
different. The payslip, the register and the muster are unchanged.

The six other hand-written "ends next day" sites (`attendance_analytics.py:288`,
`org_figures.py:188`, `attendance_correction.py:2437`, `held_day.py:436`,
`punch_fix.py:273`, `punch_fix.py:826`, `shift_standard.py:183`) are **deliberately
left alone.** They disagree on what `start == end` means, so converting them is a
behaviour change per site, not a refactor. Ticket them separately.

## 5. Non-functional

| Dimension | Verdict |
|---|---|
| Performance | **Neutral.** No new query, no new row read. Arithmetic only |
| Security | **Neutral.** No permission check touched, no new field exposed |
| Reliability | **Improves.** One wrap instead of two, and the ladder stops silently vanishing |
| Scalability | **Neutral** |
| Maintainability | **Improves.** Two copies of the rule become one. Eight remain, named and ticketed |
| Data integrity | **Improves.** The banner and the payslip stop disagreeing about one shift |
| Compliance / privacy | **Neutral.** No personal data moves |

## 6. Risks

1. **The green/red windows become visible where they were absent.** A wrong window
   shown is worse than none. Mitigated by moving the punches onto the same clock —
   but it must be tested, not reasoned about.
2. **`day_marks._clock` wraps with `% 1440` on purpose** ("rather than printing
   25:30"). With a wrapped end it still prints `07:30`, which is right for a
   night shift but says nothing about which day. Leaving it: changing the words on
   screen needs the user's yes, and this ticket is about the missing ladder.
3. **Not checked, and it stays not checked until it runs:** whether the screen now
   shows the *right* ladder, not merely a ladder. The shared bench mounts a
   checkout that is months stale, so this needs CI plus a real look at the page.

## 7. Tests

New module, site-free where possible, mirroring `test_night_shift_length_alv679`:

- `shift_span` on a night shift, a day shift, a shift ending at midnight, a
  zero-length shift, and a `None` input
- `prepare()` still returns the identical tuple it does today (a guard against
  the refactor changing the engine)
- `marks_today` on a night shift returns a ladder, and the rungs are in shift-day
  minutes
- the night green is earned by a next-morning punch, and not earned by one too
  early — the regression this analysis exists to prevent
- a day shift is untouched

Each one break-tested: the fix removed, the test watched failing for the right
reason, the fix restored.
