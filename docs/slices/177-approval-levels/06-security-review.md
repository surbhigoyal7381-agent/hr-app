---
slice: 177-approval-levels
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-15
tier: 1 (who may change attendance; attendance drives pay)
read_from: worktree 177-approval-levels, branch slice/177-approval-levels at 39a130e2f; reviewed `git diff origin/dev...HEAD` with origin/dev at 847ed447f. Frappe source read on the shared `hrlocal-bench` container (Frappe 16.33.1, commit 988e54f), read only.
---

# 177 · Approval levels: security and privacy review

**Same author.** This agent role also wrote `01c`. Lesson 6 applies: please have the techno-functional reviewer check my reading of SEC-3, PRIV-2 and PRIV-4 in particular.

## Verdict

**No stop-the-line issue. No Blocker.** I found no cross-tenant leak, no permission bypass and no statutory identifier in a log.

- **SEC: 11 met, 2 partial, 0 not met.**
- **PRIV: 3 met, 3 partial, 0 not met.**
- **New findings: 2 Minor (P2), 1 Minor (P3), 3 notes (P4).** None blocks the slice. The two P2 items should each be fixed (one or two lines) or accepted in writing.

**I ran nothing.** No bench, no site, no HTTP call. There were no `a177` containers running, and I did not start any. Every "proven" below is a line I read. "Run" evidence is the test engineer's (`04-test-report.md`), not mine.

## The coordinator's question: `record_change` (attendance_levels.py:478)

**The worry does not hold. `record_change` is not whitelisted.** Proven in code:

- Line 477 is blank. Line 478 is a plain `def record_change(key, value):`. The only `@frappe.whitelist` lines in the file are 373, 394, 407, 436 (the four manager writes), 643 (`manager_queue`) and 689 (`hr_groups`).
- Frappe refuses any `/api/method/...` call to a function that is not whitelisted: `is_whitelisted` throws `PermissionError` "Function ... is not whitelisted" (`frappe/__init__.py:479-487`, called from `frappe/handler.py:83, 202, 305`).
- The only caller is `hr_api.set_org_setting` (`hr_api.py:3701`). By the time it is reached the caller has passed `_require_hr` (HR Manager or System Manager, `hr_api.py:3737-3738`), `_refuse_store_hr` (3741+), the key allow-list, the value check (1 to 10, or one of four rules) and `check_settings`.
- So a plain Employee cannot write a Version row through it. **Not run:** I did not make the call as an Employee, because the code read settles it and the stack was down.
- What *is* true: it is a second `ignore_permissions` in this module (line 484). The docstring of `_approve_as_manager` (line 422) calls that one "THE ONE use", which is now wrong. See N1.

## Requirement by requirement

