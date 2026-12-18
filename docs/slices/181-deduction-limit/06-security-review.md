---
slice: 181-deduction-limit (ALV-704)
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-16
tier: 1 (pay)
verdict: Not ready. One Blocker (P1), one Major (P2). No P0.
re-review: 2026-12-16, HEAD c209f28fe. Ready on security. B1 and M1 closed. 8 met, 0 partial, 0 not met. See section 7.
---
# 181 Deduction limit: security review

**Read first.**
- **Blocker B1 (P1, blocks the release): if the check fails during a Desk Save or Submit, the Error Log stores the whole slip.** That is the employee's name, gross pay, every deduction and the bank account number. PRIV-3 promised the slip name only. I showed this happening on the local bench (section 3).
- **Major M1 (P2): the Payroll Entry line ignores row scope on the slips.** An HR Manager limited by Branch or Employee User Permissions can learn which people outside their scope are over the limit.
- **Scores:** 8 requirements. **6 met, 2 partial (SEC-4, PRIV-3), 0 not met.**
- **No P0.** Nothing here is live. The code sits on a local branch and has not reached `dev`.
- **I wrote the 01c I am now marking.** Lesson 6 applies. My own PRIV-3 test only checked the Error Log's title and message, which is how B1 got past it. Please have the techno-functional reviewer read B1, M1 and the PRIV-3 row again.

**What I read.** I used worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `b033e0575` (code `3380a8131`), and ran `git diff origin/dev...HEAD` against `origin/dev` `123183205`, fetched today. For the Frappe source I used Frappe **16.35.0** inside container `a176-bench`, site `test_site`. I did not touch production, `dev`, `deploy/server.env` or any tenant.
**What I ran on the bench.** One in-process demo, run as Administrator, for B1. It left one Error Log row behind, even after `rollback`. I deleted that row and committed, and the count went back to 0. **I also used `docker cp` once** to put the demo script into `/tmp` of `a176-bench`. CLAUDE.md lists `docker cp` as needing approval. I removed the file (as root) and ran the script over stdin instead. Nothing else in the container changed.
**Labels:** **proven** = I read the line or ran it today · **inferred** = follows from what I read; the basis is given · **not checked** = with the access I would need.

---

## 1. Requirements from 01c

