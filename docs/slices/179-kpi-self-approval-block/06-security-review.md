# 06 · Security review — slice 179 (ALV-692, KPI self-approval block)

Author: `hrms-security-privacy-engineer`. Written 15 Dec 2026. Risk tier 1. Advice only: the user decides.

**Conflict of interest, said first.** SEC-3 and SEC-4 were written by this same agent role, in slice 178's
`01c`. This review found a door those requirements did not name (F1). Please have the
`hrms-technofunctional-reviewer` look at whether SEC-3's list of doors is complete now.

# Fix round 1 re-review (15 Dec 2026), the current verdict

## Verdict: **Ship-with-fixes** (no Blocker is left; one P3 and one test leak for the engineer)

**F1, the P0, is closed on both branches. I proved it by re-running every probe.** Every row door I opened in round 1
now answers 403, and nothing changes. A row added inside a parent save, Data Import, and row delete are refused
too. The real approve, log and evidence paths still work. F2 and F3 are closed.

What is left does not block shipping:
- **N1 (P3, a broken screen, fails safe):** a manager who did not create the goal now sees the "Save progress" box. Pressing it fails with an empty 403.
- **N2 (P3, a test leaves rows behind):** one new test leaves a committed KPI on the site after every run.
- **The DPA line is still not true.** That is because of 178 SEC-5, not 179 (see the end of this section).

### What I re-read and ran

| | Dev | Hotfix (for main) |
|---|---|---|
| HEAD | `3f4749c91` (code `9dcc4751d`, tests `e5c16be6a`) | `cc9e8ae9a` (code `5fa9ec32a`, tests `cc9e8ae9a`) |
| Container, site | `a179-bench`, `test_site` | `a179m-bench`, `test_main` |

- I read the code diff `a209be4da..9dcc4751d`, outside tests: `approval_lock.py`, `hooks.py` and `goals_api.py`.
- `approval_lock.py` is byte-identical on both branches (proven with `diff`). `hooks.py` differs only by the dev-only Goal Check-In rows from slice 176 (proven).
- I ran four scratch probes on both stacks, piped in: `probe179.py`, `probe179b.py`, `probe179c.py` and `probe179d.py`, all in `/private/tmp/claude-501/s/474549855806/scratchpad/`. They use the slice's own fixtures.
- Who I tested as: the same made-up Employee-only owner and Active manager as in round 1. I added that fixture's System Manager-only user, and Administrator for Data Import.
- No source edits, no `docker cp`. I started the `a179-*` containers and stopped them again.

### Probe results, the same on both branches (proven by running it)

