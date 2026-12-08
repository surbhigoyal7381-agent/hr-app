# 095 · D1 approach check: "treat Loan Approver like an HR role" (8 Dec 2026)

Author: `hrms-security-privacy-engineer`. Analysis only, no code changed. Risk tier 1 (who sees what).
I did not write the proposal or the fix-round-1 code, so no self-review conflict.

## Recommendation, first

**Do not exclude Loan Approver from the ALV-249 own-record row.** Proven below: it gives the approver
every colleague's Employee record and every colleague's Salary Structure Assignment in their company,
and in **every company** when the approver has no Company User Permission (the fallback 01c allows).
It also strips their line-manager rows. It breaks SEC-3 ("Loan Approver: nothing on Employee").

**Use option E instead:** keep the own-record row exactly as it is, and give each Loan Approver extra
User Permission rows "Employee = X, applicable for **Employee Advance** only", one per employee of the
approver's companies. A row with `applicable_for` widens only that one doctype. Proven on test_site:
Employee read stays at 1 row, Salary Structure Assignment stays at 1, and the architect's search door
shows the approver only their own company's names (11, not 38). A plain employee is unchanged (1).
Remove the Property Setter, and delete it on migrate, as planned.

## How I checked

- **Proven-run:** test_site on `alv095-bench` (Frappe v16.35.0), one Python script piped in over
  stdin, every write rolled back, user-permission cache cleared after. The Property Setter was turned
  off in process memory only, so the run shows the state after it is removed.
- People: `a095.la` (roles Employee + Loan Approver, Company User Permission on "A095 Company") and
  `a095.e1` (Employee). I added the own-record row inside the transaction to copy a real sign-in:
  test_site holds no such rows between test runs (proven: `a095.la` had only the Company row).
- **Data shape (proven):** test_site has 38 employees in 4 companies; 9 Salary Structure Assignments
  in A095 Company; **0** Salary Slip, Expense Claim, Employee Advance, Attendance Request and Shift
  Request rows anywhere; Attendance (2) and Leave Application (1) only in one other company. So a 0
  for those doctypes below proves nothing. The doctype-by-doctype answer for them rests on the
  permission rows, which I did read.
- **Proven-code:** `own_record_permission.py` (`excluded_roles`, `_due`, `sync`), `manager_scope.py`
  (`never_restrict`, `grant`, `sync_for_manager`), `advance_access.py`, Frappe
  `model/db_query.py:1100-1150` (`add_user_permissions`), `permissions.py:353-440`
  (`has_user_permission`), `desk/search.py:97-105`.

## 1 · What a Loan Approver would read if the role were excluded

`excluded_roles()` is built from the roles that read Employee, plus System Manager and Administrator
by name (`own_record_permission.py:55-59`). Loan Approver has no Employee row, so the proposal means
adding it by name. The approver keeps the **Employee** role (fixture and DTC staff accounts), and the
Employee role reads all of the doctypes below with no "own records only" flag (proven-run: the Custom
DocPerm / DocPerm rows, `if_owner = 0` on each). With the own-record row gone, only a Company User
Permission narrows them.

