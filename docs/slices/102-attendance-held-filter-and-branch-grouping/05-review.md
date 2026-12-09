# Slice 102 · Senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The Held chip, its download and the scope behind them are
correct and well fenced — I found no leak and no widening beyond what the caller already
sees with no filter. But the filter fix went wider than the requirement and opened a new
dead end: a person plus a branch they are not in now returns an empty screen that says
"No attendance recorded for this period." That combination was impossible before this
slice.

`SHIP WITH FIXES` means ready to present for a decision. It is not deploy permission.

---

## 0 · What I read, and what I could not run

**Proven.** Worktree `/Users/mac/hr-app/.claude/worktrees/102-held-filter`, branch
`slice/102-held-filter` at `0f3d883f2c523304aa75fcad3e642c4431c0c768`, three commits on
top of `ffdbc40f`. I read the whole of `attendance_export.py`, the changed region of
`attendance_correction.py` (lines 2369–2660), the `tr*` and `hdl*` regions of
`portal.js`, `hrms/alvoraa_hr_core/access.py` lines 230–400, `held_day.py` lines 1–80,
`held_team.py` (grep), the new Python test module in full, and the JS test diff.

**Ran.** `node alvoraa_portal/tests/portal_attendance_export_test.js` → **72 passed, 0
failed**. `python3 -m py_compile` on the three changed Python files → clean.
`git merge-tree --write-tree origin/dev HEAD` → **no conflict** with `origin/dev` at
`c9e2b598` (dev has moved 18 commits; it touches `portal.js` too, but in the advances /
My-profile regions, not the `tr*` block).

**Not checked — say this out loud.** I did **not** run the Python suite. No bench
container mounts this worktree (I checked the mounts of every running `*-bench`
container; `hrlocal-bench` mounts the shared checkout `/Users/mac/hr-app`, which is a
different working tree). So **every Python test figure in this slice is unverified by
me.** What would be needed: a bench stack bind-mounting
`.claude/worktrees/102-held-filter/{alvoraa_portal,hrms}` and a test site, then
`bench run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_attendance_held_filter_102`.

**Not checked.** No measurement of my own for payload or query counts. The builder's
figures are repeated below only where I could show they are consistent with the code.

---

## 1 · Process: the slice has no papers

**Proven.** `docs/slices/102-attendance-held-filter-and-branch-grouping/` contains
**one** file, `00-idea.md`. There is no `00-impact-analysis.md`, no brief, no UX design
or prototype, no `01c` security/privacy requirements, no functional spec, no
implementation notes and **no test report**.

That means:

- The change skipped steps 1–3 of `CLAUDE.md` §2 (impact analysis → strategy → approval
  gate) as written artifacts. The commits are small and the user's words are quoted in
  `00-idea.md`, so there was a requirement; there was no analysis to check the code
  against.
- **The slice is unreviewable on the compliance axis.** There is no compliance-impact
  sub-analysis to walk row by row. I am not writing one here — that would be reviewing
  my own work. Section 7 below gives only what I could verify against slice 101's spec.
- There are no AC numbers for this slice. Section 5 walks the user's own two sentences
  and her three recorded decisions instead, and the four slice-101 ACs the change
  touches.
- `00-idea.md` itself says "**to be confirmed at this slice's own brief gate**" and
  lists **three** things in scope. Two of them — **Branch as a Group by**, and the
  check that the branch filter already exists — are **not in this diff**. If the user
  narrowed the slice to the Held chip plus the filter fix, that decision is not written
  down anywhere I can read. **Must know** (see section 9).

`00-idea.md` is honest and useful. This is not a paperwork complaint for its own sake:
with no spec, nothing fixes the scope, and section 2 below is a direct result.

---

## 2 · Findings, worst first

### F1 · Major · P2 — a person plus a branch they are not in is now a silent dead end

**Files:** `attendance_correction.py:2487–2492` (the `who_filters` narrowing, unchanged)
read together with the new `everyone` list at `:2492–2503`, and
`portal.js:18771` (`d.everyone || people`).

**Proven, by reading both sides.**

Inputs / state: an HR Manager entitled to Store One and Store Two. She chooses
**Branch = Store Two**. The Person box is now drawn from `d.everyone`, which is the
caller's **whole scope** and is deliberately *not* narrowed by the chosen branch
(`:2492`, "never narrowed by the filters"). So it still offers Store One people. She
picks one.

