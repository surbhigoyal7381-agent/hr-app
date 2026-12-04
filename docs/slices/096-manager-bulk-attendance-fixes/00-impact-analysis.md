---
slice: 096-manager-bulk-attendance-fixes
artifact: 00-impact-analysis (impact analysis and strategy; NO CODE WRITTEN)
author: hrms-fullstack-engineer
date: 2026-12-04
risk tier: 1 (who may act for whom, personal free text, a request that can move pay)
status: waiting for Surbhi's approval. Nothing is built, staged, committed or pushed.
---

# 096 · Impact analysis and strategy

## 0 · What I read, and where

| Item | Value |
|---|---|
| Code read | `origin/dev` at **`4fa61064`** (4 Dec). `git fetch origin dev` **succeeded**, and the SHA is the same as this morning's. Read with `git show origin/dev:<path>`, not from the shared checkout |
| Shared checkout | `/Users/mac/hr-app`, HEAD `a33888b9`, **52 commits behind** `origin/dev`. I did not read code from it |
| What the 52 commits are | `git diff --name-only a33888b9 origin/dev` lists these files I will touch: `attendance_correction.py`, `held_team.py`, `portal.js` and their tests. They are the shipped ALV-490 release 2 and ALV-502 work. Nothing to merge: I build on `4fa61064` |
| Other people's uncommitted work | Shared checkout `git status`: 3 modified files under `.claude/` (agent, two context files) and many untracked slice folders. **Not mine, not touched.** Work board `.claude/work-in-progress.md`: no row for these files |
| Frappe source | Not in this repo. I read **Frappe v16.35.0** inside another session's container `alv573-bench` (read-only `docker exec cat/grep`). **That is not proven to be the version on `hrlocal-bench`, dev or production: not checked** |
| What was run | Nothing. No bench, no site, no test. "Proven" below means proven by reading code. |
| Docs read | `02-functional-spec.md` (all but traceability and compliance tables, which I took from the headings), `01c` (SEC and PRIV in full, Surbhi's decisions), `07` §1-§3, `01b` (headings, v4 to v7), the brief (not re-read in full; the spec's section 14.1 stands for it) |

Labels: **proven** = I read it in source. **inferred** = follows from what I read. **not checked** = I did not look.

---

## 1 · The short version

**Bad news first.**

1. **Q13 will probably fail, and it changes the design.** "Private to HR" cannot rest on the three 087 dispute fields as the spec proposes. Frappe removes a field from a reader only when the field has a permission level above 0 (`apply_fieldlevel_read_permissions`, `frappe/model/document.py:957-979`, proven in v16.35.0). Those three fields are at level 0 (`punch_fix.py:100-107`, proven), so **anyone who may read the request can read the words**, including the filing manager (REST `frappe.client.get` or the Desk form). Their mere existence (`alvoraa_disputed_on`) also tells the manager a query exists (AC-120 forbids that). **Needs Surbhi's choice (section 9, item 1) before US-13 is built.** I will prove it with a 10-line test first.
2. **A Declined request still blocks a new overlapping one (Q3).** A decline is a draft that stays at docstatus 0 (`attendance_correction.py:2095-2121`, proven), and stock overlap refuses any request with docstatus below 2 (`hrms/hr/doctype/attendance_request/attendance_request.py` `validate_request_overlap`, proven). 087's override relaxes this only for punch fixes (`overrides/attendance_request.py`, proven). So a manager cannot re-file a range over a day HR declined, and the new list would show that person as "can fix" (AC-27). Default in this plan: refuse with a plain sentence. One-line alternative in section 9.
3. **The paid-month rule and the held-day rule add one new refusal each at filing, so I want one shared rules function, not three copies** (section 4).
4. **One of the spec's "no migration, code only" promises (OPS-22) breaks if Surbhi picks the permission-level fix for item 1.** The other option (a ToDo to HR) keeps it code-only but gives a weaker audit trail. Both are in section 9.