| Req | Status | Mechanism (file:line) | Proof (test) | Label |
|---|---|---|---|---|
| SEC-1 stamp at create | **Met** | `stamp_rule`, attendance_levels.py:120-142, empties all eight fields first; hooked `before_insert` (hooks.py:317-318). "Raised by the employee" reads `doc.owner`, and Frappe overwrites any owner the client sent before `before_insert` runs (`document.py:475` sets owner at 804-808, before `before_insert` at 480) | `test_what_the_caller_sent_in_the_eight_fields_is_thrown_away`, `test_employee_raised_requests_take_the_tenant_rule`, `test_manager_and_hr_raised_requests_are_hr_only`, `test_an_unknown_stored_rule_is_stamped_the_stricter_one`, qa `test_ac14_*` (x2), `test_ac82_*no_default`, `test_a_request_raised_with_the_rule_off_stays_unstamped_*` | Proven in code; run by test engineer |
| SEC-2 no hand edits | **Met** | `guard_fields`, :145-159, in `validate` before slice 103's guard (hooks.py:294-297). Writers use `db_set` only | qa `test_ac19_*` reads the real security-log file: one SEC-2 line each for employee, manager and HR, nothing saved, even with `save(ignore_permissions=True)` | Proven. REST PUT, `frappe.client.set_value` and Data Import all reach `validate`: **inferred**, not run on those doors |
| SEC-3 live direct manager only | **Partial** | `_gate`, :336-356: workflow check, row lock, stamp, `live_manager` (:87-104: Active, has login, User enabled, not self), caller is not the employee or the raiser, owner is the employee's login, draft and not decided. One sentence for an unknown name (`_deny(endpoint, None)`) and for a wrong person. Decline reason 1-140 chars (:411-413). POST only. **Gap: `decline` does not refuse a request that is already cleared (F1)** | http: GET refused; colleague, employee, HR refused with one sentence; former manager; Left manager; own request. `test_ac34_*` (log lines and same sentence), `test_sec12_*row_lock*`, `test_decline_needs_a_reason_*`, `test_a_request_cleared_twice_or_already_decided` (covers clear twice, not decline after clear) | Proven in code; run by test engineer |
| SEC-4 HR's turn only | **Met** | `not_yours_yet` asks `turn_sentence` (attendance_correction.py:2056-2059 → attendance_levels.py:263-280) before the punch-fix clause. Non-HR refused on every stamped request. `to_review` drops rows still with a manager (attendance_correction.py:2194-2195). Bulk goes through `decide_gates` (attendance_proof.py:305) | `test_hr_cannot_decide_before_the_clear_*`, `test_hr_may_decide_after_n_working_days_*`, `test_a_shift_supervisor_is_refused_on_a_levelled_request`, http `test_hr_cannot_decide_a_stamped_request_before_*` | Proven; run |
| SEC-5 Desk/REST/import cannot skip quietly | **Met** | `before_submit`, :303-325, on every door (hooks.py:305-306). Non-HR refused and logged; HR without a valid clear gets "Skipped" / "Not acted" / "No manager" written (`stamp_outcome`, :290-300). The skip flag `level_one_approval` cannot be sent by a client: Frappe drops a `flags` key in `update` and `set` (`base_document.py:292, 349`, `RESERVED_KEYWORDS` 1598-1607), and v1 REST deletes it (`api/v1.py:54-55`) | `test_a_non_hr_submit_is_refused_on_every_door`, `test_desk_submit_by_hr_before_the_manager_acts_is_recorded_as_skipped` | Proven. `frappe.client.submit` and Data Import not run (04 says so) |
| SEC-6 one person, two steps | **Met** | `before_submit` :316-318 and `turn_sentence` :270-271, with `other_hr_exists` :247-260 worked out at decision time | `test_the_clearer_may_not_take_the_hr_step_*`, qa `test_the_clearer_is_refused_the_hr_step_in_bulk_and_from_the_desk_*` | Proven; run |
| SEC-7 manager's proof check | **Met** | Own three fields (P_BY/P_ON/P_FILE, :166). `verify_manager_proof` :373-391 runs `_gate`, needs exactly one file and the **caller's own** view after the file was added (`_views` filters `viewed_by = session.user`, attendance_proof.py:147-160; `_opened` 171-175). `_proof_gate` :359-370 before clear and approve. `open_evidence` new clause (expense_evidence.py:681-684): Attendance Request only, `is_manager_of_request` (:107-117: stamped with a manager rule and caller is the live manager), and the view row is written after the check (`log_view`, expense_evidence.py:701) | spike: manager opens and it is logged; colleague, former, disabled, Left manager refused; unstamped and HR-only refused. qa `test_ac42_*`, `test_a_request_that_needs_proof_and_has_none_cannot_be_cleared` | Proven; run |
| SEC-8 HR's own check | **Met** | `before_submit` :319-325: on a cleared request with a file, `alvoraa_proof_verified_by` must be the approving user and still valid. Runs for portal, bulk and Desk | `test_hr_approval_of_a_cleared_request_with_a_file_needs_its_own_proof_check` | Proven; run. In bulk the row lands in "not yours" rather than "not marked verified" (wording only) |
| SEC-9 clear goes stale | **Met** | `clear_is_valid` :205-224: stored `modified` later than the clear, or a different file set, voids it. Derived, never reset | `test_a_clear_goes_stale_when_the_request_is_saved_after_it`, `..._when_a_file_is_attached_after_it` | Proven; run. I grepped the other `update_modified=False` writers (punch_fix 1523-1746, attendance_correction 269/282/1436/2400): they touch undo, notice, dispute or decision fields, not a draft's times. Inferred safe |
| SEC-10 settings | **Partial** | `set_org_setting` (hr_api.py:3657-3705): HR Manager or System Manager, not a store's HR, allow-list (3602-3605), regex and range, `check_settings` (:449-475), one Version row per real change (`record_change` :478-484). **Gaps: an HR User's refusal is a bare `frappe.throw("Not permitted")` with no log line (hr_api.py:3737-3738, older than this slice); no test as a store's HR Manager (N2)** | `test_the_rule_saves_and_one_version_row_per_real_change`, `test_bad_rule_values_*`, `test_only_hr_manager_with_company_wide_reach_saves` (HR User and employee only), `test_wait_*`, `test_window_*`, `test_rule_refused_*` | Proven; run |
| SEC-11 one scoped manager reader | **Met** | `manager_rows` :651-686: `reports_to` = caller's Active Employee (`_employee_for`, attendance_correction.py:293), reports Active, manager-rule stamp, raised by the employee. The bell uses the same function (inbox_api.py:917, 973). Does not reuse `review_queue_filters`' non-HR branch | `test_the_manager_list_scope_and_modes`, `test_the_bell_counts_the_managers_rows_and_nobody_elses`, `test_the_manager_list_and_hr_groups_and_hr_queue_do_not_grow_*`, qa `test_ac85_ops28_*` | Proven; run |
| SEC-12 carry-over | **Met** | Raiser and own-record checks in `_gate`; Workflow check (:342); POST on all four writes; grep of the diff finds no `allow_guest`, no raw SQL and no `leave_approver` | `test_workflow_refusal_stands`, `test_the_manager_endpoints_are_post_only`, qa `test_sec12_no_endpoint_*guest`, `test_ac89_ac92_*leave_approver*`. `test_approvals_099` was edited, but only its query budget (61→62, 26→27), no security assertion | Proven. 04 lists several neighbour suites as not seen run by the test engineer |
| SEC-13 manager-only without new rights | **Met** (as amended 14 Dec) | `ignore_permissions` at :432, only caller `approve` :443, after `_gate`, the "Manager only" stamp check and `_proof_gate`. No role, DocPerm or JSON file in the diff. Other `before_submit` hooks still run, including R5 | `test_the_manager_approves_and_the_day_is_corrected`, `test_approve_is_refused_on_a_manager_then_hr_request_and_for_everybody_else`, `test_the_permission_skip_lives_in_one_named_function_only` (allows two: see N1) | Proven; run |
| PRIV-1 nothing new collected | **Met** | Eight Custom Fields on Attendance Request, no default (:31-47). No new DocType, export, public route or model prompt. Two new read endpoints (`manager_queue`, `hr_groups`) are scoped lists, not exports | `test_ac82_*` | Proven |
| PRIV-2 decline reason reach | **Partial** | `hr_groups` is HR-only and scoped by `review_queue_filters`' HR branch (:699-703, attendance_correction.py:1448-1497). No bell for a decline. **Gap F3:** the month view for a non-HR reviewer. Not tested on `month` or `day_sheet` | qa `test_ac78_*` (colleague, skip-level, a plain Employee; four list endpoints), views `test_a_colleague_or_other_manager_gets_nothing_*`, qa `test_ac80_*` (no email, no Notification Log) | Proven for the tested lists; F3 inferred |
| PRIV-3 managers never ranked | **Met** | `hr_groups` orders by `creation`, one manager name per row, totals only per group (:704-731) | Code read; no dedicated test | Proven in code |
| PRIV-4 no paths, no verifier for the employee | **Partial** | No `file_url` or `/private/` in any new payload; `_shape` drops the step and proof fields; HR's proof columns are read only for HR (`hr_view_fields`, :172-175). **Gap F2:** `record_lines` runs before slice 103's pop in `_shape` | qa `test_ac79_*` (it failed for the right reason when a path was added), views `test_a_decided_request_reads_*no_proof_line_for_the_employee` | Proven; F2 inferred reachable |
| PRIV-5 nothing personal in a log | **Partial** | Refusals use `refuse` with fixed keys; `approval_rule` logs only the key name (:73). Test asserts the exact key set and that the reason and name are absent. **Gap: there is no PII-in-logs scanner in CI** (no such script in `scripts/`, none in `ci.yml`). This is a programme gap that I own, not a slice gap | qa `test_ac34_*` reads the real log file | Proven |
| PRIV-6 record from stored values | **Met** | `record_lines` :558-606 reads only stored fields; "Not acted" stores N (:298) | `test_the_record_does_not_move_when_reports_to_or_the_rule_changes_later`, `test_the_wait_reads_the_setting_and_a_later_change_does_not_alter_the_record` | Proven; run |

