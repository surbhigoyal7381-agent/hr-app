---
slice: 176-goal-check-ins
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-14
code read: worktree .claude/worktrees/176-goal-check-ins, branch slice/176-goal-check-ins, head 065d91c17, diff against origin/dev bba61277f
risk tier: Tier 1
verdict: ONE BLOCKER (B-1). Slice not ready until it is fixed or Surbhi accepts it in writing.
re-verified: 2026-12-14, head 115fbb085 (rebased on origin/dev bcc069d56). NO BLOCKER. B-1 and M-1 closed, proven by running. Two new Minors (N-1 P2, N-2 P3). See the Re-verification section at the end.
---

# 176 Goal check-ins: security and privacy review

**Recommend only. Surbhi decides.** I am not a lawyer.

**Same-author warning (lesson 6).** I wrote `01c`, the requirements this review checks. I did not write the code. One gap below (M-1) is a case my own `01c` did not foresee. Please have the technofunctional reviewer read section 1 of `01c` against M-1 as a second pair of eyes.

## 0. Bad news first

**B-1 (Blocker, P1): a departed HR person can read every check-in note in their old companies.** Round 2 (`065d91c17`) opened `get_history` to "HR with no Employee record". The code does not check for "no record". It checks for "no Active record". A leaver has a record whose status is Left, so they pass. ERPNext does not switch off a leaver's login (lesson 3). It also gives every linked user a Company User Permission by itself (`erpnext/setup/doctype/employee/employee.py` 208-210). So this is the normal case for a leaver, not a rare one. **Proven by running it** (section 3).

**M-1 (Major, P2): a System Manager who also holds an HR role reads the notes of every company, whatever their Company User Permissions say.** Each read is logged. This rule is older than round 2. Round 2 extends it to accounts with no Employee record, which is what most tenant admin accounts are. **Proven by running it.** It needs Surbhi's decision, not a code guess.

Nothing is live. This branch is not on `dev` or `main`.

## 1. What I read and ran

- **Code, read in full:** `alvoraa_portal/goal_checkins.py` (893 lines). `goal_check_in.json` and `.py`. `alvoraa_goals/permissions.py` 164-176 and `hooks.py` 61, 76. The diffs of `goals_api.py`, `inbox_api.py`, `notices.py`, `hooks.py`, the Photo Access Log JSON and `test_portal_security_010.py`. The draft and render parts of the `portal.js` diff.
- **Code, read in part:** `hrms/alvoraa_hr_core/access.py` (`log_refusal`, `refuse`, `permitted_companies`, `permitted_branches`, `permitted_employee_filters`, `_many`, `employee_in_scope`). `held_day._may_change_settings`.
- **Frappe source, in `gci-bench`:** Frappe `012667b`. `notification_log.py` 61-66 and 200-215. `notification_settings.py` 70-85 ("Alert" never emails). `utils/__init__.py` 315 (`get_traceback` has no locals by default). `app.py` 283-308 (every `/api` answer gets `no-store`). ERPNext `employee.py` 197-210.
- **Ran:** one probe script on `gci-bench`, site `test_site`, inside a transaction that was rolled back. Made-up users only. Section 3 has the details. The containers are stopped again. The probe file is still at `/tmp/probe176.py` inside `gci-bench`, because I was not allowed to delete it there. It holds no secret.
- **Docs:** `01c`; `02-functional-spec.md` section 4 and her decisions at the end (S-3); `03-implementation-notes.md` fix rounds 1 and 2; `04-test-report.md` sections 4, 5 and 10; the memory note `legal-retention-rules-2026-09`.
- **Not run:** the slice's own test suites. I rely on the tester's runs for those and say so in each row.

## 2. Threat model, as built

1. **Who wants it and how:** a curious colleague, an old manager, a departing HR person or manager whose login still works, and HR of another company. Desk and REST are closed (SEC-1), so the endpoints are the only doors.
2. **Blast radius:** one person's history per call. A whole company if someone loops over the calls. Each tenant has its own database, so one tenant cannot reach another.
3. **What is new:** a manager's reply on a record about a person, an HR names list, daily bells, and a phone draft.
4. **How we would find out:** each HR read writes an `Alvoraa Photo Access Log` row, and each refusal writes a `security.log` line. A leaver HR read (B-1) **is** logged. But nobody reviews that log as a routine, so in practice we would find out only if someone went looking.

## 3. The demonstration (B-1 and M-1)

Site `test_site` on `gci-bench`, code at `065d91c17` (the bench mounts this worktree). One Goal Check-In for an Active person in `GCI Company A`, with the note `SENTINEL-NOTE-176`. `feature_on` was patched to True. Everything was rolled back.

| Caller | Employee record | User Permission | `get_history` result | Audit row |
|---|---|---|---|---|
| HR Manager, left the company | status Left | Company = GCI Company A (added by me) | **allowed, viewer "hr", note returned** | 1 |
| HR Manager, left the company | status Left | Company = GCI Company A (**added by ERPNext by itself** when the user was linked) | **allowed, note returned** | 1 |
| System Manager + HR User | none | Company = GCI Company B only | **allowed, note from Company A returned**; `permitted_companies` = all 26 companies | 1 |

