---
slice: 104-held-days-at-month-end
artifact: 04-test-report
author: hrms-test-automation-engineer
date: 2026-12-12
read-from: worktree /Users/mac/hr-app/.claude/worktrees/slice-104, branch slice/104-held-days-month-end, HEAD 239fea23ed65e32d655f0181c733fc5ac519c74d
base: 28ccf62e106be101e0affe621b91528755d4318d (merge-base with origin/dev, checked)
---

# Slice 104 test report: held days at month end

**Verdict: FAIL on the strict rule, pending one decision from Surbhi. It becomes "Pass with known defects" only if she accepts the gaps below in writing.**

Why: three in-scope promises are not built, so there is nothing to test (P1, "an AC fails").

1. AC-35 and the "No supervisor on the portal" mark on HR's list row (also half of AC-49).
2. AC-48's Approve message for a draft slip.
3. AC-45, the supervisor-filed time on the monthly register notice or the payslip. It waits on decision D-4.

**I ran no tests for this report.** A full app run is using `test_site` on `a104t-bench`, and I touched neither. Everything below is code I read, plus read-only `git` and `grep` commands. "Proven" in this report means a test exists, I read it, and it checks what the row says. It does not mean I watched it run. Run results quoted here are the engineer's or the coordinator's, and each is labelled.

## 0. Read this first

**Privacy, cross-tenant and compliance.** I found no leak by reading the code and tests. That is "not seen", not "proven safe today", because I ran nothing. Four things need a person's eye:

