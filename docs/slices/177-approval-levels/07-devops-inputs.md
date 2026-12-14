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
