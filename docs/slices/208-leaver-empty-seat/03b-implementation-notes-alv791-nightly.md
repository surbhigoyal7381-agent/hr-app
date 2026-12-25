---
slice: 208-leaver-empty-seat
ticket: ALV-791
artifact: 03b-implementation-notes
author: hrms-fullstack-engineer
date: 2026-12-25
worktree: /Users/mac/hr-app/.claude/worktrees/alv-791-nightly-job
branch: alv-791-nightly-job, started on 179f24ee (slice 208)
status: BUILT AND TESTED LOCALLY. Not pushed. Nothing run on dev or production.
---

# ALV-791: the nightly job that empties a leaver's seat

## Read first

1. **On DTC, switch it on only after the one-time seat script has been run.** The job ends the
   seats of every Left person it finds, and deletes links that never started. It writes no undo
   file and no sheet. Off is the default, so a release alone changes nothing.
2. **The switch has no button on any screen.** I found no page that calls `get_cover_settings`,
   and no control for the older document-reminder switch either. A System Manager sets it through
   `alvoraa_portal.people_settings.set_people_setting` (key `alvoraa_leaver_seat_nightly_on`,
   value `1`).
3. **The job needs the scheduler.** It becomes a Daily "Scheduled Job Type" at migrate or install.
   Whether the scheduler runs on DTC is not checked. The demo site has it off.

## One example

Zoya in HR marks Anil as Left today. His last day is next Friday.

1. She saves. Nothing on the chart changes (slice 208).
2. Friday night: nothing. It is still his last day.
3. The first nightly run after Friday: Anil's seat ends on Friday. The seat reads Vacant.
4. The seat's history shows the change, made by Administrator, with the note
   "ALV-791 nightly job: ended".

| Who | Switch off | Switch on |
|---|---|---|
| HR | ends the seat by hand | nothing to do |
| Anil (Left) | stays on the chart | gone after his last day |
| A person still Active with a past last day | untouched | untouched |

## What was built

| File | Change |
|---|---|
| `hrms/hrms/alvoraa_org_structure/register.py` | New section after `free_seats`: `free_seats_nightly`, `_free_one_nightly` |
| `hrms/hrms/hooks.py` | One entry in the `daily` list, after `erase_due_plans` |
| `hrms/hrms/alvoraa_org_structure/settings.py` | New key, default 0, System Manager only, rule `791-SEC-1`, label, 0-or-1 check |
| `alvoraa_portal/alvoraa_portal/people_settings.py` | Key added to the accepted list |
| `alvoraa_portal/alvoraa_portal/tests/test_leaver_seat_nightly_791.py` | 15 tests |

Rung: new code. Nothing standard ends a position seat, and slice 208's `free_seats` does the work.

**Slice 208's code is not changed.** `free_seats`, `_end` and `free_seats_of_leaver` are as they
were. The new code sits in one block after them, which is the smallest thing to merge.

How it decides:
- Switch is not exactly "1": returns.
- People holding a link with no end date, or an end date of today or later.
- Of those, only status `Left`.
- `free_seats(employee)` with no date: the employee's own last day; none means yesterday; today
  or later writes nothing.
- Each person inside a savepoint. A failure undoes that person only and logs id and error class.
- **Route mark (SEC-4):** `_end` already writes a Version row (owner Administrator, with
  `to_date`). The job adds an Info comment "ALV-791 nightly job: ended" on the link. A link that is
  deleted has no history left to hang it on, so its note goes on the seat, with the link's id.
  The job reads the person's links before and after, so `_end` did not need to change.
  `add_comment` is used so the `ignore_permissions` ceiling of 5 in `register.py` stays.

## Seven dimensions, against the code as written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Off: one cached default read a day. On: 2 reads, then per Left person with an open link about 4 reads and the writes. Not timed at DTC size. |
| Security | neutral | Nothing whitelisted. No new `ignore_permissions` literal. Switch is System Manager only. |
| Reliability | improves | Future-dated leavers are now freed. One bad record does not stop the rest; nothing escapes to the job log. |
| Scalability | neutral | Grows with open links (one query) and with leavers (a loop). No commit inside the loop; a killed job rolls back and runs again next night. |
| Maintainability | neutral | Two small functions; 208's rules are reused, not copied. |
| Data integrity | improves, one limit | Second run changes nothing. No undo file: undo is by hand from the Version row or Deleted Documents. |
| Compliance / privacy | improves | A leaver's name leaves the chart. Logs carry ids only. A future last day is still written nowhere. |

## Proven, inferred, not checked

**Proven** (own stack `alv791n-*`, site `alv791n.localhost`, Frappe 16.35.0, code at `0f05b1d6`,
one module at a time):

| Modules | Tests | Result |
|---|---|---|
| `test_leaver_seat_nightly_791` | 15 | OK |
| The 11 files of slice 208's round 3 report | 376 | OK, 2 skipped |
| `test_people_settings_078`, `test_org_access_settings_012f1`, `test_slice_100_documents`, `test_slice_100_proof`, `test_joiner_079` | 191 | OK |

- `check_app_integrity.py` 1380 checks OK. The other Python checks in `ci.yml` that I ran passed;
  `check_scope_traps.py` needs Python 3.14 and passed in the container. JavaScript checks not run
  (no JavaScript changed). `ruff` 0.6.9: no new findings; `ruff format` was already unhappy with
  the four edited files.
- The Daily "Scheduled Job Type" row exists for the method, not stopped.
- Rules broken one at a time, each with its test seen failing: switch not read; any status
  selected; employee's date ignored; ended links selected; only open-ended links selected; no
  rollback; one failure stops the rest; error text in the log; whole-check error escapes; no note
  on an ended link; no note on a removed link; second run writes again; hook entry missing; any
  value accepted; not System Manager only; key missing from the accepted list; ships on; function
  whitelisted. In the first round some runs also showed the rollback test red because it read log
  rows left by an earlier break; the test now reads only its own rows.

The branch starts at `179f24ee`. Slice 208 has since been re-based (`c10c4fdb`, adds ALV-782 from
`origin/dev`; none of my files). Re-base this branch onto it before any push.

**Inferred**
- If one person fails after a link was deleted, Frappe may already have queued a clean-up of that
  link's comments and history to run after commit. Rare, and the link itself is restored.
- CI runs the new file, because it sits in `alvoraa_portal/tests`.

**Not checked**
- A real overnight run by a worker (tests call the function directly).
- DTC's scheduler, DTC data, timing at DTC size.
- A browser look at the chart.

## Rolling back

Scheduled jobs and hooks are cached and stored at migrate time. Roll back **with migrations on**
(same advice as OPS-5), or set the switch to 0 first.

## Subtract pass

Left out: a settings screen, an undo file, a summary log or e-mail, a commit per batch, a
per-company switch. Nothing removed after writing.
