# ALV-679 — senior architect review

**Final verdict (round 3): SHIP WITH FIXES.** The `>=` guard is right and proven. **Fix 2
should stay in this slice — you are not overruled — but it is not finished: on a shift that
does *not* cross midnight it turns a held day into a 0% day with a full day's quarters
charged.** One extra clause closes it, and one test is missing. Everything else is P3 or
below. Rounds 2 and 1 are kept below as the record.

**Where I looked, round 3.** Same worktree, HEAD `bba61277f`, `origin/dev` re-fetched and
still `bba61277f` — **nothing came in from anyone else**. Diff is still one source file.
**[proven]**

**What I ran** (same throwaway container, no bench, no site, no shared state):

| Command | Result |
|---|---|
| The five pure engine suites together | **Ran 191 tests … OK** — `test_night_shift_length_alv679` (24), `test_payroll_rules` (87), `test_overtime_091` (28), `test_overtime_settings_094` (23), `test_shift_hours_alv326` (29) |
| Mutant G — the `shift[1] >= 1440` clause removed | 1 failure, and it taught me something (below) |
| Seven confirmed-time shapes through the real `judge` | Output below |

No `expectedFailure` and no `skip` remains in the test file. **[proven, grepped.]**

## Round 3

### Your two direct questions

**`_minutes()` returns 0, not None, for `timedelta(0)`** — so the new branch does behave:

```
_minutes(timedelta(0)) = 0    _minutes('00:00:00') = 0    _minutes(None) = None
truthiness of timedelta(0): False
```

**[proven.]** The bug is exactly as described. The fixture helper was fixed to match
(`one_punch = confirmed_out is not None`, line 89), so the tests exercise the real shape
rather than a shape that could never occur. That detail is easy to miss and was not missed.

**Nothing else depends on a 00:00 confirmed time being read as absent.** I checked every
reader of the two fields: `payroll_slip.py:127`, `payroll_reprocess.py:65-66`,
`daily_attendance_workings.py:85` all just pass the row to `judge`, and
`day_change.py:152-154` only writes an audit line. `alv291_attendance_fix.py:525` branches
on `alvoraa_held_confirmed` alone, never on the time. There is no stored state keyed on it
— `write_verdict` stores the verdict, not the input. **[proven, read all six.]**

### The challenge on fix 2 — you are not overruled, but it is incomplete

**Keep it in the slice.** My reasons, which are not the same as yours:

- Without it, **the ordinary night-shift case cannot be released at all.** HR confirming
  "left at midnight" after a 20:30 start is the most natural thing to type on this very
  shift, and until fix 2 the day silently stayed held. Shipping ALV-679 without it would
  mean shipping a fix that still fails on the shape it exists to serve. That is a
  different thing from M1, which cannot reach any live tenant.
- It is in the line this slice already rewrites, and the test and the break-test come free
  with the ones already written.

**But it is not finished.** Measured, through the real `judge`, with the time in the shape
the database returns (`timedelta(0)`):

```
NIGHT     (1230,1890)  confirmed 00:00 -> held False  31.8%  3 quarters  early True   correct
MIDNIGHT  (960,1440)   confirmed 00:00 -> held False  93.8%  0 quarters  early False  correct
OFFICE    (570,1110)   confirmed 00:00 -> held False   0.0%  4 QUARTERS  early True   WRONG
-- controls
OFFICE    nothing confirmed          -> held True   (unchanged, correct)
NIGHT     nothing confirmed          -> held True   (unchanged, correct)
```

**[proven, my own run.]**

**P2 · Major. `payroll_rules_apply.py:863`.** On a 09:30–18:30 shift `shift[1]` is 1110, so
the guard is False and a confirmed 00:00 stays at minute 0. `last_out` 0 against `first_in`
570 gives a span of zero: **0% of the shift and the full slab — a whole day's pay charged.**
Before fix 2 that day stayed **held**, which is visible and recoverable. This is B1's exact
shape — a silent wrong deduction replacing a visible hold — reached by the very input fix 2
is about, and it is this slice that opens it.

**The safe reading is free.** A confirmed time can **never** pay a green or overtime:
`payroll_rules.py:777` sets `typed_out = True` for every confirmed time, and both the night
green (`:1003`) and the overtime (`:982`) refuse it. Measured:

```
OFFICE  confirmed 23:30            -> 100.0%  greens 0  overtime 0
NIGHT   confirmed 09:00 (wrapped)  -> 100.0%  greens 0  overtime 0
```

**[proven.]** So reading 00:00 as *midnight at the end of the day* can only ever raise the
percentage to a cap of 100. It cannot create a payment. That is why the fear behind my own
round-2 guard does not apply to this one value.

**Recommended fix — one clause:**

```python
if confirmed_out is not None and confirmed_out < shift[0] \
        and (shift[1] >= 1440 or confirmed_out == 0):
    confirmed_out += 1440
```

A day shift confirmed 00:00 then reads 1440: 100% capped, no green, no overtime, nothing
charged. An equally acceptable alternative is to set `confirmed_out = None` on a
non-crossing shift so the day **stays held**; I prefer the wrap, because 00:00 on a
mandatory field is a deliberate entry and "held for ever" helps nobody. Either beats
charging a day.

