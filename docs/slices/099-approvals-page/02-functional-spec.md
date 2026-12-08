---
slice: 099-approvals-page
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-06
tier: 2 for the screen. Tier 1 rules ride inside it (who may decide, scope, one leave balance figure). Treated as Tier 1 for review and security.
read_from: worktree .claude/worktrees/099-approvals-page, branch slice/099-approvals-page, origin/dev 3a2fb816. Code read only. Nothing run on a bench, dev or production.
inputs: 01-product-brief (incl. Surbhi's four gate decisions), 01a, 01b (incl. "Design agreed" and v3.2), prototype-v3.html, 01c (incl. Surbhi's decisions 6 Dec), 07 §1-§3 (incl. "OPS-16 decided").
labels: Proven = I read the file and line in this worktree. Inferred = drawn from what I read. Not checked = I could not check it. [ASSUMPTION] = my guess, needs a yes.
---

# 099 · Approvals page: functional spec

**Bad news first.**

1. **Shift requests: RESOLVED by Surbhi (6 Dec, late).** She decided to **build** Approve and Decline for shift requests on the row. That is new server work (a new POST-only decide call), so this spec grew by section 22: four stories (US-13 to US-16), 24 acceptance criteria (AC-72 to AC-95). **Where section 22 and an older line disagree, section 22 wins** (it replaces the "not drawn, not counted" default, AC-37, `[only if Q1]` marks, and the old Q1, Q4 and Q6 rows). The shift decide is Tier 1 for review: approving creates a Shift Assignment and pay follows the shift (01c Addendum A, SEC-15).
2. **The Attendance page has a hidden dependency.** The "Before payroll" card and the register-notice card find their place on the page by looking for the element `ac-review-wrap` (`portal.js:7005`, `:7108`). If the cards are moved by deleting that element, those two cards stop drawing and nothing says why. The spec keeps the element on Attendance (AC-8).
3. **"Balance after" will probably break the 25-query budget** (`test_inbox_parts_042.py:474`) unless it is limited to the rows sent. The spec limits it (AC-24 to AC-27). The final query number is for the engineer to measure; I did not invent it.
4. **099 cannot merge before ALV-594** (`hr_api.action_leave` accepts GET, `hr_api.py:1076-1077`, proven). ALV-594 is being fixed separately, on Surbhi's decision. AC-30 is the gate that proves it landed.

## 0 · Cross-module reach

| Where | How this slice touches it |
|---|---|
| `alvoraa_portal` | All of it: `inbox_api.py` (one new row key, one new optional argument, one new boolean), `attendance_correction.py` (SEC-6 narrowing, one line), `public/js/ess/portal.js`, `templates/includes/ess/frame.html` and `parts/drawers.html` (nav items), `parts/policies.html` (the Attendance panel) |
| `hrms` (Frappe HR) | Read only: `get_leave_balance_on` (`leave_application.py:1049`). Nothing changed |
| `erpnext` | Read only: Expense Claim through the existing `get_list` |
| `frappe` | Nothing changed. Uses `has_permission`, `get_list` and the `whitelist` as they are |
| `alvoraa_goals`, `alvox_compensation` | Not touched. Goal update rows are read through the existing `goal_updates` part; no goal code changes |
| New app, DocType, patch, cache, timer | **None** |

HRMS domains: leave (decide and balance), attendance (corrections), expense claims (decide), goals (a row that links out), policies (a row that links out). Payroll is touched only by consequence: an approved attendance fix changes the Attendance row that payroll reads, exactly as today.

