# ALV-729 - Data to review is for System Managers only (implementation notes)

Built on `origin/dev` 896c69d2, worktree `.claude/worktrees/alv-729-data-review-sm`, branch
`slice/alv-729-data-review-sm`. Local only. Approved by Surbhi on 19 Dec 2026.

Rung of the ladder: new code, smallest possible. No setting, no new DocType, no DocType JSON change.

## What changed, file by file
| File | Change |
|---|---|
| `alvoraa_portal/data_review.py` | `may_open_data_review()`: Administrator or System Manager, nobody else. `_require_hr` became `_require_system_manager` (refusal: "Only a System Manager can open Data to review.", still `refuse(..., "SEC-7", endpoint)`). `open_count_for_hr` returns 0 for anyone else. `_hr_managers` became `_system_managers` (the morning email). `_save_kept_record`: the one save that skips the role check (see below). `HR_ROLES` removed (unused). |
| `alvoraa_portal/hr_api.py` | `_with_review_count` only for `is_system_manager`. `get_hr_analytics` sends `review: None` unless System Manager. |
| `alvoraa_portal/frame_api.py` | `review_open_count` in the frame only for `is_system_manager`. |
| `public/js/ess/next-frame.js` | Menu entry `company/data` shows when `f.is_system_manager` (was `f.is_hr`). |
| `public/js/ess/portal.js` | Old frame `nav-data-review` follows `roles.is_system_manager` (was a copy of the Analytics rule). |
| tests | see below |

## Findings
1. **Plain System Manager scope.** `hrms/alvoraa_hr_core/access.py permitted_companies` gives a System Manager (and Administrator) EVERY company on the site; `org_figures.hr_scope` then narrows by Branch User Permissions only. So a plain System Manager sees all companies' records, as they already could everywhere else. No new rule written. A Company User Permission does NOT narrow a System Manager. A System Manager limited by a Branch permission is limited by branch only (not by company), so one Branch record shared by two companies shows both. Not a new exposure (a System Manager has every company anyway), but a branch-limited System Manager is not a company-limited one.
2. **A plain System Manager could not confirm.** The DocType gives System Manager read + report only; write is HR's. `data_review_confirm` checked `frappe.has_permission(..., "write")` and saved with the caller's rights, and the page re-check saved the same way, so the only person allowed would have been refused. Fix: the write-permission check is removed from confirm (the gates around it stay: System Manager only, company, branch, record kind, controller flags) and both saves go through `_save_kept_record`, which sets `ignore_permissions`. The ceiling in `test_portal_security_010` for `data_review.py` goes 0 -> 1, with a comment. This is a deliberate bypass; it does not give any new person write access (the controller still refuses every save without `via_rule_check` / `via_confirm`).
3. **Desk (unchanged, as told).** HR Manager / HR User keep read + report + write on "Alvoraa Data Review Item" in Desk, narrowed by the existing company/branch hooks (`item_query_conditions`, `item_has_permission`). The controller refuses any hand edit, so write is empty in practice. The ALV-440 desk bell is no longer sent to them.

## Acceptance
- HR refused by the page API and confirm: `test_personas_012` (`test_alv729_hr_without_system_manager_...`).
- Plain System Manager allowed and can confirm; HR+SM allowed; Administrator allowed.
- Menu and count hidden for HR in both frames: `next_frame_test.js`, `test_data_review_page_012`, `test_frame_api_034`.
- Analytics summary absent for HR: `test_personas_012`.
- Morning email to System Managers, not HR Managers: `test_punch_feed_alv440`.
- Records and the morning check untouched: `test_morning_checks_012`, `test_flag_drift_alv573` still pass.

Existing tests that assumed HR sees it now use System Manager personas (`test_data_review_012`, `test_morning_checks_edges_012`, `test_punch_feed_alv440`, `test_personas_012`). Removed because the situation can no longer exist: "HR of another company cannot confirm Kavya records" (HR is now refused outright, tested), "store HR same branch name in another company" and "store HR with no employee is not linked" (a System Manager always has every company).

## Seven dimensions, before and after
| Dimension | Verdict | One line |
|---|---|---|
| Performance | neutral / slightly better | One role lookup per call; the analytics page no longer runs the summary query for HR. |
| Security | improves, one declared bypass | Fewer people can read these records via the portal; the one new bypass is behind four gates. |
| Reliability | neutral | `open_count_for_hr` still never raises; the page re-check no longer fails silently for System Managers. |
| Scalability | neutral | No new query. Mail goes to System Managers (a handful). |
| Maintainability | neutral | One rule function used in five places; one named bypass. |
| Data integrity | neutral | No record deleted or changed; same controller flags. |
| Compliance / privacy | improves | Counts of absence and leave now reach fewer people (need-to-know). |

## Not done / gaps
- Desk access left as told (intentional).
- Existing Notification Log rows already sent to HR are not removed (temporary: they only link to a Desk record HR can still read).
- A tenant with no enabled System Manager that has an email gets "nobody to tell" in the error log, as before for no HR Manager.
