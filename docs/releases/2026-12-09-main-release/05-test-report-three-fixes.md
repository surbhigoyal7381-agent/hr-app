# Test report: ALV-625, ALV-626, ALV-627

**Verdict: Pass.** No P0 or P1 found. Four small points for the engineer and her are under "Known defects" (all P3 or P4).

Tested: worktree `.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`. Code under test = `5dbb6eb5` plus `95fffc89` (Hindi row corrections, which came in on the branch while I worked; it touches only `hi.csv`). My tests are commit `678a1762` plus one small later edit (the note-count filter, see "Fixture notes"), committed with this report. Nothing pushed, deployed or migrated.

## What I ran on, and what I did not touch

- Own stack, own network: `alv625-bench`, `alv625-db`, `alv625-redis`, network `alv625net`, volume `alv625-sites`. Image `alvoraa-app:dev-52f54cf` (Frappe 16.35, ERPNext 16.36); `alvoraa_portal`, `alvoraa_goals` and `hrms` mounted from this worktree. Built the CI way: `bench new-site test_site`, then install erpnext, hrms, alvoraa_portal, alvoraa_goals, crm; `allow_tests`, `throttle_user_limit 1000`. Schema therefore came from this worktree's code.
- Second site `hrms_test_site` (erpnext + hrms only) built the way CI builds its hrms job.
- Not touched: `vid100-*`, `hrlocal-*`, `attx-*`, `e2e603-*`, `alv095-*`, `recruitment-ai-*`. (Docker had no free address pool, so I made the network with an explicit subnet, 10.211.7.0/24.)
- One run at a time in my own stack.

## Numbers I ran myself

| Run | Result |
|---|---|
| Baseline at HEAD before adding tests: `test_advance_hr_payroll_095` 23, `test_advance_qa_095` 49 (+2 in its second batch), `test_advance_rules_095` 34 (+9), `test_advance_access_095` 27, `test_leaver_report_089` 47, `test_leaver_report_089_qa` 10, `test_slice_100_documents` 52 (+1). Both batch summaries read. | all OK (49-test module reports 1 expected failure, as designed) |
| My new tests: `test_alv625_626_deduction` 18, `test_alv627_also_on_positions` 8, `test_alv625_627_js` 10 | 36 of 36 pass |
| Whole `alvoraa_portal` app, CI's own six parts (`scripts/ci_test_part.py --parts 6`), one after another, `CI=true` | Part 1: 1799, 0 failing. Part 2: 1066, **9 failing**. Part 3: 391, 0. Part 4: 1709, 0. Part 5: 472, 0. Part 6: 1111, 0. Total **6548 run, 9 failed**. My new tests are inside these parts. |
| The 9 failures | All in `test_held_day_085` and `test_held_gaps_085`: "the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py". My stack mounts only the three apps, not the repo's `scripts/` folder (CI reads it from `GITHUB_WORKSPACE`). Copied that one file into my container and re-ran both modules: 45 + 6 tests (+1) OK. **Unrelated to the three fixes; a gap in my stack, not in the code.** |
| `hrms` on the CI-style `hrms_test_site`: doctype `Employee Advance` 15, `Expense Claim` 28 | all OK |
| `node scripts/run_dom_tests.js` | 49 run, 0 not run, 0 failed |

**Not run (said plainly):**
- `bench run-tests --app hrms` as a whole. Only the two doctypes above ran. CI's other four hrms doctypes (Leave Encashment, Gratuity, Full and Final Statement, Salary Withholding) and the rest of hrms were **not run**.
- I also tried `--doctype "Employee Advance"` and `"Additional Salary"` on the long-lived `test_site` after the whole portal suite had run on it: both stop at discovery with "Year start date or end date is overlapping ... Fiscal Year TEST-2025-2026". That is leftover state on that site from the portal suite, not from this change; I did not chase it. The clean-site run above is the one to read.
- Not run with a payroll-made slip (see gaps).

