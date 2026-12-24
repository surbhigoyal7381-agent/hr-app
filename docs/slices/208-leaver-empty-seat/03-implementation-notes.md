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

1. **Slice 208 alone does not free a future-dated leaver's seat, and must not go to DTC production before the ALV-791 nightly job is on the same build.** Owner, 24 Dec 2026: "store nothing now, the nightly check empties the seat". A person marked Left with a last day that has not passed writes nothing; the leaver stays on the chart until the nightly job calls `free_seats` after that day. **Nothing in this slice calls it again.** A last day equal to today also waits: that is my reading of her ALV-791 cut-off "strictly before today" as relayed, not her own words.
2. `test_register_fill_194.test_the_seat_reports_the_soonest_last_day` was red (hard-coded 1 Nov 2026). It passes now: ALV-791's commit `221e8057` made the test dates not expire (62 run, 2 skipped, OK, run on this head).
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
- With no `last_day`, the employee's own `relieving_date` is used when one is set; with neither, the last day is yesterday (they are out from today).
- A link that began after the last day is deleted only when the employee's status is Left. For anyone else it is left alone, so a stale relieving date after a rehire cannot remove a seat. The delete is not permanent: the link goes to Deleted Documents (review S7).
- A last day that is today or later writes nothing and comes back as `waiting_until`. No switch (owner, 24 Dec 2026).
- A link already ending on or before the last day is left alone, so a second call changes nothing.
- It does not decide whether the person has really gone. The caller does.
- No permission check; it is meant to be called from a hook or a job.

## The future-last-day decision (owner, 24 Dec 2026)

Her words: "store nothing now, the nightly check empties the seat". Built as one behaviour, no switch (`WRITE_FUTURE_LAST_DAY` and its test are deleted). Why it was asked: `to_date` on `Alvoraa Position Assignment` is readable by every role with Read on that doctype (HR Manager, System Manager, and any role a tenant adds), which can be wider than who may see the notice on the chart, so a stored future date could leak it. The date stays on `Employee.relieving_date`.

- Last day before today: written now, seat shows Vacant from the next day.
- Last day today or later: nothing written; `free_seats` returns `waiting_until`. **Today waiting is my reading** of "strictly before today", not her words.
- The ALV-791 nightly job (other session) must call `free_seats(employee)` for people whose last day has passed. **Slice 208 must not reach DTC production before that job is on the same build.** `_end` lost its `leaving` argument because a last day of today can no longer reach it.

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

Site: own stack `a793-*` (MariaDB 10.11.20, image `alvoraa-app:dev-52f54cf`), site `test_site` made fresh with erpnext, hrms and alvoraa_portal. **alvoraa_goals is not installed on it.** Run on the head after the review fixes, which is rebased on `origin/dev` at `e272696d`. The rebase brought in **four** commits (`3dee3e6e`, `e1848b43`, `b7d41e08`, `e272696d`), and a later one two more from ALV-791 (`221e8057`, `e6f77bf1`: portal.js, a portal test, `test_register_fill_194.py`, docs). None touches my files. The ALV-791 commit fixes the date test that was red, which now passes (62 run, 2 skipped, OK).