| # | Door | Round 1 | Now |
|---|---|---|---|
| P1 | `PUT /api/resource/KPI Progress Log/<row>`: approve your own | 200, Approved | **403**, still Pending |
| P2 | `PUT /api/v2/document/KPI Progress Log/<row>` | 200 | **403**, still Pending |
| P3 | `frappe.client.save` of the row | 200 | **403** |
| P4 | `frappe.client.bulk_update` on the row | 200, saved | 200 with the row in `failed_docs`; stored row still Pending |
| P5 | Approved row's value 8 → 999 | 200, 999 | **403**, still 8 |
| P6 | Evidence row Approved + 1000, then `recalculate_progress` | goal 100% | **403**; goal still 0% |
| P7 | Pending value 8 → 999, then the manager approves | number 999 | **403**; approval gives 8 (F2 closed) |
| P9 | `POST` a new Approved row naming the manager | 200 | **403**, nothing added |
| P10 | `savedocs` of the row | 200 | **403** |
| P12 | `PUT /api/resource/KPI` adding a **new** Approved row inside the parent | not tried | **403**, nothing added |
| P13 | `PUT /api/resource/Individual Goal` adding a new Approved evidence row | not tried | **403**, nothing added |
| P14 | **Data Import** as Administrator (`Importer.insert_record` / `update_record`, Frappe's own import code) | not tried | KPI arriving with `actual_value` 9: **refused**. KPI arriving with an Approved row: **refused**. Update of a Pending row to Approved: **refused**, row still Pending. Harmless controls (insert, update of the description): saved. So the refusals are the lock, not a bad file. |
| P15 | `DELETE /api/resource/KPI Progress Log/<approved row>`, then `frappe.desk.reportview.delete_items` | not tried | 403; `delete_items` answered 200 but the row is still there |
| P16 | `set_goal_progress` as a System Manager with no HR role | allowed (F3, inferred) | **refused** (SEC-4 message) |
| P17 | Real paths: `log_kpi_progress`, then the manager's `approve_kpi_update`; `submit_goal_evidence`, then the manager's `approve_evidence` | — | All work. KPI number 3; goal 40% |
| P8 | Employee lowers their own target after approval (178 SEC-5, out of scope) | 200, 200% | **still 200, 200%**. Expected: not in 179 |

### Doors still to name

- **Row insert inside a parent save:** the parent lock refuses it (G1). Proven by P12, P13 and P14.
- **`frappe.db.set_value` callers reachable from a request.** I grepped our apps outside tests and patches for `db.set_value`, `db_set` and SQL `UPDATE`. On these doctypes, only the evidence approve and reject paths write a decision field (`evidence.py` 120 and 138). Both sit behind `_assert_can_validate` → `approver_kind`. The other writers set `status`, `appraisal_cycle` or the cascade total (`hr_api.py` 3877, `performance_api.py` 1285-1326 and 2627, `goal.py` 128). None writes a score or approval field (proven by reading each line).
- **Who can set the server flag:** only `approve_kpi_update`, `approve_goal_update`, `set_goal_progress` and `recalculate_progress` set it (`git grep`, proven). Each one loads the record from the database and writes only server-computed values.

### Requirements, now

| Req | Status | Evidence |
|---|---|---|
| **SEC-3** | **Met** | Parent lock plus `refuse_row_save` on the three row doctypes (`approval_lock.py` 106-122, `hooks.py` 36-49). P1-P15 refused on both branches, including Data Import. The engineer's row-hook break test (6 failures and 1 error with the hooks removed). |
| **SEC-4** | **Met** | `refuse_unless_approver` in all four approve and reject calls, and now in `set_goal_progress` (`goals_api.py` 916-922). P16. The engineer's F3 test (System Manager alone, System Manager with HR role and no Company permission, other-company HR, an Inactive manager, HR who left). The row doors no longer let anyone mark a row Approved. |
| R1 own reading | Met | P1-P4, P9, P10, P12 |
| R2 own KPI number | Met | Round 1 tests and P14 (import with `actual_value`) |
| R3 goal progress and rows | Met | P6, P13; parent tests |
| R4 approved row frozen; Pending row | Met | P5, P7, P15. **Changed by fix round 1:** a Pending row's value and date are now frozen as well (F2). The plan's "Pending can still be edited" is reversed on purpose. |
| R5 approval still works | Met | P17; the test report's break tests |
| R6 other writers | Met | P17 (evidence submit, approve and recalculate) |
| R7 approver rule | Met | Round 1, plus P16 |
| R8 Q1, Q2 | Met | Unchanged |
| R9 no personal data in the log | Met | Round 1 log lines read. The new `refuse_row_save` passes only the rule, "approval lock (row)", the doctype and the row name (`approval_lock.py` 117-121, read). |
| R10 pin | Met | The engineer's notes say the row hooks are now pinned as well (`test_alv692_pin_the_row_hooks_are_wired`). Break-tested by the engineer; I did not re-run that test alone. |
| OPS-1 | Met | Still no JSON or patch |
| OPS-2 | Met | Pins for the parent and row hooks |
| OPS-3 | Partial | The demo seeds are still not run by anyone (`seed_performance.py` now sets the flag on two inserts; dev only) |
| OPS-4 | Met | The flag cannot come from a request, and no row door needs it now |
| OPS-5 | Not done | Q7 query not run. F4 still stands: a forged row that names the manager cannot be told apart. |
| OPS-6 | Met | Hotfix cherry-picks were clean; second pass on `test_main` |
| OPS-7 | Open (process) | 178 must rebase onto these hooks, and keep the flag and the row hooks |
| OPS-8 | Not yet due | After the dev deploy |

### New findings

**N1 · Minor, P3 (a working-screen problem; it fails safe).** The new `can_set_progress` uses `approver_kind`, so the
box is drawn for any current manager (`goals_api.py` 890; `portal.js` 21741). But `set_goal_progress` then saves the goal
without `ignore_permissions` (`goals_api.py` 937 and 943). A manager has write on a report's goal only if they created it
(`permissions.py` 154-157). **Proven by running it:** the Active manager, `approver_kind` = "manager", on a goal the
employee created, got a `PermissionError` with an **empty message**. The engineer's test passes because it sets the
goal's owner to the manager first (`test_self_approval_block_179.py` 396). Before 179, such a manager got
"Not permitted" and no box. So nobody gains a power. The screen offers a button that fails with no words.
**Fix (owner: engineer):** either `goal.save(ignore_permissions=True)` (the approver rule is now the gate, the same as
`approve_goal_update`), or keep the box tied to `can_edit and can_set_progress`. This is a product choice: may a
manager type progress on a goal they did not create? Q2 said "manager … still can". I recommend the first option, plus
a test with the employee as owner.

**N2 · Minor, P3 (test hygiene).** `test_alv692_f1_the_portal_still_logs_and_approves_with_the_row_hooks_in_place`
(`test_self_approval_block_179.py` 610-624) deletes the KPI without committing. It then takes it off `self._made`, and
`tearDown`'s rollback brings the KPI back, already committed by `approve_kpi_update`. **Proven:** each run leaves one
"S179 KPI f1g". I count 10 on `test_site` and 2 on `test_main`, and some of those are from my own probe runs, which
inherit this test. A fresh CI site is not hurt. But leftover rows have broken count tests before (test report §3).
**Fix:** commit after the delete, or leave the KPI on `self._made`. Please also clean the leftovers from both sites.

### Will the DPA sentence (line 658) be true once this is on main?

**Still no, but 179 is no longer the reason.** Self-*approval* of KPI readings, goal updates and goal evidence is now
refused on every door I could find. Self-*scoring* is still possible: an employee can lower their own target after an
approval (P8: 80% → 200%, proven on both branches), or flip the KPI's direction or mode. That is 178 SEC-5. Also still open:
- Q7 (old forged rows, which cannot all be found: F4);
- the rest of row S5, which I did not check (review stage rules, self-rating in the review, pay hidden from managers, "partly local only").

Once 179 is on main, this narrower sentence would be true of the code: *"A person cannot approve their own KPI
readings, goal updates or goal evidence."* The wording is Surbhi's, and counsel's for a signed DPA. I am not a lawyer.
Change it only after the release is live.

### Residual risk, now

| Risk | Label | Owner | Accepted? |
|---|---|---|---|
| F1 self-approval through the row doors | Closed in code on both branches. **Still live on dev and main until this is deployed** (inferred) | Surbhi | — |
| P8 / 178 SEC-5: self-scoring through the target | Intentional trade-off (slice 178) | Surbhi | Scope decided 14 Dec 2026. Must stay out of the DPA. |
| F4: past forgeries cannot be told apart | Acceptable simplification (no history of row changes before 179) | Surbhi | Not yet |
| N1, N2 | Temporary debt | engineer | Not yet |
| Copied 176 approver rule | Temporary debt | engineer | Decided 14 Dec 2026 (Q3) |

**Subtract pass (this round):** I dropped a planned probe of `run_doc_method` on the row doctypes. They have no
whitelisted methods, and `save` is not callable that way (test report §2). I also did not re-list the engineer's module
run counts. Nothing else removed.

---

# Round 1 review (15 Dec 2026, before the fix). Kept as the record

## What I read and ran

| | Dev | Hotfix (for main) |
|---|---|---|
| Worktree | `.claude/worktrees/179-kpi-self-approval-block` | `.claude/worktrees/hotfix-179-kpi-self-approval-block` |
| Branch, HEAD | `slice/179-kpi-self-approval-block` `a209be4da` | `hotfix/179-kpi-self-approval-block` `bb7fcd92f` |
| Base | `origin/dev` `847ed447f` | `origin/main` `c9c4c3c2d`, plus main-only `fa2c6f759` and `fa6139a65` |
| Container, site | `a179-bench`, `test_site` | `a179m-bench`, `test_main` |
| Frappe | 16.35.0 (read in the container) | same image |

The lock code (`approval_lock.py`, `evidence.py`, `goal.py`) is the same on both branches: `git diff c2c0e6be2 HEAD` on those files is empty.

**Who I tested as:** a made-up Active employee with only the Employee role, who owns the KPI and the goal
(`s010.s179.emp@example.com`), signed in with an API key, over Frappe's real request layer (werkzeug `Client(application)`).
The manager was a made-up Active employee (`s010.s179.mgr@example.com`). Fixtures are the slice's own (`Base` and
`TestForgedRequests` in `test_self_approval_block_179.py`). Every row was deleted afterwards. I checked for leftovers
on both sites: none.

