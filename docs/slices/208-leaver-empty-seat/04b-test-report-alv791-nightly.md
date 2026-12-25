---
slice: 208-leaver-empty-seat
ticket: ALV-791
artifact: 04b-test-report
author: hrms-test-automation-engineer
date: 2026-12-26
tier: 1 (deletes records)
tested: branch alv-791-nightly-job, code head c7ea4251 (on slice 208 head 7a6d84a5 and origin/dev 410be5ea); tests added in 3f53f722
where: my own local stack alv791n-*, site alv791n.localhost, migrated on this head. No dev, no production.
---

# ALV-791: test report for the nightly seat job

## Verdict: **Pass with known defects** (all local tests pass; 3 small defects, none blocks `dev`)

**Read before the switch goes on anywhere:** the job also ends a Left person's **cover** seat
(Acting, Interim, Additional Charge). My test shows this. The one-time DTC sheets call such links
"not touched" (review `05b`, M1). The owner should see that list first. I did not read DTC data.

## Defects

| Id | Level | What happens | Steps | Test |
|---|---|---|---|---|
| QA-791-1 | P3 | The switch saved as `" 1"` (with a space) reads back as on, but the job does nothing | As System Manager, call `set_people_setting` with value `" 1"`. Then run the job. A Left person keeps the seat | `test_today_a_padded_1_is_saved_and_reads_as_on_but_the_job_stays_off` |
| QA-791-2 | P4 | The switch cannot be set to the **number** 0; it is refused. The text `"0"` works | Call `set_people_setting` with value `0` (no quotes) | `test_today_a_whole_number_0_cannot_switch_it_off` |
| QA-791-3 | P4 | A refused person is told the wrong thing: "Only a System Manager can change who may see the org chart..." | As HR Manager, try to set the switch | Seen in the output of a break run; no test asserts the words |

Owner: the engineer. QA-791-1 and 2 come from older shared code. Until fixed, always send the text
`"1"` or `"0"`. The `test_today_*` tests record what happens now; change them when it is fixed.

## What I ran

Each module alone: `bench --site alv791n.localhost run-tests --module <module>`, Redis flushed
between modules. **622 tests ran, all passed, 2 skipped.**

| Modules | Tests | Result |
|---|---|---|
| `test_leaver_seat_nightly_791` | 15 | OK |
| `test_leaver_seat_nightly_791_qa` (new) | 12 | OK |
| `test_seat_script_alv793_qa` / `test_seat_script_alv793` | 33 / 30 | OK |
| `test_leaver_seat_208` / `test_leaver_seat_208_qa` / `test_hiring_064` | 36 / 36 / 26 | OK |
| `test_cover_policy` / `test_org_structure` / `test_company_scope_194` | 25 / 33 / 8 | OK |
| `test_register_194` / `test_register_fill_194` | 38 / 62 | OK, 2 skipped |
| `test_portal_security_010` | 45 + 5 | OK |
| `test_people_settings_078` / `test_org_access_settings_012f1` | 22 / 6 | OK |
| `test_slice_100_documents` / `test_slice_100_proof` / `test_joiner_079` | 52 + 1 / 18 / 92 | OK |
| ALV-782: `test_employee_cache_782` / `test_employee_save_speed_724` / `test_mark_left_speed_197` | 14 / 6 / 7 | OK |

Both nightly files were run again after the break checks: 15 and 12, OK.

**Static checks.** OK: `check_app_integrity.py`, the other Python checks in `ci.yml` that I ran
(API paths, design system, nginx, demo passwords, preview flag, tag balance, portal assets,
app version, brand spelling, email overrides, scope traps on Python 3.14) and the four Node
checks. `ruff` 0.6.9: the changed files have the same error count as the base; the new test file is
clean. The repo-wide ruff steps are red but marked non-blocking in CI.
Not run: Semgrep, gitleaks.

**CI.** Both new files sit in `alvoraa_portal/tests`, so no registration is needed. I ran
`ci_test_part.py --list` (site name swapped for mine): both fall in **part 4 of 6**.

## Can the tests fail?

One rule broken **in memory** at a time; no file was changed (other reviewers share the worktree).
16 checks: with the code intact all passed; broken, 15 failed for the expected reason.

