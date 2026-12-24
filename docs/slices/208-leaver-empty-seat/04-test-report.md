---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 04-test-report
author: hrms-test-automation-engineer
date: 2026-12-24
tested: 95a2fdc0 (branch slice/alv-793-leaver-empty-seat), product code not changed
risk tier: 1
---

# 208 - independent test report

## Verdict: **Fail** (for the DTC script and the joiner rule). The leaver part passes.

Ending a leaver's seat does what was approved, on every screen I could call. Four defects
remain: one in seating joiners, three in the one-time DTC script.

## 1. Defects

| Id | Level | What happens | Test (fails today) |
|---|---|---|---|
| D1 | **P1** | Two joiners entered ahead of time can both be put in a one-place seat | `test_two_joiners_entered_ahead_never_overfill_a_one_place_seat` |
| D2 | **P2** | A script run that stops half way, with no leaver link ended, cannot be undone | `test_stopped_while_seating_with_no_leaver_can_be_undone`, `test_stopped_while_making_positions_with_no_leaver_can_be_undone` |
| D3 | **P2** | A second apply from the same folder overwrites the first run's undo file | `test_a_later_run_in_the_same_folder_keeps_the_first_runs_undo_file` |
| D4 | **P3** | A sheet that already exists with loose permissions stays readable by others | `test_the_files_are_private_even_when_the_folder_already_had_them` |

**D1.** Cause: `_place_by_designation` (`hiring.py`) counts who is in the seat on the joining day
only (and today). Somebody who starts later is not counted.
Steps: one seat "Store Manager, Ambala", 1 place, empty. Enter employee A, joining in 20 days.
Enter employee B, joining in 10 days. Both are put in the seat. From day 20 it has 2 people in
1 place; no error and no message says so. The same happens when HR has placed somebody in
advance with "Put them in" and a later-entered joiner starts earlier (inference from the same
code; the test covers the two-joiner case).

**D2.** Cause: `undo_run` refuses unless it finds a seated link of the run, or a history row on
an ended link. Seat counts and new positions are committed before seating starts and leave
neither. Steps: a company with no leaver to free; dry run; apply; make the first seat insert
(or first position insert) fail; run `--undo`. It answers "Refused: nothing from run ... is on
this site". The seat counts and positions stay changed. On DTC's first run the 23 ended links
are committed first, so the check passes there; it bites a later run, or Grace.

