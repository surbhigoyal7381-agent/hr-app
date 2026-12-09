---
slice: 095-employee-loans
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-08
code reviewed: worktree /Users/mac/hr-app/.claude/worktrees/095-loans, branch slice/095-loans, HEAD d2ccf1ed, scope `git log 389457d9..HEAD` (16 commits)
stack used: alv095-bench / alv095-db / alv095-redis, site test_site, Frappe v16.35.0 (read-only probes, each inside one transaction, rolled back)
risk tier: 1
---

# 095 · Security and privacy review

## Verdict: **Blocker (one, P1).** No P0.

**B-1 (P1): the N1 fix does not reach the door the Employee form really uses.** A line manager or an HR User who opens a colleague's Employee form still sees "Employee Advance: 1" in Connections. Details in §2.

There is no stop-the-line (P0) finding. I found no cross-tenant or cross-company leak of an amount, a reason or pay. I found no way round the read lock to the request's content. I found no pay data in a log. One part of B-1 does cross a company line: the tester showed that an HR Manager of another company can open the employee's form, so they see the count too. That leaks a count, not content.

**I wrote 01c (both drafts). Lesson 6 applies: I must not be the only judge of my own requirements.** Three mechanisms in 01c were my own choice: decline-only when over the limit (SEC-7), System Manager only on the Company policy (SEC-11), and locking the employee row before counting (SEC-5). Surbhi approved all three on 7 Dec (QS-2, QS-3, and the lock through the spec). The techno-functional reviewer (05) should still check that they are the right rules, not only that they are built.

**Labels.** **proven-code** = I read the file and line this session. **proven-run** = I ran it on alv095 / test_site and read the output. **inferred** = reasoning from what I read. **not checked** = I did not look. Test names are in `alvoraa_portal/alvoraa_portal/tests/`. I did not re-run the slice's tests. Their results come from 04 (two rounds) and 03 (round 2), and I have labelled them so.

---

## 1 · SEC and PRIV requirements

