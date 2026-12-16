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
