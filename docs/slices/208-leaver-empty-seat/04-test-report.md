---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 04-test-report
author: hrms-test-automation-engineer
date: 2026-12-24
tested: round 2 on 3645a8b7 (round 1 on 95a2fdc0); product code not changed by me
risk tier: 1
---

# 208 - independent test report, round 2

## Verdict: **Pass with known defects** (the leaver rule and the joiner rule pass; three script defects are open)

The four round-1 defects (D1 to D4) are fixed, and each fix was broken again and seen to fail.
Three new problems are in the one-time script. **Three of my tests fail on this head, so CI will be
red if it is pushed as it is** (they are in `alvoraa_portal`, which CI runs).

D7 touches the very first DTC run. Fix it, or HR must set two "Reports To" fields by hand.

## 1. Open defects

| Id | Level | What happens | Test (fails today) |
|---|---|---|---|
| D5 | **P2** | Undo is accepted on a copy where the run never happened, if a seat count differs | `test_undo_is_refused_on_a_copy_where_the_run_never_happened_but_a_seat_count_changed` |
| D6 | **P2** | Undoing an older run while a later one stands leaves a seat over full | `test_undoing_the_first_run_under_a_later_one_is_refused_or_leaves_no_seat_over_full` |
| D7 | **P2** | A new position under a manager who is left for HR is made with no parent | `test_a_new_position_under_a_by_hand_manager_still_reports_to_the_managers_seat` |
| D8 | P4 | The HR sheet says "the only fitting seat" even when another ordinary seat with room fits | recorded by `test_today_an_ordinary_twin_with_room_is_passed_over_for_hr` |

**D5.** Cause: the new undo check also accepts `raised_here` (any seat count differs from the
file) and `made_here` (a position with the same title exists). Steps: apply on one copy of a
site; on another copy where it never ran, change that seat's count; run `--undo` with the first
copy's folder. It is accepted and writes the old counts over HR's figure. It needs an operator
mistake. The engineer's own copy test was changed to use a file with no ended links, no deletes,
no positions and the current seat counts; no real copy of a file looks like that.

**D6.** Cause: `undo_run` does not look for later runs. Steps: run 1 raises a seat to 2 and seats
somebody; run 2 seats another person in that seat; `--undo --run <run 1>`. It prints "Undone";
the seat count goes back to 1 with 2 people in it. Undoing newest first restores everything
exactly (tested).

**D7.** Cause: a person listed for HR is left out of the script's "who sits where" map, so the
new position made for their team finds no parent. Steps: a manager whose only fitting seat has
positions under it, plus one report who needs a new position. The new position has no "Reports
To". The old script (95a2fdc0) set it. At DTC size with invented people: **2 new positions (8 and
3 people) have no parent**. They would show as separate tops on the org chart, also after HR
seats the manager. Sheet 3 says "none yet"; nothing tells HR which seat they belong under.

### Round-1 defects, re-checked

| Id | Fix checked | Break seen |
|---|---|---|
| D1 two joiners in a one-place seat | pass | "2 not less than or equal to 1" |
| D2 half-way run could not be undone | pass (but see D5) | "Refused: nothing from run ..." |
| D3 later run overwrote the undo file | pass: `undo-<run id>.json`; newest first restores all; a second bare `--undo` is refused, use `--run` | first run gone from the folder |
| D4 loose file permissions | pass: folder 0700, files 0600 | no chmod |

