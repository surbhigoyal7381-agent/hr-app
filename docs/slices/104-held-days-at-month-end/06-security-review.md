---
slice: 104-held-days-at-month-end
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-12
status: review - no Blocker; two P2 items for Surbhi, one P3, one honest test failure expected
inputs: [01c-security-privacy-requirements.md, 02-functional-spec.md, 00-impact-analysis.md, 03-implementation-notes.md, the diff]
---

# 104 Held days at month end: security and privacy review

I recommend. **Surbhi decides.** I approve nothing. I am not a lawyer.

## What I read, and what I did not

**Worktree** `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`.
**HEAD `239fea23ed65e32d655f0181c733fc5ac519c74d`.** Change set read as
`git diff 28ccf62e1...HEAD`, 37 files.

**One correction to my brief before anything else.** I was told the base was `origin/dev`
`28ccf62e1`. In this worktree `origin/dev` is **`c7458e3007654f942e9ea401a6f0ec3150dadc29`**;
`28ccf62e106be101e0affe621b91528755d4318d` is the **merge base** (`git merge-base HEAD origin/dev`),
and it is an ancestor of both. So `origin/dev` has moved on since the branch point. Everything below
is measured against the merge base `28ccf62e1`, which is what `origin/dev...HEAD` resolves to anyway.
The implementation notes name a third SHA (`c4acd35b5`) as the base; that is older still.

**I ran nothing against `a104t-bench` or `test_site`.** No `bench`, no `docker exec`, no test run.
I did not touch dev or production. Everything labelled *proven* below is proven **by reading code**,
plus four read-only `git` and `grep` commands in this worktree, which I name where I use them.

**Frappe source.** There is no Frappe checkout under `/Users/mac/hr-app`. For the one Frappe fact I
needed I read **another project's** checkout,
`/Users/mac/Recruitment-ai-app/recruitment-AI-automation/frappe` at `2a9a312aa4`. That is **not** the
Frappe installed on our bench or on production. I say so at the point of use.

**Labels:** **proven** (file and line named, or a command named) · **inferred** (says what it rests
on) · `[ASSUMPTION]` · **not checked** (plus the access I would need) · **worry** (own list, §6).

---

## 0. Bad news first

1. **No Blocker. Nothing in this slice writes money, and nothing crosses a company.** I traced both
   and the proofs are in §2 and §3.1. Compare it with what was specified: `01c` was written when the
   arrear was in scope, and the arrear carried every money risk in the slice. It is now out
   (spec FINAL SCOPE, 11 Dec). That is why this review is short on the money side and has no P0 or P1.
2. **The log line that is the whole of the job's observability is written nowhere.**
   `held_reminders.py:24` builds `frappe.logger("held_reminders", allow_site=True)` and
   `:335` calls `log.info(...)`. Frappe fixes a logger's level at creation from
   `frappe.log_level or default_log_level`, and `default_log_level` is `ERROR` off a dev server
   (`frappe/utils/logger.py:11` and `:80`, read in the outside checkout at `2a9a312aa4`). This
   repository's own record says `log_level` cannot be set and `DEV_SERVER` is unset in our images
   (slice 079 notes §5; slice 083 brief, four separate lines; slice 084 notes §93, which grepped
   `deploy/` and `.github/` and found nothing). So **`INFO` is dropped**: PRIV-7's "two counts a day"
   exists in the code and not in fact. This is the ALV-391 shape, one module over. **P2, not a
   Blocker** — see the reasoning in §4, F2.
3. **The AC-3 and AC-4 tests assert a security log line that `_subject` does not write, so I expect
   them to fail.** That is the right outcome and I am not asking anyone to soften them. The gap is
   real, pre-existing and inherited, not introduced here. §4, F1.
4. **The patch is the switch-on.** `patches/v1_0/held_reminders_start_104.py:13-14` sets
   `alvoraa_send_held_reminders = 1` and `alvoraa_reminders_from = 2026-12-01` for **every** company
   that already holds odd-punch days. There is no separate human act: a `bench migrate` on a tenant
   where held days are on is the decision to start sending daily pay notices, and the 07:00 cron does
   it the next morning. That is Surbhi's decision S-1, 11 Dec 2026, recorded in the spec — I am
   restating the mechanism, not reopening the decision, because the deploy and the switch-on are the
   same event and the release plan must say so.

---

## 1. Verdict on every SEC and PRIV requirement from `01c`

Eleven SEC, eight PRIV. Three SEC items belonged to the arrear, which left the slice.

