# 095 Advances and loans (ALV-574): senior architect review (step 5)

**Verdict: BLOCK.** The D1 fix (the Property Setter) lets every staff login list every employee in every company through the Employee search. That undoes ALV-249. I ran it and saw the result. The N1 fix also misses the door the Employee form really uses.

This verdict is advice. Surbhi decides.

- **Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, HEAD `d2ccf1ed`, base origin/dev `389457d9`. Scope: the 18 slice commits from `a954d756` to `d2ccf1ed`. The 32 slice-098 commits under the base are not reviewed.
- **What I ran:** read-only probes on the slice's own stack (`alv095-bench`, site `test_site`, Frappe v16.35.0), as real users through `frappe.set_user`. These were in-process Python calls, not HTTP. For one probe I added a temporary Employee Advance row and rolled it back. I checked afterwards that it was gone. I also ran `node scripts/run_dom_tests.js` on the host: **46 run, 0 failed; the 095 file 105 passed, 0 failed.** That matches the engineer's figures.
- **What I did not run:** the Python test modules. Two other reviewers share this stack today, and two runs on one site break each other. So the counts in 03 and 04 are **unverified by me**. There is also **no test report for fix round 2**: 04 stops at the re-test of round 1.
- **Labels:** **proven** = I read the code or ran it and saw the result. **inferred** = a conclusion from what I read. **not checked** = I did not look.

---

## 1. Blocker

### B1 (P1): the D1 Property Setter opens the whole Employee list to every staff login (ALV-249 undone)

- **Where:** `advance_access.py:251-263` (`free_employee_link`), called from `apply_rows` at `advance_access.py:248`. It runs on every migrate and every install (`hooks.py:947`, `hooks.py:1066`).
- **Cause, proven by reading Frappe v16.35.0** `frappe/desk/search.py:97-105` and `:300-364`:
  - `search_link` honours `ignore_user_permissions=1` when the reference field has `ignore_user_permissions` set.
  - The Property Setter sets it on `Employee Advance.employee`, which is a link to Employee.
  - Staff hold Employee `read` with no own-record flag. Only the ALV-249 User Permission ("Employee = me") narrows it.
  - Read on test_site: the DocPerm and Custom DocPerm rows for Employee, Employee Self Service and HR User.
- **Failure scenario, proven by running it:**
  - User `a095.ess2@example.com` has role Employee Self Service and one User Permission (`Employee = HR-EMP-00012`).
  - Without the flag: `search_link("Employee", "", reference_doctype="Employee Advance", page_length=100)` returns **1** row.
  - With `ignore_user_permissions=1, link_fieldname="employee"` it returns **38** rows: every employee on the site, with ID and full name, across **4 companies**.
  - This is the "every employee can read every other" exposure that counsel called a breach in ALV-249.
  - It reaches **every tenant on its first migrate**, whether or not the tenant uses loans. That includes the "ALV-600 to main with loans off" option in 07 §751.
- **Why the tests missed it:** the tester's 17-door matrix (04 R2) searched *for Employee Advance*. It never searched *for Employee* using Employee Advance as the reference. Nothing in the suite could have shown this.
- **Smallest fix:** do not set `ignore_user_permissions` on a link to Employee. Instead, let the Loan Approver past the own-record row some other way. Two options:
  - **(a)** `own_record_permission.on_login` writes the Loan Approver's own-record row as not-apply-to-all, with `applicable_for` set only for the doctypes it must narrow.
  - **(b)** Add Loan Approver to that module's `excluded_roles`. This widens Employee read for approvers only, so it needs a yes.