Wrong-site and wrong-company undo is still refused (engineer's test, seen failing with the check off).

## 2. For the owner to decide

1. **HR's by-hand list at DTC size is 43 of 151** (108 seated by the script). All 43 are manager
   seats, only 3 seats: 35 people for one seat, 7 for another, 1 for the third. Those seats have 1,
   1 and 0 free places, so **HR must raise the seat counts first** (by 34, 6 and 1) or the screen
   refuses. Sheet 7 does not say this. Dotted-line cases are not measured: the extract has no
   reporting lines. Invented people in the DTC shape; the real run's sheet is the true figure.
2. **Which end of a dotted line did you mean?** Built and tested: the seat a line points **to**
   (its holder is the dotted-line manager, `dotted_line.py` walks from -> to). My round-1 test had
   drawn it the other way. A seat that only **has** a dotted-line manager is filled by itself.
3. An **ended** reporting line, or a **Closed** position underneath, still keeps a seat manual for
   ever. The feedback code does respect the line's dates.
4. A position the run **makes** is filled by the script even when it manages another new one. At
   DTC size there are 0 such positions. The 3 existing seats that only become manager seats in
   this run get nobody automatically.
5. **Old over-fill hole, not this slice's.** Confirmed on origin/dev: the job-opening route counts
   the joining day and today, and the seat's own check counts today only. Plain example: HR puts
   Sunita in a 1-place seat from 20 days ahead, then puts Ravi in it from today. Both are saved.
   From day 20 it holds 2.
6. A manager (not only HR) is sent the "Vacant" tag (older rule, round 1).
7. A joiner with a department is not put in a seat with no department (they wait in the tray).

## 3. Known limits

- A last day of today or later writes nothing, and an ordinary save later does not free the seat.
  **Do not ship to DTC without the ALV-791 job.**
- A direct database write (`db.set_value`, as Employee Transfer does) does not free the seat.
- D4's fix sets 0600 on every file in whatever folder the operator names, not only the sheets
  (inference from the code; not tested).
- Two future links that do not overlap both count, so a joiner may wait in the tray although a
  place exists (inference; the safe side).

## 4. What ran in round 2

Fresh site `qa208r2.localhost` in my own stack (`a793-db`, `a793-redis`, `a793-app`), apps
erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, `throttle_user_limit` 1000, one stream, module
by module, my Redis flushed between modules. No `docker cp`.

| Module | Tests | Result |
|---|---|---|
| test_leaver_seat_208_qa (mine) | 36 | 36 pass |
| test_seat_script_alv793_qa (mine) | 17 | 14 pass, **3 fail** (D5, D6, D7) |
| test_leaver_seat_208 | 35 | pass |
| test_seat_script_alv793 | 13 | pass |
| test_cover_policy | 25 | pass |
| test_portal_security_010 | 45 + 5 | pass |
| test_register_fill_194 | 62 | pass, 2 skipped |
| test_metrics / test_reach / test_unseated_071 | 24 / 13 / 12 | pass |
| test_leaver_report_089 | 47 | pass |
| test_absent_197_call / test_org_figures_012 | 26 / 18 | pass |

Not mine: **325 tests, 0 failures, 2 skipped**. Round 1 ran a wider set (891 tests, 0 failures)
on 95a2fdc0; the rest of it was **not** repeated on this head.

**Break tests**, 27, all in memory, each named test seen failing for its break (or, for D5, D6 and
D7, passing with a trial fix):

| Test | Break |
|---|---|
| two_joiners_entered_ahead | joining day only again |
| a_manager_seat_waits_for_hr, ..even_when_it_is_the_only_fit (engineer's) | manager check off |
| dotted_line_pointing_at_it, a_seat_a_reporting_line_points_at (engineer's), reporting_line_that_has_ended | line check off |
| dotted_line_going_out_of_it, only_reports_dotted_upward (engineer's) | line check reads the other end |
| free_before_the_joining_day / still_held_on_the_joining_day | ended links counted / last day not counted |
| only_report_is_closed | Closed reports ignored |
| hr_can_still_fill_a_one_place_seat_twice | the seat check counts future links |
| half_way x2 (seating, positions) | old undo guard |
| later_run_keeps_the_first_undo_file | overwrite again |
| files_are_private | no chmod |
| newest_first, second_undo_with_no_run | oldest taken by default |
| ordinary_twin, a_dry_run_writes_the_sheets and apply_does_all_three (engineer's) | by-hand rule off |
| position_the_run_makes_is_filled | new positions not filled |
| undo_refused_when_nothing_of_the_run_is_here (engineer's) | copy guard off |
| undo_refused_for_another_site_or_company (engineer's) | site and company check off |

The `test_today_*` tests record present behaviour; they are controls for a decision, not proof
that the behaviour is wanted.

## 5. Measured

**Script at DTC size** (659 employee rows, 92 positions, 376 links, invented): dry run 0.1 s, 44
queries, **0 writes**, nothing changed; apply 3.9 s, 1866 queries; freed 23, deleted 3 links, made
29 positions, seated 108, raised 16 seat counts by 53 places, 43 to HR; second dry run found
nothing to do; **undo exact** (no missing, extra or changed field), 2.9 s. 456 of 499 Active
people seated, none over capacity, no non-active person seated. Files 0600, folder 0700.
The rehearsal data was removed from `test_site` afterwards.

**Screen actions** (measured in round 1, **not re-measured**; the joiner route now does up to two
more lookups when one seat fits):

| Action | Queries before / after | ms before / after | Site cache clears |
|---|---|---|---|
| Employee save, status unchanged | 19 / 19 | 43 / 61 (same query count; noise) | 0 / 0 |
| Mark Left, 1 seat | 26 / 37 | 55 / 83 | 0 / 0 |
| Mark Left, 3 seats | 26 / 49 | 55 / 103 | 0 / 0 |
| New joiner, company has no seats | 23 / 24 | 43 / 51 | 0 / 0 |
| New joiner, one seat fits | 20 / 35 | 43 / 74 | 0 / 0 |
| New joiner, no seat fits | 22 / 24 | 49 / 55 | 0 / 0 |

No cache is cleared by the new hooks (ALV-724).

## 6. Traceability

| Item | Result on 3645a8b7 |
|---|---|
| Decision 1: Left frees all seats, history kept | pass |
| Decision 2: future or today writes nothing | pass |
| Decision 3: joiner takes the one fitting seat, never over capacity | pass (D1 fixed) |
| Owner 24 Dec: manager and dotted-line seats by hand | joiner: pass. Script: seats nobody there, but D7 |
| Decision 4: who sees it | section 2, point 6 |
| Decision 5: script | dry run, apply, undo of one run pass; **D5, D6, D7** |
| Cover, approvals, replacement | pass |
| SEC-1, SEC-2, SEC-3, SEC-4, PRIV-1, PRIV-2 | pass |
| PRIV-3 files private | pass (D4 fixed) |

## 7. Not automated, not run

- **No browser check**, no wall-chart print, no live HTTP request, no Data Import file upload.
- The slice-197 "Mark left" press has no test of its own for a seat.
- The other test files that mark somebody Left or use a designation, and the whole
  `alvoraa_goals` suite, were not run.
- Not rebased on origin/dev (f8ad2925), so nothing here tests the merged result.
- Grace, and whether its site has the org-structure feature: not checked.
- A name starting with "=" opened in Excel: not tested.

## 9. Manual tests (for after this is on a test site; today it is only on a local machine)

Use invented people only. Replace `<site>` with the test site's address.

**Setup, once. Desk and portal, signed in as an HR Manager.**
1. Go to `<site>/hrms-employee`. Left menu, under **Management**, click **Positions**.
2. Click **+ Add a seat**. In "What the seat is called" type `Zed Store Manager`. Pick a "Job role"
   and a "Branch" your test company has. "How many people" `1`. Save.
3. Go to `<site>/app/employee/new`. First Name `Zorro Testperson`, pick Company, Gender, Date of
   Birth 1 Jan 1990, Date of Joining 1 Jan 2025. Do not set Designation or Branch yet. Save.
4. Back on **Positions**, click the `Zed Store Manager` seat, and put `Zorro Testperson` in it
   (click **+ Put somebody in it**, choose the person, click **Put them in**).

**M1. A leaver's seat shows open.** Desk, HR Manager. Needs setup. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. `<site>/app/employee`, open `Zorro Testperson`.
2. Field **Status**: pick `Left`. Tab **Exit**, **Relieving Date**: yesterday. Click **Save**.
3. Portal: **Management > Positions**, click `Zed Store Manager`.
You should see: under "Who is in it", "Nobody is in this seat." The seat carries the word "open",
and the tile **TO FILL** is one higher than before.
It is a Fail if Zorro's name or photo is still on the seat.

**M2. Headline figure.** Portal, HR Manager, after M1. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Left menu, click **Organisation**.
You should see: the box "Seats vacant" counts this seat.

**M3. A future last day changes nothing.** Desk, then portal, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Make a second invented person and seat as in setup.
2. Desk: set Status `Left` and Relieving Date **next week**. Save.
3. Portal: **Management > Positions**, open that seat.
You should see: the person is **still** in the seat. This is expected for now: a nightly check
(another piece of work) will empty it after the day.

**M4. A joiner takes the one seat that fits.** Desk, HR User. Needs the empty seat from M1, with no seat reporting to it and no reporting line pointing at it. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. `<site>/app/employee/new`. First Name `Yara Testperson`, Company, Gender, Date of Birth, Date of
   Joining today. Tab **Joining**: **Designation** = the seat's job role, **Branch** = the seat's
   branch, leave Department empty (the seat must have no other twin). Click **Save**.
You should see: "Yara Testperson is now in the seat Zed Store Manager · <branch> from <today>."; on **Positions** the seat
shows Yara and no "open".

**M5. Two fitting seats: nobody is guessed.** Portal and Desk, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. **Positions > + Add a seat** twice more: two empty seats with the same job role and branch.
2. Desk: add `Wim Testperson` with that designation and branch.
3. Portal: **Positions**, click the tile **IN NO SEAT**.
You should see: the tray "In no seat" lists Wim with "Place in seat".

**M6. Two joiners ahead of time.** Desk, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. One empty seat with 1 place, a job role and branch no other seat has.
2. Add `Vera Testperson` with that designation and branch, Date of Joining 20 days from today.
3. Add `Uma Testperson` the same way, 10 days from today.
4. Portal: **Positions**, open the seat.
You should see: Vera is in the seat; Uma is not (no "now in the seat" message after step 3).
It is a Fail if both were put in the seat.

**M7. An ordinary employee sees no Positions page.** Portal, an Employee with no reports. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Sign in at `<site>/hrms-employee`. Look at the left menu.
You should see: no **Positions** item. On **Organisation** the leaver's name appears nowhere.

**M8. Inactive keeps the seat.** Desk, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Set a seated invented person's Status to `Inactive`. Save.
You should see: on **Positions** they are still in the seat.

**M9. A manager's seat waits for HR.** Desk and portal, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Make an empty 1-place seat `Zed Lead` with a job role and branch no other seat has (setup step 2).
2. Desk: `<site>/app/alvoraa-position/new`. **Position Title** `Zed Junior`, pick **Company**,
   **Reports To** = `Zed Lead`. Click **Save**.
3. Desk: `<site>/app/employee/new`, add `Tova Testperson` with that designation and branch. Save.
4. Portal: **Management > Positions**, click the tile **IN NO SEAT**.
You should see: Tova in the tray, and `Zed Lead` still open.
It is a Fail if Tova was put in `Zed Lead`.

**M10. A dotted-line manager's seat waits for HR.** Desk, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Make two empty seats with different job roles: `Zed Guide` and `Zed Learner`.
2. Desk: `<site>/app/alvoraa-reporting-line/new`. First **From** = `Zed Learner`, **To** = `Zed Guide`,
   **Type** `Functional`. Click **Save**.
3. Add `Sela Testperson` with `Zed Guide`'s designation and branch. Add `Rudo Testperson` with
   `Zed Learner`'s.
You should see: Sela is **not** put in a seat. Rudo **is** put in `Zed Learner`.

No screenshots: nothing was opened in a browser.