**D3.** Cause: `undo.json` has a fixed name. Steps: dry run, apply, dry run again (the "needs a
look" sheet tells the operator to run it again later), apply again. `undo.json` now holds the
second run; the first run can no longer be undone by the script.

**D4.** Cause: `umask` only affects new files. Steps: put a file `4-people-to-seat.csv` with mode
0644 in the out folder; dry run; it is still 0644. An existing folder also keeps its mode.

## 2. For the owner to decide (behaviour recorded, not counted as defects)

1. **Not only HR and admins see the empty seat.** A manager (anybody within reach on the
   Organisation chart or "my view") is sent the "Vacant" tag and the open count. This rule is
   older than this slice, but every leaver now reaches it. The `vacancy` figure in
   `get_children`, the Positions page and the headline figures stay HR only.
2. **A manager's seat is filled by itself** when it is the only fit. Same for a seat with a
   dotted line.
3. A joiner **with** a department is not put in a seat that has **no** department; they wait in
   the tray.
4. The person being **covered** leaves: the cover link and the handed-over approvals carry on.

## 3. Known limits, confirmed by test

- A last day of today or later writes nothing, and an ordinary save after that day does not free
  the seat. Only a call to `free_seats` does (ALV-791, not built). **Do not ship to DTC without it.**
- A direct database write (`db.set_value`, as Employee Transfer does) does not free the seat.
- From a screen, "Left with no last day" cannot happen: ERPNext refuses the save. That rule only
  serves direct calls.
- `free_seats` for a rehired person with an old `relieving_date`: the newer seat is spared. An
  older link still open from before that date would be ended (documented in the code; a caller's
  duty).

## 4. What ran

Site `qa208.localhost`, made fresh in my own stack (`a793-db` MariaDB 10.11.20, `a793-app`,
image `alvoraa-app:dev-52f54cf`) with erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, the
`ci.yml` list and order, `throttle_user_limit` 1000. One difference from CI: I ran module by
module with `bench run-tests --module`, and cleared my own Redis queue between modules (no
worker runs in this stack, and the queue filled up once: "Too many queued background jobs").

New files (CI runs them, being in `alvoraa_portal`):

| File | Tests | Result |
|---|---|---|
| `alvoraa_portal/tests/test_leaver_seat_208_qa.py` | 30 | 29 pass, 1 fails (D1) |
| `alvoraa_portal/tests/test_seat_script_alv793_qa.py` | 10 | 6 pass, 4 fail (D2 x2, D3, D4) |

**CI will be red if these are pushed before D1 to D4 are fixed.** The five tests under
`hrms/alvoraa_org_structure/tests` are not run by CI (`ci.yml` runs hrms only by doctype); none
of my tests is there.

**Engineer's and neighbour suites on 95a2fdc0: 891 tests, 0 failures, 5 skipped.**

| Module (tests) | Module (tests) |
|---|---|
| test_leaver_seat_208 (32) | test_seat_script_alv793 (13, see note) |
| test_cover_policy (25) | test_company_scope_194 (8) |
| test_metrics (24) | test_org_structure (33) |
| test_reach (13) | test_register_194 (38) |
| test_register_fill_194 (62, 2 skipped) | test_unseated_071 (12) |
| test_positions_064 (17) | test_joiner_joined_189 (70) |
| test_leaver_report_089 (47) | test_absent_197_call (26) |
| test_org_figures_012 (18) | test_alv627_also_on_positions (8) |
| test_portal_security_010 (45 + 5, goals installed) | test_hiring_064 (26) |
| test_replacement_plan_065 (74) | test_reports_to_072 (11) |
| test_company_scope_078 (9) | test_joiner_to_employee_082 (33) |
| test_leavers_alv520 (8) | test_manager_scope (17) |
| test_absent_197_note (5) | test_joiner_handover_182 (70) |
| test_payroll_reprocess (12) | test_nav_consolidation_060 (20) |
| test_brand_spelling_149 (19, 3 skipped) | test_payroll_flags (16) |
| test_overtime_dated_eligibility_alv516 (26 + 10) | test_green_eligibility (7 + 10) |
| test_people_settings_078 (22) | |

Note: on its first run `test_seat_script_alv793` had 7 errors. That was my mess, not the slice:
rows left on the site by my own tests and a break run that died. After deleting them, 13 of 13
passed. It does show that this file runs the script over the whole site company, so leftovers
from any other module can turn it red.

**Other tests that save a Left employee or create one with a designation were not all run.**
A word search finds well over 100 such files across the three apps. I ran the ones above (those
that use positions, plus the joiner and leaver ones). Not run, among others: `alvoraa_goals`
(whole app), the hrms doctype tests (including `test_employee_transfer`), and the other
`alvoraa_portal` files that only mark somebody Left. The hook returns at once unless the status
is Left, and does nothing for a person with no seat (inference from the code). CI runs the whole
portal and goals apps.

## 5. Traceability

| Item | Tests | Result |
|---|---|---|
| Decision 1: Left frees all seats | `..desk_form_empties_the_seat_on_every_screen`, `..data_import_update_row..`, `..left_again..`, `..inactive_then_left..`; slice-197 press: engineer's and `test_absent_197_call` neighbours only, no new test | pass |
| Decision 1: history kept, past dates | `..day_before_the_last_day_still_shows_them..` | pass |
| Decision 2: future / today writes nothing | `..next_week_leaves_no_trace..`, `..today_leaves_no_trace..` (link, Version, Comment, Error Log, Deleted Document, logger) | pass |
| Decision 2: `free_seats` contract | `..direct_database_write..`, `..until_something_calls_free_seats`, `..rehired_person..`; engineer's `test_a_second_run_changes_nothing` | pass |
| Decision 3: one fitting seat only | company, department (x2), two seats, inactive, Data Import, HR User with no right | pass |
| Decision 3: never over capacity | `..two_joiners_entered_ahead..` | **fail (D1)** |
| Decision 4: who sees it | `..ordinary_employee_gets_no_vacancy..`, `..manager_who_is_not_hr_does_see..` | see section 2 |
| Decision 5: script | dry run sends no write; refused on new data; second apply; undo every field; half-way x3; files x2; full-size rehearsal | **D2, D3, D4** |
| Cover and approvals | three tests in `TestCoverAndApprovals` | pass |
| Replacement can be seated | `..replacement_is_refused_while_the_leaver_sits..` | pass |
| SEC-1 not callable | `..none_of_the_seat_functions_can_be_called_from_a_browser` (`/api/method` handler and `run_doc_method`; no live HTTP request) | pass |
| SEC-2 joiner rule | company test; engineer's asserts on approvals | pass |
| SEC-3 bypass ceiling | `test_portal_security_010` | pass |
| PRIV-1 | the two "no trace" tests | pass |
| PRIV-2 logs carry ids only | engineer's `test_a_fault_in_the_hook..` | pass |
| PRIV-3 files private | `..every_new_file_including_undo_is_private` pass; `..folder_already_had_them` | **fail (D4)** |
| SEC-4 who changed it | engineer's version-row and run-id tests | pass |

## 6. Break tests

Each new test was seen failing once, by name, with a break made in memory only (no file was
edited). Controls, not proof: `test_desk_refuses_left_with_no_last_day` (ERPNext's rule),
`test_today_a_manager_who_is_not_hr..`, `test_today_a_manager_seat..`, `..dotted_line..`,
`..person_being_covered..` (they record present behaviour).

| Test | Break | Seen |
|---|---|---|
| desk_form_empties..., replacement_is_refused..., data_import_update..., inactive_then_left | the leaver hook does nothing | failed |
| day_before_the_last_day | link ended 40 days early | failed |
| ordinary_employee_gets_no_vacancy | everybody may open Positions | failed |
| manager_who_is_not_hr | no flags | failed |
| data_import_insert_already_left | `free_seats` raises | failed |
| direct_database_write | `free_seats` does nothing | failed |
| desk_refuses_left_with_no_last_day | ERPNext check off | failed |
| next_week_leaves_no_trace / today_leaves_no_trace | future date / today written | failed |
| until_something_calls_free_seats | hook runs on every save | failed |
| left_again | ended links ended again | failed |
| rehired_person | delete for anybody | failed |
| none_of_the_seat_functions | `free_seats` whitelisted | failed |
| covering_person_leaves | no hand-back | failed |
| cover_that_began_after | raw delete, no `on_trash` | failed |
| person_being_covered | the cover is ended too | failed |
| hr_user_with_no_right | insert without the bypass | failed |
| data_import_row_for_a_joiner, manager_seat, dotted_line | joiner rule off | failed |
| seat_of_another_company | company not filtered | failed |
| no_department_and_two_seats | first of several taken | failed |
| joiner_with_a_department | department ignored | failed |
| inactive_new_record | status not checked | failed |
| ordinary_save_costs_no_extra_query | hook runs on every save | failed |
| marking_left_clears_no_more_cache | `free_seats` clears the site cache | failed |
| dry_run_sends_no_write | a write added to the dry run | failed |
| apply_refused_after_new_person, second_apply | plan fingerprint ignored | failed |
| undo_puts_every_field_back, stopped_after_a_leaver | end dates not restored | failed |
| every_new_file_is_private | no private umask | failed |
| D1, D2 (x2), D3, D4 tests | fail on the real code; pass with a trial fix applied in memory | seen both ways |

The trial fixes only show the tests can pass. They are not proposed code.

## 7. Measured

Fresh site, one run to warm up, then the middle of five. Queries are counted `db.sql` calls.
"Before" is this code with the two new hooks switched off. The Mac was busy with other
sessions, so read the milliseconds as rough.

| Action | Queries before / after | ms before / after | Site cache clears |
|---|---|---|---|
| Employee save, status unchanged | 19 / 19 | 43 / 61 (same query count; noise) | 0 / 0 |
| Mark Left, 1 seat | 26 / 37 | 55 / 83 | 0 / 0 |
| Mark Left, 3 seats | 26 / 49 | 55 / 103 | 0 / 0 |
| New joiner, company has no seats | 23 / 24 | 43 / 51 | 0 / 0 |
| New joiner, one seat fits | 20 / 35 | 43 / 74 | 0 / 0 |
| New joiner, no seat fits | 22 / 24 | 49 / 55 | 0 / 0 |

About 6 queries per extra seat. No cache is cleared (ALV-724).

**Script at DTC size** (invented people in the shape of the 24 Dec extract: 659 employee rows,
92 positions, 376 links): dry run 0.1 s, 29 queries, 0 writes; apply 6.8 s, 2278 queries; undo
6.7 s. It freed 23 and deleted 3 links, made 29 positions, seated 151, raised 19 seat counts by
91 places; 499 of 499 Active people seated, none over capacity, no existing position changed
except its seat count, second dry run found nothing, undo left no missing, extra or changed
field. Files 0600, folder 0700. The rows were loaded straight into the database (not through
the screens), because the real register already holds states the screens would refuse.

## 8. Not automated, not run

- **No browser check.** Every screen was tested through the endpoint it calls; nothing was
  looked at. The wall-chart print was not run.
- Slice-197 "Mark left" got no new test of its own for a seat (it saves the Employee, so the hook
  runs: inference; `test_absent_197_call` covers the press without seats).
- No live HTTP or REST request; the handler was called in-process.
- Data Import was driven through the importer's insert and update step, not a file upload.
- Grace, and whether its site has the org-structure feature: not checked.
- A name starting with "=" would be read as a formula when a sheet is opened in Excel
  (inference from the code; not tested).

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

**M4. A joiner takes the one seat that fits.** Desk, HR User. Needs the empty seat from M1. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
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

**M6. Two joiners ahead of time (defect D1 until fixed).** Desk, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. One empty seat with 1 place, a job role and branch no other seat has.
2. Add `Vera Testperson` with that designation and branch, Date of Joining 20 days from today.
3. Add `Uma Testperson` the same way, 10 days from today.
4. Portal: **Positions**, open the seat.
It is a Fail if both were put in the seat (the message after step 3 says "Uma Testperson is now in the seat ...").

**M7. An ordinary employee sees no Positions page.** Portal, an Employee with no reports. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Sign in at `<site>/hrms-employee`. Look at the left menu.
You should see: no **Positions** item. On **Organisation** the leaver's name appears nowhere.

**M8. Inactive keeps the seat.** Desk, HR Manager. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Set a seated invented person's Status to `Inactive`. Save.
You should see: on **Positions** they are still in the seat.

No screenshots: nothing was opened in a browser.