- **Decision needed.** Owner: `hrms-security-privacy-engineer` with the engineer. This is rung 1 of the priority order (people's data). Then add the missing test: an Employee search as a plain employee with the flag on must return one row.

## 2. Majors

### M1 (P2): N1 is not closed on the Employee form, and its test cannot show the form

- **Where:** `advance_access.py:192-206` and `hooks.py:1088`.
- **Which door the form uses, proven:**
  - The Employee dashboard sets `"method": "hrms.overrides.employee_master.get_timeline_data"` (`hrms/hrms/overrides/dashboard_overrides.py:65`).
  - Frappe's form code calls `this.data.method || "frappe.desk.notifications.get_open_count"`. So the Employee form calls `get_timeline_data`.
  - `get_timeline_data` (`hrms/hrms/overrides/employee_master.py:121-131`) imports Frappe's `get_open_count` directly in Python. An `override_whitelisted_methods` entry never affects a direct Python import.
- **Proven by running it:**
  - User `g076.other@example.com` (roles Employee and Desk User) can open employee `HR-EMP-00029`'s form, but may not read that person's advances.
  - With one advance present, `get_timeline_data("Employee", "HR-EMP-00029")` returned `{'doctype': 'Employee Advance', 'count': 1, 'open_count': 1}`.
  - The new wrapper, called directly, returned 0.
- **The test:** `test_the_employee_form_connection_count_does_not_tell_a_line_manager_that_a_request_exists` (`tests/test_advance_qa_095.py:663-674`) calls `frappe.desk.notifications.get_open_count`. That is a real door, but not the form's. The test is green while the form still shows the count.
- **Clash check:** no other installed app overrides `get_open_count`. I grepped the `hooks.py` of all 12 apps in `alv095-bench`: only ours names it. **Proven.**
- **Smallest fix:** add one more `override_whitelisted_methods` entry, for `hrms.overrides.employee_master.get_timeline_data`, that zeroes the same row. Then repoint the test at that method.
- **Severity:** the count reveals that a request exists, with no amount or reason, so P2 rather than P1. It ships as "fixed", which is why it is above P3.

### M2 (P2): a cancelled or amended deduction strands the request for good

- **Where:** `advance_loans.py:858-859` refuses a second deduction once `alvoraa_deduction` is set. That field is server-only (`SERVER_FIELDS`, line 75), and there is no path to re-link it. `_loan_row` (`:341-348`) treats a cancelled row (`docstatus` 2) as "no live row": `owed` becomes the full amount, `closed` is never true, and the status stays "Repaying" (`:668`).
- **Failure scenario, inferred from reading:**
  1. HR clicks Create deduction with the wrong first month.
  2. HR cancels the Additional Salary and amends it. That is stock HR Manager behaviour (**not checked** on DTC's rows).
  3. The request still points at the cancelled row. The employee's page says they owe the whole loan, and the last month never comes.
  4. `open_loans` keeps the loan open. Another loan is refused for ever, and so is an advance where "advance while a loan is open" is off.
  5. The amended row is unknown to the request.
- **Spec:** E-14 / OQ-S13 covers a cancelled *request*, not a cancelled *deduction*.
- **Smallest fix:** in `_loan_row`, `open_loans` and `create_deduction`, treat a link to a cancelled row as no deduction. That lets HR create it again. Add one test.

### M3 (P2, Surbhi's call): "Open" only on Waiting rows leaves built screens unreachable

- **Where:** `portal.js` `advHistory`. The round-2 change shows Open only when `h.status === "Waiting for approval"`.
- **Why it matters:** v8 draws only one sample row with no Open. That row is decoration; v8 reaches the declined, approved and repaying screens through its screen picker and through notices (piece 6, not built). In the build, the approved-advance and deducted screens (AC-37, AC-143) and the repaying screen for an employee whose card is not closed have **no way in**. "See your loan" appears only when the Loan card is closed by an open loan.
- **My view:** put Open on every row. It is one line. Literal parity here defeats the ACs it was drawn for. Per the prototype-parity rule, this needs her yes.

### M4 (P2): round-2 screens have no picture and no browser walk

- `screens/built_*.png` are from commit `aa3becbd`, which is fix round 1. **Proven** with `git log`; `built_e_panel.png` still shows the round-1 layout.
- The seven round-2 parity fixes are backed only by the DOM test. That test passes (105, re-run by me), but it asserts words and visibility, not layout.
- Before the dev push decision: take screenshots or do a 390 px walk of the round-2 build. No re-test of round 2 exists yet either.

## 3. Minors

- **m1 (P3), first month in the past or before joining.** `create_deduction` (`advance_loans.py:867-879`) accepts any `YYYY-MM`.
  - A past month means slips already paid never carry it. `_loan_row` still counts those months as "paid", because a month counts when it is over.
  - For someone who joined mid-month, day 1 of the joining month is before `date_of_joining`. hrms then refuses with its own words (`additional_salary.py:148-152`), so an emergency advance in a new joiner's first month cannot be deducted.
  - Fix: refuse a month before the current one, and start on `max(month start, date_of_joining)`. Proven by reading.
- **m2 (P4), the "Deduction from Salary" wrapper trusts the browser.** `create_return_through_additional_salary` (`advance_loans.py:960-972`) reads `alvoraa_kind` from the browser's JSON. Sending the document without that key gets past it.
  - It guards nothing real: the stock method only returns an unsaved document, and HR can make any Additional Salary by hand.
  - Either read the kind from the database (one line), or delete the wrapper, since the form script already removes the button (`employee_advance_loans.js:7-10`).
- **m3 (P4), a settings field that can only be 1.** The Company field `alvoraa_loan_open_max` (`advance_loans.py:155-157`), `open_loan_limit()` (`:374-377`, always 1) and the guard at `:771-773` together hold a setting nobody can change. This is a deletion candidate (see section 6).

<details><summary>Nits</summary>

- `version_query_conditions` (`advance_access.py:147`): `ref_doctype != ...` drops a row whose `ref_doctype` is NULL. alvoraa_goals uses `ifnull`. Harmless today, because Version always carries a doctype.
</details>

## 4. The ten questions from the brief

| # | Question | Finding |
|---|---|---|
| 1 | Is the D1 read lock complete on every door? | **For Employee Advance records, yes as far as I read.** `get_advances` is wrapped. These paths read with raw SQL or `get_all`, which ignored both User Permissions and hooks before this slice and still do: Payment Entry `get_payment_reference_details` and `get_reference_details_for_employee`; Full and Final `get_account_and_amount` (`full_and_final_statement.py:308-357`); Expense Claim `get_expense_claim`; hrms PWA `get_employee_advance_balance` (own employee only). The Property Setter changes nothing for them (inferred). They are whitelisted, so a caller who knows a request name can read amounts. That gap was already there and the slice did not cause it, but the docstring's "closes that on every door" (`advance_access.py:9`) is a scope word without a count. **The real hole is on Employee, not Employee Advance: B1.** Journal Entry: not checked. |
| 2 | N1 and `get_timeline_data`? Any clash? | Leaks; the form uses `get_timeline_data` (M1). No clash in any app's hooks (proven). |
| 3 | D2 Desk door | Accepted by Surbhi as a ticket (ALV-614). The red test stays on purpose. Portal lock read and correct (`advance_loans.py:641`). |
| 4 | D3 leaver block, wider scope | Accepted. Read: `check_borrower_active` (`:564-577`) is called on approve, Documents received and Create deduction. Returned and decline stay open. Messages name the step (N2 closed). |
| 5 | Does slip = report hold? | **Yes, by construction (proven by reading).** `loan_amounts` (`:894-918`) uses the same conditions as hrms `get_additional_salaries` (`additional_salary.py:292-338`) and the same `start_date`/`end_date` the slip passes (`salary_slip.py:1611`). Payment days cannot shrink it: the components must have `depends_on_payment_days` 0, and `component_problem` refuses otherwise. A mid-month joiner's slip keeps the period dates. Two rows of one component merge into one slip row, and the sum still agrees. A slip saved before the deduction, or before a Disabled tick, is refused with a "save again" message (`:944-957`). That actually guards the Disabled trap. **Fail-open on an unexpected error is right:** the slip lines come from the same rows, so an error here cannot make the slip wrong, only unchecked. It is logged by slip name only (OPS-52). Caveat: the report accepts any date range, so a non-month range will differ from a slip, which is expected. |
| 6 | The recurring Loan EMI row | Overlap: stopped by `open_loan_limit` 1 plus hrms' overlap check (`additional_salary.py:105-134`). Cancel or amend: **M2**. Closed early: shortening the To date closes it correctly (`closed` reads `to_date`). Ticking Disabled keeps it "open" on the page, but the slip check catches a stale slip. Full and Final: by hand, per spec F-1; the form wording is not built (disclosed in 03). The ledger effect of an Additional Salary tied to an advance that was never paid (Payroll Entry credits the advance account, `payroll_entry.py:469-525`) is **not checked**. It depends on QS-5, which is still open. |
| 7 | migrate and install | `apply_rows` runs cleanly twice (proven by reading): it writes only differences, `add_permission` only when there is no row, and the Property Setter and Custom Role are checked before they are made. DTC's five rows: Employee and ESS are cut to read and create; HR Manager to read, write and create; Salary Approver to nothing; Expense Approver is **deleted, with no undo**. 03 records the values. Other roles' rows are never created. OPS-51 (the User Type rewrite): the hook pair and `refuse_delete` hold with stock rows, as designed. I did not re-run the User Type test. |
| 8 | Prototype parity | Words: DOM test 105/105, re-run by me. Layout: unverified for round 2 (M4). Open button: M3. |
| 9 | hooks.py | No clash. alvoraa_goals registers its own Version query and `has_permission`. Frappe ANDs the query conditions and denies if any `has_permission` hook says no. Both pass other doctypes through (`alvoraa_goals/permissions.py:290-342`, read). The Employee Advance doc_events are ours alone; hrms has none. The `Salary Slip` `before_submit` entry and the `Company` `validate` entry are appended last. india_compliance has `validate` on Property Setter and Version for its audit trail; not checked against this Property Setter. |
| 10 | Subtract | Section 6. |

## 5. AC verification (the ones this review could judge; 144 in all, pieces 3 and 6 not built)

| AC | Result | Evidence |
|---|---|---|
| AC-1 to AC-6, AC-66 to AC-70 (who reads a request) | **met for the request** | `advance_access.py:105-158`, 04 R2 matrix. **But B1 breaks the "nobody widened" half of SEC-1 on Employee.** |
| AC-9 (rows identical after a second migrate) | met (read) | `apply_rows`; 04 §3.1 |
| AC-29, AC-35 to AC-40, AC-143 (employee screens) | **partial** | Built and asserted by the DOM test. AC-37 and AC-143 are unreachable without Open (M3). |
| AC-45 (6th send gets "Try again later") | met | `hr_api.py:3074` |
| AC-93 to AC-95 (leaver steps) | partial | The To-date path works. The form wording is not built (disclosed). |
| AC-98 to AC-108 (slip and report) | met | Q5 above |
| AC-101 (report at 460 people under 3 s) | met without attendance only | 04 R6. Real attendance volume unmeasured; a separate ticket by Surbhi's decision. |
| AC-133 (leaver cannot be approved) | met | `:599` |
| AC-140 (two inserts at once) | partial, accepted | Portal yes, Desk no (ALV-614) |

## 6. NFR and the seven dimensions

| Dimension | Claim in 03 | My finding |
|---|---|---|
| Security | improves; D1 "narrows only" | **Got worse on Employee (B1).** Better on Employee Advance and Version. |
| Compliance / privacy | improves | **Got worse (B1, M1).** The Employee directory and a request's existence are both visible. |
| Performance | improves | Agreed. One batched read for the report; one extra query at slip submit. The Version subquery at scale is not checked. |
| Reliability | improves | Agreed, except M2. |
| Data integrity | improves | Agreed, except M2 and m1. |
| Scalability | improves | Agreed for the loan feed. The base report is not changed (separate ticket). |
| Maintainability | neutral | Agreed. `advance_loans.py` is 972 lines but organised. |

## 6b. Compliance (01c SEC and PRIV)

| Item | Mechanism | Test | Status |
|---|---|---|---|
| SEC-1 / ALV-600 (who reads) | Hook pair, rows, `get_advances` wrapper | 04 R2 matrix | **partial: B1** widens Employee |
| SEC-4 / B1 (facts fixed, server-only fields) | `_facts_do_not_move`, `guard_server_fields` | rules tests | discharged (read) |
| SEC-5 / SEC-6 (no self-approval, approver company) | `decide_advance:593-601` | rules tests | discharged (read) |
| SEC-7 (limit never stored or sent to others) | `page()` own only; never stored | rules tests | discharged (read) |
| SEC-10 (decision record) | Version rows via `_write` save; D4 scopes them | D4 test | discharged |
| SEC-11 (two at once) | Employee row lock | `TestTwoAtOnce` | partial, accepted (ALV-614) |
| SEC-12 (text as text) | `textContent` | DOM | discharged (re-run) |
| PRIV-6 (leavers) | `check_borrower_active` | leaver tests | discharged, wider scope accepted |
| N1 (existence of a request) | `get_open_count` wrapper | qa test | **not discharged on the form (M1)** |

## 7. What to delete

1. **The Property Setter itself** (`free_employee_link`), replaced as in B1.
2. **`alvoraa_loan_open_max`, `open_loan_limit()` and the guard that forces it to 1.** Put the constant 1 in the two messages. A field nobody can change is a setting with no use. If the approved spec 6.3 wants the field shown, it needs Surbhi's word to drop it.
3. **`create_return_through_additional_salary` override**, or make it read the database (m2).

I removed nothing from my own text beyond merging the brief's ten questions into one table.

## 8. What was done well

- **Rules live in the document** (validate and before_submit), so Desk, REST and import meet the same checks as the portal.
- **One function feeds both the slip check and the report.** Slip = report holds by construction, not by hope.
- **The slip check fails open on errors and closed on real mismatches,** and it catches the "Disabled" trap.
- **No new DocType.** Stock Employee Advance and Additional Salary carry everything.
- **`apply_rows` writes `export` explicitly and never invents rows** for roles a tenant created.

## 9. Confidence

- **High:** B1 and M1. I ran both and saw the output.
- **Medium:** M2. I read the code but did not run it.
- **Not checked:**
  - the Python test counts (shared stack);
  - Journal Entry paths;
  - the ledger effect before payment (QS-5);
  - india_compliance's Property Setter `validate`;
  - the round-2 layout in a browser.

**Release note:** 07 already advises dev only until pieces 3 and 6 exist. There is no Decline anywhere, and a waiting loan blocks the next one. I agree with that advice.

---

## Re-review after fix round 3 (8 Dec 2026)

**Verdict: SHIP WITH FIXES.** The Blocker is closed and no new P0 or P1 was found. One P2 (the phone layout) needs a check or Surbhi's written acceptance. Four P3s need an owner. This is advice; Surbhi decides.

- **Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, HEAD `488219f9`. Diff `e21bb851..HEAD` (21 files). Stack `alv095-bench` (it mounts this worktree), sites `test_site` and `ci_site`, Frappe v16.35.0.
- **What I ran:** three read-only probes in process, each rolled back, with the permission cache cleared afterwards. **I did not run any Python test module** (other reviewers share the stack). The test counts in 03 and 04 are **not verified by me**.

### Earlier findings

| Finding | Now | Evidence |
|---|---|---|
| B1 staff-list leak | **Closed** | Proven: `free_employee_link` deletes the Property Setter (`advance_access.py:308-317`). No such Property Setter exists on test_site or ci_site (I queried both). Proven: `request_guard.drop_permission_skips` (`request_guard.py:32-37`, `hooks.py:41`) removes the flag from every web request, so the tester's account of why HTTP showed 1 row holds. |
| M1 form count | **Closed** | Proven by reading: the two wrappers and their hook entries (`hooks.py` `override_whitelisted_methods`). The over-HTTP proof is the tester's; I did not re-run it. |
| M2 cancelled deduction | **Partly closed** | Cancel now releases the request (`advance_loans.py` `release_deduction`; tester proved this). Amend does not. See P3-3. |
| M3 Open on every row | **Closed** | `portal.js` `advHistory`; Surbhi approved this on 8 Dec. |
| M4 pictures | **Partly closed** | `r3_*.png` exist, but they are jsdom captures, not a real browser. The 390 px one is cut. See P2-1. |
| m1, m2, m3 | Closed | Code read. But see P3-4 about my own m1 advice. |

### New findings, worst first

**P2-1. Phone layout not proven (inferred).** Round 3 puts Open on every row. `.req-status` cannot shrink (`panels.css:457`), so a chip plus Open takes about 220 px, which leaves the title and amount column about 80 to 100 px on a 390 px phone (arithmetic, not measured). The cut-off in `r3_e_panel_open_on_every_row_390.png` is probably the capture: the page's opening paragraph is cut too, and plain text would wrap. But that is not proven. **Fix:** open the page on a real phone or at 390 px in Chrome before the dev push. If it is cramped, let `.req-item` wrap below 420 px.

**P3-1. A Company permission given to an approver does not sync (proven, new).**
- Frappe runs `after_insert` (`frappe/model/document.py:505`) **before** `on_update` (`:513`). It is `on_update` that clears the `user_permissions` cache (`user_permission.py:38`). So `on_company_permission_change` reads the approver's old companies from the cache.
- Probe on test_site, approver `a095.d1lab`, cache warm as after any sign-in: I added Company = "S045 Wave Four Company". It gave **0** rows for its 10 staff. An explicit second sync then gave **10**.
- Effect: the approver cannot see that company's requests until the next migrate, role change or Employee change. This is a denial, not a leak.
- The tester's check passed only because the cache was cold, so that evidence could never have shown the fault.
- **Fix:** one line, `frappe.cache.hdel("user_permissions", doc.user)` before the sync. Plus a test that warms the cache first. Removing a permission is fine, because `on_trash` clears the cache before `after_delete`.

**P3-2. Cost of option E: acceptable, one figure is over budget.**
- **Do the hooks run inside the user's request?** Yes, all of them: User save, Employee save, User Permission insert and delete.
- **Employee save:** the sync runs only on an insert, a company change or a status change. Every other save returns early (`on_employee_update`).
  - My one-row sync took 0.04 to 0.06 s warm and 0.6 s cold, per approver, on a machine at load 8. The tester measured 0.25 s.
  - With DTC's likely 1 to 3 approvers, that is under 1 s on a joiner save. Acceptable. [ASSUMPTION: DTC has 1 to 3 approvers.]
- **Data Import:** it runs as a background job (`data_import.py:131-134`, timeout 10000 s) and commits after each row (`importer.py:190`). So 400 joiners with 3 approvers adds about 1 to 5 minutes to a job nobody waits on. No user request is affected. This is inferred from the per-row figures.
- **Migrate:** the first migrate on each site does the full sync for each approver, once. Every migrate after that is a no-op of about 0.01 s per approver (proven: 0.008 s). Across 10 sites, this is a one-time cost.
- **Over budget:** granting the role costs about 4 to 5 s at 460 to 600 staff, inside HR's User save. That is the tester's figure. My own 10-row probe (0.11 s, about 11 ms per row) agrees with it. The HR budget is 1.5 s (`nfr-budget.md:54`).
- **Choice:** accept this as an **intentional trade-off** (a rare admin action, done once), or use `frappe.db.bulk_insert` for the first fill. The notes' 0.39 s figure must be corrected either way.

**P3-3. What DTC HR will actually do after a wrong Create deduction (proven, plus not checked).**
- Stock hrms gives HR Manager no cancel and no amend on Additional Salary. Only System Manager has them (`additional_salary.json`). So stock HR cannot undo a wrong deduction. They will raise a ticket, and we cancel it.
- The notes' "HR cancels, then Create deduction" is wrong for stock roles. Whether DTC's own rows give HR cancel is **not checked**.
- If whoever cancels then presses **Amend** (Frappe's natural next button), the amended row takes the pay. But the page still says Approved and that the whole amount is owed. Create deduction then fails with hrms' raw overlap message.
- **Fix:** refuse amending an Additional Salary for the Loan EMI or advance component, with a plain message: "Cancel it, then use Create deduction on the request." Correct the notes.

**P3-4. My own m1 advice may be too strict (inferred).** Refusing a past month assumes the month's slip is already paid. If DTC runs November payroll in early December, HR on 2 Dec cannot put a late-November loan on the November slip. It fails safe: the money moves to a later month. **Question for Surbhi:** when does DTC run payroll? If it is after month end, refuse a month only when a submitted slip already exists for it.

### test_field_app_password_signin_128 (red)
- **Probably not caused by this slice (inferred).** The slice touches no email code.
- Its only overlap with that test is a User insert, which runs our `on_user_update`. For a user who is not an approver, that does nothing.
- Proven: both sites have only the Email Account "Jobs", with outgoing off. That fits the tester's reading.
- **Not proven** against a clean base. Settle it on CI.

### Option E: right-sized?
**Yes.**
- 06b rejected the cheaper routes with proof: excluding the role exposes Employee records and base pay, and the Property Setter leaks.
- Making about 600 rows by hand for each approver cannot be maintained.
- The hidden Custom Field is what keeps rows that HR made by hand safe.
- Dropping the sign-in sync and the open-loans field were good deletions.
- The Comment hooks follow the Version pattern already in use.
- **Nothing to delete.**

### Subtract pass
Removed: a note on the Comment subquery's cost and a deadlock "maybe" in `_sync_quietly`. I had no failure scenario for either.