| # | Verdict | Evidence I actually read |
|---|---|---|
| **SEC-1** | **Partial** | **Met on the refusal.** `held_months` has no scope rule of its own: its one gate is `me, _is_self = _subject(employee)` (`attendance_correction.py:542`), the same call `month()` uses, and the read after it is `frappe.get_list("Attendance", filters={"employee": me.name, ...})` (`:544-546`) — the gated subject plus a permission-applying reader. `_subject` (`:407-454`) refuses a colleague (`:437-440`), a non-report (`:439-440`), HR outside scope (`:447` → `_refuse_outside_scope` → `access.refuse("SEC-17")`), and an HR login with no company and no branch (`_scope_conditions` `:368-371` returns `[["name","in",[]]]`). A leaver is refused because `_employee_for` filters `status = "Active"` (`:290`, inside `_employee_for` at `:284`). Tests: `test_held_months_104.py:50-69` (colleague, non-report, leaver, each with a working control beside it). **Not met on the logging.** `_subject`'s colleague and non-report branches are bare `frappe.throw` with no `log_refusal` call at all. `test_held_qa_104.py:137-156` asserts exactly one `SEC-17` line for both, read from the real log file bytes (`_security_lines`, `:47-61`). Those two tests should fail. See F1 |
| **SEC-2** | **Met** | Its own `@frappe.whitelist(methods=["POST"])` (`attendance_correction.py:533`). Not a key in `time_api.get_time`: `time_api.py` is not in the diff (`git diff --stat`), so `TIME_KEYS` / `SUBJECT_KEYS` and their test are untouched. Guest and POST asserted directly against Frappe's own registries — `frappe.allowed_http_methods_for_whitelisted_func` and `frappe.guest_methods` (`test_held_months_104.py:71-73`). No server cache: `held_months` calls none of `once` / `open_cache` / `call_cache`. Fails on its own: `test_held_months_104.py:87-91` patches `frappe.get_list` to raise and asserts the call raises, never `0`; the client side is `acHeldInner` (`portal.js:6638-6666`) where the green branch is reachable only after the loading and error branches, and the DOM suite draws all four states. The engineer break-tested it by replacing the error branch with `if (false)` and watched that test fail (notes §3) |
| **SEC-3** | **Met, with one item dropped by decision** | Declared tuple `HELD_MONTHS_KEYS = ("months", "oldest")` (`attendance_correction.py:530`), asserted by key-set equality plus a per-month key check and `assertNotIn(str(self.day), repr(got))` (`test_held_months_104.py:43-48`). The answer is three integers per month and nothing else; no money, no day, no time, no device, no reason, no name — for self and for HR alike, because the shape does not depend on the persona. The **`can_fix` count that `01c` asked for is gone**, on Surbhi's decision D-S2, 11 Dec ("no screen uses it and it costs three extra reads"). That is her call and it removes data rather than adding it, so I have no objection. It has a consequence: see R-2 |
| **SEC-4** | **Met** | No new unscoped reader in the request path. `held_months` reads through `frappe.get_list` **after** `_subject`, and calls neither `held_day.held_dates` nor `held_day._held_row`. The `ignore_permissions` delta, measured by me in this worktree today with `grep -rn "ignore_permissions" --include="*.py" alvoraa_portal | wc -l` against both refs: **1977 at the merge base, 1987 on the branch**. Per file, the only three that moved are `held_reminders.py` 0 → 2 text hits, and two new test files 0 → 8. In `held_reminders.py` one of the two hits is the docstring at `:196`; the ceiling test blanks docstrings before counting (`test_portal_security_010.py:1100-1110`), so it counts **1**, which is the registered ceiling. No existing module's count rose. **The `1957` in `01c` SEC-4 is wrong and I could not reproduce it**: the same command gives 1977 at the branch point. The delta is the honest measure, which is what commit `0180a85f0` changed AC-12 to use |
| **SEC-5** | **Met** | `held_day.bulk_cap(company)` (`held_day.py:173-181`) reads the Company row at call time, returns the default for empty, `0` or anything outside 1-50 — so **`0` is not "no limit"**. Enforced in **both** sends, after `_team()` and before any row is touched: `held_team.py:171-174` (`send_held`) and `:406-408` (`send_bulk`). The client's number is never read: the server takes only `rows`. `BULK_MAX_ROWS` is deleted; `MAX_ROWS` is still 50 (`held_team.py:35`). Company save refuses out of range by field, range and value (`held_day._check_slice_104_fields`, `:220-233`), and `alvoraa_reminders_from` is put back from the stored value on every save, so a posted Company save cannot move the start date (`:230-232`) — the right pattern, because `read_only` protects nothing on save in Frappe. Tests `test_held_reminders_104.py:271-315`. **One honest edge the engineer declared and I agree with:** an Int field cannot tell a typed `0` from empty, so a typed `0` is not refused on the way in; it reads as the default on the server, which is the fail-safe direction |
| **SEC-6** | **Met in substance; the requirement's own wording is self-contradictory** | The switch is read first (`held_reminders.py:291`) and re-read before **every** chunk (`:306`), so a mid-run switch-off stops it. When off, the only thing that happens is the delete AC-26 demands (`:296-298`). `01c` said "returns before any other query when it is off", but it cannot: it must list the company's users to delete their rows. One Employee read happens first (`:292`). `test_held_qa_104.py:300-315` is the proof and it is a strong one — it spies on every SQL statement and asserts that a switched-off company reads **no** `tabAttendance`, `tabAttendance Request`, `tabEmployee Checkin`, `tabLeave Application`, `tabHoliday` or `tabSalary Slip`, issues exactly one `DELETE`, and on the next run issues no write at all. A leaver gets no employee row, because `fixable_days` filters `status: "Active"` on the Employee read (`:134-135`) and the leaver then falls to the delete branch (`:323-324`); tested at `test_held_reminders_104.py:164`. Twice is a no-op (`_put` returns `"kept"`, `:270-271`; tested `:119`). **One asymmetry it does not cover: a leaver's *supervisor* row is never deleted.** F3 |
| **SEC-7** | **Met** | Rows are written with `"type": "Alert"` in the one insert (`held_reminders.py:198`). `test_held_reminders_104.py:244-250` does both halves: a static `assertNotIn("sendmail", inspect.getsource(held_reminders))`, and an `Email Queue` count before and after a real `run_company`, equal. `announcements._email` is not imported or called. **Not checked:** that `Alert` never emails on **our** Frappe. The `Email Queue` count is a direct measurement and is the better control, so I am not asking for more. The D3 send path has no `Email Queue` assertion of its own — small, and `_insert` is the only writer |
| **SEC-8** | **Met** | Every sentence is a fixed `_()` template; the only interpolations are server-formatted integers and dates (`held_reminders.py:97-117`, `:72-80`, `:219-220`). No employee or supervisor free text reaches a subject. `test_held_reminders_104.py:413-418` files a fix whose reason is `<img src=x onerror=alert(1)>`, runs the job, and asserts `<img` appears in no `subject` **and** no `description`, for both the employee and the supervisor. A second, narrower assertion at `:256-262`. On the way out, `notices_feed` gives the client `text`, which the portal renders as `esc(n.text)` (`portal.js:9406`), and `_held_link` validates a stored link with an anchored `re.fullmatch` on a constant plus `\d{4}-\d{2}-\d{2}` (`notices.py:174-182`) — so no stored string can redirect the person. That last one is a good control and nobody asked for it |
| **SEC-9** | **Not applicable — the arrear left the slice** | Spec FINAL SCOPE, 11 Dec: "Nothing in slice 104 now writes money." I checked rather than took it: `git diff 28ccf62e1...HEAD` on `alvoraa_portal/**/*.py`, filtered to write statements, shows the production code inserts, updates or deletes **only** `Notification Log`, plus the patch's `Company` field write. `Additional Salary` appears nowhere in the diff. `payroll_slip.py`'s change is one HR-facing string. **Carry SEC-9 forward to the arrear slice unchanged** |
| **SEC-10** | **Not applicable — carry forward** | Same. The spec's §17.3 flags that its own one-record-per-person-per-month design meets SEC-10's intent and not its literal wording; that is the arrear slice's argument to have, not this one's. The money bug `01c` §0.1 found (`payroll_slip.py:233-239`) is **still there, untouched**, and still the first thing the arrear slice must fix |
| **SEC-11** | **Not applicable — carry forward** | Same. Half of SEC-11 was about the job's log line; that half is live and is F2 |
| **PRIV-1** | **Met** | The glance rule holds on every sentence the slice can write. No `₹`, no amount, no reason, no device id in any of the four templates; the only time in any of them is the one a supervisor typed, which PRIV-1 expressly allows. **No name in any subject**, including the supervisor's: `tell_employee` puts `who` (the filer's `employee_name`) in `body` only, never in `line` (`held_reminders.py:218-220`), and `test_held_reminders_104.py:387-399` asserts the name **is** in `description` and **is not** in `subject`, as an equality on the whole subject string. The supervisor's own row is counts only (`supervisor_line`, `:72-80`) with `body = ""` (`:347`). The Home card renders `esc(n.text)` = the subject (`portal.js:9406`), and the opened sheet renders `esc(n.text)` too (`:9452`) — so the name reaches nothing drawn. One weakness in the test, not the code: `test_the_row_text_holds_no_name_and_no_markup` asserts `assertNotIn("Rem", sub)`, and "Rem" is a fixture prefix, not the common word `01c` asked for, so that one assertion could pass by luck. The `:387` test does not have that weakness |
| **PRIV-2** | **Met** | `acHeldSeen` / `acHeldOk` use `localStorage` only (`portal.js:6600-6605`); `acHeldShow` writes the same key (`:6611`). No server call, no DocType, no field. The line carries no date and no amount — it is one fixed sentence (`:6657-6658`). Asserted in the DOM suite, including "self only" and "writes nothing to the server" (`portal_held_months_104_test.js:10, 142-153`) |
| **PRIV-3** | **Met** | The supervisor notice is `"Pay runs 8 Dec. 3 people, 4 days need a time from you."` — two integers and a date, no name (`held_reminders.py:72-80`). HR's close line is five integers (`attendance_correction.py:569`), asserted verbatim with `assertNotIn("Rem", got["line"])` (`test_held_reminders_104.py:437-441`). **No ranking and no per-manager count anywhere:** `close_counts` returns one five-tuple for the whole scope (`held_reminders.py:405`) and `HELD_CLOSE_KEYS` is a closed tuple asserted by the test. **No count of reminders sent or ignored reaches any surface** — `counts` lives in a local dict inside `run_company` and goes only to the log call, which writes nowhere (F2). AC-62's prohibition holds |
| **PRIV-4** | **Met** | The employee is told in the same request that files it: `raise_for_report` calls `held_reminders.tell_employee(doc.as_dict())` after `doc.insert()`, inside a savepoint, with the exception swallowed into `frappe.log_error` (`attendance_correction.py:2930-2938`). Not told silently: `_repair_told` re-scans the last three days of requests that carry a time somebody else added and have no row (`held_reminders.py:225-246`), skipping the employee's own filing and HR's (`:238`). `test_held_reminders_104.py:401-411` forces `_insert` to raise, asserts the request **is** filed, asserts no row, then runs the job and asserts exactly one row, then runs it again and asserts still one. That is the whole requirement, tested end to end |
| **PRIV-5** | **Not met — and it is a decision, not a defect** | `01c` PRIV-5 wanted a supervisor-filed, HR-approved time named on the monthly register notice **or** the payslip. The payslip line is AC-45 and is **not built**: it is not in prototype-v1 and the spec parks it on decision D-4 awaiting Surbhi's yes (spec bad news 1 and §17.3 "awaiting decision D-4"). I confirmed it is absent: `payroll_slip.py`'s only change in the diff is the `_held_note` string, and that string names no day. What ships instead is D3, the bell notice — which `01c` did not accept as the discharge, and which I still do not, because **a bell notice is neither a register nor a payslip**, and roughly half of DTC's people have not signed in since before November (brief bad news 1, stakeholder figure, not re-read by me). **⚠ C-3 is open and this is what it blocks.** My fail-closed position is unchanged: at a company where the register notice is off, do not switch Part 2 on. Part 2 is dormant until someone types a payroll day on the Company form, so **nothing is live today** — which is why this is P2 and not P1 |
| **PRIV-6** | **Met** | No history of who was reminded. One row per person: `_put` deletes every duplicate but the newest (`held_reminders.py:264-265`), renews in place with `frappe.db.set_value` (`:275-276`), and `creation` **and** `modified` are reset on renewal so Frappe's 180-day clean-up cannot take a live reminder under the person. Deleted when nothing is open (`:323-324`, tested `:138`). No new DocType. `track_changes` is not set on `Notification Log` (engineer read it from `notification_log.json`; I did not re-read it), so resetting `creation` leaves no version row. **The five-year wage records are untouched:** I filtered every added write statement in the diff and the production code writes to `Notification Log` and `Company` only — no delete, purge or anonymise path reaches `Attendance`, `Attendance Request` or `Additional Salary`. That matches counsel's 21 Nov relay (at least 5 years from the last entry) and the retention already recorded for notices — a notice is renewed in place and keeps no trail, which is the same answer slice 076 gives |
| **PRIV-7** | **Not met** | Two halves. **The half that works:** no names, no dates, no amounts anywhere in the counts (`held_reminders.py:302`, `:335-336` — six integers and the company name), the worker's arguments carry the company only (`frappe.enqueue(JOB, ..., company=company)`, `:30-31`), and one person's failure does not stop the rest (a `frappe.db.savepoint("held_person")` per person with a rollback on exception, `:314-328`, tested at `test_held_reminders_104.py:190`). **The half that does not:** the line is never written, because `log.info` is below the logger's level. F2 |
| **PRIV-8** | **Partial** | Four of the five categories are both coded and tested: scans that already pair (`held_reminders.py:165-168`, test `:155`), a request already waiting (`:161`, test `:146`), a holiday (`:161` via `_holidays`, test `:170`), a leaver (`:134-135`, test `:164`). **The fifth, approved leave, is coded and untested.** `fixable_days` excludes a day covered by a submitted, Approved `Leave Application` (`:146-148` and `:163-164`); I found no test that seeds one — the only `Leave Application` mention in either new test file is inside the switched-off SQL assertion. `01c` itself marked that seed "not checked" (brief X11). **Also:** the banner (Part 0b) is a different surface from the notice, and `held_months` applies **no window and no fixability filter** — it counts every Held day the person has ever had (`attendance_correction.py:544-546`), while the reminder looks back 92 days and drops unfixable days (`:127`, `:159-169`). So the banner can say "3 days from September are still not paid" about days the reminder will never name and that may not be fixable. PRIV-8's wording binds reminder rows, so it is not breached — but the ALV-648 dignity concern it exists for reaches the banner too. That is R-2, and it follows directly from dropping `can_fix` |

