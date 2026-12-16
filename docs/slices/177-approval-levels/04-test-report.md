# Slice 177: test report (step 4)

Written by the test automation engineer. Branch `slice/177-approval-levels`, worktree
`/Users/mac/hr-app/.claude/worktrees/177-approval-levels`. Nothing was pushed or deployed. No dev, DTC or production system was touched.

## Verdict: PASS WITH KNOWN DEFECTS

No P0 or P1 finding. One AC is not met (AC-32, wording only, P2) and several ACs have no automated proof (listed below, not hidden).
The three items the engineer marked "needs her yes" are still open for the founder (last section). I did not decide them.

## At the top: what I could not check

- **Not run:** a real browser (360 px layout, 44 px targets, Hindi wrap, dark mode, 3G timing, AC-28, AC-87); the DTC-copy migration rehearsal (AC-84, OPS-18);
  a fresh-site build the way CI builds one (AC-82 and OPS-14 were proved on `test_site`, not on a new site); a true two-connection race (AC-35, AC-57);
  `frappe.client.submit` and Data Import as doors (AC-58); the 200 and 400 row sizes (I ran 5 against 60 different people instead).
- **Run by me but red for site reasons, not code:** 103 (1), 081 (1), correction (3). See Results. A clean site (or a reset of `test_site`) is needed to prove them green; I did not do that.
- **Not run:** `test_decided_as_045`, `test_decline_scope`, `test_decide_now_068`, `test_approvals_personas_099`, `test_count_matches_list_045`, `test_punch_fix_087`, `test_bulk_fix_096`, `test_register_notice_088`, `test_goal_checkins_qa_176`, `test_inbox_counts_034`, `test_inbox_parts_042`, `test_home_076` (the coordinator reported them green; I did not see those runs).
- **The site was dirty.** `test_site` carried 333 draft Attendance Requests and about 141 "with a manager" stamped drafts left by earlier leaking runs. That is what broke
  one build test (see Defects). The schema on `test_site` comes from this worktree's code (bind mount) with `alvoraa_goals` installed by the coordinator.
- **The date moved** from 14 to 15 December during my runs. Date-sensitive tests derive their dates from the clock or pin it, and none failed for that reason.

## Commands I ran (container `a177-bench`, site `test_site`, one module at a time)

`bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>` for the modules in the next table.
`node scripts/run_dom_tests.js` and `node alvoraa_portal/tests/portal_levels_177_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html` on the Mac.
Ruff 0.6.9 in a throwaway venv.

## Results (final clean runs, after all my edits, HEAD at the commit named in "Commits")

| Module (all run by me, today) | Ran | Result |
|---|---|---|
| `test_levels_177_spike` | 9 | OK |
| `test_levels_177` | 43 | OK |
| `test_levels_177_views` | 24 | OK (it had 1 FAIL before my fix to the one test) |
| `test_levels_177_qa` (new) | 26 | OK |
| `test_levels_177_http` (new) | 7 | OK (also re-run after the final site clean-up: OK, and the rule key is left empty) |
| `test_approvals_099` | 26 | OK |
| `test_attendance_proof_103` | 27 | **1 error**, not the slice: `KeyError` in `test_the_three_row_states_and_no_proof_keys_leak`. `to_review` shows the oldest 50 and this site holds 333 drafts, so its row is not in the first 50. The file is unchanged from `origin/dev`. Inference, not run on a clean site |
| `test_expense_evidence_081` | 51 | **1 error**, not the slice: `test_a_day_fix_sends_with_no_file_and_says_nothing_about_it` asks for proof. Proven by reads: `ensure_company()` returns "S042 Wave Two Company", but the reused employee `E081Me E081` sits in "Alvoraa Test Company" (proof on), so the test's switch-off lands on the wrong company. Site history, not the slice |
| `test_attendance_correction` | 151 | **3 failed, all site state**: two (`test_hr_can_set_a_number...`, `test_forgetting_to_punch_in_goes_through`) failed because `test_site` still held `alvoraa_attendance_approval_rule = manager_then_hr`, stamped 20 Nov by an earlier leaking run. I set it to empty and re-ran both: OK. The third (`test_hr_sees_what_is_waiting`) is the same first-50 cap as 103; still failing on this dirty site, not re-run clean |
| DOM, `node scripts/run_dom_tests.js` | 62 files | 0 failed. The slice's own file: 63 checks, 0 failed |

