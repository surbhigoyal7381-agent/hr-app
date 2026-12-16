# 179 KPI self-approval block (ALV-692): senior architect review (step 5)

**Verdict after fix round 1: SHIP.** The code is ready to present for Surbhi's decision. Two things must happen before `main`:
1. Surbhi decides in writing on P2-3: keep DPA line 658 as it is.
2. Someone runs the 179 test files on a stack they have to themselves. **My own run this round did not finish cleanly, because another session was using the same stack. So the 38 and 16 figures are unverified by me.**

`SHIP` is never permission to push or deploy.

## Fix round 1 re-review (15 Dec 2026)

### Where I looked

| | |
|---|---|
| Dev | `slice/179-kpi-self-approval-block` at `3f4749c91` (code `9dcc4751d`, tests `e5c16be6a`). Fix diff read against `a209be4da` |
| Hotfix | `hotfix/179-kpi-self-approval-block` at `cc9e8ae9a` (code `5fa9ec32a`). Fix diff read against `bb7fcd92f` |
| Also read | The "Fix round 1" section of `03-implementation-notes.md`, and `06-security-review.md` (F1 to F5) |
| Frappe facts | Read in Frappe 16.35.0. First in `a179-bench`, then, once that container was stopped under me, in a throwaway `docker run --rm` of the same image (`dev-52f54cf`), which touches nobody's stack |

### Test runs: unverified by me

I started the stopped `a179-db`, `a179-redis` and `a179-bench`, and ran `test_self_approval_block_179` four times and the QA file once. The runs did not agree: "Ran 0, errors=3", "Ran 25, errors=1", one run with no summary captured, and "Ran 13, errors=2". The QA file gave "Ran 3, errors=2". Every error was a `TimestampMismatchError` on a test User in `setUpClass`, inside the fixture helpers (`leave_fixtures.ensure_user`, `test_portal_security_010._employee`). None was in the lock.

Cause, proven: while I watched, `docker top a179-bench` showed another process, `env/bin/python - test_site`, running on the same site. The stack's start time also changed under me, and the container was later stopped by someone else. **Another session was writing the same test users at the same time.** So these runs say nothing about the code either way.

**My runs may also have disturbed that session's run. Tell whoever owns it.** I did not restart or stop the stack again. It is now in that session's hands.

### My earlier findings

| Finding | Status | Evidence |
|---|---|---|
| **P2-1** Pending value swap | **Fixed (proven by reading)** | `approval_lock.py:85-89`. The freeze on `value` and date now applies to every existing row. The test was flipped to expect the refusal (`..._a_pending_reading_value_and_date_are_frozen...`, `..._a_pending_evidence_value_is_frozen_too`). No legitimate writer edits an existing row's value or date: the approve paths change only decision fields, evidence approval uses `db.set_value`, and recalculation touches only the parent |
| **P2-2** Save progress box on your own goal | **Fixed on both branches (proven by reading)** | `get_goal_detail` returns `can_set_progress = approver_kind(goal.employee) is not None` (`goals_api.py:890`). `portal.js` reads it at 21741 (dev) and 21616 (main), and the only caller (`gpSaveProgress`, 21839 / 21714) calls `set_goal_progress`, which now uses the same rule (`refuse_unless_approver`, 922). The box and the server can no longer disagree. The pencil (`can_edit`, `portal.js:24505`) is unchanged, correctly. No other copy of the box exists (`drawers.html` holds only its markup) |
| **P2-3** DPA line 658 and the target path | **Open. Needs Surbhi's written decision; no 179 code** | The security review's P8 proved the same thing by running it. It is 178 SEC-5 |
| **P3-1** D1 pending list | Open, as agreed. A ticket is still needed | |
| **P3-2** Refusal wording | **Fixed. One small wording point remains (P4-a below)** | `approval_lock.py:99-101`: "A logged reading's value and date, and anything that approves a reading or sets a score, cannot be changed here. If a reading is wrong, log a new one. If an approved reading is wrong, tell HR so they can have it corrected." It no longer points at a button that does not exist |
| P3-3, P3-4, P4 | Unchanged | |

