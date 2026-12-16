---
slice: 104-held-days-at-month-end
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-11
status: draft - for Surbhi's review; not Ready (see section 17)
risk-tier: 1 (pay, messages to named people, who sees what)
inputs: [01-product-brief.md, 01b-ux-design.md, prototype-v1/index.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md s1-s3, 05-review.md (Part 0a)]
---


> ## Decisions 11 to 13 — Surbhi, 11 Dec 2026
>
> **11. The arrear (Part 4): payroll is being handled by hand, and December is being kept clean daily.**
> Her words: *"Payroll team has already handled in manually for November and for December we are getting
> it fixed everyday."* So November's pay was done outside Alvora, and December's held days are being
> fixed as they appear rather than piling up to month end. **CONFIRMED by Surbhi, 11 Dec 2026, in her words "yes, arrear out of this slice":
> Part 4 is NOT built in this slice.** With no slips there is nothing to pay into, and the operational
> gap the arrear was meant to close is currently being closed by hand. O-8 and O-10 stop blocking the
> slice. Build Parts 0b, 1, 2 and 3.
>
> **12. A day's pay = base ÷ the number of days in that month.** Overrules my recommendation of base ÷ 26.
> This matches what `payroll_reprocess._daily_rates` already does (`payroll_reprocess.py:81-84`), so the
> slip and the reprocess preview agree — which is the standing requirement that the slip and the report
> must not disagree. **Still open, and it is the other half of O-8:** a test comment says DTC's "Arrear"
> component has *Depends on Payment Days* ON (`test_pay_slip_marks_067.py:40`, not checked on DTC). If it
> is ON, a per-month-days amount would then be scaled by payment days as well and the worker would be
> underpaid twice over. **Whoever builds Part 4 must read that component on DTC first.** AC-60 tests it.
>
> **13. Counsel's disclosure condition: switch the slice 088 register notice ON at DTC.**
> It is a setting, not code, and it meets counsel's condition in counsel's own words. Two things must
> happen before the switch is flipped: (a) check what the register actually produces at a company with no
> payroll running — **not checked**; (b) Surbhi's explicit go-ahead for a production configuration change.
> Until it is on, AC-45's fail-closed default stands and D3 (the bell notice) carries the disclosure.
# 104 Held days at month end: functional spec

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

> ## ✅ FINAL SCOPE — Surbhi, 11 Dec 2026: "go with the third option"
>
> **In this slice (four parts, plus one honesty fix):**
>
> | Part | What |
> |---|---|
> | **0b** | The Attendance banner names an earlier month that still holds unpaid days, with **Show** to reach them. Earned green tick; grey when the check fails |
> | **1** | The daily reminder — bell plus the existing pinned Home Notices row. **The urgent part**: December is adding ~24 held days a day |
> | **2** | Five days before the payroll cutoff, unfixed days pass to the supervisor, who files the time; HR approves, as today |
> | **3** | The bulk cap becomes a per-company setting instead of hard-coded 50 / 20, default **50** (O-5, 13 Dec) |
> | **4-lite** | **The payslip and month notes stop promising an Arrear that no code delivers.** Two strings, both HR-facing, both verified verbatim today: `payroll_slip._held_note` — *"...is then released as an Arrear."* (`payroll_slip.py:463-469`) and `payroll_month.py:208-211` — *"each is released as an Arrear once a manager confirms it."* Same shape of fix as ALV-653: say only what is true. **Note while rewording:** both also say *"a manager confirms"*, but it is **HR** who approves (`punch_fix.py:686-691`), so that is wrong too and should be corrected in the same edit |
>
> **NOT in this slice:** the arrear itself. It becomes its own slice after December's payroll has run in
> Alvora once. **ALV-650 stays open and is the next slice.**
>
> **Consequences that must not be missed:**
> 1. **No arrear switch field ships.** Decision 8 (*"arrear switch defaults ON where held days are on"*)
>    is **parked, not cancelled** — it applies to the arrear slice. Do not build a Company switch for a
>    feature that is not here. The Company gains **three** new fields, not four: the bulk cap, the payroll
>    day, and the reminder on/off switch (D5).
> 2. `alvoraa_arrear_from` is dropped with it. `alvoraa_reminders_from` stays.
> 3. **AC-52 to AC-66 move out of scope** into the arrear slice, including AC-52 (two held days in one
>    month must both be paid) and AC-60 (the *Depends on Payment Days* trap). Keep them written — they are
>    the arrear slice's starting point, and AC-52 still fails against today's code.
> 4. O-8 (the per-day amount) and O-10 (bespoke sweep vs stock `Payroll Correction`) move with them. Her
>    decision 12 — **base ÷ the days in that month** — carries forward to that slice.
> 5. **Nothing in slice 104 now writes money.** The whole payroll-correctness risk leaves this slice.
>
> **Still blocking Part 2 and nothing else: the December payroll run date (O-2).** Asked twice, not yet
> supplied. Parts 0b, 1, 3 and 4-lite do not depend on it.

> ## ⚠⚠ PREMISE UPDATE 2 — 11 Dec 2026. This supersedes the correction below it.
>
> **From December 2026 onwards, DTC's salaries ARE created in Alvora.** Surbhi, 11 Dec 2026:
> *"daily reminders are required as from December onwards the salaries are going to be created from
> Alvora only."*
>
> So the "no payroll here" correction applies to **November and earlier only**. For December:
>
> | | |
> |---|---|
> | **December held days, measured 11 Dec** | **241 and climbing — about 24 a day, 1 to 10 Dec, none being cleared** |
> | What happens when December payroll runs in Alvora | Each of those days is **unpaid**. `deduct_held_days` lowers `payment_days`; a rule-set company gets `day_credit = 0.0` |
> | November's 214 days | Paid by hand, outside Alvora. They are a record-quality problem, not a wage problem |
> | HR "fixing them daily" | HR is fixing the **pay**, by hand, outside Alvora. `hr@dtc.alvoraa.co` created **3** scan rows in all of December. Nobody is clearing the held days inside Alvora |
>
> **The daily reminder (Part 1) is therefore confirmed as required, and it is now the urgent part**,
> not the optional one. Every day without it adds about 24 unpaid days to December's payroll.
>
> **⚠ THE ARREAR DECISION WAS TAKEN ON THE OLD PREMISE.** "Arrear out of this slice" was decided when
> the belief was that Alvora never pays DTC. With December's payroll running in Alvora, **a held day
> fixed after the December slip is final is paid by nothing** — which is exactly ALV-650, now live this
> month rather than hypothetical. **Re-put to Surbhi; do not treat the deferral as settled.**
>
> **The five-days-before-cutoff deadline now has something to anchor to** — the December payroll run.
> That date is still unknown (O-2) and is now on the critical path, not a nice-to-have.

I recommend. Surbhi decides. I am not a lawyer. Nothing here is legal advice.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, `git log -1` = `76b40563ed25...`. Source files read this session are named with line numbers where I use them. **Frappe source** was read in the container `hrlocal-bench` (frappe at git `988e54f`), not on production and not on the Mac. Production figures (456 held days, 196 people, zero Salary Slips at DTC, `alvoraa_hold_odd_punch_days = 1`, `alvoraa_print_change_notices = 0`, 13,818 queued mails) are **stakeholder statements from the coordinator and Surbhi, 11 Dec 2026. I did not read production.** Labels used: **Confirmed** (read in code, file and line given) / **Stakeholder** / `[ASSUMPTION]` / `[UNVERIFIED - engineer to confirm]` / **Default taken** (a choice I made to keep moving; Surbhi can overturn it) / **Open question**.

---

## 0. Bad news first

