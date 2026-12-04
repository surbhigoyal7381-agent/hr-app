# 05 Senior architect review — ALV-573 flag-drift detector

**Verdict: SHIP WITH FIXES.** The detector does what it says, writes nothing, reuses
`punch_fix.outcome` rather than re-judging a day, and is wired in with real fault
isolation. Nothing I found blocks a push to `dev`. Two small fixes are worth making
before `main`, and four more are accept-or-track.

**Nothing here is a P0 or a P1.** No leak, no write, no permission bypass, no pay-safety
defect.

## Where I looked, and what I ran

Labels: **proven** = I read the line or ran the command and saw the output.
**inferred** = follows from what I read. **not checked** = I did not look, or could not.

- Worktree `/Users/mac/hr-app/.claude/worktrees/alv-573-flag-detector`, branch
  `alv-573-flag-detector`, HEAD `070a2958`, two commits on `origin/dev` `4fa61064`.
- **`git fetch origin dev` succeeded under me** (the engineer's note says it failed —
  the network is back). `origin/dev` is still `4fa61064`. **Nothing came in from anyone
  else, and there is nothing to rebase.** Proven.
- Diff read in full, plus the surrounding code the change now depends on:
  `punch_fix.day_state`/`outcome`/`DAY_FIELDS`, `held_day._day_logs`/`worked_out`,
  `payroll_rules_apply.aside_filter`/`shift_day`/`_punches`, `data_review` in full
  (`existing_items`, `apply_findings`, `recheck`, `_line`, `_words_for`,
  `tell_hr_about`, `_readable_by`, `ACTIONS`, `data_review_confirm`), the Data Review
  Item controller, `drCard` in `portal.js`, `hrms` `Attendance.on_cancel`,
  `field_app_access.checkin_query_conditions`, `org_figures`, `hr_api`.
- **Ran, on the engineer's own stack** (`alv573-bench` + `alv573-db` + `alv573-redis`,
  site `test_site`, image `dev-52f54cf`, with this worktree bind-mounted — mounts
  checked with `docker inspect`):
  - `test_flag_drift_alv573` — **15 tests, OK**, 254 s.
  - `test_flag_drift_page_alv573` — **2 tests, OK**, 7 s.
  - `scripts/check_app_integrity.py` — **1090 checks, OK** (run on the Mac).
  - `node --check portal.js` — OK.
  - So the engineer's "17 tests pass" figure is **confirmed by me**. I did **not** re-run
    the neighbour modules (`test_data_review_012` and the rest) and I did not run the
    full suite — the 7.75 GB Docker VM. **Not checked.**
  - I stopped the three containers again afterwards, leaving them as I found them.
- `grep -E "set_value|insert|save|commit|delete|db.sql|submit|enqueue|subprocess|open\("`
  over `flag_drift.py` returns **nothing**. The read-only claim is **proven by me**, not
  taken from the brief.

**What I could not check:** no browser look at the new card (server data only); no
measurement of wall time on DTC-size data; no run on any live or dev site; the other
tenants' numbers (Grace, aahr, PPJ).

## The answers to the five questions you asked

### 1. Scope creep — is the reason sound, and is it the smallest fix?

**The reason is sound, and two of the three extra edits are required. One sentence of
the reason is wrong.**

- `_line`: **required, proven.** `_line`'s last line has no rule test — it returns the
  leavers sentence for *any* unknown rule (`data_review.py:947`, and the same line at
  `origin/dev:905`). `_words_for` calls `_line(r)` for every row, so without the new
  branch the first morning mail about D21 would have read "nobody has a leaving date in
  the last 12 months". Not cosmetic: that mail is the alarm.
- `data_review_items` + `portal.js`: **required as a pair, proven.** Without the Python
  branch, a D21 row counts in `open_count` and in the menu badge but draws no card — HR
  reads "1 needs review" with nothing on the page. Once a card *is* produced, `drCard`'s
  chain ends in a bare `else` that draws "Leavers and attrition"
  (`portal.js:16004`), so the JS branch is needed too.
