---
slice: 181-deduction-limit (ALV-704)
artifact: 05-review
author: hrms-technofunctional-reviewer
date: 2026-12-16
tier: 1 (pay)
verdict: SHIP WITH FIXES
---
# 181 Deduction limit: senior architect review

**Verdict: SHIP WITH FIXES.** The code is correct, small and safe, and nothing in it can stop a slip, a submit or a payroll run. Two small fixes and two checks before dev are listed below. None is a blocker. **SHIP here means "ready to present for the dev decision". It is not permission to push.**

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `b033e0575`, merge base `123183205` = `origin/dev` (fetched today; `git log HEAD..origin/dev` is empty). Bench `a176-bench` (mounts this worktree's `alvoraa_portal`, `alvoraa_goals`, `hrms`), site `test_site`, Frappe 16.35.0. Diff: `git diff origin/dev...HEAD`, 18 files. I read every changed code file in full, the slice docs, the prototype, and the five screenshots.

**What I ran myself (proven):**
- 4 of the 74 slice tests, on HEAD: `Ran 4 tests in 83.233s OK`. This re-ran the claimed query figure: **1 query for 40 slips, 1 for 500, 0.031 s** (the report said 1, 1, 0.022 s). The SEC-1 stranger test, the AC-10 blank-survives-a-save test and the AC-37 HTTP role test also passed.
- `scripts/check_app_integrity.py`: `1248 checks, OK`. `node --check` on the three JS files: all OK.
- An AST comparison of `hooks.py` against `origin/dev` (results under "hooks.py" below).
- Read-only queries on `test_site` for the neighbour-test leftovers and the Custom Field rows.

**Not run by me:** the other 70 slice tests (the report says 74 pass; **unverified by me**), the neighbour modules, the full suite, the migrate rehearsal, the payslip PDF. The slice code at HEAD is the same as the code the test engineer tested (`git diff 109f60733 b033e0575 -- alvoraa_portal` shows only test files changed). Proven.

**Incoming work:** the rebase brought in two slice-180 commits (`70b1dde9a`, `123183205`) by the same account, touching only `test_grooming_card_180.py` and a slice-180 notes file. No overlap with this slice. No merge commits. Proven.

---

## 1. Blockers

None.

## 2. Majors

None.

## 3. Minors

### M1 · P3 · The Company toast now says something false
`public/js/company_recovery_limit.js:37`: "Saved. Slips are checked against the new limit the next time each is saved."
- **State:** C3 moved the check from slip save to slip *load* (`recovery_limit.slip_onload`). The Payroll Entry line is also worked out on load.
- **What happens:** HR changes the limit to 60. They open a slip without saving it. The banner already uses 60. The test `test_nothing_is_stored...` proves it ("AC-31: the next load follows the new limit").
- **Why it is wrong:** the toast tells HR they must re-save slips. They do not. An HR person may re-save 40 slips for nothing, or think an old banner is still in force. The words were written for the validate-hook design, which was removed at the strategy gate. The test report's own manual case H3 says "Reload the slip", not "save".
- **Smallest fix:** change the words to e.g. "Saved. Each slip shows the new limit the next time it is opened." Update the one Node test (`test_ac4`, line 870). **The words are in the agreed design (01b line 25), so Surbhi says yes to the new wording.**
- Proven (code read and test read). Ranked rung 3 (correctness for the persona).

### M2 · P3 · The Payroll Entry line checks a weaker lock than the slip banner
`recovery_limit.py:90`: `frappe.has_permission("Salary Slip", "read")`.
- **State:** the stock Employee role has Salary Slip read (`salary_slip.json`: HR User, HR Manager, Employee; proven). With no document, `has_permission` is a role-level check, so it is true for every Employee. The slip banner uses a different test: `HR_ROLES & set(frappe.get_roles())` (line 73).
- **What happens today:** nothing bad. Only HR Manager can read Payroll Entry in stock (`payroll_entry.json`: HR Manager only; proven), so `getdoc` refuses everyone else before the hook runs. The test engineer showed this over HTTP (403, no names).
- **When it would go wrong (inferred):** a tenant adds a Custom DocPerm giving Payroll Entry read to a non-HR role. That person would see which employees are over the recovery limit. That is pay-adjacent data. DTC has hand-made permission rows (memory). **Not checked:** whether any tenant gives Payroll Entry read to a non-HR role.
- **Also noted (accepted in 03):** the query reads the entry's slips without Salary Slip User Permissions. An HR Manager limited to some employees sees the names of others who are over the limit. The names are already on the entry's Employees tab, but the "over the limit" fact is new.
- **Smallest fix:** use the same role test as the slip, `HR_ROLES & set(frappe.get_roles())`. One line. Then one rule decides who sees recovery data on both screens. Owner: `hrms-fullstack-engineer`. The test engineer's in-process check of this (which they removed) can come back as a test.

### M3 · P3 · Two release checks are still owed before dev (not code defects)
- **AC-64 / OPS-28 migrate rehearsal on a copy of dev data:** not run. On `test_site` I read the Custom Field rows back myself. The new field is there after `alvoraa_adv_cap_pct`. `alvoraa_adv_per_month` is re-anchored on it. The Advance limit help sentence reached the existing row, because `create_custom_fields` runs with `update=True` (frappe `custom_field.py:322`). Proven on `test_site` only. DevOps ranks this P1 as a release step (07 §9). It belongs in the release plan, not in a code fix.
- **AC-58 / AC-59 payslip PDF and portal payload:** not tested. Inferred safe. The banner is form JS (print does not run it), `slip_onload` adds nothing for non-HR users (tested), and the diff does not touch `hr_api`. A 5-minute look on dev, as the report says, closes it.

### M4 · P4 · Wording and docs (one line each)
- `recovery_limit.py:2` says "nothing here ever stops a save". But `guard_company_settings`, in the same file, refuses Company saves on purpose. Write "nothing here stops a Salary Slip save, a submit or a payroll run". This is a scope-word finding.
- `guard_company_settings` docstring says "on every door". It covers doors that run `validate` (Desk, REST, `set_value`, import). It does not cover server code calling `frappe.db.set_value`. Write the smaller true sentence.
- Spec §7 says "System Manager: Yes" for the banner and the line. In stock that is untrue: a System Manager without an HR role gets 403 on Salary Slip and Payroll Entry (test engineer finding 1; I confirmed the stock DocPerms). The code is fine. Keeping `System Manager` in `HR_ROLES` costs nothing and still works where a site gives that role read. Correct the spec row. **Not checked:** whether the CXO logins on DTC and Grace hold HR Manager. If they do not, the CXO sees nothing new, which the brief already accepted.
- `.claude/context/ux-learnings.md` gets **two** entries for the same run. One is a bullet wedged between the "Feedback log" heading and its table, saying "no user feedback yet". The other, at the end of the file, says "accepted at v1 with no changes". Delete the first.

<details><summary>Nits</summary>

- `entry_onload` tests `doc.is_new()`. `onload` only runs from `getdoc` and `savedocs` (frappe `desk/form/load.py:46`, `desk/form/save.py:46`), so a new doc never gets there. Harmless; can go.
- A slip with only Loss Recovery shows "Loan EMI ₹0 · Advance Recovery ₹0 · Loss Recovery ₹24,000". The zero parts were never drawn in the prototype. Readable as it is. Surbhi's call whether to hide zeros.
- Screenshot 2 shows "undefined" as the Payroll Entry status chip. Inferred to come from the test fixture, which writes the entry straight to the table with no `status`. The slice's Payroll Entry JS sets no indicator (proven by reading the diff).
</details>

---

## 4. The items the brief asked me to judge

### Test engineer's findings
| Finding | My judgement |
|---|---|
| System Manager without an HR role gets 403 | **Agreed. It is stock behaviour, not a defect in this slice.** Proven by reading `salary_slip.json` and `payroll_entry.json`. Fix the spec row (M4). P4 |
| `entry_onload`'s second lock is weaker than its comment says | **Agreed, and a little more than P4.** Ranked P3 (M2): it is the one place where the two screens use different rules for who sees recovery data, and the fix is one line |
| 174_qa and 659_qa failures are leftover site data | **Strengthened, but still not fully proven.** On `test_site` the records exist: Holiday List `T174 no holidays` (created 2026-12-16 01:14) and Fiscal Year `TEST-2026-2027` (created 2026-12-15 17:58). Proven by query. Neither this slice's code nor its tests create a Holiday List or a Fiscal Year (grep of `recovery_limit.py`, the test file and `fixtures_095.py`; proven). So this slice did not cause them. **Not proven:** that both modules pass on a clean site. CI builds one. P4 |

### hooks.py: one dict each, nothing dropped (proven by an AST comparison with `origin/dev`)
- `doctype_js`: still **one** assignment. 6 keys became 8. No duplicate keys. Added only `Salary Slip` and `Company`. Nothing changed or dropped.
- `doc_events`: still **one** assignment. 51 top keys became 52. No duplicate keys at either level. Added: `Salary Slip.onload` and a new `Payroll Entry` key with `onload`. Extended: `Company.validate` gets one entry on the end. **No existing entry changed or dropped.**
- Frappe runs each doctype's script inside its own `new Function(...)` (frappe `form/script_manager.js:191`). So the two files that each define a top-level `recovery_limit_line` (Company and Payroll Entry) cannot clash. I checked this because it looked like a bug. It is not one.

### COMPONENTS untouched
**Proven.** The only hunk in `advance_loans.py` is in `FIELDS["Company"]`. `advance_opening.py` is not in the diff. The new tuple `NAMES` in `recovery_limit.py` reuses the existing constants: `"Loan EMI"`, `"Advance Recovery"` (`advance_loans.py:47-48`) and `"Loss Recovery"` (`advance_opening.py:56`).

### Built screens against the prototype
The brief says the engineer listed 4 differences. **03 actually lists 5.** I judged all five, plus what I saw:

| # | Difference | Judgement |
|---|---|---|
| 1 | No Activity note on the slip | **Accept.** Approved at the strategy gate (C2). Gate 1 proved an employee can read slip Comments |
| 2 | "Limit off" line drawn in Frappe's `white`, not grey | **Accept.** `white` is in Frappe's own colour list (`layout.js` 130-133; proven) and is the nearest to grey. **Not seen in a browser** (test report §7); Node only |
| 3 | No "Submitted. The slip was not stopped" toast | **Accept.** The spec marked it as an illustration of Desk, not adopted. Inferred covered by "go with your recommendations". PM may confirm in the final review |
| 4 | Company toast only when the value changed | **Accept the timing** (Q9 default, approved). **The words are now wrong** (M1) |
| 5 | "Over limit" is bold text, not a separate chip | **Accept.** The prototype's own caption says "the banner is Frappe's own orange headline alert" |
| seen | Banner wording, parts line, "You can still submit", chip "Draft · Over limit", submitted slip without the submit line, Payroll Entry "3 of 8 ... over" with name links, hostile name shown as text | **Match** (screenshots 1, 2, 5) |
| seen | Section label is "Advances and loans" (existing), prototype says "Loans and advances" | Existing label, not this slice's. Nit |

---

## 5. AC verification

| AC | Result | Evidence |
|---|---|---|
| AC-1, 2 | met | Field list read; Custom Field rows read on `test_site`; screenshot 3 |
| AC-3 | met | `company_recovery_limit.js` read; Node test |
| AC-4 | **partial** | Timing met. Wording false after C3 (M1) |
| AC-5, 6, 7 | met | Guard read; same rule as `held_day._may_change_settings` and `goal_checkins`; I re-ran the stranger test |
| AC-8 | met | Regex plus `<= 100`, nothing clamped (code read). Report's tests |
| AC-9 | met (report) | Not re-run by me |
| AC-10 | met | Data field; I re-ran the test |
| AC-11 to 22, 28 | met | `result()` read: `flt(total,2) > flt(gross*limit/100,2)`, ceiling when over, floor when within; tests per report |
| AC-23, 24 | met (on load, per C3) | Both onload bodies wrapped; `_log_failure` has its own try and logs the name only |
| AC-25 | replaced by C3 | No validate hook (AST proven) |
| AC-26 | met | No `msgprint`/`throw`/`publish_realtime`/`show_alert` in the check functions (read). The `throw` in the guard is the Company refusal, not the check |
| AC-27, 36 | met by reading | Nothing in the diff touches submit; not automated |
| AC-29, 32 to 35 | met | JS read; screenshots 1, 5 |
| AC-30 | partial (test) | `onload` re-runs after save (`desk/form/save.py:46`, proven), so the banner follows the saved rows. A real edit-and-save was not exercised |
| AC-31, 71 | met in intent | Nothing is stored. Since C3, opening a slip *does* show the new limit; AC-71's "nothing re-checks it" no longer reads literally |
| AC-37, 62 | met | Server-side role test; I re-ran the HTTP test |
| AC-38 | met | AST comparison above |
| AC-39 to 44 | not built (C2) | Gate 1 in 00 §1 |
| AC-45, 46 | met for slip loads | Report's test. No Comment code exists |
| AC-47 to 57 | met | Query read: one grouped join, scope kept in the database, `docstatus < 2`; I re-ran the query-count test |
| C5 escaping | met | `escape_html` on names, `encodeURIComponent` on the slip id; screenshot 2 |
| AC-58, 59 | **not tested** | M3; inferred safe |
| AC-60, 61 | met | Pins tests; no whitelist, allow_guest or `ignore_permissions` in the module (read) |
| AC-64, 66 | **not run on a dev copy** | M3 |
| AC-65 | met | No `patches.txt` line in the diff |
| AC-67, 70 | met | Tests per report |
| AC-69 | not tested | Inferred: the check reads only the slip's rows |

## 6. NFR verification

| Budget | Result | Pass? |
|---|---|---|
| Queries: same for 20 as for 1,000 | 1 query at 40 and at 500 slips; **re-measured by me** | pass |
| Scope stays in the database | Join on `payroll_entry` (indexed per 00) inside SQL; no id list | pass |
| Core HR view ≤ 1.5 s | Server part 0.031 s at 500 slips; slip load adds at most 1 cached read. Browser draw not timed | pass (server), browser not checked |
| Nothing > 2 s in a request; nothing per slip in a bulk run | No validate hook; nothing runs in a payroll run | pass |
| Colour is not the only signal | "Over limit" in words, `role="status"` | pass |

**Seven dimensions: the impact analysis's claim against the code**

| Dimension | 00 said | Code shows | Agree? |
|---|---|---|---|
| Performance | Neutral | Nothing per slip in a run; 1 grouped query per entry load | yes |
| Security | Improves slightly | New guard is right. Entry lock weaker than the slip's (M2) | yes, with M2 |
| Reliability | Improves vs spec | Both onload bodies wrapped; a broken check cannot stop a form opening or a save | yes |
| Scalability | Neutral | Bounded query | yes |
| Maintainability | Neutral | One rule function, no JS copy; small additive edits to two hot files | yes |
| Data integrity | Neutral | Nothing stored; guard never rewrites; Data field keeps blank (proven by the re-run test) | yes |
| Compliance / privacy | Neutral | No Comment written; Error Log holds the name only; no new viewer of pay | yes |

**No dimension marked neutral got worse in the code.**

## 7. Compliance verification

| Obligation | Mechanism in the diff | Test | Status |
|---|---|---|---|
| Help the employer notice deductions above 50% (Code on Wages s.18(3), as recorded) without claiming compliance | Banner and entry line; no "compliant" or "lawful" in any string | AC-60 pin | discharged (warn-only; counsel questions stay open, spec §14) |
| Access control on pay figures (DPDP s.8(5)) | Server-side HR role test on the slip; Payroll Entry read is stock HR Manager | AC-37/62 over HTTP, AC-55 | **partial**: slip side discharged; entry side depends on stock Payroll Entry perms (M2) |
| No pay data in logs (PRIV-3) | `_log_failure(name)` | NeverRaises tests check for figures, name and company | discharged |
| No employee-readable note (PRIV-2) | No Comment code at all (C2) | AC-45 | discharged |
| No notification (PRIV-4) | None in the module | AC-46 count test | discharged |
| Limit changes are on record (SEC-3) | Company `track_changes` (proven per 00); screenshot 4 Activity rows | AC-9 | discharged |
| Retention | Nothing new stored | n/a | discharged |

## 8. What to delete (subtract pass on the slice)

- The first, wrongly formatted `ux-learnings.md` entry (M4).
- `doc.is_new()` in `entry_onload` (nit). Nothing breaks without it.
- After M2, `frappe.has_permission(...)` goes, replaced by the role test the slip already uses.
- Nothing else. There is no new DocType, setting page, flag, cache, job, patch or dependency. The cheaper rungs were rejected for a stated reason: nothing in hrms or ERPNext caps deductions. The Data-not-Float choice is backed by a measured fact (`NOT NULL DEFAULT 0`), not taste.

**Subtract pass on this review:** I removed a suspected JS global clash between the two `recovery_limit_line` functions after reading `script_manager.js` (each script runs in its own function scope), a MariaDB GROUP BY worry (the query ran under the test), and a "description will not reach existing tenants" worry (`update=True`, proven on the row).

## 9. What was done well

- **Running the two gates before writing code.** Gate 2 found that a Float breaks at migrate itself, not only on save, which the spec had missed. Gate 1 removed a whole story with real evidence.
- **C3: moving the check from save to form load.** It removes the only way this slice could slow or break a payroll run. It also deletes the note, its state-change logic and three OPS items.
- **The one-rule function**, with the round-up-when-over display. No copy in JavaScript, so the two screens cannot disagree.
- **Never calling `clear_headline`**, so the stock "failed" message on the Payroll Entry survives.
- **Break tests with named reasons**, including the query-count break that proves the flat-query test can fail.

## 10. Confidence and open questions

- **Proven:** hooks integrity, COMPONENTS untouched, the slice code equals the tested code, 4 tests re-run, the query figure, the Custom Field rows on `test_site`, the leftover records, the stock permissions, Frappe's script scoping and headline colours.
- **Inferred:** the neighbour failures are not this slice's (not proven on a clean site); the PDF is safe; the "undefined" chip comes from the fixture.
- **Not checked:** the other 70 tests, the neighbour modules, the full suite, the migrate rehearsal, the PDF, the "limit off" and "and N more" lines in a browser, any tenant's Payroll Entry Custom DocPerm, the CXO roles on DTC and Grace.

**Must know before dev:** none holds the verdict.
**Should know:** (1) Surbhi's wording for the toast (M1). (2) OPS-31: who reads the Error Log after the first Grace run. The default is the shipping engineer; it is still open in 07 §9.


---

# Re-review after fix round 1 (16 Dec 2026)

**Verdict: SHIP WITH FIXES.** Both security findings are fixed in the code, and I saw each new test fail on the old code for the right reason. Nothing left blocks the release. What remains is one decision for Surbhi (the toast words), one P3 she should accept or have fixed (the Payroll Entry line now sends a list of slip names back to the database), and doc updates. **SHIP here means "ready to present for the dev decision". It is not permission to push.**

**Correction first:** in round 1 I marked PRIV-3 ("the Error Log holds the slip name only") as discharged. That was wrong. I did not follow `frappe.log_error` into the code that copies the whole request form into the row. The security engineer's B1 was right. Details in R8.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `c209f28fe`. Fix diff `git diff b033e0575..HEAD`: 3 commits, all by the same account. Code changed in 2 files (`recovery_limit.py`, `company_recovery_limit.js`); tests in 2 files; docs in 5, plus `ux-learnings.md`. `hooks.py` is not touched. `origin/dev` fetched today: nothing new on it since the merge base. Bench `a176-bench`, site `test_site`, Frappe 16.35.0. The bench mounts this worktree (the test file's md5 is the same inside and outside the container; proven).

