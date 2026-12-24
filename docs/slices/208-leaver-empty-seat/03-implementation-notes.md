---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 03-implementation-notes
author: hrms-fullstack-engineer
date: 2026-12-24
worktree: /Users/mac/hr-app/.claude/worktrees/alv-793-leaver-empty-seat
branch: slice/alv-793-leaver-empty-seat, started on origin/dev 469c9f97
status: BUILT LOCALLY. Not pushed. Nothing run on dev or production. The DTC script has not been run against any real data.
---

# 208 - Leaver's seat shows empty, joiner fills it: implementation notes

## Bad news first

1. **One owner decision is still open and is built as a single switch, set to the safe side.** A person marked Left with a last day still in the future: `WRITE_FUTURE_LAST_DAY = False` in `register.py`. With it off, nothing is written until the day has passed, so the leaver stays on the chart until something calls `free_seats` again. **Nothing in this slice calls it again.** The other session's nightly job is meant to. Until it exists, a future-dated leaver keeps the seat past their last day unless HR saves the Employee again.
2. **`test_register_fill_194.test_the_seat_reports_the_soonest_last_day` fails.** It is not caused by this work (see "Test runs"): it hard-codes 1 Nov 2026, which is now in the past.
3. **The script has run only against a made-up fixture** on a test site. Nobody has read its sheets with real data, and the 10 Inactive DTC rows have no last day, so those depend on the owner reading the sheet.
4. **Joiner auto-seat is a new way for a seat link to be created without anyone holding a right on positions.** The saver of an Employee with a chosen designation and branch can end up in a seat. It writes nothing on the Employee (no approvals, no reports_to). Flagged for the reviewer.

## What was built

| File | Change | Rung / why |
|---|---|---|
| `hrms/hrms/alvoraa_org_structure/register.py` | `end_assignment` split: its body is now `_end(a, out_from, leaving=False)` with no permission check; `end_assignment` keeps its signature and its `_position_in_scope` check. New `free_seats_of_leaver(doc)` (hook) and `free_seats(employee, last_day=None)`. `_end` now keeps the "before" copy and calls `save_version()`. | New code in an existing file. One whole-doc `save()` was rejected: it would run `_check_position_not_overfilled`, which refuses to end a link because OTHER people over-fill the seat. `db_set` alone wrote no Version row, so the Version is written by hand (the doctype has `track_changes: 1`, proven in its JSON). |
| `hrms/hrms/hooks.py` | One entry in Employee `on_update`. | Hook. |
| `hrms/hrms/alvoraa_org_structure/hiring.py` | `place_hire` falls back to new `_place_by_designation`. The insert block of `_place` moved to `_seat`, used by both. | Extends an existing hook. |
| `scripts/alv793_seat_the_unseated.py` | Dry run, sheets, apply, undo. | New script, same shape as `alv648_release_paired_held_days.py`. |
| `alvoraa_portal/alvoraa_portal/tests/test_leaver_seat_208.py` | Parts 1 and 2. | In alvoraa_portal because CI runs only that app's tests. |
| `alvoraa_portal/alvoraa_portal/tests/test_seat_script_alv793.py` | The script. | Same. |

No new DocType, field, endpoint, scheduled job, cache or index. No reader of seat links was changed.

**Final contract for the other session's nightly job:**
`hrms.alvoraa_org_structure.register.free_seats(employee, last_day=None)` returns `{"ended": n, "deleted": n, "waiting_until": date or None}`.
- A link that began after the last day is deleted only when the employee's status is Left. For anyone else it is left alone, so a stale relieving date after a rehire cannot remove a seat.
- A last day later than today writes nothing and comes back as `waiting_until` (until the switch is turned on).
- A link already ending on or before the last day is left alone, so a second call changes nothing.
- It does not decide whether the person has really gone. The caller does.
- No permission check; it is meant to be called from a hook or a job.

## The future-last-day question (for the owner)