Before round 2, `_gate` refused all three callers, because none had an Active Employee. Inference from the diff: line 438 is the only change to `get_history`.

## 4. Every SEC and PRIV item

| Item | Status | Mechanism (file:line) | Proof | Label |
|---|---|---|---|---|
| SEC-1 Desk and REST closed | **met** | `permissions.py` 168-173: query hook `"1=0"`, `has_permission` True only for Administrator. Wired in `alvoraa_goals/hooks.py` 61, 76. DocPerms: only a System Manager row is left. The sidebar link is removed | Tester: `test_sec1_desk_and_rest_stay_closed_to_every_role_over_http` (6 roles, break-tested) | code read: proven. Test: not re-run by me |
| SEC-2 one read rule | **partial** | `who_may_read` 161-185 is used by `get_history` 442 and `send_reply` 615. The manager readers use the same fields (`_WAITING` 542, nudge 844, inbox `_part_checkin_replies`). HR readers use `employee_in_scope` / `permitted_*`. The old `goals_api.get_checkins` is **deleted** (good). **Gaps:** B-1 (a leaver HR passes) and M-1 (System Manager + HR sees every company). 01c §4 says "anyone whose Employee is not Active: nothing" | Tester's 12-actor HTTP matrix passes. It has **no leaver-HR actor** and **no System Manager + HR actor**. My probe shows both get through | proven by running |
| SEC-3 write path | **met** | `send_checkin` 330-390: `employee`, date and owner come from the session. Owner check 351-353. `_whole` 310-320. 500-character limit 376 and again in DocType `validate`. Columns exist in the JSON | Tester: AC-5/6/7, OPS-22 | code read: proven |
| SEC-4 reply | **met** | 613-631: `_gate`, then a row read `for_update` before any other read of the row in the request, `who_may_read == "manager"`, refused if already replied, `replied_by`/`replied_on` from the server, `reply_text` is Small Text, no edit endpoint | Tester: AC-44 to 50, AC-48 over HTTP. Two-at-once: checked by reading the code, not by a test | code read: proven. Concurrency: inferred |
| SEC-5 rendered as text | **met** | My grep of the check-in part of `portal.js` found no note, reply or name put in as HTML without `esc` | Tester's DOM test with hostile text (history, waiting list, HR list) | inferred from grep, plus tester's test |
| SEC-6 signed in, no cache, refusals logged | **met** | 11 endpoints, none `allow_guest` (counted). Refusals go through `access.refuse`, and `security_logger` raises the level (ALV-391 is fixed). `no-store` is Frappe's default on `/api` (`app.py` 291), and the module adds it too. Rhythm: `guard_company_settings` 729 plus `save_checkin_settings` 760 | Tester: AC-75 x3, the refusal read as a line **in the log file** | proven (code). Tests: not re-run |
| PRIV-1 HR reads logged, fail closed | **met** for the paths that exist | `_log_read` 417-432 runs on every `who == "hr"` read (445), before any note is read. Any error means the notes are withheld (446). One row per viewer, person and day. Fields: employee, name, company, source, viewer, time and date. **No note text.** POST only (435), so a GET cannot roll the row back (QA-1 fixed) | Tester's POST and GET tests. My probe: one row each time | proven by running |
| PRIV-2 HR list minimum | **met** | `_hr_list` 693-724 returns `employee`, `employee_name`, `days`, `notes` (a count) and `date` only. No export, reply or remind control | Tester: `test_priv2_...` (key allow-list) | code read: proven |
| PRIV-3 words never leave the row | **met** | Bell subjects carry names and counts only (393, 834, 855, 888). Type "Alert" never emails (Frappe `notification_settings.py` 83-85). `log_error` 431 has the employee id only. The job traceback has no locals (`get_traceback` default). The job logger line has counts only (815). Error and refusal messages hold lengths and names, never the words. `track_changes` = 0. `set_value` writes no Version row | Tester: sentinel test across Notification Log, Email Queue, Error Log, Version, Comment, security.log | proven (code). Residual: an unexpected 500 (R-3) |
| PRIV-4 bells to entitled people | **met, with one note** | Manager bells use the live `reports_to`, Active, with a login (`usable_manager` 149, nudge SQL 844-848). No `get_effective_manager` and no `get_hr_manager_employee`. The HR notice is scoped by company and branch (`_tell_hr_no_manager` 862-893). **Note:** a leaver HR with a Company permission still gets the count-only bell. Same cause as B-1 | Tester: AC-68 | code read: proven |
| PRIV-5 phone draft | **met** (code). The wording is checked in the browser only | The key carries the Employee id (`CI_DRAFT + emp`). A draft older than 7 days is deleted. `ciSweepDrafts` runs when Home loads (`portal.js` 28874) and deletes any key that is not this person's | Tester: browser only | code read: proven. The "kept on this phone" text: not checked by me |
| PRIV-6 retention | **partial, gap accepted** | Every row is keyed by `employee`. The reply is on the same row. No copies, no soft-delete flag. **No purge is built.** Surbhi accepted the gap in writing on 13 Dec 2026 (`01c`, decision 5). A later slice will cover all performance data | Tester: AC-87; AC-88 manual | proven (code); acceptance on record |

