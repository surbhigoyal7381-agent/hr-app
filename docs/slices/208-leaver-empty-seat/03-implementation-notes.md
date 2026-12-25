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

1. **Release order: not to DTC production before the ALV-791 nightly job is in the same build.** Slice 208 alone does not free a future-dated leaver's seat. Owner, 24 Dec 2026: "store nothing now, the nightly check empties the seat". A person marked Left with a last day that has not passed writes nothing; the leaver stays on the chart until the nightly job calls `free_seats` after that day. **Nothing in this slice calls it again.** A last day equal to today also waits: that is my reading of her ALV-791 cut-off "strictly before today" as relayed, not her own words.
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

Review fix round, 25 Dec 2026. Site: own stack `a793-*` (MariaDB 10.11.20, image `alvoraa-app:dev-52f54cf`), site `qa208.localhost` (erpnext, hrms, alvoraa_portal, alvoraa_goals, crm). One stream at a time. The table below is the review-fix round. On head `dec023cc` (after the manager-seat rules) these were green again: `test_seat_script_alv793` 22, `test_seat_script_alv793_qa` 14, `test_leaver_seat_208` 35, `test_leaver_seat_208_qa` 36, `test_hiring_064` 26, integrity 1380 checks. Round 4 (columns, count line, N1 and the new tests) is **written, not run**. Older rounds are in git history.

| Module | Result |
|---|---|
| `alvoraa_portal.tests.test_seat_script_alv793_qa` (tester) | 13 run, OK |
| `alvoraa_portal.tests.test_leaver_seat_208_qa` (tester) | 36, OK |
| `alvoraa_portal.tests.test_leaver_seat_208` | 35, OK |
| `alvoraa_portal.tests.test_seat_script_alv793` | 18, OK |
| `alvoraa_portal.tests.test_portal_security_010` | 45, OK (+ the 5-test class beside it, OK) |
| `hrms...tests.test_cover_policy` | 25, OK |
| `alvoraa_portal.tests.test_hiring_064` | 26, OK |
| `hrms...tests.test_org_structure` | 33, OK |
| `hrms...tests.test_register_194` | 38, OK |
| `hrms...tests.test_company_scope_194` | 8, OK |
| `hrms...tests.test_register_fill_194` | 62 run, 2 skipped, OK |
| `scripts/check_app_integrity.py` | 1380 checks, OK |
| `check_api_paths --max 0`, `check_design_system`, `check_tracked_keys`, `check_nginx_conf` | OK |
| `ruff 0.6.9` on `register.py` and `hiring.py` | 7 findings, as before (non-blocking in CI) |
| DTC-size rehearsal (invented people shaped like the real file), run on head `dec023cc` after the "short by 3 or fewer" rule | dry run changed nothing; apply 4.9 s: 23 freed, 3 deleted, 29 positions made, **116 seated, 35 to HR by hand, 18 seat counts raised** (before that rule: 108 seated, 43 by hand, 16 raised); no seat over capacity; second dry run found nothing; undo exact (0 missing, 0 extra, 0 changed); files 0600, folder 0700 |

Not run: the JavaScript checks (no JavaScript changed), and CI itself.

