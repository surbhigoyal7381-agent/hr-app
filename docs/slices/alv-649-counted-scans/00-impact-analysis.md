# ALV-649 — the scans saved, and the scans counted

**Decision, Surbhi, 12 Dec 2026:** keep the 4 and show that it counts as 3. Not fold the
number, not just reword it — print both, side by side.

## The worked example

Samiron Mondol walked out on 5 December 2026. The card reader read his card twice, at
**21:01:48** and **21:01:52** — four seconds apart.

| | |
|---|---|
| Scans the machine saved | 4 |
| Scans the system counted | 3 |
| 3 is odd, so the day is | **Held** |

The export printed **4**. His phone said **one scan is missing**. Both were right. Together
they looked like a bug, and the team went looking for a fault that was not there.

## How often

Read on `dtc.alvoraa.co`, read-only, 11 Dec 2026, days since 1 Nov 2026:

| | |
|---|---|
| Days with any scan | 14,006 |
| Days where saved ≠ counted | **2,122** (15%, about 1 day in 7) |
| Of those, days marked Held | 53 |

## Why the two numbers differed

`payroll_rules.DUPLICATE_PUNCH_MINUTES = 2`. Seconds are dropped, then a scan within two
minutes of the one before it is folded away as the same event. The comment there records
why: HR-EMP-00031 on 1 Oct 2026 has scans at 10:09:00 and 10:09:01, and read literally that
is a one-second working day and a whole day's pay gone.

Everything that **judges** a day already folded correctly:

- `attendance_correction._flag()` folded (`punch_minutes`).
- `held_day._day_logs()` folds (`fold_repeat_scans`).
- The employee's own screen shows the folded scans.

Only the number **displayed** was raw: `_punches_by_day()` never folds, and `team_days()`
wrote `"punches": len(day_punches)` straight into the row, which reached both the export's
`Punches` column and the team-view line `"4 punches"` at `portal.js` `trDay()`.

**No day was ever held wrongly because of this, and no pay was affected.** It was a
reporting-clarity defect in one number.

## What changed

| File | Change |
|---|---|
| `attendance_correction.py` | New `counted_scans()` — the one definition. `team_days` folds **once** per day and passes the result to both `_flag` and the new row field `counted`. |
| `attendance_export.py` | `HEADER` gains `Counted`, immediately after `Punches`. |
| `portal.js` `trDay()` | Reads `"4 scans · 3 counted"` where the two differ; unchanged where they agree. |
| `portal.js` `TR_DL_HEADER` | The browser's **own copy** of the header, gains `Counted` too. |

The fold runs **once** per day, not twice, so the flag and the printed number are the same
arithmetic and cannot drift apart. That is the point of the change, not a side effect.

## The seven dimensions

| | Verdict | Why |
|---|---|---|
| Performance | **Neutral** | No new query. The fold already ran for the flag; its length is now kept instead of discarded. One fold per day where there were two call sites' worth before. |
| Security | **Neutral** | No new endpoint, no new permission path. `Counted` is derived from scans the caller is already allowed to see. |
| Reliability | **Improves** | One definition feeding two surfaces; they cannot disagree. |
| Scalability | **Neutral** | Same O(n) over the same rows. |
| Maintainability | **Improves** | `counted_scans()` is named and documented; the next reader is not left to infer the fold. |
| Data integrity | **Improves** | The printed number is now the one decisions are made on. |
| Compliance / privacy | **Neutral** | No new personal data. A count, not a time. |

## Risks

**1. Column positions move.** `Counted` sits at position 14, so `Late in`, `Left early` and
`Needs a look` each shift right by one. Nothing inside this system reads the file by
position, but anything outside it might. **DTC must be told the column was added.** The
alternative — appending at the far right — leaves positions alone and defeats the purpose,
and was rejected.

**2. The two numbers drifting apart again.** Guarded by sharing one computation, and by
`test_alv649_the_counted_number_is_the_one_the_flag_is_judged_on`, which checks across every
returned row that an odd `counted` always carries the `no_clock_out` flag.

## Deliberately not fixed