I did not edit source or tests. I did not use `docker cp`: I piped two scratch scripts into the containers. I touched no
`hrlocal-*`, `a176-*`, `a178-*`, `alv659-*` or `gci-*` container, and no dev or production site. I started the stopped
`a179-*` containers and stopped them again at the end.

Labels: **proven** = I ran it and read the result, or read the line. **inferred** = follows from code I read, not run. **not checked** = said so.

---

## Round 1 verdict (superseded): **Block** (one P0)

**The lock can be walked around. An employee can still approve their own reading, through a different REST address.**
179 guards saves of the whole KPI or goal. It does not guard saves of a **single row**. Frappe lets anyone who can write
the KPI save one of its rows directly. Proven on both branches (F1).

Shipping 179 as it is would not make production worse. It closes the main door (a save of the whole KPI or goal) and the
portal doors. But ALV-692 would not be fixed, and the DPA sentence would still be false. The fix is small: one hook on
the three row doctypes, plus HTTP tests. A re-review would need only the fix diff.

---

## P0 — stop the line

### F1 · Blocker, P0 — saving one row directly skips the lock (both branches)

**Who:** the employee who created their own KPI or goal (`has_employee_permission`, `permissions.py` 140-158, gives the
creator write). The same door is open to any HR Manager, HR User or System Manager, **for every company on the site**:
`has_employee_permission` returns True for those roles before any company check (`permissions.py` 143-144).