### F1 (the security review's P0): is the new row guard right, and does it break a real path?

**The guard:** `refuse_row_save` is registered on `before_validate` and `on_trash` of KPI Progress Log, Goal Progress Update and Goal Evidence (`hooks.py:36-49`). It refuses unless the server flag is set.

**Why parent saves never hit it (proven in Frappe 16.35.0):**
- A parent insert writes its rows with `d.db_insert()` (`document.py:502`). A parent update writes them with `d.db_update()` inside `update_child_table` (`document.py:688`). Neither runs a row hook.
- Deleting a parent removes its rows with `frappe.db.delete` (`delete_doc.py:278`), with no `on_trash` for the rows.
- `before_validate` runs for `_action` "save" or "submit", and a new document gets "save" (`document.py:1100`, 1403-1405).

**The row doors are closed (proven):**
- A row saved, inserted or deleted on its own runs the hook: v1/v2 PUT, POST, DELETE, `client.save`, `bulk_update`, `savedocs`.
- `frappe.client.set_value` and `frappe.client.insert` on a row save the **parent** instead (`client.py:206-215`, `insert_doc` 534-542). The parent lock then checks them.
- `frappe.client.delete` of a row also goes through the parent (`client.py:547-550` docstring), and the parent lock refuses removing an Approved row.

**Real paths, one by one:**

| Path | Result | How I know |
|---|---|---|
| Parent saves with rows (Desk form, `_write_kpi`, `relink_kpi`, `hr_cancel_kpi`, review write-back) | Not affected | proven, Frappe source above |
| Portal log (`log_kpi_progress`, `submit_goal_update`) and approve (`approve_kpi_update`, `approve_goal_update`) | Not affected: all save the parent | proven by reading. Also covered by `..._f1_the_portal_still_logs_and_approves...` (not run by me) |
| Evidence upload (`goal_api.submit_goal_evidence`; also the Desk "Submit Evidence" dialog, which calls it) | Not affected: appends to the parent, then `goal.save()` (`goal_api.py:98-100`) | proven |
| Evidence approve and reject | Not affected: `frappe.db.set_value`, no hook | proven |
| Deleting a KPI or goal (`delete_kpi`, `delete_review_item`) | Not affected: `frappe.delete_doc` on the parent | proven. Also in the portal test, via `frappe.delete_doc` |
| Hourly `recalculate_all_progress` and Desk "Recalculate Progress" | Not affected: a flagged parent save | proven |
| A file made private, or a file URL updated on a row (`make_evidence_files_private.py:67`, `File` `update_existing_file_docs`, `file.py:389-394`) | Not affected: `frappe.db.set_value` | proven |
| Demo `seed_goals.py` | Not affected: inserts parents, already flagged | proven |
| Demo `pp_jewellers/seed_performance.py` | Its two stand-alone `Goal Evidence` inserts now set the flag (lines 215, 261). The rest are parent inserts or `db_set`/`db.set_value`. `reset_performance.py` uses `frappe.db.delete` | proven. On main it is an empty stub, so it rightly has no change there |
| Any other server code that saves or deletes a row on its own | None found. `git grep` of the three row doctypes outside tests shows only reads, `db.set_value`, the demo inserts above, and `goal_api.py:83` (a dict appended to the parent) | proven |

One side note: Goal Evidence's existing `before_insert` hook (`validate_evidence`) never ran for portal uploads, because rows saved with the parent run no row hooks. That was already true before 179, and nothing in 179 changes it.

### OPS-28: is the 179 code still the same on both branches?

**Yes, proven.**
- `approval_lock.py`, `test_self_approval_block_179.py` and `test_self_approval_block_179_qa.py` have the same blob hash on both branches.
- For `hooks.py`, `evidence.py`, `goal.py`, `performance_api.py` and `portal.js`, the added and removed lines of each branch's diff against its own base are identical.
- `goals_api.py` differs only by the main-only `create_checkin` hunk (`fa2c6f759`).
- `seed_performance.py` changed on dev only, because it is an empty stub on main.

### NFR re-check of what this round added