**Summary: 6 met, 1 met-with-a-decision, 1 met-in-substance, 3 partial, 1 not met, 3 not applicable.**
Nothing is "met" on my word alone — every row above names a line or a command.

---

## 2. The thing I was asked to prove: can one company's notice reach another's employee?

**No, and here is how I proved it rather than asserted it.** Multi-tenancy is per Frappe site, so
"cross-tenant" is settled by architecture and I did not test it. Cross-**company** inside one site is
the real question, and the job loops companies, so I walked every read and write in `run_company`.

| Step | Line | Is it company-bounded? |
|---|---|---|
| The people | `held_reminders.py:292` | `filters={"company": company, ...}` — **yes, directly** |
| The held days | `:128-129` | `employee in employees` **and** `company == company` — **doubly bounded** |
| Attendance Requests | `:142-145` | `employee in names` only. `names` derives from the company-filtered list (`:134-136`), so bounded **transitively** |
| Leave, Checkins | `:146-148`, `:152-155` | same shape, same transitive bound |
| Holidays | `:179-181` | `assigned_to in (employees + [company])`, falling back to `latest.get(company)` — bounded by both keys |
| The employee's row | `:322` → `_put` → `_insert` | written to `p.user_id`, and `p` comes from the company-filtered list |
| **The supervisor's row** | `:301`, `:318`, `:347` | **This is the one that could have leaked, and it does not.** `boss` is built **only** from `people`, i.e. only Active employees **of this company** (`:301`). Line `:318` is `reachable = p.name in late and p.reports_to in boss`. So an employee whose `reports_to` points at an Employee in **another company** is never added to `handed`, no supervisor row is written, and their days stay in their own notice. A cross-company reporting line fails **closed** |
| Stale supervisor rows | `:341-355` | `_rows_for(sups, SUP_MARKER)` where `sups` comes from `people`, so the delete set can only contain this company's users |

