# Slice 177 follow-ups (ALV-699, ALV-702): senior architect review

**Verdict: SHIP WITH FIXES.** The change does what Surbhi approved, and I found no way to make a hand edit stick through save, submit or update-after-submit. Four small findings (all P3/P4). None blocks. Two are a few lines each and should land before the rule is switched on for any tenant.

`SHIP WITH FIXES` here means "ready to present for the push decision once the fixes are in or accepted in writing". It is not permission to push or deploy.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`. Diff `193f1c26f..5eaf8477a` (commits `16b6348e8` docs, `d936574eb` failing tests, `14bd89f54` fix, `5eaf8477a` more monitor tests, which landed while I read). `origin/dev` fetched on 17 Dec: nothing on it that this branch lacks, so no incoming work from others. Frappe source read inside container `a177-bench` (`apps/frappe/frappe/model/document.py`, `api/v1.py`).

**What I could not run.** The engineer was break-testing on `a177-bench` / `test_site` the whole time I reviewed, with a temporary uncommitted edit to `attendance_levels.py` in the worktree (the `STEP` filter removed from `monitor_waiting`). Running my own suite on the same site would have broken both runs, so **I did not re-run any test. Every test figure in `03-implementation-notes.md` is unverified by me.** I judged the tests by reading them. Someone must confirm the worktree is clean (`git status`) before this is merged; at the time I wrote this it was not.

Labels: **proven** = I read the code or source and saw it. **inferred** = follows from what I read. **not checked** = I did not look or could not.

---

## Findings, worst first

### R1 (Minor, P3): a REST cancel still writes the eight fields. Not new, but it answers "can any path still let a hand edit stick?"

- **Scenario.** HR (who has cancel rights) sends REST `PUT /api/resource/Attendance Request/<name>` with `{"docstatus": 2, "alvoraa_mgr_step": "Cleared", "alvoraa_mgr_step_by": "<some manager>"}` on a submitted request. → Frappe treats 1 → 2 as a cancel and runs only `before_cancel`, not `validate` (proven: `document.py` lines 1146-1148 set `_action = "cancel"`; lines 1416-1417 run only `before_cancel`; `api/v1.py` lines 50-58 copy the whole body onto the doc and call `save()`). `validate_update_after_submit` runs only for update-after-submit (proven, line 599). `guard_fields` is a `validate` hook only (proven, `hooks.py` line 300). → The cancelled row stores a "Cleared" step the manager never gave. → SEC-2 says "from any door".
- **Why only Minor.** (1) It was the same before this change; the old refusing guard was also `validate`-only (proven by the diff). (2) Only a user with cancel rights on the request can do it. (3) No screen shows the level trail of a cancelled request: `attendance_levels.py` line 609 shows it only for `docstatus == 1` or a decline (proven). The forged value would sit on a cancelled row nobody reads (inferred). Slice 103's proof fields have the same gap (inferred: `guard_proof_fields` is also only on `validate`).
- **Smallest fix.** Add `"alvoraa_portal.attendance_levels.guard_fields"` to the Attendance Request `before_cancel` list in `hooks.py`. `_doc_before_save` is loaded for a cancel too (inferred from `load_doc_before_save` in `save`), so the same restore works. One test: REST-style `doc.update({"docstatus": 2, STEP: "Cleared"}); doc.save()` leaves STEP as stored. Or accept it in writing as pre-existing debt with an owner.
- Update-after-submit (1 → 1) is closed: Frappe refuses any change to a field without `allow_on_submit`, and none of the eight has it (proven: `base_document.py` line 1278; `field_defs` sets no `allow_on_submit`).

### R2 (Minor, P3): the security log says "refused" when nothing was refused, and writes one line per field, not per attempt

- **Scenario.** HR opens a request. The manager acts (`write_step`). HR saves the old form. → `guard_fields` loops over the eight fields and calls `log_refusal` for each one that differs and is non-empty (proven, `attendance_levels.py` lines 160-167). In the stale-form case the step, the step-by, the step-on and the wait-days all differ, so HR gets **four** SEC-2 lines (inferred from the loop and the values `Alv699StaleForm.stale_form` sets). Each line says `"event": "refused"` (proven, `access.py` line 82), yet the save went through.
- **Why it matters.** AC-19 and SEC-2 now say "one security-log line per attempt". That is true only when one field is changed (which is all the AC-19 test does). Someone reading the log in an incident sees four "refused" lines from an HR user for a normal month-end save. With this change, a SEC-2 line no longer means "someone tried to tamper"; it can mean "HR had an old screen open". That is the trade-off Surbhi accepted, but the words in the log and the spec should match it.
- **Smallest fix.** Log once per save: collect the changed non-empty fields, then call `log_refusal` once after the loop. Optionally pass an endpoint text such as `"Attendance Request save (stored value kept)"` so the line does not read as a refusal. No new key, no new personal data. Then the AC-19 wording is true for every case.

### R3 (Minor, P3): one monitor test cannot fail

- **Scenario.** `test_alv702_a_request_raised_under_the_rule_unchanged_is_never_counted` (`test_levels_177_fixes.py` line 499) inserts an unstamped request **today** and checks the count did not move. A request made today is inside the HR wait, so `monitor_waiting` would not count it even if the stamp filter were deleted (proven: the `creation < cutoff` filter, line 355). The test passes whatever the stamp filter does.
- **Fix.** Delete it. Commit `5eaf8477a` already covers the same rule properly: the `unstamped` and `hr_only` requests are made 9 and 10 days old in `test_alv702_waiting_past_the_wait...`, so dropping the stamp filter would make that test fail (inferred from reading). The engineer was break-testing these filters while I reviewed; I did not see the outcome.

### R4 (Nit, P4): AC-19 says REST `PUT`, the tests use an in-process `doc.save`

The tests (`test_levels_177.py` line 235, `_qa.py` line 230, `_fixes.py` line 382) call `doc.save(ignore_permissions=True)`. No test in the `test_levels_177*` files sends a REST PUT (proven by grep for `PUT` and `api/resource`). The REST door ends in the same `doc.save()` and so the same `validate` hook (proven, `api/v1.py` lines 53-58), so the behaviour is covered (inferred). This is an acceptable simplification; the AC words could say "a save" instead.

No Blocker. No Major.

---

## What I checked and found right

- **Every writer of the eight fields uses `db_set`, so the restore cannot undo a legitimate write (proven).** Grep of `alvoraa_portal` and `hrms` outside tests: the only writers are `stamp_rule` (before_insert, new docs, guard skips new docs), `write_step` (line 288), `verify_manager_proof` (line 434) and `decline` (line 462), all `db_set`. `_approve_as_manager` (line 476) calls `doc.update` only on review fields, not the eight, and writes the step with `write_step` first. Other modules (`register_notice.py`, `attendance_correction.py`, `punch_fix.py`, `inbox_api.py`) only read them.
- **Submit is judged on stored values (proven).** Frappe runs `validate` before `before_submit` on a submit (`document.py` lines 1413-1415), and `guard_fields` is in `validate`, so the stale form is reset before `attendance_levels.before_submit` reads `STEP` and `clear_is_valid`. `Alv699StaleForm` tests this, and the decline stays final.
- **Order with slice 103.** `guard_proof_fields` is still after `guard_fields` in `validate` (proven, `hooks.py` lines 300-302). Unchanged.
- **Empty values.** `_same` treats None and "" as equal; a 0 against None compares unequal but is restored without a log line (inferred from `_same` and the `not in (None, "", 0)` test). Fine.
- **The log line holds only user id, endpoint, doctype, document name and rule (proven, `access.py` lines 79-90).** No field value is logged, so the value someone tried to send is not in the log. That is the existing SEC-17 shape; nothing new is exposed.
- **Monitors.** No `@frappe.whitelist`, no caller outside tests (proven by grep), run only by `bench execute`. Filters are built from constants and server dates; nothing from a user reaches the query, so there is no injection surface (proven). Output is two or three integers; no names, logins or request ids (proven by reading; also asserted by `test_alv702_the_answers_hold_counts_only...`, which would fail if a key were added). `monitor_waiting` is 2 queries; `monitor_hr_without_manager_step` is 3 `count` queries (the docstring of the first says "two queries", which is right for that one). At DTC's size (a few thousand requests) these are a few small counts run by hand; no index needed (inferred, not measured).
- **Monitor logic against AC-91.** Waiting = draft, stamped for a manager, no manager step, not declined or withdrawn, created before today minus the wait. Oldest = smallest `creation` among those. Counts by stored word use `alvoraa_mgr_step_on`, which `write_step` sets at HR's decision, so "last 14 days" is the decision date (inferred). Calendar days, not working days, as she agreed; documented in the docstring and `07`.
- **Query-count tests (`test_approvals_099`, `test_break_and_reason_alv328`, `test_attendance_request_shift_346`).** The guard adds no query: the stored row is already loaded by Frappe before `validate` (proven, `load_doc_before_save`, line 1432), and `log_refusal` writes a file, not the database. The monitors are not called by any request path. So these budgets cannot move from this diff (inferred). **Not re-run by me** (see top).

## AC and SEC verification

| Item | Status | Evidence |
|---|---|---|
| AC-19 (as changed 17 Dec) | Met for save and submit; partial on the cancel door (R1); "one line per attempt" true only for one field (R2) | `guard_fields` lines 159-167; tests `test_ac19_...ignored_and_logged...` (`_qa`), `Alv699StaleForm` (3), `test_ci_a_blanking...` |
| SEC-2 (as changed) | Discharged for save / submit / update-after-submit; cancel door open (R1, pre-existing) | as above plus Frappe `_validate_update_after_submit` |
| AC-91 | Met | `monitor_waiting`, `monitor_hr_without_manager_step`; `Alv702Monitor` (one test hollow, R3) |
| OPS-22 / OPS-8d (counts only, never a list of managers) | Discharged | return shapes; key-set test |
| 07 monitoring | Updated with the two commands and the calendar-day caveat | `07-devops-inputs.md` diff |

## Seven dimensions: impact analysis claim vs. what was built

| Dimension | Claim in `08` | My finding |
|---|---|---|
| Performance | neutral; monitors 2 queries | Neutral for request paths (proven). Second monitor is 3 queries, not 1; harmless, run by hand |
| Security | degrades slightly (silent restore + log) | Agreed. The write hole is closed for save/submit; the cancel door was already open (R1); the log now mixes stale forms with tampering (R2) |
| Reliability | improves | Agreed: HR's stale submit works and is judged on stored values |
| Scalability | neutral | Agreed |
| Maintainability | improves | Agreed; guard is shorter. Risk noted in `08`: a future writer using `doc.save` would be silently undone. The existing tests that write via `write_step` then save would catch a broken guard, not a broken future writer (inferred) |
| Data integrity | improves | Agreed for save/submit |
| Compliance / privacy | neutral | Agreed: no new personal data in logs or output |

## What to delete

- The hollow test in R3.
- Nothing in the product code. The two monitor functions are the cheapest rung that lets the test run the same code the operator runs; no endpoint, report, job or setting was added. No new DocType, field, hook or flag.

## What was done well

- Red first: the stale-form tests were committed failing (`d936574eb`) before the fix, and the notes say which one is a control that passes both ways.
- Choosing "stored value wins" removes the question the server could not answer (stale form or tamper?) instead of guessing at it, and it makes `before_submit` judge real values.
- The monitors went in as plain functions with no endpoint, so there is nothing new to guard.
- The notes say plainly what was not break-tested, which is why this review could find R3.

## Confidence

- **High** on the code paths (read in full, Frappe source checked in the container).
- **Not checked:** I did not run any test, because the shared `a177` site was in use by the engineer's break-test with an uncommitted source edit. Before merge: confirm `git status` is clean in the worktree and run `test_levels_177_fixes`, `test_levels_177`, `test_levels_177_qa`, `test_approvals_099`, `test_break_and_reason_alv328`, `test_attendance_request_shift_346`, one module at a time.
- **Not checked:** the R1 cancel path end to end on a bench (traced in source only). Live tenant rule values.

Subtract pass: I removed a planned finding on the calendar-day approximation (Surbhi decided it) and one on the second monitor's query count (harmless, folded into the table).