1. **The approved design and counsel's literal condition do not line up.** Counsel (21 Nov 2026, relayed, unsigned) wants a manager-added time shown "on the monthly register or payslip". At DTC the register notice is **off** (`alvoraa_print_change_notices = 0`, Stakeholder) and DTC has **no payslips**. D3 (a bell notice to the employee) is what the approved design offers. **A bell notice is neither a register nor a payslip.** I specified D3 as the control Surbhi named (AC-43, AC-44), and I also specified the payslip line that 01c PRIV-5 asks for (AC-45), but **that payslip line is not in prototype-v1** and needs Surbhi's yes before it is built (parity rule). Whether a bell notice satisfies counsel is a question for counsel (C-3). Until then, a manager-added time at a company with the register off and the arrear off is disclosed **only** by the bell notice.
2. **The arrear cannot be one line per held day, and the field the coordinator named does not exist.** `_set_additional_salary` keeps one record per employee + component + month and cancels the rest (`payroll_slip.py:233-239`; docstring at :217 "Replaced, never added"). Two days released in one month would pay one. The spec therefore writes **one record per person per month holding the total**. **Additional Salary has no `remarks` field** (read in `hrms/hrms/payroll/doctype/additional_salary/additional_salary.json`: the fields are employee, salary_component, amount, payroll_date, ref_doctype, ref_docname and others, nothing named remarks or reason). So the days are named by (a) a new read-only field on each paid **Attendance** row pointing at the record, and (b) a Comment on the record. See section 5.3.
3. **Two different "bulk sends" are drawn as one.** The prototype's supervisor list (a time per row, one bar "Send 3 to HR" with the over-cap sentence) mixes the live held list (`hdlSend`, `portal.js:19988-20000`, hard-coded `slice(0, 50)` at :19953 and :19990, server `held_team.send_held`, `MAX_ROWS = 50`, `held_team.py:166`) with the live bulk bar (`BK_MAX = 20` at `portal.js:20065`, server `send_bulk`, `BULK_MAX_ROWS = 20`, `held_team.py:34,397`). The over-cap sentence exists only in the bulk bar (`portal.js:20263`). 01c SEC-5 says both sends read the company number. **If both do, the held list's send drops from 50 to 20 for every company by default.** Surbhi's 4 Dec cut applied to the bulk send. **O-5 ANSWERED 13 Dec 2026 (Surbhi): both sends read the one company setting, and its default is 50, not 20.** The 12 Dec full run proved the cost of 20: slice 086's own AC-19 (50 rows go, 51 are refused) failed with "20 at most in one send." Her words: "we can cap it to 50." So no manager's number changes today, the held list's page length (50) and the send cap (50) agree again, and a company that wants 20 sets 20 on its own Company form. **Then, the same day, she kept 096 at 20**: the held-day send is the company's number (default 50); slice 096's bulk fix is that same number but **never more than 20** (`held_team._bulk_fix_cap`, one function so a list and a send can never offer different numbers). Lowering the company's number lowers both; nothing can raise the bulk fix above 20.
4. **The arrear amount is not defined.** The brief says "about Rs 830 a day" (21,588 / 26). The reprocess preview prices a day at base over the days in **its own month** (ALV-518, `payroll_reprocess._daily_rates`, `payroll_reprocess.py:81-84`), which for a 30-day month is about Rs 720. These disagree. Also a test file says DTC's Arrear component has "Depends on Payment Days" **ON** ("as DTC's Arrear is today", `test_pay_slip_marks_067.py:40`), which would scale a late payment down by that month's payment days. **Not verified on DTC.** Both are **Open question O-8**; the amount ACs cannot be finished until it is answered.
5. **Part 4 has nothing to act on at DTC yet, by design of the premise.** DTC has zero Salary Slips (Stakeholder). The arrear job's normal run today is "zero candidates, nothing written, counted". That is the main path and it has its own AC (AC-58).
6. **Several words the design never drew** are needed to build (a payroll day that has already passed, three or more earlier months, the non-self banner, the plural arrear line, HR's message when no later slip exists yet). Listed in section 14 with a default for each. By the parity rule none is final until Surbhi says so.
7. **The close line's three buckets cannot be derived from the data as drawn** (section 14, D-6). Default taken, needs the designer.
8. **The reminder will reach about half the staff at best** (238 of 457 have not signed in since before November; brief bad news 1). The supervisor step is the real net. No AC can promise reach; the measures are in the brief section 10.

9. **Frappe HR already ships a way to pay back a wrongly deducted day: `Payroll Correction`.** Read in `hrms/hrms/payroll/doctype/payroll_correction/`: HR picks a submitted Salary Slip, enters `days_to_reverse` (it refuses more than that slip's LWP days, `payroll_correction.py:58-80`), the standard component logic prices it, and on submit it writes one Additional Salary per component with `ref_doctype = "Payroll Correction"` (`payroll_correction.py:219-236`). The stock slip then **skips** the payment-days scaling for that reference (`salary_slip.py:1850-1853`). A held day is counted in the slip's LWP (`deduct_held_days` lowers `payment_days`, `held_day.py:626-640`), so this looks like the stock answer for the arrear. **Not decided here:** (a) it is a manual document, not a daily job; (b) DTC may price slips through its own pay rule set rather than stock payment days (`payroll_rules_apply.rule_set_for`) - **not checked**, and if so the stock amount may not match the engine's; (c) it is one document per slip, not per person-month. **Open question O-10 for Surbhi:** build the sweep as a bespoke job (as decisions 6 and 8 imply), or have the sweep create a **draft** Payroll Correction for HR to submit, or leave the ON path to HR using Payroll Correction by hand. **All arrear ACs below are written about the money outcome, so they hold for any of the three.** Also read this: our own record, with `ref_doctype` anything other than those three, **would be scaled down by the slip's payment days** if its component has "Depends on Payment Days" ON, which a test comment says DTC's Arrear does (`test_pay_slip_marks_067.py:40`, not checked on DTC). AC-60 tests exactly that.

### Premise this spec is built on (corrected 11 Dec 2026)
DTC does not run payroll from Alvora (zero Salary Slips ever; only Payroll Entry cancelled, Sept 2026; Stakeholder: Surbhi). So: **this slice is preparation before payroll go-live.** No AC in this spec asserts that money is being withheld today. The real go-live date is unknown and **is Surbhi's to supply** (O-2). The "five days before the cutoff" deadline is driven by one Company field and is **empty by default**; empty means **no hand-over at all**.

---

## 1. Cross-module reach

| App | Touched how | Domains |
|---|---|---|
| `alvoraa_portal` | Almost all of it: banner and Home (`portal.js`, `home.html`), `notices.py`, `held_team.py`, `held_day.py` (Company and Attendance fields), `attendance_correction.py` (new check), `payroll_slip.py` and `payroll_month.py` (comment words, arrear), `hooks.py` (one cron line, patches) | attendance, payroll, org structure (reports_to) |
| `hrms` | **Read only / reused:** `Attendance`, `Attendance Request`, `Additional Salary`, `Salary Slip`, `Leave Application`. No hrms file is edited | leaves, attendance, payroll |
| `erpnext` | `Company` (new Custom Fields), `Employee` (status, reports_to, user_id) | org structure |
| `frappe` | `Notification Log` (type `Alert`), `Scheduled Job Type`, `Email Queue` (must not change) | notices |
| `alvoraa_goals`, `alvox_compensation` | **Not touched** | - |
| New app | **None.** No new DocType, no new page | - |

Personas: **CXO** sees nothing new (no screen, no number). **HR Manager** gets four settings, a close line, approve messages. **Employee** gets the banner, one notice, payslip words. **Supervisor (line manager)** gets one hand-over notice and a list line. **Frontline worker** with no laptop: the phone is the only surface; every employee string is short and carries no amount.

---

## 2. Gap analysis

Verdict key: Configure / Extend / Build new / Drop. Cost S/M/L.

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Tell a person an earlier month holds unpaid days | `month()` returns the open month only; banner uses `d.totals.held` (`portal.js:6550-6572`, comment ALV-653). `_totals` counts `held` per month (`attendance_correction.py:1076`). Nothing crosses months | **Extend:** one new whitelisted read in `attendance_correction.py`, through `_subject` (:406). **Rejected cheaper rung:** adding a key to `get_time`/`month()` breaks the §5 rule and the `SUBJECT_KEYS` test (01c SEC-2) | M |
| G2 | One standing notice per person | `notices_feed` reads Notification Log rows by `NOTICE_DOCTYPES` (`notices.py:52`); slice 095 added a kind this way (`ADVANCE`, :46-52). Frappe's `Alert` type never emails (`notification_settings.py:83-84`, `hooks.py:82`) | **Extend:** one new kind in `notices.py` + a job. No new DocType. **Rejected:** `frappe.sendmail` (muted queue, email reaches 6 of 496), a new "Reminder" DocType (needs history we refuse to keep) | M |
| G3 | Daily run | `hooks.py` has a `cron` dict (`hooks.py:853`, precedent `30 6 * * *` data_review) and a `daily` list (:801) | **Extend:** one `cron` line that only enqueues to `long` | S |
| G4 | Supervisor hand-over | `held_team.held_days`, `send_held` exist; link `/hrms-employee?held=team` exists (ALV-637, `portal.js:18404`); `hdlBanner` exists (:19788) | **Configure + small Extend:** one date rule, one notice, one strip line | S |
| G5 | Company numbers and switches | Five held settings live in `held_day.FIELDS` (`held_day.py:34-60`), created by `after_migrate` | **Configure:** Custom Fields in the same list | S |
| G6 | Bulk-send cap per company | Two literals: `BULK_MAX_ROWS = 20` (`held_team.py:34`), `MAX_ROWS = 50` (:33), client `BK_MAX = 20` (`portal.js:20065`) and `slice(0, 50)` (:19953, :19990) | **Extend:** read the Company field on the server; serve it to the client | S |
| G7 | Employee told when a supervisor adds a time | Counsel rule already coded: a manager's added time goes straight to HR (`punch_fix.py:686-691`). Nothing tells the employee. `register_notice._changes` includes manager-filed rows and skips only the employee's own (`register_notice.py:244-247`), behind a Company switch that ships off | **Extend:** one notice written in the same request that files | S |
| G8 | Late fix after the slip is final is paid | **Nothing pays it.** `deduct_held_days` runs on slip validate and a final slip never revalidates (`held_day.py:626-640`, note "Q4"); the only comment promising an Arrear describes a flow that does not exist (`payroll_slip.py:459-464`, `payroll_month.py:209`) | **Build new (small code, no new DocType):** a daily job that writes one Additional Salary per person per month. **Rejected cheaper rung:** reuse `_set_additional_salary` as is - it replaces per person+component+month, which is what loses the second day (`payroll_slip.py:233-239`). It is reused for its replace-and-amend behaviour, called with the person's whole total. **But see bad news 9: stock `Payroll Correction` may be a cheaper rung (O-10)** | M |
| G9 | Walk "money -> day -> approval" | `Attendance.attendance_request` is set when HR approves (`punch_fix.py:1739`). Release fields exist (`held_day.py:74-81`). Additional Salary `ref_doctype/ref_docname` can name one document only (`additional_salary.json`) | **Extend:** one read-only Link on Attendance (`alvoraa_arrear_ref`) written by the job. **Why an existing field cannot carry it:** the Additional Salary holds a total for several days and has no field that can name them | S |
| G10 | Day-one backlog protection | No stored start date exists | **Extend:** two server-owned Date fields on Company (G11). **Why:** 01c C-4 and OPS-43 each need a start point and the Company record is the only per-company store; a fixed look-back would still send the backlog | S |
| G11 | A reminder on/off switch | `alvoraa_hold_odd_punch_days` stops holding altogether (too blunt, 07 §2 D-3) | **Configure:** one Check field (D5) | S |
| G12 | HR close line | `heldall` view and `team_days` counts exist (`attendance_correction.py:2403`, :2611-2616) | **Extend:** one counts line above the existing list | S |
| G13 | Email, SMS, WhatsApp, push, Hindi, snooze, ranking, auto-convert to Absent, a reminder history table, a dry-run flag, a Part 0 switch | - | **Drop** (brief section 6 "out of scope", 07 subtract passes). Not adopted; Surbhi's decisions 1-10 do not ask for any of them | - |

**Single source of truth.** Held status and its release record live on `Attendance` (status `Held`, three release fields). The reminder row is a **view** of that; it is never read back as data. The arrear's truth is the `Additional Salary` plus `Attendance.alvoraa_arrear_ref`.

**Rung for the slice:** configuration + customisation + a little new code. No new DocType, no new app, no new page.

---

## 3. Process flow and the held-day state diagram

### 3.1 Flow in the actors' words (the brief's section 13 flowchart stands; this adds the guards and the premise)

1. A day with an odd number of scans is saved as **Held** (`held_day.hold_odd_punch_day`, `held_day.py:309`), only where `alvoraa_hold_odd_punch_days = 1`. The day is not paid.
2. **Each morning at 07:00 India time** the reminder job visits each company whose reminder switch is on. For every active person with a day they can still fix, one standing notice is written or renewed. For a person with nothing left, the notice is deleted.
3. The person opens the portal (about half do not): bell or Home card, "Open it", Attendance opens on the oldest held month, they add the time. The request goes to HR. The notice shrinks or goes in the same request.
4. **Hand-over (only if the company has set Payroll Runs On Day).** From five days before that payroll date, the person's supervisor gets one notice and the held list opens on the rows that are now theirs. The employee's notice changes words. The employee can still add the time.
5. The supervisor types a time they were told or saw, with a reason, and sends up to the company's number. **The employee is told in that same request** (D3).
6. HR approves or refuses. Approve while the month's slip is still a draft: the day is paid on that slip. Approve after the slip is final: **the arrear path.**
7. **Arrear path (switch ON):** the next daily sweep adds the day to one Additional Salary for the first later month that has a **draft** slip. **Normal case at DTC today: there is no slip at all, so there is no candidate and nothing is written.** If no later draft slip exists yet, nothing is written, it is counted and shown to HR, and the sweep tries again tomorrow. **Switch OFF:** nothing is written, HR pays by hand, the word Arrear is never shown to the employee.
8. Unhappy paths: payroll date empty (no hand-over, notice goes on); no supervisor on the portal (goes to HR's list); supervisor does not know the time (stays held, HR's close line); HR refuses (stays held, the worker is told why); HR never answers (**nothing decides it by the clock**, HR's close line shows it); the person leaves (notice deleted, days go to HR's list); a reprocess puts a paid day back to Held (arrear removed from the total, or flagged if the slip is already final).

### 3.2 State diagram of one held day

```mermaid
stateDiagram-v2
  [*] --> Counted: day has an even number of scans
  [*] --> Held: odd scans AND company holds days (system, at insert)
  Held --> Held: reminder renewed each morning (overlay, not a state)
  Held --> RequestWaiting: employee sends a time (owner = employee)
  Held --> RequestWaiting: supervisor sends a time (direct report only; employee told in same request)
  Held --> RequestWaiting: HR files for the day
  RequestWaiting --> Held: withdrawn by filer, or declined by HR (worker told why)
  RequestWaiting --> ReleasedDraft: HR approves, month slip not final (paid on that slip)
  RequestWaiting --> ReleasedFinal: HR approves, month slip final (nothing paid yet)
  Held --> Released: machine punch pairs the day (Machine punch)
  Held --> Released: HR releases a day whose scans already pair (ALV-648)
  ReleasedFinal --> ArrearPending: arrear ON, approved on/after the arrear start date
  ReleasedFinal --> PaidByHand: arrear OFF (HR pays by hand and tells the worker)
  ArrearPending --> ArrearMade: daily sweep, a later DRAFT slip exists
  ArrearPending --> ArrearPending: no later draft slip yet (counted, shown to HR, retried)
  ArrearMade --> Held: reprocess or undo returns the day to Held (slip not final: arrear removed; slip final: flagged, nobody cancels it)
  ReleasedDraft --> Held: reprocess or undo
  Held --> HeldLeaver: person leaves (reminder row deleted, days on HR's list)
```

| State | Who may move it out, and the server guard | What is refused | AC |
|---|---|---|---|
| **Held** | The system (hold, release by machine punch). The employee, their direct supervisor or HR may file a time. Guard: `held_team._team()` (direct reports only, `held_team.py:42`), `_subject`, one open request per day (`_open_filters`, :51) | A supervisor for a non-report ("Not sent. This person is not one of your direct reports.", `held_team.py:39`); a second open request; a send over the company cap | AC-36, AC-37, AC-42 |
| **RequestWaiting** | HR approves or declines (`attendance_correction.decide`, :2253; gates at :2187); the filer withdraws. Nobody approves their own (`access.refuse_own_decision`) | A request for a day that is no longer held (`held_day.note_held_day`) | existing, regression AC-67 |
| **ReleasedDraft** | System: slip refresh (`held_day.refresh_draft_slip`) | - | existing |
| **ReleasedFinal** | Terminal for the slip. The only way forward is the arrear sweep or HR by hand | The slip is never revalidated (`held_day.py:626` docstring) | AC-52 to AC-60 |
| **ArrearPending** | The sweep only. No client, no manager, no endpoint can cause it | Any call without a submitted, approved Attendance Request for that employee and day (SEC-9) | AC-61 |
| **ArrearMade** | Reversible by reprocess/undo only. HR may cancel the Additional Salary by hand before the slip is submitted | Cancelling when the target slip is submitted: **nothing is cancelled automatically**; it is flagged | AC-62, AC-63 |
| **Held again** | Back to the top. `punch_fix.py:1518-1521` clears the three release fields when an undo leaves a day Held | - | AC-62 |

**Terminal:** Counted, ReleasedDraft after the slip is submitted, ArrearMade after its slip is submitted. **Nothing in this slice ever turns Held into Absent or Present by date.** That is the Oregon failure the brief refuses.

---

## 4. Epic and user stories

**Epic E-104: before the first payroll run, every held day has been seen by someone who can fix it, and a day fixed late is paid, not lost.**

INVEST check done on each; the 8s were split. Points: 1, 2, 3, 5, 8.

| US | As a ... | I want ... | so that ... | Pts | Screen (prototype-v1) | SEC / PRIV / OPS carried |
|---|---|---|---|---|---|---|
| US-1 | **Employee** (frontline) | the Attendance banner to count held days in every open month and say so | I am never told "nothing held" while an earlier month holds days | 5 | S2 Attendance banner A to D | SEC-1,2,3,4; OPS-32 to 36 |
| US-2 | **Employee** | one honest line the first time earlier months appear | I do not read a sudden debt as blame | 1 | S2 first-sight line | PRIV-2 |
| US-3 | **Employee** | one standing notice (bell and Home) naming my unpaid days by date | I learn about a day that is not on the screen in front of me | 5 | S1 Home card, bell, notice sheet | SEC-6,7,8; PRIV-1,6,8; OPS-24 to 31, 38, 39 |
| US-4 | **Employee** | "Open it" to land on the oldest held month | I can fix the day in a few taps | 2 | S1 notice sheet | OPS-32 |
| US-5 | **Supervisor** | one notice, five days before payroll, counting my people and days | I know it is my turn without opening a report | 3 | S4 Home, S4a sheet | PRIV-3; OPS-24 |
| US-6 | **Supervisor** | the held list to open on my rows with a clear line and an empty time field | I enter only what I was told or saw | 3 | S5 list | SEC-5; PRIV-4 |
| US-7 | **Employee** | to be told in the same request when a supervisor adds a time | a boss never changes my record without my knowing, and I can say it is wrong | 3 | S1 notice (kind "sup") | PRIV-4, PRIV-5; **counsel 21 Nov** |
| US-8 | **HR Manager** | four settings on the Company form with the right defaults and refusals | I set the numbers myself and can stop a reminder in minutes | 3 | S6 Company - Held Days | SEC-5; OPS-44, 52b to 52e |
| US-9 | **Supervisor** | to send as many people as my company allows and no more | one slip of the finger cannot send 5,000 rows | 3 | S5 bulk bar | SEC-5 |
| US-10 | **HR Manager** | one counts line at close and an honest message when I approve | I know where every day sits and what my click did to pay | 3 | S7 HR close line | PRIV-3; OPS-41, 42, 47 |
| US-11 | **HR Manager** | a day approved after the slip is final to be paid as one named arrear per person per month | no approved day is silently lost, and two days in a month both pay | 8 -> split US-11a, 11b | S3 Payslip | SEC-9,10,11; OPS-40 to 46, 49, 50 |
| US-11a | **HR Manager** | the daily sweep that writes the arrear (and writes nothing, counted, when there is no slip) | the main path at DTC is safe and silent | 5 | - | SEC-9,10; OPS-40,41,43,45,46 |
| US-11b | **HR Manager** | a day that returns to Held to leave the arrear total, or be flagged if already paid | I never pay a held day | 3 | S7 close line | SEC-11; OPS-42 |
| US-12 | **Employee** | the payslip and notices to say true things about a late-fixed day, and never the word Arrear when it is off | I understand my slip | 3 | S3 Payslip, "Why?" sheet | OPS-45 |
| US-13 | **HR Manager** | stopping the reminders (or the arrear) with one untick, no deploy | a bad run is stopped in minutes | 2 | S6 | OPS-28, 52b-e |
| US-M1 | **Employee** | **must not** see a colleague's held days, or a count about them | my pay problems stay mine | 2 | - | SEC-1,3 |
| US-M2 | **HR login with no company and no branch** | **must not** be able to put a name to any employee id | a store HR user looks after nobody | 1 | - | SEC-1; A1 |
| US-M3 | **Departed employee** (login still live) | **must not** be reminded, or answered | a leaver is not nagged | 1 | - | SEC-6, PRIV-8; A6 |
| US-M4 | **Anyone** | **must not** receive email from this slice | the 13,818 queue stays exactly as it is | 2 | - | SEC-7; OPS-37 |
| US-M5 | **Manager** | **must not** see "who ignored a reminder", a count, or a ranking | no watch view (AC-62 of 086 stands) | 1 | - | PRIV-3 |

**YouTrack-ready table** (not created in YouTrack; that is Surbhi's call):

| Summary | Persona | Pts | Linked ACs | Requirements |
|---|---|---|---|---|
| 104-0b: Attendance banner counts every open month; states A to D | Employee | 5 | AC-1 to AC-12 | SEC-1 to 4; OPS-32 to 36 |
| 104-0c: first-sight line | Employee | 1 | AC-13 | PRIV-2 |
| 104-1: daily standing notice, bell and Home | Employee | 5 | AC-14 to AC-31 | SEC-6 to 8; PRIV-1,6,7,8; OPS-24 to 31, 38, 39 |
| 104-1b: "Open it" lands on oldest held month | Employee | 2 | AC-32 | OPS-32 |
| 104-2: supervisor hand-over notice and list line | Supervisor | 3 + 3 | AC-33 to AC-37 | PRIV-3,4 |
| 104-2b: employee told when a supervisor adds a time | Employee | 3 | AC-43 to AC-45 | PRIV-4,5; counsel 21 Nov |
| 104-3: company settings and defaults | HR Manager | 3 | AC-38 to AC-42 | SEC-5; OPS-44 |
| 104-3b: cap enforced on the server for both sends | Supervisor | 3 | AC-36, AC-37 | SEC-5 |
| 104-HR: close line and approve messages | HR Manager | 3 | AC-46 to AC-49 | PRIV-3 |
| 104-4a: arrear sweep | HR Manager | 5 | AC-52 to AC-61 | SEC-9,10; OPS-40,41,43 to 46 |
| 104-4b: reprocess reversal | HR Manager | 3 | AC-62, AC-63 | SEC-11; OPS-42 |
| 104-4c: payslip and notice words | Employee | 3 | AC-50, AC-51, AC-64 to AC-66 | OPS-45 |
| 104-X: off switches and rollback drill | HR Manager | 2 | AC-40, AC-41, AC-70 | OPS-28, 52 |
| 104-M: must-not set | all | 7 | AC-3, AC-4, AC-5, AC-6, AC-24, AC-26 | SEC-1,3,7; PRIV-3,8 |

---

## 5. Data model

Everything else is existing data reshaped. **No new DocType.** New fields are Custom Fields added through the same `FIELDS` list and `after_migrate` that created the five existing held settings (`held_day.py:34-60`). **Field names below are proposals** (no clash: I searched `alvoraa_portal`, `hrms` and this slice's folder for each and found none).

### 5.1 Company (section `alvoraa_held_section`, "Held Days", after the existing five)

| Fieldname (proposed) | Label | Type | Default | Rule | Why an existing field cannot carry it |
|---|---|---|---|---|---|
| `alvoraa_bulk_send_max` | Most People In One Bulk Send | Int | 50 (was 20; Surbhi, 13 Dec 2026) | 1 to 50 on save, refused by name, range and value (design 6). Empty or 0 read on the server as 50. **0 is not "no limit".** | The cap is a literal in two files (`held_team.py:34`, `portal.js:20065`) |
| `alvoraa_payroll_day` | Payroll Runs On Day | Int | empty | 1 to 28. **Empty = no hand-over, no date in any text.** A stored value outside 1-28 (import, API) is treated as empty by the job | No payroll date exists anywhere (brief bad news 2). The brief's Q1 option A; **Open O-1** |
| `alvoraa_arrear_late_held` | Pay A Late-Fixed Held Day As An Arrear | Check | **column default 0; a one-time patch sets 1 where `alvoraa_hold_odd_punch_days` = 1** | Never set in `after_migrate` (an emergency off would be undone by the next deploy, OPS-44) | Decision 8 |
| `alvoraa_send_held_reminders` | Send Daily Held-Day Reminders | Check | **column default 0; same one-time patch** | Read before any other query by the job | Decision 10 (D5). `alvoraa_hold_odd_punch_days` is too blunt: off stops holding itself |
| `alvoraa_reminders_from` | Reminders Start On | Date, read-only | set by the patch to the migrate date, and by the server to today whenever the reminder switch goes 0 -> 1 | **Server-owned.** `read_only` alone protects nothing on save in Frappe (project note), so a `validate` hook restores the old value unless the switch is flipping in that save | 01c C-4: do not send the 456-day backlog unless Surbhi says |
| `alvoraa_arrear_from` | Arrear Starts On | Date, read-only | same, for the arrear switch | same | OPS-43: the first run must not sweep the past |

Help texts: the cap and payroll-day texts are the designer's (01b section 6, quoted in the traceability and AC-38). The reminder switch text is D5's proposed text. **The arrear switch text in the design says "Switch on only after your counsel agrees. Off by default." That is now false (decision 8: ON where held days are on). Default taken: `When HR approves a held day after that month's salary slip is final, add it to the first later month that has a draft slip, as a named Arrear line. Off: nothing is added and HR pays it by hand.` Needs Surbhi's yes (D-7).**

### 5.2 Attendance (existing doctype, existing release fields `held_day.py:74-81`)

| Fieldname (proposed) | Type | Rule |
|---|---|---|
| `alvoraa_arrear_ref` | Link to Additional Salary, read-only, no_copy | Written by the sweep with `frappe.db.set_value` (the way the release fields are written, `held_day.py:438-441`). Cleared when the day returns to Held. **Why:** the money record holds a total for several days, and no field on it can name the days (it has no remarks field) |

The walk "this money -> this day -> this approval": Additional Salary <- `Attendance.alvoraa_arrear_ref` -> `Attendance.attendance_request` (set at approval, `punch_fix.py:1739`) -> the request's `owner`, `alvoraa_reviewed_by`, `alvoraa_reviewed_on`, reason. The three release fields on Attendance carry who/how/when of the release.

### 5.3 The arrear record (Additional Salary, existing doctype, no new field) - **if the bespoke sweep is chosen (O-10)**

> **Correction from the main session, 11 Dec 2026.** My brief to the analyst told it to put the day list **in the Additional Salary remarks**. That was wrong: I checked `additional_salary.json` on the bench and **there is no `remarks` field, and no note, comment, reason or description field either.** The analyst was right to route around it. Treat the link-field-plus-Comment approach below as the design, not the remarks idea.


- **One record per person per target month, holding the total** of every day currently pointing at it. The sweep recomputes the person's whole total for the target month each run, then: same total -> write nothing; changed -> cancel and re-make with `amended_from` (the behaviour `_set_additional_salary` already has, `payroll_slip.py:217-231`); total zero -> cancel.
- `salary_component` = the Salary Component named **"Arrear"**. `[ASSUMPTION - not checked on DTC; seen only in tests]`. If it does not exist or is disabled the sweep writes nothing and counts "component missing". It never creates one.
- `payroll_date` = the last day of the target slip's period (or the relieving date if earlier, the rule `push_marks_to_additional_salary` follows, `payroll_slip.py:282-284`).
- `ref_doctype` / `ref_docname`: must **not** be `Alvoraa Payroll Rule Set` (that would let the engine's replace logic at `payroll_slip.py:233-239` cancel it, and points at no day). Proposed: `Attendance` and the oldest paid day. **[UNVERIFIED - engineer to confirm]** that stock HRMS does not act on `ref_doctype = Attendance`: I read only `salary_slip.py:303` (Gratuity, Leave Encashment) and :1850-1853 (Arrear, Payroll Correction, Employee Benefit Claim skip payment-days scaling). **Consequence to test: a record with a different ref_doctype IS scaled by payment days when its component has "Depends on Payment Days" ON.** AC-60.
- A **Comment** on the record names the days (`doc.add_comment`, the way the slip's notes are written, `payroll_slip.py:454-456`). Desk readers get the reason without a report.
- The amount per day: **Open O-8.** Mechanism-neutral rule used in the ACs: *the arrear for a day equals what the slip would have paid for that day had it not been held*, computed by a separate query in the test.

### 5.4 Notification Log (Frappe, existing), the reminder and the notices

- `type = "Alert"` always. `for_user` = the person. `subject` = a fixed sentence, dates only (section 10). `link` = see AC-32. `document_type` = **a kind registered in `notices.NOTICE_DOCTYPES` and `notices.OWN_COPY` and counted in `unread_total`** (AC-14). The engineer picks and records the value; slice 095's pattern is `document_type = "Employee Advance"` with a fixed-sentence test (`notices.py:46-52`, `_is_advance_notice` :168-170).
- One row per person, **renewed in place**, `creation` and `modified` reset on renewal and **read back**. One row per supervisor. Deleted when nothing is left.
- The D3 notice (supervisor added a time) is **per event, not standing**: one row per supervisor-filed request, `document_name` = the Attendance Request name so a missing one can be found and repaired (AC-44).

### 5.5 Check answer (new whitelisted read, `attendance_correction.py`)

Top-level keys are a **declared tuple asserted by a test**: `(me, is_self, months, oldest, error)` `[proposed names]`. `months` = list of `{year, month, unpaid, can_fix}` for every month with at least one held day, oldest first, **all history, no look-back limit** (one indexed query, 07 §2). `oldest` = `{year, month}` or null. **No money, no day list, no time, no device id, no reason, no name but the subject's own.**

---

## 6. Permission and visibility matrix

Roles named from the code: `HR Manager`, `HR User`, `System Manager` (`register_notice.py:50`); the reviewer test is `frappe.has_permission("Attendance Request", "submit")` (`held_day.py:556`); manager-on-behalf is `ac.manager_on_behalf_on()` (`held_team.py:46`). **Count of roles with a new right: zero.** No new role, no new DocType permission row.

| Surface | Employee (self) | Supervisor (direct reports) | HR in scope | HR with no company and no branch | CXO | Guest | Left employee, live login |
|---|---|---|---|---|---|---|---|
| Cross-month check, own | answered | answered | answered (if an Active employee) | **refused** (no employee row) unless Active employee | no new surface | refused | refused (no Active row: `_employee_for` filters Active, `attendance_correction.py:289`) |
| Cross-month check, another person | refused + logged | only people in `_reports_to(deep=True)` | only inside `_scope_conditions` | **refused for every id + logged** (`:370-374`) | no new surface | refused | refused |
| Employee reminder row | own only (Frappe pins `for_user`) | own only | own only | own only | own | - | none written |
| Supervisor hand-over row | - | own only, **counts, no names** | - | - | - | - | - |
| D3 notice | the person it is about | - | - | - | - | - | - |
| Held list, send a time | own days | direct reports only (`held_team._team`, `deep=False`) | existing | existing | - | refused | refused |
| Send size | - | up to company cap, server-enforced | up to cap | - | - | - | - |
| Close line | - | - | counts for their scope only | **nothing** (no scope) | - | - | - |
| Four Company settings | cannot see | cannot see | whoever may edit Company in Desk | same | - | - | - |
| Arrear | sees it on their own payslip only | no | HR / payroll see the record | no | - | - | - |
| Notification Log in Desk | own rows | own rows | own rows | own rows | - | - | **Administrator reads every row** (01c section 0.5): dates-only is the only control |

**Negative cases, stated plainly (each has an AC):** an employee must not read a colleague's held count (AC-3); a manager must not read a non-report's (AC-4); store HR with no scope must not name any employee (AC-5); a leaver must get no answer and no notice (AC-6, AC-26); no notice may carry a name, an amount, a reason or a supervisor's name on the glance row (AC-24); nobody, HR included, gets an amount from the check (AC-2); no manager sees a per-manager or per-person reminder count (AC-47); no email leaves this slice (AC-28); nobody can ask for an arrear (AC-61).

---

## 7. Acceptance criteria

Format: **AC-n** (story) Given / When / Then. **Oracle** = what the test reads. **Seed** = what a clean site lacks. Test names are proposals for the test engineer (`to write`); **no test for this slice exists yet**.

**Seeding for the whole slice (a clean site has nothing Held).** A test needs: (1) a Company with `alvoraa_hold_odd_punch_days = 1`; (2) employees with odd-punch Held `Attendance` rows in two different months, one employee with **two** Held days in the **same** month; (3) a supervisor with at least two direct reports (`reports_to`); (4) an employee with `status = "Left"` **and a live `user_id`**; (5) an HR login holding `HR User` with **no company and no User Permission**; (6) a person whose name is a common word (so "no names in a notice" cannot pass by luck); (7) an approved `Leave Application` covering a Held day; (8) a submitted `Salary Slip` for the first month and a draft one for the second; (9) a Salary Component "Arrear" with "Depends on Payment Days" **on**.

> ### ⚠ ARREAR ACs — scope note added 12 Dec 2026 (coordinator)
>
> "Arrear out of this slice" (Surbhi, 11 Dec 2026) moved **AC-52 to AC-66** out, as the FINAL SCOPE
> block above records. But nine ACs **outside** that range still carry an arrear half, and the
> engineer flagged them in its hand-back. They are listed here once so nobody tests a promise this
> slice does not keep:
>
> | AC | What stays in this slice | What is out of scope |
> |---|---|---|
> | AC-28 | no email from the reminder, the supervisor notice, the D3 notice and HR's approve path | the arrear sweep (there is none) |
> | AC-39 | the **reminder** switch default and its survival across a re-migrate | the **arrear** switch |
> | AC-41 | — | all of it: it is only about the arrear switch. **Do not test.** |
> | AC-48 | HR's Approve message for a **draft** slip | the two **final-slip** messages, which name an arrear |
> | AC-49 | the no-supervisor mark only (AC-35), which is built | the two counts: they sat on the deleted close line **and** come from the arrear sweep. **Do not test.** |
> | AC-50 | the slip comment is chosen **by the server** and the false sentence at `payroll_slip.py:459-464` is gone — **built as 4-lite** | the ON wording, which promises an arrear |
> | AC-51 | — | the switch reaching the portal. **Do not test.** |
> | AC-70 | the release-gate dry run, read-back and timing | every arrear step in it |
> | AC-71 | the reminder log counts and the seven-day email watch | the arrear log counts |
>
> **4-lite is what replaced the arrear here:** the slip comment and the month note no longer promise
> an Arrear or a manager, so the product stops making a promise no code keeps (ALV-650). The arrear
> itself is a later slice.

### 7.1 The cross-month check and the banner (US-1, US-M1, US-M2, US-M3)

- **AC-1** (US-1) Given an Active employee with Held days Nov x3 (one has an open request, one has scans that pair, one is fixable) and Dec x1, **When** they POST the check for themselves, **Then** `months` = Nov `{unpaid: 3, can_fix: 1}`, Dec `{unpaid: 1, can_fix: 1}`, `oldest` = Nov. Oracle: the response. Seed: items (2), (7) variant. `test_104_check_counts`.
- **AC-2** (US-1, SEC-3) **When** the check is answered for self and for an HR caller, **Then** the top-level keys are exactly the declared tuple, and no value in the answer is a currency amount, a day list, a time, a device id or a reason. Oracle: key-set equality and a scan of values. The existing `SUBJECT_KEYS` / `TIME_KEYS` test in `time_api` passes **unedited** (`time_api.py:57,72` per 01c).
- **AC-3** (US-M1, SEC-1) Given employee A, **When** A posts the check with colleague B's id, **Then** HTTP refusal with the words `month()` uses, and **one `SEC-17` line appears in the security log file** (assert the file/handler output, not that `log_refusal` was called: ALV-391). Oracle: log text.
- **AC-4** (SEC-1) Given a manager with a report R and a non-report N, **When** they post for R, **Then** answered; for N, **Then** refused + one log line. Seed (3). A manager with no reports is refused for everyone.
- **AC-5** (US-M2, SEC-1, A1) Given an HR login with no company and no branch, **When** it posts the check with any employee id of the site, **Then** refused + one log line (`_scope_conditions` returns `[["name","in",[]]]`, `attendance_correction.py:370-374`). Given an HR login scoped to company X, **Then** answered for X's people and refused for Y's. Seed (5): without that login an empty result looks like an open door.
- **AC-6** (US-M3, SEC-2) Given `Guest`, **or** a `GET`, **or** an employee with `status = "Left"` and a live login, **When** the check is called **over a real HTTP request**, **Then** each is refused and none gets a count. Oracle: HTTP status and body. Seed (4).
- **AC-7** (US-1, SEC-2, OPS-36) **When** the read is forced to raise, to time out, or the front door answers 429, **Then** the endpoint returns an error (never `0`, never an empty `months`), and the banner paints state D, the calendar still draws.
- **AC-8** (US-1, D1) State **A**. Given every month checked and clear, **Then** the banner reads exactly `✓ No held days in December 2026. Earlier months are clear too.`, green, tick. **Only this state shows a tick.** Oracle: the banner's text and class on the prototype-matched screen.
- **AC-9** (US-1, D1) State **B**: this month clear, an earlier month holds days: `⚠ 3 days from November are still not paid.` + small `December has no held days.` + right-aligned **Show**, amber, no tick. State **C**: `⚠ 2 days are Held in December. Not paid until fixed.` + small `And 3 days from November are still not paid.` + **Show**. Singular: `1 day from November is still not paid.` Two earlier months name both: `5 days from October and November are still not paid.` **Default taken (D-2): three or more months are listed the same way ("October, November and December"); a month of an earlier year carries its year.** Viewing an earlier month that has held days shows the existing sentence unchanged (`portal.js:6567-6571`).
- **AC-10** (US-1, D1) State **D**: `No held days in December 2026. We could not check earlier months. Try again.` grey, no tick, **Try again** button. **While the check is in flight the banner shows a skeleton and never green** (skeleton within 300 ms, `nfr-budget`). When the subject is **not self** the sentences carry the person's name, as the shipped non-self sentence does (`portal.js:6569`) **(D-3 default; not drawn)**.
- **AC-11** (US-1, US-4, OPS-34) **Show** opens the oldest held month (44 px high, `aria-label="Show the 3 held days in November"`). Opening the Attendance panel makes **exactly 1** check call; tapping 6 month arrows makes **0 more**; sending a fix makes **1 more**. Banner has `role="status"`. Oracle: network log in a DOM test.
- **AC-12** (US-1, SEC-4, OPS-33, OPS-35) The check costs the **same number of statements for 1 held month and for 6**, calls no `held_dates`, contains no `ignore_permissions` and no `get_all` on Attendance, Attendance Request, Salary Slip or Holiday outside the gated function; **CORRECTED 12 Dec 2026 (coordinator, measured).** A whole-repo total was the wrong oracle: 1957 was already stale before this slice — `origin/dev` `28ccf62e1` measures **1977** by `git grep`. Count the **delta instead of the total**, and count non-test code separately. Measured, both refs with the same `git grep` method: total **1977 -> 1986** (+9); non-test **400 -> 402** (+2). All 9 live in exactly two files: 7 in `tests/test_held_reminders_104.py` (fixtures) and 2 in `held_reminders.py` — **one real call**, the single notice insert at `held_reminders.py:200`, and one mention inside the docstring at :196. The AC passes when the non-test delta is **at most +2 and the only new production call is that insert**; a third needs a deliberate bump and a line in the implementation notes, as the `CEILINGS` row in `test_portal_security_010.py` already requires (`held_reminders.py: 1`); the response has no `Cache-Control: public` and no positive `max-age`; `git diff origin/dev -- deploy/nginx.conf` is empty. Oracle: statement counter, grep counts, headers.
- **AC-13** (US-2, D2, PRIV-2) Given banner state B or C and the line not yet dismissed on this device, **Then** under the banner: `We used to show only one month here, so you could not see these. That was our fault, not yours.` + **OK**. **OK or Show** dismisses it for that device. It carries no date and no amount. **No server write happens when it is shown or dismissed** (no new row, no field on Employee or User). It does not show in states A, D, or for a non-self viewer `[D-3 default]`. Oracle: DOM + a write counter.

### 7.2 The daily notice (US-3, US-4, US-M3, US-M4)

- **AC-14** (US-3; coordinator's addition; DevOps §2 bad news 3) **Registration.** The reminder's `document_type` is **in `notices.NOTICE_DOCTYPES` and in `notices.OWN_COPY`, and its unread rows are counted in `unread_total`** (`notices.py:51, 52, 133-140`). `type` is `"Alert"`. Oracle: the three constants / the count read directly. **This criterion exists because `data_review.py:1095-1103` shipped an alarm that reached nobody for one commit.**
- **AC-15** (US-3) **Delivered, not just inserted.** Given one employee with a fixable held day, **When** the job runs and **the test then calls `notices_feed()` as that employee in a real session**, **Then** `items` contains the reminder with the expected text and `unread >= 1`. **Negative control inside the same test:** insert a row with an unregistered `document_type` and assert it is **absent** from the feed. If the control row appears, the test is void. Oracle: the feed's `items`.
- **AC-16** (US-5; coordinator's addition) Same as AC-15 for the **supervisor's** row, called as the supervisor.
- **AC-17** (US-3, OPS-39) With the new kinds present for a person who already has 100 rows, `notices_feed` runs in **14 statements or fewer** (`notices.py:85-86`, existing assertion `test_notices_076.py:187`), and the existing ceiling test passes **unchanged**.
- **AC-18** (US-3, OPS-39) **Default taken (the PM's call is open): an announcement is pinned above a held-day row.** Seed both; assert the order. If Surbhi or the PM decides otherwise only this AC changes.
- **AC-19** (US-3, D1 table 4.2) Texts before hand-over: 1 day `1 day not paid yet: 4 Nov. Add the missing time by 3 Dec.`; up to 3 `3 days not paid yet: 4, 7 and 9 Nov. Add the missing time by 3 Dec.`; more than 3 `6 days not paid yet: 4, 7, 9 Nov and 3 more. Add the missing time by 3 Dec.`; **Payroll Runs On Day empty:** the same sentences **without** ` by 3 Dec`. Oracle: exact string equality, server-formatted.
- **AC-20** (US-3, US-5) After hand-over, **and only when a reachable supervisor exists** (an Active employee with a `user_id` who is the person's `reports_to`): `Your supervisor has been asked to help with 3 days not paid yet. You can still add the time yourself.` **Default taken (D-5): with no reachable supervisor, the employee keeps the before-hand-over sentence with no date, so the text is never false.**
- **AC-21** (US-3, OPS-38) **Renewed each morning.** Given the person read yesterday's row, **When** the job runs, **Then** the row is unread again, `creation` and `modified` are today's (re-read after writing), and the Home card says "Today". The bell shows **1**, not the number of days.
- **AC-22** (US-3, OPS-27, PRIV-6) **One row per person; writes only on change.** After 30 simulated daily runs the person has **1** row. A second run on the same day writes **0**, deletes **0**, and every untouched row's `modified` is unchanged.
- **AC-23** (US-M3, PRIV-8) **Nobody is reminded of a day they cannot fix.** One test per category, each asserting **no row and no date in any row**: (a) scans already pair (ALV-648: `held_day.paired_already`, `held_day.py:517-523`); (b) a request already waiting (`held_team._open_filters`, `held_team.py:51`); (c) an approved `Leave Application` covers the day; (d) the employee `status = "Left"` with a live `user_id`; (e) the day is a holiday of that employee's list (`held_day._holidays`). **Category (f), ALV-651 "scans never pair", is a GAP: no input defines how to recognise such a day (O-9).**
- **AC-24** (US-M1, PRIV-1, SEC-8) **Glance rule.** Over every sentence the slice can write for an employee or a supervisor, assert: no `₹` or `Rs`, no digit group that is an amount, no `employee_name` or supervisor name substring (seeded common-word name), no reason, no device id. File a fix whose reason is `<img src=x onerror=alert(1)>`, run the job and the supervisor-send path, assert that string appears in **no** `Notification Log.subject` and the rendered Home card has no `<img`. The supervisor's name appears only inside the opened sheet (AC-43).
- **AC-25** (US-3, P1, P2, P7, U6) Wording: no notice string contains `last warning`, `overdue`, `missed`, `forgot`, `ignored`, a count of misses, or the word `Held`; none is styled red. The opened sheet reads: `The machine has one scan for these days, so we cannot pay them yet. If the machine failed, choose "Machine not working" when you send the time.` + `Days: 4, 7 and 9 Nov.` + **Close** and **Open it**, right-aligned on one line. More than 3 dates: three dates and `and N more`.
- **AC-26** (US-M3) A person who leaves, goes on approved leave covering all their fixable days, or whose company switches held days or reminders off, has their row **deleted at the next run**. Oracle: row count.
- **AC-27** (US-3, OPS-20/38) **Fixing the last fixable day deletes or rewrites the row in the same request that files the fix.** Force the row removal to raise: the fix still saves, and one log line names the **row**, not the person. Oracle: row absent after the fix response; the Attendance Request exists.
- **AC-28** (US-M4, SEC-7, OPS-37) **No email, and the counter can rise.** With mail **not muted** and an enabled outgoing Email Account present: (1) **positive control first** - call `frappe.sendmail` once and assert `Email Queue` count rose by 1; if it did not, the test is void; (2) run the reminder job, the supervisor notice, the D3 notice and HR's approve path (**the arrear sweep is struck out 12 Dec 2026: Part 4 is out of scope, so there is no sweep to run**); assert the count is **unchanged**; (3) a static check: no `sendmail` and no reuse of `announcements._email` in any file this slice adds or changes (`announcements.py:458`). Frappe side, read in `hrlocal-bench` (frappe `988e54f`): `hooks.py:82` `notification_skip_email_types = ["Alert"]` and `is_email_notifications_enabled_for_type` returns False for it (`notification_settings.py:83-85`). **Not re-read on production Frappe by me; the coordinator did.**
- **AC-29** (US-13, SEC-6, OPS-28) **Switch first.** With the reminder switch off, or `alvoraa_hold_odd_punch_days` off, the job issues **no statement beyond the company list, one switch read per company, and the one delete AC-26 and AC-40 require**, and writes nothing new. **CORRECTED 12 Dec 2026 (coordinator).** The earlier wording said "and writes nothing" with no statement beyond the switch read, which contradicted AC-26 and AC-40: a company that switches off must have its existing rows **deleted once**. AC-26 wins. The delete is one statement and it runs once per company **per run**. **CLARIFIED 12 Dec 2026 (coordinator):** "silent" here means the job **writes nothing new** — it does **not** mean zero statements on later runs. The delete fires on every run of a switched-off company and matches zero rows from the second run onwards. Skipping it would require a read to find out whether anything is there, which costs the same one statement and buys nothing, and this AC forbids the extra statement anyway. So a test for this AC must expect **one delete per run, not zero on the second run**. The engineer found the earlier wording could be read either way and stopped instead of guessing, which was right; the ambiguity was the coordinator's. The engineer built it this way and said so in its hand-back. The worker re-reads the switch **before each chunk of 200**: flipping it off between chunk 1 and 2 makes chunk 2 do nothing.
- **AC-30** (US-3, OPS-27, 29, 30, 31; PRIV-7) **Safe to repeat and to kill.** Run twice: second run writes 0. Raise inside chunk 2 of 450 people, run again: the end state equals a clean run. One person's error is caught and counted; the rest are written. The enqueue sets `timeout` and its keyword arguments equal `{company}` only. The log line is `written N, deleted N, failed N, skipped N` with **no names, dates or amounts**. Statement count is the same for 20 and 200 people on 1 or 3 holiday lists, and rises only with the number of lists.
- **AC-31** (US-3, OPS-24, 25, 26) `hooks.py` has **exactly one** new line in `scheduler_events["cron"]` for parts 1 and 2 (`"0 7 * * *"`, default taken: 07:00 India time, Q-E), handing on to `long`. After migrate the `Scheduled Job Type` row is read back and its method and cron string quoted; the System Settings time zone and the server zone are quoted and 07:00 is shown to be India time. A missed tick is **not** backfilled for a past day; a second tick the same day does not enqueue again.
- **AC-32** (US-4, U7) "Open it" opens Attendance **on the oldest held month** (the link carries the month; the engineer decides how). Oracle: after tapping, the screen's month label is that month. For the supervisor, "Open it" is `/hrms-employee?held=team` and opens the held list.

### 7.3 Hand-over and the supervisor (US-5, US-6, US-9)

- **AC-33** (US-5) **Date.** For a day in month M, the hand-over date is `date(M+1, Payroll Runs On Day) - 5 days`. Day 8 and November: **3 December**. Day 3 and November: **28 November** (it falls in the same month; compute with dates, never by subtracting from the day number). Day empty: **no hand-over at all**: no supervisor row, no strip line, no "after" employee text, no date in any text. A value outside 1-28 on the server is treated as empty. **A held day from an earlier month is already past its hand-over date.** **Default taken (D-1): after the payroll date has passed, the sentence reads `Pay ran 8 Dec. N people, M days still need a time from you.`**
- **AC-34** (US-5, PRIV-3) The supervisor's notice reads `Pay runs 8 Dec. 3 people, 4 days need a time from you.` It counts **direct reports only** (`deep=False`), fixable days only, **no names**, one row renewed in place; with nothing left it is deleted. If an employee's `reports_to` changes on hand-over day, the new supervisor gets it at that run and the old row is deleted at the next run (X6).
- **AC-35** (US-5, X6, U1) An employee with no `reports_to`, or whose supervisor is not an Active employee with a login, **goes to HR's list and the row is marked `No supervisor on the portal`**. Oracle: HR's list row text.
- **AC-36** (US-6, US-9, SEC-5) Held list strip: `Pay runs 8 Dec. 3 people, 4 days need a time from you. Each time goes to HR to decide.` Rows: first name, date, machine scans, **an empty time field** (never pre-filled), hint `Enter the time you were told or saw.` The send bar says `3 people ready` and **Send 3 to HR**; over the cap: `2 at most in one send. The first 2 go now; 1 stay here for the next send.` where **2 comes from the server**. After a send: `3 sent to HR. The people are told.` With nothing left: `Nothing left here. All sent to HR.`
- **AC-37** (US-9, SEC-5) The cap is read **from the subject's company on the server at call time** and enforced in **both** `send_held` and `send_bulk` **(default taken, O-5)**. `send_held` takes the company's number (default 50): post 51 rows -> refused, **nothing filed**. `send_bulk` takes `min(that number, 20)`: post 21 rows -> refused. A company set to 7 refuses 8 on both; after the cap is edited in the browser's own copy -> still refused. The literals `BK_MAX = 20` (`portal.js:20065`) and `slice(0, 50)` (:19953, :19990) are gone; the client gets the number from the server. `held_team.MAX_ROWS` stays 50 (page length). Oracle: request count in Attendance Request, static grep.

### 7.4 Company settings (US-8, US-13)

- **AC-38** (US-8) The Company form's Held Days section shows the four fields with the designer's labels and help texts (01b section 6 and D5). Saving `Most People In One Bulk Send` = 80 is refused with `Most People In One Bulk Send can be 1 to 50. You entered 80.`; 0 is refused; empty is accepted and the server answers 20. `Payroll Runs On Day` = 31 is refused with `Payroll Runs On Day can be 1 to 28. You entered 31.`; 28 and empty are accepted. The Save is **refused, not clamped**.
- **AC-39** (US-8, OPS-44) On a site built as CI builds one: after migrate, the arrear and reminder switches are **1 where `alvoraa_hold_odd_punch_days` = 1 and 0 where it is 0**. **Then switch one off, run `bench migrate` again, read it back: still off.** A company that turns held days on **after** the migrate starts with both **off** (Q-C, default taken, extended to the reminder). Quote the stored values per company after the migrate on dev.
- **AC-40** (US-13, OPS-52b/c) Untick **Send Daily Held-Day Reminders**: at the next run that company's reminder and supervisor rows are **deleted once**, then the job does nothing for it. Empty **Payroll Runs On Day**: the supervisor notice rows are deleted the same way and no new ones appear.
- **AC-41** (US-13, OPS-45, 52e) Untick the arrear switch: the sweep returns after one switch read; a run in progress stops **within one person**; **arrears already written stay** until HR cancels them. The runbook lists them: Additional Salary with the arrear component, the arrear reference and a payroll date in the target month.
- **AC-42** (C-4, OPS-43) **Day-one backlog. REWRITTEN 11 Dec 2026 by decision S-1 — the old version is superseded and must not be tested.** `alvoraa_reminders_from` is set by the patch to **2026-12-01** at every company where `alvoraa_hold_odd_punch_days` is on. **Given** the Held days dated on or after 1 Dec 2026 (**re-measured on production 12 Dec 2026: 272 days across 154 people**, up from the 241 figure measured on 11 Dec; the count grows about 25 a day, so the test must read it, never hard-code it), **when** the job first runs, **then** every person with one of those days gets a reminder row, and the supervisor hand-over counts them too. **Given** a Held day dated **before** 2026-12-01 (November's and October's; **re-measured 12 Dec 2026: November 165 days / 52 people, down from 214 / 92 on 11 Dec because DTC is clearing them; October 1**), **then** no reminder row is written for it, because those days were paid by hand outside Alvora. **Given** the reminder switch goes off and then on again, `alvoraa_reminders_from` is **not** moved to today — it keeps its stored value, so switching off for a day does not silently discard a month. A client cannot change the date by posting a Company save (the `validate` hook restores it). **Superseded wording, kept so the change is visible:** *"Given 456 Held days older than `alvoraa_reminders_from`, when the job first runs, then it writes 0 reminder rows and 0 supervisor rows for days before that date. Given the switch goes off then on, `alvoraa_reminders_from` is today."* That version would have launched the reminder silent, because every December held day predates any switch-on date. The arrear sentence is also dropped: Part 4 is out of scope.

### 7.5 Telling the employee: counsel's condition (US-7)

- **AC-43** (US-7, D3, PRIV-4) Given a supervisor sends a time for Priya's 4 Nov, **Then, in the same request**, Priya gets one row `Your supervisor added 6:10 PM for 4 Nov. HR will decide. Tell HR if this is wrong.` Opened, the sheet reads `Mohan added 6:10 PM for 4 Nov. If this is not right, say so on the day and HR will see it.` with **Close** and **Open it**. **The row names no supervisor.** "Open it" opens the month that holds that day, where the existing "You said this is not right" flow is `[not verified by me]`.
- **AC-44** (US-7, PRIV-4) Force the notice write to raise: **the request is still filed**, the failure is logged (row and request named, not the person), and **the next job run creates the missing row**. Oracle: request exists; after the next run the row exists, found by `document_name` = the request name.
- **AC-45** (US-7, PRIV-5, **counsel 21 Nov, C-3**) A supervisor-filed time that HR approves is **(a)** included in `register_notice` rows for that month (`register_notice._changes`, `register_notice.py:225-249`: it skips only the employee's own) and **(b)** at a company where `alvoraa_print_change_notices = 0`, **named on the employee's payslip data for that month**. **(b) is NOT drawn in prototype-v1 and needs Surbhi's yes; it is the only thing that gives counsel's literal "register or payslip" wording an anchor when the register is off.** Until she decides, the test for (b) is written and **skipped with the reason** `awaiting decision D-4`; the bell notice (AC-43) is the only disclosure and ⚠ C-3 is the question for counsel. **A run on DTC today finds neither a register nor a payslip.**

### 7.6 HR (US-10)

- **AC-46** **OUT OF SCOPE. Deleted from the slice on Surbhi's decision, 12 Dec 2026 — the reviewer's F2: the line read every person in scope and 92 days of punches on a page load, it was never costed, and D-6 had already made it optional.** (Kept below for the record; do not build or test.) (US-10) On the existing `heldall` view, one line above the list: `At close: 11 days, 5 people. 1 with HR, 4 with a supervisor, 6 not sent.` The three buckets are disjoint and add to the days. **Default taken (D-6, needs the designer):** with HR = an open request exists; with a supervisor = no request, hand-over date reached, a reachable supervisor exists; not sent = every other held day (no supervisor, before hand-over, payroll day empty). Seed: one day in each bucket; assert 1/1/1 and the sum.
- **AC-47** **OUT OF SCOPE. Deleted from the slice on Surbhi's decision, 12 Dec 2026 — the reviewer's F2: the line read every person in scope and 92 days of punches on a page load, it was never costed, and D-6 had already made it optional.** (Kept below for the record; do not build or test.) (US-10, US-M5, PRIV-3) The line carries **counts only**, no names, no per-manager count, no "who ignored a reminder". It counts **only the HR caller's scope** (`_scope_conditions`); an HR login with no company and no branch sees **nothing**. A static test: no new endpoint or payload key returns a per-manager or per-person reminder count.
- **AC-48** (US-10) On Approve, HR sees: slip draft: `Approved. The day is paid on November's slip, which is still a draft.`; slip final and switch ON: `Approved. November's slip is final, so 4 Nov is added to December's salary as an Arrear line.`; slip final and switch OFF: `Approved. November's slip is final and the arrear switch is off, so nothing was added to any slip. Pay this day by hand, then tell Priya.` **Default taken (D-8): slip final, switch ON, and no later draft slip yet: `Approved. November's slip is final and no later slip is open yet, so 4 Nov will be added when December's slip is made.`** The server picks the sentence from the real slip state and the switch.
- **AC-49** (US-10, OPS-41, 42) **First half OUT OF SCOPE, 12 Dec 2026.** The two counts (`no open month`, `held again after payment`) lived on HR's close line, and that line was **deleted from the slice on Surbhi's decision, 12 Dec 2026** (see AC-46, AC-47). They were doubly out: both counts are produced by the arrear sweep (AC-59, AC-63), which is itself out of scope, so they could only ever have read 0. **Do not test them.** **The second half stays and is built:** HR's row shows `No supervisor on the portal` where it applies (AC-35).
- **AC-50** (US-12) HR's slip comment is one of two true sentences chosen **by the server** from the company switch: ON `Held days released after this slip was final are added to the next open month as an Arrear line.` OFF `Held days released after this slip was final are not added to any later slip. Pay them by hand.` It replaces the false sentence at `payroll_slip.py:459-464` (and the matching text at `payroll_month.py:209`). **Default taken: the ON sentence says "next open month"; the sweep's real rule is "first later month with a draft slip" (D-9).**
- **AC-51** (US-12) The payslip data returned to the portal carries the company's arrear switch, so the page never decides the sentence. `[UNVERIFIED - engineer to confirm whether `hr_api` already returns it]`.

### 7.7 The arrear (US-11a, US-11b, US-12)

Seed (8) and (9). **Every criterion in this block is about the money outcome, so it holds whether the build is a bespoke sweep or a Payroll Correction (O-10).**

- **AC-52** (US-11a, SEC-10, A10) **This is the criterion that fails today.** Given employee E, switch ON, **two** Held days D1 and D2 in November, November's slip **submitted**, December's slip a **draft**, and HR approves both **after** the arrear start date, **When** the sweep runs, **Then** the sum of E's arrear amounts dated in December equals `amount(D1) + amount(D2)`, **both** Attendance rows carry `alvoraa_arrear_ref`, and the record's Comment names both days. **Today** no code writes any arrear; and the obvious build - one `_set_additional_salary` call per day - keeps only the second (`payroll_slip.py:233-239`), so the sum is `amount(D2)` and the test fails. Oracle: Additional Salary rows by `docstatus` and amount, and the two refs.
- **AC-53** (US-11a, OPS-46) **Run again: 0 inserted, 0 cancelled, 0 amended**; every row's `modified` unchanged. Kill the sweep after 40 of 90 people and rerun: the end state equals a clean run and the first 40 are untouched.
- **AC-54** (US-11a) A third day approved later in the same month, slip still not submitted: the total becomes the three-day amount; the old record is cancelled and the new one is `amended_from` it; **net active total = three days, never four**.
- **AC-55** (US-11a, OPS-40) The sweep uses only the "Arrear" component. The engine's red and green lines, saved on the same slip, **never touch it**; a hand-typed Additional Salary of the same component with no arrear reference is **left alone**. If the component is missing or disabled, nothing is written and `component missing` is counted.
- **AC-56** (US-11a, OPS-41) **Target month** = the first month after the day's month in which the person has a **draft** Salary Slip. Nov final, Dec draft: the record is dated in December. **Never a month whose slip is submitted.**
- **AC-57** (US-11a) After the record exists and the December draft slip is re-saved (the sweep triggers the same refresh `held_day.refresh_draft_slip` uses, `held_day.py:599-617`), the slip's earnings contain the arrear line with the full amount.
- **AC-58** (US-11a, **main path at DTC**, Q-A) Given a site with **zero Salary Slips** and 456 Held days, some approved by HR, **When** the sweep runs, **Then** it writes **0** Additional Salary rows, raises no error, adds **0** Email Queue rows, logs `candidates 0`, and a second run is identical. A day whose own month has no submitted slip is **not a candidate**: it will be paid on its own month's slip when that is made.
- **AC-59** (US-11a, OPS-41, Q-A) Given a candidate (its slip is final) but **no later draft slip exists** (not made yet, or all later months final, or the person's relieving date is before the target month): **nothing is written**, `no open month` is counted, it shows on HR's close line (AC-49), and **the next day's sweep tries again** and writes it once a draft slip exists. Never a guessed date, never a closed month.
- **AC-60** (US-11a, **payroll correctness**, O-8) The arrear on the slip equals **the amount the day would have paid** (separate query in the test), **with the Arrear component's "Depends on Payment Days" ON, as DTC's reportedly is**. The test must show the slip line is the **full** amount, not scaled by that month's payment days (stock skips scaling only for `ref_doctype` Arrear / Payroll Correction / Employee Benefit Claim, `salary_slip.py:1850-1853`). **Blocked on O-8: the per-day figure.**
- **AC-61** (US-11a, SEC-9) The sweep **re-reads the approval**: a submitted Attendance Request for that employee and day with `alvoraa_review_status = "Approved"` (`attendance_correction.py:200,262`). Absent, declined, withdrawn or cancelled: **nothing written**. No whitelisted endpoint reaches the sweep (static check). The Salary Slip `validate` / `on_submit` path does not call it. Force the sweep to raise: **the slip still saves**. `ignore_permissions` appears only on the Additional Salary insert, submit and cancel. **A day released by machine punch, or by HR's `release_paired_day` (no request), is not an arrear candidate: default taken (O-11), not in the brief.**
- **AC-62** (US-11b, SEC-11, OPS-42) Given an arrear exists and the day returns to Held (`punch_fix.py:1518-1521` clears the release fields; or a reprocess), and the target month's slip is **not** submitted, **Then** the day leaves the person's total: the record is amended or cancelled, `alvoraa_arrear_ref` is cleared, and the net effect on the person is one payment or none, **never two**.
- **AC-63** (US-11b, OPS-42) Same, but the target slip **is** submitted: **nothing is cancelled**, one `held again after payment` is counted, and it shows on HR's close line. Never silent.
- **AC-64** (US-12) Switch ON, payslip: a tappable earnings line `Arrear: held day 4 Nov` with **Why?**; **Why?** reads `4 Nov was a held day. HR approved it on 10 Dec, after your November salary slip was final, so it is added to your December salary as a named line.` The held block reads `Held days, not paid: 3` ... `4, 7 and 9 Nov. These days were not paid on this slip. HR decides them. If HR approves one, it is added to your next open month as an Arrear line.` The amount appears **only** on the payslip, never in a notice. **Plural line (two days in one record) is not drawn: default taken (D-10) `Arrear: held days 4 and 7 Nov`.**
- **AC-65** (US-12) **Switch OFF: the word "Arrear" never reaches an employee.** Iterate every employee-facing string this slice can produce with the switch off and assert none contains `Arrear`. The payslip held block reads `... A day released later is not added to a later slip by itself. HR will tell you how it is paid.`
- **AC-66** (US-12) Employee notice on approval: draft slip `4 Nov is approved and paid in your November salary.`; final slip, switch ON `4 Nov is approved. It is added to your December salary.`; final slip, switch OFF `4 Nov is approved. HR will tell you how it is paid.` No amounts.

### 7.8 Unchanged behaviour, audit, retention, observability, release (all stories)

- **AC-67** (regression, X4) A supervisor's added time never blocks a slip, an HR-filed one still does (`punch_fix.refuse_slip_while_unconfirmed`, `punch_fix.py:1204`, unchanged by this diff); the `time_api` payload-key test is unedited; `held_team.MAX_ROWS` is 50. Oracle: the existing tests pass with no edit.
- **AC-68** (PRIV-6, counsel 5 years) The slice adds **no** delete, purge or anonymise path touching `Attendance` (release fields), `Attendance Request` or `Additional Salary` (static test). The walk **money -> day -> approval** works: from an Additional Salary the test reaches each day, each day's `attendance_request`, its `alvoraa_reviewed_by` and `alvoraa_reviewed_on`. **Reminder rows keep no history** (AC-22). Frappe deletes any Notification Log older than 180 days (`NotificationLog.clear_old_logs(days=180)`, read in `hrlocal-bench`, `notification_log.py:71`; whether Log Settings changes that number on DTC is **not checked**), which is why a renewed row resets `creation`. The D3 row is per event and may be deleted by that clean-up; the wage record is the Attendance Request, not the notice.
- **AC-69** (localisation, accessibility) Every new user-facing string goes through `_()` (server) or `drT` (client); a grep finds none outside. Banner states carry a glyph **and** words; **Show / Try again / OK** are real buttons, 44 px high, focus ring 3 px; sheets close on Escape and return focus to the row that opened them; field text 16 px. English only (all users are `en`, ALV-462).
- **AC-70** (release gate, OPS-49, 50, 51, 52) Not automated; the notes quote output and dates. (1) Dry run on a restored **copy** of DTC data per `REHEARSAL.md` (engineer reads it first): migrate; read the six fields per company; run the sweep for real on the copy; run it again (0 writes); kill and rerun once; tie the count and total to an independent query; reprocess one day; time it. (2) A DB backup is restored to a throwaway site and Salary Slip and Additional Salary counts match. (3) Rollback drill once on dev: switch each of reminders, payroll day, cap, arrear off in turn, run, read back, switch on, **timed**. (4) Landing proof per deploy: pin file, every app container's tag, new code in the container, `assets.json` match. (5) The five measurements of 07 §2 section 9 are run and quoted: M1 `month()` and the check, 20 calls each, p50/p95 (bar: check under 500 ms p95); M2 the number of distinct holiday lists; M3 the job's grouped query and whole run on the DTC copy (bar: under 60 s, DevOps' number, not a measurement); M4 the Attendance panel and Home on a Slow-3G profile before and after (budget 2.5 s p95, skeleton 300 ms); M5 `Email Queue` count before and after the first run (equal). **At DTC the dry run's honest result is "zero candidates" until slips exist; it is still required for any tenant that already runs payroll.**
- **AC-71** (OPS-47, 48) The daily run logs, with no names: reminder rows written / deleted / failed / skipped; arrears made / left alone / failed / no open month / held again after payment; a failed row reaches the health collection (`[UNVERIFIED]` that `health.collect_scheduled` can carry it; else one log line a day). A seven-day watch lists: `Email Queue` count equals its pre-release value (**any change is a stop**), the job logged by 07:30, rows written never exceed people with a held day, arrears made equals what HR can count by hand, and **one** report of a reminder about an unfixable day switches Part 1 off first.

---

## 8. Edge cases (the ones that happen)

| Case | Rule | AC |
|---|---|---|
| Payroll day 1-5 (hand-over falls in the previous month) | date arithmetic, not day subtraction | AC-33 |
| Payroll day empty | no hand-over, no date in any text, notice continues | AC-19, AC-33, AC-40 |
| Payroll date already passed, days still held | stays Held and unpaid; **nothing decides it by the clock**; HR's close line shows it | AC-33, AC-46 |
| Mid-month joiner, rehire | a rehired person is a new Active employee; old Left row gets nothing | AC-23(d) |
| Leaver with live login | no answer, no row, days to HR's list (settlement route is O-4) | AC-6, AC-23(d), AC-26 |
| Held day on a holiday or weekly off | not counted, not reminded (`_holidays`) | AC-23(e) |
| Approved leave covers a held day | not reminded | AC-23(c) |
| Two held days, one person, one month, both released late | one total, both pay | AC-52 |
| Third day added later in the month | total amended, never four | AC-54 |
| A day returns to Held after an arrear | total reduced; if slip submitted, flagged only | AC-62, AC-63 |
| Concurrent approvals of the same request | existing day-row lock in `send_held` (`held_team.send_held` commits before taking the day-row lock); the sweep is repeat-safe | AC-53 |
| Employee and supervisor both send for one day | the existing one-open-request rule: second is "Not sent. Already waiting with HR." `[ASSUMPTION: unchanged, not re-checked]` | AC-67 |
| Supervisor and employee in different companies | cap read from the **subject's** company | AC-37 |
| No `reports_to`, circular reporting line | HR's list `No supervisor on the portal`; a loop reaches nobody twice because `_reports_to(deep=False)` is one level | AC-35 |
| Employee has no login at all (R-3) | supervisor acts; D3 and dispute path do not reach them; register route is the substitute | AC-45, R-3 |
| 29 held days for one person | three dates and `and N more` | AC-25 |
| Holiday list differs per person | holidays looked up once per distinct list | AC-30 |
| DST / time zone | India has no DST. The cron string's zone is **read and quoted**, not assumed | AC-31 |
| Company turns held days on after the migrate | both new switches start off; dates set when each is first ticked | AC-39, AC-42 |
| Switch flipped mid-run | re-read per chunk (reminder) and per person (arrear) | AC-29, AC-41 |
| Back-dated approval | counts only if approved on/after the arrear start date | AC-42 |
| Salary component "Arrear" missing | nothing written, counted | AC-55 |
| Cancelled and amended documents | an amended request is a new approval, re-read by the sweep | AC-61 |
| Bulk import of Attendance | the reminder reads current rows each run; nothing is stored | AC-22 |

## 9. Non-functional requirements for this slice

| Item | Number / rule | Source |
|---|---|---|
| Volume (Stakeholder, 11 Dec) | DTC: 496 employees, 457 logins, 456 held days, 196 people; reminder rows at most one per person plus one per supervisor, so about 200 to 500 rows, **not 50,000 a year** | 07 §2 |
| Check call | about 4 statements, same for 1 and 6 months; **under 500 ms p95** on a DTC copy (to be measured); no server cache, no client cache beyond the open panel; POST; Guest refused; no `Cache-Control: public` | OPS-32 to 36 |
| Banner | skeleton within 300 ms; no green while waiting; total panel under 2.5 s p95 on 3G | nfr-budget (read by DevOps) |
| `notices_feed` | at most 14 statements | AC-17 |
| Daily job | `cron` on `default` only enqueues; the work runs on `long`; commit every 200 people; per-person isolation; timeout set (proposed 900 s) against a bar of under 60 s on a DTC copy | OPS-24, 29 |
| Arrear sweep | own job on `long`, never inside slip save; tens of documents in under a minute (DevOps' number, not a measurement) | OPS-40, 49 |
| Page lengths | the held list stays at 50 rows | SEC-5 |
| Rate limit | no new limit; `/api/` zone 120 requests a minute per address (`nginx.conf:82`, per 07); one store on shared Wi-Fi may reach 429, which shows grey | OPS-36 |
| Rollback | each part off in 15 minutes with no deploy, except Part 0 (**no switch; a named exception that Surbhi accepts or rejects, O-12**) | OPS-52a-e |
| Sensitive data | the check answer, the notice rows, the arrear: sensitive (pay-related). Not cached, no names or amounts in a notice, job arguments are the company name only | 01c section 2 |

## 10. Data migration and backfill

| What | For existing tenants | Rollback |
|---|---|---|
| Six Company fields, one Attendance field | created by `after_migrate` (same list as the held settings) | the fields stay; values are inert when the switches are off |
| Two switches | **one-time patch in `patches.txt`** sets both to 1 only where `alvoraa_hold_odd_punch_days` = 1 (today: DTC, per Stakeholder). **Not** `after_migrate`; **not** the column default | untick; a later migrate does not undo it (AC-39) |
| Two start dates | the patch sets both to the migrate date for those companies | edit by ticking the switch off and on |
| Held days already on the books | **nothing is recomputed or backfilled.** The 456 days stay as they are | - |
| Reminder rows | none exist; created by the first 07:00 run, only for days on/after the start date | the job deletes them when the switch goes off (AC-40) |
| Arrears already written | none exist | cancel by hand using the runbook list (AC-41) |

## 11. Notifications and messages (copy is from `01b`; `|` = not drawn, default taken)

| Trigger | Recipient | Exact copy | Must never contain |
|---|---|---|---|
| Daily reminder, before hand-over | the person | AC-19 | amount, reason, supervisor name, a count of misses, the word Held |
| Daily reminder, after hand-over | the person | AC-20 | same |
| Opened reminder sheet | the person | AC-25 | fault wording |
| Hand-over | the supervisor | AC-34 | any employee name |
| Supervisor sent a time | the employee | AC-43 (row has no name; sheet names the supervisor) | amount |
| Approved, slip draft / final+ON / final+OFF | the employee | AC-66 | amount; the word Arrear when OFF |
| Approve message | HR | AC-48 | - |
| Banner, first-sight, bulk bar, errors | on screen | AC-8 to AC-13, AC-36, AC-38 | - |
| Email, SMS, WhatsApp, push | **none** | - | AC-28 |

## 12. Audit and traceability of events

A year later, "why is this on my payslip, who decided?" is answered from documents, **not logs** (the security log rotates at 100 KB with 20 backups, `access.py:49-53` per 01c): Additional Salary <- `alvoraa_arrear_ref` -> Attendance -> `attendance_request` -> `owner` (who typed), `alvoraa_reviewed_by` / `_on` (who approved, when), the reason, and the three release fields (before/after). Refusals write one `SEC-17` line. No new audit DocType (01c subtract pass).

## 13. Compliance-impact sub-analysis (built on 01c; I am not a lawyer)

### 13.1 Data touched
| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Held-day count per earlier month (check answer) | sensitive | tell the person or someone entitled to act for them | employment; recorded in 01c; no new basis | **No.** Derived, not stored |
| Reminder / supervisor rows | sensitive (reveals unpaid dates) | tell the person | same | No: one row per person, no history |
| Supervisor-supplied time and reason | sensitive, wage record | correct a wage record | counsel 21 Nov | No: existing Attendance Request |
| Arrear (Additional Salary) and `alvoraa_arrear_ref` | sensitive, money | pay a day approved late | wage record, 5 years (counsel) | New *derived* record, no new personal data |
| Six Company settings | internal | configuration | - | No personal data |
**No new personal data is collected.** Nothing in the slice cannot be done with data already held.

### 13.2 Obligations engaged
| Obligation | Source | What this slice must do | Feature |
|---|---|---|---|
| DPDP s.8 minimisation, storage limitation | baseline (stale past 90 days) | no history, no amounts in notices | PRIV-1, 6; AC-22, 24 |
| Counsel 21 Nov: manager addition needs HR approval, mandatory reason, shown on register or payslip; no employee Confirm | counsel via Surbhi, unsigned | HR approves; reason mandatory (existing); **disclose** | AC-43, AC-45; compliance-feature-map row to check: register notice (slice 088), which is **off at DTC** |
| Counsel: wage and attendance records at least 5 years | counsel via Surbhi | no purge | AC-68 |
| Code on Wages timing of payment | **not decided** | Q8 still unsent | O-6 |
| CERT-In, GDPR, EU AI Act | baseline | **not engaged** (no model, no automated decision) | - |

### 13.3 Visibility delta
Who can see something new: **the person** sees their own unpaid days across months (they could already open each month); **a supervisor** sees a count of people and days (they already had the list); **HR** sees a counts line. **Must not see:** a colleague, a non-report, store HR with no scope, a leaver, any manager's per-person or per-manager reminder count, any amount outside the payslip. Administrator reads every Notification Log row (01c 0.5): only dates-only wording limits that.

### 13.4 Decision automation
The system **does not decide** anything about a person. It reminds, it hands a list to a human, and it writes an arrear **only after HR has approved**, and cancels it when the day goes back to Held. Accountable human: the HR approver. The employee is told (AC-43, AC-66) and contests by saying the time is wrong on the day, which HR sees. **A held day is never turned into Absent or Present by date.** The arrear switch **defaults ON** is Surbhi's decision (R-1, taken before counsel answered Q8).

### 13.5 Retention and deletion
Reminders: kept only while open, deleted when fixed; nothing survives an erasure request because nothing is kept. Decision-bearing records (Attendance release fields, Attendance Request, Additional Salary) are kept at least 5 years and survive erasure. Frappe's own clean-up deletes Notification Log rows over 180 days (AC-68).

### 13.6 Open compliance questions
| Question | Who decides | Blocks |
|---|---|---|
| C-1: is "keep no reminder history" right under DPDP Rule 6? | counsel; Surbhi asks | nothing (conservative side) |
| C-2 / Q8: paying a worked day in the next month's run after approval | counsel; Surbhi accepted the risk (R-1) | my sign-off on Part 4 going live |
| **C-3: is a bell notice enough to meet counsel's "register or payslip" condition when the register is off?** | counsel; Surbhi asks | Part 2 at any company with the register off |
| C-4 / Q5: send the backlog or start from the switch-on date | Surbhi | the first live run. **Default taken: start from the switch-on date** |

### 13.7 AI features
None. Nothing here sets a rating, infers emotion or voice, monitors passively or ranks a person. Part 1 is a rule (a date and a count), not a model. **Prohibitions: no requirement in the brief needs one.**

---

## 14. Words and rules the design did not draw (defaults taken; Surbhi or the designer overturns)

> **APPROVED by Surbhi, 11 Dec 2026 — "Approved".** Every default in this section stands as written,
> after I put D-4, D-6 and D-11 to her by name with their consequences. The brief is approved in the
> same breath (`01-product-brief.md` now reads `status: APPROVED`). The arrear rows **D-7, D-8, D-9 and
> D-10 are out of scope** with Part 4 and are not approved or rejected — they move to the arrear slice.
>
> **Three of these carry a consequence worth re-reading before you build them:**
> - **D-4** — the payslip naming a supervisor-added approved day when the register notice is off. Its
>   test was written **skipped**. It is now approved, so **unskip it**: December's payroll runs in Alvora,
>   so a payslip exists to carry the line, and with DTC's register off this is the only place counsel's
>   disclosure condition can be met besides the bell notice (D3). Treat AC-45 as live, not deferred.
> - **D-6** — the supervisor's closing summary. The prototype's "1 with HR, 4 with a supervisor, 6 not
>   sent" split **cannot be derived from the data as drawn.** Approving the default means AC-46's
>   definition wins and **the prototype's numbers are not what ships.** Flag it to the designer so
>   prototype-v2 matches, rather than leaving the drawn screen wrong.
> - **D-11** — the company cap governs **both** sends, so the held list's page drops from 50 rows to the
>   cap (default 20). The designer wrote that "a cap of 5 must not make a five-row list"; approving
>   "both" overrides that. **Build it, and raise it at review** so it is a seen decision, not a drift.


| # | Gap | Default taken | Where |
|---|---|---|---|
| D-1 | Supervisor notice after the payroll day has passed | `Pay ran 8 Dec. N people, M days still need a time from you.` | AC-33 |
| D-2 | Banner with three or more earlier months, or a previous-year month | list months with "and"; add the year when not this year | AC-9 |
| D-3 | Banner and first-sight line when the viewer is a manager or HR | person's name in the sentences; first-sight line for self only | AC-10, AC-13 |
| D-4 | Payslip names a supervisor-added approved day when the register notice is off (PRIV-5) | specified, **test skipped until Surbhi decides** | AC-45 |
| D-5 | Employee text when no reachable supervisor exists | before-hand-over sentence without a date | AC-20 |
| D-6 | Close line's three buckets | defined in AC-46; the prototype's 1/4/6 split cannot be derived from data as drawn | AC-46 |
| D-7 | Arrear switch help text still says "off by default, counsel first" | replaced (section 5.1) | AC-38 |
| D-8 | HR message when final slip, switch ON, no later draft slip yet | sentence in AC-48 | AC-48 |
| D-9 | HR slip comment says "next open month", the sweep uses "first later month with a draft slip" | accept the shorter words | AC-50 |
| D-10 | Payslip line when one record holds two days | `Arrear: held days 4 and 7 Nov` | AC-64 |
| D-11 | Which of the two sends the cap governs | both (O-5) | AC-37 |
| D-12 | Pin order, announcement vs held-day row | announcement first (PM's call is open) | AC-18 |

**Defaults carried from DevOps and security (each a default taken):** Q-B approved-at = Attendance Request `alvoraa_reviewed_on`; Q-C a company turning held days on after the migrate starts with arrear **off** (and reminders off); Q-D "added by the next morning" is acceptable (the sweep is the only trigger, so HR's approve message says "added" when a draft slip exists, "will be added" otherwise); Q-E 07:00 India time; C-4 start from the switch-on date; Q-A with no later draft slip write nothing, count it, retry daily.

## 15. Open questions (owner, and what each blocks) - **not mine to decide**

| # | Question | Owner | Blocks |
|---|---|---|---|
| O-1 | Brief Q1: where the payroll date lives. Drawn as a Company Int (option A) | Surbhi; DTC HR supplies the number | Part 2 going live anywhere. Empty works safely |
| O-2 | Brief Q4: **the DTC payroll go-live date. Unknown. Surbhi to supply.** | Surbhi | the real deadline for Parts 2 and 4 |
| O-3 | Brief Q7 (part): HR "no answer" before payroll: who pays what | Surbhi, HR | nothing built; the day simply stays Held |
| O-4 | Brief Q7 (part): a leaver's held days and the final settlement | Surbhi, HR | the leaver branch past "reminders stop" |
| O-5 | One cap for two sends: do the held list's 50 and the bulk send's 20 both become the company number? | Surbhi | AC-37 |
| O-6 | Brief Q8: counsel on next-month payment (**still unsent**) | Surbhi to counsel | my sign-off on Part 4; not the build |
| O-7 | C-1, C-3 (counsel); R-2, R-3, R-4 (residual risks only Surbhi can accept) | counsel; Surbhi | C-3: Part 2 where the register is off |
| O-8 | The per-day arrear amount: Rs 830 (base / 26, brief) or base over the days in that month (ALV-518, reprocess)? And is DTC's "Arrear" "Depends on Payment Days" ON? | Surbhi, DTC payroll | AC-60, Part 4 amounts |
| O-9 | How to recognise an ALV-651 day ("scans never pair") so it is skipped | engineer with Surbhi | AC-23(f) |
| O-10 | Bespoke sweep, a draft stock **Payroll Correction**, or HR using Payroll Correction by hand (bad news 9) | Surbhi | the shape of Part 4; all AC-52 to AC-66 hold for any |
| O-11 | Should a day released by HR's paired-day release or a machine punch after a final slip also be an arrear? Brief says only approved requests | Surbhi | AC-61 |
| O-12 | Accept that Part 0 has no off switch (OPS-52a, a named budget exception) | Surbhi | release |
| O-13 | Pin order between an announcement and a held-day notice | the PM | AC-18 |
| O-14 | ~~Does the slice 088 register notice get switched on at DTC?~~ **ANSWERED by measurement, 11 Dec 2026 (main session, read-only on production).** The DTC Company record reads `alvoraa_hold_odd_punch_days = 1` (held days ON) and `alvoraa_print_change_notices = 0` (**the register notice is OFF**). Combined with zero Salary Slips, **counsel's 21 Nov disclosure condition is met nowhere at DTC today.** So AC-45 is not hypothetical and D3 is load-bearing. What remains for Surbhi is not the fact but the response: switch the register on, accept the bell notice as the disclosure, or ask counsel (C-3). | Surbhi, counsel | AC-43, AC-44, AC-45 |
| O-15 | U5 Hindi "out" and U9 CXO "out" are the PM's calls in the brief; Surbhi's confirmation is not in the inputs I read | Surbhi | nothing |
| O-16 | Brief Q9: how many of the 92 November people and their supervisors signed in this month | engineer, one count | whether Part 1 earns its place |
| O-17 | X8: does HR have a bulk approve (three supervisors send 60 rows)? **Not checked.** A gap if not | Surbhi | no AC; HR approves one at a time today (`decide`, `attendance_correction.py:2253`) |

## 16. Assumptions
- `[ASSUMPTION]` A day becomes Held the morning after (not checked).
- `[ASSUMPTION]` The supervisor is the `reports_to` person; `_team` reads direct reports (`held_team.py:42`, confirmed).
- `[ASSUMPTION]` A Salary Component named "Arrear" exists at DTC (seen only in tests; not checked on DTC).
- `[ASSUMPTION]` DTC payroll periods are calendar months (the same assumption `payroll_slip.py` makes).
- `[ASSUMPTION]` The existing "You said this is not right" flow is reachable from the day panel (design says so; I did not read it).
- Not checked: the running portal, any login, DTC's data, the Log Settings days value, `hr_api`, `attendance_analytics`' branch gate.

---

## 17. Traceability

**Read this first.** "covered" means **an AC is written**. **No test for this slice exists yet.** Each AC-n becomes one or more tests named `test_ac_<n>_...` in `alvoraa_portal/alvoraa_portal/tests/test_slice_104_*.py` (proposed), to be written by the test engineer, and each must be shown to fail for the right reason before it counts. Until then no row below is a claim that a test exists. **Status:** covered / GAP (no AC, with reason) / DECISION (the user's call is open).

### 17.1 Brief

| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Brief | Part 0b: banner counts every open month; never "No held days" while an earlier month holds some; tap opens oldest | US-1 | AC-1 to AC-12 | covered |
| Brief | Part 1: one notice per person, renewed each morning, one grouped query, skips unfixable, text changes at hand-over, ends on fix / leaving / held off | US-3, US-M3 | AC-14 to AC-32 | covered |
| Brief | Part 1: "a one-line pointer on the live Home page" | US-3 | AC-15, AC-18 (the pinned row **is** that pointer; no other Home block) | covered |
| Brief | Part 2: hand-over push, held list opens on supervisor rows, reuse `send_held`, employee told | US-5, 6, 7 | AC-33 to AC-37, AC-43 to AC-45 | covered |
| Brief | Part 3: cap per company, default 20, floor 1, ceiling 50, server-enforced, screen reads server, 50-row page fixed | US-8, 9 | AC-37, AC-38 | covered (O-5) |
| Brief | Part 4: arrear after a final slip, reuse replace path, own job, reprocess cancels | US-11a, 11b | AC-52 to AC-63 | covered; **shape open (O-10), amount open (O-8)** |
| Brief | Decision 1 daily reminders | US-3 | AC-21, AC-31 | covered |
| Brief | Decision 2 supervisor raises, HR approves, nothing new | US-6 | AC-36, AC-67 | covered |
| Brief | Decision 3 five days before cutoff | US-5 | AC-33 | covered; the date is O-1, O-2 |
| Brief | Decision 4 cap per company | US-9 | AC-37, AC-38 | covered |
| Brief | Decision 5 one slice | - | order of work in section 18 | covered |
| Brief | Decision 6 arrear per company | US-8 | AC-38, AC-39 | covered |
| Brief | Decision 7 Part 0 first | - | section 18 | covered |
| Brief | Decision 8 arrear ON where held days on, OFF elsewhere | US-8 | AC-39 | covered |
| Brief | Decision 9 design D1, D2, D3 approved | US-1, 2, 7 | AC-8 to AC-13, AC-43 | covered |
| Brief | Decision 10 reminder switch, read before any query | US-13 | AC-29, AC-39, AC-40 | covered |
| Brief | Premise correction: DTC has no payroll; no AC says money is withheld today | all | AC-58 (main path), section 0 | covered |
| Brief | Premise: Q-A "no later open slip" is the normal case | US-11a | AC-58, AC-59 | covered |
| Brief | Premise: payroll-day field empty means no hand-over; go-live date unknown | US-5, US-8 | AC-33, AC-40; O-2 | covered; date is Surbhi's |
| Brief | Worked example (Priya, Mohan, Neha) | US-3, 5, 6, 7 | AC-19, 20, 34, 36, 43, 48, 66 | covered |
| Brief | Section 10 success measures | - | AC-71 (counts); targets are proposals | covered (measures), targets not ACs |
| Brief | Section 10 guardrail "reminder about an unfixable day = 0" | US-M3 | AC-23, AC-71 | covered; (f) GAP O-9 |
| Brief | Kill criteria 1-6 | - | AC-71 (5), AC-62/63 (4), release gate AC-70 | covered as stop conditions, not ACs for 1-3, 6 (decisions after measuring) |
| Brief | Q1 | - | - | DECISION O-1 |
| Brief | Q2 channel | - | AC-28 (bell only) | covered (bell); channel beyond bell DECISION, out of scope |
| Brief | Q3 arrear default | - | AC-39 | covered (decision 8 closes it) |
| Brief | Q4 go-live date | - | - | DECISION O-2 |
| Brief | Q5 backlog | - | AC-42 | covered (default taken) |
| Brief | Q6 supervisor-filed time announced | - | AC-43 | covered (D3 closes it) |
| Brief | Q7 leaver, HR no-answer | - | AC-26, AC-33 | partly covered; settlement DECISION O-3, O-4 |
| Brief | Q8 counsel | - | - | DECISION O-6 |
| Brief | Q9 sign-in count | - | - | DECISION O-16 (engineer's count, no AC) |
| Brief | Out of scope list (ALV-651, auto-Absent, email unmute, WhatsApp, Hindi, ranking, next-day button) | - | AC-28 (no email), AC-47 (no ranking); the rest are absences | covered / not adopted by the brief |

### 17.2 Prototype screens (`prototype-v1/index.html`; screen ids are mine)

| Screen | Story | AC | Status |
|---|---|---|---|
| S1 Employee Home: Notices card, pinned row, bell, notice sheet (reminder, "sup" and approved kinds) | US-3, 4, 7 | AC-15, 18, 19, 20, 25, 32, 43, 66 | covered |
| S2 Employee Attendance: banner states A, B, C, D, earlier-month sentence, Show, first-sight line | US-1, 2 | AC-8 to AC-13 | covered |
| S3 Employee Payslip: Arrear line, Why? sheet, held block (ON and OFF) | US-12 | AC-64, AC-65 | covered |
| S4 Supervisor Home + hand-over sheet | US-5 | AC-34, AC-32 | covered |
| S5 Supervisor held list: strip, rows, empty time, bulk bar, over-cap line, "Nothing left here. All sent to HR." | US-6, 9 | AC-36, AC-37 | covered |
| S5a Day panel "Add missing time" (**not redrawn in the prototype; existing**) | - | AC-67 (unchanged) | covered |
| S6 HR Company - Held Days (three fields drawn; fourth from D5; two date fields are mine) | US-8 | AC-38, AC-39 | covered; the two date fields are **not in the prototype** (parity: Surbhi's yes, D-13 below) |
| S7 HR close line, requests waiting, Approve, three messages | US-10 | AC-46 to AC-49 | covered |

**D-13.** The two server-owned date fields (`alvoraa_reminders_from`, `alvoraa_arrear_from`) are my addition to carry C-4 and OPS-43. They are read-only and not shown in a way a user acts on. Surbhi can drop them by choosing to send the backlog and to sweep the past.

### 17.3 Security, privacy and DevOps (every item)

| ID | AC | Status |
|---|---|---|
| SEC-1 | AC-3, 4, 5, 6 | covered |
| SEC-2 | AC-6, 7, 12 | covered |
| SEC-3 | AC-2 | covered |
| SEC-4 | AC-12 | covered |
| SEC-5 | AC-37, 38 | covered |
| SEC-6 | AC-26, 29 | covered |
| SEC-7 | AC-28 | covered |
| SEC-8 | AC-24 | covered |
| SEC-9 | AC-61 | covered |
| SEC-10 | AC-52, 53, 54, 68 | covered. **SEC-10 as written says one record per day; this spec writes one per person per month (the coordinator's instruction, and OPS-40). The walk to each day is preserved through `alvoraa_arrear_ref`. SEC-10's intent (both days pay, the chain is walkable, no duplicates) is met; its literal wording is not. Flag for the security engineer** |
| SEC-11 | AC-62, 63, 71 | covered |
| PRIV-1 | AC-24 | covered |
| PRIV-2 | AC-13 | covered |
| PRIV-3 | AC-34, 47 | covered |
| PRIV-4 | AC-43, 44 | covered |
| PRIV-5 | AC-45 | covered; **(b) awaiting decision D-4** |
| PRIV-6 | AC-22, 68 | covered |
| PRIV-7 | AC-30, 71 | covered |
| PRIV-8 | AC-23 | covered; (f) GAP O-9 |
| C-1 / C-2 / C-3 / C-4 | section 13.6; AC-42 (C-4), AC-45 (C-3) | C-4 covered; C-1, C-2, C-3 DECISION |
| R-1 | section 13.4 | accepted by Surbhi (01c) |
| R-2, R-3, R-4 | section 13, O-7 | DECISION: unaccepted until Surbhi says |
| R-5 | AC-68 (no purge) | covered as a rule, not a control |
| Abuse cases A1, A2, A6, A10, A11, A12 | AC-5, AC-4, AC-6, AC-52, AC-62, AC-24 | covered |
| Abuse A3 | AC-34 (counts, no names) | covered |
| Abuse A4 (invented times) | AC-36 (empty field), AC-43 (employee told), R-3 | covered; the aggregate check is out of scope (brief P5) |
| Abuse A5 (shared handset) | AC-24 | covered |
| Abuse A7 (Administrator reads rows) | AC-24 | covered; only mitigation |
| Abuse A8 (guest) | AC-6 | covered |
| Abuse A9 (day-one flood) | AC-29, AC-42 | covered |
| OPS-24 to 26 | AC-31 | covered |
| OPS-27 | AC-22, 30 | covered |
| OPS-28 | AC-29 | covered |
| OPS-29 to 31 | AC-30 | covered |
| OPS-32 to 36 | AC-6, 7, 11, 12 | covered |
| OPS-37 | AC-28 | covered |
| OPS-38 | AC-21, 22, 27 | covered |
| OPS-39 | AC-17, 18 | covered |
| OPS-40 | AC-52 to 55 | covered |
| OPS-41 | AC-56, 59 | covered |
| OPS-42 | AC-62, 63 | covered |
| OPS-43 | AC-42, AC-70 (count shown to Surbhi before release, "M9") | covered |
| OPS-44 | AC-39 | covered |
| OPS-45 | AC-41, 55 | covered |
| OPS-46 | AC-53 | covered |
| OPS-47, 48 | AC-71 | covered |
| OPS-49, 50, 51 | AC-70 | covered (manual gate, not automated) |
| OPS-52a | none | DECISION O-12 (no switch; named exception) |
| OPS-52b, 52c, 52d, 52e | AC-40, AC-40, AC-38, AC-41 | covered |
| OPS-1 to 23 (earlier stages) | restated by OPS-24 and later per 07 §3 section 10; OPS-4 (do frontline staff have a login) = O-16 | covered / DECISION |
| DevOps Q-A, B, C, D, E | defaults in section 14; AC-59, 42, 39, 66, 31 | covered (defaults taken) |
| Coordinator addition: `document_type` registered, handled in `OWN_COPY` and `unread_total`; feed returns it for employee **and** supervisor; ceiling 14; `Alert`, no `sendmail`, positive control; 180-day clean-up | AC-14, 15, 16, 17, 28, 68 | covered |
| Coordinator finding 1 (one record per person per month; a criterion that fails today) | AC-52 | covered |
| Coordinator finding 2 (counsel's condition, D3 as the control, cross-reference C-3) | AC-43, 44, 45 | covered; **gap between D3 and counsel's literal wording is bad news 1** |
| Coordinator finding 3 (Alert never emails, both testable) | AC-28 | covered |
| Coordinator finding 4 (180-day clean-up) | AC-68 | covered |

### 17.4 Persona scenarios (brief section 14), plus ones I found

| Scenario | Story | AC | Status |
|---|---|---|---|
| X1 first run with 456 held days | US-11a | AC-58, AC-70 | covered for DTC today; go-live date DECISION O-2 |
| X2 late fix, switch off | US-12 | AC-65, AC-66, AC-48 | covered |
| X3 reprocess returns an arrear-paid day to Held | US-11b | AC-62, 63 | covered |
| X4 slip-submit gate | - | AC-67 | covered (regression) |
| X5 leaver | US-M3 | AC-23(d), AC-26, AC-6 | covered; settlement DECISION O-4 |
| X6 transfer on hand-over day | US-5 | AC-34 | covered |
| X7 day-one backlog | - | AC-42 | covered (default) |
| X8 several managers each send 20 | - | - | **GAP:** bulk approve not checked; DECISION O-17 |
| X9 other tenants, held days off | US-13 | AC-29 | covered |
| X10 notice rows grow | US-3 | AC-22 | covered |
| X11 approved leave covers the day | US-M3 | AC-23(c) | covered (the brief's "not checked" is now a test) |
| U1 not signed in since October | US-5 | AC-35, AC-34 | covered by the supervisor step; channel DECISION (brief Q2) |
| U2 manager types a time he does not know | US-6 | AC-36, AC-43, AC-45 | covered |
| U3 the six whose scans never pair | US-M3 | AC-23(a)(b) | **partly GAP: the ALV-651 recognition rule, O-9** |
| U4 shared phone | US-3 | AC-24 | covered |
| U5 Hindi first | - | AC-69 (English only) | DECISION O-15 (brief says out) |
| U6 29 of 30 days held | US-3 | AC-25 | covered |
| U7 8-10 taps; proof | US-4 | AC-32 | covered for the route; slice 103 proof question is not this slice's |
| U8 HR one line, not a page | US-10 | AC-46 | covered |
| U9 CXO looks once a month | - | permission matrix: no new surface | DECISION O-15 (brief says out) |
| P1 daily message feels like watching | US-3 | AC-25 | covered |
| P2 "you forgot" when the machine failed | US-3 | AC-25 | covered |
| P3 a boss writes my hours | US-7 | AC-43 | covered |
| P4 manager made the payroll chaser | US-M5 | AC-47 | covered |
| P5 round shift end for a favourite | - | AC-36 (empty field), AC-43 | partly: the aggregate check is DECISION (brief out, 01c agrees) |
| P6 first look at earlier months | US-2 | AC-13 | covered |
| P7 the word "Held" | US-3 | AC-25 | covered (notices; the drawn banner keeps the word) |
| P8 HR blamed for 456 days | US-10 | AC-46, 47 | covered |
| P9 invent a time to be paid | US-6 | AC-36, AC-61, AC-43 | covered (HR approval stays human; proof setting exists, slice 103) |
| **New S1** HR login with no company and no branch | US-M2 | AC-5, AC-47 | covered |
| **New S2** two held days, one month, both late | US-11a | AC-52 | covered |
| **New S3** arrear component scaled by payment days | US-11a | AC-60 | covered, blocked on O-8 |
| **New S4** nothing is delivered because `document_type` is not registered | US-3 | AC-14, 15, 16 | covered |
| **New S5** payroll date empty | US-5 | AC-33 | covered |
| **New S6** no slips at all (DTC today) | US-11a | AC-58 | covered |
| **New S7** held day approved by HR with no request (paired-day release) | US-11a | AC-61 | DECISION O-11 |
| **New S8** a second person approves what the first typed (self-approval) | - | existing `refuse_own_decision` | covered by existing control; no new AC |

**Gaps, listed:** X8 (bulk approve, not checked); U3/PRIV-8 (f) (how to recognise an ALV-651 day); OPS-52a (no Part 0 switch, a named exception awaiting Surbhi); Everything else has an AC.

---

## 18. Order of work (recommendation, one slice)

0b (check, banner, first-sight) -> 3 and 2 (settings, cap, hand-over, D3) -> 1 (reminder job) -> 4 last, after O-8 and O-10 are answered and the dry run (AC-70). Part 0a is shipped (`15f230196`, ALV-653); `05-review.md` finding F1 is the reason 0b is here.

## 19. Subtract pass

Removed from my own draft: a "reminder history" count per company (01c refuses it); a `dry_run` flag; a second cron line; an `Arrear` DocType; a per-day Additional Salary (cannot work); a payslip "held days paid" list for ordinary approvals (not asked); a snooze; a Home block of our own; a Hindi build; an AC for the existing day panel (not redrawn, regression only); a separate edge-case AC for every holiday permutation (one rule, AC-23(e)). **Kept** the two date fields and the Attendance link field, each because a named requirement (C-4, OPS-43, the audit walk) fails without it, and each is flagged for Surbhi to overturn. **Not removed but should be questioned:** Part 4 as a whole at DTC today, where it has no candidates and a stock mechanism may already do it (bad news 9).

## 20. Definition of Ready check

| Box | Result |
|---|---|
| Brief: one user, one outcome; job in her words; competitive analysis; Kano; persona enhancements; WOW; flowchart; out of scope; **approved** | **Brief present with all of these. "User approved the brief": the file says `status: draft`; her ten decisions are carried; I did not see an explicit approval line. Not ticked.** |
| Design: clickable prototype exists and reviewed | ticked: `prototype-v1/index.html`; design checked D1, D2, D3, D5 approved (01b section 11, Stakeholder) |
| Design: feedback logged in `ux-learnings.md` | **not checked** (the file shows modified in git; I did not read it) |
| Design: every state designed | **partly**: section 14 lists seven undrawn states/words (D-1 to D-12) |
| `01c` written with SEC and PRIV | ticked |
| `07-devops-inputs.md` sections 1-3 with OPS | ticked |
| Gap analysis (verified in source) | ticked, section 2, with the Payroll Correction finding (read in `hrms/hrms/payroll/doctype/payroll_correction/`) |
| Epic and stories: named personas, INVEST, sized, linked, "must not" stories | ticked |
| Every story has Given/When/Then with an observable oracle | ticked |
| Traceability complete | **ticked with listed gaps** (section 17.4 end) and open decisions |
| Permission matrix with negatives | ticked, section 6 |
| State diagram with actors, guards, refusals, AC | ticked, section 3.2 |
| Edge cases; NFR numbers; migration | ticked, sections 8, 9, 10 |
| Compliance sub-analysis | ticked, section 13 |
| Every COMPLIANCE question names an owner and what it blocks | ticked, 13.6 and 15 |
| Nothing prohibited | ticked |
| New Frappe app checklist | not applicable (no app installed) |
| Open questions have owners; **none blocks the first day of work** | **ticked for the start of work (Part 0b and the settings can begin).** O-8 and O-10 **block Part 4**; O-1, O-2 and C-3 **block Part 2 going live**, not its build |

**Verdict, UPDATED 11 Dec 2026: READY for the slice as now scoped.** All four original stoppers are
closed or out of scope:
1. ~~No recorded approval of the brief~~ — **approved by Surbhi, 11 Dec**; the brief reads `status: APPROVED`.
2. ~~The arrear's amount and mechanism (O-8, O-10)~~ — **out of scope.** Part 4 is a later slice.
3. ~~Surbhi's yes on the undrawn words~~ — **given, 11 Dec**, after D-4, D-6 and D-11 were put to her by name. See the box at section 14.
4. ~~Counsel on C-3~~ — **decided:** switch the slice 088 register notice ON at DTC. It gates Part 2 **going live**, not building it, and D-4/AC-45 is now live as the fail-closed second path.

**One dependency remains, and it gates going live, not building: the December payroll run date (O-2).**
Part 2's hand-over cannot fire without it; Parts 0b, 1, 3 and 4-lite do not touch it.

**Superseded verdict, kept for the record:** *NOT READY to hand to build as a whole. READY to start Parts 0b, 3 and the check endpoint now.* What stops the rest, plainly: (1) no recorded approval of the brief; (2) the arrear's amount and mechanism (O-8, O-10), where stock HRMS may already do the job; (3) Surbhi's yes on the words and fields that the prototype does not draw (section 14, D-4, D-13); (4) counsel on C-3 for any company with the register notice off. Surbhi decides each step forward.
