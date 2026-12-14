---
slice: 177-approval-levels
artifact: 00-impact-analysis (change process step 1 and 2: impact, then strategy)
author: hrms-fullstack-engineer
date: 2026-12-14
status: WAITING FOR YOUR APPROVAL. No code has been written. Nothing is committed.
tier: 1 (who may change attendance, and attendance drives pay)
worktree: /Users/mac/hr-app/.claude/worktrees/177-approval-levels
branch: slice/177-approval-levels, HEAD 078c4b7a8 (rebased on origin/dev; `git fetch` found 0 new commits on origin/dev)
inputs read in full: 02-functional-spec.md, 01c-security-privacy-requirements.md, 07-devops-inputs.md (sections 1 to 3), 01b-ux-design.md, 01-product-brief.md, prototype-v2.html (the S1 to S6 render functions, not the whole file)
---

# 177 Approval levels for attendance requests: impact analysis and strategy

**Labels.** *Proven* = I read it at the file and line given, in this worktree. *Inferred* = follows from code I read, not run. *Not checked* = I did not look or could not. Nothing was run: no bench is up for this slice, no site, no tenant. Frappe source was read read-only from the `a176-bench` container (Frappe v16.35.0, the same tag `.github/workflows/ci.yml:475` pins), and its code is not in this repo.

## 0. Bad news first

These are things the spec does not say, found by reading the code. None is a reason to stop. Each has a default in section 11 so the build can start the moment you approve.

1. **There is a second front end the spec never names.** `next-inbox.js` and Home draw an inline **Approve / Decline** button on every row of the `attendance_fixes` part and call `decide` (`public/js/ess/next-inbox.js:64-67, 198-211`). If a line manager's rows go into that part as the spec implies, a manager gets a button the server refuses. My plan keeps manager rows there with `can_decide: False`, so the row draws with no button (section 6.8).
2. **`to_review` would hide the very rows HR needs.** It reads the oldest `limit` rows first and only then works out who may decide (`attendance_correction.py:2131-2145`, proven). With levels, the oldest rows are exactly the ones still with a manager. They would fill the 100 and push out decidable rows. The fix: work out "decidable" over the whole queue first, cap afterwards (section 6.7). The bell already reads the whole queue (`inbox_api.py:914-929`, proven).
3. **The spec's hint for a flat query count does not make it flat.** AC-85 says "compute the boundary once per holiday list and raise date". But finding an employee's holiday list is itself 2 to 3 queries per employee (`call_cache.py:67-80` calling `hrms/utils/holiday_list.py:96-118`, proven). 200 requests from 200 people is about 800 queries. A flat count needs the holiday lists of all employees in one query (section 6.5).
4. **The spec contradicts itself on an unknown rule value.** Section 6.1 and OPS-11 say an unknown stored value reads as `unchanged`. Section 6.3, SEC-1 and AC-20 say it is stamped `manager_then_hr` (the stricter one). I build the second for a non-blank unknown value and the first for blank or unset. Needs your yes (Q-B).
5. **A third door where an employee raises a request is not covered by the answer to OQ-1.** `punch_fix._replacement` (`punch_fix.py:1646`) is the employee disputing a time HR filed for them. Today `stamp_proof_required` treats it as a special case (`attendance_proof.py:73`). If it goes to the manager first, HR's own fix goes through the manager. Default in section 11 (Q-A).
6. **The "no new file" line (AC-88) and the "edit one test on purpose" line (AC-73) push the one permission-skip into a 2,943-line file that seven slices touched in the last week.** I propose a new small module instead (section 6.1). Needs your yes (Q-C).
7. **US-19 (the "Cleared by" line on the monthly notice) can print on no real row.** The notice skips every request the employee raised (`register_notice.py:245`, proven) and a clear exists only on those. The spec says so itself (OQ-11). It can be built and tested only on a hand-made row. Your call whether to build it now (Q-G).
8. **The security log is not durable.** It rotates after about 2 MB of history (100 KB files, 20 backups: `hrms/hrms/alvoraa_hr_core/access.py:49`, proven). The fields on the request are the real evidence. This is already in 01c section 12 as accepted debt. I mention it because AC-19 and AC-34 say "assert the line is in the file", and that test must read the file, not a mock (ALV-391).

## 1. Parallel-work check

| Question | Answer |
|---|---|
| Incoming commits | `git fetch origin` then `git log HEAD..origin/dev`: **0 commits**. Nothing came in. (proven) |
| Main checkout `/Users/mac/hr-app` | `git status --short`: only docs and context files, none in `alvoraa_portal/` (slice 095 and 096 docs, three `.claude/` context files, untracked docs). All **belong to other sessions; I do not touch them.** (proven) |
| Work board `.claude/work-in-progress.md` | 11 rows. Every row is dated 5 Nov to 8 Dec. The two that name my files: "Attendance export" (8 Dec, `attendance_correction.py` `team_days`, `portal.js`) and the "punch-fix simplify" row (27 Nov, shipped as release 1). I **cannot tell from the board whether either is still live.** The board is stale and only shows this machine. Question for you: is anyone else in these files today? |
| `origin/dev` history on my files, last 7 days | `git log --since="7 days ago"` on the ten files below shows slices 103, 104, 174, 175, 176 and ALV-636/641/648/649/653/659. **That is a lot of movement on `attendance_correction.py` and `portal.js`.** (proven) |
| Other worktrees | `git worktree list`: 125. One is `slice-104` (shipped; its commits are on origin/dev). I did not read the other 124. |

**Files I will change, and whether each is hot:**

