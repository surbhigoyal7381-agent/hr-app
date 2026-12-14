# 07 — DevOps inputs: slice 177, approval levels for attendance regularization

## §1 Brief (14 Dec 2026)

Read on worktree `177-approval-levels` at `bcc069d56` (origin/dev): `attendance_correction.py` (`install_review_fields`, `after_migrate`, `on_submit`) and greps. Nothing was run. No server query was made.

**Nothing blocks this slice. Run cost is low. The only real risk is the requests already waiting (in-flight rows).**

1. **What it adds to run** (proven): the app already adds Attendance Request custom fields in `install_review_fields()`, run from `after_migrate` and `after_install` through `create_custom_fields`. `alvoraa_decided_as` is one of them. The new fields (mode, manager-cleared mark, cleared by / on) go the same way: one `ALTER TABLE` on Attendance Request per tenant at migrate, plus one tenant setting. Row counts are small (inferred; DTC not counted).
2. **No new moving parts** (inferred): no patch, worker, queue or scheduler job. No `sendmail` or realtime call in `attendance_correction.py`, so level 1 reuses the existing manager notice; email stays muted on production. **Not checked:** how `inbox_api.py` and `to_review` build the approvals-page counts. Open question: do the page and its count key off "Waiting" only? If so, "manager cleared" must still count as waiting for HR.
3. **Migration risk on DTC's live rows:** a new Select field with a default writes that default onto every old row. Use **no default and no backfill**, the same rule `alvoraa_decided_as` follows. An empty mode is read as "today's rule". Never write a value into old rows by a patch. Then in-flight requests keep today's rule even after the setting is switched on.
4. **Rollout order** (recommended):
   - (a) Release with the setting at "unchanged", so the release changes nothing.
   - (b) Verify on a fresh site built the way CI builds it (`after_install` must create the fields).
   - (c) Rehearse migrate on a DTC copy.
   - (d) Dev first, then main.
   - (e) Only then switch DTC to "manager then HR". That is a separate step, on the founder's word.
5. **Red flags:**
   - **Level 1 must be checked by the server.** The new endpoint for Employee-role managers runs the scope check itself (`_refuse_outside_scope`) and sets the mark with `db_set`. It does not use a broad `ignore_permissions`.
   - **The Desk can still submit.** HR or a Shift Supervisor can submit from Desk and skip level 1. `on_submit` only handles status. Decide whether a Desk submit may skip level 1.
   - **The mode is stored at raise time.** Bulk and held-day sends must write "HR only" explicitly.
   - **Workflow conflict.** `_refuse_if_workflow_governs` (ALV-434): a tenant with its own Workflow stays excluded.
   - **The mark can go stale.** The manager can change after the mark is set, so store who cleared it as well as the fact.
6. **Rollback:** redeploy the previous tag with migrations off. The extra columns stay and are harmless. Not checked: that the previous tag exists in the registry production pulls from.

Priority: P3. Decision: _(founder)_

## §2 Design (14 Dec 2026)

Read on worktree `177-approval-levels` at `89ae729fa`: `01b-ux-design.md`, `attendance_proof.py`, `attendance_correction.py` (`to_review`, `_may_review`, `decide_gates`), `expense_evidence.py` (`open_evidence`, `scope_has_permission`), `scripts/check_portal_assets_gate.py`. No server, tenant or live portal was touched. No page was timed.

**Nothing blocks the design. Two things need a decision before the spec: who may open a proof file (OPS-4), and how the two new HR groups are counted (OPS-3).**