**Deliberately NOT in scope:** the *other* nonsense early time on a day shift — a confirmed
08:00 on a 09:30 shift still gives 0% and four quarters, exactly as it does on `main`
today. Fix 2 does not touch it. Its own ticket.

**Missing test.** There is no `OFFICE` + confirmed `00:00` case. The file has
`OFFICE` + `08:00` and `MIDNIGHT` + `00:00`, which is precisely the pair that leaves the
regressing combination uncovered. One test, and it should fail if the clause above is
removed.

### Test honesty — and a correction of my own suspicion

I suspected three assertions in `test_a_day_shift_confirmed_time_is_never_pushed_past_midnight`
were hollow. I ran mutant G (the `shift[1]` clause removed) rather than trusting the
suspicion, and **I was wrong about one of them:**

```
AssertionError: '32:00' unexpectedly found in 'Check-out missing and confirmed afterwards
as 32:00. ... Present 1350 of 540 shift minutes, 100.0% of the shift.'
```

`payroll_rules.py:783` prints the confirmed time without `% 24`, so `assertNotIn("32:00",
…)` really does bite. Good assertion; I withdraw the doubt.

**Two of the four still cannot fail. [proven.]** `assertEqual(v.overtime_quarters, 0)` and
`assertEqual(v.greens, 0)` hold whatever the guard does, because `typed_out` already
refuses both — see the measurements above. So the docstring's claim, that a bad guard would
"read as hours of overtime and a green", **is not true of this engine**. The harm a bad
guard really does is in the mutant's own output — *"Present 1350 of 540 shift minutes,
100.0%"*, a short day read as a full one — and **that is not asserted at all**.

**P3 · Minor.** Replace the green/overtime pair with one assertion that bites, e.g.
`assertNotEqual(v.attendance_percent, 100.0)`, and correct the docstring. Two assertions
that cannot fail, sitting under a docstring that names the wrong danger, is how a reader
comes to believe a risk is covered when it is not.

### The `>=` guard — confirmed

`payroll_rules_apply.py:863` reads `shift[1] >= 1440` and the comment explains why, in the
right place. `test_the_shift_end_is_exactly_1440` pins the tuple at `(960, 1440)` and
`test_a_confirmed_midnight_leaving_is_a_full_day` and
`test_a_confirmed_midnight_leaving_as_the_database_returns_it` cover both the string and the
`timedelta` shape. My round-2 P2 is closed. **[proven: 24 tests pass; the measurements
above.]**

### The round-3 production answers

| Item | Now |
|---|---|
| Overtime bands 25/45/65% → 1/2/4 quarters | Corrected in the fixture; `test_each_overtime_band_pays_its_own_quarters` walks all three. The round-2 `[ASSUMPTION]` is discharged |
| `green_eligibility_field = dtc_green_eligibility`, `night_green_for_everyone = 0` | Addressed properly: the DTC tests now carry an `ELIGIBLE` and an `INELIGIBLE` employee, and `test_the_night_green_needs_dtcs_green_eligibility_field` asserts the green turns off while the overtime does not. That is the right shape — it would catch someone wiring eligibility into the wrong branch |
| `overtime_green_rule` | Still **not on your measured list** and still asserted on. It is now pinned twice (`…replaces_the_green`, `…is_NOT_replaced`). Read it off the tenant or label it — **the round-2 minor stands** |
| No shift ends exactly at midnight on DTC | Matches my judgement: round-2 P2 was latent, not live |

### Still open, unchanged

**P3** — the reason text reads "31:20" on every DTC night day (`payroll_rules.py:300-301`),
now certain because `count_shift_hours_only = 1`; and `:783` prints "32:00" the same way, as
mutant G just showed. Both want `% 24`, as `:1013` already does. **Separate ticket** — the
string is shared with day shifts.
**P3** — the home ladder is still blank for a night shift (`day_marks.py:227`). Separate
ticket, as agreed.

### The dev push

My round-2 answer stands unchanged: **CI on the dev push is an acceptable gate**, with the
two conditions you have accepted. Nothing in round 3 changes that — the diff is still four
lines plus one word in one module, and the pure side is now 191 tests I have watched pass.

## Final summary

| # | Rank | Finding |
|---|---|---|
| 1 | **P2** | A confirmed **00:00** on a shift that does not cross midnight: 0% and four quarters, where the day used to be held. One clause, plus one test |
| 2 | **P3** | Two assertions that cannot fail, under a docstring naming a danger this engine cannot have |
| 3 | **P3** | `overtime_green_rule` still assumed in a fixture named after a real tenant |
| 4 | **P3** | "31:20" / "32:00" in the stored reason text — separate ticket |
| 5 | **P3** | Night-shift home ladder still blank — separate ticket |

Fix 1 and 2 are both sound, the arithmetic is right in every shape I could construct, and
there is **no finding left that could cost anybody money on DTC this week** — the 29 rows
are odd-count and have no confirmed time, and no shift there ends at midnight.