**HR's close line, the other multi-company surface.** `held_close` resolves scope once with
`_scope_conditions()` (the one shared definition), then groups the result by company and calls
`close_counts` **per company** with only that company's rows (`attendance_correction.py:565-567`), and
`close_counts` passes the company straight into `fixable_days`. `test_held_qa_104.py:114-119` is the
direct proof: two companies, one held day each, two HR logins, and each sees `(1, 1)`.

**The one place a company boundary is blurred, and it leaks nothing.** `close_counts` builds
`active` from the HR caller's **whole** scoped set across companies (`held_reminders.py:384`) and uses
it at `:401` to decide whether a supervisor is "reachable". For an HR login scoped to two companies
with a cross-company reporting line, a day can land in the `with_supervisor` bucket instead of
`not_sent`. That moves one integer between two integers in a line the same caller is already entitled
to see. No name, no day, no person crosses. **P4, noted, no action asked.**

**What must exist for any of this to be observable.** On a clean site nothing is Held, so a green
reminder test proves nothing without seeded Held rows — the slice 028 lesson. The suites do seed
them, through the 086 fixture (`HeldTeamCase.hold`, shift 09:00-18:00, one punch at 09:00). And at a
company where `alvoraa_hold_odd_punch_days = 0`, `_settings` returns off and the whole feature is
invisible, so "0 rows" there is not evidence of anything.

### 2.1 Who can see a held-day notice — enumerated, not summarised

| Who | Sees | How I know |
|---|---|---|
| The employee | their own row, and nobody else's | `notices_feed` filters `for_user = <session user>` (`notices.py:100-103`), and Frappe's own `Notification Log` query condition pins `for_user` as well |
| Their supervisor | **their own counts row only.** Not the employee's row, not the employee's name, not the dates | `supervisor_line` (`held_reminders.py:72-80`), `body = ""` (`:347`), test `:335-345` |
| HR | **no notice at all** — one counts-only line, five integers | `held_close` (`attendance_correction.py:555-570`); test asserts the exact sentence and that the fixture name is absent |
| Administrator / a support session in Desk | **every person's subject and description.** `Notification Log` grants `read` to role `All` and narrows it with a query condition that returns early for `Administrator` | `01c` §0.5, read in the **outside** checkout at `2a9a312aa4`. **Not re-verified on our bench** — one grep in `hrlocal-bench` would settle it. What that session reads is bounded to dates, a supervisor-typed time, and in the D3 `description` the filer's name. No amount, no statutory identifier, no third party |

