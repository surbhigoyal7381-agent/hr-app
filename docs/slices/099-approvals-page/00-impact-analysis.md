---
slice: 099-approvals-page
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-06
step: /slice-build step 1 (impact analysis and strategy only; no code written)
tier: 1 (who may decide what; leave, expense and shift decisions that move pay; a permission narrowing)
---

# 099 · Approvals page: impact analysis and strategy

**Read from:** worktree `/Users/mac/hr-app/.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`, HEAD `3a36d13a` (the slice documents) on top of `origin/dev` `a9be6d8f` (ALV-594). I fetched `origin/dev` again: nothing newer (proven: `git log HEAD..origin/dev` empty). No incoming commits to report.
**Not run:** no bench command, no test, no write. Code was only read.
**Labels:** **Proven** = I read it in this worktree. **Inferred** = drawn from reading, not run. **Not checked** = said so.

## 0 · Bad news first

1. **A cold reload on `#approvals` will drop an HR person to Home, unless we fix it.** The router (`routeFromAddress`, `portal.js:4806`) shows a panel only if its nav item is already visible (`mayOpenPanel`, `:4798`). It waits for two answers (`get_portal_context`, `get_available_features`, `routeWhenReady` `:4833`). The Approvals item can only be revealed by a number from `get_nav_counts` or `get_inbox`. The bell asks for `get_nav_counts` **1.5 seconds** after load (`setTimeout(ntBellBoot, 1500)`, `:21924`). So the route is decided before the item exists, and it also rewrites the address to `#home`. **Proven by reading.** The spec's ACs do not cover it (AC-6 covers only the employee). I add a fix and an AC (section 8, F1).
2. **"Balance after" would hit Home and Notifications too, unless it is switched on only for the Approvals page.** `get_inbox` is also called by Home (`portal.js:8308`) and Notifications (`:8813`) with no argument. The spec puts the balance in the leave part's `rows_fn`, so each of those calls would do up to 50 balance lookups. `get_leave_balance_on` runs `validate_leave_access` plus several ledger reads per call (**proven** in `leave_application.py:1049-1087` and `:1596`). It would also break the existing test `test_more_rows_do_not_mean_more_queries` (`test_inbox_parts_042.py`). I recommend: **the balance is worked out only when the caller passes `rows_per_part`** (section 8, F2). That is a small deviation from the spec's AC-27 and AC-38 wording.
3. **"Already approved by <name>" for ALL kinds has no acceptance criteria.** The spec's section 22 limits it to shift requests (Q10 default). Surbhi's later answer says all kinds. The BA must add ACs before I build the leave, expense and attendance parts (section 8, F6).
4. **Four existing tests must be changed on purpose,** not by accident (section 8, F3).
5. **Two sets of numbers do not exist yet:** query count and milliseconds for `get_inbox` with 5 balances, and for `get_nav_counts` as HR on DTC-sized data (AC-25, AC-67, AC-68). Release gates, not guesses.

## 1 · Rung on the cost ladder, and why the cheaper rungs fail

**Rung 4: customisation** (a new panel, two nav items, one new row key per part, one optional argument, one boolean, one narrowing) **plus one small piece of new code**: `hr_api.decide_shift_request`. Nothing is a new DocType, field, setting, patch, app, cache, timer or job.

| Cheaper rung | Why it fails |
|---|---|
| Already there | The Inbox and the bell exist (`inbox_api.get_inbox`, `get_nav_counts`), and I reuse both. But no screen decides a shift request, none shows a leave balance, and employees can open Notifications. Surbhi asked for a separate HR/manager page. |
| Configuration | Renaming "Notifications" still shows it to employees and cannot decide attendance fixes. |
| Reuse the decide endpoints for shift | None exists. Frappe lets any HR User submit any Shift Request (role grant; `shift_request.json` permissions: Employee create/read/write; HR Manager and HR User submit — **proven**). A named line manager has submit only through the share `share_doc_with_approver` makes (`hrms/hr/utils.py:800-808`, **proven**). So one wrapper that checks "named approver" is the smallest safe thing. |

## 2 · Cross-module reach