**Confidence.** Proven by me: the diff, 191 tests, mutant G, `_minutes(timedelta(0))`, the
seven confirmed-time shapes, the `typed_out` block, all six readers of the two confirm
fields. Taken on trust and **not checked by me**: every production figure, including the
corrected band table and the eligibility field. Not run: the full app suite and every
site-bound test — covered by the two conditions.

**Subtract pass.** I wrote and then deleted a sixth finding — that the `>=` guard should be
replaced by a stored "this shift crosses midnight" flag on the tuple. It would be a fourth
element on a tuple read in three places to save one comparison. The comparison is correct
and documented. Nothing to build.

---

# Round 2

**Round 2 verdict: SHIP WITH FIXES.** B1 is closed and I proved it both ways. One new
fault of the same family is left — a shift ending **exactly** at midnight still slips past
the new guard — and the fix is one character, already proven safe against all 105 tests.
Round 1's `BLOCK` is kept below as the record.

**Where I looked, round 2.** Same worktree
`/Users/mac/hr-app/.claude/worktrees/alv-679-night-shift-length`, HEAD `bba61277f`,
`origin/dev` re-fetched and still `bba61277f` — **nothing came in from anyone else**. The
working diff is now 34 insertions, 2 deletions, **one file**. **[proven]**

**One correction to the handoff.** The brief says the wrap went into `evaluate_attendance`.
It did not — it is in **`judge`**, at `payroll_rules_apply.py:863`, which is where I asked
for it and where the read lives. The source wins; the brief's function name is wrong.
Nothing turns on it, but say it right in the ticket.

## Round 2: what I checked, and what I found

### B1 is closed — proven in both directions

`payroll_rules_apply.py:863` carries the guard exactly as specified, `shift[1] > 1440` and
all. I ran the real `judge` on the real tuple for seven shapes:

```
-- night shift, confirmed AFTER midnight (the blocker)
  NIGHT    (1230, 1890)  confirmed 07:30 -> percent 100.0  quarters 0  early False
-- night shift, confirmed BEFORE midnight (the other direction)
  NIGHT    (1230, 1890)  confirmed 23:00 -> percent  22.7  quarters 3  early True
  NIGHT    (1230, 1890)  confirmed 22:00 -> percent  13.6  quarters 4  early True
-- night shift, confirmed exactly at the shift start
  NIGHT    (1230, 1890)  confirmed 20:30 -> percent   0.0  quarters 4  early True
-- day shift, nonsense early confirmed time
  OFFICE   (570, 1110)   confirmed 08:00 -> percent   0.0  quarters 4  early True
```

**[proven — my own run against the worktree code.]**

- **After midnight:** 100%, nothing charged. The blocker is gone.
- **Before midnight:** 23:00 is *not* wrapped and gives 150 of 660 minutes = 22.7% with
  three quarters off. That is the right answer, and it is the direction a careless `%
  1440` or an unconditional wrap would have ruined. The guard holds both ways.
- **Exactly at the shift start:** 0% and the full slab. Not wrapped, which is right — an
  out time equal to the in time means no minutes were worked.
- **Day shift, nonsense 08:00:** 0%, four quarters, and **no** 1920 and no phantom
  overtime. Identical to today's behaviour, which is what the guard was for.

Eighteen tests in the slice file and 87 in `test_payroll_rules` — **105, all pass under my
own run** (`Ran 105 tests … OK`). The four B1 tests assert the right things: 100% and zero
quarters after midnight, zero extra day on a special day, and the day-shift trap asserts
`overtime_quarters == 0`, `greens == 0` and that no reason line contains "32:00". That
last one is a good test: it names the exact wrong string the bad fix would print.

### New: P2 — a shift ending exactly at midnight still slips the guard

**P2 · Major · money · one-character fix · not live today.**

`payroll_rules_apply.py:863`, the condition `shift[1] > 1440`.

A Shift Type of **16:00 – 00:00** is legal in Frappe (start differs from end) and is the
commonest evening-shift shape there is. `prepare()` wraps its end from 0 to **1440** —
which is not *greater* than 1440. So the guard is False, and a confirmed out time of
00:00 stays at minute 0:

```
MIDNIGHT  (960, 1440)  confirmed 00:00 -> percent  0.0  quarters 4  early True
MIDNIGHT  (960, 1440)  confirmed 23:30 -> percent 87.5  quarters 1  early True
```

**[proven.]** The 00:00 row is B1 again, one shift type away: a full evening shift priced
at nought per cent with the whole slab charged.

**Not live.** DTC's only overnight Shift Type is `NOIDA - 8:30 PM - 7:30 AM`
(`00-bug.md:47`, measured on the tenant) **[not re-checked by me]**, and DTC is the only
tenant with an enabled rule set (`payroll_rules_apply.py:937-939` says so in as many
words) **[proven, read]**. So nothing can hit it this week. It becomes live the day
somebody creates a 16:00–00:00 shift, which costs one person one minute.

**Fix: `>=` instead of `>`.** I tried it and measured it:

```
MIDNIGHT  (960, 1440)  confirmed 00:00 -> percent 93.8  quarters 0  early False   (correct)
```