What happens: the client sends `employee=<Store One person>` and `branch=Store Two`.
On the server, `people_ids = [subject]` (`:2473`) and then `who_filters["branch"] =
"Store Two"` is applied on top (`:2491`), so `people` is **empty**; the row loop drops
every row at `if not who: continue` (`:2570`); `total` is 0. The screen prints
**"No attendance recorded for this period."** (`portal.js:19087`, the `trState.only`
falsy branch) and the Download slot prints "No days to download for these filters."

Why that is wrong: there *is* attendance for that person in that period. The message
says the opposite, and nothing on screen tells her the two filters contradict each
other. Her complaint on 9 Dec was about controls that behave unexpectedly; this is a new
instance of the same class of problem, created by the fix for it.

This was **impossible before this slice**, in both orders. Choosing a branch first
narrowed the Person box to that branch (so a conflicting person was not offered);
choosing a person first narrowed `people` to that one person, so the Branch box offered
only that person's own branch. I traced both paths.

**Smallest fix, and it is smaller than what was built.** Build `everyone` from the scope
**narrowed by the chosen department and branch, but never by the chosen person** — i.e.
`who_filters` with the `name` condition dropped. That still meets the requirement (the
Person list no longer shrinks to the person you chose, and no box vanishes), it is one
filter dict instead of a new one, and the contradictory state cannot be reached. It also
makes the Person box *correct*: with Store Two chosen it offers Store Two people.

**If the user prefers the current "whole scope always" behaviour**, then the empty state
must say which filters are fighting, and F2 must be fixed too. That is a decision for
her, not for me — see section 9.

### F2 · Minor · P3 — the honesty line silently drops a filter that is on

**File:** `portal.js:18938`.

```js
var who = (d.people || []).filter(function (p) { return p.name === trState.employee; })[0];
if (who) parts.push(who.employee_name || who.name);
```

**Proven.** In F1's state `d.people` is empty, so `who` is `undefined` and the person is
**not named in the honesty line**, while `trState.employee` is still set. HR reads
"17 Nov – 30 Nov · Store Two · sorted by person, then date · downloads are logged" — a
line whose whole purpose (slice 101) is to say every filter that is on, now hiding one.
The line is drawn whenever `can_export` and `trDlOn()`, regardless of `total`
(`portal.js:18972`), so she does see it.

**Smallest fix:** look the person up in `d.everyone`, which always contains them, with
`d.people` as the fallback. One line.

### F3 · Minor · P3 — one held day, two chips, for exactly the login this slice is for

**File:** `portal.js:18848–18850` (the P-1 suppression) and the new chip at `:18841`.

**Proven by reading three files.** The "No clock-out" chip is suppressed only when
`hd.hold_on` is true. `held_team.held_days` returns `hold_on: False` when the caller has
no linked Employee record (`held_team.py:66`). Slice 101's own spec records this at
§10.9 note 9 and left it open as Q-8.

Inputs / state: a central HR login (HR Manager, a Company permission, **no** Employee
record), at a company with the hold switched on, 5 held days in the period each with one
punch. `_flag` reads each as `no_clock_out`, so `counts.no_clock_out = 5`; the new
counter at `:2576` also gives `counts.held = 5`.

What happens: the chips row shows **"No clock-out 5"** and **"Held 5"**, side by side,
for the same five days. Both chips, when pressed, return the same five rows. The new
chip is labelled plainly "Held", not "Held: everyone", because `hd.hold_on` is false.