| Dimension | Finding |
|---|---|
| Performance | **Neutral (proven by reading).** The row hook runs only when a row is saved or deleted on its own. No production path does that, and it is one flag check. `can_set_progress` adds one `approver_kind` call (about 4 to 6 single-row reads) each time a goal panel is opened, not per row. Not measured |
| Security | **Improves.** F1's row doors and F2 are closed. `set_goal_progress` now follows the one approver rule (F3). That also settles my earlier P4-3, where System Manager alone could still type a goal's progress. Remaining: P2-3 (SEC-5, 178), D1 (it fails closed) |
| Reliability | **Neutral.** No legitimate path is refused (table above). Behaviour change, decided under F3: a person who created a report's goal but is not their current manager, or is a leaver, can no longer type its progress |
| Scalability | Neutral |
| Maintainability | **Improves slightly.** The approver rule now has 5 callers. The row hook is short, with a pin test |
| Data integrity | **Improves.** Every logged reading's number and date are fixed |
| Compliance / privacy | **Improves.** Refusal lines carry the rule, endpoint, doctype and name only. DPA line 658 is still blocked by P2-3 |

### New, from this round

- **P3. `get_goal_detail` reads `e.extracted_amount` and `e.extracted_order_count` (`goals_api.py:904-905`), fields Goal Evidence no longer has.**
  - Goal Evidence's JSON has only `extracted_date` and `raw_extracted_data` (proven). The same line is on main (`c9c4c3c2d` `goals_api.py:901`, proven).
  - The engineer says this raises an AttributeError for any goal with an evidence row (their run; not run by me). If so, the goal panel, where the Save progress box lives, fails to open for those goals.
  - It was there before 179. It needs its own ticket (owner `hrms-fullstack-engineer`). The box test uses a goal with no evidence, so it cannot catch this.
- **P4-a. Wording.** "If a reading is wrong, log a new one" is not enough on a Cumulative KPI. If the wrong Pending reading is also approved, both get added. Better: "...ask your manager to reject the wrong one, then log a new one."
- **P4-b. Some row-door tests could pass for a Frappe reason rather than our hook.** The break run removed the six row-hook lines and got "6 failures and 1 error", counted by group, not by name. So it is not shown that `..._an_approved_row_cannot_be_deleted_on_its_own` in particular failed for the right reason. Name the failing tests in the next break run.
- **P4-c.** `set_goal_progress` refuses while a review holds the goal (R2), but `can_set_progress` does not check that, so the box can still appear for a held goal. That was already true before 179.

### Subtract pass for this round

I dropped a draft worry that `frappe.client.delete` of a Pending row should be refused. It goes through the parent and is allowed by design: a Pending reading may be withdrawn. Nothing else removed.

---

# Round 0 review (before fix round 1), kept for the record


**Verdict: SHIP WITH FIXES.** The lock works and both branches carry the same 179 code. But three P2 items need a fix or a written acceptance before `main`. None of them is a leak or a bypass of the lock as it was specified.

`SHIP WITH FIXES` means it is ready to show for a decision once the P2s are fixed or accepted. It is not permission to push or deploy.

Written 15 Dec 2026 by `hrms-technofunctional-reviewer`. Risk tier 1. This review is advice. Surbhi decides.

## Where I looked and what I ran

| | |
|---|---|
| Dev worktree | `.claude/worktrees/179-kpi-self-approval-block`, branch `slice/179-kpi-self-approval-block`, HEAD `a209be4da`, clean. Diffed against `847ed447f` (the local `origin/dev` ref) |
| Hotfix worktree | `.claude/worktrees/hotfix-179-kpi-self-approval-block`, branch `hotfix/179-kpi-self-approval-block`, HEAD `bb7fcd92f`. Diffed against `c9c4c3c2d` (the local `origin/main` ref) |
| Remote refs | I did **not** fetch. Whether `origin/dev` or `origin/main` has moved since 14 Dec is **not checked** |
| Incoming work | Between `0476d26a1` and `847ed447f`, two of Surbhi's slice-176 commits came in: `95d4a8db3` (one docs line) and `847ed447f` (`test_desk_tiles_alv480.py`). Neither touches a 179 file. Neither branch has a merge commit (proven, `git log --merges`) |
| Test I ran | `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_self_approval_block_179` in `a179-bench`, which mounts the dev worktree. **Ran 26 tests, OK** (proven). Another session had started that container about 2 minutes before me. It was idle (`docker top` showed only `sleep infinity`), so I ran one module. I left the container running, because I did not start it |
| Not run by me | The QA file (16 tests), the other 27 modules, anything on the hotfix site `a179m-bench`/`test_main`, and the whole app. For those I rely on `04-test-report.md`, and they count as **unverified by me** |