and **all 105 existing tests still pass**, including the day-shift trap. **[proven — I ran
the variant.]** The only shift that could reach 1440 *without* wrapping is one whose stored
`end_time` is literally `24:00:00`, which Frappe's Time control does not produce. So `>=`
is safe in every shape the product can create.

One test: the `MIDNIGHT` row above, asserting 100% (or 93.8% for a late arrival) rather
than 0%.

### M1 — agreed, a separate ticket is the right call

DTC runs **`Percent of shift`**, so the clock-basis collapse cannot reach it, and DTC is
the only tenant with a rule set switched on. **Widening this fix would be scope creep and
I would push back on it.** Raise the ticket, and put round 1's measured numbers in it so
nobody has to rediscover them: bands 23:00/00:00/01:00 worth 1/2/3 quarters pay **0** for
a night out at 08:29 and **3** at 08:30, where a day shift at the same wall-clock times
pays 0 and 1.

### Closed by the production answers

| Round 1 | Now |
|---|---|
| **m3** late window on a night shift | **Closed.** Both late-window fields are empty at DTC |
| **m4** days that stop being held with no HR step | **Closed.** All 29 rows have an odd counted scan count, so each one still needs an approval |
| **m1** no night test for shift hours only | **Closed, and it mattered** — `count_shift_hours_only` is **1** at DTC, so every night-shift day goes through the clip. `test_a_worked_night_counts_shift_hours_only_of_660` now pins exactly the 97.0% I worked out by hand |
| **B1 exposure** | **None today.** No row of the 29 has `alvoraa_confirmed_out_time` set. It would have bitten on the first confirmation — which is what was about to happen |
| **n2** comment length | **Done.** Nineteen lines down to twelve, and the new comment on the second fix earns its length: it names the wrong fix as well as the right one |

### Still open from round 1

- **m2 — the reason text now reads "31:20" on every DTC night day.** With
  `count_shift_hours_only = 1` this is no longer a maybe: every night-shift day stores
  *"Only time inside the shift counts, from 20:30 to **31:20**"* in `alvoraa_rules_why`,
  which is the text a disputed payslip is answered with. Round 3's test asserts only the
  `"Counted 640 of 660 minutes, 97.0%"` prefix, so it pins neither spelling. The fix is
  `% 24` on the two hour figures at `payroll_rules.py:300-301`, exactly as the overtime
  line already does at `:1013`. **P3, and a separate ticket** — that string is shared with
  day shifts, so it is not this slice's to change.
- **m5 — the home ladder is still blank for a night shift** while the payslip now judges
  the day (`day_marks.py:227`). Separate ticket, as agreed. **P3.**

### New minor: the DTC fixture claims more than was measured

**P3 · Minor.** `TestUnderDtcsOwnRuleSet` is introduced as "DTC's rule set as measured on
the tenant", and its comment says *"Every setting the coordinator listed is as given"* —
true, and that is the problem. Two values in it were **not** on that list:

- the overtime band table (10% of shift, one quarter) — honestly marked `[ASSUMPTION]`;
- **`overtime_green_rule = OVERTIME_REPLACES_NIGHT_GREEN`** — not marked at all, and
  `test_a_night_worked_past_the_end_pays_overtime_not_the_green` asserts `greens == 0`
  purely on the strength of it. If DTC in fact pays the night green *alongside* overtime,
  that assertion pins the wrong behaviour under a class name that says it is DTC's.

Either read those two off the tenant, or say in the docstring that they are assumed. A
fixture named after a real tenant is read as fact. **[proven, read the file.]**

## The full suite — my plain answer

**CI on the dev push is an acceptable gate. I do not hold that a stack must be built
first.** Three reasons:

1. The change is four lines in one module. No new field, no migration, no patch, no
   permission, no query, no hook, no dependency. **[proven — the diff is one file.]**
2. Everything pure is covered and I watched it pass: 105 tests, including the pin that
   proves a day shift's whole verdict is byte-identical.
3. What is left is only reachable with a site — `test_break_and_reason_alv328`,
   `test_midnight_punch_alv402`, `test_typed_punch_pay_alv492`, and the punch_fix /
   held_day approval tests. **CI on a fresh site is a better gate for those than a
   hand-built stack**, which would mount one branch on one developer's data.

Two conditions, and they are not optional:

- **Nobody approves one of the 29 DTC requests until CI on `dev` is green.**
  `_engine_must_agree` is the live path and no test I could run exercises a real approval.
- **If any attendance, punch-fix or payroll module fails in CI, treat it as this slice's
  failure**, and wait for the run to finish before pushing again
  (`feedback-wait-for-ci-before-next-push`).

## Round 2 answers, in order

| Asked | Answer |
|---|---|
| Does the new wrap close B1 completely? | **Yes** — 100% and zero quarters, measured, on both the plain and the DTC rule set |
| Does the guard hold in both directions? | **Yes for a night shift confirmed before and after midnight, and yes for a day shift with a nonsense early time** — all three measured above. **No for a shift ending exactly at midnight** — the new P2 |
| Is a separate ticket right for M1? | **Yes.** Agreed, with the numbers carried over |
| Is CI an acceptable gate? | **Yes, with the two conditions above** |

## Confidence, round 2

