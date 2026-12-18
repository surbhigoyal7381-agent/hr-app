# Slice 186: read-only production checks (AC-52, decision D-8)

Her go-ahead: "yes, keep defaults and run the checks" (18 Dec 2026). Also recorded: **all spec defaults D-1 to D-11 kept as written in 02 §19.**

Read only, 18 Dec 2026, `compose-backend-1` (image prod-b1ba19e), `bench --site <site> mariadb`, SELECT statements only. 7 of 7 sites. Counts only, no names read.

| Check | alvoraa.co | dtc | grace | aahr | demo | teemac | tft |
|---|---|---|---|---|---|---|---|
| (a) slips with a non-empty `_comments` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| (b) Document Follow rows on Salary Slip | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| (c) enabled users with Website Manager (not Administrator/Guest) | 1 | 1 | 1 | 3 | 1 | 1 | 1 |
| (c) enabled users with System Manager and no HR Manager/HR User | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| (e) tenant-made Print Formats for Salary Slip | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

(a) and (b) are 0 everywhere, so AC-52 does not send this back.

**(d) Roles with read:**
- Salary Slip, stock: Employee, HR Manager, HR User (7 of 7).
- Salary Slip, custom: Employee, Employee Self Service, HR Manager, HR User (6, not tft); **Payroll team (dtc only)**; System Manager (tft only).
- Comment, stock: System Manager, Website Manager (7 of 7). No custom rows.
- Version, stock: Administrator, System Manager (7 of 7). No custom rows.

**DTC "Payroll team" (D-10):** 2 enabled users, both also hold HR Manager or HR User, so 0 lose sight of notes.

**What D-3 changes today:** the Website Manager users above (9 across 7 sites) and 1 System Manager without an HR role on alvoraa.co would stop being able to list slip notes and slip history. No slip note exists yet, so they lose nothing they can see today. Who these users are was not read.