- **The wrong sentence:** the notes and the runbook say old code "fell through to a
  Leavers **card**". It does not — the card loop uses
  `elif r.rule in ("D18-1", "D18-2")` (`origin/dev` line 1254), so the symptom of the
  gap, and of a rollback, is a **phantom count with no card**, not a wrong card. Fix the
  wording in `03-implementation-notes.md` and `08-release-runbook.md` §4; the rollback
  step (set D21 rows to `Cleared`) is right either way.
- The DocType Select option: **required.** `item_type` is `reqd` and a Select, and
  `Doubtful day` cannot be reused because `org_figures.py:119` and `:235` use that exact
  string to take days out of leaders' attendance figures. Proven.
- **Subtract pass on the diff — what I would delete:** three lines, one constant and one
  button filter. See "What to delete". Nothing structural. 125 lines of detector, 53 of
  wiring, 288 of tests is a lean build for this, and **no upstream `frappe`/`erpnext`/
  `hrms` file is touched** (proven from the diff).

The real gap is in the paperwork, not the code: `00-impact-analysis.md` §1.1 still says
"Every existing function — **not changed** (0 signatures, 0 bodies)" and "callers of what
I change is zero". Three existing functions changed. See M3.

### 2. Is the comparison right? Do the 186 hours-or-marks-only days belong?

**Yes, they belong — but the card should separate them, because they are not the same
kind of wrong.** I traced where each compared field is actually read:

| Field that differs | Who reads the **stored** value | So the consequence is |
|---|---|---|
| `status` | the pay engine — `payroll_rules_apply.py:852` reads `attendance.status` into `marked_absent` | **money**, and leaders' figures |
| `working_hours`, `late_entry`, `early_exit` | **not** the pay engine — `_punches` reads check-ins and says so in its own docstring ("Read from Employee Checkin, never from `Attendance.working_hours`"). But `org_figures.py:183` reads `a.late_entry`, and `attendance_analytics.py:278`/`:303` read `late_entry`, `early_exit` and `in_time` | **what HR and leaders see** (late arrivals, short days), not pay |

All proven by reading those lines. So the 186 are a real reporting fault, not noise, and
dropping them would hide it. What is wrong is that one number hides two meanings: HR sees
"365 days do not match" with no way to tell the 151 that change a status from the 214 that
do not. `_finding` already sets every count field, and `absent_count` and
`checked_in_count` are unused by D21 — carrying "days whose status would change" and
`from_held` costs no schema and no migration. See M2.

### 3. Correctness against `outcome`

**It has not re-implemented the judgement, with one three-line exception.** Proven:

- `preview` calls `punch_fix.outcome(row)` and nothing else decides the day. `outcome`
  itself reads the counted punches through `held_day._day_logs`, which already applies
  `aside_filter()` and folds repeat scans, and forces Held on an odd count. So the
  detector cannot disagree with the review card or the approval.
- The candidate query uses the same `aside_filter()` and the same `shift_day` (ALV-402)
  as the engine, and the same two-day read window as `_day_logs`. Proven.
- `row.shift` empty can never reach `worked_out`'s `get_cached_doc("Shift Type", ...)`,
  because `day_state` returns `noshift` first. Proven.
- **The exception:** `flag_drift.py:111` re-implements `day_state`'s first two answers —
  `"unmarked" if status == "Active" else "left"` — rather than letting `day_state` answer
  for a day with no row. It is correct today (I compared it with `punch_fix.py:302-306`),
  but it is a copy of someone else's precedence rule. See N1.
- **Silent drift risk:** `outcome` returns a dict, and `preview` compares four of its
  keys. If `outcome` ever grew a fifth thing a day can be wrong about, the detector would
  quietly stop seeing it. No test pins the key list. Low: the three transition tests
  carry exact expected statuses, so a change in `outcome`'s *rules* fails them. Nit, N2.

### 4. The 62-day cap and the 2026-10-31 floor

**Both are enforced where they cannot be bypassed — proven.** `preview` is the only
entry point: it is not whitelisted, `grep` finds exactly one non-test caller
(`data_review._flag_drift`), and both checks are the first two statements. The morning
caller clamps to `max(FIRST_DAY, as_of - 35)` and `as_of - 1`, so it can never trip the
throw and never reads today, whose punches are still arriving.

Two notes on whether they are *right*:

- **`MAX_DAYS = 62`** is the useful guard and does its job.
- **`FIRST_DAY = date(2026, 10, 31)`** is DTC's `process_attendance_after`, hardcoded and
  applied to every tenant. CLAUDE.md §4 says organisation config does not belong in code.
  It is also about to stop mattering: from **about 5 December 2026** the 35-day window
  starts after 31 October, so the `max()` never binds again and the constant only guards a
  manual run — which `MAX_DAYS` already bounds. See N3.
- `preview` **will** accept `to_date = today`, while the morning rule deliberately will
  not. A person running it by hand for today gets days whose punches are still arriving
  reported as drift. One line of docstring, or one line of code. N4.

### 5. The two tests that were not break-tested

I did not need to break them; the code settles it.

- **`test_the_run_writes_no_attendance_and_no_punch` can pass on completely broken code.**
  `run_morning_checks` swallows any exception from the drift step
  (`data_review.py:277-281`) — the engineer's own
  `test_a_fault_in_the_check_never_stops_the_other_rules` proves it does. The test then
  asserts only that Attendance and Employee Checkin rows are unchanged, and asserts
  nothing about the finding existing. So a detector that raised on every row, or did
  nothing at all, passes it. **The read-only claim is still proven** — by
  `test_it_writes_nothing` at the preview level, which would fail if `preview` raised —
  but this test is not the second proof it is presented as. One line fixes it:
  `self.assertTrue(self.record())`. See M1.
- **`test_a_second_run_changes_nothing_and_tells_nobody_again` is a real test.** With a
  dead step, `tell_hr_about` is never called and `assert_called_once` fails. Its blind
  spot is narrower: it compares the end state, not the writing. A second run that
  pointlessly re-saved the record (a Version row every morning) would still pass, because
  the status and counts land the same. Add the record's `modified` stamp to the compared
  tuple. Same finding, M1.

**The three shapes of test that cannot fail (`feedback-test-must-be-able-to-fail`):**

| Shape | Present? |
|---|---|
| Patches the thing under test | **Partly, and mitigated.** `TestTheMorningRule` patches `tell_hr_about` and asserts it was called — an inner call, not an email. But the sentence itself is tested for real by calling `dr._line(row)` on a stored row, and `_words_for` is proven to call `_line` for every row. Accept. |
| Fixture writes what the code reads, not what the product writes | **No, and notably well done.** The repeat-scan case is produced by the real ALV-337 `before_insert` hook and the test *asserts its own premise* (`len(repeat) == 1`). The flagged punches are real rows with the flag set and the link empty — the shape `hrms` `skip_attendance_in_checkins` leaves, and the shape `Attendance.on_cancel` leaves too (it clears the link and leaves the flag: `attendance.py:247-262`, proven, so cancelled days become candidates as intended). |
| Fixture derived from the constant under test | **No.** `test_the_range_is_bounded` hardcodes `2026-10-30` and 70 days against a floor of 31 Oct and a cap of 62. Raising either constant makes the test fail, which is what you want. |

A fourth check of my own — *could this evidence ever have shown the behaviour?* Yes for
every test I read: each of the six fixture employees produces a different branch of the
judgement, and the engineer's break list names the exact assertion that failed for 15 of
17.

## Findings, worst first

### M1 · P3 · Major-leaning-minor — one "it writes nothing" test cannot fail

`tests/test_flag_drift_alv573.py:236` (`test_the_run_writes_no_attendance_and_no_punch`).

*Inputs/state:* `_flag_drift` raises on every call (a missing Select option before the
migrate does exactly this, and that is a state this release will really be in for seconds
to minutes). *What happens:* `run_morning_checks` catches it, logs it, writes no
Attendance and no punch — and the test passes, green. *Why that is wrong:* this test is
cited in the implementation notes as one of the two proofs of the slice's headline safety
claim, and it would report success on a detector that never ran.

**Smallest fix:** one line, `self.assertTrue(self.record())`, after the run. While there,
add the record's `modified` to the tuple compared in
`test_a_second_run_changes_nothing_and_tells_nobody_again` so a needless daily re-save
cannot hide. Debt label: **temporary debt**, removed by those two lines.

### M2 · P3 — HR sees one number that hides two different faults