| ID | Recommendation | Why, with label | Level | Decision |
|---|---|---|---|---|
| OPS-1 | No new file or library. Put the new words and rows in `portal.js` and the server. Add no image. | **Measured today (local read):** `portal.js` is 1,614,680 bytes raw, 436,284 gzipped. This slice adds a few strings and row markup, so it is small beside that (inferred, not built). **Proven:** `check_portal_assets_gate.py` checks only that the three assets exist and are not empty. There is no size limit anywhere in `scripts/`. So nothing stops growth, and nothing will flag this slice. | FYI | |
| OPS-2 | Manager's Approvals list on a 3G phone: keep the 099 paging and one request per page load. Show only text and a "View" link. Never load the proof file into the list. | **Proven:** `to_review` reads 50 rows (the count is not capped). Proof rows come from one `File` query (`private_files`) and one view-log query (`_views`), whatever the number of rows. **Inferred:** the manager list adds rows, not queries. **Not checked:** the 2.5 s budget on a 3G profile for this page. The 436 KB script is cached 30 days, so it matters on first visit only. Recommend one timed run on a 3G profile at build. | Recommend | |
| OPS-3 | "With managers" and "Declined by manager": count with one grouped query each, with the 14-day filter and a row limit inside the query, not after it. No loop that asks per request. No cache. | **Not checked:** how the Inbox counts are built (`get_nav_counts` and the `count_fn` helpers exist; I did not read them). A cache is not justified until a number misses the budget. NFR rule: the query count must be the same for 20 people as for 1,000 (`nfr-budget.md`). DTC could have hundreds under managers. Ask the test engineer to assert a flat query count. Index not recommended: no measurement. | Recommend | |
| OPS-4 | Decide how a line manager may open a proof file. Use the existing `open_evidence` route only. No new route and no public URL. | **Proven:** files are private (`is_private=1`) and opened through `open_evidence`, which asks the parent's read permission and writes the view log. `scope_has_permission` lets anyone who is not HR pass, so a manager's scope rests on Frappe's own Attendance Request read rule. **Not checked:** whether an Employee-role manager can read a direct report's Attendance Request today. If not, they will be refused at "View" and can never verify. The fix must be a scope check for direct reports, not a wider role. Also: **the manager's view must land in the same view log**, because `verify_proof` trusts that log. | Recommend | |
| OPS-5 | Build risk 1: `verify_proof` starts with `_may_review()` (the submit permission), so an Employee-role manager is refused today. Add a level-1 path for direct reports that uses `decide_gates` or the same scope check as clearing. Do not loosen `_may_review()` for everyone. | **Proven** in `attendance_proof.py` line 208 onward. Cost of ignoring it: every manager screen shows a button the server refuses. | Recommend | |
| OPS-6 | Build risk 2: the manager's check needs its own fields. 103 stores one verifier in three fields (`alvoraa_proof_verified_by/_on/_file`). Add its own fields, set with no default and no backfill (same rule as OPS in §1). | **Proven:** `_still_verified` and `proof_rows` read those three fields, and HR's bulk "Approve N verified" trusts them. Reusing them would let HR's bulk approve rows HR never opened. Resetting them on clear is the alternative, but it loses the manager's trail. Engineer chooses; I advise the separate fields. | Recommend | |
| OPS-7 | The server must refuse "Clear for HR" when the manager's check is missing, and "Approve" on a manager-cleared row when HR's check is missing. Hiding the button is not the gate. | **Inferred** from the design (S5). Same reasoning as 103's `require_proof_before_approval`. | Recommend | |
| OPS-8 | Never expose: (a) a manager's decline reason to anyone but the employee, that manager and HR in scope. (b) Other managers' reasons or names. (c) A proof file name or URL in any list or in the notification. (d) A count or list of slow managers. | **Inferred** from brief §12 and the design. **Not checked:** what a decline sends the employee today (the designer flagged it too). If a bell notice or email carries the reason, it must not name the file and must go to the employee only. Email is muted on production (`MEMORY`), so a test there proves nothing. Recommend the test engineer assert it over real HTTP as a colleague. | Recommend | |
| OPS-9 | Keep the proof requirements unchanged: no new upload type, size or nginx rule. | **Proven:** this slice adds no upload. The proof cannot change from the portal (founder, 14 Dec). Storage growth: none new. | FYI | |

**Priority P2 for OPS-4 to OPS-6** (the Employee-role manager path is the one place a mistake becomes a permissions hole or a dead screen). The rest is P3 or FYI.

**Subtract pass:** I removed a recommended size gate for `portal.js`, a cache for the two counts, and an index. Each has no measurement behind it. Nothing else was removed.
