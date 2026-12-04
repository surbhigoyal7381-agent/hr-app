---
slice: 096-manager-bulk-attendance-fixes
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-04
read: worktree .claude/worktrees/096-manager-bulk-attendance-fixes, branch slice/096-manager-bulk-attendance-fixes, tip 4709b53c; diff against origin/dev (fetched 4 Dec 2026)
risk tier: 1
verdict: SHIP WITH FIXES (first review) -> SHIP, with two residual risks for Surbhi to accept in writing (re-review, 4 Dec 2026, at c390216c)
---

> **Final verdict (re-review, section 10): SHIP.** F2, F3 and F5 are closed, and F1 is closed for D-2. Two residual risks need Surbhi's written acceptance. They do not block. **F4** (the employee can see the batch size) is not fixed. **F1-rest**: the range caps still guard only the portal door, but a request posted straight to the document now keeps the Confirm.

# 096 · Security and privacy review

**Builder-reviewer overlap (lesson 6).** I wrote `01c`, so I am marking my own requirements. One finding below (F1) is a gap in my own `01c`: I put the range caps in the portal door, not on the document. A second pair of eyes on SEC-2, SEC-4 and SEC-8 is still wanted. The technofunctional reviewer was asked for this in `01c` §0.

**What I did.** I read the code diff (9 code files). I also read stock Frappe HR `attendance_request.py` in this worktree (`hrms/`, last commit 63322aa5), `access.py`, `manager_scope.py`, `hooks.py`, `01c`, `03` and `04` (rounds 1 and 2). **Nothing was run by me.** I did not start the alv096 containers, use the shared bench, or touch dev or production. Where this file says "tested", that is the tester's run in `04`, not mine.

## 0 · Stop-the-line check

**No P0 found.**

| P0 class | Result | Label |
|---|---|---|
| Cross-tenant | Every 096 path is keyed on the caller's own Employee and `reports_to`, on one site. There is no cross-site path | proven in code |
| Permission bypass | `send_bulk` checks every row against `_team()` (`held_team.py:396`, `:418-421`). `bulk_days` takes no employee argument. `ask_hr` refuses unless `doc.employee == me` (`punch_fix.py:1342`). No `ignore_permissions` added (grep of the diff) | proven in code; scope tests in `04` |
| Statutory ID or free text in a log | Refusal log lines hold the rule, the endpoint, the user and an employee id, JSON-escaped (`access.py:71-93`). The `ask_hr` log line holds ids only (`punch_fix.py:1370`). The send's Error Log holds counts, the manager's id and the fault type (`held_team.py:448-451`) | proven in code; `logs/*.log` **not scanned** by anyone (04 gap) |

## 1 · Requirements, one by one