## Findings

**F1 · Minor · P2 · A manager can decline a request they already cleared.** *Proven in code, not run.*
- **Scenario:** the live manager, on a "Manager then HR" request they cleared that HR has not yet decided, POSTs `attendance_levels.decline`. `_gate` (:354) checks only docstatus and the review status. `decline` (:407-418) has no `clear_is_valid` check. The request becomes Declined and final.
- **Why it matters:** `write_step`/`db_set` overwrites `alvoraa_mgr_step`, `_by` and `_on`, so the record loses the fact that the day was ever cleared. HR may already have verified the proof. Spec AC-34 lists "a request already cleared" as refused.
- **Fix:** one line in `decline`: `if clear_is_valid(doc): frappe.throw(_("You have already cleared this one."))`, plus a test. Or the founder accepts it in writing.
- The actor is the entitled manager and the outcome is a refusal, not an approval. So this is not a bypass.

**F2 · Minor · P2 · An employee answer can carry HR's verifier name in the record.** *Proven ordering; reachability inferred, not run.*
- In `_shape` (attendance_correction.py:1219-1227), `record_lines(row)` is built **before** the slice 103 pop of `alvoraa_proof_verified_by` (1243-1246). `record_lines` adds "Proof · Verified by {HR}" whenever that key is in the row (attendance_levels.py:588-596). It runs for any decided request on a migrated site, stamped or not.
- List reads are safe: the employee's month reads `request_fields()` without the proof columns.
- `_shape(doc.as_dict())` does carry them. `punch_fix.confirm` returns exactly that to the **employee** (punch_fix.py ~1602, ~1628).
- **Scenario:** an employee confirms or disputes a request HR filed for them. HR attached a file and ran `verify_proof`, which needs no proof stamp (attendance_proof.py:225-235). The reply's `record` names the HR verifier. This breaks 103 PRIV-3 / 177 PRIV-4.
- **Fix:** build `record_lines` after the 103 pops, or pass it a copy without the proof keys. Add a test on `confirm`'s reply.