**Rung of the ladder: 4 (a small amount of new code)** for the server and the screens. Rung 3 (customisation) only if Surbhi picks the field-permission option. Rungs 1 and 2 rejected: nothing existing refuses a 9-day range, lists direct reports with absent days, or files fifty requests; no setting can do it (`team_days`, stock Employee Attendance Tool and 086's `send_held` each fail a named requirement: spec section 3, G4, G5, G16, re-checked below).

**Size:** server about 300 lines in 4 existing Python files, no new file; `portal.js` and `panels.css` about 25 KB (budget: OPS-8); one new test module and edits to 3 existing test modules. **No new DocType, Custom Field, setting, patch, fixture or index** (unless item 1 picks the permission option).

---

## 2 · Cross-module reach

| Module | Touched? | How (proven unless labelled) |
|---|---|---|
| `alvoraa_portal` | **Yes, all of it** | `attendance_correction.py`, `held_team.py`, `held_day.py` (one sentence), `punch_fix.py`, `portal.js`, `panels.css`, tests |
| `alvoraa_portal/hooks.py` | **No** | No new hook. `enforce_monthly_limit` and `punch_fix.validate` are already registered on Attendance Request validate |
| `hrms` (stock Attendance Request) | **Read only, no change** | Approval writes one Attendance per day and skips holiday and approved-leave days; refuses the whole request only when every day is skipped (spec G8, read in stock source). `overrides/attendance_request.py` unchanged |
| `hrms/alvoraa_hr_core/access.py` | **Read only** | `permitted_companies`, `permitted_employee_filters`, `employee_in_scope(employee, user)`, `log_refusal`, `refuse` (all proven to exist, `access.py:71, 96, 238, 297, 334`) |
| `erpnext` | No | |
| `alvoraa_goals`, `alvox_compensation` | No (grep of the changed identifiers found no use there; `grep` on `origin/dev`, Python files only) | |
| Frappe core | Used, unchanged | Whitelist (POST), CSRF, `rate_limit`, `Notification Log` helper, permission levels |

**HRMS domains:** attendance (new requests over ranges; approval writes many rows), payroll (a changed day moves pay; salary slip gate), org structure (`reports_to`). Leave: only that approved-leave days are skipped. Appraisals, goals, compensation, learning: no.

### Where the money moves (the one thing I want read twice)

`refuse_slip_while_unconfirmed` and `before_payroll` read `_unconfirmed_filters()` (`alvoraa_needs_confirm = 1`, `punch_fix.py:1091-1107`, proven). Today a manager's plain status request at a company with Confirm on gets `alvoraa_needs_confirm = 1` (`_own_the_confirm_fields`, proven) and so **holds the salary slip until the employee confirms**. D-2 sets it to 0, so a manager's status fix **no longer holds a slip**. That is Surbhi's decision, and it removes a dead end for staff with no login. It also means nothing else stops payroll with 40 manager requests waiting; that is why AC-121 (the count) exists. Where Confirm is off (DTC and Grace per memory, **not re-checked on any site**) D-2 changes nothing.

---

## 3 · Every caller of every function I change (grep on `origin/dev`)

Counts are lines or files from `git grep` on `4fa61064`. A "caller" is a call or a registration, not a comment.

| Function / thing | Change | Non-test callers (count) | Tests that touch it |
|---|---|---|---|
| `attendance_correction.raise_for_report` | New refusals (future last day, span, six reasons, paid day, held day, plain overlap sentence) **only when `to_date > from_date`, or when the new send sets one flag** | **4**: Python `held_team._file_one` (`held_team.py:289`); JS `acPfSend` (`portal.js:6846`, holds a time, so it never takes the new path), `acSubmit` (`:7797`, month page), `trSubmit` (`:17722`, Whole team). The other grep hits in `attendance_correction.py` and `portal.js` are comments | **10 test files** name it (`test_attendance_correction`, `test_held_day_085`, `test_held_team_086`, `_086_proof`, `test_punch_fix_087`, `_release2_qa`, `test_security_alv411_412`, `portal_correction_test.js`, `portal_punchfix_release2_test.js`) |
| (same) why single-day callers are untouched | Both forms send one day today (UX read; I read the function names only). The held-time path cannot be a range (`_held_request_fields` refuses a range, `attendance_correction.py:1264-1283`, proven) | | A regression test "one day with Other is accepted exactly as today" (AC-16) |
| `punch_fix._own_the_confirm_fields` | One extra condition beside `manager_adds` | **1** (`punch_fix.py:510`, inside `validate`) | `test_confirm_switch_alv430` (4 calls), `test_punch_fix_087` (1), `test_register_notice_088` (comment) |
| `punch_fix.day_sheet` | Adds `status_request` (a spanning request filed by someone else). Existing keys and the punch-fix `request` key unchanged | **1 JS reader** (`portal.js`, 2 lines mention it); Python callers: none outside tests | 5 test files (`test_punch_fix_087`, `_087_proof`, `test_punch_fix_simplify`, `test_one_rule_alv355`, JS tests) |
| `punch_fix.before_payroll` | Adds one key, `manager_waiting` (AC-121) | **1 JS reader** (`acPrepay`, `portal.js:7008`) | `test_punch_fix_087` family; I add one |
| `held_day.enforce_monthly_limit` | A second sentence when the filer is not the employee | **1 registration** (`hooks.py`) | The employee's sentence is pinned in `test_punch_fix_simplify_qa.py:237` and `portal_correction_test.js:776-781`; **I leave that sentence exactly as is**, so they stay green |
| `attendance_correction.to_review` | Adds the employee's query to a card, for HR-scope callers only | **1 JS reader** (`acReviewQueue`, `portal.js:7952`); `inbox_api` does **not** call it | not located: `test_attendance_correction.py` is the likely home (not checked) |
| `attendance_correction.my_requests`, `_my_requests_between` | Cut the "One of N sent together." line before it reaches the employee (AC-80) | `_my_requests_between`: `month` (`:617`); `my_requests`: JS only | `test_decided_as_045` calls `_shape` and `request_fields()` (3 uses); I do not change either |
| `register_notice` | **Not changed.** Reads only punch fixes (`register_notice.py:225-255`, proven: rows with no time and no set-aside are skipped) and does not read the dispute fields | | Added pin: the marker string never reaches it (AC-118a) |
| `request_fields()` / `_shape` | **Not changed.** The dispute fields stay out of every list | 4 / 9 | |
| `team_days`, `held_days`, `send_held`, `_open_filters`, `_team` | **Not changed** (new calls sit beside them and reuse `_team`, `_refusal_of`, `_undo_row`) | | `test_held_team_086.py:409-410` pins `send_held` at 30 an hour, POST |
| `field_app_limits._limited` | Not changed; used with 10 / 3600 | | AC-68 pins both numbers |

---

## 4 · The approach, file by file, with the rung

All paths are under `alvoraa_portal/alvoraa_portal/`. Names of new functions are mine; the spec leaves them to the engineer.

| # | File | What | Rung, and what cheaper rungs failed |
|---|---|---|---|
| 1 | `attendance_correction.py` | **`_range_rules(subject, from_date, to_date, reason, half_day)`** (new, about 40 lines, pure reads) called from `raise_for_report` after the existing date checks. Refuses: last day after today; span over 7 days; reason not one of the six; `half_day`; any day on a submitted Salary Slip (**one** overlap query, not seven: `start_date <= to_date and end_date >= from_date`; names the first day inside); a Held day inside (`status = Held`, `docstatus = 1`, one query); any overlapping request with docstatus below 2, with a plain sentence that says waiting versus already decided (one query; answers Q3 and AC-20/21). Runs when `to_date > from_date`, **or** when `frappe.flags.alvoraa_bulk_row` is set by the new send (so a one-day M2 row gets the same strict rules; the flag is the same device 087 uses for `punch_fix_replaces`). The file keeps `ignore_permissions` count at **0** (pinned by `test_portal_security_010.py:778`) | **4.** Rung 2 rejected: no setting caps a range or checks a slip. Rejected: three inline blocks (they would drift, and the M2 send needs the same rules) |
| 2 | `attendance_correction.py` | `my_requests` and `_my_requests_between` drop the line "One of N sent together." from `explanation` (AC-80). `to_review` adds the employee's query, as one separate `get_all` on the three dispute fields, **only when the caller is in HR scope** (the second value `review_queue_filters` already returns). A non-HR reviewer (a Shift Supervisor with the submit right) and the filing manager get nothing | **4**, about 25 lines. Not in `request_fields()` on purpose: that list also feeds the employee's and manager's lists |
| 3 | `held_team.py` | **`bulk_days(from_date, to_date, start=0)`** (GET, no cache): Active direct reports (`_team()`) with at least one `Absent`, `docstatus = 1` day in the range; waiting-overlap test (`from_date <= to and to_date >= from`, Declined and Withdrawn excluded); held count; person ids, names, dates only. **`send_bulk(rows)`** (`@frappe.whitelist(methods=["POST"])`, `@_limited(SELF_KEY, "user", limit=10, window=3600, ...)`): copy of `send_held`'s loop. 50 rows max, five keys per row, sorted by person, scope per row (`NOT_YOURS`, `access.log_refusal`), lock on the person's first Absent day row (`punch_fix.day_row(for_update=True)`), then a **plain** duplicate read, then `raise_for_report` with the bulk flag; one commit per row, `_undo_row`, deadlock stops the loop and keeps earlier rows, one Error Log entry per call and only on a fault. "One of N sent together." is added after a blank line, before the stamp (the stamp is added inside `raise_for_report`). Docstring ("Two calls and nothing else") is rewritten | **4.** Rejected: `team_days` in the browser (HR-wide scope for a caller with the submit right, no request information); a loop in the browser (rate limit, half-done state, no lock); a new file (it would import three private helpers from `held_team.py`; one more file for no gain) |
| 4 | `held_day.py` | `enforce_monthly_limit`: when `session.user` is not the employee's login (a manager filing), the refusal reads "{Name} has used the {n} requests a month the organisation allows, so this one cannot be sent. Ask HR to file it." Counting is **unchanged** (Surbhi, Q1). The employee's own sentence stays word for word | **4**, 3 lines. Needs the wording yes (Q4) |
| 5 | `punch_fix.py` | `_own_the_confirm_fields`: one more term beside `manager_adds`: filer is not the employee, not HR, no time, no set-aside, `half_day` 0, reason in the six. Needs the six reasons as one constant shared with `_range_rules` | **4**, 6 lines |
| 6 | `punch_fix.py` | `day_sheet`: after the existing punch-fix loop, one more `get_all` on requests that **span** the date (`from_date <= date <= to_date`), docstatus below 2, `owner` not the employee, not a punch fix; returns a new `status_request` block (who sent it, range, state, what it becomes, HR's date, the salary-slip flag from AC-84/85, `can_ask_hr`). The existing `request` block is not touched, so its 5 test files and JS readers keep working | **4**, +1 query. Rejected: widening the existing loop (it feeds punch-fix-only screens, and its `from_date == date` filter is relied on) |
| 7 | `punch_fix.py` | **`ask_hr(name, text)`** (POST, new, beside `confirm`): checks in order that the caller is the request's employee, not its owner, a request someone else filed, not a punch fix, not HR-filed, Waiting or Approved, not asked before, text 1 to 500 chars. Writes the three dispute fields with `db_set` exactly as `confirm` does (those fields are server-owned, `punch_fix.py:60-64`, so a client cannot set them). Changes no state. One `security.log` line with request and employee ids, no text. One bell per HR user in scope through Frappe's own `enqueue_create_notification` (it inserts with `ignore_permissions` inside Frappe, not in our code, so no new app-level bypass; `frappe/desk/doctype/notification_log/notification_log.py:132`, proven in v16.35.0). **Storage is blocked on item 1 of section 9** | **4.** Rejected: `confirm()` (punch fixes only, and for a waiting request it **declines** it, `punch_fix.py:1368-1425`); a Comment (the filing manager reads it in the timeline); a new field (new schema) |
| 8 | `punch_fix.py` | `before_payroll` returns `manager_waiting`: count of Waiting, manager-filed requests whose days overlap **this calendar month**, for the HR caller's `scoped` employees (the list that function already builds). "Manager-filed" = owner is not the employee and not HR (`held_day._filed_by_hr`, evaluated once per distinct owner, not per row). Nothing about slips changes | **4**, about 20 lines. Home for AC-121: the card HR already sees before payroll (`acPrepay`). `to_review` returns a plain list that a page reads as a list (its docstring), so adding a key there would break it |
| 9 | `public/js/ess/portal.js` | Last-day box and "Covers N days" lines on `acSubmit`'s form and `trSubmit`'s form (month page and Whole team); the several-people view (list, per-person box, copy checkbox, bar, confirm, banners, offline and lost-answer states); the Held pointer; the employee's block and text link on the request card and day sheet; the one-box form; the HR card day count and query line; the `acPrepay` count line | **4.** Page weight: baseline **1,429,821 bytes** raw (`git show origin/dev:... | wc -c`, proven). Budget 25 KB raw, 8 KB gzipped (OPS-8, AC-103), measured and reported at build |
| 10 | `public/css/ess/panels.css` | New classes for the view; no inline style | 4 |
| 11 | Tests | New `tests/test_bulk_fix_096.py` (refusals each written to fail first, scope, replay, lock, logs, private query, caller counts); additions in `test_punch_fix_simplify.py` or `test_confirm_switch_alv430.py` for D-2; DOM tests beside `portal_correction_test.js` (payload keys, no select-all, no storage, link not button, no Confirm text); pin that the send's limit is `(SELF_KEY, "user", 10, 3600)` and `send_held`'s stays 30 | |

**Not touched, on purpose:** `hooks.py`, `register_notice.py`, `overrides/attendance_request.py`, `request_fields()`, any DocType or fixture, `field_app_limits.py`, `patches.txt`.

---

## 5 · The engineer questions, answered from the code

| Q | Answer | Label |
|---|---|---|
| **Q3** Declined drafts and stock overlap | **Refused today for an ordinary status request.** Decline leaves docstatus 0 (`attendance_correction.py:2095-2121`; the 175-185 comment explains why), stock overlap refuses `docstatus < 2` (stock `validate_request_overlap`), and only punch fixes are relaxed (`overrides/attendance_request.py`). So a range over a declined day is refused, like a single-day request for it. Stock also filters by `shift` when one is set, so two different shifts for the same person could pass stock but my pre-check would not; rare, same one-waiting-per-person-day rule (SEC-7) | proven by reading; **needs a test** to confirm the outcome (AC-21) |
| **Q5** Undo after approval | `undo_change` requires `is_punch_fix(doc)` (`punch_fix.py:1298`), so there is **no undo for a status request**. The plan stands: HR reads the query and cancels from the Desk. What cancel leaves on the Attendance rows is AC-105, unproven | proven (no undo); cancel effect **needs a test** |
| **Q6** HR bulk approve | I found none: `git grep` for `approve all`, `decide_many`, `bulk_decide`, `approveAll` in the portal's Python and `portal.js` returned nothing, and `acReviewQueue` draws one card per request with its own buttons. Search was five names, **not exhaustive** | proven for those names; not exhaustive |
| **Q11a** Day sheet shows a spanning request | **No.** The request branch needs `is_punch_fix(r)` and a `from_date == date` filter (`punch_fix.py:855-895`). A status range is invisible there. Item 6 fixes it. The month list already paints a range on every covered day (`attendance_correction.py:617-626`) | proven |
| **Q11b** HR card reads the dispute fields for a no-time request | **No.** `card()` and `card_context` run only for punch fixes (`rows = [r for r in rows if r.get("punch_fix")]`, `punch_fix.py:959`). A status request is drawn by the plain branch of `acReviewQueue` (`portal.js:7955-7975`), which shows range, reason and `explanation` and nothing from the dispute fields. Item 2 adds them. The plain card already prints the range through `acReqDay`, so only the day count is new | proven |
| **Q11c** Skip-level manager reads `explanation` | Not by Frappe permission: `manager_scope` grants Attendance Request through one User Permission per **direct** report (`raise_for_report` comment, `attendance_correction.py:~2495`). The skip-level manager reads the **month** screen as today (`_subject` allows the line) and that screen would show the request without the batch line (item 2) | inferred; **needs a test** (AC-118b) |
| **Q12** Who is "HR in scope" for the bell | No ready recipient list. Smallest that is correct: users with the role HR Manager or HR User (enabled), for whom `access.employee_in_scope(employee, user)` is true, **minus the filing manager and the employee**. One role query and one scope check per candidate (a handful). System Manager is left out (the spec says HR Manager and HR User) | proven helpers; behaviour **needs a test** (AC-116: 3 in scope, 2 out = exactly 3 bells) |
| **Q13** Can the filing manager read the three dispute fields | **Yes, expected** (section 1, item 1). The Frappe rule is proven; that the manager has read permission on a request filed for their report is the spec's own statement (section 6) and `manager_scope`'s design, not re-proven here. The same hole **already exists for 087's "Not right" reason**, which a filing manager could read the same way. I did not look for it elsewhere | rule proven; reach **needs the AC-118b test, written first** |

---

## 6 · Persona impact

| Persona | What changes |
|---|---|
| **Line manager** | New: a last-day box, one request for up to 7 days; a several-people view (up to 50 people, 10 sends an hour); refusals for a future day, a paid month, a held day, a lowering reason. No Confirm wait. Cannot edit or delete a request after filing (086, unchanged). Never sees an employee's query |
| **HR Manager / HR User** | Decide each request as today. The card gains the day count, "One of N sent together." and the employee's query. A count of waiting manager requests for this month on the before-payroll card. One bell when an employee asks a question. No bulk approve. Their queue can grow by up to 500 requests an hour per manager at worst (OPS-3, accepted as a count) |
| **Employee** | Sees each manager-filed change on the request card and on every covered day, what it becomes, who sent it. Can send HR one private question. **Never sees how many others were in the batch** (card and day sheet; see residual risk below). No Confirm for a manager's status fix. An employee with no login is told nothing (Surbhi's accepted risk, C1) |
| **CXO** | Nothing new. No count per manager anywhere (AC-98). If a CXO holds System Manager they read as HR for decisions; they are **not** a bell recipient by my reading of the spec |
| **Frontline supervisor on a shared phone** | 360 px, 44 px targets, Hindi (machine drafts), nothing kept on the handset (AC-40, 101) |

---

## 7 · The seven dimensions, before and after (re-assessed against the code in section 4, not the idea)

| Dimension | Verdict | Why |
|---|---|---|
| **Performance** | **degrades slightly** | A 50-person send is one blocking request: about 5 queries and 1 commit per person plus the validate hooks and a realtime publish per insert (stock `on_update`). Estimate 1 to 3 s, **not measured**; budget 300 queries, 2 s (AC-65). The new list is about 4 bounded queries. The page grows by up to 25 KB. **Mitigation:** caps are on the server (50, 7 days, 10 sends an hour); no cache, queue or index added; if the dev-copy timing is over 2 s the cap drops (configuration). The 50-person timing is a **gate before push** (Q9), not a promise |
| **Security** | **improves** on the existing door, **with one open risk** | Today's door has no future-day, span, reason, paid-day or held-day guard on a range. All come in, enforced on the server for the screen and for a direct call. New write surface is two POST calls, scope checked per row. **The open risk is Q13**: until item 1 is decided the query is not private |
| **Reliability** | **improves** | Held-in-range now refuses at filing instead of at approval (HR no longer has to decline an unapprovable request); a manager's status fix no longer holds a salary slip behind a Confirm nobody can give. Partial sends are by design: each row commits alone, and the answer says which went. A lost answer is read back, never resent. A deadlock stops the loop and keeps earlier rows |
| **Scalability** | **neutral** | One request per person, never one per day (350 person-days stay 50 rows). Month-end load lands on HR's queue and is only counted (AC-121). A team over 285 people no longer hits `team_days`' 2,000-row cut because the new read does not use it. Sequential commits mean two big sends from two managers wait on each other only on the same person's day row |
| **Maintainability** | **degrades slightly** | `portal.js` grows (1.43 MB to about 1.45 MB), `raise_for_report` gains a flag-driven branch, and `held_team.py` gets a second bulk pattern. **Mitigation:** one shared rules function and one six-reasons constant; per-AC "fails first" tests; the send is a deliberate copy of `send_held`'s loop rather than a new abstraction (a third use would be the time to extract) |
| **Data integrity** | **neutral** | No new stored data, copy or cache. Duplicate protection is stock overlap + a pre-check + the day-row lock + a plain read (the 086 order, **no locking read on Attendance Request**, which has no `employee` index). Two known edges: cancelling an approved range probably leaves **no record** for the day, not "Absent" (AC-105, unproven); "One of N" counts rows sent, not rows filed (Q8) |
| **Compliance / privacy** | **improves, with named residuals** | The employee now sees what was filed in their name (PRIV-4); minimisation kept (no new field in the base plan); the free text goes nowhere new (PRIV-2, tested with a marker string). **Residuals:** (a) no-login employees see nothing (accepted, C1; counsel not asked); (b) the batch-size line **still sits in `explanation`**, so an employee who opens their request through REST or the Desk, not the portal, can read "One of 11" (inferred; the spec asks for the portal card and day sheet only, AC-80); (c) Q13 |

---

## 8 · How each SEC, PRIV, OPS item and AC-121 will be met

| Item | Mechanism (and the line of code or test that makes it real) |
|---|---|
| **SEC-1** scope | `_team()` before any row; per-row `employee in team`; fixed sentence, no name; `access.log_refusal`. List reads `_team()`, never `team_days`. Test: the seven-kinds-of-person send (AC-55); repeat as submit-right-no-HR and as HR User |
| **SEC-2** range | `_range_rules`: last day not after today, span at most 7, `to >= from` (exists), window on `from_date` (exists). Direct-POST tests; remove each check and watch its test fail |
| **SEC-3** shape | Six reasons, no `half_day`, rows take five keys only, 50 cap, one person once, blank-line collapse, 500 chars, no tick-all |
| **SEC-4** paid day | `_range_rules`, one overlap query on submitted slips; ranges and every M2 row (Surbhi, Q2); single-day M1 unchanged |
| **SEC-5** approval never lowers | Proved by test (AC-19): one range with each kind of day, read each Attendance row before and after. No code unless the test shows stock writes a holiday as Present; then the range is refused before filing |
| **SEC-6** POST, login, CSRF, limit, no cache | `@frappe.whitelist(methods=["POST"])`, no `allow_guest`, `_limited(..., 10, 3600)`; real-HTTP tests; grep for no cache decorator. The read is GET-safe (dates only, no names in the URL) and uncached |
| **SEC-7** replay and double send | Pre-check + stock overlap + day-row lock + plain re-read. Same payload twice, two threads, and a lost answer all tested. **M1 (one person) gets no lock**, as today; its button disables on press. **Intentional trade-off** (an M1 double tap from two tabs is caught by stock overlap, not a lock) |
| **SEC-8** D-2 | The one term in `_own_the_confirm_fields`; the client can never set the field (server-owned, proven). Gate: ships to a Confirm-ON company only after C1, which Surbhi answered |
| **SEC-9** rebuild a year later | Everything is on the request: owner, creation, stamp, range, "One of N", words, reviewer, `needs_confirm = 0`, and the query by/on/words. **Under the ToDo option the query part is not on the request** (section 9) |
| **PRIV-1** minimum | Five keys per row; nothing in `localStorage`/`sessionStorage`; DOM tests |
| **PRIV-2** free text goes nowhere new | One Error Log entry only on a fault, with counts, manager id, fault class. No reason, name, date list. Bell carries no text. Marker-string test across log files, Error Log, Email Queue, Notification Log, the response |
| **PRIV-3** who sees the batch | List response has a fixed key list (AC-28). Employee card and day sheet cut the line. HR sees it |
| **PRIV-4** employee sees it on every day | Item 6 (`day_sheet` spans). Test: open each of 5 days |
| **PRIV-5** | **Not built** (Surbhi's C1) |
| **OPS-1, 14, 16** caps | Server: 7 days, 50 rows, 51 refuses the whole send before any row is filed |
| **OPS-2** rollback | Code-only (unless item 1 option A); rollback = redeploy the previous tag; waiting requests stay for HR |
| **OPS-3** | **Adopted as a count** (Surbhi): AC-121 via `before_payroll`. Definition below |
| **OPS-5, 15** | 10 an hour, 50 a send, so 500 a hour at most; `send_held` stays 30; both pinned |
| **OPS-6, 23** index | No index. `EXPLAIN` only if the 50-person timing misses 2 s |
| **OPS-8** page weight | Measured at build against 1,429,821 raw / 383,077 gzipped |
| **OPS-9** read endpoint | The brief was wrong; one new small read (spec G4) |
| **OPS-10, 11** no cache, never public | No decorator; `Cache-Control` not touched; POST for writes; no name in a URL |
| **OPS-12, 17, 18** time, queries, timeouts | Measure on a dev copy (gate, Q9). Keep gunicorn 120 s and nginx 120 s (live nginx **not checked**) |
| **OPS-19** notification fan-out | Gate: read the dev site's Notification list and Email Queue first, with Surbhi's word (Q9). The code sends **no** email and one bell per HR user only on a query |
| **OPS-20** Error Log shape | Title "Bulk attendance fix send: a fault"; message = manager id, counts, first fault class |
| **OPS-21, 22** monitoring, rollback | Existing Error Log + the weekly count; release not inside payroll window |
| **AC-121** count | `before_payroll(month=None)` adds `manager_waiting`. **Definition [ASSUMPTION]: "current pay period" is the calendar month of today**, the convention `before_payroll` already uses (`get_first_day(month or nowdate())`, `punch_fix.py:1236`); I found no pay-period helper in the portal (grep of `def .*period`, none for payroll). Count = docstatus 0, state Waiting, owner is a manager (not the employee, not HR), days overlap the month, employee in this HR caller's scope (`ac._scope_conditions()`), non-HR callers refused as today. **Nothing blocks a slip.** The card shows the line even when the list under it is empty (a small change to `acPrepay`, which today hides itself with no rows). The designer confirms the place before it is built |

---

## 9 · Decisions I need from Surbhi

| # | Decision | My recommendation | Blocks |
|---|---|---|---|
| **1** | **How is the employee's query kept private from the filing manager (Q13)?** (A) Raise the three 087 dispute fields to a higher permission level and give HR Manager, HR User and System Manager read rights at that level. Frappe-native. It also closes the same hole in 087's "Not right" reason. It is a schema change (field properties plus permission rows), needs a migrate on every site, and breaks the "code only, no migration" promise (OPS-22). (B) Keep the words in a ToDo given to each HR user in scope (no migration; only they and System Managers read a ToDo). The request would then carry **no** trace of the query, so AC-119 (audit from the request alone) is weaker and HR's card reads the ToDo. (C) Do nothing and accept that the manager can read it: fails Surbhi's own "private to HR". | **A**, if she accepts a migrate on release; **B** if she wants code-only | US-13 only. I write the 10-line proof first and show her the result |
| 2 | Q3: a manager cannot re-file over a day HR declined (and neither can an employee, today). Leave it with a plain sentence ("HR already declined a request for 12 Nov. Ask HR to file it."), or let a manager's range ignore Declined and Withdrawn drafts (one extra condition in 087's override, which then also needs a test of its own)? | Leave it; the sentence is the default in this plan | Nothing |
| 3 | AC-121: is "this calendar month" the right period for the count, and may it sit on the before-payroll card (shown even with no rows)? | Yes to both; designer to confirm | The HR line only |
| 4 | Q4: the three new sentences, and AC-22's manager-addressed limit sentence | As the spec proposes | Those strings only |
| 5 | Q7 (Work From Home over a Present day), Q8 ("One of N" counts rows sent), Q9 (read-only dev checks and a 50-person timing) | Q9 is a gate before push, not before build | Q9 gates the review |

---

## 10 · Side-effects and hooks I expect

| Thing | Effect | Handled how |
|---|---|---|
| Cache | **None added.** Existing: Company limit via `get_cached_value` (read only) | No invalidation needed |
| Rate-limit bucket | New Redis key per user for the new call; Frappe's key includes the method path, so it is separate from `send_held` (086 proved it; **not re-proven here**) | Test pins both numbers |
| Validate hooks per row | `enforce_monthly_limit`, `punch_fix.validate`, stock validate run on every insert, so each M2 row pays for them | Inside the 300-query estimate; measured at the gate |
| Realtime | Stock `on_update` publishes a refresh per insert (spec G14, read) | Up to 50 events; harmless, but **not measured** |
| D-2 and the slip gate | A manager's status fix stops holding the slip; `home_rows` and `unconfirmed_changes` no longer list it | Intended. Test: at a Confirm-ON company, the slip is not held |
| `confirm()` on a manager's status request | Nothing in the UI offers it, but the call still exists. For a Waiting request `confirm(ok=0)` **declines** it (`punch_fix.py:1409-1415`) | I do not change `confirm`. The employee screen offers only the new link. Noted so the reviewer sees it |
| Stock on_cancel | Cancelling an approved range cancels linked Attendance rows | AC-105 test; result to Surbhi |
| `security.log` | Refusals written there are not reliable on every site (ALV-391, per memory, **not checked**) | The request is the audit record, not the log |
| Notification | Frappe's helper runs as a background job after commit. In a test run it is synchronous (`enqueue_after_commit=not frappe.in_test`, proven in v16.35.0) | If the worker is down the bell is late; the query is still on HR's card |
| Whitelisted-function scanners | 63 test files mention `whitelist`; I did not read them all | Run `test_portal_security_010`, `test_field_app_step6_013`, `check_app_integrity.py` before any commit (memory: run-tests misses what CI rejects) |

---

## 11 · Parallel-work check

| Files I will change | Hot file? | Who else is in them | Plan |
|---|---|---|---|
| `attendance_correction.py`, `punch_fix.py`, `held_team.py`, `held_day.py` | Yes, all four changed in the last 7 days (ALV-502, ALV-490 r2: 15 commits, last 1 Dec) | `git log origin/dev --since='7 days ago'` shows only shipped work. Work board: no live row for them. Worktrees: `alv-punchfix-simplify` and `alv-punchfix-r2` hold **no commits that are not on `origin/dev`** (`git log origin/dev..slice/...` empty for both). **Untracked** `docs/slices/alv-punchfix-simplify/` files in the shared checkout are a spec for more work in `punch_fix.py`; **I do not know whether that is queued** | **Ask Surbhi** whether anyone is about to build in `punch_fix.py` / `portal.js`. Otherwise: **sequence**: rebase on `origin/dev` before each commit; my `punch_fix.py` edits are four small hunks (one condition, one block in `day_sheet`, one new function, one key in `before_payroll`) so a conflict stays small |
| `portal.js` (1.43 MB) | Yes (hot, 16 commits in 7 days) | Same | New functions use a new prefix (for example `bk*`) and sit together, so my hunks do not interleave with the existing `ac*` and `hdl*` blocks. Touch only `acSubmit`, `trSubmit` and the card functions I name |
| `held_day.py` | No (one sentence) | | |
| `panels.css`, tests | No | | |
| `hooks.py`, `patches.txt`, DocType JSON | **Not touched** | | |

**Pin tests so a bad merge fails CI:** a test that names each feature: the D-2 condition, the six reasons, the 10-an-hour limit, the span and paid-day refusals, the "One of N" cut on the employee side, the query privacy marker. Each written to fail first.

---

## 12 · Where I build, and how the slice docs get there

- **Worktree:** `/Users/mac/hr-app/.claude/worktrees/096-manager-bulk-attendance-fixes`, branch `slice/096-manager-bulk-attendance-fixes`, created with `git worktree add .claude/worktrees/096-manager-bulk-attendance-fixes -b slice/096-manager-bulk-attendance-fixes origin/dev` **after a fresh `git fetch origin dev`** (base today `4fa61064`). I have **not** created it: this task was analysis only. `git ls-tree origin/dev docs/slices/` has no `096` entry, so there is no clash.
- **The uncommitted docs** (15 files, about 640 KB, untracked in the shared checkout): copy the folder **once** into the worktree's `docs/slices/096-manager-bulk-attendance-fixes/` (a copy of untracked notes, not a code sync, so it does not break the "never copy files to sync anything" rule), and commit them there as the first commit of the slice branch. From then on the **worktree copy is the live one**; I will say so in the work board row. I will **not** delete or edit the shared-checkout copy. Anything someone adds to that copy afterwards must be copied across by hand; I will list the folder's file times at the start of the build so a change is seen.
- **Bench:** `hrlocal-bench` mounts the shared checkout and cannot test a branch (memory). I will build my own stack (`alv096-bench`, `-db`, `-redis`) and its own site, as the usage rules say. `alv573-*` is another session's stack: I only read from it, and I did not change anything in it. **I will stop my containers when I finish.**
- **Work board:** add a row after approval (files, worktree, bench in use).

---

## 13 · Order of the build

1. **First test, before any other code:** can the filing manager read the dispute fields (Q13)? Write it, run it, show Surbhi (decision 1).
2. Server: `_range_rules` and its refusals (US-2). Each refusal's test written first and broken once (commit first, then break, then restore).
3. `bulk_days` and `send_bulk` (US-3, US-6).
4. D-2 (US-8). `day_sheet` and the cut of the batch line (US-9 server half).
5. Screens: forms (US-1), several-people view (US-4, 5, 7), employee block (US-9), HR card and count (US-10, AC-121).
6. `ask_hr` and its storage, once decision 1 is made (US-13).
7. Must-not and phone tests (US-11, 12). Measure the 50-person send and the page weight on a dev copy (the gate).

Tests: only the modules I touch and their direct neighbours, one run at a time, on my own site; the full suite runs in CI, not on the Docker VM (7.75 GB, memory). `integrity-check` script before any commit.

---

## 14 · Subtract pass

I read this plan once more asking only "what can go and still meet the requirement?"

**Removed from my own first draft:**
- a new `bulk_fix.py` file (the code sits in `held_team.py`, which already has the scope helper, the lock and the undo);
- a second rate limit on `ask_hr` (one query per request already bounds it, as the spec says);
- an app-level Notification Log insert with `ignore_permissions` (Frappe's own helper does it, so no new bypass and no new ceiling row);
- a lock on M1 (it has none today, and stock overlap covers the double tap);
- a read of `team_days` by the new list (the reasons are in section 4, row 3);
- a new key on `to_review` for AC-121 (it returns a plain list a page reads as a list; `before_payroll` already has the right scope and month);
- widening `day_sheet`'s existing `request` block (a separate `status_request` leaves five test files and the punch-fix screens alone);
- seven per-day paid-day lookups (one overlap query);
- a cache, queue, index, patch, setting or flag (none is needed by any AC).

**Kept though I looked at deleting it:** the single `frappe.flags.alvoraa_bulk_row` (without it a one-day M2 row would skip the six-reason and paid-day rules, which SEC-3 and SEC-4 say apply to every M2 row).

**Cannot go:** the three server refusals Surbhi approved, the scope check per row, the employee's block and link (her C1), the HR count (her OPS-3).

---

## 15 · What I did not check

- Whether `hrlocal-bench`, dev or production run the same Frappe as v16.35.0 (another session's container).
- Live holiday-list handling for a shift-specific list (AC-19), joiners (E2) and the cancel effect (E11/AC-105): all need tests.
- Notification records and the Email Queue on any site (OPS-19; needs Surbhi's word).
- Live nginx, the 50-person timing, the query count, the page weight after build.
- `hi.csv` and translation registration for the new strings: not looked at.
- Which test module holds `to_review` tests.
- Whether the shared-checkout copy of the slice docs changes while I build.
- The HR card's query line and the bell are **not drawn in any prototype**; the designer must draw them before US-13's HR half is built (spec section 17, named gap).

**Verdict: ready to build on approval. Items 1 to 3 in section 9 are the ones I want answered; none blocks the server work in steps 2 to 5.**

---

## Surbhi's decisions at the strategy gate (4 Dec 2026)

- **Strategy: approved.** This approves building on the local instance only. It does not approve a push or a deploy.
- **Q13, keeping the query private: (B), a to-do note for each HR user in scope.** This is DevOps' recommendation (07 §4). It is code only, with no migrate and no permlevel or DocPerm change. A test must prove that the filing manager reads zero of these notes, through the REST API and through the Desk. The weaker audit trail is accepted as temporary debt. The existing "Not right" leak in 087 is not fixed in this slice; it is a later, separate change.
- **Q3: a Declined request still blocks an overlapping one.** This is stock behaviour. The refusal must be a plain sentence naming the day.
- **AC-121: count this calendar month,** shown on HR's existing before-payroll card.
- **Still open (defaults to build with; Surbhi sees them at the report):**
  - Q4: draft the three new sentences.
  - Q7: Work From Home is allowed over a Present day, as stock does.
  - Q8: "One of N" counts rows sent.
  - Q9: the read-only dev checks are not approved yet. They gate the review.
