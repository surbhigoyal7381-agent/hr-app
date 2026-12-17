# Slice 177 follow-ups: ALV-699 and ALV-702 (impact analysis and strategy)

Worktree `/Users/mac/hr-app/.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, built on `193f1c26f` (= origin/dev when I started). Written 17 Dec 2026. **No code changed. Waiting for approval.**

Labels: **proven** = I read it in the source this session. **inferred** = follows from what I read. **not checked** = I did not look.

Both items must be done before any tenant sets the rule to anything but "unchanged". Today every tenant is "unchanged" (from the brief; not re-checked on the servers).

## Parallel-work check

Files I would change: `alvoraa_portal/alvoraa_portal/attendance_levels.py`, `alvoraa_portal/alvoraa_portal/tests/test_levels_177_fixes.py`, and the two docs (`07-devops-inputs.md`, `02-functional-spec.md`). No `hooks.py`, no DocType JSON, no `patches.txt`. Work board `.claude/work-in-progress.md` and other sessions' diffs on these files: **not checked in this pass**. I will fetch and read them before editing.

---

## 1. ALV-699: HR cannot submit a form that was opened before the manager cleared

### What happens (proven from the code)

- The manager's step is written only by `write_step` (`attendance_levels.py`), with `db_set(..., update_modified=False)`. It skips `validate`, and it keeps `modified` on purpose, so a clear does not void itself. So Frappe's own "someone else saved this" check does not fire.
- `guard_fields` runs in `validate` (`hooks.py`, Attendance Request, first of the slice-177 hooks). It compares each of the eight fields with `doc.get_doc_before_save()`, the stored row.
- Since 15 Dec (`a20b0a248`): an empty value in the form is put back to the stored one. A non-empty value that differs is refused as a hand edit.
- So an HR form that holds an old non-empty value (for example "Not acted", or the manager's proof-check time from before a re-check) meets a newer stored value and is refused with "cannot be changed by hand".

### What I could not tell apart (inferred)

A stale form and a real hand edit look the same to the server: both send a non-empty value that is not the stored one. The server cannot know what the form held when it was opened. This is why "reload and compare" does not work by itself.

### Callers (proven, by grep)

- `guard_fields`: 1 caller, the `validate` hook in `hooks.py` line 300. No Python caller.
- `FIELDS` / `level_fields`: used by `punch_fix.py`, `inbox_api.py`, `register_notice.py`, `attendance_correction.py` for reading only. I change none of them.
- Tests that touch the guard: `test_levels_177.py::test_nobody_edits_the_fields_by_hand` (line 235) and `test_levels_177_fixes.py::DevCiFailure15Dec` (3 tests). AC-19 in the spec requires "refused, nothing saved, one security-log line".

### Options

| | A. Put back the stored value, never refuse | B. Keep the refusal, change the words and tell HR to reload | C. Reload fields from the database in `before_submit` only |
|---|---|---|---|
| Fixes HR's case | Yes. HR submits without a reload | No. HR still has to reload and lose the edit | No. `validate` runs first and refuses before `before_submit` |
| Hand edit hole | None. The stored value always wins, so a hand edit changes nothing | None | None, but pointless |
| AC-19 (refused, one log line) | Changes: becomes "ignored, stored value kept, one log line" | Unchanged | Unchanged |
| Code | Small: replace the refuse with a restore plus one `log_refusal` | Words only | Small, but does not work |

**Recommendation: A, with one security-log line kept.** In `guard_fields`, when a field differs, set it back to the stored value (for empty and non-empty alike). If the incoming value was non-empty, write one `log_refusal("SEC-2", ...)` line so an attempt is still on record. Do not throw.

### Security reasoning (inferred, and I will prove it with tests)

- The goal of SEC-2 is that nobody can change these eight fields except the server. Putting the stored value back reaches the same goal: after the save, the stored value is the old one, whatever was sent.
- Frappe already works this way for permlevel fields (it resets silently; memory note "read_only protects nothing on save"). So this is the framework's own pattern, not a new one.
- It also fixes a quieter fault. `before_submit` (`attendance_levels.py`) reads `doc.get(STEP)` and `clear_is_valid(doc)` from memory. With a stale form those would read old values. With the restore in `validate` (which runs first), `before_submit` sees the real stored row. So HR's turn is judged on fact, not on a stale screen.
- What is lost: the loud "refused" for a tamper attempt, and the log line may also fire for a plain stale form (rare: it needs a manager step while HR holds the form open). That is a small false alarm, not a leak.
- Fail-closed check: an unknown field value never gets stored, because nothing from the form is stored.

### Needs Surbhi's decision

AC-19 and SEC-2 say "refused". Option A changes that to "ignored and logged". If she wants "refused" kept, pick B (words only; HR reloads). I recommend A because HR at month end should not lose an edit to a screen refresh.

### Tests

1. **New, fails on current code (to be break-tested):** HR loads the request. The manager's step is then written with `write_step` twice (first "Not acted", then "Cleared"; this stands in for the real path, which I have not reproduced end to end). HR's in-memory copy holds "Not acted". HR saves and then submits. Today: refused. After the fix: saved, and the stored step is "Cleared".
2. Existing test `test_ci_a_blanking_a_field_by_hand...` currently expects a refusal for a different non-empty value. It must change to: the stored value stays, and one log line exists.
3. Keep: a REST `PUT` by the employee, the manager and HR changing each of the eight fields leaves the stored values unchanged and writes a log line (assert the line is in the file, ALV-391).
4. HR submits the stale form, and `before_submit` sees "Cleared": the "you cleared this as the manager" rule and the proof rule still apply on the real values.
5. A decline already stored stays final after a stale submit ("A manager declined this").

### Risks

- Silent restore could hide a tamper that used to shout. Mitigation: the log line, and the stored value cannot change.
- If a future writer forgets `db_set` and uses `doc.save`, its change would be undone silently. Today `write_step` is the only writer (proven by reading the file). Mitigation: a test that fails if a manager step does not survive a save.

---

## 2. ALV-702: two monitoring counts (AC-91, OPS-22)

### What the spec asks (proven)

AC-91: "the two monitoring counts (waiting past N days and the oldest age; HR decisions in the last 14 days with no manager step) ... one documented query each, run once on seeded data in the test, and neither lists managers". OPS-22: no new job, no dashboard, counts only, never a list of slow managers. The PM review (05p) found no code (grep for `monitor`, `OPS-22`, `AC-91`: no hits, which I did not repeat).

**A difference to settle.** The brief for this task words the second count as "held days still open at month end because the manager step was not done". AC-91 words it as "HR decisions in the last 14 days with no manager step". These are different numbers. I build AC-91 as written. See the decision below.

### Cost ladder

| Rung | Verdict |
|---|---|
| Already there | No. No count exists (PM review) |
| Configuration | No |
| Documented query in `07` only | Meets "documented", but AC-91 says it is run in a test. A query only in a doc can drift from the test |
| **Two small read-only functions in `attendance_levels.py`, run with `bench execute`** | **Recommended.** The test runs the same code the operator runs |
| Query / Script Report | Rejected: a Report record, role setup and registration, and a new screen nobody asked for |
| Whitelisted method | Rejected: it makes a new endpoint to guard, for numbers no screen needs (OPS-22 says no dashboard) |

### Proposed shape

Two functions, each one `frappe.get_all` / one aggregate query, read-only, no `@frappe.whitelist`, no manager name or document name in the output:

1. `monitor_waiting()` returns `{"waiting_past_wait": n, "oldest_days": d}`. Counts requests that are drafts, stamped for a manager, not declined or withdrawn, with no manager step yet, raised more than the HR wait ago. Uses the stored fields `docstatus`, `alvoraa_review_status`, `alvoraa_approval_rule`, `alvoraa_mgr_step`, `creation` (all read in the source). Age is in **calendar days**, an approximation of the working days that `may_act_from` uses. A working-day count per request would be a query per employee. The approximation can flag a request a day or two early over a weekend. State this in the docstring and in `07`.
2. `monitor_hr_without_manager_step()` returns counts by step (`Skipped`, `Not acted`, `No manager`) for submitted requests whose decision was in the last 14 days. These are the stored words `stamp_outcome` writes. Grouped by step, not by person.

Run: `bench --site <tenant> execute alvoraa_portal.attendance_levels.monitor_waiting`. This is Frappe's `bench execute`; I have not checked the version here. I will use `env/bin/python` if the console route is needed (memory: console piping trap). One run per tenant site, so there is no cross-tenant read.

Then: `07-devops-inputs.md` §5 gets the two commands and the alert line (oldest waiting more than the wait plus 2 working days). `02-functional-spec.md` AC-91 gets the real function names.

### Callers

New functions, so no caller to change. I grepped for existing monitor code (PM review, not repeated): none.

### Persona reach

- **CXO / HR Manager:** nobody sees a new screen. The operator (Surbhi or DevOps) runs the commands by hand. No row is visible to HR through this.
- **Manager:** no manager name, id or count per manager appears (OPS-8d, OPS-22).
- **Employee:** nothing changes.

### Tests

1. Seed: 3 waiting requests of different ages, 1 cleared, 1 declined, 1 withdrawn, 1 unstamped (rule "unchanged"), 1 request in another company. Assert the count and the oldest age.
2. Seed submitted requests with each of the three stored words, one older than 14 days. Assert the counts by word.
3. Assert the returned dict contains no key with a name, user or document name (AC-91: neither lists managers). To be break-tested by adding a manager field and seeing the test fail.
4. Run both under a tenant with the rule "unchanged": both return zero. This proves the counts are safe to run today.

### Risks

- Calendar days, not working days: slightly early flags. Documented, accepted for a monitor.
- The count of "no manager step" excludes decisions made before the rule was switched on (stamp empty). Correct, because those had no manager step to miss.

---

## 3. Seven non-functional dimensions

| Dimension | ALV-699 (restore in `validate`) | ALV-702 (two read-only functions) |
|---|---|---|
| Performance | neutral: no extra query (the stored row is already loaded) | neutral: 2 queries, run by hand, no index needed at DTC volumes (inferred; not measured) |
| Security | **degrades slightly:** the loud refusal becomes a silent restore plus a log line. The write hole stays closed. Needs her word | neutral: no endpoint, no ignore_permissions, no names out |
| Reliability | **improves:** HR's submit no longer fails on a stale form; `before_submit` reads true values | neutral |
| Scalability | neutral | neutral: aggregate queries, bounded |
| Maintainability | improves: guard is shorter (one rule: stored value wins) | neutral: two small functions with tests |
| Data integrity | improves: judged on stored fact; the eight fields still only change through `write_step` | neutral: read-only |
| Compliance / privacy | neutral: SEC-2 log line kept | improves: gives the founder the measure she asked for; counts only, no personal data |

## 4. What I need from Surbhi

1. **ALV-699:** accept option A (restore the stored value and log, instead of refusing; AC-19 wording changes), or keep "refused" and take option B (HR reloads).
2. **ALV-702:** confirm count 2 is AC-91's "HR decisions in the last 14 days with no manager step", or the "held days still open at month end" version. The second needs a held-day filter (`alvoraa_for_held_day`, set in `punch_fix.py`) and a month-end cut; I would add it as a split of count 1, not a third query.
3. Calendar days are acceptable for the monitor.

## 5. Not checked

Frappe core source (`get_doc_before_save`, `bench execute`): not in this worktree, so I rely on the existing passing tests for how the stored row is loaded. Real-bench reproduction of ALV-699: not done. Work board and other sessions' changes: not yet read. Live tenant rule values: not read.