**Does the notice text carry anything it should not?** No. I read all four templates
(`held_reminders.py:79-80`, `:103`, `:106-109`, `:112-116`, `:219-220`). No wage figure, no PF or
Aadhaar or any statutory id, no device id, no reason, no other person's name. The only other person
named anywhere is the filing supervisor, in the D3 `description`, which is the design's own intent —
and see F4, because nothing renders it.

---

## 3. The one `ignore_permissions = True`

`held_reminders.py:195-200`, inside `_insert`, on a single
`frappe.get_doc({... "doctype": "Notification Log" ...}).insert(ignore_permissions=True)`.

**Is it the narrowest that works? Yes, and the reason is not the one in the docstring.** The
docstring says "no role may create a Notification Log: the system writes it for the person". That is
true but incomplete, and the incomplete version would make the flag look removable. The flag is
needed because `_insert` is reached on **two** paths:

- the 07:00 job, which runs as `Administrator` and would not need it, and
- `attendance_correction.raise_for_report` → `tell_employee` → `_insert`, which runs **inside the
  supervisor's own session** (`attendance_correction.py:2930-2938`). That supervisor has no create
  right on `Notification Log`, so without the flag the D3 notice fails and PRIV-4 fails with it.

So the scope is right: one function, one doctype, one insert, used by both writers. The renewals and
the clean-up use no flag at all — they are `frappe.db.set_value` and `frappe.db.delete`
(`:275-276`, `:265`, `:282-283`).

**Two honest qualifications on the register.** First, `frappe.db.set_value` and `frappe.db.delete`
bypass permissions just as completely as the flag and are **not counted** by the ceiling test; here
they are safe because every one carries explicit `for_user` / `document_type` / `document_name`
filters derived from the company-bounded list, but the register measures the flag, not the bypass.
Second, the ceiling sits at **exactly** 1, with 1 in use — correct, and it means the next
`ignore_permissions` in this module cannot be added without a decision, which is the point.

---

## 4. Findings, worst first

Each one is written as *this actor, in this state, calling this path, sees this data*, with file and
line. Anything I could not write that way is in §6.

### F1 · Major · **P2** — two refusal paths write no security line, and the tests that say they do should fail

**The actor.** Employee A, with a valid portal session, posting `held_months` with colleague B's
employee id. Also: a manager posting it for somebody who is not in their reporting line.

**What happens.** They are refused — `frappe.PermissionError`, no data returned. Proven twice:
`_subject` at `attendance_correction.py:437-440` and `:439-440`, and `test_held_months_104.py:50-62` with a working
control beside each refusal. **No line is written anywhere.** Those two branches are bare
`frappe.throw` and never call `access.log_refusal`. Only the HR-outside-scope branch logs, via
`_refuse_outside_scope` → `access.refuse("SEC-17")` (`:447`, the refusal at `:398-400`), and that one does reach the file,
because `access.security_logger()` raises the level to `INFO` (`hrms/hrms/alvoraa_hr_core/access.py:62-66`).

**Why it matters, and why it is not what the brief called it.** I was asked whether this is "the same
shape as ALV-391". **It is not the same fault.** ALV-391 was *every line thrown away by the level*;
`access.py` fixed that and the HR line is written today. This is *two branches that never call the
logger at all*. Same consequence for those two paths, different cause — and that distinction matters,
because it sends the next person to `attendance_correction._subject`, not to `access.py`.

**Does it block? No.** Four reasons, in order:
1. The refusal itself is proven and fail-closed. No data crosses. Nothing about a person leaks.
2. It is **pre-existing and inherited**, not introduced here. `month()`, `team_days` and every other
   `_subject` caller have the same two silent branches. This slice does not widen them — it reuses the
   one gate, which is exactly what SEC-1 asked for.
3. The fix is two lines, in `_subject`, and it changes the behaviour of every surface that uses it.
   That is a change that wants its own impact pass, not a rushed one inside a release.
4. **The tests are honest.** `test_held_qa_104.py:137-156` reads the real log file bytes and asserts
   one `SEC-17` line for each case. By reading, `_subject` cannot produce it, so I expect both to
   **fail**. Nobody weakened them to go green, and nobody should.

**Not checked:** I did not run them (the hard constraint). If they pass, I am wrong about `_subject`
and I want to know that before anything else in this review is relied on.

**What I recommend.** Add `access.log_refusal("SEC-17", "attendance_correction._subject")` before both
throws, in its own small change with its own impact pass, and keep the two tests red until then.
Owner: `hrms-fullstack-engineer`. Not before this release unless Surbhi wants it.

### F2 · Major · **P2** — PRIV-7's observability does not exist, and the slice has no other detector

**The actor.** Us. The job runs at 07:00, writes a notice to up to ~90 people at DTC about their pay,
and **we have no way to know what it did.**

**Proven.** `held_reminders.py:24` creates the logger; `:335-336` calls `log.info`. Frappe sets a
logger's level once at creation, `frappe.log_level or default_log_level`, and `default_log_level` is
`ERROR` off a dev server (`frappe/utils/logger.py:11`, `:80`, outside checkout `2a9a312aa4`). This
repository's own record, in four separate slices, says `log_level` is read from no config we have and
`DEV_SERVER` is unset in our images. So the `INFO` line is dropped.

**What is left.** `frappe.log_error` rows for a per-person failure (`:329`, `:245`, `:350`, `:429`) —
those are real and durable, and they are the only detection this slice has. So we would find out
about a **crash**, and not about the job silently writing nothing, writing to the wrong people, or not
running at all. For the normal case, "a customer would tell us" is the honest answer, which is what
`01c` §1.4 predicted.