**F3 · Minor · P3 · A non-HR reviewer may read a manager's decline reason in the month view.** *Inferred, conditional on tenant setup, not run.*
- **Scenario:** a tenant gives a non-HR role (a "Shift Supervisor") submit and read on Attendance Request, with no User Permissions. That user calls `attendance_correction.month(employee=X)`. `_subject` sends `_may_review()` callers to `_refuse_outside_scope`, which narrows nothing for a non-HR caller (attendance_correction.py:365-372, 437). The rows then carry `note`, `level.line` and `record`, each holding the reason.
- `note` exposure of **HR** decline notes in this view is older than this slice. The new data is the manager's reason.
- `test_ac78` does not cover `month` or `day_sheet`, and its "supervisor" holds only the Employee role.
- **Fix:** add a Shift Supervisor case to `test_ac78` on `month`. If it leaks, strip the reason for non-HR, non-manager callers in `_shape`. Owner: engineer. Not before release unless such a role exists on DTC (**not checked**).

**N1 · P4 · Two `ignore_permissions`, not one.** :432 and :484. The second is a Version row written after the settings guards (see the coordinator section). The `_approve_as_manager` docstring says "THE ONE use"; please correct it. `attendance_levels.py` is also not in `test_portal_security_010.CEILINGS`. Add it with ceiling 2 so the count can only go down. Repo count outside tests went from 358 to 360 (`git grep` on origin/dev vs HEAD).

