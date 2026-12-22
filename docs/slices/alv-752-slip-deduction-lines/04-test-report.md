# ALV-752 - test report (slip shows Basic for the whole month, each pay loss as its own line)

Test step, 22 Dec 2026, by the test engineer. Local only. Nothing pushed, nothing deployed, no dev or production touched.
Risk tier 1 (pay). Worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`, branch
`slice/alv-752-double-deduction-column`, build tip `df5c308b` on origin/dev `81186b6c`. My own commits on top add test
files only (see the end).

Labels: **Ran it** = I ran the command and read the output. **Proven** = I watched it fail without the fix and pass
with it. **Inference** = follows from something I ran (I say what). **Not checked** = I did not look.

## Verdict: FAIL (fix three things, then it is close)

Bad news first.

| # | What | Rank | Status |
|---|---|---|---|
| D1 | **Proven:** an existing CI test now fails because of this change (passes on base: 50 tests OK): `test_portal_security_010` `TestSec16IgnorePermissionsCeiling.test_sec16_ignore_permissions_does_not_grow` says `3 not less than or equal to 2 : alvoraa_portal/payroll_slip.py`. The new `make_line_components` adds a third `ignore_permissions` word to `payroll_slip.py`, and that file's ceiling is 2. The implementation notes say "no new `ignore_permissions` call"; the test says otherwise. | **P1 (CI is red)** | Ran it (fresh CI-style site, part 4). Base has 2 (`git show 81186b6c:...payroll_slip.py`, counted: 2). |
| D2 | Net is **not** identical to the paisa when the salary structure has a deduction that reads Basic. Test structure: Provident Fund = 12% of Basic. Draft with 3 absent days: before this change Net 35,712.00, after 35,340.00 (PF 3,348.00 became 3,720.00). Owner answer 5 holds only when no other pay formula reads Basic. DTC's real structure was never read (the engineer says so). | **P1 for switch-on** (P2 for local) | Ran it. Needs the owner's decision or a look at DTC's real structure. |
| D3 | A person with **no attendance record all month**: draft Net is **-31,000.00** (base: 0.00), and the slip cannot be submitted. Cause: Frappe drops the Basic row when it is worth 0 and the component has "Remove if zero valued"; the code still holds the dropped row, writes the 31,000 "Days Not On Payroll" line, and Basic never comes back. The base commit submitted this slip at Net 0.00. | **P2** (a slip that used to submit now refuses; money is not overpaid, so it fails safe) | Ran it, against base and tip, same slip. |
| D4 | An absent day that also carries the 11 AM quarter (HR marks a one-punch day Absent and the punch is inside the late window) makes "Short Hours Deduction" **negative** (-258.33 on a 31,000 Basic). The slip writes the absolute value, so the draft Net is 29,450.01 where the old way gives 29,966.67 (out by twice the negative figure). Not seen on real data. Reachable by the rules [inference from reading `evaluate_day`: a day marked absent with one punch can still meet the late window]. | **P2** (low chance) | Ran it. Whether submit then refuses: inference (the lines no longer match the month), I did not run the submit. |
| D5 | The salary report's "Basic shown" and its line columns describe a whole-month slip. For a part-month or two-month range the report shows figures no slip carries (the slip stays prorated with no lines). The report's own footnote says "for a whole month". Net still agrees. | P3 | Ran it. |
| D6 | Owner answer 7 (one lump line on a two-month slip) is **not built**, as the engineer said. Such a slip pays exactly what the base commit paid and carries no new line. | scope gap, P3 | Ran it (same slip through base and tip: Net 27,383.33 both). |

What is good: the main promise holds in 11 of 12 awkward shapes, the company-without-rules proof is strong, the
fail-closed checks work, and a refused slip does not stop the rest of a payroll run.

## Answers 1 to 8, one by one

| # | Owner answer | Covered by | Result |
|---|---|---|---|
| 1 | Ordinary absence is a deduction line "Absence" | engineer `test_absent_days_are_an_absence_line`; my 12-shape test | Pass |
| 2 | Held days: "Held Days (Not Paid Yet)" | engineer `test_held_days_are_a_line_named...`; my "everything" and many-small-lines shapes | Pass |
| 3 | Joiners and leavers: "Days Not On Payroll" | engineer joiner and leaver tests; mine: joiner on the last day, leaver on day 1 | Pass. **Fails for nobody-present-all-month (D3)** |
| 4 | Extra leave credit is an earning "Leave Encashment" | engineer test; my shape "leave credit larger than the month's leave" | Pass. On a site that already has its own "Leave Encashment" component with "Depends on Payment Days" ticked (the Frappe default for a new component), the slip is refused with a message naming it: Not checked against DTC's real component. |
| 5 | Net identical to the paisa | 12 shapes through the base commit's own code and through the branch's | **11 of 12 identical. Fails: D3, and D2 (formula on Basic)** |
| 6 | Same code path for any company with a rule set | The code asks `rule_set_for(company)` and names no company (I grepped the diff for DTC, Grace, L067: nothing). I ran one rule-set company (L067 Slip Co). | Inference only. Not run on a second rule-set company. |
| 7 | Two-month slip: one lump line | Not built. My test pins that the slip pays what base paid, shows no line, and submits | **Not built (D6)** |
| 8 | Counsel reviews before DTC switch-on | A process step, not testable | Untested control. Stays on the human list. |

## What I ran

All inside container `a188-bench` (database `a188-db`, redis `a188-redis`). `bench run-tests` prints two batch
summaries; I read both and give both.

### The engineer's module, then mine
* `bench --site fresh748.localhost run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_slip_attendance_lines_alv752`: **28 tests, OK** (ran it, 41 s). Site `fresh748.localhost` has been used by many test runs; its schema is this branch's.
* My new module `test_slip_attendance_lines_alv752_qa.py`: **23 tests (3 in the first batch, 20 in the second); 18 pass, 5 fail on purpose.** The five are the defects D2, D3 and D4 (three tests for D4 and D3 by name below). Same result on a freshly built CI-style site (`test_site6`, part 6 of the CI split): 3 failing + 2 errors, the same five names.

| My test | What it proves | Result |
|---|---|---|
| `test_net_is_the_old_price_and_basic_less_lines_is_basic_earned_in_every_shape` | 12 shapes: 28, 30, 31-day months; odd Basic 17,333 and 9,999.99; many small lines; every line present; loss larger than Basic; nobody present; joiner on the last day; leaver on day 1; credit larger than leave. Net equals Frappe's own formula `Basic x payment days / working days`, Basic is shown whole, and Basic shown - lines + credit = Basic earned **to the paisa** | 11 shapes pass, **nobody-present fails (D3)** |
| `test_a_slip_for_every_shape_can_be_submitted` | each shape submits at the old Net | same: only nobody-present fails. The "loss larger than Basic" shape is skipped because the base commit also refuses it ("Grooming marks changed", proven on base) |
| `test_three_saves_with_the_same_month_write_nothing_new_and_stack_nothing` | 3 re-saves: no new Additional Salary record, one live record per line | Pass |
| `test_a_loss_that_goes_away_removes_its_line_and_the_pay_follows` | lower the figure (stands for a punch fix, an approved leave, an approved waive-off): line and live record go; Net follows | Pass |
| `test_doubling_never_exceeds_the_loss_on_the_day` | 90 day shapes (absent or worked, bands 0-4 doubled, 0-8 quarters waived): Double Deduction is never more than the day's loss and never negative | Pass |
| `test_each_wrong_component_blocks_submit_names_person_and_component` | disabled, "Depends on Payment Days" ticked, wrong type: draft keeps the old Net, submit refused, message names "Absence" and the person | Pass |
| `test_a_missing_component_is_named`, `test_a_component_not_needed_this_month_blocks_nothing` | a missing component is named; four wrong components not needed that month block nothing | Pass |
| `test_a_hand_edited_draft_is_never_submitted_at_the_wrong_pay` | Basic raised by hand, a line lowered, a line deleted between draft and submit: refused or submitted at exactly the right Net | Pass (see the note on this test below) |
| `test_a_plain_company_slip_is_the_same_as_the_base_commit_makes_it` + two more | **company with no rule set**: three people (full month, joiner mid-month, leaver mid-month): every earnings and deductions row, every amount, Net, Gross, payment days, working days, absent days are equal to the slip made with the branch's hook switched off (which is what the base commit does for such a company); no Additional Salary written; none of the eight line names appears; the slip submits without the new check looking at attendance | Pass |
| `test_a_structure_with_no_basic_like_row_is_priced_as_before_and_shows_no_lines` | structure with two earnings (60% and 40% of base), no row equal to Basic: priced as before, no lines, submits. **Silent: HR gets no note that the feature did not apply.** | Pass |
| `test_a_second_earning_that_depends_on_payment_days_stays_prorated_and_net_is_unchanged` | a house-rent row (40% of base, depends on payment days) stays prorated by payment days | Pass |
| `test_a_deduction_that_is_a_share_of_basic_NET_MOVES` | PF at 12% of Basic | **Fails (D2)** |
| `test_summary_figures_are_never_negative`, `test_the_slip_still_pays_the_old_net_and_can_be_submitted` | absent day with an 11 AM quarter | **Both fail (D4)** |
| `test_payroll_entry_creates_the_slips_with_lines_and_a_refused_slip_does_not_stop_the_rest` | Payroll Entry (bulk) path: two slips made; the one that needs a disabled component stays a draft, the other is submitted | Pass |
| `test_cancel_and_amend_keep_one_live_set_of_lines_and_the_same_pay` | submit, cancel, amend: the same two live records, same Net, amended slip submits | Pass |
| `test_who_can_write_the_lines_and_the_components` | a user with only the Employee role cannot create, write or delete Additional Salary, Salary Component or Salary Slip. An HR User can create and write all three (Frappe's own rights, unchanged) | Pass |
| `test_a_line_typed_by_hand_for_an_engine_component_is_honoured_as_hr_typed_it` | HR types a 5,000 Additional Salary on "Absence": Net falls by exactly 5,000 and the engine line is untouched | Pass |
| `test_a_part_month_slip_carries_no_lines_and_the_report_net_still_agrees` | 15-day slip: Basic prorated, no line, submits; report Net equals slip Net | Pass (D5 is the report columns) |
| `test_a_slip_over_two_months_pays_the_old_net_carries_no_line_and_submits` | answer 7 not built: Net 27,383.33 as base, no line, submits | Pass |

**A note on the tamper test.** It passes even with the new submit check removed (I proved that below). The reason:
Frappe prices the slip again as it is submitted, so a hand-edited Basic or line is overwritten before the check sees it.
So the check guards other things (a live line the slip does not carry, a cancelled line, Basic prorated again, a
changed figure), and the engineer's own four tests prove those. My test only says "never submitted wrong".

### Real base-against-branch comparison (not part of the suite, ran it)
I loaded the base commit's `payroll_slip.py` as a second module and priced the same 12 shapes through each
(`BASEMOD` swap, one container, same site, same data). **Net after the change equals Net before the change in 11
of 12 shapes**, including 28, 30 and 31-day months, odd Basic, many small lines, every line present, loss larger than
Basic (-31,000.00 both: the base commit also gives a negative Net there), joiner and leaver. The twelfth is D3 (tip
-31,000.00, base 0.00). Gross differs on purpose (it now shows whole Basic).

### Mutation checks (each break applied in memory, the repo untouched; I watched the named test fail)
Each is the same test run with and without the break (`/tmp/mut.py` inside the container; no repo file edited).

| Break | Test | Without break | With break |
|---|---|---|---|
| none (control) | `...every_shape` | fails only on nobody-present (D3) | - |
| the whole feature switched off | `...every_shape` | - | **fails, 11 shapes** |
| second `calculate_net_pay` removed (Basic stays prorated) | `...every_shape` | - | **fails, 11 shapes** |
| old line never cancelled | `test_a_loss_that_goes_away...` | passes | **fails** |
| component problems ignored | `test_each_wrong_component_blocks_submit...` | passes | **fails** |
| new submit check removed | `test_each_wrong_component_blocks_submit...` | passes | **fails** |
| new submit check removed | `test_payroll_entry_creates_the_slips...` | passes | **fails** |
| new submit check removed | tamper test | passes | **still passes** (explained above: not a gap in the code, a limit of the test) |
| company with no rules treated as a rule-set company | `test_a_plain_company_slip_is_the_same...` | passes | **fails** |

The engineer's own five mutation checks (notes, section "Mutation checks") I did not repeat.

### Two loose ends, against the base commit
I swapped the six source files the change touches back to `81186b6c` (`git checkout 81186b6c -- <six paths>`, the
tests' three branch-only files moved aside), deleted this site's cached hook list in my own redis, ran, then put every
file back with `git checkout HEAD -- <the same paths>`. `git status` after: clean.

| Module | On base `81186b6c` | On the branch |
|---|---|---|
| `test_attendance_waiver_188_qa` | **38 tests, 1 error**: `test_the_approver_list_never_shows_another_company_and_a_non_approver_gets_no_rows`, MySQL 1054 `Unknown column 'designation'` | **38 tests, 1 error, the same one** (ran it twice) |
| `test_held_day_085` | **52 tests, OK, 124 s** (includes `test_f2_administrator_is_not_the_machine...`) | **52 tests, OK, 123 s** |

So: the waiver error is **there on the base too**, not caused by this change. It is a site schema gap (the site's table has no `designation` column; the code asks for it). The 88-minute hang **did not repeat**, on base or on the branch. Cause not determined; I think it was the machine being busy at the time ([ASSUMPTION], not proven).

### Performance (ran it, `fresh748.localhost`, one slip, 30 days, 27 with records, 3 reds, 4 repeats)
Queries counted on `Database.sql`; times are wall clock on a shared, busy machine so read them as rough.

| | Base | Branch | Change |
|---|---|---|---|
| Insert, SQL queries | 145 | 192 | +47 (+32%) |
| Re-save, SQL queries | 119 | 136 | +17 (+14%) |
| Insert time (steady runs) | 0.26 to 0.46 s | 0.45 to 0.49 s | about +0.1 to 0.2 s |
| Re-save time (steady runs) | 0.23 to 0.29 s | 0.31 to 0.35 s | about +0.06 s |

Estimate for 500 slips (inference from the above): about +50 to +100 s more for slip creation, so roughly 3 to 4 minutes
for the whole run where the base takes about 3. Payroll Entry makes slips in the background above 30 slips, so no
user waits on it. There is no payroll number in `.claude/context/nfr-budget.md` to measure against. One first-run
outlier of 4.8 s was machine noise (the next three runs were 0.7 to 1.0 s).

### Permissions and `ignore_permissions` (ran it, read the diff)
* No new whitelisted endpoint (grepped the diff).
* One new `ignore_permissions=True`: `make_line_components`, which runs at install and migrate as Administrator. **It is the cause of D1.** Since install and migrate already run as Administrator, the word can simply go (the test file's own comment says no file gets a new bypass without a reason).
* The Additional Salary writes use the existing `_set_additional_salary` (already there for Red Value); it now runs up to eight times a save.
* An Employee-only user cannot touch these records; an HR User can, as Frappe intends. The slip hook writes as whoever saves the slip, so HR's rights are the gate. Proven by `test_who_can_write_the_lines_and_the_components`.

### Static checks (ran it)
Inside the container, from a folder that links the four app folders so the scripts find their paths, with the bench's Python 3.14:
`check_api_paths.py --max 0` OK; `check_app_integrity.py` **1,659 checks OK**; `check_brand_spelling.py`, `check_email_template_overrides.py`, `check_no_demo_passwords.py`, `check_tag_balance.py` OK; `check_scope_traps.py` **OK** (so the Mac's FAIL is the old Python, confirmed); `check_event_refusals.sh --self-test` **5/5** (on the Mac it shows 4/5 only because of the Mac's `date`).
On the Mac from the worktree root (they need files the container does not hold): `check_design_system.py`, `check_preview_flag.py`, `check_portal_assets_gate.py`, `check_min_app_version.py`, `check_tracked_keys.py`, `check_nginx_conf.py`, `check_portal_handlers.js`, `check_undefined_js.js`, `check_rating_bands.js` all OK.

## Full suite on empty sites, the way CI splits it

I built six fresh sites in `a188-bench` the way the CI file does (`bench new-site`, then `install-app` for erpnext, hrms,
alvoraa_portal, alvoraa_goals, crm; `allow_tests`, `throttle_user_limit 1000`, `mute_emails 1`): `test_site` for part 1,
`test_site2` to `test_site6` for parts 2 to 6, one part per site, run with `scripts/ci_test_part.py --parts 6` and `CI=true`
(a copy of the script that takes the site name from an environment variable, because the original has `test_site` typed
in; nothing else changed). The branch's schema and code were on every site. On every fresh site I checked, install made
all eight new Salary Components with the right type and "Depends on Payment Days" off.

**What went wrong with my own run, said plainly.** My first pass ran four parts at the same time. The machine ran out
of memory and killed the database container `a188-db` (exit 137, 22 Dec 20:38). Parts 1, 3 and 4 died with "Server has
gone away" and part 2 lost its last four modules. I restarted the database, threw those results away, and ran again with
at most two streams. The second pass is what I report, except part 2, which I did not repeat in full: I re-ran its
last four modules and its failures alone.

| Part | Site | Tests | Failing | Errors | Verdict |
|---|---|---|---|---|---|
| 1 | `test_site` | 2,296 | 0 | 0 | clean |
| 2 | `test_site2` (first pass) | 1,391 | 7 | 14 | see below: 14 errors were the crash, 5 were parallel-run noise, 2 are the environment |
| 3 | `test_site3` | 584 | 18 | 0 | all 18 are `test_joiner_http_182_qa`, which has the site name `test_site` typed in; see below |
| 4 | `test_site4` | 2,275 | 1 | 0 | **D1**: the SEC-16 ceiling |
| 5 | `test_site5` | 611 | 0 | 0 | clean |
| 6 | `test_site6` | 1,289 | 3 | 2 | exactly my five red tests (D2, D3, D4); the engineer's modules pass |
| goals | `test_site` | 50 (2 skipped) | 0 | 0 | clean (`bench --site test_site run-tests --app alvoraa_goals`, 29 s) |
| **Total** | | **8,446 in the six parts + 50** | | | |

Every failure, and who owns it:

| Failure | Caused by this change? | How I know |
|---|---|---|
| `test_portal_security_010` `test_sec16_ignore_permissions_does_not_grow` ("3 not less than or equal to 2: payroll_slip.py") | **Yes (D1)** | **Proven.** Same module on the base commit: 50 tests, OK. On the branch: fails. The extra word is in `make_line_components`. |
| My five red tests in `test_slip_attendance_lines_alv752_qa` | **Yes (D2, D3, D4)** | Written to show those defects; they pass or fail for the reasons in the table above. |
| `test_joiner_http_182_qa`, 18 tests | **No** | The module types `SITE = "test_site"` and sends that as the site header, so on my site called `test_site3` it hit the wrong site. Re-run on the site that really is called `test_site`: **25 tests, OK.** Four other modules also type the name (`test_event_form_082`, `test_field_app_step3_013`, `test_held_day_085`, `test_subscription_record`) and passed. |
| `test_frappe_reserved_key_753`, 2 tests ("'from data' == 'from data': _action") | **No** | **Present on base** (same 2 failures on `81186b6c`). The container's Frappe lacks the one upstream line that slice carries; nothing in the payroll diff touches it. |
| `test_held_fixes_104` 1 and `test_held_qa_104` 4 (log-line counts) | **No** | Both modules pass alone (9 and 15 tests, OK). They failed only while three other test streams were writing to the same bench log. Cause [ASSUMPTION]: the shared log; I did not prove it. |
| Part 2's 14 set-up errors (`test_home_api_042`, `test_home_holidays_035`, `test_home_page_024`, `test_hr_analytics_scope_012`) | **No** | The database was killed while they ran. Re-run alone: 27, 8, 30 and 7 tests, all OK. |
| `test_attendance_waiver_188_qa`, 1 error (not in the CI parts' failures; the engineer's loose end) | **No** | Same single error on base and on branch (see above). It did not show in the CI parts, so on a fresh site the column exists. |
| `test_proof_file_guards_alv636` (the three tests another session mentioned) | not seen | They passed in my parts on the branch. [Not determined whether base fails them; I did not run base for it.] |

I did **not** re-run the hrms Frappe HR payment tests (`hrms_test_site`); see "What I did not check".
The engineer's two modules (`test_slip_attendance_lines_alv752` 28 tests, `test_double_deduction_column_alv752` 22 tests)
appear in parts 1 and 6 with no failure, so they pass on a fresh site as well as on `fresh748.localhost`.


## What I did not check

* DTC's real Salary Structure (PF, ESI, PT, tax formulas, and whether its Basic row has "Remove if zero valued"). D2 and D3 hang on it. The owner needs to look, or someone with DTC access.
* DTC's existing "Leave Encashment" component and whether "Depends on Payment Days" is ticked on it.
* How the new lines look on the portal payslip, the salary-slip print format and the PDF. No browser run. `pay_api.py` answers "from attendance" for any engine Additional Salary, so I expect the lines to be explained there (inference from the code, not run).
* A second company with a rule set (answer 6) beyond L067 Slip Co.
* Concurrent Payroll Entry runs, two people saving the same slip, and the background-queue path above 30 employees.
* Counsel's review (answer 8).
* The hrms Frappe HR payment tests (`hrms_test_site`: Expense Claim, Employee Advance, Leave Encashment, Gratuity, Full and Final Statement, Salary Withholding): not run. The change touches no file under `hrms/` and `alvoraa_portal` is not installed on that site, so I infer it cannot reach them.

## For a person to run (human checklist)

All on **Desk** (`https://dev.alvoraa.co/app/...`) after a build is on dev, signed in as HR Manager. I have not seen the dev screens, so every label below is read from the code on this branch; anything marked "ask" I could not confirm.
1. Desk, search bar, type **Salary Slip**, open the list, click **Add Salary Slip**. Pick a DTC employee who was absent two days last month, set the first and last day of that month, save. You should see Basic at the full monthly figure and a deduction row **Absence** with two days' pay. Net must equal what the same slip showed before the change. It is a Fail if Basic is lower than the month's figure and a deduction line is also there (the absence is taken twice).
2. Same screen, an employee with a held day: you should see **Held Days (Not Paid Yet)** as a deduction, and the note on the slip saying it is not a fine.
3. Same screen, an employee with a month of no attendance: expect Net 0 (it is -31,000 today, D3). Fail until D3 is fixed.
4. Desk, search **Salary Components and Workings** (report), same month and company: the columns Absence, Short hours deduction, Held days (not paid yet), Unpaid leave, Days not on payroll, Leave credit pay and Basic shown must equal the slip's lines for a whole-month slip.
5. Ask the System Manager to read DTC's Salary Structure and say whether any deduction (PF, ESI, tax) reads Basic. If yes, D2 applies: Net will move.
6. Counsel review before switch-on (answer 8), cadence: once, before DTC is switched on.