| File | Hot? | What I change |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/attendance_correction.py` (2,943 lines) | **Hot** | `install_review_fields`, `request_fields`, `_shape`, `decided_as`, `not_yours_yet`, `_with_decide_flag`, `to_review`, `withdraw`, `my_requests` (words only), `decide` (outcome stamp) |
| `.../attendance_proof.py` | Warm | `approve_verified` (one extra clause) |
| `.../hr_api.py` | Shared API file | `ALLOWED_ORG_SETTINGS`, `set_org_setting` (cross-check, Version row) |
| `.../inbox_api.py` | Shared API file | `_part_attendance_fixes` (field list, manager branch), `_collect` in `my_requests` part (words) |
| `.../hooks.py` | **Hot** | 3 one-line additions to existing lists (`before_insert`, `validate`, `before_submit`) |
| `.../overrides/attendance_request.py` | Quiet | `validate_request_overlap` for ordinary requests |
| `.../register_notice.py` | Warm | `sheet_rows` (US-19) |
| `.../public/js/ess/portal.js` (1.6 MB) | **Hot** | S1 to S6 screens, 5 copies of the status words removed |
| `.../templates/includes/ess/parts/org-settings.html` | Warm | radios and wait field in the "Attendance rules" card |
| `.../public/js/ess/next-inbox.js` | Quiet | **only if** the DOM test shows the manager row draws a button (section 6.8) |
| `.../translations/hi.csv` | Warm | new strings |
| NEW `.../attendance_levels.py` (proposed) | New | the level-one code (section 6.1) |

**Plan when there is overlap: sequence.** Rebase on `origin/dev` at the start of every sitting and before every test run. Commit small. After you approve, I add a row to the work board. **The test that pins each existing feature I touch:** the 14 suites in AC-86, plus `test_home_076.py` (see section 5, it pins the inbox row keys) and `test_register_notice_088.py`.

## 2. Cross-module reach and every caller

| App | Touched? | How (proven unless marked) |
|---|---|---|
| `alvoraa_portal` | **Yes, all the code** | Files in section 1 |
| `hrms` (vendored here) | **Read only.** Stock Attendance Request is not edited. | `hrms.alvoraa_hr_core.access` (`refuse`, `permitted_companies`, `permitted_employees`, `employee_in_scope`) and `hrms.utils.holiday_list` are called. `hrms/api/__init__.py:213-259` and `hrms/frontend/src/data/attendance.js:63` are the stock HRMS app creating and listing Attendance Requests: they create through the same document insert, so the `before_insert` stamp covers them. **Not checked in a browser.** |
| `erpnext` | No | `erpnext.setup.doctype.employee.employee.is_holiday` is already used by the override; unchanged |
| `alvoraa_goals` | No | `grep -rl "Attendance Request" alvoraa_goals` = **0 files** |
| `alvox_compensation` | No | No such folder in this checkout (`ls` at repo root) |
| `frappe` | Reads and defaults only | Global Defaults (two keys, cached read: `defaults.py:235-247`, cleared on every `set_default`: `defaults.py:173`, read in a176-bench), `Version`, `File`, `Alvoraa Photo Access Log` |

**Who else names the Attendance Request doctype** (proven by grep, non-test files in `alvoraa_portal`): `leave_rules`, `expense_evidence`, `attendance_doors`, `punch_fix`, `permission_health`, `hooks`, `payroll_rules_apply`, `org_job_link`, `branch_scope`, `inbox_api`, `held_day`, `attendance_proof`, `held_reminders`, `register_notice`, `flag_drift`, `hr_api`, `attendance_correction`, `held_team`, `manager_scope`, `alv291_attendance_fix`, `home_api`, `overrides/attendance_request`, and the report `punch_fixes_this_month`. **23 files.** Of these, the 8 new columns are read or written by the ones in section 1 only. The rest read request columns they already name and are not affected by new, empty columns.

### Every function I would change, and every caller

Counts are of real call sites, from `grep -F "name("` over `alvoraa_portal`, then read by hand (comments, docstrings, definitions and imports left out), with the line numbers shown where I listed them. `alvoraa_goals` and `hrms` were searched for the same names and have no caller. "Test files" is the number of files under `tests/` that name it. (The bare word `decide` matches 110 lines of unrelated code, so its real callers are listed by hand.)

| Function | Non-test callers (count and where) | Test files | What changes |
|---|---|---|---|
| `decided_as` (`attendance_correction.py:1951`) | **2**, both in `attendance_correction.py` (`_with_decide_flag` `:2109`, `decide_gates` `:2273`) | 2 | On a stamped (levelled) row the capacity is the step performed, not "the manager wins". Old rows: unchanged |
| `not_yours_yet` (`:2003`) | **2**: `_with_decide_flag` (`:2109`), `decide_gates` (`:2274`). `inbox_api.py` and `attendance_doors.py` mention it in comments only | 3 | New levelled branch **before** the punch-fix clause (`:2026-2029`). Old rows fall through to today's code, untouched |
| `decide_gates` (`:2215`) | **3**: `decide` (`:2302`), `attendance_proof.verify_proof` (`:225`), `approve_verified` (`:305`). `held_day.py:614` is a comment | 0 | Gets the new answer through `not_yours_yet`. Signature unchanged |
| `hr_may_act_from` (`:1567`) | **1**, in `not_yours_yet` | 1 | Reads the wait setting for stamped rows; empty-rule rows keep 2. `HR_WAIT_WORKING_DAYS` (2 refs, same file) stays as the default |
| `_working_days_away` (`:1505`) | **4**, all in `attendance_correction.py` (`hr_may_act_from`, `manager_filing_from`, `employee_filing_from`, `_refuse_outside_filing_window`) | 0 | The walking loop at the end is moved into a small pure function so the batch path shares it. Signature and answers unchanged |
| `_manager_of` / `_manager_user_for` / `_manager_name_for` / `_load_managers` (`:1874-1950`) | **2 / 2 / 1 / 1** real calls, all in `attendance_correction.py` (`_manager_of` is called only by the two wrappers; `_load_managers` only by `_with_decide_flag`) | 1 / 1 / 0 / 1 | **Not changed.** They do not check Active or enabled (proven `:1903-1920`). Old rows keep them. The new "live manager" is a separate function (section 6.2) so no old row changes meaning |
| `review_queue_filters` (`:1430`) | **2**: `to_review` (`:2133`), `inbox_api._part_attendance_fixes` (`:911`). The other mentions are comments and an import | 4 | **Not changed.** It stays the HR scope. The manager gets a reader of its own (SEC-11) |
| `_with_decide_flag` (`:2091`) | **2**: `to_review` (`:2144`), `inbox_api.py:928` | 2 | Preloads the level context for the whole list once; memo key widened so two requests from one person on one day are no longer treated as one |
| `request_fields` (`:1121`) / `REQUEST_FIELDS` | **3** calls (`:1265, 1278, 2136`), all in-file | 1 | Adds the 8 columns **only if the column exists** (`has_column`, as `alvoraa_decided_as` does) |
| `_shape` (`:1196`) | **11 call sites**: 8 in `attendance_correction.py` (`:1270, 1283, 1360, 1419, 2145, 2328, 2348, 2943`), 3 in `punch_fix.py` (`:821, 1599, 1625`) | 1 | Builds `{pill, line, kind}` from stored fields; strips the manager-proof fields from the employee's answer (PRIV-4) |
| `SAY` (`:1175`) | 2, in-file; plus 4 copies in `portal.js` (`:6276, 6298, 6913, 6916`) and 1 in `inbox_api.py:1210` (5 in all, as the spec says) | 2 | One server function replaces them |
| `to_review` (`:2119`) | **3**, all in `portal.js` (`:8121, 8241, 8623`). No Python caller | 19 | Whole-queue first, cap after. Shape of the answer (a plain list) unchanged |
| `decide` (`:2281`) | **3 real callers**: `portal.js:8516`, `next-inbox.js:65`, `attendance_proof.py:323` (`approve_verified`) | 67 files / 208 call lines | Stamps the manager-step outcome through the one writer; otherwise unchanged |
| `withdraw` (`:1384`) | **3** browser calls: `portal.js:7776, 8026`, `next-inbox.js:81` | 9 | One new sentence after a manager decline |
| `my_requests` (`:1274`) | **1** call: `portal.js:8036`. The Inbox part of the same name builds its own rows and does not call it | 15 | Words come from the one wording function |
| `verify_proof` (`attendance_proof.py:206`) | **2**: `portal.js:8577, 8670` | 3 | **Not changed.** The manager has a separate endpoint (SEC-7) |
| `approve_verified` (`:253`) | **1**: `portal.js:8610` | 3 | One extra clause: on a cleared row with a file, HR's own verification must be by the approving user |
| `guard_proof_fields` / `require_proof_before_approval` | **1 / 1**, both only in `hooks.py` | 0 | **Not changed.** `guard_proof_fields` must stay last in `validate` (`hooks.py:294-295`) |
| `punch_fix.before_submit` (`punch_fix.py:1102`) | **1**, `hooks.py` | 2 | **Not changed.** The new gate runs before it |
| `is_punch_fix` (`punch_fix.py:224`) | **25** non-test refs in 6 files | 2 | **Not changed.** Read at `before_insert` as `stamp_proof_required` already does (`attendance_proof.py:57-63`) |
| `register_notice.sheet_rows` (`:563`) / `_request_changes` (`:215`) | **2 / 1**, in-file | 1 | `sheet_rows` adds one line; `_request_changes` is **not changed** (counsel 27 Nov) |
| `hr_api.set_org_setting` (`:3655`) / `ALLOWED_ORG_SETTINGS` (`:3578`) | **17** refs to the name (7 are `portal.js` calls) / 5 refs to the dict | 15 / 1 | Two keys added; cross-check; Version row. The three existing numeric windows keep their behaviour |
| `inbox_api._part_attendance_fixes` (`:883`) | **1**, `parts()` | 1 | The row `fields=[...]` list is hard-coded there (`:922-925`): it must carry the 8 new columns or the bell disagrees with the page (see 6.4) |
| `AlvoraAttendanceRequest.validate_request_overlap` (`overrides/attendance_request.py:80`) | **0** direct (Frappe calls it on validate) | 0 direct; `test_bulk_fix_096.py:176` pins "a declined request still blocks" | Loosened for two cases only |
| `install_review_fields` (`:180`) | **1**, `after_migrate` (which is in both `after_migrate` and `after_install`, hooks.py:900, 1024) | 0 | 8 fields added |

## 3. Persona and HRMS domain impact

| Persona | What changes |
|---|---|
| **Employee** | Sees one status line from one source, names the person who has the request, can **Raise again** after a manager decline or a withdrawal, and reads the decline reason. Never sees who verified the proof (PRIV-4). Their own request is never decided by themselves (existing). |
| **Line manager** (Employee role, no submit right) | New: sees direct reports' levelled requests, opens the proof, **clears** or **declines with a reason**, and (Manager only) approves. Must act only on direct reports who are Active, and never on their own request. The manager gets **no** new Frappe permission; the server checks `reports_to` itself. |
| **HR Manager / HR User** | Sees only what they may decide (cleared, no manager, manager-or-HR raised, past N days). Two read-only groups: "With managers" (a count, 20 rows) and "Declined by manager" (14 days). Verifies the proof themselves on a cleared row. Cannot do both steps (unless nobody else exists). Store HR (a Branch User Permission) can read but not save the two settings. |
| **CXO / System Manager** | Treated as every company (`access.py:241`, proven). Saves settings. Reads the record view. Not shown "slow manager" counts: none exist (PRIV-3). |
| **Shift Supervisor** (submit right, no HR role) | **Refused** on every levelled request, portal and Desk. Empty-rule requests behave as today. |

| HRMS domain | Impact |
|---|---|
| Attendance | The request moves through a manager step before HR. A clear changes no Attendance row. Only HR's approval (or, in Manager only, the manager's) writes the corrected day. |
| Held days to payroll | A held day stays unpaid until the request is approved. **A manager who is slow now delays that approval by up to N working days** (then HR may step in). In-flight rows are not affected. DTC has **no payroll run from Alvora** yet (memory, 11 Dec; not checked), so no wage is withheld by this today. |
| Monthly register notice (slice 088) | Which rows appear is **not** changed. One new "Cleared by {manager} · {date}" line on a row that carries a clear (US-19; see 0.7). |
| Leaves, appraisals, goals, compensation, learning | Not touched. `leave_approver` is never read (AC-92). |

## 4. The seven non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| **Performance** | **Degrades slightly, only when a rule is on.** Flat, not growing | The bell and the Approvals page run on every page load. With a rule on, each now preloads managers (1 batched read), proof files (1), working-day boundaries (about 3) and, for managers, one join query. About **+6 to +8 queries on a whole-queue read, the same for 5 and 200 rows** (to be proven by AC-85; *inferred* until measured). With the rule `unchanged` the first line of each new function returns before any query, so nothing is added (the rule is a cached default read). `to_review` now reads the whole queue before capping, as the bell already does. The 436 KB gzipped `portal.js` grows by strings and row markup only. |
| **Security** | **Neutral overall.** More surface, more control | New surface: **5 POST endpoints** (clear, decline, manager verify, manager approve, HR groups read) and **one** use of the permission-skip, for Manager only. Each is behind SEC-3's own `reports_to` check, which exists precisely because `_scope_conditions` narrows nothing for a non-HR caller (`attendance_correction.py:365-372`, proven). New control: a second person, a stamp the server writes, a guard on the new fields from every door, a Desk skip that is recorded. |
| **Reliability** | **Neutral, with one hot spot** | The new `before_submit` sits on **every** approval path (portal, bulk, Desk, REST, import). It returns first on an empty rule, so no old request can be blocked by it. A site that deploys without a migrate has no 8 columns: every read is guarded by `has_column`, so it degrades to "empty rule" and does not blank the lists (the exact trap `request_fields` already documents, `:1124-1132`). The batch holiday read has a fall-back to calendar days, as `_working_days_away` has. |
| **Scalability** | **Neutral** | A flat query count is a hard gate (AC-85, OPS-16). The manager list is one join and the scope stays in the database (nfr-budget.md line 65). Designed for 400 reports per manager and a whole HR queue of a few hundred. |
| **Maintainability** | **Degrades slightly** | One more place knows "who may act" (the level gate). Offset by deleting 5 copies of the status words and by keeping all new code in one module (6.1). `attendance_correction.py` grows by about 60 lines of edits rather than 600. |
| **Data integrity** | **Neutral** | Stored facts only; validity of a clear is derived, never reset by hand; nothing is backfilled; no stored wait date (OPS-17). One honest gap: a voided-and-redone clear overwrites the earlier clear (`db_set`, no history row). It is in the spec (section 15). |
| **Compliance / privacy** | **Improves, with new confidential data** | Answers "who vouched for this day" from the record, a year later. Adds a decline reason (confidential, free text), the manager's act and the manager's proof check. The reason reaches only the employee, the declining manager, the current manager and HR in scope. The verifier is hidden from the employee. No new export, report, public route, cache or prompt (PRIV-1). |

## 5. How each SEC, PRIV and OPS item will be met

"Test" is what the test engineer proves. Every refusal test must also assert that **nothing was written**, and must first be seen to fail with the gate removed.

### Security

| ID | Mechanism and where | Test |
|---|---|---|
| SEC-1 stamp at insert | `levels.stamp_rule`, new line in `hooks.py` `before_insert` (after `stamp_proof_required`). Always clears all 8 fields, then stamps by rule and raiser (owner equals the employee's login). Reads `is_punch_fix` and `frappe.flags.punch_fix_replaces` as `attendance_proof.py:57-73` does. Unknown non-blank value: stamps `manager_then_hr` and writes one `log_refusal` line | AC-13 to 20 |
| SEC-2 nobody writes the 8 fields by hand | `levels.guard_fields` in `validate`, **before** `guard_proof_fields` (that stays last). Refuses any change vs `get_doc_before_save`, via `refuse()`. Only the one writer function uses `db_set` (skips validate). Flag-free | AC-19 (read the file, not a mock) |
| SEC-3 only the live, Active, direct manager | `levels.live_manager` reads `reports_to` from the database each time, and checks Employee Active, `user_id` set, User enabled, not the employee. Caller equals that login, is not the raiser. Row locked `for_update`. Unknown names get the out-of-scope sentence. POST only, no cached answer | AC-34, 35 |
| SEC-4 HR's step is HR's, once its turn has come | New levelled branch in `not_yours_yet` **ahead of** the punch-fix clause: HR role required (fail closed), then valid clear, or no live manager, or N working days. `decide_gates` is unchanged; it gets the answer through `not_yours_yet`. Bulk calls the same `decide_gates` per row | AC-52, 56 |
| SEC-5 Desk, REST, import cannot skip quietly | `levels.before_submit` in `hooks.py` `before_submit`, placed after `refuse_outside_company` and **before** `require_proof_before_approval` and `punch_fix.before_submit`. HR role only; writes "Skipped" / "No manager" / "Not acted" through the one writer. The Manager only path passes only by a server-side doc flag no client can set | AC-58, 59 |
| SEC-6 never both steps | Same `before_submit` and `not_yours_yet`: clearer may not do the HR step unless the server finds no other enabled HR Manager or HR User whose scope includes the employee (worked out at the moment, once per list per company, in the call memo) | AC-61 |
| SEC-7 manager's proof check | New endpoint `levels.verify_manager_proof`, own three fields, same gates as SEC-3, same `_views`/`_opened` log test, `private_files` for the count. Never writes slice 103's three fields. Opening goes only through `open_evidence` | AC-41 to 45 |
| SEC-8 HR's own check on a cleared row | `levels.before_submit` (single approve, bulk, Desk all pass it) and one clause in `approve_verified`: verified fields set by the approving user, still valid (`_still_verified`) | AC-62, 63 |
| SEC-9 a clear goes stale | `levels.clear_is_valid(row, files)`: clear fields set, `modified <= mgr_step_on`, and the file set equals what the manager checked. Derived, never reset. Clear and verify write with `db_set(update_modified=False)`, so the held-day token (`punch_fix.seen_token` reads `modified`, `punch_fix.py:430-433`) stays good (AC-101) | AC-36 |
| SEC-10 settings guarded, range-checked, recorded | Two keys in `ALLOWED_ORG_SETTINGS`: rule as a closed tuple, wait as `range(1, 11)`. The existing generic path already refuses blank, "0", "11", " 2", "2.5", "-1" for a range (regex `[0-9]{1,3}`, `hr_api.py:3677`). **Do not** add them to the blank special-case at `:3671`. Cross-check block before `set_default`. One `Version` row per real change | AC-2 to 9 |
| SEC-11 one scoped reader for list and count | `levels.manager_rows` (one `frappe.qb` join) used by the Approvals list **and** by `_part_attendance_fixes`. Never uses the unscoped non-HR branch of `review_queue_filters` | AC-29, 46, 85 |
| SEC-12 existing controls carry over | Nothing in them is edited. `_refuse_if_workflow_governs` is called first in clear, decline and approve. Writes are POST. Existing suites run unedited | AC-83, 86 |
| SEC-13 Manager only without widening rights | One named function `levels._approve_as_manager`: after SEC-3 and the proof gates, sets `doc.flags.ignore_permissions = True` and calls `submit()`. The session user stays the manager, so `on_submit` stamps the right "decided by". **Not** `frappe.set_user("Administrator")` (it would record "Administrator" and skip `refuse_raiser_submit`). Stock `create_attendance_records` already inserts the Attendance with its own `ignore_permissions` (`hrms/hrms/hr/doctype/attendance_request/attendance_request.py:220`, proven) | AC-70 to 74 (**the first spike test**, see 9) |

### Privacy

| ID | Mechanism | Test |
|---|---|---|
| PRIV-1 nothing new collected | 8 fields on the existing doctype. No new DocType, cache, export, route, prompt. **My plan adds one Python module and test files; AC-88's "no new file" must mean assets and uploads** (Q-C) | AC-88 |
| PRIV-2 decline reason reach | Reason lives in the existing `alvoraa_review_note`. HR groups read through the HR scope (`permitted_employees`); employee through `_shape` on own rows; manager through the live check. No bell carries it | AC-78 (real HTTP) |
| PRIV-3 no ranking | HR groups return rows by request date, one manager name per row, no count by manager | AC-81 |
| PRIV-4 no file names, no verifier to employee | `_shape` strips `alvoraa_mgr_proof_*` and `alvoraa_proof_*` from the employee's answers; lists carry words only. **Inferred, not checked: a direct REST `GET` of the employee's own document returns every field including the verifier**, exactly as slice 103's fields do today. I would not add a permlevel (memory: a permlevel resets silently). Say if you want it closed | AC-79 |
| PRIV-5 nothing about a person in a log | Refusals use `refuse()` / `log_refusal` (rule, endpoint, doctype, name, user only, `access.py:71-93`). The new code adds no `frappe.logger` line with a name, reason or time | AC-80 |
| PRIV-6 record answers a year later | Record lines built only from stored fields. `alvoraa_mgr_wait_days` is an Int column that stores 0 for "nothing"; N is always 1 or more, so 0 reads as "not recorded" | AC-66 to 69 |

### DevOps (OPS-1 to OPS-23)

| ID | Met by | Test or evidence |
|---|---|---|
| OPS-1, 9 no new asset, upload or nginx rule | Strings and row markup only | AC-88 diff check |
| OPS-2 manager page on 3G | One join, files and views in one query each, text and a View link only | One timed run at build (AC-87) |
| OPS-3 two HR groups counted flat | **Different from the advice:** the count cannot be a grouped SQL query, because "with a manager" depends on the derived clear and the working days. I **partition the one whole-queue read in Python** and send a count plus at most 20 rows. No new query per group | AC-85 |
| OPS-4 manager opens proof via `open_evidence` only | No new route. **Unknown:** whether an Employee-role manager passes `frappe.has_permission(read)` on a report's request (`expense_evidence.py:676`). Settled by AC-44 **before anything else is built** | AC-44 |
| OPS-5 level-one path, no loosening of `_may_review` | Separate endpoints; `_may_review` untouched | AC-37 |
| OPS-6 manager's own proof fields | `alvoraa_mgr_proof_by/_on/_file` | AC-41, 62, 63 |
| OPS-7 server refuses clear without check, approve without HR's check | `levels.clear` and `levels.before_submit` | AC-42, 62 |
| OPS-8 never expose reason, file name, slow managers | See PRIV-2, 3, 4 | AC-78 to 81 |
| OPS-10 settings in Global Defaults through `set_org_setting` | As SEC-10 | AC-2 to 9 |
| OPS-11 blank versus 0 | Section 8.3 | AC-1, 5 |
| OPS-12, 13 no default, no backfill, no new hook entry | 8 fields added in `install_review_fields`, which already runs from `after_migrate` and `after_install`. The 3 new `doc_events` lines are not migration hooks | AC-82 |
| OPS-14 fresh-site test | Extend the existing fields test; see it fail with one field removed | AC-82 |
| OPS-15 cross-check on both saves | In `set_org_setting`, the only writer of these keys | AC-6 to 8, one real HTTP run |
| OPS-16 flat query count | Batch resolver (6.5), one preload per list | AC-85 |
| OPS-17 computed on read, nothing stored | `levels.may_act_from` | AC-11 |
| OPS-18 DTC copy rehearsal | A release task. **Needs a backup from you** | AC-84 |
| OPS-19 Desk skip recorded | `levels.before_submit` | AC-58 |
| OPS-20 release changes nothing | Both keys unset; no patch writes them (grep gate) | AC-89 |
| OPS-21 rollback is a setting | Stamped rows keep their rule; see 8.5 | AC-90 |
| OPS-22 two monitoring counts | Two documented read-only queries; neither names managers | AC-91 |
| OPS-23 server refusals as release gates | As SEC-3, 7, 8 and the explicit "HR only" stamp on bulk and held-day sends | AC-14, 34, 42, 62 |

## 6. The proposed approach

### 6.1 Which rung of the ladder, and why not a cheaper one

**Rung: customisation plus new code.** Custom fields, `doc_events` hooks, an `override_doctype_class` that already exists, two Global Defaults keys, and a small set of whitelisted methods. **No new DocType, no new app, no Workflow, no cache, no index, no background job.**

| Cheaper rung | Why it does not meet the requirement |
|---|---|
| Already there: Frappe Workflow on Attendance Request | The portal **refuses** any tenant Workflow (`_refuse_if_workflow_governs`, `:2174`). It broke Grace for five weeks (ALV-434). The brief drops it |
| Already there: `leave_approver` as the manager | The module never reads it (grep = 0). The founder chose `reports_to`. Count the mismatches on DTC before switch-on |
| Configuration only | The request has no field that says who cleared it, under which rule. Frappe has no setting for this |
| A notification to the manager, not a step | DTC will not accept that (brief kill criterion, cleared 14 Dec) |
| New DocType for the audit | The 8 fields on the request answer the audit question. A new DocType is the rung above and has no extra reason |

**One new module, `alvoraa_portal/alvoraa_portal/attendance_levels.py`.** It holds: the two readers, the live-manager resolver, the stamp, the guard, the gate, the one writer, the manager endpoints, the wording function and the manager and HR-group readers. It imports `attendance_correction` **inside functions**, as `attendance_proof.py` already does (`:214`), so there is no import loop.

Why a module and not edits in `attendance_correction.py`: (a) that file has a source test that fails on the text `ignore_permissions` anywhere (`tests/test_attendance_correction.py:1063`). The spec changes that test on purpose (AC-73). A new module keeps that pin intact and gets its own pin that allows exactly one function name; (b) the file is hot. **If you prefer the spec's route (everything in `attendance_correction.py`, the old test edited), I will do that. It costs one edited test and more merge risk.** (Q-C)

### 6.2 Settings

- **Two keys** (names proposed in the spec; a grep of `alvoraa_portal` and `hrms` for both found none, **proven**): `alvoraa_attendance_approval_rule`, `alvoraa_attendance_hr_wait_days`. Added to `ALLOWED_ORG_SETTINGS`. Saved only by `set_org_setting`.
- **Readers.** `approval_rule()`: unset or blank gives `unchanged`; one of the four gives itself; anything else gives `manager_then_hr` and one log line (Q-B). `hr_wait_days()`: **never `get_default(KEY) or 2`.** Unset or blank gives 2. A value outside 1 to 10 also gives 2 (fail to today's rule), because it cannot be written through the API.
- **Cross-check inside `set_org_setting`**, after the existing value check and before `set_default`, on three keys: the rule, the wait, and the employee filing window. It uses the window reader `employee_filing_window_days()` (`:1667`), which returns `None` for blank and `0` for "today only". Refusals use the prototype sentences with `frappe.throw` (a plain validation error, not the generic SEC-18 sentence).
- **Version row** for the two new keys on a real change only: same shape as `settings.py:712-722` (`doctype: Version, ref_doctype: DefaultValue, docname: key`, then `set_default`, then one commit). Six lines in `hr_api.py`; a second copy of an existing pattern, below the third-use line.
- **No cache work.** `frappe.db.get_default` reads a client cache that `set_default` clears (`defaults.py:173, 235-247`, read in a176-bench). **No invalidation to design.**

### 6.3 Fields, stamp, guard

- **8 custom fields** in `install_review_fields` (names as the spec, section 6.2), `read_only 1`, `no_copy 1`, **no `default`**. All reads go through `request_fields()` behind `has_column`.
- **Stamp (`before_insert`).** Order inside the function: clear all 8; read the tenant rule; stop if `unchanged`; decide "raised by the employee" as `doc.owner == Employee.user_id` (proven: Frappe sets `owner` at `set_user_and_timestamp`, line 475 of `document.py`, **before** `before_insert`, line 480, a176-bench); then stamp:
  - `hr_only`: "HR only" for every request.
  - `manager_then_hr`: employee-raised gives "Manager then HR". Everything else "HR only".
  - `manager_only`: employee-raised **and not a punch fix** gives "Manager only"; employee-raised punch fix gives "Manager then HR"; everything else "HR only".
  - This covers `raise_correction` (`:1343`), `punch_fix.send` (`punch_fix.py:808`), `raise_for_report` (`:2908`, owner is the manager, so HR only), `held_team.send_held` and `send_bulk` (through `raise_for_report`), Desk, REST and import.
- **Guard (`validate`).** One comparison against `get_doc_before_save` for the 8 fields, using `attendance_proof._same` for the datetime pair. A new document returns at once.

### 6.4 The live manager, the gate, and where counts and lists agree

- **`levels.live_manager(employee)`** gives `(login, name)` or `None`. Three queries for any number of people (the employee's `reports_to` and Active status, the manager's `user_id`, the User's `enabled`), memoised in the call cache under **its own key** so old `_manager_of` answers are never mixed with it.
- **Level context, once per list.** `_with_decide_flag` calls `levels.preload(rows)` once, which fills the call memo with: live managers, private files by request (`attendance_proof.private_files`, one query), the HR-exists check per company, and the working-day boundary for every row that needs it (6.5). `not_yours_yet` then reads the memo; for a single document (`decide`) the same code computes it for one row. The old memo key `(employee, creation[:10], owner)` is **widened with the request name for stamped rows**; today it would hand one request's answer to another (proven key at `:2106`).
- **The inbox row list is hard-coded** (`inbox_api.py:922-925`). It must read the same field list as `request_fields()`, or `not_yours_yet` sees an unstamped row there and the bell counts rows the page does not show (SEC-11, role lesson 2). One shared `levels.level_fields()` serves both.
- **`not_yours_yet` order** for a stamped manager row: raiser refusal (existing, first) then the levelled branch, then **return**. It never falls into the punch-fix clause or the legacy wait. An empty-rule or "HR only" row takes today's code path; for an "HR only" row the legacy manager wait is skipped, which is the intended "HR decides now".
- **`before_submit`** (`levels.before_submit`): empty rule or "HR only" returns at once. Otherwise: caller must hold an HR role, unless `doc.flags.level_one_approval` is set by `_approve_as_manager`; valid clear gives the clearer rule and HR's own proof check; no manager gives "No manager"; past N days gives "Not acted" and N; else "Skipped". The portal's `decide` writes the same outcome through the same writer **before** it submits (so `validate`'s guard is not tripped, and the Desk path reaches the same words).

### 6.5 Working-day boundary, flat

`_working_days_away` today asks the holiday list per employee. I split its last loop into `_walk(holidays, start, days, step)` (a pure function the old function calls, same answers) and add `levels.may_act_from_many(rows)`:

1. one read of `Employee.company` for the distinct employees (already in the row for most callers);
2. one read of `Holiday List Assignment` for employees **and** companies together, using the same where clause as `get_assigned_holiday_list` (`holiday_list.py:119-127`: assigned_to, `from_date <= as_on`, docstatus 1, latest first) and picking per employee in Python, falling back to the company;
3. one read of `Holiday` rows for the lists found, between the earliest and latest date;
4. `_walk` per row in Python.

That is **3 queries for any number of rows.** A **parity test** asserts the batch answer equals `hr_may_act_from` for a sample of employees, so the two cannot drift. If you would rather not have a second resolver, the alternative is "at most 4 queries per distinct employee past N days", which is **not flat** and breaks AC-85 (Q-D).

### 6.6 Manager endpoints (all POST, all `refuse()` on failure)

| Method | Does | Writes |
|---|---|---|
| `levels.manager_queue()` (GET read) | The manager's rows, slice 099 paging | nothing |
| `levels.verify_manager_proof(name)` | SEC-3 gates; exactly one private file; the server view log says the caller opened it after it was added | the three `alvoraa_mgr_proof_*` fields |
| `levels.clear(name)` | SEC-3 gates; proof gate (SEC-7); Workflow refusal | `mgr_step` "Cleared", by, on. `update_modified=False`. Status stays "Waiting" |
| `levels.decline(name, reason)` | SEC-3 gates; reason 1 to 140 characters, trimmed | `review_status` "Declined", `review_note`, `reviewed_by/_on`, `decided_as` "Manager", `mgr_step` "Declined", by, on. Stays a draft, as HR's decline does |
| `levels.approve(name)` | Manager only. SEC-3 and proof gates, then `_approve_as_manager` | Stamps capacity, `mgr_step` "Cleared", then `submit()` |

Each lock is `get_doc(..., for_update=True)` as `decide` does (`:2294`). **One writer function** `_write_step(doc, outcome, by, on, n)` does every write to the 8 fields. The portal and the Desk both reach it.

### 6.7 HR side

- `to_review`: read the whole waiting queue in HR scope, preload, drop stamped rows that are with a manager (they go to the group below), then cap what is left at `limit` before shaping and proof. For an `unchanged` tenant the result is identical to today.
- `levels.hr_groups()`: "With managers" (count plus the oldest 20, "Becomes yours on {date}" for those 20 only, by `may_act_from_many`) and "Declined by manager" (14 days by `alvoraa_mgr_step_on`, count plus 20, HR scope, **no** reason to a Shift Supervisor or other-branch HR). Both come from the same preloaded queue partitioned in Python, so **no new query per group**.
- The trail line per row comes from stored fields only, one function.

### 6.8 Employee, record, Home and the notice

- **Words.** One server function builds `{pill, line, kind}` for the nine situations in spec 6.5 and `_shape` adds it. `month`, `my_requests`, the Inbox "my requests" row (`inbox_api.py:1210`) and the held-day sheet read it. The five copies in `portal.js` and the one in `inbox_api` go. Empty-rule rows return today's words unchanged (`test_attendance_correction.py:695`).
- **Inbox row keys do not change.** `test_home_076.py:77` pins the exact key set of `attendance_fixes` and `my_requests`. I add **no key**, so that test is not edited. Only the value of `says` changes.
- **Manager rows in the shared part.** `_part_attendance_fixes` becomes available to a manager under a manager rule and returns the manager's rows with `can_decide: False`. Home and `next-inbox.js` then draw the row with no Approve button (`next-inbox.js:198-211`, **inferred, needs a DOM test**). If it still draws one, the one-line fix is in `next-inbox.js`. The Approvals page does the clearing.
- **Raise again.** `validate_request_overlap` for an ordinary request: query overlapping non-cancelled requests; if none is a draft with status "Withdrawn" or "Declined **by the manager**", call `super()` unchanged; otherwise run the same check without those two. HR-declined still blocks (`test_bulk_fix_096.py:176`). The punch-fix branch is not touched.
- **Notice.** `sheet_rows` adds `cleared_by` (full name) and `cleared_on` when `mgr_step` is "Cleared"; `rnSheetHtml` draws the line; one string in `hi.csv`; the fingerprint list `CONFIRMED_CONTENT` is not touched (AC-98).

## 7. Technical architecture

```mermaid
flowchart TB
  subgraph UI["Browser: portal.js, next-inbox.js (strings and rows only, no new asset)"]
    S1["S1 Org settings card: 4 radios + wait field"]
    S2["S2 Employee: form, status pill, Raise again, Take it back"]
    S3["S3 Manager: list, Open proof, Verify, Clear / Decline / Approve"]
    S4["S4 HR Approvals: decidable rows + 2 read-only groups"]
    S6["S6 Record lines"]
  end

  subgraph SET["hr_api.py (changed)"]
    SOS["set_org_setting<br/>2 new keys in ALLOWED_ORG_SETTINGS<br/>CROSS-CHECK vs employee filing window [SEC-10]<br/>Version row per real change"]
    GD[("Global Defaults<br/>rule + wait<br/>unset = unchanged / 2")]
  end

  subgraph LV["NEW attendance_levels.py"]
    RD["readers: approval_rule, hr_wait_days"]
    LM["live_manager (3 queries, any N) [SEC-3]"]
    MQ["manager_queue + hr_groups (one scoped reader) [SEC-11]"]
    EP["POST endpoints: verify_manager_proof, clear, decline, approve [SEC-3 G-1 G-2]"]
    WR["_write_step: the ONLY writer of the 8 fields (db_set, no modified bump)"]
    AM["_approve_as_manager: the ONE ignore_permissions [SEC-13 G-6]"]
    WD["wording(): one source of pill + line"]
    BT["may_act_from_many: 3 queries, shares _walk [OPS-16]"]
  end

  subgraph AC["attendance_correction.py (changed, small)"]
    NY["not_yours_yet: NEW levelled branch before the punch-fix clause [SEC-4 G-3]"]
    DG["decide_gates (unchanged) / decide: stamp outcome via WR"]
    WF["_with_decide_flag: preload once, widened memo key"]
    TR["to_review: partition first, cap after"]
    SH["_shape: words, strips manager proof fields [PRIV-4]"]
    IF["install_review_fields: +8 fields, no default"]
  end

  subgraph DOC["Attendance Request document: hooks.py (+3 lines)"]
    BI["before_insert: stamp_rule [SEC-1] writes rule, clears the other 7"]
    VG["validate: guard_fields [SEC-2] (before guard_proof_fields, which stays last)"]
    BS["before_submit: levels gate [SEC-5 G-7, SEC-6 G-5, SEC-8]<br/>runs before require_proof + punch_fix.before_submit"]
    OV["override validate_request_overlap: raise again"]
  end

  subgraph PR["attendance_proof.py (one clause)"]
    AV["approve_verified: HR's own verification on a cleared row [SEC-8]"]
    VP["verify_proof: unchanged (HR only)"]
  end

  subgraph OTH["Other readers"]
    IB["inbox_api._part_attendance_fixes: shared field list, manager branch, can_decide False"]
    RN["register_notice.sheet_rows: 'Cleared by' line (US-19)"]
  end

  DB[("tabAttendance Request<br/>8 new columns, empty on old rows<br/>= today's rule")]
  FL[("File (private) + Alvoraa Photo Access Log<br/>open_evidence, view log")]

  S1 --> SOS --> GD
  S2 -->|raise_correction / punch_fix.send| BI
  S3 --> MQ
  S3 --> EP
  S4 --> TR
  S4 --> MQ
  EP --> WR --> DB
  EP --> AM --> BS
  EP -->|reads| FL
  BI --> DB
  VG -.refuses hand edits from REST, Desk, import.-> DB
  S4 -->|decide / approve_verified| DG --> NY
  DG --> BS
  AV --> DG
  NY --> LM
  NY --> BT
  WF --> NY
  IB --> WF
  RD --> NY
  RD --> BI
  GD --> RD
  RN -->|reads| DB
  WD --> SH
  SH --> S2
  SH --> S6
  Desk["Desk / REST / import submit"] --> BS