I did **not** run the whole suite (told not to). Ruff 0.6.9: the two new Python files are clean; `test_levels_177_views.py` and `test_levels_177.py` carry the build's own findings (5, mostly the `setUpModule` import and `l` names), none from my edit.

## What I added (and why)

| File | Tests | Why |
|---|---|---|
| `test_levels_177_http.py` (new) | 7 | The manager endpoints through Frappe's WSGI app, as a signed-in browser sends them. A control (live manager clears, 200) beside every refusal. GET refused on all four endpoints; colleague, employee themself and HR refused on all four with one sentence; former manager after `reports_to` moved (new manager allowed); manager who has Left; manager's own request; HR deciding before the wait, which is refused with the turn-rule sentence ("This is still with ... until ..."), not a wrong-URL error |
| `test_levels_177_qa.py` (new) | 26 | The cases the build tests did not name: doors (manager-raised, held-day send, employee kinds under Manager only), the rule fixed at raise time, raise again on the same day, the security-log file, no email or notification, no file path in any list, columns missing, rule switched off, `leave_approver` never read, same person on both steps from Desk, guest, two files, Hindi row, and the cost at 5 against 60 different people |
| `portal_levels_177_test.js` | +10 checks (53 to 63) | The settings card had no DOM test (AC-10 part): the four radios in order, the legend, the wait capped by the window, what a choice and a wait send, the refused wait shown, disabled for a person who may not edit. Plus AC-22 (portal.js holds none of the employee sentences) |
| `test_levels_177_views.py` | 0 new, 1 changed | `test_hr_sees_what_is_still_with_managers_...` now sets every other draft aside inside its own transaction (rolled back), so the agreed cap of 20 cannot push its rows out on a used site. The product is unchanged |

## Break tests (commit first, break the code, run that test, restore). Every new test was seen to fail for its own reason

Method: the code was changed in the worktree after committing, the named test run, then restored with `git checkout -- <file>`. Working tree clean afterwards.

| Break | New test that failed | Reason it failed |
|---|---|---|
| Stamp ignores who raised it | `test_ac14_...manager...hr_only` and `test_ac14_..._held_day_sent_by_the_manager...` | `'Manager then HR' != 'HR only'` |
| `_gate` also reads the tenant rule | `RuleAtRaiseTime.test_a_waiting_request_keeps_its_rule...` | `PermissionError: You cannot act on that request.` |
| HR decline frees the day (overlap loosened too far) | `test_ac75_an_hr_decline_still_blocks_the_same_day` | `ValidationError not raised` |
| Manager decline does NOT free the day | `test_ac75_the_same_day_can_be_raised_again...` | overlap error raised at the second insert |
| Refusal no longer logged | `test_ac34_every_refused_caller_leaves_one_line...` | `0 != 8 : one line per refused call` |
| Hand-edit guard off | `test_ac19_a_hand_edit...` | `PermissionError not raised` |
| Decline writes a Notification Log | `test_ac80_...no_notification` | `(0, 1199) != (0, 1198)` |
| Row lock removed from `_gate` | `test_sec12_..._row_lock...` | `False is not true : the first read ... locks the row` |
| A `/private/` path added to the manager row | `test_ac79_no_list_carries...` | `'/private/' unexpectedly found` (see the fix below: the first version of this test passed with the break) |
| `has_fields` guard removed from `manager_rows` | `test_ops27_...columns_missing...` | rows `[...] != []` |
| Switching to `unchanged` wipes stamps | `test_ac90_...changes_no_request_row` | stamp `'' != 'Manager then HR'` |
| `leave_approver` read in the module | `test_ac89_ac92_...` | `'leave_approver' unexpectedly found` |
| Desk same-person check off | `SamePerson.test_the_clearer_is_refused...` | refusal not raised |
| Two-file check off in clear | `test_ac42_...` | `ValidationError not raised` |
| Two-file check off in verify | `test_ac42_...` | `'more than one file' not found in 'Open the proof again tomorrow...'` |
| Custom Field given a default (set in the site, then put back to NULL) | `test_ac82_...no_default` | `'Manager then HR' is not false` |
| Hindi row key changed | `test_ac99_...` | `None is not true` |
| `preload` removed from `hr_groups` | `test_ac85_ops28_...` | `hr groups 1144 != 759` (the count grows) |
| HTTP: clear allows GET; manager check removed; Left check removed; turn rule removed | HTTP GET test, wrong-person test, former-manager test, Left test, HR-before-wait test | `200 not found in (403, 405)`; `200 not found in (403, 417)` x2; `200 not found in (403, 417)`; `'This is still with ...' not found` |
| DOM: radio value changed; "With your manager" added to portal.js; wait error swallowed | the three new card checks | by name, each FAIL |

