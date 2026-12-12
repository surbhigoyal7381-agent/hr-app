# ALV-649 — senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The arithmetic is right, the two numbers genuinely cannot
disagree on the same calendar day, and no day changes its flag — but a fourth copy of the
file header was missed and is now stale, and the approved spec that fixes the column list
at sixteen has not been amended.

`SHIP WITH FIXES` is advice, not permission to deploy. The user decides.

**What I reviewed.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv649-counted-column`,
branch `slice/alv649-counted-column`, one commit `f9da97568`, based on `dev` at `c4acd35b5`.
I fetched `origin/dev`: it is still at `c4acd35b5`, so **nothing came in from anyone else**
and the branch is exactly one commit ahead. Nothing is pushed. I read all six changed source
and test files in full, plus `payroll_rules.punch_minutes` / `collapse_duplicate_punches`,
`attendance_export._csv` and the whole download state machine in `portal.js`
(`trDlSound`, `trDlGo`, `trDlLine`, `trDay`), and `held_day._day_logs`.

**What I ran myself** (proven, my own output):

| Command | Result |
|---|---|
| `node alvoraa_portal/tests/portal_attendance_export_test.js` | **79 passed, 0 failed** — matches the brief |
| `node alvoraa_portal/tests/portal_attendance_export_verify_test.js` | **46 passed, 0 failed** — matches the brief |
| `python3 -I scripts/check_app_integrity.py` | **1,199 checks, OK** — matches the brief (the doctype-shadowing sub-check was skipped: no bench on my path) |
| `python3 -I scripts/check_api_paths.py` | **0 unresolved** |
| `py_compile` on both Python files, `node --check portal.js` | clean |
| my own jsdom probe of `trDlSound` | see M-2 below |

**What I did not run: the four Python suites (151 / 46 / 13).** I have no bench of my own,
and `alv649-bench` belongs to the build session — `usage-discipline.md` §4 forbids two
sessions on one site. **Those four figures are the engineer's, not mine, and this review does
not restate them as verified.** The DTC production figures (2,122 of 14,006 days; 53 Held;
HR-EMP-00001 at 21:01:48 and 21:01:52) are also **not checked** — no production access from
this worktree.

---

## Blockers

**None.** I traced the one thing that would have been a blocker — a change to which days get
flagged — and it does not happen. See AC-3 below.

---

## Majors

### M-2 · P2 · The fourth copy of the header was missed, and it is now stale

`alvoraa_portal/tests/portal_attendance_export_verify_test.js:18`

The answer to the question asked in the brief is **yes, there is a fourth place**. The header
exists in five copies now; four were updated:

| # | Where | Updated? | Held by a test? |
|---|---|---|---|
| 1 | `attendance_export.py:47` `HEADER` | yes | — |
| 2 | `portal.js:19352` `TR_DL_HEADER` | yes | yes, `test_the_header_is_the_same_on_both_sides_AC86` |
| 3 | `test_attendance_export.py:57` `HEADER` | yes | yes, same test (line 854) |
| 4 | `portal_attendance_export_test.js:19` `HEADER` | yes | no |
| 5 | **`portal_attendance_export_verify_test.js:18` `HEADER`** | **no** | **no** |

**Failure scenario, proven.** That file builds the fake download reply at line 25 from its own
16-name header, and the page checks a download against `TR_DL_HEADER` with
`out.csv.indexOf(TR_DL_HEADER + "\r\n") !== 1` (`portal.js:19498`). I loaded the real portal
source in jsdom and called `trDlSound` on both shapes:

```
TR_DL_HEADER in page = ...,Hours,Punches,Counted,Late in,Left early,Needs a look
old 16-col fixture accepted? false
new 17-col fixture accepted? true
```

So all fourteen "press Download" scenes in that suite now run with `trDl.state === "failed"`.
The suite still reports **46 passed** — which I reproduced — because it only ever asserts on
the *request body*, never that the file was accepted. Nothing is lost today, but this is
exactly the shape of the lesson paid for in slice 027: **a fixture writing a shape the app
refuses, green and silent.** The next person to add "and the file was saved" to that suite
gets a failure with no clue why, and the next column change repeats the miss.

**Smallest fix.** Add `Counted,` at line 18 and the matching `,2` to the data line at line 25,
then one line inside the run so the copy can never go stale quietly again:

```js
check(csv.indexOf(window.TR_DL_HEADER) === 1, "the fixture is a file the browser accepts");
```

### M-1 · P2 · The approved spec still fixes the file at sixteen columns

`docs/slices/101-attendance-report-export/02-functional-spec.md` — lines 22, 32, 111, 127,
175, 313 (**AC-35**, "16 names… a test counts 16"), 314 (**AC-36**), 318 (AC-39), 320
(**AC-40**), 344 (**AC-60**), 427 (**N-5**, file size "at 16 columns"), 614, 624, 653, **670
(SEC-12: "Exactly the fixed column list, 16 since 8 Dec")**.

Seventeen columns ship. The spec, and the security requirement it traces to, say sixteen.
**Where the brief and the source disagree, the source wins** — so the spec is now wrong, and
SEC-12 is a security control whose text no longer describes the thing it controls.

This is not a quibble: the repo has its own precedent. When the count went 15 → 16 on 8 Dec,
the spec was amended line by line and the security engineer appended an "Amendments after the
build" block to `01c-security-privacy-requirements.md` (recorded at spec line 762, Q-16, closed
9 Dec). ALV-649 amends nothing. The prototype column list
(`docs/slices/101-attendance-report-export/prototype-v*/index.html:176`) is also 16 — tracked
by spec line 653 as an open item, now one further behind.

**Smallest fix.** One amendment line in each file, in the shape used on 8–9 Dec: the file is
17 columns, `Counted` is column 14, AC-35/36/40/60 and SEC-12 read 17, N-5's per-row estimate
goes from about 150 B to about 153 B. No code change. The user approved the column on
12 Dec, so this is bookkeeping — but it is the bookkeeping that keeps a security control
honest.

---

## Minors

### m-1 · P3 · The docstring claims something the code cannot deliver on a night shift

`attendance_correction.py:2348-2349` — "the number printed in the export's 'Counted' column
and the number the hold is judged on **cannot** drift apart."

They can. The hold is judged by `held_day._day_logs` (`held_day.py:336-349`), which puts a
punch on the day **its shift started** (the ALV-402 rule). `_punches_by_day`
(`attendance_correction.py:2420`) buckets by **calendar date**. For a shift that runs past
midnight the two functions are looking at different sets of punches, so `Counted` and the
number behind the hold can legitimately differ. The engineer names this limitation honestly in
the impact analysis under "Deliberately not fixed" — and I agree it is out of scope — but the
shipped docstring then promises the opposite, and a docstring gets quoted back.

Two related corrections to `00-impact-analysis.md`:

- "Data integrity · Improves · the printed number is now the one decisions are made on" is
  **the flag's number**, not the hold's. Narrow it.
- "its scans **may fold oddly**" is not quite the fault. Inside one calendar-date bucket every
  punch shares a date, so minute-of-day is monotonic and `collapse_duplicate_punches`
  (which sorts internally, `payroll_rules.py:147`) folds **correctly**. The fault is only
  *which bucket a punch lands in*. Saying it precisely makes the follow-up ticket smaller.

**Smallest fix.** Change "the number the hold is judged on" to "the number this screen's flag
is judged on", and the two lines above. No code change.

### m-2 · P3 · `int(r.get("counted") or 0)` does the opposite of what its comment says

`attendance_export.py:234` with the comment at 230-233: "`or 0` and not `or punches`: a row
from before this field existed should read as **unknown**".

A missing key prints **`0`**, not blank. Beside `Punches 4`, a `Counted` of `0` reads as *the
system threw away every scan* — more alarming than the bug this slice fixes, not less.

It is also unreachable. `_csv` receives `team_days` rows only ("**ONE SOURCE OF ROWS**",
`attendance_export.py:3`), in the same process, three lines after they were built; every other
one of the sixteen columns is read as `r["..."]`, which fails loudly. There is no "row from
before this field existed" — no row is stored anywhere. This is a compatibility shim for data
that does not exist, which `no-over-engineering.md` §2 names explicitly.

**Smallest fix.** `int(r["counted"] or 0)`, and drop the two comment lines. `or 0` is still
needed for the real zero case (a day with no punches), which is correct and matches `Punches`.

### m-3 · P3 · Nothing in the product tells HR what the new column means

`portal.js` `trDlLine()` (around 19404-19418) already explains columns that confuse people:
grace minutes on "Late in" and "Left early", why "Left early" can be empty, and that Branch is
today's branch. The new column gets nothing, anywhere. The word "Counted" on its own can be
read as a yes/no.

The whole point of the slice is that HR saw a number they could not explain and went looking
for a fault. A second number they cannot explain either only moves the confusion one column
right. The impact analysis says "DTC must be told the column was added" — an email is not a
mechanism; the sentence belongs where they will read it.

**Smallest fix.** One clause in `trDlLine()`, in the voice of the lines beside it: *"“Counted”
is how many scans the system counts: a reader that reads the same card twice saves two scans
and counts one."*

### m-4 · P3 · Over-engineering: the `counted=None` parameter on `_flag` should go

`attendance_correction.py:2359`, `2374`, `2634`.

Ask the subtract question: what breaks if the parameter is deleted and `team_days` simply
writes `"counted": counted_scans(day_punches)`? **Nothing.** `_flag` has one caller in the
whole repo (I grepped every `_flag(` in all four apps; the other hits are different functions
in `metrics.py`, `field_checkin.py`, `grooming.py`). No test calls `_flag` or `counted_scans`
directly, so the `counted is None` branch is **dead and unproven** the day it lands.

What it buys, measured: deleting it means one extra fold pass. I timed the fold in pure Python
over 14,006 days of four punches each — **29 ms** (`collapse_duplicate_punches` plus the
minute conversion; excludes `get_datetime`, so call it tens of ms in reality). The export
budget in `nfr-budget.md` is **under 30 s**. On the 50-row screen page it is unmeasurable.

What it costs: a second code path, and — the part that matters — the parameter is the *only*
way a future caller can hand `_flag` a `counted` that disagrees with the `punches` beside it.
That is precisely the drift this slice exists to abolish. Computing it twice from one list is
provably identical and needs no trust at all. The impact analysis calls folding once "the
point of the change, not a side effect"; I think that is the wrong way round — **one
definition** is the point, and the single call site is an optimisation worth 29 ms.

**Smallest fix.** Delete the parameter, keep `counted_scans` as the one definition. The
drift-guard test keeps working unchanged.

---

## Nits (P4, one list, take or leave)

- `portal.js:19344` still says "The **sixteen** names the server writes first" directly above
  the seventeen-name list. The new comment block was added underneath it instead of fixing it.
- `counted_scans` is public while every neighbour is `_flag`, `_punches_by_day`,
  `_worked_span`. Nothing outside the module calls it.
- Two vocabularies for one number: the screen says "4 scans · 3 counted", the file says
  "Punches" and "Counted". The screen's "scans" matches `hdlScans`; the file's "Punches" is
  fixed by AC-35 and cannot change. Worth knowing when the support call comes.
- The file prints both numbers on every row; the screen prints the second only when they
  differ. I read that as a fair reading of "show that it counts as 3", and it is tested both
  ways — but the user was shown "print both side by side", so one line of confirmation is
  cheap. Ranked P4 on the assumption it is fine. **[ASSUMPTION]**
- No browser or phone pass (the impact analysis says so). The day sub-line grows from
  "4 punches" to "4 scans · 3 counted" inside `.tr-day-sub`, on a surface where supervisors
  are phone-first. **Not checked** — I would need the local bench and a narrow viewport.

---

## AC verification

This slice has no `02-functional-spec.md` — by `usage-discipline.md` §1 it is **Tier 3** ("a
report column that splits an existing figure"), so a single impact-analysis artifact is the
right weight and I am not treating the missing brief/UX/spec/security/test-report files as a
defect. It does mean two axes are **unreviewable here**: prototype parity (no prototype was
drawn or needed) and the test report (there is none; the figures came in the brief). The ACs
below are the user's 12 Dec decision, plus the slice-101 criteria this diff touches.

| # | Criterion | Verdict | Evidence |
|---|---|---|---|
| AC-1 | Keep the 4 and show it counts as 3; do not fold the printed number | **met** | `attendance_correction.py:2656` still writes `"punches": n` raw; `:2658` adds `counted`. Export writes both (`attendance_export.py:228,234`). Proven by reading. |
| AC-2 | Print both side by side, not a reword | **met** | `HEADER` has `Counted` immediately after `Punches` (`attendance_export.py:48`); screen line `portal.js:19620`. |
| AC-3 | **Which days get flagged must not change** | **met — traced** | The old line was `len(punch_minutes([get_datetime(p.time) for p in punches])) % 2 == 1`. `counted_scans` (`:2356`) is that expression, character for character, and `team_days` passes it the *same list object* it passes `_flag` (`:2632-2634`). No other caller of `_flag` exists. `collapse_duplicate_punches` sorts internally (`payroll_rules.py:147`), so argument order cannot matter. **No day changes flag.** |
| AC-4 | The two numbers cannot drift apart | **partial** | True for the same calendar day, and guarded by `test_alv649_the_counted_number_is_the_one_the_flag_is_judged_on`. Not true against the *hold*, for a shift crossing midnight — see m-1. |
| 101 AC-35 | Header is exactly the fixed list, and a test counts it | **met in code, spec stale** | `test_the_header_and_the_structure_AC35_AC38` now asserts 17 and the literal header. AC-35's own text still says 16 — M-1. |
| 101 AC-36 | The writer names every column; never iterates the row | **met** | Structural AST test updated to `len(e.elts) == 17` (`test_attendance_export.py:825`); `_csv` still names all seventeen. |
| 101 AC-40 | Cell forms; `Punches` an integer, 0 allowed | **met** | `int(...)`; a no-punch day gives `0` for both columns, consistent with the existing `("0", "", "")` expectation at `test_attendance_export.py:554`. |
| 101 AC-60 / AC-86 | Client refuses a reply whose header drifted; server and browser header held together by a test | **met** | `TR_DL_HEADER` updated; `test_the_header_is_the_same_on_both_sides_AC86` compares it to `export.HEADER` by parsing the source; the "old header" rejection case derives from the new constant (`portal_attendance_export_test.js:20,239`) so it still bites. I verified the acceptance logic directly with my own probe. |
| 101 SEC-11 | Every column passes the formula guard | **met** | `_cell` wraps all seventeen; `test_attendance_export_verify.py:317` adds `Counted` to the no-`=+-@` check. |
| 101 SEC-12 | Exactly the fixed column list | **partial** | The mechanism holds (fixed list, named writer, two drift tests). The *requirement text* says 16 — M-1. |

---

## NFR verification, and the seven dimensions

Budgets from `.claude/context/nfr-budget.md`.

| Budget | Measured or reasoned | Pass? |
|---|---|---|
| Export under 30 s | reasoned, with one measurement: the fold is 29 ms over 14,006 days in pure Python; this diff adds at most one such pass, and as written adds none | **pass** |
| Whitelisted API p95 ≤ 500 ms (`team_days`) | reasoned: no new query, no new round trip; one `len()` kept instead of discarded | **pass** |
| Payload / file size (spec N-5: about 150 B per row) | reasoned: one integer plus a comma, about +3 B per row; about 4.4 MB → about 4.5 MB at 34,000 rows | **pass**, and N-5's text wants the amendment (M-1) |

| Dimension | Impact analysis claimed | My finding |
|---|---|---|
| Performance | Neutral | **Agreed, neutral.** No new query. `_punches_by_day` and the `shifts` read are untouched; the loop body gains one `len()`. The `counted=` parameter saves 29 ms on the largest export — real but far inside budget (m-4). |
| Security | Neutral | **Agreed.** No new endpoint, no new whitelist, no `ignore_permissions` added. `counted` is derived from the punches the caller is already allowed to count, inside the same scope loop; the export's standing checks (`_export_standing`, the refusal path) are untouched. The audit row records no column list, so it needs nothing. |
| Reliability | Improves | **Agreed for the same calendar day; overstated against the hold** (m-1). |
| Scalability | Neutral | **Agreed.** Same O(n log n) over the same rows; nothing new per employee or per company. |
| Maintainability | Improves | **Partly.** `counted_scans` named and documented is a real gain. Against it: a fifth header copy left stale (M-2), a stale "sixteen names" comment, a dead `counted=None` branch, and a comment that describes behaviour the code does not have (m-2). Net: **neutral**. |
| Data integrity | Improves | **Improves, with the night-shift caveat** (m-1). The printed number is now the flag's number — that is the real and worthwhile gain. |
| Compliance / privacy | Neutral | **Agreed on exposure; not discharged on paperwork.** No new personal data: a count, bounded above by a count already in the file. But SEC-12 names the column list and was not amended (M-1). |

---

## Compliance verification

| Obligation | Mechanism in this diff | Test that proves it | Verdict |
|---|---|---|---|
| SEC-11 — no formula injection in any cell | `_cell` → `escape_formula_injection`, applied to the new column with the other sixteen | `test_attendance_export_verify.py:317` (`Counted` added to the `=+-@\t\r` check) | **discharged** |
| SEC-12 — exactly the fixed column list, no field leaks in | `HEADER` plus a named writer; AST test forbids iterating the row; two drift tests | `test_the_header_and_the_structure_AC35_AC38`, `test_the_header_is_the_same_on_both_sides_AC86`, the AST shape test | **partial** — mechanism yes, requirement text not amended (M-1) |
| PRIV-4 — no pay, reason, GPS or photo in the file | unchanged; the new column is an integer scan count | the existing PRIV-4 tests, unchanged | **discharged** |
| No new personal-data field needing a sensitivity class or retention answer | `counted` is derived, stored nowhere, ≤ a figure already exported | n/a — nothing persisted | **discharged** |
| Audit of every download | `_write_audit_first` before the file is built; unchanged | existing export audit tests | **discharged** |
| Visibility widening | none: same rows, same recipients, same roles; one derived count added to a file they already receive | — | **discharged** |

No AI in this slice, so the AI guardrail axis does not apply.

---

## What to delete

1. The `counted=None` parameter on `_flag` (`attendance_correction.py:2359`, `2374`) and the
   argument at `:2634`. One caller, dead default branch, buys 29 ms, and is the only route by
   which the two numbers could ever be handed in disagreeing. m-4.
2. The `.get(... or 0)` defensiveness at `attendance_export.py:234` and its two-line comment.
   A shim for a row shape that does not exist. m-2.
3. The stale "sixteen names" comment at `portal.js:19344`, folded into the new block below it.

Nothing else. The diff is 328 lines, 133 of them tests and 144 of them the impact analysis —
the actual change is about 50 lines, and apart from the three items above it is the smallest
thing that meets the decision. There is no new DocType, no setting, no flag, no cache, no
dependency, no hook. **Right rung of the ladder: new code in an existing function (rung 4),
and I can name why rung 3 fails — a Custom Field or a Client Script cannot add a column to a
server-built CSV whose column list is a fixed security control.**

**My own subtract pass:** I cut three findings I could not write as a failure scenario — the
raw `% 2` counts in the punch-fix panel (`acOddScans`, `portal.js:6350`, and the per-punch
`counted` at `:7081`), which I first read as the same family of bug. They are not: that whole
surface counts "not set aside" punches raw and *consistently*, and the double-read question
there is the already-decided dead end in `held-day-even-scans-dead-end.md` / ALV-648. Raising
it would have been pattern-matching, so it is gone.

---

## Answers to the five questions in the brief

1. **A fourth place?** Yes — `portal_attendance_export_verify_test.js:18`, and it is now a
   file the browser refuses. M-2. I searched every `.py`, `.js`, `.json`, `.csv` and `.html`
   outside `node_modules` for `"Punches"`, `Needs a look`, `First in` and `Last out`; the
   complete list is the five-row table in M-2 plus the three slice-101 prototypes and the
   spec. `hi.csv` holds **no** column name (one unrelated sentence about "latest punches"), so
   nothing is translated and nothing is owed there. No Desk Report, no Query Report, no script
   under `scripts/`, and no test reading docs touches the column list.
2. **Another reader of the row's `punches`?** No. The scalar `punches` on a `team_days` row is
   read in exactly two places — `attendance_export._csv:217` and `portal.js trDay:19619` — and
   both now also read `counted`. Everything else named in the brief is a different shape:
   `held_team.py:136` and `held_day.py:421` build punch **arrays** (already folded, via
   `fold_repeat_scans`), `flag_drift.py:130` writes `now["count"]`, `punch_fix.py` and
   `field_app_records.py` have their own. Of the 21 `.punches` in `portal.js`, 19 are arrays
   from the punch-fix or held-list endpoints; `trDay` is the only consumer of this number.
   `register_notice.py:505` reads a different function's day dict. `inbox_api.py` does not read
   it at all. **Nothing is left reading the raw number where it should read the counted one.**
3. **`counted_scans` vs the old fold?** Identical, character for character, and fed the same
   list object. See AC-3. The judgement is safe.
4. **`int(r.get("counted") or 0)`?** Wrong, mildly — see m-2. It prints `0`, which is not
   "unknown" and is worse than either alternative; and the row always has the key.
   `int(r["counted"] or 0)` is my recommendation: it matches the other sixteen columns and
   fails loudly if the contract ever breaks.
5. **The seven dimensions?** Table above. One disagreement with the analysis:
   maintainability is **neutral**, not improved, because of M-2 and the three items in "What to
   delete".

**On the out-of-scope ALV-402 note: your judgement is right, keep it out.** Adding `day=`
would change which days are flagged — the one outcome AC-3 exists to prevent — and it belongs
in its own ticket with its own before/after count on DTC. My only ask is m-1: do not let the
shipped docstring promise what that ticket has not yet delivered.

---

## What was done well

- **Folding from one list and asserting the equivalence.**
  `test_alv649_the_counted_number_is_the_one_the_flag_is_judged_on` lays down an odd day, an
  even day and a double-read day, asserts `len(rows) == 3` *before* it checks anything, then
  requires `counted % 2 == 1` ⇔ `flag == "no_clock_out"` on every row. That shape — build the
  states, prove the list is not empty, then assert the relationship — is exactly what the
  hollow-test lessons of slices 016 and 028 were asking for, and it would have caught the
  defect it guards.
- **A control beside every new assertion**, on all three surfaces: an ordinary day that still
  reads "2 punches", a one-punch day that still reads singular, and a row with no `counted` at
  all that falls back instead of printing "undefined". The new column cannot be mistaken for
  "the system is dropping scans".
- **Suppressing the second number when it adds nothing.** 6 rows in 7 read exactly as they did
  yesterday. That is the restraint that keeps a clarity fix from becoming noise.
- **Reporting the two test-run traps honestly** — the `throttle_user_creation` errors named
  down to the file and the limit, and the run that reported exit 0 having executed nothing,
  called out as "not a pass" rather than quietly counted. That second one is the harder call
  and it was made correctly.
- **Naming the ALV-402 weakness instead of half-fixing it**, with the reason it is bigger than
  this ticket.

---

## Confidence

- **Proven:** the arithmetic equivalence and the flag-safety claim (read line by line, all
  callers grepped across all four apps); the complete list of header copies; the complete list
  of readers of the row's `punches`; the stale fixture is refused by `trDlSound` (my own jsdom
  probe); the two JS suite figures (79/0 and 46/0, my runs); `check_app_integrity` 1,199 OK and
  `check_api_paths` 0 unresolved (my runs); the fold cost of 29 ms (my microbenchmark);
  `origin/dev` unchanged, no incoming work from anyone.
- **Inferred:** the payload and timing effects on a real 14,006-row export, from the code shape
  and the microbenchmark, not from an instrumented run.
- **Not checked:** the four Python suite results (151 / 46 / 13) — no bench available to me
  that I am allowed to use; to verify them I would need my own container and site, or the
  user's say-so to run on `alv649-bench`. The DTC production figures in the brief. Any visual
  pass on a phone of the longer day sub-line.
- **Unreviewable:** prototype parity and the test report, because this Tier 3 slice has neither
  artifact — which is the right weight for the change, not a gap to fix.

**Must-know before release — one question only:** *are the spec and SEC-12 amendments (M-1)
being treated as part of this slice, or as a separate bookkeeping task?* If part of the slice,
`SHIP WITH FIXES` means M-1 and M-2 land first. If separate, M-2 alone holds the release and
M-1 needs an owner and a date in writing, because a security control whose text and code
disagree is how the next review gets misled. **Meanwhile I am ranking both as P2, and that
ranking is provisional on that answer.**