| Req | Status | Mechanism (file:line) | Proof |
|---|---|---|---|
| **SEC-1** read on every door | **partial** | `advance_access.py:105-134` (row filter and one-record check), `hooks.py` permission_query_conditions and has_permission for Employee Advance and Version, `get_advances` wrapper `advance_access.py:177-187`, Summary report closed `:266-281` | 8 people x 17 doors over real HTTP: 0 leaks, and it goes red with the lock off (04 R2, `TestD1EveryDoorEveryPerson.test_nobody_but_the_three_readers...`). Version: `test_the_history_rows_...` (04 R0). **Not met for counts and linked names: B-1. Departed approver: M-1** |
| **SEC-2** only Loan Approver submits | **met** | `ROWS` `advance_access.py:60-67`; also `decide_advance` refuses anyone outside `_approver_companies`, which is empty without the role (`advance_loans.py:600`). So a submit row a tenant adds for some other role still cannot approve an in-scope request | `test_ac7_...`, `test_ac8_...`, `test_ac9_...`, `test_dtcs_hand_made_rows_are_tightened...` (04/03). Stored rows on test_site read by me: Loan Approver is the only role with submit (**proven-run**) |
| **SEC-3** least rights for Loan Approver | **met (server side)** | `ROWS` Loan Approver = read, write, submit | `test_a_loan_approver_alone_holds_the_least_it_needs_and_no_pay_or_payment_record`. The Desk form has not been opened in a browser (H6 not run, 04 R8) |
| **SEC-4** born clean, facts fixed | **partial, accepted** | `_born_clean` `advance_loans.py:470-496`, `_facts_do_not_move` `:513-525`, `guard_server_fields` `:533-541`; `ignore_permissions` gone from the send (`hr_api.py` diff) | `test_ac41_...`, `test_ac42_...`, `test_ac43_...`, `test_ac44_...`, `test_a_colleague_cannot_file_an_advance_in_somebody_elses_name_over_rest`. **Gap: D2 Desk (two plain inserts at once save two). Surbhi accepted it on 8 Dec as a ticket (ALV-614). Residual in §5** |
| **SEC-5** server re-checks at decision, under a lock | **partial (Desk door only)** | `decide_advance` `advance_loans.py:580-618`: request row, then employee row, `FOR UPDATE`, then counts; own-request, departed approver, leaver borrower, company scope, amount and months checks | `test_ac47_...` to `test_ac55_...`, `test_ac70_...`, `test_a_waiting_request_of_somebody_who_has_left_cannot_be_approved`. **Portal approve door not built (piece 3).** Two approvers approving at the same moment: **not tested** (inferred safe, see §5) |
| **SEC-6** POST, CSRF, rate limit, no-store, one sentence | **met for what is built** | `hr_api.py`: send `methods=["POST"]` and 5 an hour; documents and deduction POST and 60 an hour; `_no_store()` `advance_loans.py:240`; `NOT_FOUND` sentence in `_hr_checked` and `decide_advance` | `test_the_send_refuses_a_guest_a_get_and_a_missing_token...`, `test_the_sixth_send_in_an_hour...`, `test_the_hr_steps_are_post_only...`, `test_the_limits_on_the_write_endpoints...` (04). `ignore_permissions`: one removed (send), one narrow write added (`_write` `:794-799`, two callers, both after `_hr_checked`) |
| **SEC-7** pay never leaves the server | **met** | `limit_for` and `monthly_base` are never stored; at approval an over-limit request can only be declined, with no figure in the words (`check_ask` `:428-433`); `page()` sends the limit only to its owner (`:673-723`) | `test_no_response_row_log_or_history_carries_the_base_or_the_limit...`, `test_no_field_on_a_request_or_the_company_holds_a_limit...`, `test_ac70_...` |
| **SEC-8** Not accepted | **not built** (piece 3) | none | n/a |
| **SEC-9** HR steps in order, never one's own | **met** | `_hr_checked` `:780-791`, `set_documents` `:802-833`, `create_deduction` `:844-891` (Additional Salary made with HR's own rights) | `TestDocuments.*`, `TestCreateDeduction.*`, `test_hr_own_request_is_not_theirs_to_act_on`, `test_a_leaver_gets_no_documents_received_and_no_new_deduction` |
| **SEC-10** rebuild every step a year later | **met for what is built** | narrow write through `doc.save()` (Version row) | `test_every_fact_of_a_loan_can_be_rebuilt_from_its_version_rows`, `test_the_narrow_write_leaves_a_version_row_and_would_fail_if_it_skipped_history`. Decline and Not accepted not built |
| **SEC-11** only System Manager changes policy | **met** | `guard_company_settings` `:757-777` compares stored values | `test_ac10_...`, `test_ac11_hr_and_accounts_cannot_change_it_and_the_stored_value_stays` |
| **SEC-12** free text shown as text | **partial** | portal render | DOM test on the Declined note (03 round 2). Desk form not opened in a browser |
| **PRIV-1** collect only the inventory | **met** | field list `advance_loans.py:52-91` matches 01c §2; no new report, route or cache. The report change only adds loan amounts to the existing pay report (R-SYNC) | `test_no_field_on_a_request_or_the_company_holds_a_limit_a_salary_or_a_bank_detail` |
| **PRIV-2** reason and money only to §3 people | **partial** | as SEC-1 | Same as SEC-1, plus B-1. Notices not built |
| **PRIV-3** notices carry nothing | **not built** (piece 6) | none | n/a |
| **PRIV-4** "Your manager cannot" stays true | **met** | the line plus SEC-1 | The manager is refused on every content door (04 R2). B-1 leaks only that a request exists, not the reason, so the line stays true |
| **PRIV-5** retention answer before switch-on | **not met yet, by design (switch-on gate, not build)** | no purge job (temporary debt until A6) | Counsel C-5 still open. R-1 is not yet accepted |
| **PRIV-6** leavers | **met for send and approve** | send needs an Active employee (`send_request` `:641`, `_born_clean` `:475`); `check_borrower_active` `:564-577` | `test_ac44_a_leaver_cannot_send`, `test_a_waiting_request_of_somebody_who_has_left_cannot_be_approved`, `test_ac52_...`. **Read side: M-1** |

