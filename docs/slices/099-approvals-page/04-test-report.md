---
slice: 099-approvals-page
author: hrms-test-automation-engineer (independent test step)
date: 2026-12-06
code under test: branch slice/099-approvals-page, HEAD 40a7ec4d (every number below was run on it; after my last run the branch was rebased onto origin/dev 360175ed, which brought in four slice-098 joiner commits: 88c5c47c, 53b828cd, 5f652e77, 360175ed, touching only joiner files, so the 099 hashes are now 14cf8d97 and earlier), worktree .claude/worktrees/099-approvals-page (origin/dev at last fetch: 360175ed, which holds only slice-098 joiner files, no overlap)
nothing pushed, nothing deployed
---

# Slice 099 (Approvals page): test report

## Current verdict: PASS WITH GAPS (after fix round 1; see "Re-test after fix round 1" at the end)

The text from here to the re-test section is the **first** test round, kept as it was. Its verdict was FAIL (blockers B1, B2, B3). The re-test below closes all three.

### First-round verdict: FAIL for now (three small blockers, everything else holds)

The page works and the permission model holds. Three things stop the release. Each has a small fix.

| # | Severity | What | Proof |
|---|---|---|---|
| **B1** | **P1** | **A test that passed before this slice now fails: `test_home_076.TestLeaveDeclineReason.test_the_approvers_inbox_row_carries_when_it_was_filed`.** The engineer added `balance_after` to the list of leave-row keys, but Home's call (`get_inbox()` with no argument) deliberately leaves it out (AC-101). The old test still compares the two. CI would go red. | **Ran it:** `test_home_076` on my stack, second batch "Ran 18 tests ... FAILED (failures=1)". The first batch said "OK", so tailing the log hides it. Assertion text: "Items in the second set but not the first: 'balance_after'". |
| **B2** | **P1** (AC fails) | **AC-93 and AC-108 are not met for leave.** A signed-in stranger who guesses a leave id is told "Only `<approver's login email>` can action this request - they are the approver for `<employee's full name>`". An unknown id gets "Leave Application X not found". The spec wanted one sentence with no name in it. Leave ids run in order, so anyone can walk them. The sentence is old; the slice only moved the "cancelled" check. | **Proven over real HTTP:** `test_approvals_http_099.py::test_D2_...` (pinned as an expected failure; remove the decorator when fixed). |
| **B3** | **P1** (AC fails) | **"See all" does nothing on any group (D11).** The page reads the group name from `section.id`, but the section has no id (the id is on its heading). So pressing "See all 12" on Leave, Expenses, Goals, Shifts, Policies makes the server call and then draws no more rows; on Attendance it makes an extra server call and shows no more rows (should be none). A person with 11 or more fixes can never see the 11th. AC-27, AC-38, AC-100, spec 8.3. The engineer's DOM test never pressed the button. | **Proven both ways:** the new checks fail on the code as written (3 failed); I changed the one line to read the heading's id and they passed (112 passed, 0 failed); I restored the file (`git status` clean). One-line fix: `grp.querySelector("h2").id` in the `act === "more"` branch of `portal.js` (around line 8380). |

Everything else I found is lower (P2 to P4, below). If B1, B2 and B3 are fixed, I would call this **Pass with gaps**.

**P0 (stop the line): none found.** No cross-company read, no employee reading the page's data, no statutory ID or leave reason in any reply.

Labels in this report: **Ran it** (I ran it and read the output), **Proven** (I watched it fail without the fix and pass with it), **Inferred**, **Not checked**.

## Other defects and findings

| ID | Sev | Finding | Evidence |
|---|---|---|---|
| D1 | P3 | Over real HTTP a stranger can tell a real shift request from an unknown one. The unknown name adds a second message "Shift Request X not found". The `exception` line is the same, which is why the engineer's in-process test could not see it. AC-74 / SEC-10. Only the fact that a name exists leaks. | Proven: `test_D1_...` (expected failure). |
| D3 | P3 | On a phone, "See their month" inside the second line of a row is 104 x 21 px, not a 44 px tap area. A rule `.ap-l2 .ap-lk{min-height:0}` beats the phone rule. "Approve", "Decline", "View", "View bill", "Cancel" are 44 px. AC-62. | Ran it: measured in headless Chrome at 360 px. |
| D4 | P3 | **More than 100 attendance fixes** (what a user sees, below). The page never says "Showing the first 100 of N" although spec 8.3 asks for it, and the menu badge falls when the page opens. | Ran it: DOM test, 6 checks in `portal_approvals_099_test.js`, block "100+". |
| D5 | P2 (test debt, dangerous) | `test_approvals_099.py::TestMayReviewFlag::test_the_page_call_skips_the_attendance_read` can never fail. It patches `inbox_api._with_decide_flag`, a name that does not exist (`create=True`), so `call_count` is always 0. Its other check (boss count 0) is true anyway. I replaced it with a real one (see "Tests I added"). | Proven by break-check, below. |
| D6 | P3 | `test_a_stranger_gets_the_not_yours_sentence_for_every_state` contains a no-op check (`assertNotIn("S099Emp", ... if False else "")`) and compares only the first 12 characters of the sentence. That is why it did not see B2. | Read the code. |
| D7 | Ask Surbhi | `portal_punchfix_release2_test.js` is **not only a move**. The check "ALV-509: the ordinary card starts with the day" (`.req-day` is the first child) became "the row carries the day in full" (a text match). The prototype puts the person first, so this looks deliberate, but it is a weaker check. Confirm ALV-509 is meant to be superseded. | Read the diff. |
| D8 | P4 | CSS breakpoint is `max-width:420px`, so 420 px is already the phone layout. The spec says "below 420". | Ran it: 419 and 420 phone, 421 desktop. |
| D9 | P4 | On desktop "Send decline" is 28 px tall and "Cancel" is 20 px. The prototype has 44 px. Textarea is 68 px high (prototype 44). | Ran it. |
| D10 | Release check | **SEC-6 can empty a real HR queue.** An HR login that has no Company permission and no Active Employee record now sees no attendance fixes at all (by design, AC-52). Before release, confirm every real HR login holds a Company User Permission. | Not checked on real tenants. Proven only on synthetic data. |