**Does it block? No**, because nothing about a person leaks when a counter is missing and the feature
is reversible by one Company checkbox. But it is a `PRIV` requirement **not met**, and `01c` chose the
two counts precisely so that no new log pipeline would be needed — so the cheap answer is still
available and it is not a pipeline:

- change `log.info` to `log.error`, which the existing level lets through (one word), **or**
- count it where counts already live durably: the pattern this repo already paid for is ALV-353's
  `Alvoraa Photo Access Log` row. I am **not** recommending a new DocType for this — a daily
  integer is not worth one.

I recommend the one word. Owner: `hrms-fullstack-engineer` / `hrms-devops-engineer`, before the first
live run. **Temporary debt; the one word removes it.**

### F3 · Minor · **P3** — a leaver who was a supervisor keeps their notice for ever

**The actor.** An employee who was a supervisor, whose `Employee.status` became `"Left"`, and whose
Frappe login still works — which it does, because ERPNext does not disable a leaver's login. They open
the portal Home and still see the pinned row *"Pay runs 8 Dec. 3 people, 4 days need a time from
you."*, and it is never removed.

**Proven.** `held_reminders.py:341`: `sups = [p.user_id for p in people if p.status == "Active"]`.
`_rows_for(sups, SUP_MARKER)` therefore cannot see the leaver's row, so `stale` at `:352` cannot
contain it, so `_delete_rows` at `:354` never touches it. The **employee** row is handled correctly by
contrast — `rows` at `:311` is built from every user in the chunk regardless of status, so a leaver
falls to the delete branch at `:323-324` (tested at `test_held_reminders_104.py:164`). The asymmetry
is between the two, which is why the existing leaver test does not catch it.

**What leaks.** Counts only — two integers and a date. No name, no dates of anyone's days, nothing
about a specific person. That is why it is Minor and not Major. But SEC-6 says in terms "deletes a
person's row when they leave", and this is the half that does not.

**Fix.** Build `stale` from a `_rows_for` over all of the chunk's users rather than over `sups`, or
drop the `status == "Active"` filter from `sups`. One line. A test needs a `Left` employee with a live
`user_id` **who is a `reports_to` target** — seed item (4) crossed with (3).
Owner: `hrms-fullstack-engineer`.

### F4 · Minor · **P4** — a payload key nobody renders, carrying a name

`notices.py:172` now sends `description` to the client as `body`, for held rows only. For the D3 row
that `description` contains the filing supervisor's `employee_name` (`held_reminders.py:218-220`).
**Nothing in `portal.js` reads it.** I grepped: the Home card renders `esc(n.text)` (`:9406`) and the
opened sheet renders `esc(n.text)` (`:9452`); there is no `n.body` anywhere in the file.

Two consequences, and they pull in opposite directions:

- **It is not a PRIV-1 breach.** PRIV-1 binds the subject and the Home card row; the name is in
  neither. The employee is in any case entitled to know who filed in their name — that is design D3.
- **But the sheet D3 promised does not show it**, so the disclosure the design relies on is weaker
  than the design says, and meanwhile every held row on every feed carries a key nobody uses.

That is unneeded surface, which is a security finding in its own right under my own subtract rule.
**Either render it in the sheet or stop sending it.** I lean to rendering it, because D3 is the only
disclosure at a company with the register notice off (PRIV-5, ⚠ C-3) — but that is a UX change and
needs Surbhi's yes under the parity rule. Owner: `hrms-ux-designer` for the call, engineer for either
edit.

### F5 · Minor · **P2** — `held_close` has no refusal for the one caller shape the codebase elsewhere refuses

**The actor.** A login holding a **tenant-made role** that has been granted `submit` on
`Attendance Request`, and holding **neither** an HR role **nor** System Manager, calling
`attendance_correction.held_close`. They receive held-day counts for **every active employee in every
company on the site**.

**Proven by reading.** `held_close` gates on `_may_review()` only — `frappe.has_permission("Attendance
Request", "submit")` (`attendance_correction.py:303-311`) — then builds its filter as
`[["status","=","Active"]] + (_scope_conditions() or [])` (`:562`). `_scope_conditions` returns
**`None`** for exactly that caller: `permitted_companies` gives `[]` for anyone who is not HR,
System Manager or Administrator (`hrms/hrms/alvoraa_hr_core/access.py`, the `if not HR_ROLES & roles:
return []` branch), `permitted_branches` gives nothing, and the `[["name","in",[]]]` fail-closed line
at `:368-371` fires **only** for `HR Manager` / `HR User`. `None or []` is `[]`, which is no
restriction at all.

**The codebase already treats this exact shape as refusal-worthy.** `_export_standing` (`:314-337`)
returns `"central"` for the analogous caller and its docstring says why in terms: it "must be refused
BEFORE `team_days` runs, because for that caller `team_days` falls into the arm that returns every
active employee". `held_close` is the same arm with no such refusal.

**Why it is P2 and not P1.** Out of the box, only `System Manager`, `HR Manager` and `HR User` hold
`submit` on `Attendance Request` (I read
`hrms/hrms/hr/doctype/attendance_request/attendance_request.json`), and System Manager gets every
company by design as the CXO. So **no login reaches the open branch today, out of the box** — but the
codebase contemplates a tenant granting it to a "Shift Supervisor" in three places
(`attendance_correction.py:368`, `:1987`, `:2329`). And what such a caller gets is five integers:
no name, no date, no money. **Not checked:** whether any tenant has made such a role. That needs a
read of dev or production, which I will not do.

**Fix.** Mirror `_export_standing`: refuse when `_scope_conditions()` is `None`. Two lines, plus a
test that seeds a role with `submit` and no HR role. **Fix before release or accept in writing.**
Owner: `hrms-fullstack-engineer`; the accept-in-writing call is Surbhi's.

### F6 · Minor · **P3** — PRIV-8's leave case is coded and untested

