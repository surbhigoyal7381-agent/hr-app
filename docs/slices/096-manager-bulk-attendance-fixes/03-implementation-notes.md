# Slice 096 - manager bulk attendance fixes: implementation notes

Built on the LOCAL instance only. Nothing was pushed, deployed, migrated or copied into a shared bench.

- Worktree: `/Users/mac/hr-app/.claude/worktrees/096-manager-bulk-attendance-fixes`
- Branch: `slice/096-manager-bulk-attendance-fixes`, rebased on `origin/dev` (tip `2e7169c3`, ALV-574).
- Commits (after the rebase): `a1f2e39c` prototype v8 and design notes, `84e72f2b` server side,
  `9f73cbce` screens, private query and tests. The slice docs are `f63f5319`. This notes file is its own commit.
- Test stack: my own containers `alv096-bench`, `alv096-db`, `alv096-redis` (the shared `hrlocal-bench` mounts stale main, so it was not used).
  Frappe v16.35.0 inside the container.

## Approvals this build rests on

- Strategy gate, Surbhi, 4 Dec 2026: Q13 = B (a To Do per HR user in scope, no new field, no permission change),
  Q3 (a Declined draft still blocks, with a plain sentence naming the day), AC-121 (count only, nothing blocks payroll),
  Q4 (three new sentences drafted, listed below), Q7 (Work From Home may go over Present), Q8 ("One of N" counts rows sent).
  Q9 (measure on a dev copy) was NOT approved, so I did not touch dev.
- Prototype v8: the coordinator relayed Surbhi's words "v8 agreed, go ahead" on 4 Dec 2026.
  **I did not see her words myself. This is a relay, and I label it as one.** The HR-side screens match `prototype-v8.html`.
- Link wording: "Anything not right? Tell your HR." It is a link, not a button. There is no "and reply here" (decision D-A).

## What I built, file by file

Ladder rung: 4 (a small amount of new code). Rungs 1 to 3 do not fit: Frappe has no "fix several people" and no private question to HR.
Rung 5 (a new DocType or field) was rejected: the request is an Attendance Request, the question is a To Do. No patch, no setting, no index, no migration.

