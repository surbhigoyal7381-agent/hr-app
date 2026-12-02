# ALV-492 test report

**Where.** Dedicated stack `alv492-bench` / `alv492-db` / `alv492-redis`, own network
`alv492net`, own volume `alv492-sites`, site `test_site` built fresh. Image
`ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf`. Apps: frappe 16.35.0,
erpnext 16.36.0, hrms 17.0.0-dev, alvoraa_goals, alvoraa_portal.
Credentials generated in this session into a 600-mode scratchpad file.

**Not the shared bench**, which mounts the main checkout and cannot test a branch.
**Not the full suite**, which OOM-kills other sessions on a 7.75 GB Docker VM. CI runs that.

**Branch** `slice/alv-492-typed-punch-pay` at `2cd980b8`, rebased onto `origin/dev`
`15bd0963`. Every number below is from a run on the REBASED code, after
`__pycache__` was cleared.

Labels: **ran** = I ran it and read the output · **not run**.

---

## 1 · Results

All modules run one at a time. **Both batch summaries read** where bench printed two —
tailing hides a whole batch, and three modules here printed two.

### The new tests

| Module | Result |
|---|---|
| `test_typed_punch_pay_alv492` | **16 ran, OK** |

Nine judge the rule with no database (`evaluate_day` is pure); seven read real
`Employee Checkin` rows through `_punches`.

### Everything that reads the code I changed

| Module | Result |
|---|---|
| `test_payroll_rules` | 87 ran, OK |
| `test_payroll_flags` | 16 ran, OK |
| `test_midnight_punch_alv402` | 7 ran, OK |
| `test_one_rule_alv355` | 9 ran, OK |
| `test_odd_punch_held_alv351` | 15 ran, OK |
| `test_daily_workings_alv358` | 6 ran, OK **and** 23 ran, OK (two batches) |
| `test_shift_hours_alv326` | 29 ran, OK |
| `test_overtime_settings_094` | 23 ran, OK |

**215 tests.**

### ALV-502, which landed 108 lines in my file while I was building

Run because it changed `payroll_rules_apply.py` under me, not because my change touches
grace.

| Module | Result |
|---|---|
| `test_grace_one_rule_alv502` | 18 ran, OK |
| `test_grace_independent_alv502` | 10 ran, OK |
| `test_late_minutes_017` | 4 ran, OK **and** 26 ran, OK (two batches) |
| `test_day_marks` | 50 ran, OK **and** 2 ran, OK (two batches) |

**110 tests.**

### Other gates

| Gate | Result |
|---|---|
| `check_app_integrity.py` | **1083 checks, OK - all consistent** (doctype-shadowing check skipped: needs `BENCH_APPS_PATH`; not applicable, no DocType added) |
| `check_undefined_js.js` | **not run - no `.js` file is in the diff** (checked with `git diff --name-only`) |

---

## 2 · Proof that each new test can fail

Four breaks, one at a time. Each file restored afterwards and **proved byte-identical with
`cmp`**. After the last restore the module was run again: 16 OK.

| Break | What was broken | Tests that failed |
|---|---|---|
| **A** | `typed_out = bool(typed_last_out)` put back to `typed_out = False` — exactly the old code | **4**: night green, overtime, "a typed out does not stop the morning green", both-ends |
| **B** | the new morning-green guard disabled (`if typed_first_in:` → `if False:`) | **3**: morning green, "a typed in does not stop the night green", both-ends |
| **C** | flags read from the last ROW instead of `fold_repeat_scans` | **1**: and exactly the right one — "a repeat scan after the typed punch does not hide it" |
| **D** | the two ends swapped (`kept[0]` ↔ `kept[-1]`) | **3**: typed-in, typed-out, and the repeat-scan test |

Break C is the one worth reading. It fails **one** test and no others, which is what says
the fold is load-bearing rather than decoration: without it a reader double-scanning after
a typed punch hides the typed punch from the engine.

---

## 3 · My own two mistakes, and why they matter

**Both were caught by the tests, not by me reading the code.**

### 3.1 Seven of sixteen red on the first run, and the tests were right

My test wrapper passed **no pay slabs**. Without a slab row covering the day's percentage
the engine answers *"Held: no slab row covers 100.0%. The rule set has a gap and cannot
judge this day."* and **returns before the greens block**. Every green read 0 whatever the
times were.

**The dangerous half is not the four that failed — it is the two that would have passed.**
A test asserting "a typed time earns NO green" passes on a held day for entirely the wrong
reason, and would have gone on passing for ever while proving nothing. This is the
`feedback-test-must-be-able-to-fail` shape, found in my own work.

Fixed by putting `slabs=DTC_SLABS` in the wrapper, with a comment saying why it is not
optional. I also strengthened `test_nothing_moves_when_neither_end_is_typed`, which
compared two identical calls and therefore could not fail: it now asserts the day really
earns 2 greens and some overtime **before** comparing.

### 3.2 The overtime band had the wrong shape

I wrote `BANDS = (hm(21, 30),)`. Slice 094 expects `[(value, total_quarters)]`, so the
engine raised `TypeError: cannot unpack non-iterable int object` inside
`overtime_band_edges`. Fixed to `((hm(21, 30), 1),)`.

---

## 4 · Not automated, for a human

1. **One typed time through a real pay run on a copy of DTC.** I proved the engine's
   answer changes; I have **not** proved the rupee figure on a payslip changes with it.
   This is the check that closes ALV-492 properly.
2. **A month run's speed**, before and after. The change adds one `fold_repeat_scans` per
   employee-day — pure Python over under ~20 punches, so ~15,500 tiny calls in a month for
   500 people. **Not measured.** If it shows, the cure is to compute the minutes from the
   folded rows and drop the second call, which I did not do because it could move an
   existing number.
3. **The three existing approved typed requests on DTC.** Whether any of them currently
   earns a green is **not checked**. Worth knowing before this reaches `main`, so a number
   moving afterwards is expected rather than alarming.

---

## 5 · Files

- `alvoraa_portal/alvoraa_portal/tests/test_typed_punch_pay_alv492.py` — new, 16 tests.
- Two existing test files changed for the **call shape only**, not the meaning:
  `test_payroll_flags.py` (`[:4]`) and `test_midnight_punch_alv402.py` (two expected
  tuples gained `False, False`, which makes it also assert the new flags do not fire on a
  day of machine scans).
- Containers `alv492-bench`, `alv492-db`, `alv492-redis` are **still running** so this can
  be re-run or reviewed. Remove with:
  `docker rm -f alv492-bench alv492-db alv492-redis; docker volume rm alv492-sites; docker network rm alv492net`
