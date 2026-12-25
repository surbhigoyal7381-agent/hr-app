---
slice: 208-leaver-empty-seat
ticket: ALV-791
artifact: 04b-test-report
author: hrms-test-automation-engineer
date: 2026-12-26
tier: 1 (deletes records)
tested: branch alv-791-nightly-job, head e7f55e61 (code 2578ef96, base 7a6d84a5). Round 2; round 1 was on c7ea4251
where: my own local stack alv791n-*, site alv791n.localhost, migrated on this head. No dev, no production.
---

# ALV-791: test report for the nightly seat job

## Verdict: **Pass with known defects** (round 2, after the fix round)

QA-791-1, 2 and 3 are **closed**. One new small one, QA-791-4 (P4). No test fails.

**Read before the switch goes on anywhere:** the job also ends a Left person's **cover** seat
(Acting, Interim, Additional Charge). My test shows this. The one-time DTC sheets call such links
"not touched" (review `05b`, M1). The owner should see that list first. I did not read DTC data.

**Older, not from this slice, but serious:** the one expected failure in the run is
`test_slice100_remarks_a_manager_or_a_peer_cannot_read_hrs_rejection_note` (ALV-611, marked
Critical in the test: a manager can read HR's note). It was added in commit `a7b0a5109`, before
this slice.

## Defects

| Id | Level | State | What happens, and how it was checked |
|---|---|---|---|
| QA-791-1 | P3 | **Closed** | `" 1"` is now stored as `1`. Real HTTP POST, and the test with the strip removed fails |
| QA-791-2 | P4 | **Closed** | The number `0` is stored as `0` on both routes. Real HTTP POST, and the test fails on the old line |
| QA-791-3 | P4 | **Closed** | HR Manager gets 403 "Only a System Manager can switch the nightly emptying of leavers' seats on or off. Ask your System Manager to make this change." |
| QA-791-4 | P4 | **Open** | From the shared line in `people_settings.py`. `set_people_setting` with the number `0` or `False` on a text setting (the joiner notice, HR phone, HR email, joiner document types, required joiner documents) now stores the text `"0"`. Before, it stored blank |

**QA-791-4 in detail.** A System Manager would have to send a number or `False` by hand; the portal
sends text (read in `portal.js`). If it happens, the notice or phone reads `0` and no longer counts
as empty (inferred from `joiner_invite.py:200`; not run). Fix: apply the `0` rule only to the four
on/off switches.

**The shared line, checked for all 23 keys** with `0` and `False`, old line against new:

| Keys | Before | Now |
|---|---|---|
| 4 switches: photo in emails, joiner form, document reminder, nightly seats | refused | switched **off** |
| 6 field lists and manager-sees-team; document types for positions | cleared the list | refused, list kept |
| 5 text or list settings in QA-791-4 | blank | the text `0` |
| Numbers of days or years, leaver confirm role | refused | refused |

Nothing gets switched **on**. Nothing changes unless somebody sends a number or `False`.

Known and older: the other on/off switches still save a padded `" 1"` as typed (read in code).

## What I ran

Each module alone: `bench --site alv791n.localhost run-tests --module <module>`, Redis flushed
between modules, on `e7f55e61`. **28 modules, 779 tests, 0 failures, 2 skipped, 1 expected
failure.** This matches the engineer's figures.

| Modules | Tests |
|---|---|
| The two nightly files (19 + 12) | 31 |
| The 11 org-structure files (2 skipped) | 377 |
| The 5 settings files | 191 |
| The 3 ALV-782 files | 27 |
| Others that use the setting door: `alv627_also_on_positions` 8, `joiner_078` 55, `leaver_report_089` 47, `_089_qa` 10, `slice_100_d25` 4, `_d26` 8, `_round2` 21 (1 expected failure) | 153 |

**My two changed tests.** The engineer turned `test_today_*` into tests of the fixed behaviour.
That is honest: each asserts the stored value and what the job then does, and each fails on the old
code.

**Real HTTP** (my site, `bench serve`, signed-in sessions, temporary users removed after):

| Request | Result |
|---|---|
| System Manager GET `set_cover_setting` (`/api/method`, `?cmd=`, `/api/v2`) | 403, value unchanged |
| System Manager GET `set_people_setting` | 403 |
| System Manager POST without the anti-forgery token | 400 `CSRFTokenError` |
| HR Manager POST, either route | 403, new words |
| System Manager POST, either route, `1`, `0`, `" 1"`, `"0"` | 200, stored `1` or `0` |

**Portal saves use POST** (proven by reading, not in a browser): every `set_people_setting` call in
`portal.js` goes through `gpFetch` with arguments, and `gpSend` sends POST whenever there are
arguments. No page calls `set_cover_setting` directly. Desk scripts stored in a tenant's database
were not checked.

**Worker, on the final code:** switch `0`: job ran, seat unchanged, no note. Switch `1`: seat ended,
1 place open, note "Nightly check: seat ended because this person has left."

**Static checks.** OK: `check_app_integrity.py`, the other Python checks in `ci.yml` that I ran
(API paths, design system, nginx, demo passwords, preview flag, tag balance, portal assets,
app version, brand spelling, email overrides, scope traps on Python 3.14) and the four Node
checks. `ruff` 0.6.9: the changed files have the same error count as the base; the new test file is
clean. The repo-wide ruff steps are red but marked non-blocking in CI.
Not run: Semgrep, gitleaks.

**CI.** Both new files sit in `alvoraa_portal/tests`, so no registration is needed. I ran
`ci_test_part.py --list` (site name swapped for mine): both fall in **part 4 of 6**.

## Can the tests fail?

Round 2: 10 more breaks (GET allowed, strip removed, old `0` line, no history row, anybody may
change, old refusal words, old note words). All 10 tests passed intact and failed broken.

One failure along the way was **mine**: my break script left a note on a test seat, and the
engineer's `test_a_link_it_removes_is_noted_on_the_seat...` saw two notes. After that leftover was
cleared, the file passed twice in a row (19 tests). Seats are named by their title, so this test can
also fail after an interrupted run on a used site (P4).

Round 1, on the old head:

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
- A real browser click on a settings page.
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
You should see: a refusal with these words: "Only a System Manager can switch the nightly emptying
of leavers' seats on or off. Ask your System Manager to make this change."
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
"Nightly check: seat ended because this person has left."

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