`data_review.py:947-950` (`_line`), `:1289-1297` (the card), `portal.js:15984-15989`.

*Inputs/state:* DTC's real figures — 365 differing days, of which 186 are hours or marks
only and 151 change a status. *What happens:* the card and the mail both say "365
attendance days do not match their punches. 151 of them would go to Held."
*Why that is wrong:* the 186 affect only what HR and leaders *see*
(`org_figures.py:183`, `attendance_analytics.py:278`), while a status change feeds pay
(`payroll_rules_apply.py:852`). HR cannot tell which is which, and cannot size the work.
`from_held` — a day stored Held that the punches say is Present, the one direction that
is *holding* somebody's day up — is computed and then dropped on the floor.

**Smallest fix:** carry two numbers that already have free fields —
`absent_count` = days whose status would change, `checked_in_count` = `from_held` — and
add half a sentence to `_line` and the card. No schema change, no migration.
Alternatively accept it in writing and say so in the runbook. Debt label:
**acceptable simplification** only if you decide that HR does not need the split.

### M3 · P3 — the impact analysis no longer matches the code

`00-impact-analysis.md` §1.1 says "Every existing function — not changed (0 signatures,
0 bodies)" and "callers of what I change is zero". The diff changes three:
`run_morning_checks`, `_line`, `data_review_items`. The analysis was written for option C
alone and was not updated when you approved the morning rule, which needs all three.

*Why it matters:* the analysis is the artifact the next person reads to know what this
change can break. As it stands it says nothing can. The consequence was in fact tested —
the engineer ran `test_data_review_012`, `test_data_review_item_012`,
`test_data_review_page_012` and `test_punch_feed_alv440` and reports them green (**I did
not re-run them**) — so this is a documentation correction, not a code risk.

**Smallest fix:** one corrected table row in `00-impact-analysis.md` naming the three
functions and the neighbour modules that cover them.

### m4 · P3 — the card's Desk button opens the wrong list

`portal.js:15991-15992`. The button filters Employee Checkin on
`skip_auto_attendance = 1` and `attendance is not set` with **no company and no date**.

*Inputs/state:* DTC HR clicks it on 5 January. *What happens:* they get every flagged,
unlinked punch ever recorded in their scope — including set-aside punches, repeat scans
that fold to the same answer, and days before the window — about 2,611 rows at DTC, of
which the 365 drift days are a subset nobody can pick out. *Why that is wrong:* the
label says "Open the flagged check-ins" and the card is about 365 days; the list cannot
be reconciled with the number above it. The neighbouring feed card filters by branch and
by date, so the pattern to copy is already there.

**Not a leak.** `checkin_query_conditions` is registered in `hooks.py:663` and scopes the
list to the viewer's own companies and branches in SQL; store HR never sees this card at
all (proven by `test_central_hr_sees_one_card_with_counts_and_store_hr_sees_none`).
**Smallest fix:** add the window as a `time: ["between", ...]` filter, or drop the button
and leave the sentence. This is also OPS-12's question in another form.

### m5 · P3 — a day whose status came from a request is always reported as drift

`flag_drift.py:112-120`, against `punch_fix.day_state` (`punch_fix.py:297-328`).

*Inputs/state:* an Attendance row stored **Work From Home** (or any status an Attendance
Request wrote) on a day that also has a flagged, unlinked punch. *What happens:*
`day_state` does not stop it — `attendance_request` being set takes it *past* the "hand"
test, and there is no leave and no final slip — so `outcome(row)` judges it, and
`outcome` can only ever return Present, Absent, Half Day or Held (proven:
`held_day.worked_out` delegates to `Shift Type.get_attendance`). So the day is reported
as `Work From Home -> Present`, for ever, and cannot clear.

*Why that is wrong:* it is a false entry in HR's queue, and a repair would quietly
destroy an approved WFH status. **The main session read DTC's 365 and found zero Work
From Home rows and zero rows linked to an attendance request, so there is no such day
today — I did not re-run that read, so for me it is `not checked`.** Other tenants:
**not checked by anybody** (DevOps §5.3 point 9 asks for it).

**Smallest fix:** one more `cannot_judge` word — treat a row with `attendance_request`
set, or a status `outcome` cannot produce, as `request` instead of comparing it. Three
lines. Debt label: **dangerous debt if any tenant uses Work From Home**; harmless at DTC.