**N2 · P4 · SEC-10 refusal logging.** An HR User refused by `_require_hr` writes no security-log line (older than this slice; it applies to every setting). There is no test as a store's HR Manager for the two new keys. `_refuse_store_hr` is proven in code only.

**N3 · P4 · Misleading comment in `open_evidence`.** It says Frappe refuses a manager a report's request. `manager_scope` grants a per-report User Permission on Attendance Request, so normally Frappe already allows it. The new clause matters only where that sync did not run. Also, the clause allows a decided or declined request, not only a waiting one. It is narrow (live manager, stamped) and logged, so I left it as a note.

## Items the brief asked me to check

| Check | Result | Label |
|---|---|---|
| Manager endpoints POST only, live-manager gate, one sentence, no walking names | Yes, except F1 | Proven; run (http tests) |
| Anything reaching `_approve_as_manager` without both gates | No. One caller, after `_gate` and `_proof_gate`; the skip flag cannot be injected | Proven |
| `open_evidence` clause | Attendance Request only, stamped only, live manager only, view row written | Proven; run (spike) |
| Who reads the decline reason | Employee, the declining or current manager, HR in scope. F3 is the exception | Proven for lists; F3 inferred |
| Private file path in a list or payload | None found | Proven; run (`test_ac79`) |
| Tenancy | Settings are per-site `DefaultValue` rows; the memo is `frappe.local`, one request only (call_cache.py). No cross-tenant path | Proven in code |
| Company scope | HR scoped by `review_queue_filters` and `decide_gates`; R5 on submit. Cross-company line managers are allowed, per OQ-6 (attendance_doors.py:65-66 returns early for non-HR). A manager who also holds an HR role and manages someone in another company can clear, but in "Manager only" R5 refuses the approve: a dead end that fails safe | Proven in code |
| Hand-edit guard on the eight fields | Desk, REST PUT, Data Import and `set_value` all go through `validate` | Proven for `save`; other doors inferred |
| Settings write | HR Manager or System Manager, not a store's HR; Version row | Proven; N2 |
| `security.log` lines | Written to the real file, fixed keys | Run by test engineer (`test_ac34`, `test_ac19`) |
| Notice "Cleared by" | Name and date only (register_notice.py:597-601), outside the fingerprint | Proven; run (`test_the_fingerprint_does_not_read_the_clear`) |
| Hindi rows | 74 added rows. A pattern scan for `@`, 4-digit runs and `/files` found nothing; the 6 I read are UI strings with `{0}` placeholders | Proven by grep (pattern-based) |
| `leave_approver` | Not read anywhere in the non-test diff | Proven (grep); run (`test_ac89_ac92`) |
| New free text drawn into HTML | Every new builder passes reason, note and record lines through `gpEsc`/`esc` (portal.js 8017-8019 and the new lines) | Proven in code |

## What must exist for these controls to be observable

On every live tenant the rule is unset. So every control here reads "nothing to do", and "0 findings" on production proves nothing. The test site needs the fixtures in 01c §8. The test engineer built them in `test_levels_177*`.

Before switch-on at DTC, still **not checked** (no access from here):
- Left or login-less `reports_to` counts.
- HR logins who are also somebody's manager.
- Whether any non-HR role holds submit on Attendance Request (this decides F3).

## Could not verify

- **No live call of my own.** The `a177` stack was down. To run F1-F3 I would need `a177-bench` with `test_site`.
- `frappe.client.submit` and Data Import as doors (04 says the same).
- The Frappe source I read is on `hrlocal-bench` (16.33.1). I did not confirm that `a177-bench` runs the same version.
- Baseline §2 DPDP rows are still stale (last verified 24 Aug 2026). Nothing in this review rests on them. Re-verifying is my open item (01c ⚠ COMPLIANCE 3).

## Residual risk

| Risk | Kind | Owner, date |
|---|---|---|
| F1: decline after a clear erases the clear | Temporary debt; one-line fix | Engineer to fix, or the founder accepts in writing before the push to dev |
| F2: HR verifier name in `confirm`'s reply | Temporary debt; move one line | Engineer, before release |
| F3: non-HR reviewer and the month view | Temporary debt, conditional on tenant roles | Engineer (test first). Not accepted yet |
| HR may skip managers from Desk; recorded but no alert | Intentional trade-off | The founder, 14 Dec 2026 (01c §12) |
| Security-log rotation (~2 MB); no PII-in-logs CI scanner | Temporary debt | Not accepted. Owner: the founder; scanner is mine to propose |
| Manager-only approval is valid evidence | Counsel relay, unsigned | The founder, 14 Dec 2026. I am not a lawyer |