| Module | Touched? | How |
|---|---|---|
| `alvoraa_portal` | Yes, all of it | files in section 7 |
| `hrms` (fork inside this repo, `hrms/hrms/...`) | **Read only** | `get_leave_balance_on` (`leave_application.py:1049`), `validate_leave_access` (`:1596`), `ShiftRequest.on_submit` (`shift_request.py:65-90`), `validate_approver` (`:106`), `validate_status_change` (`:159`), `access.refuse` / `refuse_own_decision` (`access.py:96`, `:109`). No edit. |
| `erpnext` | Read only | Expense Claim through the existing `get_list` and `decide_expense` |
| `alvoraa_goals` | Not touched | goal-update rows come from the existing `goal_updates` part, unchanged |
| `alvox_compensation` / `grace_compensation` | Not touched | not checked beyond "no import from the files I change" (not grepped) |

### Callers of every function I change (grep over this worktree, `.py/.js/.html`, docs excluded)

| Function | Definition | Callers outside tests | Test files that name it |
|---|---|---|---|
| `inbox_api.get_inbox` | `inbox_api.py:1162` | `portal.js:8308` (Home), `:8813` (Notifications), `next-inbox.js:39` | many, see below |
| `inbox_api.get_nav_counts` | `inbox_api.py:1119` | `portal.js:8691` (`ntBellBoot`), `next-frame.js:32` | JS: 4 files (`next_*_test.js`); Python: `test_inbox_parts_042`, `_counts_034`, `_home_076`, `_scale_flatness_044`, `_no_repeat_queries_044` |
| `inbox_api.parts()` | `:1080` | `get_nav_counts`, `get_inbox` only (Python) | `test_inbox_parts_042.py` has 20+ calls |
| `inbox_api.ROW_KEYS` / `row_keys()` | `:112`, `:172` | `Part.rows` `:327` | `test_home_076.py:74` (pins the key set), `test_notices_076.py:282` (pins 7 entries), `test_inbox_parts_042.py:590` |
| `attendance_correction.review_queue_filters` | `:1358` | `inbox_api.py:832`, `attendance_correction.py:2056` (**2 callers**) | 2 test files |
| `attendance_correction.to_review` | `:2042` | `portal.js:7964` (**1 caller**) | 13 test files |
| `attendance_correction.decide` | `:2127` | portal cards (`acDecide`, `acPfDecide` area) | not counted |
| `hr_api.action_leave` | `hr_api.py:1077` | `portal.js:8599`, `:15483`, `:15652`, `:15834`; `next-inbox.js:59` (**5 call sites in 2 files**) | 8 test files |
| `hr_api.decide_expense` | `:2591` | `portal.js:8598` (**1 caller**) | 3 test files |
| `hr_api.submit_shift_request` | `:2910` | `portal.js:13927` (**1 caller**, sends no `company`) | **0 test files**: I add one |
| `portal.js` `NT_SKIP`, `HM_SCREEN`, `HM_KIND`, `ntWorkOwed` | `:8150`, `:8164`, `:8170`, `:8151` | used inside Home/Notifications only (`:8338`, `:8352`, `:8481`, `:8919`, `:8959`) | `portal_notifications_083_test.js` and others (not read) |
| Sidebar order | `frame.html:33-47` | none | `test_nav_consolidation_060.py:61-68` pins `order[2] == "attendance"` |

**The second portal shell.** `next-frame.js` and `next-inbox.js` (page `www/hrms-employee-next.html`) call the same `get_nav_counts`, `get_inbox` and `action_leave`. Their Inbox decides leave through `action_leave` (`next-inbox.js:59`). Whether that page is still used: **not checked**; `hooks.py` routes only `/hrms-employee`. My server changes keep every old key and add keys, so it keeps working. I do not touch `next-*`. The shift count change (past rows leave the count) shows there too.

## 3 · Persona and HRMS domain impact