| # | Finding | Level |
|---|---|---|
| 1 | **PRIV-5 / AC-45 (counsel's condition, 21 Nov).** A supervisor-filed time, once HR approves it, must show on the employee's register notice or payslip. The spec says a run on DTC today finds neither. There is no test, and the `(b)` test the spec promised ("written and skipped, reason: awaiting decision D-4") **was not written**. The bell notice (AC-43) is the only disclosure that exists. This is an open compliance question, not a code fault. | P2, owner Surbhi and counsel |
| 2 | **SEC-8 / AC-24 / PRIV-1 (no free text in a notice).** The one test that files a hostile reason (`test_a_hostile_reason_reaches_no_notice_text`) can pass without proving anything. It does not check the filing was accepted. Its only assertion sits inside a loop over rows, and it never checks the loop is non-empty. The send path may also refuse a free-text reason before anything is written. **Not checked:** whether the loop is empty on a real run. The other tests do show the notice subject is a fixed sentence built from dates, which supports the control. | P2, fix before release |
| 3 | **PRIV-7 / OPS-30 (no personal values in the job's log and arguments).** No test asserts the enqueue arguments or the log line. By reading, the arguments are `company` only (`held_reminders.py:30`). The log line at `:335` carries the company name and six counts, no person. That is not the "two counts" `01c` asked for, but it holds no personal data. | P2, untested control |
| 4 | **AC-35 test is red by design.** `test_held_qa_104.NoSupervisorMark.test_hr_list_row_carries_the_words_no_supervisor_on_the_portal_AC35` has no skip and no `expectedFailure`. The string is not in `portal.js` (`grep` empty). When `test_held_qa_104` runs, that test fails. It is not a setUp error. If the full-app run finishes at 0 failures, either that module has not run yet or the test changed. Read the final log. | P1 until Surbhi decides |

**Other things the coordinator should know:**

- **The notes say a renewed row "resets `creation` and `modified` (re-read in a test)".** The test (`test_a_new_day_renews_the_same_row_unread_and_dated_today`) re-reads `creation` only. `modified` is never asserted. See AC-21.
- **The notes' "19 mutations = 13 Python + 6 DOM" does not add up.** The list in §5 names 19 Python-side items plus 6 DOM ones. See section 3.
- **`test_held_qa_104.py` (16 tests) is not in the notes' §5 results table or the mutation record.** Its results and break-tests are not recorded anywhere I read. By the "watch it fail" standard those 16 are unproven until the full run is read.
- **`origin/dev` has moved.** The local `origin/dev` ref, which I did not fetch, is `c7458e300`, 12 commits past the branch base `28ccf62e1`. Commit `b22625b8a` ("the notices pin counts the new part") and `portal.js` changes touch files this slice also edits (`test_notices_076.py`, `portal.js`). Expect a conflict on the pinned notice-kinds set and the ceiling edits at rebase. I did not read those diffs.

## 1. What I read and ran

- **Read:** `02-functional-spec.md` (ACs and the "ARREAR ACs" scope table at lines 352-373), `01c-security-privacy-requirements.md` (SEC-1 to 11, PRIV-1 to 8), `07-devops-inputs.md` §3 (OPS-24 to 52e), `03-implementation-notes.md`. The test files named below. The production code each test reaches: `held_reminders.py`, `attendance_correction.py` (`held_months`, `held_close`), `held_day.py`, `notices.py`, `hooks.py`, `held_team.py`, `portal.js` greps.
- **Test files:** `test_held_reminders_104.py` (40 tests), `test_held_months_104.py` (9), `test_held_qa_104.py` (16), `test_held_statement_ceiling_104.py` (2). That is 67 Python tests, counted by `grep -c "def test_"`. DOM: `alvoraa_portal/tests/portal_held_months_104_test.js` (39 assertions per the notes). It sits in `alvoraa_portal/tests/`, not under `public/js/ess/tests/`. Changed lines in `test_notices_076.py`, `test_grooming_066.py`, `test_payroll_month.py`, `test_bulk_fix_096.py`, `test_bulk_fix_096_qa.py`, `test_held_team_086.py`, `test_portal_security_010.py`.
- **Commands I ran (read-only):**
  - `git rev-parse HEAD origin/dev`
  - `git merge-base HEAD origin/dev` (both SHAs confirmed)
  - `git diff 28ccf62e1 HEAD --stat`
  - `git diff --stat -- deploy Dockerfile .github` (empty, 0 lines)
  - `git grep ignore_permissions` at both refs
  - `grep` for `sendmail`, `BK_MAX`, `slice(0, 50)`, `No supervisor on the portal`, `still a draft`
  - A Python script that parses the four test files and counts assertions per test (it executes no test)
- **Not run:** every `bench` command, every test, every DOM run. **Test-site schema:** not applicable; I used none. The figures I quote were produced on the engineer's `a104-bench` and the coordinator's run on 12 Dec 2026. I did not confirm which code the site's schema came from.

## 2. Acceptance criteria, AC-1 to AC-71

**Scope applied, not re-argued:**

- AC-52 to AC-66 are out (Surbhi, 11 Dec 2026). AC-41 and AC-51 are out.
- For AC-28, 39, 48, 49, 50, 70 and 71 I judged only the half the spec's table keeps in.
- A row says **Proven** only when every explicit clause has a test I read. Otherwise it says **Not proven** and starts with **PART** (some clauses proven, listed) or **NONE** (nothing automated).
- Python tests are in `alvoraa_portal/alvoraa_portal/tests/`. Abbreviations: `R` = `test_held_reminders_104.py`, `M` = `test_held_months_104.py`, `Q` = `test_held_qa_104.py`, `C` = `test_held_statement_ceiling_104.py`, `DOM` = the DOM file.

**Tally:** Proven 20 · Not proven 34 (PART 27, NONE 7) · Not applicable 17. Total 71.

| AC | Status | Evidence, and what is missing |
|---|---|---|
| 1 | Proven | `M.test_it_counts_each_month_and_names_the_oldest` (counts per month, `oldest`). The `can_fix` half was dropped by decision D-S2 (spec line 45); the AC text still shows it. The seed has no open-request or paired-scan day, which does not change `unpaid`. |
| 2 | Not proven, PART | `M.test_the_keys_are_exactly_the_declared_tuple_and_hold_no_day_or_money` checks the key tuple, the month-row keys, and that the day string is absent. **Missing:** an HR caller, and a currency-value scan. `test_time_api_043.py` is unchanged (not in the diff) but I did not see it pass. |
| 3 | Proven | `Q.test_a_colleague_asking_for_another_employee_is_refused_and_one_line_is_logged_AC3`. It reads the bytes of the security log file and counts one `SEC-17` line, with a control for the self-call. The refusal wording is not asserted. |
| 4 | Proven | `Q.test_a_manager_asking_for_a_non_report_is_refused_and_one_line_is_logged_AC4`, with a control for a real report. "A manager with no reports" is covered by the colleague test (an employee with no reports is refused). |
| 5 | Proven | `Q.test_hr_with_no_scope_is_refused_a_named_employee_and_it_is_logged_AC5` and `Q.test_hr_of_company_y_is_refused_company_x_and_it_is_logged_AC5`. Both have controls. **This closes the gap the notes list in §7** (written after the notes). |
| 6 | Proven | `Q.HeldMonthsOverHttp.test_a_guest_a_get_and_a_person_who_has_left_get_no_count_AC6` over a real HTTP client, with a signed-in control (`test_control_a_signed_in_post...`). |
| 7 | Not proven, PART | **Proven:** a forced raise gives an error, never `0` (`M.test_a_failed_read_raises_and_never_answers_zero`). Banner state D on a failed or malformed answer (`DOM`: "an answer without months draws grey", and `?held=me` with a failed check shows nothing green). **Missing:** a timeout and an HTTP 429. Both go down the same error path, which is inference, not a test. |
| 8 | Proven | `DOM` state A: exact sentence, green, `role="status"`, the only state with a tick. |
| 9 | Proven | `DOM` B, singular, two months, three months, C, and the unchanged "viewing a held month" sentence. The year-in-name rule is exercised only when the previous month falls in an earlier year. |
| 10 | Not proven, PART | **Proven:** state D sentence, grey, no tick, Try again button, skeleton with no tick. **Missing:** the 300 ms bound, the 44 px height, and the person's name in state D for a non-self view (only state B is tested for a name). |
| 11 | Proven | `DOM`: exactly 1 `held_months` POST on open, 0 more after 3 arrows and a month jump, Show opens the oldest month with the exact `aria-label`, 1 more after `acLoad`. Not tested: 6 arrows (3 were used), a real fix-send (`acLoad` is called directly), the 44 px height. |
| 12 | Not proven, PART | **Proven:** no `public` and no positive `max-age` (`Q.test_control_a_signed_in_post_is_answered_and_is_not_cacheable_AC12`). Same statement count for 1 and 3 months (`M.test_the_cost_is_the_same_for_one_month_and_three`). **Ran by me:** `git diff` of `deploy/`, `Dockerfile`, `.github` is empty. `git grep ignore_permissions` (path `alvoraa_portal`, `*.py`) gives 2401 on `28ccf62e1` and 2411 on HEAD, +10; non-test 400 -> 402, **+2**. The only new production call is `held_reminders.py:200`, the second hit is the docstring at `:196`. The spec's pass rule (non-test delta at most +2) holds. My totals differ from the spec's 1977 -> 1986, so the spec's grep method differs from mine; the +2 non-test delta agrees. **Missing:** a test for 6 months (1 vs 3 only) and an automated static check (no `get_all`, no `held_dates`). I read `held_months`: it uses `frappe.get_list`, no `ignore_permissions`. That is inference, not a test. |
| 13 | Proven | `DOM`: line shown, OK dismisses, stays dismissed, no server call, not shown for another person, not shown in state A. "OK or Show" dismiss: only OK is tested. "No new row, no field" is shown by call count only, not by a database read. |
| 14 | Proven | `test_notices_076` pinned set now includes `"Attendance"`; `R.test_a_held_day_gets_one_row_and_the_feed_delivers_it` asserts `type == "Alert"` and that the item appears in the feed with `unread >= 1`. The feed only shows own-copy kinds (`notices.py:132`), so the item appearing shows `HELD` is in `OWN_COPY`. |
| 15 | Proven | `R.test_a_held_day_gets_one_row_and_the_feed_delivers_it` plus a negative control in a separate test, `R.test_a_row_of_the_same_kind_without_our_marker_stays_out_of_the_feed`. The control is a Desk row of the same type with no marker, not an unregistered type, and it is a separate test, not "inside the same test". It is stronger on the real risk, weaker on the letter. |
| 16 | Proven | `Q.TheSupervisorsFeed.test_the_supervisor_reads_their_row_through_the_feed_and_nobody_else_does_AC16`, with controls (HR and the employee do not see it). |
| 17 | Not proven, PART | The existing ceiling test is unchanged. **Coordinator's measurement, 12 Dec:** `notices_feed` is 12 on `origin/dev` and 12 on the branch (ceiling 14). **Missing:** the standing `notices_feed` ceiling test's seed has no held row (the diff changed only the `mark_all_seen` seed). So no automated pin covers "a held row, feed at most 14". **Not checked:** whether the coordinator's 12 had a held row in the seed. That run would settle it. |
| 18 | Proven | `R.test_an_announcement_is_pinned_above_the_reminder` (`kinds[:2] == ["announcement", "held"]`). |
| 19 | Proven | `R.TheSentences.test_the_sentences_are_the_ones_the_design_drew` (1, 3, more than 3 days; payroll day empty has no date) and `test_a_date_already_past_is_not_named`. |
| 20 | Proven | `R.ThePartTwo.test_the_employee_is_told_the_supervisor_was_asked_and_may_still_fix_it`; the D-5 fallback is `test_a_person_with_no_reachable_supervisor_keeps_the_ordinary_sentence_and_no_row_goes_anywhere`. |
| 21 | Not proven, PART | **Proven:** a second run on a new day renews the same row, unread, with `creation` dated today after re-reading (`R.test_a_new_day_renews_the_same_row_unread_and_dated_today`). **Missing:** `modified` is never asserted (the notes claim it is). Not tested: the Home card saying "Today", and the bell showing 1 rather than a day count. |
| 22 | Not proven, PART | **Proven:** a second run the same day leaves `modified` and `creation` unchanged (`R.test_a_second_run_the_same_day_writes_nothing`) and, after kill-and-restart, writes nothing (`Q.Chunks...AC30`). **Missing:** "30 simulated daily runs give 1 row" (one renewal is tested). The same-day test compares before and after dicts and would also pass if the first run wrote nothing; the neighbouring test is what shows it writes. |
| 23 | Not proven, PART | **(a)** scans pair: `R.test_a_day_whose_scans_already_pair_gets_no_row`. **(b)** request waiting: `R.test_a_day_the_person_cannot_fix_gets_no_row`. **(d)** a leaver: `R.test_a_person_who_has_left_gets_no_row` (set before the first run, so it does not show a row being removed). **(c)** approved leave: **no test** (the word appears only in a table-name list in `Q`). **(e)** holiday: `R.test_a_holiday_gets_no_row_and_matches_the_screen_rule` seeds no holiday and asserts no row; it only compares two holiday readers, which would be equal on an empty list. **(f)** is a spec gap (O-9). Some of these negative tests have no in-test positive control; the notes' break-tests cover (a), (b), switch off, start date. |
| 24 | Not proven, PART | **Proven:** no name and no `<` in the reminder subject (`R.test_the_row_text_holds_no_name_and_no_markup`); no banned words, no `Rs`/`₹` (`R.test_no_sentence_uses_the_words_the_design_banned`); the supervisor's name is only in the notice's sheet, not its subject (`R.test_a_time_added_by_the_supervisor...`). **Missing:** the hostile-reason test may be vacuous (section 0, finding 2); the rendered Home card is not checked for `<img`; no "amount-shaped digits" scan. |
| 25 | Not proven, PART | **Proven:** banned words, the sheet's fixed sentence, "Days: 4 and 7 Nov." (`R.TheSentences`). **Missing:** "none is styled red", the **Close** and **Open it** buttons on one line, and the exact sheet text for more than 3 dates. |
| 26 | Not proven, PART | **Proven:** row deleted when nothing is left (`R.test_nothing_left_deletes_the_row`) and when the reminder switch goes off (`R.test_switching_the_reminder_off_deletes_the_rows_and_a_chunk_stops`). **Missing:** a leaver whose row already exists, approved leave covering the days, and `alvoraa_hold_odd_punch_days` switched off. |
| 27 | Not proven, PART | **Proven:** the row is gone in the request that files the fix (`R.test_filing_the_fix_for_the_last_day_removes_the_row_in_the_same_request`), and a forced failure never blocks the filing (`R.test_a_failing_refresh_never_blocks_the_filing`). **Missing:** the log line that names the row and not the person. |
| 28 | Proven | In-scope half only. `Q.NoEmail.test_the_counter_rises_for_a_real_mail_and_stays_still_for_every_path_this_slice_adds_AC28`: a positive control first (a real `frappe.sendmail` raises `Email Queue` by one, or the test is void), then the reminder, supervisor row, repair pass, supervisor send, D3 notice and HR's approve, and the queue is unchanged. The static check (`R.test_no_email_is_sent_and_the_module_never_calls_sendmail`) covers `held_reminders.py` only. **Ran by me:** the added non-test lines in the whole diff contain no `sendmail` and no `_email`. |
| 29 | Not proven, PART | **Proven (reminder switch):** `Q.Chunks.test_a_switched_off_company_costs_one_delete_and_reads_no_attendance_AC29` (one delete, no read of Attendance and five other tables, silent on the next run) and `test_switching_off_between_chunk_one_and_two_makes_chunk_two_do_nothing_AC29`. **Missing:** the `alvoraa_hold_odd_punch_days` off variant. It shares the same branch in `_settings`, but that is inference. |
| 30 | Not proven, PART | **Proven:** second run writes 0; a kill in chunk 2 ends where a clean run ends (`Q.test_a_run_killed_in_the_second_chunk_ends_where_a_clean_run_ends_AC30`, with 5 people and `CHUNK` patched to 2, not 450); one person's error is counted and the rest are written (`R.test_one_persons_error_is_counted_and_the_rest_are_written`). **Missing:** the enqueue's `timeout` and keyword arguments (`held_reminders.py:30`: `timeout=900`, `company` only, by reading), the log line's shape, and a statement count equal across 20 and 200 people. |
| 31 | Not proven, PART | **Proven:** `R.test_the_cron_line_is_there_exactly_once` reads `hooks.scheduler_events["cron"]["0 7 * * *"]`. It checks the handler, not that it is the only new line. **Missing:** a `Scheduled Job Type` read-back test (the engineer read the row on their own bench: method `alvoraa_portal.held_reminders.enqueue_daily`, cron `0 7 * * *`, not stopped; that was a manual read), the time zone (section 6), and the missed-tick rule. |
| 32 | Not proven, PART | **Proven:** `?held=me` opens the oldest held month with one check call (`DOM`). **Missing:** the supervisor's `?held=team` opening the held list (the DOM file tests only that `?held=me&held=team` asks nothing). The earlier slice-086 DOM test may cover it; I did not read it. |
| 33 | Not proven, PART | **Proven:** `R.TheSentences.test_the_hand_over_date_is_a_date_sum_not_a_day_subtraction` (day 8 gives 3 Dec; day 3 gives 28 Nov; empty gives none; December gives January 2027), `R.ThePartTwo.test_no_payroll_day_means_no_hand_over_anywhere`. **Missing:** a stored value outside 1-28 read as empty (`held_day.payroll_day`); the cap reader is tested with 0, 51 and -3, the payroll-day reader only with 0. |
| 34 | Not proven, PART | **Proven:** the supervisor's exact sentence, no name, one row however often it runs, deleted when nothing is left (`R.ThePartTwo`). **Missing:** direct reports only (`deep=False`), a `reports_to` change on hand-over day (X6). |
| 35 | Not proven, NONE | **Not built.** There is no `No supervisor on the portal` mark. `Q.NoSupervisorMark...AC35` is written and **fails by design**. |
| 36 | Not proven, PART | **Proven:** the strip sentence, the server's cap in the refusal ("1 at most in one send."), and `send_cap` in the answer (`R.test_the_strip...`, `R.TheCap.test_a_send_over_the_company_cap_is_refused_before_any_row`). **Missing:** the client's send bar ("3 people ready", "Send 3 to HR"), the over-cap sentence, the empty time field and hint, the after-send sentences. I found no DOM test for them in this slice. |
| 37 | Proven | **Server cap:** `send_held` refused before any row at cap 1 (`R`); `send_bulk` refused at 21 rows (`test_bulk_fix_096.py:399`, default 20). `held_day.bulk_cap` reads the database at call time (read). **Ran by me:** `grep` for `BK_MAX` and `slice(0, 50)` in `portal.js` finds none. `MAX_ROWS == 50` is asserted in `test_bulk_fix_096.py`. A "browser-edited cap" is not a case: the client never sends one. |
| 38 | Not proven, PART | **Proven:** `R.TheCap.test_the_company_form_refuses_a_cap_outside_1_to_50_and_a_payroll_day_outside_1_to_28` (51, -1, 29, -2 with the sentence fragment "1 to 50. You entered 51"); `test_the_cap_is_the_company_setting_and_zero_is_not_unlimited`. **Missing:** 80 and 31 exactly as in the AC; 28 and empty accepted; the field labels and help text on the form. "0 is refused" is **not built** (an Int field cannot tell 0 from empty, per the notes). |
| 39 | Proven | In-scope half (reminder switch default and survival of a re-migrate). `Q.TheStartDate.test_the_patch_turns_the_reminder_on_from_the_first_of_december_only_where_held_days_are_on_AC39_AC42`: on only where held days are on, and a switched-off company keeps off and keeps its date through a second patch run and `after_migrate`. **Not checked:** a site built the way CI builds one, and dev's stored values (no dev read has been approved). |
| 40 | Not proven, PART | **Proven:** reminder switch off deletes the employee rows once, then silence (`Q.Chunks...AC29`). **Missing:** the supervisor rows when the switch goes off, and the supervisor rows when Payroll Runs On Day is emptied **after** rows exist (`R.test_no_payroll_day...` empties it before the first run). |
| 41 | Not applicable | Out of scope (arrear switch). |
| 42 | Not proven, PART | **Proven:** a day on the start date is reminded, a day before is not, a mixed person is told only the later day (`Q.TheStartDate.test_only_days_on_or_after_the_start_date_are_reminded_AC42`, count read from the data); the patch sets 2026-12-01 only where held days are on; a Company save cannot move the date (`R.TheCap.test_a_save_cannot_move_the_start_date...`); the date survives a switch-off through a second patch and migrate. **Missing:** the supervisor hand-over counting only days on or after the start date. |
| 43 | Not proven, PART | **Proven:** the notice is written in the same request, subject exact ("Your supervisor added 6:30 PM for ..."), the supervisor's name appears in the description and not the subject, the link is `?grooming=<date>`, and it appears in the employee's feed (`R.ThePartTwo.test_a_time_added_by_the_supervisor_tells_the_employee_in_the_same_request_without_naming_them`). **Missing:** the sheet's exact text, the Close and Open it buttons, and that "Open it" opens the right month on screen. |
| 44 | Not proven, PART | **Proven:** a forced notice failure leaves the request filed, the morning job creates the missing row, and a second run does not duplicate it (`R.test_a_failed_notice_never_undoes_the_filing_and_the_morning_job_makes_it`). **Missing:** the log line naming the row and request and not the person; the row is counted by subject, not found by `document_name` = the request. |
| 45 | Not proven, NONE | Waiting on decision D-4. Part (a) (`register_notice` includes the supervisor-filed time) has no test. The spec's skipped test for (b) was not written. |
| 46 | Proven | `R.ThePartTwo.test_hr_gets_one_counts_only_line_and_the_buckets_add_up`: one day per bucket, 1/1/1, the sum equals the days, exact line, no name. |
| 47 | Not proven, PART | **Proven:** counts only, no name in the line (`R`); an HR login with no company or branch sees zeros (`Q.WhoMaySee.test_hr_with_no_company_and_no_branch_sees_nothing_in_the_close_line_AC5_AC47`, with a control); HR of company X never counts company Y's days (`Q.test_hr_of_one_company_never_counts_the_other_companys_days_AC47`); a manager is refused (`R.test_hr_with_no_company_sees_nothing_and_a_manager_is_refused`, whose name promises more than its body: the body tests only the manager). **Missing:** the static test that no endpoint returns a per-manager or per-person count. |
| 48 | Not proven, NONE | In-scope half is the draft-slip Approve message. **Not built.** `grep` for the sentence in the portal code and `attendance_correction.py` finds nothing. The two final-slip messages are out of scope. |
| 49 | Not proven, NONE | The spec table keeps the `no open month` and `held again after payment` counts, and the no-supervisor mark, in scope. `held_close` returns six keys (`days, people, with_hr, with_supervisor, not_sent, line`); neither count is built, and the mark is AC-35. Note for the coordinator: those two counts are defined only by the arrear sweep (AC-59, AC-63), so they could only read 0 today. |
| 50 | Proven | 4-lite only (the ON wording is out). `test_payroll_month.py::TestCounting.test_slice_104_the_held_notes_do_not_promise_an_arrear_or_a_manager` checks both HR-facing strings (month note and `_held_note`): no "Arrear", no "manager", still "neither paid nor deducted", "HR approves", "paid by hand". It asserts on the returned text, not the file. The coordinator's mutation on `payroll_month.py` backs it (section 3). |
| 51 | Not applicable | Out of scope. |
| 52-66 | Not applicable | Out of scope (Surbhi, 11 Dec 2026): all 15 ACs. |
| 67 | Not proven, PART | **Ran by me:** `time_api.py`, `punch_fix.py` and `test_time_api_043.py` are not in the diff. `MAX_ROWS == 50` is asserted. **Not proven:** that the existing tests pass. The 086 test was edited (51 rows to 21, "50 at most" to "20 at most"), so "no edit" does not hold for it. Its engineer-reported result was 33 OK on `a104-bench`. The full-app run settles this. |
| 68 | Not proven, PART | **Proven (reminder side):** one row per person, `creation` reset, no history. **Missing:** a static test that nothing in the slice deletes Attendance, Attendance Request or Additional Salary (by reading, `held_reminders.py` deletes only Notification Log rows; inference). The money-to-day walk is the arrear's. |
| 69 | Not proven, NONE | No grep test that every new string uses `_()` or `drT`, no 44 px, focus-ring or Escape-closes-sheet test. Server strings I read use `_()`. |
| 70 | Not proven, NONE | In-scope half is the release gate. Not automated. The notes say no dry run on a copy of DTC data was done and the patch's effect was not read back (only its Patch Log row). Human steps are in section 6. |
| 71 | Not proven, NONE | In-scope half is the reminder log counts and the seven-day watch. A log line exists (`held_reminders.py:335`) and no test reads it. The watch is a human task. `health.collect_scheduled` carrying a failed row is **not checked**. |

## 3. Security and privacy requirements (`01c`)

| Item | Status | Evidence, and what is missing |
|---|---|---|
| SEC-1 | Proven | Colleague (AC-3), non-report (AC-4), HR of another company and HR with no scope (AC-5), a leaver (`M.test_a_person_who_has_left_gets_no_answer`, plus over HTTP). Each refusal has a control; the log line is asserted from the file bytes in four of them. The leaver case asserts the refusal only, not a log line. |
| SEC-2 | Proven | `M.test_it_is_post_only_and_closed_to_guests`; `Q` guest/GET/leaver over HTTP; no cache header; error means error (`M`, `DOM`); `time_api.py` is unchanged so the check is not in `get_time`'s payload. I did not see `test_time_api_043` pass. |
| SEC-3 | Not proven, PART | Key tuple asserted for the self caller only; no HR-caller currency scan. The shipped keys are `("months", "oldest")` and the month rows carry `unpaid` only; `can_fix` and the error marker were dropped by decision D-S2, so `01c`'s wording is out of date. |
| SEC-4 | Not proven, NONE | No automated static test. By reading: `held_months` uses `get_list` after `_subject`, no `ignore_permissions`, no `held_dates`. The 1957 count was stale; the delta is +2 non-test, one production call (AC-12). The `CEILINGS` row (`held_reminders.py: 1`) in `test_portal_security_010.py` is the nearest standing guard. |
| SEC-5 | Proven | See AC-37 and AC-38 (the guard test). |
| SEC-6 | Not proven, PART | Switch first, leaver, nothing-left, second run writes nothing: proven. **Missing:** a row removed for approved leave, and the hold-switch-off variant. |
| SEC-7 | Proven | AC-28. |
| SEC-8 | Not proven, PART | See AC-24 and section 0, finding 2. |
| SEC-9, 10, 11 | Not applicable | Arrear controls (out of scope). |
| PRIV-1 | Not proven, PART | See AC-24. |
| PRIV-2 | Proven | `DOM`: no date or amount in the line; no server call when shown or dismissed. "Nothing records who saw it" is shown by call count, not by a database read. |
| PRIV-3 | Not proven, PART | No name in the supervisor row or HR's line. **Missing:** the static test for no per-manager count (AC-47). |
| PRIV-4 | Not proven, PART | See AC-43 and AC-44. |
| PRIV-5 | Not proven, NONE | See section 0, finding 1. Open decision D-4. |
| PRIV-6 | Not proven, PART | See AC-68. |
| PRIV-7 | Not proven, NONE | See section 0, finding 3. |
| PRIV-8 | Not proven, PART | (a), (b), (d) tested; (c) none; (e) parity only; (f) spec gap. See AC-23. |

**Tally:** SEC 4 proven, 4 not proven, 3 not applicable. PRIV 1 proven, 7 not proven.

## 4. DevOps requirements (`07` §3: OPS-24 to OPS-52e)

| OPS | Status | Evidence |
|---|---|---|
| 24 | Not proven, PART | One cron line is pinned (`R`). The `Scheduled Job Type` read-back was manual on the engineer's bench. `enqueue_daily` uses queue `long`, one job per company (read). |
| 25 | Not proven, NONE | **Time zone not read anywhere that matters.** See section 6. |
| 26 | Not proven, NONE | No missed-tick test. |
| 27 | Proven | Second run writes 0; kill in chunk 2 ends like a clean run (at 5 people, chunk size 2). Not tested at 450. |
| 28 | Proven | `Q.Chunks`: switch off costs one delete and no reads; the switch is re-read before chunk 2. |
| 29 | Not proven, PART | Chunking and per-person isolation proven; the `timeout=900` is read in code, no test. |
| 30 | Not proven, NONE | No test on the enqueue arguments. By reading: `company` only. |
| 31 | Not proven, NONE | No statement-count test across headcounts. The only batch test is holiday parity, which seeds no holiday (AC-23 e). |
| 32 | Not proven, PART | Over a real HTTP request: guest, GET, leaver refused; self answered. A colleague and an in-scope HR caller are tested in-process, not over HTTP. |
| 33 | Proven | Header test on a real response; `git diff` of `deploy/` empty (ran by me). |
| 34 | Proven | `DOM` (AC-11). |
| 35 | Not proven, PART | Equal statement count for 1 and 3 months proven (the spec says 1 and 6). No timing; the 500 ms p95 bar is **not measured**. |
| 36 | Not proven, PART | Banner goes grey on an error answer (a 417 stub). A 429 is not simulated. |
| 37 | Proven | AC-28. |
| 38 | Not proven, PART | See AC-21, AC-22, AC-27. |
| 39 | Not proven, PART | See AC-17. Order test proven. |
| 40-43, 45, 46 | Not applicable | Arrear (out of scope). |
| 44 | Not proven, PART | In-scope fields: patch and survival proven (AC-39), cap default 20 proven. Fresh-site and CI-built-site runs not done. |
| 47 | Not proven, NONE | A log line exists, no test; the health-collection route is not checked. |
| 48 | Not proven, NONE | Human (section 6). |
| 49, 50 | Not proven, NONE | Release gate; human, not done (notes §7). |
| 51 | Not proven, NONE | Landing proof is per deploy; none has happened. |
| 52a | Not proven, NONE | By design there is no switch; the named exception (OPS-63) needs Surbhi's word. |
| 52b | Proven | Switch off, run once, rows gone; run again, nothing (`Q.Chunks...AC29`). |
| 52c | Not proven, PART | See AC-40. |
| 52d | Proven | Empty and 0 give 20 (`R.TheCap.test_the_cap_is_the_company_setting_and_zero_is_not_unlimited`). |
| 52e | Not applicable | Arrear. |

## 5. The mutation record

Method (from the notes): commit, mutate, run that test only, restore, check `git status` is clean. **I did not repeat any of these.** Only the DOM mutation and the two coordinator mutations have a failure line on record in what I read.

**Count problem.** `03-implementation-notes.md` §5 says "19 mutations", and the brief says "13 Python and 6 DOM". The §5 list names 16 semicolon-separated Python-side items (19 if the four in item 8 count separately) plus 6 DOM. The numbers do not reconcile, so I list what the notes name and I do not choose a total. The notes' sentence "each failed for the reason the test exists" is the engineer's claim. The failure line is not recorded for any item except where shown.

| # | What was changed (from the notes) | Failure produced |
|---|---|---|
| 1 | Second run writes nothing | not recorded |
| 2 | One person's error does not undo the rest | not recorded |
| 3 | `mark_all_seen` clears only ours | not recorded |
| 4 | The feed hides a Desk row of the same type | not recorded |
| 5 | Cap zero is not "unlimited" | not recorded |
| 6 | Over-cap send refused before any row | not recorded |
| 7 | The same-request refresh | not recorded |
| 8 | Paired scans; waiting request; switch off; start date (four mutations in one list item) | not recorded |
| 9 | Renewal resets `creation` | not recorded |
| 10 | The hand-over date sum | not recorded |
| 11 | The notice names no supervisor | not recorded |
| 12 | The repair pass | not recorded |
| 13 | `held_months` refuses a colleague | not recorded |
| 14 | HR's line buckets | not recorded |
| 15 | The strip | not recorded |
| 16 | The 4-lite pin | not recorded |
| 17 | DOM: error branch replaced by `if (false)` | State D drew `✓ No held days ... Earlier months are clear too.` and the test failed on exactly that (notes §3). |
| 18 | DOM: skeleton | not recorded |
| 19 | DOM: arrows not keeping the check | not recorded |
| 20 | DOM: `?held=me` not opening the oldest month | not recorded |
| 21 | DOM: first-sight line for another person | not recorded |
| 22 | DOM: the `?held=me` listener | not recorded |
| C1 | Coordinator, 12 Dec 2026: the 4-lite payslip sentence in `payroll_month.py` | The failure line was not given to me. **Not recorded.** |
| C2 | Coordinator, 12 Dec 2026: one extra statement added to `mark_all_seen` (the raised ceiling) | `AssertionError: 7 not less than or equal to 6`; nothing else in `test_notices_076` failed. |

**Not mutation-tested on record:**

- All 16 tests in `test_held_qa_104.py`.
- The holiday test, which I judge cannot fail (AC-23 e).
- The approved-leave rule, which has no test.
- The Company save guard.
- The patch test.
- The two statement-ceiling arms. C2 failed the standing bound in `test_notices_076`, not the isolation file.

## 6. Measured statement counts

These are **proven by the coordinator's runs of 12 Dec 2026** with the same spy on both refs, single runs, nothing else on the site. I read the tests that pin them; I did not re-run them.

| Call | `origin/dev` | Branch | Ceiling |
|---|---|---|---|
| `notices_feed` | 12 | 12 | 14 |
| `mark_all_seen`, no held row | 5 | 5 | 5 (Arm A) |
| `mark_all_seen`, one held row | n/a | 6 | 6 (raised from 5 by Surbhi, 12 Dec 2026) |

- `mark_all_seen` was measured at held = 0, 3 and 8 rows, giving 5, 6, 6. The cost is **fixed, not per row**.
- **Pins:** `test_held_statement_ceiling_104.py` Arm A (`<= 5`, no held row) and Arm B (`<= 6`, one held row), and `test_notices_076.test_it_is_one_statement_for_a_long_backlog`. Its seed now carries a held row and bound is 6. Before this change the seed had none and could not fail for the case that matters.
- **A fault that fell out of this:** `test_grooming_066._wipe()` did not delete held notice rows, so a held row left behind made four unrelated tests in `test_notices_076` fail, with growing counts. `notices.HELD` now joins that delete. `notices.ADVANCE` (slice 095) is still missing from it and has not yet caused a failure.
- **Caveat on the 12 for `notices_feed`:** see AC-17. No standing test seeds a held row for the feed count.
- **Query counts not measured:** the daily job (the notes say "not timed"), `held_months` p95 (bar 500 ms), the DTC-sized run (bar under 60 s).

## 7. The three banned test shapes

I checked all 67 Python tests by reading them, and the DOM file by reading. **I did not run any of them**, so "found none" is a statement about the code, not about a run.

**1. A test with no assertion: none found.** A script counted assertion calls in every `def test_` of the four files. Every test has at least one. Every DOM check goes through `yes()`, and the script exits non-zero on any failure. Weak spots in the same family, where an assertion exists but could pass without proving the behaviour:

| Test | Problem |
|---|---|
| `R.test_a_hostile_reason_reaches_no_notice_text` | One assertion, inside a loop. Never checks the loop has rows or that the send was accepted. |
| `R.test_a_holiday_gets_no_row_and_matches_the_screen_rule` | No holiday is seeded; compares two readers over an empty list; the "no row" half is not asserted. The name promises more. |
| `R.test_hr_with_no_company_sees_nothing_and_a_manager_is_refused` | The body tests only that a manager is refused. The "HR with no company" half is tested properly in `Q` (AC-5, AC-47). Name overclaims. |
| `R.test_the_cron_line_is_there_exactly_once` | Checks the handler under that key, not that it is the only new line. |
| `R.test_a_second_run_the_same_day_writes_nothing` | Would pass if the first run wrote nothing; a neighbouring test shows it does write. |
| Several `R` negatives (a, b, d, before-start) | No positive control inside the test; the base class and the break-tests cover them. |

**2. A test asserting what it just set: none found in the strict sense.** The tests that set data first (`test_the_cap_is_the_company_setting...`, `test_a_save_cannot_move_the_start_date...`, the patch test) set a database value and then assert through the reader or guard function under test, so a broken function fails them. In `DOM`, `paint()` writes `acState` and asserts the rendered banner. That tests the drawing function, not the loader, and the loader is covered by the tests that call `acOpen` against a stub server (`held_months` returns `{}`, a failure, a good answer). Two items stay open: the AC-35 test reads source text for a `drT("...")` call, not a comment, which is right; and the cron-line test pins a literal in `hooks.py`, which is a config pin and can fail.

**3. A `setUp` error meaning the test never ran: not found, but not settled.**

- No `skip`, `expectedFailure` or swallowed exception in the four files (`grep` empty).
- Every fixture chain runs through `setUpModule` -> `test_held_team_086.setUpModule` or `test_grooming_066.setUpModule`. A failure there makes errors, not passes.
- The engineer reports `OK` for `R` (40) and `M` (9) with those counts, so they ran. No result is recorded for `Q` (16) or `C` (2) in the notes. The coordinator's C2 mutation ran the 076 module with a failing assertion, which means that fixture works.
- **What would settle it:** read the final totals of the full run and check `Q` and `C` show their counts, with `Q` showing exactly 1 failure (AC-35).
- **Leak risk, not checked:** `HeldMonthsOverHttp.setUp` commits and its test sets an employee to `Left` and commits, with no restore in the test. It leaves rows behind between tests. Per project lesson 2, a leak shows as a test that passes alone and fails in the full run. Read the full run for it.

## 8. Not automated, and what a person must do

Each item is a person's job. Click-by-click cases (Desk or ESS portal, each screen named, each label read from the screen) are **not written here**; I have not read the live menu names. Labels I did read from the code are quoted.

| # | Check | Where | Who | Why |
|---|---|---|---|---|
| H1 | **Dev's and production's System Settings `time_zone`.** Nobody has read it. Until read, nobody can say the 07:00 job fires at 07:00 India time. The test site's value is empty (NULL). | Desk, System Settings (`https://dev.alvoraa.co/app/system-settings`; the field's on-screen label I did not read) | System Manager. Reading dev is a dev-stage action and needs Surbhi's word. | OPS-25, AC-31 |
| H2 | **The 07:00 job's real first run on dev.** Read the `Scheduled Job Type` row and `last_execution`, run the job twice, count rows written (first run writes, second 0), read the `Email Queue` count before and after. | Desk, dev | Engineer, with Surbhi's approval | OPS-24, 60, 61 |
| H3 | **The Company form.** Four fields in the Held Days section. Labels in code: "Most People In One Bulk Send", "Payroll Runs On Day", "Send Daily Held-Day Reminders", "Reminders Start On" (read-only). Check the labels, the help text, a save with 80 and 31 (refused with the AC-38 sentences), and that 28 and an empty value save. | Desk, Company form (the section's own title not read) | System Manager | AC-38 |
| H4 | **The banner, the first-sight line, "Open it", and the sheet's buttons** on a real phone: the four states, the 44 px buttons, focus ring, Escape closing the sheet, Close and Open it on one line, nothing styled red, the skeleton within 300 ms on a slow connection. | ESS portal, `https://dev.alvoraa.co/hrms-employee`, Attendance (menu names not read) | Employee and manager, on the browser/phone | AC-10, 11, 25, 69 |
| H5 | **The held list for a supervisor**: strip, empty time fields, "3 people ready", "Send 3 to HR", the over-cap sentence, the after-send sentences, and `?held=team`. | ESS portal, held list (screen name not read) | Manager | AC-32, 36 |
| H6 | **HR's close line** on the held list. Check with an HR login scoped to one company, and with one with no company or branch (must show zeros). | ESS portal, HR Attendance held view (`heldall`, name from the spec; screen label not read) | HR Manager | AC-46, 47 |
| H7 | **A restore of a backup to a throwaway site**, the dry run per `REHEARSAL.md` (the in-scope steps), the rollback drill, and landing proof per deploy. None has been done. | Server and dev stack | DevOps, Surbhi's approval for each command | OPS-49 to 51, AC-70 |
| H8 | **The seven-day watch after release**, five checks, owner Surbhi or a named person. Stop rule: any `Email Queue` change is a stop; one report of a reminder about a day the person cannot fix switches Part 1 off first. | After release | Surbhi or named person | OPS-48, AC-71 |
| H9 | **Counsel's condition (PRIV-5 / AC-45).** Decide D-4: how a supervisor-filed time reaches the employee's register notice or payslip. | Decision | Surbhi and counsel | Section 0, finding 1 |
| H10 | **Whether DTC's frontline staff have a login and address** (OPS-4, still open). The reminders reach nobody without one. | Dev/production data read | Surbhi's approval to read | brief Q9 |
| H11 | **Measured performance**: `held_months` p95 under 500 ms, the daily job under 60 s on a copy of DTC data, Attendance and Home on a slow-3G profile (budget 2.5 s p95). Not measured. | A restored copy | DevOps | OPS-35, M1 to M5 |
| H12 | **PRIV-6 / AC-68 retention:** that Log Settings on DTC does not change Frappe's 180-day Notification Log clean-up. **Not checked.** | Desk, dev | System Manager | AC-68 |

## 9. Defects and untested controls, ranked

| Level | What | Owner |
|---|---|---|
| P1 | AC-35 not built; its test fails by design. AC-48 draft-slip message not built. AC-49's no-supervisor mark and counts not built. Verdict stays Fail until Surbhi accepts them in writing or they are built. | `hrms-fullstack-engineer`; Surbhi |
| P2 | AC-45 / PRIV-5 compliance condition open, test not written. | Surbhi, counsel |
| P2 | `test_a_hostile_reason_reaches_no_notice_text` may pass vacuously (SEC-8, PRIV-1). | test engineer |
| P2 | AC-23 (c) approved leave has no test; (e) holiday test cannot fail. Both are "no reminder for a day the person cannot fix", which the brief names as kill criterion 5. | test engineer |
| P2 | No test on the job's enqueue arguments, `timeout`, log line (OPS-29, 30, PRIV-7); no statement count across headcounts (OPS-31). | test engineer |
| P2 | `notices_feed` has no automated pin with a held row (AC-17, OPS-39). | test engineer; coordinator to say what the 12 seeded |
| P2 | Time zone unread (OPS-25). | Surbhi, System Manager |
| P3 | Notes claim `modified` is re-read on renewal; the test reads `creation` only (AC-21). Correct the notes or add the assertion. | engineer |
| P3 | 19 mutations: the notes' count does not reconcile with their own list; the 16 `Q` tests have no break-test on record. | engineer; test engineer |
| P3 | Mis-named tests: the HR-no-company test and the holiday test. | test engineer |
| P4 | `notices.ADVANCE` missing from `_wipe()`. Not yet biting anybody. | note only |

**Intentional trade-offs on record** (not defects): the supervisor's row is not refreshed at send time, only at 07:00; reminders grow as held days accumulate; the cap is 20 by default (was 50); AC-29 and AC-26 disagree and the code deletes rows on switch-off. **Dangerous debt:** none found. The hollow tests above are temporary debt, to fix before release.

## 10. Subtract pass

What I considered deleting from the test files: `R.test_the_cron_line_is_there_exactly_once` (a config pin that can only fail on a bad merge, which is its job; kept); `R.test_hr_with_no_company_sees_nothing_and_a_manager_is_refused` (its real half is covered by `Q`; **rename or delete**, and I did not edit it because this task is the report); the holiday test (**fix or delete**, it cannot fail). I removed nothing; I wrote no test code and added nothing.

## 11. The full-app suite

Full `bench run-tests --app alvoraa_portal`: RUNNING at the time of writing — 1,698 of 5,215 tests passed with 0 failures when last read at 14:04 on 12 Dec 2026. The coordinator will replace this line with the final totals.

## 12. Three tests that could not fail, fixed (12 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`. Starting HEAD `00ac61a3b`; fixes committed as `7cd4de27e` then `459e460d2` (the final code under test). Bench `a104t-bench`, site `test_site`, one test chain at a time, nothing else running (checked with `pgrep` before each run). File: `alvoraa_portal/alvoraa_portal/tests/test_held_reminders_104.py`. No product code was changed; every break below was undone with `git checkout` and `git status` showed no code change afterwards.

Command, per test: `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_held_reminders_104 --test <name>`.

### 12.1 What was wrong, what changed, and the break-test for each

| # | Test | Fix | Break (in the code) | Failure line seen |
|---|---|---|---|---|
| 1 | `test_a_holiday_gets_no_row_and_matches_the_screen_rule` | Seeds a real Holiday List with a holiday on the test day and a submitted Holiday List Assignment for this employee. A control run first proves the day gets a row before the holiday exists. Then asserts the screen rule sees the day, the batch reader agrees, and the reminder removes the row. The docstring says which path is used. | 1a. In `held_reminders.fixable_days` remove `or str(day) in holidays.get(r.employee, ())`. 1b. Make `held_reminders._holidays` return an empty set for everyone. | 1a. `AssertionError: Lists differ: [{'name': 'l5dd8e8fh9', 'subject': '1 day [197 chars]rt'}] != []` (a row is written for a holiday). 1b. `AssertionError: Items in the second set but not the first:` (batch differs from the screen rule). |
| 2 | `test_a_hostile_reason_reaches_no_notice_text` | See 12.2. Now asserts the send filed 1 request, that the hostile text is stored, and that the employee's "Your supervisor added" notice exists, before checking every row for `<`, `onerror` and `alert(1)`. | In `held_reminders.tell_employee` append the request's stored explanation to the notice body. | `AssertionError: '<' unexpectedly found in 'Your supervisor added 6:30 PM for 15 Nov. ... x > y "z" onerror=alert(1) a<b ...'` |
| 3 | `test_a_new_day_renews_the_same_row_unread_and_dated_today` | The setup now sets `modified` back to 2020 as well as `creation`; after the run it asserts both are today. | In `_put` drop `"modified": now` from the renewal write (`held_reminders.py` line 289). | `AssertionError: datetime.date(2020, 1, 1) != datetime.date(2026, 11, 20)` |

Clean-code results, same tests after restoring: all three pass (test 1 14.8 s, test 2 20.1 s, test 3 15.5 s in the module run). Labels: break results are **proven** (each test passed on clean code, failed on the broken code, ran by me). The test-2 clean pass was first run after the rewrite described below.

### 12.2 A bigger finding inside test 2

**The test as first written did not test what its name says, and the guard I added exposed it.** With the row assertion in place, the first run failed with `sent: 0`, sentence "Not sent. Please write the reason without < and > around a word...". The door (`punch_fix`, ALV-436) refuses `<img src=x onerror=alert(1)>` before any request is filed, so no notice was ever written and the old loop saw no rows. It passed on nothing, as you suspected, but it could also never have reached a notice in any version of the code.

What I did: the string `<img ...>` is refused at the door, and slice 086 already tests that refusal, so I did not duplicate it. This test now sends text the door lets through: `x > y "z" onerror=alert(1) a<b`. That is checked to be filed and stored (so only the notices can be clean), and the employee's notice (the one place a reason could leak) must exist. The loop is no longer vacuous: break 2 above shows it fails when the reason reaches a notice.

Consequence for the slice notes: the sentence "`<img src=x onerror=alert(1)>` in a reason never reaches a notice" is true only because the door refuses it; this test proves the second line of defence, with text that is not refused. Inference, not tested: a reason that reaches a notice through a path that bypasses the door (a direct Attendance Request insert) is not covered here.

### 12.3 The module, on the finished code (HEAD `459e460d2`)

`bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_held_reminders_104`: **Ran 40 tests, 39 passed, 1 failed.** Ran by me, 595 s, site `test_site`, schema from this branch.

The one failure: `test_hr_gets_one_counts_only_line_and_the_buckets_add_up`: `AssertionError: Tuples differ: (2, 1, 19) != (1, 1, 1)`. It fails the same way run alone. **It is not one of the three, and it is not caused by this work.** `held_close` counts the whole company, and the site holds old slice 085 data in "ALV085 Company": 19 submitted Held days (you said 18; I count 19) and 13 waiting requests, all created in one batch at `2026-11-20 12:00` (site clock now 12 Dec), so none came from today's runs. The test expects only its own three fixtures. This is the same shape as the three tests fixed earlier today: it counts the site, not its own fixtures. I did not touch it, `held_close` or `close_counts`, as instructed, and I did not delete the old rows. Fix it the same way (count only its own fixtures) or run it on a clean site. Severity P2 (a test that lies on a dirty site; CI builds a fresh one).

### 12.4 Not done

No full-app run. Nothing pushed. The rebase onto `origin/dev` `c7458e300` not done. Section 11 left unchanged.

### 12.5 Subtract pass

Removed from the test code: a first draft of a count assertion for test 2 that was convoluted; replaced by the one `self.requests(...)` check. Added nothing beyond the three tests' own assertions, one control run and cleanups for the holiday fixture.