## 1 · Gap analysis (what already exists, and the cost ladder)

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | A sidebar item and a phone bottom-bar item "Approvals" | Sidebar items in `frame.html` (Attendance is `data-panel="att-record"` line 33; Notifications line 62); bottom bar `drawers.html:67-90`. `mayOpenPanel` shows a panel only if its `.nav-item` is visible (`portal.js:4798-4802`) | **Customise**: two new template items, one new panel | S |
| G2 | Attendance "Waiting for you" cards on the new page | `acReviewQueue` (`portal.js:7960`) draws them into `#ac-review` inside the Attendance panel (`policies.html:43-46`), from `to_review(limit=100)` | **Move**, do not copy. Same server call, same rules | S-M |
| G3 | Other waiting kinds, all as rows | `inbox_api.get_inbox` returns leave, expense, goal, attendance, shift, policy, "my requests" (`:1162`); `parts()` is the one builder (`:1080`) | **Reuse as is.** Draw only | S |
| G4 | A badge equal to the number of rows you can press | `get_nav_counts` (`:1119`) already counts only what can be pressed (`_part_attendance_fixes` keeps `can_decide` rows, `:849` area) | **Reuse.** Sum on the browser side. No server change | S |
| G5 | Nav gate: "has something to decide, or holds the submit right" | `_may_review()` = `frappe.has_permission("Attendance Request","submit")` (`attendance_correction.py:301-309`). No flag reaches the browser before the Attendance page loads (`d.can_review` comes from `acApi("month")`, `portal.js:5666`) | **Extend**: add one boolean `may_review` to the `get_nav_counts` and `get_inbox` replies (01c SEC-1 allows one boolean) | S |
| G6 | Leave and expense decided on the row | Leave: `hr_api.action_leave` (`:1077`). Expense: `hr_api.decide_expense` (`:2591`, POST only). Today they are decided in a sheet (`hmLeaveSheet`, `hmDecide`, `portal.js:8494`, `:8546`) | **Reuse the endpoints.** New drawing code only | M |
| G7 | "Balance after" on a leave row | **Not in the payload** (`ROW_KEYS` leave tuple, `inbox_api.py:118-126`; `rows()` cuts every row to it, `:319-331`). Source exists: Frappe HR `get_leave_balance_on` (`leave_application.py:1049`, proven in this worktree), and the portal's `hr_api._ledger_leave_balances` (`hr_api.py:240`) | **Extend**: one new row key `balance_after` (see section 5.2) | M |
| G8 | Caps: 5 per group, 10 attendance, "See all N" | Notifications caps at `NF_CAP = 5` in the browser (`portal.js:8801`). Server cap per part is `LIST_CAP = 50` (`inbox_api.py:98`). `get_inbox` has no way to ask for fewer rows | **Extend**: one optional argument `rows_per_part` on `get_inbox` (section 5.3). A browser-side cut would still pay for 50 balance lookups (OPS-16) | S |
| G9 | HR login with no company sees an empty attendance queue | `review_queue_filters` returns "no narrowing" for HR with no company (`attendance_correction.py:1393-1395`); `_scope_conditions` already returns nobody for the same login (`:331-340`) | **Extend, narrowing only** (SEC-6, Surbhi decided "an empty list") | S |
| G10 | Pointer line on Attendance; inbox "Open" lands on Approvals | `HM_SCREEN.attendance_fix = "att-record"` (`portal.js:8166`) | **Customise**: one map entry, one line of copy | S |
| G11 | Leave "Approve" is POST-only | `action_leave` has no `methods=` (`hr_api.py:1076`) | **Separate ticket ALV-594.** Not built here; 099 depends on it | S, elsewhere |
| G12 | Held days, bulk decide, filters, snooze, digests, shift decide screen, Team View clean-up, a cache, a timer | Not built | **Drop for this slice** (brief section 4 and Surbhi's gate decision 2) | n/a |

**Rung: customisation** (a new panel, two nav items, one new field, one optional argument, one boolean, one narrowing). Rejected below it: *configuration* only renames "Notifications", which still shows to employees and cannot decide attendance. Rejected above it: no new endpoint, DocType, app, cache or job is needed.

**What I recommend dropping or shrinking (Surbhi decides):**
- **Shift requests group** (Q1): no screen decides one; a button that goes nowhere is worse than no row.
- **The "20+" badge cap**: keep only if the OPS-19 measurement forces it (it is conditional, not planned).
- **`rows_per_part` for attendance**: not needed. The attendance cards come from `to_review`, which the page already asks for 100 rows; the browser draws the first 10 and "See all N" shows the rest from the same answer. No second call.
- Nothing else in the design can go without losing something she asked for.

**Single source of truth:** counts and rows for leave, expense, goal, shift and policy come from `get_inbox`; attendance cards (including the "not yours yet" rows) come from `to_review`; the numbers in the header and badge come from the `count` fields of `get_inbox` / `get_nav_counts`. The page never works out a count or a date for itself.

## 2 · Process flow

```
Start-up (every page load, once)
  ntBellBoot -> get_nav_counts  (or Home's get_inbox, whichever asks first; one function paints the Approvals item from either)
     |
     +-- reply: approvals_total, parts[].count, may_review
     |
     v
  Show the Approvals item IF  (sum of counts > 0 for the groups below)  OR  may_review = true
  Badge = sum of: attendance_fixes + leave_approvals + expense_approvals + goal_updates + policies [+ shift_requests only if Q1 says so]
  (never my_requests, never "not yours yet")

HR / manager opens Approvals (#approvals)
  1. Skeleton rows appear at once (no spinner)
  2. Two calls in parallel:  get_inbox(rows_per_part=5)   and, only if may_review,  to_review(limit=100)
  3. Either call fails ----------> amber "Could not load this page." box + "Try again"   (no half page)
  4. Header sentence from the two calls' numbers
  5. Groups drawn in this order, a group with no rows is not drawn:
       Attendance fixes (pressable, first 10) -> Leave (first 5) -> Expenses (5) -> Goal updates (5)
       -> [Shift requests: only if Q1] -> Policies to read (5) -> "Not yours yet" (quiet, uncounted)
  6. Per row:
       Approve ------> POST to the existing decide call -> row leaves, header and badge fall by 1, toast
       Decline -------> reason box opens on the row -> empty: "Write a short reason first." (no call)
                                                    -> 1..140 letters: POST with reason -> row leaves, toast
       Server refuses -> the server's own sentence on the row; buttons come back; row stays
       Network lost ---> the existing "may have gone through" sentence; buttons come back
       "See all N" -> one more get_inbox call without the limit (up to 50 rows per group)
  7. Last pressable row decided -> page redraws as "Nothing is waiting for you." and the badge disappears
     (redrawn from what the page holds; no new count call)

Employee (nothing to decide): no item, no badge. Typing #approvals -> router replaces it with #home, silently.
```

Unhappy paths named: load fails (step 3); two people decide the same item (section 7.5); the decider is refused (raiser, wrong scope, wait not over, punch fix changed under them); a balance cannot be worked out (the row still loads); a feature switched off for the company (its group is absent).

## 3 · Permission and role matrix

"Decide" means the existing server rule. The page adds none and removes none. Proven rules are cited in 01c section 4; I re-read the ones marked (R).

| Person | Sees the item | Attendance group | Leave / Expense / Goal / Policy rows | "Not yours yet" | May decide |
|---|---|---|---|---|---|
| **CXO** (System Manager) | **Yes, if** the gate below is true. `has_permission` is true for System Manager, so the item shows [inferred, not checked on a site] | Every company's pressable fixes (`permitted_companies` returns all companies for System Manager, `access.py:248-250` (R)) | Only rows naming them as approver | From `to_review` | As their rights say. Home's one-count-per-kind rows are unchanged |
| **HR Manager, one company** | Yes (submit right) | Their company, minus their own request; branch-narrowed if their access is (R `review_queue_filters`) | Rows naming them | Rows still with a manager inside the two working days, and ones they raised | Attendance: after the manager's two working days (`HR_WAIT_WORKING_DAYS = 2`, `:1425`); punch fix: HR only, no wait. Leave: if named approver, or LWP in scope at a pay-rule company (`inbox_api.py:448` per 01c) |
| **HR Manager, several companies** | Yes | The union of their companies (User Permission on Company, `access.py:256-258` (R)) | Rows naming them | Same, across their companies | Same |
| **Manager with direct reports, no submit right** | **Only if** a row names them (leave, expense, goal, shift per Q1, policy). Never an empty attendance door | **None**; `to_review` is not called (AC-16) | Rows naming them | **None** | Leave and expense as named approver. No attendance rights (Surbhi decision 3: not widened) |
| **Supervisor with the submit right (non-HR role)** | Yes (submit right) | Their whole queue, not narrowed, by existing design W1D-14 (`:1393-1395`). **Unchanged; residual risk R2 stays open (01c Q2)** | As above | Punch fixes they cannot decide, and ones they raised | Attendance, as today |
| **Employee** | **No.** No sidebar item, no bottom-bar item, no badge | `to_review` raises PermissionError (`:2054`) | `get_inbox` returns 0 in every approval part. Own policies and "my requests" come back but the page does not draw them (SEC-2) | None | Nothing |
| **HR login with no company** (Left employee still logged in, or HR with no Company permission and no active Employee) | Yes (submit right) | **Empty.** `to_review` returns `[]`, badge 0, page says "Nothing is waiting for you." (SEC-6, Surbhi: "An empty list") | Only rows naming them (an active Employee is needed for these parts, `inbox_api.py:269` per 01c) | Empty | Nothing in attendance; `decide` already refuses (`:339`) |

**Gate (server-informed, browser-drawn):** show the item when `sum of counts of the drawn groups > 0` **or** `may_review = true`. Policies alone, or "my requests" alone, never create the item (01c SEC-1: `approvals_total > 0`). Policies are counted in the badge only once the item shows. Hiding the item is not the lock. The lock is the server: `to_review`, the `get_inbox` approver filters, `action_leave`, `decide_expense`, `decide`.

**Who must NOT see what (negative cases, all existing server rules, proven in 01c section 3):**
- An employee: any row, any count above their own. Any other person's explanation, expense note or leave.
- A manager outside the reporting line: leave or expense that does not name them.
- A manager with only the Employee role: the attendance queue.
- HR outside their companies and branches: those people's fixes (list: `review_queue_filters`; decide: `_refuse_outside_scope` `:343`).
- The raiser: cannot decide their own request (attendance `:1946`, `:2179`; leave `hr_api.py:1097`; expense `:2615`).
- Anyone: the leave description (reason for absence). **It is not in the row and must not become part of it** (PRIV-1).

**Row-level rule for new data:** `balance_after` is shown only on rows already filtered to the caller as named approver (or, for HR's LWP rows, never, because LWP has no balance; AC-26).

## 4 · Epic and user stories

**Epic 099: HR and managers clear everything waiting on them from one page called Approvals.**

Personas from `product-context.md`: HR Manager (single HR, densest), line manager, frontline supervisor, CXO, employee.

| ID | Story | Pts | Prototype | Carries | ACs |
|---|---|---|---|---|---|
| US-1 | *As an* **HR Manager** *I want* an "Approvals" item with a number in the sidebar and the phone bottom bar *so that* I find what is waiting without opening Attendance | 3 | HR sidebar, manager phone bottom bar | SEC-1, OPS-4, OPS-14, OPS-21 | AC-1 to AC-7 |
| US-2 | *As an* **HR Manager** *I want* the attendance fixes I can decide on top of the page, the same cards as before, *so that* I decide them where I look first | 5 | HR page, Attendance fixes group, punch-fix row | SEC-3, SEC-8, OPS-8, OPS-10, OPS-23 | AC-8 to AC-15 |
| US-3 | *As an* **HR Manager** *I want* fixes that are not mine yet in a quiet group with their date *so that* I know why they are not in my number | 3 | "Not yours yet" group | PRIV-2 | AC-16 to AC-18 |
| US-4 | *As a* **line manager** *I want* to approve or decline a leave on its row, with the balance after | 5 | Leave group, decline box | SEC-3, SEC-4, SEC-5, PRIV-1, PRIV-3, PRIV-4, OPS-15 to OPS-18, OPS-23, OPS-24 | AC-19 to AC-30 |
| US-5 | *As an* **HR Manager who also does the accounts** *I want* to decide an expense on its row with the bill one tap away | 3 | Expenses group | SEC-3, SEC-5, PRIV-1, OPS-23 | AC-31 to AC-35 |
| US-6 | *As a* **line manager** *I want* goal updates and policies to read as rows that open where they open today, five at a time with "See all" | 2 | Goal updates, Policies groups | OPS-10, OPS-16, SEC-2 | AC-36 to AC-40 |
| US-7 | *As an* **HR Manager** *I want* a clear header, an empty state, a loading state and a failure state *so that* I always know whether I am done | 2 | Header, Empty, Loading, Fail | OPS-11, OPS-20 | AC-41 to AC-46 |
| US-8 | *As an* **HR Manager** *I want* Attendance to tell me the fixes moved, and the inbox "Open" to land on Approvals *so that* I am not lost in the first week | 2 | Attendance with pointer line | SEC-7, AP8 | AC-47 to AC-51 |
| US-9 | *As the* **security owner** *I want* an HR login with no company to get an empty attendance queue *so that* a departed HR person's login lists nobody's explanations | 2 | none (server) | SEC-6 | AC-52 to AC-54 |
| US-10 | *As an* **employee** *I must not* see the page, its number, or a colleague's absence note, expense or leave | 3 | Employee state | SEC-1, SEC-2, SEC-3, SEC-5, SEC-8, PRIV-1, OPS-12, OPS-21 | AC-55 to AC-61 |
| US-11 | *As a* **frontline supervisor on a 360 px phone** *I want* buttons on their own line under the facts, 44 px tall | 2 | Phone view v3.2 | design v3.2, accessibility | AC-62 to AC-65 |
| US-12 | *As the* **release owner** *I want* proof it is fast enough, and that old and new code can run side by side for a few minutes | 2 | none | OPS-3, OPS-7, OPS-9, OPS-19, OPS-22, OPS-25 to OPS-27 | AC-66 to AC-71 |

**Total 46 points, 16 stories (US-13 to US-16 added in section 22; they add 12 points).** No story is 8. US-2, US-4 are 5s: each is one group's drawing plus its decide, and each is splittable if the estimate slips (US-4a balance field, US-4b inline decide).

INVEST check: all independent enough to build in the order US-1, 2, 3, 7, 8, 4, 5, 6, 9, 10, 11, 12 (US-4 needs ALV-594 landed before it can merge). Every story traces to a brief line or a Surbhi decision (section 12). "Valuable" on US-9 is the security decision; on US-12 it is the OPS gate, not a screen.

### YouTrack-ready table (not created; Surbhi's call)

| Summary | Persona | Pts | Linked ACs | Linked requirements |
|---|---|---|---|---|
| Approvals: sidebar and bottom-bar item with count, server-informed gate | HR Manager | 3 | AC-1..7 | SEC-1, OPS-4, OPS-14, OPS-21 |
| Approvals: attendance fixes moved onto the page, capped at 10 | HR Manager | 5 | AC-8..15 | SEC-3, SEC-8, OPS-8, OPS-10 |
| Approvals: "Not yours yet" quiet group | HR Manager | 3 | AC-16..18 | PRIV-2 |
| Approvals: leave rows decided inline with balance after | Line manager | 5 | AC-19..30 | SEC-3..5, PRIV-1,3,4, OPS-15..18 |
| Approvals: expense rows decided inline | HR Manager | 3 | AC-31..35 | SEC-3, SEC-5, PRIV-1 |
| Approvals: goal, policy (shift per Q1) rows and 5-row caps | Line manager | 2 | AC-36..40 | OPS-10, OPS-16 |
| Approvals: header, empty, loading, failure | HR Manager | 2 | AC-41..46 | OPS-11, OPS-20 |
| Attendance: pointer line; inbox "Open" lands on Approvals | HR Manager | 2 | AC-47..51 | SEC-7 |
| Attendance queue empty for an HR login with no company | Security | 2 | AC-52..54 | SEC-6 |
| Approvals: employee must not see or reach it | Employee | 3 | AC-55..61 | SEC-1..3, 5, 8, PRIV-1 |
| Approvals: phone layout (buttons on their own line) | Supervisor | 2 | AC-62..65 | design v3.2 |
| Approvals: timing, query budget, release checks | Release owner | 2 | AC-66..71 | OPS-3, 19, 25..27 |

## 5 · Field map and data model

**New DocType, custom field, patch, setting: none.** Frappe Settings keys: none. **Why:** every value either already exists on a standard DocType or is computed and sent once.

### 5.1 What each group reads (all existing; Proven unless marked)

| Group | Source call | Row fields drawn | Source file:line |
|---|---|---|---|
| Attendance fixes, Not yours yet | `attendance_correction.to_review(limit=100)` | name, employee id and name, from/to date, category (`reason`), explanation, held punches, punch-fix Now / If approved, evidence yes/no, `not_yet` sentence, `query_in_todo`, `can_decide` | `:2042`, `REQUEST_FIELDS :1053` (01c) |
| Leave | `inbox_api.get_inbox` part `leave_approvals` | `name, employee_name, from_date, to_date, leave_type, total_days, context ("N others away"), action, waiting_since`, pay-rule fields (`half_day, lwp_in_play, lwp_limit, special_day, chain_top`) **+ `balance_after` (new)** | `ROW_KEYS :118-126` |
| Expense | part `expense_approvals` | `name, employee_name, expense_type, expense_date, amount, note, waiting_since, has_bill, action` | `ROW_KEYS`, `rows_fn :593-640` |
| Goal updates | part `goal_updates` | existing keys, unchanged | `:652-800` |
| Shift requests | part `shift_requests` | `name, employee_name, from_date, to_date, shift_type, waiting_since, action` | `:891-932` (only if Q1 says so) |
| Policies | part `policies` | existing keys, unchanged | `:935-994` |
| Header numbers, badge | `count` of each part in `get_inbox` / `get_nav_counts` | none | `:1119-1204` |

### 5.2 The one new field: `balance_after` on leave rows

| Item | Specification |
|---|---|
| Where | A new key `balance_after` in the `leave_approvals` entry of `ROW_KEYS` (`inbox_api.py:118`), set in `_part_leave_approvals.rows_fn` (`:531`). **Without the `ROW_KEYS` entry the value is silently cut** (`Part.rows`, `:319-331`, Proven) |
| Meaning | The employee's balance of **that leave type, on the leave's start date, counting all leave already approved in that allocation period**, **minus this application's `total_leave_days`**. A number (may have decimals for half days). Never stored, never cached |
| Source function | **Proven to exist in this worktree:** `hrms.hr.doctype.leave_application.leave_application.get_leave_balance_on(employee, leave_type, date, to_date=None, consider_all_leaves_in_the_allocation_period=False, for_consumption=False)` (`:1049`). Call with `consider_all_leaves_in_the_allocation_period=True`, the same switch the portal's own ledger helper uses (`hr_api.py:251-253`). Open (not yet approved) leaves have no ledger entry, so subtracting this application's days once is not a double count [inferred from `get_leaves_for_period` reading ledger entries, `:1280-1311`; **not run**] |
| Why not `hr_api._ledger_leave_balances` | It exists (`hr_api.py:240`) but walks every leave type for one employee, and its docstring says every caller must check who may see the employee first. Heavier per row, and it would show a balance where 01c PRIV-3 says a refused approver gets none. **Open question Q2** if you want the other one |
| Who may get it | The same named approver the row is already filtered to. `get_leave_balance_on` begins with `validate_leave_access` (`:1596-1605`, Proven): it refuses a caller who is not the employee, not the default approver and cannot read the Employee. That refusal **is reachable** (a DTC row can name a non-default approver; inferred, not run) |
| Fail soft (PRIV-3, OPS-24) | Each lookup is wrapped: on any exception the row gets `balance_after = None`, **the row and every other row and the badge still load**, and one Error Log entry is written titled `inbox: balance after failed` (title is a proposal), body = the row's own leave id only, no name, no reason, no days |
| No limit | If the leave type is leave without pay (`leave_rules.is_lwp`, `leave_rules.py:77`) or the employee has no allocation for the type: `balance_after = None`. The page shows **no balance text at all**, not "0" |
| Never | Never in `get_nav_counts`. Never with `ignore_permissions`. Never with an employee id from the browser |
| Batching (OPS-15, OPS-18) | Computed only for the rows being returned (so at most 5 on first open, at most 50 on "See all"). Rows with the same (employee, leave type, from date) share one lookup. **A wider key (employee, leave type) as OPS-18 reads would be cheaper but the balance depends on the date**, so I chose the narrower key. Do not build a bulk balance query: it would copy Frappe HR's rules and drift (the 035 incident, `hr_api.py:243-247`) |
| Display | "balance after 6 days" (singular "1 day"). Decimal as sent. **A negative figure is shown with its minus sign** ("balance after -1 day"), because some leave types allow negative (`allow_negative`, `leave_rules.py:47`). It is a fact the approver needs |
| Why no existing field can carry it | No Leave Application field holds a balance. It changes with every approved leave |

### 5.3 The two other small server changes

| Change | Specification |
|---|---|
| `get_inbox(rows_per_part=None)` | One optional argument. `None` = today's behaviour exactly (each part cut at its own cap, 50). A whole number n: each part returns at most `min(n, part.cap)` rows. `count` stays the true total and `capped` stays `count > shown`. Replaces `p.rows(limit=p.cap)` at `:1182` with the smaller of the two. **No new endpoint.** The page calls with 5; "See all N" calls again with none. Result: first open computes at most 5 balances, not 50 |
| `may_review` | One boolean in both replies: `bool(attendance_correction._may_review())`. No ids, no names (PRIV-4 of Wave 1 still holds: counts and flags only). 01c SEC-1 names `get_nav_counts`; I add it to `get_inbox` too because Home asks `get_inbox` first and sets `HM.askedPend` (`portal.js:8307-8308`, `:8689-8690`), so the bell may never call `get_nav_counts`. **Needs the security engineer's nod (Q3)** |
| SEC-6 | In `review_queue_filters` (`attendance_correction.py:1393`): when `permitted_companies(user)` is empty **and** the user holds an HR role (`{"HR Manager","HR User"} & roles`, the test `_scope_conditions` already uses at `:337-339`), return the same fail-closed filter the function uses later (`filters["employee"] = ["in", []]`, `:1403-1406`) with `is_hr_scope = True`. A non-HR reviewer keeps today's path |

### 5.4 Screen data kept on the browser (no storage)

Page state lives in memory only: the two replies, per-row sending flag, "See all" open flags. Nothing in `localStorage`, `sessionStorage`, the address or `document.title` (SEC-7).

## 6 · States and transitions

No workflow is added. Document states are the existing ones; this slice only calls the existing decide functions.

| Item | State before | Action | State after | Notified (unchanged paths) |
|---|---|---|---|---|
| Leave Application | Open, docstatus 0 | Approve (`action_leave(.., "approve")`) | Approved (and submitted by the existing function) | Existing leave notification to the employee |
| Leave Application | Open | Decline (`action_leave(.., "reject", reason)`) | Rejected; reason stored (escaped, `hr_api.py:1141`) | Existing |
| Expense Claim | Draft, undecided | Approve (`decide_expense(.., "approve")`) | Approved, goes to accounts. **Not reversible from this page** | Existing |
| Expense Claim | Draft | Decline (`decide_expense(.., "decline", reason)`) | Rejected | Existing |
| Attendance Request | waiting | Approve (`decide(name, 1, seen)`) | Submitted; Attendance row corrected; `decided_as` set by the server (`:1874`, `:2189`) | Existing |
| Attendance Request | waiting | Decline (`decide(name, 0, note)`) | Declined | Existing |

Terminal and reversible: unchanged from today. The page reverses nothing. The word for a leave decline is **`reject`**; for an expense, **`decline`** (OPS-23, proven in 01b from `portal.js:8559-8600`).

## 7 · Acceptance criteria

Format: Given / When / Then. Each has an observable oracle. "Test" names what must exist; **none of these tests exist yet**, they are for the test engineer. Existing tests to extend: `test_inbox_parts_042.py` (`TestTheQueryCountIsBounded`, BUDGET = 25, line 474).

### US-1 · the item and the gate

- **AC-1** Given an HR Manager of one company with 3 fixes they can press and 2 open leaves naming them, When any portal page loads, Then the sidebar shows "Approvals" directly after Attendance (`att-record`) with badge **5**, and the bottom bar shows "Approvals" with badge 5. Oracle: DOM text of `.nav-item[data-panel="approvals"]` and the bottom item.
- **AC-2** Given a manager with no submit right and one open leave naming them, When the page loads, Then the item shows with badge 1.
- **AC-3** Given a supervisor who holds the submit right and nothing is waiting, When the page loads, Then the item shows, **no badge** is drawn, and the page says "Nothing is waiting for you."
- **AC-4** Given the badge sum, When "not yours yet" rows exist (one inside the HR wait, one the caller raised), Then the badge does **not** change. Oracle: badge equals the sum of `count` for attendance (pressable), leave, expense, goal, policies [and shift only if Q1]. It never includes `my_requests`.
- **AC-5** Given an employee with 2 unread policies and 1 open request of their own and no submit right, When the page loads, Then there is **no** sidebar item, **no** bottom-bar item, **no** badge.
- **AC-6** Given that employee, When they type `#approvals`, Then the address is replaced with `#home`, Home shows, and nothing is said (router `portal.js:4806-4815`). Oracle: `location.hash === "#home"`, `history` has no `#approvals` entry.
- **AC-7** Given the sidebar order test from slice 060, When Approvals is added, Then Attendance is still second and Approvals is third (Surbhi D2).

### US-2 · the attendance cards, moved

- **AC-8** Given the Attendance page opens for an HR Manager, When it draws, Then **no** fix cards appear in it, but the "Before payroll" card and the register-notice card **still draw** (`acPrepay` and `rnLoad` find `ac-review-wrap`, `portal.js:7005`, `:7108`; the element stays and becomes the pointer-line host). Oracle: `#ac-prepay` and `#rn-card` exist after load. **Must-pass; break-check by removing the element.**
- **AC-9** Given 3 pressable fixes, When Approvals opens, Then the "Attendance fixes" group lists 3 rows, each showing the same facts the card shows today: name, category, day, explanation, evidence "View", held punches, the query-in-To-Do note when present. Punch fixes show "Now: ..." and "If approved: ..." Oracle: row text equals `to_review` fields.
- **AC-10** Given a pressable fix, When the person presses Approve, Then the page POSTs `attendance_correction.decide(name, approve=1, seen=<token on punch fixes>)`, the row leaves, the header and badge fall by 1, and the toast says "Approved. {employee name} is told." Oracle: request body; row gone; no `decided_as` in the body.
- **AC-11** Given the same row, When Decline is pressed, Then a reason box opens on the row: "Why are you declining? {first name} will read this." (max 140 letters). With an empty box "Send decline" shows "Write a short reason first." and **no call is made**. With 1 to 140 letters the call is `decide(name, 0, note)`, the row leaves, toast "Declined. {first name} will see your reason." (The old `window.prompt` in `acDecide`, `portal.js:8054-8062`, is not used on this page.)
- **AC-12** Given an HR Manager who raised a request, When Approvals opens, Then that request is in "Not yours yet" with no buttons; and a direct `decide` call on it is refused with the server's sentence and one `security` log line.
- **AC-13** Given a manager can still decide a covered person's fix (inside two working days on the requester's holiday list), When HR opens the page, Then it is in "Not yours yet" with the server's `not_yet` sentence; a direct `decide` before the date is refused (`:2190`).
- **AC-14** Given a punch fix whose punches changed after the card was drawn, When Approve is pressed, Then the server refuses on the `seen` token (`:2210`) and the row shows the server's sentence and stays.
- **AC-15** Given "Whole team" is switched on in the Attendance page (`portal.js:5640-5648`), When the person opens Approvals, Then the fix cards still show. (Design D5.)

### US-3 · "Not yours yet"

- **AC-16** Given a manager **without** the submit right, When Approvals opens, Then there is no attendance group and no "Not yours yet" group, **and `to_review` is not called** (zero requests). Oracle: network log.
- **AC-17** Given `to_review` rows with `can_decide = false`, When the page draws, Then they are in a group headed "Not yours yet" with a grey count pill and the note "Not in the number on the menu. Each says when it comes to you." Each row has **no Approve or Decline**, shows "See their month", and a bold first sentence taken from the server (the date it becomes theirs, or "Not to decide: you raised it"). **The date is never worked out in the browser**: with the browser clock set a week ahead, the sentence is unchanged. (PRIV-2)
- **AC-18** Given more than 5 such rows, When the group draws, Then 5 are shown with "See all {N}". [ASSUMPTION: same 5-row cap as other groups; Surbhi's OPS-16 answer named leave "and the other kinds" and attendance 10; the quiet group is neither. Q4]

### US-4 · leave

- **AC-19** Given a leave row, Then it shows: employee name, leave type, dates, days, "balance after {n} days", "waiting {n} days" or "waiting since today", and the context line "N others away" when sent; Approve and Decline on the right. **No leave description and no medical note.** Oracle: the exact key set of a `leave_approvals` row equals the old set plus `balance_after` (PRIV-1).
- **AC-20** Given Casual Leave, 8 days allocated, 0 taken, an Open application of 2 days from Tue 8 Dec 2026, When `get_inbox` runs for the named approver, Then the row has `balance_after = 6`. Given a half-day (0.5) application on the same, Then 7.5. Given 8 allocated and 7 already approved and a 2-day application, Then `-1` and the page shows "balance after -1 day". (Needs a leave type that allows negative; otherwise the application is refused at apply time and the case cannot occur.)
- **AC-21** Given an LWP leave type or an employee with no allocation of that type, Then `balance_after` is `None` and the row shows **no** balance text (not "0", not "undefined", not "NaN").
- **AC-22** Given a named approver who is not the employee's default approver and cannot read the Employee (`validate_leave_access` refuses), When `get_inbox` runs, Then it returns; that row's `balance_after` is `None`; every other row and every count is correct; **one** Error Log entry titled `inbox: balance after failed` exists holding only the leave id. (PRIV-3, OPS-24)
- **AC-23** Given `get_nav_counts` runs, Then **no** balance function is called. Oracle: spy on `get_leave_balance_on`.
- **AC-24** Given 12 waiting leaves and `get_inbox(rows_per_part=5)`, Then exactly 5 leave rows return, `count = 12`, `capped = true`, and `balance_after` was looked up at most 5 times. Given two leaves of the same employee, type and start date, Then one lookup serves both.
- **AC-25** Given the existing query-count test, Then it still passes at BUDGET = 25 for its present fixture, and a **new** test measures statements for `get_inbox(rows_per_part=5)` with 5 leave rows carrying balances and writes the measured number in the test. If that number is above 25, the pull request says so for Surbhi before merge. (OPS-17; I do not know the number, it is not measured.)
- **AC-26** Given the new JS reads a reply with **no** `balance_after` key (old server, new page), Then the row draws with no balance text and no "undefined" (OPS-26).
- **AC-27** *(reworded 6 Dec 2026, see 23.2)* Given "See all 12", When pressed, Then one more `get_inbox` call with `rows_per_part=50` returns up to 50 leave rows, each with `balance_after`; given N > 50, the group says "Showing the first 50 of {N}" (existing wording).
- **AC-28** Given a leave row, When Approve is pressed, Then the page sends a **POST** to `alvoraa_portal.hr_api.action_leave` with `{leave_id, action: "approve"}` and no reason; the row leaves; header and badge fall by 1; toast "Approved. {name}'s leave is approved."
- **AC-29** Given Decline, Then the reason box (same words and rules as AC-11) opens and sends `{leave_id, action: "reject", reason}`; toast "Declined. {first name} will see your reason." The server refuses an empty reason and a 141-letter reason when called directly (`hr_api.py:1088-1092`, PRIV-4). The reason box says the employee will read it.
- **AC-30** **Dependency gate (ALV-594).** Given the named approver, When a real HTTP **GET** is made to `/api/method/alvoraa_portal.hr_api.action_leave?leave_id=..&action=approve`, Then the response is refused (403 or 405) and the leave stays Open; a POST with no CSRF token from a logged-in browser session is refused; a POST with the token works. **Break-check:** remove `methods=["POST"]` and watch the GET test fail. This test belongs to ALV-594; 099's pull request must show it green on `dev`.

### US-5 · expense

- **AC-31** Given an expense row, Then it shows name, type, amount in bold formatted as the existing sheet formats it [engineer to name the helper; **not checked**], date, note, "View bill" or "No bill attached", and the line "Approving sends it to accounts. You cannot take it back here." Oracle: exact key set of an `expense_approvals` row unchanged (no file name, no URL, no bank, no account).
- **AC-32** Given "View bill", When tapped, Then the page POSTs `expense_evidence.open_evidence` (rate-limited, one file per tap, `:633-635`). `get_inbox` never carries the file.
- **AC-33** Given Approve, Then `decide_expense({name, action: "approve"})` is POSTed; row leaves; badge falls by 1; toast "Approved. {name}'s claim of {amount} goes to accounts." Given Decline with a reason of 1 to 140 letters, Then `action: "decline"` and the reason are sent.
- **AC-34** Given a person who is not the claim's `expense_approver`, or who raised the claim, When they call `decide_expense` with a real name, Then it is refused with the server's sentence and a log line (`hr_api.py:2613`, `:2615`).
- **AC-35** Given two rapid Approve taps, Then the claim is approved once (`decide_expense` locks the row, `hr_api.py:2610`).

### US-6 · goal updates, shift requests, policies, caps

- **AC-36** Given a goal-update row, When "Open" is pressed, Then it opens the same screen the Notifications "Open" opens today (`HM_SCREEN.goal_update = "team"`, `portal.js:8166`). Given a policy row, "Read" opens the policies screen (`HM_SCREEN.policy = "policies"`).
- **AC-37** **SUPERSEDED (Surbhi, Q1: build the shift decide).** The old default (no shift group) is withdrawn. The shift group is drawn and counted; see US-14, AC-83 to AC-89.
- **AC-38** Given more than 5 rows in a group (leave, expense, goal, policy), Then 5 are drawn and "See all {N}" is shown, with N = the part's `count`. Pressing it calls `get_inbox` once with `rows_per_part=50` (the part cap; *reworded 6 Dec 2026, see 23.2*; it used to say "without the limit").
- **AC-39** Given a feature switched off for the person's company (Expense Claim locked by `module_access`, `inbox_api.py:225`), Then the expense group is absent, the other groups draw, and `get_inbox` does not throw (the part's `available` is false). Oracle: lock one DocType on a test site, compare.
- **AC-40** Given every group empty and nothing not-yours-yet, Then the empty state shows (AC-42).

### US-7 · header and states

- **AC-41** Given the header, Then its words are: `"{n} waiting for you."`; with quiet rows `"{n} waiting for you. {m} more are not yours yet."` (`"1 more is not yours yet."` for one); with none `"Nothing is waiting for you."` or `"Nothing is waiting for you. {m} are not yours yet."` (`"1 is not yours yet."`). It is a polite live region. Oracle: DOM text.
- **AC-42** Given nothing waiting and nothing quiet, Then the page shows a tick, "Nothing is waiting for you." and "Attendance fixes, leave, expenses, goal updates and policies that need you will appear here. The number on the Approvals menu item goes away when this page is clear." No button.
- **AC-43** Given the last pressable row is decided, Then the page redraws as AC-42 (or "Nothing is waiting for you. {m} are not yours yet." if quiet rows remain), the badge disappears, and **no** `get_nav_counts` call is made.
- **AC-44** Given the page opens, Then grey skeleton blocks show within 300 ms (NFR) and there is no spinner.
- **AC-45** Given either `get_inbox` or `to_review` fails (HTTP 500 or no network), Then the page shows "Could not load this page." / "Check your connection and try again. Nothing has been lost." and a "Try again" button that reloads both calls; **it does not draw a half page or say "Nothing is waiting"**. Oracle: stub each call to fail in turn.
- **AC-46** Given the person is refused or the network drops on a decide call, Then the server's sentence (or the existing "may have gone through" sentence, `mayHaveGone`) shows on the row, the buttons come back, the row stays.

### US-8 · pointer line and re-pointed Open

- **AC-47** Given at least one pressable fix, When Attendance opens, Then, where the cards used to be, one line reads "{n} attendance fix is waiting for you. They moved to Approvals." (plural "fixes are") with a link "Open Approvals". It has no dismiss. At 0 pressable it is gone. It never shows to a manager without the submit right.
- **AC-48** Given the pointer link, When pressed, Then Approvals opens.
- **AC-49** Given an attendance-fix row in Notifications or Home "Pending for you", When "Open" is pressed, Then `#approvals` opens (`HM_SCREEN.attendance_fix` changes from `"att-record"` to `"approvals"`), and **Back returns to the screen the person came from**.
- **AC-50** Given the route, Then the address is exactly `#approvals`. After opening and after a decision, `location.href` and `history.state` contain no name, id, date or reason, and `document.title` holds no person's name (SEC-7).
- **AC-51** Given the two HR cards ("Before payroll", register notice), Then they stay on Attendance, unchanged (Surbhi: stay).

### US-9 · HR login with no company

- **AC-52** Given a user with role HR Manager, an Employee record set to Left, and no Company User Permission, When `to_review` runs, Then it returns `[]`; `get_nav_counts` shows attendance count 0.
- **AC-53** Given an active HR Manager of company A only, Then they see only company A's rows. Given an HR Manager with Company permissions on A and B, Then both. Given a System Manager, Then every company. Given a Shift Supervisor with submit and no HR role, Then the list is unchanged from today's behaviour.
- **AC-54** Each of AC-52 and AC-53 has a break-check: revert the one-line change and watch AC-52 fail.

### US-10 · must-not

- **AC-55** Given an employee (no submit right, nobody names them as approver), When they call `to_review` directly, Then PermissionError; When they call `get_inbox`, Then every approval part has `count = 0` and no rows.
- **AC-56** Given a forged leave id, expense name or request name belonging to someone else, When a non-approver calls each decide function, Then each is refused with the server's sentence, and **one line is written to the `security` logger per refusal** (assert on the logger at INFO, and once on the real log file on the test bench; ALV-391 shows a mocked logger can pass while the file stays empty). Oracle: log line present.
- **AC-57** Given a `decided_as` value in a `decide` request body, Then the stored value is the server's own (existing test pattern 045).
- **AC-58** Given a person's text: an expense note, an explanation and a decline reason each equal to `<img src=x onerror=alert(1)>`, and an employee name containing `"`, Then each renders as plain text, nothing runs, and the buttons still decide the right row. New rows pass ids through `data-` attributes and one delegated handler; **no id sits inside an inline `onclick` string**. Oracle: DOM test plus a grep gate over the new drawing code.
- **AC-59** Given an HR caller with an open request of their own, Then it is not on the page (`my_requests` never drawn, SEC-2).
- **AC-60** Given a manager outside the reporting line, When they call `action_leave` for a leave that does not name them, Then refused (`hr_api.py:1108`).
- **AC-61** Given the new code, Then no `ignore_permissions` and no `frappe.db.sql` is added (diff check), and no reason or name is written to a browser console or server log (OPS-12e).

### US-11 · phone and laptop

- **AC-62** Given a 360 px window, Then each row's buttons sit on **their own line under the facts, right-aligned**, at least 44 px tall and 96 px wide, 8 px apart; "See their month" is an underlined text link with a 44 px tap area at the end of the facts; **no sideways scroll**; the reason box text is 16 px. Oracle: measured in a browser test as the prototype was.
- **AC-63** Given a laptop window, Then buttons are right-aligned on the same line as the facts, 34 px high, labelled "See their month", "Approve", "Decline" on attendance; "Approve", "Decline" on leave and expense; "Open" on goal; "Read" on policies.
- **AC-64** Given the bottom bar, Then it shows Home, Attendance, Approvals (only when gated), Finances. (Today: Home, Attendance, Finances and a hidden Trends item, `drawers.html:67-90`.)
- **AC-65** Given keyboard and screen reader, Then every control is a real `button` (the new nav item too, as Notifications is, `frame.html:62`), the focus ring is visible, Escape cancels an open reason box, colour is never the only signal, and every string is wrapped for translation (`drT` / `_()`). Hindi is **not** wired (ALV-462), so English only.

### US-12 · timing and release

- **AC-66** Given the page opens, Then it makes at most these calls: `get_inbox`, and `to_review` (only if `may_review`). It does not call `get_nav_counts`. There is no timer, no polling and no `Cache-Control` set on the two calls (OPS-2, OPS-11, OPS-20). Oracle: network log plus a grep gate for `setInterval` in the new code.
- **AC-67** **Release gate (OPS-19, P1).** Given a copy of DTC data (`REHEARSAL.md` style), When `get_nav_counts` runs as an HR user, Then the milliseconds are written into `07-devops-inputs.md` and are inside the 2.5 s page budget. If not, the fix is the "20+" cap on the attendance count (a Surbhi decision, OPS-19), **never a cache**.
- **AC-68** Given the same copy, Then `get_inbox(rows_per_part=5)` and `to_review(limit=100)` times as HR with 5 and then 50 waiting leaves are written into `07`.
- **AC-69** Given a deploy, Then `sites/assets/assets.json` in the sites volume is compared with the image's, the page is hard-reloaded, and the item is seen on **the right stack** (`compose-*` production, `devstack-*` dev); proven three ways (pin file, container, file).
- **AC-70** Given the release, Then there is **no** migration, patch or new field: `patches.txt` and every DocType JSON are unchanged in the diff. Rollback is redeploy of the previous tag with migrations off (OPS-27); the previous tag in `alvoraa-app` is confirmed before release [not checked].
- **AC-71** Given the first 7 days after release, Then Frappe's Error Log is checked for titles containing `inbox`, `get_inbox`, `action_leave`, `decide_expense`, `approvals`; and the Email Queue and Scheduled Job Log are not growing from a loop (OPS-24). Owner: devops.

## 8 · Edge cases (only those that can happen)

| # | Case | What must happen |
|---|---|---|
| 8.1 | **Empty** | AC-42 |
| 8.2 | **Load failure** | AC-45. A part that throws on the server cannot break the others (parts guard `_may_read`, `inbox_api.py:225`). A balance that fails shows no balance (AC-22) |
| 8.3 | **More than 5 / 10** | AC-38 (5 per group), AC-9 area: attendance draws the first 10 of the pressable rows; "See all {N}" shows the rest from the same `to_review` answer, **no second call**. N = `attendance_fixes` count from `get_inbox`. If `to_review` returned its 100 rows and the true count is larger, say "Showing the first 100 of {N}" |
| 8.4 | **A group is not yours yet** | AC-17. A request can sit in "Not yours yet" for up to two working days on the requester's holiday list, then moves to the main group on the next open. **The page never moves it by itself** (no timer) |
| 8.5 | **Two people deciding the same item** | The second person gets the server's sentence on the row (AC-46); the row stays until the page is opened again. I chose this over an automatic reload because a reload on every refusal is a third call and the case is rare (one HR person at DTC, per the brief's `[ASSUMPTION]`). The leave decide has no row lock (01c section 9, `hr_api.py:1086`); AC-28 plus a **characterisation test** "two quick taps approve once" must run, and if it fails it is a found defect to report, not a pass to hide |
| 8.6 | **Last item approved** | AC-43 |
| 8.7 | **Feature switched off for a company** | AC-39 |
| 8.8 | **Person with no Employee record** | Leave, expense, goal and shift parts need an Employee (`who.employee`) and return nothing; attendance may still show if they hold the submit right. The item shows by the gate |
| 8.9 | **Approver who is also the employee** | Their own leave and claims are excluded from the rows (`employee != my own`, `inbox_api.py:524`) and are counted once under "my requests" |
| 8.10 | **Leaver or manager change mid-flow** | The server decides at the moment of the tap; the page shows the sentence. Unchanged |
| 8.11 | **Half-day, back-dated leave, holidays, multi-company** | `total_leave_days` comes from Frappe HR, already net of holidays and half days. `balance_after` uses that figure. A leave starting in a past allocation period uses that period's balance (`get_leave_allocation_records(employee, date, ...)`, `:1066`). Multi-company: scope by `permitted_companies` |
| 8.12 | **Two waiting leaves, same person, same type** | Each row shows the balance after **its own** days only. Approving both could take the balance below zero; the page does not warn. Frappe HR's own rule at approval time decides. **Risk, stated so nobody is surprised** |
| 8.13 | **Re-hired employee, duplicate records, cancelled or amended documents** | Inherited from the existing parts. A cancelled leave is not Open, so not listed. Nothing new |
| 8.14 | **Time zone** | `waiting_since` is a date string from the server; "waiting 2 days" is counted in the browser from that date. [ASSUMPTION] same as the Notifications page today; engineer to reuse its helper |
| 8.15 | **CXO who holds the submit right** | The gate shows them the item (Section 3). Brief says CXO "no change". **Q5** |
| 8.16 | **Page opened in two tabs** | Each draws its own copy; a decision in one makes the other's row fail with the server sentence (8.5) |