Why that is wrong: the chip row is how HR decides what to look at, and the numbers now
double-count. Worse, "No clock-out" tells her to chase a missing punch, while "Held"
tells her the day is already held and unpaid — contradictory advice about one day, to
the one persona this slice exists to serve (`00-idea.md`: "central HR almost never sees
it").

This is pre-existing in origin (Q-8, not fixed in 101) — but slice 102 is the slice that
puts the second chip next to it, which is what makes it visible. I am not ruling on the
fix: suppressing `no_clock_out` whenever `counts.held` is set would also hide genuine
no-clock-out days at a company that later switched the hold off. **Escalate to
`hrms-business-analyst`** (section 9).

### F4 · Minor · P3 — the extra query and ~31 KB are avoidable on the common load

**File:** `attendance_correction.py:2496–2503`.

**Proven from the code.** `everyone` is a **second** `get_all` over the same `scope_ids`
as `people` (`:2505`). When no filter is on, `people` is already the whole scope and
already carries `name`, `employee_name`, `department` and `branch` — which is exactly
what the client used to derive these three lists from. So on an unfiltered load, and on
every page turn, the extra query and the extra ~31 KB are **pure duplication**.

`nfr-budget.md` §2, row "A scope inside a query", says the scope stays in the database
and is never "a list of ids read into Python and shipped back as `IN (...)`". This
function already did that before the slice; the slice adds a second statement over the
same list.

**Cheaper shape, and the client already supports it.** `portal.js:18771` reads
`d.everyone || people`, so the fallback exists. Omit `everyone` (leave the key out, or
`None` — **not** `[]`, which is truthy in JS and would empty the box), and derive
`departments`/`branches` from the `people` rows already read, whenever `employee`,
`department` and `branch` are all empty. Zero client change, no extra query, no extra
bytes on the common load. Read the whole scope only when a filter has narrowed `people`.

My plain answer on cost at 495 people is in section 6.

### F5 · Nit · P4 — a duplicated condition that will drift

**File:** `portal.js:18844`. The label chooser repeats, character for character, the
manager-chip condition from `:18834`
(`hd && hd.hold_on && !hd.nobody && (hd.total || trState.only === "held")`). Two copies
of a four-clause condition ten lines apart will not stay equal. Extract it to a
one-line helper beside `trOnly()`.

### Nits, collapsed

- `HELD_CHIP = "held"` (`attendance_export.py:55`) is a constant for a four-letter
  literal used three times in one module. It reads fine; it also buys nothing the
  literal does not. Delete-or-keep, no strong view.
- `test_a_manager_asking_for_held_still_sees_only_their_own_team`
  (test module line 125) asserts on a **set of employees**, so it would pass even if the
  Held selection returned every one of that person's days. It proves scope, which is
  what its name says — just do not read it as proof of the filter.

---

## 3 · What I checked and found correct

### (a) Scope and disclosure — no widening, proven

**The key fact, and it is the one that settles the question:** `people` was **already**
the caller's whole Active scope before this slice, and `people` was already in the
reply, carrying `employee_name`, `designation`, `department`, `branch` and (for
exporters) `company` and `employee_number`. `everyone` carries **only** `name` and
`employee_name` (pinned exactly by the test at line 193–195). So `everyone` is a
**narrower** record than something already being sent.

The one real change: when a filter is on, `people` was narrowed and `everyone` is not.
So a filtered call now also returns the names of the caller's whole scope. That set is
identical to what the same caller gets by clearing the filter, which they can do with
one click. **Inferred, resting on the above: this slice discloses nothing a caller could
not already see on the same screen.**

Per persona, from the code:

| Caller | `scope_ids` comes from | Result |
|---|---|---|
| Branch-scoped HR (company + Branch permission) | `permitted_employee_filters()` → `{"company": in [...], "branch": in [...]}` plus `status: Active` (`:2452`) | Their branches only. **Fails closed**: `branch in ['Store One']` cannot match an employee whose branch is empty. Proven in `access.py:263–280` and asserted by the test at line 183, which names `no_branch` explicitly. |
| Company-scoped HR | same filters, no branch key | Their companies only. Test line 185 asserts the other company's person is absent. |
| Line manager | `scope_ids = list(team)` = `_reports_to(me, deep=depth=="all")` (`:2466`) | Their own reports only. Test line 190 asserts exactly `{in_mine}`. |
| System Manager / Administrator | `permitted_employee_filters()` returns `ALL_EMPLOYEES` **before asking about branches** (`access.py:323`) | Site-wide. |
| Central HR (`permitted_companies()` empty) | `scope = {"status": "Active"}` only (`:2447`) | **Every active employee on the site.** |

**The slice-101 M1 defect is not reintroduced.** `limited_branches` is still read from
the settled scope — `(scope.get("branch") or [None, None])[1]` at `:2463` — and the
diff does not touch that line. So a System Manager who also holds a Branch permission
gets `branches_limited_to: None`, which is the truth about their query. **Proven**: the
line is unchanged in `git diff ffdbc40f..HEAD`.

Two honest consequences of that same short-circuit, both **pre-existing and not made
worse**, but now also true of the new lists:

- A System Manager with a Branch permission gets site-wide `everyone`, `departments`
  and `branches`. That matches the rows they already get.
- A **central HR** login gets `everyone` = every active employee on the site, across
  companies. That matches `people` for the same caller (the ALV-259 arm, and slice
  101's own `test_central_hr_with_no_company_entitlement_still_sees_everybody`). The
  new keys have **no test pinning this widest case**, so a future narrowing or widening
  of that arm would go unnoticed on three keys instead of one. P3; worth one test.

`employee` still goes through the same `_subject()` gate it always did (`:2470–2472`);
the refactor moved the branch but not the gate. **Proven** by reading the before and
after side by side.

### (b) Export versus screen — the same set, and the whole set

**Proven.** `export_team_days_csv` calls `team_days` with `start=0,
page_length=10_000_000, limit=10_000_000` (`attendance_export.py:93–96`), so
`size = min(page_length, limit)` is 10 M and `page` is the whole filtered list — not the
visible page. It then refuses if `len(rows) != out["total"]`
(`:107–108`). Same `only`, `department`, `branch`, `employee`, `from`, `to`.

`depth` is not passed by the export. That cannot cause a mismatch: the export requires
`_export_standing() == "yes"`, which requires `_may_review()`
(`attendance_correction.py:334`), and for such a caller `team` is `None`, so `depth` is
never read. **Proven** by following both functions.

The screen and the file ask for the same chip because both now go through `trOnly()`
(`portal.js:18712` and `:19037`). The JS test I ran asserts both payloads carry
`only: "held"`.

**Could any combination make the file wider than the screen?** I could not construct
one. The file comes from one `team_days` call and the module reads no table of its own
(a structural test in slice 101 enforces that). F1's combination makes both **empty**,
not wide.

Audit and rate limit: the rate limit decorator is outside the chip logic, so `held` is
limited exactly like every other chip (`:60–63`). The audit row records
`chip=held` (`_reference`, `:142`) and the filename carries `_Held_` (`:255`). Both
asserted by the test at lines 97–102 — **unverified by me, see section 0.**

### (c) Held correctness — right definition, both shapes

**Proven.** `held_day.HELD == "Held"` (`held_day.py:20`). Selection is
`r.status == held_day.HELD` (`:2578`) on rows already filtered to `docstatus: 1`
(`:2521`). That is the same definition `held_team.held_days` uses
(`held_team.py:73`). Because it keys on the **status** and not on `_flag`, it finds a
held day with one punch (`no_clock_out`) and a held day with two (`ok`) alike, and it
finds nothing that is not held. The builder's description matches the code.

One consequence worth stating: `counts["held"]` is counted **in addition to** the flag
count, not instead of it, so the chips no longer sum to the "Everything" total. For an
HR login with a linked Employee record and the hold on, `no_clock_out` is suppressed, so
most of the overlap is invisible. For the central login it is not — that is F3.

### (d) The filter fix — holds for all three boxes, both directions

**Proven, by running the JS suite and by reading `trBar`.**

| Case | Result |
|---|---|
| Choose Branch → Department box (unset) stays, with every department | Holds. `depts` comes from `d.departments` (`:18757`), not from `people`. JS check "a branch that holds one department still draws the Department box" passes, and it *can* fail: with the fix reverted, `narrowed` gives one department, `depts.length > 1` is false and the box is not drawn. I traced that. |
| Choose Branch → Branch box stays, selected, with "All" and the other branch | Holds, 3 options. |
| Choose Department → Branch box stays | Holds (Python test line 139; JS AC-65). |
| Choose Person → Person box still lists everyone | Holds, 3 options (JS check). With the fix reverted the box would have 2, so this check can fail. The builder said they had not proved M6 in isolation; I traced it, and it does fail for the right reason. |
| Unset each ("All" / "Everyone") | Holds. The page reloads unfiltered and each box lists everything again (AC-64, AC-65, and `trState.employee = ""` → `people_ids = scope_ids`). |
| A box with genuinely one value and nothing chosen draws no box | Still true (AC-66 passes with the new keys). |

The case that defeated the first attempt — choosing one filter making a **different,
unset** box vanish — is the first row, and it is fixed at the right level: the server now
sends the scope's lists instead of the client inferring them from a filtered reply.

### (g) Test honesty

Taking habit 5 seriously: I could run only the JS suite, and I made the two new filter
checks fail on paper by tracing the reverted code path. For the Python module I read
every test and asked of each "could this ever have shown the fault".

Tests that **can** fail for the right reason, with an independent oracle:

- `test_a_branch_scoped_caller_is_offered_only_their_own_people` (line 171) — compares
  `everyone` against `permitted_employees()` computed separately **as that user**, and
  names `no_branch`, `in_theirs` and `in_b` as people who must be absent. If `everyone`
  widened to the whole site this fails; the two sides cannot break together.
- `test_choosing_a_person_or_a_filter_keeps_every_person_in_the_list` (line 165) —
  asserts set **equality** across three filters, with a control first.
- `test_held_download_is_exactly_the_held_days_for_system_manager` (line 73) — exact
  set, plus a control that the unfiltered file is longer. Fails if the chip matches
  nothing *and* if it matches everything.
- `test_a_store_hr_login_gets_only_their_store_held_day` (line 81) — exact set plus a
  control proving the wide caller does see the other two rows, so an empty file cannot
  pass it. This is the pattern the docstring promises, and it is kept.
- The two amended tests (`test_only_five_real_chips_AC22`,
  `test_a_chip_that_is_not_a_chip_is_refused_over_http...`) keep a refusal case
  (`bulk`, `ok`, `nonsense`, `Held` with a capital H, `x' OR '1'='1'`), so lifting the
  `held` refusal did not leave the allow-list unguarded. `only="Held"` is still refused
  — I checked the comparison is case-sensitive against the literal `"held"`.

The fixture turns three existing submitted rows into `Held` with `db.set_value`. That is
how the engine itself writes the status (`held_day.py`, "only the engine writes these,
with db.set_value"), and because selection is on status alone the fixture can show the
behaviour. **No test in this slice cannot fail**, with the one caveat named in the Nits.

**Gaps.** Nothing tests F1's contradictory combination (nobody thought of it). Nothing
pins central HR's `everyone`. Nothing asserts the audit row's `scope` string for a
held-only download.

---

## 4 · The seven dimensions: claim versus code

There is no impact analysis, so there is no claim to check against. My own reading:

| Dimension | Before → after | Finding |
|---|---|---|
| Performance | 1 scope read → 2; +~31 KB per reply at 495 people | **Degraded, avoidably.** F4. Within budget; mostly waste. |
| Security | unchanged | **Neutral.** No new endpoint, no new parameter that picks a doctype or a path, no `ignore_permissions` added, no SQL. The `only` allow-list on the export gained exactly one value. |
| Reliability | unchanged | **Neutral.** No external call, no job, no write. `team_days` stays a read. |
| Scalability | the ids-into-Python pattern now runs twice | **Slightly degraded.** At the budget's 2,000-employee design point this reply is ~0.5 MB, most of it `people`, which is pre-existing. F4's fix removes the new half. |
| Maintainability | +1 helper (`trOnly`, good), +1 duplicated condition (F5), 3 new reply keys | **Mixed.** `trOnly()` is a real improvement — the screen and the download can no longer disagree about the chip. |
| Data integrity | no writes | **Neutral.** |
| Compliance / privacy | `everyone` is a new list of names in the reply | **Neutral in substance** (section 3a), **unreviewable on paper** (section 1). |

---

## 5 · Requirement verification (no spec, so against her words)

| What she asked | Met? | Evidence |
|---|---|---|
| "add Held filter" on the attendance page | **Met** | `portal.js:18841–18846`; `attendance_correction.py:2576–2578`; JS checks pass. |
| "when the download button is clicked only filtered data based on chosen filters only, needs to be downloaded" | **Met** | `attendance_export.py:93–108`; `trOnly()` feeds both; section 3b. Already true for the other chips in 101; the Held chip now joins them. |
| "the filters are appearing and disappearing… This shouldn't happen" | **Met**, and **overshot** | Section 3d. The overshoot is F1. |
| Decision: just the Held chip, no other new chips | **Met** | `TR_FLAGS` and `FLAG_WORDS` unchanged (proven in the diff); one new chip. |
| Decision: build the export to follow it | **Met** | As above. |
| Decision: fix the Person box the same way as Department and Branch | **Met** | Commit `0f3d883f`. |
| Decision: finish the tests before anything moves | **Partial** | Tests exist and read well; **I could not run the Python ones** (section 0), and there is no test report. |
| `00-idea.md` scope item 2: Branch as a Group by | **Not built** | Group by still offers Person and Date only. Deliberate or dropped? Section 9. |
| `00-idea.md` scope item 3: check the branch filter already exists | **Not written down** | The code shows it exists; no artifact records the answer. |

Slice-101 ACs this diff touches:

| AC | Was | Now | Verdict |
|---|---|---|---|
| AC-22 "only real chips" | `held` refused | `held` accepted; `bulk`, `ok`, `nonsense` still refused | **Deliberately superseded**, with the reason written in the test docstring and in `00-idea.md`. Correct handling. The spec text in 101 is now stale and should carry a pointer. |
| AC-40 / §10.9 "Needs a look is empty for a Held row" | held | held | `_csv:232` unchanged; the new test asserts `{""}`. |
| AC-63 to AC-69 (ALV-619) | box stays when chosen | box stays **and** keeps every choice | Strengthened; the JS checks were tightened from 2 options to 3. |
| AC-50 (honesty line names the filters) | named the person | can drop the person | **F2.** |

---

## 6 · Cost: my plain answer

**Is +31,829 bytes and +1 query acceptable for a 495-person tenant? Yes — but roughly
all of it is avoidable, and I would not ship it as it stands.**

The absolute numbers are fine. 135 KB is inside `nfr-budget.md` §2's 1.5 s p95 for an HR
view on broadband, and the extra query is one grouped read, not a query in a loop. There
is no budget line this breaks.

What I object to is that the **whole** of the extra cost lands on the case that does not
need it. On an unfiltered load — the first load, and every page turn — `people` already
contains the entire scope with these very fields, so the second read and the 31 KB are
duplication of data already in the same reply. And the one-person case going 454 →
32,283 bytes is backwards: choosing a person is the thing HR does to make the page
*small*, and it now makes the reply ~70× bigger. (Those figures are the builder's; I did
not measure them. They are **consistent with the code** — ~495 × ~60 bytes of
`{name, employee_name}` ≈ 30 KB — and the query delta of +1 / +3 matches the paths I
traced, including `permitted_companies()` being called twice at `:2448–2449`.)

**A cheaper shape was available, and the client already supports it.**
`portal.js:18771` reads `d.everyone || people`. So: omit `everyone` from the reply when
`employee`, `department` and `branch` are all empty, and derive `departments` /
`branches` from the `people` rows already read. No extra query, no extra bytes, no
client change. The scope read happens only when a filter has narrowed `people` — which
is the only case the fix was for. **One caution:** it must be *omitted* or `None`, never
`[]`, because `[] || people` is `[]` in JavaScript and would silently empty the Person
box — the "an empty list must not be mistakable for configured-to-show-nothing" trap.

"Only when the box is opened" would need a second endpoint and a second permission
surface. I do not recommend it.

---

## 7 · Compliance

**Unreviewable as a slice** — no compliance-impact sub-analysis exists (section 1). What
I can say against slice 101's inherited obligations:

| Obligation (from 101) | Mechanism in this diff | Test | Verdict |
|---|---|---|---|
| Exported set ⊆ `permitted_employees()` for every caller who can download | `scope_ids` unchanged; `only=held` narrows, never widens | test lines 81–89 (store and company callers) | **Discharged** (test unverified by me) |
| Every download recorded before the file is built, filters named, no person named | `_reference` gains nothing; `chip=held` flows through the existing path | test line 97 | **Discharged** (unverified) |
| `branches_limited_to` must come from the settled scope, not `permitted_branches()` (M1) | line `:2463` untouched | inherited 101 test | **Discharged, proven by the diff** |
| No new personal-data field reaches a log, an export, a notification or a prompt | `everyone` goes to the screen only; `_csv` iterates named columns, so a new reply key cannot reach the file | inherited structural test | **Discharged** |
| A new list of names in a reply gets a sensitivity answer | — | — | **Not discharged**: no artifact classifies `everyone`. It is narrower than `people`, which is already sent, so the substance is fine; the record is missing. |

---

## 8 · What to delete

1. **The duplicate scope read** (`:2496–2503`) on the unfiltered path — F4. This is the
   subtract-pass answer: ~31 KB and one query, deletable with three lines and no
   behaviour change.
2. **The "whole scope, never narrowed" rule for `everyone`** — F1. Narrowing it by
   department and branch (but not by the chosen person) is *less* code than what is
   there and removes a defect.
3. **The duplicated chip condition** at `portal.js:18844` — F5. Delete one copy into a
   helper.
4. `HELD_CHIP` (`attendance_export.py:55`) — optional; the literal reads the same.

Nothing else. The change is genuinely small: no new DocType, no new endpoint, no new
setting, no flag, no shim, no dependency, no migration. On the cost ladder this sits at
rung 4 (new code in existing functions), and I can see no cheaper rung — three reply
keys and one chip cannot be done with configuration or a Custom Field.

---

## 9 · Open questions and escalations

**Must know — these change the verdict.**

1. **Was the slice narrowed to the Held chip and the filter fix?** `00-idea.md` lists
   three things in scope "to be confirmed at this slice's own brief gate", and Branch as
   a Group by is not built. My reading is that she narrowed it on 9 Dec and the
   narrowing was not written down. If so, this is a paperwork gap. If not, the slice is
   incomplete against its own idea. Ranked provisionally as a paperwork gap.
   *Owner: `hrms-product-manager`.*
2. **F1 — which behaviour does she want?** Decision needed: should the Person box offer
   the whole scope (today's build, which allows a contradictory pair of filters), or the
   scope narrowed by the chosen department and branch (my recommendation, which still
   meets her "the list must not shrink to the person I chose")? Conflict: her 9 Dec
   words against a self-consistent screen. Affected: every HR Manager with more than one
   branch — both live tenants. Risk if it waits: an HR person concludes a real person has
   no attendance. *Owner: her, on my recommendation; `hrms-fullstack-engineer` for the
   fix.*

**Should know.**

3. **F3 — the double chip.** Decision needed: for a login with no Employee record, should
   the `no_clock_out` chip be suppressed when held days are present? A business rule
   about what a held day *is*, not a code question, and slice 101 already parked it as
   Q-8. *Owner: `hrms-business-analyst`.*
4. **Should the Python suite be run before this moves?** I could not. My view: yes —
   one bench run on a worktree-mounted stack, which is also the only way the audit-row
   and filename claims become proven rather than read.

---

## 10 · What was done well

- **`trOnly()` is the right call, made at the right level.** One helper feeding both
  `trLoad` and `trDlGo` means the screen and the file cannot drift about which chip is
  on. That exact class of drift is what slice 101's AC-86 exists to catch; this removes
  the possibility instead of testing for it.
- **Treating Held as a status and not adding it to `TR_FLAGS`.** `TR_FLAGS` and
  `FLAG_WORDS` are untouched, and selection is `r.status == held_day.HELD`. That is the
  truthful definition, it agrees with `held_team`, and it is why the chip finds a held
  day with two punches — which a flag-based chip would have missed in silence.
- **Lifting the `only=held` refusal deliberately, and saying so in the tests.** Both
  amended tests carry a one-line reason pointing at the new module. A test weakened
  without a reason is how controls rot; this one is signposted.
- **Keeping a paired control in every scope test.** "Every scope test is paired with a
  caller who does see the row, so an empty file cannot pass it" — that is the lesson from
  slice 016 applied without being asked, and it is why I believe these tests.
- **Not reintroducing the slice-101 M1 defect.** The refactor moved the scope block and
  left `(scope.get("branch") or [None, None])[1]` exactly as it was.

---

## 11 · Confidence

**Proven:** the scope logic and the fail-closed branch behaviour; the Held definition and
selection; export-equals-screen and whole-set-not-page; the filter fix for all three
boxes in both directions; the JS suite result (72/0, run by me); no merge conflict with
`origin/dev`; the absence of slice papers; every finding above, each traced to a file and
line.

**Inferred:** that this slice discloses nothing a caller could not already see (rests on
`people` already being the whole Active scope with more fields than `everyone`); that the
builder's byte and query figures are right (they are consistent with the code; I did not
measure them).

**Not checked:** the Python test suite — no bench mounts this worktree; the audit row,
filename and rate-limit behaviour at runtime; any measurement on a real tenant; whether
DTC or AAHR has a central HR login, which would decide how often F3 is seen; screen
behaviour in a browser, including F1 and F2 as a user would meet them.

**Unreviewable:** the compliance axis, for want of a sub-analysis (section 1).