**Hollow tests I found and fixed in my own work:** (1) `test_ac79` first passed even with a `/private/` path in the manager row, because the request had been cleared and left the list before the list was read. It now reads the manager list and the bell while the row is still the manager's, and asserts the row is there. (2) `test_ac90` first set the rule with a bare `set_default`, which reaches no code that could write a request; it now goes through `set_org_setting`. (3) The first two-file test refused for the wrong reason (no manager check yet); it now verifies first, then attaches the second file.

**Hollow or weak tests in the build set, said plainly:** (a) `test_after_a_manager_decline_hr_cannot_decide...` "raised again" on a different day (`ord_day` gives a new day each call), so it never proved the same-day raise. Now covered by `test_ac75_the_same_day_can_be_raised_again...`. (b) `Cost.test_the_manager_list_and_hr_groups_and_hr_queue_do_not_grow...` used one employee 15 times; the spec (OPS-28) asks for different employees past the wait. Now covered by the 5 against 60 test. I did not delete either build test.

## NFR results, measured (OPS-28 method: one warm-up, `frappe.db.sql` counted, 5 against 60 different employees, half past the wait)

| Reader | 5 people | 60 people | Budget |
|---|---|---|---|
| Manager list `manager_queue` | 6 | 6 | equal |
| HR groups `hr_groups` | 21 | 21 | equal |
| HR queue `to_review` | 71 | 71 | equal |
| Bell `_part_attendance_fixes` | 7 | 7 | equal |

Equal at both sizes, with the counter proved non-zero and proved able to fail (preload removed: 1144 against 759). The HR queue costs 71 with different people, against 27 in the engineer's note (one person repeated). Flat, so not a defect. 200 and 400 rows: **not checked**. Response-time budgets (2.5 s on 3G, 1.5 s, 500 ms): **not measured**.
Leaks: after my runs `Employee` stayed at 1812, draft Attendance Requests at 333, and no `S177H` employee or user was left (read with `frappe.db.count`).

## Coverage: ACs

"Partial" means the test proves part of the sentence; the missing part is named. "Gap" means no automated proof. T = `test_levels_177`, V = `test_levels_177_views`, S = spike, Q = qa, H = http, D = DOM.