## 9 · Non-functional requirements (from `nfr-budget.md` and 07 §3)

| Item | Requirement for this slice |
|---|---|
| Volume [ASSUMPTION per brief] | One HR person at DTC (441 employees), a queue of tens. Largest plausible: hundreds of waiting fixes |
| Opening the page | Skeleton at once (300 ms). Two calls, in parallel. Inside the 2.5 s page budget. **Numbers not measured; AC-67, AC-68 make them a gate** |
| Server cost | `get_inbox` queries bounded by the existing test (BUDGET 25) plus the balance rows, measured (AC-25). `to_review` cost unchanged. `get_nav_counts` unchanged and runs once per load (OPS-3: the attendance part reads the whole queue and checks permission per row; the cost grows with the queue; this is why the "20+" fallback exists) |
| Page size | Groups cut at 5 and attendance at 10; so a row count that measured 6,744 px for 100 rows (`portal.js:8801` comment) is not reached |
| Bundle | No new file. Everything is in `portal.js` and the two templates (OPS-7). `portal.js` is 1,474,969 bytes raw, 396,288 gzipped (07 §2, measured there); growth is the group drawing, the cards are moved |
| Background jobs, queues | **None** |
| Caching | **None.** No Redis key, no `Cache-Control` (OPS-5, OPS-11) |
| Timers | **None** (OPS-2) |
| Rate limits | **None added** (OPS-22) |
| Retention | Nothing stored by this slice |
| Personal data | In transit on the same calls as today; plus one balance figure (section 10) |