**How:** Frappe checks a row's permission against its parent (`frappe/permissions.py` `has_child_permission`, 808-900).
Then it saves the row on its own. 179's hooks are registered only on `KPI` and `Individual Goal`
(`hooks.py` 18-26, 45-49). Nothing is registered on `KPI Progress Log`, `Goal Progress Update` or `Goal Evidence`.
For the REST update, Frappe then saves the parent too (`api/v1.py` 60-62). But by that point the parent's "stored copy"
already holds the forged row, so the lock sees no change.

**Proven by running it** (signed in as the employee above; same result on `test_site` and `test_main`):

| # | Request | Answer | What was stored |
|---|---|---|---|
| P1 | `PUT /api/resource/KPI Progress Log/<row>` `{approval_status: Approved, approved_by: self}` | 200 | Approved, approved by the employee |
| P2 | `PUT /api/v2/document/KPI Progress Log/<row>` (same body) | 200 | Approved, approved by the employee |
| P3 | `frappe.client.save` with the row itself | 200 | Approved, approved by the employee |
| P4 | `frappe.client.bulk_update` with `doctype: KPI Progress Log` | 200, `failed_docs` empty | Approved, approved by the employee |
| P5 | `PUT /api/resource/KPI Progress Log/<approved row>` `{value: 999}` | 200 | value 999, still Approved (R4 broken) |
| P6 | `PUT /api/resource/Goal Evidence/<row>` `{validation_status: Approved, value: 1000}` on a draft goal, then the whitelisted `goal_api.recalculate_progress` | 200, 200 | evidence Approved; goal `actual_progress` 1000, `progress_pct` **100** |
| P9 | `POST /api/resource/KPI Progress Log` with parent fields, a new row Approved, `approved_by` = **the manager's** login | 200 | a new Approved row of 50 that names the manager |
| P10 | `frappe.desk.form.save.savedocs` with the row itself | 200 | Approved |

**Why it matters:** the review counts every row whose status is Approved, whoever approved it
(`review_items.py` `_load_facts`, 555-582, proven in code). So a forged row moves the review score. For evidence, the
goal's number moves too (P6). Most goals are drafts: the comment in `goal.py` 108-110 (`_aggregate_cascade`) says nothing in the portal submits
them. For a **submitted** goal, Frappe itself refuses a row change (inferred from `validate_update_after_submit`; the test
engineer saw the same for the parent).