```

**Where each guard sits**

| Guard | Sits in | Doors it covers | Fails how |
|---|---|---|---|
| Stamp (G-0, SEC-1) | `before_insert` hook | portal raise, punch-fix send, `raise_for_report`, held-day sends, Desk, REST, import, stock HRMS app | Never refuses. Overwrites what the caller sent |
| Field guard (SEC-2) | `validate` hook, before `guard_proof_fields` | REST `PUT`, Desk save, import update | `refuse()` plus one security-log line |
| Level-one gate (G-1, G-2, SEC-3, SEC-7) | first lines of each manager endpoint | the four POST endpoints | `refuse()` with the out-of-scope sentence for any unknown name |
| HR turn (G-3, SEC-4) | `not_yours_yet`, reached by `decide_gates` | `decide`, `verify_proof` (HR), `approve_verified` | `PermissionError` with a sentence naming the manager and the date |
| Submit gate (G-5, G-7, SEC-5, 6, 8) | `before_submit` hook | portal, bulk, Desk, REST, import, **and** Manager only | `refuse()` |
| Settings cross-check (SEC-10) | inside `set_org_setting`, before `set_default` | the only writer of the three keys | plain validation error naming the other field; nothing stored |
| Workflow refusal (SEC-12, ALV-434) | start of clear, decline, approve | all three | the existing sentence |
| Overlap loosening | override class `validate_request_overlap` | raise again only | stock error |

## 8. Trade-offs, side effects, risks

### 8.1 The main trade-off

**Derive the state when read, or store it.** I derive: a clear is valid by comparing `modified` to the clear time and the file set to what was checked; the wait date is computed from the raise date and the live wait setting; the wording is built from stored facts. The cost is a batch resolver and a preload step (6.4, 6.5). The gain: nothing to reset by hand, nothing to migrate, a changed setting moves only dates and touches no request row (OPS-17, AC-11). The alternative, storing the wait date or a "valid" flag, needs a bulk write on every settings save and a hand reset on every edit. I rejected it.

### 8.2 Cache and hook side effects

| Item | Effect |
|---|---|
| New cache | **None.** No cache, no index, no job (AC-88). The only cache involved is Frappe's own defaults cache, cleared by `set_default` |
| Call memo (`once`) | New keys with their own names. The memo lives for one call, so nothing outlives a request |
| `before_insert` order | Runs with `stamp_proof_required` and `prepare_half_day_correction`; neither reads the new fields |
| `validate` order | The new guard goes before `guard_proof_fields`; the proof guard stays last (`hooks.py:294-295`, proven) |
| `before_submit` order | After `refuse_own_submit`, `refuse_raiser_submit`, `refuse_outside_company`; before `require_proof_before_approval`, `punch_fix.before_submit`, `note_held_day`. **`note_held_day` throws a plain sentence on an ordinary request for a Held day (`held_day.py:538-542`), so a Manager only approval of that request fails with words, not a stack.** Worth one test |
| `on_submit` | `attendance_correction.on_submit` stamps "Approved" only if not already. The Manager only path stamps first, so "decided by" is the manager |
| `db_set` without `modified` | By design, as slice 103. A spurious void (some other writer that does bump `modified`) only returns a request to the manager, **never** to HR. Not checked: whether any writer after raise bumps `modified`; the spec asks me to confirm |
| `punch_fix.seen_token` | Reads `modified`; the clear does not move it, so HR's approval token is not made stale by a clear (AC-101) |
| `on_cancel` | Unchanged. A Manager-only approval cancelled from Desk writes "Declined" as every approval does |
| HRMS stock app (`hrms/api`, `hrms/frontend`) | Creates requests through the same insert; stamped. Not checked in a browser |

### 8.3 The blank-versus-0 trap, in every place it can bite

1. **The wait reader**: `or 2` would be wrong in principle; mine tests `is None` first.
2. **The window cross-check**: `employee_filing_window_days()` returns `None` (no limit) or `0` (today only). **`if window and wait > window` would let 0 through as "no limit".** I write `window is not None`. A test with window 0 under a manager rule must fail if that line is changed to a truthiness test.
3. **`set_org_setting` blank special case** (`hr_api.py:3671`) lists the two existing window keys. The new keys are not added to it, so blank and 0 are refused for the wait and blank is refused for the rule.
4. **`alvoraa_mgr_wait_days` is an Int**, and a Frappe Int column holds 0, not NULL (*inferred*: `schema.py:154` fills a not-null default per field type). N is always 1 or more; 0 reads as "not recorded".
5. **Select fields** read back as `None` or `""`; every reader treats both as empty.
6. **`get_org_setting`** returns `None` when unset; the screen must show "Unchanged" and 2, not a blank.

### 8.4 Shared doctype risk

Attendance Request is shared with the stock HRMS app, 23 Alvoraa files, held days, punch fixes, payroll rules, the monthly notice and an export. The new columns are empty on every old row; every new read is behind `has_column`; the new hooks return first on an empty rule; the only changes to stock behaviour are the overlap rule (two cases) and the new `before_submit`. **Risk: the overlap loosening is the only change visible to a tenant with the rule `unchanged`.** It lets an employee raise a day again after **withdrawing**, which stock refuses today (spec 0.2). It does not change a tenant's pay. I list it so you can say if it should wait until a rule is on (Q-H).

### 8.5 In-flight rows

- Rows raised before release or while the rule is `unchanged` are empty-rule for ever: today's route, today's words, no "Cleared by" line (AC-16, 84).
- Switching on does not touch a waiting row. HR keeps deciding old waiting rows as today, mixed in the same list as new ones.
- **Switching off**: stamped rows keep their rule (AC-90). So a manager-stamped row may still be waiting after you switch off. AC-32 says the manager sees "no attendance-fix group" when the rule is off. I show the group whenever a stamped row is still waiting, because the stamp is the truth. Otherwise the manager cannot clear a row that HR also cannot decide for N days. (Q-E)
- HR reading old and new rows together: each row carries its own trail line; the empty-rule rows keep "Waiting for HR".

### 8.6 What could go wrong on a real month-end (DTC, Dec)

About 154 odd-punch days in December (memory, 12 Dec; not checked) now wait on a manager who may never open the portal. HR steps in after N working days; N can be 1 to 10. Monitoring: AC-91 (two counts, no manager names). Held pay in a payroll run **does not exist at DTC yet**. Not a code risk. A timing risk to tell you before switch-on.

## 9. Test strategy and build order

**Tests the test engineer owns** (I write the pin test for each thing I change; the full set is theirs):

| New file | Covers |
|---|---|
| `tests/test_levels_177.py` | stamp for every door, field guard, live manager matrix (skip-level, former, Left-with-login, self, raiser), clear / decline / verify / approve gates, same-person rule, Desk skip, valid-clear derivation (three void triggers), settings cross-checks, blank-vs-0, `not_yours_yet` ahead of the punch-fix clause, Shift Supervisor refused, Workflow refusal, nothing written on any refusal |
| `tests/test_levels_177_counts.py` | query count for 5 vs 200 rows on the HR page, the bell, the manager list (1 vs 400); parity of `may_act_from_many` with `hr_may_act_from` |
| `tests/test_levels_177_http.py` | real HTTP as colleague, skip-level, other-branch HR, Shift Supervisor: no reason text; security-log line **read from the file** |
| `tests/portal_levels_177_test.js` (DOM) | the nine pills, the four button pairs, manager row with no Approve (Home and next-inbox), radios and wait field, 360 px |
| existing | the 14 suites in AC-86, `test_home_076.py`, `test_register_notice_088.py` unedited |

**Order (risk first, thin vertical slice first):**

0. **Two spike tests, before any other code** (they settle the two unknowns): **AC-44** (can an Employee-role manager open a direct report's proof through `open_evidence`), and **AC-70's mechanism** (does `flags.ignore_permissions = True; submit()` by an Employee-role user write the corrected Attendance and run every `before_submit` hook). If either fails, **I stop and tell you.** The fix for AC-44 is a scope check for direct reports, never a wider role.
1. Fields, readers, settings and cross-check (US-1), fresh-site test (OPS-14). Smallest, proves migrate safety.
2. Resolver, stamp, guard (US-2).
3. HR gate: `not_yours_yet`, `before_submit`, `decided_as`, preload, batch boundary (US-9, 10, 11, 17), with fixture rows.
4. Manager endpoints and list: clear, decline, verify (US-4, 5, 6, 7). **First vertical slice complete here:** employee raises, manager clears, HR approves, for one ordinary request.
5. Employee words, raise again, record lines (US-3, 14, 12, 15, 16).
6. HR page groups, inbox part (US-8).
7. Manager only (US-13), the one permission-skip.
8. Portal screens as drawn in prototype-v2 (S1 to S6), DOM tests.
9. Notice line (US-19, if you say yes), Hindi strings.
10. Release safety (US-18): counts, rehearsal on a DTC copy (**needs your backup**), the two monitoring queries.

## 10. What I will not do

No code before your approval. No push, no deploy, no `docker cp`, no `bench migrate`, `clear-cache` or `build` without asking. **The build needs its own stack** (the shared bench mounts stale main: memory), and bringing it up and running `bench migrate` on its own test site needs your word at that point. I will add the work-board row after you approve.

## 11. Where I differ from the spec, and what I need from you

Each has a default. None blocks the first step of the build.

| # | Point | My default (used unless you say otherwise) |
|---|---|---|
| Q-A | Employee's replacement of a time HR filed (`punch_fix._replacement`, `punch_fix.py:1646`): manager first? | **HR only**, as `stamp_proof_required` already treats it. HR started the matter; sending it to the manager first makes HR's own fix wait on a manager |
| Q-B | An unknown non-blank stored rule value | **`manager_then_hr` plus a log line** (SEC-1, AC-20). Blank or unset is `unchanged`. OPS-11 and spec 6.1 say "any other value is unchanged": I read that as blank only |
| Q-C | New module vs the spec's "no new file" (AC-88) and "edit the pin test" (AC-73) | **New module** `attendance_levels.py`; the existing source test stays unedited; a new one pins the single permission-skip name |
| Q-D | Flat query count (AC-85): a batch holiday resolver, with a parity test | **Build the batch resolver.** The spec's own wording cannot be met otherwise |
| Q-E | After switching the rule off, in-flight stamped rows | **Manager still sees them** while any are waiting (the stamp is the truth). AC-32's empty text is shown only when none are waiting |
| Q-F | AC-31 "a manager who raised a request for a report of their own ... Not yours to clear": `raise_for_report` stamps "HR only", so no such row can be levelled. The prototype's row is the **manager's own** waiting request | **Show the manager's own levelled waiting request** in the quiet group. Say if you meant something else |
| Q-G | US-19 prints on no real row until OQ-11 is revisited (0.7) | **Build as approved** (about 13 lines), test on a hand-made row, and do not film it. Or defer it: your call |
| Q-H | Overlap loosening shows on a tenant with the rule `unchanged` (8.4) | **Ship as the spec says** (OQ-2 decided). It is small and reversible |
| Q-I | Is anyone else working in `attendance_correction.py`, `portal.js`, `hooks.py` today? | The board is stale; **I need your answer** |

**What I did not disagree with and checked:** the 14 Dec decisions (OQ-1 to OQ-11) are built as written, apart from the two sentences above that the spec contradicts itself on (Q-B) or leaves open (Q-A). No spec point was reversed.

## 12. Subtract pass

Removed from my own first draft, and what I kept off the list:

- **A second batch resolver for the manager's list.** The manager list is one join, so it needs none. Only the HR side uses the boundary batch.
- **A stored "valid" or "wait date" field.** Both are derived.
- **A new DocType for the audit, a new part in the inbox, a bell for a decline, any email.** None.
- **A rate limit on the new endpoints.** `decide` has none, and no measurement asks for one.
- **A refactor of `_manager_of`.** Left alone on purpose; old rows keep their meaning.
- **A permlevel on the new fields.** It resets silently (memory) and the validate guard is loud.

**What I removed:** the three items above that I would otherwise have built. **What I am least sure is the smallest:** the batch boundary resolver (about 30 lines and a parity test). Its only reason is AC-85. If you relax AC-85, it goes.

## 13. Not checked

- Anything on DTC or any live tenant (counts of Left managers, `reports_to` vs `leave_approver`, the 149 November requests, the window value DTC has set).
- Whether an Employee-role manager can open a report's proof (AC-44) and whether the manager's `submit()` with the skip flag writes the Attendance (AC-70). Both are spike tests.
- Whether `next-inbox.js` really draws no button on a row with `can_decide: false` (read at `:198-211`, not run).
- Whether any other writer bumps `modified` after a request is raised.
- The live Frappe version on the build stack (CI pins v16.35.0; I read a176-bench, also v16.35.0).
- Hindi wording, the HRMS stock app in a browser, the 2 MB log rotation, `compliance-feature-map.md`.

## Strategy gate — founder decision, 14 Dec 2026

**Approved** ("approve, go with your recommendations"). This approves the implementation on the local instance only. It does not approve any push or deploy.

1. "Raise again" after a withdrawal also shows on tenants with the rule off (Q-H): accepted.
2. Slice 176 vs 177 order: whichever is ready first lands first; never both pushed to dev in the same hour; the second rebases and re-reads the hooks order and `test_home_076.py`.
3. One own build stack and `bench migrate` on its own local test site: approved, with OPS conditions (check `docker stats` first, one stack, never the full suite, stop the containers afterwards). No other deploy command is approved.
4. DTC backup for the rehearsal: a release task, later.
Q-A..Q-F: the engineer's defaults in section 11 stand (DevOps agreed in §4).
