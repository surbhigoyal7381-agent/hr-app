# ALV-782 implementation notes (25 Dec 2026)

Branch `slice/alv-782-narrow-cache-clear`, worktree `194-absent-without-leave-tile`, built on origin/dev `f8ad2925`.
Frappe v16.35.0, ERPNext v16.36.0 (read in `a194-bench`). Local only. Nothing pushed.

## What was built (rung: new code in one existing file)

| File | Change |
|---|---|
| `alvoraa_portal/alvoraa_portal/overrides/employee.py` | The whole-site clear is gone. `queue_portal_forget` (from `on_update` and `on_trash`) notes who is affected; one after-commit callback deletes their `portal_ctx_<user>`. A rollback drops the list. |
| `tests/test_employee_cache_782.py` (new) | Who is forgotten in each case, what survives, the three upstream caches, and a list of every cache in our three apps. |
| `tests/test_employee_save_speed_724.py` | The four "whole-site clear after commit" tests rewritten as three for the new callback. The upstream-shape test is unchanged. |

`hr_api.invalidate_portal_context_cache` is unchanged. It still deletes during the save; the new callback covers the same logins again after the commit.

At most three reads after the commit (managers' logins, reports' logins, HR logins), for one save or five hundred.

## Differences from the plan

1. **HR logins** are HR Manager, HR User, System Manager and Administrator. The plan also said "CXO". `get_portal_context` uses no CXO role for the "nobody has a manager" flag, so there is nothing of theirs to forget.
2. **The plan's list of 21 cache families missed one:** `salary_component_values` (`hrms/payroll/utils.py:61`). It holds salary components, not employees. Nothing to clear for an Employee save.
3. The cache-list test counts writing lines per file, so a new cache inside an already listed file also fails it. It does not count request-only caches (`cache=True`, `frappe.local`, `request_cache`): they die with the request.
4. ERPNext's `reset_employee_emails_cache`, Frappe's document cache and `user_permissions` are left to their owners. `clear_cache(user=...)` was not added: `update_user` already saves the login, which does it.

## The web-push `_baseline` question (plan section 7): settled by reading the code

`web_push._decide`: when `_baseline` returns None, the check stores today's work figures and **pushes nothing** for a rise.
The whole-site clear deleted every stored figure (they are Redis keys, `web_push._remember`). So today, after any Employee
save, work that arrived since the last check is **never pushed**.

With the narrow clear the figures stay, so that rise is now pushed. **No repeat push is possible from this:** a push needs
`new count > kept count`, and the kept figure is replaced by each check that counts. So nothing extra is cleared.
What people will notice: some pushes that used to be silently lost now arrive.

## Invalidation

- Who and when: the table in the header of `overrides/employee.py`.
- Accepted staleness (ALV-782 comment 7-1204): the old HR manager's name, up to 1 hour, for a person with no manager.
- Redis down: `delete_value` swallows the connection error (read in `redis_wrapper.py`), so the save is not failed. Worst case is the 1-hour lifetime.
- A rollback to a savepoint keeps the list; the only effect is a few extra deletes.

## Seven dimensions, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | improves | Measured below. |
| Security | improves | Rate-limit counters are no longer reset by a save (tested with a marker counter). No permission reads `portal_ctx`; a missed key would mean a stale menu or label. |
| Reliability | neutral | Same after-commit and rollback pattern as before. Up to three small reads run after the commit. |
| Scalability | improves | One save costs a few keys, not the whole site. |
| Maintainability | degrades slightly | "Who depends on an Employee" is now written down and must stay true. The cache-list test guards it. |
| Data integrity | neutral, named risk | A cache that reads Employee and is added later must be cleared here. The test forces the question, it cannot answer it. |
| Compliance / privacy | neutral | No new data, no new logging. |

## Measured on ui194.localhost

One no-change save of an Employee, then the first Home load (`get_portal_context` + `get_inbox`) of another person.
Run in one Python process with a fresh Frappe connection per load, not through the web server. `frappe.enqueue` was stubbed
in the measuring script only, because the local queue is full (no worker drains it).

| Run | Keys removed by the save, before | after | First Home load after the save, before | after |
|---|---|---|---|---|
| 1 | 266 of 273 | 3 of 155 | 1,312 ms | 261 ms |
| 2 | 148 of 155 | 2 of 221 | 1,057 ms | 75 ms |
| 3 | 148 of 155 | 2 of 221 | 2,039 ms | 88 ms |

A warm Home load on the same stack is 76 to 196 ms.

## Tests

On ui194.localhost:

- `test_employee_cache_782` 14 passed, `test_employee_save_speed_724` 6 passed.
- Also passed: leaver_report_089 (47), nav_consolidation_060 (20), frame_api_034 (35), control_plane (10),
  employee_field_rights_alv215 (20).
- DOM suite: 82 run, 0 failed. `check_app_integrity.py`: 1375 checks, OK.
- **Errors that are the same with the old `employee.py` and the new one** (same test names both ways):
  employee_write_fields_alv266 (1, the rename: the local job queue is full), employee_window_084_independent (2),
  slip_attendance_lines_alv752_qa (19), and three modules that did not start at all because of an overlapping
  Fiscal Year on this site: leave_credit_rows_063, grooming_066, **web_push_201**.
- **The full portal suite was not finished.** About 9,100 test functions; I stopped it partway. What had run by
  then included the failures listed above.

Fail-first: each line of the fix was removed or changed in turn and both modules run.

| Broken | Tests that failed |
|---|---|
| own login not noted | 6 |
| old login not noted | changed login |
| managers not noted | 7 |
| old manager not noted | new manager, blank manager |
| direct reports not noted | rename, status change |
| HR flag never set | blank manager, new and deleted, status change |
| callback never queued | 11 |
| rollback guard removed | rollback |
| one callback per save | many saves queue one callback |
| `on_trash` not queuing | new and deleted |
| phone-map or permission step removed | its own test, and the five-steps test |
| whole-site clear put back | 9, including "nothing unrelated is thrown away" |

The cache-list test also failed by itself on its first run, on wrong counts in its own table.
The cached-employee-record test covers Frappe's own code and was not broken on purpose.

## Not checked

- Dev, production, and a browser click-through. No timing through the web server.
- The seven apps we did not read (the dev census found no per-person family of theirs).
- Desk "waiting for me" counts after a `reports_to` change.
- A bulk Data Import through the Desk (50 saves in one request is tested).