## 10 · Compliance-impact sub-analysis (not a lawyer; builds on 01c, nothing contradicted)

### 10.1 Data touched

| Field / object | Class | Purpose it was collected for | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Leave rows: name, type, dates, days, waiting since | sensitive (a leave type can imply health) | Decide the leave | As recorded for Leave Application (employment) | No |
| **Leave: `balance_after`** | internal / personal | Decide the leave | Same | **New value shown, not collected, not stored.** Why needed: Surbhi decided the approver must see the cost to the balance on the row |
| Leave description | sensitive | n/a | n/a | **Stays not sent** (PRIV-1) |
| Expense: name, type, date, amount, first line's note, bill yes/no; bill file | sensitive (money; a bill may hold card or address) | Decide the claim | As recorded | No |
| Attendance card: employee, dates, category, explanation, held punches, punch-fix times, evidence yes/no | sensitive | Decide the correction | As recorded (counsel notes 21 and 27 Nov) | No |
| Decline reason typed by the approver | personal | Tell the employee | Same | No (already kept) |
| Badge and counts | internal | Say there is work | n/a | No |

### 10.2 Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| Reasonable security safeguards; access control; logs of access | DPDP Act 2023 s.8(5); DPDP Rules 2025 r.6(1)(b),(c) (01c section 7; in force 13 May 2027 per baseline) | Server scope on every decide and list; a trace of refusals | SEC-3, SEC-6, SEC-8 (existing `access.log_refusal`); AC-52 to AC-56 |
| Data minimisation | DPDP baseline section 2 | Show one number, no description, no file name | PRIV-1, PRIV-3; AC-19, AC-31 |
| No state change on a GET | OWASP ASVS (01c section 7) | Leave decide POST only | SEC-4 = ALV-594; AC-30 |
| Output encoding | ASVS | Escape every person's text | SEC-5; AC-58 |

`compliance-feature-map.md` was read as instructed in the boot sequence by the team's rule; **I did not re-open it for this spec and cite no row from it. Not checked.** Nothing here is a new obligation.

### 10.3 Visibility delta

| Who sees something new | What | Negative cases |
|---|---|---|
| The named leave approver | One number: their report's balance after this leave | Not shown to anyone who is not already shown the row; not to an approver the Frappe HR check refuses (AC-22); not in a count, a notification, a log or the address |
| HR with a company | Nothing new (the attendance list is the same people as on Attendance today) | A departed or company-less HR login now sees **less** (AC-52) |
| Everyone | Leave and expense decisions on one tap with no sheet | The reason for absence is **not** shown; no colleague's reason in any notification |

Not shown to: employees with nothing to decide; managers outside the line; HR outside their companies and branches; the raiser, as decider.

### 10.4 Decision automation

**None.** The system decides nothing. The accountable human is the approver who presses the button. They are told the facts they see (and, on decline, they must write the reason the employee reads). The employee is told by the existing notification. They contest through their manager or HR as today. "Balance after" is arithmetic, not a recommendation, and the page offers no default choice.

### 10.5 Retention and deletion

**Nothing changes.** Nothing is stored. The decision records follow the existing retention for Leave Application, Expense Claim and Attendance Request. Page state lives only in memory.

### 10.6 Open compliance questions

| Question | Who decides | Blocks |
|---|---|---|
| SEC-6 narrowing (01c Q1) | Surbhi: **decided** ("an empty list") | Nothing |
| Non-HR role with the submit right sees every company's queue (01c Q2, R2) | Surbhi | Nothing in 099; stays an accepted-or-not risk |
| HR who files leave for someone and then approves it (01c Q3) | Surbhi | Nothing in 099 |
| Whether the log files on dev and production receive lines now (01c R3) | devops | AC-56's real-file half |

### 10.7 AI features

None. No AI feature, no rating, inference or monitoring. Nothing in the slice touches a prohibited capability.

## 11 · Data migration and backfill

**Nothing.** No field, no patch, no data change. Existing tenants: the new item appears on the next page load after the deploy. Rollback: redeploy the previous tag with migrations off (AC-70). Mixed release window: new server with old JS (an extra key, harmless); old server with new JS (no `balance_after`, no `may_review`): AC-26 requires no balance text and no "undefined"; **a missing `may_review` is treated as false and the item then shows only when a count is above 0** [proposal, AC-1 variant to be tested]. Server and page ship in one deploy (OPS-14, OPS-26).

## 12 · Notifications and messages

**No new email, bell item or push.** Deciding uses the unchanged paths: the existing leave, expense and attendance notifications go to the employee. Nothing about this page is sent to a peer. A leave reason (description) is never in a notification and is not in the row.

On-screen copy (from `01b` and the prototype; all marked for translation):

| Where | Exact copy |
|---|---|
| Nav item / bottom bar | "Approvals" |
| Page title | "Approvals" |
| Groups | "Attendance fixes", "Leave", "Expenses", "Goal updates", "Shift requests" (only if Q1), "Policies to read", "Not yours yet" |
| Header | AC-41 |
| Buttons | "See their month", "Approve", "Decline", "Open", "Read", "View bill", "Cancel", "Send decline", "Try again", "Open Approvals", "See all {N}" |
| Facts | "balance after {n} days", "waiting {n} days", "waiting since today", "No bill attached", "Evidence attached" |
| Expense line | "Approving sends it to accounts. You cannot take it back here." |
| Decline box | "Why are you declining? {first name} will read this." / empty: "Write a short reason first." |
| Quiet note | "Not in the number on the menu. Each says when it comes to you." |
| Quiet first sentence | the server's `not_yet` sentence, or "Not to decide: you raised it" [wording from 01b; the prototype shows "Not to decide: you raised it" and the data line "Not yours to decide"; **the engineer takes the server's own sentence where one exists**] |
| Empty | AC-42 |
| Failure | "Could not load this page." / "Check your connection and try again. Nothing has been lost." |
| Toasts | "Approved. {name} is told." / "Approved. {name}'s leave is approved." / "Approved. {name}'s claim of {amount} goes to accounts." / "Declined. {first name} will see your reason." |
| Pointer on Attendance | "{n} attendance fix is waiting for you. They moved to Approvals." + "Open Approvals" |

Never leak: a leave reason, a colleague's name in a count, a bill file name or URL.

## 13 · Localisation and accessibility

Every string above goes through the portal's translation call. Hindi is not wired today (ALV-462: all 585 users are `en`, `hi.csv` has 1 line of 1,305; from memory notes, not re-checked), so the spec is English only and strings are short and plain. Dates and amounts: same helpers as the existing screens. Phone: AC-62, AC-64. A frontline worker on a phone sees one column with the same rows. WCAG 2.2 AA items as measured in the prototype: AC-65.

## 14 · Audit and traceability of the system itself

| What | Recorded by | Reconstructable a year later? |
|---|---|---|
| Who decided a leave, when | Leave Application (workflow fields, `modified_by`, Version) | Yes, as today |
| Who decided an expense | Expense Claim record | Yes |
| Who decided a fix, in what capacity | Attendance Request, `decided_as` set by the server (`:1874`, `:2189`) | Yes |
| A refused decision | `security` logger (`access.log_refusal`, `access.py:71`) | **Not proven on dev or production** (ALV-391 history; 01c R3) |
| A forged-link leave approval | Only the leave's own record | Closed by ALV-594 |
| Who opened the Approvals page | **Not recorded.** No new data is read; I removed a "view log" (01c subtract pass) | n/a |

## 15 · Release and operations notes (from 07)

Server and page in one deploy; no migration; compare `assets.json` after (AC-69); watch Error Log 7 days (AC-71). `frame.html` and `drawers.html` are templates; `portal.js` is an asset and may lag for minutes (OPS-14). Run cost: no new container, queue, volume or dependency.

## 16 · Subtract pass