### m6 · P3 — the card's words claim more than the detector looks at

`portal.js:15984`, `_line` at `data_review.py:947`, and commit `d76f8b8b`'s subject
("find days whose stored attendance differs from their punches").

The detector only ever sees a day that has a **flagged and unlinked** punch
(`flag_drift.py:86-88`). A day whose punches are all linked and whose stored totals are
still wrong is invisible to it — and ALV-570 says such disagreements exist on the UI
side. The module docstring is honest about the scope; the card, the mail and the commit
subject are not.

*Why that is wrong:* a reader of the card will take "365 days do not match their punches"
as the whole truth and will close the question. **Smallest fix:** two words in the card
sentence ("days with a skipped punch"), and one line in the runbook §2. Scope words in
the material under review are findings, so I am naming it rather than passing over it.

### Nits

- **N1** · `flag_drift.py:111` copies `day_state`'s left/unmarked precedence instead of
  letting `day_state` answer when there is no row. Three lines deletable, at the cost of
  one query per unmarked candidate day. Prefer the deletion: one less rule in two places.
- **N2** · Nothing pins the four keys of `outcome` the comparison reads. If `outcome`
  grows a fifth, the detector under-reports silently. A one-line assertion on the key set
  in the test would close it.
- **N3** · `FIRST_DAY` is DTC's `process_attendance_after` hardcoded for every tenant, and
  from about 5 Dec 2026 it never binds in the morning path again. Either delete it and
  let `MAX_DAYS` be the typo guard, or leave a comment saying it is DTC's date and only
  guards a manual run. Not worth code elsewhere (HR Settings for this would be
  over-engineering for one number nobody will change).
- **N4** · `preview` accepts `to_date = today`; the morning rule refuses it on purpose.
  Say so in the docstring, or refuse it.
- **N5** · `expected_count` means "days that would go to Held" for D21 and "people
  expected" for D5. Documented, and the alternative is a new field. Accept.
- **N6** · Doc correction: the "old code draws a Leavers card" line in the notes and in
  runbook §4 is wrong — old code draws no card, leaving a count with nothing behind it.
  The rollback action does not change.

## Acceptance check — what you approved, one by one

The slice has **no `01` brief, no `01b` design, no `01c` security and privacy
requirements and no `02` functional spec**: it is a defect slice whose agreed scope lives
in `00-impact-analysis.md` §8 and in your rules of 4 Dec. So the "ACs" below are those
decisions. **That also means this slice is formally unreviewable as a traced
requirements matrix, and there is no compliance-impact sub-analysis to verify row by
row.** I am not improvising one; see the compliance section.

| What you approved | Met? | Evidence |
|---|---|---|
| Option C: a read-only detector, repairs stay on `punch_fix` | **Met** | `flag_drift.preview`; my own grep finds no write, no SQL, no commit, no network, no shell. Proven. |
| Compares against `punch_fix.outcome`, the one function the card and the approval use | **Met** | `flag_drift.py:121`; `outcome` reads the punches itself through `held_day._day_logs`. Proven. |
| Counts in both directions, never suppressed; Held flips reported | **Met in `preview`, partial on the card** | `to_held` and `from_held` both computed; only `to_held` reaches HR's card and mail. M2. |
| Days it cannot judge are separated, not guessed | **Met** | `cannot_judge` by `day_state`'s own six words; `test_days_it_cannot_judge_are_counted_and_never_reported` passed under me. One missing word: M5. |
| One rule in the existing 06:30 check — no new job, queue, DocType, screen or report | **Met** | `data_review.run_morning_checks`, one card on the existing screen. One Select option added to an existing DocType. |
| Callable by hand for one company and a range | **Met** | `bench execute alvoraa_portal.flag_drift.preview`, not whitelisted, so no new client-reachable surface. Proven. |
| Nothing written to attendance, punches or slips | **Met** | `test_it_writes_nothing` (preview level) is the real proof; the morning-level test is weak — M1. |
| Explicit range from 31 Oct, capped | **Met** | Both checks are the first two statements of the only entry point. Proven. |
| No employee named in the finding, the card, the mail or a log | **Met** | `_finding` carries counts only; `_log_failure` logs company, stage and error type; `test_the_mail_sentence_is_its_own` asserts no employee id in the sentence. Proven, and it passed under me. |
| No employee notification, no auto-repair, no flag cleared, no change to Frappe's query | **Met** | Not present in the diff. |