`punch_minutes` is called from `_flag`/`counted_scans` **without `day=`**, so a shift running
past midnight is not offset by 1440 minutes (the ALV-402 rule) and its scans may fold oddly.
This weakness is already in today's flag; adding `day=` would change which days are flagged,
which is a bigger change than this ticket. **Logged separately — not touched here.**

## Not done

- No browser pass on a real screen.
- No feature video (an export column and one changed line; no new flow to walk).


## What the tests caught that I had missed

The header is written out in **three** places, not one:

1. `attendance_export.HEADER` — the server, what the file actually carries.
2. `portal.js` `TR_DL_HEADER` — the browser's copy. `trDlOk()` compares the downloaded
   file against it and **refuses the file if they differ**.
3. The JS test's own `HEADER` fixture.

I changed only the first. Three tests failed, including
`test_the_header_is_the_same_on_both_sides_AC86`, which exists precisely to hold the server
and the browser together. **Had those tests not existed, every download would have been
refused by the browser** — not with an error naming the cause, but as a file that failed its
own check. All three copies are now in step.

Two existing tests also pinned the column count (`16` → `17`): a shape check inside `_csv`
and a parsed-header length. Both updated.

## Test evidence

| Suite | Result |
|---|---|
| `test_attendance_correction` (whole module) | **151 pass, 0 fail** |
| `test_attendance_export` | **46 pass, 0 fail** |
| `test_attendance_export_verify` | **13 pass, 0 fail** |
| `portal_attendance_export_test.js` | **79 pass, 0 fail** |
| `portal_attendance_export_verify_test.js` | **46 pass, 0 fail** |
| `check_app_integrity.py` | 1,199 checks, all consistent |
| `check_api_paths.py` | every path resolves |

**Proven able to fail.** The screen change was removed: the two screen checks failed, the
four controls held, it was restored. `counted` was set to the raw number: 
`test_alv649_the_file_shows_the_scans_saved_and_the_scans_counted` failed reading
`'Counted': '4'` where it wanted `3`, and was restored.

## A bench trap, not a code fault

A first full-module run reported `FAILED (errors=14)`. All 14 were Frappe's own
`throttle_user_creation`: **more than 60 Users created in 60 minutes throws "Throttled"**
(`frappe/core/doctype/user/user.py:1344`, limit `throttle_user_limit`, default 60). Running
151 tests in one go creates more test people than that. CI splits this module across six
shards, so it does not hit the limit. Raising `throttle_user_limit` on the disposable bench
gave the true result: 151 pass.

A second run reported `exit code 0` having **run no tests at all** — `--test` takes a test
method name, and a class name was passed. That is not a pass, and was not reported as one.

## Review round (hrms-technofunctional-reviewer) — SHIP WITH FIXES, no blocker

It confirmed independently that **no day changes its flag**: `counted_scans` is the same
arithmetic as the old inline fold, fed the same list object.

### M-2 — a FIFTH header copy, and a test that could not fail

`alvoraa_portal/tests/portal_attendance_export_verify_test.js:18` still held the sixteen-name
header. All fourteen of that suite's Download scenes therefore ran against a file `trDlOk`
refuses — and the suite still reported **46 pass**, because it only ever asserts on the
request that went out, never that the answer was accepted.

Fixed, and guarded: the fixture is now held to the page's own `TR_DL_HEADER`, and the guard
was proven to fail by putting the staleness back.

**The header's five copies, all now in step:** `attendance_export.HEADER` · `portal.js`
`TR_DL_HEADER` · `test_attendance_export.HEADER` · `portal_attendance_export_test.js` ·
`portal_attendance_export_verify_test.js`.

### Simplifications taken

| | |
|---|---|
| m-4 | `_flag`'s `counted=None` default deleted. It shipped dead (one caller, no direct test) and was the one route by which a caller could pass a `counted` disagreeing with the `punches` beside it. Now required. |
| m-2 | `r.get("counted") or 0` → `r["counted"] or 0`. These rows come only from `team_days`, so a missing field is a fault worth hearing. It immediately caught **two hand-built test fixtures** that no longer matched the real row shape; under the lenient version both would have silently printed `0` beside `Punches 1`. |
| m-1 | **A comment of mine over-claimed and is corrected.** It said the printed number and the number the hold is judged on *cannot* drift apart. Not true across midnight: `held_day._day_logs` buckets by **shift day** (ALV-402), `_punches_by_day` by **calendar date**. It now claims only what holds — this screen's flag. |
| nit | The stale "The **sixteen** names" comment above the now seventeen-name list is gone, and no count is written in words there again. |