## 5. Findings

### B-1 · Blocker · P1 (blocks the release): a leaver HR person reads notes

- **Actor:** an HR Manager or HR User who has left. Their Employee status is Left, their User is still enabled (ERPNext does not disable it), and they still have a Company User Permission (ERPNext adds one by itself).
- **Path:** `POST /api/method/alvoraa_portal.goal_checkins.get_history` with any `employee` in that company. `goal_checkins.py` 438 sees "no Active Employee" and sends the caller to `_hr_gate` (188-200). `_hr_gate` checks only the role and `permitted_companies`. `who_may_read` 183 then returns `"hr"`, because `employee_in_scope` reads the User Permission.
- **Data:** every check-in note and manager reply of every person in that company. These may include a health reason. One audit row per person per day is written.
- **Same cause, smaller data:** `hr_checkins` (names list) and `get_checkin_home` (count) also use `_hr_gate`. So the leaver gets names too. A count-only bell reaches them through `_tell_hr_no_manager`.
- **Why it is a Blocker:** it breaks `01c` §4 ("anyone whose Employee is not Active: anything") and SEC-2. It also breaks Surbhi's S-3 decision: "What HR can see does not widen." This is lesson 3, again.
- **Smallest fix (rung: a few lines in code that exists):** in `_hr_gate`, refuse when the caller has any Employee record and none of them is Active. Then "no Employee record" means what S-3 says. Add the leaver-HR actor to the N-1 test for `get_history`, `hr_checkins` and `get_checkin_home`, and break-test it. **Owner:** `hrms-fullstack-engineer`.

### M-1 · Major · P2 (fix, or accept in writing): a System Manager with an HR role sees every company