| Req | State | Mechanism in the diff | Proof |
|---|---|---|---|
| SEC-1 scope, every row | **met** | `_team()` = Active caller + switch + `_reports_to(deep=False)` (`held_team.py:42-48`). Per-row `employee not in team` → fixed `NOT_YOURS` with no name, plus `access.log_refusal("SEC-1", ...)` (`:418-421`). The list uses the same `_team()` (`:330`), so lesson 2 holds: one reader for the list and the send. The company comes from the server (A2, unchanged) | B `test_only_direct_reports_are_filed_and_a_refusal_names_nobody`; Q `TestWhoIsAskingAndWhere` (deep, other boss, self, made-up id, leaver, manager who left, switch off), break-tested. **Gap:** a direct report in a second company is not tested |
| SEC-2 range checked on the server | **partial** | `_range_rules` (`attendance_correction.py:1709-1720`): last day not in the future, 7 days at most, run from `raise_for_report` (`:2649-2650`) | B `test_a_last_day_after_today...`, `test_seven_days_go_and_eight_do_not`. **Portal doors only. Not on the document (F1)** |
| SEC-3 fixed shape | **met on the portal doors** | Six reasons and no half day (`_range_rules`); `BULK_KEYS` five keys; 20 rows (`held_team.py:34`, `:394`); 500 characters; blank lines folded | B `test_extra_keys...`, `test_the_edges_of_the_rows_argument`; Q 500 characters. **Gap:** blank-line folding not tested (04) |
| SEC-4 no paid day | **partial** | One submitted-slip overlap query (`attendance_correction.py:1725-1730`). Ranges and M2 rows only (Q2 default) | B `test_a_day_on_a_final_salary_slip_refuses_the_run_but_not_a_single_day`. **Portal doors only (F1).** Single days are open by decision (R3) |
| SEC-5 approval never lowers a day | **met** | Stock `should_mark_attendance` skips Holiday and On Leave at approval (`hrms/.../attendance_request.py:223-242`, read). The override change is the same refusal test as stock (see §3) | Q `test_hr_approval_writes_only_what_it_should...`, break-tested. **Gap:** the DTC shape (weekly off from the shift's list) |
| SEC-6 POST, login, CSRF, rate limit, no cache | **met** | `@frappe.whitelist(methods=["POST"])` + `_limited(SELF_KEY, "user", limit=10, window=3600)` (`held_team.py:380-382`). The key is the hashed session user, written over whatever the client sends (`field_app_limits.py`, wrapper) | Q over real HTTP: guest, GET and no-CSRF refused; 11th send refused (break-tested); no public Cache-Control |
| SEC-7 replay files nothing new | **partial** | Day-row lock, then a plain overlap read (`held_team.py` `_file_bulk_row`); `_range_rules` overlap on `docstatus < 2`; stock `validate_request_overlap` | B sequential replay; D2 lost answer. **Two real threads at once: not tested** |
| SEC-8 D-2 is one narrow condition | **partial** | `manager_status` (`punch_fix.py:697-701`): not the employee, not HR (`_filed_by_hr`), no time, nothing set aside, no half day, one of six reasons. Set from the session; the client cannot set it | B `test_the_plain_status_fix_is_not_marked...`; Q HR User, HR Manager, System Manager and Forgot In/Out/Other keep the Confirm. Release gate replaced by Surbhi's 4 Dec decision. **The condition sits on the document, so it also covers the REST door (F1). Its substitute control has two holes (F2, F3)** |
| SEC-9 rebuild a year later | **met** | Stamp + "One of N" in `explanation`; HR review fields; 086's edit and delete refusals | Q `test_the_filing_manager_cannot_edit_or_delete...` (break-tested). The query lives in a ToDo, not on the request: a weaker trail, accepted by Surbhi as temporary debt (`03`) |
| PRIV-1 nothing extra collected | **met** | Five keys per row; no new field, DocType or patch | D/D2 payload and storage checks. **Not checked:** Back after logout |
| PRIV-2 free text goes nowhere new | **met in code** | See §0. The send's response carries state, request name or sentence. The query words go to HR ToDos only; the bell has no words | B `test_the_reason_goes_nowhere_new`; Q marker absent from Comment, Version, Error Log, Notification Log, Email Queue. **Gap:** `logs/*.log` and the 088 notice not scanned |
| PRIV-3 who sees the batch | **partial** | The portal removes "One of N" for the employee (`_without_batch_line`, `attendance_correction.py` in `my_requests` and `_my_requests_between`) | Q `test_the_employee_never_sees_how_many...` (break-tested). **The stored text still has it, and the employee can read it outside the portal (F4)** |
| PRIV-4 the employee sees it on every day | **met** | `day_sheet` reads requests that **cover** the day (`punch_fix.py:848-856`); `status_cards` | B `test_every_covered_day_shows_the_request...` |
| PRIV-5 on the monthly notice | **not built** | Waiting on counsel, by Surbhi's decision | — |

## 2 · Findings

| # | Rank / urgency | Finding | Label |
|---|---|---|---|
| **F1** | **Major · P2** (fix before release or accept in writing) | **The new range rules guard the portal door, not the document. D-2 guards the document.** *A manager (Employee role, with `manager_scope`'s User Permission on a report for `Attendance Request`, `manager_scope.py:52-57`) posts `frappe.client.insert` for an Attendance Request for that report, from 20 days ago to next Friday, reason "Marked Absent by Mistake". It passes:* stock `validate` (`validate_dates(..., False)` allows future days, `attendance_request.py:46`); the hooks (`hooks.py:248-257`; the own-day window skips other people's records); and no `_range_rules`, because that runs only inside `raise_for_report`. **Since 096 the same request is also saved with `alvoraa_needs_confirm = 0`** (`punch_fix.py:697-701`). Before 096 it would have needed the employee's Confirm wherever Confirm is on. HR still decides every request, so pay does not move unless HR approves. Dormant at DTC and Grace while Confirm is off (memory note of 22 Nov, **not re-checked on a site**). **This is my own gap:** `01c` SEC-2 put the checks "in `raise_for_report`". **Smallest fix:** call `_range_rules` from the `validate` hook for a new request filed by a non-HR person who is not the employee, with `to_date > from_date`. Alternative: give D-2 only to requests that came through `raise_for_report` (a flag). Write the REST test first and watch it file | **inferred** from reading (DocPerm, `manager_scope`, hooks, stock validate). **Not run.** Needs: one REST insert as a manager on a test stack |
| **F2** | **Major · P2** | **The filing manager can switch off the employee's "Tell your HR" link.** `_query_todos` (`punch_fix.py:1250-1262`) treats **any** ToDo whose description starts with the request name and whose `assigned_by` is set as "already asked". `status_cards` calls it with no user filter. *The filing manager knows the request name (the send returns it). They create one ToDo for themselves, with description "HR-ARQ-... x" and `assigned_by` set to themselves. The employee's card then shows "asked", and `ask_hr` refuses with "You have already sent HR a message about this request." HR receives nothing.* Under D-2 this link is the employee's only route instead of Confirm. **Fix, one line:** also require `assigned_by` = the employee's own login (and, for HR's flag, `allocated_to` = that HR user, as now) | **inferred.** That ToDo's role "All" may create and may set `assigned_by` was read in a Frappe **16.22** copy from another project on this Mac, **not the installed version**. Not run |
| **F3** | **Major · P2** | **A query to nobody is reported as sent.** `ask_hr` loops over `_hr_in_scope(...)` and returns `{"ok": True}` even when that list is empty (`punch_fix.py:1359-1371`). *An employee whose company has no enabled HR User or HR Manager with them in scope (for example, HR held only by System Manager accounts, which `_hr_in_scope` does not include, or a store-scoped HR person for a different branch) presses "Tell your HR". The page says it went. No ToDo and no bell exist. Because no ToDo exists, the link stays open and the next attempt also goes nowhere.* **Fix:** if the list is empty, refuse with a sentence ("Nobody in HR can receive this here. Please tell HR in person.") and log a refusal line. Add the test | **proven in code** (read the loop). No test covers an empty list |
| F4 | Minor · P3 | **The batch size reaches the employee outside the portal.** The portal removes "One of N" from `explanation`, but the stored text keeps it (on purpose, for HR). *An employee with a login reads their own request through `/api/resource/Attendance Request/<name>` (stock DocPerm gives the Employee role read; their own-record User Permission allows the row) and sees "One of 12 sent together."* No other person is named. PRIV-3 says never | **inferred.** Not run |
| F5 | Minor · P4 | A manager whose own Employee has left is refused with a `PermissionError` from `send_bulk` (`held_team.py:397-400`) that does not go through `log_refusal`, so a departing manager's attempts leave no security line | proven in code |

**Checked and not a finding:**

- **The override change** (`overrides/attendance_request.py:57-71`) runs on every Attendance Request. It returns early on exactly the condition under which stock would not refuse (`len(warnings) != days` or any "Overwrite", `:61`), the same test stock uses (`attendance_request.py:57-62`). It keeps stock for one day (`:63`) and throws the same `ValidationError` class, with words, for two or more days (`:71`). Punch fixes and "status unchanged" are untouched. **No request that stock refused is now let through, and none it allowed is now refused.** Proven by reading both; Q tests it on three doors (manager, HR Desk, employee), break-tested.
- **IDOR:** `bulk_days(from_date, to_date, start)` has no person argument; `start` passes through `cint` and is floored at 0. `send_bulk` checks every row's `employee` against `_team()`. `ask_hr(name)` checks `doc.employee`. Proven in code.
- **Rate-limit bypass:** the bucket key is written by the wrapper from the session user, so a client value is overwritten. Several sessions of one login share it. A manager can still file one at a time through the M1 door (`raise_for_report`). Whether that door has its own limit: **not checked**. Each request is still one per overlapping person-day.
- **The employee's query never reaches the manager** on the paths tested: Desk list, REST `get_list`, form load and timeline (B `test_manager_reads_none_of_it`, break-tested by Q). The words are not on the request. The ToDo has no `reference_type`, so there is no "Assigned" comment. The bell has no words. Proven in code and test, except F2.
- **087 "Not right" dispute fields at permlevel 0: 096 does not make that leak wider.** No added line writes `alvoraa_disputed_*` or `alvoraa_dispute_reason` (grep of the diff). `ask_hr` stores in ToDos (Surbhi's option B). `can_not_right` is still for punch fixes only (`punch_fix.py:904`). The leak stays as it was: **open, owner Surbhi, a later separate change** (03 §residual). Proven by grep and reading.

## 3 · Worries (no full scenario yet)

- **W1.** If an unexpected error in `ask_hr` reaches Frappe's own handler, the installed Frappe may store a traceback with local variables (the query text) in the Error Log. Not checked: I did not read the installed Frappe's error logger.
- **W2.** ToDo `description` is marked `in_global_search` (16.22 copy). If a tenant has ToDo in Global Search Settings, or has added a non-automatic role to ToDo's DocPerm, the query may reach more readers. Not checked on any site.
- **W3.** HR receiving 20 requests per send, 10 sends an hour, may stop reading them. A rubber-stamped approval is not a control (R1).

## 4 · Compliance verification

| Obligation | Checked | 096 |
|---|---|---|
| Counsel 21 Nov: a reason on every request (ALV-418) | Relayed, not re-read | Met by structure: a blank `explanation` is refused on every row |
| Counsel 21 Nov: Confirm unless a manager **adds a time**, which then needs to be shown on the register | Relayed | D-2 goes further, to status fixes. **Surbhi's decision, 4 Dec 2026: show the change plus a "Tell your HR" link. Counsel was not asked.** F2 and F3 weaken that substitute |
| Attendance records kept 5 years | Relayed 21 Nov | No purge added. Unchanged |
| DPDP Act 2023 + Rules 2025 | Baseline dated 24 Aug 2026 (stale). Re-checked 4 Dec 2026 **by web search results only** (Taxmann, Tribune, PIB note listed; gazette not opened): the Rules were notified in Nov 2025 and phased, with most Data Fiduciary duties reported as starting about 18 months later | No 096 requirement turns on the exact text. The baseline entry still needs a proper re-verify against the gazette |

## 5 · What must exist to see each control working

As in `01c` §8. In addition: for F1, a manager login with `manager_scope` rows and REST access; for F2, any login that may create a ToDo; for F3, a company with no HR User or HR Manager in scope for one employee.

## 6 · What I could not check

- I ran nothing. F1, F2 and F4 are readings, not demonstrations.
- The installed Frappe version's ToDo permissions and error logger (needs read-only access to the alv096 or bench source).
- Whether `raise_for_report` has its own rate limit.
- Live Confirm and notice switches at DTC and Grace today.
- `security.log` lines from a fresh process (AC-119): a test gap in `04`.

## 7 · Verdict

**SHIP WITH FIXES.** No P0. Nothing in 096 reaches another tenant, and no statutory identifier reaches a log. Three Major items should be fixed before release, or accepted in writing by Surbhi:

1. **F1:** put the range checks on the document, or limit D-2 to the portal door.
2. **F2:** match the query ToDo on the employee's own login.
3. **F3:** refuse, in words, a query that has no HR recipient.

Each fix is a few lines, plus one test written to fail first. F4 and F5 can follow the release.

## 8 · Residual risk (proposed; owner Surbhi; nothing is accepted until she names and dates it)

| # | Risk | Label |
|---|---|---|
| R1 | A manager and an employee agree on a false week; only HR's review stands in the way | intentional trade-off, needs her name and date |
| R2 | A no-login worker never sees a manager's approved status change (no Confirm, no notice line, PRIV-5 not built) | **her decision of 4 Dec 2026**, counsel not asked; dormant while Confirm and notices are off |
| R3 | Single-day manager requests can still reach a paid day | temporary debt; removed by Q2 |
| R4 | A copied reason may be true for some people and not others | intentional trade-off, Surbhi 4 Dec 2026 |
| R5 | The query's audit trail lives in ToDos, not on the request | temporary debt, Surbhi (03); a field at a higher permlevel removes it |
| R6 | 087 dispute words readable by the filing manager | **dangerous debt, still open**; not widened by 096; needs its own change |
| R7 | F1–F3 if released unfixed | needs her written acceptance, with a date |

## 9 · Subtract pass

Removed from my draft: a finding on the `ask_hr` existence oracle ("not about you" versus not found; it returns nothing about anyone, P4 at most), a finding on HTML in the ToDo text (Frappe cleans Text Editor fields; not shown to matter), and a request for a new log pipeline for refusals (R5 of `01c` already covers it). Nothing added beyond the three fixes.

---

## 10 · Re-review after the review fix round (4 Dec 2026)

**What I read.** The same worktree, branch tip `c390216c`. I read the diff `0d6f5ad3..c390216c`, which covers `b0dcf3e9` (code and tests) and `c390216c` (notes), plus the "Review fix round" section of `03`. **I ran nothing.** The alv096 containers are in use by a test run. The builder says each new test failed first and then passed. **I have not seen those runs myself.** For Frappe's own behaviour I read a **Frappe 16.22 copy** that belongs to another project on this Mac. It is not the installed version, so every point that rests on it is marked *inferred*.

### Stop-the-line

**None.** The fix round adds no new public call and no `ignore_permissions`. It writes no new log content (the only new log line is ids only).

### Each item, checked against the code rather than the notes

| Item | Change | My check | State |
|---|---|---|---|
| **F1** D-2 only through the portal door | `portal_filing()` (`attendance_correction.py:1708-1717`) wraps the `doc.insert()` in `raise_for_report` (`:2700`). `manager_status` now also needs `frappe.flags.get("alvoraa_portal_filing")` (`punch_fix.py:699`) | **Reset on exception: proven.** The flag goes back to False in `finally`. **It cannot spread to other requests: inferred.** `frappe.flags` is request-local, rebuilt by `frappe.init` for each request and each job (16.22 copy, `__init__.py:155`). A client cannot reach it: REST's `update_doc` also drops `flags`, and that is the document's flags, not `frappe.flags`. **Inside one request:** the flag is set only while that one insert runs. The only reader is `_own_the_confirm_fields`, which still also needs a non-HR filer, no time, nothing set aside, no half day and one of the six reasons. Nothing else sets or reads it (`git grep`: 3 lines in code, all listed here). Test: `test_a_request_a_manager_creates_directly_keeps_its_confirm` (Python insert as the manager, not over HTTP) | **closed for D-2.** The range caps remain door-only: see residual F1-rest |
| **F2** forged "asked" | `_query_todos` counts a ToDo only when its `owner` is the employee's own login (`punch_fix.py:1262-1275`) | **Proven in code.** **That a client cannot choose `owner` on insert is inferred:** `set_user_and_timestamp` overwrites `owner` with the session user for every new document outside install, patch and migrate (16.22 copy, `model/document.py:781-787`). **Not checked:** whether `owner` can be changed later with `set_value`. Only the employee's own ToDos count, so the employee can at most hide their own link. Test: `test_a_todo_the_filing_manager_makes_does_not_close_the_employees_link` | **closed** |
| **F3** a query to nobody | `ask_hr` reads the recipients first. With none, it throws the agreed sentence and writes nothing (`punch_fix.py:1369-1374`) | **Proven in code.** The sentence matches the coordinator's text word for word. The throw comes before any ToDo, bell or log line. Test: `test_with_nobody_in_hr...` | **closed** |
| **F5** a manager who has left | `access.log_refusal("SEC-1", "held_team.send_bulk")` before the throw (`held_team.py:398`) | **Proven in code.** The line holds the rule, the endpoint and the session user; no names. It also fires when the switch is off. Test: `test_a_manager_who_is_not_active_is_refused_and_the_refusal_is_logged` | **closed** |
| **SEC-7** lock before any read | `frappe.db.get_value("Employee", employee, "name", for_update=True)` is now the first query in `_file_bulk_row` (`held_team.py:467`). Before it there is only date parsing and a length check, after the per-row `commit` and `savepoint` | **Proven by reading the order.** The first read now waits for the other send's commit, so the duplicate check sees a fresh snapshot. This fixes the REPEATABLE READ trap of slice 021. **Limit (builder's note, which I agree with):** the M1 form and 086's held send do not take this lock, so a race between M1 and M2 for the same person is not prevented. Two requests would reach HR, who sees both. Test: `TestTwoSendsAtOnce` (two real connections) | **met for `send_bulk`** |
| **F4** "One of N" readable over REST | Not changed, by instruction | See residual below | **open, for Surbhi** |

**Other changes in the round.** `my_requests` drops a redundant `_dict` wrapper; the `owner` field is still removed before the response (`attendance_correction.py:1217-1218`, read). The rest of the round is screen work in `portal.js`. The lost-answer re-read now covers every page, which helps reliability; privacy is unchanged. **I did not read the JavaScript diff line by line.**

### SEC and PRIV table, updated

| Req | First review | Now | Why |
|---|---|---|---|
| SEC-1 | met | **met** | F5 adds the missing log line |
| SEC-2 | partial | **met on the portal doors; residual F1-rest** | The caps are still door-only. The direct-insert path no longer gets D-2 |
| SEC-3 | met (doors) | **met (doors)** | Unchanged. Blank-line folding still untested |
| SEC-4 | partial | **met on the portal doors; residual F1-rest and R3** | As SEC-2. Single days are open by decision |
| SEC-5 | met | **met** | Unchanged |
| SEC-6 | met | **met** | Unchanged |
| SEC-7 | partial | **met for `send_bulk`** | Lock before any read; a two-connection test (builder's run, not seen by me). Races between M1 and M2 are not covered |
| SEC-8 | partial | **met** | D-2 only through `raise_for_report`; F2 and F3 close the holes in its substitute |
| SEC-9 | met | **met** | Unchanged; R5 still applies |
| PRIV-1 | met | **met** | Unchanged |
| PRIV-2 | met in code | **met in code** | `logs/*.log` still not scanned |
| PRIV-3 | partial | **partial (F4)** | Not fixed |
| PRIV-4 | met | **met** | Unchanged |
| PRIV-5 | not built | **not built** | Waiting on counsel, by decision |

### Residual risks that need Surbhi's written acceptance (they do not block)

- **F4 · P3. The employee can read the batch size.** *An employee with a login reads their own request through `/api/resource/Attendance Request/<name>` and sees "One of 12 sent together."* What leaks is one number about their own request. It names nobody, and it gives no other person's dates or reasons. The harm is small: it tells them the manager filed for several people at once. It breaks PRIV-3 as written, so either Surbhi accepts it or PRIV-3 is reworded. The real fix needs the line stored apart from `explanation`, in a field at a higher permission level (a schema change). **My recommendation: accept, and note it in `questionnaire-answers.md` if that question is ever asked.** It is inferred from stock DocPerm plus the own-record User Permission; not run.
- **F1-rest · P3. The range caps guard only the portal door.** *A manager posts the document straight to Frappe for a direct report: 20 days, into next week, or across a paid month.* The request is saved, keeps the employee's Confirm where Confirm is on, and waits for HR like any other request. This path was open before 096: the door-only caps are new, and the bypass is not. **Recommendation: accept as temporary debt.** It is removed by calling `_range_rules` from the `validate` hook for requests filed for someone else. Inferred; not run over HTTP.

### Final verdict

**SHIP.** No P0. Every Major item from the first review is closed in code: F2, F3 and F5 fully, and F1 for D-2. Each has a test that the builder reports failing first. **One condition:** the test run now in progress must be green, because I could not run it. Surbhi should accept F4 and F1-rest in writing, with her name and the date, before the push to `main`.

**Subtract pass on this section:** I removed a point about the Employee row lock briefly holding up HR's edits of that Employee. The lock lasts one row's filing, so it does not matter.
