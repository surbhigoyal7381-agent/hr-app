# ALV-729 - Data to review is for System Managers only (implementation notes)

Built on `origin/dev` 896c69d2, worktree `.claude/worktrees/alv-729-data-review-sm`, branch
`slice/alv-729-data-review-sm`. Local only. Approved by Surbhi on 19 Dec 2026.

Rung of the ladder: new code, smallest possible. No setting, no new DocType. One DocType JSON change: System Manager gets write on Alvoraa Data Review Item.

## What changed, file by file
| File | Change |
|---|---|
| `alvoraa_portal/doctype/alvoraa_data_review_item/alvoraa_data_review_item.json` | System Manager row gets `write: 1`; `modified` bumped. |
| `alvoraa_portal/data_review.py` | `may_open_data_review()`: Administrator or System Manager, nobody else. `_require_hr` became `_require_system_manager` (refusal: "Only a System Manager can open Data to review.", still `refuse(..., "SEC-7", endpoint)`). `open_count_for_hr` returns 0 for anyone else. `_hr_managers` became `_system_managers` (the morning email). `HR_ROLES` removed (unused). |
| `alvoraa_portal/hr_api.py` | `_with_review_count` only for `is_system_manager`. `get_hr_analytics` sends `review: None` unless System Manager. |
| `alvoraa_portal/frame_api.py` | `review_open_count` in the frame only for `is_system_manager`. |
| `public/js/ess/next-frame.js` | Menu entry `company/data` shows when `f.is_system_manager` (was `f.is_hr`). |
| `public/js/ess/portal.js` | Old frame `nav-data-review` follows `roles.is_system_manager` (was a copy of the Analytics rule). |
| tests | see below |

## Findings
1. **Plain System Manager scope.** `hrms/alvoraa_hr_core/access.py permitted_companies` gives a System Manager (and Administrator) EVERY company on the site; `org_figures.hr_scope` then narrows by Branch User Permissions only. So a plain System Manager sees all companies' records, as they already could everywhere else. No new rule written. A Company User Permission does NOT narrow a System Manager. A System Manager limited by a Branch permission is limited by branch only (not by company), so one Branch record shared by two companies shows both. Not a new exposure (a System Manager has every company anyway), but a branch-limited System Manager is not a company-limited one.
2. **A plain System Manager could not confirm.** The DocType gave System Manager read + report only; confirm and the page re-check need write. **Surbhi chose option B on 19 Dec 2026: give System Manager write on the DocType.** So the DocType JSON now has `write: 1` on the System Manager row (`modified` bumped to 2026-12-19, so migrate syncs the DocPerm; shown on a throwaway site: write 0 before, 1 after `bench migrate`). The code is back to the normal `doc.save()` and the `frappe.has_permission(..., "write")` check in confirm; there is NO `ignore_permissions` anywhere new, and the ceiling in `test_portal_security_010` stays 0. The controller still refuses every save without `via_rule_check` / `via_confirm`, so the extra right does not let a System Manager hand-edit a record in Desk. HR rows unchanged. A site must run `bench migrate` for the new right to exist.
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
| Security | improves | Fewer people read these records via the portal; no new bypass. System Manager gains write in Desk, but the controller refuses hand edits. |
| Reliability | neutral | `open_count_for_hr` still never raises; the page re-check no longer fails silently for System Managers. |
| Scalability | neutral | No new query. Mail goes to System Managers (a handful). |
| Maintainability | neutral | One rule function used in five places; no bypass. |
| Data integrity | neutral | No record deleted or changed; same controller flags. |
| Compliance / privacy | improves | Counts of absence and leave now reach fewer people (need-to-know). |

## Not done / gaps
- Desk access for HR left as told (intentional). System Manager now has write in Desk (Surbhi's choice B); controller still blocks hand edits.
- Existing Notification Log rows already sent to HR are not removed (temporary: they only link to a Desk record HR can still read).
- A tenant with no enabled System Manager that has an email gets "nobody to tell" in the error log, as before for no HR Manager.

## Test note
`test_frame_api_034.test_growth_needs_the_goals_feature` fails the same way on clean origin/dev 896c69d2 code on a fresh throwaway site ('growth' not in allowed_pages). It is not caused by this change (likely the fresh site has no goals feature; not investigated).

## Review fix round (19 Dec 2026, Surbhi: "yes to all recommendations")
- Rebased on origin/dev b0553902; six incoming commits (ALV-724, ALV-725, Slice 186, CI), none touching this slice's files.
- **M1:** HR keeps one warning on HR analytics: "Some days are left out of this figure until a System Manager checks them." The server sends HR `review: {"days_left_out": true/false}` (true when the same `doubtful_dates` condition as before holds); no count, no dates, no button. System Managers keep the full lines and button.
- **m1:** the Desk refusal now reads "...Fix the data behind them. Only a System Manager can confirm them, from Data to review in the portal." (no test; wording only).
- **SEC-7 log** test added (`test_alv729_hr_refused_by_the_page_api_leaves_one_sec7_line`).
- **m3:** new test asserts what the code does: a branch-limited System Manager reads a shared Branch in both companies. The old "another company" test is renamed: it passes because the branch names differ.
- Nits: notes line, test docstring, useless Company permissions on System Manager fixtures removed (`test_data_review_012`, `test_morning_checks_edges_012`), `next_frame_test.js` no longer uses `is_system_manager` with `is_hr: false`.
- Not done: M2 (who holds System Manager on live sites) and m2 (Custom DocPerm) need a read on the live tenants; P4 `hr_api.py:335` left alone.

## Live-site check, 19 Dec 2026 (read-only, production)
- DTC: System Managers are the unused admin login plus one HR person. DTC has its own Custom DocPerm rows (System Manager read only). Her decision: set System Manager write=1 on that row by hand after main.
- aahr: 3 System Managers, 2 of them real people. No Custom DocPerm rows.
- Grace: the only System Manager is the unused admin login. No Custom DocPerm rows. Her decision: nobody for now.
