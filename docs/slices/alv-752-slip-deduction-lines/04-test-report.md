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

---

# Round 2 (re-test after fix round 1), 22 Dec 2026

Local only. Nothing pushed, nothing deployed, no dev or production touched. Code under test: branch tip `4f65c4ba`
(engineer's `a876bb02` code + `4f65c4ba` notes, on top of my `555f38ce`). Sites made fresh, the way CI builds one:
`test_site4` (part 4) and `test_site6` (part 6); the schema on both came from this branch. The one-off checks ran on
`fresh748.localhost` (also this branch's schema, but it is a used site: see the loose end).

## Verdict: PASS WITH ONE KNOWN GAP (D6) and what I did not run

**Bad news first.** I did not run the whole suite again. The host was out of memory (swap full, other sessions
running), and a CI part that took ~25 minutes in round 1 was taking hours. What was and was not run is in "Counts".
Nothing I did run failed.

Did the engineer's claims hold? **Ran it:** `git diff 555f38ce..HEAD --stat` lists 6 files and my
`test_slip_attendance_lines_alv752_qa.py` is not one of them (untouched). My 23 tests: **3 + 20, OK** at the new tip
(five were red in round 1, now green).

| # | Round 1 finding | Round 2 | Evidence |
|---|---|---|---|
| D1 | CI red: ignore_permissions ceiling | **Closed** | `test_portal_security_010` on a fresh site: Ran 45 OK + Ran 5 OK = 50 (round 1 on base: 50 OK). The new code now says `.insert()` with no flag. |
| D2 | Net moved when a formula reads Basic | **Closed, by a different route: the slip is kept on the old pricing** | PF at 12% of Basic: Net **35,712.00 = base**, 12 shapes plus this one all SAME base vs tip (below). Also a bonus at 10% of Basic (earnings side) and a deduction at 5% of gross. Each ends with Basic as the old Basic, no line rows, no live engine line, a plain note on the slip, Net = old Net, and it submits. |
| D3 | Nobody present all month: Net -31,000, cannot submit | **Closed** | Net 0.00 at draft and after submit, with the real DTC flags set (Basic: remove if zero valued 1, depends on payment days 1; Leave Encashment: both 1). Note: the new Net guard alone also rescues this; the restored Basic row matters on its own only for display. Both removed together: Net -31,000.00 (proven below). |
| D4 | 11 AM on an absent day: negative figure | **Closed** | 4,000 random months: 0 negative figures, worst sum error 1.1e-11. Test: report 11 AM column = slip "Late Window Deduction" line to the paisa for three shapes (worked day, absent day, doubled absence); no slip row negative; Net = old Net; the slip submits (round 1 had not run the submit). |
| D5 | Report line columns filled for part-month ranges | **Closed** | Blank (None) for first half, second half, two months, two whole months and one day; filled for April and February. |
| D6 | Answer 7 (two-month lump line) not built | **Still open, unchanged (owner scope call)** | Net 27,383.33, no line, submits, same as base. |

## The most important check: can any path submit whole-month Basic with a line missing?

**Proven: no, in the paths I could build.** Test `test_every_breaker_ends_refused_or_at_the_old_pay_with_lines_that_agree`
tries 12 breakers on an absence month. Each ends either refused, or submitted with Net = old Net, Basic less lines =
Basic earned to 6 paise, and every line row backed by a live submitted record. The 12: nothing broken; the Absence
component disabled; made "depends on payment days"; made the wrong type; the line write fails; Basic row put back to
prorated; Basic raised by hand; a line row deleted; a line amount lowered; the engine record cancelled after save;
engine record cancelled and slip row deleted; line component disabled after save.

Beyond that, the paths you named:

* formula on Basic in deductions (PF), in earnings (bonus), on gross: all stay on old pricing (above);
* **re-save after a fallback** (3 saves): Net, rows and live records unchanged each time;
* **a slip that earlier carried lines** then meets a formula on Basic: the old Additional Salary records are
  cancelled, no line row is left, Net = old Net for PF, and it submits;
* **fallback then the formula goes away** (PF/HRA rows taken off, re-saved): lines come back, Basic whole again, Net
  = old Basic. (Frappe keeps old rows when a slip's structure is switched; I removed them by hand to stand in for a
  structure edit. That is Frappe's own behaviour, not this change.)

Break-tests (each in memory, repo untouched, the named test run alone and watched):

| Break | Test | Result |
|---|---|---|
| Net guard off (so Net may move) | formula tests | FAILED: PF Net 35,340.00 vs 35,712.00 (the D2 number) |
| Submit check removed | breakers | FAILED: "Basic row put back to prorated": submitted at 24,800.00, right is 27,900.00 |
| **The new early return made too loose** (let through a slip with no carried lines and no engine records, whatever Basic shows) | breakers | **FAILED: "engine record and slip row both removed": submitted at Net 31,000.00, right is 27,900.00. That is the overpay case; the engineer's early return does not allow it (it also needs "depends on payment days" on and Basic equal to Basic earned).** |
| Old Additional Salary not removed when the slip falls back | flip test | FAILED: Net 32,612.00 vs 35,712.00 |
| Restore of the dropped Basic row removed | D3 test | **PASSED, not caught** (the Net guard covers it) |
| Restore removed AND Net guard off | D3 test | FAILED: -31,000.00 vs 0.00 |
| Report always fills the line columns | D5 test | FAILED: "first half: absence_deduction shows 3100.0 but no slip carries it" |
| 11 AM priced the old way (quarter / 4) | D4 test | FAILED: 258.33 vs 0.00, absent day |

Read of the new `check_attendance_lines_before_submit`: the early return needs all four of: no carried line rows, no
live engine line records, Basic "depends on payment days" on, Basic = Basic earned. Whole-month Basic (flag off)
cannot satisfy the third; so the overpay case needs the check to pass the later test, which compares Basic less lines
to Basic earned. [Inference from reading, backed by the "too loose" break-test above.]

**A real behaviour change to tell the owner:** a slip kept on old pricing can now be submitted (it pays today's
amount) where in round 1 it was refused. A needed component that is wrong still refuses (named: the three "wrong
component" cases in my round 1 test still pass).

**Effect for DTC (not checked):** if DTC's real structure has any formula that reads Basic or gross, its slips will
show the old pricing with no lines, and a note. Pay is safe, the feature just will not show. I have not read DTC's
structure (it is production and I may not). Somebody should.

## Net against base, all shapes (ran it)

Same slips through the base commit's `payroll_slip.py` (`git show 81186b6c:`, loaded in memory in the container, no
worktree file touched) and through the tip, `fresh748.localhost`:
**13 of 13 SAME to the paisa**: 28-day, 30-day, 31-day with odd Basic 17,333 and 9,999.99, many small lines, every
line plus leave credit, loss larger than Basic (-31,000.00 both), nobody present (0.00 both, was different in round
1), joiner on the last day, leaver on day one, leave credit larger than the leave, and PF 12% of Basic (35,712.00 both,
was 35,340.00).

## Counts (ran it; what I did NOT run)

| Run | Result |
|---|---|
| My QA module `..._alv752_qa` | 3 + 20 = 23, OK |
| New `test_slip_attendance_lines_alv752_qa_round2.py` | 7 tests, OK alone and inside part 6 |
| **CI part 6** (`test_site6`, fresh) | **1,298 tests, 0 failing, 0 errors.** Holds the engineer's ALV-752 module, both of mine, salary report, salary screen, slip history, `test_slip_notes_186`. |
| **CI part 4** | **Not completed.** Stopped by me at 583 passed, 0 failed, because it was taking hours on a swapped host. Not a result for the part. |
| Part 4 modules run one by one on `test_site4` (the ones about pay, slips, reports and D1) | 16 modules, 414 tests, all OK: portal_security_010 (50), pay_slip_marks_067 (24), payroll_month (42), payroll_rules (87), payroll_reprocess (12), payroll_flags (16), alv734 (10), double_deduction_column_alv752 (22), held_slip_085 (8), pay_screen_043 (27), payslips_gate_043 (15), payslips_payload_043 (13), payslip_sharing_alv592 (15), leaver_report_089 (47), leaver_report_089_qa (10), typed_punch_pay_alv492 (16) |
| **Parts 1, 2, 3, 5 whole** | **Not run.** Part 1 holds two ALV-752 modules; both were run on their own (alv734 and double_deduction above). The rest of part 1 is unrelated to the changed files (read, not proven). Part 2's `held_slip_085` was run alone. |
| Rest of part 4 (about 1,700 tests) | Not run in round 2. Round 1's full pass found only D1 there. |
| `alvoraa_goals`, hrms_test_site group, static checks | Not re-run. The changed files are `payroll_slip.py`, `payroll_month.py`, `payroll_rules.py` and one report. |

## Loose end: `test_slip_notes_186` `test_ac32_the_live_room_of_an_employee_advance_is_unchanged`

**Passes on a clean CI-style site** (`test_site6`, inside part 6, on the branch: 1,298 OK). On the used site
`fresh748.localhost` it still errors with "Choose a reason from the list." (46 tests, 1 error; the other 12 pass).
This is the used site's leftover data (an advance-reason setting from an earlier loan module), not the slip code:
no advance file is in the diff. I did not run the base commit against it (cannot swap worktree files this round), so
"not caused by this slice" is **inference**, resting on the clean-site pass and the file list.

## Performance (ran it, `fresh748.localhost`, one slip, 30 days, 27 with records, 4 repeats, steady state)

| | queries (insert / re-save) | time (insert / re-save) |
|---|---|---|
| base | 146 / 119 | 0.25 to 0.39 s / 0.21 to 0.23 s |
| tip after fix round 1 | 195 / 136 | 0.32 to 0.57 s / 0.22 to 0.35 s |
| tip, round 1 report | 192 / 136 | 0.45 to 0.49 s / n/a |

About 49 more queries on insert, 17 more on re-save, same as before the fix round (+3 on insert). Net identical.
Machine was under heavy load, so times are loose; query counts are exact.

## New tests added in round 2 (7), all in `test_slip_attendance_lines_alv752_qa_round2.py`

1. 12 breakers, never submitted wrong (the overpay proof).
2. Formula on Basic, on earnings Basic, on gross: old pricing, old Net, note, submits.
3. Three saves of a fallback slip change nothing.
4. Lines leave when a formula arrives and return when it goes.
5. No attendance all month with DTC's flags: Net 0.00 and submits.
6. 11 AM column = slip line, nothing negative, absent+11 AM day submits.
7. Report line columns blank unless exactly one calendar month.

## Not checked / human checklist additions

* DTC's real salary structure and its "Leave Encashment" component beyond the two flags you supplied (set in my test,
  not read from production).
* Portal payslip view, print format and PDF with the new pricing and the fallback note.
* The fallback note wording on the Desk slip as a person sees it (it is a Comment on the slip).
* Counsel review (answer 8) before DTC switch-on.
* Whole CI parts 1, 2, 3, 5, and the rest of part 4, as above.

## Subtract pass (round 2)

I wrote 7 tests and removed one line from my own draft (a test that compared a value with itself). Nothing else
deleted. The base-diff and perf harness lives only in the container's `/tmp` and is not committed.

---

# Round 3 (final), 22 Dec 2026

Local only. Nothing pushed, nothing deployed, no dev or production touched. Code: branch tip `2099cd00` (20 commits over
`origin/dev` `15dffc80`), plus my commits `dd0f8c4d` (round 3 tests) and this report. Site: `test_site`, built fresh
the way CI builds one (new-site, erpnext, hrms, alvoraa_portal, alvoraa_goals, crm), schema from this tip, so the new
tick column came from install, not from a hand migrate. I ran one test stream at a time.

## Verdict: NOT READY. The CI gate was not completed, and I found one real gap in the new tick.

**Bad news first.**

1. **The full CI split was NOT run.** On this machine (Docker VM swap full, other sessions holding 2.7 GB) part 1 ran
   106 of its 2,296 tests in 14 minutes. That is about 5 hours for one part, 30 hours for six. I stopped it, as you
   said to. Part 1: **106 passed, 0 failed, then stopped by me. Parts 2, 3, 4, 5, 6: never started.** `hrms_test_site`
   payment tests: not run. What I ran instead is the list below (913 tests, one red). That is a **substitute, not the
   gate**. The gate needs a quieter machine or GitHub's runners.
2. **D7 (new, P3, caused by this change):** with the tick OFF, a draft that carries lines can be submitted with a
   lowered **Additional Salary record** and it pays **30,990.00 instead of 27,900.00** (3,090 too much). Reproduction
   below. It needs a direct database edit of a submitted Additional Salary, so it is not a screen path. It exists
   because "tick off" makes the submit check return first.

## D7 reproduction (test `test_a_tampered_draft_cannot_ride_through_the_gap`, red on purpose)

1. Tick ON. A slip for April, 27 days present and 3 absent, Basic 31,000: draft carries Absence 3,100 and the rest.
2. Lower the amount on the live engine Additional Salary record with a direct database write (a submitted record
   has no screen to change it).
3. Switch the tick OFF on the rule set. Do not save the draft.
4. Submit the draft. It submits; Net is 30,990.00. Right is 27,900.00.

The other four tampers, same steps, are safe with the tick off: a lowered slip row amount (Frappe reprices it from the
record), a deleted line row, Basic raised by hand, and an engine record cancelled (each refused or submitted at 27,900.00).
With the tick still ON all tampers end safe (control test passes). **Fix, if the engineer wants one:** when the tick
is off and a draft still carries engine lines, refuse the submit with "Save the slip again first". A legitimate untouched
draft submitted in this gap pays the right Net (27,900.00; test passes), so nothing is lost by refusing.

## Counts (ran it, `test_site`, one module per command, both batch summaries read)

| Run | Tests | Result |
|---|---|---|
| CI part 1 | 106 of 2,296 | 0 failed, **stopped by me, not complete** |
| CI parts 2 to 6 | 0 | **not run** |
| `alvoraa_goals` | 50 | OK (2 skipped) |
| ALV-752: engineer's `..._alv752` | 52 | OK |
| ALV-752: my `_qa` | 23 (3+20) | OK |
| ALV-752: my `_qa_round2` | 7 | OK |
| ALV-752: my new `_qa_round3` | 9 | **8 OK, 1 red: D7** |
| `test_double_deduction_column_alv752` | 22 | OK |
| `test_salary_report` | 28 (24+4) | OK |
| `test_pay_slip_marks_067` | 24 (22+2) | OK |
| `test_leave_credit_rows_063` | 43 (19+24) | OK |
| `test_payroll_month` / `test_payroll_rules` | 42 / 87 | OK |
| `test_recovery_limit_181` | 77 (51+26) | OK |
| `test_alv734_slip_submit_paid_days` / `test_held_slip_085` | 10 / 8 | OK |
| `test_portal_security_010` | 50 (45+5) | OK (D1 stays closed) |
| `test_payroll_flags` / `test_payroll_reprocess` | 16 / 12 | OK |
| `test_org_label_469` / `test_leave_063_rules` / `test_day_marks` / `test_grooming_066` | 24 / 43 / 52 / 66 | OK |
| `test_pay_screen_043`, `test_payslips_gate_043`, `test_payslips_payload_043`, `test_payslip_sharing_alv592` | 27 / 15 / 13 / 15 | OK |
| `test_typed_punch_pay_alv492`, `test_leaver_report_089`, `test_salary_screen_051`, `test_salary_slip_history_487`, `test_advance_hr_payroll_095` | 16 / 47 / 5 / 9 / 21 | OK |
| **Total of the substitute list** | **913** | **912 OK, 1 red (D7)** |

Static checks (all steps in `ci.yml`'s static job, read again): all pass in the container. On the Mac two show FAIL
(`check_scope_traps.py`: Python 3.9 cannot parse an hrms file; `check_event_refusals.sh --self-test`: BSD `date`); both
pass in the container (OK / 5 of 5). Environment artefacts, not code. The new `check_no_demo_passwords.py --self-test`
passes (10 must-fail, 12 must-pass).

## Item 2: tick OFF is the base (my own proof, not the engineer's)

**Ran it.** Real base file `git show 15dffc80:alvoraa_portal/alvoraa_portal/payroll_slip.py` loaded in memory as the hooks
(validate, both submit hooks), next to the tip with the tick off. 14 month shapes (28, 30, 31 days; odd Basic; many small
lines; every line plus leave credit; loss bigger than Basic; nobody present; joiner on last day; leaver on day one; leave
credit bigger than leave; two held days with short hours; 11 AM with doubling) times 2 structures (plain, and PF at 12% of
Basic) = **28 slips**. Compared: every earnings and deductions row (component, default amount, amount, flag,
Additional-Salary link), Net, Gross, total deduction, payment, working and absent days, **every Additional Salary row for
the employee**, every comment on the slip, then submitted both. **28 of 28 identical; 0 differ.**
Control: the same harness with the tick ON shows 28 of 28 differ, so it can tell.
The harness is a throwaway in the container, not committed.

* Tick switched off with a draft that carries lines: the next save takes the lines back; Net unchanged; no engine record
  live; Basic back to the days earned; the slip submits at the old Net. Test passes. Break (take-back branch removed):
  fails with Net 24,800.00 vs 27,900.00.
* A draft with lines SUBMITTED after the tick went off, no save between: untouched draft pays 27,900.00 (right). A
  tampered one: see D7.

## Item 3: round 2 fixes

* **A line HR typed on a line component** (Absence 1,000): no block; both rows on the slip; Net = old pay less the 1,000
  exactly once; submits. Break (engine counts foreign rows): fails.
* **A real stock Leave Encashment record** (component "Leave Encashment", ref "Leave Encashment", 700): **the engineer's
  test for this does not test it.** His test writes the record on the constant `CREDIT`, which is now "Leave Credit Pay"
  after round 3(b), so it no longer uses the stock component. I wrote it against the real name, with the component flag
  "depends on payment days" both 0 and 1 (DTC's) and the tick on and off: one row, 700 once, Net and amount the same on
  and off, submits. Passes. **Not break-tested** (the invariant holds without any special code).
* **Net-at-submit:** a draft saved on a plain structure, then the structure changes to one with PF at 12% of Basic:
  refused at submit. Break (probe removed): submitted at 27,900.00 instead of 35,712.00. Caught.
* **`LinesStuck`:** the take-back is made to fail; the save raises `LinesStuck`; the slip, Net and live engine lines
  are as they were. Break (plain ValidationError): caught. **Not proven:** the savepoint rollback itself (my
  failure is injected before any write, so there is nothing to roll back).

## Item 4: recovery limit

55% of pay earned recovered, over the 50% default. Four shapes (three absences; many absences; held and short-hours;
a leave-credit month with credit larger than leave), each with the tick on and off: **state, percentage, total, gross and
limit identical in all four, verdict "over" in all four.** Break (plain gross): "within" instead of "over", caught.
Slip banner path only. **The Payroll Entry line:** the engineer's test covers it (51+26 OK) and I did not write my
own. Labelled that way.

## Item 5: `test_slip_notes_186`

On a fresh CI-style site, `test_ac32_the_live_room_of_an_employee_advance_is_unchanged` **errors** ("Choose a reason from
the list", from `fixtures_095.advance` through `advance_loans.check_reason`) when the module is run alone: 46 tests, 1 error;
the other 12 pass. In round 2 it passed inside part 6 on a fresh site. So **it depends on what ran before it** (the
advance reason list is set up by an earlier module). None of `advance_loans.py`, `fixtures_095.py` or `test_slip_notes_186.py`
is in this branch's diff. **Not caused by this change (inference from the file list); on `origin/dev` I did not run it**
(cannot swap worktree files). It is an order-dependent test.

## Item 6: what a person sees (ran it, sample people, rendered from `test_site`)

Saved under `screens/`: `print_tick_on.png/.pdf/.html`, `print_tick_off.*` (standard print format, rendered by Chrome
from the site's HTML; **the site's stylesheet is not loaded, so it is plain, not the styled page**),
`desk_slip_tick_on.txt/off.txt`, `portal_payload_tick_on.json/off.json`, `report_tick_on.txt/off.txt`.
**Not done:** no browser session on the Desk or the portal (no port from the container to this Mac), so the Desk form,
the portal payslip screen and the report grid are **not screenshots**: they are the exact rows and figures each screen
reads, plus the portal code (`portal.js`, `next-pay.js`) read for how they are drawn. The print format is the only real
rendering.

Sample month: 30 days; 3 absent, 2 held, short hours, 11 AM, two doubled days, a leave credit.

| | Tick on | Tick off |
|---|---|---|
| Earnings | L067 Basic 31,000.00; Leave Credit Pay 3,100.00 | Basic 24,800.00 |
| Deductions | Absence 3,099.99; Short Hours 2,066.67; Late Window 516.67; Double Deduction 1,550.00; Held Days (Not Paid Yet) 2,066.67 | none |
| Gross / Total deduction / **Net** | 34,100.00 / 9,300.00 / **24,800.00** | 24,800.00 / 0 / **24,800.00** |
| Days on the slip | Working 30, Absent 3, Payment Days 24 | same |

* **Held Days (Not Paid Yet) 2,066.67** reads as a deduction in the Deductions list, with a "Why?" button. The word "Not
  Paid Yet" helps; the slip comment (HR only) says it is neither paid nor deducted until supplied. The portal's own
  "Held days, not paid" banner with the dates (slice 085) still shows. **An employee will likely read the line as money
  taken, not as money waiting.** Judgement, not tested.
* **Double Deduction 1,550.00**: a bare amount. The "Why?" sheet says only "Worked out from your attendance this month.
  Ask HR for the day-by-day workings." It does not say a day counted twice. **Days Not On Payroll**: for a joiner or leaver,
  Basic is whole and this deducts the days outside employment; I did not render that shape (label only).
* **"Payment Days 24" / "Paid days 24" beside Basic 31,000.00 does read confusingly.** The old slip showed Basic 24,800 for
  24 days. Now the number says 24 and the Basic says the whole month. The portal shows "Working days 30, Paid days 24"
  above Basic 31,000. Net is right, but nothing on the slip explains the difference.
* **Gross Pay changes.** Gross is now 34,100.00 (whole Basic plus the Leave Credit Pay earning) where it was 24,800.00.
  Anything that reads gross (statutory contributions, tax, loans) sees a different figure. The recovery limit was fixed
  for this; I did not check other readers of `gross_pay`. **Not checked.**
* **Report:** tick on: Absence 3,100.00, Short hours 2,066.67, Held 2,066.67, Leave credit pay 3,100.00, Basic shown
  31,000.00, Net 24,800.00. Tick off: those columns and "Basic shown" are blank; 11 AM (516.67) and Double deduction
  (1,550.00) stay filled; Net the same. **Report Absence 3,100.00 vs slip Absence 3,099.99** (the paise are put on the
  largest line): P4, 1 paisa.

## Item 7: submit cost for 30 slips (ran it, same container, slips submitted one by one, **not through a real Payroll Entry**)

| | Save 30 | Submit 30 |
|---|---|---|
| Tick off | 2.8 to 3.1 s, 1,853 queries (62 a slip) | 2.7 to 3.2 s, 1,832 queries (61 a slip) |
| Tick on | 4.7 to 5.5 s, 2,696 to 3,227 queries (90 to 108 a slip) | 4.1 to 4.7 s, 2,221 to 2,299 queries (74 to 77 a slip) |

Net the same in every run (27,900.00). Tick on costs about 13 to 16 more queries a slip at submit and about 1.4 times the
time. Machine under load, so seconds are loose; query counts are exact. For 534 slips that is about 8,000 more
queries (inference).

## Break-tests (each in memory, repo untouched)

Take-back off, foreign lines counted, net probe off, `LinesStuck` plain, recovery plain gross: **5 of 5 caught**, control
(no break) passes. D7's red test is the only red.

## Not run / not checked

* **CI parts 2 to 6, rest of part 1, hrms_test_site payment tests: not run.** The gate is open.
* Desk form, portal payslip screen and report grid as real screens; the Desk and portal were not driven in a browser.
* Other readers of `gross_pay`; the Payroll Entry recovery line by my own test; a real Payroll Entry submit of 30 slips.
* A joiner/leaver slip's "Days Not On Payroll" as the employee sees it.
* Counsel review (answer 8).

## Subtract pass

Nine tests written; none removed. One loop turned into `subTest` so the five tampers all report. The base-diff, perf and
render scripts live in the container only.

### Round 3 follow-up: D7 re-tested on tip `c8cddac1` (22 Dec 2026, fresh `test_site`, one stream)
* **D7 closed.** My reproduction (lowered engine record, tick off, no save, submit) is now refused, asserted in the test, not just green. The old "untouched draft submits" test is changed to: refused, then saved (lines gone), then submits at the right Net 27,900.00. A tick-off slip with no lines submits as base (new test).
* Counts: `..._qa_round3` 10 OK; engineer's `..._alv752` 58 OK; `test_salary_report` 24 + 4 OK (2 skipped). Nothing red.
* Not run: the CI parts (as told). Still open from above: the whole CI gate.