**What I ran myself (proven):**
- I ran the three new tests against the **old** code, by swapping the old functions in at run time (a script fed to the container on stdin; no source file edited, no `docker cp`):
  - B1 test on the old `_log_failure`: **failed**. The row's `metadata` held the fake Desk Save form: slip name, "Zorba Quillfeather", gross 40000, `bank_account_no` 999911112222. That is the right reason.
  - Both M1 tests on the old `entry_onload`: **failed** (twice, in two runs). Scope test: names were `['Meena Outofreach', 'Ramesh Inreach']`, expected only Ramesh. Role test: an Employee got `{'total': 1, 'over': 1, 'names': [...]}`.
  - Both M1 tests on the new code: **passed**.
- After the other session's run ended (11:10 UTC), on the new code: the B1 test **passed**; both M1 tests **passed**; the pin test `sec4_ac61` **passed**; the toast Node test `ac4` **passed**; `test_portal_security_010` `TestSec16IgnorePermissionsCeiling` **passed**.
- The query-count test `ac53`: **failed once, then passed twice.** First run: `2 != 48` (40 slips 2 queries, 500 slips 48). Then two traced runs: **2 and 2 queries, 0.041 s and 0.070 s at 500 slips**. The trace shows the two statements (one `Salary Slip` select, one grouped `Salary Detail` sum). The 48 is inferred to be a cache cleared between the test's warm-up call and its measured call: a cold call made 57 and 164 queries of user and DocType loading in my traces. I did not capture the 48 themselves. See N6.
- `scripts/check_app_integrity.py`: `1248 checks, OK`. `node --check company_recovery_limit.js`: OK.