**The red result, and why I say it is not from this change:**
- (Resolved: `test_register_fill_194` is green once ALV-791's `221e8057` is in.)
- `test_portal_security_010`: the 13 errors were the goals app missing from my first test site. On `qa208.localhost`, which has it, the file passes (45 run, OK; 5-test class beside it, OK).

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
- Script: such a person is not seated; listed on new sheet `7-hr-to-seat-by-hand.csv` with the reason, and counted in `summary.txt`. Judged on the tree before the run. Positions the run itself makes are not blocked (they are made for these people). **Superseded on 25 Dec for manager seats in the script (see the next section); joiners and dotted-line seats are as written here.**
- Tests changed: in `test_leaver_seat_208_qa.py` `test_today_a_manager_seat_is_filled_by_itself` became `test_a_manager_seat_waits_for_hr`, and `test_today_a_seat_with_a_dotted_line_is_filled_by_itself` became `test_a_seat_with_a_dotted_line_pointing_at_it_waits_for_hr` (line the right way round), with a control `test_a_seat_with_a_dotted_line_going_out_of_it_is_filled_by_itself`. They recorded the old behaviour; the decision changed, so the tests were wrong now. New: two joiner tests and a control in `test_leaver_seat_208.py`, and by-hand asserts in `test_seat_script_alv793.py` (fixture gains two people, a manager seat with a child, and a seat with a line pointing at it).

## Round 2 of the independent test (D5 to D8, and the by-hand sheet)

- **D7:** a manager left for HR still counts as sitting in the seat they would fit, so the new positions made for their team report to it. Each manager has exactly one such seat, so it is never ambiguous.
- **D6:** `--undo --run <older>` is refused while a later run from the same folder still stands (its marks are on the site). The message says to undo the newest first.
- **D5:** undo needs a real mark of the run on this site: a seat link carrying the run tag, or a note (a Comment) carrying it. The run now writes such a note on every link it ends, every seat count it raises and every position it makes. A link it deleted that is still gone and sits in Deleted Documents also counts. A seat count that merely differs, or a position of the same title, no longer counts. Undo removes the run's notes with the rest. My copy test now uses the real, untouched undo file on a site where the run was undone.
- **D8, what the code did:** with several matching seats the script picks the roomiest. If that one is a manager's or dotted-line seat the person goes to the by-hand sheet, even if a plainer seat has room. I kept that and corrected the wording ("2 seats fit; the one with most room, X, is a manager's seat"). Whether such a person should rather go to the plainer seat is a question for the owner. The joiner door sends two fitting seats to the tray.
- **By-hand sheet** now says the seat's places, free places now, how many people wait for it, and by how many HR must raise it first.
- Tests changed: the tester's `test_today_an_ordinary_twin_with_room_is_passed_over_for_hr` asserted the old wording; it now asserts "2 seats fit".

## Review fix round (05-review.md and 06-security-review.md: ship with fixes, no blocker)

Each item was checked against the code first, then its test was seen to fail with the fix undone (commit first, one exact line broken, file restored).

| Item | What changed | Test (seen failing when the fix is undone) |
|---|---|---|
| N1 subtract | One run per folder. A second apply into a folder that holds `undo.json` is refused with "Use a new --out-dir". Removed: the `undo-<run>.json` files, `--run`, the `run_id` argument of `run()`/`main()`, the newest-file choice, the later-run refusal (about 25 lines) | `test_a_second_apply_into_a_folder_that_holds_an_undo_file_is_refused` (undone: "SystemExit not raised") |
| R2-2 trail | Undo no longer deletes the run's notes. It rewrites each to start "Undone: ", and an "Undone:" note does not count as a mark of a standing run. A reopened link and a restored seat count each get a history row (`db_set` then `save_version`) | `test_undo_keeps_the_runs_notes_as_undone_and_none_still_counts_as_a_mark` (3 != 0); `test_undo_writes_a_history_row_for_a_reopened_link_and_a_restored_seat_count` (broken twice, once per row: 1 != 2 and 0 != 1) |
| R3 | After undo, no note still counts as a mark | the first test of R2-2 above, which also checks a second undo is refused |
| R4 | The script chmods only the files it writes (sheets, summary, plan, undo). A folder is 0700 only when the script made it. The umask is given back in `finally` | `test_only_the_scripts_own_files_are_made_private_and_the_umask_is_given_back` (undone: "63 != 18, left its own umask behind") |
| R5 | Undo never lowers a seat below the people now in it. That row is skipped, a line names the seat, the rest is undone | `test_undo_does_not_lower_a_seat_below_the_people_now_in_it` (undone: 2.0 != 4.0) |
| Wording | The note on an ended link now starts "ALV-793 seat clean-up run <id>: ended", not "Seated". The seat link's own reason keeps its old text, so the two have separate constants (`TAG`, `NOTE`). The stale comment in `register._end` is fixed; `_end` has no `leaving` argument (grep: none). The test name in 01c is fixed | `test_undo_keeps_the_runs_notes...` asserts no note starts "Seated" |

**Tester tests I had to change (named):**
- Removed, because they only tested per-run files, `--run` or the later-run refusal: `test_a_later_run_in_the_same_folder_keeps_the_first_runs_undo_file`, `test_newest_first_then_the_first_run_restores_everything`, `test_today_a_second_undo_with_no_run_named_is_refused`, `test_undoing_the_first_run_under_a_later_one_is_refused_or_leaves_no_seat_over_full`, and the helpers `two_runs` and `over_filled`.
- Rewritten: `test_the_files_are_private_even_when_the_folder_already_had_them` is now `test_a_file_the_script_rewrites_is_made_private_and_a_folder_that_was_there_is_left_alone` (a folder that was already there stays 0755, as R4 says).
- Unchanged and still green: `test_every_new_file_including_undo_is_private`, `test_a_second_apply_does_nothing_and_keeps_the_undo_file`.

**Is one run per folder worse than what was there?** One honest cost: if an apply stops half-way, the operator must undo it and then use a new folder for the retry. That is what the runbook in 07 now says. Nothing else is lost; the old way kept several undo files in one folder and needed a rule about their order.

**Side effect of keeping the notes:** the notes on a position the run made go away with that position when undo removes it (Frappe deletes a record's notes with the record). The position itself stays in Deleted Documents. Noted, not changed.

**Release order:** not to DTC production before the ALV-791 nightly job is in the same build (also at the top of 07).

**Left alone on purpose, still open for the owner:** who sees "Vacant", the department rule, D8, the old over-fill hole in the opening route and the doctype check, ended reporting lines and Closed child positions keeping a seat by hand, and the retention period (30 days is only a proposal).

## Decided 25 Dec 2026: the script seats existing people into manager seats

Owner, 25 Dec 2026: "yes, the script seats existing people into manager seats". Only `scripts/alv793_seat_the_unseated.py` changed. `hiring.py` is untouched: a new joiner who fits only a manager's seat or a dotted-line seat still waits in the tray for HR.

**One worked example.** Zoya (made up) is a Clerk in Accounts, North. The only Clerk seat there has 2 places, 1 held, and one other seat reports to it, so it is a manager's seat.
1. Before: Zoya went on sheet 7, and HR had to seat her by hand.
2. Now: she is seated by the run, because the seat has a free place.
3. If a second Clerk, Farida, also waits, 2 people want 1 free place: short by 1. The run raises the seat by 1 and seats both. If five Clerks waited (short by 4) none would be seated; all five go on sheet 7 with "HR must raise the seat by 4".

| Seat the person fits | What the run does |
|---|---|
| Ordinary seat | seats them; raises the seat count if needed (unchanged) |
| Manager's seat with enough free places | seats them (new) |
| Manager's seat short by 3 places or fewer (people waiting minus free places) | raises the seat and seats them all; it is on sheet 5 like any raise (owner, 25 Dec 2026: "add places when short by 3 or fewer") |
| Manager's seat short by more than 3 | seats none of them (never the first 3 of 34); all on sheet 7 with the places to raise (as before) |
| Seat a reporting line points at (dotted line) | sheet 7 (unchanged; her words named manager seats only) |

**Security R2-1, how it is answered.** R2-1 was: the run could seat a person into a seat that becomes a manager seat later in the same run, so the by-hand rule was judged on the tree as it was. Now both kinds of seat get one rule. A manager seat is one another position reports to today, or one that a position made by this run reports to. For both, the same rule decides: short by 3 or fewer, the run raises it; short by more, it does not. The check runs after the new positions' parents are known (`manager_seats` in `build_plan`). Test: `test_a_seat_that_becomes_a_manager_seat_in_this_run_is_judged_like_one_that_already_is`. The dotted-line rule is still judged on the tree before the run.

**Sheets:** sheet 7 and the summary line now say "a dotted-line seat, or a manager's seat short by more than 3 places". Undo is unchanged and is exact, because it works from the undo file and the run's marks and does not care which seat a link is in.

**The limit is one constant, `MANAGER_SEAT_TOP_UP = 3`, at the top of the script.** "Short by" is judged once per seat for the whole run, so a seat short by 34 gets nobody. The three raise-or-not tests: `test_a_manager_seat_short_by_the_limit_is_raised_and_all_are_seated_and_undo_is_exact` (short by 3, undo restores the seat count and rows), `test_a_manager_seat_short_by_more_than_the_limit_seats_nobody_and_is_not_raised` (short by 4), and the room test (short by 0). Sheet 7 and `summary.txt` now say "a manager's seat short by more than 3 places".

**Tests changed (named):** `test_today_an_ordinary_twin_with_room_is_passed_over_for_hr` is now two tests: `test_an_ordinary_twin_goes_to_the_roomier_seat_even_when_it_is_a_managers_seat` and `..._when_the_roomier_seat_has_a_line` (the old wording still holds for a dotted-line seat). `test_a_new_position_under_a_by_hand_manager_still_reports_to_the_managers_seat` is now `test_a_new_position_under_a_manager_seated_by_the_run_reports_to_the_managers_seat`. New in `test_seat_script_alv793`: `test_a_manager_seat_with_room_is_filled_by_the_run_and_a_dotted_line_seat_is_not`, `test_a_manager_seat_short_by_the_limit_is_raised_and_all_are_seated_and_undo_is_exact`, `test_a_manager_seat_short_by_more_than_the_limit_seats_nobody_and_is_not_raised`, and `test_a_seat_that_becomes_a_manager_seat_in_this_run_is_judged_like_one_that_already_is` (the R2-1 test above).

## Round 4 (architect and security round 3): run, 25 Dec 2026

- **Sheets (R3-1, M1, N5):** sheet 4 has a column "Manager's seat?" (yes/no) for each person seated. Sheet 5 has the same column for each raised seat. `summary.txt` has one line, "People this run seats into a manager's seat: N", so the owner can see who gains the wider chart view. A seat counts as a manager's seat if another position reports to it today, or a position this run makes reports to it. No logic changed.
- **N1:** a link that starts later now counts as filling its seat (as `hiring.py` counts it), and its person counts as already seated, so a joiner with a seat to come is not given a second one. Test: `test_a_link_that_starts_later_takes_its_place_and_its_person_is_not_seated_twice`. Before this, a full seat looked empty and could be over-filled on the joining day.
- **Behaviour recorded, not changed (N2, parts, dotted wins):** `test_two_matching_seats_the_roomier_manager_seat_fills_first_then_the_plainer_one` (the architect's "roomier manager seat short by more than 3" cannot happen with two or more fitting seats, because the room check comes first; the test records what does happen), `test_a_seat_with_part_shares_counts_them_when_it_works_out_the_shortage`, `test_a_seat_that_is_a_managers_and_has_a_dotted_line_is_left_to_hr`, and `test_sheet_4_and_sheet_5_say_which_seats_are_managers_and_the_summary_counts_the_people`.
- **Run on head `64618409` plus one test fix:** `test_seat_script_alv793` 27 OK, `test_seat_script_alv793_qa` 14 OK, `test_leaver_seat_208` 35 OK, `test_leaver_seat_208_qa` 36 OK, `test_hiring_064` 26 OK.
- **Break-tests, each seen failing for its own reason:** `starts_later` lines removed (two breaks: wrong raise `3.0` instead of `2.0`; no raise); sheet 4 column removed (`'1 -> 2' != 'yes'`); count line renamed; dotted-line rule removed (person seated, so the by-hand list was empty); part-share weight counted as 1.0; roomier-seat choice replaced by "first seat". One test was too weak: the part-share break passed, because a full link plus a half link gives the same raise either way. I rewrote it (two half links in a seat of 2: no raise) and the break then failed.
- **Rehearsal, DTC size, invented people, sheets read:** 116 seated, 35 by hand (all one seat, raise by 34), 18 raised. Sheet 4: 116 rows, 8 "Manager's seat? yes", 108 "no". Sheet 5: 18 rows, 2 manager's seats (36 to 39 with 7 people, 1 to 2 with 1 person), 16 not. `summary.txt` says 8. Nobody over capacity; second dry run found nothing; undo exact (0 missing, 0 extra, 0 changed); apply 4.2 s, undo 4.3 s.
- **Owner, 25 Dec 2026:** "yes, it is fine that they see the whole chart". People seated into a manager's seat can see the whole chart at DTC. The count line on `summary.txt` is how she sees how many that is (8 in the rehearsal).

## Round 5 (tester round 3: R3-1, R3-2, R3-3)

Rebased onto `origin/dev` first. Six commits came in (ALV-815: `day_marks.py`, `payroll_rules.py`, the payroll rule set JSON, 4 lines of `portal.js`, two test files, slice docs; ALV-818: real names taken out of ALV-648 notes). None touches the org-structure files, `hooks.py`, the script or the tests of this slice, so nothing this slice relies on moved.

| Defect | What I chose | Why | Test |
|---|---|---|---|
| R3-1 | A leaver's link that starts later goes through the same leaver rule as any other link: it is a never-held link (it starts after their last day), so it is listed on sheet 2 and deleted (not permanently; Deleted Documents keeps it and undo puts it back). It no longer counts as a filled place. A leaver whose last day has not passed still goes on the "needs a look" sheet, as for an ordinary link | The existing rule already deletes a never-held link; listing it without deleting would leave a link nobody wants | `test_a_leavers_link_that_starts_later_is_deleted_like_any_never_held_link`; the tester's old "today" test is now `test_a_leavers_link_that_starts_later_is_deleted_and_takes_no_place` |
| R3-2 | Undo checks the seat before it reopens an ended link. If the places are already full it leaves that link closed, and the undo output says "NOT put back: <employee> in <seat>" with the reason. The rest is undone. Same model as "undo never lowers a seat below its people" | A seat must never hold more people than it has places | `test_undo_does_not_reopen_a_link_into_a_place_that_was_filled_by_hand`; the tester's old test is now `test_undo_does_not_reopen_a_leaver_into_a_place_hr_has_since_filled` |
| R3-3 | A dry run in a folder that holds `undo.json` is refused ("this folder already holds an applied run ... use a new --out-dir"), like a second apply | The approved sheets must survive | `test_a_dry_run_in_a_folder_that_holds_an_applied_run_is_refused_and_keeps_the_sheets` |

**Tests changed because of R3-3:** a dry run after an apply in the same folder is now refused, so `test_a_second_dry_run_finds_nothing_to_do` and `test_a_second_apply_into_a_folder_that_holds_an_undo_file_is_refused` take their second dry run in a new folder, and the tester's `test_a_second_run_in_the_same_folder_is_refused_and_the_first_can_still_be_undone` now expects the dry run to be refused too.

## Open decisions, waiting for the owner (nothing changed)

1. (Decided, see above.) Manager seats are filled by the script (25 Dec); dotted-line seats stay by hand. Whether dotted-line seats should be filled too is a question for the owner.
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
- Undo: removes the links it made (found by a run id in the reason), removes the positions it made (children first), puts seat counts back (never below the people now in the seat), re-opens ended links, re-inserts deleted links with their original names. Reopened links and restored seat counts get a history row. The run's notes stay, rewritten to start "Undone:". One folder takes one run.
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

## Rebased on ALV-782 (25 Dec 2026)

`origin/dev` moved by 6 commits (tip `410be5ea`, all ALV-782: an Employee save forgets only what depends on that employee). Rebased with no conflict.

- **Files that came in (8):** `alvoraa_portal/overrides/employee.py`, three tests (`test_employee_cache_782.py` new, `test_employee_save_speed_724.py`, `test_mark_left_speed_197.py`) and four docs in `docs/slices/alv-782-narrow-cache-clear/`. Neither `hooks.py` nor any org-structure file changed.
- **Handler order and savepoint:** unchanged. Our `free_seats_of_leaver` is still the last Employee `on_update` entry in `hooks.py` and still runs inside its own savepoint. ALV-782 only changes the body of the Employee class `on_update`, which runs before the `doc_events`; its forget step is queued for after the commit, so our hook runs before it.
- **Stale seat after Mark Left:** the chart and register read only the database and per-request memory (`frappe.local`). The one Redis item they touch is the per-user menu key `portal_ctx_<user>`, which `register.py` clears itself on a role change and which holds no seat. Proven by a new test: `test_after_the_commit_and_the_narrow_cache_clear_the_chart_still_shows_the_seat_empty` (passes; with the hook removed it fails, so it can fail).
- **Cost of our hook (statements):** 4 for a person with no seat, 29 for a leaver with one link. ALV-782 does not touch that path.
- **Tests on the rebased head (qa208):** 11 earlier files plus `test_mark_left_speed_197` (7), `test_employee_cache_782` (14) and `test_employee_save_speed_724` (6) all pass; the DTC-size rehearsal is unchanged (apply 5.2 s, 2099 queries, 116 seated, undo exact); integrity check OK; name scan 0 hits.
