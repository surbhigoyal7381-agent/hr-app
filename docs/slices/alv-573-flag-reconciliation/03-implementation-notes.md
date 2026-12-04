# ALV-573 implementation notes: the flag-drift detector

Built in worktree `/Users/mac/hr-app/.claude/worktrees/alv-573-flag-detector`, branch `alv-573-flag-detector`, on `origin/dev` `4fa61064`. Two local commits: `d76f8b8b` and `070a2958`. **Not pushed.** `git fetch` failed (no network), so I could not check whether `origin/dev` moved.

Labels: **proven** = I ran it or read the line. **inferred** = follows from what I read. **not checked**.

## What I built

Rung 4 (new code). Nothing cheaper exists: Frappe has no report that compares a day to its punches.

| File | What | Why |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/flag_drift.py` (new) | `preview(company, from_date, to_date)`. Read-only. | The detector. |
| `alvoraa_portal/alvoraa_portal/data_review.py` | Rule `D21`: `DRIFT_RULE`, `_flag_drift`, its own step in `run_morning_checks`, a sentence in `_line`, a card in `data_review_items`. | The 06:30 rule you chose. |
| `.../doctype/alvoraa_data_review_item/alvoraa_data_review_item.json` | One word added to the `item_type` options: `Flag drift`. | See "Registering the rule". |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | One `else if` branch drawing the card. | See "Registering the rule". |
| `tests/test_flag_drift_alv573.py`, `tests/test_flag_drift_page_alv573.py` (new) | 17 tests. | |

Run it by hand, no 06:30 wait (no endpoint, as agreed):
`bench --site <site> execute alvoraa_portal.flag_drift.preview --kwargs '{"company": "...", "from_date": "2026-10-31", "to_date": "2026-12-03"}'`

### How `preview` works (proven by reading and by the tests)
1. Range check: starts on or after 2026-10-31, at most 62 days. Refused with a plain message otherwise.
2. One read of punches with `skip_auto_attendance = 1`, no `attendance` link, not set aside (`aside_filter()`), joined to the company in the database (`employee.company`).
3. Group by employee and `shift_day` (the engine's own day rule, ALV-402).
4. One batched read each for stored Attendance rows, approved leave and salary slips. Protected days are judged by `punch_fix.day_state`, handed the preloaded context it was built for.
5. For each judgeable day, `punch_fix.outcome(row)` against the stored status, hours (0.01 tolerance), late and early.
6. Returns days checked, same, differing days, transitions by name (`Absent -> Present`), `to_held`, `from_held`, people, and `cannot_judge` by `day_state`'s own word (left, unmarked, slip, leave, hand, noshift).

Held days are reported, never hidden or deferred. No safety gate was added.

### Registering the rule (you asked me to check this)
- `rule` is a free `Data` field. **Not validated.** Proven: read the DocType JSON and its controller. A new rule value needs no registration.
- `item_type` **is** a `Select`, and `Doubtful day` must not be reused: `org_figures.py:119` and `:235` use it to take days out of leaders' attendance figures. So `Flag drift` was added to the options (same way `Punch feed` was added in ALV-440, which also did not bump `modified`).
- Two more places would have mishandled an unknown rule, found by reading, and are fixed: `_line` fell through to the leavers sentence, and `data_review_items` counted the finding in `open_count` with no card. The portal's card drawer falls through to a "Leavers" card for any unknown kind, so a card branch was needed. This is the part of "one rule" that is larger than one function. It is a card on the existing screen, not a new screen.
- **Needs `bench migrate` on deploy** for the new Select option. Before it, the new step fails on insert, is logged, and does not touch the other rules (the failure test covers the isolation). Not run by me on any live site.

### Choices to know about
- **Own step, own commit.** The drift step runs after the company's main rules are committed, in its own try block. A fault in it logs `FAILED_TITLE` with stage `flag drift`, sets `failed` so "last checked" is not stamped, and never rolls back D5/D20/D6/D18.
- **Not in `DAILY_RULES` or `DAY_RULES`.** HR's page re-check runs those on every page open. Putting D21 there would run the detector inside a web request.
- **One record per company**, no branch, no day. Location HR (branch scope) never sees it. Counts reuse existing fields: `affected_count` = days that differ, `people_count` = people, `expected_count` = of those, days that would go to Held. Counts only, no employee.
- **Morning window:** last 35 days (`WINDOW_DAYS`), never before 2026-10-31, never today. A day older than 35 days drops out of the morning finding, though `preview` can still be run over it by hand.
- **Not used:** Frappe's Comment. Not a test for "wrong" anywhere.

## Acceptance (what you approved) and how each is met
| Item | Met by |
|---|---|
| Read-only detector, explicit range from 2026-10-31, both directions, cannot-judge days | `flag_drift.preview`. Tests below. |
| In the 06:30 job, no new job, queue, DocType, screen or report | `run_morning_checks` step. One card on the existing Data to review screen. |
| Callable by hand | `bench execute` above. |
| Nothing written to attendance or punches | `test_it_writes_nothing`, `test_the_run_writes_no_attendance_and_no_punch`. |

**One thing from my analysis I dropped:** listing "the next day of any day that differs". The detector moves no punch, so it cannot change anyone's next day. A later repair that re-stamps a shift (ALV-571) should be followed by a fresh run. Say so if you want it back.

## Tests: proven, on my own stack
Own stack `alv573-bench` / `-db` / `-redis`, site `test_site`, image `alvoraa-app:dev-52f54cf`, worktree mounted. Not `hrlocal-bench`. Each module run alone. No full suite.

| Module | Result |
|---|---|
| `test_flag_drift_alv573` | 15 tests, OK |
| `test_flag_drift_page_alv573` | 2 tests, OK |
| neighbours: `test_data_review_012` (25), `test_data_review_item_012` (10), `test_data_review_page_012` (5), `test_punch_feed_alv440` (38) | all OK |
| `scripts/check_app_integrity.py` | 1090 checks, OK |
| `node --check portal.js` | OK |

Each new test was **break-tested**: I changed the code, watched that test fail, then restored with `git checkout -- <file>` after committing. What each failure said:

| Test | Break | Failure |
|---|---|---|
| divergent days, both directions | stopped counting `from_held` | `(1, 0, 3) != (1, 1, 3)` |
| repeat scan left alone | made every candidate day count as different | the repeat-scan employee "unexpectedly found" in `differ` |
| cannot judge | stopped refusing a left employee | `{'unmarked': 1} != {'left': 1, 'unmarked': 1}` |
| set-aside not a candidate | dropped `aside_filter()` | `7 != 6` candidate days |
| another company not read | dropped `employee.company` (twice, before and after I changed to a join) | `7 != 6` |
| writes nothing | made `preview` write one value | stored JSON differs before and after |
| second run same | same write | first and second result differ |
| range bounded | removed the check | `ValidationError not raised` |
| query count ignores headcount | added a loop over all employees | `36 != 56` |
| morning: one finding with counts | step applied no findings | no record (`AttributeError` on `None`) |
| morning: clears by itself | applied against an empty "existing" | `'Open' != 'Cleared'` |
| morning: sentence | removed the D21 line | text fell back to "nobody has a leaving date" |
| morning: fault isolation | re-raised the error | `RuntimeError: boom` escaped |
| page: one card, store HR none | removed the card block | `0 != 1` cards |
| page: cannot confirm | allowed D21 in the confirm map | `not raised` |

Two tests I did not break individually: `test_a_second_run_changes_nothing_and_tells_nobody_again` and `test_the_run_writes_no_attendance_and_no_punch` (the morning-run versions). **Not break-tested.** The preview-level versions above cover the same code. `test_a_set_aside_punch...` and the left test were first broken with a crash instead of an assertion; I re-did them with a milder break so they failed on the assertion.

Test-site traps hit: Frappe does not roll back between tests, so the fixture adds a rollback cleanup; our own validate hook holds an odd-count day on save, so the "Present with one punch" row is set by hand. `bench set-config throttle_user_limit` needs `-p` or it is stored as text.

## The seven dimensions, against the code as written
| Dimension | Verdict | Why |
|---|---|---|
| Performance | Neutral | 5 fixed queries (punches, employees of candidates, attendance, leave, slips), then about 2 per candidate day for `outcome`. The count does not move with headcount (test). Cost grows with flagged days: at DTC at most a few hundred in 35 days (inferred). **Wall time and exact query count on DTC-size data: not measured.** Runs in the 900 s job, not a request. |
| Security | Neutral | No write, no whitelisted endpoint, no raw SQL. `preview` names employees, so it is terminal-only. The card and the mail carry counts only. The Data Review Item permission rules are unchanged (D21 has no branch, so branch-scoped HR sees none). |
| Reliability | Improves | A silent disagreement becomes a finding. The step is isolated; a failure leaves "last checked" unstamped. |
| Scalability | Neutral | Bounded by a 35-day window and by flagged days. One deviation from `nfr-budget.md`: later reads use `IN (...)` of the people who have a flagged punch (not the whole company). That list is the data itself and is empty when nothing is flagged. |
| Maintainability | Slightly degrades | One more thing that must follow `outcome`; it calls it, so it cannot drift. The count fields are reused with D21 meanings (commented). The portal.js card is another branch in a long function. |
| Data integrity | Improves | Nothing written. Does not touch stored rows, punches, flags, or slips. The page re-check cannot run it. |
| Compliance / privacy | Neutral | No employee in the finding, card, mail or logs (`_log_failure` logs company, stage, error type). Counts of 1 could point at one person for central HR; central HR can see attendance anyway, and D6 and D18-1 have the same property. |

Leaders: the finding counts in `review_summary`'s `open_count` ("N need review"), as D20 does. Proven by reading; not run.

## What else moved
Nothing came in; `git fetch` failed, so this is **not checked**. The work board has no row for these files (old rows only). `payroll_rules_apply.py` (256 lines new on `dev`): I read `shift_day` and `aside_filter` in it and call only those. `alv291_attendance_fix` matches an English Comment string and holds only while every user is `en`. I do not use it and did not touch it.

## Known gaps
- **Acceptable simplification:** the morning window is 35 days; older drift needs a manual run.
- **Acceptable simplification:** a day stored as Work From Home, or made by an attendance request, is judged by `outcome` like any other. Whether that gives false differences: **not checked**.
- **Temporary debt:** `preview` stores no list. A repair is by hand through `punch_fix`, one day at a time.
- **Not checked:** is `analytics` on for every tenant? The morning job returns early without it, so those tenants would not run D21.
- **Not checked:** no browser look at the new card. Only `node --check` and the server test of the card data.
- **Not built:** no employee notification (your decision). No change to Frappe's marking query, no flag cleared.
- Release steps and the no-rebuild rule are in `08-release-runbook.md`.

## Left behind
Containers `alv573-bench`, `alv573-db`, `alv573-redis`, volume `alv573-sites`, network `alv573net` are mine. Stop them with `docker stop` when you no longer need them.

---

## Fix round, 4 Dec 2026 (approved fix list; commit `8cbfe73e` on `070a2958`)

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-573-flag-detector`, branch `alv-573-flag-detector`. Not pushed. This section replaces anything above that disagrees with it (the range floor of 2026-10-31, "17 tests", `FIRST_DAY`, the card's button and its words, "Work From Home not checked").

| Fix | What I did |
|---|---|
| **M1** | `self.assertTrue(self.record())` added to `test_the_run_writes_no_attendance_and_no_punch`. `modified` added to the tuple compared in `test_a_second_run_changes_nothing_and_tells_nobody_again`. |
| **m5** | Chose **its own bucket**, not a silent skip: a row with `attendance_request` set is counted under `cannot_judge["request"]` and never reported as drift. Why: the same three lines as a skip, but the number stays visible in `preview`, so a request-heavy company is seen rather than hidden. Grace's 14 will show as `request: 14`, not as findings. The check runs before `day_state`. **Grace's 66 Half Day candidate days are unjudged**; nothing here looks at them. |
| **M2** | `preview` returns `status_changes`. The finding stores it in `absent_count`, and `from_held` in `checked_in_count` (both unused by D21; no schema change). The mail sentence and the card now say: "N would change status: X would go to Held and Y are Held now and would not be. The rest differ in hours or late and early marks only." |
| **Tenancy** | `"company": company` added to the Attendance read. Side effect found while testing: `day_state` looks a day up by employee alone, so for a person with no row in THIS company it could return a row of the old company and `outcome(None)` would crash. One line now forces `unmarked` when there is no row in this company. |
| **Subtract** | Deleted the inline left/unmarked copy (day_state answers; costs one extra read per rowless day), `FIRST_DAY` and its `date` import (the range check now only needs `to >= from` and `MAX_DAYS`; the morning window is just the last 35 days), and the card's Desk button. **Chose to remove the button**, not narrow it: Employee Checkin has no company field to filter on and the card carries no window, so a narrowed list still could not be matched to the number above it. |
| **Wording** | Card title, card line, mail line and commit subject now say "differ from their flagged punches" and say the days have a flagged, unlinked punch. The "because a punch is missing" cause is gone. `preview`'s docstring now says it is deliberately not whitelisted and that whitelisting needs its own company-scoped HR permission check first. `00-impact-analysis.md` corrected (three functions changed). |

### Break-test evidence for M1 (code committed first, then broken, then restored with `git checkout -- data_review.py`)
- **Detector does nothing** (`found = {"differ": []}` in `_flag_drift`): `test_the_run_writes_no_attendance_and_no_punch` failed with `AssertionError: None is not true`. Before the fix it would have passed.
- **Needless re-save every run** (a `set_value` on the existing record): `test_a_second_run_changes_nothing_and_tells_nobody_again` failed with `Tuples differ ... 'modified': datetime(2026, 12, 4, 7, 26, 13, 231167)` against `...287143`.
- Note: with the detector dead, the second-run test still passes (None equals None). That is why the first test needed its own line.

### Break-test evidence for the three tests added in this round
Same method: code committed first, one break, only that test run, restored with `git checkout -- <path>`. All three failed for the reason they exist.

| Test | Break | Exact failure |
|---|---|---|
| hours-only is not a status change | `status_changes += 1` for every differing day | `AssertionError: Tuples differ: (4, 4) != (3, 4)` |
| request day counted apart (the Grace fix) | removed the `attendance_request` check | `AssertionError: {'left': 1, 'unmarked': 1} != {'left': 1, 'unmarked': 1, 'request': 1}` |
| other-company row not judged | removed `"company": company` from the Attendance read | `AssertionError: {'left': 1, 'unmarked': 1} != {'left': 1, 'unmarked': 2}` |
| other-company row not judged, second break | kept the filter, removed the line `state = state or (None if row else "unmarked")` | `AttributeError: 'NoneType' object has no attribute 'employee'` |

Why the other-company test needed two breaks: dropping the company filter does not crash. The wrong-company row is found and judged like any other, so that break only shows the tenancy fault (a count on the wrong company). The crash I found is a different path: with the filter in place there is no row in this company, `day_state` looks the day up by employee alone, finds the old company's row and returns None, and `outcome(None)` fails. Removing the guard line is the break that reaches it, and the test then errors with the `AttributeError` above. So the test catches the crash, not just the filter.

Pattern worth knowing: this is the second time on 4 Dec 2026 that a function which scopes by person but not by company (`day_state` / `day_row` here) has produced a fault in this area. Inferred, not checked beyond these two: other callers of `day_row` and `day_state` that hold a company in hand may carry the same gap.

### Tests run (own stack `alv573-*`, site `test_site`, one module at a time)
`test_flag_drift_alv573` 18 OK · `test_flag_drift_page_alv573` 2 OK · `test_data_review_012` 25 OK · `test_data_review_item_012` 10 OK · `test_data_review_page_012` 5 OK · `test_punch_feed_alv440` 38 OK · `node --check portal.js` OK. No full suite.

### Seven dimensions, against the code as it now stands
| Dimension | Verdict | Why |
|---|---|---|
| Performance | Neutral | Still 5 fixed reads. One more read only for a candidate day with no row in this company (rare, grows with flagged days, not headcount; the headcount test passes). |
| Security | Improves | Attendance read is now company-scoped. Still no endpoint, no write, no `ignore_permissions`. The removed button was the only Desk link on the card. |
| Reliability | Improves | A day an Attendance Request set no longer sits in the queue for ever; the crash on a missing-row day is closed. |
| Scalability | Neutral | Same bounds (35 days, 62-day cap). |
| Maintainability | Improves | Less code: no `FIRST_DAY`, no copied precedence rule, no button. One new `cannot_judge` word. |
| Data integrity | Neutral | Still writes nothing (`test_it_writes_nothing`, and the morning test that now proves the detector ran). |
| Compliance / privacy | Neutral | Counts only; two more integers on the card and mail, no person. |

### Known gaps
- `scripts/check_app_integrity.py` after this round: 1090 checks, OK (doctype-shadowing check skipped: no bench path).
- **Not checked:** the card in a browser; the new wording is in `portal.js` and read by `node --check` only. Any translation CSV row for the old card strings is now unused (none found in the repo by grep).
- **Temporary debt:** Grace's 66 Half Day candidate days are unjudged.
- The slice docs `00` and `03` were copied into this worktree, because they exist only as untracked files in the main checkout (which I was told not to edit). The main-checkout copies are now stale.