Labels: **proven** = I read the line or ran it. **inferred** = follows from what I read. **not checked** = I did not look.

## Findings, worst first

There are no P0 or P1 findings.

### P2-1 (Major). An employee can swap the value of a Pending reading after the manager has looked at it

- **Where:** `approval_lock.py:85-87`. The value and date freeze applies only when the stored row is `Approved`. The test `test_alv692_a_pending_reading_can_still_be_edited_and_a_new_one_added` (test file lines 144-151) asserts that an employee may change a Pending row's value. So this is proven to be allowed.
- **Scenario:**
  1. An employee logs a reading of 2 in the portal (Pending).
  2. The manager opens the approvals card, which shows "Value: 2".
  3. The employee sends `PUT /api/resource/KPI/<name>` and changes that row's value to 2000. The lock allows it.
  4. The manager clicks Approve. `approve_kpi_update` re-reads the document and approves the row as it is now (`performance_api.py:578-586`). On a Cumulative KPI, `actual_value` goes up by 2000.
- **Why it is wrong:** the subject chose the number that got approved, and the approver never saw it. That is the outcome SEC-3 and Q5 are meant to stop. The same applies to `log_date`, which also skips `_reading_date`'s window rule, and to the value of a Pending evidence row. The impact analysis (section 3) named this and left it open "for the reviewer". Nobody decided it.
- **Smallest fix:** freeze `value` and the date on **every** existing row, not only Approved ones. That means dropping the `_status_form(old...) == "Approved"` condition on line 85. No portal code edits an existing row's value (impact analysis section 3, proven by its grep). So nothing legitimate breaks. Then flip the one test so it asserts the refusal. If this is not fixed, it needs Surbhi's written acceptance.
- Priority rung 3: correctness of what the business asked for.

### P2-2 (Major). On an existing screen, an employee's own goal shows a "Save progress" box that now always fails

- **Where:**
  - `goals_api.py:886`: `can_edit = may_hr or goal.owner == session.user`.
  - `portal.js:21741`: the edit section is drawn when `g.can_edit && g.status === "Active"`.
  - `goals_api.py:916-918`: `set_goal_progress` now calls `refuse_own_decision` first.
- **Scenario:** an employee creates their own goal through the portal. `create goal` sets `employee = me` (`goals_api.py:~604-631`), so the owner is the employee. They open the goal panel, type a number and press Save. They get 403 and the message "You cannot decide your own request. Someone else must approve it."
- **Why it is wrong:** Q2 closed this path on the server, but the screen still offers it. This codebase's own rule, written at `goals_api.py:1284` and `portal.js:23861`, is that a drawn button is one the server will honour. It breaks for the most common persona. It is the same on main (`portal.js:21616`, `goals_api.py:886` on the hotfix branch). No live client has goals today (DTC and Grace: 0, per 178's count; I did not re-count).
- **Smallest fix:** in `portal.js:21741`, change the condition to `g.can_edit && !g.is_mine && ...`. `is_mine` is already in the response (`goals_api.py:887`). The comment above that line already says "when not the direct employee". The other choice is Surbhi's written acceptance.

### P2-3 (Major, escalation, no 179 code change). After 179 an employee can still raise their own KPI score by lowering the target, so DPA line 658 must stay as it is