`fixable_days` excludes a day covered by a submitted, Approved `Leave Application`
(`held_reminders.py:146-148`, `:163-164`). I found no test seeding one. `01c` flagged the seed as "not
checked" and it still is. **The control is not observable.** The other four PRIV-8 categories each
have a test. Reminding a person about a day they were on approved leave for is the dignity harm
PRIV-8 exists for — kill criterion 5 in the brief. One test, seed item (7).
Owner: `hrms-test-automation-engineer`, before release.

### The known findings I was asked to judge

| | My verdict |
|---|---|
| **AC-3 / AC-4 refusals write no SEC-17 line** | **Does not block.** F1, with the four reasons and the correction that this is not the ALV-391 fault |
| **AC-35 not built** (no "No supervisor on the portal" mark) | **Does not block, and it is not a security or privacy item at all.** The information is in the close line's `not_sent` bucket. Temporary debt, and the engineer labelled it so |
| **AC-48 not built** (no draft-slip Approve message) | **Does not block.** It is a message, not a control. But it touches PRIV-5's territory: a day approved against a draft slip is disclosed by nothing new, and D3 remains the only disclosure. It belongs with ⚠ C-3, not on its own |
| **AC-41 / AC-51 out of scope** | **Agreed, and not reported as a gap.** Spec §7 ⚠ ARREAR ACs. I verified they are genuinely absent rather than half-built: no arrear switch field exists (`held_day.py:33-37` adds three fields plus the server-owned start date, not four), and nothing in the diff writes `Additional Salary` |

---

## 5. Compliance verification