**Not run by me:** the full slice module (the notes say 77 OK; **unverified by me**), `test_advance_rules_095` (notes say 34 OK; unverified), the print/PDF check (I read the claim and the code path; I did not re-run it), the migrate rehearsal on a dev copy.

**A problem with the test stack, not with the slice (proven).** While I ran, another session was running `bench run-tests` on the same module on the same site (`a176-bench`, process started about 10:58 UTC). My runs hit a database deadlock and a "document modified" error from that overlap. **Any result from that other run between about 10:58 and 11:15 UTC may be broken by my runs, and mine by theirs.** Also, the stack's default job queue holds 550 old jobs (348 `create_contact`, 198 `delete_dynamic_links`, from 15 Dec onward). No worker runs them. At 550, Frappe refuses new jobs, so any test that saves a User now errors in `setUp` with "Too many queued background jobs". I worked round it in my own process only. **A plain `bench run-tests` of this module on a176 will now fail in setUp until that queue is emptied.** I did not empty it.

## R1. My round-1 findings

| # | Finding | Now | Evidence |
|---|---|---|---|
| M1 (P3) | Toast said slips are checked "the next time each is saved" | **Fixed in code; words need Surbhi's yes** | `company_recovery_limit.js:37` and the Node test changed together. See R3 for whether the new words are true |
| M2 (P3) | Payroll Entry line used `has_permission` (every Employee passes) | **Fixed** | Line 96 now uses the same `HR_ROLES` test as the slip (line 79). The role test fails on the old code (above) |
| M3 (P3) | Migrate rehearsal and PDF check owed | **PDF: claimed done, not re-run by me. Migrate rehearsal: still owed** | 03 fix-round table. Inferred safe: the print path never runs form JS or `onload` for the employee |
| M4 (P4) | Four wording items | **All four fixed** | Docstring line 2; guard docstring names the doors and the one it misses; spec §7 System Manager row corrected; the wedged `ux-learnings.md` bullet deleted (the line-462 entry stays) |
| Nit | `doc.is_new()` in `entry_onload` | Removed | Line 96 |