## Defects, ranked, with how to reproduce

1. **D1 (P1)** `bench --site <site> run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_portal_security_010`. Fix: delete `ignore_permissions=True` from `make_line_components` (migrate and install run as Administrator), or raise the ceiling for `payroll_slip.py` to 3 with a reason in the test's comment. Owner: `hrms-fullstack-engineer`.
2. **D2 (P1 for switch-on)** `test_slip_attendance_lines_alv752_qa.TestAStructureTheBuildDidNotAssume.test_a_deduction_that_is_a_share_of_basic_NET_MOVES`. Decision needed from the owner: is "Net identical" meant only where no formula reads Basic? Or must the other formulas keep reading the earned Basic (the code would then have to price them off Basic earned)? Counsel and the tax adviser are likely to have a view on PF on whole Basic.
3. **D3 (P2)** shape "30 days, nobody present all month" in `...every_shape`. Fix idea: after the second calculation, if the Basic row is no longer on the slip, leave the slip priced the old way and write no line.
4. **D4 (P2)** `TestAbsentDayWithAnElevenAmQuarter`. Fix idea: on an absent day the 11 AM quarter costs nothing, so the report's 11 AM figure and the slip's line should both leave it out (or the line must keep its sign).
5. **D5 (P3)** report columns on part-month ranges. Hide them or say so on the screen.
6. **D6 (P3)** answer 7 not built; also, **pre-existing**: on base a two-month slip pays 533.33 more than the engine's own Basic earned (27,383.33 against 26,850.00 in my shape), because the slip divides by 30 where the engine mixed a 31-day and a 30-day month. Not caused by this change, not fixed by it.
7. **P4 notes**: `make_line_components` puts eight generic-named Salary Components (Absence, Unpaid Leave, ...) on every tenant at install and migrate, including tenants with no rule set. They are empty and harmless. The hook is silent when a structure has no Basic-like row (no note to HR).

Pre-existing, not caused by this change: the waiver `designation` error (proven on base); "loss larger than Basic" gives a negative Net and a refused submit on base too.

## Subtract pass

Removed from my own tests before handing over: a first draft of `test_a_missing_component_is_named` that mocked and wrapped `get_all` for no reason; an `in_test` flag I had set and never put back (it would have leaked into the next module); the base-file dependency in the plain-company test (it now compares against the hook switched off, which needs no extra file); a temporary comparison module and a copy of the base `payroll_slip.py`, both deleted after use. Nothing else could go and still meet the brief.

## Cleanup

The temporary base copy under `scripts/` is deleted. Sites made in `a188-bench` for the suite: `test_site`, `test_site2` to `test_site6` (my own, throw-away). Container `a188-db` was killed once by the machine (exit 137, memory) while I ran four suite streams at once; I restarted it and ran at most two streams after that. **Nothing else was running in `a188-*` and I do not know whether other sessions felt it.**
