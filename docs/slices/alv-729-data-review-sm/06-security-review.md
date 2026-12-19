# ALV-729 - Security and privacy review

Reviewer: `hrms-security-privacy-engineer`, 19 Dec 2026. Tier 1 (who can see what).
Read: worktree `.claude/worktrees/alv-729-data-review-sm`, branch `slice/alv-729-data-review-sm`,
`git diff 896c69d2..c8d51926`. Installed Frappe source read on the local bench `hrlocal-bench`
(Frappe 16.33.1). One read-only query on the local demo site `ppj.localhost`. No production access.
I did not write requirements for this slice, so this is not a builder reviewing their own work.
There is no `01c` for this ticket, so it is judged against Surbhi's decision of 19 Dec 2026.

## Verdict: SHIP WITH FIXES

The fixes are small and none of them blocks. There is no Blocker and no P0/P1 item.

## The gate - can HR get past it?

| Path | Result | Label |
|---|---|---|
| `data_review_items`, `data_review_confirm` (`data_review.py:1224`, `:1347`) | Both call `_require_system_manager` first (`:1236`, `:1366`), which calls `refuse(..., "SEC-7")` (`:1168-1169`) unless `may_open_data_review()` (`:89-99`): Administrator login or System Manager role. These are the only two whitelisted methods in the file. | proven in code |
| GET instead of POST, and the deprecated `"/"` + `cmd` route | Both routes go through `frappe.handler.execute_cmd`, which calls `is_valid_http_method` (`frappe/handler.py:84`, `:99-110`); `app.py:146-154` sends `cmd` to `handler.handle()`. In any case the role check is inside the function body, so the HTTP method does not matter. | proven in installed source |
| Menu badge count (`open_count_for_hr`, `:102-121`) | 0 unless `may_open_data_review()`, checked on the live roles, not the cached context. | proven in code |
| Portal context and frame (`hr_api.py:412`, `frame_api.py:318`) | Count added only when `is_system_manager`. | proven in code |
| HR analytics (`hr_api.py:959`) | `review` is `None` for HR: not hidden in the browser, never sent. | proven in code |
| Desk and `/api/resource` | Not changed for HR (out of scope by decision). HR still reads and lists in Desk, scoped by `item_query_conditions` / `item_has_permission`. | proven in code |
| Other readers | `grep` found no other reader of the list. `org_figures.py:118`, `:234` read the records only to work out the leaders' attendance figures (slice 012 design), not the list. | proven by grep |

## System Manager scope

- `permitted_companies` (`hrms/alvoraa_hr_core/access.py:249-250`) gives a System Manager every Company on the **site**. One site is one tenant, so there is **no path across tenants** (inferred from one-site-per-tenant; the read uses the site's own database).
- Across companies: a System Manager sees every company in the tenant. This is the same rule used everywhere else in the product ("CXO"). Acceptable. The page shows counts, dates, company and branch names, never a person (AC-36, `test_data_review_012` asserts no employee id or name).
- A Branch User Permission narrows a System Manager by branch only, not by company (`org_figures.py:78-82`). One Branch record shared by two companies shows both. Aggregate counts only. P4.

## The new `write` right (`alvoraa_data_review_item.json`)

**It widens nothing that matters.** HR Manager and HR User already had `read, report, write`; the System Manager row now matches. There is no `create`, `delete`, `import`, `export` or `share`, and no `allow_rename` (checked in the JSON). Every save without `via_rule_check` or `via_confirm` is refused by the controller (`alvoraa_data_review_item.py:57-75`, `:94-99`); a client cannot set either flag. `item_has_permission` returns True for non-read rights (`data_review.py:901-902`), so in Desk a System Manager could add a tag, comment or file to a record; a System Manager can already change role rights. No new `ignore_permissions`. Before `bench migrate`, a System Manager's confirm is refused, so the failure mode is safe.

## Who gets the morning alert (`_system_managers`, `data_review.py:966-979`)

- On `ppj.localhost` the only System Manager besides Administrator is the tenant `admin@` login, with **no Employee** (read-only query, masked). The note "a tenant's HR admin usually also holds System Manager" is in memory (`grace-performance-module.md`); I could not check who holds the role on DTC, Grace or aahr.
- Content: counts, dates, company and branch names; `_words_for` says "No person in either" and `_line` (`:938-964`) formats only counts. So an operator login gets **operational data about the tenant, not personal data** (inferred from the code).

## Findings

1. **Major / P2 - the punch-feed alarm (ALV-440) may now reach no human.** If a tenant's only System Manager with an email is the operator `admin@` login, the bell goes to an account nobody watches. Email is muted, and the tenant login domains have no mailbox (memory). Worse, `sent` counts it, so the "nobody to tell" log line (`data_review.py:1057-1060`) does not fire. Before HR Managers got it. Fix or accept: check which real people hold System Manager on DTC, Grace and aahr before main; or accept in writing. Owner: Surbhi.
2. **Minor / P3 - no test for the new SEC-7 log line.** `refuse()` still logs (`access.py:96-98` calls `log_refusal`, written to `security.log` at INFO since ALV-391), but only the SEC-13 refusal is checked by a test (`test_data_review_012.py:193-197`). Add one assertion that an HR refusal calls `log_refusal` with `"SEC-7"`. Proven in code; not run.
3. **Minor / P4 - `hr_api.py:335` treats the "Administrator" role as System Manager; the gate checks the Administrator login.** If the two ever differ, the menu shows and the server refuses. Safe, only confusing.
4. **Minor / P4 - stale words.** `03-implementation-notes.md` says "no DocType JSON change" in the rung line; the `test_personas_012` docstring says the DocType gives System Manager "read only". Both are wrong now.
5. **P4 - alerts already sent stay in HR's bell** (named in the notes). They link to a Desk record HR can still read. Temporary debt; removed by time.

## Privacy (DPDP role-based scoping)

Fewer people now see these counts in the portal. No new personal data, no new copy, no new export, no new public route. Neutral to better. No legal question arises; no obligation re-checked for this review.

## Not checked

- Tests not run by me (the shared bench mounts a stale checkout). The engineer reports a run on a throwaway site.
- Who holds System Manager on live tenants (needs a read-only query on each tenant, with Surbhi's go-ahead).

## Residual risk - needs Surbhi

| Risk | Label | Accepted by / date |
|---|---|---|
| Finding 1: punch-feed alarm may reach only an operator login | temporary debt (removed by naming real System Managers per tenant) | open |
| HR keeps Desk read and write on these records | intentional trade-off (her decision) | Surbhi, 19 Dec 2026 |
| A System Manager sees every company in the tenant | intentional trade-off (existing CXO rule) | open - confirm |

Subtract pass: removed a restatement of the diff and a STRIDE table. Nothing else to delete.