## R2. Security B1, M1 and PRIV-3: my independent read

**B1 (pay and bank data in the Error Log): fixed. Proven.**
- `_log_failure` (lines 62-73) now builds the Error Log row itself with two fields only: `method` = the fixed title, `error` = the slip or entry name. `frappe.log_error` is no longer called, so `get_error_metadata` (which copies `frappe.form_dict`) and `capture_exception` (Sentry) never run on this path. I read both in Frappe 16.35.0 (`frappe/utils/error.py` 81-101, 154-159).
- The Error Log controller adds nothing on insert. Its `validate` only turns the two fields into text (`error_log.py` 30-36; read).
- **Does the row still survive?** I checked this because the old call and the new one differ. Opening a form is a GET request, and Frappe rolls back every GET at the end (`app.py` 465-468). But `tabError Log` is a MyISAM table (`error_log.json` line 7, and `information_schema` on a176-db says MyISAM). MyISAM ignores rollback. So the row is kept on both the open door and the save door, as before. Proven.
- The test can fail: I saw it fail on the old code for the right reason (above).
- **What the row still holds:** the slip name. That contains the employee ID (security note m4, accepted). The row no longer says *why* the check failed, so whoever reads it (OPS-31) sees "failed" and a slip name, nothing more. That was already true in round 1 (`message=name`). Acceptable simplification.
- The new `ignore_permissions` is safe: the only value from outside is the document's own name, and Error Log is System Manager-only to read. The CEILINGS row (1) and the pin test (exactly one use, inside `_log_failure`) hold it there.
- Still not checked, as security said: whether `FRAPPE_SENTRY_DSN` is set on any server. After this fix, it no longer matters for this path.