- **Proven by me:** the fix location and its exact text; 105 tests pass; seven confirmed-
  time shapes; the exactly-midnight hole; that `>=` fixes it and breaks nothing.
- **Taken on trust:** every production figure in the brief — the basis, the four settings,
  the 29 odd counts, the empty confirmed times. I ran nothing against `dtc.alvoraa.co` and
  was told not to. They are consistent with everything I can see in the code, and I have no
  reason to doubt them; they are simply **not checked by me**.
- **Still not run:** the full app suite and every site-bound test. See above for why I
  accept CI as the gate.
- **Subtract pass:** I dropped one finding before writing it — that the `>=` change might
  disturb a shift stored with `end_time = 24:00:00`. I traced it: Frappe's Time control
  cannot produce that value, so the case needs a direct database edit and is not worth a
  line.

---

# Round 1 — the BLOCK, kept as the record

**Verdict: BLOCK.** The shift end now runs on the punch clock, and that part is right and
well proven — but **HR's "Confirmed Out Time" still runs on the old 0–1440 clock, so a
night-shift day that HR confirms is now judged at 0% and charged a full day's quarters
(a whole extra day on a special day).** That is one more two-line wrap in the same
function, and the slice is otherwise ready.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv-679-night-shift-length`,
branch `alv-679-night-shift-length`, HEAD `bba61277f` plus the uncommitted change in
`payroll_rules_apply.py` and the new test file. I fetched `origin/dev`: it is still at
`bba61277f`, so **nothing came in from another session** and `payroll_rules.py` /
`payroll_rules_apply.py` have no incoming diff. **[proven]**

**What I ran myself** (throwaway `docker run --rm --network none`, image
`ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf`, this worktree's `alvoraa_portal`
mounted read only, no database, no bench, no shared container):

| Command | Result |
|---|---|
| `test_night_shift_length_alv679` | **Ran 9 tests … OK** |
| `test_payroll_rules` | **Ran 87 tests … OK** (the report's figure, re-run by me) |
| `test_overtime_091` | Ran 28 … OK |
| `test_overtime_settings_094` | Ran 23 … OK |
| `test_shift_hours_alv326` | Ran 29 … OK |
| `test_typed_punch_pay_alv492`, `test_midnight_punch_alv402` | **Could not run** — `RuntimeError: object is not bound` at import (they need a site) |
| Mutant B (prepare change removed, `% 1440` on the span) | **4 of 9 fail**, exactly the four the test report names |
| `bench run-tests --app alvoraa_portal` | **Not run.** No bench was built on this branch |

Everything below is labelled **[proven]** (I read the line or ran the command and saw the
output), **[inferred]**, or **[not checked]**.

---

## P1 — BLOCK

### B1. HR's confirmed out time is on the old clock, so a confirmed night-shift day pays 0% and is charged four quarters

**P1 · Blocker · money.**

`payroll_rules_apply.py:866-868`

```python
if (attendance.get("alvoraa_held_confirmed")
        and attendance.get("alvoraa_confirmed_out_time")):
    confirmed_out = _minutes(attendance.get("alvoraa_confirmed_out_time"))
```

`alvoraa_confirmed_out_time` is a **Time** Custom Field (`payroll_fields.py:62-70`,
`allow_on_submit: 1`, shown whenever `alvoraa_held` is 1). `_minutes`
(`payroll_rules_apply.py:89-100`) puts it on the 0–1440 clock. The shift end is now on the
extended clock. They are two different clocks, and this is the one input to the verdict
that the fix did not move. **[proven, read]**

**Failure scenario.** Updesh (`HR-EMP-00402`), `NOIDA - 8:30 PM - 7:30 AM`, one evening
scan at 20:30 and no morning scan — the commonest shape on DTC
(`dtc-noida-three-people-never-scan-out`). The day is held. HR opens the Attendance in the
Desk — which is exactly what `_engine_must_agree`'s own message tells them to do — ticks
**Out Time Confirmed** and types **07:30**.

`confirmed_out` = 450. `evaluate_day` takes it as `last_out` on a day whose
`shift_start` is 1230 and `shift_end` is 1890:

```
NIGHT confirmed_out=450 -> held False  percent 0.0  slab_q 4  early True  credit 0.0
   * Check-out missing and confirmed afterwards as 07:30. The day is measured from that time, not paid in full.
   * Present 0 of 660 shift minutes, 0.0% of the shift.
   * Left 1440 minutes before shift end.
   * Slab 0-20%: 4 quarter(s) off, no red.