Static checks (the CI list): `check_api_paths --max 0`, `check_app_integrity` (1481 checks with a bench path), `check_design_system`, `check_portal_handlers`, `check_portal_trays --static`, `check_undefined_js`, `check_rating_bands`, `check_tag_balance`, `check_brand_spelling` (+ self-test), `check_scope_traps` (+ self-test), `check_portal_assets_gate`, `check_preview_flag`, `check_no_demo_passwords`, `check_nginx_conf`, `check_email_template_overrides`, `check_min_app_version`: all OK. `check_event_refusals.sh --self-test` shows 4 of 5 on this Mac (`date -d` is GNU only) and 5 of 5 inside the Linux container. Ruff 0.6.9 (the pinned version; CI's ruff steps are non-blocking): no F-class finding on any changed line; the existing backlog is untouched. Not run: gitleaks, semgrep, tracked-key check (need tools I did not have).

## Acceptance coverage

| Fix | Behaviour | Test(s) in `test_alv625_626_deduction.py` unless stated | Result |
|---|---|---|---|
| 625 | Slip this month, no flag: `needs_confirm`, writes nothing | `test_a_slip_for_this_month_asks_first_and_writes_nothing_at_all` (counts Additional Salary rows, comments, the request's `modified` and its deduction link, before and after) | pass |
| 625 | Loan wording ("one EMI short", "still show that month as paid") | `test_for_a_loan_the_message...` | pass |
| 625 | Slip for next month warns | `test_a_slip_for_next_month_warns_too` | pass |
| 625 | Confirmed: one row, one timeline note, no name or amount in it; works on a **submitted** request | `test_confirmed_makes_exactly_one_row...` | pass. **`add_comment` on a submitted request works** (one Info comment found). |
| 625 | Confirm twice: one row | `test_confirming_twice...` | pass |
| 625 | **Past month: `confirmed` never overrides** (1, "1", True, 5) | `test_the_flag_never_gets_past_a_slip_for_an_earlier_month`; HTTP `test_625_over_http_the_flag_cannot_override_a_past_month` | pass |
| 625 | No slip / draft / cancelled / colleague's slip: no warning | `test_no_slip_a_draft_a_cancelled_one_and_somebody_elses_do_not_warn` | pass |
| 625 | Confirmed call re-runs every check (HR User, loan approver, colleague, borrower; unapproved; loan without documents; second-row stop) | `test_the_confirmed_call_runs_every_check_again`, `test_a_live_row...` | pass |
| 625 | Over HTTP as HR: POST, CSRF, `message` = `{needs_confirm, slip, message}`, `no-store`, nothing written; only a number reading as 1 confirms ("0", "", "true", "yes", "abc" do not) | `test_625_over_http_the_reply_is_needs_confirm...` | pass |
| 625 | Desk JS sends `confirmed:0`, a `needs_confirm` reply opens "This month's salary slip is already submitted" with **Go back** primary and **Create anyway** second; Go back sends nothing; Create anyway is the only thing sending `confirmed:1`; argument names match the server | `test_alv625_627_js.py` (run in node) | pass |
| 626 | Override refuses an advance (logged) and a loan (old refusal, unchanged); a request with no kind still builds the stock row, which is not saved | `test_the_stock_button_is_refused...` | pass |
| 626 | Browser cannot leave out or change the kind | `test_a_browser_cannot_talk_its_way_round...` (4 lies) | pass |
| 626 | Stock route over HTTP as HR, borrower, guest; hook is registered | `test_626_over_http_...`, `test_626_the_override_is_the_registered_one` | pass |
| 626 | Live row pointing at the request stops a second one, is named in the message, is logged (once, rule `ALV-626`, only user/endpoint/doctype/name/rule); `confirmed=1` and a slip do not get past it | `test_a_live_row_that_points_at_the_request...` | pass |
| 626 | Draft blocks; cancelled, disabled, and another request's row do not | `test_a_draft_row_blocks...` | pass |
| 626 | Real `security.log` file got the lines | read `sites/test_site/logs/security.log` after the runs: 94 `ALV-626` lines, fields as above | ran it |
| 627 | Key lists exactly the overlap, names only (no value, no person) | `test_alv627_also_on_positions.py::test_it_lists_exactly_the_overlap_and_only_names` | pass |
| 627 | Positions ticks a field the manager is not shown: not named; nothing personal shown: `[]` | `test_a_field_positions_opens...`, `test_nothing_personal_shown...` | pass |
| 627 | HR User and HR Manager get `[]` (and `personal == {}`); skip-level, colleague and another company's HR are refused outright | `test_who_gets_a_list` | pass |
| 627 | Leaver gets `[]`; a private field the access log could not record is not named either | `test_a_person_who_has_left...`, `test_a_private_field_the_log...` | pass |
| 627 | At most three | `test_at_most_three...` | pass, but see defect 3 |
| 627 | Queries do not grow with team size | `test_the_query_count_...`: **23 queries for a team of 3, 23 for a team of 21, 23 with nothing ticked on Positions** (so the new key adds no query; the default is already cached) | pass |
| 627 | Three sentences, Hindi rows exact, unknown field never drawn, leaver draws nothing, old sentence gone (the real `lvPersonal` run in node) | `test_alv625_627_js.py::TestAlv627TheCardSentence` | pass |

## The money questions you asked

- **Who can call `create_advance_deduction` at all, and does `confirmed` add power?** Over real HTTP with real sign-ins, only the HR Manager of that request's company can; each of these was refused, with and without the flag: the borrower, a colleague, HR User, the line manager, the loan approver, another company's HR Manager, a guest. A GET is refused. So a browser cannot skip the warning unless the person at it is already that HR Manager, and that person can already insert an Additional Salary by hand (the test does exactly that and it succeeds). **The flag adds no power. It is a prompt on the normal path, not a guard.** Past month stays refused whatever is sent.
- **Draft counts as a live row: is that right?** Yes, keep it. A draft takes no money today, but it can be submitted later and then the money comes off twice. Blocking is the safe side. The only problem is the wording (defect 1).
- **Nothing written on the `needs_confirm` path:** proved by counts, not by the reply (see table).
- **`add_comment` on a submitted request:** works.
- **Unknown or missing `name` on the stock route:** the engineer's reading holds. It is not refused; the stock code then fails with a `TypeError` (as before) and **writes nothing** (0 rows changed, ran it).

## Pin tests: do they fail without the fix? (Proven)

Done in-process, from a script on stdin, no repo file edited, committed first. Each row: the fix switched off, which test went red, and why.

| Fix switched off | Red tests (reason) |
|---|---|
| 625 no warning (`needs_confirm` block off) | warns-and-writes-nothing, loan wording, next month, confirmed-makes-one-row, HTTP reply (no `needs_confirm` key) |
| 625 flag ignored (always warns) | confirmed-makes-one-row, confirm-twice, HTTP (never creates) |
| 625 **flag overrides the past month** | `the_flag_never_gets_past...`, HTTP past-month (a 200 and a row were made) |
| 625 warning path writes a comment | warns-and-writes-nothing, loan wording (state changed) |
| 625 HTTP wrapper drops `confirmed` | HTTP reply test |
| 625 HTTP default `confirmed=1` | HTTP reply test (no `needs_confirm`) |
| 626 override allows a kind | the 4 "talk its way round" cases, stock refusal, HTTP stock route |
| 626 override not logged (plain throw) | stock refusal, HTTP stock route (log line missing) |
| 626 second-row stop removed | live-row test, draft test |
| 626 second-row stop not logged | live-row test |
| 626 drafts do not count | draft test |
| 627 key always empty | exactly-the-overlap, at-most-three, who-gets-a-list |
| 627 key leaks Positions' own setting | exactly-the-overlap, field-not-shown, log-failure case |
| 627 missing-key branch removed (JS) | three sentences, Hindi |
| 627 old "Only you and HR" sentence restored (JS) | 4 tests |
| 627 names an unlabelled field (JS) | unknown-field test, three sentences |
| Desk: stock button kept | stock-button test |
| Desk: Create anyway sends 0 | create-anyway test |
| Desk: Create anyway made the main button | dialog test |
| Desk: `confirmed` argument dropped | 3 tests, incl. argument names |

Two switch-offs stayed green: the `[:3]` slice cannot be broken (see defect 3), and removing the `if personal:` gate changes nothing, because the `f in personal` filter already gives `[]` (defect 3). The first run of the 627 variants hit "QueueOverloaded" (my site has no worker and the job queue passed 550, which is not a code fault); I emptied my own redis queue and re-ran them before reading them.

## Fixture notes (said loudly)

- **The Salary Slip fixture is hand-inserted** (as the existing `_slip` is): `create_deduction` reads only `employee`, `docstatus`, `start_date`, `end_date`. A slip made by the payroll run would be the honest control. I tried; it needs a fiscal year, holiday list and a structure assignment from 2020 that the fixture company lacks, so I dropped it. **Gap: on the hand-test list.**
- A request with no kind cannot be inserted in a company with a policy (the app refuses), so that fixture inserts a normal request and clears the kind, as an old Desk-made request would be.
- The existing `test_advance_hr_payroll_095` amend test leaves three plain Additional Salary rows on the fixture employee. My counts filter to the two deduction components so they do not depend on it (P4, not mine).
- My 627 `tearDown` first wiped the fixture employee's date of birth and broke the next run's setup; fixed to put back the saved values.

## Known defects

1. **P3, wording.** The second-row refusal says "Leave it, or cancel it first". A draft row cannot be cancelled, it has to be deleted, and a stray draft is exactly what this case is about. Suggest: "...Leave it, or cancel it (or delete it, if it is a draft) first."
2. **P3, by design, recorded by a test.** The other direction is open: after Create deduction, HR can still type an Additional Salary pointing at the request (nothing validates the Additional Salary side). `test_the_other_direction_is_NOT_closed...` pins this as it is today, so closing it later makes that test fail on purpose. Existing double rows are not fixed (no patch, by decision).
3. **P4.** `[:3]` in `get_employee_scorecard` cannot trigger: the two allow-lists overlap in at most three fields. A test pins that overlap at three or fewer, so it will tell you if someone adds a fourth. The `if personal:` gate is redundant for the same reason.
4. **P4 (unchanged from before).** An unknown or missing name through the stock route ends in a `TypeError` (a server error), not a clean refusal. Nothing is written.

## What a person must still check (not automated)

Only on a **dev** site, with a real submitted slip and a real advance. Walk it as HR Manager at Desk `https://dev.alvoraa.co/app/employee-advance`. Full step-by-step cases in the usual format are still to be written once she approves the wording; the points that cannot be automated are:
- The stock "Deduction from Salary" button really is gone on a submitted advance, and still there on an old request with no kind (depends on handler order in the browser; the logic is tested, the order is not).
- The dialog looks right and "Go back" is the easy choice; wording read by a person, including the Hindi rows by a Hindi reader.
- The manager card sentence at 360 px and 200% zoom, both directions (tick then untick on Positions).
- A slip made by the payroll run trips the warning.
- Untested control: DTC's payroll days and whether DTC uses advances with expense claims (part-payment goes away).

## Teardown

Stopped and removed `alv625-bench`, `alv625-db`, `alv625-redis`, network `alv625net`, volume `alv625-sites`. No other container touched.
