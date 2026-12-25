---
slice: 208-leaver-empty-seat
ticket: ALV-791
artifact: 03b-implementation-notes
author: hrms-fullstack-engineer
date: 2026-12-25, updated 2026-12-26 after review
worktree: /Users/mac/hr-app/.claude/worktrees/alv-791-nightly-job
branch: alv-791-nightly-job, on slice 208 head 7a6d84a5, on origin/dev 410be5ea; tested code is 2578ef96
status: BUILT AND TESTED LOCALLY. Not pushed. Nothing run on dev or production.
---

# ALV-791: the nightly job that empties a leaver's seat

## Read first

1. **On DTC, switch it on only after the one-time seat script has been run.** The job ends the
   seats of every Left person it finds, and deletes links that never started. It writes no undo
   file and no sheet. Off is the default, so a release alone changes nothing.
2. **The switch has no button on any screen.** I found no page that calls `get_cover_settings`,
   and no control for the older document-reminder switch either. See "Turning it on and off".
3. **The job needs the scheduler.** It becomes a Daily "Scheduled Job Type" at migrate or install.
   Whether the scheduler runs on DTC is not checked. The demo site has it off.

## One example

Zoya in HR marks Anil as Left today. His last day is next Friday.

1. She saves. Nothing on the chart changes (slice 208).
2. Friday night: nothing. It is still his last day.
3. The first nightly run after Friday: Anil's seat ends on Friday. The seat reads Vacant.
4. The seat's history shows the change, made by Administrator, with the note
   "Nightly check: seat ended because this person has left."

| Who | Switch off | Switch on |
|---|---|---|
| HR | ends the seat by hand | nothing to do |
| Anil (Left) | stays on the chart | gone after his last day |
| A person still Active with a past last day | untouched | untouched |

## Turning it on and off

**Before switching on at any site, and at DTC above all: give the owner the list of every
Left person who still holds a seat, with cover links and the one-time script's skip-list
people marked. Wait for her yes.** The one-time script's sheets call those two groups "not
touched", and the nightly job ends them (her decision, 25 Dec 2026: "Both"). Switching on
is a change to a tenant, so it needs her explicit word each time. Making the list on a real
tenant means reading its data, which also needs her word.

System Manager only. Send the value as **text**, `"1"` for on and `"0"` for off.

On the server:

```
bench --site <site> execute alvoraa_portal.people_settings.set_people_setting --kwargs "{'key': 'alvoraa_leaver_seat_nightly_on', 'value': '1'}"
bench --site <site> execute alvoraa_portal.people_settings.set_people_setting --kwargs "{'key': 'alvoraa_leaver_seat_nightly_on', 'value': '0'}"
```

Or, signed in as System Manager in Desk, in the browser console:

```
frappe.call({method:"alvoraa_portal.people_settings.set_people_setting", args:{key:"alvoraa_leaver_seat_nightly_on", value:"1"}})
frappe.call({method:"alvoraa_portal.people_settings.set_people_setting", args:{key:"alvoraa_leaver_seat_nightly_on", value:"0"}})
```

## What was built

| File | Change |
|---|---|
| `hrms/hrms/alvoraa_org_structure/register.py` | New section after `free_seats`: `free_seats_nightly`, `_free_one_nightly` |
| `hrms/hrms/hooks.py` | One entry in the `daily` list, after `erase_due_plans` |
| `hrms/hrms/alvoraa_org_structure/settings.py` | New key, default 0, System Manager only, rule `791-SEC-1`, label, stored as exactly "0" or "1", own refusal words; `set_cover_setting` takes POST only |
| `alvoraa_portal/alvoraa_portal/people_settings.py` | Key added to the accepted list; the number 0 is no longer turned into blank |
| `alvoraa_portal/alvoraa_portal/tests/test_leaver_seat_nightly_791.py` | 19 tests |
| `alvoraa_portal/alvoraa_portal/tests/test_leaver_seat_nightly_791_qa.py` | 12 tests (test engineer) |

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
  `to_date`). The job adds an Info comment "Nightly check: seat ended because this person has left." on the link. A link that is
  deleted has no history left to hang it on, so its note goes on the seat, with the link's id.
  The job reads the person's links before and after, so `_end` did not need to change.
  `add_comment` is used so the `ignore_permissions` ceiling of 5 in `register.py` stays.

## Seven dimensions, against the code as written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Off: one cached default read a day. On: 2 reads, then per Left person with an open link about 4 reads and the writes. Not timed at DTC size. |
| Security | improves | Nothing new is whitelisted, and the shared setting door now refuses GET. No new `ignore_permissions` literal. Switch is System Manager only. |
| Reliability | improves | Future-dated leavers are now freed. One bad record does not stop the rest; nothing escapes to the job log. |
| Scalability | neutral | Grows with open links (one query) and with leavers (a loop). No commit inside the loop; a killed job rolls back and runs again next night. |
| Maintainability | neutral | Two small functions; 208's rules are reused, not copied. |
| Data integrity | improves, one limit | Second run changes nothing. No undo file: undo is by hand from the Version row or Deleted Documents. |
| Compliance / privacy | improves | A leaver's name leaves the chart. Logs carry ids only. A future last day is still written nowhere. |