Proven from the code: `to_date` on `Alvoraa Position Assignment` is readable by the roles with Read on that doctype: HR Manager and System Manager in the shipped file, and any role a tenant adds in Role Permissions Manager (this repo's own tests add HR User). The seat APIs I read (`what_they_hold`, `where_does_this_person_sit`, `position_table`, `_people_in`) read `to_date` but do not return it; the cover report `long_running_cover` does, for HR only. The chart's `leaving` flag comes from `Employee.relieving_date` and is gated by `_may_see_who_is_leaving`.

| | A: write the date now (`WRITE_FUTURE_LAST_DAY = True`) | B: leave open until the day has passed (the built default) |
|---|---|---|
| The seat empties | By itself on the day, no job needed | Only when something calls `free_seats` after the day: the nightly job, or another save of the Employee |
| Who can read the notice date | Anyone with Read on the assignment, which can be wider than who may see the notice on the chart | Nobody extra: the notice stays on the Employee record |
| Risk | A notice leaks through the Desk list or report view | A gap of up to a day, or longer if the nightly job is late; the leaver is still drawn |

Also for the owner: a last day equal to today is written now (it is not a future date). The ALV-791 wording was "strictly before today". Say if today should wait too.

## Acceptance, against the approved decisions

| # | Decision | How it is met | Proved by |
|---|---|---|---|
| 1 | Left ends every link | `free_seats_of_leaver` -> `free_seats` | `test_the_seat_ends_on_the_last_day_and_reads_empty_from_the_next`, `test_every_kind_of_link_ends` (60/40 plus acting), delegation test |
| 2 | Inactive does not free it in the hook | Hook returns unless status is Left | `test_inactive_does_not_free_the_seat` |
| 3 | Last day / none -> today / never held -> delete | `free_seats` | `test_no_last_day_means_out_from_today`, `test_a_link_that_began_after_the_last_day_is_deleted` |
| 4 | DTC: raise seats | Script `raises` sheet, set before seating | script apply test |
| 5 | Department in the key | Script and `_place_by_designation` | `test_the_persons_department_picks_between_two_seats`, script apply test |
| 6 | Auto-seat only when exactly one fits | `_place_by_designation` | seven joiner tests incl. handover press |
| 7 | Visibility unchanged | No reader touched | diff |
| 8 | Seats stay, people follow their manager | Read in `portal.js` `posPlace` / `posManagerSeat` (comment l.1370-1395): a copy of a person is drawn under their manager's seat, "open slots, the job opening and the seats under it stay on the home". | Not run in a browser |
| 9 | Dev copy first, then DTC | Not started | n/a |
| 10 | No health-screen check | Not built | n/a |

**The three "not checked" items from the analysis, now checked:**
- Data Import calls `after_insert`: **proven**, `frappe/core/doctype/data_import/importer.py` line 289 is `new_doc.insert()` (read in the test container).
- Slice 072 drawing: **proven** by reading `portal.js` (above). Not run in a browser.
- Slice-182 handover: **proven** by test: a joiner made by `joined()` is seated.

## Test runs

TESTRUNS

## Seven dimensions, against the code as written

| Dimension | Before | After | Why |
|---|---|---|---|
| Performance | n/a | neutral | Hook: zero queries on an ordinary save; on a Left save one read of the person's links, then one `get_doc` and a few writes per link. Fallback: one `count` for a company with no positions, otherwise 2 reads per new Employee, none on a save. Script: one pass of 4 reads for the whole company; not timed on real size. |
| Security | n/a | neutral, one flag | No endpoint added. Ending a link needs no right on positions, as intended (the actor already passed Employee permission; an HR User at DTC has none on positions, proven by test). `ignore_permissions` is used in `free_seats` (delete) and `_seat` (insert), the same bypass `place_hire` already had. The new thing is that the joiner route needs no HR link to the seat (flag 4 above). |
| Reliability | seats never freed | improves | Hook cannot fail the Employee save (try/except, id only in the log); a second call changes nothing; the fallback logs and says so rather than failing the hire. A future-dated leaver can stay (flag 1). |
| Scalability | n/a | neutral | Month-end mass "Left" is one small loop per person. Script commits per 50. |
| Maintainability | n/a | neutral | One function split, one hook, one fallback, one switch. `_seat` removes a duplicate insert block. |
| Data integrity | leavers counted as filling seats | improves | History kept (to_date, not delete) except never-held links; Version row now written; undo file. Residual: `is_group` on a parent that gets its first new child is set by Frappe and not undone. |
| Compliance / privacy | leaver name and photo stayed on charts | improves | Leaver gone from charts the next day. Sheets hold real names and are refused inside the repo; no name goes to a log (ids only). The future-date switch is the privacy item. |

## NFR notes

- Hook early exit before any query: proven by reading (`doc.status != "Left"` then `has_value_changed`).
- Sensitive data: the script's sheets hold names and Employee IDs. `--out-dir` is refused if inside the repo; test proves it. No sheet is written by tests outside a temp folder removed in tearDown.
- Tests use made-up names only. `/Users/mac/hrlocal-data/dtc-positions-2026-12-24/raw.json` was used to shape the fixture (what kinds of cases exist) and nothing was copied from it into the repo.

## The script

`scripts/alv793_seat_the_unseated.py --site S --company C --out-dir D [--skip-file F] [--apply | --undo]`.
- Dry run writes `1-leavers-to-free.csv` (Left rows, then the Inactive rows marked "Marked Inactive - please confirm", with last check-in), `2-links-to-delete.csv`, `3-positions-to-add.csv` (with parent), `4-people-to-seat.csv` (seat count from -> to), `5-seat-counts-to-raise.csv`, `6-needs-a-look.csv`, `summary.txt` with a fingerprint.
- `--apply` is refused unless the dry run ran in the same folder and the plan has the same fingerprint now.
- `undo.json` (before-state of every row touched) is written and flushed before the first change.
- Apply order: end links, delete never-held links, raise seats, make positions parents-first, seat people. Chunks of 50.
- After apply it compares every existing position's fields (title, company, status, parent, designation, department, branch, ...) with a snapshot taken before, and reports any difference. Only the seat count may change; Frappe's own tree columns (`is_group`, `lft`, `rgt`) move when a child is added and are not counted.
- Undo: removes the links it made (found by a run id in the reason), removes the positions it made (children first), puts seat counts back, re-opens ended links, re-inserts deleted links with their original names.
- Not run on any server. Cover links of a leaver are listed on the "needs a look" sheet and not touched.

## Known gaps and shortcuts

| Gap | Label |
|---|---|
| Future-dated leaver waits for a second call (decision above) | temporary debt; the nightly job or the owner's choice of A removes it |
| Inactive people are never freed by the hook; the 10 DTC rows are handled by the script only | intentional trade-off (owner's decision 2) |
| A person marked Left through `db_set` (Employee Transfer does this) skips the hook | temporary debt; the sheets catch today's rows, decision 10 chose no detector |
| Re-activated person is not put back | intentional trade-off |
| Joiner fallback chooses nothing when two seats fit; the manager's own seat could break the tie | acceptable simplification |
| Not timed: Mac was at load 47 during the runs, so durations in the table are not a measure | acceptable simplification |
| No browser check of the chart after the change | not done |
| The Version row for the ended link records `to_date` and `modified` only | acceptable simplification |
