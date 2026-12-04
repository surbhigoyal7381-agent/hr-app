---
slice: 096-manager-bulk-attendance-fixes
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-04
read: origin/dev 4fa61064 via `git show` (fetched 4 Dec 2026). The shared checkout was not used for code.
risk tier: 1
status: draft for Surbhi
---

# 096 · Security and privacy requirements: a manager asks HR to fix several days, or several people

## 0 · The short version

**Three things matter most. Two are gaps in the code today.**

1. **The server lets a range run into the future, and has no cap on its length.** `raise_for_report` checks "not in the future" on the first day only, and takes any span (`attendance_correction.py:2515-2520`, proven). Before 096 nobody sent a range from a manager's screen, so this did not matter. Now it does. **SEC-2.**
2. **Nothing stops a manager's request from changing a day that is already paid.** I found no paid-month guard for a status request on any path I read (§9). One request can now reach 7 days back across a pay run. **SEC-4.**
3. **⚠ D-2 (no employee Confirm on a manager's status fix) leaves the change on no notice at all.** Counsel's 21 Nov exemption for a manager's added time came with a condition: show it on the monthly register or payslip. The monthly notice skips every request that has no time (`register_notice.py:243-244`, proven). So under D-2 a manager-filed, HR-approved Absent-to-Present change is confirmed by nobody and printed nowhere. **⚠ C1. Counsel and Surbhi decide.**

Counts: **9 SEC, 5 PRIV**. No P0 found. Nothing here needs a new DocType, field, setting, job or log pipeline.

**Governance.** I will also write this slice's `06-security-review.md`. The technofunctional reviewer should check SEC-1, SEC-4 and SEC-8 on their own (lesson 6).

## 1 · What I read, and on which checkout

- **Code, at origin/dev 4fa61064 (`git show`):** `held_team.py` (whole), `attendance_correction.py` (`_employee_for`, `_may_review`, `_scope_conditions`, `_refuse_outside_scope`, `_subject`, `raise_correction`, `_held_request_fields`, `manager_on_behalf_on`, the two window functions, `refuse_own_day_outside_window`, `team_days` scope part, `raise_for_report` whole), `punch_fix.py` (`validate` up to its early return, `_own_the_confirm_fields`, `_unconfirmed_filters`, `unconfirmed_changes`, `refuse_slip_while_unconfirmed`), `held_day.py` (`_filed_by_hr`, `enforce_monthly_limit`, `is_in_final_slip`), `overrides/attendance_request.py` (whole), `hooks.py` (Attendance Request events), `field_app_limits._limited`, `hrms/alvoraa_hr_core/access.py` (`security_logger`, `log_refusal`, `refuse`), `register_notice.py` (`_request_changes`, `_punch_changes`), `day_change.py` (docstring and the start of `at_a_door`), `attendance_analytics._reports_to`.
- **Slice files:** the brief with Surbhi's 4 Dec decision, `01b-ux-design.md` (body, v2, v3; **no v4 section yet**, so I used the decisions in my brief), `07-devops-inputs.md` §1-§2, 086 `01c` and `06`. I did not open `prototype-v3.html`; the v3 section of 01b describes it.
- **Memory notes:** counsel 21 Nov, counsel 24 Nov, counsel 27 Nov, legal retention (18 Sep), 088 notice scope decisions.
- **Not touched:** any bench, site, server or production. Nothing was run except `git show` and `grep`.

**Decisions I worked from (Surbhi, 4 Dec 2026, from my brief):** M1 (Last day on the two existing forms, one person, at most 7 days) and M2 (several people on Whole team, Absent days only; held days stay in the 086 Held view). One request per person. HR decides each. Each person has their own reason; an optional checkbox copies one reason to everyone ticked. Six up-moving reasons only for several days. **No "tick everyone" box.** D-2: a manager's status fix does not ask the employee to confirm.

## 2 · Threat model, four questions

1. **Who wants this, and the cheapest way in?** A manager who wants a friend paid for days not worked, or wants a quiet team. Cheapest: tick a few people, pick "Marked Absent by Mistake", type one sentence, copy it to all. The employee is the beneficiary, so collusion needs no hacking at all. Second: a stolen manager login flooding HR.
2. **Blast radius of one mistake?** One manager's direct reports, up to 7 days each, up to 50 people per send. Pay moves. Not cross-tenant: every path is keyed on the caller's own Employee and `reports_to`. One wrong HR "approve" over a range writes up to 7 days at once.
3. **What is newly possible?** One request over many days. Many people in one send. Under D-2, a status change filed by somebody else that the employee never confirms. Under today's notice code, also never printed.
4. **How would we find out?** HR reads each request with the manager's name. The employee sees it on their month (if they have a login). **People with no login see nothing** (§7, ⚠ C1). There is no per-manager decline count, by product rule. So for a no-login worker, detection is HR alone.

## 3 · Data inventory: what 096 touches

No new kind of data. No new field. Everything below already exists on `Attendance Request`.

| Item | Sensitivity | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Employee id, name, company | Personal, ordinary | Whose day | As the request: attendance record, at least 5 years from the last entry (counsel 21 Nov, relayed) | The employee, the filing manager, HR in scope |
| From date, to date | Personal, ordinary | Which days | Same | Same |
| Reason code (six up-moving values) | Personal, ordinary | What went wrong | Same | Same |
| Free-text reason in `explanation` | **Personal, may hold health or family detail** | Why HR should approve | Same | The employee, the filing manager, HR in scope. **Nowhere else** (PRIV-2) |
| Manager stamp in `explanation` ("Raised by {name} ({id}) ...") and "One of N sent together." | Personal (manager) | Who vouched, and whether in a batch | Same | Same. The employee sees the stamp. **Batch size is HR's only** (PRIV-3) |
| Day status in the M2 list ("Absent on 12 Nov") | Personal, ordinary | Who has something to fix | Not stored. Page memory only | The filing manager, for direct reports only |
| Review fields (`alvoraa_reviewed_by/on`, note) | Personal | Who decided | Same as request | As today |

**Retention answer:** unchanged. No purge job for `Attendance Request` exists that I know of [not checked]; that is a programme gap, not this slice's.

## 4 · Access intent, including who must NOT see what

| Person | May | Must NOT |
|---|---|---|
| Line manager (Active Employee, switch on) | List and file for **direct reports** (Active, `reports_to` = me) | File for skip-level reports, another manager's people, another company's people, leavers, themselves via M2. See a reason for absence or a leave type in the list |
| A manager who also holds HR or submit rights | Same as a manager, on these two doors (ALV-425) | Use HR's wider scope on the M2 list or send. Approve a request they filed (existing `refuse_raiser_submit`) |
| Skip-level manager | Read the month, as today | File. [Whether they can read the request's `explanation`: not checked, 086 §9] |
| The employee | See every request filed in their name, with the manager's name, on every day it covers | See how many others were sent with it, or who they were |
| Other employees in the same batch | Nothing | See each other's requests or reasons |
| HR in scope | Decide each request; see the day count and "One of N" | HR of another company deciding (existing `refuse_outside_company`) |
| Guest | Nothing | Reach either call |

## 5 · Abuse cases

| # | Actor and act | What stops it | Label |
|---|---|---|---|
| A1 | **Manager files for a non-report** by editing the employee id in the POST | `raise_for_report` refuses anyone not in `_reports_to(me, deep=False)` for every caller (`:2506-2513`). M2 must add the per-row check with a fixed sentence (SEC-1) | proven for M1 door; M2 to build |
| A2 | **Manager files for another company's person** | Only if that person's `reports_to` is this manager. Then the manager IS their manager and filing is allowed; the request's company comes from the server's Employee read (`:2565`), and HR of the other company decides | proven in code; test in SEC-1 |
| A3 | **Mass filing to inflate pay**: 50 people x 7 days, "Marked Absent by Mistake", copied reason | HR decides each (no bulk approve, Q6 not checked). Caps: 7 days (SEC-2), 50 per send (SEC-3), rate limit (SEC-6), one waiting request per person-day (stock overlap check, SEC-7). Paid days refused (SEC-4). Detection: HR only | partly proven; caps to build |
| A4 | **Collusion**: manager and employee agree a false "Absent by mistake" week | Confirm would not stop it (the employee wants it). Only HR's look at the days' punches does. Under D-2 and with the notice skipping status requests, no paper trail reaches the worker either | **residual risk R1** |
| A5 | **Replay or double send** (double tap, lost answer, two tabs) | One request per person for overlapping days, checked after a lock (SEC-7); lost-answer read-back (086 AC-30) | to build, by copying 086 |
| A6 | **Range into the future**: from yesterday to next Friday, approved by habit | Not stopped today (R3). SEC-2 | **gap, proven** |
| A7 | **Range across a paid month** | Not stopped today on any path I read. SEC-4 | **gap, inferred (search in §9)** |
| A8 | **Lowering a day by the bulk path** (half day, "Other", forgot-to-punch on several days) | Screen offers six reasons only. Server must too (SEC-3) | to build |
| A9 | **Turning a holiday or leave day into Present** inside a range | Override refuses On Leave and Holiday days (docstring, `overrides/attendance_request.py`). What stock does with one such day inside a range: **not checked** (R6). SEC-5 | not checked |
| A10 | **Departing manager** with a live session | `_employee_for` requires Active, so `_team` returns nobody and `raise_for_report` finds no direct reports (proven) | proven in code |
| A11 | **Curious colleague** learning who else was absent | The employee's view never shows the batch (PRIV-3). The list is the manager's only | to test |
| A12 | **Manager burns the employee's monthly allowance** | `enforce_monthly_limit` counts a manager's request against the employee's own limit, once per request, by the month of `from_date` (`held_day.py:200-249`, proven). An M2 send uses one of each ticked person's allowance | proven; **Worry W1** for the BA |

## 6 · Requirements

Each says what must be true and how it is tested. **"Fails first"** means: break the control, watch that exact test fail, put it back.

### SEC-1 · Scope is checked on the server, for every row and every caller

- **M1** keeps `raise_for_report` as it is: direct reports only, for every caller (ALV-425). Its refusal names the person, but only after `_subject` has passed, so only somebody the caller may already open is named (proven, `:372-420`, `:2506-2513`).
- **M2's send** copies `send_held`: `_team()` first (Active caller, switch on, `_reports_to(me, deep=False)`), then a per-row `employee in team` check before anything is filed. A refused row gets one fixed sentence with **no name**: "Not sent. This person is not one of your direct reports." Each refusal goes through `access.log_refusal` with a rule code, the caller and the employee id only.
- **M2's list** reads direct reports through `_team()`, **not** `team_days`, because `team_days` gives a caller with the submit right their HR scope (`:2247`, proven). Lesson 2: one reader for the list and the send.
- The request's `company` is always the server's read of the Employee (`:2565`); nothing from the client sets it.

**Test** (as a manager with two direct reports): one M2 send carrying a direct report, a skip-level report, another manager's report, a person in a second company who does not report to the caller, a leaver, a made-up id and the caller's own id. Only the direct report is filed. Six rows get the same sentence and no name. Read `security.log` from a fresh process: six lines. Repeat as a manager holding the submit right and no HR role, and as one holding HR User: same result, and the list holds direct reports only. A direct report whose company differs from the manager's: filed, with the report's company. A manager whose Employee is Left: nothing filed. Switch at "0": nothing filed. Fails first: drop the per-row check and watch the stranger get filed through `raise_for_report`'s name-bearing refusal instead of the fixed one.

### SEC-2 · The range is checked on the server, for both forms and M2

- `to_date` ≥ `from_date` (exists, `:2516-2517`).
- **`to_date` ≤ today. New.** Today only `from_date` is checked (`:2518-2520`, proven). Words: the server's own "You cannot raise a correction for a day that has not happened yet."
- **Span ≤ 7 calendar days** (`to_date` - `from_date` ≤ 6). **New.** Surbhi's cap, 4 Dec. Refused whatever the screen sent.
- The filing window stays checked on `from_date`. That is correct for a range: `from_date` is the oldest day, and `to_date` ≥ `from_date` is checked first (proven by reading the order, `:2516-2547`). A test pins it.
- Where the checks live: in `raise_for_report`, for manager-filed requests. [Whether to add the same span cap to the employee's own `raise_correction` is outside 096; I did not change it.]

**Test:** direct POSTs, bypassing the page: from yesterday to tomorrow (refused, nothing filed); an 8-day span (refused); a 7-day span (filed); from 9 days ago to today with a 5-working-day window (refused on the window); from 3 days ago to today with the same window (filed). Fails first: remove the new `to_date` check and watch the "to tomorrow" test file a request.

### SEC-3 · A range or an M2 row has a fixed shape

- When `to_date` > `from_date`, and on every M2 row, the server accepts only the six reasons: Missed Punch Both Ways, Marked Absent by Mistake, Work From Home, On Duty, Field Work, Training (Surbhi, D-3). **Not** Other, Forgot to Punch In, Forgot to Punch Out. Today `raise_for_report` accepts any reason on the field (`:2526-2529`).
- `half_day` is refused on a range and on M2 (a half day can lower a day).
- `missing_time` and `missing_log` are refused on M2 rows. Held days go to the Held view (Surbhi, v2).
- M2 rows accept only: `employee`, `from_date`, `to_date`, `reason`, `explanation`. Any other key is ignored. At most 50 rows; 51 refuses the whole send. One person twice in one send: the second is refused.
- The free-text reason is required on every request (exists, `:2551-2552`), at most 500 characters, and blank lines are collapsed before filing (086 F1, so 088 cannot cut it). "One of N sent together." goes after a blank line, outside the reason.
- A malformed payload gets a sentence, never a traceback (086 F2).
- The page offers **no select-all** (Surbhi, 4 Dec). Nothing is pre-ticked.

**Test:** a 3-day range with "Other", with "Forgot to Punch In", and with `half_day=1`: each refused. A one-day request with "Other" from M1: still accepted, as today. An M2 row with `missing_time`, or with an extra key such as `alvoraa_needs_confirm=0`: time refused; extra key has no effect. 51 rows: nothing filed. A reason with a blank line in the middle: stored with no blank line, and the "One of N" line after one. `rows="not json"`: a sentence. DOM test: no select-all control exists. Fails first: remove the six-reason check and watch "Other" on a range get filed.

### SEC-4 · No manager request may reach a paid day

- **New.** For a manager-filed status request covering more than one day, and for every M2 row, the server refuses when **any** day from `from_date` to `to_date` lies inside a **submitted** Salary Slip for that employee. Words with no pay figure: "{day} is already on a final salary slip. Ask HR to correct it." Nothing filed.
- Held days are not in scope here (M2 refuses them, SEC-3; 085's arrears path stays as it is).
- **Single-day manager requests are unchanged** until Surbhi answers Q2 (§11). Default if she wants one rule: apply it to every manager-filed status request.
- Rung: one check using the existing `held_day.is_in_final_slip`, in a loop over at most 7 days. No new code beyond that.

**Test:** an employee with a submitted slip for November; a manager range 28 Nov to 2 Dec: refused, nothing filed. The same range after the slip is cancelled: filed. An M2 send with one such person among three: two filed, one refused with the sentence. Fails first: remove the check and watch the November range get filed.

### SEC-5 · Approval never lowers a day and never turns a day off into Present

- What HR's approval writes for **each kind of day inside a range** must be proven, not assumed: Absent, Present, Half Day, On Leave, Holiday or weekly off, no record, Held. The override says Holiday and On Leave days are still refused (`overrides/attendance_request.py`, docstring). What stock does with **one** such day in a longer range is **not checked** (R6).
- Required outcome: Absent and no-record days become the reason's status; Present days are unchanged (ALV-476); **no Holiday, weekly-off or On Leave day becomes Present**; no day moves down. If stock does anything else, the server refuses the range before filing and says which day.
- **M2's server** refuses a person who has no Absent day in the range (Absent days only, Surbhi v2), with a sentence and no other person's detail.

**Test:** one range per employee covering one day of each kind; approve as HR; read each Attendance row before and after. A Sunday weekly off in the range stays a weekly off. An M2 row for a person Present on every day of the range: refused. Fails first: if a guard is added, remove it and watch the holiday turn Present.

### SEC-6 · POST only, logged in only, CSRF checked, rate limited, never cached

- M2's send: `@frappe.whitelist(methods=["POST"])`, no `allow_guest`, and `_limited(SELF_KEY, "user", ...)` as `send_held` (the limiter keys on the session user, and Frappe's key includes the method path, so this is a separate bucket; 086 06, proven then).
- **Limit:** 086's 30 sends an hour counts sends, not rows: 1,500 requests an hour (proven, `held_team.py:149`). The real bound is structural: one waiting request per person-day. **Default: 10 sends an hour for the new call** [my choice, 4 Dec; Surbhi may set another]. That still covers several days of catch-up for a 64-person team.
- M1 uses `raise_for_report`, which is already POST only (`:2442`).
- No `@cache`, no stored result, no `Cache-Control: public` on either call (OPS-10).

**Test** over real HTTP, not by calling Python: GET to the M2 send refused; Guest refused; a signed-in POST without `X-Frappe-CSRF-Token` refused with `CSRFTokenError` and nothing filed; the 11th send in an hour refused with "Too many sends. Please wait a while." Grep the module: no `cache` decorator. Fails first: remove the header check from the test client and confirm the refusal came from CSRF.

### SEC-7 · A replay or a double send files nothing new

- One waiting request per person for **any overlapping day**. Stock's `validate_request_overlap` refuses an overlapping request that is not cancelled (`overrides/attendance_request.py` calls `super()` for every status request; stock body **not read**, inferred). Test it, do not assume it.
- The M2 list's "already waiting" check must look at **overlap**, not only `from_date` (086's `_open_filters` matches `from_date` only, proven, `held_team.py:47-51`; that was right for one-day held rows and is wrong for ranges).
- Concurrency: the engineer copies 086's order (commit before the lock, a lock on a row that always exists for the person, then a plain read). **No locking read on `Attendance Request`**: it has no index on `employee`, so a locking read locks the table and deadlocks two managers (086 M-1).
- Lost answer: the page reads back what was filed before offering to send again (086 AC-30).

**Test:** the same M2 payload twice: one request per person. Two sends at once from two threads: one request per person. A range 10-14 Nov, then a second request 13-16 Nov for the same person: refused. A Declined request for 10-14 Nov, then a new one: allowed (087's rule). Lose the answer on purpose, reload: the page shows what went.

### SEC-8 · D-2 is one server condition, as narrow as decided, and gated on ⚠ C1

- In `punch_fix._own_the_confirm_fields`, **one** extra condition beside `manager_adds`: a request filed by a manager (not the employee, not `_filed_by_hr`, decided from the session) that has **no time**, **no set-aside**, `half_day` 0, and a reason in the six. Such a request gets `alvoraa_needs_confirm = 0`.
- Everything else keeps today's rule: HR-filed requests, a manager who also holds HR, User or System Manager (counts as HR, `held_day.py:188-197`), anything that sets a punch aside, a half day, "Other", forgot-to-punch.
- The client can never set `alvoraa_needs_confirm` (exists: it is server-owned on create and on every edit, proven `punch_fix.py:675-718`).
- **Release gate:** this condition ships to production at a company with Confirm on only after Surbhi answers ⚠ C1. At DTC and Grace Confirm is OFF (Surbhi, 22 Nov; memory note, not re-checked on a site), so D-2 changes nothing there today.

**Test:** at a company with Confirm on: a manager's 5-day "Marked Absent by Mistake" request is not marked; HR approves it. The same request with `half_day=1`, with "Other" on one day, or filed by an HR login: marked. A manager who also holds HR User: marked. A client that posts `alvoraa_needs_confirm=0` on an HR-filed request: still marked. Fails first: drop the `half_day` part and watch the half-day request go unmarked.

### SEC-9 · The request can be rebuilt a year later, in a grievance

From the request alone, with no log:

| Question | Answer from |
|---|---|
| Who filed, when | `owner`, `creation` |
| As whose manager | the stamp: "Raised by {name} ({id}), their reporting manager, on behalf of the employee." (exists, `:2557-2558`) |
| Which days | `from_date`, `to_date`; HR's card shows the day count |
| Alone or in a batch | "One of N sent together." after a blank line. No new field |
| What was said | `reason`, the manager's text in `explanation` |
| Who decided, and what they said | `alvoraa_reviewed_by`, `alvoraa_reviewed_on`, `alvoraa_review_note` |
| Did the employee agree | `alvoraa_needs_confirm` (0 under D-2 says so plainly), `alvoraa_confirmed_*` |
| Refusals and probes | `security.log`: about 2 MB, recent only. Not a long-term record |

- 086 SEC-7 (nobody but HR edits or deletes a request filed for someone else) must hold for a range request too.

**Test:** file a 5-day M2 request in a batch of 3, approve it; from a fresh session reading only the request, answer each row. As the manager, `frappe.client.set_value` on `to_date` after filing: refused. `frappe.client.delete`: refused.

### PRIV-1 · Collect the days, one reason code and one sentence per person. Nothing else

- No batch id, no new field, no copy of personal data, no export, no cache.
- Each person's own sentence reaches the server in their own row, whether typed or copied by the checkbox (Surbhi, v3).
- Nothing in `localStorage` or `sessionStorage`; Back after logout shows nothing (shared handsets).

**Test:** the payload the real Send button posts (DOM test): per row exactly the five keys, each row's own `explanation`. With the copy checkbox on, then one box edited: that row carries the edit. Both browser stores empty after typing. Back after logout: no row content.

### PRIV-2 · The free-text reason goes nowhere new

- It reaches only the filing manager, HR in scope and the employee. Never: any log file, the Error Log, a refusal sentence, the M2 response (per row: state, request name, or a sentence; **never the reason back**), a notification, an email, a model prompt.
- An unexpected error is recorded as counts, the manager's id and the fault type (086 pattern, `held_team.py:224-230`).

**Test:** file rows whose reason holds a marker string. Search `logs/*.log`, `tabError Log`, `tabEmail Queue`, `tabNotification Log` and the M2 response: no marker. Force an error on one row: the Error Log holds no marker.

### PRIV-3 · Who sees the batch, and who sees absence

- The M2 list shows a name and "Absent on ..." only. Never a leave type, a reason for absence, a user id, an email, GPS or a photo. People on leave or holiday are simply not listed, and the "not listed" line names nobody.
- The employee sees their own request: the range, the manager's name, the manager's sentence. **Never "One of N"** or anybody else in the batch.
- HR sees "One of N" and the day count. No per-manager count anywhere.

**Test:** the list response holds none of `leave_type`, `user_id`, `email`, `latitude`, `longitude`, photo fields. As the employee, `my_requests` and the day sheet show the manager's sentence and not the "One of N" line. As a second person in the same batch, the first person's request is not readable.

### PRIV-4 · The employee can see what was filed in their name, on every day it covers

Under D-2 this is the only thing the employee gets in place of Confirm, so it must work.
- The day sheet for **each** day in a range says a request is waiting (or decided), and who sent it.
- [Whether `own_day_state` and the sheet find a request that only spans the day: not checked, 01b §5.4.]

**Test:** a manager files 12-16 Nov for an employee; as the employee open 14 Nov: the request and the manager's name show. After HR approves: the decision shows.

### PRIV-5 · If counsel says so, a manager's approved status change goes on the monthly notice

- **Built only on counsel's answer to ⚠ C1.** Then `register_notice._request_changes` lists an approved manager-filed status request (no time) for the months it covers, with the manager's sentence, as it does for a manager's added time. One condition in one function.
- Until then nothing changes, and the gap is stated in residual risk R2.

**Test (when built):** a manager's approved 3-day request at a company with notices on appears on that month's notice with the reason; an employee's own approved status request does not (counsel 27 Nov).

## 7 · Obligations engaged

| Obligation | Source and date | What it asks of 096 |
|---|---|---|
| Counsel's conditions: a reason on every request (ALV-418); Confirm on changes the employee did not start (ALV-419) | Counsel, 21 Nov 2026, **relayed by Surbhi**; I have not seen counsel's own text | SEC-3 (reason), SEC-8, PRIV-4 |
| Counsel on manager-filed requests: "a manager adds a time ... no employee Confirm is needed. HR's approval, a mandatory reason, and showing it on the monthly register or payslip are enough." A manager who cuts time: the employee must confirm | Counsel, 21 Nov 2026, relayed (memory note) | ⚠ C1 |
| Counsel: the notice must cover "every manual punch addition and direct edit from the audit log", with a reason code. Surbhi, 26 Nov: day records (Attendance rows) are in scope | Counsel 24 Nov 2026, relayed; Surbhi 26 Nov | ⚠ C1 |
| Counsel: an employee's own request approved unchanged stays off the notice, even when pay rises | Counsel 27 Nov 2026, relayed | Shows why a **manager's** request is a different case |
| Grace (Punjab): Forms C and D alongside Form IX; reasons mandatory; monthly register notice for staff without the app | Counsel 21 Nov 2026 follow-up, relayed | ⚠ C1 |
| Attendance and wage records kept at least 5 years from the last entry | Counsel 21 Nov 2026, relayed | §3 retention. No purge built |
| Code on Wages 2019 | Baseline, verified 4 Dec 2026 (slice 095) | Pay moves on approval; HR decides. No new deduction |
| DPDP Act 2023 + Rules 2025: accuracy, reasonable safeguards | Baseline, verified 24 Aug 2026: **stale (102 days)**. Not re-verified here; no requirement turns on its exact text | SEC-1, SEC-7, SEC-9 |

### ⚠ COMPLIANCE flags (I am not a lawyer)

- **⚠ C1 · D-2 plus the notice gap.** Counsel's 21 Nov exemption from Confirm was for **a manager adding a time**, and it came with a condition: the change is shown **on the monthly register or payslip**. D-2 extends the exemption to a **status** change. In today's code that change reaches no notice:
  - `register_notice._request_changes` skips every request with no time and no set-aside: `if not (r.alvoraa_missing_time or ...): continue  # not a punch fix at all` (`register_notice.py:243-244`, proven).
  - 088d lists a person's direct edit of a day record, but treats a request approval as the system's work, not a door (`day_change.py` docstring, lines 11-16; I read the docstring and the start of `at_a_door`, not every branch).
  - Counsel 27 Nov keeps a change off the notice only when **the employee** started it. A manager's request is not that.
  - Forms C/D: I found no Form C or D code in `alvoraa_portal` Python [other apps and reports not searched]. The register would show the final status; whether that counts as "showing it" is counsel's question.

  So D-2 as decided gives: no Confirm, no notice line. **Whether that is lawful is counsel's call. Whether to build PRIV-5, keep Confirm for status fixes, or accept the gap is Surbhi's.** Practical weight today: Confirm is OFF at DTC and Grace (22 Nov), and the notice switch was OFF on every production company on 25 Nov (memory note; **not re-checked**), so neither path runs at those tenants now. The gap bites the day either switch is ticked. **Blocks: release of SEC-8 at any company with Confirm or notices on.**

  Also flag: whether a request approval is a "direct edit" under Surbhi's 26 Nov scope decision is a question for the 088d line of work too, not only 096.

- **⚠ C2 · ALV-418 and the copied reason.** ALV-418 as relayed asks for **a reason on every request**. The 4 Dec design meets that **by structure**: every request carries its own `explanation`, and the server refuses a blank one (`:2551-2552`, proven). It does not prove the reason is true for each person. 086's "no copied reason" (PRIV-1 there) was Surbhi's product rule of 21 Nov, not counsel's words as recorded. Surbhi has now chosen an optional copy (4 Dec). **Counsel has not seen the copy design.** Owner: Surbhi, whether to show counsel. Does not block the build.

## 8 · What must exist before each control can be seen working

On a test site, never on a tenant's real rows:
- a company with Confirm on and notices on, and one with both off;
- a manager with direct reports: one with a login, one with none; plus a skip-level report, another manager's report, a report in a second company, a leaver;
- a manager who also holds HR User; a login with the submit right and no HR role; a manager whose own Employee is Left;
- for one report, a run of days covering Absent, Present, Half Day, On Leave, a weekly off, a holiday, no record and Held (SEC-5);
- a **submitted** Salary Slip covering part of a test range (SEC-4);
- an existing waiting request and a Declined one for overlapping days (SEC-7);
- the manager switch unset and "0"; a filing window set (for example 5) and blank.

Without these, a green run proves nothing (lesson 1).

## 9 · What I could not check

- **Paid-month guard, the full search.** Searched at 4fa61064: `attendance_correction.py`, `overrides/attendance_request.py`, `attendance_doors.py`, `punch_fix.py` (`validate` and `before_submit` return early for a non-punch-fix), `held_day.py`, `hooks.py` Attendance Request events. `git grep` for `is_in_final_slip` and `Salary Slip` across `alvoraa_portal` and `hrms/alvoraa*`: hits only in display code, punch-fix cards, slip refresh and `punch_dedupe`. **Not searched:** stock Frappe HR's Attendance and Attendance Request code, and site Server Scripts (Grace keeps rules there, ALV-434). Needs: the bench source and read-only site access.
- Stock `validate_request_overlap` and `create_attendance_records` for a range (SEC-5, SEC-7). Needs the installed hrms source.
- Whether the HR review screen has a bulk approve (Q6).
- Whether any Notification record emails HR per insert (OPS-4).
- Whether the day sheet finds a request that spans the day (PRIV-4).
- Whether a skip-level manager can read `explanation`.
- Live Confirm and notice switches at any tenant today.
- Whether `security.log` actually gets lines on dev now (ALV-391 fix is in `access.py`; I read the code, not a log).
- `frappe/auth.py:87` CSRF behaviour in the installed Frappe; SEC-6's HTTP test settles it.

## 10 · Residual risk (proposed. Owner: Surbhi. Nothing is accepted until she says so)

| # | Risk | Label |
|---|---|---|
| R1 | Manager and employee agree a false week. Only HR's look at the punches stands in the way; no per-manager decline count exists, by product rule | intentional trade-off, **needs her name and date** |
| R2 | Under D-2, a no-login worker never sees a manager's approved status change: no Confirm, no notice line (⚠ C1) | **open until counsel answers.** Dormant at DTC and Grace while both switches are off |
| R3 | Single-day manager requests can still reach a paid day (SEC-4 covers ranges and M2 only) | temporary debt; removed by Q2 |
| R4 | A copied reason may be true for some people and not others (⚠ C2) | intentional trade-off, Surbhi 4 Dec; needs her name on it |
| R5 | `security.log` keeps about 2 MB | acceptable simplification; the request fields are the durable trail |
| R6 | DPDP baseline entry stale | temporary debt; I re-verify before 06 |

## 11 · Questions

**Must know**
- **Q1 (Surbhi, then counsel): ⚠ C1.** "A manager files a status change for a direct report, in the employee's favour, with a reason; HR approves; the employee is not asked to confirm. Must it appear on the monthly register notice (or Forms C/D, or the payslip) for staff without the app?" Blocks SEC-8's release at any company with Confirm or notices on. Default meanwhile: build SEC-8, do not switch Confirm or notices on with it until answered.
- **Q2 (Surbhi): should the paid-day refusal (SEC-4) cover single-day manager requests too?** Blocks nothing in 096. Default: ranges and M2 only.

**Should know**
- **Q3 (Surbhi): 10 sends an hour for M2?** My choice today. Default: 10.
- **Q4 (engineer):** SEC-5's day-kind table, from the stock source. Blocks SEC-5's exact wording.

## 12 · Worries (not findings)

- **W1.** A manager's M2 send uses one of each ticked person's monthly allowance (`held_day.py:240-249`, proven), and the refusal says "You have used your {0} requests this month", addressed to the wrong person. For the BA and PM: is a manager's request meant to count against the employee? Not a security finding.
- **W2.** HR receiving 50 requests from one send may stop reading them (DevOps §1). A control that is rubber-stamped is not a control. No scenario I can state yet.

## 13 · Subtract pass

Removed from my draft:
- a separate SEC for "wrong company" (folded into SEC-1's test: the company comes from the server read);
- a span cap on the employee's own `raise_correction` (not this slice);
- a server check that refuses identical reasons across rows (counsel asks for a reason, not a unique one; Surbhi chose the copy);
- a DPIA (no new data kind, no new purpose);
- logging the M1 door's existing name-bearing refusal (it names only people the caller may already open; P4 at most).

Nothing added: no new gate, tool, log pipeline, field or setting.

---

## Surbhi's decisions on this file (4 Dec 2026)

> "1. Showing the employee the changes and a link to raise concern should suffice. 2. Go ahead"

- **⚠ C1, her answer:** a manager's status fix still skips the employee's Confirm (D-2). Instead, the employee is **shown the change** and given **a link to raise a concern**. She judges that enough. Counsel has not been asked; that is her call. This becomes a requirement: the employee sees each manager-filed change on their own request and day, with a working "raise a concern" route. It is a design change, so the prototype will get a v5.
- **The three server checks are approved for the build:**
  - SEC-2: last day not in the future, and at most 7 days.
  - SEC-4: no filing into a paid month.
  - The list and the send use direct reports only, with an overlap check for days already waiting.