## Review fixes, 26 Dec 2026

| Finding | What changed |
|---|---|
| Security F1: a followed link could flip a setting | `set_cover_setting` is POST only, as ALV-513. Callers found: `people_settings.set_people_setting` (Python) and tests; the one HTTP test uses POST. The portal calls `set_people_setting`, already POST only. This covers every setting behind that door |
| QA-791-1: `" 1"` read as on, job off | Stripped before it is checked and stored |
| QA-791-2: number 0 refused | `people_settings` no longer turns 0 into blank. This is a shared line, so it also holds for the other 0/1 settings |
| QA-791-3: wrong refusal words | This setting has its own sentence |
| m4: ticket number in the history note | Plain words, no name, no date |
| Security 2: returning person | One sentence added to the help text |
| Security 4: test gaps | History row (who, when, old, new); HR User and an Employee without HR roles refused |

`04b` was written before these fixes: TC-4 and TC-6 quote the old words. Its "plain Employee" also
held HR User, because the helper gives that role; the new refusal test removes it.

**Not fixed, noted:** the document-reminder, joiner-form and birthday-photo switches still store
`" 1"` with its space. They are checked on other lines.

## Owner decisions, 25 Dec 2026

(Her words, as passed on by the coordinating session.)

1. **"Left only, and I read the sheets first"** - only status Left; the switch stays off on DTC
   until she has read the one-time sheets.
2. **"Both"** - the job also frees leavers who only cover a seat, and people on the one-time
   script's skip list. No exception is built.
3. **"Accept"**, four points: one switch per site covers every company; nobody is told if the job
   fails or does not run; the seat history says Administrator; the rare lost-history case shared
   with slice 208.

## Debt, recorded and not fixed

- **m3, lost history (temporary debt, shared with slice 208):** if a person fails after one of
  their links was deleted, the queued clean-up can still erase that restored link's history.
- **Deleted Documents (needs a retention decision):** the copy of a removed link keeps a name and
  dates, and has no deletion date.

## Proven, inferred, not checked

**Proven** (own stack `alv791n-*`, site `alv791n.localhost`, Frappe 16.35.0, code at `2578ef96`,
each module alone with redis flushed): **28 modules, 779 tests, 0 failures, 2 skipped, 1 expected
failure.**

| Modules | Tests |
|---|---|
| The two nightly files (19 + 12) | 31 |
| The 11 org-structure files of slice 208's round 3 report | 377 |
| The 5 settings files (`people_settings_078`, `org_access_settings_012f1`, `slice_100_documents`, `slice_100_proof`, `joiner_079`) | 191 |
| ALV-782 (`employee_cache_782`, `employee_save_speed_724`, `mark_left_speed_197`) | 27 |
| Other users of the changed setting door (`leaver_report_089`, `_089_qa`, `alv627`, `slice_100_d25`, `_d26`, `_round2`, `joiner_078`) | 153 |

- Static checks: `check_app_integrity.py` (1381 checks) and the other `ci.yml` Python and Node
  checks passed. `check_scope_traps.py` and the event-refusal self-test need Linux / Python 3.14
  and passed in the container. `run_dom_tests.js` not run (no JavaScript changed). `ruff` 0.6.9: no
  new findings.
- The on and off commands above were run on the test site: stored `1`, then `0`.
- Each review fix broken once, its test seen failing: GET allowed; value stored with its space;
  0 turned into blank; old refusal words; old note words; no history row; HR User allowed to
  switch; help sentence removed. The first build's rules were broken one at a time on 25 Dec
  (switch not read, any status, date ignored, wrong links selected, no rollback, one failure stops
  the rest, error text logged, error escapes, no note, hook entry missing, ships on, whitelisted).

`origin/dev` has moved since (ALV-823). Re-base before any push.

**Inferred**
- CI runs the new files, because they sit in `alvoraa_portal/tests`.

**Not checked**
- A real overnight run. (The test engineer ran the job through a real worker once, on `c7ea4251`.)
- DTC's scheduler, DTC data, timing at DTC size.
- A browser look at the chart or at the settings.

## Rolling back

Scheduled jobs and hooks are cached and stored at migrate time. Roll back **with migrations on**
(same advice as OPS-5), or set the switch to 0 first.

## Subtract pass

Left out: a settings screen, an undo file, a summary log or e-mail, a commit per batch, a
per-company switch. Nothing removed after writing.