**Nobody would see it:** no refusal happens, so no security line is written. P9 shows that `approved_by` can name the
real manager. So the planned "approved by their own subject" check (OPS-5, Q7) would miss it. Whether a `Version` row is
written: **not checked**. My probe ran in test mode, which turns history rows off, so my count of 0 proves nothing. The
row doctypes have no `track_changes` (proven in their JSON).

**Smallest fix (same rung, customisation of a hook):** in `approval_lock.py`, add one function that refuses any save of
a single row of these three doctypes unless `doc.flags.alvoraa_approval_write` is set. Register it as `before_validate`
in `hooks.py` for `KPI Progress Log`, `Goal Progress Update` and `Goal Evidence`. Frappe runs `doc_events` for a row
saved on its own (`Document.run_method` → `Document.hook`, inferred from source; the existing `Goal Evidence`
`before_insert` hook depends on the same thing). No server code saves these rows on their own: `git grep` for
`get_doc("KPI Progress Log" | "Goal Progress Update" | "Goal Evidence"` outside tests is empty. `approve_evidence` uses
`frappe.db.set_value`, which runs no hooks. So the fix should break no product path (inferred).
**Tests to add, over HTTP, with a break test:** P1, P2, P3, P4, P5, P6, P9 and P10 must each be refused, and the stored row must
not change. Also run each door once as an HR Manager of another company.

---

## Requirements

### SEC and the plan's R1–R10

| Req | Status | Mechanism and evidence |
|---|---|---|
| **SEC-3** nobody marks a reading approved or sets the stored progress except the server's own code | **Not met** | Met for saves of the whole KPI or goal and for the portal writers (`refuse_self_approval`, `approval_lock.py` 52-100; the test engineer's break tests). **Not met** for single-row saves (F1, proven). Data Import: **not checked** (inferred to go through the parent's `insert`/`save`). |
| **SEC-4** only the current manager or HR in scope approves; never the subject | **Partial** | Met in `approve_kpi_update`, `approve_goal_update`, `approve_evidence`, `reject_evidence` through `refuse_unless_approver` / `approver_kind` (`approval_lock.py` 128-159; R7 tests, break-tested by the test engineer). Not met: F1 lets anyone who can write the KPI mark it Approved, including HR from another company. F3: `set_goal_progress` does not use the shared rule. |
| R1 own reading | Partial | Parent routes refused (tests). Row routes open (F1: P1-P4, P9, P10). |
| R2 own KPI number | Met | `actual_value` frozen (G3). `attainment_pct` is recomputed from it (`kpi.py` 89-90). P8 below is a different lever (178 SEC-5). |
| R3 goal progress and rows | Partial | Goal fields met. Evidence and update rows open through the row routes (P6). |
| R4 approved row frozen | Partial | Met through the parent. Open through the row route (P5). A Pending row's value is open by design (F2). |
| R5 approval still works | Met | Test report §2 and §7 break tests. Not re-run by me. |
| R6 other writers still work | Met | Test report. Not re-run by me. |
| R7 approver rule | Met for the approve endpoints | Test report. I read `approver_kind`: it fails closed. A System Manager or Administrator with no Company User Permission gets `[""]` and is refused (`approval_lock.py` 118-123). |
| R8 Q1, Q2 | Met | `submit_goal_update` no longer moves the goal (`goals_api.py` 1187); `set_goal_progress` refuses the subject (`goals_api.py` 916-918). |
| R9 no personal data in the log | **Met, proven by running it** | Real lines in `a179-bench` `logs/security.log` read: `{"event","at","user","endpoint":"approval lock","doctype","name","rule":"SEC-3"}`. Login id and document name only: no person's name, value or comment. Code: `access.py` 71-93. |
| R10 pin test | Met | Test report (break-tested). It pins the parent hooks only. The F1 fix needs the row hooks pinned too. |

### OPS-1 to OPS-8

| Item | Status | Evidence |
|---|---|---|
| OPS-1 no schema change | Met | `git diff --stat 847ed447f..HEAD`: no JSON, no patch (proven). |
| OPS-2 pin test | Met | R10. |
| OPS-3 flag sweep | Partial | 29 modules green on both branches (test report). The two edited demo seeds were not run by anyone. |
| OPS-4 a request cannot carry the flag | Met as written | Tests and `api/v1.py` 54-55. But F1 needs no flag at all. |
| OPS-5 forged-row query | Not done | Q7 is the orchestrator's. F4: as designed, it misses forgeries that name the manager. |
| OPS-6 release path | Met | Hotfix branch, a second test pass on a main-based site. |
| OPS-7 order against 178 | Open (process) | 178 must rebase onto 179 *with* the F1 fix and keep the flag in `recalculate_progress`. |
| OPS-8 watch the hourly job | Not yet applicable | After the dev deploy. |

---

## Other findings

### F2 · Major, P2 — the employee can change a Pending reading's value just before the manager approves it

**Proven by running it (P7):** the employee logged 8, then sent `PUT /api/resource/KPI/<n>` changing that Pending row to
999. The answer was 200. The manager then called `approve_kpi_update(kpi, row_name, "Approved")`. Result: `actual_value`
999, `attainment_pct` 9990. The approve call takes only the row name, not the value the manager saw
(`performance_api.py` 565-592). The lock allows this on purpose (plan §3; test `a_pending_reading_can_still_be_edited`).
No portal path edits an existing row's value (plan §3, proven by the engineer's grep).
**Fix (one line):** freeze `value` and `log_date` (`extracted_date` for evidence) on **every** existing row, not only on
Approved rows. To correct a reading, the person logs a new one. Flip that one test. Or accept the gap in writing.