| Obligation | Source, and when it was last verified | State in this slice |
|---|---|---|
| **DPDP Act 2023 s.8 — minimisation, storage limitation** | baseline §2, verified **24 Aug 2026 — stale past 90 days.** Say "stale" if quoted to a customer | **Met and then some.** No new personal data collected. `can_fix` was dropped, removing three reads. No history of who was reminded (PRIV-6). The `body` key in F4 is the only thing shipped that nobody uses |
| **DPDP Rules 2025 Rule 6(1)(c)/(e) — access logs, one year** | `dpdpa.com` (a mirror, **not the gazette**), read 6 Dec 2026 for slice 099 | **My reading, unchanged: not engaged.** It concerns *access to* personal data by a third party, not a notice to the data principal about themselves. ⚠ **C-1 is still open and I am still not a lawyer.** Keeping nothing is the conservative side, so it blocks nothing |
| **Counsel, 21 Nov 2026 (relayed by Surbhi, unsigned paste): a manager-added time must be shown "on the monthly register or payslip"** | relayed 21 Nov 2026; not re-read by me | **Not discharged.** PRIV-5. D3 is a bell notice, which is neither. **⚠ C-3 open.** Part 2 is dormant, so nothing is live |
| **Counsel, 21 Nov 2026: attendance and wage records at least 5 years from the last entry (6-8 for tax/PF audits)** | relayed 21 Nov 2026 | **Met.** I filtered every write in the diff: no purge, delete or anonymise path reaches `Attendance`, `Attendance Request` or `Additional Salary` |
| **Counsel, 21 Nov 2026: "who asked, who approved, timestamps, the reason, the before and after values"** | relayed 21 Nov 2026 | **Met for what this slice does**, which is notices, not money. The decision-bearing record is the `Attendance Request` and the three release fields on `Attendance`, both untouched. The money half leaves with the arrear |
| **Code on Wages 2019 / next-month payment (brief Q8)** | ⚠ **C-2**, never answered | **No longer engaged by this slice.** Nothing writes money. C-2 moves to the arrear slice with R-1 |
| **CERT-In 2022 — 6-hour report, 180-day India-resident logs** | baseline §3, verified 24 Aug 2026 — **stale** | **Nothing new.** This slice adds no log pipeline. It does add a log line that writes nowhere (F2), which is a detection gap, not a residency one |
| **EU AI Act, GDPR** | baseline §4, 24 Aug 2026 — **stale** | **Not engaged.** No model, no profiling, no automated decision. Nothing here decides anything; the job reports a state a human created |
| **OWASP ASVS 5.0 L2** | baseline §5, adopted | **Met** for what the slice touches: authenticated POST, Guest refused (asserted against Frappe's own registry), no untrusted text into stored HTML (SEC-8), and an anchored allow-list on the one stored link (`notices.py:174-182`) |

**Compliance feature map rows this slice leans on:** none, which is the right answer. B4 (the
`ignore_permissions` CI counter) is the one that exists in practice — the `CEILINGS` register — and it
held at exactly 1. A2 (audit ledger), A6 (retention engine with legal hold) and F4 remain `?`, so
PRIV-6 rests on "no job added here touches those three doctypes", which I verified by reading the
diff rather than by trusting a control that does not exist. **R-5 is unchanged.**

---

## 6. Worries — not findings

Each of these I could not write as *this actor, in this state, calling this path, sees this data*.

1. **`Holiday List Assignment.assigned_to` is a Dynamic Link** whose target is chosen by
   `applicable_for` ("Employee" or "Company"), and `_holidays` filters `assigned_to in (employees +
   [company])` **without** filtering `applicable_for` (`held_reminders.py:179-181`). A Company whose
   `name` equalled an Employee `name` would collide. Frappe names those in different shapes
   (`HR-EMP-…` vs a company name), so I cannot write a real scenario. Cheap hardening exists
   (`employee_company` is a field on the doctype). **P4.**
2. **A User with Employee records in two companies.** `_put` and `_delete_rows` key on `for_user`,
   not on company. If one login can hold two Employee rows, then a company whose switch is off would
   delete the row the other company wrote, and two switched-on companies would overwrite each
   other's. **Nothing leaks either way — it is the same data subject in both.** I could **not check**
   whether `Employee.user_id` is unique: ERPNext is not in this repository and I found no copy on this
   Mac. One `grep '"unique"' erpnext/setup/doctype/employee/employee.json` in `hrlocal-bench` settles it.
3. **The notice arrives at 07:00 in whose time?** The engineer read `System Settings.time_zone` as
   empty (NULL) on their own test site and did not read dev's or production's. If a site's value is
   empty, 07:00 is not necessarily 07:00 IST. A pay notice landing at lunchtime is a tone matter, not a
   control. **DevOps OPS-25 owns it; I did not read dev or production.**
4. **An `employee_name` containing HTML** would reach the D3 `description` unescaped by the server
   (`held_reminders.py:218`). Safe today because nothing renders `description` (F4) and because
   `employee_name` is HR-set, not employee-set. The hostile-reason test puts HTML in the *reason*, so
   it would not catch this. If F4 is fixed by rendering, render it escaped.
5. **Reminders grow without bound** as held days accumulate, because the start date never moves. The
   engineer declared this as an intentional trade-off and I agree with the reasoning (a held day stays
   fixable for ever). If it becomes a cost, cap how many months the notice names — do not move the
   start date, which would silently stop telling people about real unpaid days.

---

## 7. Residual risk

| # | Risk | Accepted by | Date |
|---|---|---|---|
| **R-1** | ⚠ **C-3 is open.** At a company where slice 088's monthly register notice is off, a supervisor-filed, HR-approved time is disclosed **only** by the bell notice — which counsel's 21 Nov relay does not name, and which roughly half of DTC's people may never open. AC-45's payslip line is not built (decision D-4). **Part 2 is dormant** until a payroll day is typed, so nothing is live | **proposed to Surbhi — unaccepted.** My fail-closed position: do not type a payroll day at a company with the register notice off | — |
| **R-2** | The banner can say "N days from <earlier month> are still not paid" about days the person **cannot** fix, because `can_fix` was dropped (D-S2) and `held_months` applies no window and no fixability filter. The reminder does not have this problem; the banner does. This is the ALV-648 harm on a surface PRIV-8 does not reach | **proposed to Surbhi — unaccepted.** It follows from her own decision, so she should see the consequence named | — |
| **R-3** | **PRIV-7 is not met: there is no working detector.** We would learn of a crash from `frappe.log_error` and of nothing else. Until F2's one word lands, the first live run is unobserved | **proposed to Surbhi — unaccepted.** I recommend fixing it rather than accepting it: it is one word | — |
| **R-4** | **The deploy is the switch-on.** `bench migrate` turns the reminder on from 1 Dec 2026 at every company that holds odd-punch days, and the 07:00 cron sends the next morning, with no separate human act (`patches/v1_0/held_reminders_start_104.py:13-14`) | **Surbhi**, decision S-1, recorded in the spec. I am naming the mechanism, not reopening the decision | 11 Dec 2026 |
| **R-5** | No platform audit ledger, retention engine or `ignore_permissions` CI counter (map rows A2, A6, F4 all `?`), so the five-year wage-record rule rests on "no job added here touches those three doctypes" rather than on a control. I verified that by reading the diff | security engineer, carried from the baseline | 12 Dec 2026 |
| **R-6** | We keep no record that a person was reminded, so we cannot answer "nobody told me" — and neither can a worker prove we did not | **proposed to Surbhi — unaccepted.** My recommendation is still to accept it (`01c` §4.3). A count per company per month, no names, is the cheapest honest alternative and I would not build it until somebody asks | — |
| **R-7** | ⚠ **C-1** (my reading of DPDP Rule 6(1)(c)/(e)) and ⚠ **C-2** (next-month payment) are still unanswered by counsel. C-1 blocks nothing. **C-2 leaves this slice with the arrear** | counsel; Surbhi owns both questions | — |

**Carried out of this slice, unchanged and still true:** `payroll_slip._set_additional_salary` cannot
hold two arrears for one person in one month and references a rule set rather than the day
(`payroll_slip.py:233-239`, `:266`). SEC-9, SEC-10 and SEC-11 go with it. The arrear slice starts
there.

---

## 8. What I could not check, and the access I would need

| Not checked | What would settle it |
|---|---|
| **Whether any test passes or fails.** I ran nothing — a full run is live on `a104t-bench` / `test_site` | The run that is already in progress. My one prediction to check against it: `test_held_qa_104.TheCheck`-level AC-3 and AC-4 log-line assertions should **fail**. If they pass, F1 is wrong and I want to know first |
| `Notification Log` on **our** Frappe: `clear_old_logs(days=180)`, the `Administrator` early return in the query condition, and that `Alert` never emails | Three greps in `hrlocal-bench`. I read another project's checkout at `2a9a312aa4` instead, and say so at each use |
| Whether `Employee.user_id` is unique | One grep of `erpnext/setup/doctype/employee/employee.json` in `hrlocal-bench`. ERPNext is not in this repository |
| Whether any tenant has granted `submit` on `Attendance Request` to a non-HR role (F5's actor) | A read of dev's Custom DocPerm rows. I will not probe production |
| Whether DTC has slice 088's register notice on (⚠ C-3) | One look at the Company record on dev, or Surbhi's answer |
| `System Settings.time_zone` on dev and production | Same. DevOps OPS-25 |
| The job's timing, and anything on real DTC-shaped data | A dry run on a restored **copy**, per `REHEARSAL.md`. Not done; AC-70 is still open |

---

## 9. Subtract pass

I read this review back asking only what I could delete.

**Deleted:** a proposed rate limit on `held_months` (the call is one indexed read behind `_subject`,
which already refuses and logs — a limit would buy nothing and add a failure mode on a shop-floor
phone); a request for a `Notification Log` retention test beyond PRIV-6's (Frappe's 180 days is not a
control and I say so rather than testing it); a new DocType for F2's daily count (a daily integer is
not worth one, which is why F2's recommendation is one word); a separate requirement for the stale
supervisor row (it is F3, a one-line fix, not a new SEC item); and a long section on cross-tenant
isolation, which is settled by one site per tenant and did not need a page.

**Kept deliberately:** F5, even though no login reaches it out of the box, because the codebase
already refuses that exact shape one function away and the asymmetry will be read as intent later.

I added no requirement. `01c` has nineteen; this review adds none and marks three not applicable.