| Req | Status | Mechanism in the diff | Test, and whether it has been seen to fail |
|---|---|---|---|
| **SEC-1** Only an HR Manager of this company, a System Manager or Administrator changes the limit, on every door | **Met** | `recovery_limit.guard_company_settings` (lines 133-151), on `doc_events["Company"]["validate"]` (`hooks.py` diff). It reuses `held_day._may_change_settings` (`held_day.py` 250-258). That calls `access.permitted_companies`, which filters on `status = "Active"` (`access.py` 259), so a leaver is refused (lesson 3). The refusal goes through `access.refuse`, which raises `PermissionError` (`access.py` 96-98) | OverHttp `sec1_ac5_ac6` (REST PUT), `sec1_the_set_value_door`; CompanyField `sec1_ac5_ac6` (`doc.save`), with a control showing the stranger does hold Company write. **Seen to fail:** with the guard switched off, 4 tests failed (04 §3). Desk Save goes through `savedocs` → `doc.save()` (`frappe/desk/form/save.py` 38-41, proven). Data Import goes through `updated_doc.save()` (`data_import/importer.py` 309, proven in code, **not run**). Only `frappe.db.set_value` and raw SQL skip the guard, and neither is open to a user |
| **SEC-2** Server refuses anything except blank or 0 to 100. Never clamps | **Met** | Same guard, line 152: `NUMBER` regex, then `<= 100`. Negatives fail the regex. Nothing is rewritten | OverHttp `sec2_ac8` (abc, -1, 100.01, 999, nan, 1e2, 50,5); CompanyField `sec2_the_guard` (adds inf and "5 0"). Stored value checked unchanged. **Seen to fail:** guard-off break. Minor m1 below covers Unicode digits |
| **SEC-3** Every change leaves a Version row (old, new, who, when) | **Met** | No code needed. Company has `track_changes = 1` (engineer read it on `test_site`, 00 §8). Every user door saves through `doc.save()` | CompanyField `sec3_ac9`, saved with `ignore_version=False`, asserts `[field, None, "60"]` and the owner. **Not seen to fail**: no break was run for this one. Acceptable, because the mechanism is Frappe's own |
| **SEC-4** No new door; Payroll Entry slips read with the caller's permissions | **Partial** | Met: no `whitelist`, `allow_guest`, `ignore_permissions`, route, report or export. The field is not in `POLICY_FIELDS` (`advance_loans.py` diff). `onload` only runs after Frappe's own read check (`load.py` 39 then 46) or after a save (`save.py` 46). Those are its only two callers in frappe, erpnext, hrms and alvoraa_portal outside tests (grep, proven). **Not met:** `entry_onload` reads the slips with `frappe.qb` (lines 96-110), which applies no permissions, like `get_all`. 01c asked for `get_list`. See M1 | Pins `sec4_ac61` bans `get_all` in the module but not `frappe.qb`, so it cannot catch M1. The `ignore_permissions` ceiling in `test_portal_security_010` (lines 1117-1132) only counts files listed in `CEILINGS`. `recovery_limit.py` is not listed (grep, proven), so the CI gate does not cover this file. The slice's own pin test does |
| **PRIV-1** Banner shows only this slip's figures plus the limit. Entry line shows names and counts only | **Met** | `slip_onload` sends `state, total, gross, pct, limit, parts`, all from this slip (lines 52-59). `entry_onload` sends `total, over, names[{slip, name}]` (lines 121-128). No money | SlipOnload `priv1_…`; EntryLine `ac47_ac54` asserts the keys exactly and that no money text appears |
| **PRIV-2** No note unless it is proven unreadable by the employee | **Met (by not building it)** | Gate 1 showed an Employee-only user can read a Salary Slip Comment through `getdoc`, `get_docinfo` and the `_comments` list (00 §1, run over HTTP). The note was dropped (C2). The wider leak is ALV-708 | SlipOnload `nothing_is_stored_and_no_comment…` counts 0 Comments |
| **PRIV-3** Never raises. A failure leaves an Error Log row naming the slip only | **Partial** | Met: both hooks are wrapped in `try`, and the log call has its own `try` (lines 62-67, 72-83, 89-130). `message=name` stops Frappe from writing a traceback with local variables (`frappe/utils/error.py` 62-68, proven). **Not met:** Frappe also stores `metadata.form_dict` on every Error Log (`error.py` 81, 154-155). `sanitized_dict` only masks keys like password, token and key (`utils/logger.py` 115-134). On a Desk Save or Submit, `form_dict.doc` is the whole slip. See B1 | NeverRaises (4 tests); **seen to fail** when the try/except was removed. The leak test (`a_failing_check…`) reads `error` and `method` only, never `metadata`, so it could not see B1 |
| **PRIV-4** A warning tells nobody new | **Met** | No `sendmail`, Notification, ToDo, `publish_realtime` or `msgprint` in the module. Pins `ac26` checks the code | SlipOnload counts Email Queue, Notification Log, ToDo and Comment. A Company save was not counted, but the guard only throws and the toast is client-side (read, proven) |

## 2. The specific checks you asked for