SPECIAL DAY -> percent 0.0  slab_q 8  credit -1.0
DAY (control) confirmed_out=18:00 -> percent 94.4  slab_q 0  credit 1.0
```

**[proven** — I ran `evaluate_day` on the real worktree code with these inputs; output
above verbatim.**]**

**Why that is wrong.** The man worked the whole night, HR said so, and the engine prices
the day at nought per cent, with a reason line that reads *"Left 1440 minutes before shift
end."* On a special day `day_credit` is **−1.0**: a whole extra day of pay comes off
(`payroll_rules.py:386`). And it is not only a stored flag — `payroll_slip.month_summary`
calls `judge` live on every day (`payroll_slip.py:127-129`), so the figure goes straight
onto the slip.

**This is the exact fault class the diff's own comment says it avoided** ("A held day
would have become a wrongly paid one"). It was avoided for the punches and missed for the
one time a person types.

**Before the fix this could not bite** — the no-length guard returned first — so the fix
is what opens it. Ranked Blocker rather than Major for that reason: the slice turns a
visible block into a silent wrong deduction.

**Smallest fix** — in `judge`, beside the read, so it is still "one clock, fixed where the
data enters":

```python
confirmed_out = _minutes(attendance.get("alvoraa_confirmed_out_time"))
# ALV-679: a Time field cannot hold 31:30, so a night shift's confirmed out time
# arrives on the 0-1440 clock. Put it on the punch clock, as the shift end is.
if confirmed_out is not None and shift[1] > 1440 and confirmed_out < shift[0]:
    confirmed_out += 1440
