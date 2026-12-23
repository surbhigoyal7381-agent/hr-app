---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-22
status: waiting for her approval of the strategy. No code written.
risk tier: 1 (ends an employment record; stops login, phone check-in and pay; personal data)
read at: worktree /Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions, HEAD dea2af36. origin/dev is at 0e94eca4 (one commit ahead, ALV-766, joiner document types; it touches no file this slice touches except two comment lines in hooks.py).
ERPNext read in container a194-bench, read-only: /home/frappe/frappe-bench/apps/erpnext = v16.36.0 (b30aa53); apps/frappe = v16.35.0 (012667b). Those match the versions pinned in deploy/Dockerfile:74-75 as the 01c note says (the Dockerfile itself I did not re-read).
---

# 00 · Impact analysis and strategy: "Left?" and "Mark left" on the absent tile

## Bad news first

1. **The spec's chain for the sign-out is right, but it is worse than the spec says in one rare case.** On a Left save, Frappe commits half way through (when it signs the person out). Our hooks (phones blocked, open reports closed) run **after** that commit. If one of them throws, the Left, the note and the sign-out stay saved, but the **login switch-off is rolled back**. The person is Left and could still sign in. It needs a person with a live session **and** a failing hook, so it is rare. Section 3 has the proof. Decision D2.
2. **ERPNext's "still reporting to" message would show raw HTML with names on the portal.** The portal's own helper strips tags only from table messages, not from a plain string (`portal.js:41-42`). So the count check before the save (AC-41) is essential, and a small catch for the race is worth adding. Decision D1.
3. **A left-empty date does not work on the server today.** `send_leaver_report` passes an empty date to `getdate()`, and `getdate("")` returns **today** (`frappe/utils/data.py:126-127`). The spec's empty-date rule (AC-9) is only on the screen. The server must refuse an empty date too, or a REST call still reports "today". Small addition to the same function; no decision needed.
4. **Two spec lines are corrected by what I read.** (a) Slice 197 does add background work: Frappe's own User save queues a `create_contact` job after the commit, once or twice per press (section 3). The slice adds no job of its own; AC-64 stays true. (b) AC-18 says the 194 budget test number is raised. That test only counts `frappe.db.sql` calls inside `lists_for` (`test_absent_194_own_line_and_budget.py:89-111`), and the new reads sit outside `lists_for`. So its number does not move. It needs a second flat test for the whole tile call.
5. **I did not run anything.** No press was timed (OPS-1 is for the build). Every "live" claim is **not checked**.

Labels: **proven** = read, file and line named. **inferred** = worked out from what I read. **not checked** = not looked at.

---

## 1. What she will approve: the plain-steps picture

Meena manages Anil. Priya works in HR and is one of the people who confirm leavers. Anil has been marked absent since 10 Dec. Today is Mon 21 Dec.

**Meena's side**
1. Meena sees Anil on her "Absent without leave" card. His row now has a small **Left?** button.
2. She presses it. The report form she already knows opens, with the date **empty**. She picks 9 Dec, the last day Anil came to work, and sends it.
3. The system checks Anil is her direct report and sends a request to each person who confirms leavers. **Nothing changes for Anil.** Meena's row now says "Waiting for HR" and has no button.

**Priya's side**
4. Priya sees Anil on her card with a small **Mark left** button and one extra line: "Reported left by Meena on 18 Dec, last day Wed 9 Dec".
5. She has sent the written notices and waited. She presses **Mark left**. A small sheet asks for the last day Anil actually worked and a tick: "I confirm the written notices were sent and the waiting time is over."
6. She picks 9 Dec, ticks, and presses **Mark left**.

**What the system does when Priya presses (in this order, stopping at the first "no")**
7. It checks Priya is allowed: she is HR for Anil's company (and branch, if she is a store's HR), her company has the follow-up tick on, and she is one of the named confirmers.
8. It checks Anil is still on the list right now, the date and the tick are right, Anil has no check-in or worked day after 9 Dec, no leave or fix request is waiting for a day after 9 Dec, nobody still reports to Anil, and Priya is not the person who made the request.
9. **Only then** it writes one note on Anil's record ("Marked as left from the Absent without leave list. Last working day: 09 Dec 2026. Confirmed by HR: ...").
10. Then it saves Anil as Left, the normal way. ERPNext switches off Anil's login and signs him out. Our own rules block his phone, close Meena's request and tell her.
11. It reads the record back to make sure Left and 9 Dec really stuck. If not, it refuses and nothing is kept.
12. Priya sees "Anil is marked as left" and how to change it back in Desk. Anil is gone from both lists on the next load.

**If the line drops or the server crashes at step 10**, Priya sees "It may already have been saved. Check the list before trying again." (never "Nothing was changed").

---

## 2. The ladder: which rung, and why the cheaper ones fail