**Removed from my own draft:** a separate "See all" endpoint (an optional argument does it); a browser-side cap (it would pay for 50 balance lookups); a new reason-length rule on attendance decline (kept the browser's 140 box only, server rule untouched); a story for "CXO card view"; an automatic reload after a refused decision; a new Error Log table; a story for the Home "Pending for you" sheet (D4: no change). **Not removed, and why:** `may_review` (without it the item cannot show for a supervisor with nothing waiting); `rows_per_part` (without it the balance cost is 50 rows); the pointer line (Surbhi decided yes).

## 17 · Traceability

"Test" column: every row is a claim that a test will exist. **No test for 099 exists yet.** "Planned" means an AC is written and the test engineer owns the test; "existing" names a file that already guards the old behaviour.

### 17.1 Brief (`01-product-brief.md`)

| Source | Line | Story | ACs | Status |
|---|---|---|---|---|
| Brief §1 | One page called Approvals for HR and manager | US-1, US-2 | AC-1, AC-9 | covered (planned tests) |
| Brief §4 in 1 | Sidebar item and phone label, only for people who can decide; employees none; typed address drops to Home | US-1, US-10 | AC-1..6, AC-55 | covered |
| Brief §4 in 2 | Attendance cards moved as they are, off Attendance | US-2 | AC-8..15 | covered |
| Brief §4 in 3 | Other kinds below | US-4, US-5, US-6 | AC-19..40 | covered |
| Brief §4 in 4 | Badge = `get_nav_counts` number, one writer | US-1 | AC-4, AC-43, AC-66 | covered |
| Brief §4 in 5 | Inbox "Open" lands on Approvals | US-8 | AC-49 | covered |
| Brief §4 before ship | Gate on the server; feature-off group hidden; compare assets.json | US-1, US-6, US-12 | AC-39, AC-55, AC-69 | covered |
| Brief §4 later / not doing | Held days, bulk decide, filters, snooze, digests, shift/advance screens, moving the two HR cards, new call/cache/timer | none | AC-51 (HR cards stay), AC-66 (no timer, no cache) | **not adopted: Surbhi gate decision 2 (held days out) and brief §4.** Shift decide screen: see Q1 |
| Brief §7 | Persona rows (HR, 360 px manager, manager without right, CXO, employee, supervisor) | US-1, US-3, US-10, US-11 | AC-2, AC-16, AC-55, AC-62; CXO see Q5 | covered; CXO partly open |
| Brief §8 | WOW: header sentence, after last Approve "Nothing is waiting for you.", badge gone | US-7 | AC-41, AC-43 | covered |
| Brief §10 | "2 taps or fewer from any screen" | US-1, US-8 | AC-1, AC-49 | covered by the badge being on every page; the time measure is a usability test (01b plan), **not an automated AC**. **Gap noted** |
| Brief §10 | Employees who can open the page = 0 | US-10 | AC-5, AC-6, AC-55 | covered |
| Brief §10 | Bell count equals cards you can press | US-1 | AC-4 | covered |
| Brief §10 | Share of fixes decided within 2 days | none | none | **Not an AC.** Measured by one query before and after (PM). Gap, deliberate |
| Brief §11 | Raiser cannot approve; HR waits two days; `decided_as`; scope; `seen` token | US-2 | AC-10..14, AC-57 | covered |
| Brief §11 | Whole-team view hides the block today | US-2 | AC-15 | covered |
| Brief §11 | Two places is worse than one: move, not copy | US-2 | AC-8 | covered |
| Brief §14 / kill criteria | Stop and shrink if X | n/a | n/a | not an AC; process note |
| Gate decision 1 | Build; existing count; no new endpoint, DocType, cache or polling | US-1..US-12 | AC-66, AC-70 | covered |
| Gate decision 2 | All kinds; held days out | US-4..6 | AC-19..40 | covered, except shift (Q1) |
| Gate decision 3 | Anyone with something to decide; employees never; rights not widened | US-1, US-10 | AC-2, AC-3, AC-5, AC-55 | covered |
| Gate decision 4 | "Not yours yet" quiet, uncounted, with the date | US-3 | AC-4, AC-17 | covered |
| Open (brief) | Pointer line on Attendance | US-8 | AC-47 | covered (Surbhi D1 yes) |
| Open (brief) | Customer evidence of "cannot find a fix" | none | none | **open, owner PM; blocks nothing** |

### 17.2 Prototype v3 / design (`01b`)

| Source | Screen or state | Story | ACs | Status |
|---|---|---|---|---|
| Prototype | HR scenario: sidebar, six groups, quiet group | US-1..7 | AC-1, AC-9, AC-19, AC-31, AC-36, AC-41 | covered |
| Prototype | Manager phone: leave only, bottom bar badge 2 | US-1, US-11 | AC-2, AC-16, AC-62, AC-64 | covered |
| Prototype | Only not-yours-yet | US-3, US-7 | AC-41, AC-43 | covered |
| Prototype | Empty | US-7 | AC-42 | covered |
| Prototype | Loading | US-7 | AC-44 | covered |
| Prototype | Load fails | US-7 | AC-45 | covered |
| Prototype | Employee (no item; typed address opens Home) | US-1, US-10 | AC-5, AC-6 | covered |
| Prototype | Attendance page with and without pointer | US-8 | AC-47, AC-8, AC-51 | covered |
| Prototype | Decline box on the row, empty-reason error | US-2, US-4, US-5 | AC-11, AC-29, AC-33 | covered |
| Prototype | Goal / shift / policy "Opens the same screen as today" | US-6 | AC-36, AC-37 | covered; shift per Q1 |
| Prototype | Toasts | US-2, US-4, US-5 | AC-10, AC-28, AC-33 | covered |
| 01b v3 | One line, actions right, two lines of facts | US-11 | AC-63 | covered |
| 01b v3.2 | Phone: buttons on their own line, 44 px, 96 px, 8 px | US-11 | AC-62 | covered |
| 01b v3 | "See their month" a link on the phone | US-11 | AC-62 | covered (designer's default; not separately confirmed by Surbhi) |
| 01b v3 | Balance after shown | US-4 | AC-19..27 | covered |
| 01b v3 | Expenses inline with "View bill" and the "cannot take it back" line | US-5 | AC-31..33 | covered |
| 01b D1 | Pointer line (yes) | US-8 | AC-47 | covered |
| 01b D2 | Item right after Attendance | US-1 | AC-1, AC-7 | covered |
| 01b D3 | Policies last, counted | US-1, US-6 | AC-4, AC-36 | covered |
| 01b D4 | Home "Pending for you" sheet keeps deciding | none | none | **not adopted as a change; PM default "no change". No AC needed; stated in section 16** |
| 01b D5 | Whole team hides cards today; not on the new page | US-2 | AC-15 | covered |
| 01b AP8 | Open lands on `#approvals`, Back returns | US-8 | AC-49 | covered |
| 01b "for the analyst" 1-7 | The seven criteria | US-1..US-8 | AC-1..7, AC-4, AC-10..14, AC-39, AC-49, AC-47, AC-41..45 | covered |
| 01b | Accessibility list | US-11 | AC-65 | covered |
| 01b | Usability test (5 users, under a minute) | none | none | **Not automated. Process step before sign-off; owner UX. Gap, deliberate** |
| 01b "Not in this slice" | Hindi strings, filters, bulk, snooze, held days, Team View cleanup | none | none | **not adopted: brief section 4 and Surbhi gate decision 2** |

### 17.3 Security and privacy (`01c`)

| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 gate is cosmetic; server is the gate; one boolean | US-1, US-10 | AC-1..6, AC-55 | covered |
| SEC-2 only approval rows, never my_requests | US-6, US-10 | AC-40, AC-59 | covered |
| SEC-3 existing decide functions, no `decided_as`, no `ignore_permissions` | US-2, 4, 5, 10 | AC-10, AC-28, AC-33, AC-56, AC-57, AC-61 | covered |
| SEC-4 `action_leave` POST only | dependency (ALV-594) | AC-30 | **covered as a gate on someone else's fix.** Surbhi: fixed now, on its own |
| SEC-5 values drawn as text; ids through `data-` | US-10 | AC-58 | covered |
| SEC-6 HR with no company gets an empty queue | US-9 | AC-52..54 | covered (Surbhi decided) |
| SEC-7 nothing in the address | US-8 | AC-50 | covered |
| SEC-8 refusals still logged | US-10 | AC-56 | covered (real-file half depends on 01c R3) |
| PRIV-1 same facts plus balance after | US-4, US-5 | AC-19, AC-31 | covered |
| PRIV-2 not-yours-yet only from `to_review`, server sentence, never counted | US-3 | AC-4, AC-17 | covered |
| PRIV-3 balance minimal, fails soft, never in `get_nav_counts` | US-4 | AC-21..24 | covered |
| PRIV-4 decline reason 1 to 140, box says employee reads it | US-4, US-5 | AC-29, AC-33 | covered |
| 01c Q1 | US-9 | AC-52 | decided |
| 01c Q2 / R2 | none | none | **open, Surbhi; not changed by 099** |
| 01c Q3 | none | none | **open, Surbhi; separate ticket** |
| 01c R3 log files receive lines | none | AC-56 (partly) | **open, devops** |
| 01c section 9 worries (no row lock on `action_leave`; `&amp;` shown twice) | US-4 | 8.5, AC-35; **no AC for `&amp;`** | lock: characterisation test; `&amp;` wording bug **gap, not checked on screen** |
| 01c section 9, `to_review` builds a punch-fix card for a non-HR reviewer who cannot decide it | US-3 | AC-17 | noted, same as today |

### 17.4 DevOps (`07`)

| ID | Story | ACs | Status |
|---|---|---|---|
| OPS-1 reuse inbox and counts; held days only if missing | US-1 | AC-66 | covered; held days out of scope (Surbhi) |
| OPS-2 one call per load, no timer | US-12 | AC-66 | covered |
| OPS-3 measure `get_nav_counts` for HR | US-12 | AC-67 | covered as a release gate; **number unknown** |
| OPS-4 gate on the server and the submit right | US-1 | AC-2, AC-3, AC-55 | covered |
| OPS-5 no cache | US-12 | AC-66 | covered |
| OPS-6 compare assets.json | US-12 | AC-69 | covered (release step) |
| OPS-7 no new file | US-12 | AC-66 (grep gate), section 9 | covered |
| OPS-8 three calls, only two new work, do not call `get_nav_counts` again | US-12 | AC-66 | covered |
| OPS-9 badge: measure; "99+" or "20+" only if needed | US-12 | AC-67 | covered; conditional |
| OPS-10 cap groups at 5, attendance 10 | US-2, US-6 | AC-38, section 8.3 | covered (Surbhi: "5 leaves and 10 attendance is fine") |
| OPS-11 no cache, no timer | US-12 | AC-66 | covered |
| OPS-12 route privacy (a-e) | US-8, US-10 | AC-6, AC-50, AC-55, AC-61 | covered |
| OPS-13 `?v=` stamp | US-12 | AC-69 | covered |
| OPS-14 server and page together; template then asset | US-12 | section 11, AC-26 | covered |
| OPS-15 balance only for rows being drawn, in `rows_fn` and `ROW_KEYS`, None for LWP | US-4 | AC-19..24 | covered |
| OPS-16 caps: 5 / 10, `limit` not a browser cut; Surbhi decided | US-4, US-6 | AC-24, AC-27, AC-38 | covered; **decided** |
| OPS-17 query-count test, DTC-size timing | US-4, US-12 | AC-25, AC-68 | covered; number to be measured |
| OPS-18 batch per (employee, type) | US-4 | AC-24 | **adapted** to (employee, type, from date): the balance depends on the date. Engineer may widen if proven safe |
| OPS-19 gate before release; "20+" only if needed | US-12 | AC-67 | covered; conditional |
| OPS-20 no polling, no cache, redraw from the response | US-7 | AC-43, AC-66 | covered |
| OPS-21 route rule, employee refused on both calls | US-10 | AC-6, AC-55 | covered |
| OPS-22 no new rate limit | US-12 | none (a "do not do") | **not an AC; nothing to test.** nginx `kinexus_api` coverage not checked |
| OPS-23 reuse `action_leave` and `decide_expense` unchanged; `reject` / `decline` words | US-4, US-5 | AC-28, AC-29, AC-33 | covered |
| OPS-24 Error Log titles for 7 days, balance failure entry | US-4, US-12 | AC-22, AC-71 | covered |
| OPS-25 asset stamp check, name the stack | US-12 | AC-69 | covered |
| OPS-26 new JS with no `balance_after` shows no balance | US-4 | AC-26 | covered |
| OPS-27 rollback, no migration | US-12 | AC-70 | covered; previous tag not checked |

**Untraced items (no AC):** brief success measure "share of fixes decided in 2 days" (a before-and-after query, PM owns); usability test (UX owns); OPS-22 (a "do not"); 01c `&amp;` double-escape on a decline reason; customer evidence question. All five are deliberate or owned elsewhere, none is hidden.

## 18 · Open questions (owner, and what each blocks)

| # | Question | Owner | My default | Blocks |
|---|---|---|---|---|
| **Q1 (RESOLVED: build it, section 22)** | Shift requests: gate decision 2 says on the page; no screen decides one, so the row's button goes nowhere. Draw it read-only, drop it, or build a decide screen? | **Surbhi** | Do not draw or count the group (AC-37) | AC-37 and one group; not the first day of work |
| **Q2 (RESOLVED, Surbhi: get_leave_balance_on, fails soft)** | Balance source: `get_leave_balance_on` (as 01c; **a refused approver sees no balance**, and DTC can name non-default approvers) or the portal's `_ledger_leave_balances` (shows a balance to every named approver, heavier per row)? | **Surbhi**, with security | `get_leave_balance_on` (matches 01c, fail closed) | AC-22 expectation. Cost to her: some DTC leave rows may show no balance |
| Q3 | `may_review` boolean also on `get_inbox`, not only `get_nav_counts` (01c SEC-1 names the latter) | security engineer | Yes, both | AC-1 on a page where Home asked first |
| Q4 | **RESOLVED (Surbhi): 5 rows then "See all".** | Surbhi | 5 | AC-18 |
| Q5 | A CXO who holds the submit right (System Manager) sees the item and cards. Brief says "no change" for CXO | Surbhi | Yes, same gate for everyone | AC-1 scope; wording only |
| Q6 | **RESOLVED (Surbhi): the row says who decided it and drops off; nothing changes twice (see AC-76, AC-88).** Was: Row decided by someone else: the row stays with the server's sentence until the page is opened again (8.5). Fine, or reload once after a refusal? | Surbhi | Stay (no extra call) | AC-46 |
| Q7 | Attendance decline reason: the new box limits to 140 letters. The server has no stated limit for attendance (`decide`, `:2194`, stores as typed; **not checked for any rule beyond non-empty**). Keep 140 for all three? | Surbhi | 140 in the browser only | AC-11 |
| Q8 | Phone "See their month" as a text link (designer default, not separately confirmed) | Surbhi | Link | AC-62 |
| Q9 | Customer evidence that HR could not find a waiting fix | PM | n/a | Nothing |

## 19 · Assumptions

- `[ASSUMPTION]` DTC has one HR user and a queue of tens (brief).
- `[ASSUMPTION]` The "Attendance" the brief names is the `att-record` panel; frame.html line 33 holds that item; the visible label was not read (the next item prints "Leave"). Engineer to confirm the label.
- `[ASSUMPTION]` "Waiting {n} days" is built in the browser from `waiting_since` as the Notifications page does (8.14).
- `[ASSUMPTION]` Open leaves leave no ledger entry, so "balance minus this application's days" is not a double count. Inferred from `get_leaves_for_period` reading ledger entries; **not run**.
- `[ASSUMPTION]` The 5-row cap applies to the quiet group (Q4).

## 20 · Definition of Ready: honest tick

| Box | Result |
|---|---|
| Brief: one user, one outcome; job in her words; competitive analysis; Kano class (proxy); persona rows; WOW; out of scope; approved | **Pass** (brief approved at the gate 6 Dec) |
| Design: prototype reviewed; feedback logged; every state designed | **Pass** (agreed at v3 / v3.2: "now its good"). Feedback logged in `ux-learnings.md`: **not checked** |
| `01c` with SEC and PRIV; `07` §1-3 with OPS | **Pass** |
| Gap analysis against what Frappe HR ships (read in source) | **Pass** (section 1; `get_leave_balance_on` and `validate_leave_access` read in this worktree) |
| Epic and stories: named personas, INVEST, sized, linked, "must not" story | **Pass** (US-10) |
| Every story has Given/When/Then with an oracle | **Pass** (95 numbered ACs; 94 live) |
| Traceability complete | **Pass with 5 named gaps** (section 17: deliberate or owned elsewhere; none hidden) |
| Permission matrix with negative cases | **Pass** |
| Edge cases | **Pass** (section 8). Mid-period joiner and probation: not relevant to approvals rows; leaver covered (8.10, AC-52) |
| NFR numbers pulled and made specific | **Partial**: budgets are named but the **query count and milliseconds are unmeasured** and are gates (AC-25, AC-67, AC-68). Honest, not fudged |
| Migration/backfill stated | **Pass** ("nothing") |
| Compliance sub-analysis | **Pass** (section 10). **`compliance-feature-map.md` not re-opened: not checked** |
| Every compliance question names a human and what it blocks | **Pass** (10.6) |
| No prohibited capability | **Pass** |
| Open questions have owners and none blocks day one | **Pass for day one** (nothing here blocks starting US-1, US-2, US-3, US-7, US-8, US-9). **Q1 blocks US-6's shift part; Q2 blocks the exact AC-22 behaviour of US-4; US-4 cannot merge until ALV-594 is on `dev`** |

**Verdict: Ready to start US-1, US-2, US-3, US-7, US-8, US-9, US-10, US-11. Ready, with Q2 and Q1 to answer, for US-4, US-5, US-6. Not ready to merge US-4 until ALV-594 lands. Two boxes are partial, none fail.** More than two failures would send the slice back; there are none.

## 21 · What I did not check

The running portal; `compliance-feature-map.md`; the real query count and milliseconds of `get_inbox` with balances and `get_nav_counts` on DTC-sized data; the visible sidebar label for Attendance; the helper that formats an expense amount; whether `security.log` receives lines on dev or production; whether any tenant has an HR login with no company; whether CXO accounts actually pass `has_permission(Attendance Request, submit)` on a site; nginx `kinexus_api` coverage; the previous production tag; `ux-learnings.md` entry for her v3 feedback.

## 22 · Update after Surbhi's answers (6 Dec 2026): shift requests decided on the row

Read for this update, in this worktree: `01c` Addendum A and "Surbhi's decisions on Addendum A"; the shift note at the end of `01b`; `shift_request.py` lines 55-90 and 150-167 and its `.json` (fields `employee`, `company`, `from_date`, `status`, `approver` exist, line 32-97); `hr_api.py:2590-2632` (`decide_expense`, the model), `:2910-2933` (`submit_shift_request`), `:1096-1106` (`action_leave`). Nothing run. **Proven** = read; **Inferred** = drawn from reading.

**Her answers (recorded):** Q1 build the shift decide now. Q2 `get_leave_balance_on`, fails soft. Q4 "Not yours yet" capped at 5 (AC-18 now decided). Q6 an item someone else already decided says who decided it and drops off. 01c Q4: ignore the browser's company (yes). 01c Q5: named approver only, no HR override on the page. 01c Q6: only requests starting **today or later** can be approved from the page; a past one says "ask HR". Q5, Q7, Q8 (spec numbering): defaults stand.

**Name clash to avoid:** "Q6" in section 18 is the already-decided answer; "01c Q6" is back-dating. Below, 01c's are written "01c-Q4/5/6".

### 22.1 Gap analysis for the new work

| # | Requirement | What exists (read) | Verdict | Cost |
|---|---|---|---|---|
| G13 | A decide path for a Shift Request from the portal | **None.** Frappe HR lets any HR User submit any Shift Request (role grant, no row filter) and `validate_approver` checks the approver field, not who is submitting (01c Addendum, `shift_request.py:107-117`). The row already comes from `inbox_api.py:902` (named approver, not own) | **Build new, smallest form:** one POST-only function `hr_api.decide_shift_request(name, action, reason=None)` that wraps Frappe's own `status` + `submit()` (SEC-9). No new DocType, field or setting | M |
| G14 | Decline reason | Shift Request has no reason field | **Reuse** the leave way: a Comment with subject `DECLINE_REASON_SUBJECT`, escaped (SEC-13). No field | S |
| G15 | Shift Assignment on approve | Frappe HR `on_submit` creates and submits it with `ignore_permissions` (`shift_request.py:63-76`, proven) | **Reuse.** Nothing built. Reachable only after SEC-10 | none |
| G16 | Company of a shift request | Employee chooses it: `"company": company or emp.company` (`hr_api.py:2933`, proven) | **Extend, one line** (PRIV-6, Surbhi yes): always the Employee's company | S |
| G17 | "Cancelled" message before the approver check in `action_leave` | `hr_api.py:1100-1102` throws "{first name} cancelled this request." before `_can_action_leave` (proven) | **Extend, move one check** (SEC-12). **This change lands in 099, not in ALV-594**; ALV-594 only makes the function POST-only. Both touch `action_leave`, so merge ALV-594 first and rebase 099 on it | S |
| G18 | The old skip of shift rows in Home Pending and the bell | `portal.js:8150` `NT_SKIP` and `:8352` `return` skip shifts because no screen decided one; `HM_SCREEN` has no `shift_request` entry (`:8165-8167`) | **Customise:** drop the skip, add `shift_request: "approvals"` | S |

Recommended to drop: the "Already approved by {name}" naming for leave and expense (see Q10); nothing else.

### 22.2 What the new decide call does (the field map for it)

| Item | Specification |
|---|---|
| Name and shape | `alvoraa_portal.hr_api.decide_shift_request(name, action, reason=None)`; `action` is `"approve"` or `"decline"` (the same two words as `decide_expense`; 01c leaves the word to the engineer [my choice, confirm]). `@frappe.whitelist(methods=["POST"])` (SEC-9) |
| Check order (SEC-12) | 1 Guest refused. 2 action word valid. 3 read the document with a row lock (`for_update=True`); a missing name gets the same "not yours" sentence as a wrong approver. 4 `doc.approver == session user` **and** Active Employee (SEC-10), else the "not yours" sentence and one refusal line via `access.refuse`. 5 raiser: `refuse_own_decision(doc.employee, ...)` **and** `doc.owner == session user` refused (SEC-11). 6 already decided or cancelled: the **entitled** caller gets the "already decided" sentence (22.3). 7 start date: `from_date < today` refused with "This shift starts in the past. Ask HR to decide it." (01c-Q6, both actions [default, see Q9]). 8 decline: reason 1 to 140 (SEC-13). 9 set `doc.company` from the Employee (PRIV-6), set `status`, `doc.submit()` |
| Wording of the "not yours" sentence | "Only the approver named on this request can decide it." (modelled on `hr_api.py:2603`; [my wording, engineer confirms]) |
| What approve does | Frappe creates and submits a Shift Assignment: start = `from_date`, end = `to_date` if set, company from the request (`shift_request.py:63-76`). **Because the request's company can be wrong on old rows, step 9 first writes the Employee's company onto the request** (so the assignment gets it) |
| Reply | Exactly `{"name", "status"}` (PRIV-5). Frappe's `msgprint` ("Shift Assignment: X created for Employee: Y", `shift_request.py:75-79`) is cleared with `frappe.clear_messages()` so no assignment name or employee id reaches the browser |
| Decline | Status Rejected, `submit()`, no assignment. Reason stored escaped as a Comment by the decider |
| Audit (SEC-14) | Version row on submit (`track_changes`), `modified_by`, `modified`; the Comment for a decline. No `decided_as` field |
| Row lock | `for_update=True` (SEC-9); two taps make one Shift Assignment |
| New key on shift rows | `past_start` (boolean), set in the shift part's `rows_fn` and added to `ROW_KEYS` for `shift_requests` (`inbox_api.py:155`, per 01c). It deviates from PRIV-5's "keys stay the same" by one boolean so the browser never works out a date. **Needs the security engineer's nod (Q12)** |
| Count and `past_start` | **Default (Q9):** the part's count excludes past-start rows (an added `from_date >= today` condition in the count), rows include them flagged `past_start`. This is the only part where list and count differ; a test pins it. If Surbhi prefers them counted, drop the condition |

### 22.3 The "already decided" wording (Surbhi Q6 against SEC-12)

Her answer: say who decided it. 01c SEC-12: no decider name, no outcome. **Resolution I apply, flagged for the security engineer (Q12):** the rule is about *who may hear it*.
- A caller who is **not** the named approver (or the raiser) gets only the "not yours" sentence, whether the request exists, is decided or is cancelled. No name, no outcome, no hint.
- A caller who **is** entitled (named approver) gets "Already approved by {full name of the user in `modified_by`}." or "Already declined by {name}." and, for a cancelled request, "{first name} cancelled this request." The approver is told about a request that names them; no stranger is.
- The page then **removes the row** and lowers the header and badge by one. Nothing is written twice.

### 22.4 User stories added

| ID | Story | Pts | Prototype | Carries | ACs |
|---|---|---|---|---|---|
| US-13 | *As a* **line manager named as a shift-change approver** *I want* a safe decide call that only I can use, *so that* a request that names me is approved or declined once, by me | 5 | none (server) | SEC-9 to SEC-15, PRIV-5, 01c-Q5, 01c-Q6, 02-Q6 | AC-72 to AC-82 |
| US-14 | *As a* **line manager** *I want* Approve and Decline on a shift row the way leave works, with a warning when it starts today and "ask HR" when it started in the past | 3 | Shift group (leave row is the pattern; prototype still shows "Open") | SEC-5, SEC-15, PRIV-5, OPS-10, OPS-23 | AC-83 to AC-89 |
| US-15 | *As the* **security owner** *I want* the company of a shift request taken from the Employee, never the browser | 2 | none | PRIV-6, 01c-Q4 | AC-90 to AC-92 |
| US-16 | *As the* **security owner** *I want* a stranger probing a cancelled leave name to learn nothing | 2 | none | SEC-12 | AC-93 to AC-95 |

**New totals: 16 stories, 46 points** (34 + 5 + 3 + 2 + 2). INVEST: US-13 is the only 5; it could split into "approve path" and "decline path" if the estimate slips. US-16 is independent of 099's screen but Surbhi placed the fix in 099. Must-not stories: US-13 (HR who is not the approver, the raiser), US-16 (stranger). YouTrack rows: "Shift request: decide call (POST, approver only)", "Approvals: shift row inline", "Shift request: company from the Employee", "action_leave: not-yours answer before cancelled".

### 22.5 Acceptance criteria added (AC-72 to AC-95)

**US-13, the decide call (server)**
- **AC-72** (SEC-9) Given the named approver, When a real HTTP **GET** hits `decide_shift_request`, Then it is refused (403 or 405) and the request stays Draft. A POST with no CSRF token from a logged-in browser session is refused; a POST with the token works. **Break-check:** remove `methods=["POST"]`, watch the GET test fail.
- **AC-73** (SEC-9, PRIV-5) Given the named approver with an Active Employee and a Draft request starting in the future, When they approve, Then `status = "Approved"`, `docstatus = 1`, exactly one submitted Shift Assignment exists (start = `from_date`), and the reply keys are exactly `{name, status}`. The reply and `_server_messages` hold no Shift Assignment name and no employee id.
- **AC-74** (SEC-10, SEC-12) Given an HR Manager who is **not** the named approver, When they call it with a real name, Then it is refused with the "not yours" sentence, the request stays Draft with no assignment, and one `security` log line is written. Given the named approver whose Employee is Left, Then the same. Given an unknown name, Then the **same sentence** (oracle: equal text).
- **AC-75** (SEC-11) Given the employee is their own approver, Then refused. Given a request created (`owner`) by user X with X as approver, Then refused. Both log a line.
- **AC-76** (02-Q6, SEC-12) Given the named approver and a request already Approved by another user, When they approve or decline, Then the reply sentence is "Already approved by {that user's full name}." (or "declined"), nothing changes, no second assignment. Given a **non-entitled** caller on the same request, Then they get the "not yours" sentence with **no name and no outcome**. Given a cancelled request, an entitled caller gets "{first name} cancelled this request."; a stranger gets "not yours".
- **AC-77** (SEC-13) Given Decline with an empty reason, Then "Write a short reason first."; with 141 letters, "Keep the reason to 140 characters or fewer."; with `<img src=x onerror=alert(1)>`, Then Rejected, no Shift Assignment, and a Comment (subject `DECLINE_REASON_SUBJECT`) holds the **escaped** text, drawn as plain text. Approve with a reason ignores it.
- **AC-78** (01c-Q6) Given `from_date` earlier than the server's today, When the named approver approves or declines [Q9 default: both], Then refused with "This shift starts in the past. Ask HR to decide it." and the request stays Draft. Given `from_date` = today or later, Then allowed. Oracle includes a request starting exactly today.
- **AC-79** (SEC-9) Given two simultaneous approves of one request, Then exactly one Shift Assignment exists and the second caller gets the already-decided sentence (AC-76). **Break-check:** remove the row lock and watch it fail.
- **AC-80** (SEC-15) Given an existing overlapping Shift Assignment, When the approver approves, Then Frappe's sentence shows, the request is still Draft and docstatus 0 (nothing half done).
- **AC-81** (SEC-14) Given `ignore_version=False` (tests write no Version rows otherwise), When one request is approved, Then a Version row has `owner` = the approver and a status change Draft to Approved; a decline also leaves the Comment written by the decider.
- **AC-82** (SEC-15, R5) Given a copy of DTC-shaped data and a request starting today, When approved, Then the assignment exists and Attendance rows dated before today are unchanged; what happens to today's already-marked row is **recorded as observed behaviour in the test report**, not assumed. The build gets the independent security check the 01c asks for before it merges (Tier 1).

**US-14, the shift row**
- **AC-83** Given a shift request naming the caller, Then the "Shift requests" group is drawn (5 rows, "See all N" over 5, same cap rules as AC-38) and counted in the badge and header. Each row shows employee name, "Shift change · {shift type}", dates, "waiting {n} days", with Approve and Decline right-aligned on a laptop and on their own line on a 360 px phone (AC-62, AC-63). Decline opens the same reason box and words as AC-29, sends `{name, action: "decline", reason}`. Approve sends `{name, action: "approve"}`. Toasts: "Approved. {name}'s shift change is approved." / "Declined. {first name} will see your reason."
- **AC-84** (PRIV-5) Given `get_inbox`, Then a `shift_requests` row has exactly the keys `name, employee_name, from_date, to_date, shift_type, action, waiting_since, past_start`, and nothing else (no company, no assignment).
- **AC-85** (SEC-15, 01c-Q6) Given a request starting **today**, Then the row carries the line "Approving changes their shift from today. Days already marked are not changed." Given a request starting after today, Then no such line.
- **AC-86** (01c-Q6) Given `past_start = true`, Then the row has **no Approve or Decline**, reads "This shift started in the past. Ask HR to decide it.", and is not in the badge or the header number (Q9 default). A direct call is refused (AC-78).
- **AC-87** (PRIV-5) Given an approve, Then the toast comes from the page's own words; no text starting "Shift Assignment:" and no employee id appears anywhere on the screen.
- **AC-88** (02-Q6) Given the call answers "Already approved by..." or "cancelled", Then the page shows the sentence once, **removes the row**, lowers the header and badge by one and makes no second call. (For a refusal that is *not* already-decided, AC-46 stands: sentence on the row, buttons return.)
- **AC-89** (G18) Given a shift row in Notifications or Home "Pending for you", Then it now lists (the skip at `portal.js:8352` is gone), the bell number includes it (`NT_SKIP` no longer holds `shift_requests`, `:8150`), and its "Open" goes to `#approvals` (`HM_SCREEN.shift_request = "approvals"`). **Risk, not checked:** a CXO's Home draws one row per kind from `HM_KIND` (`:8169`), which has no shift entry; the engineer confirms a CXO's count and rows still agree.

**US-15, company**
- **AC-90** (PRIV-6) Given an employee of company A, When they file a shift request with `company="B"`, Then the stored company is A. The argument is still accepted and ignored (an old page still works). **Break-check:** restore `company or emp.company`, watch it fail.
- **AC-91** Given the same call, Then the reply, the approver choice and every other stored field are unchanged.
- **AC-92** (PRIV-6) Given an existing Draft request stored with company B for an employee of A, When the named approver approves, Then the Shift Assignment's company is A (22.2, step 9). No patch rewrites old rows; 099 reads no `Shift Request.company` for scope or display. Oracle: grep gate over the new code.

**US-16, action_leave order**
- **AC-93** (SEC-12) Given a user who is not the named approver, When they call `action_leave` on a cancelled leave name and on an unknown name, Then the answer is the **same** sentence and contains no first name.
- **AC-94** Given the named approver and a cancelled leave, Then they still get "{first name} cancelled this request." (as today).
- **AC-95** Given the change, Then the "cancelled" check sits after `_can_action_leave` (`hr_api.py:1100-1102` moved), the slice 063 AC-55 test [name not checked, engineer to find it] still passes, and the PR states that ALV-594 (POST-only) landed first and this change is the SEC-12 part, so the two do not collide.

### 22.6 Permission matrix additions

| Person | Shift requests |
|---|---|
| Named approver (manager or HR, with an Active Employee) | Sees and decides rows naming them, starting today or later. Past rows: sees them with "Ask HR", cannot decide |
| HR Manager **not** named | **Cannot** decide on the page (01c-Q5). Frappe Desk still lets HR submit any request (R4, open, Surbhi) |
| Employee, raiser, own approver | Cannot decide their own; refused and logged |
| HR login with no company, or a leaver | Named on nothing the page offers; a direct call is refused by the Active Employee check |
| Stranger probing a name | One "not yours" sentence, same for existing and unknown names |

### 22.7 Edge cases added

| Case | What happens |
|---|---|
| Starts today | Allowed with the SEC-15 line. Days already marked today are not re-judged (to be recorded, AC-82) |
| Starts in the past | No buttons; "ask HR" (AC-86) |
| Overlapping assignment | Frappe's sentence; request stays Draft (AC-80) |
| Shift's own holiday list moves a weekly off; a punch outside the new window is lost on rebuild | Inferred risks from 01c (not run). They are why the build is Tier 1 and independently checked. Nothing in 099 re-marks days |
| Request filed with a wrong company | Fixed going forward (AC-90) and at approval (AC-92) |
| Two tabs, two approvers | AC-79 and AC-88 |

### 22.8 Traceability for the new items

| Source | Story | ACs | Status |
|---|---|---|---|
| Surbhi Q1: build shift decide on the row | US-13, US-14 | AC-72..89 | covered (no test exists yet; planned) |
| Surbhi Q6: say who decided, drop the row | US-13, US-14 | AC-76, AC-88 | covered; conflicts with 01c SEC-12 wording for the entitled caller (Q12) |
| Surbhi Q4: not-yours-yet capped at 5 | US-3 | AC-18 | covered (decided) |
| Surbhi Q2: `get_leave_balance_on`, fails soft | US-4 | AC-20..23 | covered (decided) |
| 01b shift note: leave row is the pattern | US-14 | AC-83 | covered. **No prototype state draws a shift Approve, the today line, the past row or the already-decided drop; the leave row is the picture (Q11)** |
| SEC-9 POST-only wrapper, row lock, no `ignore_permissions` | US-13 | AC-72, AC-73, AC-79 | covered |
| SEC-10 named approver and Active Employee only | US-13 | AC-74 | covered |
| SEC-11 raiser blocked (employee and owner) | US-13 | AC-75 | covered |
| SEC-12 not-yours before state; same fix in `action_leave` | US-13, US-16 | AC-74, AC-76, AC-93..95 | covered |
| SEC-13 reason 1 to 140, escaped Comment | US-13 | AC-77 | covered |
| SEC-14 audit: who, when, as what | US-13 | AC-81 | covered |
| SEC-15 side effect stated before the tap; Tier 1; independent check | US-13, US-14 | AC-80, AC-82, AC-85 | covered; the independent check is a process gate, not an automated AC |
| PRIV-5 row keys and reply keys; no assignment or employee id | US-13, US-14 | AC-73, AC-84, AC-87 | covered (one extra key `past_start`, Q12) |
| PRIV-6 company from the Employee | US-15 | AC-90..92 | covered |
| 01c-Q4 (company), 01c-Q5 (named only), 01c-Q6 (today or future) | US-15, US-13, US-13/14 | AC-90, AC-74, AC-78, AC-86 | decided; covered |
| 01c R4 (Desk lets any HR User submit) | none | none | **open, Surbhi; the page does not change Desk** |
| 01c R5 (past days not re-judged) | US-13 | AC-82 | covered as recorded behaviour; accepted by her Q6 decision (today and future only) |
| Old OPS-10, OPS-16, OPS-23 applied to shift | US-14 | AC-83 | covered |
| Old AC-4 badge sum and `[only if Q1]` marks | US-1, US-14 | AC-4, AC-83 | **AC-4's sum now includes `shift_requests` (pressable, not past)**; read AC-4 that way |

### 22.9 Open questions added

| # | Question | Owner | My default | Blocks |
|---|---|---|---|---|
| Q9 | Past-start shift rows: shown without buttons, not counted, and Decline refused too (a stale request cannot be cleared from the page)? Or count them, or allow Decline of a past one? | Surbhi | Shown, not counted, both actions refused | AC-78, AC-86 |
| Q10 | Extend "Already approved by {name}" to leave and expense too (their sentences do not name the decider today; expense says only "This claim has already been decided.", `hr_api.py:2611`)? | Surbhi | Shift only now; leave and expense as is | Nothing in 099 |
| Q11 | The prototype shows "Open" for shifts. Accept the leave row as the picture, or ask UX to redraw one shift row, the today line, the past row and the already-decided drop? | Surbhi | Accept the leave row | Design parity for US-14 |
| Q12 | Security engineer: (a) confirm Surbhi's Q6 supersedes SEC-12's "no decider name" for the **entitled** caller only; (b) accept the extra boolean `past_start` on shift rows; (c) confirm the action word `decline` and the "not yours" sentence. | hrms-security-privacy-engineer | As written in 22.2 and 22.3 | US-13, US-14 merge, not day one |

### 22.10 Compliance deltas

Data: the one new thing shown to an approver is nothing new (same row keys plus a boolean). The new **write** is a Shift Request decision that creates a Shift Assignment, which decides which shift future punches are judged against, so pay follows it. The accountable human is the named approver who presses the button; the employee is told by Frappe's existing notification and contests through their manager or HR. Nothing is automated; the system never chooses an outcome. Retention: nothing changes; the Comment and Version rows follow the Shift Request's existing retention. Not a lawyer; no legal ruling is asked for.

### 22.11 Definition of Ready, re-marked

| Box | Result |
|---|---|
| Design: every state designed | **Partial for shift.** No prototype state for the shift decide, the today line, the past row or the already-decided drop (Q11). Leave pattern is the stated picture |
| `01c` with SEC/PRIV for the new write | **Pass** (Addendum A: SEC-9 to SEC-15, PRIV-5, PRIV-6; decisions recorded) |
| Gap analysis, stories, ACs, traceability, matrix, edges | **Pass** (22.1 to 22.8). 95 numbered ACs (94 live; AC-37 superseded) |
| Every compliance question names a human | **Pass** (Q12, R4) |
| Open questions do not block day one | **Pass for day one.** Q9 to Q12 block merge of US-13 and US-14 only |
| NFR numbers | **Partial** (unchanged: query count and milliseconds unmeasured, AC-25, AC-67, AC-68). The shift part adds no balance cost |

**Verdict: first version's verdict stands for US-1 to US-3, US-7 to US-11 and, once ALV-594 lands, US-4 to US-6 (Q1 and Q2 are now answered, so US-6 and US-4 are no longer waiting on them). New: US-15 and US-16 are Ready to start. US-13 and US-14 are Ready to start but not to merge until Q9 to Q12 are answered and the independent security check (SEC-15) has run. Three boxes are partial (shift design, NFR numbers, compliance map not re-opened); none fail.**

## Surbhi's answers to the spec questions (6 Dec 2026)

- **Q1 shift requests: BUILD THE DECIDE BUTTONS NOW.** Shift requests get Approve / Decline on the row, the same pattern as leave (decline needs a reason). This is new server work: a decide path for Frappe HR's Shift Request — needs SEC/PRIV items from the security engineer before these stories are Ready. Supersedes the "not drawn, not counted" default and `portal.js:8350`'s skip.
- **Q6 already decided by someone else:** the row says who decided it (e.g. "Already approved by <name>") and drops off; nothing changes twice.
- **Q4 "Not yours yet" group:** capped at 5, then "See all".
- **Q2 leave balance source:** Frappe HR's own figure (`get_leave_balance_on`); fails soft — no balance shown for that row, page still loads.
- Q5, Q7, Q8 not asked: the analyst's defaults stand.

## Surbhi's answers to Q9 and Q10, and the security answer to Q12 (6 Dec 2026)

- **Q9 past-start shift rows:** shown, with no buttons, not counted; the row says "Starts in the past - ask HR to decide this in Desk". The decide call's own date refusal (AC-78) stays the real control. Because these rows are listed but not counted, the inbox's "count equals list" rule gets one named exception, pinned by its own test (like the "not yours yet" group).
- **Q10 "Already decided by <name>":** on ALL kinds — attendance, leave, expense and shift rows.
- **Q12 (01c Addendum B):** the decider's full name (never their email) is shown only to the named approver / in-scope reviewer; anyone else gets one "not yours" sentence, checked first. For leave this needs US-16 (the "cancelled" check moved after the approver check). `past_start` is accepted: a server-computed boolean.
- Q11: shifts follow the leave row pattern (01b note); no new prototype round.

## 23 · Additions after the impact analysis (6 Dec 2026)

**Source:** `00-impact-analysis.md` section 8 (F1 to F6), risks R1, R3, R5, and Surbhi's Q10 and Q12 answers. **Read in this worktree** (HEAD `3a36d13a`): `hr_api.py` (`action_leave` `:1077`, `decide_expense` `:2591`), `attendance_correction.py` (`decide` `:2129`, `on_submit` `:259`, `withdraw` `:1311`), `inbox_api.py` (`ROW_KEYS` `:112`), `portal.js` (`NT_SKIP` `:8150`, `HM_KIND` `:8170`), `test_nav_consolidation_060.py:68`, `test_home_076.py:66-80`. **Labels:** Proven = read; Inferred = from reading, not run; Not checked = said so. AC-1 to AC-95 are unchanged except AC-27 and AC-38 (23.2). New ACs are AC-96 to AC-116.

### 23.1 F1 · A cold reload on `#approvals` must not drop to Home

**Proven (impact analysis, reading):** the router shows a panel only if its nav item is already visible; the item is revealed from `get_nav_counts`, which the bell asks 1.5 s after load. So today the route is decided first.

- **AC-96** Given an HR Manager (or a line manager with at least one pressable row or the review right) with `#approvals` in the address, When the page is reloaded cold, Then the Approvals panel is the one shown, the address still reads `#approvals`, and Home is never drawn on the way. Oracle: DOM test: the active panel id and `location.hash` after the router settles, and no `panel-home` shown at any step.
- **AC-97** Given an Employee with no review right and no named-approver rows, When they reload on `#approvals`, Then they land on Home, the address becomes `#home`, and no Approvals item is revealed (AC-6 still holds).
- **AC-98** Given the address is anything other than `#approvals`, Then `get_nav_counts` is still asked by the bell on its existing 1.5 s timer and not earlier (no extra call on other pages). **Break-check:** remove the "ask at once and wait" step, and the DOM test for AC-96 must fail.

### 23.2 F2 · `balance_after` only when `rows_per_part` is passed (rewrites AC-27 and AC-38)

**What changed, exactly.** Spec 5.2 and 5.3 put the balance in the leave part's rows for every `get_inbox` call. Home (`portal.js:8308`) and Notifications (`:8813`) call it with no argument, so they would each pay up to 50 balance lookups. New rule: **the balance is worked out, and the key `balance_after` is put on the row, only when `rows_per_part` is not `None`.** The Approvals page passes 5 on first open and 50 on "See all". Old callers behave exactly as today.

| AC | Old wording | New wording |
|---|---|---|
| AC-27 | "See all" calls `get_inbox` with no `rows_per_part`, gets up to 50 leave rows with balances | "See all" calls `get_inbox` with `rows_per_part=50`, gets up to 50 leave rows, each with `balance_after` |
| AC-38 | pressing "See all {N}" calls `get_inbox` once without the limit | pressing it calls `get_inbox` once with `rows_per_part=50` |

AC-24 (5 rows, at most 5 lookups) is unchanged and still holds.

- **AC-99** Given 12 waiting leaves, When `get_inbox(rows_per_part=50)` is called, Then 12 leave rows return, each carrying the key `balance_after` (a number, or `None` by the fail-soft rule), and `count = 12`, `capped = false`.
- **AC-100** Given 60 waiting leaves, When "See all" is pressed, Then 50 rows return, `count = 60`, `capped = true`, and the group says "Showing the first 50 of 60".
- **AC-101** Given `get_inbox()` with **no** `rows_per_part` (Home and Notifications), Then no leave row has the key `balance_after`, `get_leave_balance_on` is called zero times (oracle: count calls by patching it in the test), and the existing `test_more_rows_do_not_mean_more_queries` still passes at BUDGET = 25 with no change to its fixture. **Break-check:** compute the balance on every call and watch that test fail.

### 23.3 F3 · Existing tests that change on purpose

Each is edited with a comment naming slice 099. **No other existing test may be edited** without being added to this table (AC-103).

| Test | Pins today | New expected value | Why |
|---|---|---|---|
| `test_nav_consolidation_060.py:68` | `order[2] == "attendance"` (`order[0]` home, `order[1]` att-record) | `order[1] == "att-record"` stays; `order[2] == "approvals"`, and `"attendance"` is the next item (`order[3]`) [Inferred: the new item sits directly after att-record per AC-1; the panel id `approvals` is from AC-1's `data-panel="approvals"`] | Surbhi's D2: Approvals third |
| `test_home_076.py:74` (`test_every_part_row_is_the_old_keys_plus_waiting_since`) | `row_keys(key) == OLD_KEYS[key] + waiting_since (+document, +punch_fix)` | `leave_approvals` also has `balance_after`; `shift_requests` also has `past_start` (AC-84 lists the shift keys). Other parts unchanged. **Engineer to confirm the exact sets against the new `ROW_KEYS`** | 099 adds one key to two parts |
| `test_home_076.py:80` (`test_the_part_list_did_not_change`) | part order unchanged | **Stays green, not edited** (099 adds keys, not parts) | listed so nobody edits it |
| `test_notices_076.py:282` | 7 `ROW_KEYS` entries | **Stays green, not edited** (keys, not entries) [Inferred; engineer runs it] | |
| JS tests for the Home and Notifications shift skip (`portal.js:8150` `NT_SKIP`, `:8352`) | shift rows skipped | **Not read by me.** The engineer reads them before touching `NT_SKIP`, then lists each with its new value here. **Until then this row is a gap, not a pass** | AC-89 un-skips shift |
| `test_inbox_parts_042.py` `test_more_rows_do_not_mean_more_queries` | 25 statements | Unchanged, must stay green (AC-101) | proves F2 |

- **AC-102** Given the table above, When the suite runs, Then each "edited" test passes with its **new** value and **fails** against the old value restored (break-check: revert the code, watch the new assertion fail).
- **AC-103** Given the final diff, Then every changed existing test file is named in the table above or in the PR with the reason. Oracle: `git diff --name-only` on `tests/` minus the new 099 files equals the table's files.

### 23.4 F4 · The bell, the badge and shift rows: a number never appears without a row

**Proven:** `NT_SKIP` holds `shift_requests` (`portal.js:8150`) and `HM_KIND` has no shift entry (`:8170`). Once AC-89 removes the skip, a CXO's bell could count a kind that Home draws no row for.

- **AC-104** Given a CXO whose only pending item is one pressable shift request, When the portal loads, Then the bell number is 1 **and** Home draws one shift row (via a `shift_requests` entry added to `HM_KIND`) and the Approvals panel draws the row. Given the same CXO with none, Then no number and no dot. Oracle: bell text, count of drawn rows, and Approvals badge are equal in each case.
- **AC-105** Given any role (CXO, HR Manager, line manager), When the bell, the Approvals nav badge and the Approvals header are read, Then each number equals the count of rows with buttons that the person can press on the Approvals page. The badge sums rows, not kinds, for everyone (R2). The one named exception stays: past-start shift rows (AC-86) are listed on the Approvals page and are in **no** number. **Break-check:** remove the `HM_KIND` shift entry, and AC-104 must fail. [ASSUMPTION: Home and Notifications draw only pressable shift rows; past-start rows are drawn on the Approvals page only. Engineer confirms against the code.]

### 23.5 F5 / R1 · Past-start shift rows sort after the pressable ones

**Proven (impact analysis):** shift rows sort `from_date asc`, so old past-start rows would fill the first 5 slots and push pressable rows into "See all". Also `capped = n > len(rows)` counts uncounted rows.

- **AC-106** Given 3 past-start shift requests (older start dates) and 4 pressable ones, When `get_inbox(rows_per_part=5)` is called, Then the 5 rows are: the 4 pressable first (by `from_date` ascending), then 1 past-start row. `count = 4` (pressable only). Given 7 pressable and 3 past-start, Then all 5 rows are pressable and `capped = true`.
- **AC-107** Given 4 pressable and 3 past-start requests, Then `capped` is `false` (it is computed from the counted rows only: 4 is not more than 5), and "See all" is not drawn. This is the named exception test Surbhi's Q9 asked for. **Break-check:** restore `from_date asc` over all rows, watch AC-106 fail.

R1 default: no further hiding of old past-start rows. Surbhi's word is needed only if she wants past rows hidden after some number of days (see 23.9).

### 23.6 F6 · "Already approved/declined by {full name}" on every kind (Surbhi Q10, 01c Addendum B)

**Rule, in order, for all four kinds** (attendance, leave, expense, shift):
1. Take the lock on the row and read it.
2. Ask "is this caller entitled?" (leave: `_can_action_leave`; expense and shift: named approver and Active Employee; attendance: `has_permission("submit")`, scope, own-decision). **A caller who is not gets the existing "not yours" sentence, same for a real name, a decided one, a cancelled one, and an unknown name. No name, no outcome.**
3. Only then, if the document is already decided, tell the entitled caller: "Already approved by {full name}." or "Already declined by {full name}.", where the name is the User's `full_name`, never the email. A cancelled request keeps "{first name} cancelled this request."
4. If the decider cannot be named reliably (23.6 table): "Already approved." or "Already declined." with **no name** (default R3).

**How the decider is found, per kind**

| Kind | Source of the decider | What I read | Reliable? |
|---|---|---|---|
| Attendance request | `alvoraa_reviewed_by` | **Proven:** stamped with the session user in `decide` (`attendance_correction.py:~2195`), `on_submit` (`:263`) and `on_cancel` (`:276`) | Yes for Approved and Declined. **Not** for Withdrawn: `withdraw` (`:1345`) stamps the *employee* in the same field. So Withdrawn gets no name and keeps today's sentence "This one has already been decided." |
| Leave | `modified_by` on the Leave Application | **Inferred, not run:** `action_leave` does `db_set(status, update_modified=False)` then `submit()`, so the submit save should stamp the approver. No decider field exists | Only when `modified_by` equals the leave's named `leave_approver` (field proven in `hr_api.py:109`). Otherwise (HR via Desk, a later save by someone else) say "Already approved." with no name |
| Expense | `modified_by` on the Expense Claim | **Inferred:** `decide_expense` ends in `doc.submit()` (`:~2636`). A later payment save can change `modified_by` | Only when `modified_by` equals `expense_approver` (proven field, `decide_expense`); otherwise no name |
| Shift request | `modified_by` on the Shift Request | **Inferred:** the new `decide_shift_request` submits as the approver | Same rule: only when `modified_by` equals the request's `approver`; otherwise no name |

Because the engineer has not run any of this, the "Inferred" rows each get one test that approves a document and reads `modified_by` back (AC-110 to AC-112). If that test fails, the row falls back to "Already approved." for that kind and the spec is corrected.

**Leave also needs two server changes (US-16 and a lock):** `action_leave` reads with `for_update=True` (today `frappe.get_doc("Leave Application", leave_id)` has no lock: **Proven**, `hr_api.py:1086`), and its order becomes: own-decision check, **entitlement check**, then cancelled and already-decided checks (today "cancelled" comes first, `:1100-1102`; this is AC-93 to AC-95).

- **AC-108** (all kinds, 01c SEC-12, Addendum B) Given any decided document and a caller who is **not** entitled (HR who is not the approver, a peer, an unknown name), When they call the decide path, Then the answer is the one "not yours" sentence and contains no person name and neither the word "approved" nor "declined". Oracle: the text equals the text returned for an unknown name, one case per kind.
- **AC-109** (attendance) Given a request Approved by reviewer A and an entitled reviewer B, When B decides it, Then B is told "Already approved by {A's full name}." and `alvoraa_reviewed_by` is unchanged. Given one Declined by A, "Already declined by {name}.". Given one Withdrawn by the employee, Then B gets "This one has already been decided." with **no name**. Given a stranger, AC-108.
- **AC-110** (leave) Given a leave approved by its named approver A and the same named approver (or a second tab) pressing Approve again, Then the answer is "Already approved by {A's full name}." and no second submit happens. Given the leave was approved by someone who is **not** its named `leave_approver` (HR in Desk), Then "Already approved." with no name. Given a stranger, AC-108. **Test also proves** `modified_by` equals A after A's approve.
- **AC-111** (expense) Same three cases on an Expense Claim; today's sentence "This claim has already been decided." is replaced by the new sentences for the entitled caller (it is the sentence `decide_expense` throws at `:2617`). Given a claim paid after approval by a different user (`modified_by` changed), Then "Already approved." with no name.
- **AC-112** (shift) Same three cases on a Shift Request, plus "{first name} cancelled this request." for a cancelled one to the entitled caller (extends AC-76; AC-76 unchanged).
- **AC-113** (fallback) Given any kind where the name rule in 23.6 does not hold, Then the sentence is "Already approved." or "Already declined." and the page treats it exactly like the named version (AC-114). Never a guessed name, never an email.
- **AC-114** (page, extends AC-88 to every kind) Given the call answers with any "Already approved/declined..." sentence, Then the page shows it once, removes the row, lowers the header and badge by one, and makes no second call. A refusal that is "not yours" or any other refusal stays on the row with the buttons back (AC-46).
- **AC-115** (leave lock, US-16) Given two simultaneous approves of one leave, Then exactly one submit happens and the second caller gets the AC-110 sentence. **Break-check:** remove `for_update=True` and watch it fail. AC-93 to AC-95 stand and are tested against the new order.

### 23.7 R5 · The "20+" badge cap (conditional only)

- **AC-116** *(only if the measurements force it, and only with Surbhi's word)* Given the measured cost of `get_nav_counts` or `get_inbox(rows_per_part=5)` for HR on DTC-sized data is above the budget (AC-25, AC-67, AC-68), Then the badge and header show "20+" when the true count is above 20, and still show the exact count when 20 or fewer. **Not built, not tested, not shipped** unless Surbhi says yes after seeing the numbers. If the numbers are within budget, this AC is dropped.

### 23.8 Traceability for the additions

| Source | ID or line | Story | AC | Status |
|---|---|---|---|---|
| Impact analysis | F1 cold reload | US-1 | AC-96 to AC-98 | covered (DOM test, to be written) |
| Impact analysis | F2 `balance_after` only with `rows_per_part` | US-4 | AC-99 to AC-101 (and AC-27, AC-38 reworded) | covered |
| Impact analysis | F3 tests that change | US-12 | AC-102, AC-103 | covered; **gap:** JS skip tests not yet read |
| Impact analysis | F4 CXO bell and shift | US-14 | AC-104, AC-105 | covered |
| Impact analysis | F5, R1 sort and `capped` | US-14 | AC-106, AC-107 | covered |
| Surbhi Q10, 01c Addendum B | name on all kinds, entitled only | US-2, US-4, US-5, US-13, US-16 | AC-108 to AC-115 | covered; the three "Inferred" decider rows await their test |
| Impact analysis | R3 no name when unreliable | US-13 | AC-113 | covered, needs Surbhi's nod (23.9) |
| Impact analysis | R5 "20+" cap | US-12 | AC-116 | conditional, **not built unless she agrees** |
| Scenario | Persona psychology: a manager who sees "Already approved by Priya" learns a colleague decided; a stranger learns nothing | US-13 | AC-108, AC-110 | covered |
| 01c | SEC-12, Addendum B | | AC-108, AC-109 to AC-115 | covered |

### 23.9 Open and needs Surbhi

| # | Question | Default | Blocks |
|---|---|---|---|
| Q13 | Where the name cannot be found reliably (HR approved a leave, expense or shift in Desk; a paid claim), the row says "Already approved." with no name. OK? | Yes (R3) | nothing; merge of AC-110 to AC-113 |
| Q14 | Surbhi's Q9 words are "Starts in the past - ask HR to decide this in Desk"; AC-86 reads "This shift started in the past. Ask HR to decide it." Which wording? | Hers (the later one) | the AC-86 oracle text |
| Q15 | "20+" badge cap, only if measurements force it (AC-116) | not built | nothing unless the numbers are over |
| Q16 | Past-start rows: hide after N days? | No (R1) | nothing |

### 23.10 Definition of Ready, re-marked

| Box | Result |
|---|---|
| F1, F2, F4, F5, F6 have ACs with oracles | **Pass** (AC-96 to AC-115) |
| F3 tests listed with new values | **Partial.** Two tests named with values; the JS skip tests are **not read** by me, so that row is a gap the engineer closes before editing `NT_SKIP` |
| Decider source per kind | **Partial.** Attendance proven. Leave, expense, shift are Inferred; each has a test (AC-110 to AC-112) that settles it before merge |
| `_can_action_leave` still passes for an approver on an already-approved leave | **Not checked.** If it does not, the entitled caller would get "not yours" instead of "Already approved by..."; the engineer checks this first for leave |
| NFR numbers | **Partial** (unchanged: AC-25, AC-67, AC-68 still need measuring; AC-116 depends on them) |

**Verdict:** the slice stays Ready to build. Nothing here blocks day one. Merge of the already-decided names waits on the three "Inferred" tests and on Q13, Q14.

**Subtract pass:** I added no new endpoint, field or setting. I cut a decider field (no new column on leave, expense or shift), a decider history table, and any "who else tried" log. AC-116 is kept as a conditional only.

## Surbhi's decisions at the strategy gate (6 Dec 2026)

- **Strategy: approved** (00-impact-analysis.md, with the two DevOps changes: remove one of the two whole-queue attendance reads first; the cold-reload fix reuses the one `get_nav_counts` call, no second call). Approval covers implementation on the local bench only, not deploying.
- **OPS-31 rehearsal data: seeded data only.** No production dump is copied.
- **Q14 past-start shift row wording: her earlier words** - "Starts in the past - ask HR to decide this in Desk". AC-86's wording is replaced by this.
- Q13 (no name when the decider cannot be named reliably), Q15 ("20+" cap only if measurements force it, and then her word), Q16 (old past-start rows are not hidden): defaults stand.
