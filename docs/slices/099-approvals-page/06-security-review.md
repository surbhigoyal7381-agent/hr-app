---
slice: 099-approvals-page
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-06
tier: 1 for security (who may decide, scope, a new write path that changes pay through the shift)
read_from: worktree .claude/worktrees/099-approvals-page, branch slice/099-approvals-page, HEAD 052acbe1, merge base origin/dev b8c47e9e. Diff read: `git diff origin/dev...HEAD`. Frappe source read (read only) in container hrlocal-bench, Frappe v16.33.1 (deploy pins 16.35.0; the two files I read are the permission and message code, which I did not compare across versions).
not_run: I ran no test and no bench. Every "ran it" below is the test engineer's, from 04-test-report.md (their own stack t099-*, now removed). Nothing touched dev or production.
labels: Proven = I read the file and line. Ran (tester) = the tester ran it and reported the output. Inferred = drawn from what I read. Not checked = I could not check it.
---

# 099 · Approvals page: security and privacy review

**Note first: I wrote the requirements (01c) that I am now checking.** I did not write the
code. The test engineer checked the same items on their own. Please have someone else
look at whether the requirements themselves were enough, especially Addendum A (shift
decide).

## Verdict: SHIP WITH FIXES

**Stop-the-line (P0): none found.** I found no cross-tenant path, no permission bypass,
and no statutory ID or leave reason in any reply or log.

**One fix before release (Major, P2):** HR users of one company can still learn the full
name of an employee in another company by guessing a leave id (M1 below). It is a
one-line fix. If it is not fixed, Surbhi must accept it in writing.

The independent security check that SEC-15 / AC-82 ask for on `decide_shift_request`
is section 2. **It passes.** Every check the brief listed is in the code, in the right
order.

## 1 · Findings, ranked

### M1 · Major · P2 · Cross-company name leak to HR roles in `action_leave`

**Who, how, what (Inferred from code, not run):** an HR User whose companies are A (by a
Company User Permission), signed in, POSTs `action_leave` with a guessed leave id that
belongs to an employee of company B. They are not entitled (`_can_action_leave` is false,
`hr_api.py:1125`). Then:

- `hr_api.py:1126` sets `hr` true for **any** HR Manager, HR User or System Manager,
  whatever their companies.
- `hr_api.py:1129-1133`: if the leave is Leave Without Pay at a company with a pay rule
  set, the answer is "Leave Without Pay for **{B employee's full name}** is decided by HR
  who look after them."
- `hr_api.py:1134-1140`: if the employee has no leave approver, the answer is "No leave
  approver is set for **{full name}** ...".
- Otherwise they get the one "not yours" sentence.

So the caller learns a company-B employee's full name, and that the leave is unpaid
leave or has no approver. Leave ids run in order, so they can be walked.

**Why the tester's "same exposure HR already has by role" holds only today:** our hooks
have no permission query on Employee or Leave Application (`hooks.py:663`), so an HR login
with **no** User Permission can already read every employee on the site in Desk. But
Frappe applies a Company User Permission to every link field
(`frappe/permissions.py`, `has_user_permission` step 2, Proven in v16.33.1). An HR login
**with** a Company User Permission cannot open company B's Employee or Leave Application
in Desk. For that login, `action_leave` is a new way to read B's names. D10 asks for
exactly those Company User Permissions before release, so the fix to D10 opens this.