| AC | Proof | Status |
|---|---|---|
| 1 | T Settings defaults; T Stamp unchanged stamps nothing | covered |
| 2 | T the rule saves and one Version row per change | covered |
| 3 | T bad rule values refused, nothing stored | partial: the one security-log line is not asserted |
| 4 | T only HR Manager with company-wide reach saves (HR User, Employee) | partial: a store's HR Manager (Branch User Permission) not tested |
| 5, 6, 7, 8 | T wait range; wait above window; window below wait or zero; window zero allowed while unchanged; rule refused | covered |
| 9 | T rule saves as manager_only; T ManagerOnly x5; cross-checks apply to both rules | covered |
| 10 | D settings card (order, legend, wait cap, save payloads, disabled) | partial: 360/1280 px and the two hint lines word for word are not asserted (human walk) |
| 11 | T the wait reads the setting and a later change does not alter the record | partial: the "Becomes yours on" date moving and `modified` unchanged are not asserted |
| 12 | V batch boundary equals the single-row walk | partial: the holiday-list cases are not named |
| 13, 17, 18 | T Stamp (tenant rule; caller's eight fields thrown away) | covered |
| 14 | Q Doors x2 (raise_for_report, send_held); T manager and HR raised | partial: `send_bulk`, Desk by HR not run |
| 15, 100, 74 | T typed-time punch fix both rules; Q `test_ac100` (held day under Manager only: stamped Manager then HR, approve refused, clear works) | covered |
| 16 | T Stamp unchanged; existing suites | covered for stamping; AC-86 suites not all run by me |
| 19 | T nobody edits by hand; Q `test_ac19` (log lines read from the file) | covered for in-process save; REST PUT over HTTP not run |
| 20 | T unknown stored rule stamped stricter | partial: the security-log line is not asserted |
| 21, 23, 24, 25 | V Words (5), V Route (3), V Record; D employee pill | partial: I did not check that all nine situations of the table are in V Words |
| 22 | D AC-22 static check | covered |
| 26 | D card shows reason, "Raise again"; Q same-day raise | partial: the form opening with the reason above it is a human walk. Engineer's gap: typed-time punch fix after a manager decline shows "Add missing time", not "Raise again" |
| 27 | T withdraw refused after a manager decline; T raise again after withdraw | partial: "counts fall by one" not asserted |
| 28 | not automatable | **Gap (human)** |
| 29 | V manager list scope; Q 5 against 60 | partial: a skip-level person's own row in the list is not tested (colleague is) |
| 30, 31 | D manager rows, buttons, notes; V quiet group | covered |
| 32 | none passes | **NOT MET** (Defect 1) |
| 33 | T the live manager clears and HR then approves | covered |
| 34 | T everybody else refused; former; left; H x7; Q log lines and one sentence for unknown name | covered. The "manager clears their own request" clause is unreachable (see Defect 4) |
| 35, 57 | Q row lock taken before the read (spy) | partial: a true two-connection race was **not run** |
| 36 | T stale after save; T stale after a file | partial: the employee's REST PUT as a door not run |
| 37, 73 | S manager submit with skip flag; T one-named-function source test | covered |
| 38, 39, 40 | T decline bounds; T after a manager decline HR cannot decide; D empty reason sends nothing | covered |
| 41, 42, 43 | T proof test; Q two files; D proof states | covered |
| 44 | S (6 tests: manager opens and it is logged, colleague, former, disabled, Left, unstamped, HR only) | covered |
| 45 | none | **Gap**: manager refused the file, then HR after N days |
| 46 | V HR queue; V bell; Q cost | partial: HR's menu badge equals its list is not asserted |
| 47, 49, 51 | V trail; V 14-day; D trail line, read-only decline group | partial: only the "Cleared by" trail text is asserted in Python; the toast of AC-51 is a **Gap** |
| 48 | D "With managers" first rows and "and 4 more"; V | covered |
| 50 | T the clearer is refused | partial: the row appearing under "Not yours to decide" with its sentence is not asserted |
| 52, 53, 54, 55 | T HR before the clear; after the clear; after N days; HR decline same gates | partial: bulk "left out as not yours yet" and the exact boundary day are not named. H proves the refusal over HTTP |
| 56 | T Shift Supervisor refused on a levelled request | covered |
| 58, 59 | T Desk submit by HR recorded as Skipped; T non-HR submit refused | partial: `frappe.client.submit` and Data Import not run |
| 60, 83 | T workflow refusal stands | covered |
| 61 | T + Q clearer refused in the portal and from Desk | partial: the other-company and no-other-HR exceptions are not tested |
| 62, 63 | T HR needs its own check; D no Approve until HR verified | partial: `approve_verified` in bulk not tested |
| 64, 65 | slice 103 suite | run: 26 of 27 pass, 1 site error (see Results) |
| 66, 67, 68, 69 | V Record x5 | covered |
| 70, 71, 72 | T ManagerOnly x5 | covered |
| 75 | Q RaiseAgain x3 | covered |
| 76 | Q window refusal | covered |
| 77 | none | **Gap**: the monthly limit |
| 78 | Q `test_ac78` (three outsiders get nothing; the employee and HR read the reason) | partial: a store HR person of another branch is not set up |
| 79 | Q `test_ac79` | covered |
| 80 | Q log lines (no reason, no name, key set fixed); Q no Email Queue or Notification Log | covered |
| 81 | V HR groups (keys are `count` and `rows` only) | covered |
| 82 | Q fields exist with no default | covered on `test_site`; fresh-site build **not run** |
| 84 | none | **Not run** (needs the OPS-18 stack) |
| 85 | Q 5 against 60; V 3 against 15 | covered at 60, not at 200 or 400 |
| 86 | 099, 103, 081, correction run; the rest not run | partly run, see Results |
| 87 | none | **Not measured** |
| 88 | none | the diff adds `attendance_levels.py` and the tests. Read as "no asset, upload, library or nginx rule" per the DevOps note: I did not run the grep gate |
| 89, 92 | Q `test_ac89_ac92` | covered |
| 90 | Q `test_ac90` (through the real settings save) | covered |
| 91 | none | **Gap**: no monitoring query exists in the code that I found; not tested |
| 93, 96 | V notice tests | partial: `test_register_notice_088` was not run by me |
| 94 | Q `test_ac94` | covered |
| 95, 97 | V sheet line prints only with a clear; D sheet | covered |
| 98 | V fingerprint does not read the clear | covered |
| 99 | Q Hindi row exists | covered for the row; the one-line A4 fit is a human check |
| 101 | T HR cannot approve a punch fix before the clear (T punch fix route) | partial |

## Coverage: SEC, PRIV, OPS

| Item | Proof | Status |
|---|---|---|
| SEC-1 | T Stamp (7), Q Doors, Q RuleAtRaiseTime | covered; the log line for a bad value is untested |
| SEC-2 | T, Q `test_ac19` | covered in process |
| SEC-3 | T ManagerStep, H x7, S, Q `test_ac34` | covered |
| SEC-4 | T HRTurn, H HR before the wait | covered |
| SEC-5 | T Desk and non-HR submit | partial: REST submit and Data Import not run |
| SEC-6 | T, Q SamePerson | partial: other-company HR and none |
| SEC-7 | T, S, Q two files | covered |
| SEC-8 | T HR own check | partial: bulk `approve_verified` |
| SEC-9 | T stale x2 | partial |
| SEC-10 | T Settings x9 | partial: refusal logged, a store's HR Manager |
| SEC-11 | V Lists, Q cost | partial: skip-level in the list |
| SEC-12 | T post-only, Q guest, H; existing suites | partial: existing suites not all run by me |
| SEC-13 | T ManagerOnly, source test | covered (Q1 was answered 14 Dec) |
| PRIV-1 | none | untested control (no new DocType: a review fact) |
| PRIV-2 | Q `test_ac78`, V | partial: another branch's HR person |
| PRIV-3 | V HR groups keys | partial |
| PRIV-4 | Q `test_ac79`, V shape | covered |
| PRIV-5 | Q log and outbox | covered |
| PRIV-6 | V Record | covered |
| OPS-1, 9, 25 | none by me | untested control (the engineer ran the static gates; I did not) |
| OPS-2 | none | untested control (099 paging reused) |
| OPS-3, 16, 28 | Q 5 against 60 | covered at 60 |
| OPS-4, 5, 6, 7, 23 | S, T proof, T ManagerOnly | covered |
| OPS-8 | Q `test_ac78`, `test_ac79` | covered |
| OPS-10, 15 | T Settings | covered |
| OPS-11 | T wait range and defaults | partial: a stored "0" read back is not asserted |
| OPS-12, 14, 30 | Q fields | partial: not on a fresh site |
| OPS-13, 18, 20, 21, 22, 24, 26 | none | process or not run |
| OPS-17 | T wait test | partial |
| OPS-19 | T Desk skipped | covered |
| OPS-27 | Q columns missing | covered |
| OPS-29 | V batch boundary | covered |
| OPS-31 | Q `test_ac89`; T source test | covered as tests, not as CI grep steps |

## Journeys against prototype-v2 (DOM, no browser)

| Screen | Walked through DOM | Still needs a real browser |
|---|---|---|
| S1 Settings card | the four radios, wait field capped by the window, save payloads, a refused wait, disabled for a non-editor | 360 and 1280 px, hint wording, 44 px targets |
| S2 Employee | server pill, card with reason and "Raise again", record lines; Raise again hidden while waiting | the form opening with the reason above it; Hindi wrap; pill 12 px |
| S3 Manager | the page, count, group order, notes, Clear/Decline/Approve by proof state, the send of each button, decline box, refused clear keeps the row | touch on a phone; focus order; screen reader names |
| S4 HR | trail, Manager checked, no Approve before HR verified, With managers and Declined groups read only | the 99 paging with real volume |
| S5 Proof | View then Mark verified, two separate checks | opening a real file |
| S6 Record | six variants (Python) | printed notice on A4 |

## Defects and findings

1. **AC-32 not met. P2.** The manager's empty page says only "Nothing is waiting for you. Attendance fixes, leave, expenses, goal updates and policies that need you will appear here." under both `unchanged` and `manager_then_hr` (probe in jsdom, then removed). The spec wants "In this setting HR decides attendance fixes, as it does today, so none come to you." for the first and "Attendance fixes from your team that need you will appear here." for the second. Neither sentence exists in `portal.js` (grep: 0 hits). The engineer's note did not list it. Owner: `hrms-fullstack-engineer`. I did not commit a failing test; add one when fixed.
2. **A build test was not robust on a used site. P3, fixed in the test.** `Lists.test_hr_sees_what_is_still_with_managers_...` failed on this site: 141 leftover stamped drafts and the agreed cap of 20 (oldest first) pushed its row out. With the product untouched, the test now sets other drafts aside inside its transaction. I did not prove it on a clean site; on one it is a no-op. **The flaky failure the coordinator saw once: I could not reproduce a different failure.** The most likely cause (Inference, rests on today's failure of the same test at 141 leftovers) is the same cap with fewer leftovers on that day. I cannot rule out something else.
3. **Hollow or weak build tests. P3.** Two, named above. Covered by new tests; not deleted.
4. **Unreachable clause. P4 / acceptable simplification.** In `_gate`, the own-record clause (`doc.owner == user or own_login == user`) cannot be reached by a person who is also the live manager of that employee, because `live_manager` already returns nobody for a person who is their own manager. The test of the manager's own request passes through that earlier refusal. It is defence in depth, not a hole.
5. **Overlap loosening is visible when the rule is `unchanged`. P3, known (spec Q-H).** A withdrawn draft no longer blocks a new request for the day on any tenant. Not asserted by a test with the rule off. The HR decline still blocks (tested).
6. **Dirty `test_site`. P2 environment.** 333 drafts, about 141 stamped ones, and a stored rule `manager_then_hr` from earlier leaking runs. They broke 5 tests that are not the slice's (103, 081, correction). The new tests leave nothing (counts checked). Reset the site before the next full run. I cleared only the stored rule.
7. **`SEC-9` / `AC-19` over real HTTP not run. P2 untested.** Hand edits are asserted through `doc.save` in process, not as REST PUT.

## Open for the founder (the engineer's three items; I did not decide them)

1. No "Now: {punches}" on the manager's row (prototype parity).
2. The settings hint line: the prototype says punch fixes always go to HR; the build says "Requests that HR or a manager raises for someone always go to HR." because OQ-1 sends an employee's punch fix to the manager first.
3. The Manager only record wording ("Approved by {name}, {date}" and "Not needed. The manager's approval is final.").

## Human checklist (real browser). All on the ESS portal, not Desk

Setup for all cases. After the founder pushes this to dev: `https://dev.alvoraa.co/hrms-employee`. Use made-up people only. You need: an HR Manager, a line manager (Employee role only) with one direct report, and a second employee who is not that manager's report. The rule is set in the left menu entry for Organisation settings (the menu label was not read by me: ask the System Manager), card "Attendance rules", group "Who approves an attendance request an employee raises". Choose "Manager, then HR" (label read from the prototype; the radio value is `manager_then_hr`). Leave "Working days before HR can step in" at 2.

**H1. Employee raises a request and reads its status.** Who: the direct report, ESS portal. Screen: left menu, under **Main**, **Attendance**. Steps: pick a past day marked Absent, ask for a fix with a reason, send. You should see the pill "With your manager, then HR" and a line saying the manager clears it first. It is a Fail if the pill says "Waiting for HR". Result: Not run.

**H2. Manager clears a request that needs no proof.** Who: the line manager, ESS portal. Screen: left menu **Approvals**, group **Attendance fixes**. Needs the request from H1. First make sure proof is not asked: on Desk, open the Company and untick "Require Proof On Attendance Fix Requests" and "Require Proof On Held-Day Fixes" (labels read from the 103 tests; put them back afterwards). The row should then say "No proof asked for this one (optional at this company)." Steps: find the employee's row; press **Clear for HR**. You should see "Cleared. It is now with HR." and the row leaves. It is a Fail if the day's attendance changed. Result: Not run.

**H3. Manager declines with a reason.** Same screen. Needs a second request from the same employee on another day. Steps: press **Decline**; leave the reason empty and send. You should see "Write a short reason first." Type "Not on site." and send. You should see "Declined. They will see your reason. HR can read it too." Fail if the employee cannot read the reason in H4. Result: Not run.

**H4. Employee sees the decline and raises again.** Who: the direct report. Screen: **Attendance**, the declined day. You should see "Not approved by your manager", the reason, "Nothing was changed on your day. You can raise it again." and a button **Raise again**. Press it: the form opens for the same day. Fail if the day cannot be raised again, or if a colleague can read the reason (sign in as the other employee and look at their lists). Result: Not run.

**H5. HR cannot decide before the wait.** Who: the HR Manager. Screen: left menu **Approvals**. Needs a fresh request from the direct report. You should see it is not in the list; under "With managers" (collapsed, a count only) it appears when opened, with "Becomes yours on {date}". It is a Fail if HR has an Approve button on it today. Put back: have the manager clear or decline it. Result: Not run.

**H6. Phone layout.** Who: the manager and the employee, on a 360 px wide phone or a browser set to 360 px. Open **Approvals** and **Attendance**. You should see the pill with words (never colour alone), buttons easy to press, no text cut off. Also check the Hindi wrap only if a user has Hindi set (today nobody does). Result: Not run.

## Commits

`2c428abe3`, `f34c72ba5`, `891abb23e` on `slice/177-approval-levels`, plus the commit that holds this report. `origin/dev` had two new commits when I fetched (slice 176: `847ed447f` a Desk-tile test, `95d4a8db3` a doc). Neither touches a file of this slice. I did not rebase.

## Subtract pass

I deleted nothing from the build tests. From my own work I removed before the first run: a leftover no-op line in two tests, a bulk-approve line that asserted nothing, an after-migrate check that read hook names, and a guest call that did nothing. I kept the 5 against 60 test although it takes about 2.5 minutes, because the build's version used one employee and would pass if the code asked once per person. If the founder wants a faster suite, the HTTP and cost files are the first to run only in CI.
