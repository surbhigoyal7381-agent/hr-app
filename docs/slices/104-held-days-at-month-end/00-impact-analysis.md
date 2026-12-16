---
slice: 104-held-days-at-month-end
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-11
status: draft - for Surbhi's approval. NO CODE HAS BEEN WRITTEN.
risk-tier: 1 (messages to named people about their pay; who sees what; Company settings)
scope: FINAL SCOPE of 11 Dec 2026 - Parts 0b, 1, 2, 3 and 4-lite. The arrear is OUT.
---

# 104 Held days at month end: impact analysis and strategy

> ## ✅ STRATEGY DECISIONS — Surbhi, 11 Dec 2026
>
> | # | Decision | Consequence to build |
> |---|---|---|
> | **S-1** | **The reminder starts from 1 December 2026**, not the switch-on date | The patch sets `alvoraa_reminders_from = 2026-12-01` where held days are on. All 241 December held days are picked up. Day one reaches roughly 90 people about days they did not know about — **the first-sight line (D2) is what makes that fair, so it must ship in the same push as the reminder.** AC-42 must be rewritten: it currently asserts 0 rows for days before the start date, which was the old default |
> | **S-2** | **Part 0b ships with no off switch. Surbhi accepts the NFR exception**, recorded in her name, 11 Dec 2026 | OPS-52a / OPS-63 are closed as an accepted exception, not a gap. Rollback is a redeploy of the previous tag, about 7 minutes. **The condition that makes it acceptable is that a failed check shows grey and never a false green** — if that stops being true, the exception stops being valid |
> | **S-3** | **The supervisor close line is built as the spec defines it, not as drawn.** The prototype's "1 with HR, 4 with a supervisor, 6 not sent" split is not derivable from the data | AC-46 / AC-47 as written. **The prototype is now wrong and must be redrawn (prototype-v2)** so the screen on file matches what ships. Send it back to the designer; do not leave a drawn screen we cannot deliver |
>
> **Also taken, with both agents and me agreeing:** `can_fix` is dropped from the cross-month check (D-S2) —
> no screen uses it and it costs three extra reads.
>
> **Still unanswered and gating Part 2 going live only: the December payroll run date.** Part 2 is built
> dormant; typing a day into `Payroll Runs On Day` switches it on, which is a configuration step needing
> Surbhi's word, not a deploy.

I recommend. Surbhi decides. I wrote no code, ran no bench command that changes anything, pushed nothing and deployed nothing.