- **Actor:** a user with System Manager plus HR Manager or HR User. Company User Permissions narrow this user to Company B, or they have none at all.
- **Path:** `get_history` for a Company A person. `who_may_read` 183 sees the HR role, then calls `employee_in_scope`. That uses `permitted_employee_filters`, which returns "everyone" for any System Manager (`access.py` 238-250, 318-319).
- **Data:** the notes and replies of every person in every company. Each read is logged with the subject's company, so HR of A can see it happened.
- **Why I do not call it a Blocker:** it is the documented product-wide rule ("System Manager treated as CXO: every company"). Every read is logged. It was already true before round 2 for such users who have an Active Employee. **But** decision 4 says the CXO reads no notes. In practice tenant admins often hold every role, so "a System Manager without an HR role" may describe almost nobody. How many users on live tenants hold both: **not checked** (that needs a read-only count on production, with Surbhi's approval).
- **Decision needed (Surbhi):**
  - **(a) Recommended.** For check-ins only, apply Company User Permissions to System Manager + HR users. Treat a System Manager with no Company permission as having no company. This is a small change in `who_may_read` and `_hr_gate`, and it fails closed.
  - **(b)** Accept "System Manager + HR = every company, logged" in writing, and say it in `questionnaire-answers.md`.
  - The risk if it waits: none until release, because nothing is live.

### Minor · P4

- `checkin_settings` 744 has no feature gate and no branch scope. A store HR person sees a company-wide head-count. Counts only.
- The Goal Check-In JSON keeps a System Manager DocPerm row with full rights, but the hook refuses everyone. The JSON does not say what is true (`01c` SEC-1, third bullet). It is harmless, but misleading.
- `get_history` returns `client_key` to HR and to managers. It is a random send id and carries no personal data. It is not needed.

### Checked, and nothing found

- **Raw SQL:** every statement in `goal_checkins.py` passes values as parameters. The pieces joined into strings (`_pct`, `_manager_gap`, `_scope_sql`, `select`, `tail`) are constants inside the module. No request value is joined into SQL. Proven by reading every statement.
- **`ignore_permissions`:** 3 in the new file (390, 428, 790), each named in the ceiling test (`test_portal_security_010.py`). `goals_api.py` went down from 13 to 11. Proven.
- **Former manager:** `who_may_read` reads the live `reports_to`. The waiting list, inbox count and nudge all join on `e.reports_to = me` and require Active. They keep only old bells that carry names. Proven by code read. Covered by the tester's matrix.
- **Leaver manager and leaver employee:** refused, because `_gate` needs an Active Employee and the manager and self branches need both people Active. Proven by code read. The tester's matrix covers actors 12 and 13.
- **Colleague:** has no endpoint that takes another person's id without `who_may_read`. `checkin_sent` and `mark_replies_read` are scoped to the caller's own records. Proven by code read.
- **Guest:** refused on all 11 endpoints. Proven by code read. Tester's AC-75.

## 6. Compliance verification

| Obligation | Status | Source and date |
|---|---|---|
| Counsel: performance records kept for employment + 6 months, then erased; no indefinite soft delete | Rows are erasable by employee and there is no soft delete. **The purge is not built.** Gap accepted by Surbhi, 13 Dec 2026 | memory `legal-retention-rules-2026-09` (counsel, 18 Sep 2026), read 14 Dec. I read the note, not counsel's letter |
| DPDP: reasonable security safeguards | Met, except B-1 and M-1 | baseline §2; phase dates re-checked 23 Nov 2026 |
| CERT-In 6-hour reporting | Not engaged by this slice. The baseline entry is **stale** (24 Aug 2026, more than 90 days old). It matters only for the separate ALV-663 production question | baseline §3 |

## 7. Residual risk

| Risk | Kind | Who must accept | Status |
|---|---|---|---|
| B-1 leaver HR reads notes | **dangerous debt, fix before release** | fix: engineer; any acceptance: Surbhi | open |
| M-1 System Manager + HR reads every company, logged | intentional trade-off **only if** Surbhi picks (b) | Surbhi | open |
| No purge of performance records | temporary debt (the retention slice removes it) | Surbhi | **accepted 13 Dec 2026** |
| An unexpected 500 can put a note into Error Log through local variables (product-wide) | acceptable simplification | Surbhi | open (from `01c`, still unnamed) |
| A session left open on a shared phone; developer tools within 7 days | intentional trade-off | Surbhi | open |
| A reply cannot be corrected in the product | intentional trade-off, pending counsel Q5 | Surbhi | open |
| A leaver HR Manager with a Company permission can still change the rhythm (`held_day._may_change_settings`; product-wide pattern) | temporary debt, removed by the B-1 style fix if applied to `_may_change_settings` | Surbhi | open, low impact |

## 8. What I could not check

- Live tenants: how many leaver HR users still have an enabled login, and how many users hold System Manager + HR. This needs a read-only count on production with Surbhi's approval.
- I did not re-run the slice's own test suites. Every "Tester:" row above rests on `04-test-report.md` sections 4 and 10.
- I did not check the phone-draft wording or the browser behaviour myself.

## Subtract pass

Removed on my last read: a finding about the per-day audit dedupe (it is the agreed design); a finding about GET reads of the form and the waiting list carrying no audit (only HR reads are audited, by design); and a separate finding for the leaver-HR bell (folded into B-1).


---

# Re-verification, round 1 of 2 (14 Dec 2026)

**Verdict: no Blocker. B-1 is closed. M-1 is closed. Both proven by running it.** Two new Minor findings (N-1, N-2). Neither touches note text. Recommend only; Surbhi decides.

**Same-author note.** I wrote `01c` and the first review. Here I check fixes for my own findings. I did not write the code.

## What I read and ran

- **Code:** worktree `.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, head `115fbb085`, merge base = `origin/dev` `bcc069d56` (fetched today). In `goal_checkins.py` I read `_gate`, `_is_cxo`, `hr_companies`, `_in_hr_scope`, `who_may_read`, `_leavers`, `_hr_gate`, all 11 whitelisted functions, `_no_manager_sql`, `no_manager_count`, `no_manager_people`, `_hr_list`, `_tell_hr_no_manager`. In `access.py`: `permitted_companies`, `permitted_branches`, `permitted_employee_filters(_many)`, `employee_in_scope` (unchanged, as Surbhi asked). Tests `test_b1_...`, `test_m1_...` read, not re-run.
- **Installed source (gci-bench):** Frappe `012667b` (16.35.0). `frappe.get_all` forces `ignore_permissions=True` (`frappe/__init__.py` ~1402), so `_leavers` sees a leaver's Employee row even when the caller cannot read Employee. ERPNext `employee.py` 205-210 adds the Company User Permission by itself. ERPNext Company has `track_changes: 1`.
- **Ran:** one probe on `gci-bench`, site `test_site`, code mounted from this worktree. Made-up users (`zz-r-*@example.com`), companies `A095 Company` (A) and `A095 Other` (B), one note in each (`SENTINEL-A`, `SENTINEL-B`). `feature_on` patched True; `frappe.db.commit` and `frappe.enqueue` patched to do nothing; everything rolled back. Functions were called directly, not over HTTP (the HTTP layer is the tester's matrix).
- **Stack:** `gci-bench`, `gci-db`, `gci-redis` were **already running** when I arrived, with another session's `bench migrate` on `test_site`. I waited for it to finish and did not stop the stack, because someone else started it. I did not touch `a176-*` or `alv659-*`. The probe file `/tmp/probe176r.py` is left inside `gci-bench` (delete not allowed there). It holds no secret and no real data.

## The probe results

| Caller (made up) | get_history A / B | hr_checkins | No-manager list A | Home HR count | Rhythm card | Save rhythm A | Bell | Log rows |
|---|---|---|---|---|---|---|---|---|
| HR Manager, Employee **Left**, Company A permission **added by ERPNext** | refused / refused | refused | refused | refused | **A, can edit** | **SAVED** | none | 0 |
| HR Manager, **no Employee**, Company A permission (S-3) | **allowed**, note A / refused | A | allowed, keys `employee`, `employee_name` only | 11 | A | saved | 11 | 1 |
| System Manager + HR User, Company **B** only | refused / **allowed**, note B | B | refused ("outside your companies") | 4 | B | refused | none | 1 |
| System Manager + HR Manager, **no** Company permission | refused / refused | refused | refused | refused | empty | refused | none | 0 |
| System Manager + HR Manager, Company A **+ Branch X** | refused / refused | A | 0 rows | **0** | A | saved | **11** | 0 |
| HR Manager, Active Employee in A (ordinary HR) | allowed, note A / refused | A | 11 | 11 | A | saved | 11 | 1 |
| Plain Employee in A | refused / refused | refused | refused | `hr: false` | empty | refused | none | 0 |
| Administrator | refused / refused | refused | refused | refused | empty | refused | none | 0 |

`get_checkin_form` and `get_waiting` refused every caller without an Active Employee.

## Every whitelisted function and its gate (11, counted)

| Function | Gate | Can an SM or a leaver get around `hr_companies` / `_in_hr_scope` here? |
|---|---|---|
| `get_checkin_form`, `send_checkin`, `checkin_sent`, `mark_replies_read` | `_gate` (Active Employee), own records only | No. Own data only. Proven (code + probe for the form) |
| `get_waiting` | `_gate`; `e.reports_to = me`, both Active | No. Manager path, no HR scope used. Proven |
| `send_reply` | `_gate` + `who_may_read == "manager"` | No |
| `get_history` | `_gate` or `_hr_gate`, then `who_may_read` → `_in_hr_scope` | No. Proven by running |
| `get_checkin_home` | `_hr_gate` (no Active Employee) or `_gate`; HR count over `hr_companies()` | No. Proven |
| `hr_checkins` | `_hr_gate`; a named company must be in its list | No. Proven |
| `checkin_settings` | signed in, goals on, rows = `hr_companies()` | SM held to their permissions: proven. **A leaver HR is not checked: N-1** |
| `save_checkin_settings` | goals on, company in `hr_companies()`, then Frappe's Company save and `guard_company_settings` | SM held: proven. **A leaver HR Manager can save: N-1** |

No other module calls `hr_companies`, `_in_hr_scope`, `who_may_read` or `no_manager_people` (grep over `alvoraa_portal`, `hrms`, `alvoraa_goals`, tests excluded). The inbox part uses only `waiting_count(own employee)`.

## The new `no_manager_people` list

- **What it returns:** `name`, `employee_name`, `branch` of Active people in one company (and branch scope) with no usable manager. Proven by running (keys printed).
- **What leaves the server:** only `employee` and `employee_name`, through `hr_checkins(company, "no_manager")`. `branch` is used only inside the bell job to count. Proven (probe keys; `_hr_list` code).
- **To whom:** HR who pass `_hr_gate` and name a company in their list. Ordinary HR: their companies and branches. SM + HR: their Company permissions and Branch permissions. Proven by running.
- **New data shown:** it now lists people **without goals** too (Surbhi's m2 decision). Names only, to HR already entitled to those names. No note, no goal. Not a widening beyond her decision.

## The rhythm card

- **SM limited to their Company permissions:** proven (B only; nothing with none; Administrator nothing).
- **Plain employee:** empty, save refused. Proven.
- **Still open:** N-1 (leaver) and the old P4 (the head-count ignores branch scope).

## Every SEC and PRIV item, re-checked

| Item | Before | Now | Mechanism | Label |
|---|---|---|---|---|
| SEC-1 Desk and REST closed | met | **met** | unchanged (`permissions.py` hook) | code read; not re-run |
| SEC-2 one read rule | partial | **met** | `_hr_gate` refuses `_leavers` (goal_checkins.py 246-282); `who_may_read` uses `_in_hr_scope` (208-216), which holds SM/Administrator to their own Company and Branch permissions | **proven by running** |
| SEC-3 write path | met | **met** | unchanged; `send_checkin` uses `_gate` | code read |
| SEC-4 reply | met | **met** | unchanged | code read |
| SEC-5 text, not HTML | met | **met** | no render change in the fix commits I read | not re-checked in a browser |
| SEC-6 signed in, refusals logged, rhythm guarded | met | **met, with N-1** | refusals through `access.refuse`; rhythm card narrowed to `hr_companies` | proven by running; N-1 below |
| PRIV-1 HR reads logged, fail closed | met | **met** | one log row per allowed HR read; 0 rows for every refused caller | **proven by running** |
| PRIV-2 HR list minimum | met | **met** | no-manager list keys `employee`, `employee_name` | **proven by running** |
| PRIV-3 words never leave the row | met | **met** | bell subject is a count only (probe output) | proven by running (bell); rest unchanged |
| PRIV-4 bells to entitled people | met, one note | **met, with N-2** | leaver gets no bell (proven); SM held to Company permissions (proven) | proven by running |
| PRIV-5 phone draft | met | **met** | unchanged | code read |
| PRIV-6 retention | partial, accepted | **partial, accepted** | no purge; Surbhi accepted 13 Dec 2026 | unchanged |

## Findings

### B-1 · closed

A leaver HR Manager with ERPNext's own Company permission is refused on `get_history`, `hr_checkins`, `get_checkin_home`, gets no bell and leaves no log row. HR with no Employee record still works (S-3). Proven by running.

### M-1 · closed (option a)

SM + HR limited to B reads B only. SM + HR with no Company permission and Administrator read nothing and get no bell. Ordinary HR unchanged. Proven by running.

### N-1 · Minor · P2 (fix, or accept in writing): a departed HR Manager can still change the company's check-in rhythm

- **Actor:** an HR Manager whose Employee is Left, whose login is still on, with the Company permission ERPNext added.
- **Path:** `checkin_settings` (shows A, `can_edit` true, and the head-count of people with open goals), then `POST save_checkin_settings(A, "Weekly")`. `hr_companies` → `access.permitted_companies` checks the role and the permission, not the status. `_may_change_settings` (held_day.py 250-258) does the same.
- **Effect:** the whole company's due dates and bells change. No personal data. Company keeps a Version row, so who did it is on record.
- **Why Minor:** it is a setting, not a person's data, it can be changed back, and it is recorded. It was already in my first review's residual risks as low impact. It is now on a check-in endpoint, so I name it.
- **Smallest fix:** refuse `_leavers([user])` in `checkin_settings` and `save_checkin_settings` (one line each), plus one test line. The Desk door (`guard_company_settings`) uses `_may_change_settings`, which is product-wide; fixing that is a separate slice. **Owner:** `hrms-fullstack-engineer`, if Surbhi wants it.

### N-2 · Minor · P3: the no-manager bell ignores Branch permissions for a System Manager

- **Actor:** System Manager + HR Manager with Company A **and** Branch X permissions.
- **Path:** `_tell_hr_no_manager` (goal_checkins.py 1324-1327) replaces their scope with `{"company": [...]}` and drops the branch.
- **What they see:** bell "11 people have no manager on record", while their Home row and HR card say 0. A count of people outside their branch. No names.
- **Why it matters:** it breaks Surbhi's m2 rule ("the bell, Home and the HR page show the same number") for this one actor shape. Proven by running.
- **Smallest fix:** add `access.permitted_branches(u)` to that scope when it is not None. One line, plus a test line.

### Earlier P4 minors

| Minor | Now |
|---|---|
| `checkin_settings` had no feature gate | **closed** (returns `[]` when goals is off; save refuses) |
| `checkin_settings` head-count ignores branch scope | **still open** (`count_people(co, nowdate(), False)` has no branches). Counts only |
| Goal Check-In JSON keeps a full System Manager DocPerm row | **still open** (JSON unchanged). The hook still refuses; harmless but misleading |
| `get_history` returns `client_key` "not needed" | **withdrawn. My earlier claim was wrong:** `portal.js` 28933 groups the notes of one send by `client_key`. It is a random id, no personal data |

## Worries (not findings)

- **A leaver whose Employee link is cleared.** If HR blanks `user_id` on the leaver's Employee but leaves the login and the HR role, the account looks like "HR with no Employee record" (S-3) and passes. Whether the Company permission survives that change: **not checked**. It turns on the offboarding routine, not this code.

## Residual risk, for Surbhi to accept or send back

| Risk | Kind | Owner | Status |
|---|---|---|---|
| N-1 leaver HR Manager changes the rhythm | temporary debt (two lines remove it) | Surbhi | open, 14 Dec 2026 |
| N-2 SM bell count ignores branch | acceptable simplification or one-line fix | Surbhi | open, 14 Dec 2026 |
| No purge of performance records | temporary debt | Surbhi | accepted 13 Dec 2026 |
| A 500 error can put a note into Error Log through local variables (product-wide) | acceptable simplification | Surbhi | open, still unnamed |
| Session open on a shared phone; draft for 7 days | intentional trade-off | Surbhi | open |
| A reply cannot be corrected | intentional trade-off, pending counsel Q5 | Surbhi | open |
| A leaver whose Employee link is cleared looks like S-3 HR | worry, offboarding | Surbhi | open |

## Not checked

- The slice's own test suites (not re-run; I rely on `03` and the tester).
- The over-HTTP path for the new cases (I called the functions directly).
- Live tenants: how many users hold System Manager + HR, how many leaver HR logins are still on. Needs a read-only count on production with Surbhi's approval.

## Subtract pass

Removed on my last read: a row per endpoint for the four own-data functions (folded into one), and a note about `_leavers` treating "Inactive" and "Suspended" as leavers (that fails closed, which is right).


---

# Re-verification, round 2 of 2 (14 Dec 2026)

**Verdict: no Blocker, no Major. N-1 is closed. N-2 is closed. Both proven by running.** The new bell rule works as Surbhi decided, and the bell carries no note text and no names (proven by running). Every SEC and PRIV item is met, except PRIV-6, which stays partial with the gap Surbhi accepted on 13 Dec. Recommend only; Surbhi decides.

**Same-author note.** I wrote `01c` and both earlier rounds. Here I check fixes for my own findings. I did not write the code.

## What I read and ran

- **Code:** worktree `.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, head `684ba3208`. `origin/dev` `b22ddc30a` is an ancestor of the head (checked today). The source folders have no uncommitted changes. I read the whole source diff of `684ba3208` in `goal_checkins.py`: `_refuse_leaver`, `_hr_gate`, `checkin_settings`, `save_checkin_settings`, `_tell_hr_no_manager`. I also read `_no_manager_sql`, `_scope_sql`, `no_manager_count`, `no_manager_people`, and the `reply_owed` / `replied_on` fields in `goal_check_in.json`. I did not read the two test files' diff.
- **Ran:** the round 1 probe, with additions, on `gci-bench`, site `test_site`. `gci-bench` mounts this worktree's `alvoraa_portal`, `alvoraa_goals` and `hrms` (checked with `docker inspect`). The stack was stopped when I arrived. I started it and stopped it again when I was done. I did not touch `a176-*` or `alv659-*`. All users were made up (`zz-r-*@example.com`), and so were the Branches `ZZ Probe Branch X` and `ZZ Probe Branch Y`. Companies were `A095 Company` (A) and `A095 Other` (B). `feature_on` was patched to True, and `frappe.db.commit` and `enqueue` were patched to do nothing. Everything was rolled back. Afterwards I counted 0 probe users, 0 probe Employees and 0 probe Branches on `test_site`. Functions were called directly, not over HTTP.
- **Left behind:** the refusal lines the probe wrote to `logs/security.log` on `gci-bench`. They name made-up users only. Also the probe files `/tmp/probe176*.py` inside `gci-bench`, because I was not allowed to delete them there. They hold no secret and no real data.

## N-1: a leaver HR Manager and the rhythm card. Closed

The actor is an HR Manager whose Employee is Left, with the Company A permission that ERPNext added by itself.

| Call | Round 1 | Round 2 | Label |
|---|---|---|---|
| `checkin_settings` | A, can edit | **refused**: "Only an active employee can do this" | proven by running |
| `save_checkin_settings(A, "Weekly")` | SAVED | **refused**; Company A's rhythm stayed `Monthly` | proven by running |
| `security.log` line | n/a | one line for each, rule `SEC-6`, endpoint named | proven by running (read in the file) |
| Every other check-in endpoint | refused | still refused, 0 audit rows | proven by running |

- **Mechanism:** `_refuse_leaver` (goal_checkins.py 258-264) is called in `checkin_settings` (1141) and `save_checkin_settings` (1167). `_hr_gate` now uses the same helper, so there is one leaver rule, not two copies.
- **No side effect for HR with no Employee record (S-3):** HR with no Employee record and a Company A permission still opens and saves the card. Proven by running.
- **A person with two Employee records, one of them Active**, is not treated as a leaver. `_leavers` subtracts users who have an Active record. Inferred from the code; not run.
- **Still open, outside this slice:** the Desk door. `guard_company_settings` uses `held_day._may_change_settings`, which does not check status. Whether a leaver HR Manager can change the rhythm field on the Company form in Desk: **not checked**. Surbhi's decision covers "the rhythm card", and the card is now closed. This is the product-wide pattern I named in round 1.

## N-2: the no-manager bell and a System Manager's Branch permissions. Closed

- **Mechanism:** `_tell_hr_no_manager` (1340-1346) adds `access.permitted_branches(u)` to a System Manager's scope when they have both companies and branches.
- **Proven by running.** A System Manager + HR Manager with Company A and Branch X permissions:
  - got the bell "1 person has no manager on record" when the waiting note was in Branch X;
  - got **no** bell when the only waiting note was in Branch Y;
  - sees 1 on Home, which is the same as `no_manager_count(A, [X])` = 1.

  So the bell, Home and the HR page now show one number for this actor, as Surbhi's m2 rule says. In round 1 the bell said 11 and Home said 0.

## The new bell rule (n1): the bell goes out only when a note is waiting

| Phase (Company A) | What I set up | Who got a bell (subject) | Label |
|---|---|---|---|
| 1 | no note waiting for anyone in A | **nobody** (0 sent) | proven by running |
| 2 | a note waiting only for a no-manager person in Branch X | ordinary HR, all of A: "42 people…"; HR with no Employee, A: "42 people…"; SM + HR, A + Branch X: "1 person…". **Not** HR limited to Branch Y, the leaver, SM + HR with B only or no permission, the plain employee, or Administrator | proven by running |
| 3 | a note waiting only for a no-manager person in Branch Y | ordinary HR, all of A: 42; HR with no Employee: 42; HR limited to Branch Y: "2 people…" (Home says 2). **Not** SM + HR with Branch X | proven by running |

- **Each HR user's bell depends only on people inside their own scope.** The "waiting" set is worked out for the whole company (1319-1326). But the bell goes out only if a waiting person is in that user's own list (1367-1368). So a bell can never tell a store HR person that someone in another branch has a note waiting. Proven by phases 2 and 3.
- **The count still covers everyone with no manager** in the user's scope, not only the people with a note waiting. That is what Surbhi decided. It matches Home in all three actors I compared (42, 1 and 2).
- **No note text and no names leave the server:** across all bells written in phases 2 and 3, I searched the subject, `email_content` and `document_name` for the note sentinels (`SENTINEL-A/B/X/Y`) and for all four subjects' names. Nothing was found. The subject and the body are the count sentence only. Proven by running. The bell type is still "Alert", which never emails (Frappe source, read in round 0).
- **The SQL added is safe.** The new `exists (...)` clause is a fixed string inside the module. The company still goes in as a parameter (`%(co)s`). No request value is joined into SQL. Proven by reading the code.
- **Leavers and Administrator** still get no bell in any phase. Proven by running.

## Every SEC and PRIV item, round 2

| Item | Round 1 | Round 2 | Mechanism | Label |
|---|---|---|---|---|
| SEC-1 Desk and REST closed | met | **met** | unchanged (`permissions.py` hook) | code read in round 0; not re-run |
| SEC-2 one read rule | met | **met** | `_hr_gate` → `_refuse_leaver`; `who_may_read` → `_in_hr_scope` | **proven by running** (9 actors) |
| SEC-3 write path | met | **met** | unchanged | code read; form/waiting gate proven by running |
| SEC-4 reply | met | **met** | unchanged | code read in round 0 |
| SEC-5 text, not HTML | met | **met** | no `portal.js` change in `684ba3208` (diff stat: 3 files, Python only) | proven (diff); browser not re-checked |
| SEC-6 signed in, refusals logged, rhythm guarded | met, with N-1 | **met** | `_refuse_leaver` on both rhythm endpoints; refusals written to `security.log` | **proven by running** (log lines read) |
| PRIV-1 HR reads logged, fail closed | met | **met** | one audit row per allowed HR read; 0 for every refused caller | **proven by running** |
| PRIV-2 HR list minimum | met | **met** | no-manager list keys are `employee`, `employee_name` | **proven by running** |
| PRIV-3 words never leave the row | met | **met** | bell = count sentence only; no sentinel or name in any bell field | **proven by running** |
| PRIV-4 bells to entitled people | met, with N-2 | **met** | bell scoped by company and branch for SM too; only inside-scope waiting notes start a bell; leavers get none | **proven by running** |
| PRIV-5 phone draft | met | **met** | unchanged | code read in round 0 |
| PRIV-6 retention | partial, accepted | **partial, accepted** | no purge; Surbhi accepted 13 Dec 2026 | unchanged |

## Earlier P4 minors

| Minor | Now |
|---|---|
| `checkin_settings` head-count ignores branch scope | **still open** (`count_people(co, nowdate(), False)` at 1152). A count only, no names. |
| Goal Check-In JSON keeps a full System Manager DocPerm row | **still open**. The hook still refuses everyone. Harmless, but misleading. |

## Residual risk, for Surbhi to accept or send back

| Risk | Kind | Owner | Status |
|---|---|---|---|
| N-1 leaver changes the rhythm on the card | closed by `684ba3208` | n/a | **closed 14 Dec 2026** |
| N-2 SM bell count ignores branch | closed by `684ba3208` | n/a | **closed 14 Dec 2026** |
| A leaver HR Manager may still change the rhythm on the Desk Company form (`_may_change_settings`; product-wide; not checked) | temporary debt; a product-wide slice removes it | Surbhi | open |
| No purge of performance records | temporary debt (the retention slice removes it) | Surbhi | accepted 13 Dec 2026 |
| A 500 error can put a note into Error Log through local variables (product-wide) | acceptable simplification | Surbhi | open, still not accepted by name |
| Session left open on a shared phone; draft kept for 7 days | intentional trade-off | Surbhi | open |
| A reply cannot be corrected | intentional trade-off, waiting on counsel Q5 | Surbhi | open |
| A leaver whose Employee link is cleared looks like S-3 HR (no Employee record) | worry, offboarding | Surbhi | open |
| The two P4 minors above | security debt | engineer, if Surbhi wants | open |

## Not checked

- The slice's own test suites. I did not re-run them, and I did not read the test diff.
- The HTTP path for these cases. I called the functions directly.
- The Desk Company form for a leaver HR Manager (see residual risk).
- Live tenants: how many leaver HR logins are still on, and how many users hold System Manager + HR. That needs a read-only count on production with Surbhi's approval.

## Subtract pass

Removed on my last read: a per-actor table of all nine actors (the round 1 table still holds, and the changes are in the N-1, N-2 and bell tables), and a note about the extra company-wide "waiting" query (it runs once per company per job, not once per user; neutral for performance).