### Final test evidence

| Suite | Result |
|---|---|
| `test_attendance_correction` | **151 pass** |
| `test_attendance_export` | **46 pass** |
| `test_attendance_export_verify` | **13 + 5 + 14 pass** |
| `portal_attendance_export_test.js` | **79 pass** |
| `portal_attendance_export_verify_test.js` | **48 pass** (was 46; two guards added) |

## Open for the user — not decided, not done

1. **M-1: the approved spec still fixes the file at sixteen columns** —
   `docs/slices/101-attendance-report-export/02-functional-spec.md` at roughly fifteen
   places, including **AC-35** and **SEC-12**, plus three prototypes. Seventeen ship. When
   the file went 15 → 16 on 8 Dec the spec was amended line by line and `01c` gained an
   "Amendments after the build" block. **Is that amendment part of this change, or a
   separate task with its own owner and date?** A security control whose text and code
   disagree is how the next review gets misled.
2. **m-3: nothing in the product explains the new column.** `trDlLine()` already explains
   grace minutes, the empty "Left early" and Branch. "Counted" gets nothing, and the slice
   exists because HR met a number they could not explain. One clause would fix it, but it is
   user-facing wording — **her words, not mine.**

## Spec amended — 12 Dec 2026, on her word

`02-functional-spec.md`: **16 amendments.** The column table gains `Counted` at position 14
and renumbers the three after it; `AC-35` carries the new 17-name header and "a test counts
17"; `AC-36`, `AC-39`, `AC-40`, `AC-60`, `AC-86`, `US-5`, the work-item table, `N-5`, `N-12`
and the `SEC-12` trace row all follow.

`01c-security-privacy-requirements.md`: a second **"Amendment after the build"** block, in
the shape the security engineer used on 9 Dec — SEC-12 now reads 17, why the column exists,
that no new personal data is exposed, and the column-position risk to tell DTC.

**Historical records were left exactly as written** — the Q-6 and Q-16 closure rows, and the
16.2 decision rows, correctly say the file went to 16 on 8 December. That is true, and
rewriting it would falsify the record. The standing count at the head of the spec and every
live rule now say 17, with the full order recorded: 15 at first, 16 from 8 Dec, 17 from 12 Dec.

**The three prototypes still show 16 columns** (`prototype-v*/index.html:176`). Left alone on
purpose: a prototype is a picture of a design she agreed to, and changing one without her
seeing it breaks prototype parity. **Open for her.**

**Checked, not assumed:** the header string in the spec, `attendance_export.HEADER` and
`portal.js` `TR_DL_HEADER` were read and compared character for character. All three agree,
17 columns.

## The two open items, closed on her go-ahead — 12 Dec 2026

**1. The product now explains the column.** `trDlLine()` gains a fourth line, in the voice
of the two sentences already there — what the column is, then the everyday reason it differs:

> "Punches" is every scan the machine saved. "Counted" is how many of them count: a reader
> often reads one card twice, and scans a moment apart count as one. An odd "Counted" is why
> a day is held.

It is **character-identical in three places** — `portal.js`, `hi.csv` and the spec — checked
by reading all three, not assumed. A Hindi row was added because the spec's rule is that
every `drT`/`_()` string gets one, with no exception for explanatory text.

A test pins the wording, and **it was proven able to fail**: the sentence was removed, the
check failed, it was restored. 80 pass (was 79).

**2. All three prototypes now draw 17 columns.** Earlier I left them alone on prototype-parity
grounds; she has now said to go ahead, so `prototype-v1`, `-v2` and `-v3` each carry `Counted`
after `Punches`, and the spec's traceability row saying "the prototype is to be updated"
is closed.

## What is still not done

- **DTC has not been told the column positions moved.** `Late in`, `Left early` and
  `Needs a look` each sit one place further right.
- No browser pass on a real screen; no feature video.