---

## 2 · Findings

### B-1 · Blocker, P1 (blocks release; not P0). The Connections count and the linked-documents list still show that a request exists

- **Who, where, what.** A line manager, an HR User, or an HR Manager of another company opens Ramesh's Employee form in Desk. The Connections section shows "Employee Advance: 1".
- **Why the N1 fix misses it (proven-code).** hrms sets the Employee dashboard's `method` to `hrms.overrides.employee_master.get_timeline_data` (`hrms/hrms/overrides/dashboard_overrides.py:65`). Frappe's form calls `this.data.method || "frappe.desk.notifications.get_open_count"` (`frappe/public/js/frappe/form/dashboard.js`, `set_open_count`), so on the Employee form it calls the hrms method. That method does `from frappe.desk.notifications import get_open_count` and returns its `count` (`employee_master.py:121-133`). A direct Python import does not go through `override_whitelisted_methods`. So `advance_access.get_open_count` (`:192-206`) never runs for the Employee form.
- **Proven-run (rolled back).** On test_site I added one request for e1 (`a095.e1`) and called each door as a095.mgr and as a095.hu:
  - `get_timeline_data("Employee", e1)` returned `{'doctype': 'Employee Advance', 'count': 1, 'open_count': 1}`.
  - The 095 wrapper `get_open_count` returned 0 for the same people.
- **A second door, same data class (proven-run).** `frappe.desk.form.linked_with.get_submitted_linked_docs("Employee", e1)` needs only read on the Employee. It returned the request's name, `HR-EAD-...`, once the request was submitted.
- **How far this leaks.** It tells someone that a request exists, how many there are, and (second door) their ids. It does not give the amount, the reason or pay. Opening a request by id is still refused.
- **Caveat on my run.** My probe ran in-process as the user, not through a real sign-in. On test_site at that moment these users had no User Permission rows. That mgr, hu and another company's HR Manager can open Ramesh's form after a real sign-in comes from the tester's run (04 R2, N1), not from mine.
- **Why the test missed it.** The matrix test calls `frappe.desk.notifications.get_open_count` with `items=["Employee Advance"]` (`test_advance_qa_095.py:618`). The real form never calls that door.
- **Why this blocks release.** 01c §3 says a line manager sees "no count", and Surbhi chose "fix" for N1 on 8 Dec. The fix is now reported as done in 03 round 2, and on the real form it is not.
- **Smallest fix (one rung up from what exists).** Two more `override_whitelisted_methods` entries pointing at thin wrappers: `hrms.overrides.employee_master.get_timeline_data` and `frappe.desk.form.linked_with.get_submitted_linked_docs`. Each reuses the same `may_read_advances_of` mask. Test both doors over HTTP as mgr and hu, and break-test each.

### M-1 · Major, P2 (fix before release, or Surbhi accepts in writing). A Loan Approver who has left keeps reading every request in the company

- **Who, where, what.** Anil, a Loan Approver with a Company User Permission on A, is marked Left. ERPNext does not disable his login (lesson 3). He lists Employee Advance and gets every company A request, with purpose and amount.
- **Proven-run (rolled back).** I set a095.la to Left. `get_list("Employee Advance")` as him returned `{'purpose': 'LEAVERPROBE', 'advance_amount': 777.0}`. The same test for a095.hr (HR Manager, no Company User Permission) returned nothing.
- **Cause (proven-code).** `_approver_companies` (`advance_access.py:79-90`) takes the Company User Permissions first, with no Active check. Only its fallback checks `status: "Active"`. `decide_advance` does refuse a departed approver (`advance_loans.py:596-598`), so he cannot approve, but he can still read.
- **Fix.** In `readable_by`, if the user has an Employee record and none of them is Active, give no company scope. The person's own requests can stay readable: it is their own data, and it helps a DPDP access request.
- **Note.** HR Manager scope comes from `permitted_companies()`. With a Company User Permission it probably behaves the same way (**inferred, not run**). That is the existing HR model across the product, not this slice's.