| Rung | Verdict |
|---|---|
| 1 Already there | The Employee form in Desk sets Left today. It has no tick, no note, no on-list check. That is exactly the gap counsel named (09, part B). Rejected. |
| 2 Configuration | The one company tick box from slice 194 already switches this on. Nothing else to configure. Used, not extended. |
| 3 Customisation | A Client Script or Server Script cannot hold the tick, the note and the on-list check together, and Desk is not where the list is. A Desk link (brief option 3) loses the tick and note. Rejected. |
| **4 New code** | **Chosen.** One new POST call, a few answer keys, JS on the existing tile and the existing report form. |
| 5, 6 New DocType, new app | Not needed. No new field, DocType, setting, hook line, patch or job (AC-64). The note is a stock Comment. |

**Footprint:** `absent_without_leave.py` (the call, the new answer keys, one sentence of help text), `leaver_report.py` (split refusal, empty-date refusal, one read for reporters), `portal.js` (row, sheet, form edits), `panels.css` (row layout), tests. No `hooks.py` line, no DocType JSON, no `patches.txt`.

---

## 3. The two ERPNext findings the spec could not verify

### (a) Setting Left disables the login. Proven.

| Step | Source (read, v16.36.0 unless noted) |
|---|---|
| `on_update` runs `update_user()`, `update_user_permissions()`, `update_user_status()` when the employee has a login | `erpnext/setup/doctype/employee/employee.py:172-179`. Our subclass `AlvoraEmployee.on_update` has the same body, except the whole-site cache clear is queued for after the commit (`alvoraa_portal/overrides/employee.py:66-76`); `override_doctype_class` confirmed on a194 test_site |
| `update_user_status`: if status is not Active and the User is enabled, set `enabled = 0` and `user.save(ignore_permissions=True)` | `employee.py:300-309` (any status other than Active disables, not only Left) |
| User validate calls `check_enable_disable` | frappe `core/doctype/user/user.py:231` |
| That, for a disabled user, runs `login_manager.logout(user=...)` **only if** `frappe.local.login_manager` exists (a web request has one; a bench script or a test does not) | `user.py:373-380` |
| `logout` for another user calls `clear_sessions(user)` | frappe `auth.py:367-378`; `sessions.py:37-50` |
| `delete_session` writes an Activity Log row, deletes the Sessions row, then **`frappe.db.commit(chain=True)`** | `sessions.py:82-100`, commit at `:98` |
| Controller `on_update` runs with transaction control on. `doc_events` hooks run **after** it, with commits switched off (`_disable_transaction_control += 1`) | frappe `model/document.py:1633-1647` (`compose`: the controller `fn` runs first, outside the increment) |
| Every User save also queues `create_contact` after commit | `user.py:328-334` (`enqueue_after_commit=True`). `update_user` ends with a `user.save()` (`employee.py:254`), then `update_user_status` saves again, so one press queues up to two |
| Fields written to the User row on every Left save | role "Employee" added if missing, first/last name, birth date, gender, image (`employee.py:195-250`) |

What this means, in plain words:
- **Anil's login is switched off by ERPNext, not by us.** The sheet sentence "Anil can no longer sign in" is true. If Anil has no login (`user_id` empty) nothing of this runs (AC-46).
- **Sessions:** only a person with a live session is signed out, and only in a web request. For people absent 7+ days the session has probably expired, so the commit below often does not happen. When it does, it happens inside `User.validate`, **before** the User row's `enabled = 0` is written.
- **The field app:** the phone block is ours, a `doc_events` hook (`field_checkin.block_devices_for_leaver`, hooked at `alvoraa_portal/hooks.py:417`), so it runs after ERPNext's part. The same hooks list is confirmed live on the a194 test_site (`frappe.get_hooks`, read only): 11 `on_update` handlers, listed in the order they run.
- **The rare bad case (D2).** With a live session: the commit saves the Employee row (Left, date) and our note. The User's `enabled = 0` and every hook run in the **next** transaction. If any hook throws, that transaction rolls back: Left and note stay, but the login is on again, phones are not blocked and the open report is not closed. Hooks that can raise and are not wrapped in their own `try` I did not audit one by one (**not checked**); the 089 and photo handlers do swallow their errors (`leaver_report.py:328-329`).
- **A queued job per press.** `create_contact` is Frappe's own. It is harmless but it contradicts "no queue job" in 07 and in AC-64's wording. I will word AC-64 as "adds none of its own" and not claim zero.
- **`track_changes`** is 1 on Employee (`employee.json:926`) and a194's test_site has no Property Setter turning it off (read). Customer tenants: **not checked**.

### (b) Left is refused while people still report to the person. Proven.

