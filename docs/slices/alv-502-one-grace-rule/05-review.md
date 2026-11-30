# ALV-502: one grace rule everywhere. Senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** Pay cannot change: I proved that by reading the code and by re-running the parity matrix myself. But the new code reads each employee's category one query at a time on the team screens, which breaks the written "no query inside a loop" rule. Three smaller gaps should be written down too.

`SHIP WITH FIXES` means the slice is ready to show for approval once the P2 below is fixed or accepted in writing. It is not permission to push.

**Read the next three lines first.**
- **I did not run the Frappe test suites.** The only stack for this worktree (`alv502t-*`) had started 14 seconds before I looked, had no site yet, and belongs to another session. Two sessions on one site break each other's runs (usage-discipline §4). Every test count in `03-implementation-notes.md` is **unverified by me**.
- **I did re-run one claimed figure.** I took `_pick_grace` out of the source and ran it against the old engine lines outside Frappe: 60 combinations, 0 differences. A version with the order swapped (rule set before shift) gave 14 differences. So the oracle test can fail, and it fails for the right reason.
- **Missing upstream documents.** There is no brief, UX, security/privacy requirements or functional spec for this slice (`01*`, `02` do not exist). The acceptance checks below come from the impact analysis §6 and Surbhi's decisions of 30 Nov. **The compliance axis cannot be reviewed against a spec.** None exists, so I list what the code shows and do not make up obligations.

**Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-502-grace`, branch `slice/alv-502-grace` at `f64774ab`. Diff `git diff origin/dev...HEAD` (merge base `a33888b9`). I read all 9 changed files, plus the code they call: `prepare`, `_employee_flags`, `judge`, `day_rules_on`, `rule_set_for`, `payroll_rules.evaluate_day`, `team_days`, `_day`, `marks_today`, `attendance_figures` and its callers.

**Incoming work:** `origin/dev` holds one commit that this branch does not: `bb9918dc` (ALV-498, by this account, `employee_field_rights.py` plus docs). It shares no file with this slice. The branch must be rebased onto it before any `--ff-only` merge. The notes say the branch was rebased on `0efd95b6`, but `git merge-base` gives `a33888b9`. This is harmless, but the notes are wrong about it.

---

## Blockers (P0 / P1)

None.

## Majors

### M1 (P2). The team screens read each employee's category one query at a time

`payroll_rules_apply.py:341`, inside `grace_for` (`:317`), called once per employee by `grace_resolver` (`:346-370`).

- **Setup:** a company with a rule set that names a `category_field` (DTC's live setting **not checked**). HR opens Attendance insights (`attendance_analytics.summary` → `_analyse`, `:323`, `:345`) for the whole organisation, or a manager opens `team_days` (`attendance_correction.py:2326`, `:2394`).
- **What happens:** for each employee with a present day, `grace_for` runs `frappe.db.get_value("Employee", employee, field)`. At DTC's 442 people that is up to 442 extra queries on one request.
- **Why it is wrong:** `nfr-budget.md` line 64 says "no query inside a loop ... the count is the SAME for twenty people as for a thousand". Here the count grows with headcount. The impact analysis §5 said "Performance: neutral ... No new query per row". The code does not match that claim. The notes (`03`) do admit "one category read per employee".
- **Size:** about 0.15 to 0.45 s added against a 1.5 s p95 budget. This is **inferred** from typical primary-key reads. I did not measure it.
- **Smallest fix (no cache needed):** `grace_resolver` already runs one `frappe.get_all("Employee", ...)` for `company`. Add the rule set's category field to that same read, or read it once per company, and pass the value into `grace_for` instead of querying again. That is about five lines. The per-request memo is enough after that. Caching across requests would be over-engineering here.
- **Proof wanted:** a query-count test like `test_people_trends_090.py:438` (count for 3 people == count for 30) on `summary` and `team_days`.

## Minors

### m1 (P3). The `team_days` and `person` wiring has no test

`test_grace_one_rule_alv502.py:231` is called "the team lists use the same rule", but it calls `late_on` directly. No test calls `team_days` or `attendance_analytics.person` and checks `late`. I grepped every test file: no hit. So putting `attendance_correction.py:2394` back to `bool(r.late_entry)` would keep every test green (**inferred** from that grep). The risk is low because the screens are display only. The fix is one assertion on `team_days(...)` output for a 09:34 arrival with grace 6.

### m2 (P3). `team_days` falls back to Frappe's flag where trends and pay use the default shift

`attendance_correction.py:2394` calls `late_on(r, shift_cache, grace_of)` without `default_shift`.
- **Setup:** an Attendance row with no `shift`, for example one made by hand or through `day_change`.
- **What happens:** `late_on` falls back to Frappe's `late_entry` (`attendance_analytics.py:278`). `_analyse` (`:345`) passes the employee's default shift and judges by grace. The engine does the same in `judge`, at `payroll_rules_apply.py:680`.
- **Result:** the team list and the insights screen can disagree on the same day. The fix is to pass `people[...]`'s default shift, or to reuse `_default_shift_of(people_ids)`.

### m3 (P3). The home banner and the month page disagree when a rule set is disabled

`day_marks.py:90-94` looks up the rule set without `enabled: 1`. `grace_resolver` uses `rule_set_for` (`payroll_rules_apply.py:84`), which requires `enabled=1`.
- **Setup:** a company whose only rule set is disabled.
- **What happens:** the banner uses the disabled rule set's grace through `day_rules_on`. The month page and trends use the no-rule-set branch (the shift's number, then the organisation default). Pay does not run.
- **Result:** the "on time until" banner can say a different number from the month sheet.

This bug was there before, and the notes list it as a follow-up. But `day_marks.py` is already in this diff, and the fix is one filter. Whether any live tenant has a disabled rule set: **not checked**.

### m4 (P3). Night shifts: the month page and trends still disagree

The month page (`_day`, `attendance_correction.py:907-910`) compares clock times. `late_on` is tied to the attendance date. A 22:00 shift with an arrival at 00:10 shows as late in trends and not late on the month page. Listed in the notes as a follow-up. Not in Surbhi's out-of-scope list, so it should get a ticket with an owner.

### m5 (P4). The `org_figures.py` change has no production reader, and the notes claim one

`attendance_figures(..., detail=True)` is the only path that computes `late`. I grepped `alvoraa_portal` and `alvoraa_goals`. The two production callers, `hr_api.py:894` and `data_review.py:1160`, both pass `detail=False`. So "HR home 'late' reads the pay engine's stored verdict" (`03`) is true of the SQL, but no screen shows the number. The change is harmless and keeps the definition consistent. Either delete it with its test assertion (subtract pass), or keep it and fix the wording in the notes. The docstring's "the leader view asks for them" is also stale: no caller asks.

<details><summary>Nits</summary>

- `grace_resolver`'s batch `prepare(rule_set, employee=None)` loads the whole Green Eligibility table, which grace does not need. That is small (363 rows at DTC) and happens once per company.
- `next_time_pay_test.js`: the "not drawn as late" check follows the fixture's `is_late: false`, so only the "set by DTC" line can catch a regression (the notes say it was break-tested).
</details>

---

## AC verification (from impact analysis §6 and Surbhi's 30 Nov decisions; no spec exists)

| Check | Result | Evidence |
|---|---|---|
| With a rule set: category, then the shift if ticked, then the rule set | **met** | Proven: `_pick_grace` `payroll_rules_apply.py:302-314`; `grace_for` `:317-343`; test `ThePrecedence.test_category_then_ticked_shift_then_rule_set` (read, not run) |
| No rule set: the shift's number ticked or not, then the org default | **met** | Proven: `payroll_rules_apply.py:328-335`; tests `test_without_a_rule_set_...`, `test_alv502_no_rule_set_shift_grace_six_box_unticked...` (read). The notes describe a break test (not repeated by me) |
| Pay must not change | **met** | Proven by reading: the old 3 lines and `_pick_grace` match for int inputs (category and rule set graces are `int()` in `prepare`, `:242`, `:272`). `prepare`'s shift table gives the same tuple through `shift_grace_of`. I re-ran the matrix: 60/60 match, and the swapped mutant gives 14 differences |
| DTC case: rule set 6, shift unticked, 4 min late = not late | **met** | Test `test_four_minutes_late_inside_the_rule_sets_grace_is_not_late` (read, not run) |
| Screen and engine agree across arrivals | **met** | `test_the_screen_and_the_pay_engine_agree_on_every_arrival` compares the stored `alvoraa_late_arrival` with the month page, 15 cases (read). Strict `>` in both places: `payroll_rules.py:809`, `attendance_correction.py:910`, `attendance_analytics.py:282` |
| Every place that decides "late" agrees, or is out of scope | **partial** | Covered: month page, trends/person, team_days, banner, engine. Out of scope by decision: late_rules, attendance_score, Desk reports, old rows. **Not agreed and not out of scope:** m2, m3, m4. No caller missed: I grepped `_shift_grace`, `_grace_source`, `_grace_minutes`, `org_late_grace`, `late_entry` and `late_days` across `alvoraa_portal` (py and js) and `alvoraa_goals`. None of the removed functions are still called |
| Team lists use the rule | **partial** | Code: yes (`:2394`). Test: none on `team_days` itself (m1) |

## NFR verification

| Budget | Measured or reasoned | Result |
|---|---|---|
| Query count fixed versus headcount (`nfr-budget.md` :64) | Reasoned from code: one Employee read per employee in `grace_for` | **fail** (M1) |
| Core HR view p95 ≤ 1.5 s | Not measured; inferred +0.15 to 0.45 s at 442 people | not checked |
| Month page (every employee) | One `prepare` per load (about 4 to 5 fixed queries) plus 1 category read | pass (fixed count, inferred) |

| Dimension | Impact analysis claimed | What the code shows |
|---|---|---|
| Performance | neutral, "no new query per row" | **degraded**: per-employee query (M1). The notes say "slightly worse". The analysis was wrong |
| Security | neutral | neutral (proven): no new endpoint, field or `ignore_permissions`; existing permission paths unchanged; `grace_resolver`'s `get_all` reads only `company` for internal use |
| Reliability | improves | improves: one decision point; falls back to Frappe's flag where a row cannot be judged. m2 and m3 are leftover gaps |
| Scalability | neutral | degraded in step with M1; otherwise bounded by existing windows |
| Maintainability | improves | improves (proven): `_shift_grace`, `_grace_source` and `_grace_minutes` deleted, so three copies of the rule are gone. The lazy import in `grace_for` avoids a circular import |
| Data integrity | improves, history may shift | as claimed: no writes; the stored verdict and live screens can differ after a grace edit until a re-judge (stated in `03`) |
| Compliance / privacy | neutral | neutral (inferred): no new personal data, no new visibility. The grace number a manager sees can hint at a person's category; that was already true for contract staff on the banner |

## Compliance verification

**Cannot be reviewed against a spec:** no `01c` or `02` exists, so there is no compliance sub-analysis. What the diff shows: no logging, no notification, no export, and no stored data added or changed (proven by reading the 5 source files).

## What to delete (subtract pass)

- `org_figures.py:165-166` change and its assertion: no production reader (m5). Optional. Keep it only if Surbhi wants the definition kept in step.
- Nothing else. `shift_grace_of` has 3 callers, `grace_resolver` is the batching the screens need, and `default_source` gives the "organisation" label. Each would break something if deleted.
- Subtract pass on this review: I dropped a draft finding that "HR home and trends disagree for no-rule-set tenants" after m5 showed no screen reads the home late figure. I also cut a draft nit about `grace_source "shift"` with 0 minutes, because the JS checks `!grace_mins` first (`next-time.js:608`).

## What was done well

- **The rule was placed inside the engine, not copied beside it.** `_employee_flags` now calls `_pick_grace`. So the screens and pay share one function instead of two that only look alike.
- **The parity test keeps the old engine lines as a literal oracle.** It does not compare the new function with itself, so it can fail. My mutant proved that.
- **`late_on` falls back to Frappe's flag only when a row cannot be judged,** and is tied to the attendance date. Night arrivals after midnight are handled correctly there.
- **Surbhi's no-rule-set decision sits in one separate branch with a dated comment,** and leaves the pay path untouched.

## Confidence

- **Proven:** pay order unchanged (code read, matrix re-run); no missed caller (grep); `org_figures` late has no production reader (grep); the per-employee query exists (code read).
- **Inferred:** the size of the M1 cost; m1 (from a grep of test files).
- **Not checked:** every Frappe test count in `03` (I needed my own stack and site); DTC's live `category_field`, Shift Type ticks and whether any tenant has a disabled rule set (needs a read on production); lint (ruff is not installed; `py_compile` passed on the 6 changed Python files).