Seen failing: cover not ended; chart read cached; future link not deleted; status filter and 208's
status guard both removed; approvals not handed back (ended link, and deleted link); job does
nothing; switch read loosely; save strips the value; `0` kept as `0`; anybody may change the switch;
nobody may; job made callable from the browser; and two of the engineer's own (switch not read, any
status selected).

**One did not fail:** removing only the job's `Left` filter leaves my rehire test green, because
slice 208's `free_seats` also protects a link that began after the old last day. The engineer's
`test_a_person_who_is_not_left_is_never_touched` does catch that break.

## Criteria

| Decision or requirement | Proof | Result |
|---|---|---|
| Off by default, per site | `test_it_ships_off_...`, `test_switched_off_nothing_changes`, `test_only_the_text_1_runs_it` | pass |
| Only Left people; Active with a past day never | `test_a_person_who_is_not_left_...`, rehire test | pass |
| Last day today or later writes nothing | `test_a_future_last_day_waits_...` | pass |
| Left with no last day ends as of yesterday | `test_left_with_no_last_day_...` | pass |
| Every seat goes; chart reads it empty | sixty/forty/cover test (chart read before and after) | pass |
| Borrowed approvals go back | the two `TestBorrowedApprovalsGoBack` tests | pass |
| SEC-4 who, when, route | the engineer's two "mark it leaves" tests | pass |
| 791-SEC-1 only System Manager | `TestWhoMaySwitchItOnOrRunIt` (one user with HR Manager and HR User, one plain Employee, a System Manager) | pass |
| Not callable from a browser | same class (HR Manager, Employee, Guest) | pass |
| Logs carry the id only | the engineer's `TestOneBadRecord` | pass |
| The scheduler can run it | scheduler test, plus a real worker run below | pass |

## Measured

- **200 Left and 200 Active people in seats** (my site, rolled back): first run 5.85 s and 3,821
  queries, about 19 a leaver; 200 ended, 200 untouched, 0 errors. Second run 0.01 s, 2 queries.
  Switch off: 1 query. Inferred: the daily queue's usual 300 s limit is far above this.
- **Real worker:** queued the Daily job, ran `bench worker --queue default --burst`: "Job OK", the
  seat ended and read 1 place open. `bench execute` of the dotted path also returned 0.
- **Cache (ALV-782):** the server keeps no cache of seats; the chart read after the job showed the
  seats empty. An already open browser page was not checked.

## Behaviour to know (from reading the code; not defects against the decisions)

- A person who is coming back but is still marked Left: a new seat given to them is removed the next
  night, because it starts after their old last day. Make them Active first.
- A Left person whose only link already has a past end date is not looked at, even if that date is
  later than their last day. Only history views are affected.

## Not checked

- DTC or any tenant's data, scheduler setting, time zone. A real overnight run.
- **Nothing was opened in a browser.** The cases below have not been walked. No screenshots.
- The security review's F1 (a followed link could set the switch); I did not send that request.
- The rest of the portal suite, `alvoraa_goals`, and CI itself.

## Manual test cases (test site only, invented people only)

`<site>` is the test site's address. The switch has **no button on any screen**. The job runs by
itself each night, only if the site's scheduler is on. To run it at once, ask the server operator
for: `bench --site <site name> execute hrms.alvoraa_org_structure.register.free_seats_nightly`
(below: **"run the check"**).

**Set the switch (used in TC-3 and TC-4).** Desk. Open `<site>/app`, press the browser's developer
console key (F12, tab **Console**), paste this and press Enter, with `"1"` for on or `"0"` for off,
keeping the quotes:

`frappe.call({method:"alvoraa_portal.people_settings.set_people_setting", args:{key:"alvoraa_leaver_seat_nightly_on", value:"1"}})`

### TC-1. Set up the people. Desk and ESS portal, HR Manager. Day 1
Screens: Employee (Desk), Positions (portal). Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Desk: `<site>/app/employee/new`. Make four people with First Name `Anil Testperson`,
   `Bina Testperson`, `Chetan Testperson`, `Dev Testperson`; any Company, Gender, Date of Birth
   1 Jan 1990, Date of Joining 1 Jan 2025. Save each. None has anybody reporting to them.