`employee.py:274-294` (`validate_status`), called from `validate` at `:129`:
- Query: `Employee` with `reports_to = this person` and `status = "Active"`, all companies, no permission filter (`:276-279`).
- If any: it throws `InactiveEmployeeStatusError` (a `frappe.ValidationError`, defined `:21`) with title **"Cannot Relieve Employee"** (`:292`).
- The message is **HTML**: "The following employees are currently still reporting to **{name}**:" then a `<ul>` with one link per person, then "Please make sure the employees above report to another Active employee." (`:281-291`). It names the people.
- **Order matters:** the reports check comes first. Only after it does ERPNext check "Please enter relieving date." (`:293-294`, plain text). So a missing date is refused by ERPNext too, but we refuse earlier.
- The error is a ValidationError, so the web answer is HTTP 417 with `exc_type` `InactiveEmployeeStatusError` and the HTML inside `_server_messages`. (HTTP code: **inferred** from Frappe's standard handling, not run.)
- **On the portal:** `serverSaid` -> `serverWords` strips tags only when the message is a table; a plain string is returned as it is (`portal.js:41-42`). So the text would show `<ul><li><a href=...>` with names, as characters (the page escapes it). That is safe, ugly, and shows names HR may not be scoped to (the count is across all companies).
- A date before joining is also refused by ERPNext (`validate_date`, `employee.py:255-262`, `validate_from_to_dates`). Our own check comes first with a kinder sentence.

**What I will do:** the count check before the save (AC-41, one `frappe.db.count` with the exact same two filters) so the normal case never reaches ERPNext's message. Plus, my addition, **D1**: catch `InactiveEmployeeStatusError` around the save, call `frappe.clear_messages()` (exists, `frappe/utils/messages.py:125`) and throw our nameless count sentence. Four lines. Without it the race (someone is moved under the person between the count and the save) shows names.

### Other things read that change the build

- **Permission on save:** `Document._save` calls `check_permission("write", "save")` (`model/document.py:584`), so a plain `doc.save()` honours User Permissions on Employee. A confirmer whose permissions do not reach that person gets a PermissionError **after** we wrote the note. It rolls back (no commit has happened yet unless a session existed), but it gives a bad sentence. I will check `frappe.has_permission("Employee", "write", doc=...)` first, as `leaver_report._recipients` does (`:204`). One line.
- **Silent field revert:** `validate_higher_perm_levels` resets any high-permlevel field the caller may not write (`document.py:1021-1033`). So the read-back (SEC-8) is real, not decoration. Status and relieving date are both LEVEL_2 (`employee_field_rights.py:52-57`).
- **`add_comment` bypass:** `Document.add_comment` inserts with `ignore_permissions=True` (`document.py:1743-1764`). That is the one allowed bypass (AC-53). "Info" is a valid comment type (`comment.json:28`).
- **`frappe.get_doc(..., for_update=True)`** exists (`document.py:81, 166`).
- **Help text (AC-66, assumption A3) resolved:** `create_custom_fields` has `update=True` by default and saves a changed existing field (`custom_field.py:322, 368-376`). So the `HELP` text reaches existing tenants on the normal migrate. It does mean it only reaches a tenant when a migrate runs.

---

## 4. Impact analysis

### 4.1 Callers, grepped (worktree HEAD dea2af36; excludes `docs/`, `node_modules`)

| Function I will change | Callers (count) |
|---|---|
| `leaver_report.send_leaver_report` (split the refusal, refuse an empty date) | **1** production call site: `portal.js:17870`. Tests: `test_leaver_report_089.py` (lines 118, 680, 698, 778, 787), `portal_leaver_report_089_test.js`. No other Python caller |
| `lvOpen()` / `lvPaint()` / `lvSend()` / `lvDone()` (empty date, no `min`) | `lvOpen`: **1** caller, `b.onclick = lvOpen` at `portal.js:17743`; defined `:17809`. `LV.emp` is set in **1** place, `lvHeader` (`:17731`). The tile will set `LV.emp` itself, then call `lvOpen` |
| `absent_without_leave.absent_without_leave` (new answer keys) | **1** JS caller (`AW_API`, `portal.js:12873`); tests `test_absent_194_access.py`, `test_absent_194_own_line_and_budget.py`, `test_absent_194_rules.py`, `portal_absent_194_test.js`; one registry row `test_frame_endpoint_registry_034.py:70` |
| `absent_without_leave._page` (new keys) | **1** caller, `absent_without_leave()` (`:385`). `lists_for` and `_who` unchanged; `lists_for` has 2 callers (`absent_without_leave`, `own_line`), `_who` 1 caller. I do not change either signature |
| `awRowHtml(r, w)` | **3** call sites: `awColHtml` (`:12928`), `awSheetHtml` (`:13006`), and itself. Only these two draw rows |
| `open_reports_by` | 2 production callers (`hr_api.py:559, 1403`). **Unchanged.** I add a new function for HR's per-page read rather than change it |
| `HELP` (Company field text) | read by `after_migrate` and `test_absent_194_setting.py:139` (compares with `aw.HELP`, so it follows) |

### 4.2 Personas

| Persona | What changes |
|---|---|
| **Line manager** (Meena) | A small **Left?** button per row; the existing form opens with an empty date; over-31-days says "Ask HR". A reported row shows "Waiting for HR" and no button, with no reporter name. They cannot set Left (ERPNext field rights refuse it, `employee_field_rights.py:403-432`) |
| **HR who confirms leavers** (Priya) | **Mark left** button, reporter line, the sheet. The only people who can set Left from here |
| **HR User or HR Manager who is not a named confirmer** | Sees the list, no button, no reporter line. The call refuses them |
| **CXO / System Manager / Administrator** | No tile at all (`_who` refuses). Desk as today. Note: this repo treats System Manager as CXO (`access.py:249`); a CXO with another role setup is **not checked** |
| **The employee (Anil)** | Nothing new on screen. While a report is open he sees the existing 089 line. Once Left he cannot sign in, so he cannot dispute on the portal; he goes through HR |
| **DTC Location Manager** | DTC's own role (memory, 17 Dec). It is not an HR role, so `_who` treats the holder as a manager with direct reports, if they have any: **Left?** for direct reports only, never **Mark left**. Their branch-wide Attendance Request rights give them nothing here. Whether any Location Manager also holds HR User: **not checked** |
| **Store HR** (branch User Permission) | Marks left only people in their branch. The call re-uses `_who`'s conditions (AC-31) |

### 4.3 HRMS domains

| Domain | Effect |
|---|---|
| Attendance | **Nothing is recalculated.** No Employee hook rewrites Attendance (hook list read, section 3). After Left, days after the relieving date are skipped by 194's own rule (`absent_without_leave.py:_classify`, `relieving_date`), so the person drops off both lists. AC-45 pins "no Attendance row changes" |
| Payroll | Not written. A later Salary Slip stops at the relieving date (`hrms/payroll/doctype/salary_slip/salary_slip.py:213-216`, installed hrms) and our own additional-salary lines are dated at the relieving date if earlier (`payroll_slip.py:278-284`, read). A backdated last day (up to 31+ days) means the **next** slip is cut earlier; existing slips are not touched. Not run |
| Full and Final | HRMS has its own `Full and Final Statement` document that HR creates by hand. Nothing in our Left hooks creates one (hook list read). The sheet says "final settlement due within 2 working days" and nothing more |
| Joiner clocks | `relieving_date` starts the retention clock for the person's documents (`employee_document_retention.py:15, 95, 117, 217`; `joiner_housekeeping.py:108`). A backdated last day starts the clock earlier. Deletion ships **off** (the file's own header, her 20 Dec decision), so nothing is deleted by this slice. Counsel's wording of the clock is not re-ruled here |
| Org structure | Status and relieving date written. `manager_scope.on_employee_update` revokes the leaver's manager permissions in the same save (`hooks.py:423`, read) |
| Leaves, appraisals, goals, compensation, learning | Not touched |