### What a user sees with more than 100 attendance fixes (item 7)

Setup used in the test: the server counts 130 fixes plus 1 leave; `to_review` returns its limit of 100 rows.

1. Before the page opens, the menu badge reads **131** (exact; it comes from the server count).
2. The person opens Approvals. The page keeps the 100 rows it was given but draws ten (and "See all" is dead, B3). The header reads **"101 waiting for you."**, the Attendance group pill reads **100**, and ten rows are shown.
3. The menu badge now reads **101**. It fell by 30 the moment the page opened, because the page replaces the badge with its own total (`apSyncNav`).
4. Nothing on the page says 100 is a floor. The sentence "Showing the first 100 of 130" from spec 8.3 is not built. After the person decides some rows, the next count (the bell, on its timer or on another page) goes back to the exact number.

So the brief's idea "header is a floor, badge stays exact" is only true until the page opens. This is D4. It is rare (DTC would need more than 100 waiting fixes), so P3.

## What I ran

My own isolated stack: containers `t099-bench`, `t099-db`, `t099-redis`, network `t099net`, volume `t099-sites`. Schema from this worktree (HEAD 40a7ec4d plus my new test files); the CRM app is not installed (not needed). I installed `alvoraa_goals` on it because some old tests need it. It never touched the shared bench or its 7.75 GB VM. One test run at a time. Work-board row claimed and removed.

| Command (inside `t099-bench`, `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<m>`) | Result (Ran it) |
|---|---|
| test_approvals_099 | 26 tests OK |
| test_shift_decide_099 | 22 tests OK |
| test_approvals_http_099 (mine) | 13 tests OK (expected failures=2, the two defects) |
| test_security_alv594 | OK |
| test_inbox_parts_042 | 32 OK (199 s) |
| test_home_076 | batch 1: 6 OK. **batch 2: 18 run, 1 FAILED (B1)** |
| test_notices_076 | 30 OK |
| test_expense_birthdays_076 | 35 OK |
| test_nav_consolidation_060 | 20 OK |
| test_punch_fix_087 | 134 OK (1,574 s) |
| test_attendance_correction (whole module, 167 tests) | **both batches OK: "Ran 148 tests ... OK" and "Ran 19 tests ... OK" = 167 (905 s)**. The engineer's run had timed out at 25 minutes; this one finished |
| test_approvals_personas_099 (mine) | batch 1: 7 OK. batch 2: 2 OK. 9 tests |

**Not run:** the whole `alvoraa_portal` Python suite (all files). The shared Docker VM has 7.75 GB and CI runs it; I ran every module the slice touches plus the whole attendance module, and two modules of mine. A pass in those is not a pass in the rest.

JavaScript, on the host: `node scripts/run_dom_tests.js` -> **"DOM tests: 44 run, 0 not run, 0 failed"** (this was before I added my 100+ block; the changed file alone now gives 104 passed, 0 failed).

Real browser: headless Chrome, the page rendered from my stack as a signed-in user with stubbed API data (so the layout is real, the data is not).

## Tests I added (all uncommitted until the end of this report; none touches feature code)