| Module | Result |
|---|---|
| `alvoraa_portal.tests.test_leaver_seat_208` (new) | 30 run, OK |
| `alvoraa_portal.tests.test_seat_script_alv793` (new) | 9 run, OK |
| `hrms...tests.test_company_scope_194` | 8, OK |
| `hrms...tests.test_cover_policy` | 25, OK |
| `hrms...tests.test_metrics` | 24, OK |
| `hrms...tests.test_org_structure` | 33, OK |
| `hrms...tests.test_reach` | 13, OK |
| `hrms...tests.test_register_194` | 38, OK |
| `hrms...tests.test_register_fill_194` | 62 run, 2 skipped, OK (after ALV-791's date fix came in) |
| `test_unseated_071` | 12, OK |
| `test_positions_064` | 17, OK |
| `test_joiner_joined_189` (handover) | 70, OK |
| `test_leaver_report_089` | 47, OK |
| `test_absent_197_call` | 26, OK |
| `test_org_figures_012` | 18, OK |
| `test_alv627_also_on_positions` | 8, OK |
| `test_portal_security_010` | 45 run, **13 errors** (goals app missing); the 5-test class beside it, OK after raising the `register.py` bypass ceiling 4 to 5 (see below) |

**The red result, and why I say it is not from this change:**
- (Resolved: `test_register_fill_194` is green once ALV-791's `221e8057` is in.)
- `test_portal_security_010`: all 13 errors are `No module named 'frappe.core.doctype.individual_goal'`, the goals app that my site does not have. Environment gap, read from the 13 tracebacks (I opened the first two in full). Not re-run with alvoraa_goals installed.

**A real catch by an existing test:** `test_sec16_ignore_permissions_does_not_grow` failed with `5 not less than or equal to 4 : hrms/alvoraa_org_structure/register.py`: `free_seats` added a fifth `ignore_permissions`. I raised the ceiling to 5 with a comment saying why (the never-held delete, for a Left person, by an HR User with no right on positions). This is a security-ceiling change for the security engineer to accept.

**Review round, 7 breaks (S2 to S7), each seen failing for its own reason:** relieving date ignored; no rollback in the hook; permanent delete back; future last day written by the script; undo restoring `None`; apply not refused on another site or company; undo not refused on another site or company.

**Break tests (each new test seen failing for its own reason once; a break was made on the committed code and undone):**
- Part 1 and 2, 11 breaks: pin test (hook does nothing), delegation restore today, never-held delete, extends-instead-of-shortens, Inactive frees, permission check on the hook path, first-pick-of-several, room check, fallback not called, branch ignored, hook error raises. All failed the expected test. One did **not** at first: removing the room check passed, because the doctype refuses a full seat anyway. Added `test_a_full_seat_beside_one_with_room_leaves_only_the_one_with_room`; the break then failed it.
- Future-day and contract round, 4 breaks: future date written, delete for any employee, no Version row, switch default on. All failed. (The switch was deleted afterwards; the future-day test and the new today test stand.)
- Script, 6 breaks: touches another field, dry run applies, plan fingerprint ignored, skip list ignored, no seat raise, sheets allowed inside the repo. All failed. The last (and the seat raise) ended in an error, not an assertion failure, because the break made the run crash in another way; still red because of the break. The undo test failed on a real bug in its own first run (a parent was deleted before its child), which I fixed.

**Not run:** `ruff` is non-blocking in CI; checked with the pinned 0.6.9: `register.py` has 7 findings before and after my change (none new), `hiring.py` 0 both. `scripts/check_app_integrity.py`: "1378 checks, OK". The DOM tests (`scripts/run_dom_tests.js`) were not run: no JavaScript was changed.

**CI groups (from `scripts/ci_test_part.py --list`, 6 parts):** `test_leaver_seat_208` is in part 4; `test_seat_script_alv793` is in part 6. The `hrms` org-structure tests are not in a CI group (inferred from `ci.yml`, which runs `hrms` only by doctype); I ran them locally.

**Test hygiene:** I killed two runs mid-way; they left three Employees and a User on my test site, which made a later run fail with a duplicate. Removed. Tests must not leave data: the script test now uses the site's own company, because creating a company changes what `_company()` returns for every module after it.

## Seven dimensions, against the code as written

| Dimension | Before | After | Why |
|---|---|---|---|
| Performance | n/a | neutral | Hook: zero queries on an ordinary save; on a Left save one read of the person's links, then one `get_doc` and a few writes per link. Fallback: one `count` for a company with no positions, otherwise 2 reads per new Employee, none on a save. Script: one pass of 4 reads for the whole company; not timed on real size. |
| Security | n/a | neutral, one flag | No endpoint added. Ending a link needs no right on positions, as intended (the actor already passed Employee permission; an HR User at DTC has none on positions, proven by test). `ignore_permissions` is used in `free_seats` (delete) and `_seat` (insert), the same bypass `place_hire` already had. The new thing is that the joiner route needs no HR link to the seat (flag 4 above). |
| Reliability | seats never freed | improves | Hook cannot fail the Employee save (try/except, id only in the log); a second call changes nothing; the fallback logs and says so rather than failing the hire. A future-dated leaver can stay (flag 1). |
| Scalability | n/a | neutral | Month-end mass "Left" is one small loop per person. Script commits per 50. |
| Maintainability | n/a | neutral | One function split, one hook, one fallback. `_seat` removes a duplicate insert block. |
| Data integrity | leavers counted as filling seats | improves | History kept (to_date, not delete) except never-held links; Version row now written; undo file. Residual: `is_group` on a parent that gets its first new child is set by Frappe and not undone. |
| Compliance / privacy | leaver name and photo stayed on charts | improves | Leaver gone from charts the next day. Sheets hold real names and are refused inside the repo; no name goes to a log (ids only). Not storing a future last day is the privacy item. |

## For the security engineer's acceptance (review S8)

1. No new reach beyond `reports_to`: a seated joiner is seated by the same designation, branch and company the person already has, and approvals do not move.
2. No approval is moved or given by seating or by ending a link; ending a link hands a cover's approvals back, as `end_assignment` already did.
3. Companies that set `alvoraa_org_managers_see_all` already show every seat to those managers; seating a person there changes who is drawn, not who may see.

## Security review round (06-security-review.md: ship with fixes, no blocker)

- SF1: the script sets `umask 077`; files are 0600 and the folder 0700. `summary.txt` says the sheets hold real names and proposes deleting them 30 days after the run (a proposal; the owner has not decided).
- SF2: `plan.json` carries the run id and operator; `undo.json` carries run id, operator and start time.
- SF3: the script's delete of never-held links is no longer permanent (Deleted Documents keeps a copy). Undo still restores from `undo.json`.
- SF4: `_end` writes the Version row after the approvals are handed back, so the row shows them.
- SF5: undo is refused unless the run's seat links, or a history row on an ended link since the run started, are on this site.
- `free_seats` docstring warns the ALV-791 job that it ends seats for Active people too (the 24 Dec DTC extract has 2 Active people with a past last day; count only).
- `01c-security-privacy-requirements.md` written from the reviewer's table; SEC-1, SEC-2, PRIV-1 and PRIV-2 got the missing tests or asserts.
- Joiner auto-seat is unchanged. Owner has not answered whether manager and dotted-line seats should wait for HR. Not accepted yet, so **not for DTC production** until she answers. The "send those to the tray" option is about 3 lines in `_place_by_designation` (skip when a position reports to the seat or a reporting line points at it) plus two small tests.
- Break tests: 8 breaks (SF1 to SF5, SEC-1, SEC-2, PRIV-2), each failed the expected test.

## Independent test round (04-test-report.md): D1 to D4 fixed

- **D1 (P1), two joiners entered ahead both seated in a one-place seat.** Old or new? **Both, proven by reading.** `_place_by_designation` is new in this slice. But the older job-opening route `_place` on origin/dev counts room on the joining day and today only (`hiring.py` on origin/dev, the loop over `[joins] + [today]`), and the doctype's own check `_check_position_not_overfilled` counts only who is in the seat today (`filled_weight` -> `_current_assignments()`). So the same hole exists today for the opening route and for placing by hand. This slice made it reachable by every joiner with no opening. Fix, in `_place_by_designation` only: a link counts when it has not ended before the person joins (current OR starting later). The opening route and the doctype check are **not changed**; they are listed below as an open item.
- **D2 (P2), a half-way run could not be undone.** Undo now accepts any write of the run: a seat link it made, a history row on a link it ended, a link it deleted, a position it made, or a seat count it raised.
- **D3 (P2), a later run overwrote the first undo file.** The first run keeps `undo.json`; a later run in the same folder writes `undo-<run id>.json`. `--undo` takes the newest by start time, or `--run <id>`.
- **D4 (P3), existing sheets stayed 0644.** The script sets the folder to 0700 and every file already in it to 0600 before it writes.

## Decided: HR seats manager and dotted-line seats by hand (owner, 24 Dec 2026)

Her words: "yes, HR seats manager and dotted-line seats by hand". How a seat is told, read from the code:
- **Manager seat:** another Alvoraa Position has `reports_to_position` pointing at it (any child, whatever its status). The solid-line tree field; nothing guessed.
- **Dotted-line seat:** an `Alvoraa Reporting Line` has `to_position` pointing at it (any `line_type`, dates not checked; wider is the safe side). This is the seat whose holder owes feedback (`dotted_line.dotted_line_managers` walks `from_position` to `to_position`). A seat that only has a line going OUT of it is ordinary. The tester's old test drew the line that way round.
- Joiner door (`_place_by_designation`): when exactly one seat fits and it is one of these, the joiner goes to the "In no seat" tray. About 5 lines.
- Script: such a person is not seated; listed on new sheet `7-hr-to-seat-by-hand.csv` with the reason, and counted in `summary.txt`. Judged on the tree before the run. Positions the run itself makes are not blocked (they are made for these people).
- Tests changed: in `test_leaver_seat_208_qa.py` `test_today_a_manager_seat_is_filled_by_itself` became `test_a_manager_seat_waits_for_hr`, and `test_today_a_seat_with_a_dotted_line_is_filled_by_itself` became `test_a_seat_with_a_dotted_line_pointing_at_it_waits_for_hr` (line the right way round), with a control `test_a_seat_with_a_dotted_line_going_out_of_it_is_filled_by_itself`. They recorded the old behaviour; the decision changed, so the tests were wrong now. New: two joiner tests and a control in `test_leaver_seat_208.py`, and by-hand asserts in `test_seat_script_alv793.py` (fixture gains two people, a manager seat with a child, and a seat with a line pointing at it).

## Round 2 of the independent test (D5 to D8, and the by-hand sheet)

- **D7:** a manager left for HR still counts as sitting in the seat they would fit, so the new positions made for their team report to it. Each manager has exactly one such seat, so it is never ambiguous.
- **D6:** `--undo --run <older>` is refused while a later run from the same folder still stands (its marks are on the site). The message says to undo the newest first.
- **D5:** undo needs a real mark of the run on this site: a seat link carrying the run tag, or a note (a Comment) carrying it. The run now writes such a note on every link it ends, every seat count it raises and every position it makes. A link it deleted that is still gone and sits in Deleted Documents also counts. A seat count that merely differs, or a position of the same title, no longer counts. Undo removes the run's notes with the rest. My copy test now uses the real, untouched undo file on a site where the run was undone.
- **D8, what the code did:** with several matching seats the script picks the roomiest. If that one is a manager's or dotted-line seat the person goes to the by-hand sheet, even if a plainer seat has room. I kept that and corrected the wording ("2 seats fit; the one with most room, X, is a manager's seat"). Whether such a person should rather go to the plainer seat is a question for the owner. The joiner door sends two fitting seats to the tray.
- **By-hand sheet** now says the seat's places, free places now, how many people wait for it, and by how many HR must raise it first.
- Tests changed: the tester's `test_today_an_ordinary_twin_with_room_is_passed_over_for_hr` asserted the old wording; it now asserts "2 seats fit".

## Open decisions, waiting for the owner (nothing changed)

1. (Decided, see below.) Manager seats and dotted-line seats.
2. Who sees the "Vacant" tag. Older rule: a manager within reach of the seat is sent it; the `vacancy` figure, the Positions page and the headline figures stay HR only.
3. The department rule for joiners: a joiner with a department is not put in a seat with no department; they wait in the tray.
4. Old, not changed: the job-opening route and the doctype's over-fill check still count the joining day and today only (see D1).

## NFR notes

- The hook runs in a savepoint: a fault part-way rolls back that person's seat changes, logs the id only, and the Employee save still succeeds.
- The script writes `site` and `company` into `plan.json` and `undo.json` and refuses apply or undo on a mismatch. It refuses to write a future end date (those people are on the "needs a look" sheet). Undo restores each link's own earlier `to_date`.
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
| Future-dated leaver waits for the ALV-791 nightly job (decision above) | temporary debt; that job removes it. **Do not ship to DTC production without it.** |
| Inactive people are never freed by the hook; the 10 DTC rows are handled by the script only | intentional trade-off (owner's decision 2) |
| A person marked Left through `db_set` (Employee Transfer does this) skips the hook | temporary debt; the sheets catch today's rows, decision 10 chose no detector |
| Re-activated person is not put back | intentional trade-off |
| Joiner fallback chooses nothing when two seats fit; the manager's own seat could break the tie | acceptable simplification |
| Not timed: Mac was at load 47 during the runs, so durations in the table are not a measure | acceptable simplification |
| No browser check of the chart after the change | not done |
| The Version row for the ended link records `to_date` and `modified` only | acceptable simplification |