### 4.4 The seven non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Neutral for the tile, degrades slightly for the press** | Tile: HR path gets about 3 reads for `can_mark_left` plus one grouped reporter read (two queries) for the page, a fixed number. Manager path gets one more grouped read (`open_reports_by`, already one query). The press saves an Employee through about 11 hooks plus two User saves. The spec's limit is 2.5 s (AC-65); the stock API budget is 500 ms p95 (`nfr-budget.md` section 2). **I propose a named exception for this one call** (D3). Not measured yet |
| Security | **Neutral to degrades (a new write path), controlled** | The new path can end an employment record. Controlled by: POST only, `_who` = HR, confirmer check, company/branch as a database condition, on-list re-check on the server, own-report block, normal `save()` with no `ignore_permissions`, read-back. Net surface: one endpoint |
| Reliability | **Degrades slightly** | The mid-save commit means a late failure can leave a half-finished Left (section 3). Handled by SEC-6 ordering and honest wording (PRIV-4). The rare "Left but login on" path is D2 |
| Scalability | **Neutral** | One person per call, a few presses a day. Tile reads are bounded by the page ids (25). No job, no bulk |
| Maintainability | **Neutral to slightly degrades** | One new function in a file already watched by the endpoint registry. Three pinned tests need their numbers or rows updated (section 6). The 089 form is now reached from two places (Scorecard and tile), which is the point: no second form |
| Data integrity | **Improves against Desk, one rare gap** | Note before save, row lock, read-back, no copy of the manager's date into HR's field. Gap: D2 (login still on after a late hook failure). The whole-site cache clear is queued for after the commit; the mid-save commit fires it early, before our `invalidate_portal_context_cache` hook runs. That hook then re-invalidates, so no stale read is expected; **inferred, not run** |
| Compliance / privacy | **Improves against Desk, one visibility increase** | Counsel's tick, user and time are recorded. New visibility: the reporter's name, date and day given to confirmers (PRIV-2, N2). The note can be read by anyone who can open the Employee record. `relieving_date` moves the retention clock (switched off today) |

---