| File | Tests | What it adds |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/tests/test_approvals_http_099.py` | 13 | Real HTTP (werkzeug client against the real app, real login, real CSRF token): GET on `decide_shift_request` refused and request stays Draft; POST without token refused; POST with token approves and replies with exactly `{name, status}`; stranger gets the "not yours" sentence and a 403 and nothing changes; forged decline reasons ("", spaces, 141 letters -> 417; 140 -> 200); forged action word; past start; GET on `action_leave`, `decide_expense` and attendance `decide` refused by method. Plus two pinned defects (D1, D2). |
| `alvoraa_portal/alvoraa_portal/tests/test_approvals_personas_099.py` | 9 | One login per persona, no mocks: Employee, a manager without the review right, HR of one company (sees own, not the other, and `decide` on the other is refused), CXO (sees both), HR with no company (real data, with a control), the raiser, the leave rows each person sees, the leave reason never in any reply, and the replacement for D5. |
| `alvoraa_portal/tests/portal_approvals_099_test.js` | +23 checks (89 -> 112) | The wire: every decision is a POST of JSON to the full path, with the CSRF header, no `decided_as`/company/owner/status, no reason on an Approve; spaces-only reason sends nothing; 140 letters sent whole; a forced 141 is sent and the server's refusal shown with the row kept. Plus the 100+ block (D4) and the "See all" block (B3; 3 checks fail on purpose until fixed). |

### Every new test shown to fail for the right reason (break-checks)

Python (in-process monkeypatch from a script, repo files never edited) and JavaScript (a one-line `sed` on `portal.js`, then `git checkout -- portal.js`; `git status` clean afterwards).

| Test | What I broke | Result |
|---|---|---|
| HTTP: shift GET refused | allowed GET on `decide_shift_request` | DETECTED |
| HTTP: leave GET refused | allowed GET on `action_leave` | DETECTED |
| HTTP: expense GET refused | allowed GET on `decide_expense` (first try NOT detected, because a made-up name is refused either way; I changed the assertion to the method-refusal text and re-ran) | DETECTED |
| HTTP: no CSRF token | skipped the token check (2 tests) | DETECTED |
| HTTP: stranger refused | removed the approver check | DETECTED |
| HTTP: reason length | removed the 140 limit | DETECTED |
| HTTP: past start | removed the past-start refusal | DETECTED |
| HTTP: action word | accepted "reject" | DETECTED |
| HTTP: extra reply key | added a key to the reply | DETECTED |
| HTTP: leave stranger sees state | made `_can_action_leave` pass | DETECTED |
| JS wire: function name | wrong server function name | 3 checks failed |
| JS wire: verb | GET instead of POST | 4 failed |
| JS wire: decided_as | added `decided_as` to a body | 4 failed |
| JS wire: trim | removed the trim of the reason | 2 failed |
| JS 100+ block | made `apSyncNav` do nothing | 4 failed |
| JS (shared by the three moved tests) | `apFixes()` returns all rows including "not yours yet" | `portal_correction_test` 3 failed, `portal_approvals_099_test` 4 failed |
| JS (moved tests) | the page ignores `to_review` | `portal_correction_test` 12 failed, `portal_bulk_fix_096_test` 2 failed, `portal_punchfix_release2_test` did not finish (crashed) |
| Persona: Employee and manager get nothing and `to_review` refuses (2 tests) | made `_may_review` always true | DETECTED ("PermissionError not raised") |
| Persona: HR of one company does not see the other company | removed the company scope in `review_queue_filters` | DETECTED (the other company's request was in the list) |
| Persona: HR with no company gets `[]` | same break | DETECTED |
| Persona: the raiser cannot decide | made `refuse_own_decision` do nothing | DETECTED |
| Persona: only the named approver sees a leave | dropped the `leave_approver` filter | DETECTED (HR saw it) |
| Persona: leave reason never in a reply | made the row carry `description` | DETECTED (the secret text was in the reply) |
| Persona: page call does not read the attendance queue | made the page call count the queue (`n = p.count()`) | DETECTED ("1 != 0"). **The engineer's version of this test was NOT DETECTED under the same break: it stays green (D5)** |
| Persona: CXO sees every company | none | not break-checked (a control for the scope tests; it cannot fail unless the scope is widened wrongly in the other direction) |

## The three moved JavaScript tests (item 4)

I read the diffs and ran the break-checks above.

- `portal_bulk_fix_096_test.js`: a faithful move. Same text checks, now on the Approvals body, plus a stub for `get_inbox`. Fails when the cards stop being drawn.
- `portal_correction_test.js`: a faithful move except one check. "the box keeps its line breaks" used to read the element's style; it now reads the CSS source with a pattern. That is weaker (it proves the rule exists, not that it reaches the element). Small. Ids and classes moved, and `—` became a literal dash (same character).
- `portal_punchfix_release2_test.js`: moved, **plus one weaker check (D7)**, see above.

## Visual comparison with prototype-v3 (item 3)

Screens are in `docs/slices/099-approvals-page/04-screens/` (built-* and proto-*, desktop 1280 px and phone 360 px, for the Approvals page, the Decline box and the Attendance pointer line). **Sample people, not dev data.** The built page was drawn in real Chrome with stubbed server answers.

Layout rules, measured (Ran it):

| Check | Desktop 1280 | Phone 360, 419, 420 |
|---|---|---|
| Buttons right-aligned | Yes, right edge 12 px from the row edge | Yes, 10 px from the row edge |
| Buttons on one line with the facts | Yes, same line, 34 px high | No, on their own line below the facts, 96 x 44 px, 8 px apart |
| Sideways scroll | None | None |
| Textarea font | n/a | 16 px (no iOS zoom) |
| 421 px | desktop layout | n/a |

Differences from the prototype (every one I found):

1. Colours are the tenant's (green accents, dark primary button, red nav badge); the prototype is purple.
2. Day text is long ("Monday 30 November 2026"); the prototype says "Mon 30 Nov".
3. A leave range reads "8-9 Dec", with no weekdays.
4. A punch fix shows "Now: Held, 0h 00m / If approved: Present, 8h 23m"; the prototype shows In/Out times.
5. The shift row has Approve and Decline and the words "Shift change, Late"; the prototype has an "Open" button and "Shift change request, Sat 12 Dec". This follows Surbhi's later decision (build the shift decide, Q1).
6. The loading blocks pulse; the prototype's shimmer.
7. D3 to D9 above (tap area, 420 breakpoint, 28 px and 20 px desktop buttons, textarea height).
8. On the phone, one row's text shows an odd blank line before "attached".
9. The Attendance pointer line matches. The "Before payroll" and register cards are not in my harness (no stub data), so AC-8 is proven by the DOM test only.

Not checked: a live server with seeded data in a real browser (the page and the server were proven separately).

## Traceability

Key: **C** covered by a test that fails when the behaviour goes; **P** partly; **N** no test (a gap); **R** release or human step, not automatable. "named" means the test names the AC; "read" means I matched it by reading the test title.

### Acceptance criteria (116)

Totals from the table: see the count line at the end of this section.

| AC | Status | Test (file::test) |
|---|---|---|
| AC-1 | C | J gate: shown to HR with work waiting, badge 7 (named) |
| AC-2 | P | X test_each_person_sees_only_the_leave_that_names_them (a manager with leave sees it); badge sum for a manager with no review right not asserted in J |
| AC-3 | C | J gate: reviewer, nothing waiting (named) |
| AC-4 | C | J: quiet row and past-start row not in badge; my_requests never (named) |
| AC-5 | C | J gate: employee gets no item (named) |
| AC-6 | C | J: typing #approvals refused client-side (named); server side X employee test |
| AC-7 | C | J: Approvals third, Attendance second (named) |
| AC-8 | C | J: no fix card on Attendance, host element kept (named). The Before-payroll and register cards: not in the harness, P for those |
| AC-9 | C | J: rows list; named. Rows show the facts: J 'AC-17/19' rows |
| AC-10 | C | J attendance approve sends the token, no decided_as (named) |
| AC-11 | C | J: reason box, 140, empty sends nothing (named); H forged reasons |
| AC-12 | C | X test_the_raiser_cannot_decide...; S raiser tests |
| AC-13 | P | not yours + sentence shown (J AC-17); the two-working-day rule itself is old code in test_attendance_correction |
| AC-14 | P | server refuses stale token: test_punch_fix_087 test_decide_without_the_token_or_with_a_stale_one_is_refused; page shows the refusal (J AC-46). No page-level stale-token test |
| AC-15 | P | portal_correction_test mentions Whole team; I did not confirm it checks the cards stay on Approvals |
| AC-16 | C | J: no review right, no to_review call (named); X manager without right |
| AC-17 | C | J: quiet group, no buttons, server sentence (named) |
| AC-18 | N | 5-row cap of the quiet group: See all there is also broken (D11) |
| AC-19 | C | J AC-19/21/26 balance text; A balance tests |
| AC-20 | C | A test_the_balance_is_allocation_minus_this_leave |
| AC-21 | C | A test_leave_without_pay_and_no_allocation_show_no_balance; J |
| AC-22 | C | A test_a_failed_lookup_fails_soft... and the cannot-read case (named) |
| AC-23 | C | A test_the_bell_never_looks_up_a_balance |
| AC-24 | C | A test_five_rows_at_most_and_one_lookup_per_employee_type_and_day |
| AC-25 | C | A TestTheQueryCountOfTheApprovalsCalls (3 tests, pass on my stack) |
| AC-26 | C | J AC-19/26: no balance key, no 'undefined' |
| AC-27 | P | server half: A test_see_all_returns_every_row_with_a_balance. Page half: **fails, D11** |
| AC-28 | C | J: approve leave POST body; H POST/GET |
| AC-29 | C | J: decline POSTs reject + reason; toast |
| AC-30 | C | H test_a_get_cannot_decide_a_leave_AC30 (real HTTP) + test_security_alv594 |
| AC-31 | P | J draws the expense row; the money format helper not asserted |
| AC-32 | N | View bill (open_evidence) not tested on the page |
| AC-33 | C | J: expense approve body and toast (named) |
| AC-34 | P | H: GET refused for decide_expense; stranger on a real claim not probed over HTTP (code read: same sentence for unknown and existing, correct) |
| AC-35 | N | two rapid expense taps not tested by me (the lock is 076 code); leave lock is A test_the_leave_is_read_with_a_row_lock |
| AC-36 | P | J AC-89 area lists goals via Home; Open button on the page itself not asserted |
| AC-37 | C | superseded by AC-83 to AC-89 |
| AC-38 | P | server cap: A; page click **fails, D11** |
| AC-39 | N | feature switched off for the company: no test |
| AC-40 | P | J AC-41 header when clear |
| AC-41 | C | J: header words (named, 3 variants) |
| AC-42 | P | J empty state words not asserted in full (tick and sentence): header only |
| AC-43 | C | J: after last row, header, badge, no get_nav_counts (named) |
| AC-44 | N | skeleton within 300 ms: not asserted (no spinner not asserted either) |
| AC-45 | C | J: load failure keeps the page honest, Try again (named) |
| AC-46 | C | J: refusal keeps the row, shows the sentence (named) |
| AC-47 | C | J: pointer line (named) |
| AC-48 | C | J: pointer opens Approvals (named) |
| AC-49 | P | J AC-89: Home/Notifications shift rows; the fix-row Open going to #approvals not asserted by name |
| AC-50 | C | J SEC-7: address exactly #approvals; nothing in history.state |
| AC-51 | P | J AC-8 host element kept; the two cards: not rendered in harness |
| AC-52 | C | X test_hr_with_no_company_gets_an_empty_list_not_an_error_AC52 (real data, no mock); A engineer's (mocks) |
| AC-53 | C | X HR of one company vs CXO; A |
| AC-54 | C | break-check done for X (see the persona break-checks table) |
| AC-55 | C | X Employee gets nothing, to_review refuses; manager without right |
| AC-56 | C | S + H + X: strangers refused on shift, leave; expense by code reading |
| AC-57 | P | JS: no decided_as sent (J wire). Server ignoring a forged decided_as: 045 tests (old, passing) |
| AC-58 | C | J: hostile text drawn as text, no inline handler (named) |
| AC-59 | C | J AC-4/gate: my_requests never drawn; X |
| AC-60 | C | X leave rows: manager outside the line sees nothing; H D2 shows the refusal exists |
| AC-61 | C | diff read: no ignore_permissions, no frappe.db.sql added in product code; log line holds the leave id only (A) |
| AC-62 | P | measured in Chrome: 44 x 96, 8 px gap, own line, right-aligned. **D3**: See their month 21 px |
| AC-63 | P | measured: right-aligned, same line, 34 px. D9: Send decline 28 px, Cancel 20 px |
| AC-64 | C | J: bottom bar item, same number (named) |
| AC-65 | P | J: nav item is a button; focus ring and Esc not asserted; a real screen reader not run |
| AC-66 | C | J: get_inbox + to_review only, no timer (named) |
| AC-67 | R | release gate: measure on a DTC copy. Not run (needs real-shaped data) |
| AC-68 | R | same |
| AC-69 | R | release step, human checklist H3 |
| AC-70 | C | git diff: no patches.txt or DocType JSON changed (Ran it) |
| AC-71 | R | 7 days after release, human checklist H5 |
| AC-72 | C | H real GET refused, stays Draft; POST without token refused |
| AC-73 | C | S test_approve_makes_one_assignment...; H control |
| AC-74 | P | S in-process + H stranger 403. **D1**: over HTTP the unknown name differs |
| AC-75 | C | S raiser / employee cannot decide; log line test |
| AC-76 | C | S TestAlreadyDecided; A |
| AC-77 | C | S decline reason tests; H forged reasons over HTTP |
| AC-78 | C | S + H past start refused |
| AC-79 | C | S test_two_taps_make_one_assignment (checks the row lock is requested; two real parallel callers not run) |
| AC-80 | C | S overlap test |
| AC-81 | C | S test_the_history_row_names_the_approver |
| AC-82 | C | S test_approving_today_leaves_a_punch_and_a_marked_day_alone |
| AC-83 | C | J: shift group drawn, counted; A TestShiftPart |
| AC-84 | C | A test_row_keys_are_exactly_the_agreed_set |
| AC-85 | C | J line 'Approving changes their shift from today' |
| AC-86 | C | J + A past-start rows: no buttons, not counted |
| AC-87 | C | J: no 'Shift Assignment' text on screen |
| AC-88 | C | J AC-114 (covers the page side) |
| AC-89 | C | J AC-89/AC-105 |
| AC-90 | C | A TestShiftRequestCompany |
| AC-91 | P | A reply unchanged: not separately asserted |
| AC-92 | C | S test_the_assignment_gets_the_employees_company_not_the_requests |
| AC-93 | N | **fails: B2/D2**; in-process version is hollow (D6) |
| AC-94 | C | A test_the_approver_still_hears_that_it_was_cancelled |
| AC-95 | C | A: the cancelled check after the approver check |
| AC-96 | C | J cold reload stays (named) |
| AC-97 | C | J employee goes Home (named) |
| AC-98 | C | J no extra counts call (named) |
| AC-99 | C | A test_see_all_returns_every_row_with_a_balance |
| AC-100 | C | A (server side); the page words 'Showing the first 50 of 60' for leave not asserted (P) |
| AC-101 | C | A test_home_and_notifications_carry_no_balance_and_cost_nothing. But **B1**: test_home_076 still compares the key set and is red |
| AC-102 | P | edited tests: I ran them; the old-value break for the Python ones was not run by me |
| AC-103 | R | process check at PR time: the three moved JS tests and 4 Python files are named in 03 section 5 |
| AC-104 | C | J: shift counted and listed on Home/bell |
| AC-105 | C | J + A: bell, badge and header from one count |
| AC-106 | C | A test_past_rows_are_listed_after_the_pressable_ones_and_not_counted |
| AC-107 | C | A test_capped_is_asked_of_the_counted_rows_only |
| AC-108 | P | shift: S; expense: code read; attendance/leave: **B2 fails for leave**; D1 for shift over HTTP |
| AC-109 | P | attendance sentence: test_punch_fix_087 line 532 'Already approved'; B-side wording per spec not separately asserted |
| AC-110 | C | A TestWhoDecidedIt (leave) |
| AC-111 | P | test_expense_birthdays_076 asserts 'Already approved'; no stranger case for expense |
| AC-112 | C | S TestAlreadyDecided |
| AC-113 | C | A test_the_decider_is_named_only_when_it_is_the_named_approver (sentence builder) |
| AC-114 | C | J AC-114: row drops, said once, no second call, badge falls |
| AC-115 | C | A test_the_leave_is_read_with_a_row_lock (lock requested; no parallel run) |
| AC-116 | R | only if measurements force it; not triggered |

### Security, privacy and operations items

| Item | Status | Test or reason |
|---|---|---|
| SEC-1 | C | Server is the gate: X Employee and manager-without-right get nothing and to_review refuses; J client gate; A TestMayReviewFlag |
| SEC-2 | C | J: groups drawn only from approval parts, never my_requests |
| SEC-3 | C | J wire: no decided_as/company/owner in any body; code scan; H: replies are exactly {name,status} |
| SEC-4 | C | H test_a_get_cannot_decide_a_leave_AC30 (real HTTP GET, leave stays Open) + test_security_alv594 |
| SEC-5 | C | J AC-58 hostile text; S decline reason stored escaped |
| SEC-6 | C | X HR of one company / HR with no company on real data, no mock; A engineer's version mocks permitted_companies |
| SEC-7 | C | J: address #approvals, no title write, no storage, no history.state |
| SEC-8 | P | S test_a_refusal_writes_one_line_to_the_real_security_log (shift). Leave and expense refusals: old tests. Known: ALV-391 says security logs are never written on production; not checked there |
| SEC-9 | C | H real GET refused, no-token refused, POST works; S TestOnlyPost |
| SEC-10 | P | S + H stranger refused, same sentence in process. **D1**: not identical over HTTP |
| SEC-11 | C | S raiser and own-approver tests; X |
| SEC-12 | N | **Fails for leave (B2) and over HTTP for shift (D1).** Expense: same sentence by code reading, no stranger probe over HTTP |
| SEC-13 | C | S + H reason 1 to 140, stored escaped |
| SEC-14 | C | S test_the_history_row_names_the_approver (ignore_version=False) |
| SEC-15 | C | J line before the tap; S today-with-punch test; overlap test |
| PRIV-1 | C | X test_the_leave_reason_is_never_in_a_row_or_a_count_call (assert on the captured reply) -- 9 tests |
| PRIV-2 | C | J: quiet rows come only from to_review (can_decide false), no buttons |
| PRIV-3 | C | A balance tests: one number, fails soft, logs the leave id only |
| PRIV-4 | C | S + H reason rules; J 140 box |
| PRIV-5 | C | A test_row_keys_are_exactly_the_agreed_set; H reply has exactly name and status |
| PRIV-6 | C | A + S: company comes from the Employee |
| OPS-1 | C | A TestMayReviewFlag + test_inbox_parts_042: no new count endpoint |
| OPS-2, 11, 20 | C | J: no setInterval/setTimeout in the page code, no Cache-Control set (diff read) |
| OPS-3, 9, 19, 31, 32 | R | **Not run.** Needs a copy of DTC-shaped data on a throwaway stack. Untested control (I will not use real employee data). A 57-statement figure is the engineer's, not mine |
| OPS-4, 12, 21 | C | X + A: server refuses employees on get_inbox and to_review; J client gate |
| OPS-5 | R | No cache is a decision, nothing to assert beyond OPS-2 |
| OPS-6, 13, 25, 28, 36 | R | Release steps: assets.json compare, three-way landing proof, post-deploy checks. Human checklist H3 |
| OPS-7 | C | git diff: no new JS or CSS file (only portal.js, panels.css, templates) |
| OPS-8, 10, 16 | C | J AC-66 (two calls on open); A five rows at most; J See all **fails: D11** |
| OPS-14, 26 | R | Ship server and page together: release step |
| OPS-15, 17, 18 | C | A TestTheQueryCountOfTheApprovalsCalls + one lookup per employee, type and day |
| OPS-22 | C | git diff: no rate_limit added |
| OPS-23 | C | J wire: the existing function names and arguments are used, nothing new |
| OPS-24, 37 | R | Watch Error Log 7 days; rollback by redeploying the previous tag. Human checklist H5, H6 |
| OPS-27 | R | Rollback tag exists: release step |
| OPS-29 | P | I did not run ruff or the static checks; the engineer says it did. Not checked by me |
| OPS-30 | C | A budget tests pass on my stack (old callers BUDGET 25; page call measured) |
| OPS-33 | P | Before: S test_approving_today_leaves_a_punch_and_a_marked_day_alone (synthetic). After release: human check H4 |
| OPS-34 | C | J: cold reload makes no get_nav_counts call |
| OPS-35 | R | Rollout order is Surbhi's |

Count (from my own table): covered 81 AC, partly covered 23, **no test 6 (AC-18, 32, 35, 39, 44, 93)**, release or human step 6 (AC-67, 68, 69, 71, 103, 116). Where a status is **C** but a defect above touches it (AC-27, 38, 100, 101), the defect wins; read the Test column.


## Compliance-impact rows (spec section 10)

Spec section 10, one line each.

| Row | Test | Status |
|---|---|---|
| 10.1 leave description stays unsent | X test_the_leave_reason_is_never_in_a_row_or_a_count_call | covered |
| 10.1 `balance_after` shown, not stored, not in counts | A balance tests, bell test | covered |
| 10.2 server scope on every decide and list; refusals leave a trace | X, S, H; trace only for shift | partly (SEC-8; production logs unproven, ALV-391) |
| 10.2 minimisation: one number, no description, no file name | A, X | covered |
| 10.2 no state change on GET | H (leave, shift, expense, attendance over real HTTP) | covered |
| 10.2 output encoding | J AC-58, S | covered |
| 10.3 new visibility only for the named approver | X, A | covered |
| 10.3 HR outside their companies, the raiser, employees: nothing | X | covered |
| 10.4 no decision automation | nothing to assert; a person presses every button (J wire) | covered by design |
| 10.5 nothing stored | J: no storage, no history.state | covered |
| 10.6 whether log files receive lines on dev and production | not checked | **untested control** |


## Human checklist (not automated)

Run these by hand on the dev stack after it is pushed there (Surbhi's call), or on a local stack. Labels are read from `frame.html` and `portal.js` on this branch. Anything not confirmed on a live screen is marked.

**How to reach Approvals (used in every case below).** Open `https://dev.alvoraa.co/hrms-employee` and sign in. In the left menu, third item, click **Approvals**. (On a phone, the bottom bar shows Home, Attendance, Approvals, Finances.) If the item is missing, the login has nothing to decide and no review right: that is correct for an Employee.