| Persona | What changes | Must not |
|---|---|---|
| **CXO** (System Manager) | Sees the item only if they hold the submit right on Attendance Request or have something to decide (Q5 default: same gate for all). **Risk (F4):** a CXO's bell counts one per *kind*, and `HM_KIND` has no shift entry, so un-skipping shifts gives a bell number with no row behind it. I add a shift entry to `HM_KIND`. The Approvals badge for a CXO counts rows, not kinds. | See any person's row beyond the existing rule |
| **HR Manager, many companies** | Page lists fixes, leave, expense, goal, shift, policies in scope. Attendance scope as today. | Decide a shift that does not name them (01c Q5, decided) |
| **HR, single-HR tenant (DTC)** | Same page. DTC's Leave Without Pay is decided by HR through `_can_action_leave` (`hr_api.py:1052-1060`), and `balance_after` is `None` for LWP. A DTC paid-leave row can name an approver other than the default, so the balance refusal is reachable and the row shows no balance (inferred). | A balance refusal must not break the list |
| **Manager with direct reports** | Page appears when leave, expense or shift names them, or when they hold the submit right. No attendance group without the right, and `to_review` is not called (AC-16). | Reach a colleague's note through the page |
| **Plain employee** | No item, no badge, typed `#approvals` opens Home. Server refuses `to_review` (PermissionError, `:2050`) and returns 0 in every approval part. | See the page or any row |
| **HR login with no company** | Attendance list becomes empty (SEC-6). Narrowing only. | |

**HRMS domains.** Leave: decided on the row, balance read from the ledger. Attendance: cards moved, rules unchanged. Expense: decided on the row, money posts on approve (cannot be taken back; line shown). Shift: **new write** — approve creates and submits a Shift Assignment (`shift_request.py:65-90`, proven), so **payroll knock-on**: which shift future punches are judged against, the shift's own holiday list (memory: `Shift Type.holiday_list` beats the employee's), and a punch outside the new window has no shift and is lost on rebuild (memory: shiftless punch). Nothing in 099 re-marks days. Only requests starting today or later can be approved, so past marks are untouched; what happens to today's already-marked row is **recorded, not assumed** (AC-82).

## 4 · The seven non-functional dimensions (CLAUDE.md §2), against `nfr-budget.md`

Budget numbers I compare to (read in `nfr-budget.md`): core HR view p95 ≤ 1.5 s; 3G employee surface ≤ 2.5 s with skeleton in 300 ms; whitelisted call p95 ≤ 500 ms; queries per request bounded and the **same for 20 people as for 1,000**; anything over 2 s of work goes to a job.

