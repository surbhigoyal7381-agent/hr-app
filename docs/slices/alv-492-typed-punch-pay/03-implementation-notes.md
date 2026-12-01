# ALV-492: a typed punch earns no green and no overtime — implementation notes

**Branch** `slice/alv-492-typed-punch-pay`, worktree `.claude/worktrees/alv-492`,
cut from `origin/dev` at **`d3575f65`**. Nothing pushed.

Labels: **proven** = ran it · **inferred** = reasoned · **not checked**.

---

## 0 · Correction to my own impact analysis

`00-impact-analysis.md` §6 said slice 094 was unpushed and claimed the exact lines this
change touches, and called that a blocker. **That was wrong.** I took it from
`.claude/work-in-progress.md` and a memory note, both stale.

**Proven, 2 Dec 2026:** `git merge-base --is-ancestor slice-094-overtime-settings
origin/dev` returns true, 094's symbols (`overtime_band_edges`, `overtime_band_basis`,
`overtime_replaces_night_green`, `_check_overtime_bands`) are all on `origin/dev`, and the
`094-overtime-settings`, `alv-punchfix-r2` and `alv-punchfix-simplify` worktrees each have
**0** uncommitted files. There was nobody to collide with. The work board row is stale and
should be removed by whoever owns it.

---

## 1 · What was built

**One idea: the engine must know which END of the day was typed.** Her rule already
existed and was already written in the code — it was only ever applied to one of the two
ways a time gets typed.

### `payroll_rules.py` — the judgment

- `evaluate_day` gains `typed_first_in=False` and `typed_last_out=False`. Both default to
  the old behaviour, which is what keeps every other suite green.
- `typed_out` was `False` and is now `bool(typed_last_out)`. The held-day
  `confirmed_out` branches below still set it exactly as before, so **that route is
  untouched** — the new flag is an additional way in to the same refusal.
- The **morning green** at `:958` gains a `typed_first_in` guard. It had **none** before,
  by either route, which is a hole the ticket did not mention: a typed early IN paid a
  green even by the held-day path that the night green has always refused.
- The refusal is **spoken**, not silent: "No morning green: the arrival time was typed by
  a person, not punched." HR reading the card sees why the money is absent, rather than
  reading a missing green as an engine bug.

### `payroll_rules_apply.py` — the reading

- New module constant `ADDED_BY_REQUEST = "alvoraa_fix_added_request"`.
  **It is deliberately a string and not an import.** `punch_fix` imports
  `fold_repeat_scans` and `shift_day` **from this module** (`punch_fix.py:27`), so
  importing `punch_fix` back here is a cycle. One string in two places, with a comment at
  each end.
- `_punches` returns **six** values instead of four: the two new ones say whether each end
  of the day was typed.
- The column is read **only where it exists**, the same guard as `aside_filter` above it,
  so an image deployed before its migrate judges every day exactly as it does today.
- **The three existing lines that compute the minutes are untouched**, so no day's
  judgment can move because of how this reads. The flags are derived separately.
- The flags come from `fold_repeat_scans(today_rows, date)`, **not** from the last row of
  the table. This is the case that matters: when a reader double-scans after a typed
  punch, the engine counts the **first** of the folded pair — the typed one — so the last
  counted punch is typed even though the last row is a machine scan. Reusing the existing
  fold also means a screen and the engine cannot disagree about which punch was last.

### `judge` — the wiring

Passes the two flags into `evaluate_day`. Nothing else in `judge` changed.

---

## 2 · Call sites, all of them

`_punches` has **six** call sites (grepped, whole repo). Four read `[2]` and are unaffected
by a longer tuple:

| Call site | Change |
|---|---|
| `payroll_rules_apply.py:648` (`judge`) | unpacks all six |
| `report/daily_attendance_workings.py:113` | `[:4]` — it shows times, not pay |
| `payroll_rules_apply.py:774`, `leave_rules.py:466`, `:487`, `held_day.py:275`, `:443`, `scripts/087_dry_run.py`, `scripts/alv392_held_backfill_grace.py` | none, all `[2]` |

**Two existing tests changed, because the SHAPE changed and not the meaning:**