## Subtract pass

I removed:
- a proposed Major on `record_change` (it is not reachable);
- a worry about an inbox row being counted twice when HR is also the manager (that is a usability issue, not security);
- a request to re-run neighbour suites (that is the test engineer's job, and 04 already lists them).

## Re-verification, round 1 (15 Dec 2026)

**Read:** worktree `.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, HEAD `eb98990ef`, the diff `ac75df1e2..eb98990ef`. `origin/dev` (`847ed447f`) is already in HEAD. **I ran nothing.** Every "proven" here is a line I read. The test counts (fixes 18, levels 43, views 24) are the orchestrator's run on `a177`, not mine.

**Same author, again.** I wrote 01c and the first review. This round checks fixes to my own findings. The techno-functional reviewer should still check my reading of PRIV-2 and PRIV-4.

### Verdict

**No Blocker. No stop-the-line issue.** All three of my findings are fixed in code. The architect's B-1 is fixed in code.

- **SEC: 12 met, 1 partial, 0 not met.** (was 11 / 2 / 0)
- **PRIV: 5 met, 1 partial, 0 not met.** (was 3 / 3 / 0)
- **Left open: 3 P3 items and 2 P4 notes.** None blocks the slice.

### The engineer's claims, one by one

| Claim | What I found | Label |
|---|---|---|
| F1: decline refuses a cleared request | `decline` checks `clear_is_valid(doc)` straight after `_gate` and throws "You have already cleared this one." (attendance_levels.py:417-418). A *stale* clear (the request was saved after it) is void by SEC-9, so a decline is then allowed. That is correct: a void clear is not "already cleared". Test `test_f1_*` checks the refusal and that the step stays Cleared | Proven in code |
| F2: the Proof line shows only to an HR caller | `record_lines` now needs `_is_hr(frappe.session.user)` as well as the proof key (:604). It reads the **caller**, not the payload, so it covers every door at once: `punch_fix.confirm` (:1602, :1628), `send` (:822), `day_sheet` (:921), `withdraw`, `decide`, `raise_correction`, `raise_for_report`. See R2 for the test | Proven in code |
| F3: the month reason is for HR, the employee and the live manager | `month` sets `reads_reason = is_self or may_read_reason(me.name)` (attendance_correction.py:682). `may_read_reason` is HR role or the subject's live manager (attendance_levels.py:701-706). `hide_reason` blanks `note`, `alvoraa_review_note`, `record` and the `level` line on a manager-declined row (:709-715). The pill stays. HR scope is still decided earlier by `_subject` / `_refuse_outside_scope`. The rule is narrower than PRIV-2 allows: a manager who declined and then stopped being the manager loses the reason. That fails closed, which is fine | Proven in code |
| day_sheet is own-record only | `day_sheet` reads `me = ac._me()` and filters `employee: me.name` (punch_fix.py:857, 864). No `employee` argument | Proven in code |
| B-1: `before_submit` refuses a declined or withdrawn stamped request on every door | `before_submit` (:298-334) now refuses when the manager step is Declined, or the status is Declined or Withdrawn, before `stamp_outcome` can write "Skipped". It is a doc hook, so Desk, `frappe.client.submit`, portal decide, bulk and import all reach it. The manager's own approve skips it by flag, but `_gate` (:358-359) already refuses a decided request. The step field is one of the eight that `guard_fields` locks, so HR cannot hand-edit "Declined" away before submitting | Proven in code; doors run by the orchestrator (`test_b1_*`) |
| m-3: non-HR refused on "HR only" stamps too | The `not _is_hr` refusal now runs for any stamp (:302-306), before the "HR only" return | Proven in code |
| Ceiling 2 in attendance_levels.py | The counter blanks docstrings and drops comments before counting (test_portal_security_010.py:1095-1130), so the two mentions in the docstring at :431 are not counted. Code uses: :441 and :493. Two | Proven in code |
| Not done: a log line for a refused HR User | True. `_require_hr` (hr_api.py:3733-3738) still throws a bare "Not permitted". It has five callers. See R1 | Proven in code |

### The two `ignore_permissions` uses, each gated

1. **`_approve_as_manager` (:441).** One caller, `approve` (:452). Before it: `_gate` (workflow check, row lock, manager stamp, caller is the live manager, caller is not the employee or the raiser, raised by the employee, draft and not decided), then the "Manager only" check, then `_proof_gate`. The flag is set on that one document. Every other `before_submit` hook still runs. **Gated.**
2. **`record_change` (:493).** Not whitelisted. One caller, `hr_api.set_org_setting` (:3701). Before it: `_require_hr` (HR Manager or System Manager), `_refuse_store_hr`, the key allow-list, the value check and `check_settings`. It writes one Version row only. **Gated.**

### Other paths I checked for the reason, the verifier and another person's proof

| Path | Result | Label |
|---|---|---|
| HR queue `to_review` | Waiting rows only, so no manager decline exists in it. `keep_levels=True` skips `record_lines`. The eight fields are popped before return (attendance_correction.py:2224-2225) | Proven in code |
| HR groups `hr_groups` | HR role and `review_queue_filters`' HR branch only (:770-774). Carries the reason, as PRIV-2 allows | Proven in code |
| Manager list and bell (`manager_rows`, inbox) | Waiting rows only (Declined and Withdrawn filtered out, :740). Proof object is state, one-file and date. No names, no paths. `_hr_will_see` returns only names for an HR caller | Proven in code |
| Employee's own inbox list (inbox_api.py:1228-1243) | Reads `alvoraa_review_note`, but only for the employee's own requests that are not done. Older than this slice | Proven in code |
| Monthly notice | Still "Cleared by {manager} · date" only. Not changed this round | Proven in first review; unchanged in the diff |
| Bell for a decline | None. No new Notification or sendmail in the diff | Proven by reading the diff |
| REST `/api/resource/Attendance Request` | Not closed by this round. See R3 | Inference from DocPerm and field definitions |
| New whitelisted endpoints, guest routes, raw SQL | None added in this round | Proven by reading the diff |

### SEC and PRIV, re-marked

Only the rows that moved, or that this round touched, are listed. All the others stand as in the first table.

| Item | Was | Now | Why |
|---|---|---|---|
| SEC-3 live direct manager only | Partial | **Met** | F1 fixed (:417-418), `test_f1_*` |
| SEC-5 Desk/REST/import cannot skip quietly | Met | **Met, stronger** | B-1 and m-3: a declined or withdrawn stamped request cannot be submitted and rewritten as Skipped; non-HR refused on every stamp |
| SEC-10 settings | Partial | **Partial** | Unchanged. An HR User's refusal still writes no log line (R1). There is still no test as a store's HR Manager on the two new keys. 01c asks for both |
| SEC-13 manager-only without new rights | Met | **Met** | N1 closed: the ceiling test now holds the file at 2 |
| PRIV-2 decline reason reach | Partial | **Met** | F3 fixed for `month`; `day_sheet` is own-record only. `test_f3_*` checks a non-HR reviewer, the employee and HR. The live manager's month read is checked only through `may_read_reason` (R4) |
| PRIV-4 no paths, no verifier for the employee | Partial | **Met** | F2 fixed by the caller check in `record_lines`, which covers every portal answer. The test is weaker than the scenario (R2) |
| PRIV-5 nothing personal in a log | Partial | **Partial** | Unchanged. Programme gap: no PII-in-logs scanner in CI. Mine to propose |

### What is left

**R1 · P3 · ticket, do not block · An HR User refused a settings change leaves no security-log line.** *Proven in code (hr_api.py:3737-3738).*
- **Scenario:** an HR User (not HR Manager) POSTs `hr_api.set_org_setting` with the approval rule. Frappe refuses with "Not permitted". Nothing is saved. Nothing is written to the security log.
- **Why not a blocker:** the refusal itself works, so nobody gains anything. The actor already holds an HR role. What is missing is the record that it was tried. It is older than this slice and covers five endpoints the same way.
- **Fix, for the ticket:** call `log_refusal` (access.py:71) inside `_require_hr` and keep the message the same. That only adds a log line to the five endpoints. It changes no answer. Then add the HR User and store HR Manager tests that 01c SEC-10 asks for. Owner: engineer. SEC-10 stays partial until then, or until the founder accepts it in writing.

**R2 · P3 · The F2 test cannot fail on the name.** *Proven by reading the test (test_levels_177_fixes.py:90-103).*
- The test uses a **manager-declined** request. On a declined request the Proof line was always "Not looked at…", so the "HR name is not in the record" check would have passed on the old code too. Only the "no Proof label" check fails for the right reason.
- The first review's scenario was an **approved** request with an HR verifier, read through `punch_fix.confirm`. That reply is not tested.
- **Fix:** one test: HR approves a request with a verified file, then the employee's `confirm` reply (or `_shape` as the employee) carries no HR name and no Proof line. Owner: test engineer, before release.

**R3 · P3 · worry, conditional on tenant setup · A REST read of Attendance Request is not covered by the portal fixes.** *Inference: DocPerm and field definitions read; nothing run.*
- The Employee role has `read` on Attendance Request with no `if_owner` (hrms attendance_request.json). Only User Permissions narrow it. The eight new fields and slice 103's `alvoraa_proof_verified_by` have no permlevel (attendance_levels.py:33-48, held_day.py:129-131).
- So: (a) an employee reading their **own** request through `/api/resource` gets the HR verifier's login and their manager's proof login. (b) Any role given `read` with no User Permission gets every manager's decline reason. PRIV-4 says "portal answers", and PRIV-2 says "endpoints the slice touches", so neither is broken as written. The spirit is.
- (a) is the same shape as slice 103's field, so it is older than this slice. (b) needs a tenant to grant such a role. Whether DTC has one is **not checked** (no access from here).
- **Not checked:** whether portal users can reach `/api/resource` at all. I would need an Employee session on `a177` to try one GET.
- **Fix if wanted:** move the verifier fields to permlevel 1 with HR read. Careful: a permlevel resets silently (see memory "Permlevel is not a scale"). That is its own small slice, not this one.

**R4 · P4 · The manager's own month read is tested only through `may_read_reason`.** The fixture lacks the per-report User Permission that `manager_scope` adds. The rule is proven in code. A real month call as the manager is not.

**R5 · P4 · A decline after a stale clear overwrites the old clear's name and date.** `db_set` with `update_modified=False` leaves no Version row. The clear was already void (SEC-9), so nothing is lost that counted. Acceptable simplification.

### Could not verify this round

- No live call of my own. The `a177` stack may be in use by the architect reviewer, as the brief said.
- R3: whether an Employee login can GET `/api/resource/Attendance Request`, and whether any non-HR role holds read on Attendance Request at DTC.

### Residual risk, round 1

| Risk | Kind | Owner, date |
|---|---|---|
| R1: refused HR User leaves no log line (SEC-10 partial) | Temporary debt; one call in `_require_hr` plus two tests | Engineer, as a ticket. The founder accepts it in writing or it is fixed before the push to main. Not accepted yet |
| R2: F2 test cannot fail on the name | Temporary debt; one test | Test engineer, before release |
| R3: REST read of verifier fields and decline reasons | Temporary debt, older shape plus a tenant condition | Founder to decide if a permlevel slice is wanted. Not accepted yet |
| No PII-in-logs scanner in CI (PRIV-5 partial) | Temporary debt, programme level | Me to propose; the founder to accept. Not accepted yet |
| Items from the first table (Desk skip with no alert, manager-only as evidence) | Unchanged | As recorded on 14 Dec 2026 |

### Subtract pass, round 1

I removed:
- a worry that the new `raised_again` date leaks to a non-reader (it is inside `record`, which `hide_reason` blanks);
- a worry that HR could hand-edit a request out of "Declined" before submitting (the step field is locked by `guard_fields`, and an HR-only decline is HR's own act on its own record);
- a note on the portal.js wording change (wording only, no data).