| File | What changed | Why this rung |
|---|---|---|
| `held_day.py` | `RANGE_REASONS` (the six reasons that put a day right). The monthly-limit sentence for a manager filing for someone else. | One list, used by the range rules and by D-2. |
| `attendance_correction.py` | `_range_rules`: last day not in the future, 7 days at most, only the six reasons and no half day, no final salary slip, no Held day, no overlap with any request below Cancelled (separate sentences for Declined, Withdrawn, Approved, waiting). The batch line is stored as data and removed for the employee (`_without_batch_line`). `my_requests` shows `filed_for_me`; `to_review` shows `query_in_todo` to HR only. | Extends the existing `raise_for_report`. The same rules run for the single-day form's new Last day box and for each row of the several-people send. |
| `held_team.py` | `bulk_days` (the list, a GET, never cached) and `send_bulk` (POST, logged in, rate limited 10 sends an hour, 50 people at most, five keys a row). One row at a time: commit, savepoint, lock on the person's first Absent day, plain duplicate read. A stranger row is refused and logged. One Error Log entry only on a fault. | Same shape as the existing `send_held`, so a reviewer already knows it. |
| `punch_fix.py` | D-2: a manager's plain status fix is not marked for the employee's Confirm. `day_sheet` shows the request on every day it covers (even a day with no record). `status_cards`, `ask_hr` (one private question, once per request) and the HR count `manager_waiting` on the before-payroll card. | The query is a To Do per HR user, as approved (Q13 = B). |
| `public/js/ess/portal.js` | New `bk*` block (the several-people view and the employee's link), small edits to the month form, the Whole team form, the request card, the review queue and the before-payroll card. | Reuses `gpFetch`, `hdlBarHost`, `pfx-scrim`, `pfx-sheet`. No new screen shell. |
| `public/css/ess/panels.css` | `bk-*` classes. No fixed-position element (the tray check reports 35 found, 35 listed, 0 problems). | |
| `tests/test_bulk_fix_096.py` | 37 tests (below). | |
| `tests/portal_bulk_fix_096_test.js`, `scripts/run_dom_tests.js` | 50 browser-side checks, registered, and `EXPECTED_BROWSER_TESTS` raised to 36. | The runner fails if a test file is not registered. |

Not touched: any DocType, field, patch, hook, setting, permission row, or `apps/frappe`, `apps/erpnext`, `apps/hrms`.

## How the private question works (Q13 = B), and why it is built this way

- The employee's words live only in a To Do description. The description starts with the request name and a space. The To Do has NO
  `reference_type` or `reference_name`, because that would write a timeline comment the filing manager can read.
  (I found this by testing: with a reference set, my own test failed with the marker in the request's assignment log.)
- "Has HR been asked" is found by looking for that To Do, not by a field on the request.
- The bell says "{name} sent HR a query about a request filed by {manager}." It has no words and sends no email.
- Who gets it: enabled HR Manager and HR User logins for whom `access.employee_in_scope` is true, minus the filer and the employee.
- The filing manager reads none of it (proven by `TestQ13QueryIsPrivate`, through the form load, REST and the timeline).
- The question changes nothing: no request field, no attendance row (proven by `TestAskHr`).
- **Weaker audit trail than a field would give** (no dispute fields, as B means). Accepted by Surbhi. Temporary debt: a field would fix it.

## Acceptance and requirement coverage

| Item | How it is met | Proof |
|---|---|---|
| SEC-1 scope on the server, per row | `send_bulk` checks every row against the caller's direct reports, refuses and logs a stranger, names nobody | `test_only_direct_reports_are_filed_and_a_refusal_names_nobody`, `test_only_a_direct_report_of_the_caller_can_be_filed_for` |
| SEC-2, SEC-3 range and row shape | `_range_rules`; five keys a row, extra keys change nothing | `TestRangeRules`, `test_extra_keys_on_a_row_change_nothing`, `test_the_edges_of_the_rows_argument` |
| SEC-4 no paid day, no Held day | final-slip and Held reads in `_range_rules` | `test_a_day_on_a_final_salary_slip_refuses_the_run...`, `test_a_held_day_inside_the_run_is_refused_in_words` |
| SEC-5 approval never lowers a day | only the six reasons are allowed for a run | `test_a_run_of_days_takes_only_the_six_reasons_and_no_half_day` |
| SEC-6 POST only, rate limited, never cached | `send_bulk` is `_limited(..., 10, 3600)`; `bulk_days` is a plain GET | `test_the_limits_are_pinned` (the pin only; see gaps) |
| SEC-7 a replay files nothing new | lock plus duplicate read | `test_the_same_person_twice_and_a_second_send_make_one_request`, `test_sending_the_same_person_twice_files_one_request` |
| SEC-8 D-2 narrow | one condition in `_own_the_confirm_fields` | `TestNoConfirmForAManagersStatusFix` (3 tests), break-tested |
| SEC-9 rebuildable later | the request keeps filer, words, days and the batch line | `test_each_person_gets_one_request_with_the_stamp_and_one_of_n` |
| PRIV-1, PRIV-2 | one reason code and one sentence a person; the words go nowhere new | `test_the_reason_goes_nowhere_new` |
| PRIV-3 who sees the batch | the "One of N" line is cut for the employee, kept for HR | `test_the_batch_line_never_reaches_the_employee_but_hr_still_has_it`, break-tested |
| PRIV-4 employee sees it on every covered day | `day_sheet` spanning read, `filed_for_me` card | `test_every_covered_day_shows_the_request_even_a_day_with_no_record` |
| PRIV-5 monthly notice | not built; waits for counsel (as the spec says) | none |
| AC-121 HR count | `manager_waiting` on the before-payroll card, current month, nothing blocks payroll | `TestHrCount` |
| Q13 manager reads none of the query | see above | `TestQ13QueryIsPrivate`, break-tested |
| Q3 a Declined draft still blocks | sentence names the day | `test_an_overlap_is_a_plain_sentence_naming_the_first_day_and_a_declined_one_still_blocks` |
| OPS-15 limit 10 an hour, 50 people | in code | pinned |
| OPS-20 one Error Log entry on a fault, fixed title | `FAULT_TITLE` | `test_a_stalled_row_stops_the_loop_keeps_the_earlier_ones_and_logs_one_fault` |
| OPS-22, OPS-23, OPS-24 no migration, no index, no image change | none added | `git diff` shows only the 9 files above |
| OPS-29 DOM test registration | registered, count 36 | DOM runner |

I did not list every AC one by one: the spec has 285 mentions of AC. The ones above are the ones the strategy gate and the
requirements named. See "Known gaps" for the ones with no dedicated test.

## The seven non-functional dimensions, against the code as written

| Dimension | Before / after | Evidence |
|---|---|---|
| Performance | **degrades, in the send** | A send costs about 160 database calls a person (measured, below). The read is cheap: 4 queries for 50 rows. |
| Security | improves | Scope is checked per row on the server; the private query has its own break-tested test; the `ignore_permissions` ceiling test (`test_portal_security_010`) was run unchanged. |
| Reliability | neutral | Per-row commit and savepoint: a stalled row stops the loop and the earlier rows stay (tested). A replay files nothing new. |
| Scalability | neutral | 50 people is the cap, 10 sends an hour, so at most 500 requests an hour. No queue. One web request holds one worker for about 10 s at the cap. |
| Maintainability | neutral | New code sits beside `send_held` and reuses its pattern. One new JS block with its own prefix (`bk`). |
| Data integrity | improves | Range rules refuse overlaps, paid days and Held days before anything is filed. |
| Compliance / privacy | improves | The employee's words are readable only by HR in scope; the manager reads none; the batch line is hidden from the employee. |

## Measured numbers (local stack, throw-away test, not committed)

The test makes 61 staff, then sends 1, 10 and 50 people over 7 days. "Queries" counts calls to `frappe.db.sql`.

| People sent | Queries | Seconds |
|---|---|---|
| 1 | 574 (first send; warms caches) | 2.56 |
| 10 | 1,592 (about 159 a person) | 1.95 |
| 50 | 7,952 (about 159 a person) | 9.78 |
| Read the list for 50 people | 4 | 0.017 |

**The DevOps budget in OPS-17 (50 people in under 300 queries and under 2 s) is missed, by a lot.** OPS-27 had said the 5-a-row estimate was
wrong and 2 to 6 s was more honest. The real figure is about 10 s on my laptop stack, which is worse than that. It still fits inside the
120 s gunicorn and nginx limits (read from git; live nginx not checked) and holds one web worker. OPS-17's own remedy is to lower the cap (configuration).
**Surbhi decides:** keep 50 and accept about 10 s, or lower the cap. This is a local stack, not a dev copy (Q9 was not approved), so the
real dev figure is not known.

## Tests run

- `test_bulk_fix_096`, run 1: 36 tests, 7 failed (5 errors, 2 failures). Causes, all test mistakes, none in the code:
  1. The test employees had no Employee role. `add_roles("Employee")` does not stick in this site; linking the login when the Employee is
     created does. Fixed in the test helper.
  2. The "eleventh send is refused" test cannot work in-process: Frappe's rate limit needs a real HTTP request. 086 has the same limit.
     I kept the pin and removed the refusal check.
  3. The Error Log test counted entries left by other tests. It now filters to its own manager.
  4. The "manager who is also HR" test made a report after the boss held an HR role, when saving no longer grants him a permission row. Reordered.
- `test_bulk_fix_096`, run 2 (after fixes 1 to 3): 37 tests, 1 error (fix 4). Then fix 4 and that test alone: OK.
  Full file, final: see "Final run" below.
- Break-tests (committed first, broken, watched fail, restored with `git checkout --`):
  - Q13: with `reference_type` set on the To Do, `TestQ13QueryIsPrivate` failed (marker found in the request's assignment log).
  - D-2: dropping the half-day term made `test_the_plain_status_fix_is_not_marked_and_the_others_are` fail (`0 != 1`).
  - SEC-1: skipping the stranger check made `test_only_direct_reports_are_filed_and_a_refusal_names_nobody` fail (`2 != 1`).
  - Batch line: skipping the cut made `test_the_batch_line_never_reaches_the_employee_but_hr_still_has_it` fail.
  - DOM test: removing `to_date: last` from `trSubmit` made 2 of the 50 checks fail.
- DOM runner: 35 tests, 0 failed before my test; with mine, 36 registered. The "SyntaxError: Unexpected token '{'" lines are old noise (jinja in the page).
- `scripts/check_app_integrity.py`: OK, 1090 checks. `check_api_paths.py`: OK. `check_portal_trays.js` static check: 35 found, 35 listed, 0 problems.

## Neighbour modules (one at a time, on my own stack, with the code as built)

| Module | Result |
|---|---|
| `test_held_team_086` | **First run: 1 failure, caused by my code.** `test_this_module_never_ignores_permissions` forbids the text `frappe.flags` in `held_team.py`. I had set my strict-rules flag there. Fixed: the flag is now set by a small context manager `bulk_row()` in `attendance_correction.py`. Re-run: 33 tests OK. |
| `test_punch_fix_087` | 134 tests OK |
| `test_punch_fix_simplify` | 40 tests OK |
| `test_confirm_switch_alv430` | 13 tests OK |
| `test_portal_security_010` | 45 tests, 13 errors, **none from my code**: all 13 are `ModuleNotFoundError` for the `Individual Goal` and `KPI` DocTypes, because my own site does not have the goals app installed. The second batch (5 tests) is OK. Not re-run elsewhere, so this module is **not proven** by me. |
| `test_attendance_correction` | 148 tests OK (1 skipped); second batch 19 tests OK |
| `test_held_day_085` | 45 tests, 6 failures, **none from my code**: all 6 say `the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py`. My container has no `scripts/` folder. Not proven by me. |
| `test_register_notice_088` | 82 tests OK |
| `test_decided_as_045` | 20 tests OK |
| `test_punch_fix_release2_alv490` | 8 tests OK |
| `test_bulk_fix_096` (mine) | Last full run before two small test fixes: 37 tests, 2 failures, both in my tests and both caused by leftover rows from the other modules (a site-wide count, and a loose name match). Fixed, each passes alone. Final full run: see "Final run" below. |

I did not run the whole suite, as told. The two modules I could not prove (`test_portal_security_010` and `test_held_day_085`) need a bench that has
the goals app and the repo `scripts/` folder. CI has both.

DOM runner (after the rebase on `origin/dev`): 36 run, 0 not run, 0 failed.

### Final run

`test_bulk_fix_096`, whole file, one run, with the final code (`210898f6`): **37 tests, OK** (673 s).
This run came after the other modules had left rows in the site, so it also shows the two tests no longer depend on a clean site.


## What came in from `origin/dev` while I worked

My first fetch showed nothing new. The second fetch (before my first code commit) brought 7 commits, all ALV-573 (flag drift) and ALV-574 (loans docs):
`d76f8b8b`, `863323ed`... up to `2e7169c3`. Files: `data_review.py`, `flag_drift.py`, two ALV-573 test files, the data-review item JSON,
13 lines in `portal.js` (the data-review card, `drCard`, a different place from my `bk*` block), and docs.
None of it touches `attendance_correction.py`, `punch_fix.py`, `held_team.py` or `held_day.py`. The rebase was clean.
I did not re-run the heavy ALV-573 tests; they are theirs. I re-ran the integrity check after the rebase: OK.

## The new sentences Surbhi asked me to draft (Q4)

These are in English only. Please read and change any you do not like.

1. Manager at the monthly limit: "{Name} has used the {n} requests a month the organisation allows, so this one cannot be sent. Ask HR to file it."
2. Paid day: "{day} is already on a final salary slip. Ask HR to correct it."
3. Held day: "{day} is held. A held day needs a time, not a reason. Send it from the Held view, ..." (the end of the sentence is in `_range_rules`).
4. Overlap, Declined: "HR already declined a request for {day}. Ask HR to file it."
5. Overlap, Withdrawn: "A request for {day} was withdrawn. Ask HR to file it."
6. Overlap, Approved: "HR already approved a request for {day}. One request cannot cover it. ..."
7. Overlap, waiting: "{Name} already has a request waiting with HR for {day}. One request cannot cover it. ..."
8. Too long or in the future: "{n} days at most in one request. The last day you can pick is {date}." and "You cannot raise a correction for a day that has not happened yet."
9. Employee link, once asked: "You have already sent HR a message about this request."
10. HR's request card: "{name} sent HR a query about this request. Read it in your To Do." (no words)
11. HR's bell: "{name} sent HR a query about a request filed by {manager}."

## Known gaps and shortcuts

| Gap | Label |
|---|---|
| Hindi entries for the new strings are not added (AC-107). A machine draft needs a native reader. Hindi does nothing today anyway (ALV-462). | intentional trade-off |
| The month page does not draw "Covers N days. 4 Absent, 1 weekly off". It shows "Covers N days". | acceptable simplification |
| The list shows a person who has only a Declined draft as "can fix", and filing then refuses with the Q3 sentence. | acceptable simplification |
| Weaker audit trail for the query (no dispute fields) | temporary debt; a field would remove it |
| AC-105 (cancel effect) and AC-19 (holiday and leave behaviour) have no dedicated test | temporary debt |
| The salary-slip-from-Attendance assumption (AC-84) is not confirmed | not checked |
| The rate-limit refusal itself is not exercised in a test (needs real HTTP); only the pin is | intentional trade-off (same as 086) |
| Q9 not done: the 50-person timing is from my local stack, not a dev copy | not checked; needs Surbhi's word |
| `portal.js` grew by 25,542 bytes raw (the budget said about 25 KB) and 7,652 gzipped (under 8 KB) | acceptable simplification |
| No phone-browser measurement was done | not checked |
| The 087 "Not right" leak is untouched, as decided | out of scope; **still open** |
| OPS-19 (does the stock insert send a bell or email to anyone?) | proven for the HR user in my test (no bell); email not checked on a real mail setup |

## Subtract pass

I removed: the rate-limit refusal assertion (cannot run in-process), a "manager cannot file for himself" expectation (self-filing is
allowed on the single-day path), and the throw-away measurement test (not committed). Nothing in the shipped code was found to delete
without losing a requirement.

## Blockers and decisions for Surbhi

1. The 50-person send costs about 10 s and about 8,000 database calls on my stack. Keep the cap of 50, or lower it? (OPS-17, OPS-27)
2. Read the 11 new sentences above.
3. Q9: say if I may time it on a copy of dev.
4. Hindi for the new strings: who reads it?

## Fix round 1 (after the test engineer's verdict: Fail, `04-test-report.md`)

Worktree and branch as above. Commits: `c3d65bf5` (AC-19 and AC-48), `40d33386` (the "already waiting" sentence and two hollow
assertions), `eee1caed` (the order of the 50), `625cf23b` (fewer reads per filing). Local only.

| Item | What was wrong | What I did | Proof |
|---|---|---|---|
| D1, AC-19 last clause | A range where every day is a day off or leave was refused with Frappe's table. | `overrides/attendance_request.py`: for a run of two or more days, when every day is a Holiday or On Leave skip, the refusal is "Every day from 12 to 16 Nov is a day off or leave, so there is nothing to fix." It uses stock's own `get_attendance_warnings`, the same source the approval path reads, so filing and approval agree. One day keeps stock's table. | Red first: the test engineer's test failed with the stock table. Now green. |
| D2, AC-48 | `bkSend` had no ten-second timer. | `portal.js`: `bkSend` passes `{lostAnswerHandled: true}`. 086's call (`send_held`, `portal.js` ~18097) is **not changed**. **Follow-up for 086**: it has the same gap. | Red first (last DOM check). I also changed that last check: it looked for the "did not get an answer" line, but the page replaces it with "Checked with the office..." as soon as the re-read answers, so it could never be seen. It now checks that the re-read happened, the result line shows, and the send went once. I took the fix out again and the check failed. |
| D4a | A person whose first row was refused was told "Already waiting with HR" on a second row. Real (proven by a new test, red first: `[False, False] != [False, True]`). | `held_team.py`: a person is marked "sent" only after a row is filed. | `test_a_second_row_for_a_person_whose_first_row_was_refused_is_judged_on_its_own` |
| D4b | The first 50 went in tick order, not list order. The spec (AC-39) says list order. Real. | `portal.js`: each tick records where the person sits on the list (page start plus position); the send sorts by that. | New DOM check "ticked E2 then E1, sent in the order shown"; failed when I removed the sort. |
| Hollow assertions | `held_count` was compared with a constant (`... if False else 1`); the "already has" `assertIn` could not fail. | Both now compare against real values (the Held view's own total; the real sentence). | Broke the code behind each (`held_count += 2`; the sentence text): each test failed. Restored. |

### D3: where the queries go, and the new number (Q9 still not approved: my own stack)

Counted with a wrapper on `frappe.db.sql`, 10 people over 7 days, before my change (1,441 calls, about 144 a person):

| Source (nearest app code) | Calls |
|---|---|
| Stock hrms `get_attendance_doc` (looks up the day's Attendance row, per day, per pass) | 400 |
| Stock hrms `get_assigned_holiday_list` and `get_holiday_list_for_employee` (per day, per pass) | 300 |
| Stock hrms `has_leave_record` | 113 |
| `raise_for_report` (everything inside the filing that is not listed above) | 134 |
| `send_bulk` itself | 72 |
| `_range_rules` | 45 |
| `_reports_to`, `_employee_for`, `_may_review`, `has_evidence` | about 110 together |

By table: Attendance 430, Employee 292, Holiday List Assignment 200, Holiday 100, Leave Application 100.
**The biggest source is stock hrms**: for every day of the range it checks for a holiday, a leave and an existing day. Our override did that pass
**twice** on every filing (once for the "status unchanged" test, then again inside stock's refusal check).

**One small change applied:** the override now does the pass once, and calls stock's refusal only for a single day where stock would have refused.
Same outcomes (stock refuses only when every day is skipped and none is an overwrite, which the override now tests itself). It also helps every
single-day filing a little. Not touched: `raise_for_report` itself.

| Run (my stack, 7 days each) | Queries | Seconds |
|---|---|---|
| 10 people, before | 1,441 | 3.5 (with a slower spy that walks the stack) |
| 10 people, after | 991 (about 99 a person) | 1.64 |
| 50 people, before (test engineer) | 8,299 | 8.71 |
| 50 people, after | **4,267** | **4.32** |

**Still over the budget (OPS-17: under 300 queries and under 2 s). The cap of 50 is Surbhi's call and I did not change it.**
Not done, proposed only: the remaining cost is the same stock holiday/leave/attendance reads, about 20 a day per person. The only larger
saving would be to read those once for the whole send, which needs a different way of filing than `raise_for_report` (a second path), so I left it.
At 4.3 s for 50 on this stack, the 15 s page limit (`CALL_LIMIT_MS`) is not near, but a slow dev server could be.

**A difference to say plainly:** AC-48 says "no answer in 10 seconds". The page's shared limit (`CALL_LIMIT_MS`, `portal.js` line 14) is **15 seconds**
for every call that opts in. I used the shared limit and did not add a second number. Surbhi: is 15 s fine, or do you want 10?

### Fix round 1: what I ran (my own stack, one module at a time, code at `625cf23b`)

| Command | Result |
|---|---|
| `test_bulk_fix_096` | 38 tests OK |
| `test_bulk_fix_096_qa` (the test engineer's file, including the old red D1 test) | 19 tests OK |
| `test_held_team_086` | 33 tests OK |
| `test_punch_fix_087` (pins the override, so it covers my override change) | 134 tests OK |
| `test_attendance_correction` | 148 tests OK (1 skipped); second batch 19 OK |
| DOM runner | 37 run, 0 not run, 0 failed |
| `scripts/check_app_integrity.py` | OK |

Not run again this round: 088, 045, 490, simplify, 430, and the two neighbours the test engineer proved (085, 010). I did not change anything they read.
A throw-away profiling test was used for the numbers; it was removed and not committed.

## Cap lowered to 20 (Surbhi, 4 Dec 2026)

The several-people send now takes **20 people at most** (was 50). 086's held send stays at 50, and so does the list's page size.
**Relayed by the coordinator; I did not see Surbhi's words myself.**

- `held_team.py`: new constant `BULK_MAX_ROWS = 20`, used only by `send_bulk`. `MAX_ROWS = 50` stays for `send_held` and the list page. The server refuses 21 rows before any row is filed (sentence "20 at most in one send.").
- `portal.js`: one constant `BK_MAX = 20` replaces the five places that said 50 (bar text, ready count, Send button, the confirm list, the POST). The page size of 50 in `bkPage` is not touched.
- Specs updated with a dated note: AC-39, AC-43, AC-53, AC-62 in `02-functional-spec.md` (AC-63 and AC-64 carry no number, so they needed no change); OPS-15, OPS-16, OPS-17 in `07-devops-inputs.md`.
- Tests changed: `test_bulk_fix_096.py` (21 rows refused, exactly 20 not refused for its count, and a pin that the two caps differ), `test_bulk_fix_096_qa.py` (the fault test now sends 20 rows: 4 sent, 16 not sent, "One of 20"), `portal_bulk_fix_096_qa_test.js` (21 ready, 20 go).
- Each changed check failed with the cap at 50 and passed at 20 (server: `BULK_MAX_ROWS` set to 50, three tests failed, then back to 20; screen: the old page file failed 3 checks).
- Cost at the new cap (test engineer, round 2, my stack): 20 people 2,349 queries and 3.02 s. OPS-17's budget (under 300 queries, under 2 s) is still missed; the cap alone does not meet it.

## Two more decisions from Surbhi (4 Dec 2026, relayed by the coordinator; I did not see her words)

1. **The cap stays at 20, and the cost is accepted.** She accepts the measured 2,349 queries and 3.0 s for 20 people (test engineer, my stack). The OPS-17 budget (under 300 queries and under 2 s) is **missed on purpose, accepted by her**. No separate bulk filing path. This closes the open D3 question above and the blocker about the cap.
2. **AC-48's lost-answer wait is the portal's shared 15 s (`CALL_LIMIT_MS`), not 10 s.** No code change: `bkSend` already uses the shared limit. AC-48 in `02-functional-spec.md` now says so, with a dated note. This answers the question I asked in fix round 1.

## Review fix round (4 Dec 2026)

Built on tip `4709b53c` plus the reviews' commit `0d6f5ad3`. Not rebased onto `origin/dev` (the coordinator decides that with Surbhi). Local only. Code and tests are one commit, `b0dcf3e9`.

| # | Item | What changed | Test (failed first, then passed) |
|---|---|---|---|
| 1 | Double send (review M1, SEC-7) | `_file_bulk_row` now takes a lock on the person's Employee row before any read, and the old day-row lock is dropped (the Employee lock covers it, whatever the days). | `TestTwoSendsAtOnce`: two real connections. Failed first with two requests filed for one person. |
| 2 | Question with nobody in HR (M2, F3) | `ask_hr` finds the HR people first. If there are none it refuses in words and writes nothing: "Nobody in HR can receive this message here. Please tell HR in person. Your day stays as it is." The screen shows that sentence, not "Sent to HR". | `test_with_nobody_in_hr...`. Failed first: it returned ok. |
| 3 | D-2 only through the portal (F1) | `ac.portal_filing()` (a context manager, same pattern as `bulk_row()`) wraps the insert in `raise_for_report`. `punch_fix` gives "no Confirm" only when that flag is set. The 7-day, future-day and paid-month rules were NOT put on the document hook. | `test_a_request_a_manager_creates_directly_keeps_its_confirm`. Failed first (Confirm was 0). Control beside it: the portal door still gives 0. |
| 4 | Forged "asked" (F2, m1) | `_query_todos` counts a ToDo only when its `owner` is the request employee's own login. Frappe sets `owner` to the session user on insert, so a manager cannot fake it. This is stronger than `assigned_by`. Cost: two small extra reads, and only when a matching ToDo exists. | `test_a_todo_the_filing_manager_makes...`. Failed first. Control: the real question still counts. |
| 5 | "Marked Present" for Work From Home | The line shows the picked reason's own result (its help text plus "The day would be marked X."), as v8 line 333. | DOM check. Break-tested: forcing "Present" fails it. |
| 6 | Employee dates | "12 Nov 2026" style (`bkNice`, built from the page's own month names, not the browser's). The DOM check that locked in `2026-11-17` now expects "17 Nov 2026". | DOM |
| 7 | Privacy lines | "HR and the person can read it. No health or family details." restored in both places, as v8 `s_each_h` and `s_share_h`. | DOM |
| 8 | Prototype drift | Built as v8 draws it: Back to the whole team link; "Go to the first one" button on a part-refused send (moves the cursor to the first refused box); "HR decides once, for all N days" line on the Whole team form and on the month page (manager's view only); the Absent and weekly-off counts and the "is a weekly off" line on the month page (AC-4); the employee block heading "Your manager asked HR to change your attendance", the closing line "If this is not right, tell HR now, before it is decided." (or "If something here is not right, tell HR." once approved) and a Back button on the question box. Nothing was too large to build. Not touched: v8's link wording "Any query? Reach your HR." (the agreed text stays). The cap in v8's `s_cap` still says 50: it is 20 by Surbhi's decision. | DOM; counts and Go-to-first break-tested |
| 9 | Lost answer, page 2 | The re-read after a lost answer now asks for every page, so a ticked person on page 2 who was not sent is no longer counted as sent and keeps their words. | `portal_bulk_fix_096_qa_test.js`. Break-tested (one page only): both checks fail. |
| 10 | "One of N" readable by the employee over REST (F4) | NOT done, by instruction. Closing it needs the line stored apart from the explanation (a field at a higher permission level). Left for Surbhi. | |
| 11 | Manager who has left (F5) | `send_bulk` writes a refusal line (rule SEC-1, no names) before it refuses. | `test_a_manager_who_is_not_active...`. Failed first (no line). |
| 12 | Double press on the question box; redundant `frappe._dict` | The box ignores a second press while the first is out, and its button is disabled. The wrapper in `my_requests` is gone: `get_list` already returns attribute-readable rows and `request_fields()` holds both keys. | DOM, break-tested |

**For Surbhi (the sentence in item 2):** "Nobody in HR can receive this message here. Please tell HR in person. Your day stays as it is." Falling back to System Manager accounts instead would need her yes, because the spec names HR Manager and HR User only.

**Left as is, noted:** `overrides/attendance_request.py` still repeats stock hrms's refusal test for runs of two or more days. If a future hrms changes that method, this copy would not follow it. `portal.js` is still about 0.5 KB over the 25 KB raw line (gzipped is under 8 KB); this round added more JS, so the raw number is higher now (measured below if the run finished).

**Where a lock can still be missed (honest limit):** the Employee lock covers two sends through `send_bulk`. The single-person form and 086's held send do not take it. They file different kinds of day, so they do not meet in practice, but nothing enforces that.

## Surbhi's decisions at the release gate (4 Dec 2026)

She answered "accept all four, push to dev":

1. Accepted: the employee can read the "One of N sent together" line on their own request over REST (security F4, PRIV-3 partial). No higher-permission field.
2. Accepted: the 7-day, future-day and paid-month rules guard the portal door only. A request posted straight to Frappe skips them but keeps the employee's Confirm and HR's approval (gap existed before 096).
3. Accepted: portal.js grows +30,903 bytes raw (+7,653 gzipped), about 6 KB over the 25 KB raw budget.
4. Accepted: the wording when no HR user can receive a question — "Nobody in HR can receive this message here. Please tell HR in person. Your day stays as it is." No System Manager fallback.

Push to dev approved. Push to main still needs her separate word.

## Defect fix round, 4 Dec 2026

Built on worktree `096-manager-bulk-attendance-fixes`, branch `slice/096-manager-bulk-attendance-fixes`, on top of fe8e9240. Own stack `alv096-*`, site `test_site`.

**What changed**
1. **Weekly off named only on the shift's list.** `overrides/attendance_request.py` has a new `_is_day_off(date)`. It uses the day's shift holiday list first (hrms `get_employee_shift`, erpnext `is_holiday`), otherwise stock's employee-list check. `get_attendance_warnings` and `should_mark_attendance` are copies of stock with only that one question changed. If a later hrms changes either stock method, the copy does not follow it.
2. **One-person filing racing the several-people send.** `attendance_correction.raise_for_report` now locks the person's Employee row (right after the incomplete-request guard, before any read). `held_team._file_one` (086 held send) takes the same Employee lock before its day-row lock. Lock order on all three paths is Employee row first, then anything else. `send_bulk` already locks Employee, then calls `raise_for_report`, which locks it again in the same transaction: InnoDB allows that, it waits for nothing.
3. `tests/test_bulk_fix_096_edges.py`: import fixed (integrity check now passes); `expectedFailure` removed from the two defect tests. The P3 blank-lines test keeps its marker.

**Proof the two tests can fail.** With the three source files put back to the committed version, `test_bulk_fix_096_edges` failed on exactly these two: `2 != 1` (the form filed a second request beside the send's) and `'Present' == 'Present'` (the shift-only weekly off was written as Present). With the fix back they pass (results below).

**Results, one module at a time, fixes in** (site `test_site`): `test_bulk_fix_096_edges` 16 tests OK (1 expected failure, the P3 one); `test_bulk_fix_096` 44 OK; `test_bulk_fix_096_qa` 21 OK; `test_held_team_086` 33 OK; `test_punch_fix_087` 134 OK; `test_attendance_correction` 148 OK (1 skipped) plus a second batch of 19 OK; `test_feature_fields_alv577` 5 OK. CI's static checks all pass; `check_scope_traps.py` passes inside `alv096-bench` (Python 3.14), and fails on the Mac only because Python 3.9 cannot parse a stock hrms file.

**Open notes**
- The Employee lock is taken before the scope check, so any caller can briefly lock an Employee row.
- The shift lookup uses noon on the day. Night shifts and two shift assignments on one day are not tested.
- The extra query cost per day (shift lookup plus list check) is not measured.
- The month page's weekly-off tag and the AC-4 counts still read the employee's own list only, so the page can disagree with approval on a shift-only weekly off.