- **Proven:**
  - `save_kpi` lets whoever created a KPI revise it (`performance_api.py:2566-2595`, `_require_can_edit_kpi` 224-234), and employees create their own.
  - `_write_kpi` sets `target_value` and `direction` (2241-2245).
  - `validate_kpi` recomputes `attainment_pct = actual/target` (`kpi.py:89-104`).
  - The only target lock is `enforce_definition_lock`, which applies only while an open review holds the KPI (`review_items.py:1824-1852`).
- **Scenario:** a reading of 10 is approved against a target of 100, so the KPI shows 10%. The employee calls `save_kpi(kpi=..., target_value=10)` from the portal's own edit form. Attainment becomes 100%, with no approval.
- **Why it matters:** 179 is correct to its spec. This is 178's SEC-5 ("Asha lowers the target after one approval → refused"), which is out of 179 by design. But `00-STATUS.md` line 11 and the DevOps release table plan to correct the DPA sentence "no self-rating or self-approval" once 179 is on main. On 179 alone, that sentence would still be untrue for the KPI score.
- **Decision needed (Surbhi):** keep line 658 unchanged until SEC-5 (178) is live, or write a narrower sentence. Owner: `hrms-product-manager`, with the legal wording from Surbhi.
- Priority rung 2: legal claim.
- Goals are not affected the same way. `validate_individual_goal` already refuses a target change once progress exists (`controllers/goal.py:24-34`, proven).

### P3-1 (Minor). D1: the pending list shows items the new rule refuses. Do not fix it in this hotfix; fix it next

- **Proven by reading:**
  - `goals_api.get_pending_approvals` (1385-1456) and `get_pending_approvals_count` (1460-1499) choose their scope with `_is_hr()`, which is `FULL_ACCESS_ROLES` and includes System Manager (448-450).
  - `_is_manager` (42-43) does not check whether the caller themselves is Active.
  - `approver_kind` (`approval_lock.py:127-146`) refuses System Manager alone and Inactive managers.
  - `hr_api.get_pending_approvals` (3434-3489, evidence) uses HR roles and `permitted_companies`, with no branch or leaver rule. So a branch-limited HR user may also see evidence they cannot approve. That last part is inferred.
- **What happens:** the user clicks Approve and gets a clear refusal. The bell count includes items this user can never clear. No data changes and nothing leaks.
- **Why not in this slice:** the right fix changes `_pending_approvals_scope_query`, which the bell count and `inbox_api` also use (`inbox_api.py:744-751`). That widens a Tier-1 hotfix into shared scope code. The natural home is the 0.4 company-scope slice (same function, same people). Debt label: **temporary debt**, removed by that slice. Needs a ticket with an owner (`hrms-fullstack-engineer`).
- I agree with the test engineer's P3.

### P3-2 (Minor). No screen lets anyone correct an approved reading, yet the refusal message tells people to do that

- **Proven:**
  - The timeline draws Approve and Reject only for `status === "pending"` (`portal.js:23864`).
  - The server would accept a Reject on an Approved row (`approve_kpi_update` has no Pending check), but no screen offers it.
  - The lock's message says "ask the manager or HR to reject it from the approvals list, then log a new one" (`approval_lock.py:97-98`).
- **What happens:** HR finds a wrongly approved reading. Before 179 they could fix `actual_value` in Desk. Now they are refused, and the step the message names does not exist. The impact analysis's correction path (section 3, section 11 item 3) depends on a button that is not there.
- **Smallest fix:** change the sentence to something true, for example "...ask HR to correct it". Or accept it: corrections now need a flagged script on Surbhi's word. This also applies to goals. With a single approved update, a Reject would leave the goal at the rejected value ("with none approved it stays as it is", `goals_api.py:1252-1258`), but no screen can send that Reject today.

### P3-3 (Minor). System Managers who also hold an HR role but have no Company permission lose approval on live tenants

- This was decided (Q3, impact analysis section 6.2). The approver rule fails closed: `_in_hr_scope` uses `companies or [""]` (`approval_lock.py:119-120`).
- **Not checked:** how many such users exist on aahr, teemac and tft. DTC and Grace have no KPIs, so nothing changes for them.
- **Recommend:** a read-only count per tenant before main (users with System Manager plus HR Manager or HR User, and no Company User Permission). It is the same kind of check as Q7. Tell those tenants' HR before the release.