- `test_payroll_flags.py:275` — now `[:4]`. It is about the minutes.
- `test_midnight_punch_alv402.py:56-57` — the two expected tuples gained `False, False`.
  This makes it a **better** test than it was: it now also says the new flags do not fire
  on an ordinary day of machine scans.

`evaluate_day`'s signature is keyword-only (`*`), so no caller anywhere can break on two
added parameters. **Proven** by reading the signature, not assumed.

---

## 3 · What deliberately did NOT change

1. **The late-arrival charge, the worked percentage, and whether the day is Held, Absent
   or Present.** A missing-punch fix exists so a genuinely forgotten punch still counts as
   a worked day. Her 25 Nov rule names green and overtime only. Approved by Surbhi on
   2 Dec ("go ahead" on the proposal that recommended this).
   `test_a_typed_time_still_counts_the_day_as_worked` pins it, so a later change cannot
   quietly make a typed time worth less than a real one.
2. **`punch_fix.py` and option (b)** — refusing a typed time outside the shift's own hours
   at approval. Not done: it narrows what HR may approve on a feature released on 30 Nov,
   and it would not even close this hole, because a typed OUT **inside** the shift would
   still pay. It is SEC-7 in the punch-fix slice's `01c` addendum and belongs there.
3. **The screens, the notice, the reports, the rule-set settings.** Untouched.
4. **The half-day-leave path** (`_judge_other_half`). Checked rather than assumed: it
   contains no `greens` and no `overtime` at all, so there is nothing there to guard.

---

## 4 · Cost ladder and subtract pass

No new DocType, no new field, no new setting, no migrate, no patch, no backfill, no new
container or job. Two booleans through one existing call, and one existing helper reused.

Dropped from my own draft:
- a per-punch "typed" list instead of two booleans — only the two ends feed any pay
  decision, so a list would be unused precision;
- importing `punch_fix` for the field name — a cycle;
- recomputing the minutes from the folded rows — it would have been tidier but could
  change an existing number, and this change must not be able to move a day's judgment.

---

## 5 · Non-functional, against the code actually written

| Dimension | Verdict | Against the code |
|---|---|---|
| **Performance** | **slightly worse, bounded** | No new query; one more column on a `get_all` that already runs. One extra `fold_repeat_scans` per employee-day, which is pure Python over a list of under ~20 punches. At 500 employees × 31 days that is ~15,500 tiny calls in a month run. **Not measured.** |
| **Security** | improves | Closes a path where an approved request moved money. The field is `read_only` and written only by the approval. |
| **Reliability** | improves | Fails soft before the migrate, by the same guard slice 087 already uses for the same reason. |
| **Scalability** | neutral | Same query count at any employee count. |
| **Maintainability** | improves | One flag becomes two, each named for what it means; the rule is extended, not duplicated. |
| **Data integrity** | neutral | Nothing is written. No cache. |
| **Compliance / privacy** | neutral | No new personal data. The withheld green is explained in words, which is the honest behaviour. |

**The one honest cost is the extra fold.** If a month run turns out to be measurably
slower, the fix is to compute the minutes from the folded rows and drop the second call —
which I did not do here only because it could change an existing number.

---

## 6 · Results, and the rebase

**Rebased onto `origin/dev` `15bd0963` and re-run.** While I was building, **11 commits**
landed on dev, and ALV-502 put **+108 lines into `payroll_rules_apply.py`** — the same file
this change edits. Read before rebasing: ALV-502 adds `shift_grace_of`, `_pick_grace`,
`grace_for`, `grace_resolver` and `_category_values` after line 289 and changes `prepare`.
It does not touch `_punches` or the punch unpacking in `judge`. **The rebase was clean**,
and every number below is from a run on the rebased code with `__pycache__` cleared.

| | |
|---|---|
| New tests | **16, OK** |
| Modules reading the changed code | 8 modules, **215 tests, OK** |
| ALV-502's own suites, run because it landed in my file | 4 modules, **110 tests, OK** |
| Breaks | **4, each caught by the right tests**; files restored byte-identical (`cmp`) |
| `check_app_integrity.py` | **1083 checks, all consistent** |
| `check_undefined_js.js` | not run — no `.js` in the diff |

Details, including the two mistakes of my own that the tests caught, are in
`04-test-report.md`.