## NFR check

| Budget (`nfr-budget.md`) | Measured or reasoned | Pass? |
|---|---|---|
| Query count the same for 20 people as for 1,000 | `test_the_query_count_does_not_grow_with_the_headcount` — passed under me (36.5 s). It warms caches, counts `frappe.db.sql` calls, adds 20 employees with punches and attendance, and asserts the same count and > 0. A real test. | **Pass**, proven |
| Anything over 2 s runs in a background job, never a request | The rule is deliberately **not** in `DAILY_RULES`/`DAY_RULES`, so HR's page re-check (`recheck`, called from `data_review_items`) never runs it. I checked `recheck`'s rule list: `DAILY_RULES` or `("D18-1",)` only. | **Pass**, proven |
| A scope stays in the database, never a Python list shipped back as `IN (...)` | The punch read is a database join (`employee.company`). The four later reads use `IN (people with a flagged punch)` — which in a wide feed fault can be the whole company. Recorded as a named exception in the implementation notes, which is what the budget file itself asks for. | **Named exception**, accept |
| Cost of the step inside the 900 s morning job | **Not measured by anyone.** Estimate from the code: 5 fixed queries plus about 2 per judgeable day; about 2,850 statements at DTC's 1,424 candidate days. I did not measure wall time and I did not run it on DTC-size data. | **Open** — DevOps OPS-10 owns it, and I agree it is a gate for `main`, not for `dev` |
| No cache, index, queue or denormalised field added without a number | None added. | **Pass** |

### The seven dimensions — claim vs. what the code does

| Dimension | Analysis claimed | My finding |
|---|---|---|
| Performance | Neutral | **Agree, with the measurement still open.** No request path touched; the heavy work is one step of a background job, and a tenant with no flagged punches costs one query and returns. |
| Security | Neutral | **Agree, and slightly better than claimed.** No write, no raw SQL, no whitelisted endpoint, no `ignore_permissions`. The card can never be confirmed because `ACTIONS` is an allow-list of `(item_type, rule)` pairs and D21 is not in it (`data_review.py:1137-1142`) — a structural refusal, not a UI flag. The Desk button's list is row-filtered by the existing `checkin_query_conditions`. |
| Reliability | Improves | **Agree.** Own step, own `try`, own commit; the other rules are committed before it runs and are never rolled back by it. Proven by reading and by the engineer's isolation test, which passed under me. One accepted sting, already in DevOps §5.2: a failure un-stamps "last checked" for every rule. |
| Scalability | Neutral | **Agree**, with the `IN (...)` exception above. Bounded by a 35-day window and by flagged days, not by headcount. |
| Maintainability | Slightly degrades | **Agree.** One more branch in a long `drCard`, count fields with rule-specific meanings, and the three copied lines in N1. |
| Data integrity | Improves | **Agree, proven by my own grep** rather than by the claim. Nothing is written; the page re-check cannot reach it. |
| Compliance / privacy | Neutral | **Agree.** Counts only everywhere a non-administrator can see them. The one thing worth saying out loud: `NOTIFY_FIELDS` already carries all three counts the D21 sentence needs, so the mail does not print zeros — a trap that was avoided, not luck. |

## Compliance check

**This axis is only partly reviewable, and I am saying so rather than filling it in.**
There is no `01c-security-privacy-requirements.md` and no compliance-impact
sub-analysis for this slice, so there is no obligation list to walk row by row. What I
could verify against `security-compliance-baseline.md` myself:

| Obligation | Mechanism in this diff | Test that proves it | Verdict |
|---|---|---|---|
| Personal data never reaches a log or an error message | `_log_failure` writes company, stage and error type only (unchanged by this diff); the detector's employee-level output goes to the terminal only and is never stored | the isolation test asserts `_log_failure(company, "flag drift", ANY)` | **Discharged** |
| No personal data in a notification to a non-entitled recipient | the finding holds counts only; `_readable_by` scopes by company and branch, and a D21 row has no branch, so branch-scoped HR is never mailed it | `test_the_mail_sentence_is_its_own`, `test_central_hr_sees_one_card_with_counts_and_store_hr_sees_none` | **Discharged** |
| No new visibility widening | no field added to a list view, export or API response; the one new Desk button is row-filtered by an existing permission query | the page test (store HR sees nothing) | **Discharged** |
| A record that attributes a decision to a named human | nothing in this slice makes a decision; repairs keep `punch_fix`'s existing who/when/how fields | — | **Not applicable** |
| Retention | nothing new is stored except one counts-only review row per company, which has no retention rule of its own | — | **Partial, and pre-existing.** Data Review Items are kept indefinitely today. Not this slice's debt; worth a line on the backlog |
| Fail-closed not downgraded to warn-and-continue | the new step fails closed (no record, logged, "last checked" not stamped) and no existing control was loosened to make a test pass | isolation test | **Discharged** |

No AI in this slice.

## What to delete

Small, and that is the honest answer — this build is lean.

1. `flag_drift.py:111` — the three-line copy of `day_state`'s left/unmarked precedence
   (N1). Let `day_state` answer.
2. `FIRST_DAY` (N3) — or a comment saying it is DTC's date and now only guards a manual
   run. `MAX_DAYS` is the guard that still earns its place.
3. The card's Desk button, if you do not want to narrow it (m4). A button that opens a
   list HR cannot reconcile with the number above it is worse than no button.

Nothing else. I looked for and did **not** find: a new DocType, a new settings page, a
feature flag, an abstraction, a cache, a dependency, a compatibility shim, a hook on a
shared doctype, or scope beyond the rule you approved.

**My own subtract pass:** I cut four findings from this review before writing it — three
"maybes" I could not trace to a concrete failure (a cross-company worry about the Desk
link, closed by reading `checkin_query_conditions`; a cancelled-attendance blind spot,
closed by reading `Attendance.on_cancel`; a double-clearing worry about the two
`apply_findings` passes, closed by reading `existing_items`'s default rule list) and one
style point about `drCard`'s length, which is the formatter's business and not mine.

## What was done well

- **Calling `outcome` instead of re-judging the day.** This is the decision that makes
  the detector trustworthy: the number on HR's card and the answer on the review card
  cannot disagree, because they are the same function.
- **Judging by the outcome, not by the reason the flag was set.** Seven places set that
  flag, three of them for perfectly real punches. Any classifier built on the reason
  would have been wrong within a month; a repeat scan folds to the same answer and drops
  out by itself, which is why ALV-337 is left alone.
- **The repeat-scan test asserts its own premise.** `self.assertEqual(len(repeat), 1,
  "the premise: ALV-337 flagged the 09:01 scan")` — the fixture is built by the real hook,
  and the test says out loud what must be true for it to mean anything. That is the
  antidote to the three shapes of test that cannot fail, written into the test itself.
- **Own step, own `try`, own commit.** The new rule cannot undo or hold back D5, D20, D6
  or D18 for the same company, and there is a test that breaks it on purpose to prove it.
- **The confirm refusal is structural.** D21 cannot be confirmed because `ACTIONS` is an
  allow-list, not because the card hides a button.
- **The engineer's own notes name what was not checked** — the Work From Home question,
  the unmeasured wall time, the two tests not break-tested. That honesty is what let this
  review go straight to the real questions.

## Confidence

**High on the code.** I read every changed file in full and the code around it, ran both
new test modules and the integrity script myself, and proved the read-only claim with my
own grep rather than accepting it.

**Medium on behaviour at DTC scale.** Nobody has measured the step's wall time or query
count on real data, and I did not. I take the 1,424 / 365 / 128 / 23 / 19 figures from
the main session's production read on trust — **not checked by me**, and I had no
production access in this review.

**Low where I say so:** no browser look at the new card; the neighbour test modules not
re-run; the other three tenants' drift counts unknown to everyone.

**What I would need to close the gaps:** the dry run on a DTC copy that DevOps §5.3 asks
for (items 3, 4 and 9), which would settle the measurement, the other tenants' numbers,
and the Work From Home question in m5 in one pass.