| Doctype | Today, real sign-in (proven-run) | Excluded, Company UP on A | Excluded, no Company UP |
|---|---|---|---|
| Employee (list, `/api/resource`, search) | 1 (own) | **11, all of company A** (proven-run) | **38, all 4 companies** (proven-run) |
| Salary Structure Assignment (base pay) | 1 | **9, all of A** (proven-run) | **10, 2 companies** (proven-run) |
| Salary Slip | own only | all of A (inferred: read 1, if_owner 0; no rows to show) | every company (inferred) |
| Attendance, Leave Application, Employee Checkin, Attendance Request, Shift Request, Expense Claim, Employee Grievance | own (+ tree, + manager rows) | all of A (inferred, same reason) | every company; Attendance 0 to 2 and Leave 0 to 1 shown in another company (proven-run) |
| `has_permission` on an employee of company B | refused | refused (proven-run) | **allowed** (proven-run) |
| Employee Advance | own only (that is D1) | company A (the slice's own hook decides; inferred, no rows to show) | own company (hook fallback) |
| Additional Salary, Appraisal | refused | refused (proven-run) | refused (proven-run) |

Anything else linked to Employee (85 non-child doctypes on test_site, proven-run count) where the
Employee role has read loses the own-record narrowing too (inferred).

## 2 · manager_scope.py: yes, it changes

`never_restrict()` uses the same `excluded_roles()` (`manager_scope.py:47`, `:66-73`). A Loan Approver who
is also a line manager would get no manager rows (`grant` returns 0, `:84-88`), and `after_migrate`
would delete the ones they have (`sync_for_manager`, `:154-163`) (proven-code). Because a row only
narrows, losing them **widens**: Attendance, Employee Checkin, Attendance Request and Leave Application
go from "own + direct reports" to "the whole company", or every company with no Company UP
(inferred from the table above). The portal team pages decide the team in their own code
(`attendance_correction.team_days`, says the `manager_scope.py` docstring); **not checked** whether any of
them leans on these rows.

## 3 · Multi-company

With a Company UP that applies to all doctypes, the approver stays inside company A on Employee and
on Salary Structure Assignment (proven-run), and on the others by the same rule (inferred). Without
one, nothing holds them in their company (proven-run: 38 employees in 4 companies). The slice
allows an approver with no Company UP (`_approver_companies` fallback, `advance_access.py:79-90`), so
the proposal is a **cross-company** exposure on that path. Minor m-2 also applies: a Company UP given
for one doctype only still counts for requests (inferred).

## 4 · Options, ranked by risk, then size

| # | Option | Risk | Size | Verdict |
|---|---|---|---|---|
| E | Keep own-record row; add "Employee = X, applicable for Employee Advance" rows for each employee of the approver's companies | Low. Proven: Employee 1, SSA 1, other company refused, ESS search 1. Widening: the approver can look up names and IDs of **own-company** staff in the Employee search with Employee Advance as reference (11) | Medium: about 40 lines of sync, the same shape as `manager_scope`. Rows = approvers x staff (DTC about 600 staff each) | **Recommended** |
| P | Proposal: exclude Loan Approver | High. Section 1 and 2. Breaks SEC-3 | Small: one name in a set | Reject, unless Surbhi accepts it in writing |
| A | Own-record row as 84 narrow rows, all doctypes except Employee Advance | High. Proven-run: the Employee search with reference Employee Advance returns **38, all companies** (Frappe counts only rows "applicable for" the reference doctype, `db_query.py:1135-1140`). Any new doctype linked to Employee is open until added | Large, and it rots | Reject |
| B | Approver reads only through whitelisted endpoints with `ignore_permissions` | Medium. Every door hand-written; adds bypasses | Large. Approval runs in the Desk form today (`decide_advance` is a submit hook; brief D6), so there is no portal approver screen to fall back on | Reject |
| PS+ | Keep the Property Setter and wrap `search_link` | High. The flag also skips the link check in `has_user_permission` (`permissions.py:428`) and other doors I have not listed (lesson 2) | Medium | Reject |

**What option E must get right** (for the engineer; I set the rule, not the code):
- Rows are written only for holders of Loan Approver, only `allow = Employee`, only
  `applicable_for = Employee Advance`, never `apply_to_all_doctypes`. Never touch any other row.
- Which employees: all employees (any status) of the companies `_approver_companies` returns. The
  rows only need to be a superset; the slice's own hook still decides. So joining is the only event
  that adds work.
- When: at the approver's sign-in (the ALV-249 hook already runs there), on migrate, and when an
  Employee is created or changes company. Remove all such rows when the role goes or the login is
  disabled. A missed sync is a **denial** (a request not shown), never a leak.
- Fails closed: if the sync errors, the approver sees only their own request, as today.
- Cost (inferred): each approver's cached permission list grows by about 600 entries at DTC, and the
  Employee Advance list query carries an `IN` list of that size. DevOps to confirm against `nfr-budget.md`.

## 5 · "Sees the full staff list like HR" as a generic default

**Not acceptable as the default.** SEC-3 (01c) already says the approver gets nothing on Employee, and a
tenant can give Loan Approver to an accounts clerk. Under the proposal
that clerk reads every colleague's record and base pay, across companies if no Company UP. Counsel's
1 Nov view (memory `alv249-counsel-advice-nov1`, Surbhi's paste, not counsel in writing) was that
exposure to staff logins is a breach even with no logged read. **Decision for Surbhi** only if she
still prefers option P: she would be accepting that every Loan Approver reads the whole company's
Employee and pay records, and SEC-3 would have to change. I do not recommend it.

## 6 · Tests option E needs (over a real sign-in: `POST /api/method/login`, then HTTP calls)

Seed first, so a 0 means something: in company A, one colleague's Salary Slip, Salary Structure
Assignment, Attendance, Leave Application and Expense Claim, plus one Employee Advance in A and one in B.

1. **The architect's door, plain employee:** `search_link("Employee", "", reference_doctype="Employee
   Advance", ignore_user_permissions=1, link_fieldname="employee")` as an ESS login returns 1 row.
   Break-test: put the Property Setter back, watch it return every employee, restore.
2. Same door as the approver: returns only company A employees, none from B; same without the flag.
3. Approver: `GET /api/resource/Employee` returns 1 row; `GET /api/resource/Employee/<B person>` refused;
   `search_link("Employee", "")` with no reference returns 1.
4. Approver: Salary Structure Assignment, Salary Slip, Attendance, Leave Application, Expense Claim
   lists return own rows only (the seeded colleague rows absent).
5. Approver: Employee Advance list returns the A request, not the B request; opening the A request in
   the Desk form and submitting it works (D1 itself). Break-test: delete the approver's new rows, watch it fail.
6. Approver with no Company UP: requests of own company only; Employee still 1.
7. Approver who is a line manager: the four manager rows survive a migrate; a non-report's Attendance refused.
8. Migrate on a site that holds the Property Setter removes it.
9. Loan Approver role removed, or login disabled: the Employee Advance rows are gone. New joiner in A:
   their request is visible to the approver after the chosen sync point.
10. HR Manager and System Manager results unchanged from 04-test-report.

## Residual risk

- Option E lets an approver see names and IDs of own-company staff in one search. **Acceptable
  simplification**, needs Surbhi's yes (not yet given).
- Not checked: whether Employee role reads permlevel 2 Employee fields; any tenant's own rows (DTC has
  hand-made ones); performance at DTC size.

## Subtract pass

Removed from my draft: a full re-test of all 17 doors (only the doors this change touches are listed);
a proposal to wrap `search_link` (rejected above, not needed with E); a new setting to choose option E or P.