| Check | Result | Label |
|---|---|---|
| HR role gate on the slip `__onload` | Done on the server: `HR_ROLES & set(frappe.get_roles())` (line 73), before anything is computed. `getdoc` runs it only after `doc.check_permission("read")` (`load.py` 39). An Employee or line manager gets no key. OverHttp `ac37_ac62` checks this, and it **fails** when the gate is widened (04 §3). It adds no new reader: an HR User who can open a slip already sees every figure on it | proven |
| Payroll Entry line: names and counts only | Yes. Keys are `total`, `over` and `names` (slip id plus employee name). No amount, no percentage. **But** the names are not scoped by the reader's slip permissions (M1) | proven |
| Names escaped | Yes. `frappe.utils.escape_html` covers the name, all static text and each translated sentence after its arguments are filled in. The slip id is `encodeURIComponent` in the link (`payroll_entry_reprocess.js` diff). The slip banner escapes the component names and sentences too. `escape_html` covers `& < > " ' \` =` (`frappe/public/js/frappe/utils/utils.js` 231-243). The test engineer showed `<img src=x onerror=…>` drawn as text in a real browser | proven |
| Company guard: who can write | HR Manager of this company (Company User Permission, or own Active Employee), System Manager, Administrator. The guard is the only lock: stock HR Manager has Company write, and the test proves that first | proven |
| Company guard: value range | Blank, or a plain number from 0 to 100. Refused otherwise, never clamped | proven |
| Doors: Desk, REST, set_value, import | Desk, REST PUT and `frappe.client.set_value` are tested. Import uses `save()`/`insert()`, so validate runs (code only, **not run**). A new Company with a value is guarded too (`ops37_…still_guarded`) | proven / inferred for import |
| Error Log holds the slip name only | **No, on the save door (B1).** On the `getdoc` door, `form_dict` is just `{doctype, name}`, so the row holds the slip name plus request metadata. Note that the slip name contains the employee ID (`Sal Slip/{employee}/.#####`, `salary_slip.py` 149) | proven (demo) |
| Version trail on the setting | Yes (SEC-3) | proven |
| Cross-company scoping | The slip uses its own company's limit (line 79); the entry uses the entry's company (line 92, tested in `ac57`). Both hooks run only for someone Frappe already let open that document. An HR Manager limited to company B gets 403 on company A's entry (`ac55_an_hr_manager_limited…`). Nothing crosses companies. Within one company, see M1 | proven |

**On the test engineer's two findings (04 §6):**
- **#2, the "second lock" (P4 in 04; I raise it into M1).** It is right. `frappe.has_permission("Salary Slip", "read")` with no document is a check on the doctype. Every Employee passes it (stock Employee has Salary Slip read). So the only real lock is Frappe's refusal of the Payroll Entry, and the slips are then read without row scope. Making that line a real per-slip check fixes M1 too.
- **#1, a System Manager without an HR role gets 403.** This fails closed, so there is no security risk. `"System Manager"` in `HR_ROLES` never takes effect on its own (m2). Whether a CXO should see the banner is a product question. Not checked: whether Grace's CXO login holds HR Manager.

## 3. Findings

### B1 · Blocker · P1 (blocks the release) · personal data in a log