**M1 (Payroll Entry line ignored the HR Manager's row scope): fixed. Proven.**
- The slips are now read with `frappe.get_list` (lines 103-108). That applies the reader's User Permissions (Branch, Employee, Company). The deduction sums are then read only for those slips (lines 111-123). An HR Manager limited to one employee now sees one name and a count of 1, and the people outside their reach are not counted. The scope test proves it and fails on the old code.
- One small thing changed with it (inferred, P4): `get_list` silently drops a field the reader may not read at its permission level. `gross_pay` is level 0 in stock (`salary_slip.json`; read). If a tenant ever raised it, the line would quietly report "0 over" instead of failing. No tenant is known to do this for Salary Slip (DTC's hand-made rows are on Employee). **Not checked** on any tenant.

**PRIV-3 ("a failure leaves an Error Log row naming the slip only"): discharged.** Mechanism: `_log_failure` writes two fields only. Test: the B1 test simulates a Desk Save and checks `metadata` is empty and no figure, name or bank number is in the row; it fails on the old code. The older NeverRaises tests still cover "never raises".

## R3. The new toast words

"Saved. The new limit shows the next time HR opens a slip or a payroll run."

**Mostly true. Proven by reading the code.**
- The slip banner and the Payroll Entry line are worked out each time the form is fetched from the server (`onload`). The limit is read with `get_cached_value`, and a Company save clears that cache (`document.py` 1479-1480). So a fresh open uses the new limit.
- **The one gap (P4).** If HR had that slip or payroll run open in the same browser tab in the last 2 minutes, Frappe shows its own copy and does not ask the server again (`model.js` `with_doc`, and `form.js` `refresh_if_stale_for = 120`). For those 2 minutes the old judgement stays on screen. A reload fixes it. Manual case H3 already says "Reload the slip". I would not change the words for this; a 2-minute window is not worth a longer sentence.
- "HR" is fair: only an HR role sees either screen, and stock gives Payroll Entry to HR Manager only.
- **Still owed:** Surbhi's yes, because the agreed design had the old words (01b line 25). When she agrees, update **three** places that still quote the old words: 01b line 25, spec AC-4 (line 164), and **test report case H3** (line 162). H3 matters most: a tester on dev would mark it Fail.

## R4. The query count went from 1 to 2

**Inside the budget as written, but it now breaks a different written rule. P3.**
- **Count (proven: I traced it twice, 2 statements for 40 and for 500 slips):** AC-53 and OPS-18 allow "2 or fewer", the same for 40 and 500 slips. Two it is: one `get_list`, one grouped sum. The time budget is 3 s; the notes measured 0.054 s at 500.
- **The rule it breaks.** `nfr-budget.md` line 65: "the scope stays in the database: a join or a subquery, never a list of ids read into Python and shipped back as `IN (...)`". Line 116 does exactly that: it reads the reader's slip names, then sends all of them back as `parent IN (...)`. For a 500-slip run, that is 500 names in one statement. My round-1 NFR row "Scope stays in the database: pass" is no longer true.
- **Failure scenario:** a company-wide payroll run of N slips → a statement with N names, read on every open of that payroll run → cost grows with the company, while the query count stays flat, so the count test cannot see it. At today's sizes (DTC about 495 people) it is fast. The risk is small and bounded by one run's slips.
- **Smallest fix (inferred; not run):** keep the scope in the database by using the permission-aware query as a subquery. Frappe 16 has `frappe.qb.get_query("Salary Slip", filters=..., fields=["name"], ignore_permissions=False)` (`database/query.py` 215-235; signature read). Use it inside `row.parent.isin(...)`. That keeps 2 queries or fewer and needs no name list.
- **Or** Surbhi accepts it in writing as an intentional trade-off ("bounded by one payroll run's slips; measured 0.054 s at 500"). Either is fine. It must not pass silently. Owner: `hrms-fullstack-engineer` for the fix, Surbhi for acceptance. Priority rung 4 (agreed NFRs).

## R5. The new tests: can each one fail?

| Test | Can it fail? | How I know |
|---|---|---|
| `test_b1_…_error_log_and_sends_nothing_to_sentry` | **Yes** | I saw it fail on the old code: `metadata` held the form with the bank number. The test sets the form *inside* the patched `limit_of`, after `loaded()` resets the user. Without that trick the form would be wiped and the test would pass on any code; the engineer saw this and fixed it in `855e57fe5`. Note: on the old code the `metadata` assertion fires first, so I did not see the Sentry assertion itself fail. It patches `frappe.utils.sentry.capture_exception`, which `log_error` imports at call time, so it would catch a call (read) |
| `test_m1_an_hr_manager_limited_by_employee…` | **Yes** | Failed on the old code with both names |
| `test_m1_a_user_without_an_hr_role…` | **Yes** | Failed on the old code: an Employee got the line. It calls the hook directly, so Frappe's Payroll Entry refusal cannot hide the bug. It has a control (HR does get the line) |
| Pin `sec4_ac61` (exactly one `ignore_permissions`, in `_log_failure`) | **Yes, by reading** | It walks the file's syntax tree and compares a list. A second use anywhere would add an item |
| CEILINGS row `recovery_limit.py: 1` | **Yes, by reading**, but only for this file | Security's m3 still stands: files not in CEILINGS are never counted |
| Node test for the toast | **Yes** | It compares the exact string |
| `ac53` query count | Can fail on count and time. **Cannot see the `IN` list** (R4) | By design it counts statements, not their size |

## R6. Print, PDF and screenshots against prototype-v1

| Shot | Prototype | Match? |
|---|---|---|
| `6-payroll-entry-and-n-more.png` | "Over limit · 14 of 40 slips are over the recovery limit", 10 names as links, "and 4 more" as plain text | **Match**, word for word (prototype `index.html` line 88). The names are links and "and 4 more" is plain text in both |
| `7-payroll-entry-limit-off.png` | "The recovery limit is off for this company, so slips are not checked." on a grey band | **Words match.** The band is white, not grey; this is difference #2, already accepted in round 1. Now seen in a browser: readable, but it does not stand out from the page. P4, polish |
| `8-company-new-toast-and-limit-off-line.png` | One dark toast with the save words | **The new words show.** Two things: (a) Frappe's own "Saved" toast shows too, so HR sees "Saved" twice. That was already in round-1 shot 4; I missed it then. P4. (b) **The file name says "limit-off-line", but the shot does not show the field or its line** (the field is on another tab). The "limit off" line on the Company form is still **not seen in a browser** |
| Print and PDF (AC-58, 59) | No warning on the payslip | **Claimed by the engineer, not re-run by me.** The method is sound: `get_print` HTML and PDF text searched for the banner words. The PDF needed external `<link>` tags removed (no network in the container); that does not touch the slip body. Inferred safe also by code: `onload` sends nothing to non-HR users, and print does not run form JS |

Also visible in shots 6 and 7: the status chip says "undefined". Inferred again to come from the test fixture writing the entry straight to the table with no status. Not this slice's code. Unchanged from round 1.

## R7. New findings from the fix round

| # | Level | Finding |
|---|---|---|
| R4 | **P3** | Slip names shipped back as `IN (...)`, against `nfr-budget.md` line 65. Fix with a subquery, or accept in writing |
| N1 | P4 | Old toast words still in 01b line 25, spec AC-4 and **test report case H3** (a tester would mark H3 Fail). Update after Surbhi's yes |
| N2 | P4 | `get_list` silently drops `gross_pay` if a tenant ever raises its permission level; the line would then say "0 over" instead of failing (R2). Not seen on any tenant |
| N3 | P4 | Two "Saved" toasts on a Company save (R6) |
| N4 | Nit | `recovery_limit.py` lines 126-127: a second `if not slips: return`, after the loop. It can never be true (the same check returns at line 109). Delete |
| N6 | P4 | The `ac53` query-count test warms the cache once, then counts. If anything clears the cache in between, it fails (I saw `2 != 48` once, on a shared stack). A flaky test teaches people to re-run until green. Smallest fix: warm up twice, or report the statements on failure. Not a code defect |
| N5 | Stack | a176 queue at 550 jobs blocks User saves in tests; two sessions ran tests on a176 at once today. Not a slice defect. Owner: whoever runs the a176 stack |

## R8. AC, NFR and compliance rows that changed

| Item | Round 1 | Now |
|---|---|---|
| AC-4 (toast) | partial | **met in code**, words pending Surbhi |
| AC-53 (query count) | met (1) | **met (2)**, but see R4 on the `IN` list |
| AC-55 (who sees the line) | met | met, now also scoped to the reader's rows |
| AC-58, 59 (print, PDF, portal) | not tested | **tested by the engineer** (not re-run by me) |
| NFR "scope stays in the database" | pass | **fail as written** (R4) |
| Seven dimensions | all matched 00 | Security **improves** (scope plus role lock). Compliance/privacy **improves** (no form in the log, no Sentry). Performance and scalability: **slightly worse than 00 claimed** (one more query, plus a name list that grows with the run; R4). Others unchanged |
| DPDP s.8(5), access to pay figures | partial | **discharged**: role lock and row scope, both tested |
| PRIV-3 | discharged (round 1 was wrong to say so) | **discharged**, now with a test that can see `metadata` |

**Correction to my round 1, said plainly:** in round 1 I marked PRIV-3 "discharged". That was wrong. I read `_log_failure` passing only the name and did not follow `frappe.log_error` into `get_error_metadata`. The security engineer was right. The compliance table in section 7 above should be read with this correction.

## R9. What to delete

- Lines 126-127 (the second `if not slips`). Nothing breaks.
- Nothing else. The fix added no new file, setting, flag or dependency. The one `ignore_permissions` is needed (an HR User cannot create an Error Log) and is pinned.

## R10. What was done well

- **Writing the Error Log row directly** instead of wrapping `log_error`. It closes the Sentry path too, which security's option (b) would not have.
- **The B1 test setting the form after the user switch.** The first version (`1fbcf316e`) could not have shown the leak; the engineer found that and fixed it before handing over (`855e57fe5`). That is the lesson from slice 016, applied.
- **Each new test written to fail on the old code first, with the failure recorded in 03.** I re-ran those breaks and got the same failures.

## R11. Confidence

- **Proven:** the B1 and M1 fixes in code; all three new tests fail on the old code; both M1 tests pass on the new code; MyISAM keeps the row; the toast's 2-minute gap; the `IN` list; screenshots against the prototype; integrity check.
- **Inferred:** the subquery fix works in Frappe 16 (signature read, not run); print and PDF are safe (engineer's run plus code path).
- **Not checked:** the full module and neighbours on this HEAD; the migrate rehearsal; the "limit off" line on the Company form in a browser; any tenant's permission level on `gross_pay`; Sentry DSN on servers.

**Must know before dev:** none holds the verdict.
**Should know:** (1) Surbhi's yes to the toast words. (2) Fix R4 or accept it in writing. (3) OPS-31 owner, still open.

**Subtract pass on this section:** I removed a worry that `get_list` would hide slips with no employee (non-strict User Permissions let empty values through, and slips always have an employee), a worry about the old `frappe.qb` ban in the pin test (the new `frappe.qb` read is on child rows already limited to permitted slips), and a re-statement of the round-1 hooks analysis (the fix round does not touch `hooks.py`).

# Re-review round 2 (16 Dec 2026)

**Verdict: SHIP WITH FIXES.** The subquery keeps the reader's scope exactly as `get_list` does (I printed both statements), the 77 slice tests pass on this HEAD under me, and nothing blocks. One P3 is new: the fixture retry's `rollback()` can silently throw away the caller's earlier, uncommitted setup. It is in test code only. **SHIP means "ready to present for the dev decision", not permission to push.**

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `8290ad8f9`. Round-2 code diff: `git diff c209f28fe..HEAD`. **What came in through the rebase:** one commit, `6d026a6dc` ("Tests: two more borrowed records made locally instead of hoped for"). It is by the same account and touches 2 test files only (`test_encashment_043.py`, `test_erpnext_integration_178.py`). I read it: test fixtures only, no product code. Bench `a176-bench`, site `test_site`, Frappe at `012667b9c`. The bench mounts this worktree: `recovery_limit.py` has the same md5 inside and outside the container (proven).

**What I ran (proven):**
- `test_recovery_limit_181`: **51 + 26 = 77 tests, OK** (11:56 to 11:59 UTC). Nobody else ran tests on a176 at the time (I checked `ps` first).
- `test_advance_rules_095` (uses the changed shared fixture): **34 + 10 OK**.
- `test_portal_security_010`, class `TestSec16IgnorePermissionsCeiling` only: **1 test OK**. I did not re-run the whole module (the notes say 45 + 5; unverified by me).
- A read-only script as `a095.hr@example.com` (HR Manager) with a User Permission on one Employee, inside a transaction I rolled back (0 rows left; checked). Output below.
- a176 default job queue: 285 jobs now. The notes say the engineer emptied the a176 queues; it has refilled partly. Below the 550 limit, so tests ran.

## S1. The subquery: correct, and the scope is the same. Proven.

In Frappe 16, `frappe.get_list` is itself a wrapper round `frappe.qb.get_query` (`frappe/__init__.py` 1378-1380, `frappe/model/qb_query.py` 197-213). Same engine, same permission code (`database/query.py` 1536-1614: role check, User Permissions, permission-query hooks, shared documents). The SQL, as an HR Manager limited to one Employee:

```
get_list : ... WHERE `payroll_entry`='X-PE' AND IFNULL(`docstatus`,0)<2 AND (IFNULL(`employee`,'')='' OR `employee` IN ('HR-EMP-00007')) ORDER BY `creation` DESC
subquery : ... WHERE `payroll_entry`='X-PE' AND `docstatus`<2           AND (IFNULL(`employee`,'')='' OR `employee` IN ('HR-EMP-00007'))
default  : ... WHERE `payroll_entry`='X-PE' AND `docstatus`<2
```

- The scope condition is the same, word for word. The two differences do not change the rows: `docstatus` is never empty, and order does not matter inside `IN (...)`.
- **The explicit `ignore_permissions=False` is needed.** `get_query` defaults to `True` (`query.py` 234). Without it the subquery drops the scope (the "default" line).
- **No test can see whether the subquery is scoped. That is acceptable.** What reaches the screen comes only from the `get_list` rows: the code looks up sums by those names (line 131). An unscoped subquery would only compute sums nobody reads. So the subquery's scope is a cost matter, not a leak matter. The M1 scope test still guards what the reader sees.
- Still 2 statements. The dead second `if not slips` is gone (my N4, closed).
- `nfr-budget.md` line 65 ("scope stays in the database"): **now passes** (R4 closed).

## S2. The ceiling 1 → 2: honest. Proven by reading, and by the run.

- The ceiling counts the *word* `ignore_permissions` in the code (`test_portal_security_010.py` 1122-1137, a text search after comments and docstrings are removed). The second word is the `=False` above, which asks for *more* checking.
- **Could it hide a second bypass?** Only if someone flips `False` to `True`: the count stays 2. The slice's own pin test catches that. It skips only a keyword whose value is the constant `False`, so `True` adds a hit and the test fails against `[("_log_failure", ...)]` (test file 860-864; read). Two gates, and the second one is exact. Honest.
- **P4.** The `CEILINGS` header says "Never raised". This raise does not weaken the gate, and its comment explains why, but the header is now untrue. A simpler route keeps the ceiling at 1 and leaves the pin test alone: `frappe.get_list("Salary Slip", filters=filters, fields=["name"], run=False)` returns the same query object, scoped by `get_list` itself (`qb_query.py` 215-216), with no `ignore_permissions` word at all. Optional. The current code is correct.

## S3. The query-count test: steadier, slightly narrower. Proven pass; break claimed.

- It now counts only statements that name `tabSalary Slip` or `tabSalary Detail`. That closes my N6 (a cache clear between warm-up and count).
- **What it can no longer see (P4):** a new query per slip on *another* table (for example one Employee read per slip). Today the loop is pure Python (`result()`), so nothing is missed now. The engineer says that a sum rewritten to one query per slip fails the test with `42 != 502`. That is claimed in 03; I did not re-run that break.

## S4. `test_ac47` and the B1 cleanup: correct. Proven by reading.

- `test_ac47`: the "no amount" check now leaves out the slip ids, which are random and can contain "55". It does not open a hiding place: the lines just above it check that each name entry has exactly the keys `name` and `slip`, and that `slip` is a real Salary Slip (test file 388-390). The ids themselves cannot carry an amount.
- B1 cleanup: `addCleanup` deletes this title's Error Log rows and commits, pass or fail. It runs after `tearDown`'s `wipe()`, so it commits nothing else the test wrote. It runs after the assertions, so it cannot help a test pass.

## S5. The `fixtures_095.login()` retry: does not hide a product bug, but its rollback can quietly undo setup. P3 (test code only).

- **Does it mask a real bug? No (inferred).** `TimestampMismatchError` means a second writer saved the same test User between the read and the save. The User save path is not this slice's code, and a second miss still raises. The engineer reproduced the cause with two parallel `build()` runs (03; not re-run by me). One in-process cause is also known: `test_held_day_085.py` 103-106 describes insert-then-save on the same User object under a pinned clock. `ensure_user` follows that same insert-then-save shape for a new User (`leave_fixtures.py` 225-245). The retry covers that case too. Fixture noise, not a product fault.
- **The new fault (P3).** `frappe.db.rollback()` throws away *everything uncommitted in the transaction*, not just the failed User save. Some callers have uncommitted work in hand when they call `login()`:
  - *Scenario:* in `build()` (`fixtures_095.py` 133-137), `frappe.db.set_value("Employee", w.e1, "reports_to", w.mgr)` runs, and nothing commits it before `person("Anil")` calls `login()`. If that login meets the race, the retry rolls back `reports_to`. The fixture carries on and commits at line 149 → Ramesh has no manager on this site → a manager test fails for a reason nobody can see. A "manager cannot see" negative test passes for the wrong reason.
  - Same shape on a fresh site at the first `person()`: the advance accounts, the Company default account (line 125), both salary structures and `al.after_migrate()` are not yet committed. Those losses fail loudly later (missing structure), so they are less dangerous.
  - 17 test files import `fixtures_095` (`grep`; counted). Some call `fx.login()` straight from a test body (for example `test_advance_access_095.py` 133-375).
- **Why the rollback is there at all (inferred):** MariaDB's snapshot read would show the old `modified` again without it, and the retry would fail again. So the rollback is needed, but the work before it should be safe first.
- **Smallest fix:** `frappe.db.commit()` as the first line of `login()`. The fixture already "commits, like every other fixture here" (`build` docstring), and `ensure_user` commits on success anyway. Then the rollback can only undo the failed User save. Owner: `hrms-fullstack-engineer`. It only matters when two runs share a site, which should not happen anyway. That is why it is P3 and not P2.

## S6. Toast words

- The new words are in the code (`company_recovery_limit.js:37`), 01b line 25, spec AC-4 and test report H3. Each says "agreed by Surbhi, 16 Dec 2026". I have the engineer's note and the brief for that agreement, not her own message. **Not checked by me.** N1 closed on the docs side.
- `04-test-report.md` line 142 still quotes the old words. That line describes the round-1 screenshot `4-company-saved-toast.jpg`, so it is a true record of that picture. Leave it.

## S7. What is still open

| # | Level | Item |
|---|---|---|
| S5 | **P3** | Fixture `rollback()` can undo the caller's uncommitted setup. Fix: commit first |
| S2 | P4 | `CEILINGS` header says "Never raised"; optional `get_list(run=False)` keeps it at 1 |
| S3 | P4 | Query-count test is now blind to per-slip queries on other tables |
| N2, N3 | P4 | From round 1, unchanged: `gross_pay` permission level; two "Saved" toasts |
| M3 | P3 | From round 1: **migrate rehearsal on a dev copy still owed** |
| OPS-31 | — | Owner still open |

Closed this round: R4 (`IN` list), N1 (doc words), N4 (dead branch), N6 (flaky count).

**Seven dimensions vs round 1.** Performance and scalability: **back in line with 00** (2 statements, no name list). Security: unchanged and still improved (same scope, proven). Data integrity, reliability, compliance, maintainability: unchanged in product code. The only new weakness is in test code (S5).

**What was done well.** Using the same permission engine as a subquery instead of shipping the names back. And narrowing the slice's own pin test to "not `False`" instead of loosening it, so the raised shared ceiling is backed by an exact gate.

**Confidence.** Proven: subquery SQL and scope; 77 slice tests; 34 + 10 advance-rules tests; the ceiling test; the pin logic, by reading. Inferred: the retry hides no product bug. Not checked: the `42 != 502` break; the full `test_portal_security_010` module; the other 15 test files that use `fixtures_095`; the migrate rehearsal; Surbhi's own words on the toast.

**Subtract pass.** I removed a worry about `ORDER BY` inside the `IN` subquery (MariaDB accepts it; only `LIMIT` is refused, and there is none), and a re-check of the toast's 2-minute stale window (R3 still holds, unchanged).

### Round 2 P3 (fixtures_095.login retry) — decision, 16 Dec 2026
Not fixed. Two fix rounds are used (the cap). The suggested fix (commit at the start of `login()`) was tried and reverted: `fx.login`/`fx.person` are called inside test methods in test_advance_access_095 and test_advance_payout_175_qa (17 modules import the fixture), and a commit there would keep test data on the site, which is worse than the race. The retry only runs when two processes save the same User at once. Residual, test-only; no product code is affected. For the test engineer to revisit.