### m-1 · Minor, P3. Comments on a request are readable by System Manager and Website Manager

- D4 closed the Version rows. Comment is their sibling (lesson 2).
- On test_site, Comment's rows give read to System Manager and Website Manager, and no app registers a Comment permission hook (**proven-run**: DocPerm and `get_hooks` read).
- Today the only comments on Employee Advance are 1,309 "Deleted" rows with empty content, left by test clean-up.
- **Scenario.** A Loan Approver types a comment in the Desk timeline of a request. A Website Manager with no HR role reads it through `/api/resource/Comment`.
- The design keeps notes in their own fields, so this needs a typed comment. Fix: the same pair of hooks as D4, or a line in the tenant guidance.

### m-2 · Minor, P3. A narrow Company User Permission widens a Loan Approver's scope

- `_approver_companies` reads `get_user_permissions(user)["Company"]` and ignores `applicable_for` (`advance_access.py:86`).
- So a Company permission given to an approver only for, say, Attendance also gives them that company's requests.
- **Inferred, not run.** Compare memory `frappe-has-permission-applicable-for-trap`.

### m-3 · Note, P4. The "Deduction from Salary" wrapper trusts the browser

- `create_return_through_additional_salary` (`advance_loans.py:960-972`) reads Kind from browser JSON. Leaving Kind out gets the stock pre-fill for a loan.
- The stock function returns an unsaved Additional Salary (`employee_advance.py:296-313`, proven-code). HR must still save it with their own rights, and HR can already create any Additional Salary (R-4).
- No new exposure. A server read of Kind by `doc.name` would make the rule honest.

---

## 3 · Focus points from the brief

**3.1 D1 (Property Setter `ignore_user_permissions = 1` on `Employee Advance.employee`). Is the read lock the complete guard? For content, yes. For existence, no (B-1).**

| Door | Result | Label |
|---|---|---|
| REST list and one, `frappe.client.*`, reportview, export, group-by, link search, getdoc, `get_advances` | refused for 8 people; red with the lock off | 04 R2 (tester, proven) |
| Print, email, share | every row has print, email and share at 0 (stored rows read by me); Frappe's `get_doc_permissions` runs the controller hook for every right (`frappe/permissions.py:239`) | proven-run (rows), proven-code (hook) |
| Assign-to | if the assignee cannot read, it shares the request (`assign_to.py:107-117`), and that needs the share right, which nobody holds | proven-code; `test_sharing_a_request_with_a_colleague_is_refused` |
| Version (D4), Comment | Version closed; Comment open to System Manager and Website Manager | m-1 |
| Global search, awesome bar | no `in_global_search` field; not in Global Search Settings; 0 index rows. The awesome bar uses `search_link`, which is covered | proven-run |
| File attached to a request | 0 files; the design uploads nothing. Frappe's File check follows the parent document | inferred, not run |
| Notification Log | no notices are built (piece 6) | n/a |
| Activity page | not checked | not checked |
| Employee link search with `ignore_user_permissions` | Frappe accepts it when any Employee link on the form ignores User Permissions (`frappe/desk/search.py:300-310`). Stock `Employee.reports_to`, `Employee Grievance.reports_to` and 5 more already do, so the Property Setter adds no new way to list Employees | proven-code (grep of stock JSON) |
| Forging a request in a colleague's name (the write side of D1) | refused by the one-record check, even where the born-clean rule does not run. `company` is fetched from the employee on every save (`employee_advance.json` `fetch_from`, read-only; `base_document.py:1027-1031`), so it cannot be forged | `test_a_colleague_cannot_file...`; proven-code |
| Accounts User / Accounts Manager | no row in the stock JSON or in `ROWS`, and the hook refuses them. Payment Entry helpers check read on the advance before reading it: hrms `get_payment_entry_for_employee` (`employee_payment_entry.py:85`), `get_payment_reference_details` and `get_reference_details_for_employee` (`:256, :272`), and ERPNext `get_payment_entry` calls `doc.check_permission()`. A posted Payment Entry shows the amount and the employee to accounts roles, as 01c §2 intends | proven-code; not run as that role |
| Expense Approver | row deleted; reads nothing; cannot submit | `test_ac2_...`, `test_ac8_...` |
| Loan Approver who is also Employee | reads own requests and their companies' requests; cannot approve their own | `test_ac50_...` |
| Loan Approver with two companies | scope = all their Company permissions (`:86`) | proven-code; m-2 |

