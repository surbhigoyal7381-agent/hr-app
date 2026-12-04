---
slice: 096-manager-bulk-attendance-fixes
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-04
status: draft for Surbhi. Recommendations only. Nothing is approved for push, deployed or built.
risk tier: 1 (files requests that can move pay; who may act for whom; personal free text). Per usage-discipline: strong engineer, independent review, separate security verification.
inputs: 01-product-brief.md (decision at the end), 01a, 01b (body, v2, v3, v4, v5, v6, **v7 = the authority**), prototype-v7.html (agreed; v4 for everything but the employee screen), 01c (9 SEC, 5 PRIV, plus Surbhi's note on C1), 07-devops-inputs.md §1-§3 (OPS-1..23, OPS-15 decision), 086 spec (model)
code read: origin/dev 4fa61064 via `git show` (local ref; `git fetch` failed, no network, so the ref may be behind GitHub). Files: attendance_correction.py, held_team.py, held_day.py, punch_fix.py, register_notice.py, overrides/attendance_request.py, stock hrms attendance_request.py, hooks.py, field_app_limits.py, portal.js (function names only). Nothing was run. No bench, site or tenant was touched.
---

# 096 · Functional spec: a manager asks HR to fix a run of days, or the same days for several people

## 0 · The short version

**Bad news first.**

1. **Three things neither 01b nor 01c knew, found in the code. All change what is built.**
   - **A range that holds a Held day is accepted at filing and then cannot be approved.** HR's approval refuses it ("A held day is released only by a request for that one day", `held_day.py:410-418`). So a manager would file, wait, and HR would have to decline. **Spec adds a refusal at filing (AC-18).** The wording is new and needs Surbhi's yes (prototype-parity rule).
   - **"One of N sent together." sits inside `explanation`, and the employee's request card prints `explanation`.** That shows the batch size to the employee, which 01c PRIV-3 forbids. **The employee's view must cut that line (AC-80).** No new field is needed.
   - **Nothing existing can carry the employee's "any query?" message.** 087's "Not right" (`punch_fix.confirm`) is limited to punch fixes (`is_punch_fix`, `punch_fix.py:224-225`), and for a waiting request it **declines the request**, which is not what v7 draws ("Your day stays as it is until HR decides"). So one small new call is needed (US-13). Its storage reuses 087's three existing fields, so no new field. **The privacy Surbhi asked for ("Private to HR") has to be proven by test (AC-118), because those fields sit at permission level 0 on a document the filing manager can read.**
   - **The v7 confirmation line promises "HR will read it and reply here". Nothing in the code lets HR reply inside the portal,** and 01b says replying is not in this slice. The sentence and the build disagree. **⚠ DECISION D-A for Surbhi (section 16).**
   - **The approved line "Your salary slip for November counts them as worked" is only true in a narrow case** (a slip made after HR approved). AC-84 and AC-85 say exactly when it may show. At DTC, where payroll runs outside the portal (memory note, not re-checked), it will probably never show.
2. **⚠ C1 is decided by Surbhi (4 Dec): no employee Confirm for a manager's status fix; the employee is shown the change and given a text link to HR** (v7: "Any query? Reach your HR.", wording may be polished at build). **What the employee writes is private to HR** (Surbhi, 4 Dec): never on the monthly notice, never shown to the manager. Counsel was not asked. Her call, recorded here, not reopened. **Exactly what it leaves open is in section 15.**
3. **"Go ahead" approved the server checks:** last day not in the future, 7-day cap, no filing into a paid month, direct reports only for the list and the send, overlap check for days already waiting.
4. **The employee's route is new, but small.** The designer found (and I confirmed in `punch_fix.py:224-225`, `:1368-1425`) that 087's "Not right" cannot serve a status fix and would decline the request. So: **one new POST call**, `ask_hr`-style (name is the engineer's), that stores the employee's words in 087's existing `alvoraa_disputed_by`, `alvoraa_disputed_on`, `alvoraa_dispute_reason`, changes nothing else, and rings one bell for HR in scope (US-13). `day_sheet` also has to show a request that **spans** a day; today it shows only a punch fix starting on that day (US-9).
5. **The brief said "no new endpoint is needed to read" (OPS-9). That is wrong for M2.** `team_days` has no request information and gives a caller with the submit right HR's scope. M2 needs one small new read (section 3, G4).

**Rung: 4, a small amount of new code, beside `held_team.py`. No new DocType, field, setting, patch, queue or app.** Customisation (a box on two forms) for M1.

**Counts: 13 stories, 46 points, 120 acceptance criteria.** Every SEC (9), PRIV (5) and OPS (23) item is traced in section 14; PRIV-5 is not built, by Surbhi's C1 decision.

## 1 · Cross-module reach

| Touches | How |
|---|---|
| `alvoraa_portal` | Everything: `attendance_correction.raise_for_report` (new refusals), a new read and a new send beside `held_team.py`, `punch_fix._own_the_confirm_fields` (one condition), `punch_fix.day_sheet` (show a spanning request), the Whole team and month page forms in `portal.js` |
| `hrms` | Stock `Attendance Request` (range, overlap check, writes one Attendance per day on approval, skips holiday and leave days). Stock Employee, Salary Slip, Attendance read only. **No change to hrms code** |
| `frappe` | Whitelist (POST), rate limit, CSRF, permissions |
| Not touched | `alvoraa_goals`, `alvox_compensation`, `erpnext` |
| HRMS domains | Attendance (status, requests), payroll (a changed day moves pay; paid month guard), org structure (`reports_to`). Not leaves (only: leave days are skipped), appraisals, goals, compensation, learning |

**Personas.** Line manager (the user), HR Manager and HR User (decide each request), Employee (sees the change, may ask HR a question, privately), CXO (nothing new; no per-manager count), frontline employee (nothing on their phone). Role count: 4 roles matter (Employee as manager, HR User, HR Manager, System Manager) plus Guest, who gets nothing.

## 2 · Questioning the ask

- **Symptom or cause.** The cause is real and named: one wrong week costs 25 taps and 5 typed sentences (UX estimate, not timed). Accepted.
- **Who decides?** HR decides each request, as today. The system decides nothing. Not an automated decision.
- **Automating chaos?** The risk is a manager and employee agreeing a false week (01c R1). The controls: HR looks at each request, the 7-day cap, 50-person cap, 10 sends an hour, one waiting request per person-day, six up-moving reasons only, the manager's name on every request, and (new, C1) the employee sees it and can object. Reduced, not removed.
- **Demand.** Surbhi's own request (brief section 4). No count at DTC (D1 not run). Her decision stands.

## 3 · Gap analysis (comes first)

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | A "Last day" on the month-page form and the Whole team form | `raise_for_report(employee, from_date, to_date, ...)` already takes `to_date` (`attendance_correction.py:2443`). Both forms send one day (UX read of `acSubmit`, `trSubmit`; I read the function names in `portal.js` only: `acForm` 7702, `trAskForm` 17682) | **Extend** (screen only) | S |
| G2 | Range checks on the server: last day not after today, span ≤ 7 days, six reasons, no half day | Only `from_date` is checked against today; there is no span cap; any reason on the list is accepted (`raise_for_report` body, read). `to_date >= from_date` is checked | **Extend** (new refusals inside `raise_for_report`, for manager-filed requests) | S |
| G3 | No filing into a paid month | `held_day.is_in_final_slip(employee, date)` exists (`held_day.py:378`, one Salary Slip lookup, docstatus 1). Used for display only. 01c found no guard on the filing path | **Extend** (one overlap lookup; engineer's choice of loop or one query) | S |
| G4 | M2: list people with Absent days and say who is already waiting | `team_days` (`attendance_correction.py:2210`) returns days, a per-row `can_raise` and counts. **It has no request information** and its people list is HR-wide for a caller with the submit right. `held_team._team()` gives direct reports only | **Build new, small:** one read beside `held_days`, reading `_team()`. Cheaper rung rejected: `team_days` in the browser, because it cannot say "already waiting" (SEC-7) and its scope is wider than direct reports (SEC-1) | M |
| G5 | M2: send many, one result each | `send_held` is the pattern: POST, `_limited`, 50 cap, per-row savepoint and commit, day-row lock (`held_team.py:145-250`). Each row can go through `raise_for_report` | **Build new, small:** a sibling loop around `raise_for_report`. Cheaper rung rejected: a browser loop (rate limit, half-done state) | M |
| G6 | Rate limit | `field_app_limits._limited(field, source, limit, window, message)` (`field_app_limits.py:59`). OPS-15 decided: 10 sends an hour | **Configure** (a number on an existing decorator) | S |
| G7 | One waiting request per person-day | Stock `validate_request_overlap` refuses any overlapping request with `docstatus < 2` (stock `attendance_request.py:109-127`). 087's override relaxes this only for punch fixes (`overrides/attendance_request.py`). **A Declined request stays at docstatus 0** (`attendance_correction.py` around 1300: "a decline stays a draft"), so stock may refuse a new ordinary request over a Declined one. Not proven | **Reuse**; add the 086 day-row lock; **engineer proves the Declined case (AC-21)** | S |
| G8 | Weekly off, holiday, leave day inside a range | **Confirmed in stock source:** `create_attendance_records` writes only days where `should_mark_attendance` is true; it skips a holiday (unless `include_holidays`) and an approved leave day (stock `:154`, `:223-243`). The whole request is refused only when every day is skipped (`validate_no_attendance_to_create`, `:57-75`). `raise_for_report` never sets `include_holidays`. So the screen's "left as it is" is **true**. Which holiday list `is_holiday` reads at a tenant with shift or assignment lists: **not checked** (AC-19) | **Reuse** | 0 |
| G9 | Held day inside a range | HR's approval refuses it (`held_day.py:410-418`). Nothing refuses at filing | **Extend:** one refusal at filing (AC-18) | S |
| G10 | Manager's status fix needs no employee Confirm (D-2) | `_own_the_confirm_fields` sets `alvoraa_needs_confirm = 1` for any request filed by someone other than the employee, **plain status requests too** (it runs for every Attendance Request, `punch_fix.py:510`, before the punch-fix early return at 513). Only `manager_adds` (a time, no set-aside) is exempt (`:690-691`) | **Extend:** one extra condition beside `manager_adds` | S |
| G11 | Employee sees the change on the request card and every day it covers | `day_sheet` builds the request only when `is_punch_fix(r)` and filters `from_date == date` (`punch_fix.py:833-900`), so a status range is invisible there. `acReqCard` prints the request and its `explanation` | **Extend** the day sheet and the card | M |
| G18 | "Any query? Reach your HR." stores the employee's words, HR sees them, HR is told | 087's route `confirm(ok=0)` works only for punch fixes and **declines** a waiting request (`punch_fix.py:1368-1425`). Storage that fits: `alvoraa_disputed_by/on`, `alvoraa_dispute_reason` (Custom Fields, `punch_fix.py:100-107`); not in `request_fields()`, so no portal list returns them (`attendance_correction.py:1056-1080`, read). `register_notice.py` does not read them (grep of that file: only its own notice doc's `dispute_reason`, lines 293, 419, 884-895). **Rejected cheaper options:** a Comment on the request (shown in the Desk timeline to anyone who can read the request, which includes the filing manager, so it is not private; **Frappe core is not in this repo, so inferred**); a new field at a higher permission level (new field plus permission rows plus migration, for a case that has not happened yet) | **Build new, small:** one POST call; one bell Notification Log per HR user in scope; one line on HR's card. No new field, no new DocType | M |
| G12 | HR sees the day count and "One of N" | `acReqCard` and the HR card print `explanation`. Day count is not shown | **Extend** (text) | S |
| G13 | Held count and "Open Held view" | `held_days(day=None|date|"all", start)` already takes a day (`held_team.py:~105-117`) | **Reuse;** count comes from the new read; button only | S |
| G14 | Notification per request | No email or bell call in `held_team.py` or `raise_for_report` (read). Stock `on_update` only publishes a live refresh (`publish_update`). Notification records on the site: **not checked** | **Check before build (OPS-19)** | S |
| G15 | HR decides many together | Not found; Q6 not checked | **Drop** (not in this slice, brief) | 0 |
| G16 | Standard Frappe HR for many people | **Employee Attendance Tool**: HR Manager only, one date, Desk (`employee_attendance_tool.json`: one permission row, HR Manager). Stock Attendance Request takes a range, one person | **Not a fit for a branch head;** it stays HR's route for a store-wide outage | 0 |
| G17 | Monthly limit for a manager-filed request | `enforce_monthly_limit` counts it **once per request**, by month of `from_date`, against the **employee's** allowance, and refuses with a sentence aimed at the employee (`held_day.py:200-249`) | **Reuse as is**, reword the refusal for a manager filer (AC-22); policy question Q1 | S |

### Recommend dropping (not in this slice)

| Dropped | Reason |
|---|---|
| Employee Confirm for a manager's status fix | Surbhi's D-2 (4 Dec). The employee is shown the change instead (US-9, US-13) |
| Monthly notice line for a manager's approved status change (PRIV-5) | Surbhi's C1 answer (4 Dec) takes another road. Not built. `register_notice.py:243-244` still skips it |
| Tick-all box | Surbhi's D-4 (4 Dec) |
| Bulk approval for HR; a filter by batch; a batch id field; mixed held and other rows; "Other" or lowering reasons on a range; a per-manager count; a new index; a queue; a cache | Brief "Not doing", 01b subtract pass, OPS-23 |
| A new "undo" for a disputed approved status request | Not asked. HR cancels from the Desk (existing). Q5 |
| The DTC read-only count (D1) | Surbhi did not ask for it (brief) |

**Single source of truth.** Whether a day is Absent or Held: `Attendance.status` with `docstatus = 1`. Whether a request is waiting: Attendance Request with `docstatus = 0` and `alvoraa_review_status` not in `DONE_STATES` (Declined, Withdrawn), **overlapping** the dates. Who is a direct report: `Employee.reports_to` with `status = "Active"` via `_reports_to(me.name, deep=False)`. The page keeps no copy.

## 4 · Process flow

**M1, one person.**
1. Manager opens a report's month (or Whole team), taps the first wrong day, picks a reason.
2. "Last day" is already the first day. She moves it (box offers only days that fit). Page says what it covers.
3. She types one sentence and presses the button. One call, one request, covering the range.
4. Server checks, in order: incomplete? scope (direct report)? last ≥ first? last not after today? span ≤ 7? reason one of six? manager switch? filing window (on the first day)? paid day? held day? overlap? monthly limit? reason sentence present? Then files one request in Waiting, with the manager's stamp.
5. Banner "Sent to HR." The Absent days show "Waiting for HR". The employee can open their month and see it (US-9).
6. HR decides once. Approve writes Present (or Work From Home) on each Absent or unrecorded day, skips days off and leave days, leaves Present days alone. Decline writes nothing.
7. **Unhappy:** any refusal keeps what she typed; offline sends nothing; a lost answer says "do not send again, check the month"; HR declines; the employee uses "Any query? Reach your HR." (US-13).

**M2, several people.**
1. On Whole team she presses "Fix for several people". Picks first and last day (≤ 7), the reason, ticks people.
2. Each ticked person has their own reason box. Optionally she ticks "Use the same reason for everyone ticked" and types once; it is copied into every ticked box.
3. Bar: "10 people ready". She presses Send; a confirm lists each person and sentence; she confirms.
4. Server sorts by person, files each row through the same door as M1 in its own commit. One answer per row.
5. Banner: all sent, some sent, or none. Refused rows stay ticked with the reason and wait for an edit.
6. **Unhappy:** over 50 (first 50 go); a lock wait (loop stops, earlier rows stay filed, the rest "not sent"); a double tap (one send); offline (nothing sent); lost answer (page re-reads who is waiting; never resends).
7. **Held days** are not fixed here. The line near the top counts them and opens the Held view (086).

**Employee, after a manager files.** Opens My requests or the day sheet of any covered day and sees: the days, what they become ("Absent to Present"), who sent it and when, the manager's reason, and "HR decides this. Nothing on your days changes until then. You do not need to confirm it, and you will see the answer here." After HR approves: "HR approved this on 17 Nov 2026. What changed: 12 to 16 Nov now show Present instead of Absent." (and the salary-slip line only when AC-84 says it is true). A text link, "Any query? Reach your HR." (wording may be polished at build), opens one box, "What is not right?", with "Only HR will read this." and "Send to HR". Nothing about the request or the days changes. HR gets one bell and reads the words on the request.

## 5 · Epic and user stories

**Epic 096: A line manager asks HR to fix a run of wrong days for one person, or the same days for several people, in one go. HR still decides each request, and the employee can see it and object.**

| ID | Story | Pts | INVEST note | Prototype | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|---|---|
| US-1 | *As a* line manager *I want* a "Last day" box on the month page form and the Whole team form *so that* I ask for a run of days in one request, one sentence | 3 | Valuable alone (works with today's server for a short range). Small: two forms | m1, m2 form | PRIV-1; OPS-8 | AC-1..12 |
| US-2 | *As an* HR manager *I want* the server to refuse a range that is in the future, over 7 days, a lowering reason, a paid day or a held day, *so that* one wide request cannot do harm whatever the screen sent | 5 | Independent (test by calling). Riskiest, Tier 1 | all error text | SEC-2, 3, 4, 5, 7; OPS-1, 14, 16 | AC-13..24 |
| US-3 | *As a* line manager *I want* a list of my direct reports who are Absent on the days I pick, with who is already waiting, *so that* I tick only people I can fix | 5 | New read; testable by its response | m3 list | SEC-1, SEC-7; PRIV-3; OPS-9, 10, 11, 17 | AC-25..32 |
| US-4 | *As a* line manager *I want* to tick people, give each their own reason (or copy one to everyone ticked), *so that* I say the truth for each and still type once when it is true for all | 5 | Depends on US-3 | m3 view | PRIV-1; OPS-7 | AC-33..42 |
| US-5 | *As a* line manager *I want* one bar, one confirm that lists each person and sentence, and a result I can trust even when the network drops, *so that* nothing goes that I did not mean | 5 | Depends on US-6 | m3 bar, sheet, banners | SEC-7; PRIV-2 | AC-43..50 |
| US-6 | *As a* line manager *I want* one call that files my rows and tells me per person what went, *so that* I do not open fifteen forms | 5 | Tier 1. Copies 086's pattern | m3 | SEC-1, 3, 6, 7; PRIV-1, 2; OPS-1, 5, 10-20 | AC-51..68 |
| US-7 | *As a* line manager *I want* the screens to say they are for Absent days only, count the held days on my dates and open the Held view, *so that* I do not think held days were fixed here | 2 | Small. Uses 086's view | m2, m3 held line | (v2 change) | AC-69..73 |
| US-8 | *As a* line manager *I want* my status fix to go to HR without waiting for the employee to confirm, *so that* staff with no login are not stuck | 2 | One condition in one place. D-2, Surbhi | m1 sent state | SEC-8 | AC-74..78 |
| US-9 | *As an* employee *I want* to see each change a manager filed in my name, on my requests and on every day it covers, with what it becomes and who sent it, *so that* nothing is changed in my name unseen | 3 | Replaces Confirm (C1). Server half (day sheet spans the range) can start now | **v7** screen 5 | PRIV-3, 4; SEC-9 | AC-79..90 |
| US-10 | *As an* HR manager *I want* the request card to show the day count, "One of N" and the employee's query if there is one, *so that* I decide on the facts | 2 | Text on an existing card | HR card (01b 5.3; query line not drawn) | SEC-9; PRIV-3 | AC-91..94, AC-115 |
| US-11 | *As an* employee *I must not* have a request filed in my name changed or deleted by the manager; *and* strangers, guests and skip-level managers can do nothing; *and* no log, error or notice holds my reason or batch | 2 | Must-not story; mostly tests | | SEC-1, 6, 7, 9; PRIV-1, 2, 3; OPS-8, 10, 11, 20-22 | AC-95..105 |
| US-13 | *As an* employee *I want* a text link to ask HR a question about a change a manager filed, *and* HR to read it and be told, *and* nobody else to read it, *so that* I can object without my words reaching my manager or the notice | 5 | Tier 1 (personal free text, who sees what). New small call; reuses 087's three fields | **v7** screen 5 (link and one-box form) | PRIV-2, 3; SEC-9 | AC-109..120 |
| US-12 | *As a* frontline supervisor on a shared phone *I want* the screens to work at 360 px, in Hindi, and keep nothing on the handset, *so that* I can use them | 2 | Check, not much new code | all, phone, Hindi | PRIV-1 | AC-106..108 |

**Points: 3+5+5+5+5+5+2+2+3+2+2+2+5 = 46.** No 8. Build order: US-2, US-3, US-6 (server) first; then US-1, US-4, US-5, US-7; US-8, US-9, US-10, US-13 together (they share the card, the day sheet and the new call); US-11 and US-12 tests last.

### YouTrack-ready table (not created; Surbhi's call)

| Summary | Description | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| 096-1 Last day on two forms | Date box, min/max, six reasons for several days, covers line, button words | Line manager | 3 | AC-1..12 | PRIV-1; OPS-8 |
| 096-2 Range checks on the server | Not future, ≤7 days, six reasons, paid day, held day, overlap, window pinned | HR manager | 5 | AC-13..24 | SEC-2..5, 7; OPS-1, 14, 16 |
| 096-3 Several-people list | New read, direct reports, Absent days, waiting overlap, held count | Line manager | 5 | AC-25..32 | SEC-1, 7; PRIV-3; OPS-9..11, 17 |
| 096-4 Several-people view | Ticks, per-person reason, copy checkbox, 50 cap, no select-all | Line manager | 5 | AC-33..42 | PRIV-1; OPS-7 |
| 096-5 Bar, confirm, result | Counts, per-row result, offline, lost answer | Line manager | 5 | AC-43..50 | SEC-7; PRIV-2 |
| 096-6 Several-people send | POST, 10 an hour, 50 rows, scope per row, lock, stamp, logs | Line manager | 5 | AC-51..68 | SEC-1, 3, 6, 7; PRIV-1, 2; OPS-1, 5, 10..20 |
| 096-7 Held pointer | Scope text, held count, Open Held view | Line manager | 2 | AC-69..73 | 01b v2 |
| 096-8 No Confirm for a manager's status fix | One condition in `_own_the_confirm_fields` | Line manager | 2 | AC-74..78 | SEC-8 |
| 096-9 Employee sees the change | Day sheet and card show a spanning request, what it becomes, who sent it; salary-slip line only when true | Employee | 3 | AC-79..90 | PRIV-3, 4; SEC-9 |
| 096-13 Any query? Reach your HR | Text link, one-box form, new POST call, stored in 087's three fields, one bell to HR, private to HR | Employee | 5 | AC-109..120 | PRIV-2, 3; SEC-9 |
| 096-10 HR card | Day count, One of N, the employee's query | HR manager | 2 | AC-91..94 | SEC-9; PRIV-3 |
| 096-11 Nothing leaks, nobody strays | Edits, deletes, strangers, logs, storage, audit, release checks | All | 2 | AC-95..105 | SEC-1, 6, 7, 9; PRIV-1..3; OPS-8, 10, 11, 20..22 |
| 096-12 Phone, Hindi, accessibility | 360 px, 44 px, 16 px, Hindi strings | Frontline supervisor | 2 | AC-106..108 | PRIV-1 |

## 6 · Data model

**Nothing new. No DocType, Custom Field, setting, patch, fixture or index.** Everything reuses a field that exists. Why no new field is enough: the range is `from_date` and `to_date`; "sent together" is a sentence on the existing `explanation`; the employee's query uses 087's existing dispute fields (`alvoraa_disputed_by/on`, `alvoraa_dispute_reason`). **Kept private to HR by the rules in AC-118, not by a new field.** The one new thing is a whitelisted call and one bell.

| DocType | Field | Used for | Read at |
|---|---|---|---|
| Attendance Request | `employee`, `employee_name`, `company`, `from_date`, `to_date`, `reason`, `explanation`, `half_day` | The request, one per person, over the range | `raise_for_report` body |
| Attendance Request | `alvoraa_review_status` (Select: Waiting, Approved, Declined, Withdrawn) | State; `DONE_STATES = (Declined, Withdrawn)` | `attendance_correction.py:196`, `:1328` |
| Attendance Request | `alvoraa_needs_confirm` | Set to 0 by the new condition (SEC-8) | `punch_fix.py:695` |
| Attendance Request | `alvoraa_disputed_by`, `alvoraa_disputed_on`, `alvoraa_dispute_reason` | The employee's "Any query? Reach your HR." words (US-13). Not in `request_fields()`, so no portal list returns them | `punch_fix.py:100-107`; `attendance_correction.py:1056-1080` |
| Attendance Request | `alvoraa_review_note`, `alvoraa_reviewed_by`, `alvoraa_reviewed_on` | HR's decision and its note to the employee (also the HR login that approves; used by AC-84) | `attendance_correction.py:1131` (`note`) |
| Attendance | `status` (Absent, Held, Present, ...), `docstatus` | Who is listed; what approval changes | `held_team.py` list query |
| Salary Slip | `employee`, `docstatus = 1`, `start_date`, `end_date` | The paid-day refusal | `held_day.py:378` |
| Employee | `reports_to`, `status`, `user_id`, `company` | Scope; the company of the request; whether the person has a login | `_reports_to` |

**Reasons allowed on a range and on every M2 row (six):** Missed Punch Both Ways, Marked Absent by Mistake, Work From Home, On Duty, Field Work, Training. All six are in `REASONS` (`attendance_correction.py:91-101`). Not allowed: Other, Forgot to Punch In, Forgot to Punch Out.

**Settings read, none added:** the manager switch (`manager_on_behalf_on()`, unset means on, `:1514`), the filing window (`manager_filing_window_days()`, blank means no limit, `:1530`), per-company Confirm switch (`confirms_are_on`, `punch_fix.py:134`).

## 7 · States and transitions

No new request state. Request states are today's: Waiting → Approved, Declined, Withdrawn (`attendance_correction.py:196`).

| State | Who moves it | Next | Read-only after | Notified |
|---|---|---|---|---|
| Waiting | Created by the manager | Approved (HR), Declined (HR), Withdrawn (employee, existing) | Dates, reason, sentence: the filer cannot edit (086 SEC-7) | No message to the employee or manager. The employee sees it on opening the app. A query (US-13) does **not** change the state; it rings one bell for HR |
| Approved | HR | Cancelled from the Desk (HR). A query from the employee changes nothing; the day stays as approved | Everything | No message |
| Declined | HR or the employee | Terminal. A new request is a new document (subject to AC-21) | Everything | No message |

**Screen row states (M2):** can fix, already waiting, held, sent just now, not sent (with reason). Terminal for the screen: sent. Reversible: not sent, until the manager edits or unticks.

**Reversibility.** A manager cannot take back a filed request (086 decision, not changed). HR can cancel an approved one; stock `on_cancel` cancels the Attendance rows linked to the request, which **does not put the old status back** (see AC-105 and edge case E11).

## 8 · Permission and visibility matrix

Row rules come from `_reports_to(me.name, deep=False)` (Active direct reports) for the list and the send, and for every caller of `raise_for_report` (ALV-425, `:2506-2513`).

| Role | Attendance Request (M1 door, `raise_for_report`) | M2 list and send | `confirm` (Not right) | Decide (approve, decline) | Read the filed request |
|---|---|---|---|---|---|
| Employee who is a manager (Active, switch on) | Create for **direct reports only**, own scope; no edit or delete after filing | List and send for direct reports only | Only if it is about themselves | No (and never their own filed request, `refuse_raiser_submit`) | Own filed requests; the employee's own record |
| Employee, no reports | Own days only, through the ordinary door (unchanged) | Button absent; direct call refused with a sentence | Own requests filed by someone else | No | Own |
| Skip-level manager | Refused (not a direct report) | Not listed; row refused if forced | n/a | No | Reads the month as today; **whether they can read `explanation`: not checked** |
| Manager who also holds the submit right, no HR role | Direct reports only, not HR scope (ALV-425) | Direct reports only | n/a | As their role allows, never their own filed request | As above |
| HR User, HR Manager | Direct reports only on this door (they decide elsewhere) | Direct reports only | Own requests only | Decide, within company scope (`refuse_outside_company`), never their own day | In scope |
| System Manager | Same as HR on this door | Same | Own | Decide | In scope |
| Employee (the person the change is for) | n/a | n/a | Asks HR (US-13) on a request **a manager filed for them**, once, Waiting or Approved; refused on their own, HR-filed, punch-fix, Declined or Withdrawn requests | No | Own request; sees the state and the manager's reason, **never the batch size** |
| **Must not see the employee's query text:** the filing manager, a skip-level manager, any other employee, any non-HR login, the monthly notice | | | | | |
| CXO | Nothing new; counts as HR only if they hold an HR role | Nothing new | Own | Per role | Per role |
| Guest | Nothing | Nothing | Nothing | Nothing | Nothing |

**Negative cases (who must NOT see or do):**
- A manager must not file for, list or learn the name of a skip-level report, another manager's report, a leaver or a person in another company who does not report to them, in the list, in a refusal, or in a log.
- The employee must not see how many others were in a batch (AC-80). No employee sees another employee's request.
- No list or response may carry a leave type, reason for absence, user id, email, GPS or photo (AC-28).
- The manager must not change or delete a request after filing (AC-95).
- No screen shows a count of requests per manager (AC-98).
- The free-text reason is visible to the employee, the filing manager and HR in scope only.

## 9 · Acceptance criteria

Oracle in every AC is a field value, a request state, a screen text, an HTTP status or a log line. **"Fails first"** applies to every AC whose control is a refusal: the test is written, the control is removed, the test must fail, the control is restored.

### US-1 · Last day on the two forms (m1, m2 form)

- **AC-1** *Given* a manager with a direct report marked Absent on 12 Nov, *when* she taps 12 Nov on the month page, *then* the form shows a date box labelled "Last day" with "Up to 7 days", set to 12 Nov, and the help "First day: Thu 12 Nov 2026. Leave the last day as it is to ask for one day only." *When* she sends without touching it, *then* the POST carries `to_date` equal to `from_date`, as today (assert the payload).
- **AC-2** *Given* first day 12 Nov and today 25 Nov, *then* the box's `min` is 12 Nov and `max` is 18 Nov. *Given* first day 22 Nov and today 25 Nov, `max` is 25 Nov. Days outside cannot be picked in the box.
- **AC-3** *Given* Last day later than first day, *then* the reason list holds exactly the six in section 6, in that order, with the line "Several days: only reasons that put a day right are offered. A reason that lowers a day, or needs its own words, is for one day at a time." *Given* she had picked "Other" and then moves Last day, *then* the reason select is empty (cleared, not kept). *Given* one day, *then* the list is the nine of today.
- **AC-4** *Month page:* "Covers 5 days, 12 to 16 Nov 2026. 4 Absent, 1 weekly off." and "Sun 15 Nov is a weekly off. It is left as it is." *Whole team:* "Covers 5 days, 12 to 16 Nov 2026." only. The weekly-off line is shown only where AC-19 passes (it reads the same holiday list stock reads).
- **AC-5** *Button words:* month page "Ask HR to fix 5 days"; Whole team "Send 5 days to HR"; one day: today's words. The button is never greyed. *When* pressed with no reason, *then* "Choose what went wrong." appears beside the reason and focus moves there; with no sentence, "Write a reason so HR can decide." beside the box.
- **AC-6** *Line above the button:* one day "HR decides this. Your name goes on the request, so they know you are standing behind it."; several days "HR decides once, for all 5 days. Your name goes on the request." No sentence about the employee being asked to confirm appears (D-2).
- **AC-7** *When* she presses the button twice quickly, *then* exactly one POST is made and the button reads "Sending… please keep this page open".
- **AC-8** *After a successful send,* month page: banner "Sent to HR. 5 days, one request. HR will decide once." and the Absent days in the range read "Waiting for HR". Whole team: the row reads "Waiting for HR" and a banner names the range.
- **AC-9** *Error words, exact:* last before first "The last day cannot be before the first day."; after today "You cannot raise a correction for a day that has not happened yet."; over 7 days "7 days at most in one request. The last day you can pick is 18 Nov 2026. For more days, send a second request." in a red box under the date, with `role="alert"`.
- **AC-10** *Given* the person already has a request waiting for 17 Nov, *when* she picks a range that includes it, *then* on the month page, before sending: "Ravi already has a request waiting with HR for Tue 17 Nov. One request cannot cover it. Pick a last day before Tue 17 Nov, or wait for HR." On Whole team (found by the server): "Nothing was sent. Ravi already has a request waiting with HR for Sat 14 Nov. One request cannot cover it. Send the days before Sat 14 Nov, or wait for HR. What you typed is still here."
- **AC-11** *Offline:* "Nothing was sent. You are offline. What you typed is still here. Connect, then press Send again." *Answer lost:* "We did not get an answer from the office. It may have gone through. Please do not send again. Check Ravi's month for "Waiting for HR" first." A refusal keeps the typed reason.
- **AC-12** The first day is also printed as "Thu 12 Nov 2026" beside the native date box, so a device's own date order cannot mislead.

### US-2 · Range checks on the server (SEC-2, 3, 4, 5, 7)

*Each is tested by calling the endpoint directly, bypassing the page.*

- **AC-13** *Given* today is 25 Nov, *when* a manager posts `from_date` 24 Nov, `to_date` 26 Nov, *then* refused with "You cannot raise a correction for a day that has not happened yet." and no Attendance Request exists afterwards (count before = count after).
- **AC-14** *Given* a 7-day span (`to_date - from_date = 6`), *then* filed. *Given* 8 days, *then* refused with the sentence in AC-9 and nothing filed.
- **AC-15** *Given* a filing window of 5 working days, *when* `from_date` is 9 days ago, *then* refused with the window sentence; *when* 3 days ago to today, *then* filed. *Given* the window blank, a range wholly in the past is not refused for age. The window is checked on `from_date` only (it is the oldest day).
- **AC-16** *Given* a range of 3 days, *then* "Other", "Forgot to Punch In", "Forgot to Punch Out" and `half_day=1` are each refused and nothing filed. *Given* one day with "Other" from M1, *then* accepted exactly as today (regression).
- **AC-17** *Given* a submitted Salary Slip (docstatus 1) for the employee covering 1 to 30 Nov, *when* a manager files 28 Nov to 2 Dec, *then* refused with "{day} is already on a final salary slip. Ask HR to correct it." (no pay figure) and nothing filed. *Given* the slip is cancelled, *then* filed. *Given* a **single-day** manager request on a paid day, *then* **unchanged** (accepted) until Surbhi answers Q2. Applies to every range and every M2 row.
- **AC-18** *Given* a Held day inside the range, *then* refused at filing with "{day} is held. A held day needs a time, not a reason. Send it from the Held view, or pick days that leave it out." (wording needs Surbhi's yes). *Given* a single-day request for a Held day, *then* unchanged.
- **AC-19** *Given* one employee with in the range: an Absent day, a Present day, a Half Day, an approved-leave day, a weekly off, a holiday and a day with no record, *when* HR approves, *then* read each Attendance row before and after: Absent and no-record days become the reason's status (Present, or Work From Home for that reason); the weekly off, holiday and leave days are not written; **no weekly off, holiday or leave day becomes Present**; no day goes down. Run once at a tenant where the weekly off comes from a shift's holiday list (DTC Ambala, Monday) and once from the employee's list; the month page's "weekly off" line must agree with what is written. *Given* every day of the range is skipped, *then* the request is refused with "Every day from 12 to 16 Nov is a day off or leave, so there is nothing to fix." (not the stock table).
- **AC-20** *Given* a waiting request for 13 to 16 Nov, *when* a second for 10 to 14 Nov is filed for the same person, *then* refused (plain sentence naming the first overlapping day, not the stock HTML link) and one request remains.
- **AC-21** *Given* a Declined request for 12 Nov, *when* a manager files 12 to 16 Nov, *then* the outcome equals what a single-day request for 12 Nov gives today, and the test records which it is. Any refusal is in plain words. **Engineer proves it (G7); the result goes to Surbhi (Q3).**
- **AC-22** *Given* a range, *then* it counts **once** against the employee's monthly limit, in the month of `from_date`. *Given* the employee is at the limit and the filer is a manager, *then* the refusal reads "{Name} has used the {n} requests a month the organisation allows, so this one cannot be sent. Ask HR to file it." (proposed words, replaces the sentence that speaks to the employee). The limit's behaviour is otherwise unchanged. Q1 is the policy question.
- **AC-23** *Given* a manager with two direct reports, *when* she files for a skip-level report, another manager's report, a leaver, a person with the same name in a second company who does not report to her, or herself via this door, *then* all refused. *Repeat as* a login with the submit right and no HR role, and as HR User: same. A direct report whose company differs from the manager's: filed, with the report's company.
- **AC-24** *Given* a range, *then* an empty sentence is refused ("Say why, so HR can decide. A reason is needed on every request."); the sentence is cut to 500 characters at most; blank lines are collapsed so 088 cannot cut it short; the stored `explanation` ends with "Raised by {name} ({id}), their reporting manager, on behalf of the employee."; exactly one Attendance Request exists, with `from_date` and `to_date` as sent.

### US-3 · The several-people list (SEC-1, SEC-7, PRIV-3)

- **AC-25** *Given* a manager with 3 direct reports and a login holding the submit right, *when* she opens the list, *then* it holds direct reports only (never HR-wide people, never herself). The same for HR User and for a manager whose Employee is Left (empty). *Fails first:* point the read at `team_days` and watch HR-wide people appear.
- **AC-26** *Given* dates 12 to 16 Nov, *then* a person is listed only if they have at least one Attendance with `status = "Absent"`, `docstatus = 1` in the range. Everyone else is left out; the line "2 people are not listed: they have nothing to fix on these days." counts only direct reports and names nobody.
- **AC-27** *Row kinds.* (a) can fix; (b) **already waiting**: a waiting request **overlapping any day** in the range (not only the same `from_date`, unlike 086's `_open_filters`), no tick; (c) **held**: the person has any Held day in the range, no tick, even if they are also Absent on other days; (d) sent just now (page state). A Declined or Withdrawn request does not make a person "already waiting".
- **AC-28** The response holds, per person: id, name and the dates of Absent or Held days. It holds none of `leave_type`, `user_id`, `email`, `latitude`, `longitude`, any photo field, or any reason for absence (key list asserted).
- **AC-29** *Given* a range over 7 days, *then* the list is hidden under the error of AC-9 and no read is made; the server also refuses it. *Given* nobody qualifies, *then* "Nobody needs fixing on Thu 19 Nov." and "People appear here when they are marked Absent on the days you pick, and have no request waiting. Pick other days to look again." with the button "Pick other days".
- **AC-30** The held count and the Absent list come from one read (a single response), scoped by `_team()`. The read is a GET-safe whitelisted call carrying only the two dates in its arguments (no names in the URL).
- **AC-31** *Given* a team of 400 with Absent days, *then* the page shows 50 people at a time ("Showing 1 to 50 of 400 people", Previous, Next) and ticks are kept across pages in memory only.
- **AC-32** The read has no cache decorator and no `Cache-Control: public` on `/api/method/` (grep and a response header check). Nothing is stored between calls.

### US-4 · The several-people view (m3)

- **AC-33** The button "Fix for several people" sits beside the chips on Whole team. It is shown only where at least one row has `can_raise`. It is absent when nobody reports to the caller or the manager switch is "0".
- **AC-34** The view shows, top to bottom: title "Ask HR to fix the same days for several people"; help "Pick the days, say what went wrong, tick the people. Each person gets their own request, and HR decides each one."; the scope line (AC-69); the pointer "A reader down for the whole store? Tell HR. They can repair every day for everyone at once."; First day and Last day; "What went wrong?" with the six reasons and "The day would be marked Present."; the checkbox "Use the same reason for everyone ticked" (unticked); the count "12 people"; the list; the bar. **There is no select-all control**: the DOM holds only the per-person ticks and the copy checkbox.
- **AC-35** *When* a person is ticked, *then* their own box appears: "Reason for Ravi · Required". The whole row is the tick target.
- **AC-36** The reason chosen in "What went wrong?" is one value for the whole send. A person who needs a different reason goes in a second send.
- **AC-37** *The copy checkbox, as drawn in v4.* (a) Ticked: a box "Reason for everyone ticked" appears with the help that it is copied into each box and can still be changed one by one; typing in it copies into **every** ticked person's box as typed, **replacing words already typed by hand** (as drawn). (b) A person ticked later gets the copy if their box is empty; a box that already has words is not overwritten. (c) After the shared box is edited again, every ticked box is re-copied. (d) Unticking the checkbox wipes nothing: every box keeps its words and the shared box goes away. Checked by DOM test on each rule.
- **AC-38** *Given* a ticked person with an empty box, *then* "Add a reason to include Ravi." shows and they are not counted as ready. The bar says "{n} ticked, but no reason yet. Add a reason for each to include them."
- **AC-39** *Given* more than 20 ticked, *then* the bar adds "20 at most in one send. The first 20 go now; 6 stay here for the next send." The confirm lists exactly 20: the first 20 in the order shown on the page [ASSUMPTION]. *(Cap lowered to 20 by Surbhi, 4 Dec 2026.)*
- **AC-40** Nothing from the view is written to `localStorage` or `sessionStorage`; reload loses the ticks.
- **AC-41** Reasons of 500 characters or less. Text asks for no health or family detail ("No health or family details.").
- **AC-42** A person in "already waiting" or "held" has no tick and no box.

### US-5 · Bar, confirm, result

- **AC-43** *The bar sticks to the bottom:* "10 people ready · HR decides each one. Your name goes on each." and "Send 10 to HR". The count equals ticked people with a non-empty reason, capped at 20 for the send. *(Cap lowered to 20 by Surbhi, 4 Dec 2026.)*
- **AC-44** *The confirm* (`role="dialog"`, `aria-modal`): "Send 10 requests to HR?", "Your name goes on each request. HR decides each one. Each person gets one request, for the days you chose.", then one line per person with their own sentence (scrolls after about 5), "Go back" and "Send 10 to HR". Focus is trapped; Escape and "Go back" close it and return focus to Send. Nothing is sent before the confirm. Nothing is pre-ticked. No sentence about the employee being asked to confirm.
- **AC-45** *Banners:* all sent (green) "10 of 10 sent to HR. HR will decide each one."; mixed (amber) "Sent 8 of 10 to HR. 2 not sent. The reason is on each one below." with "Go to the first one"; none (red) "Nothing sent. 10 not sent. The reason is on each one below." The banner counts equal the number of rows in each state (assert both).
- **AC-46** A refused row stays ticked, keeps its sentence, and gets a red box: "Not sent. [sentence] Change the reason or untick, then send again." It is not "ready" until the manager edits it or unticks.
- **AC-47** *Offline:* "Nothing was sent. You are offline. What you typed is still here. Connect, then press Send again." Nothing leaves the page.
- **AC-48** *Answer lost* (no answer in 10 seconds): "We did not get an answer from the office. Some requests may have gone through. Checking now, please do not send again." The page re-reads the list (AC-25) and then says "Checked with the office. 8 of 10 are now waiting with HR. 2 still ready." It never sends again by itself. *(Decided by Surbhi, 4 Dec 2026, relayed by the coordinator: "no answer in 10 seconds" means the portal's shared limit, `CALL_LIMIT_MS`, which is 15 seconds. No separate 10-second number, no code change.)*
- **AC-49** *When* Send is pressed twice quickly, *then* exactly one POST leaves; "Sending 10… please keep this page open".
- **AC-50** *Per-row sentences* (server's own sentence wins when it names a real day or number): "Already waiting with HR. Someone sent a request for this day a moment ago, so nothing more is needed."; "12 Nov is already a day off for Meena (leave or holiday), so there is nothing to fix."; the window sentence (AC-15); the paid-day, held-day and monthly-limit sentences of AC-17, 18, 22; anything else "Could not send this one. Nothing was filed for it. Try again." No raw server text, no HTML link.

### US-6 · The several-people send (Tier 1)

- **AC-51** *Over real HTTP:* a GET is refused; Guest is refused; a signed-in POST without the CSRF token is refused and nothing filed. The method is `@frappe.whitelist(methods=["POST"])`, no `allow_guest`.
- **AC-52** *Given* 10 sends by one user in an hour, *then* each is accepted; the 11th is refused with "Too many sends. Please wait a while." and nothing filed. The decorator reads `_limited(SELF_KEY, "user", limit=10, window=3600, ...)` (OPS-15). A `send_held` call does **not** use up this bucket, and `send_held` keeps 30 (assert `__alvoraa_limit__` of both).
- **AC-53** *Given* 21 rows, *then* nothing is filed and "20 at most in one send." is returned. *(Cap lowered to 20 by Surbhi, 4 Dec 2026.)* *Given* `rows` empty, not a list, or "not json", *then* a sentence, never a traceback. An 8-day row refuses that row only (AC-14).
- **AC-54** A row accepts only `employee`, `from_date`, `to_date`, `reason`, `explanation`. An extra key (for example `alvoraa_needs_confirm=0`, `half_day`, `missing_time`, `missing_log`) has no effect.
- **AC-55** *Scope per row.* One send holds a direct report, a skip-level report, another manager's report, a person in a second company who does not report to the caller, a leaver, a made-up id and the caller's own id. *Then* only the direct report is filed; the six others each get "Not sent. This person is not one of your direct reports." with no name; `security.log` (read from a fresh process) has six lines with a rule code, the caller and the id only. *Fails first:* drop the per-row check and watch a stranger get through `raise_for_report`'s name-bearing refusal.
- **AC-56** *Given* the same person twice in one send, *then* the second row is "Not sent. Already waiting with HR."
- **AC-57** *Given* a row whose reason is not one of the six, *then* that row is "Not sent." with a sentence; the others go.
- **AC-58** Every row goes through `raise_for_report`, so each row is subject to AC-13 to AC-24 (a row with a paid day, a held day, a window miss, an overlap, a monthly-limit miss: each refused alone, others filed).
- **AC-59** *Given* a row for a person with no Absent day in the range (all Present, or only days off), *then* that row is refused with a sentence and no other person's detail.
- **AC-60** *Per-row safety.* Rows are sorted by person; each is filed in its own commit after a lock on the person's day row, followed by a plain (non-locking) duplicate read (the 086 order). **No locking read on `Attendance Request`.** *Given* a forced lock timeout on row 3 of 5, *then* rows 1 and 2 stay filed, row 3 and later say "Not sent. The office was busy with something else. Reload the page, then send again.", and one Error Log entry exists (AC-64).
- **AC-61** *Given* the same payload sent twice, *then* one request per person exists. *Given* two sends at once from two threads, *then* one request per person. *Given* a lost answer, *then* reloading shows what went (AC-48).
- **AC-62** *For a send of N > 1 rows,* each filed request's `explanation` ends, after a blank line, with "One of {N} sent together." followed (after another blank line) by the manager's stamp. N is the number of rows in the send (at most 20: cap lowered to 20 by Surbhi, 4 Dec 2026)), as in 086 [ASSUMPTION: HR may read "One of 11" when 8 were filed]. The manager's own sentence is first, before any blank line. A single-row send has no such line.
- **AC-63** The response holds, per row: `employee`, `ok`, the request name or a sentence; plus `sent` and `not_sent`. It never holds the reason, a date list or a name outside the manager's own team.
- **AC-64** One Error Log entry per call, only when a fault happened, titled "Bulk attendance fix send: a fault", whose message is the manager id, the row count, sent, not sent and the first fault class name. Never an employee name or id, a reason, a date list or the copied text. Refusals of a person outside the team go through `access.log_refusal` with a fixed code.
- **AC-65** *Measured on a dev copy, 50 people by 7 days:* query count (budget under 300), total time (budget under 2 s) and the 1-to-3 s estimate checked; numbers written in `04-test-report.md`. If over 2 s, the cap per send goes down (configuration); no queue is added. Not measured yet: the numbers in OPS-12 and OPS-17 are estimates.
- **AC-66** Neither new call has a cache decorator or stored result (grep).
- **AC-67** *Given* a 50-person send on a dev copy, *then* Email Queue and Notification Log rows created by it number at most 1 for HR and 0 for the employees. If a stock or site Notification emails HR per insert, it is suppressed for this path or replaced by one summary (OPS-19). **Gate: the dev site's Notification list is read first, read-only, with Surbhi's word.**
- **AC-68** The table of limits is pinned: send_held (30, 3600) and the new send (10, 3600) are both asserted, so neither can drift.

### US-7 · The Held pointer (v2 change)

- **AC-69** Both the several-people view and the Whole team page show "This screen is for Absent days only." and "Held days (a punch is missing) need a time, not a reason. Fix those in the Held view."
- **AC-70** *The held count* is the number of Held days (`status = "Held"`, `docstatus = 1`) of the caller's direct reports on the picked dates **that the Held view would list** (no open request on that day). On the several-people view it follows the dates as they change. Oracle: equal to the row total `held_days` returns for the same dates and person set.
- **AC-71** *Given* count above zero, *then* an amber line: "3 held days on these dates need a time." (1: "1 held day on these dates needs a time.") then "Not fixed here. Open the Held view to send the time." and the button "Open Held view (3)". *Given* zero, *then* the quiet line "No held days on these dates." and **no button**.
- **AC-72** The button opens the existing 086 Held view. **Dates preset:** it opens on the **earliest day in the picked range that has a held row**, using `held_days(day=...)`, which already accepts a day (`held_team.py:~105-117`). The other held days are reached with the view's own day control, because that view shows one day at a time. [Recommendation; engineer confirms.]
- **AC-73** A person with any Held day in the range has no tick in the several-people list (AC-27c) and the row says "Held on Thu 12 Nov: a punch is missing. Send the time from the Held view." with the tag "Held".

### US-8 · No Confirm for a manager's status fix (D-2, SEC-8)

- **AC-74** *Given* a company with Confirm on and a manager with no HR role, *when* she files a 5-day "Marked Absent by Mistake" request, *then* `alvoraa_needs_confirm = 0` on it, and HR can approve it with no employee Confirm.
- **AC-75** *Then the same request is still marked (`alvoraa_needs_confirm = 1`)* when: filed by an HR login; filed by a manager who also holds HR User, HR Manager or System Manager; it sets a punch aside; it has `half_day`; the reason is "Other", "Forgot to Punch In" or "Forgot to Punch Out" (the condition is the six reasons, no time, no set-aside, `half_day` 0, filer not the employee and not HR). *Fails first:* drop the `half_day` part and watch a half-day request go unmarked.
- **AC-76** A client that posts `alvoraa_needs_confirm=0` on an HR-filed request: still marked (the field is server-owned on create and on edit, `punch_fix.py:675-720`).
- **AC-77** *Given* a company with Confirm off, *then* behaviour is unchanged (the field is 0 before and after).
- **AC-78** *Given* a manager-filed status request, *then* no screen, for any company, shows the Confirm button, the sentence "This was sent for you. Is it right?", "is asked to confirm in the app" or "No login, so cannot confirm in the app" (DOM test across every drawn state). The employee sees "You do not need to do anything. HR will decide, and you will see the answer here." plus the "Any query? Reach your HR." link of US-13.

### US-9 · The employee sees the change (Surbhi's C1 answer; prototype v7 screen 5)

- **AC-79** *Given* a manager files 12 to 16 Nov for Ravi, *when* Ravi opens My requests or his month page, *then* the card shows "12 Nov to 16 Nov 2026 · 5 days", what the days become ("Absent to Present"), who sent it and when (the manager's name and date), the manager's reason, and, while waiting, "HR decides this. Nothing on your days changes until then. You do not need to confirm it, and you will see the answer here."
- **AC-80** *Given* an M2 request ending "One of 11 sent together.", *then* the employee's card and day sheet **do not show that line or any batch size**; HR's card does (AC-92). *Fails first:* stop cutting the line and watch the employee's card show it.
- **AC-81** *Given* that request, *when* Ravi opens the day sheet for **each** day 12, 13, 14, 15 and 16 Nov (including a day that was not Absent), *then* the sheet shows the request: who sent it, the range, its state. `day_sheet` returns a request that **spans** the date (`from_date <= date <= to_date`), including a status request with no time, not only a punch fix starting that day.
- **AC-82** *Day sheet words:* waiting, "{Manager} asked HR to fix 12 to 16 Nov. HR will decide."; approved, "HR approved a request from {Manager}. This day changed from Absent to Present." (as v7 draws them; the engineer matches the exact words to v7).
- **AC-83** *Given* HR approved it, *then* the card says "HR approved this on 17 Nov 2026. What changed: 12 to 16 Nov now show Present instead of Absent." and lists **only the days that really changed**, read from the Attendance rows after approval (a weekly off, holiday or leave day that was skipped is not listed; a day that was already Present is not listed). Oracle: the listed days equal the days whose Attendance row now carries this request's name and a changed status.
- **AC-84** *The salary-slip line* "Your salary slip for November counts them as worked." shows **only if all of these are true**, checked on the server when the card is built: the request is Approved; every changed day falls in one month; a Salary Slip for that employee exists with `docstatus` 0 or 1 covering that month; and that slip's `creation` is later than the request's `alvoraa_reviewed_on` (it was made after HR approved, so it was built from the corrected days). The month in the sentence is that slip's month. **[Engineer to confirm that slips here are built from Attendance at creation.]**
- **AC-85** *The line is absent* when: no slip exists yet; the slip was created before the approval; the slip is cancelled; the changed days span two months; the request is Waiting, Declined or Withdrawn. No other sentence about pay replaces it. At a company whose payroll runs outside the portal (DTC, memory note, not re-checked) the line therefore never shows, and that is correct. *Fails first:* show it with no slip and watch the test fail.
- **AC-86** The block never appears for the employee's own request. For a request HR filed, today's behaviour (087 Confirm and Not right) is unchanged.
- **AC-87** *Given* the request is Declined, Withdrawn or cancelled, *then* the card says so in plain words and no "Any query? Reach your HR." link is offered on it.
- **AC-88** No Confirm button, no "Is it right?" block and no time box show on a manager's status fix (the AC-78 DOM test also covers this screen).
- **AC-89** *Given* an employee with no login, *then* nothing new reaches them. **This is the residual risk Surbhi accepted (section 15, C1). It is stated, not hidden.**
- **AC-90** The day-sheet read stays one day, own record, and uncached (as today). Another employee asking for Ravi's day gets Ravi's refusal, not his request.

### US-13 · "Any query? Reach your HR." (private to HR; prototype v7 screen 5)

*Surbhi, 4 Dec: the words are **private to HR**. They are never printed on the monthly notice and never shown to the manager. "Link not button". The link's wording may be polished at build (her word "Go ahead, just improve the fore mentioned text").*

- **AC-109** *The link.* On the request card and on the day sheet, there is a **text link** (an `<a>` or a link-styled control, not a button) whose words are a short, friendly question plus a pointer to HR. v7 draws "Any query? Reach your HR."; the exact words are **not pinned** and the final wording is written in `03-implementation-notes.md` for Surbhi to see. The word "concern" appears in no on-screen text. The link is shown only when: the request was filed for the employee by a manager (owner is neither the employee nor an HR login), is Waiting or Approved, and no query has been sent on it. *Fails first:* show it on the employee's own request and watch the test fail.
- **AC-110** *The form.* Pressing the link opens one box labelled "What is not right?" with "Required", the line "Only HR will read this.", a "Send to HR" button and v7's refusal when empty. Text at most 500 characters. Nothing in `localStorage` or `sessionStorage`.
- **AC-111** *The call.* A new POST-only, logged-in-only whitelisted call takes the request name and the text. *Given* a valid call, *then* `alvoraa_disputed_by` is the employee's login, `alvoraa_disputed_on` is now, `alvoraa_dispute_reason` is the trimmed text; **`alvoraa_review_status`, `docstatus`, the dates and every Attendance row are unchanged** (compare before and after). Sending a query is not a decision.
- **AC-112** *The confirmation.* After sending, the page says it was sent to HR and that the day stays as it is until HR decides. **It promises a reply "here" only if ⚠ D-A is decided that way** (section 16). [v7 draws "HR will read it and reply here"; by default this spec drops "and reply here" because nothing in the code replies. Needs Surbhi's yes either way.]
- **AC-113** *Once per request.* A second call on the same request is refused with "You have already sent HR a message about this request." and the link is gone from the card. Nothing is overwritten.
- **AC-114** *Who may call.* Refused, with nothing written, for: a request that is not the caller's ("That request is not about you."); the caller's own request; an HR-filed request (it keeps the 087 route); a punch fix (it keeps "Not right"); a Declined, Withdrawn or cancelled request; an empty or over-500 text; a GET; a Guest; a call with no CSRF token (real HTTP). Each refusal writes one `security.log` line with the rule code, the employee id and the request name, **never the text**.
- **AC-115** *HR sees it.* On the HR request card the employee's words show as "Query from {Employee}, 17 Nov 2026:" followed by the text, for a Waiting and for an Approved request. Only a login in HR scope for that company sees it. **[HR's card is not drawn in v7: needs the designer and Surbhi's yes. UNVERIFIED whether the card reads the dispute fields for a request with no time; one line is added if not.]**
- **AC-116** *HR is told.* One bell (Notification Log) goes to each Active user holding HR Manager or HR User for whom the employee is in scope, reading "{Employee} sent HR a query about a request filed by {Manager}." It carries **no query text**. No email. Nothing goes to the manager, the employee or any other user. *Given* three HR users in scope and two out of scope, *then* exactly three bells exist. [Engineer finds the existing scope helper (`access.employee_in_scope`); I did not find a ready recipient list.]
- **AC-117** *How HR answers.* Per ⚠ D-A. **Default if D-A is "no reply in the app":** HR answers outside the app; if the days are wrong HR declines or cancels the request with the existing buttons, and the employee sees the result on the card (AC-79, AC-87). HR's decision note, `alvoraa_review_note`, is already shown to the employee ("Note to the Employee") and is the only in-app words HR sends back. No new reply control is built.
- **AC-118** *Private to HR, the test Surbhi asked for.* *Given* an employee sends a query containing a marker string and the company has notices on, *then* the marker appears in **none** of: (a) the monthly notice list and print for that employee's company and month (`register_notice`); (b) any response the filing manager, a skip-level manager or another employee can obtain: `month` of the report, `team_days`, the several-people read, `held_days`, the send's response, the manager's request lists, `frappe.client.get`, `frappe.client.get_list` and the form load of that Attendance Request, read as the filing manager; (c) the Notification Log, ToDo and Email Queue of the manager; (d) any log file or the Error Log. The marker **does** appear for HR in scope and in the employee's own confirmation state. *Fails first:* write the text into `explanation` and watch (b) fail. **If (b) fails for `frappe.client.get` because the three fields are readable at permission level 0, the build is not done: the engineer comes back with the next cheaper rung (a read filter on the request, or a ToDo to HR), before any push.** [Whether the manager can read them through REST: UNVERIFIED, Frappe core is not in this repo.]
- **AC-119** *Audit.* From the request alone: who asked (`alvoraa_disputed_by`), when (`alvoraa_disputed_on`), what (`alvoraa_dispute_reason`). The call writes `security.log` "ask_hr request={name} employee={id}" with no text.
- **AC-120** *Not a decision, not a score.* No count of queries per manager, per employee or per company is shown anywhere, and the manager is never told a query exists.

### US-10 · What HR sees

- **AC-91** The HR request card's dates line reads "Ravi Kumar · 12 Nov to 16 Nov 2026 · 5 days" for a range. A one-day request is unchanged.
- **AC-92** For a send of N > 1, HR's card shows the stamp "Raised by {name} ({id}), their reporting manager, on behalf of the employee." followed by "One of {N} sent together." (wording is the engineer's). No new field.
- **AC-93** HR's card shows the employee's query when one exists, with its date, for a Waiting and for an Approved request. This is AC-115; it is listed here so the HR story is complete. **[UNVERIFIED: whether the card reads the dispute fields for a request with no time]**
- **AC-94** HR decides each request with the buttons that exist. No control that approves or declines several requests together is added (DOM search of the new screens and the HR card).

### US-11 · The must-nots and the controls

- **AC-95** *Given* a filed range request, *when* the filing manager calls `frappe.client.set_value` on `to_date`, `from_date`, `reason` or `explanation`, *then* refused; `frappe.client.delete` refused (086 SEC-7 holds for a range).
- **AC-96** *Given* a login with no direct reports, a Guest, or a skip-level manager, *then* the button is absent and a direct POST gets a refusal sentence and files nothing.
- **AC-97** *Given* the manager switch set to "0", *then* the button is absent and a direct call is refused with today's sentence. *Given* a manager whose own Employee is Left, *then* nothing is filed.
- **AC-98** There is no select-all, no batch id field, no count per manager on any screen or report this slice adds. The schema diff against dev shows no new Custom Field, DocType, Property Setter or index, and no patch.
- **AC-99** *Given* requests whose reason holds a marker string, *then* the marker appears in none of `logs/*.log`, `tabError Log`, `tabEmail Queue`, `tabNotification Log` or the send's response, including after a forced fault on one row (PRIV-2).
- **AC-100** *The payload the real Send button posts* (DOM test) holds per row exactly the five keys and the row's own `explanation`. With the copy checkbox on and then one box edited, that row carries the edit.
- **AC-101** After typing in both screens, `localStorage` and `sessionStorage` are empty; after logout, Back shows no row content.
- **AC-102** *Audit.* From a fresh session reading only the request (no log), answer: who filed (`owner`, `creation`); as whose manager (the stamp); which days (`from_date`, `to_date`); alone or in a batch (the line, HR only); what was said (`explanation`); who decided and what they said (`alvoraa_reviewed_by`, `_on`, `_note`); whether the employee was asked to confirm (`alvoraa_needs_confirm = 0`); whether the employee objected (`alvoraa_disputed_*`, or Declined with their words).
- **AC-103** `portal.js` grows by no more than about 25 KB raw and 8 KB gzipped (DevOps estimate, OPS-8; baseline 1,429,821 raw, 383,077 gzipped measured on 4 Dec). Measured at build and written in the review.
- **AC-104** *Release checks (OPS-21, 22):* code only, no migration; the previous tag exists to roll back to; release is not inside a payroll window; after the first live day the Error Log has no "Bulk attendance fix" entry; HR's waiting count matches what managers sent.
- **AC-105** *Given* an approved 5-day request, *when* HR cancels it, *then* the test records what happens to each Attendance row (stock `on_cancel` cancels Attendance rows linked to the request; `create_or_update_attendance` links the request to every row it changed, stock `:166`). **Expected, not proven: the day is left with no record, not restored to Absent.** The result goes to Surbhi (E11).

### US-12 · Phone, Hindi, accessibility

- **AC-106** At 360 px: tap targets at least 44 px, field text at least 16 px, text at least 12 px, ticks are real checkboxes with the row as label, banner `role="status"`, errors and refusals `role="alert"`, every state has words (colour never alone), dark theme works. Style test now; a browser measure is **not done** (P3 until measured).
- **AC-107** Every new string has a Hindi entry in the table the Held view already uses (`drT`, `portal.js:15846`; `translations/hi.csv` has 1 line, read). The Hindi strings are **machine drafts** (prototype-v4 `T` table, 63 keys) and need a native reader before any user sees Hindi. All 585 users are language "en" today (memory note, not re-checked), so none sees Hindi yet (ALV-462). The employee strings of US-9 and US-13 are in prototype v7 and need their Hindi added to the same table (the link's final wording is polished at build, so its Hindi is written after).
- **AC-108** Nothing new appears on a frontline worker's own phone except the request card and day-sheet block of US-9.

## 10 · Edge cases that can happen here

| # | Case | What the spec says |
|---|---|---|
| E1 | Employee leaves or is not Active mid-range | The list reads Active direct reports only. A forced row is refused by stock `validate_active_employee`; the row says "Could not send this one" |
| E2 | Joiner: range starts before the date of joining | **Not checked.** Approval creates an Attendance row for a no-record day; whether Attendance refuses a day before joining is unread. Engineer proves (test) and the row sentence is made plain |
| E3 | Manager changes (`reports_to`) after filing | The request keeps the stamp. HR decides as before. Approval-time behaviour not checked |
| E4 | Range crosses a month end or a pay run | Paid-day check covers every day (AC-17). Monthly limit counts in the month of `from_date` only (AC-22) |
| E5 | Mid-month holiday list change, shift holiday list vs employee list | AC-19 runs it both ways. Memory notes: a shift's list beats the employee's; `Employee.holiday_list` is stale |
| E6 | "Work From Home" over a day already Present | Stock rewrites it to Work From Home (`get_attendance_status`). 01c SEC-5 says "Present days are unchanged"; that is true only for On Duty, Training and similar. **Whether Work From Home pays the same is a payroll question, not checked.** Q7 |
| E7 | Half-day leave inside a range | Stock treats an approved leave day as skipped. Not tested here beyond AC-19 |
| E8 | Weekly off the employee actually worked (punches present) | Skipped (not written). Out of scope; HR's tool |
| E9 | Two managers for one person | The second request is refused by the overlap check (AC-20) |
| E10 | Concurrent HR approvals | Stock behaviour, unchanged |
| E11 | HR cancels an approved range request | Stock cancels the linked Attendance rows, probably leaving no record (AC-105). A second request is then needed |
| E12 | Back-dated entry across a final slip | Refused (AC-17) |
| E13 | Manager with no Employee record or a Left Employee | No button, refused call (AC-97) |
| E14 | Time zone around midnight | "Today" is the server's `nowdate()`; the page's `max` could differ by a day near midnight. The server's refusal sentence is shown (AC-9). No DST in India |
| E15 | Employee sends a query while HR is mid-decision | A query changes no state, so there is no race. If HR approves a moment later, the card shows Approved and the query stays on the request |
| E18 | Employee sends the query, then the request is Declined or cancelled | The stored words stay on the request for HR (audit); the employee's card shows the new state; no second query (AC-113) |
| E16 | A team of more than about 285 people | `team_days` caps at 2,000 rows; the new read does not use it, so no silent cut (AC-31) |
| E17 | Re-hired employee, duplicate records, bulk imports | Not reachable from these doors; not specified |

## 11 · Non-functional requirements for this slice (numbers from nfr-budget and 07)

| Item | Number | Source |
|---|---|---|
| Rows per M2 send | at most 50; a single Attendance Request per person, so 50 rows, never 350 | OPS-14, 16 |
| Span | at most 7 calendar days, on the server | SEC-2, OPS-1 |
| Sends per hour, M2 | 10 per user; at most 500 requests an hour. M1 keeps today's limit (none beyond Frappe's) | OPS-15 (Surbhi) |
| Queries and time of a 50-person send | under 300 queries, under 2 s. **Estimate, not measured** | OPS-17, AC-65 |
| Whitelisted call budget | p95 under 500 ms for the new read | nfr-budget.md |
| Timeouts | gunicorn 120 s and nginx 120 s kept; live nginx not checked | OPS-18 |
| Queue | none. A send is one blocking request, row by row | OPS-17 |
| Page weight | about 25 KB raw added, 8 KB gzipped | OPS-8 |
| List page size | 50 people | 01b |
| Retention | unchanged: attendance records at least 5 years from the last entry (counsel 21 Nov, relayed) | 01c section 3 |
| Sensitive data | The free-text reason may hold health or family detail. Reached only by the employee, the filing manager and HR in scope. Never in a log, notice or response | PRIV-2 |

## 12 · Migration, notifications, localisation, audit

**Migration / backfill.** **Nothing.** No field, patch, fixture, index or setting. Rollback: redeploy the previous tag with migrations off; requests already filed stay Waiting and HR decides or cancels them (OPS-22).

**Notifications.** **The only message this slice sends is one bell to HR in scope when an employee uses "Any query? Reach your HR."** (AC-116: "{Employee} sent HR a query about a request filed by {Manager}.", no query text, no email). **Filing a request sends nothing** (G14, read). Stock `on_update` publishes a live refresh only. **Not checked:** site Notification records on Attendance Request (AC-67 gates this). Toasts and banners are the strings in AC-5, 8, 9, 10, 11, 45, 47, 48, 50. **The employee and the manager are not messaged**; the employee sees the request when they open the app. That is Surbhi's C1 choice and the consequence is in section 15.
What must never leak: the reason, any leave type, other people in the batch, the batch size to the employee, and **the employee's query text to anyone but HR** (AC-118).

**Localisation.** All new strings are marked translatable. Hindi: the 63 keys in `prototype-v4.html` `T` (lines 136-193) are **machine drafts**. Dates "Thu 12 Nov 2026"; no currency; no number format change. Hindi runs about 30% longer: bar and chips wrap and never clip.

**Accessibility.** AC-106. WCAG 2.2 AA; labels visible; Escape closes the confirm.

**Audit and traceability.** AC-102: the request alone answers who, when, which days, batch, words, decision, and whether the employee was asked or objected. `security.log` holds refusals only and keeps about 2 MB (recent only; ALV-391 means it may not be written on every site: not checked), so it is not the record.

## 13 · Prototype parity

The build must match `prototype-v7.html` (agreed 4 Dec; v7 = v4 plus the employee screen, v6 and v7 wording and the text link). **One agreed exception (Surbhi, 4 Dec): the link's words** ("Any query? Reach your HR.") may be polished at build (for example "Any questions? Contact HR."); it stays a short friendly question plus a pointer to HR, and stays a text link; the final words go in `03-implementation-notes.md`. **Differences this spec adds that need her yes:** (1) the held-day refusal sentence (AC-18); (2) the proposed monthly-limit refusal sentence addressed to a manager (AC-22); (3) the "every day is off" sentence (AC-19); (4) the confirmation line after sending (AC-112: v7 says "reply here"); (5) the salary-slip line, drawn always but shown only when AC-84 says it is true; (6) the HR card's query line and the bell (AC-115, 116), **not drawn in any prototype**.

| Prototype screen | Stories | ACs |
|---|---|---|
| m1 Month page form, banner, waiting days | US-1 | AC-1..12 |
| m2 Whole team (button, held line, scope line, form) | US-1, US-7 | AC-1..12, 33, 69..73 |
| m3 Several-people view, list rows, bar | US-3, US-4, US-5 | AC-25..50 |
| m3 Confirm sheet | US-5 | AC-44 |
| m3 Banners: all, mixed, none, offline, lost | US-5 | AC-45..48 |
| States: empty, over 7 days, over 50, team of 400, sending, Hindi | US-1, 3, 4, 12 | AC-9, 29, 31, 39, 49, 107 |
| Phone 360 and desktop 1280, light and dark | US-12 | AC-106 |
| Review controls (device, language, theme, "Start again") | scaffolding, not product | none (not built) |
| Employee request card and day sheet, waiting and approved (v7 screen 5) | US-9 | AC-79..90 |
| Employee: text link, one-box form, sent state (v7 screen 5) | US-13 | AC-109..113 |
| HR card query line and bell (not drawn) | US-13, US-10 | AC-115, 116 |
| HR request card (01b 5.3) | US-10 | AC-91..94 |

## 14 · Traceability

"Test" below means the AC names the check that will be written. **No test exists yet for any row; the build has not started.** A row with no AC is marked gap.

### 14.1 Brief (`01-product-brief.md`)

| Brief line | Story | ACs | Status |
|---|---|---|---|
| Bottom line 1: a "to" date on the two forms, one person, one request, one HR decision | US-1, US-2 | AC-1, 14, 24 | covered |
| Bottom line 2: not many people yet | Overridden by Surbhi's decision (build M2) | n/a | **user decision recorded** (brief, "build it, include many people at once") |
| Bottom line 3: do not copy Keka; HR decides each | US-6, US-10 | AC-58, 94 | covered |
| Thin slice: default blank = same day | US-1 | AC-1 | covered |
| Thin slice: cap on span, 7 days | US-2 | AC-14 | covered |
| Thin slice: window applied to whole range | US-2 | AC-15 | covered (pinned: window on `from_date`) |
| Thin slice: each day still one the manager may file for (direct report, not paid, inside window) | US-2 | AC-15, 17, 23 | covered |
| Needed: sentence required (ALV-418) | US-2 | AC-24 | covered |
| Needed: test that a range cannot reach past the window or into a paid month | US-2 | AC-15, 17 | covered |
| Needed: reasons for a range only up-moving (Q3) | US-1, US-2 | AC-3, 16 | covered |
| Needed: Hindi wording for "To" and the confirm line | US-12 | AC-107 | covered (machine draft; native reader before release) |
| HR line "Filed by X for 12-16 Nov" | US-10 | AC-91, 92 | covered |
| Employee E1 "Sakshi asked HR to fix 12-16 Nov" | US-9 | AC-79, 81 | covered |
| Q4: 5-day request counts once or five times | US-2 | AC-22 | covered (answer: once; proven in `held_day.py:200-249`) |
| Q5: window and paid guard cover the whole range | US-2 | AC-15, 17 | covered |
| Q6: does HR have bulk approve | US-10 | AC-94 | covered (none added); **existence today not checked** |
| D1: DTC read-only count | none | none | **not adopted: Surbhi did not ask for it (brief)** |
| D2: cap 7 days | US-2 | AC-14 | covered (Surbhi, 4 Dec) |
| D3: shared sentence (ALV-418) | US-4 | AC-37, 38, 100 | covered (Surbhi decided per-person plus copy checkbox); counsel part is C2, open, non-blocking |
| Out of scope: held fixes, store-wide outage, monthly limit change, filing window change | US-7 | AC-69..73; AC-22 rewords only | covered |
| Not doing: skip-HR, one status for many, per-manager count, new setting, new DocType | US-11 | AC-98 | covered |
| Success measures (adoption, sentences per run, declines, refusals) | none | none | **gap, listed:** no AC. Measured after release by a read-only count on existing fields. Surbhi to say if she wants a saved report (recommend no) |
| Kill criteria 1 (server does not check every day) | US-2 | AC-15, 17, 19 | covered |
| Kill criteria 2 (counts per day against the limit) | US-2 | AC-22 | covered (does not) |
| Kill criteria 3, 4, 5 (demand, HR capacity, adoption) | none | none | **post-release decisions, not buildable; listed** |
| Risk: HR queue load (OPS-3 payroll timing) | none | none | **not adopted, no gate unless Surbhi decides (brief). Open Q-pay** |

### 14.2 Design (`01b`, v1 to v4, prototype)

| Item | Story | ACs | Status |
|---|---|---|---|
| 5.1 M1 flow, parts, errors | US-1 | AC-1..12 | covered |
| 5.2 M2: entry, view, list, rows, cap, confirm, result, refusal sentences | US-3, 4, 5, 6 | AC-25..63 | covered |
| 5.3 HR card | US-10 | AC-91..94 | covered |
| 5.4 Employee sees it; v5 (days, what they become, who, reason, two states) | US-9 | AC-79..90 | covered |
| v5/v6/v7: "Any query? Reach your HR." as a text link, one-box form, "Only HR will read this" | US-13 | AC-109..113 | covered (words polished at build; link not button) |
| Surbhi 4 Dec: "Private to HR" (never on the notice, never shown to the manager) | US-13 | AC-118 | covered |
| v5: approved line "Your salary slip for November counts them as worked" | US-9 | AC-84, 85 | covered (shown only when true) |
| 5.5 States | US-1, 3, 4, 5 | AC-9, 29, 31, 39, 47..49 | covered |
| 5.6 Phone | US-12 | AC-106 | covered; **not measured in a browser** |
| 6 Privacy and accessibility | US-11, 12 | AC-28, 99, 100, 101, 106 | covered |
| v2: scope sentence, held count, Open Held view | US-7 | AC-69..73 | covered |
| v3 / D-1: per-person reason, copy checkbox | US-4 | AC-37, 38, 100 | covered |
| v3 / D-3: six reasons | US-1, 2 | AC-3, 16, 57 | covered |
| v4 / D-2: no employee Confirm | US-8 | AC-74..78 | covered |
| v4 / D-4: no tick-all | US-4 | AC-34, 98 | covered |
| 01b 8 AC-1..AC-20 | as above | AC-1 to AC-5, 9, 14, 16, 25, 37, 43..50, 69, 78, 91..94, 100, 106, 107, 98 | covered (their AC-3 is mine AC-13/14; AC-13 rate limit is AC-52) |
| Usability test, five branch heads | none | none | **not a build item; listed, a post-build test** |

### 14.3 Security (`01c`)

| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 scope on the server, every row | US-2, 3, 6 | AC-23, 25, 55 | covered |
| SEC-2 range checked on the server | US-2 | AC-13, 14, 15 | covered |
| SEC-3 fixed shape of a range and of a row | US-2, 6 | AC-16, 24, 53, 54, 57 | covered |
| SEC-4 no paid day | US-2 | AC-17 | covered (ranges and M2; Q2 single-day still open) |
| SEC-5 approval never lowers or turns a day off into Present | US-2, 6 | AC-18, 19, 59 | covered; E6 (Work From Home) open |
| SEC-6 POST, login, CSRF, limit, no cache | US-6 | AC-51, 52, 66, 68 | covered |
| SEC-7 replay and overlap | US-2, 3, 6 | AC-20, 21, 27, 56, 60, 61 | covered |
| SEC-8 D-2 as one narrow condition | US-8 | AC-74..77 | covered. **Release gate changed by Surbhi's C1 answer, section 15** |
| SEC-9 rebuild a year later | US-10, 11, 13 | AC-95, 102, 119 | covered |

### 14.4 Privacy (`01c`)

| ID | Story | ACs | Status |
|---|---|---|---|
| PRIV-1 collect only days, code and one sentence per person | US-4, 11 | AC-37, 98, 100, 101 | covered |
| PRIV-2 the reason goes nowhere new | US-6, 11, 13 | AC-63, 64, 99, 118, 119 | covered (also covers the employee's query text) |
| PRIV-3 who sees the batch, who sees absence | US-3, 9, 10, 13 | AC-28, 80, 92, 118, 120 | covered |
| PRIV-4 employee sees what was filed in their name, on every day | US-9 | AC-79, 81, 82 | covered (the server half is real work: today it is not true) |
| PRIV-5 notice on the monthly register for a manager's status change | none | none | **not adopted: Surbhi's C1 answer (4 Dec) chose "show the employee the change and a link to HR" instead (v7). Counsel not asked.** Dormant today (notices off, not re-checked) |

### 14.5 DevOps (`07` §1-§3)

| ID | Story | ACs | Status |
|---|---|---|---|
| OPS-1 span multiplies rows | US-2 | AC-14 | covered |
| OPS-2 wide request hard to undo | US-2, 11 | AC-14, 105 | **partly adopted:** cap yes; one request per day no (Surbhi chose ranges). Behaviour pinned in AC-105 |
| OPS-3 payroll timing | none | none | **gap, not adopted; Surbhi has not decided a gate (Q-pay)** |
| OPS-4 notification fan-out | US-6 | AC-67 | covered (gate before build) |
| OPS-5 limit counts sends | US-6 | AC-52 | covered |
| OPS-6 no index on employee or from_date | US-11 | AC-98 | covered (no index added) |
| OPS-7 one reason, not 40 | US-4 | AC-37 | covered |
| OPS-8 page weight | US-11 | AC-103 | covered |
| OPS-9 new endpoint to read? | US-3 | AC-25, 30 | covered; **overridden: one small new read is needed** (G4) |
| OPS-10 no caching | US-3, 6 | AC-32, 66 | covered |
| OPS-11 never public | US-6 | AC-51, 55 | covered |
| OPS-12 time of a 50-row send | US-6 | AC-65 | covered (to be measured) |
| OPS-13 row-based limit | US-6 | AC-52 | covered (10 sends, OPS-15 by Surbhi) |
| OPS-14 cap means person-days | US-2, 6 | AC-14, 53 | covered |
| OPS-15 10 sends an hour | US-6 | AC-52 | covered |
| OPS-16 caps on the server | US-2, 6 | AC-14, 53 | covered |
| OPS-17 query budget | US-6 | AC-65 | covered |
| OPS-18 timeouts, lock stop | US-6 | AC-60 | covered |
| OPS-19 one summary, never per row | US-6 | AC-67 | covered (gate) |
| OPS-20 Error Log shape | US-6 | AC-64 | covered |
| OPS-21 monitoring | US-11 | AC-104 | covered |
| OPS-22 rollback, no migration | US-11 | AC-98, 104 | covered |
| OPS-23 no index | US-11 | AC-98 | covered |

**Untraced: none, except PRIV-5 (not adopted, Surbhi's C1 decision) and OPS-3 (gap, no decision).**

## 15 · Compliance-impact sub-analysis (I am not a lawyer. Nothing here is a legal ruling.)

**1 · Data touched**

| Object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Employee id, name, company | internal | whose day | employment records | no |
| From and to date, reason code | internal | which days, what went wrong | same | no |
| Free-text reason (`explanation`) | **sensitive** (may hold health or family detail) | why HR should approve (ALV-418) | same | no, now one per person instead of one per day |
| Manager stamp, "One of N" | internal | who vouched | same | no |
| Concern (`alvoraa_dispute_reason`, review note) | sensitive | the employee's objection | same | no, existing fields |
| Absent days shown in the list | internal | who has something to fix | not stored | no |

No new field and nothing new collected.

**2 · Obligations engaged**

| Obligation | Source | What this slice does | Feature |
|---|---|---|---|
| A reason on every request somebody files for another person (ALV-418) | Counsel 21 Nov, relayed | Every request carries its own `explanation`; the server refuses blank | AC-24, 38 |
| Confirm on changes the employee did not start (ALV-419) | Counsel 21 Nov, relayed | **Not applied to a manager's status fix, by Surbhi's decision** | AC-74..78; US-9 instead |
| Attendance and wage records kept at least 5 years | Counsel 21 Nov, relayed | Nothing changes; no purge exists | none |
| Pay accuracy (Code on Wages 2019) | baseline, verified 4 Dec | HR decides each; paid days refused | AC-17 |
| DPDP: accuracy, reasonable safeguards | baseline, **verified 24 Aug, now stale** | scope, caps, lock, logs | SEC items |

`compliance-feature-map.md` was **not re-read this run**; no feature in it is respecified here. [Not checked.]

**3 · Visibility delta.** After this slice the employee can see a manager's filed status fix on their request list and on each day it covers (new: today only a punch fix on its start day shows). HR sees the day count and "One of N". **Must not see:** the employee never sees the batch size; no other employee sees anything; a manager never sees a skip-level or HR-wide person; no one sees a reason for absence in the list.

**4 · Decision automation.** None. The manager asks, HR decides each request. The accountable human is the HR approver. The employee is told by the screen and may object (US-9). No score, no AI.

**5 · Retention and deletion.** Nothing changes. Requests are kept as attendance records. A filed request is never deleted by its filer. An erasure request does not remove a decided attendance request.

**6 · ⚠ Open compliance questions**

| Question | Who decides | What it blocks |
|---|---|---|
| **⚠ C1 (decided by Surbhi, 4 Dec; recorded, not reopened).** D-2: a manager's approved status fix is confirmed by nobody and printed on no monthly notice. Instead the employee is shown it and given a text link to ask HR a question, whose words only HR reads (Surbhi, "Private to HR"). **Counsel was not asked.** What this leaves, stated exactly: (a) staff with **no login** see nothing, so for them the only check is HR; (b) there is no message to the employee, so they find out only by opening the app (HR gets a bell when they write); (c) the register notice still skips a request with no time (`register_notice.py:243-244`). Where it bites: D-2 changes behaviour only at a company with Confirm on (at DTC and Grace it is off, memory note, not re-checked), so the build is safe to ship there; the exposure is the day a company switches Confirm or notices on. | Surbhi (done). Counsel: not asked | Nothing. Her call. I flag only that the gap is real for no-login staff |
| **⚠ C2** Does counsel need to see the copy checkbox (a copied reason may be true for some people and not others)? | Surbhi | Nothing (non-blocking) |
| Is a manager's approved status change a "direct edit" under the 26 Nov notice scope? | Surbhi, counsel | Nothing in 096 (she chose another road); relevant to 088d |

I am not a lawyer. I state no legal requirement as settled.

**7 · AI features.** None. No ranking, no suggestion, no inference, no monitoring. The prohibitions list is not touched.

## 16 · Open questions, risks, assumptions

| # | Question | Owner | Blocks |
|---|---|---|---|
| Q1 | **Monthly limit (W1).** A manager's request counts against the employee's monthly allowance (once per request) and is refused with a sentence addressed to the employee (`held_day.py:200-249`). An M2 send uses one allowance of each person ticked. **Recommendation: build the reworded sentence (AC-22), and decide whether a request a manager files should count at all.** 087 already lets a replacement "neither count nor be refused" (`held_day.py` `alvoraa_replaces` branch), so the precedent exists; the change is one condition, but it changes Grace's rule, which the brief put out of scope. **Default meanwhile: leave the counting, reword the sentence.** | Surbhi | Nothing |
| Q2 | Should the paid-day refusal also cover **single-day** manager requests? Default: ranges and M2 only (01c Q2; her "go ahead" approved SEC-4 as written there) | Surbhi | Nothing |
| Q3 | Declined drafts and stock overlap (AC-21): which way does it go today? | Engineer, then Surbhi | Nothing |
| Q4 | OK on the three new sentences (held day in a range, every day off, manager-addressed monthly limit)? | Surbhi | Those three strings only |
| Q5 | **After approval, a query on a status request has no "undo" for HR** (`undo_change` is punch-fix only, `punch_fix.py:1304`). Recommend: HR reads the query on the card (AC-115) and, if the days are wrong, cancels from the Desk (AC-105 shows what that does). No new undo. | Surbhi | Nothing |
| **⚠ D-A** | **Does HR answer inside the app?** v7 says "HR will read it and reply here"; the code has no reply route and 01b says replying is not in this slice. **Recommendation: no reply in the app for now. Drop "and reply here" from the sentence; HR answers by phone or in person, and the employee sees the outcome on the card.** If yes, it needs a reply field and a screen for the employee, and the spec grows by about 2 stories. | Surbhi | AC-112, AC-117 (not the build start) |
| Q12 | Who are "HR in scope" for the bell (AC-116)? I did not find a ready recipient list. Engineer names the existing helper; if there is none, the smallest is every Active HR Manager and HR User for whom `access.employee_in_scope(employee)` is true. | Engineer | AC-116 only |
| Q13 | **Can the filing manager read the three dispute fields through REST or the Desk form?** If yes, "private to HR" fails at AC-118(b) and the next rung is needed (a read filter, or a ToDo to HR). Frappe core is not in this repo, so I could not read it. | Engineer (test) | The push, not the start |
| Q6 | Does HR's review screen have a bulk approve? Not checked | Engineer | Nothing (none is added) |
| Q7 | Work From Home over a Present day: allowed as stock does, or refuse the reason when any day in the range is Present? Is Work From Home paid equal to Present? | Surbhi, payroll | AC-19 oracle for that reason |
| Q8 | "One of N": N counts rows sent, not rows filed. Acceptable? | Surbhi | Nothing |
| Q9 | May the engineer read the dev site's Notification list and Email Queue, and time a 50-person send on a dev copy, read-only? (OPS-19, OPS-17) | Surbhi | AC-65, AC-67 (gates before build) |
| Q10 | OPS-3: any warning or gate for waiting manager requests on payroll day? | Surbhi | Nothing |
| Q11 | Whether the day sheet's spanning read, the HR card's dispute line and a skip-level manager's read of `explanation` behave as assumed | Engineer | AC-81, 93 |

**Risks.** HR queue load and rubber-stamping (01c W2, OPS-3); manager and employee agreeing a false week (01c R1, needs Surbhi's name on it); a no-login worker never sees a change (C1); a wide approved request is hard to undo (AC-105); portal.js is large already (OPS-8).

**Assumptions.**
- [ASSUMPTION] Code is as read at origin/dev 4fa61064 (local ref, fetch failed). Nothing was run.
- [ASSUMPTION] The first 50 ticked, in the order shown, are the 50 that go (AC-39).
- [ASSUMPTION] The link's final words are polished at build by the engineer and shown to Surbhi in the implementation notes (her 4 Dec word).
- [ASSUMPTION] One query per request is enough; a typo cannot be corrected by the employee (AC-113).
- [ASSUMPTION] Hindi strings are machine drafts.
- [ASSUMPTION] Live Confirm and notice switches are as the memory notes say (DTC and Grace off); not checked on any site.
- [ASSUMPTION] HR cancel leaves the day with no record (AC-105).

## 17 · Subtract pass and Definition of Ready

**Subtract pass.** Removed from my own draft: a separate "paid day" story (folded into US-2); an HR "undo" for a disputed status request (Q5); a batch-id field (the sentence does it); a rewrite of `enforce_monthly_limit` (only its sentence, pending Q1); a new endpoint for the Held view's dates (the existing `day` argument is enough); a reply screen (D-A); a second query on one request; a rate limit on the query call (one per request already bounds it); a new field at a higher permission level; a Comment or ToDo as the store (rejected on privacy, kept as the fallback if AC-118 fails). From the brief: nothing more could go and still meet "many people at once, 7 days, HR decides each, employee can see it".

**Definition of Ready: PASS WITH TWO NAMED GAPS.** The slice may start. The HR side of US-13 is not drawn.

| Box | Result |
|---|---|
| Brief: one user, one outcome, JTBD, competitors, Kano, persona ideas, WOW, out of scope, approved | Pass (Surbhi, 4 Dec). Demand is one source (her own request) and D1 was not run; recorded |
| Design: clickable prototype reviewed | Pass: **v7 agreed 4 Dec** (v4 for M1, M2, Held pointer; v5 to v7 for the employee screen). **Gap: HR's card query line and the bell are not drawn** (AC-115, 116) |
| Design: feedback logged in `ux-learnings.md` | **Not checked by me** (the designer's file) |
| Design: every state designed | Pass for M1, M2 and the employee's two states. Not drawn: the employee's Declined state with no link (AC-87), the HR card query line |
| 01c written with SEC and PRIV | Pass (9 SEC, 5 PRIV) |
| 07 §1-§3 with OPS | Pass (OPS-1..23) |
| Gap analysis against what is actually shipped | Pass (section 3, read in source) |
| Epic, stories named, INVEST, sized, linked | Pass (13 stories, 46 points, no 8) |
| Every story has Given/When/Then with an oracle | Pass (120 ACs) |
| Traceability complete | Pass; two named gaps: OPS-3 (no decision), the success-measure instrument (no AC); PRIV-5 not adopted by decision |
| Permission matrix with negative cases | Pass (section 8) |
| Edge cases | Pass (17), with E2, E6, E11 needing engineer proof |
| NFR numbers | Pass; the 50-person timing is an estimate until Q9 |
| Migration stated | Pass: nothing |
| Compliance sub-analysis | Pass (section 15) |
| Every ⚠ names an owner and what it blocks | Pass |
| Nothing prohibited | Pass |
| Open questions do not block day one | Pass. Gates before the **review**, not the start: Q9 (OPS-17, OPS-19 measurements) |

**Verdict.** Ready to build all server stories (US-2, US-3, US-6, US-8, the server halves of US-9 and US-13) and the screens of US-1, US-4, US-5, US-7, US-9 and the employee side of US-13. **Two named gaps, neither blocks day one:** the HR card query line and bell are not drawn (ask the designer before US-10/US-13's HR half is built); D-A (reply in the app) changes one sentence. **Before any push:** AC-118 (private to HR) must pass, and Q9 measurements. If more than two boxes had failed the slice would go back; one failed (HR side not drawn), plus one I could not check.

## Surbhi's decisions on this spec (to be filled in)

**4 Dec 2026, her answers at the start of /slice-build:**
- **OPS-3 (Q10): adopted as "no gate, show a count".** HR sees how many manager-filed requests are still waiting for the current pay period. Nothing stops payroll. **AC-121 (new):** Given manager-filed Attendance Requests waiting with HR whose days fall in the current pay period, when an HR user in scope opens their review queue, then they see the count of those requests for that period, counting only employees in their scope, and nothing blocks salary slip creation or submission. Where the count sits is not drawn in any prototype. The engineer proposes the smallest place on the existing HR review screen, and the designer confirms it before it is built.
- **Q1: keep counting, fix the wording.** A manager's request still uses one of the employee's monthly allowance. Only the refusal sentence is reworded to speak to the manager (AC-22).
- **Q2: ranges and bulk only.** The paid-month refusal covers multi-day requests and the several-people send. Single-day manager requests stay as today.
- **D-A: no reply in the app.** Drop "and reply here" from the sentence after a query is sent. HR answers outside the app, and the employee sees the outcome on the card. AC-112 and AC-117 follow this.
- Still open, and not blocking the start: Q4 (three new sentences), Q7 (Work From Home over a Present day), Q8, Q9 (read-only dev checks; gates the review), and the engineer questions Q3, Q5, Q6, Q11 to Q13.

_Earlier note:_ Recommendations only until she answers Q1 to Q13 and D-A. Decided: D-2 skip Confirm, D-4 no tick-all, C1 (show the employee, link to HR), "Private to HR", link not button (v7), link wording may be polished at build._