```

`shift[1] > 1440` matters: without it, a nonsense 08:00 confirmed out time on a 09:30
day shift would be pushed to 1920 and read as twelve hours of overtime. **Please do not
reuse the bare `end < start` shape here.**

Needs one test: the probe above, asserting 100% and `held False`, plus the day-shift
control.

---

## P2 — Major

### M1. On the `Clock time` band basis a night shift jumps straight to the top overtime band

**P2 · Major · money · needs a decision.**

`payroll_rules.py:493-525`. With the default basis the band values are absolute clock
minutes; the only shift-relative guard is `last_out < shift_end + 60`. Measured on the
real code with bands 23:00 / 00:00 / 01:00 worth 1 / 2 / 3 quarters:

```
night out 07:29 -> 0 quarters      DAY out 18:30 -> 0
night out 08:29 -> 0 quarters      DAY out 20:30 -> 0
night out 08:30 -> 3 quarters      DAY out 23:00 -> 1
night out 09:20 -> 3 quarters      DAY out 01:00 -> 3
```

**[proven]** — the gradient collapses. A night-shift worker who scans out at 08:30, one
minute past the one-hour floor, is paid the **maximum** band; a day-shift worker at the
same wall-clock time is paid one third of it. Before the fix no night-shift day reached
this code at all.

Slice 094's own review says *"Removing [the Clock time basis] would change DTC's live
bands"* (`docs/slices/094-overtime-settings/05-review.md:339`), which reads as DTC running
the clock basis in production. **[inferred — I did not query DTC and was told not to.]**
The basis is one setting per company, shared with every day shift, so it cannot be fixed
for the night shift by configuration alone.

**Must know (holds the verdict at P2, not higher):** which basis is on DTC's rule set, and
are its bands before 07:30? If the basis is `Minutes after shift end` or `Percent of
shift`, this is a non-issue and I will drop it. If it is `Clock time`, somebody needs to
accept in writing that a night-shift day pays the top band from 08:30, or the band table
needs a decision before deploy. Owner: `hrms-business-analyst` for the rule, Surbhi for
the call.

Nothing in the new test set covers this: the fixture uses
`OVERTIME_BASIS_AFTER_SHIFT`, not the default clock basis
(`test_night_shift_length_alv679.py`, `rule_set()`). **[proven, read]**

### M2. `bench run-tests --app alvoraa_portal` has not been run on this branch

**P2 · Major · release condition, not a correctness Blocker.**

My judgement, asked for explicitly: **acceptable as evidence for the engine arithmetic,
not acceptable as the last word before a dev push.**

- For the arithmetic it is enough. Every consumer of the tuple that is pure Python is
  covered by the 176 tests I ran and watched pass, and the mutant run proves the new
  tests have force.
- It is **not** enough for the two behaviours this diff changes that only site tests
  exercise: `breaks_by_day` (covered by `test_break_and_reason_alv328`, site-bound) and
  `_engine_must_agree` on a real approval (punch_fix / held_day tests). Those must run on
  a stack built from this branch before the push to dev. Two neighbour modules —
  `test_midnight_punch_alv402` and `test_typed_punch_pay_alv492` — would not even import
  without a site. **[proven: `RuntimeError: object is not bound`.]**

Since B1 needs a code change anyway, the suite run should come after it.

---

## P3 — Minor

**m1. No night-shift test for `shift_hours_only` — the branch the impact analysis itself
named as the 0% danger.** The fixture's `rule_set()` sets no `count_shift_hours_only`, so
`ctx["shift_hours_only"]` is False in all nine tests. **[proven, read.]** I checked the
behaviour by hand and **it is correct** — 20:40 to 07:20 scores `Counted 640 of 660
minutes, 97.0%` **[proven]** — so this is a missing pin, not a defect. One line in the
existing night test would hold it.

**m2. The reason text reads "31:20".** Same run: *"Only time inside the shift counts, from
20:40 to **31:20**."* (`payroll_rules.py:297-301`). That string is stored in
`alvoraa_rules_why` and is what a disputed payslip is answered with. `% 24` is applied in
the overtime line (`:1013`) and not here. Only reachable with shift hours only.

**m3. A late window after midnight can never apply to a night shift.** `_window_applies`
(`payroll_rules.py:563-584`) returns `window_from > shift_start + grace`. Measured on a
20:30 shift: an 11:00–11:30 window → False, a 21:00–21:30 window → True, a 00:30–01:00
window (stored as minute 30) → **False**. **[proven.]** So the window is skipped, nobody
is charged, and the engine fails safe — which answers the brief's question 3. Nothing in
the diff changes it, because `shift_start` was not touched. Raise only if DTC ever want a
late window on a night shift.

**m4. Some of the 29 DTC days will stop being held and start being deducted, with no HR
step.** Q3 of the impact analysis is right that the stored flag is stale until an approval
— but `month_summary` judges live, so a night-shift day with an **even** punch count (say
20:30 and 23:00) changes from *held, neither paid nor deducted* to *34%, three or four
quarters off* the moment the code lands. That outcome is **correct** by the rules; it is
the lack of an HR step that needs naming. No money moves today — DTC has issued zero
Salary Slips (`dtc-runs-no-payroll-from-alvora`, 11 Dec) **[not checked in the database]**.
**Ask before deploy: of the 29 rows, how many have an even punch count?** One read-only
query.

**m5. The employee's phone still shows nothing.** `day_marks.py:227` returns None when
`end - start <= 0`, so Updesh's home ladder stays blank while his payslip is now judged
**[proven, read]**. The green text itself is fine — `_green` adds the late minutes to the
raw end and prints a clock time, which comes out right by accident
(`day_marks.py:344`) **[proven, read]**. Agreed as a separate ticket in the analysis; keep
it ranked, do not let it vanish.

---

## P4 — Nits

<details>
<summary>Three, none of them blocking</summary>

**n1.** `test_break_and_reason_alv328.test_alv328_leave_and_night_shifts_get_no_break`
asserts only `SHIFT = "ALV328 10-19"` (a day shift) and `"No such shift"`. There is no
night shift anywhere in it **[proven, read]**. The name and the docstring ("the engine's
held night shift") were always wrong, and after this fix the premise is wrong twice over.
Its assertions still hold, so it does not fail **[inferred — not run, needs a site]**.
Rename to `..._leave_and_an_unknown_shift_get_no_break` and drop the night wording. The
real night case is now covered by `test_breaks_are_measured_on_a_night_shift`.

**n2.** Nineteen lines of comment for a two-line change, three of them re-telling what
`00-bug.md` already says. The middle paragraph (why not `% 1440`) is the one worth
keeping. Same in `breaks_by_day`: six lines where two would do, and the sentence about the
Daily Attendance Workings report belongs in that report, not here.

**n3.** `_clock()` in the workings report renders a 07:30 night out-time as "31:30"
(`daily_attendance_workings.py:249-253`). Pre-existing since ALV-402 — punch minutes
already ran past 1440 — and out of scope here.

</details>

---

## Acceptance check

There is no functional spec for this slice, so I walked `00-bug.md`'s five questions and
the brief's own five.

| Asked | Verdict | Evidence |
|---|---|---|
| Q1 Is line 720 the only plain subtraction? | **Met** | The table in §1 of the analysis is right. I re-grepped: three readers of `ctx["shifts"]` (`payroll_rules_apply.py:795, 835`, `daily_attendance_workings.py:102`) and **one** production caller of `evaluate_day` (`payroll_rules_apply.py:872`). **[proven]** |
| Q2 What else consumes the span; does a day shift move? | **Met** | `test_a_day_shift_keeps_its_exact_numbers_and_verdict` compares the whole `vars()`; it fails under the always-wrap mutant. The guard runs only when `end < start`, so a day shift is byte-identical. **[proven]** |
| Q3 What re-evaluates the 29 days? | **Partial** | Correct as written, but see **m4** — the live slip does not wait for the stored flag, and some rows become deducted rather than held |
| Q4 Does a stored value depend on the old answer? | **Partial** | `working_hours` and the stored verdict are handled. The Attendance Deduction question is still open and still **[not checked]** |
| Q5 24-hour shift | **Met** | `<` not `<=`; `test_a_shift_with_no_length_is_still_held` fails under the `<=` mutant. **[proven]** |
| Brief 1 Is `prepare()` the right place, and complete? | **Right place, NOT complete** | Right place — see the table below. Incomplete — **B1** |
| Brief 2 Anything compared against a value not on the punch clock? | **One: `alvoraa_confirmed_out_time`** | **B1**. The band table is safe: clock-basis rows carry a `next_day` tick worth 1440 (`payroll_rules_apply.py:156`) **[proven, read]** |
| Brief 3 The late window | **Behaves, fails safe** | **m3**, measured |
| Brief 4 `_judge_other_half`'s half length | **Correct** | `(1890 − 1230) / 2 = 330` on the same clock as the punches; `_worked_percent` clips to the full shift and measures against the half, exactly as it does for a day shift (`payroll_rules.py:612`) **[proven, read]** |
| Brief 5 Is test 2 honest? | **Yes, and I proved it** | Under mutant B it fails on `greens: 1 != 0` — `shift_end` stays 450, the 1890 punch clears `450 + 60`, so the night green is paid. It fails for the right reason, not an unrelated one. **[proven: 4 of 9 fail under B, including this one]** |

### Every reader of the tuple, as asked

| Reader | An end above 1440 is… | Why |
|---|---|---|
| `evaluate_day` span and `_worked_percent` denominator (`:720, 846`) | **correct** | 660 minutes, measured against punches on the same clock |
| `early_departure` (`:824`) | **correct** | 1890 vs a 1890 punch; proven by the trap test |
| night green (`:1003`) and overtime floor (`:987`) | **correct** | `shift_end + 60` = 1950; proven both ways |
| `overtime_band_edges` after-shift and percent bases (`:486-488`) | **correct** | Relative to the end |
| `overtime_band_edges` **clock** basis (`:489`) | **harmless but degenerate** | **M1** — the bands sit behind the shift end |
| `_worked_percent` with shift hours only (`:279`) | **correct** | Clips to `min(last_out, 1890)`; 97.0% measured. Text reads 31:20 — **m2** |
| `_judge_other_half` (`:612`) | **correct** | Half of 660 |
| `breaks_by_day` guard and clip (`:803, 816`) | **correct** | The guard now means only start == end; break measured, test proves it |
| Daily Attendance Workings length (`:102`) | **correct** | Shows 660 where it showed blank |
| late window (`_window_applies`) | **unaffected** | Reads `shift_start` only |
| `confirmed_out` into `evaluate_day` | **WRONG** | **B1** |
| `day_marks` home ladder | **unaffected** | Does not read the tuple; still blank — **m5** |

---

## NFR and the seven dimensions

| Budget / dimension | Analysis claimed | My finding | Pass |
|---|---|---|---|
| Query count | Neutral, no new query | Confirmed — one integer compare inside an existing loop over Shift Types **[proven, read]** | Pass |
| Performance | Neutral | Same | Pass |
| Security | Neutral | No endpoint, no permission, no `ignore_permissions`, no SQL; the diff is two files **[proven]** | Pass |
| Reliability | Improves | Agreed for the punch route. **Degrades on the confirm route** — a wrong figure where there used to be a safe hold (B1) | **Fail until B1** |
| Scalability | Neutral | Same | Pass |
| Maintainability | Improves | Agreed — one normalisation at the entry, one false comment removed. Nineteen comment lines is more than the change needs (n2) | Pass |
| Data integrity | Improves, one watch | Agreed, plus a second watch the analysis did not name: held → deducted with no HR step (m4) | Pass with m4 |
| Compliance / privacy | Neutral | **Genuinely neutral, and I checked rather than assumed**: no new field in `payroll_fields.py`, no logger call added, no personal data in the diff, retention untouched. The axis is not "unreviewable" here — the diff provably touches no data surface | Pass |

No compliance-impact sub-analysis exists for this slice and none is owed: there is no new
obligation, field, export or log. Said plainly so nobody later reads its absence as a gap.

---

## Over-engineering

**Nothing to delete from the code.** Rung 4 (new code), two lines, and the cheaper rungs
are genuinely closed: nothing in Frappe or hrms normalises this tuple, and no setting can
make arithmetic correct. The decision to fix at `prepare()` rather than at the subtraction
the ticket named is the right call and the analysis proves why. No flag, no helper, no
new DocType, no shim. **[proven, read the diff in full.]**

**Trim about ten comment lines** (n2) — the history belongs in `00-bug.md`, which has it.

**Under-engineered in one place:** B1. "Smallest" cannot mean leaving one of the engine's
inputs on the other clock.

## Done well, specifically

- **Moving the normalisation to where the data enters the engine instead of patching the
  one subtraction that reported the fault.** That single decision is what keeps the early
  check, the greens, the overtime and the break on one clock. The comment explaining why
  `% 1440` was rejected is worth its lines.
- **`<` and not `<=`, with the reason named** — and a test that fails under the `<=`
  mutant. That is the difference between a guard and a hope.
- **Four mutants, and the honest sentence that the trap test only has force against one of
  them.** I reproduced mutant B and got the same four failures. A test report that says
  which test catches what is worth more than one that says nine passed.
- **Saying "not run" in the first paragraph, twice**, rather than at the end.

## Confidence

- **Proven by me:** 176 tests pass, mutant B fails four, B1's numbers, M1's numbers, m1's
  97.0%, m3's three window answers, no incoming diff on `origin/dev`.
- **Could not check:** anything on DTC — the overtime basis and bands on its rule set,
  whether `count_shift_hours_only` is on, the punch count of the 29 rows, and whether any
  Attendance Deduction exists for Updesh for November. One read-only session on
  `dtc.alvoraa.co` would settle all four, and I was told not to touch production.
- **Not run:** the full app suite, and every site-bound test —
  `test_break_and_reason_alv328`, `test_midnight_punch_alv402`,
  `test_typed_punch_pay_alv492`, and the punch_fix / held_day approval tests. A bench
  built on this branch is what that needs.
- **Subtract pass on this review:** I removed two findings I could not stand behind — that
  punch_fix might insert the morning punch on the wrong calendar day (it asserts
  `punch.shift` is set, so `shift_day` files it correctly, `punch_fix.py:1712`), and that
  `_judge_other_half` might still be wrong (it is correct after the fix). Both were traced
  before being dropped.