**3.2 N1.** Not closed on the real form: B-1. `getdoc` adds no link counts for Employee (no `onload` in ERPNext's Employee or in hrms; proven-code). `linked_with.get` gave no request name (proven-run). `get_submitted_linked_docs` did (B-1).

**3.3 ALV-600 and DTC's rows.**
- Summary report: Custom Role is System Manager only, and every role has `report` at 0, so only Administrator can run it (`test_ac4_...`, `test_the_summary_report_custom_role_is_never_empty`).
- `get_advances` wrapper: met.
- Employee Self Service: a User Type save puts back write and delete. The document still refuses edits and deletes, and reads stay locked (`test_after_a_real_user_type_save...`, `test_a_user_type_save_and_a_plan_sync...`).
- DTC's five rows: `apply_rows` touches only permlevel 0, non-owner rows of named roles, and adds rows only for the four GRANTED roles. `test_dtcs_hand_made_rows_are_tightened_and_the_read_lock_holds` runs it on the five rows twice.
- **Safe, with one irreversible step:** the Expense Approver row is deleted with no undo. Its values are written down in 03 ("Release notes"), so it can be put back by hand.
- DTC's rows were last read on 7 Dec by the engineer. **I did not re-read any tenant.**

**3.4 Data minimisation.**
- No salary, limit or bank field (PRIV-1 test).
- Logs:
  - `log_error` in the slip check writes `message=doc.name`. Frappe stores the message as the traceback and does not add locals when a message is given (`frappe/utils/error.py:61-68`, proven-code). The component clash writes the component name only (`advance_loans.py:198`).
  - Refusals write fixed sentences and ids (`aa_refuse`, `guard_company_settings`).
  - The slip-mismatch sentence carries a first name and amounts, but it is shown to the payroll user on screen and not logged (`frappe.throw`).
- Notices: not built.

**3.5 Abuse cases.**
- Rate limits 5 / 60 / 60 an hour, POST only, CSRF token, guest refusal: tested over HTTP (04).
- Forging a request in another person's name: refused (above). Approving one's own request: refused (`test_ac50_...`, `test_ac47_a_borrower_who_is_only_hr_manager_cannot_approve`).
- D2 Desk race: residual in §5.

**3.6 Leavers and retention.**
- Leaver send and approve are blocked. HR steps are blocked for a leaver too (Surbhi accepted this on 8 Dec). Read for a departed approver: M-1.
- A leaver can still read their own requests (`_own_employees` has no Active filter). That is their own data, not a finding.
- Retention: no purge, by design. Counsel's C-5 decides the period. The 24 Nov "5 years" was for wage records, not loans.

---

## 4 · Obligations: what I checked today

| Obligation | Effect here | Checked |
|---|---|---|
| DPDP Rules 2025: Rules 3 and 5-16 (notice, safeguards, breach) apply from **13 May 2027**. The 2011 SPDI Rules stay in force until then | PRIV-5's purge debt must be cleared before 13 May 2027. **While SPDI applies, medical and financial information is "sensitive" (my recall of the SPDI list; ⚠ counsel)** | 8 Dec 2026, secondary sources only (Mondaq, SCC Online, the PIB note). Not the gazette text |
| Baseline §2 (DPDP duties) | Verified 24 Aug 2026, **over 90 days: stale.** Only the phase date above was re-checked today | Flagged for the baseline owner (me), next session |

I am not a lawyer. C-1 to C-8 still block switching loans on for any tenant (01c §9).

---

## 5 · Residual risk

| # | Risk | Label | Owner | Accepted |
|---|---|---|---|---|
| R-D2 | Two plain Desk or Import inserts at once save two requests. **Inferred:** no double money. At approval each one counts the other, because waiting requests count (`counted_advances` `:323-331`, `open_loans` `:351-364`, `test_ac31_...`), so both are refused. The pair then stays stuck until Decline exists (piece 3) | temporary debt; removed by locking reads on the counts, ALV-614 | Surbhi | **8 Dec 2026** (03, round 2) |
| R-1 | No purge of reasons and notes until A6 | temporary debt; due before 13 May 2027 | Surbhi | not yet |
| R-3 | Administrator, and anyone with database access, reads everything; System Manager can give themselves roles; Deleted Document keeps full copies | dangerous debt, product-wide; escalated in 01c | Surbhi | not yet |
| R-4 | HR can create any "Loan EMI" deduction by hand | intentional trade-off (brief R3 row 12) | Surbhi | not yet in writing |
| B-1 | Existence and count leak | **fix before release** | engineer | n/a |
| M-1 | Departed approver reads | fix, or accept in writing | engineer / Surbhi | not yet |
| m-1, m-2 | Comment readers; narrow Company permission | P3, after release | engineer | not yet |

---

## 6 · What I could not verify, and what I would need

- **A real browser.** I did not see the Employee form badge. B-1 rests on the source and on a server call. To see it: sign in as a line manager on a stack with a web port.
- **My probes ran in-process as the user, not through a real sign-in.** For the content doors the tester's real sign-in runs stand.
- **Any tenant:** DTC's current rows, who holds Website Manager, who holds a Company permission with `applicable_for`. That needs a read-only check by someone with site access.
- **Not run:** print view, email, File, the Activity page, and Payment Entry as an Accounts role.
- **The slice's tests:** I did not re-run them. Their results are from 03 and 04.

## 7 · Subtract pass

- Removed from my draft: a full re-statement of the 17 doors (04 has it); a separate finding for leavers reading their own requests (their own data); a finding on Employee link search (an existing Frappe door, not new); and a request for a Payment Entry hook (01c R-5 already covers it).
- Kept: one Blocker, one Major, two Minors and one note. Each has a file, a line and a scenario.

Sources for §4: [Mondaq, DPDP phased rollout](https://webiis10.mondaq.com/india/data-protection/1706878/indias-digital-personal-data-protection-act-phased-rollout-and-key-compliance-milestones) · [SCC Online, DPDP Rules key highlights](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/) · [PIB note](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf)

---

# Re-review after fix round 3 (8 Dec 2026)

Code: same worktree and branch, HEAD `488219f9`, diff `e21bb851..HEAD`. Stack `alv095-bench`, site `test_site`, Frappe v16.35.0. My probes ran in process as the user, inside one transaction, rolled back (leftovers checked: none). I ran no test module. Test results quoted below are from 03 (fix round 3) and 04 (re-test after fix round 3), labelled so.

**Lesson 6: I wrote 06b and recommended option E, and now I review it.** The tester probed it on its own (04 V2). The architect (05) should look at option E as well, not only me.

## Verdict: **no Blocker.** No P0. B-1 and M-1 are closed. m-2 is raised to **P2** (it crosses a company line, now proven). One new Minor (m-4, a denial, not a leak).

## R3-1 · B-1, the request count and ids on the Employee form: **closed**
- The Employee dashboard names `hrms.overrides.employee_master.get_timeline_data` (`hrms/overrides/dashboard_overrides.py:65`). It is now overridden, and so is `frappe.desk.form.linked_with.get_submitted_linked_docs` (`hooks.py`, two entries; wrappers `advance_access.py` `get_timeline_data`, `get_submitted_linked_docs`, shared mask `_hide_advance_count`). **proven-code.**
- Both API versions apply the override: `handler.execute_cmd` and `api/v2.handle_rpc_call` call `frappe.override_whitelisted_method` first. **proven-code.**
- Over real HTTP: line manager, HR User, HR Manager of another company see count 0 and no id; borrower and HR Manager of the company see 1 and the id (04 V3, **proven by the tester**). Break-tests red with each override off (03, **engineer's run**).
- The other doors: `linked_with.get` gave no request name (my round-1 run); `get_linked_doctypes` returns doctype names only (**proven-code**). Not checked: a real browser badge.

## R3-2 · M-1, the Left approver: **closed.** The no-Employee-record choice is acceptable, with Surbhi's yes on spec D3
- `_approver_companies`: Employee records exist and none is Active, scope is empty (Left, Inactive and Suspended all count as not Active). **proven-code**; Left approver reads nothing over HTTP (04 V4, tester).
- An approver with no Employee record keeps scope **only through an explicit Company User Permission**. The fallback needs an Active Employee, so with no record and no Company row they read nothing. **proven-code.**
- Who such a user is: a director or owner login, a finance or accounts login not on the payroll, or an outside accountant. That is the same model as an HR Manager login with no Employee (`permitted_companies`).
- The one way it goes wrong (**inferred from proven-code**): HR clears `user_id` on a departing person **instead of** marking them Left. ERPNext then removes only the Employee row (`employee.py:137-142`). It leaves the Company row and the login enabled, so the person keeps their company's requests. If HR marks them Left, ERPNext disables the login (`employee.py:300-309`), and our User hook drops the rows.
- **P3. Needs:** Surbhi's yes on D3 (still marked `[ASSUMPTION]`, spec line 383), and one line in the release notes: "To offboard a Loan Approver, mark them Left, or remove the role, or disable the login. Never only unlink the Employee."

## R3-3 · Option E as built, against 06b
| Check | Result | Label |
|---|---|---|
| Can a user forge or edit the tag `alvoraa_loan_sync`? | Only System Manager can write User Permission on test_site (one DocPerm row, no Custom DocPerm). A System Manager can already make any row. The hidden and read-only flags protect nothing, but they guard nothing new. Forging the tag on a hand-made row only gets it deleted, which is a denial. Removing the tag from a sync row only keeps it alive, which gives no read, because the rows are a superset (next row) | proven-run (DocPerm read) + proven-code |
| Rows are only a superset | Reading still needs `advance_query_conditions` and `advance_has_permission`. Both evaluate `_approver_companies` live, on every request. A stale row gives no request content. **Its only effect:** the user still sees names and IDs in the Employee search on a request (the side effect Surbhi accepted). | proven-code |
| Fails closed? | Yes. `_sync_quietly` writes one Error Log line (title plus the user id) and never blocks the save. A missed row hides a request; it never shows one. One limit: a sync that fails halfway can leave some rows behind in the same transaction. That is safe for the reason in the row above | proven-code |
| Obeys the Company User Permission? | Yes, through `_approver_companies`, so it inherits m-2 (below) | proven-run |
| Role removed or login disabled | Rows go in the **same save** (User `on_update`; ERPNext's Left disables the login through a real `user.save`, which fires it). **Content is cut at once either way**, because the hook re-checks the role live. I disabled a probe approver's login: 14 rows went to 0 | proven-run |
| Cache cleared | Yes. The sync calls `hdel("user_permissions")` and `clear_cache(user)`, and User Permission's own `on_update` and `on_trash` also clear it (`user_permission.py:37-43`) | proven-code |
| **m-4 (new, Minor, P3; a denial, not a leak)** | Frappe runs `after_insert` **before** `on_update` (`document.py`, insert). So when a Company row is added, the sync reads the user's **old** cached permissions. My run: a Company row was added to an approver whose cache was warm. The hook then made **0** rows. A direct sync just after made **14**. Effect: that company's requests stay hidden until the next event or the next migrate. An **edited** Company row (`on_update`) is not hooked at all. Fix: clear that user's cache at the start of `on_company_permission_change`, and also hook `on_update` | proven-run (0 against 14); the cause is proven-code |
| Not checked | Disabling the Role record itself. Deleting the approver's own Employee record. Many approvers saving at once | not checked |

## R3-4 · m-2 is raised from P3 to **P2: fix before release, or Surbhi accepts it in writing**
- **Proven-run (rolled back):** I made a Loan Approver with no Employee record. I gave them a Company row for `S044F Flatness Company` with "applicable for: Attendance" only. `_approver_companies` returned that company, and `advance_query_conditions` returned `company in ('S044F Flatness Company')`. The sync then wrote one Employee row for each of the company's 14 staff.
- **Scenario:** at a tenant with more than one company, an approver of company A is given company B **for attendance only**. That approver then reads every company B request: the reason and the amount. They also see company B staff in the employee search.
- **Why it is now P2:** it is the only path left in this slice that crosses a company line (priority 2). It needs an admin's act, which keeps it below a Blocker.
- **Fix, one filter on the existing line:** count a Company row only when `applicable_for` is empty or is Employee Advance.

## R3-5 · Comments, including Website Manager: **closed**
- **Proven-run, Website Manager only:** I made a login whose only role is Website Manager, plus one comment on a request and one on an Employee (the control).
  - The Website Manager's Comment list showed the Employee comment only.
  - `has_permission` gave False on the request comment and True on the control.
  - Opening the request was refused (PermissionError).
- Frappe's `form.load.get_comments` is not whitelisted (**proven-code**). The other roles are in 04 V6 (tester, over HTTP).

## R3-6 · `request_guard` and the in-process path
- **Confirmed.** `request_guard.drop_permission_skips` removes `ignore_user_permissions` and `ignore_permissions` from `frappe.local.form_dict` (`request_guard.py:29-37`). It is registered in `before_request` (`hooks.py:38-41`). It runs after `init_request` builds the form dict (`frappe/app.py:214-245`). **proven-code.** The tester's spy saw the flag arrive as False (04 V1).
- **Does the in-process path still matter? Hardly, for this slice.**
  - The Property Setter is gone. So Frappe itself now refuses the flag for `Employee Advance.employee` (417, 04 V1).
  - Our app passes the flag in no Python call: grep, outside tests, finds only the removal code. **proven-code.**
  - A Server Script author is a System Manager. They already have `frappe.get_all`, which skips every permission. **inferred.**
  - Background jobs and bench console carry only what the code passes them. **inferred.**
- The flag still works in process for stock links marked "Ignore User Permissions" (for example `Employee.reports_to`). That is product-wide, not this slice.

## R3-7 · SEC and PRIV table, updated (only changed rows; the rest stand as in §1)
| Req | Was | Now | Why |
|---|---|---|---|
| SEC-1 read on every door | partial | **partial (m-2 only)** | B-1 and M-1 closed. m-2 open |
| SEC-3 least rights | met | **met** | Option E: Employee 1 row, other doctypes own only (04 V2). Search side effect accepted by Surbhi 8 Dec |
| PRIV-2 reason and money to §3 people only | partial | **partial (m-2 only)** | as SEC-1 |
| PRIV-4 "your manager cannot" | met | **met** | the count is now hidden too (R3-1) |
| PRIV-6 leavers | met for send and approve | **met** | read side closed (R3-2) |
Unchanged: SEC-4 partial (D2 Desk, accepted), SEC-5 partial (portal approve not built), SEC-8 and PRIV-3 not built, PRIV-5 not met by design (switch-on gate).

## R3-8 · Residual risk, changed rows
| # | Risk | Owner | Accepted |
|---|---|---|---|
| B-1, M-1 | closed | n/a | n/a |
| m-2 | cross-company read through a narrow Company row (P2) | engineer to fix, or Surbhi to accept | not yet |
| D3 | no-record approver keeps scope; offboarding by unlinking the Employee leaves access (P3) | Surbhi | not yet |
| m-4 | Company row added to an approver: rows can miss until the next event (denial) | engineer | not yet |
| Option E side effect | own-company names and IDs in one search | Surbhi | **8 Dec 2026** |

## Subtract pass
Removed: re-running the 23-check option E probe (04 V2 did it), a performance note (DevOps owns the 4 s sync; 04 V9), and a finding about the Error Log holding a user id (the Error Log is System Manager only, and the id is a login name).