## 5. How each SEC, PRIV and OPS item will be met

| ID | How | Where |
|---|---|---|
| **SEC-1** only confirming HR | New call: POST only; `_who()` must return `"hr"`; caller must be in `org_settings.eligible_confirmers(org_settings.confirm_role())` (`settings.py:889-922`), re-read on every call (AC-62). Manager's button only calls `send_leaver_report`, which never writes status | `absent_without_leave.py` |
| **SEC-2** server decides whose record | A database condition: `_who` conditions plus `name = employee` plus `company in the companies that are on`. A made-up id, another company, another branch, a switched-off company: **one** sentence naming nobody. The scope lookup has **no status filter** so a second press reaches "already marked as left" | same |
| **SEC-3** not yourself, not your own report | `_who` drops the caller (`:117`); `refuse_own_locked_change` is the second lock (`employee_field_rights.py:299`). Own report: one read of the open ToDo's `assigned_by`, refuse if it is the caller | same + `leaver_report.py` |
| **SEC-4** still on the list now | `lists_for(conds + [name = employee])` for that one person, must appear in list A or B. `None` for either list: refuse, never "fine" | same |
| **SEC-5** date, tick, later activity, waiting requests | Strict tick parse (`1`/`true` only; `"0"`, `""`, missing refuse); date not future, not before joining; punch after the date (SQL by shift day, as `_read` does), submitted worked day after, open leave (Open or Approved) or open fix request with `to_date` after the date; ERPNext's count of people still reporting | same |
| **SEC-6** note before save, status read back | Order: lock row, every check, `doc.add_comment("Info", text)`, `doc.save()`, read status and date back; no `try` that hides a failure, no savepoint, no `commit()`. Proof by three tests on a person with a live session (a, b, c in 01c), with (c) run as a real web request | same |
| **SEC-7** double press | `frappe.get_doc("Employee", name, for_update=True)`; already Left: "Anil is already marked as left." Two-connection test | same |
| **SEC-8** normal save and read-back | `doc.save()` with no `ignore_permissions` and no `db.set_value` on Employee (source scan test); read-back of `status` and `relieving_date`; mismatch throws, rolls back, no note. **My addition:** a `has_permission(write)` check before the note | same |
| **PRIV-1** the note | Exact text from 02 section 12; date formatted by the same helper as the tile (`formatdate`), no reason, no reporter name | same |
| **PRIV-2** reporter line | One new function `open_reports_about(ids)` in `leaver_report.py`: ToDo rows for the page ids plus one User name read. Only returned when `can_mark_left` is true. Manager rows get `reported: true` and nothing else | `leaver_report.py`, `_page` |
| **PRIV-3** no personal data in logs | Refusals through `access.refuse` (ids and rule only, `access.py:96`). Failure log names the employee id and company only (the 089 line is the shape: `leaver_report.py:329`). ERPNext's HTML message never reaches the screen (count first; **D1** for the race) | same |
| **PRIV-4** truthful failure words | JS: a 500, a lost connection or the 10-second limit show "It may already have been saved. Check the list before trying again."; only our own refusals say "Nothing was changed". `gpErr` blanks the server's words unless the kind is "refused" (`portal.js:22163-22167`), so the sentence is ours | `portal.js` |
| **OPS-1** timing | Time press, second press, next Home load on the a194-style stack, with a login-holding person; fail the slice over 2.5 s each. Written to `04-test-report.md` | build |
| **OPS-2** read ERPNext | Done, section 3 (this document is AC-68) | done |
| **OPS-3** past date recalculates nothing | Count Attendance and Salary Slip rows before and after a 20-days-back press | test |
| **OPS-4** footprint | Footprint test: no DocType, Custom Field, Property Setter, patch, hook line, scheduler line, setting; the one new whitelisted function. Wording: "adds no job of its own" | test |
| **OPS-5** logs | As PRIV-3; a grep test with a made-up name | test |
| **OPS-6** | Replaced by SEC-6 (07's own correction) | |
| **OPS-7** double press | As SEC-7 | |
| **OPS-8** 10-second limit | The name `mark_left_from_absent_list` starts with `mark_`, which matches `WRITE_CALL` (`portal.js:22252-22255`), so `gpFetch` adds **no** time limit on its own. I will pass `lostAnswerHandled: true` (like 089) and add the sheet's own 10-second timer, as the tile load already does (`portal.js:12969-12975`). `gpFetch`'s own limit is 15 s (`CALL_LIMIT_MS`, `:14`), not 10. The button stays disabled while in flight; a second press after the timer is safe (SEC-7) | `portal.js` |
| **OPS-9** landing proof on dev | Release step, not code | release |

---

## 6. The proposed approach, in build order

1. **Server, `leaver_report.py`.** (a) Refuse an empty `last_working_day` with the existing sentence. (b) Split lines 142-145 into two refusals: more than 31 days ago -> "That day is more than 31 days ago, so it cannot be reported here. Ask HR to mark {first} as left."; before joining -> its own sentence (AC-11, AC-12). (c) New `open_reports_about(ids)`: two queries for any number of people. `open_reports_by` and `open_report_about` are left alone.
2. **Server, `absent_without_leave.py`.** (a) Answer keys: `can_mark_left` (HR only), `reported` on manager rows, `reported_by` / `reported_on` / `reported_day` on HR rows for confirmers only. (b) The new call `mark_left_from_absent_list(employee, last_working_day, confirmed)`, in the order of 02 section 9. (c) The help-text sentence in `HELP` (reaches tenants on migrate). I will keep the call in this file, not a new one, so the registry's whole-file checks (no `ignore_permissions`, declared bypass reads, no module state) cover it.
3. **Browser, `portal.js`, three small blocks.** (a) `awRowHtml`: a wrapper `div` holding the existing name button and a new button or chip, so there is never a button inside a button (the row is one `<button>` today, `:12901-12908`). (b) A new `mark left` sheet in the `aw` block, built on the same `lvHost` / `lvKeys` helpers the report form uses (no second dialog system). (c) `lvOpen` starts with an empty date, `min` removed (`:17838`), a client guard for the empty date, and the tile sets `LV.emp` then calls it. After a send, the tile row turns to the chip with no reload (AC-5).
4. **CSS, `panels.css`.** New `.aw-row` rules after the 194 block. I do **not** change `.hm-row` (used by other cards).
5. **Tests.** Own files `test_absent_197_*.py`, one DOM test file, and updates to the pinned ones below.

### Pinned tests I will have to touch (so CI stays green)

| Pinned thing | What changes |
|---|---|
| `test_frame_endpoint_registry_034.py` | A new `ENDPOINT_REGISTRY` row for the call (guest, persona, scope test names that must exist). The declared bypass tuple for `absent_without_leave.py` (`:489`) grows by the new reads: roughly +4 `frappe.get_all`, +1 `frappe.db.sql`, +1 `frappe.db.count` (**inferred**; I will take the exact number from the AST scan). `ignore_permissions` count stays 0 |
| `test_absent_194_access.py::test_keys_are_the_allow_list` (`:207-220`) | Top-level key set gains `can_mark_left` for HR; row key sets gain the new keys per persona. The test asserts the old sets exactly, so it must be updated and re-broken |
| `test_absent_194_own_line_and_budget.py` | **Not changed** (it only counts statements inside `lists_for`). A new flat-statement test for the whole tile call replaces the spec's AC-18 wording |
| `test_inbox_parts_042` (`BUDGET = 25`), `test_approvals_099` (`PAGE_BUDGET = 65`) | Must pass with no number raised (the tile call is not part of either) |
| `scripts/run_dom_tests.js` | `EXPECTED_BROWSER_TESTS = 76` (`:279`) and the file list (`:270` area) if I add a DOM file: +1 |
| `portal_leaver_report_089_test.js:105-106` | Reads `$("lv-date").value` after opening and clicks Send; with an empty default it must set a date first. Edited |
| `test_leaver_report_089.py::test_the_date_window` | The new sentence still contains "31 days ago", and the before-joining case still expects a PermissionError, so it should pass unchanged. I will run it, not assume |
| `portal_absent_194_test.js` | Row shape changes (two controls). Its clicks use `data-hm="aw-open"`; I keep that on the name control |
| `test_portal_call_paths` | Checks portal.js calls are whitelisted: the new call must be. Run it |
| CI groups | Run every group on an empty site before any push (memory, 21 Dec), not only my own files |

---

## 7. Parallel-work check

| Question | Answer |
|---|---|
| Files I will change | `absent_without_leave.py`, `leaver_report.py`, `public/js/ess/portal.js` (**hot**, 32,535 lines), `public/css/ess/panels.css`, `scripts/run_dom_tests.js`, the pinned tests above, new `test_absent_197_*` files. **Not** `hooks.py`, `patches.txt`, any DocType JSON, `hr_api.py` |
| Who else is in them | Work board `.claude/work-in-progress.md`: no row for 194, 197, 089 or the aw/lv blocks (searched for "197", "absent", "leaver", "089": only older rows for other blocks of `portal.js`). I looked at the diff of 15 worktrees named 186 to 199 against `origin/dev`: **none** touch `awRowHtml`, `awClick`, `lvOpen`, `lvPaint`, `LV.`, `absent_without_leave` or `leaver_report` (grep count 0 each). **Slice 191 is already in my branch** (commit 81186b6c) and edits other blocks of `portal.js`. Incoming from `origin/dev` (0e94eca4, ALV-766): joiner document type names, `employee_document_retention.py`, two `hooks.py` comment lines. Not mine; no overlap |
| Plan | **Sequence**: rebase on `origin/dev` before building and before every commit (dev moves daily). Own blocks only, new functions prefixed `aw`; no re-indenting. Add a board row after her approval (I was told to commit only this file now) |
| Pin tests for what I touch | The tile: `portal_absent_194_test.js` and `test_absent_194_access.py`. The report form: `portal_leaver_report_089_test.js`, `test_leaver_report_089.py`. New: a source-scan test that the call exists, is POST only, and has no `ignore_permissions`, so a bad merge that drops it fails CI |

---

## 8. Decisions for her

| # | Decision | My recommendation |
|---|---|---|
| **D1** | Add a four-line catch so ERPNext's "still reporting to" message (HTML, with names) can never reach the screen, even in a race. Without it the count check alone covers the normal case | **Yes.** Cheap and closes the last way names leave |
| **D2** | The rare case: person has a live session, a later hook fails, Left and note stay but the login is switched back on. Options: (1) accept, log one line with the employee id and say in the release note "re-save the employee in Desk to switch the login off" (a re-save of a Left person disables the login, `employee.py:305-309`); (2) build more now. I do not propose (2): it needs a second write path or a nested transaction | **Accept (1).** Rare, fixable by one save, and we say so. She should decide, because it is a leaver whose login may stay on |
| **D3** | The press may take up to 2.5 s (the spec's AC-65). The stock API budget is 500 ms p95. An Employee save through about 11 hooks and two User saves will not meet 500 ms | **Name an exception for this one call**, bounded at 2.5 s, as the spec already states |
| D4 (information, not a decision) | The server will also refuse an empty date on the manager's report (finding 3). It changes behaviour only for a caller that skips the screen | Include |

If she says yes to D1 to D3, nothing else blocks the build.

---

## 9. Code-level detail (for the reviewer, not for her)

### The call, in order (the spec's section 9, with the file reads that back each step)

```
POST only (frappe.whitelist(methods=["POST"]))
_who()                          -> me, conds, who, companies   (absent_without_leave.py:97-122)
who == "hr" else refuse         (one nameless sentence)
me.user in eligible_confirmers(confirm_role())            (settings.py:889-922; 3 reads)
strict parse: confirmed true; last_working_day a date; else refuse
scope: frappe.get_all("Employee", conds + [name = employee], limit 1)   NO status filter
doc = frappe.get_doc("Employee", employee, for_update=True)             (document.py:81)
doc.status == "Left" -> "already marked as left"
own open report by the caller -> refuse (open ToDo assigned_by == session user)
date not future; not before date_of_joining
lists_for(conds + [name = employee]) -> person in a or b; None -> refuse
punch after date (sql, shift day), submitted worked Attendance after date,
  open leave (Open/Approved, docstatus < 2), open Attendance Request fix (docstatus 0, not DONE_STATES)
frappe.db.count("Employee", {"reports_to": employee, "status": "Active"}) -> count sentence
frappe.has_permission("Employee", "write", doc=doc)  -> else nameless refusal
doc.add_comment("Info", NOTE)          (ignore_permissions inside Frappe, document.py:1764)
doc.status, doc.relieving_date = "Left", date
try: doc.save()
except InactiveEmployeeStatusError: frappe.clear_messages(); throw count sentence   (D1)
read back status, relieving_date via frappe.db.get_value; mismatch -> frappe.throw (rolls back note)
return {"ok": True, "last_working_day": ..., "marked_on": today}
```

No `try` around `add_comment`. No `frappe.db.commit()`, no savepoint, no `db.set_value` on Employee, no `ignore_permissions` in the file.

### Why `doc.save()` and not `db.set_value`

Only `save()` runs `validate` (ERPNext's report and date checks), `on_update` (login off, our eleven hooks) and track changes. Phones, reports and manager permissions would otherwise be skipped for the very case that matters most (this is the same lesson recorded at `field_checkin.py:1252-1259`).

### Tile answer keys

| Key | Who | Value | Source |
|---|---|---|---|
| `can_mark_left` | HR only | `me.user in eligible_confirmers(confirm_role())` | cheap pre-filter: `confirm_role() in frappe.get_roles(user)` first, then the 3-read check only for holders |
| `reported` | manager rows | bool, from `open_reports_by(page ids)` | one existing query |
| `reported_by`, `reported_on`, `reported_day` | HR rows, confirmers only | from the new `open_reports_about(page ids)` | 2 queries for any page size |

The page ids are the 3 or 25 rows being returned, never an id sent by the browser.

### Browser

- Row: `<div class="aw-row"><button class="hm-row" data-hm="aw-open" data-e=...>...</button><button|span class="aw-act"...></div>`. The name control keeps `data-hm="aw-open"`. New actions `aw-left` (manager, sets `LV.emp`, calls `lvOpen`) and `aw-mark` (HR, opens the sheet).
- Sheet: dialog semantics as `lvPaint` already does (`role="dialog"`, `aria-modal`, `lvKeys` for Tab and Escape), refusal text as text (`esc()`), `role="alert"` for errors.
- After a manager send: set `reported: true` on that row in `AW.d` and `awPaint(AW.d)`. After HR success: `awLoad()` (one tile call) so both lists redraw.
- `lvDone` (`portal.js:17878`) removes `#sc-left-btn` and writes into `#sc-body`. Both are absent on Home, so it does nothing there; the tile needs its own "after" step. `lvClose` focuses `#sc-left-btn || LV.opener`; on Home I set `LV.opener` to the card heading so focus does not fall to the page top.

### Reads added to the HR press, for the budget

About 3 (confirmer) + 1 scope + 1 lock + 1 own-report + `lists_for` for one person (first statement, then up to the full set because the person is on the list) + 1 punch SQL + 3 `get_all` (attendance, leave, fix request) + 1 count + 1 permission + 1 note insert + 1 Employee save (many) + 1 read-back. Bounded and independent of headcount. **Counted from reading, not measured.**

---

## 10. Subtract pass

Read once more asking only "what can I delete and still meet the requirement?"

**Removed from my first plan:** a separate new Python file for the call (kept in `absent_without_leave.py` so the existing whole-file checks cover it); a rate limit on the HR call (HR can do the same in Desk; 01c agrees); a new "reporters" cache (two queries per page, no cache); any change to `open_reports_by` (a new function beside it instead, so its two callers are untouched); an explicit "disable the login" step (ERPNext does it); a `try/except` around the note; a nested-transaction scheme for D2; a second reporter field.

**Kept though tempting to cut:** the `has_permission` pre-check (one line, saves a note-then-refuse with a bad sentence); the read-back (Frappe really does revert locked fields silently, `document.py:1021`); the count check (ERPNext's message names people).

**Not removed because nothing needed it:** the spec's 68 acceptance criteria. Two are reworded: AC-18 (the 194 test does not move; add a flat test for the call) and AC-64 (no job "of its own").

**Spec items I did not read the source for and am not claiming:** see section 11.

---

## 11. Not checked

- Nothing was run. No press was timed. The `create_contact` job count per press, the HTTP code of ERPNext's refusal and the early cache clear are read, not observed.
- Which hooks on the 11-handler `on_update` list can raise (I did not audit each one). That decides how real D2 is.
- Customer tenants: whether `track_changes` is still on, the count of confirmers per tenant, whether any DTC Location Manager also holds HR User, whether the confirm role is changed anywhere. All read on a194's `test_site` only or not at all.
- Production versions of ERPNext and Frappe (I read the a194 container; its versions match the Dockerfile pins as 01c reported, not re-read by me).
- `salary_slip.py` behaviour at 213-216 is read in installed hrms, not run.
- Screen-reader order and 200% text (01b says so already).
- Whether a deploy always runs a migrate (the help text only reaches a tenant then).
- Session lifetime for people absent 7+ working days (decides how often the mid-save commit happens).

## Her approval, 22 Dec 2026

Her words: "approve, go with your recommendations". She approved the strategy with:
- **D1:** yes, catch ERPNext's HTML "still reporting to" message.
- **D2:** accept the rare login-back-on case, with the error-level log line (id and company only), the read-only count after each release (OPS-10, OPS-11), and the Desk re-save note.
- **D3:** a 2.5 s exception for this one call. It must be measured. Slower than 2.5 s does not ship.
- **D4:** included.
This approves building on the local instance only. It does not approve a push.

## Her decision on the missed 2.5 s limit, 22 Dec 2026

The local build missed D3. A press for a person with a live session took 2.75 to 4.66 s on a busy Mac (load 10-16). With no session it took 1.50 s. Our own part is 31 statements and 0.06 s; the rest is ERPNext's Employee save.

Her words: "yes, re-time it on dev after release".
- The press is re-timed on dev once 197 is on dev, with a made-up employee who has a live session, and without one.
- The D3 rule stands: if dev is slower than 2.5 s, 197 does not go to main, and she decides again.
- This is not permission to push to dev. That still needs her own word.

## Her decisions after the review round, 22 Dec 2026

Her words: "keep the full name, run the browser pass".
- The reporter line keeps the reporting manager's full name. The prototype's first name only ("Ritu") is not followed, on her word, because two managers on one team can share a first name.
- The browser pass the review asked for (See all sheet, success sheet, dark theme, 200% text, screen reader, tile at 1440 px) is run before dev, not accepted as a gap.

## Her decisions after the PM final review, 23 Dec 2026

- "The company owns it": the risk that HR ticks "notices were sent" without sending them is owned by the company (the employer using the feature), as counsel's rule puts it on the employer.
- "Yes": a separate ticket for Frappe's crash records holding names (security W1); and the two small prototype differences are accepted (the sheet is 560 px wide at every size; tile and rows a few px taller than drawn).
- Approved-leave sentence: **her yes, 23 Dec 2026** ("yes to timing and the message"). It stays as written.
