# Slice 178: who loses Desk goal access, on DTC, aahr and Grace (18 Dec 2026)

Run on Surbhi's word ("run the access-loss count on DTC, aahr and Grace"). Read only on production (`compose-backend-1`, image `prod-b1ba19e`), over Tailscale, 01:09 to 01:12 UTC. `transaction_writes` 0, rolled back. Logins shown shortened.

**Method.** Production runs main, which lacks `hr_scope_companies`. The script copies dev's rule line for line (`approval_lock.hr_scope_companies` + `permissions.employee_query_conditions`), using main's own `permitted_companies`, `_is_leaver` and `manageable_employees` (`access.py` is identical on main and dev, proven by `git diff`). For each enabled System User with HR Manager, HR User or System Manager: the goals and KPIs they would no longer see = records whose employee is neither in their scope companies nor in their own team.

## Answer: nobody loses any record today (proven)

| Site | Active employees | Goals | KPIs | Cycles | Appraisals | HR logins | Lose a record |
|---|---|---|---|---|---|---|---|
| dtc.alvoraa.co | 503 | 0 | 0 | 0 | 0 | 10 | 0 |
| aahr.alvoraa.co | 6 | 0 | 0 | 0 | 0 | 4 | 0 |
| grace.alvoraa.co | 103 | 0 | 0 | 0 | 0 | 6 | 0 |

Zero goals and KPIs ever, including deleted ones (Deleted Document count 0). Right database: employee counts and `alvoraa_goals` installed on each. No System-Manager-only logins on any of the three.

## Who would be narrowed once goals exist (inferred from the rule, not from data)

1. **Two admin logins would see no goals in Desk:** `adm***@dtc.alvoraa.co` (DTC) and `adm***@app.alvoraa.co` (Grace). Both hold System Manager + HR with no Company permission. Fix if wanted: one Company User Permission each.
2. **Administrator** keeps Desk reads (the rule exempts it), but **cannot open the ready list or generate appraisals** on any of the three: 0 Company permissions on each (security review m-3b).
3. **Grace, `dkr***@gmail.com`:** scope is 3 of 4 companies (no Grace Global). Grace Global has 0 active employees, so no effect today.
4. Everyone else (DTC 8, aahr 3, Grace 3) has every company of their tenant in scope: no change.

Not checked: teemac, tft, alvoraa.co, demo (not asked). The other 178 scope changes (Employee list by company) follow the same scope, so the same people are affected; not counted separately.

## Change made, 18 Dec 2026 01:20 UTC (Surbhi: "yes, add all five")

Production, `compose-backend-1`, through `frappe.get_doc(...).insert()`. Company User Permissions, apply to all doctypes, not default:
- DTC admin login: Durga Trading Company (`q3h7e66m7g`).
- Grace admin login: all four companies (`q4an91f86g`, `q4gop87rne`, `q4g7tth7ti`, `q4harau9av`).

Check before commit (proven): what each login sees in Company, Employee, Employee Checkin, Attendance, Leave Application, Salary Slip, Branch, Department was identical before and after (DTC e.g. Employee 654, Checkin 79,749; Grace Employee 110, Salary Slip 175). Their 178 scope now equals every company of their tenant. Strict user permissions is off on both sites.

Watch: a company Grace adds later is hidden from that admin login until a fifth permission is added.
Undo: delete those five User Permission records (Desk > User Permission, filter by the user).