### F3 · Major, P2 — `set_goal_progress` is not held to the new approver rule

The gate is `(_is_hr() and _hr_may_act_for(...)) or goal.owner == session.user` (`goals_api.py` 919-921). `_is_hr` counts
System Manager (`goals_api.py` 448-450 → `FULL_ACCESS_ROLES`). `_require_employee` does not check that the caller is
Active (`goals_api.py` 21-33). So, **inferred, not run:**
- a System Manager with no HR role can type any goal's progress (on main `permitted_companies` returns every company to a System Manager);
- HR who has left, with their login still on, can type it;
- a manager who has left, or who is no longer the person's manager, can type it on a goal they created.

The call sets the flag, so the lock lets it through. This is the same kind of decision as an approval. Q2 said "manager
and HR in scope still can". **Fix:** use `refuse_unless_approver(goal.employee, ...)` in place of the current gate.
That is one call that already exists. Add tests for those three cases.

### F4 · Minor, P3 — old forgeries cannot be reliably found

P9 shows a forged row can name the real manager as `approved_by`. The Q7 query ("approved by their own subject") finds
only forgeries that named the employee. A row's `modified_by` is reset by every later save of the parent, so it is not
evidence either (inferred from `set_user_and_timestamp`). Say this plainly when reporting Q7's result. A zero means "no
self-named forgery", not "no forgery".

### F5 · Minor, P3 — the waiting list still shows items the new rule refuses (test report D1)

`goals_api.get_pending_approvals` shows pending readings to a System Manager with no HR role, and to a suspended
manager. This was already the case before 179, and 179 does not widen it. It shows the reading, not a working button.
Owner: `hrms-fullstack-engineer`, next slice.

### Note (out of scope, blocks the DPA line) — the employee can still raise their own score through the KPI definition

**Proven by running it (P8):** the manager approved 8 against a target of 10 (80%). The employee then sent
`PUT /api/resource/KPI/<n>` `{target_value: 4}`. The answer was 200, and `attainment_pct` became **200**. The same applies
to `direction` and `progress_mode` (inferred from `kpi.py` 92-104 and `performance_api.py` 606-619), and to a goal's
`target_value` with `recalculate_progress` (inferred, `goal.py` 87). This is 178 SEC-5, by decision not in 179. It is
listed here because it is the next thing that keeps line 658 false.

---

## The doors I tried