**What I read, and where.**
Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, built on `76b40563e`.
Documents read in full: the three boxes at the top of the brief, the spec and the DevOps file (FINAL SCOPE, PREMISE UPDATE 2, PREMISE CORRECTION), then the brief to section 7, spec sections 0 to 14 and 17 to 20 (all 71 ACs), `01c` (all of it), `07-devops-inputs.md` sections 1 to 3, and `01b` sections 1 to 7.
Not read line by line: the prototype's HTML (I read `01b`, which describes every screen in it) and brief sections 9 to 16.
Source read this session: `held_day.py`, `held_team.py`, `notices.py`, `attendance_correction.py` (`_employee_for`, `_scope_conditions`, `_subject`, `month`, `_held_flags`, `_totals`, `raise_for_report`), `payroll_slip.py`, `payroll_month.py`, `punch_fix.py:676-700`, `hooks.py` (scheduler, doc_events, patches), `portal.js` (banner, notice rows and sheet, `acLoad`, `gpFetch`, the `?held=team` listener, the bulk bar), `hrms/hrms/utils/holiday_list.py`.
**Frappe source** was read in the running container `a175-bench` (another session's bench; I only ran `cat` and `grep` in it): frappe `v16.35.0`, git `012667b`. The spec quotes `988e54f` from `hrlocal-bench`, which is not running now. Every Frappe fact below names the file I read it in. **Not checked:** production Frappe (the coordinator did that), DTC data, the running portal, any measured timing. Every number marked *estimate* is arithmetic from the code shape, not a measurement.

**What came in from others.** `origin/dev` is 23 commits ahead of my base (`c4acd35b5`), all slice 174 (loan opening balances): 30 files. The only shared files it touches that I will also touch is `portal.js` (hunks at lines 15285-15470, the advance screens; my regions are 5700-6600, 9310-9400, 18404, 19950-20290, so no overlap by line) and `hr_api.py` (one hunk, I do not touch it). I read the hunk positions, **not the diff content**; I will read it in full when I rebase before building. The work board `.claude/work-in-progress.md` has no row for 104. Slice 175 (`175-loan-one-click-payout`) has uncommitted edits in `portal.js`. I did not check which lines.

---

## 0. Bad news first: seven things in the spec I believe are wrong or cannot be built as written

Each has a default. None is built until Surbhi says.

| # | Problem | Why it matters | My default |
|---|---|---|---|
| **S1** | **The reminder's start date throws away December.** Spec section 5.1 sets `alvoraa_reminders_from` to *the migrate date*, and AC-42 says no row for any day before it. DTC's 241 December held days are all dated 1 to 10 Dec, so a migrate on, say, 14 Dec **silently excludes every day Part 1 exists to rescue.** This contradicts PREMISE UPDATE 2. | The urgent part would reach nobody for the days that are already unpaid. | The one-time patch sets the date to **1 Dec 2026** (first month paid in Alvora), written as a plain date in the patch. When someone later ticks the switch off and on, the server sets it to **the 1st of that month**, not today. Surbhi confirms the date (this is her C-4 decision, and it also decides whether about 100 to 200 people get a first notice on one morning). November's days are still shown by Part 0b. |
| **S2** | **`can_fix` in the check (AC-1) has no screen that uses it.** The banner sentences use only the count and the oldest month (AC-9, AC-11). It is also the expensive half: it needs three more reads (waiting requests, leave, scans). | Cost and surface for nothing. | **Do not build `can_fix`.** The check returns `months: [{year, month, unpaid}]` and `oldest`. If Surbhi wants **Show** to skip months where everything is already with HR, it comes back. |
| **S3** | **"Unpaid" for an earlier month must equal what the screen behind Show will say.** The month screen counts every Held row, holiday or not (`_held_flags` sets `state = "held"` for any Held row, `attendance_correction.py:1046`; `_totals` counts that, :1076). `held_dates` takes holidays off. If the check took holidays off, the banner could say 3 and the month could say 4. | A person taps Show and the numbers disagree. | The check counts Held rows exactly as `_totals` does, holidays included. The reminder (Part 1) counts only days the person can fix, as specified. So the banner (not paid) and the notice (needs you) can differ by design. **I flag that the two sentences may read as a mismatch to a worker; Surbhi or the designer decides if the notice says "need a time from you" instead of "not paid yet" (AC-19).** I have not changed the AC. |
| **S4** | **Three ACs contradict the DevOps rows they came from.** (a) AC-21 says the row is *renewed every morning*; AC-22/OPS-38 say *write only on change*. Both cannot be true across days. (b) AC-29 says an off switch means *no statement beyond one read*; AC-40 says the rows are *deleted once*. (c) AC-30/OPS-31 say *the same number of statements for 20 and 200 people*; one scan read for 200 people is a very large read. | Tests written to the letter will fail or force a bad design. | (a) "Only on change" means **inside one day**: a second run the same day writes nothing. Across days every person with a held day gets exactly one `UPDATE` (renewal), about 200 a day at DTC (*estimate*). (b) An off company costs two reads and a delete that usually matches nothing. (c) Scans are read in batches of 100 people, so statements rise with `ceil(people / 100)` and with the number of holiday lists, not with each person. |
| **S5** | **The job tells people about days a supervisor's list would not.** Part 2's strip says "N people, M days need a time from you" (AC-36); the job writes the same numbers into the supervisor's notice (AC-34). Today `held_team.held_days` does not drop days whose scans already pair (the page just hides the button, `hdlPairs`, `portal.js:19817` and :19829). Two code paths would give two numbers. | Strip and bell disagree. | **One helper** decides which days a person can fix. The job and `held_days` both call it. A parity test runs it against `held_day.paired_already` and `held_day._holidays` on seeded data. |
| **S6** | **Part 2 has holes the spec does not cover.** (a) Whether the tenant lets managers file at all: `ac.manager_on_behalf_on()` (`attendance_correction.py:1590`) can be off, and then `send_held` refuses everybody; the notice would still say "N people need a time from you". (b) The list shows only the last 92 days (`held_team.PERIOD_DAYS`); the notice must use the same window. (c) A person with days in two months that straddle the hand-over date (one month handed over, one not) has no sentence. (d) A supervisor with reports in two companies would have the row overwritten by each company's run. (e) Which company's cap governs a send that names people from two companies (AC-37 says "the subject's company"). | Each one makes a sentence false or a rule undefined. | (a) Job reads `manager_on_behalf_on()` once per run; off = no hand-over. (b) Same 92 days. (c) The employee's own row lists only days **not yet handed over** with the date; if none are left, the AC-20 sentence. (d) Known gap, accepted: not checked whether DTC has cross-company reporting lines. (e) The **manager's own company** governs the whole send, read once before the loop. |
| **S7** | **AC-45(b), the payslip line, is not drawn and cannot be met in code today.** Counsel's 21 Nov condition says "register or payslip". At DTC the register is off (`alvoraa_print_change_notices = 0`) and there are no payslips yet. | The bell notice (D3) is the only disclosure, and the spec says so itself. | Build D3 (AC-43, AC-44). Write AC-45(a) (the register already includes a manager-filed time, `register_notice.py:244-247`, not re-read by me). **Skip AC-45(b)** with the reason `awaiting decision D-4`. Decision 13 (switch the register on at DTC) is a configuration act, not code, and has two preconditions in the spec. |

**Smaller things I found**

- **The 4-lite line numbers in the brief are off.** `_held_note` is `payroll_slip.py:459-464` (the def is at :459, the Arrear sentence at :463), not 463-469. `payroll_month.py:209` is right.
- **Two more places still promise an Arrear in a comment, and neither is on a screen:** `payroll_month.py:26` and `payroll_rules.py:355`. I will **not** touch them (not asked). Surbhi may say yes.
- **No employee-facing string in `portal.js` promises an Arrear.** I grepped `Arrear` across `.py`, `.js`, `.html` under `alvoraa_portal`: the only hits outside tests are the two strings above and those two comments. `portal.js:7734` and `:14523` already say "HR will tell you how it is paid".
- **No existing test pins either string** (`grep` found none), so rewording breaks nothing, and a new pin test is needed so a bad merge cannot bring the false sentence back.
- **The held-list strip and the notice need the same "which payroll day" rule.** The spec leaves the meaning of *Payroll Runs On Day* as "the day of the **next** month". If DTC pays a month's salary inside the same month (a cutoff on the 26th, say), the field cannot say so. That is O-1/O-2, and it is **Surbhi's** to answer before Part 2 goes live. It does not stop the build.
- **`ALV-651` ("scans never pair", AC-23(f), O-9) has no definition.** I will not invent one. Part 1 will therefore remind some people about days they cannot fix. The kill criterion in the brief (one report switches Part 1 off) stands, and the Company switch is how.
- **AC-11 does not say what happens when HR or a manager picks a different person.** The check is per person, so it must run again for the new person. I add that to the call-count rule.

**Spec ACs that need editing because the arrear left** (the arrear mentions outside AC-52 to AC-66, counted by grep): AC-28, 39, 41, 42, 48, 50, 51, 70, 71, and AC-49. **56 ACs remain by number** (1 to 51 and 67 to 71). AC-48's "slip final" sentences and AC-50/51 are replaced by the one true 4-lite wording below.

---

## 1. The rung of the ladder, per part

| Part | Rung | Cheaper rungs rejected, and why |
|---|---|---|
| **0b** check + banner | **4. New code**: one whitelisted read in `attendance_correction.py`, plus a banner change in `portal.js` | *Already there*: `month()` returns one month only (that is the defect). *Configuration*: nothing to configure. *Add a key to `month()` or `get_time`*: rejected, see decision D-1 below |
| **1** reminder | **4. New code** (one new module, one cron line, one `notices.py` kind, one `after_insert` hook) + **3. Customisation** (2 Company fields) | *Frappe `Notification` doctype + email*: rejected, email reaches 6 of 496 and is muted. *Reminder DocType*: rejected, it would keep the history the security file refuses (PRIV-6). *Reuse the announcement path*: it sends email (`announcements._email`) and is for people, not rules |
| **2** hand-over | **4. New code**, small: one date rule, one supervisor row from the **same job**, one strip number, one employee notice at filing | The list, `send_held`, `?held=team` and `hdlBanner` exist and are reused unchanged |
| **3** cap | **3. Customisation**: one Custom Field, read on the server | Two literals today (`held_team.py:33-34`, `portal.js:20065`, `:19953`, `:19990`) |
| **4-lite** | **4. New code, two strings** | Nothing cheaper than editing two sentences |

**No new DocType, no new app, no new page, no new dependency, no new web address.** Three Company Custom Fields (cap, payroll day, reminder switch) plus the **start date** the spec calls `alvoraa_reminders_from` (so the Company gains **four** fields, not three: the user's list of three counts the visible settings; the date is the server-owned fourth. I keep it because C-4 and S1 cannot be met without a stored date. Surbhi can overrule).

Names proposed, each grepped for clashes in `alvoraa_portal` and `hrms/hrms` (0 hits each): `alvoraa_bulk_send_max`, `alvoraa_payroll_day`, `alvoraa_send_held_reminders`, `alvoraa_reminders_from`, `held_months` (the check), `held_reminders.py` (the job module).

---

## 2. Cross-module reach, with callers

I edit only `alvoraa_portal`. **No `hrms`, `erpnext` or `alvoraa_goals` file is edited.** `grep` for `held_day|held_team|notices_feed|NOTICE_DOCTYPES|Notification Log` in `alvoraa_goals`: one file, `review_items.py`, and the hits are the English word "held" in a different sense. Not related.

Frappe objects touched: `Notification Log` (rows written and renewed, type `Alert`), `Scheduled Job Type` (one new row from the cron line), `Company` (4 Custom Fields), `Attendance Request` (one new `after_insert` entry in `doc_events`).

Counts are `grep -rn` over `alvoraa_portal` and `hrms/hrms`, `.py/.js/.html`, run today.

| Function or constant I change | What changes | Callers / references found |
|---|---|---|
| `notices.notices_feed` | pin order; a new kind; a new `kind` and a `link`; held rows counted from the list already read | production: `portal.js` (8 references, all the Home card, bell, "See all", notifications page). Tests: 6 files (`test_notices_076.py` has 26 references and owns the 14-statement ceiling) |
| `notices.NOTICE_DOCTYPES`, `OWN_COPY` | add the new kind | `NOTICE_DOCTYPES`: `notices.py` (4), a comment in `data_review.py:1101`, `test_notices_076.py` (6). `OWN_COPY`: `notices.py` (5) |
| `notices.mark_all_seen` | the new kind must be **carved out** of the bulk clause and cleared by marker, as `ADVANCE` already is | `portal.js` (1 call site), tests |
| `held_team.send_held`, `send_bulk` | read the company cap on the server | `send_held`: `portal.js` (3), `held_team.py` (5), 4 test files. `send_bulk`: `portal.js` (2), `held_team.py` (5), 4 test files |
| `held_team.MAX_ROWS` (50), `BULK_MAX_ROWS` (20) | `MAX_ROWS` stays 50 as page length; `BULK_MAX_ROWS` is replaced by the field | `held_team.py` (9 and 3), 3 test files assert them |
| `held_team.held_days` | one new answer key (the cap) and the strip numbers | `portal.js` (3), tests |
| `portal.js` `BK_MAX` and `slice(0, 50)` | replaced by the server's number | `BK_MAX`: 6 references, all in the one bulk-bar block (:20065, :20263-20289). `slice(0, 50)`: 2 (:19953, :19990) |
| `attendance_correction.raise_for_report` | one call at the end: tell the employee when a manager adds a time | **real callers: 2 in `held_team.py` (:296, :484) and 3 in `portal.js` (:6966, :7874, :19649)**, plus the whitelisted entry itself |
| `held_day.FIELDS`, `COMPANY_SETTINGS`, `guard_company_settings` | append fields; add the guard and range checks | `FIELDS`: read by `after_migrate` only. `guard_company_settings`: `hooks.py:539` (Company validate), `test_held_day_085.py` (1), `test_attendance_proof_103.py` (2) |
| `payroll_slip._held_note` | one sentence | `payroll_slip.py` (the def and one call, :380) |
| `payroll_month.summarise_month` | one note string | `payroll_slip.py` (4), 9 test files. **Signature unchanged** |
| `hooks.py` | one cron line `"0 7 * * *"` (no clash: the existing keys are `30 6`, `*/5`, `* * * * *`, `0 9`); one `after_insert` under `Attendance Request` (it has none today) | hot file |
| `patches.txt` | one line at the end | hot file |
| `acHeldBanner`, `acLoad` and 8 post-fix `await acLoad()` sites, `ntRowHtml`, `ntOpenOne`, the `?held=` listener | banner states; a stale flag; pinned held row; a sheet body; one more exact link value | `acLoad()` has 14 call sites in `portal.js`; I touch the ones that follow a fix (6969, 6985, 7110, 7158, 7163, 7676, 7885, 7938) |

New: `held_reminders.py` (the job and the shared "which days can this person fix" helper), `patches/v1_0/<name>.py`, tests.

---

## 3. Personas and HRMS domains

| Persona | What changes |
|---|---|
| **CXO** | **Nothing.** No screen, no number, no notice. (Confirmed against the spec's matrix, section 6.) |
| **HR Manager** | Three settings and the date in the Company form (Desk). The existing `heldall` list gets one line of counts (see decision D-6: it is in the brief's table for Part 2 but not in the final-scope table; I build it last and it can be cut). HR still approves exactly as today. Two slip/month notes stop promising an Arrear and stop saying "manager confirms". **No amounts, no names in any new surface** |
| **Employee** | Banner that names earlier months (and goes grey, not green, when the check fails). One notice in the bell and in Home, renewed each morning. A notice when a supervisor adds a time. No email, no amount, no supervisor name on the glance row |
| **Supervisor** | One counts-only notice at hand-over, one strip line on the held list they already use, a bulk cap that is the company's number. Direct reports only |
| **Frontline worker with no laptop** | Phone only: every employee sentence is short, dates only |

HRMS domains: **attendance** (read of Held rows; no write to Attendance), **payroll** (two comment sentences only; **nothing writes money**), **org structure** (`reports_to` read to find supervisors), **leaves** (read: an approved leave covering a day silences the reminder). Standard Frappe HR already does none of this: no reminder, no cross-month count.

---

## 4. The proposed approach, part by part

### Part 0b: the earlier-month check and the banner

**Decision D-1 (asked): a new whitelisted call, not a key in an existing payload.**
`attendance_correction.held_months(employee=None)`, `@frappe.whitelist(methods=["POST"])`, in the same file as `month()`, called as `acApi("held_months", ...)` (`acApi` prefixes `alvoraa_portal.attendance_correction.`, `portal.js:5654`; `gpFetch` sends POST whenever args are passed, `portal.js:20790`).
Why a separate call and not a key in `month()`:
1. `month()` runs on every arrow tap; the answer does not change with the month on screen (DevOps OPS-34: one call on open, one after a fix, zero on arrows).
2. State D (grey) needs the check to fail on its own while the calendar still draws. Inside `month()` a failure takes the calendar with it.
3. 01c SEC-2: a key in `get_time` would break `time_api`'s section-5 rule and fail the existing `SUBJECT_KEYS` test. I do **not** touch `get_time` or `time_api` at all.
Cost of the choice: one more request (about 1 KB, in parallel with `month()`).

**What it does.** `_subject(employee)` first (the one scope gate; the check has **no scope logic of its own**, SEC-1). Then **one** `frappe.get_list("Attendance", ...)` for the subject's Held rows (`docstatus = 1`, `status = "Held"`, no look-back limit, `attendance_date` only), counted by year and month in Python. `get_list` (not `get_all`) so the caller's permission applies exactly as `month()` does (`attendance_correction.py:556`), which keeps the two numbers equal (S3). Returns `(me, is_self, months, oldest, error)` where `months = [{year, month, unpaid}]` oldest first. It never returns money, a day list, a time, a device id or a reason.
**Cost:** `_subject`'s own lookups plus **1** statement, flat for 1 month or 12 (with `can_fix` dropped, S2). The spec says "about 4"; with `can_fix` it would be about 8. *Estimate; not timed.* Failure: a raised error, never `0`, never an empty list.

**Client.** `acState.held` holds `{employee, answer, stale}`. The check runs on: panel open, a change of subject (the picker), and after any fix, send, withdraw or release (the 8 post-fix `acLoad()` sites set `stale`). **Not** on a month arrow. Banner states A to D as drawn: tick only when the check says every month is clear; grey and **Try again** when the check errored or timed out (15 s, `gpFetch`); a skeleton, never green, while it is in flight. `acHeldOn` also becomes true when the check finds Held days, so an earlier-month banner still shows at a company that has since switched holding off. **Show** sets `acState.year/month` to `oldest` and calls `acLoad()`. The first-sight line (D2) is device-only (`localStorage`); no server write.

### Part 1: the daily reminder (the urgent part)

**One cron line, one module, one row per person.**

1. **Trigger.** `hooks.py` `cron` key `"0 7 * * *"` → `held_reminders.enqueue_daily`. It only lists the Companies and enqueues `run_company(company)` to `long`, `job_id = "held-reminders::<company>"`, `deduplicate=True`, `timeout=900` (the pattern `data_review.enqueue_morning_checks` uses, `data_review.py:233-235`). **Arguments: the company name only** (OPS-30). Cron runs on the `default` queue, so it must not do the work itself.
   - **Time zone: not checked.** Frappe compares the cron string against `now_datetime()`, which is the **System Settings** zone (`scheduled_job_type.py`, read in `a175-bench`). The engineer reads that value on the local bench and writes it in the notes (OPS-25). I cannot say 07:00 is India time until that is read.
2. **Per company.** Re-read the switch with `frappe.db.get_value` (fresh, not the cached doc) before the first chunk and before **every** chunk. Off, or `alvoraa_hold_odd_punch_days` off → delete that company's reminder rows (by marker, by the company's users), then stop.
3. **Which days count: one helper, batched, no per-person holiday lookup (D-2, asked).** For the whole company, in this order, each a single statement per batch of 100 people unless said:
   - Held rows on or after `alvoraa_reminders_from`, `docstatus 1`, in the company (1 statement).
   - The people: Active employees with a `user_id` and their `reports_to` (1 statement per batch).
   - **Holidays by distinct list, not by person.** One read of `Holiday List Assignment` for the batch's employees plus the company (the same table `hrms.utils.holiday_list.get_assigned_holiday_list` reads, `from_date <= today`, `docstatus 1`, newest wins, `holiday_list.py:119-130`), then the person's list is resolved in Python and `hrms.utils.holiday_list.get_holiday_dates_between` is called **once per distinct list** over the whole date range. `held_day._holidays` calls `get_holiday_list_for_employee` per employee (about 2 to 3 statements each) and is **not** called. A parity test asserts the two give the same dates on seeded people across two lists.
   - Waiting requests (one batch; the same filter as `held_team._open_filters`, `held_team.py:51`), approved leave overlapping the range (one batch), and scans: one `Employee Checkin` read for the batch using `aside_filter()`, then `shift_day` and `fold_repeat_scans`, the same rule `held_team._shaped` and `held_day._day_logs` use (`held_team.py:102-130`, `held_day.py:336-362`). A day whose counted scans are `>= 2` and even is **paired** (`held_day.paired_already`, :517) and is dropped. A parity test runs the batch against `paired_already` row by row.
   - Estimate for DTC: about 25 reads and one write per person with days, per run. **Not measured.** The DevOps bar is under 60 s (M3).
4. **Text.** Fixed templates only; dates only; formatted on the server (AC-19, AC-20, AC-24, AC-25). The sheet's two-line body is stored in the row's own `description` field (Frappe v16's in-app body, `notification_log.json`) so the words stay on the server; `notices_feed` returns it only for this kind.
5. **Rows: renewed in place, and `creation` is reset (D-3, asked).**
   - Identity: `for_user` + `document_type` + a **fixed marker** in `document_name`. In Frappe v16.35.0 `document_name` is a plain Data field (not a dynamic link), so a marker such as `held-days-employee` needs no real document behind it (`notification_log.json`, read). `document_type` is a Link to DocType and must be a real one: I propose `Attendance Request`. **Not `Employee`** (DTC has 902 unread Desk rows of that type; `notices.py:43-45`) and **not `ToDo`**.
   - Renewal is `frappe.db.set_value("Notification Log", name, {subject, title, description, read: 0, creation: now, modified: now}, update_modified=False)`. `set_value` takes a dict and writes any column (`database.py:934-1001`, read), so resetting `creation` works. **The test re-reads the row** and asserts `creation` moved (AC-21). Why reset it: `notices_feed` orders by `creation` and the Home card prints "Today" from it. A renewed row with an old `creation` would read "21 days ago" and sink below newer notices. Resetting also keeps the row inside Frappe's `clear_old_logs(days=180)` window (`notification_log.py:71`, read), and inside the feed's `READ_CAP = 100` newest rows.
   - Alternative I rejected: delete and re-insert each morning. It would also give a true `creation`, but it fires Frappe's insert hooks and the realtime event, doubles the writes, and changes the row name under a sheet that is open. In-place is what the spec and DevOps ask for.
   - Same-day second run writes **0** (the test: unchanged `modified` on every row). The row is deleted when nothing is left, when the person leaves or goes on leave over every fixable day, or when the company switches off.
   - Duplicate rows (a race, a hand edit): the run keeps the newest and deletes the rest.
6. **Notice feed.** `notices.py` gets a held kind: added to `NOTICE_DOCTYPES` and `OWN_COPY`; recognised by **type `Alert` and the marker** (the way `ADVANCE` is recognised by words, `notices.py:168-170`); a `kind: "held"` in `items`; `link` built on the server from a constant, never from the row; pinned **after announcements** (D-12 default: `shown.sort` key becomes announcements, then held, then the rest, `notices.py:130`); and **`mark_all_seen` must not clear Desk's own `Attendance Request` rows**: it is carved out of the bulk clause and cleared by marker, exactly as `ADVANCE` is (`notices.py:243-249`). Unread held rows are counted **from the list already read** (zero new statements; they are renewed daily so they are always among the newest 100). The existing 14-statement test is the guard; **I have not run it, so I do not know today's margin.** The first thing I run after approval is that test, on its own, unchanged.
7. **"Open it".** For the employee: `/hrms-employee?held=me`, a second exact value in the existing `?held=` listener (`portal.js:18410`, which accepts only `team` today). The listener opens Attendance, awaits the check, and sets the month to `oldest` before the first `month()` call, so no month is loaded and thrown away. The month is **not baked into the row**, so it is never stale. For the supervisor: the existing `?held=team`.
8. **Same-request refresh (AC-27).** One new `after_insert` entry under `Attendance Request` in `hooks.py`: it returns on its first line unless the request is for a held day (`alvoraa_for_held_day`, which `punch_fix.validate` sets before insert, `punch_fix.py:485-498`), then recomputes **that one person's** row and rewrites or deletes it, inside its own savepoint with a `try`; a failure is logged by **row** and never blocks the filing. `send_held`/`send_bulk` also recompute the **supervisor's** row once at the end. After HR **approves**, the row is not refreshed until 07:00 next day: a count that only shrinks, and I accept it (intentional trade-off; stated here so nobody finds it later).
9. **Email.** None. Rows are type `Alert` (`frappe/hooks.py:82` `notification_skip_email_types = ["Alert"]`, and `notification_settings.py:83-84` returns False for it, both read in `a175-bench`). The new module contains no `sendmail`. The email test has its positive control first (OPS-37).
10. **No history of who was reminded.** One row per person; no log of names (PRIV-6). The daily log line is counts only: `written N, renewed N, deleted N, failed N, skipped N`.

### Part 2: hand-over to the supervisor

- **Date rule.** `hand_over(day) = first_of(month_of(day) + 1) with its day set to Payroll Runs On Day, minus 5 days`, done with `frappe.utils.add_months` and `add_days`, never by subtracting from a day number (AC-33). Empty or outside 1 to 28 = no hand-over anywhere: no supervisor row, no strip, no date in any sentence.
- **Same job, same pass.** The supervisor's row is one per supervisor, counts only: people and days (AC-34), built from the same helper and the same 92-day window as `held_days`. A person with no `reports_to`, or whose supervisor is not an Active employee with a login, or where `manager_on_behalf_on()` is off, goes to **HR's list** ("No supervisor on the portal", AC-35).
- **`send_held` and the held list** are unchanged except the cap (Part 3) and the strip number. The time field stays empty; nothing is pre-filled.
- **D3, telling the employee (AC-43, AC-44).** At the **end of `attendance_correction.raise_for_report`**, after `doc.insert()`, only when the filer is not the employee and a time was sent (`held` is non-empty). **One place, five call sites covered** (`held_team.py:296`, `:484`, `portal.js:6966`, `:7874`, `:19649`). The row's `document_name` is the request's name, so a missing one can be found. It is written in its own savepoint: if it fails, the request stays filed and one log line names the request. **The morning job repairs it**: it looks at requests created in the last 3 days that have a manager-added time and no row, using the same "manager, not HR" test `punch_fix` uses (`held_day._filed_by_hr`, `held_day.py:230`). The repair is the weakest piece (about 25 lines and 2 reads a day). PRIV-4 requires it, so I keep it; Surbhi can instead accept log-only.
- **HR close line (AC-46, AC-47).** One counts-only line on the existing `heldall` view, three disjoint buckets with the D-6 default. Built **last**; see decision D-6.

**Payroll date is O-2 and is not known.** What can be built without it: everything above. The date function, the supervisor row, the strip and the employee text variants all sit behind "Payroll Runs On Day is empty = off". **Part 2 goes live the moment someone types the number into the Company form**, which is a tenant-configuration act (a dev- or production-stage action needing Surbhi's word, `CLAUDE.md` section 1), not a deploy. Part 1 works today without it: its sentences simply lose the words "by 3 Dec".

### Part 3: the per-company cap

`alvoraa_bulk_send_max`, Int, default 20, refused outside 1 to 50 by field name, range and value, with the exact sentences of AC-38; empty or 0 is read as 20 on the server (**0 is not "no limit"**). Read with `frappe.db.get_value` from the **manager's** company, once, **before** the row loop, in both `send_held` and `send_bulk`. The client gets the number in the `held_days` and `bulk_days` answers and only draws with it. `MAX_ROWS = 50` stays as the page length.
**Visible change to flag (O-5):** the held-list send drops from 50 to 20 rows for every company at the default, because both sends now read one number. That matches 01c SEC-5 and the prototype; it is Surbhi's 4 Dec cut applied one send further than she applied it. She may prefer a default of 50 for the held list. Default taken: both, as the spec says.

### Part 4-lite: the two strings

Both are HR-facing (the slip's Comment and the month note). Proposed words, **needing Surbhi's yes**, and each true as read from `refresh_draft_slip` (a draft slip is re-saved and re-priced, a final slip is not changed, `held_day.py:599-623`) and from `punch_fix.py:686-691` (HR decides):
- `payroll_slip._held_note`: *"{0} day(s) with a missing punch are held and are NOT in these paid days. A held day is paid only after HR approves the missing time. If HR approves it while this slip is a draft, the slip is re-priced and the day is paid. If HR approves it after this slip is final, nothing is added to any later slip: HR pays it by hand."*
- `payroll_month.py:207-210`: *"{0} day(s) held for a missing check-out. Neither paid nor deducted here; HR must approve the missing time before a day is paid. A day approved after the slip is final is not added to a later slip."*
One edit fixes both wrongs ("Arrear" and "a manager confirms"). **Pin test per string:** neither contains `Arrear` or `manager`, and each says HR.

---

## 5. Technical architecture (plain words)

New pieces are marked NEW, changed ones CHANGED. A star with a number marks a **guard**: a check that runs on the server. They are explained in the table under the picture.

```mermaid
flowchart LR
  subgraph People["People"]
    EMP["Employee on a phone"]
    SUP["Supervisor"]
    HR["HR (Desk and portal)"]
  end

  subgraph Screens["Screens in the browser"]
    BAN["CHANGED Attendance banner: earlier months, Show, grey when unsure"]
    HOME["CHANGED Home notices card and bell: one pinned held-days row"]
    LIST["CHANGED Held list for supervisors: strip line, cap from server"]
    FORM["CHANGED Company form in Desk: 4 new settings"]
  end

  subgraph Server["Server (alvoraa_portal)"]
    CHK["NEW held_months: how many unpaid days in each month"]
    G1{{"G1 signed in, POST only"}}
    G2{{"G2 only people the caller may open"}}
    G3{{"G3 answer holds counts only"}}
    FEED["CHANGED notices_feed"]
    G4{{"G4 own rows only, own marker, link built on server"}}
    CRON["NEW cron 07:00 India time: only lists companies and queues work"]
    JOB["NEW morning job per company on the long queue"]
    G5{{"G5 switch read first and before every batch of 100"}}
    G6{{"G6 skip leavers, no login, leave, holiday, scans that pair, request waiting"}}
    G7{{"G7 no email, counts-only log, one failure does not stop the rest"}}
    SEND["CHANGED send_held and send_bulk"]
    G8{{"G8 cap read from Company on server, direct reports only"}}
    DOOR["CHANGED raise_for_report: manager files a time"]
    G9{{"G9 tells the employee, cannot undo the filing"}}
    HOOK["NEW after-filing hook: refresh that one person's row"]
    GUARD["CHANGED Company settings guard"]
    G10{{"G10 only HR Manager of the company or System Manager; start date owned by server"}}
    SLIP["CHANGED two HR sentences: slip comment and month note"]
  end

  subgraph Data["Stored data"]
    ATT[("Attendance: Held days (read only here)")]
    REQ[("Attendance Request")]
    LOG[("Notification Log: one row per person")]
    CO[("Company: cap, payroll day, reminder switch, start date")]
  end

  EMP --> BAN
  EMP --> HOME
  SUP --> LIST
  SUP --> HOME
  HR --> FORM
  BAN --> G1 --> G2 --> CHK --> G3
  CHK --> ATT
  HOME --> FEED --> G4 --> LOG
  CRON --> JOB
  JOB --> G5 --> G6 --> G7
  G6 --> ATT
  G7 --> LOG
  JOB --> CO
  LIST --> SEND --> G8 --> REQ
  SUP --> DOOR --> G9 --> LOG
  DOOR --> REQ
  REQ --> HOOK --> LOG
  FORM --> GUARD --> G10 --> CO
  SLIP -.->|words only, no money written| ATT
```

| Guard | What it stops | Where it sits (file) | Already there or new |
|---|---|---|---|
| **G1** | A guest, or a GET, asking for anyone's count | `@frappe.whitelist(methods=["POST"])` on `held_months` | new |
| **G2** | An employee reading a colleague, a manager reading a non-report, store HR with no company reading anybody, a leaver with a live login reading anything. Refusals are logged (`SEC-17`) | `attendance_correction._subject` and `_scope_conditions` (:283, :340, :406) | **existing**, reused, no scope logic of its own |
| **G3** | Money, day lists, times, device ids, reasons leaving the check | a declared key tuple asserted by a test | new |
| **G4** | One person reading another's notices; Desk's own rows being shown or cleared as ours; a link chosen by the client | `notices_feed` (`for_user` pinned by Frappe's own query condition, `notification_log.py:53-60`), the marker test, a server-built link, the `mark_all_seen` carve-out | partly existing, partly new |
| **G5** | A switched-off company still getting messages; a long run ignoring a late switch-off | `held_reminders.run_company`, `frappe.db.get_value` before each batch | new |
| **G6** | A reminder about a day the person cannot fix, or to someone who left | the shared helper | new |
| **G7** | Email; names in logs or job arguments; one bad record stopping everyone | rows are type `Alert`; arguments = company name; counts-only log; per-person `try` | new |
| **G8** | Sending more people than the company allows; a manager acting for a non-report | cap read on the server before the loop; `held_team._team()` (direct reports, :42) and `send_held`'s per-row check (:194; `send_bulk` has its own at :422) | cap new; team check **existing** |
| **G9** | A failed notice undoing a legitimate request | own savepoint and `try` around the one `insert` | new |
| **G10** | An employee or a non-HR user changing the settings; a client changing the start date | `held_day.guard_company_settings` extended (the validate hook already runs on every door, :147-181) | extended |

---

## 6. The seven non-functional dimensions

Numbers are *estimates* unless stated; **none is measured** (I did not run a timing).

| Dimension | Verdict | Detail, and what I do about anything that gets worse |
|---|---|---|
| **Performance** | **Slightly degrades** | Attendance panel: +1 request in parallel with `month()` (1 query plus `_subject`; under 1 KB). Home: **+0** statements (held rows counted from the list already read). `held_days`: +about 4 statements only when a payroll day is set (the manager's team scans). Morning job: about 25 reads and about 200 writes a day at DTC, in the background. **Measures before I call it done:** M1 (check, 20 calls, p50/p95, bar 500 ms), M3 (whole job, bar 60 s), M4 (Slow-3G panel and Home, budget 2.5 s). If M4 slips, the check moves behind the first paint |
| **Security** | **Neutral, with one named +1** | New read sits behind the existing gate; no new right for any role. **One new `ignore_permissions`** (the D3 insert: a manager has no create right on Notification Log, `notification_log.json` grants only `read`/`share`/... to `All`). It takes the count from **1957** to **1958** in `alvoraa_portal` and needs one row in `CEILINGS` in `tests/test_portal_security_010.py` (`held_reminders.py: 1`, the precedent being `punch_change.py: 1`). SEC-4's 1957 is about the **check**, which has none; I record the +1 openly. If Surbhi wants zero: write that one row with `doc.db_insert()` after `set_new_name()`, which also skips the insert hooks. I would not, because it is unusual code to save one counted line |
| **Reliability** | **Improves** | A failed check shows grey instead of a false green. The job is repeat-safe and killable (same end state). A failed notice never undoes a filing. Risks: if the scheduler is down at 07:00 the job runs when it recovers, once, and is not backfilled for a past day (OPS-26: the test decides, I did not read the whole schedule logic). If a day passes with no run, the row keeps yesterday's days, which is true except for a fix made since, and the same-request refresh covers that |
| **Scalability** | **Neutral** | Statements rise with `ceil(people/100)` and the number of holiday lists, not with people. Designed for DTC (496 staff, 241 days in 10 days); a 5,000-person company with a fifth of them holding a day is about 1,000 renewals a day (*estimate*), batched, in the background. Every query is scoped to the company first |
| **Maintainability** | **Mixed** | Improves: the cap literals go from 3 places to 1 field; two false sentences removed. Degrades: a **second** way to decide "can this day be fixed" (the batch) beside `held_day.paired_already` and `_holidays`. I answer with a parity test, not a shared function, because the shared ones are per-person and are the cost. One new module, about 250 lines (*estimate*) |
| **Data integrity** | **Neutral** | Nothing stored is a source of truth; the rows are a view of Held days and are recomputed each run. **Nothing writes money.** The one hand-written value is `creation` on the row, read back by a test. The start date is server-owned: a hook restores it unless the switch is flipping in that save, because `read_only` protects nothing on save in Frappe (project note, and the existing `held_day.py:94` comment says the same) |
| **Compliance / privacy** | **Improves, with two open items** | Dates only in any notice; no names, amounts or reasons; no email; no reminder history; no purge touches Attendance, Attendance Request or Additional Salary. D3 discloses a manager-added time to the employee. **Open:** PRIV-5(b) and counsel's C-3 (S7), and the shared-handset reading risk R-2 (Surbhi's to accept) |

---

## 7. Each SEC, PRIV and OPS item, and where I cannot meet it

**Met as specified** means the mechanism above does exactly what the row asks, with the test the row names.

| Item | How | Note |
|---|---|---|
| SEC-1 | `_subject` first, no scope logic of my own; four negative tests and a log-file assertion (not "`log_refusal` was called", the ALV-391 lesson) | met |
| SEC-2 | `methods=["POST"]`, Guest refused, **not** in `get_time`, no cache; failure returns an error | met. I do not touch `time_api` |
| SEC-3 | declared key tuple; value scan for amounts | met (and stricter: `can_fix` dropped, S2) |
| SEC-4 | no `ignore_permissions`, no `get_all` on Attendance / Request / Slip / Holiday outside the gated function, no `held_dates` | **Cannot hold at exactly 1957 if D3 is built with `insert(ignore_permissions=True)`.** It becomes 1958. Reason above. The check module itself stays at zero |
| SEC-5 | cap read on the server, both sends, 1 to 50 refused by name | met (manager's company, S6e) |
| SEC-6 | switch first; Active only; one delete when switched off; second run writes nothing | met, with the S4(b) wording |
| SEC-7 | no `sendmail`; type `Alert` | met; the test has a positive control first |
| SEC-8 | fixed sentences only; no free text into a subject | met; the `<img onerror>` test |
| SEC-9, SEC-10, SEC-11 | the arrear | **Not in this slice.** Nothing in 104 writes money. They move with AC-52 to AC-66 |
| PRIV-1 | glance rule test over every sentence, with a common-word name | met |
| PRIV-2 | first-sight line on the device only; a write counter proves no server write | met |
| PRIV-3 | counts only for supervisor and HR; no per-manager count anywhere | met |
| PRIV-4 | D3 in the same request; failure logged; repaired next run | met |
| PRIV-5 | register includes a manager-filed time (a) | (a) met; **(b) cannot be met in code until Surbhi decides D-4**, and the payslip does not exist at DTC yet |
| PRIV-6 | one row per person; `creation` reset; no purge path added (static test) | met |
| PRIV-7 | counts-only log line; company-only arguments | met |
| PRIV-8 | one test per category (a) to (e) | **Category (f), ALV-651, cannot be met**: no definition exists (O-9) |
| OPS-14/38 | in place, `creation` reset and read back, deleted when empty | met, with the S4(a) wording |
| OPS-15, 32, 33, 34, 35, 36 | separate POST call; no `Cache-Control` from us; 1 call on open, 0 on arrows, +1 after a fix and **+1 on a change of person**; 429 or timeout = grey | met. `git diff origin/dev -- deploy/nginx.conf` stays empty. "About 4 statements" in OPS-35 is "1 plus `_subject`" for me |
| OPS-16, 31 | grouped reads; holidays by list | met, with the S4(c) wording (cannot be literally "same for 20 and 2,000") |
| OPS-17, 39 | folded into the list already read; the 14-statement test passes unchanged; pin order test | met if the margin allows; **not measured** |
| OPS-18, 27, 37 | job writes nothing the second time; zero `Email Queue` rows | met |
| OPS-19, 28, 52b | one switch, re-read per batch | met |
| OPS-20 | refresh in the filing request, log by row, never block | met |
| OPS-21 | signed-in POST, no CDN | met |
| OPS-24, 25, 26 | one cron line; zone read and quoted; missed tick not backfilled | **Zone: not verified.** Engineer reads System Settings on the local bench |
| OPS-29, 30 | chunks, per-person `try`, `timeout=900`, args = company only | met |
| OPS-44 | patch, not `after_migrate`; the switches set where holding is on; **no arrear switch** | met, minus the arrear switch; start date per S1 |
| OPS-45, 46, 40 to 43 | the arrear | **Not in this slice** |
| OPS-47, 48 | counts-only daily line; seven-day watch | met for Part 1. Whether the count can ride `health.collect_scheduled` is **not read**: if not, one log line a day |
| OPS-49, 50 | dry run on a copy; restored backup | the dry run becomes: run the morning job on a restored DTC copy, tie the row count to an independent count of people with days, run twice (0 writes), kill once and rerun, read `Email Queue` before and after. **Needs Surbhi's approval to touch dev or a copy.** No money is written, so the Salary Slip and Additional Salary parts of OPS-50 drop |
| OPS-51 | landing proof per deploy | at deploy time |
| OPS-52a | Part 0 has no off switch | **Cannot be met**; named exception, O-12; rollback is a redeploy. Surbhi accepts or asks for a switch |
| OPS-52b, c, d | untick; empty payroll day; empty cap | met |
| OPS-52e | arrear switch | **Not in this slice** |

**Tests that name the feature (every one is break-tested before I trust it, commit first).** `test_104_check_counts`, `test_104_check_refusals` (4 negatives, HTTP, logger text), `test_104_check_keys`, `test_104_job_idempotent`, `test_104_job_delivered_via_notices_feed` (with the unregistered-type control row), `test_104_renew_creation_read_back`, `test_104_no_email_positive_control`, `test_104_helper_parity` (vs `paired_already` and `_holidays`), `test_104_cap_both_sends`, `test_104_company_guard`, `test_104_d3_failure_does_not_block`, `test_104_pins_no_arrear_words`, plus the DOM tests for banner states A to D and the call counts. I will run the modules I touch and their direct neighbours, one at a time, on a bench of my own.

---

## 8. Consequences nobody asked about

- **Cache.** No server cache and no client cache beyond the open panel; nothing to invalidate. `frappe.db.set_value` on a row name clears that row's document cache (`database.py:992-996`). The client keeps its own copies (`HM.notes`, `HM.all`, `NT.unread`): after a fix the Home card and the bell keep the old number until the next feed call. I will fire the existing feed refresh after a fix. In v16.35.0 `get_cached_value` is redis-backed and cleared on save (`document.py:2278-2360`); I still use `db.get_value` for the switch re-reads so a worker never depends on that.
- **Hook side effects.** The new `after_insert` runs on **every** Attendance Request insert in the system; its first line is a flag check with no query. A shared doctype is touched in `hooks.py` only; no hrms file. Stock `Notification Log.after_insert` publishes a realtime event and sets "unseen" for the user; a renewal by `set_value` does **not**, so an open bell does not jump (it updates on the next feed call).
- **Frappe's Notification Log clean-up.** `clear_old_logs(days=180)` deletes by `creation` (`notification_log.py:71`). Renewed rows are safe; D3 rows (per event) can be deleted after 180 days. The wage record is the Attendance Request, not the notice (AC-68).
- **A reprocess.** (1) Days put back to Held **before** `alvoraa_reminders_from` never get a reminder (that is the backlog rule) but Part 0b counts them at once, so a reprocess of a closed month makes the banner say more, truthfully. (2) A reprocess of the **current** month can create many Held days in one go; the next 07:00 run reminds all those people at once. (3) After hand-over, a reprocess can create days already past their hand-over date; they are in the supervisors' count immediately, with the D-1 "Pay ran..." wording. (4) The job stores nothing, so there is nothing to repair. Reprocessing runs `Held` creation through `hold_odd_punch_day`; I did not read `payroll_reprocess` for this analysis, so **how it writes the rows is not checked**. I test it on a copy.
- **A late punch or an HR "release a paired day" (ALV-648)** removes the Held status; the person's row goes at the next 07:00 or at their next filing. Not before.
- **A day's reminder can contradict the screen** until the next run if HR approves in the meantime (said above).
- **Translations.** Every new string goes through `_()` (server) or `drT` (client); the repo has a `translations/en.csv`; not checked whether new brand rows are needed.
- **Production worker.** The job runs on `long`. After the deploy the engineer proves the `worker-long` process is registered (`docker top` and `rq:workers`, not `docker ps`), per the DevOps lesson.

---

## 9. Order of work

Not the spec's order. **Part 1 is the urgent part** (about 24 held days a day are being added and nobody is clearing them), so the Company fields and the job go first.

1. **Rebase on `origin/dev`, read the 23 incoming commits' diffs, claim the files on the board** (`portal.js` regions, `hooks.py`, `held_day.py`, `held_team.py`, `notices.py`, `attendance_correction.py`, `payroll_slip.py`, `payroll_month.py`, `patches.txt`, `test_portal_security_010.py`).
2. **Baseline:** run the existing `test_notices_076.py`, `test_held_team_086.py`, `test_held_day_085.py`, `test_bulk_fix_096.py` and `test_portal_security_010.py` unchanged on my own bench, so I know their state before I touch anything.
3. **4-lite** (two strings and two pin tests). Smallest, independent, removes a false promise.
4. **Company fields, guard, ranges, patch, cap on the server** (Part 3, and the fields Part 1 needs).
5. **Part 1:** `notices.py` kind and carve-outs, the helper, the job, the cron line, the filing hook, the "Open it" link and the sheet. Local only: DOM and bench tests; M5 (`Email Queue` before and after).
6. **Part 0b:** the check, its tests, then the banner.
7. **Part 2:** date rule, supervisor row, strip, D3 and its repair, then the HR close line last.
8. Tests, then my own review against the code written, then the report. **Each push to dev is Surbhi's word.** I recommend two pushes, not seven: (1) steps 3 to 5 and 6 (the honest banner and the reminder go together), (2) step 7.

**What cannot go live before the December payroll date is known:** only Part 2, and only because it needs a number typed into one Company field. All of Part 2 can be built, tested and sitting dormant on dev with that field empty. If Surbhi gives me the date, the field is set after the deploy as a configuration step with her word.

---

## 10. Parallel-work check

| File | Hot file? | Who else is in it (what I could see) | Plan |
|---|---|---|---|
| `portal.js` | **yes** | Slice 174 landed (advance block, lines 15285-15470, no overlap by line). Slice 175 worktree shows uncommitted edits; **lines not checked** | rebase first; my regions are separate, my edits are small and local; re-check the diff before every commit |
| `hooks.py`, `patches.txt` | yes | not seen in any open worktree edit | one entry each, at the end of the list, with a comment |
| `held_day.py`, `held_team.py`, `notices.py`, `attendance_correction.py`, `payroll_slip.py`, `payroll_month.py` | no | none in the worktrees I scanned for uncommitted edits | I did not scan other branches' **committed** work; re-fetch before each commit |
| `tests/test_portal_security_010.py` | shared fixture | the ceiling table | add one row only |

I worked in `/Users/mac/hr-app/.claude/worktrees/slice-104` only. Nothing in the main checkout was touched.

---

## 11. Decisions for Surbhi

| # | Question | My recommendation |
|---|---|---|
| **D-S1** | Start the reminder from **1 Dec 2026**, not the migrate date? (Decides whether December's 241 days are reminded.) | **Yes.** Without it Part 1 skips them |
| D-S2 | Drop `can_fix` from the check? | Yes |
| D-S3 | Banner says "not paid" about all Held days; notice says "not paid yet" about fixable ones. Accept that they may differ, or word the notice "needs a time from you"? | Your call; I will not change the words |
| D-1 | Check is a separate call, not a key in `month()` or `get_time` | Yes (DevOps and security agree) |
| D-2 | Holidays by distinct list through one assignment read, not `held_day._holidays` per person | Yes |
| D-3 | Renew by `set_value` with `creation` reset (not delete and insert) | Yes |
| D-4 | The payslip line for a manager-added time (AC-45b) | Not built; needs your yes and a drawing |
| D-5 | Allow the `ignore_permissions` +1 (1957 to 1958) for the D3 insert, with a ceiling row | Yes |
| D-6 | Build the HR close line (AC-46/47)? It is in the brief's Part 2 table but not in the final-scope table, and its buckets (D-6 in the spec) were never drawn | Build it last, or leave it out; I will not delay Part 1 for it |
| D-7 | Cap default 20 for **both** sends (the held list drops from 50 to 20 for everyone, O-5) | Yes, as the spec says; raise it per company if the list gets long |
| D-8 | The two new 4-lite sentences above | Please read them |
| D-9 | Leave the two stale comments (`payroll_month.py:26`, `payroll_rules.py:355`) alone | Yes |
| D-10 | One push to dev for Parts 1, 3, 4-lite and 0b together, then one for Part 2 | Yes |

---

## 12. Subtract pass and what I did not check

**Removed from my own plan:** `can_fix` and its three reads; a reminder history; a "sent today" stamp; delete-and-insert renewal; a shared function with `paired_already` (a parity test instead); an index, a cache and a second cron line; a client-side month baked into the link; an `alvoraa_arrear_*` anything; a new DocType; a feature flag. **I kept** the start date field because C-4 and S1 fail without it, and the D3 repair pass because PRIV-4 names it.

**Not checked (so nobody reads silence as a yes):** any timing; the System Settings time zone on any site; DTC's data, its Holiday List count (M2), its `Salary Component` rows; whether DTC has cross-company reporting lines; production Frappe; `health.collect_scheduled`'s ability to carry the counts; how `payroll_reprocess` writes Held rows; `register_notice.py` beyond the lines the spec cites; the existing 14-statement margin in `notices_feed`; the content of the 23 incoming commits; the prototype's HTML; slice 175's edit lines.