| Dimension | Verdict | Reason |
|---|---|---|
| **Performance** | **Degrades, bounded; gated on a measurement** | Opening Approvals runs two whole-queue reads for an HR user: the inbox's attendance part (`_part_attendance_fixes.decidable`, `limit_page_length=0`) and `to_review(limit=100)`. Today the Attendance page does one. The bell's `get_nav_counts` still runs once per page load. **Balance adds up to 5 lookups on first open**, each roughly 8-12 statements (inferred from `get_leave_balance_on`: access check, approver lookup, allocation, carry-forward expiry, leaves taken, manual expiry). Inferred 40-60 extra statements, against the existing `BUDGET = 25`. The count is **flat** (capped at 5, then 50 on "See all"), so the "same for twenty as for a thousand" rule holds. Home and Notifications stay unchanged if balance is gated by `rows_per_part` (F2). Payload: 5 rows per group plus 10 attendance cards; nothing large. **Not measured.** Gates: AC-25, AC-67, AC-68. Fallback is the "20+" cap (Surbhi), never a cache. |
| **Security** | **Improves, with one new write route** | Closes: SEC-6 (HR login with no company can read nobody's explanations), SEC-12 (first-name leak on a cancelled leave), ALV-594 already done. Adds: `decide_shift_request` (POST only, named approver only, row lock, raiser refused, no `ignore_permissions`). That route is why this is Tier 1. |
| **Reliability** | **Neutral, one risk named** | Balance fails soft per row. A refused decision shows the server's sentence on the row and the buttons return. A lost network answer uses `mayHaveGone`. **Risk:** `modified_by` may not be the decider for leave and expense (F6). No timer, no job. |
| **Scalability** | **Neutral** | Caps 5 / 10 / 50, one balance lookup per distinct (employee, type, start date). The attendance whole-queue read is not capped (existing; OPS-3, OPS-19). |
| **Maintainability** | **Degrades slightly** | A second place decides the same leave (Home "Pending" sheet `hmLeaveSheet` and the new row; D4 accepted by PM). One more block in a 27,930-line `portal.js`. Offset: moved attendance cards stay one code path; I add one shared "already decided" helper used by four decide calls (the third real use). |
| **Data integrity** | **Improves** | Shift decide takes a row lock; two taps make one Shift Assignment. Company for a shift request is taken from the Employee, never the browser. `action_leave` gets the same lock (F6). No stored count, no cache to go stale. Risk: shift approval changes pay inputs (section 3). |
| **Compliance / privacy** | **Neutral, three small visibility changes, each authorised** | New facts shown: `balance_after` (to the named approver only, PRIV-3); `past_start` boolean; the decider's full name to the entitled caller only (Addendum B). Nothing is added to `get_nav_counts` except one boolean. No reason, name or id goes to a log line or the address. DPDP: purpose is unchanged (approving what names you). |

## 5 · Every SEC, PRIV and OPS item: how it is met, and where

### Security (01c)

| ID | How | File / function |
|---|---|---|
| SEC-1 gate is cosmetic, server is the gate; one boolean | `may_review = bool(attendance_correction._may_review())` added to **both** replies (Q3 default; needs the security engineer's nod). Nav item shows if `approvals_total > 0` (counting only what can be pressed) or `may_review`. Data calls already refuse employees. | `inbox_api.get_nav_counts`, `get_inbox`; `portal.js` nav reveal |
| SEC-2 only approval rows, never `my_requests` | Page draws `APPROVAL_PARTS` + policies only. No new query. | `portal.js` Approvals block |
| SEC-3 decide through existing functions, no `decided_as`, no `ignore_permissions` | Leave `action_leave` (word `reject`), expense `decide_expense` (word `decline`), attendance `decide` with `seen`. The page sends no `decided_as`. Shift uses the new wrapper. | `portal.js`; `hr_api.py` unchanged signatures |
| SEC-4 `action_leave` POST only | **Already done** on dev (`hr_api.py:1076`, ALV-594, proven). 099 adds a gate test: real HTTP GET refused. | test only |
| SEC-5 text only, ids by `data-` | New rows use `textContent`/`gpEsc` and one delegated click handler. No id inside an inline `onclick`. The moved attendance cards use inline `onclick` with escaped ids today (`acReviewQueue`, `:7960-7999`): I re-draw them with the delegated handler on the new page, and keep `acPfCard` as is where it already uses its own handlers (to read when building). Grep gate over the new block. | `portal.js` (`ap*` block) |
| SEC-6 HR with no company gets an empty attendance queue | In `review_queue_filters`, when `permitted_companies(user)` is empty **and** `{"HR Manager","HR User"} & set(frappe.get_roles(user))`, return `filters["employee"] = ["in", []]` and `True`. Non-HR reviewers unchanged. (Existing line `:1393`; the same test `_scope_conditions` uses, `:337-339`. I pass `user`, which `_scope_conditions` does not.) | `attendance_correction.review_queue_filters` |
| SEC-7 nothing in the address | Panel address is exactly `#approvals`; no query string, no `history.state` payload, no `document.title` change. | `portal.js` |
| SEC-8 refusals leave a trace | Unchanged `access.refuse` calls; new shift decide uses `refuse` too. One test reads the real log file, not only a mock (ALV-391: all `security.log` files are 0 bytes on production, so a mocked logger can pass while nothing is written). | `hr_api.decide_shift_request`; tests |
| SEC-9 shift wrapper, POST, lock | `@frappe.whitelist(methods=["POST"])`, `frappe.get_doc("Shift Request", name, for_update=True)`, set `status`, `doc.submit()`. No `db_set` of status, no `ignore_permissions` (hr_api ceiling is 67 and stays) | new `hr_api.decide_shift_request` |
| SEC-10 named approver and Active Employee only | `doc.approver == session user` and `_get_employee(user)` active, else the "not yours" sentence via `refuse` | same |
| SEC-11 raiser blocked | `refuse_own_decision(doc.employee, ...)` **and** `doc.owner == session user`. **Shift Request has no `before_submit` own-decision hook** (hooks list at `hooks.py:262, 516, 604, 636` does not name it, proven), so this explicit check is the only guard on this door. | same |
| SEC-12 "not yours" before state; same fix in `action_leave` | Order: guest, action word, lock read, entitlement, raiser, state, date, reason, submit. In `action_leave` move the "cancelled" throw (`hr_api.py:1100-1102`) after `_can_action_leave`. | `hr_api.py` |
| SEC-13 decline reason 1-140, escaped Comment | Same as leave: `doc.add_comment("Comment", escape_html(reason))`, subject `DECLINE_REASON_SUBJECT` (`hr_api.py:1070`). | same |
| SEC-14 audit | Version row (Shift Request has `track_changes: 1`, **proven in JSON**) plus `modified_by`. Test runs with `ignore_version=False` (no Version rows in tests otherwise). | test |
| SEC-15 side effect stated before tap; Tier 1; independent check | Row line "Approving changes their shift from today. Days already marked are not changed." when `from_date == today`. Independent security check before merge (process gate). | `portal.js`; process |
| PRIV-1 same facts plus balance | Key sets pinned by test; adds `balance_after` (leave) and `past_start` (shift) only. | `inbox_api.ROW_KEYS` |
| PRIV-2 "Not yours yet" only from `to_review`, server sentence | Drawn from `can_decide === false` rows; never counted; date never worked out in the browser. | `portal.js` |
| PRIV-3 balance minimal, fails soft, not in nav counts | Worked out inside `_part_leave_approvals.rows_fn`, as the caller, by `get_leave_balance_on(..., consider_all_leaves_in_the_allocation_period=True)` minus the row's days, wrapped in try/except (row gets `None`, one Error Log entry with the leave id only). Never called from `get_nav_counts` (spy test). | `inbox_api.py` |
| PRIV-4 decline reason box 1-140, tells employee will read | Same words as the leave sheet (`hmLeaveSheet`). Server already refuses empty and 141 (`hr_api.py:1088-1092`, `:2622-2627`). | `portal.js` |
| PRIV-5 shift row and reply keys | Row keys `name, employee_name, from_date, to_date, shift_type, action, waiting_since` + `past_start`. Reply exactly `{name, status}`; `frappe.clear_messages()` after submit so "Shift Assignment: X created for Employee: Y" (`shift_request.py:75-79`) never reaches the browser. | `inbox_api.ROW_KEYS`; `decide_shift_request` |
| PRIV-6 company from the Employee | `submit_shift_request` line `"company": company or emp.company` becomes `emp.company`; argument still accepted and ignored. In the decide call, write the Employee's company on the request before submit so the assignment gets it. | `hr_api.py:2933` area |

**Not adopted, with the recorded decision:** none of 01c is dropped. Two are decided differently from the text: SEC-12's "no decider name" is replaced for the **entitled** caller only (Surbhi Q6, Addendum B); PRIV-5's "keys stay the same" gets one boolean `past_start` (Addendum B). Residual items stay open, not built by 099: 01c Q2/R2, Q3, R3 (log files), R4 (Desk lets any HR User submit a shift request; Surbhi open).

### DevOps (07 §1-3)

| ID | How | Where |
|---|---|---|
| OPS-1 reuse inbox and counts, no new count endpoint | Yes. Held days **not** added (Surbhi: out). | `inbox_api.py` |
| OPS-2 one call per load, no timer | Page open = `get_inbox(rows_per_part=5)` + `to_review` (only if `may_review`). No `setInterval` in the new block (grep gate). | `portal.js` |
| OPS-3 measure `get_nav_counts` for HR on a copy of DTC data | Release gate. Number written into `07`. **Not measured.** | process; test |
| OPS-4 gate on the server and the submit right | See SEC-1. | |
| OPS-5 no cache | No cache. Invalidation therefore not needed: the page redraws from the decide response. | |
| OPS-6 / 13 / 25 compare `assets.json`, name the stack | Release step, three-way proof, say `compose-*` (production) or `devstack-*` (dev). | release |
| OPS-7 no new JS/CSS file | New block inside `portal.js` and `panels.css`. One new **HTML part** `parts/approvals.html` is needed (every panel is a part pasted by `ess_part()`; `www/hrms-employee.html:63` shows the pattern). That is markup, not a JS/CSS file. | |
| OPS-8 three calls, no second `get_nav_counts` on open | After the first answer the page repaints the badge from `get_inbox` counts. | `portal.js` |
| OPS-9 / 19 badge cost; "20+" only if forced | Gate. Fallback is the cap, never a cache. | release |
| OPS-10 / 16 caps 5 groups, 10 attendance, then "See all N" | Server `rows_per_part=5`; attendance cut to 10 in the browser from the single `to_review` answer (no second call, spec section 1 recommends this). "See all" = second `get_inbox(rows_per_part=50)`. | `inbox_api.get_inbox`; `portal.js` |
| OPS-11 / 20 no cache, no timer, redraw from response | Yes. | |
| OPS-12 / 21 route privacy (a-e) | Hash only. Employee refused on both calls. **Plus F1: cold-reload hold.** | `portal.js` |
| OPS-14 / 26 server and page together; new JS with no `balance_after` shows nothing | Rendering guard `r.balance_after != null`. Server change is harmless to old JS (extra keys). | `portal.js` |
| OPS-15 balance only for drawn rows, in `rows_fn` + `ROW_KEYS`, `None` for LWP | Yes; LWP via `leave_rules.is_lwp` (`leave_rules.py:77`), looked up once per distinct type. | `inbox_api.py` |
| OPS-17 query-count test | New test with 5 balance rows; records the real number in the test and the notes. | tests |
| OPS-18 batch per (employee, type) | Narrower key (employee, type, from date), because the balance depends on the date (spec 5.2). | `inbox_api.py` |
| OPS-22 no new rate limit | None added. nginx coverage **not checked**. | |
| OPS-23 reuse `action_leave` / `decide_expense` unchanged | Arguments unchanged. Their *internals* change in two places only (order of the cancelled check, lock + "already decided" sentence). | `hr_api.py` |
| OPS-24 Error Log monitoring | Title `inbox: balance after failed` (a proposal), body = leave id only. Devops watches 7 days. | `inbox_api.py` |
| OPS-27 rollback, no migration | Confirmed by design: `patches.txt` and every DocType JSON unchanged (diff check). Previous tag in `alvoraa-app`: **not checked**. | release |

## 6 · The shift decide, in one place (the only new write)

`hr_api.decide_shift_request(name, action, reason=None)`: `@frappe.whitelist(methods=["POST"])`. Order: Guest refused; action in {approve, decline}; read with `for_update=True`, missing name gives the same "not yours" sentence; `approver == session user` and Active Employee; raiser refused (`employee` own record, and `owner == session user`); decided or cancelled gives the entitled caller "Already approved by {full name}" / "{first name} cancelled this request"; `from_date < nowdate()` refused ("This shift starts in the past. Ask HR to decide it."); decline reason 1-140; set company from the Employee; set status; `doc.submit()`; `frappe.clear_messages()`; return `{name, status}`. Frappe's own `validate()` still runs on submit (overlap, approver list, default shift: `shift_request.py:41-47`) and its sentence is shown if it fails, with the request left in Draft (AC-80).
**Inferred, not run:** `validate_approver` (`:106`) re-checks the approver against the employee's department approvers on every save, so a request whose approver was later removed from those lists will fail to submit with Frappe's sentence. The page shows that sentence on the row.

## 7 · Strategy: smallest change, in build order

Order follows the spec's INVEST order, with the three small server rules pulled forward because they are Tier 1 and independent of the screen.

| Step | Stories | What is built | Files |
|---|---|---|---|
| **A** server rules, no UI | US-9 (SEC-6), US-15 (company), US-16 (`action_leave` order + lock) | one narrowing; one line; one moved check and one lock word | `attendance_correction.py` (`review_queue_filters`), `hr_api.py` (`submit_shift_request`, `action_leave`) |
| **B** read side | US-1 (gate), part of US-4, US-14 (rows) | `may_review` in both replies; `get_inbox(rows_per_part=None)`; `balance_after` (only when `rows_per_part` given); shift part: count excludes past-start, rows carry `past_start`, pressable first | `inbox_api.py` (`ROW_KEYS` two tuples, `_part_leave_approvals`, `_part_shift_requests`, `get_inbox`, `get_nav_counts`) |
| **C** shift write | US-13, with Q10 helper | `decide_shift_request`; one shared "already decided by {name}" sentence used by shift, leave, expense, attendance | `hr_api.py`; `attendance_correction.py` (`decide`) |
| **D** first thin vertical | US-1, US-2, US-3, US-7, US-8, US-10 | nav item (sidebar + bottom bar), panel, attendance cards moved, quiet group, header and states, pointer line, `HM_SCREEN.attendance_fix = "approvals"`, cold-reload fix (F1) | `frame.html`, `parts/drawers.html`, **new** `parts/approvals.html`, `www/hrms-employee.html` (one `ess_part("approvals")` line), `parts/policies.html` (pointer line host, keep `ac-review-wrap`), `portal.js`, `panels.css` |
| **E** inline decisions | US-4, US-5, US-6, US-14, US-11 | leave, expense, shift rows with Approve/Decline and the reason box; goal and policy rows; caps and "See all"; phone layout | `portal.js`, `panels.css` |
| **F** proof | US-12 | tests, break-tests, measurements, release steps | `tests/` |

**Tests (every feature ships with one that names it):** new `test_approvals_099.py` (server rules and keys), new `test_shift_decide_099.py` (HTTP GET refused, wrong approver, raiser, lock, today/past, escaped reason, version row), a JS DOM test for the page (new file, own prefix), plus edits to the four existing tests in F3. Each test is break-tested against the committed fix (commit first, then undo, watch it fail, restore).
**Subtract pass (planned):** no helper called once; no new endpoint besides the shift decide; no new CSS file; no `localStorage`; no "decide all"; no cache. The "already decided" helper is the only shared function and it has four users.

## 8 · Findings the spec missed, and consequences

| # | Finding | Proposal |
|---|---|---|
| **F1** | Cold reload on `#approvals` (see section 0). Also true for the sidebar: `mayOpenPanel` needs the item visible. | When the address is `#approvals`, ask `get_nav_counts` at once (not after 1.5 s) and let the router wait for that third answer before refusing; reveal the item from the answer, then route. If the answer says no, go Home as today. New AC: "HR reloads on `#approvals` and stays; an employee reloading goes Home." DOM test must fail without the hold. |
| **F2** | Balance cost leaks to Home and Notifications; breaks `test_more_rows_do_not_mean_more_queries`. | `balance_after` only when `rows_per_part` is not `None`. "See all" passes `rows_per_part=50` (the existing cap) instead of "no limit". Old callers keep today's behaviour exactly. |
| **F3** | Existing tests that must change on purpose: (a) `test_nav_consolidation_060.py:68` pins `order[2] == "attendance"`; D2 puts Approvals third; Attendance stays second. (b) `test_home_076.py:74` pins `row_keys` per part. (c) `test_notices_076.py:282` pins 7 `ROW_KEYS` entries (I add keys, not entries; stays green). (d) shift in `NT_SKIP`/Home skip (`portal.js:8150`, `:8352`) has JS tests I have not read. | Edit (a), (b) with a comment naming 099 and Surbhi's D2; read the JS tests before touching `NT_SKIP`. |
| **F4** | CXO bell counts kinds; `HM_KIND` lacks shift; un-skipping shift gives a bell number with no row for a CXO (AC-89's own caveat). | Add a shift entry to `HM_KIND`; the Approvals badge sums rows for everyone, not `ntWorkOwed`. |
| **F5** | Shift rows sort `from_date asc`, so stale past-start rows (which nobody can clear on the page) fill the first 5 slots and push real ones into "See all". Also `capped = n > len(rows)` is wrong when rows include uncounted ones. | Sort pressable first, past-start after; compute `capped` from counted rows only. Pinned by the exception test Surbhi's Q9 asks for. |
| **F6** | Q10 across all kinds: source of "decided by". Attendance stores `alvoraa_reviewed_by` (`attendance_correction.py` stamp, proven). Leave and expense have no decider field; `modified_by` is **inferred** to equal the decider, but a later save (payment, ledger) can change it. Leave also has **no row lock** (`frappe.get_doc` without `for_update`, `hr_api.py:1086`), so "nothing changes twice" is not guaranteed for leave today. | Use `alvoraa_reviewed_by` for attendance, `modified_by` for the others; if the name is not an Employee-linked user, say "Already approved." with no name. Add `for_update=True` to `action_leave`'s read. BA adds ACs for leave, expense and attendance. |
| **F7** | The attendance "pointer line" and the cards need `to_review` on Attendance too (it feeds the pointer count). It is the single call that exists today. | No extra call. |
| **F8** | `acDecide` uses `window.prompt` for both approve note and decline reason (`portal.js:8054-8065`). The new page replaces it (AC-11, AC-10 drop the approve prompt). Attendance page cards disappear, so `acDecide` is used only from the new page. | Re-host `acReviewQueue` into the new panel and refresh the page, not `acLoad()`, after a decision (`acPf*` calls `acLoad()` at `:7590, :7819, :7872`; all three need the refresh to be the Approvals redraw). |

### Caching and invalidation
No cache, no timer (spec, OPS-5/11/20). Nothing to invalidate. Existing `ess_part` cache is keyed by build version, so a new part file lands with the release. **Stale risk:** an old `portal.js` for minutes after deploy; handled by OPS-14/26 (server change is additive).

### Hook side effects
- **Shift Request submit** creates and submits a Shift Assignment (`ignore_permissions` inside Frappe), which changes the shift punches are judged against (section 3). Hooks on Shift Request in this repo: only `before_save: drop_old_approver_share` (`hooks.py:656`). No `before_submit` own-decision guard: covered by my explicit check.
- `on_update` of Shift Request shares the document with the approver and sends notifications (`shift_request.py:49`); its `msgprint` is cleared before the reply.
- Leave and expense: no new hook. Their existing `before_submit` guards stay.
- Approving a request that overlaps an existing assignment fails with Frappe's sentence and leaves Draft.

### Shared doctypes
Shift Request, Leave Application, Expense Claim, Attendance Request, Shift Assignment (created by Frappe). **No schema change, no new field, no Custom Field, no patch.** Decline reasons reuse the Comment pattern.

### Concurrency
Row lock on shift (`for_update=True`), already on expense and attendance, **added** on leave (F6). Two tabs, two approvers: the second gets "Already approved by {name}", the page drops the row and lowers the badge, and makes no second call (AC-88).

### Hot files and the parallel-work check
| File | Hot? | Who else is in it |
|---|---|---|
| `public/js/ess/portal.js` (27,930 lines) | **Yes** | Work board row `097b-1-frame` names `portal.js` (wizard block only) and `panels.css`. Its branch `slice/097b1-frame` has no commits ahead of `origin/dev` and no uncommitted change in `portal.js` (proven by `git status`/`merge-base` in those worktrees). **Plan:** my code is one new `ap*` block plus 5 one-line edits (`NT_SKIP`, `HM_SCREEN`, `HM_KIND`, `routeFromAddress`, `ntBellBoot`) and the `acReviewQueue` re-host. Rebase on `origin/dev` before each commit. |
| `hr_api.py` | Yes (shared API file) | No other live row on the board. New function added, not a signature changed. Three existing functions get small edits. |
| `inbox_api.py` | Yes | No row on the board. `get_inbox` gets one optional argument; callers unchanged. |
| `attendance_correction.py` | Yes | Board rows for ALV-328/084 are old (Nov) and their branches show no uncommitted change here. One function edited. |
| `www/hrms-employee.html`, `frame.html`, `parts/*.html` | Yes | One include line, one nav item, one bottom item, one new part. |
| `panels.css` | Shared with 097b-1 | new `.ap-*` block only; add at the end. |

Other worktrees I checked for uncommitted changes in these files: `097a-role-card`, `097b1-frame`, `098-joiner-one-page-hr-user`, `096-manager-bulk-attendance-fixes`, `alv434-approval-refusals`, `alv-punchfix-r2`, `090-leadership-hr-analytics`: **none**. **Not checked:** the shared checkout `/Users/mac/hr-app` uncommitted state (I did not read it, per your instruction), and sessions with no worktree. After approval I add my row to `.claude/work-in-progress.md` in the shared checkout (git-ignored).

## 9 · Risks and what needs Surbhi

Most questions are answered. **I need her on nothing that blocks day one.** For the record, with my default:

| # | Point | Default I will use | Needs |
|---|---|---|---|
| R1 | F5: stale past-start shift rows sit after the pressable ones, inside the same 5-row cap | Yes | Her nod only if she wants past rows hidden after N |
| R2 | F4: Approvals badge for a CXO counts rows, the bell counts kinds | Yes | None |
| R3 | F6: if the decider cannot be named reliably, say "Already approved." with no name | Yes | Her nod, because she asked for names on all kinds |
| R4 | F2: deviation in AC-27 and AC-38 (See all passes 50, not "no limit") | Yes | BA to correct the AC text |
| R5 | Measurements (AC-25, AC-67, AC-68) may put `get_inbox` with 5 balances above 25 statements | State the real number in the PR | Her decision only if the "20+" badge cap is needed |
| R6 | Q12 (security engineer): confirm `decline` word, "not yours" sentence, entitled-caller name | Written as in spec 22 | Security engineer |
| R7 | The independent security check (SEC-15) before the shift decide merges | Required, Tier 1 | Process gate |

**Not checked:** the running portal; real timing; whether `next-*` is still served; JS tests for Home/Notifications skip; `compliance-feature-map.md`; the previous production tag; the shared checkout state.

**Stop here for approval.** No code has been written.