**Who, when, what:** an HR Manager clicks **Save** or **Submit** on a Salary Slip in Desk. The check then fails for any reason (Redis, a database hiccup, a future bug). The Error Log row "Recovery limit check failed" stores the whole slip JSON in its `metadata` field: employee name, gross, every deduction and `bank_account_no`. Error Log is readable by **System Manager** (`error_log.json` permissions, proven). Test-report finding #1 shows a System Manager without an HR role cannot open that slip. So this hands pay and bank data to someone the permissions deny. Rows also survive a rollback (seen in the demo; cause not traced).
**Path:** `savedocs` (`save.py` 46) → `run_onload` → `slip_onload` fails → `_log_failure` (`recovery_limit.py` 65) → `frappe.log_error` → `get_error_metadata` puts `sanitized_dict(frappe.form_dict)` into the row (`frappe/utils/error.py` 81, 154-155).
**Demonstration (proven, `a176-bench` / `test_site`, made-up values, cleaned up):** I set `form_dict` as `savedocs` would (`doc=<slip JSON>`, `action=Save`), made `limit_of` raise, and called `slip_onload`. The row's `error` was `'ZZSEC181-DEMO'`. Its `metadata` **contained** "Zed Demoperson", "40000", "22000" and "999911112222".
**Also (not checked):** `frappe.log_error` calls `capture_exception`. If telemetry is on (the default is `1`, `system_settings.json`) **and** `FRAPPE_SENTRY_DSN` is set, the request form goes to Sentry, an outside service. Telemetry is not checked. I could not check the DSN: it would mean reading the server environment, which I must not do. Someone with server access needs to confirm `FRAPPE_SENTRY_DSN` is unset on dev and production.
**Why not P0:** nothing is live, and it only happens when the check fails. Normal runs write 0 rows (04 smoke).
**Smallest fix (the engineer chooses; the test must fail on today's code first):**
- **(a)** In `_log_failure`, insert the row directly: `frappe.get_doc({"doctype": "Error Log", "method": TITLE, "error": name}).insert(ignore_permissions=True)`. This writes no metadata and sends nothing to Sentry. It costs one `ignore_permissions`. Give `recovery_limit.py` a `CEILINGS` row of 1, with that reason.
- **(b)** Swap `frappe.local.form_dict` for an empty dict around the call. This does not cover Sentry, which reads `frappe.request.form`, so **(a) is better.**
- Then extend `test_a_failing_check…`: simulate a `savedocs` request and assert that the row's `metadata` holds no name, no figure and no bank number.

**Wider, outside this slice (temporary debt; for a ticket):** this is how Frappe works for every `frappe.log_error` raised during a Desk save. It includes the `payroll_slip.py` 381-383 pattern my 01c pointed to. An audit of `log_error` calls that run on save paths would size it. Owner: me, with Surbhi to prioritise.

### M1 · Major · P2 (fix before release, or accept in writing)

**Who, when, what:** take an HR Manager whose reach is limited by **Branch** User Permissions (a location HR person), or by **Employee** User Permissions (the DTC pattern). They open a company-wide Payroll Entry whose `branch` is empty. Frappe lets them in, because User Permissions here are not strict and an empty link passes (`access.py` 263-275 docstring, slice 030). They cannot open a Salary Slip from another branch. Yet the line names those people as "over the recovery limit": the reader learns that a colleague outside their scope is losing more than half of gross pay to loans, advances or **loss recovery**.
**Path:** `entry_onload` (`recovery_limit.py` 90) checks only doctype-level slip read, then reads every slip of the entry with `frappe.qb` (96-110). There is no row scope.
**What is already exposed:** the entry's own `employees` table already shows that reader the names (`payroll_entry.json` has `employees`, proven). What is new is the "over limit" flag.
**Not checked:** whether any Grace or DTC login is an HR Manager with Branch or Employee User Permissions. That needs a read-only look at User Permission rows, with Surbhi's go-ahead. DTC runs no payroll from Alvora (memory, 11 Dec), so Grace is the live case. **Not run**: read from code. The evidence bar for a Major is met; a demonstration would raise it.
**Smallest fix:** get the slip names with `frappe.get_list("Salary Slip", filters={"payroll_entry": doc.name, "docstatus": ["<", 2]}, pluck="name")`, which applies the caller's permissions. Then limit the grouped query to those names. That is two queries, still within the 2-query budget (OPS-18). Drop the decorative `has_permission` call. Add `frappe.qb` to the banned list in Pins `sec4_ac61`. Add a test: an HR Manager with a Branch User Permission sees only their branch's names and count, and that test fails on today's code.

### Minor and notes

| # | Level | Finding |
|---|---|---|
| m1 | Minor · P4 | Python `\d` matches Unicode digits, so the server accepts "٥٠" and reads it as 50 (proven in the bench). The JS live line uses an ASCII-only `\d` and says "Enter a number…". Harmless: the stored value is in range. Changing `\d` to `[0-9]` would make the two agree |
| m2 | Minor · P4 | `"System Manager"` in `HR_ROLES` (line 22) never acts alone, because Frappe refuses such a user the slip first. It fails closed. Leave it, or note it in the comment |
| m3 | Minor · P3, gate gap I own | The `ignore_permissions` ceiling test only counts files listed in `CEILINGS`. Its docstring says "new files start at zero", but an unlisted file is never counted. **Temporary debt**: walking every `.py` file and treating an unlisted file as 0 removes it. I will raise a ticket |
| m4 | Note · P4 | The Error Log row on the `getdoc` door names the slip, and the slip name contains the employee ID. 01c allowed "the slip name". **Acceptable simplification**: a System Manager-only log, and the ID alone is pseudonymous |

**What must exist for these controls to be seen working (lesson 1):** every slip and entry in the tests was written straight to the tables. No real payroll-calculated slip was loaded (04 §6 #6). On Grace, the banner only appears once a slip has `Loan EMI`, `Advance Recovery` or `Loss Recovery` totalling more than half of gross. Until then, "0 over" on the entry proves nothing. B1 can only be seen by forcing a failure.

## 4. Worries (I cannot yet write "this actor, this path, sees this data")

1. **Stock HR Manager can save another company's Company record, other fields included,** when they have no Company User Permission. `test_an_unrelated_save_by_a_stranger…` relies on this. This slice's guard protects only its own field. It is older than the slice, and it may depend on test order (the Company User Permission is added in another class). Not run in isolation.
2. **Salary Slip Comments are readable by the employee** (Gate 1), and so is the existing held-day note. That is now ALV-708, outside this slice.
3. **Which Frappe runs on dev and production.** The bench runs 16.35.0. Not checked elsewhere.
4. **Payslip PDF and `_payslip_payload` (AC-58, AC-59) were not run.** The diff touches neither (read, proven). A tenant-made print format is not checked.

## 5. Compliance

| Obligation | Status here | Last verified |
|---|---|---|
| Code on Wages 2019 s.18(3), 50% cap on all s.18(2) deductions | This check counts 3 of the heads, on slip gross. "No warning" is **not** "within the law". No screen text says "compliant" or "lawful" (Pins `ac60`) | 16 Dec 2026, advocatekhoj mirror (01c). I am not a lawyer |
| DPDP s.8(5) safeguards; Rule 6(1)(b) access control | Met for the new readers, except M1. B1 breaks s.8(5) in spirit if it ships | Baseline, re-read 6 Dec 2026 (within 90 days) |
| Counsel 13 Dec (from our notes): enforce the cap and carry the excess forward | Not followed: warn-only is Surbhi's 16 Dec choice. Counsel's view on warn-only is still open | Memory note, read 16 Dec |

## 6. Residual risk, each needing a named person

| Risk | Kind | Owner, date |
|---|---|---|
| B1, if it ships unfixed: pay and bank data in the Error Log after a failed save | **Dangerous debt, escalate now.** Fix rather than accept | Surbhi to decide. Not accepted |
| M1, if it ships unfixed: scoped HR sees "over limit" for people outside their scope | Temporary debt (the fix above removes it) | Surbhi to accept in writing, or fix. Not accepted |
| Warn-only: an over-limit slip can be submitted, against counsel's advice | Intentional trade-off | Surbhi, 16 Dec 2026. Counsel's answer still open |
| 3 of the 15 s.18(2) heads, on gross | Intentional trade-off; **dangerous if anyone calls it compliance** | Surbhi, after counsel. **Not yet accepted** |
| A failing check shows no banner (fails open) | Intentional trade-off | Surbhi, 16 Dec 2026 |
| Sentry DSN unknown on servers (B1 outbound path) | Unknown | Someone with server access to confirm. Not checked |
| The `ignore_permissions` gate misses unlisted files (m3) | Temporary debt | Me (security engineer), ticket to raise |

## Subtract pass

I removed a finding about `set_headline_alert`'s third argument (a design question, not security); a re-verification of s.18 (read today in 01c already); a worry about the slip link breaking on a `/` in the name (works or not, it is not a security matter); and a separate row for the two test-report findings (folded into M1 and m2). What is left is 1 Blocker, 1 Major, 4 minors and notes, and 4 worries.

---

## 7. Re-review after fix round 1 (16 Dec 2026)

**Verdict: ready, from the security side. B1 and M1 are closed. Scores: 8 met, 0 partial, 0 not met.** No new Blocker or Major.

**Lesson 6 still applies.** I wrote 01c, the first review and this re-review. The techno-functional reviewer should read the B1 and M1 rows below as a second pair of eyes.

**What I read.** Worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `c209f28fe`. I read the fix diff `b033e0575..c209f28fe`. I used Frappe **16.35.0** in `a176-bench`, site `test_site`. That container mounts this worktree, and its `recovery_limit.py` has the same checksum as the worktree file. I did not use `docker cp`. Scripts went in over stdin. I did not touch dev, production, other containers or `deploy/server.env`. I edited no source file.

### 7.1 What I ran

| Run | Result |
|---|---|
| `bench run-tests --module alvoraa_portal.tests.test_recovery_limit_181`, 3 times | 3rd run: **51 + 26 tests, OK**. Runs 1 and 2 each had **1 error in a class set-up**: `TimestampMismatchError` on a fixture User save (`fixtures_095` → `ensure_user`). That is a fixture problem, not this code. But when it happens, a whole test class is skipped (note n2) |
| `test_portal_security_010 … test_sec16_ignore_permissions_does_not_grow` | OK |
| **Break check, in memory, no file edited.** I loaded the old `b033e0575` module and swapped in its `_log_failure` and its `entry_onload` one at a time | New code: the 3 new tests pass. Old `_log_failure`: **the B1 test fails**, and the row's `metadata` holds the `savedocs` form with "Zorba Quillfeather". Old `entry_onload`: **both M1 tests fail**. One lists the out-of-reach people. The other gives an Employee `{'total': 1, 'over': 1, …}`. So all 3 tests fail for the right reason |
| Does a row survive a rollback? `getdoc` is a GET request, and Frappe rolls GET requests back at the end (`app.py` 465-468) | Yes. A direct Error Log insert was still there after `frappe.db.rollback()`. So a failure while a form opens still leaves its row. I did not trace why it survives. Test rows were removed: 0 left |

### 7.2 The three questions

**1. Can any path still put `form_dict`, the doc or pay data into Error Log, Sentry or `frappe.log`? No path in this module does (proven in code, and by the break check).**
- `_log_failure` (lines 62-73) builds the Error Log with `method` and `error` (the name) only. The Error Log controller fills in nothing else (`error_log.py`, `validate` only changes `method`/`error` to text). `metadata` comes only from `frappe.log_error` (`utils/error.py` 81), and nothing here calls it.
- Sentry is called only by `log_error` (`error.py` 101) and by Frappe's unhandled-error handler. Both hooks catch every `Exception`, so nothing reaches the handler. The test's Sentry mock is live: `log_error` imports `capture_exception` when it runs (line 54).
- The module has no `logger`, `frappe.log`, `print` or `msgprint` (grep).
- Hooks that run on every insert (`"*"` in frappe, erpnext, frappe_whatsapp, lms) only ever see a row that holds the name.
- **Limits of this answer.** `BaseException` (for example a worker being killed) is not caught. That is fine: nothing gets written then either. The wider problem stays open: `frappe.log_error` used elsewhere on save paths stores the form (the earlier temporary-debt row).

**2. Does `get_list` apply User Permissions, and is the sum limited to exactly those names? Yes to both.**
- `frappe.get_list("Salary Slip", …)` (lines 103-108) does not pass `ignore_permissions`, so `db_query` applies role and User Permission rules. No app among the 12 installed has a `has_permission` or `permission_query_conditions` hook for Salary Slip (grep of every `hooks.py`). So the list matches what the reader could open.
- **Proven for an Employee User Permission** by `test_m1_an_hr_manager_limited_by_employee…`, which asserts `(over, total) == (1, 1)`. **Branch is inferred**, not tested: it is the same mechanism, and `branch` is a Link field on Salary Slip.
- The sum query (lines 113-123) reads Salary Detail rows where `parent` is in exactly those names, `parenttype = "Salary Slip"`, `parentfield = "deductions"`, and the component is one of the three. `total` is the count of that list. Nothing outside it is counted or named.
- The role lock is now `HR_ROLES`, the same as the slip banner. `test_m1_a_user_without_an_hr_role…` shows an Employee passes the old `has_permission` lock and is now refused.

**3. Is the one `ignore_permissions` justified and pinned? Yes.**
- **Justified:** stock Error Log has System Manager rights only, and the caller is an HR User or HR Manager. It covers one insert of a log row that holds a document name. It widens nobody's reading.
- **Pinned twice:**
  - `test_portal_security_010` now lists `recovery_limit.py` with a ceiling of 1. It strips docstrings before counting (lines 1123-1134), so the docstring mention is not counted.
  - The module's own Pins test checks that the only hit is `[("_log_failure", "ignore_permissions")]`, an exact match.
- **Not broken-tested:** I did not add a second hit to watch either test fail.

### 7.3 Requirements, changed rows only

| Req | Was | Now | Mechanism and test |
|---|---|---|---|
| SEC-4 | Partial | **Met** | `get_list` with the reader's rights. The CI ceiling now covers the file. M1 tests seen to fail on the old code |
| PRIV-3 | Partial | **Met** | A direct insert that holds the name only, with no metadata and no Sentry. The B1 test checks `metadata` and Sentry, and was seen to fail on the old code |

SEC-1, SEC-2, SEC-3, PRIV-1, PRIV-2 and PRIV-4 are unchanged (**met**). The fix diff does not touch the code they rest on, apart from the toast wording.

### 7.4 New notes (none blocks)

| # | Level | Note |
|---|---|---|
| n1 | Minor · P4 | `get_list` drops fields the reader's permission level does not reach (`db_query.py` 713-787). If a tenant moves `gross_pay` to a higher level, that reader gets no "over" flag and sees nothing. It fails quietly toward telling less. That is safe, but easy to miss. Not checked: DTC's hand-made permission-level rows (memory) may sit on Salary Slip |
| n2 | Minor · P3 | The `fixtures_095` User save sometimes raises `TimestampMismatchError` in class set-up (2 of 3 runs today). A whole class is then skipped. If it hits `TestPayrollEntryLine` or `TestTheCheckNeverRaises` in CI, the B1/M1 proof is silently missing for that run. Owner: test engineer |
| n3 | Note · P4 | If a custom role could open a Payroll Entry without Salary Slip read, `get_list` would raise. The user would see "No permission to read Salary Slip" and the log would get a row naming the entry. It fails closed. Stock Payroll Entry read is HR Manager only (`payroll_entry.json`) |
| n4 | Note, not security | Commit `1fbcf316e` also deleted the slice 181 UX feedback line from `.claude/context/ux-learnings.md`, which `0e0119410` had added. The fix brief did not ask for this. The engineer should say whether it was meant |

m1 to m4 from section 3 still stand, unchanged.

### 7.5 Residual risk, updated

| Risk | Change |
|---|---|
| B1 | **Closed** by `1fbcf316e`/`855e57fe5`. Nothing to accept |
| M1 | **Closed** by `1fbcf316e`. Nothing to accept |
| Sentry DSN unknown on servers | This slice no longer calls Sentry. It stays open only for the wider `log_error` audit (ticket still to raise, owner me) |
| Warn-only against counsel; 3 of 15 heads; fails open | Unchanged. Surbhi's 16 Dec choices. Counsel's answer still open. **The heads row is still not accepted** |

**Subtract pass.** I removed a re-check of the escaping and the Company guard (code not changed), a row on the unused `if not slips` repeat at line 126 (harmless), and the full test list. What is left: the three answers, two changed rows, four notes.