**Setup data.** Dev had no attendance data after August (memory note); sample people only. Ask the System Manager for: (a) an HR Manager login with a Company User Permission, (b) a manager login named as approver on one Open leave, (c) a plain Employee login. If no leave is waiting, sign in as an Employee and apply for one naming the manager.

**H1. Leave approve and decline (real browser).** Who: the manager, portal.
1. Open Approvals (path above). 2. In the "Leave" group, read the row: name, type, dates, days, "balance after N days". 3. Press **Approve** on one row. 4. Press **Decline** on another, type `Not this week` in the box "Why are you declining? ... will read this.", press **Send decline**.
You should see: toasts "Approved. <Name>'s leave is approved." and "Declined. <Name> will see your reason."; both rows leave; the header number falls by two. The leave reason is never on the row.
It is a Fail if: a row stays after a toast, the balance shows "undefined" or "0" for an unpaid leave, or the page shows the leave reason.
Why it matters: this is the money-and-time decision the page exists for.
Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked

**H2. See all (blocked until B3 is fixed).** Who: HR Manager. 1. Open Approvals with 6 or more waiting leaves. 2. At the foot of the Leave group press **See all 6**. You should see: all rows, and "Showing the first N of M" only if there are more than 50. It is a Fail if nothing changes (today's behaviour, B3). Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked

**H3. HR with no company sees an empty attendance list (SEC-6).** Who: System Manager, Desk then portal. 1. Desk `https://dev.alvoraa.co/app/user-permission`: check which HR logins have a **Company** row. 2. Each real HR login must have one. 3. Sign in as one that has none, open Approvals. You should see: no Attendance fixes group, and "Nothing is waiting for you." It is a Fail if a real HR user who should see fixes sees none: add the Company permission, do not change the code. Why it matters: this slice turned a quiet wide-open list into an empty one for a login with no company. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked

**H4. Phone, 360 px, on a real phone.** Who: manager. Open Approvals on the phone (path above, bottom bar). Check: Approve and Decline sit on their own line below the facts, right-aligned, easy to hit with a thumb; **See their month** is hidden on the phone (D3 is about the desktop line); no sideways scroll; the Decline box does not zoom the page when you tap into it. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked

**H5. Keyboard and screen reader.** Tab through the page: every control reachable, a visible focus ring, Esc closes the Decline box. Screen reader: the group titles are read as headings and each pill is read with its count. Not automated: my tests check that the controls are real buttons only. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked

**H6. Release steps (not mine to run).** After a deploy: compare `sites/assets/assets.json` in the sites volume with the image and hard-reload (OPS-6, 13, 25, 28); as HR open Approvals, reload on `#approvals` and stay; as an Employee type `#approvals` and land on Home (OPS-36). For 7 days read Frappe's Error Log for titles holding `inbox`, `get_inbox`, `action_leave`, `decide_expense`, `approvals` (OPS-24). Rollback: redeploy the previous tag with migrations off (OPS-27, 37). Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked

**H7. Performance on DTC-shaped data (OPS-3, 9, 19, 31, 32).** Not run: it needs a throwaway copy of DTC-shaped data and I use synthetic people only. Someone with that copy times `get_nav_counts`, `get_inbox(rows_per_part=5)` and `to_review(limit=100)` as an HR user, p95 over 20 runs, and writes the milliseconds into `07-devops-inputs.md`. Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked

**H8. A shift approved the same day as punches.** After release, with a sample employee who already has a punch today, approve their shift request from Approvals. You should see the row's line "Approving changes their shift from today. Days already marked are not changed.", and the day already marked is unchanged afterwards (OPS-33). Result: [ ] Not run [ ] Pass [ ] Fail [ ] Blocked


## Subtract pass

I read my own output for things to delete. Removed: debug prints and a stray `_server_messages` check from my HTTP file (it matched tracebacks, so it proved nothing); the "stranger sees another approver's leave" half of one persona test, because setting a second approver after insert skips the share Frappe HR makes (it failed for the wrong reason). I did not add a framework, a helper library or a fixture factory; the new files reuse `fixtures_099`, `fixtures_045` and the engineer's `_Corrections` class. The two pinned expected-failure tests and the three failing DOM checks are the smallest way to keep the defects on record. Nothing else removed.

## Parallel work and hygiene

- Bench: my own stack (`t099-*`); the shared `hrlocal-bench` was never used. One run at a time on it. The board row for this test step was in `.claude/work-in-progress.md`; I removed it at the end.
- Worktree and branch: `.claude/worktrees/099-approvals-page`, `slice/099-approvals-page`. Fetched `origin/dev` (360175ed): four new commits, all slice 098 joiner files; none touch my files. I did not rebase them in. Nothing pushed.
- Test leaks: each new Python test cleans up (the persona test that edits an Employee restores it with `addCleanup`).
- Fixtures: synthetic people only (S045, S099). Fixture shape: 099's own shift fixtures have no Shift Assignment, which matches real tenants. **Existing fixture that differs from the tenant:** `test_attendance_correction.person()` carries a note "Real employees have one" about a Shift Assignment. It is not part of 099 and I did not copy it; the same pattern once hid a 100% failure.
- Schema on the stack: this worktree at HEAD 40a7ec4d, plus my two new test files copied in. CRM not installed; `alvoraa_goals` installed by me.
- The engineer's note said a real HTTP GET on `decide_shift_request` was not run (their gap 4). It is run now: refused, request stays Draft.
- Cleanup of the stack: done at the end (see the last line of this file).


## Re-test after fix round 1

Code: branch `slice/099-approvals-page` at 63b63098 (engineer's fixes dca3a354, notes 63b63098), which sits on origin/dev 2d679dd4. **What came in from dev since my first round:** four slice ALV-592 commits (70e5702c, 9c004019, 34183115, 2d679dd4: payslip sharing; they touch `hr_api.py`, `pay_api.py`, `hooks.py`, `portal.js`, `org-settings.html`, `pay.html` and add `payslip_sharing.py`). They were already underneath the engineer's commits; I ran their new test module too. Fresh stack (`t099-*`, same image, schema from this worktree, CRM not installed), removed at the end.

### Verdict now: PASS WITH GAPS

B1, B2, B3, D1, D3, D4 are fixed and proven. D7 is partly restored. No P0, no P1 left. What remains is in "Still open" below.

### Each claim, checked

| Claim | Result | How I checked |
|---|---|---|
| **B1** the test was wrong; Home has no `balance_after` | **Confirmed.** `test_home_076` now: batch 1 "Ran 6 ... OK", batch 2 "Ran 18 ... OK". The new check is still strict (set equality minus the one key), so an extra key would still fail it. | Ran it |
| **B2** one sentence for missing, decided, cancelled and wrong approver | **Confirmed over real HTTP, byte for byte.** New test `test_the_walk_...byte_for_byte_alike_AC93_AC108`: a stranger POSTs four ids for leave (open-but-not-theirs, decided, cancelled, missing) and four for shift. Status 403 for all eight; the whole JSON body is identical inside each kind. Only three things are removed before comparing, and only these: the traceback (`exc`, `_exc_source`; Frappe sends it only in developer mode or under test) and the random `__frappe_exc_id` on each message. The old tests D1 and D2 (the pinned defects) now pass as normal tests: "Ran 14 tests ... OK". | Ran it. **Proven:** break 1 (let Frappe's "not found" message through) and break 2 (give the existing-id branch its old "Only x@... can action this request - ... S099Emp" sentence) each make the new test fail. |
| HR-only sentences reach only HR / System Manager | **Confirmed by reading the code**, not run: `hr = {HR Manager, HR User, System Manager} & roles` guards the "Leave Without Pay ... decided by HR" and "No leave approver is set for <name>" sentences. | Read |
| **D1** shift unknown name | **Fixed**, same test (shift half) and `test_D1_...` pass. | Ran it |
| **B3** See all | **Fixed.** The six checks (leave 3, attendance 3) pass; with the line put back they fail (3 failed). | Ran it, Proven |
| **D3** 44 px | **Measured in a real browser: fixed.** Headless Chrome, 360 px wide: "See their month" is **104 x 44** (was 104 x 21), all five of them; "View bill" 54 x 44; Approve, Decline, Open, Read 96 x 44; no sideways scroll (360 = 360). At 1280 px: buttons 34 high, as before. A new CSS-source check also fails when the rule is deleted. | Ran it (Chrome) |
| **D4** exact badge, floor header, "Showing the first 100 of 130" | **Confirmed.** With 130 fixes and 100 rows from `to_review`: badge 131 before and after opening; header "101 waiting for you."; the group says "Showing the first 100 of 130". I added a **cold reload on #approvals** case (the badge number comes from a different call there): badge stays 130 and the line shows. Both fail if `apUnseen()` returns 0 (4 checks failed). | Ran it, Proven |
| **D7** ALV-509 | **Judged: better, still weaker than it needs to be, so I closed the gap.** See below. | Ran it (Chrome), read |

### D7: is the new check as strong as the layout allows?

What the real layout does (measured in Chrome from the real page). On a laptop the first line reads "Meera Joshi . Forgot to punch out . Monday 30 November 2026" and the second line starts with the note. On a 360 px phone the first line is "Meera Joshi . Forgot to punch out" and the second line **starts with the day** ("Monday 30 November 2026 . I left at 6:15 pm ...").

The engineer's new check reads `textContent`. jsdom has no layout and `textContent` includes hidden text, so it passes whether or not the phone rule works. Its first half (exact first line) is only true on a laptop. Its second half proves the day span exists first in the second line, not that it is shown. So it cannot catch a broken phone rule. The old ALV-509 promise (the day comes first) is not restored; the approved prototype puts the person first, which Surbhi still has to confirm.

I added one check in `portal_approvals_099_test.js` on the CSS source (day hidden in line two by default; under 420 px the first-line copy is hidden and the second-line copy shown). It fails when the phone rule is removed (Proven). That is as far as jsdom can go; the Chrome measurement above is the real proof and is a human or browser-run step, not an automated one.

### What I re-ran

| Module (own stack) | Result |
|---|---|
| test_approvals_http_099 (14, one new) | OK |
| test_approvals_099 | 26 OK |
| test_shift_decide_099 | 22 OK |
| test_approvals_personas_099 | 7 OK + 2 OK |
| test_home_076 | 6 OK + 18 OK |
| test_security_alv594 | OK |
| test_browser_call_args_045, test_leave_permissions, test_leave_063_rules (callers of `action_leave`) | 6, 12, 43 OK |
| test_portal_security_010 | 45 OK + 5 OK |
| test_payslip_sharing_alv592 (new on dev, touches `hr_api.py`) | 13 OK + 2 OK |
| DOM suite, whole: `node scripts/run_dom_tests.js` | **44 run, 0 not run, 0 failed** |
| `portal_approvals_099_test.js` alone | 116 passed, 0 failed (was 112 with 3 failing on purpose) |

**Not run, and why (my call):** `test_attendance_correction` and `test_inbox_parts_042`. The fix round changed only `hr_api.py` (`action_leave`, `decide_shift_request`), one CSS line, `portal.js` and tests; it did not touch `attendance_correction.py` or `inbox_api.py` (`git diff b7809f49 63b63098 --stat`), and neither module calls the two changed functions. Both passed in full in round one (167 and 32 tests). Not run: the whole `alvoraa_portal` suite (CI runs it).

### Still open (gaps, none blocks)

1. D5 (P2 test debt): the engineer's `test_the_page_call_skips_the_attendance_read` is still hollow. My replacement in the personas file guards the rule. Delete the old one when convenient.
2. D7: Surbhi to confirm that "person first" replaces ALV-509 "day first". Phone behaviour is proven by Chrome measurement and a CSS-source check, not by a behavioural test.
3. D8, D9 (P4): the 420 px breakpoint and the 28 px and 20 px desktop decline buttons are unchanged.
4. D10: confirm every real HR login has a Company User Permission before release (not checkable here).
5. New, P4 (read, not run): for a caller with an HR role who is not the approver, `action_leave` still says "Leave Without Pay for <employee name> is decided by HR..." or "No leave approver is set for <employee name>". Any HR User, in any company, can learn an employee's name by guessing a leave id. That is the same exposure HR already has by role, and it follows the spec's "HR-only sentences". Say so if that is not intended. A smaller trade-off: HR who are not the approver are no longer told who the approver is.
6. No test: AC-18, 32, 35, 39, 44 (unchanged from round one). Release and human steps (H1 to H8 above) are unchanged; H2 (See all) can now be run.
7. Untested controls unchanged: DTC-copy timings (OPS-3, 9, 19, 31, 32), the landing proof, the 7-day Error Log watch, rollback.
8. Test debt of mine, intentional: the new walk test strips `exc`, `_exc_source` and `__frappe_exc_id`. On a site in developer mode the traceback differs for a missing id (it is raised inside an `except`); the dev tenant's setting was not checked.