**It also breaks AC-108** ("HR who is not the approver ... gets the one not-yours
sentence ... no person name"), for those two branches.

**Not a regression:** before 099 any signed-in user got the approver's email and the
employee's name. 099 narrowed it to HR roles. It is still a cross-company read, which is
second only to cross-tenant on our scale.

**Fix (one line, no new code path):** gate both sentences on scope as well as role:
`hr = (... & roles) and employee_in_scope(doc.employee)`. `employee_in_scope` is already
imported in `hr_api.py:20` and returns true for System Manager. Test: an HR User of A,
with a Company User Permission on A, probes a B LWP leave and a B no-approver leave and
gets the byte-for-byte "not yours" body; in-scope HR still gets the helpful sentence.

### m1 · Minor · P3 · An unknown id still looks different from a real one for expense and attendance

The B2 fix covers leave and shift. Two other decide paths still let a stranger tell a real
id from a made-up one:

- `decide_expense`, `hr_api.py:2653-2656`: the `except DoesNotExistError` branch does not
  call `frappe.clear_messages()`, so Frappe's "Expense Claim X not found" message travels
  with the refusal. This is exactly the D1 shape the tester proved for shift. Inferred,
  not run.
- `attendance_correction.decide`, `:2146`: `get_doc` has no `except` at all, so an unknown
  name returns Frappe's 404 "not found" while a real name returns "You cannot decide that
  request". Proven in code, not run.

Only the existence of an id leaks, and ids are sequential, so this is weak. AC-108 asks
for "one case per kind", so it is partly met. Fix: the same two lines leave and shift use.

### m2 · Minor · P3 · The row lock is proven requested, not proven under two writers

`test_two_taps_make_one_assignment` and `test_the_leave_is_read_with_a_row_lock` spy on
`frappe.get_doc` and check `for_update=True` was passed, then make a second call **after**
the first. They prove the lock is asked for (and would fail if removed). They do not run
two writers at once. AC-79 and AC-115 say "two simultaneous approves". The lock itself is
Frappe's `SELECT ... FOR UPDATE`, which I trust; the claim in the test report should say
"lock requested" rather than "concurrency proven".

### m3 · Minor · P3 · The balance fail-soft test fakes the refusal

`test_a_failed_lookup_fails_soft_and_logs_only_the_leave_id` mocks `get_leave_balance_on`
to raise. It never runs the real refusal in `validate_leave_access`
(`hrms/hr/doctype/leave_application/leave_application.py:1596-1605`), which is the case
01c PRIV-3 named (a named approver who is not the default approver and cannot read the
Employee). Code reading says the `except Exception` at `inbox_api.py:433` catches it.

Side effect, Proven in Frappe source (`frappe/utils/messages.py`, the message is added to
`message_log` at line ~107 before the raise at ~108): a real refusal leaves a stray
"Not permitted" message in the `get_inbox` reply. The page does not show it, because the
portal reads `_server_messages` only on a failed call (`portal.js:49-68`). Harmless today;
note it if a later caller relays messages on success.

### P4 notes (security debt, no action needed now)

- The "Approving changes their shift from today" line uses the browser's date
  (`portal.js:8210`, `localToday()`). A phone with a wrong clock could hide the warning.
  Display only: the server refuses a past start (`hr_api.py:3024`) and works out
  `past_start` itself (`inbox_api.py:999`).
- On an overlap, Frappe's own sentence reaches the named approver and names the employee
  id (AC-80 accepted this). The approver can already read the request.
- `action_leave` still accepts a reject with the `reason` key left out
  (`hr_api.py:1143`, unchanged). PRIV-4 said "as today"; the page always sends one.

## 2 · Independent check of `hr_api.decide_shift_request` (SEC-15 / AC-82)

All Proven by reading `hr_api.py`; the test that proves each one is named. "Ran (tester)"
means the tester ran it and reported OK on HEAD-equivalent code.

| Check the brief asked for | Where | Test |
|---|---|---|
| POST only | `:2982` `methods=["POST"]` | `test_a_get_cannot_decide_a_shift_request_AC72` (real HTTP), `test_a_get_cannot_decide`; no-token POST refused: `test_a_post_without_the_csrf_token_is_refused_AC72`. Break-checked (tester). |
| Row lock | `:3005` `for_update=True` | `test_two_taps_make_one_assignment` (lock requested; see m2) |
| Named approver **and** Active Employee | `:3009` `doc.approver != user or not _get_employee(user)`; `_get_employee` filters `status = "Active"` (`:305-313`) | `test_hr_who_is_not_the_named_approver_is_refused_with_the_same_words_as_an_unknown_name`, `test_an_approver_whose_employee_has_left_is_refused` |
| "Not yours" before any state | `:3006-3010` run before cancelled (`:3017`), decided (`:3020`) and past-start (`:3024`) | `test_the_walk_..._byte_for_byte_alike_AC93_AC108` (8 ids, one body per kind, Ran (tester), break-checked); `test_a_stranger_learns_nothing_from_a_decided_request` |
| Unknown id = same answer | `:3006-3008` clears Frappe's "not found" message, then the same `refuse` | `test_D1_an_unknown_shift_name_looks_exactly_like_a_real_one_over_http_AC74` |
| Raiser check. **No own-decision hook exists on Shift Request** (`alvoraa_portal/hooks.py:658-660` has only `before_save` share clean-up; nothing in `hrms/hooks.py`), so this is the only guard on this door | `:3013` `refuse_own_decision(doc.employee, ...)`; `:3014` `doc.owner == user` refused | `test_the_employee_cannot_decide_their_own_request_even_as_approver`, `test_the_raiser_cannot_decide_their_own_request` |
| Start date: today or later only | `:3024` `getdate(doc.from_date) < getdate(today())`, server date, both actions | `test_a_request_that_started_in_the_past_is_refused_and_stays_draft`, `test_a_request_starting_today_can_be_decided`, `test_a_past_start_is_refused_over_http_AC78` |
| Reason 1 to 140 on decline | `:3027-3032` | `test_decline_needs_a_reason_of_one_to_140_letters`, `test_a_forged_decline_reason_is_refused_by_the_server_AC77` |
| Reason stored escaped | `:3040` `escape_html`, Comment with `DECLINE_REASON_SUBJECT` | `test_decline_stores_the_reason_escaped_and_makes_no_assignment` |
| Company from the Employee | `:3035` before `submit()`; filing path `:2970` ignores the browser's company | `test_the_assignment_gets_the_employees_company_not_the_requests`, `test_the_company_comes_from_the_employee_not_the_browser` |
| No `ignore_permissions`, Frappe's submit check still runs | `:3037` plain `doc.submit()` | Read; `grep` of the non-test diff finds no `ignore_permissions` |
| Reply is `{name, status}` only; Frappe's "Shift Assignment X created for Employee Y" cleared | `:3044-3045` | `test_approve_makes_one_assignment_and_replies_with_two_keys`, `test_control_a_post_with_the_token_approves_and_replies_with_two_keys` |
| Audit: who and when | Frappe Version row | `test_the_history_row_names_the_approver` (`ignore_version=False`) |
| Refusal leaves a trace | `refuse` → `log_refusal` (`hrms/.../access.py:71-99`), ids and user only | `test_a_refusal_writes_one_line_to_the_real_security_log` (asserts a real file handler) |
| Past days not re-judged (money) | Frappe behaviour, by design | `test_approving_today_leaves_a_punch_and_a_marked_day_alone` (synthetic data; DTC-shaped copy **not run**, OPS-33) |

**Residual on this door:** Desk still lets any HR User submit any Shift Request, including
one they filed (R4, Frappe's rule, unchanged). The portal door is narrower than Desk.

## 3 · Every SEC and PRIV item

| Item | Status | Mechanism (Proven unless marked) | Test |
|---|---|---|---|
| SEC-1 page gate cosmetic, server is the gate | **Met** | One boolean `may_review` added to `get_nav_counts` and `get_inbox` (`inbox_api.py:1226`, `:1304`, `:1245`). No new data endpoint. `to_review` still refuses non-reviewers | personas `test_an_employee_gets_nothing_and_the_endpoint_refuses_them`, `test_a_manager_without_the_review_right_gets_no_attendance_queue`; `test_both_replies_carry_one_boolean_and_nothing_else_new` |
| SEC-2 approval rows only | **Met** | Page groups from approval parts and `to_review` only (`portal.js` `apGroupHtml` / `apRows`) | DOM: groups never from `my_requests` (tester) |
| SEC-3 decisions through existing functions | **Met** | Leave `action_leave`, expense `decide_expense`, attendance `decide` with `seen` (`portal.js:8304-8316`). No `decided_as` sent. `action_leave` changed only in order and lock, as SEC-12 and F6 asked | DOM wire tests (break-checked), `test_browser_call_args_045` |
| SEC-4 `action_leave` POST only | **Met** (landed first as ALV-594) | `hr_api.py:1095` | `test_a_get_cannot_decide_a_leave_AC30`, `test_a_leave_post_without_the_token_is_refused_and_with_it_works_AC30`, `test_security_alv594` |
| SEC-5 values drawn as text | **Met** | Every person value through `esc()` in `apRowHtml` (`portal.js:8160-8225`); ids in `data-id` and one delegated handler (`:8387`); reason-box id stripped of all but `[A-Za-z0-9_-]` | DOM AC-58 hostile text (tester) |
| SEC-6 HR with no company → empty queue | **Met** | `attendance_correction.py:1397-1399`. Both readers use the same helper (`to_review` `:2061`, inbox `inbox_api.py:894`), so no unscoped sibling. Shift Supervisor path unchanged | `test_hr_with_no_company_gets_an_empty_list_not_an_error_AC52`, `test_hr_login_with_no_company_gets_an_empty_queue`, `test_a_reviewer_who_is_not_hr_keeps_the_old_scope`, `test_hr_of_one_company_sees_that_company_and_not_the_other` (break-checked, real data, no mock) |
| SEC-7 nothing in the address | **Met** | Route `#approvals` only; no title, history or storage write in the page code (diff grep) | DOM `location.href` / `history.state` (tester) |
| SEC-8 refusals leave a trace | **Partial** | `refuse` everywhere on the new paths | Real log file on the test bench for shift. **Not checked** that dev or production log files get lines (ALV-391, R3) |
| SEC-9 one POST endpoint wrapping Frappe | **Met** | Section 2 | Section 2 |
| SEC-10 named approver + Active Employee | **Met** | `hr_api.py:3009` | Section 2 |
| SEC-11 raiser cannot decide | **Met** | `:3013`, `:3014` | Section 2 |
| SEC-12 "not yours" before state | **Partial** | Met for shift, and for leave callers without an HR role (byte-for-byte over HTTP). **Not met for HR-role callers of leave (M1)**. Expense and attendance still leak id existence (m1) | `test_the_walk_..._byte_for_byte_alike_AC93_AC108`; no test for HR out of scope |
| SEC-13 decline reason 1 to 140, escaped Comment | **Met** | `:3027-3041` | Section 2 |
| SEC-14 audit: who, when, as what | **Met** | Version row; Comment by decider | `test_the_history_row_names_the_approver` |
| SEC-15 side effect stated; independent check | **Met** | Today line `portal.js:8210` (browser date, P4); past-start rows have no buttons; section 2 is the check | `test_approving_today_leaves_a_punch_and_a_marked_day_alone`; DTC-shaped run **not done** |
| PRIV-1 same facts plus balance only | **Met** | `ROW_KEYS` cuts every row (`inbox_api.py:117-164`); `employee` read for the balance is cut (`:608`) | `test_row_keys_are_exactly_the_agreed_set`, `test_the_leave_reason_is_never_in_a_row_or_a_count_call` (break-checked) |
| PRIV-2 "not yours yet" only from `to_review` | **Met** | `apRowHtml` `k === "ny"` draws the server's `not_yet`, no buttons | DOM (tester) |
| PRIV-3 balance minimal, cannot break the page | **Met**, test thin | `_add_balance_after` (`inbox_api.py:395-438`): server ids only, Frappe's `get_leave_balance_on` which calls `validate_leave_access`, no `ignore_permissions`, never stored, only when `rows_per_part` is passed, never in `get_nav_counts`; on failure `None` plus one Error Log with the leave id only (`:435`) | `test_home_and_notifications_carry_no_balance_and_cost_nothing`, `test_the_bell_never_looks_up_a_balance`, `test_a_failed_lookup_fails_soft_and_logs_only_the_leave_id` (mocked, m3) |
| PRIV-4 reason 1 to 140 | **Met** as specified ("as today") | Leave `hr_api.py:1143-1148`, expense, shift `:3027-3032` | `test_a_forged_decline_reason_is_refused_by_the_server_AC77`; P4 note on an omitted leave reason |
| PRIV-5 shift row and reply carry nothing new | **Met** | Row keys plus `past_start` (`inbox_api.py:164`); reply `{name, status}`; messages cleared | `test_row_keys_are_exactly_the_agreed_set`, reply-key tests |
| PRIV-6 company from the Employee | **Met** | `hr_api.py:2970`, `:3035` | Section 2 |

## 4 · The questions the brief asked

| Question | Answer | Label |
|---|---|---|
| B2: one identical 403 body for missing, not-theirs, decided, cancelled (leave and shift) | **Holds** for callers without an HR role. Leave `hr_api.py:1111-1115` and `:1141`; shift `:3004-3010`. All before any state check | Ran (tester), byte-for-byte over HTTP, break-checked twice; code Proven |
| HR names in the LWP and no-approver sentences | **Cross-company leak, not within HR scope.** `hr` is a role test only (`:1126`); no `employee_in_scope` / `permitted_companies` call. See M1 | Proven in code, scenario Inferred, not run |
| Decider name only to the entitled caller | **Holds.** Every call of `already_decided_sentence` sits after the entitlement check: leave `:1158-1160` (after `:1125`), expense `:2662` (after `:2657`), shift `:3021` (after `:3009-3016`), attendance `attendance_correction.py:2190` (after submit right `:2176`, scope `:2180`, own `:2184`). Full name from `User.full_name`, never the email (`hr_api.py:1089`). For leave, expense and shift the name is given only when `modified_by` equals the named approver. Attendance uses `alvoraa_reviewed_by`, stamped with the decider (`:263`, `:276`, `:2206`); Withdrawn is excluded because there it holds the employee | Proven in code; `test_the_decider_is_named_only_when_it_is_the_named_approver`, `test_the_approver_is_told_who_decided_it_and_nothing_changes_twice` |
| `balance_after` only to the named approver, fails soft | **Holds.** Computed only inside the leave part, whose rows are already filtered to the caller; Frappe's own access check runs as the caller; failure gives `None` | Proven in code; real refusal path not run (m3) |
| HR with no company → empty list (SEC-6); D10 | **Holds.** See release note below on how to do D10 safely | Ran (tester), break-checked |
| New personal data in logs, URLs, notifications | **None found.** New log writes: `refuse` lines (ids, caller's login, rule) and one Error Log per failed balance, holding the leave id only. No new notification code, no new URL parameter, no storage. Shift rows now reach Home and the bell, but to the same named approver the part already served | Proven (diff grep for logger, log_error, sendmail, notify, publish_realtime, storage, history) |
| Cross-tenant | **None.** No new cache key, site config read, cross-site call or guest route. One new whitelisted method, POST, signed-in only. Each tenant is its own site and database | Proven for the diff; the one-site-per-tenant set-up Inferred, not re-checked |

## 5 · Release note for D10 (do not do it the obvious way)

**Do not give every HR login a Company User Permission as a blanket step.** Frappe applies
it to every DocType with a Company link (Proven, `frappe/permissions.py` step 2), so it
also narrows that person's Desk access everywhere. It also makes M1 a real leak for them
until M1 is fixed.

The check SEC-6 really needs is smaller: list HR Manager and HR User logins that have
**neither** a Company User Permission **nor** an Active Employee record
(`permitted_companies`, `access.py:238-260`). Only those see an empty queue. Decide each
by name. Not checked on any tenant (needs read-only production access I will not use).

## 6 · What must exist for each control to be seen working

| Control | Needs on the site |
|---|---|
| SEC-6 | An HR login with no Company permission and no Active Employee |
| Leave LWP branch (and M1) | A company with a pay rule set, and an LWP leave |
| Shift decide | A Draft Shift Request naming the caller as approver, starting today or later |
| "Not yours yet" | An HR person, a request inside the two-day wait, and one they raised |
| Balance fail-soft (real) | A leave whose approver is not the employee's default approver and who cannot read the Employee |

## 7 · What I could not check

- The running page, dev or production. Everything here is code reading plus the tester's runs.
- That dev or production `security.log` now receives lines (R3, ALV-391).
- How many real HR logins match the SEC-6 / D10 shape on each tenant.
- The DTC-shaped approval run for the shift side effect (OPS-33).
- That Frappe 16.35.0 (deployed) matches the 16.33.1 source I read for user permissions and messages.

## 8 · Residual risk

| # | Risk | Owner | Accepted? |
|---|---|---|---|
| R1 | Departed HR login lists a whole queue | — | **Closed** by SEC-6 (Surbhi's decision 6 Dec 2026) |
| R2 | A non-HR reviewer with the submit right sees every company's queue (W1D-14) | Surbhi | Open, not accepted in writing |
| R3 | Security log lines not confirmed on dev or production | hrms-devops-engineer | Open |
| R4 | Desk lets any HR User submit any Shift Request, even their own | Surbhi | Open |
| R5 | A shift change does not re-judge days already marked (money) | Surbhi | Narrowed by Q6 (today or later only); open for "today" |
| R6 (new) | Once HR logins get Company User Permissions (D10), a departed HR person keeps queue access through that permission, because it is read before the Active Employee check (`access.py:256` before `:259`), and ERPNext does not disable a leaver's login. Offboarding must remove the permission or disable the user | Surbhi | Open |
| R7 (new) | M1, if not fixed | Surbhi | **Open. Needs a fix or a written acceptance before release** |

Debt labels: M1 is **temporary debt** (removed by the one-line scope gate). m1, m2, m3
are **acceptable simplifications** for now. Nothing here is dangerous debt.

## Subtract pass

Removed from my draft: a finding on the `f"Unknown action: {action}"` echo in
`action_leave` (old, unchanged, POST and CSRF protected); a finding on the stray row lock
a stranger can take for one request (trivial); a separate row for every OPS item (the
DevOps review owns them). Kept M1 because it is a cross-company read, and the D10 note
because the obvious way to do D10 makes M1 worse.

---

# Round 2 · after review fix round 1 (7 Dec 2026)

Read: worktree `.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`,
HEAD `58e6f5e9`, diff `618f7ac9..HEAD`. Code reading only. **I did not run any test**:
no stack for this worktree was up, and the engineer's runs are in `03` section 11. I did
not touch dev or production. I wrote the round 1 review, so this round checks my own
findings; a second reader on M1 is welcome.

## Verdict: SHIP

M1 is fixed and has a real-HTTP test that would fail without the fix. m1 and m3 are fixed.
One small tell is left for attendance after D10 (m1-r below, Minor, P4). Nothing blocks.

## Each round 1 finding

| Finding | Now | Evidence | Label |
|---|---|---|---|
| **M1** HR of company A sees a company-B name in the LWP and no-approver sentences | **Fixed** | `hr_api.py:1128-1129`: `hr = (HR roles & caller's roles) and employee_in_scope(doc.employee)`. An empty role set short-circuits, so no query for non-HR. Out of scope falls to `refuse(not_yours, ...)` at `:1144` | Proven in code |
| M1 helper choice | **Correct** | `access.py:334-344` `employee_in_scope` builds on `permitted_employee_filters` (`:297-331`) and `permitted_companies` (`:238-260`): System Manager everyone; HR with a Company User Permission those companies; HR without one the company of their own **Active** Employee (`:259`, so a leaver does not keep it); neither = `NO_EMPLOYEES`, matches nothing; a Branch permission narrows further. It joins conditions as a list, so the `name` trap is avoided. It is the same scope the queue and attendance `_scope_conditions` use, so the sentence and the queue cannot disagree | Proven in code |
| M1 test | **Good, one shape only** | `test_approvals_http_099.py:285` `test_hr_of_one_company_is_told_nothing_about_another_companys_leave_M1`: real login and CSRF token, HR probes a company-B no-approver leave and a made-up id, both 403, bodies byte-for-byte equal, no name. Control: the same HR on an own-company no-approver leave still hears "No leave approver is set" | Proven in code. Run and break-check reported by the engineer (`03` s.11), not run by me |
| M1 test gap | **Minor, no action** | The HR fixture (`fixtures_099.py:31-35`) has an Active Employee and **no** Company User Permission, so the test proves the fallback branch, not the Company-permission branch M1 described. Both go through the same `permitted_employee_filters` line, so the risk is low. The LWP sentence branch is not probed for out-of-scope HR; it uses the same `hr` gate | Inferred |
| **m1** expense not-found tell | **Fixed** | `hr_api.py:2659` `frappe.clear_messages()` before `refuse(not_yours, ...)`. HTTP test `test_a_missing_expense_claim_and_somebody_elses_answer_byte_for_byte_alike` compares status and body; cleans up its claim | Proven in code; run reported, not by me |
| **m1** attendance not-found tell | **Fixed for the common shape** | `attendance_correction.py:2146-2154`: `DoesNotExistError` → `clear_messages()` → `refuse(...)` with the exact sentence of `_refuse_outside_scope` (`:371-372`), same rule `SEC-17`, same endpoint string. `refuse` (`access.py:96-98`) writes one log line then throws `PermissionError`, so the status is the same 403. Test: `test_approvals_personas_099.py` `test_a_missing_request_name_and_one_outside_the_scope_answer_alike` compares the exception text and the message log, in Python, not over HTTP | Proven in code; run reported, not by me |
| **m3** balance refusal wrote an Error Log | **Fixed** | `inbox_api.py:433-437`: `PermissionError` → `clear_messages()` (this also removes the stray "Not permitted" I noted), `None`, no Error Log. Other errors still log the leave id only. Test split in two, both halves assert. Still mocked, not the real `validate_leave_access` path | Proven in code |
| m2 lock under two writers | Unchanged, as expected | Engineer skipped the threads test; the report should keep saying "lock requested" | — |

## New findings this round

**m1-r · Minor · P4 · attendance: two shapes still tell a real name from a made-up one.**
Only the fact that a request name exists leaks; no person data.
1. *HR with a Company User Permission (the D10 shape)* asks `decide` for a company-B
   request. Attendance Request has a `company` link (`attendance_request.json`), so Frappe's
   `doc.has_permission("submit")` (`attendance_correction.py:2176`) refuses first with "You
   cannot decide that request...". A made-up name gets "That employee is outside...". The
   two sentences differ. Inferred from code and round 1's reading of Frappe's
   user-permission step; not run.
2. *A non-HR reviewer with the submit right* (Shift Supervisor, R2) has no scope check, so
   the same difference appears. Inferred.
Fix if wanted: use the same sentence in the `has_permission` refusal. Not needed for release.

**P4 note · the not-found refusals log `name: None`.** `action_leave`, `decide_expense` and
`decide` log the refusal without the probed id, so a name-walking attempt shows as many
`None` lines from one user, not as the ids tried. Enough to spot a walk; logging the probed
string would be better. Security debt only.

**JS fix round (architect BLOCK).** `apPunchFacts` in `portal.js` brings back facts the old
`acPfCard` showed (filer name and login, reason, replaces, confirmed date). Every person
value goes through `esc()`; the toast uses `textContent` (`portal.js:274`). No new field
reaches the browser: the data is the `to_review` card the old card already read. Proven in
the diff.

## Every SEC and PRIV item, round 2

| Item | Round 1 | Round 2 | What changed |
|---|---|---|---|
| SEC-1 page gate cosmetic | Met | **Met** | unchanged |
| SEC-2 approval rows only | Met | **Met** | unchanged |
| SEC-3 decisions through existing functions | Met | **Met** | unchanged; old card's decide helpers deleted, the row is the only caller |
| SEC-4 `action_leave` POST only | Met | **Met** | unchanged |
| SEC-5 values drawn as text | Met | **Met** | new `apPunchFacts` lines all escaped (checked) |
| SEC-6 HR with no company → empty | Met | **Met** | unchanged |
| SEC-7 nothing in the address | Met | **Met** | unchanged |
| SEC-8 refusals leave a trace | Partial | **Partial** | the new branches call `refuse`; dev and production `security.log` still not confirmed to receive lines (R3, ALV-391) |
| SEC-9 one POST endpoint | Met | **Met** | unchanged |
| SEC-10 named approver + Active Employee | Met | **Met** | unchanged |
| SEC-11 raiser cannot decide | Met | **Met** | unchanged |
| SEC-12 "not yours" before state | Partial | **Met** | M1 and m1 fixed; m1-r is an existence-only tell in two uncommon shapes |
| SEC-13 decline reason 1-140 | Met | **Met** | unchanged |
| SEC-14 audit | Met | **Met** | unchanged |
| SEC-15 side effect; independent check | Met | **Met** | unchanged; DTC-shaped run still not done |
| PRIV-1 same facts plus balance | Met | **Met** | punch-fix facts restored to what the old card showed, no more |
| PRIV-2 "not yours yet" from `to_review` | Met | **Met** | unchanged |
| PRIV-3 balance minimal, fails soft | Met, test thin | **Met** | refusal now silent and logs nothing; test still mocked |
| PRIV-4 reason 1-140 | Met | **Met** | unchanged |
| PRIV-5 shift row carries nothing new | Met | **Met** | unchanged |
| PRIV-6 company from the Employee | Met | **Met** | unchanged |

## Residual risk, round 2

| # | Change |
|---|---|
| R7 (M1) | **Closed** by the scope gate, 7 Dec 2026 |
| R6 | Still open (Surbhi): after D10, a leaver keeps scope through the Company User Permission, and now also keeps the helpful LWP / no-approver sentences for that company. Offboarding must remove the permission or disable the login |
| R2, R3, R4, R5 | Unchanged, open, owners as in section 8 |
| R8 (new) | m1-r existence tell for attendance in the D10 and Shift Supervisor shapes. Owner Surbhi. Acceptable simplification; not accepted in writing yet |

**Not checked this round:** any test run (I relied on `03` s.11); the Company-permission
branch of M1 by a test; `security.log` on dev or production; the engineer's note that the
attendance-correction module run printed one summary only.

**Subtract pass:** removed a re-listing of section 2 (shift decide, untouched by the diff)
and a note on the `f"Unknown action"` echo (round 1 already dropped it). Kept m1-r because
D10 will make shape 1 real.