2. Portal: `<site>/hrms-employee`. Left menu, under **Management**, click **Positions**. Click
   **Add a seat**, make `Zed Seat A`, `Zed Seat B`, `Zed Seat C`, `Zed Seat D`, one person each.
3. Open each seat, click **+ Put somebody in it**, choose Anil for A, Bina for B, Chetan for C,
   Dev for D, click **Put them in**.
You should see: each seat shows its person under "Who is in it".

### TC-2. Mark three of them. Desk, HR Manager. Day 1. Needs TC-1
Screen: Employee. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. `<site>/app/employee`, open `Anil Testperson`. **Status** `Left`; tab **Exit**, **Relieving
   Date** today. Click **Save**.
2. Open `Chetan Testperson`. **Status** `Left`; **Relieving Date** one week from today. Save.
3. Open `Dev Testperson`. Leave **Status** `Active`; **Relieving Date** yesterday. Save.
4. Portal: **Positions**, open Seats A, C and D.
You should see: all three people still in their seats.

### TC-3. Switched off, nothing happens. Server, then ESS portal. Day 2 or later. Needs TC-2
Screen: Positions. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Do not set the switch. Run the check.
2. Portal: **Positions**, click `Zed Seat A`.
You should see: Anil still under "Who is in it".
It is a Fail if the seat is empty.

### TC-4. Only a System Manager can switch it on. Desk. Day 2. Needs TC-3
Screen: Desk console. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Signed in as HR Manager (without System Manager), set the switch to `"1"` as above.
You should see: a refusal. Today its words are "Only a System Manager can change who may see the org
chart. Ask your System Manager to make this change." (wrong wording: defect QA-791-3).
2. Sign in as System Manager. Set the switch to `"1"`.
You should see: no error.
It is a Fail if step 1 succeeds.
Why it matters: the switch changes the chart without anyone pressing anything.

### TC-5. The leaver's seat empties. Server, then ESS portal. Day 2. Needs TC-4
Screen: Positions. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Run the check.
2. Portal: **Positions**, reload the page, click `Zed Seat A`.
You should see: "Nobody is in this seat." and the tile **TO FILL** one higher.
3. Click `Zed Seat C`, then `Zed Seat D`.
You should see: Chetan (last day not reached) and Dev (still Active) still there.
4. Click `Zed Seat B`.
You should see: Bina, unchanged.
It is a Fail if Dev or Chetan has gone.

### TC-6. The history says who and how. Desk, System Manager. Needs TC-5
Screen: Alvoraa Position Assignment. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. `<site>/app/alvoraa-position-assignment`. In the **Employee** filter pick Anil's ID. Open the row.
2. Look at **To**, then scroll to the activity list at the bottom.
You should see: **To** = Anil's last day, a change by Administrator, and the note
"ALV-791 nightly job: ended".

### TC-7. A second run changes nothing. Server, then Desk. Needs TC-6
Screen: the same record. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Run the check again. Reload the record from TC-6.
You should see: the same **To** date and still one note.

### TC-8. A leaver's cover ends too. ESS portal and Desk, System Manager. Needs TC-4
Screens: Alvoraa Position Assignment, Positions. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Make `Esha Testperson` as in TC-1. Desk: `<site>/app/alvoraa-position-assignment/new`.
   **Employee** Esha, **Position** `Zed Seat A` (empty since TC-5),
   **Assignment Type** `Acting`, **Weight** 100, **From** 1 Jan of this year, **To** a month from
   today. Save.
2. Desk: mark Esha **Status** `Left`, **Relieving Date** today. Save.
3. Next day, run the check. Portal: **Positions**, click `Zed Seat A`.
You should see: "Nobody is in this seat."
Why it matters: cover is ended by this job, although the one-time sheets leave cover alone.

### TC-9. Switch off again and tidy up. Desk, System Manager. Last
Screen: Desk console. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked
1. Set the switch to `"0"` (with quotes).
You should see: no error.
2. Remove the test people and seats.

Not written as manual cases because they need a set-up only a developer can make, and are covered by
automated tests: a Left person with a seat that has not started (removed, copy in Deleted
Documents), borrowed leave approvals handed back, and one bad record not stopping the rest.