### P3-4 (Minor, hotfix only). `fa2c6f759` is needed and correct, but the check-in form still asks for "% Complete"

- **Needed (proven by reading, and the test engineer's break test agrees):**
  - Without it, a check-in with a % typed on a **draft** goal is refused by the lock. The check-in insert rolls back with the request.
  - On a **submitted** goal, the `ignore_validate` save skips `before_update_after_submit` (impact analysis section 1 item 2), so the typed % would still reach `progress_pct`. That is the hole, still open on main.
  - So the change both prevents a visible breakage and closes the last main-only writer.
- **Correct:** my writer grep at `c9c4c3c2d` finds `goals_api.py:1130` as the only main-only writer. After the change, the hotfix branch has none (proven). The trajectory is not a guarded field, so it still saves. `completion_pct` stays on the check-in (`goals_api.py:1124-1125`) and is read only by `get_checkins` (1166-1174).
- **Gap:** the modal input `gp-checkin-pct` (`growth-modals.html:382`) still reads like it moves the goal. A person types 80 and the goal stays at its old number with no word why. My recommendation is to accept `fa2c6f759`. Either relabel the field (for example "Your estimate, % (does not change the goal's number)") or tell users when the release goes out. This is Surbhi's decision. Main only, because on dev slice 176 replaced this call.

### P4 (backlog)

1. **Scope words in the test report.** Section 6 says "every goal check-in on main would be refused for every user" without the change. The code shows it is only check-ins with a % typed on a draft goal. A check-in without a %, or on a submitted goal, passes, and on a submitted goal the hole stays open. The conclusion is still right; the claim is too wide.
2. **An approved row's `evidence_file`, `note` and `logged_by` are not frozen** (`approval_lock.py:26-28`). The proof attached to an approved reading can be swapped later. The `Version` row records it (`track_changes`), so a grievance can recover it. Adding `evidence_file` to the frozen tuple is a cheap fix.
3. **`set_goal_progress` still lets System Manager alone type a goal's progress** through `_is_hr()` (`goals_api.py:919`), which does not match the new approver rule. Q2 decided only the subject case.
4. **Already true before 179, not caused by it:**
   - The hourly `recalculate_all_progress` (submitted, Active goals) overwrites a goal's number with the evidence total. So an approved update's number is replaced within an hour (`scheduled_jobs.py:4-15`, `goal.py:73-101`, inferred). Few goals are submitted (comment at `goal.py:105-109`). Worth knowing for 178.
   - Through REST, an employee can add a new Pending row with a `log_date` outside the window, or with an unclaimed `evidence_file`. That skips `_reading_date` and `claim_evidence_file`. It was possible before 179.
5. **`test_evidence_and_updates.py`** still checks the source text. It would pass even if the rule were wrong. The real proof is the behaviour tests in the 179 files. You could delete it.

## Acceptance (R1 to R10 and the decisions) against the code

| Item | Result | Evidence |
|---|---|---|
| R1 own reading cannot be approved | Met | G2 at `approval_lock.py:82-84`. HTTP and in-process tests. I ran the module: 26 OK |
| R2 own KPI number cannot be set | Met as specified. **Partial in effect** (P2-1 Pending swap, P2-3 target) | G3 at 63-67 |
| R3 goal fields, goal rows, evidence rows | Met for draft goals by our hook. Submitted goals are refused by Frappe's own rule, not our hook (test report R3) | hooks.py 18-26 |
| R4 approved row value, date and removal frozen | Met | 85-90 |
| R5 approval still works | Met | flag at `performance_api.py:589`, `goals_api.py:1261`. Break-tested by the test engineer |
| R6 other writers | Met. Every writer is listed below | |
| R7 approver rule | Met | `approver_kind`. Behaviour tests (test report R7) |
| R8 Q1 / Q2 | Met on the server. Q2 screen gap: P2-2 | `goals_api.py:1187`, 916-918 |
| R9 no personal data in the log line | Met for what is passed: rule, endpoint, doctype, name and the user id, as in every other `refuse` (`access.py:71-98`) | |
| R10 pin test | Met. It reads `hooks.doc_events` (test file 212-222) and is identical on both branches | |
| Q3 copy, not import, of the 176 rule | Met. No `goal_checkins` import (proven) | |
| Q4 evidence fields | Met | `_STATUS["evidence_items"]`, `can_validate_evidence` |
| Q5 KPI number and reading value | Met for Approved rows. Pending: P2-1 | |

## Every writer of the guarded fields (my own `git grep`, both branches)

I searched `*.py` and `*.js`, excluding upstream `hrms/hrms/*` and tests. I also grepped our `hrms/hrms/alvoraa_hr_core` separately, and found no writer there.

| Writer | Dev | Hotfix | Covered by |
|---|---|---|---|
| `controllers/goal.recalculate_progress` 86-87 (hourly job, `approve_evidence`, Desk "Recalculate Progress") | yes | yes | flag (line 98) |
| `goals_api.set_goal_progress` | yes | yes | subject refused, then flag |
| `goals_api.submit_goal_update` | number write removed | removed | Q1 |
| `goals_api.approve_goal_update` | yes | yes | approver rule plus flag |
| `goals_api.create_checkin` `progress_pct` | not on dev | removed by `fa2c6f759` | P3-4 |
| `performance_api._move_live_number` (inside `approve_kpi_update`) | yes | yes | approver rule plus flag |
| `evidence.approve_evidence` / `reject_evidence` | `db.set_value`, no hook | same | `_assert_can_validate`, then the approver rule |
| `review_items.write_back` | definition fields only | same | the guard passes (guarded fields unchanged) |
| `review_backfill.py` 173/180 | writes review copies, not live fields | same | n/a |
| `_write_kpi`, `relink_kpi`, `hr_cancel_kpi`, goal create, future-objective insert | no guarded field | same | the guard passes |
| Desk JS | no `set_value` of a guarded field | same | n/a |
| Patches | only `make_evidence_files_private.py` touches these doctypes, and it writes files | same | n/a |
| Demo | `seed_goals.py`, `pp_jewellers/seed_performance.py` get the flag; `setup_performance.py` writes HRMS `Goal`, not ours | `seed_performance.py` is an empty stub on main (0 lines, proven) | flag |

I found no writer that the plan or the build missed.

## OPS-28: is the 179 code the same on both branches?

**Yes, proven.**

- `approval_lock.py` and both 179 test files have the same blob hash on both branches.
- For `evidence.py`, `goal.py`, `hooks.py`, `performance_api.py`, the five old tests and `seed_goals.py`, the added and removed lines of each branch's diff against its base are identical.
- `goals_api.py` differs only by the `create_checkin` hunk from `fa2c6f759`.
- The only main-only test is `test_self_approval_block_179_main.py`.

**hooks.py:** the KPI `before_validate` list and both Individual Goal lists have the same entries in the same order on both branches. `enforce_definition_lock` runs first, then the lock. OPS-7 still applies: 178 edits these lines next.

## NFR, before and after

| Dimension | Impact analysis said | What I found in the code |
|---|---|---|
| Performance | Neutral | **Neutral (inferred).** The lock uses `get_doc_before_save()`, with a `get_doc` fallback only if that is empty. `approver_kind` makes about 4 to 6 single-row reads, once per approve or once per log view, not per row. Not measured with a profiler |
| Security | Improves | **Improves, proven** for REST, `frappe.client`, savedocs and the portal writers. No new `ignore_permissions`. Remaining gaps: P2-1, and P2-3 (out of scope) |
| Reliability | Neutral, one risk (a missed writer) | **Neutral.** I found no missed writer (table above). New risk: no way to correct a wrong approval (P3-2) |
| Scalability | Neutral | **Neutral.** Per document. `get_pending_approvals` is unchanged |
| Maintainability | Improves, with debt | **Improves.** One rule replaces three copies. The copy of the 176 rule is temporary debt, labelled in the module docstring |
| Data integrity | Improves | **Improves**, except P2-1 |
| Compliance / privacy | Improves; DPA 658 becomes true | **Improves, but DPA 658 is not yet true** (P2-3). No new personal data |

## Compliance

This slice has no `01c` or `02` of its own. Its obligations are 178's SEC-3 and SEC-4 and abuse cases A1 and A2 (read in `docs/slices/178-kra-anchored-scoring/01c-security-privacy-requirements.md` lines 125-126 and 158-166).

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| SEC-3 approval and progress fields refused for every role | `refuse_self_approval` on 3 hooks plus a server flag | HTTP and in-process tests; break-tested | **Discharged** for Approved rows. **Partial** for Pending (P2-1). "Import" not tested (D5) |
| SEC-4 only an Active manager or HR in scope | `approver_kind` / `refuse_unless_approver` | R7 tests; break-tested | **Discharged** at the approve endpoints. The list does not agree yet (P3-1) |
| A1 / A2 | as above | HTTP tests | **Discharged** |
| DPDP s.8(3) accuracy of the score's inputs | SEC-3 plus SEC-5 | SEC-5 not built | **Partial** until 178 SEC-5 (P2-3) |
| DPA line 658 | not edited | n/a | Correctly left alone; keep it so (P2-3) |

## What to delete

Nothing in the production code. Every new function has a real caller:

- the lock is on 3 hooks;
- `approver_kind` has 4 callers;
- `refuse_unless_approver` has 2 callers.

You could delete `test_evidence_and_updates.py`'s source-text checks (P4-5). I found no new DocType, field, setting, flag or dependency. Rung check: this is a customisation of an existing hook, and that is the right rung. A permlevel is rejected for good reasons (it resets values silently and is skipped by `ignore_permissions`).

## What was done well

- **A hook, not a permlevel, with a document flag a request cannot carry.** The refusal is loud, it applies to every role, Administrator included, and an HTTP test proves the flag cannot be forged.
- **The fix went inside the two endpoints that skip the hook** (`ignore_validate` on submitted goals), instead of assuming the hook covers them.
- **Break tests aimed at the dangerous silence:** the flag was ignored inside each server writer, and each time a test failed. That shows a missed flag would be caught, not just that refusals happen.
- **The hotfix is a real cherry-pick with a second test pass on a site built from main**, and the main-only writer found there was handled on main only.
- **One approver rule, used by the endpoints and by the screen flags (`can_action`)**, so the approve buttons and the server agree. The pending list does not yet (P3-1).

## Questions

**Must know** (these hold the verdict at "with fixes"):

1. **P2-1.** Should a Pending reading's value and date be frozen once logged? My reading: yes, because no portal path edits them. Until you answer, I rank it P2.
2. **P2-3.** Keep DPA line 658 unchanged until 178 SEC-5 is live? My recommendation: yes.

**Should know:**

3. **P2-2.** Hide the Save progress box on your own goal (one JS condition), or accept the error?
4. **P3-4.** Accept `fa2c6f759`, and relabel the "% Complete" field or tell users?

## Confidence

- **High** that the lock does what SEC-3 says for Approved rows, and that the two branches carry the same 179 code. I read every changed production file in full, grepped the writers myself on both branches, and re-ran the 26-test module (OK).
- **Medium** on the portal screens. I read the JS callers (`portal.js` 18313, 21741/21839, 23864, 23901-23925, 28585 on main) but did not open a browser.
- **Not checked:**
  - the hotfix test run and the QA file (no run by me);
  - whether the remote branches have moved;
  - live tenant counts (Q7, P3-3);
  - Data Import behaviour;
  - production's Frappe version;
  - D4's cause (`test_expense_evidence_081`). I took the test engineer's reading, since nothing in it touches KPIs or goals.

**Subtract pass:** I removed two draft findings:

- "the guard misses new child rows with no name". Either way, a row whose name is not in the stored copy is treated as new and must arrive Pending (`approval_lock.py:75-81`, proven). I did not re-read when Frappe names child rows, and the result does not depend on it.
- "`_write_kpi` refused on edit". It is not: guarded fields are unchanged on that path.

I folded the goal "reject leaves the old number" point into P3-2, because no screen can reach it.