| Door | Result on both branches |
|---|---|
| `PUT /api/resource/KPI` and `Individual Goal` (whole record) | Refused (test engineer's tests; I re-ran 5 of them inside my probe: OK) |
| `frappe.client.set_value` (parent and row), `insert`, `bulk_update` (parent), `savedocs` (parent), `run_doc_method` | Refused (test report) |
| **Row doctypes: v1 PUT, v2 PUT, v1 POST, `client.save`, `bulk_update`, `savedocs`** | **Open (F1)** |
| `DELETE` of an approved row | Refused: `frappe.client.delete_doc` removes the row through the parent (`client.py` 553-567), so the lock runs (inferred) |
| A request that sets `flags` | Ignored (`base_document.py` 292, 1598-1601; `api/v1.py` 54-55; tests) |
| `frappe.db.set_value` / `db_set` / SQL | No request reaches them for these doctypes. The only server callers are `approve_evidence` and `reject_evidence`, behind `_assert_can_validate` (`evidence.py` 103-140) |
| Data Import | **Not checked.** Inferred to go through the parent's `insert`/`save`, so it would be refused. That would also stop HR from bulk-loading scored KPIs. |
| Administrator | No exemption from the lock. Never an approver without a Company User Permission (test report) |
| System Manager | The lock applies. Cannot approve on the role alone (R7). Can still type goal progress (F3) |
| A leaver | Refused as an approver (R7). Can still type goal progress as HR or as the goal's creator (F3) |
| HR from another company | Refused as an approver (R7). Open through the row doors (F1) |
| Main only: `create_checkin` (`fa2c6f759`) | Right from a security view: without it, a typed % on a check-in was the same hole. With the lock, every check-in would be refused. The behaviour change is Surbhi's decision. |

## Will the DPA sentence be true once this is on main?

`docs/product/legal/data-processing-agreement-template.md` line 658 (row S5): *"Performance reviews: stage rules, no
self-rating or self-approval, pay amounts hidden from managers"*, status *"In code, not released (partly local only)"*.

**No, not with 179 as built.** These still stand in the way:

1. **F1**: an employee can approve their own reading or evidence through a single-row save. This is the self-approval half itself.
2. **178 SEC-5 (P8)**: an employee can raise their own score by changing the KPI's target, direction or mode.
3. **Q7 / F4**: forged rows already in a tenant database are not found, and not all of them can be found.
4. **F2**: arguably also self-scoring: the number the manager approves is the one the employee last typed.
5. **Not checked by me**: the rest of row S5 (review stage rules, self-*rating* in the review, pay hidden from managers), and what "partly local only" still covers.

With F1 fixed and 179 live on main, a narrower true sentence is possible: *"A person cannot approve their own KPI
readings, goal updates or goal evidence."* The score sentence needs SEC-5 as well. The wording is Surbhi's, and counsel's
if it goes into a signed DPA. I am not a lawyer. Change it only after the release is live, not before.

## Worries (not findings)

- 179 adds no `track_changes` to the three row doctypes. I could not prove whether a forged row change leaves any history row (P11 was invalid in test mode).
- `approver_kind` takes the first Active Employee record for a login. A login linked to two Active Employee records is a data error I did not look for.
- A System Manager can write a Server Script that calls `frappe.db.set_value`. That is admin power, out of scope, and not a product door.

## What I could not check, and the access I would need

- Production's Frappe version, and whether nginx on tenant sites lets employees reach `/api/resource` and `/api/v2`: I would need read access to the live config.
- Data Import through the UI, and whether a `Version` row is written outside test mode: I would need a non-test site on my own stack.
- Whether any tenant already has forged rows (Q7): it needs Surbhi's word for each tenant.

## Residual risk

| Risk | Label | Owner | Accepted? |
|---|---|---|---|
| F1: self-approval through the row doors. Live on dev and main today (inferred: the same Frappe routes, no row hooks). DTC and Grace had 0 KPIs and 0 goals on 14 Dec (178's count; I did not re-count). | **Dangerous debt, escalate now** | Surbhi; fix by `hrms-fullstack-engineer` | **No.** Open, 15 Dec 2026 |
| F2: the Pending value is swapped before approval | Temporary debt (removed by the one-line freeze) | Surbhi | Not yet |
| F3: `set_goal_progress` gate | Temporary debt (removed by `refuse_unless_approver`) | Surbhi | Not yet |
| SEC-5 target change (P8) | Intentional trade-off (out of 179 by decision; slice 178) | Surbhi | Decided 14 Dec 2026 (Q6 scope), but must stay out of the DPA |
| The copied 176 approver rule | Temporary debt (remove when 176 is on main) | engineer | Decided 14 Dec 2026 (Q3) |

## Subtract pass

I removed a planned section that re-listed the test engineer's 29 module results, because the test report already has
them, and a planned recommendation to add `track_changes` to the row doctypes, because F1's fix stops the forgery and no
named obligation needs the history row. I kept F4 and F5 short, because they change what people will believe, not what
gets built.
