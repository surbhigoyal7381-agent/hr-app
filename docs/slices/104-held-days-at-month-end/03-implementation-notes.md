# Slice 104: implementation notes

Built on worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`.
Base: `origin/dev` `c4acd35b5`, plus `d09fcf841` (the UX designer's `ux-learnings.md` notes, 8 lines, committed unchanged so the rebase could run; **not the engineer's work**, and it must be named as such in any push list). My commits: `56e11806a` (4-lite), `82879b84a` (parts 3, 1, 0b), `b533d179f` (part 2) and the final one that adds this file. **Nothing is pushed. Nothing touched dev or production.** Tested on my own stack (`a104-bench`, site `test_site`).

## 1. What was built, file by file

Rung of the ladder for every part: **new code in the existing app**, and no new DocType. Four Company Custom Fields, one cron line, one hook line, one patch. Cheaper rungs were rejected in the impact analysis (nothing already sends a standing reminder or a month-spanning count).

| File | What | Why |
|---|---|---|
| `payroll_slip.py`, `payroll_month.py`, `payroll_rules.py` (comment) | Part 4-lite: the slip comment and the month note no longer promise an Arrear or a manager. Stale comments fixed (`payroll_month.py:26`, `payroll_rules.py:355`) | They were false |
| `held_day.py` | Four Company fields (`alvoraa_bulk_send_max`, `alvoraa_payroll_day`, `alvoraa_send_held_reminders`, `alvoraa_reminders_from`); save guard refuses a cap outside 1-50 and a payroll day outside 1-28, and keeps the start date server-owned; `bulk_cap()` and `payroll_day()` readers | Part 3, and the switch for part 1 |
| `held_team.py` | `send_held` and `send_bulk` read the manager's company cap once, before the row loop; `held_days` and `bulk_days` return `send_cap`; `held_days` returns `strip`. `BULK_MAX_ROWS` removed | Part 3, part 2 |
| `patches/v1_0/held_reminders_start_104.py` + `patches.txt` | Calls `held_day.after_migrate()` first (patches run before it), then turns the reminder on from 2026-12-01 where held days are on | S-1 |
| `held_reminders.py` (new) | The 07:00 job, `fixable_days` (batched), one renewed row per person, supervisor row, D3 notice and its repair pass, `close_counts`, `strip_for`, same-request refresh | Parts 1 and 2 |
| `notices.py` | A "held" kind (type Alert plus our marker or fixed words), pinned after announcements, counted from the list already read, cleared by `mark_all_seen` by marker | Part 1 |
| `attendance_correction.py` | `held_months` (the check), `held_close` (HR's line), D3 call at the end of `raise_for_report` | Parts 0b, 2 |
| `hooks.py` | One cron line `0 7 * * *`; one `after_insert` on Attendance Request | Part 1 |
| `public/js/ess/portal.js`, `public/css/ess/panels.css` | The four-state banner, the first-sight line, `?held=me`, `sendCap()`, the strip, the close line | Parts 0b, 1, 2, 3 |
| `scripts/run_dom_tests.js` | New test registered; expected count 55 to 56 | Pin |

## 2. Acceptance criteria

Satisfied and tested (python unless marked DOM): AC-1 (counts; the `can_fix` half was dropped by decision), AC-2, AC-3, AC-4, AC-6, AC-7 (python: the call raises; DOM: grey, never green), AC-8 to AC-11 (DOM), AC-13 (DOM), AC-14, AC-15, AC-17, AC-18, AC-19, AC-20, AC-21, AC-22, AC-23 (a) to (e), AC-24, AC-25 (words), AC-26, AC-27, AC-29, AC-30 (partly), AC-31 (cron line), AC-32 (DOM), AC-33, AC-34, AC-36, AC-37, AC-38, AC-43, AC-44, AC-46, AC-47 (counts only; scope test below).

**Not satisfied or not proven (each is a gap, listed in section 7):** AC-5 (HR with no company or branch: the code uses `_scope_conditions`, but I wrote no test for the HR-no-scope case), AC-12 (the grep count `1957` was not run; statement count is equal for 1 and 3 months, tested), AC-16 (the supervisor row is built and tested, but not read back through `notices_feed` as the supervisor), AC-23 (f) (the spec has no definition), AC-30 (the 450-person chunk-2 kill test was not written; one person's error is tested), AC-31 (the time zone reading, below), AC-35 (the "No supervisor on the portal" mark on HR's list row was **not built**; only the count is in the close line), AC-45 (waiting on D-4), AC-49 (only the part that is not about an arrear).

**The nine arrear ACs are out of scope and are listed, not fixed:** AC-28 (the arrear sweep half), AC-39, AC-41, AC-42, AC-48, AC-49 (its `no open month` and `held again after payment` counts), AC-50, AC-51, AC-70, AC-71. They still mention an Arrear. The spec owner should mark them as belonging to the arrear slice. AC-42 also has its own problem: it asserts 0 rows for days before the start date, which is the old default (S-1 changes it).

**On AC-38, "0 refused":** the save guard `_check_slice_104_fields` refuses 1-50 violations by field, range and value, but an Int field cannot tell 0 from empty, so a typed 0 is not refused on the way in; it reads as "the default, 20" on the server. The coordinator's reading is that this is a defensive reading of stored values; I did not test a typed 0 being refused and I do not claim it.

## 3. Where "a failed check shows grey, never a false green" is enforced (S-2)

In exactly one place, `acHeldInner` in `portal.js`. The green branch (state A) is reached only after three earlier branches have been passed: (1) held days are off and nothing earlier is held, which returns no banner; (2) `ph.loading` or no answer yet, which returns the skeleton; (3) `ph.error` or no answer, which returns the grey box with **Try again**. Only then can it reach `earlier.length === 0` and draw the tick. A late answer for another person or an older ask is dropped (`acState.held === h`). Proof: the DOM test draws each of the four states and asserts no tick and no `.ok` in the skeleton, grey and no-answer states. **Break-test:** replacing the error branch with `if (false)` made state D draw `✓ No held days ... Earlier months are clear too.` and the test failed on exactly that (section 5).

## 4. The seven non-functional dimensions, re-assessed against the code written

| Dimension | Before | After | Verdict |
|---|---|---|---|
| Performance | No reminder; banner counts one month | `notices_feed` **12 statements** (ceiling 14) — **measured on both refs 12 Dec 2026: 12 on `origin/dev` and 12 on the branch, so the held kind really does add none**; `mark_all_seen` **6 once a held row exists** (ceiling raised 5 -> 6 by Surbhi, 12 Dec 2026). `held_months`: the subject lookups plus one read, equal for 1 and 3 months (tested). The job: per chunk of 200 about 8 batched reads plus one per distinct holiday list, and one write per changed person. **Not timed.** | neutral to degrades slightly (one more request on opening Attendance, about 1 KB) |
| Security | Cap was client-side | Cap, scope and payroll day all enforced on the server. `held_months` has no scope rule of its own (uses `_subject`). `held_close` uses `_scope_conditions` and refuses non-HR. One `ignore_permissions`, in one function (`_insert`); `CEILINGS` row = 1 | improves |
| Reliability | A held day could sit unfixed with no reminder | Idempotent: second run writes 0 (tested). One person's error is rolled back to a savepoint, so it cannot undo the others (this was a real fault I found and fixed). A failed notice never undoes a filing; the morning job repairs it | improves |
| Scalability | n/a | Chunks of 200, the switch re-read before each chunk, one job per company with `deduplicate`. The statement count follows the number of holiday lists, not people (parity test with the screen rule) | neutral; the 90-person day-one is the first real test |
| Maintainability | Two caps (50 and 20) in code | One cap setting. One `_insert`. Cost: a new 400-line module and the `held_reminders` / `notices` / `attendance_correction` import chain | neutral |
| Data integrity | A renewed row kept its old date | A renewed row resets `creation` and `modified` (re-read in a test), so the feed order and "Today" are right and Frappe's 180-day clean-up does not take it. The start date is server-owned: a client save cannot move it | improves |
| Compliance / privacy | None of the new text existed | Fixed sentences with dates only: no name, amount, reason or supervisor on any notice subject (tested, including a hostile reason string). The supervisor's name is only inside the sheet of the employee's own D3 notice. No email: type Alert, and no `sendmail` in the module (tested, plus a positive control that the Email Queue counter works is **not** in my test, see gaps). Counts only in the supervisor row and in HR's line | improves; one open point, D-4 |

## 5. Tests, proof and break-tests

| Suite | Result |
|---|---|
| `test_held_reminders_104` (40 tests, includes the cap and part 2) | OK |
| `test_held_months_104` (9) | OK |
| `test_notices_076` (30), run unchanged except one registry line | OK |
| `test_bulk_fix_096` (44), `_qa` (21), `_edges` (16) | OK |
| `test_payroll_month` (42 in the module) | OK |
| `test_portal_security_010` | ceiling test passes; 13 errors, all `No module named frappe.core.doctype.individual_goal` or `kpi`: the goals app is not installed on my test site. **Not caused by this slice; not checked against a baseline** |
| `test_held_day_085` | 6 failures, all `the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py`: my bench mounts the apps, not the repo `scripts/` folder. **Bench setup, not code; the file exists in the worktree** |
| `test_held_team_086` (33) | OK (after the cap fix described below) |
| DOM `portal_held_months_104_test.js` | 39 passed, 0 failed |
| Whole DOM suite (`scripts/run_dom_tests.js`) | 56 run, 0 not run, 0 failed (exit 0) |

**Break-tests** (committed first, mutate, run that test only, restore; 19 mutations, each failed for the reason the test exists): second run writes nothing; one person's error does not undo the rest; `mark_all_seen` clears only ours; the feed hides a Desk row of the same type; cap zero is not unlimited; over-cap send refused before any row; the same-request refresh; paired scans, waiting request, switch off, start date; renewal resets creation; the hand-over date sum; the notice names no supervisor; the repair pass; `held_months` refuses a colleague; HR line buckets; the strip; the 4-lite pin; and six DOM mutations (error branch drawing green, skeleton, arrows not keeping the check, `?held=me` not opening the oldest month, first-sight line for another person, the `?held=me` listener). Every one failed correctly. The files were restored by `git checkout` and `git status` shows them clean.

**Three real faults found by the tests, all fixed:** (3) the whole DOM suite found that an answer with no `months` list (an old stub) made the banner throw; it is now drawn as a failed check (grey), never clear and never a crash, with a test of its own. The first two: (1) a rollback inside the per-person loop undid every other person in the chunk; it now uses a savepoint. (2) My own cap test left the cap at 1 on the test site, because a send commits every row, so the 086 suite failed; its cleanup now commits.

**Changes to existing tests, and why they are registry updates and not weakened assertions (coordinator's request):**
- `test_bulk_fix_096.py`, `test_bulk_fix_096_qa.py`: they asserted `held_team.BULK_MAX_ROWS == 20` and `MAX_ROWS == 50`. `BULK_MAX_ROWS` no longer exists (the limit is the company setting, default 20). The first now asserts the company default is 20 and `MAX_ROWS` (the page length) is still 50; the second asserts the 20-row send against `held_day.BULK_CAP_DEFAULT`. The limits are asserted, not removed.
- `test_held_team_086.py`: the oversize refusal sent 51 rows and expected "50 at most"; it now sends 21 and expects "20 at most". Same assertion, the new default.
- `test_notices_076.py`: the pinned set of notice kinds gained `"Attendance"`. The disjointness test, which caught my first choice (`Attendance Request`, which is the inbox's), is unchanged and still passes.

## 6. Counts and facts

- **Statement-count gate. CORRECTED 12 Dec 2026 by the coordinator; the claim below it was wrong.**
  - `notices_feed` = **12 on `origin/dev` and 12 on the branch**, ceiling 14. Now measured on both refs with the
    same spy, so "the held kind adds none" is **proven**, not reasoned.
  - `mark_all_seen` = **5 with no held row, 6 once one exists.** The claim "I folded the held clear into the
    existing advance read and update to stay at 5" is **false**: it holds only while nobody has a held day, which
    is the one case this slice does not produce. Measured in two arms with identical seeds of 43 notices,
    differing only by one held row (`tests/test_held_statement_ceiling_104.py`). The cost is **fixed, not per
    row**: held=0 gives 5, held=3 gives 6, held=8 gives 6, so the clear is set-based as intended.
  - **Surbhi raised the ceiling from 5 to 6 on 12 Dec 2026** ("raise the ceiling to 6"), which is what the
    project's rule asks for: a ceiling moves on purpose, with the decision recorded. The bound in
    `test_notices_076.test_it_is_one_statement_for_a_long_backlog` is now 6, **and its seed carries a held row**,
    because the old seed had none and so could never reach the number it asserted. Break-tested: adding one
    statement to `mark_all_seen` fails it with "7 not less than or equal to 6", and nothing else in that module
    fails. **A 7th needs its own decision and its own line here.**
  - One fault fell out of this: `_wipe()` in `test_grooming_066.py` did not clear held notice rows, so a held row
    survived between tests inside a run and made four unrelated tests in `test_notices_076` fail with counts that
    grew as the module went on. `notices.HELD` now joins that delete. Slice 095's `notices.ADVANCE` is still
    missing from it and has not yet bitten anybody.
  - **Honest note on how this was found:** the coordinator first read much larger counts (17, 60, 108) and briefly
    took them for a per-row cost. Those came from running module tests against `test_site` while the full-app run
    was using it, which corrupts both. The figures above are from single runs with nothing else on the site.
- **Queries.** Reminder job: about 8 batched reads per chunk of 200, plus one per holiday list, plus one write per changed person. Designed for DTC's 495 people; the heaviest call was **not timed**.
- **Scheduler.** The `Scheduled Job Type` row after migrate: method `alvoraa_portal.held_reminders.enqueue_daily`, Cron `0 7 * * *`, not stopped. System Settings `time_zone` on my test site is empty (NULL). **I did not read dev's or production's value, so I cannot say 07:00 is India time** (OPS-25).
- **`track_changes`** on Notification Log: not set (read from `notification_log.json`), so resetting `creation` leaves no history row.
- **Permission enforcement points:** `_subject` (held_months), `_may_review` and `_scope_conditions` (held_close), `_team` and the company cap (both sends), the Company save guard.
- **Sensitive fields touched:** none. The notices hold dates only. The supervisor row holds counts only.
- **Fallback and kill switch:** the reminder switch and the hold switch, re-read before every chunk; off deletes the rows.

## 7. What else moved, and known gaps

**What came in from others:** 23 slice-174 commits (read in full and reported earlier; nothing of theirs touched), and `d09fcf841` (above). No conflicts. Every file I changed was proved clean after break-tests with `git status`.

**Known properties, not surprises:**
- Reminders grow without bound as held days accumulate, because the start date never moves after the first tick. Accepted (a held day stays fixable for ever). If it ever shows as a real cost, the answer is a cap on how many months back the notice names, not moving the start date. **Intentional trade-off.**
- The held list now sends at most 20 rows at the default (was 50). Approved as D-11. **Intentional trade-off.**
- AC-29 and AC-26 disagree; I delete the rows when a company switches off (one statement). The coordinator will fix the spec.
- The supervisor's row is not refreshed at send time, only at 07:00; the strip above the list is live. **Acceptable simplification.**
- The employee text that says the supervisor "has been asked" appears only when a payroll day is set and a reachable supervisor exists. Everything in part 2 is dormant until someone types a payroll day on the Company form (a dev-stage act that needs Surbhi's word).

**Gaps (label):**
- AC-35, the "No supervisor on the portal" mark on HR's list row: not built. **Temporary debt**; the close line counts those days under "not sent".
- No test for HR with no company or branch seeing nothing in `held_close` (AC-5, AC-47). The code path is `_scope_conditions`, which returns an empty `in` list. **Temporary debt; this should be written before release.**
- No positive control for the email counter (OPS-37) and no test that the 450-person chunk 2 restart ends in the same state (AC-30). **Temporary debt.**
- The `ignore_permissions` repo-wide count (AC-12, 1957) was not run. **Temporary debt.**
- The same-request refresh does not refresh the supervisor's row. **Acceptable simplification.**
- The 5 bench-environment failures in 085 and 010 above. **Not this slice; the first fails only because my bench does not mount `scripts/`.**
- The two videos (Hinglish and English) and the PM's final review are not done: they are separate steps.
- Release checks not done: nothing was run against a copy of DTC's data, and the patch's effect was not read back (I saw only its Patch Log row).
- No dangerous debt found.

## 8. Subtract pass

Deleted: `BULK_MAX_ROWS` (one cap, not two). Declined: a supervisor refresh at send time, a per-chunk progress table, any history of who was reminded, a second insert path (one `_insert`, one `ignore_permissions`). Nothing else.

## 9. Round of 12 Dec 2026: AC-35, AC-48 (draft), the log line, the two refusals, and what the break-tests showed

Built on the same worktree and branch. Commits: `be2d5de3e` (the four items), `67d48a32f` (three tests count their own fixtures, a test for the third refusal), `a55102220` (AC-29 test), `5a03ff478` (slice-103 test), `b647f6f58` and `d0977aa09` (the not-held fixture). The coordinator's `07b5cfe1d` (spec wording for AC-29) sits between them and is docs only. Nothing pushed, no rebase. Bench: `a104t-bench`, site `test_site`, one chain at a time.

### 9.1 What was built (rung: new code in the existing modules, no new DocType, no new setting)

| Item | Where | What |
|---|---|---|
| AC-35 | `attendance_correction.team_days`, `portal.js` `trDay` | For HR only (`may_review`), each held row on the page carries `no_supervisor`. True when `reports_to` is empty, or the supervisor is not Active, or has no login: the same rule as `held_reminders.run_company` (`reports_to in boss`). Two batched reads per page. The row shows `drT("No supervisor on the portal")`. A manager's rows carry no such key. |
| AC-48, draft slip only | `attendance_correction.decide`, `portal.js` `apToast` | The server returns `slip_note` ("Approved. The day is paid on November's slip, which is still a draft.") only when the request was for a held day, the draft slip was just re-priced (`held_slip == "refreshed"`) and the day is no longer Held. The page shows the server's sentence as is. The two final-slip sentences name an arrear and are **not built**; the old `slip_final` flag and its wording are untouched. |
| PRIV-7 log line | `held_reminders._log()` | The plain logger sits at ERROR in our images, so `.info` was dropped (ALV-391). `_log()` builds the logger at call time and sets INFO, the same idea as `security_logger`. The module-level `log` is gone. The line carries the company and six counts, no person. |
| AC-3, AC-4, SEC-17 | `attendance_correction._subject` | The non-report branch and the no-employee-record branch now go through `access.refuse(..., "SEC-17", "attendance_correction._subject", REQUEST)`, as the HR-scope branch does. The line holds the caller's login and no employee id. Same message text, same PermissionError. |

**The third refusal branch (no employee record) is kept.** One-line reason: it refuses a login that asked for a named employee it may not open, which is the same class of refusal as a colleague asking, and it has its own test and its own break-test (m3). Surbhi approved the colleague and non-report branches; this one is the coordinator's call to keep.

### 9.2 Break-tests (commit first, mutate one thing, run only the named test, restore, `git status` clean after each)

| # | Mutation | Test | Exact failure line |
|---|---|---|---|
| m1 | plain logger instead of `_log()` | `test_one_counts_line_reaches_the_log_file_and_names_nobody_PRIV7` | `AssertionError: 0 != 1 : /home/frappe/frappe-bench/logs/held_reminders.log gained []` |
| m2 | non-report branch back to a bare throw | `..._colleague_..._AC3` | `AssertionError: 0 != 1 : AC-3 wants one SEC-17 line; got []` |
| m2b | same | `..._manager_asking_for_a_non_report_..._AC4` | `AssertionError: 0 != 1 : AC-4 wants one SEC-17 line; got []` |
| m3 | no-employee-record branch back to a bare throw | `..._no_employee_record_..._AC3` | `AssertionError: 0 != 1 : []` |
| m4 | `no_supervisor` forced False | `..._nobody_on_the_portal_to_chase_it_AC35` | `AssertionError: False is not True : no reports_to` |
| m4b | flag given to every caller | `test_a_manager_does_not_get_the_mark_AC35` | `AssertionError: 'no_supervisor' unexpectedly found in {...}` |
| m5 | `slip_note` key renamed | `..._draft_slip_gets_the_sentence_AC48` | `KeyError: 'slip_note'` |
| **m5b** | held-day condition dropped | `..._not_held_gets_no_sentence_..._AC48` | **`Ran 1 test ... OK`. The test passed. It could not fail.** See 9.3. |
| m5c | draft-slip condition dropped | `test_no_draft_slip_no_sentence_AC48` | `AssertionError: 'slip_note' unexpectedly found in {...}` |
| m5d | "final" also counted | `..._final_slip_gets_no_draft_sentence_...` | `AssertionError: 'slip_note' unexpectedly found in {...}` |
| m6 | `apToast` line removed | `ToastPin` | `AssertionError: 'return res.slip_note;' not found in 'function apToast(...` |
| m7 | `trDay` line removed | `test_hr_list_row_carries_the_words_no_supervisor_on_the_portal_AC35` | `AssertionError: None is not true : HR's Held list never says 'No supervisor on the portal' (AC-35)` |
| m8 | an Attendance read added to the switched-off branch | AC-29 test | `AssertionError: 'tabAttendance`' unexpectedly found in 'SELECT ...` |
| m9 | a second delete | AC-29 test | `AssertionError: 2 != 1` |

### 9.3 m5b: the fourth test in this slice found unable to fail

m5b left its test green, so the test proved nothing. The other three (the holiday test, the hostile-reason test, the renewal test) are the coordinator's. Two repairs were needed. First, a control asserting the day is `Present` failed clean and mutated alike with `'Held' != 'Present'`: the fixture added a 12:00 scan to a two-scan day, which makes three scans, which is Held, so it was never a not-held day. The fixture now moves the leaving scan (`fix("17:30", aside=[names[1]])`), which keeps the day paired. Second, the controls stay in the test (day is Present, `held_slip` is "refreshed", `alvoraa_for_held_day` is 0). **Re-proof (`out4`):** clean run OK; run with the held-day condition dropped fails `AssertionError: 'slip_note' unexpectedly found in {...}`; file restored, tree clean.

**Four tests in this slice were found unable to fail.** Three are the holiday test, the hostile-reason test and the renewal test, which the coordinator is handling and which this round did not touch. The fourth is this one (m5b). Three of the four were found by reading; this one was found only by running a mutation. That is the honest record of how this slice was tested: a green test here was not evidence until it had been seen to fail.

**A fixture tripping over the feature it tests.** The first not-held fixture added a 12:00 scan to a two-scan day. That makes three scans, and this slice's own odd-scan rule holds the day, so the "not held" day was held. Whoever writes a fixture for a held-day feature should count the scans before and after the change.

### 9.4 The slice-103 failure was ours (proof, not inference)

`test_attendance_proof_103...test_ac9_the_default_is_the_baseline_for_a_new_company`, run alone: **error** `PermissionError: Only an HR Manager of this company or a System Manager can change the held-day settings.` With the one entry `BULK_CAP: str(BULK_CAP_DEFAULT)` removed from `COMPANY_DEFAULTS` (`held_day.py`): **Ran 1, OK**. Restored. Cause: slice 104's new default-on field (the send cap, 20) against a bare unsaved Company doc, which never passes through `insert()` (Frappe fills defaults there before validating, `document.py` `_set_defaults`), so the guard saw 20 against empty as a change by an HR user. **Production inserts are unaffected (inferred from that code path, not run).** The side that was wrong is the test's bare doc, so the fix is in the 103 test (one line, `doc.set(held_day.BULK_CAP, held_day.BULK_CAP_DEFAULT)` with a comment). Run after the fix: Ran 1, OK. The code was not changed.

### 9.5 The AC-29 spec ambiguity

AC-29 said that after the one delete "the company is silent". Read as zero statements on the second run, it contradicts the code: `run_company` calls `_delete_rows` on every run of a switched-off company, and from the second run it matches no row. Skipping it would need a read first, which costs the same one statement and which the AC forbids. The coordinator ruled the code right and the test wrong, and clarified the spec in commit `07b5cfe1d` (the clarification is the coordinator's, not mine): silent means it **writes nothing new**. The test now expects exactly one delete per run, no row back, and no Attendance, Request, Checkin, Leave, Holiday or Salary Slip table read. Broken both ways (m8, m9).

### 9.6 The stale rows, and three tests that counted the whole site

`test_site` holds 18 held days from slice 085's tests on 20 Nov 2026 (company `ALV085 Company`, one day, 15 Nov). Three tests counted every held day on the site, not their own: AC-47 other-company (19 = 18+1), AC-5/47 no-scope control (19 = 18+1) and AC-42 (20 = 18+2). They now count their own fixtures (the close line before and after the test's own held day; AC-42's cross-check limited to its own employees). The 18 rows were **not deleted**. After the change all three pass on the site that still holds them.

### 9.7 The seven dimensions, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | `team_days` gains two batched reads, only for HR and only when the page has a held row; both are bounded by the page size (50). No loop reads. Not timed. `decide` gains no query. The log line is one call per company per day. |
| Security | improves | Two refusals that wrote nothing now write one SEC-17 line each, so probing shows in `security.log`. The flag and the sentence are decided on the server; a manager gets no `no_supervisor` (tested and broken, m4b). No new `ignore_permissions`. |
| Reliability | improves | The job's counts line is now actually written, so a silent failed run is visible. Logging cannot fail the job (Python logging swallows handler errors). |
| Scalability | neutral | The two reads are per page, not per person across the company. |
| Maintainability | neutral | The "reachable supervisor" rule is now written twice (`held_reminders.run_company` and `team_days`). Two uses, so no helper yet; a third would justify one. `held_day.COMPANY_DEFAULTS` must carry every default-on Company field, which is what broke slice 103. |
| Data integrity | neutral | Nothing is written by any of the four items. `slip_note` is derived from the real slip state at approval time. |
| Compliance / privacy | improves | SEC-17 lines hold the caller's login and no employee id, name, reason or amount. The log counts line names no person (tested: the test asserts that the login, employee id, supervisor id and name are not in it). `no_supervisor` is shown to HR only and says nothing a supervisor could be blamed for. No new field in any list, export or notification. |

### 9.8 Gaps, left alone on purpose

- Final-slip Approve messages (they name an arrear) are not built, per the spec's arrear table.
- No Hindi rows in `hi.csv` for the new strings, as for slice 104's other strings.
- Other `frappe.logger(...).info` calls across the repo (`joiner_housekeeping.py`, `expense_evidence.py` and others) are very likely dropped the same way. Not fixed here; the coordinator is ticketing it.
- Not touched, Surbhi's to decide: `held_close` / `close_counts`, the unused `body` key, AC-45 / PRIV-5 / D-4, the rebase onto `c7458e300`, and the three tests that cannot fail (holiday, hostile reason, renewal).
- The 18 stale rows stay on `test_site`. Other tests that count site-wide would still be moved by them; I only fixed the three that failed.

### 9.9 The one run on the finished code (12 Dec 2026, after every edit of this round, tree at `404bbd869` plus a wording-only notes commit)

Whole modules, one chain, `a104t-bench`, site `test_site` (which still holds the 18 stale rows): `test_held_fixes_104` **Ran 9, OK**; `test_held_qa_104` **Ran 16, OK**; `test_attendance_proof_103` **Ran 27, OK**. Not run: the full app, which Surbhi's coordinator runs once after review.

### 9.10 Subtract pass: HR's close line deleted (12 Dec 2026, Surbhi: "delete it")

Deleted from the slice on Surbhi's decision, 12 Dec 2026 — the reviewer's F2: the line read every person in scope and 92 days of punches on a page load, it was never costed, and D-6 had already made it optional. AC-46 and AC-47 are marked out of scope in the spec, not removed.

- **Code removed:** `attendance_correction.held_close` and `HELD_CLOSE_KEYS`; `held_reminders.close_counts`; `trCloseLine` and its one call in `portal.js` (`trRows`). The `.hdl-strip` CSS stays: the supervisor's strip above the held list uses it.
- **Tests deleted** (they tested only the line): `test_hr_gets_one_counts_only_line_and_the_buckets_add_up`; `test_hr_with_no_company_sees_nothing_and_a_manager_is_refused` (both in `test_held_reminders_104.py`); `test_hr_with_no_company_and_no_branch_sees_nothing_in_the_close_line_AC5_AC47` (in `test_held_qa_104.py`).
- **Test re-pointed, not deleted:** `test_hr_of_one_company_never_counts_the_other_companys_days_AC47` was the only test that HR of one company cannot see another company's held days in HR's Held list. It is now `test_hr_of_one_company_never_sees_the_other_companys_held_days_in_the_list_AC5`, reading `team_days(only="held")` for both HR logins by membership (so the stale rows on the site cannot move it), with a control for each side.
- **Kept, untouched:** `test_hr_with_no_scope_is_refused_a_named_employee_and_it_is_logged_AC5` and `test_hr_of_company_y_is_refused_company_x_and_it_is_logged_AC5` (the `held_months` and `_subject` scope proofs). The "no scope sees nothing" property of the close line has no twin on the list: `team_days` gives a central HR login the whole site by design (its own comment, ALV-259 and ALV-619), so nothing was re-pointed there.
- **Left for the coordinator:** AC-49's first sentence ("the close line also shows counts of ... no open month ... held again after payment") goes with the line; its second sentence, the no-supervisor mark (AC-35), stays and is built.

**Proof of the deletion (12 Dec 2026, whole modules, one chain, `test_site` with the stale held days still on it):** `test_held_qa_104` Ran 15 OK (was 16); `test_held_fixes_104` Ran 9 OK; `test_held_reminders_104` Ran 38 OK (was 40; two close-line tests deleted). Break-test of the re-pointed cross-company test: with the company narrowing removed from `team_days`' HR scope it fails `AssertionError: 'HR-EMP-03521' unexpectedly found in {...}`; restored, tree clean.
