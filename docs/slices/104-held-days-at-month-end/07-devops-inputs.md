# Slice 104 - Held days at month end: DevOps inputs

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
> | **3** | The bulk cap becomes a per-company setting instead of hard-coded 50 / 20 |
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

> ## ⚠ PREMISE CORRECTION — 11 Dec 2026. Read this before building anything.
>
> **DTC does not run payroll from Alvora. Measured, not inferred:** the DTC production site
> (`dtc.alvoraa.co`) has **zero Salary Slip records — none, ever** — and its only Payroll Entry
> is one from September 2026 with `docstatus = 2` (cancelled). Surbhi confirmed the intent:
> November salaries are not being done from Alvora.
>
> **So the 456 held days are NOT withholding anyone's wages today.** Every sentence in this
> slice's documents, and in ALV-653 and ALV-650, that says a held day is "unpaid" is true of the
> code and **not yet true of DTC**.
>
> **What this changes**
>
> | Item | Before | Now |
> |---|---|---|
> | The urgency | Rescue of unpaid wages | **Preparation before payroll go-live.** Fixing 456 days at a 3% response rate is far harder after payroll starts than before |
> | Part 4, the arrear (ALV-650) | Critical | **Not urgent.** With no slips there is no late fix to pay. The switch still defaults ON per Surbhi's decision, but it has nothing to act on at DTC yet |
> | The 5-days-before-cutoff deadline | Needs the cutoff date (Q1, Q4) | **There is no cutoff yet.** Q1 and Q4 had no answer because the thing does not exist. Anchor them to the payroll go-live date, which is still unknown |
> | DevOps §3 P1 item 1, "the arrear's first run is unwatched, on real pay" | P1 | **Downgraded at DTC** — there is no real pay to touch. Keep the dry run and the backup rule for whenever payroll does go live, and for any tenant that already runs payroll |
> | DevOps Q-A, "what if no later slip exists" | An edge case | **This is the NORMAL case at DTC**, not an edge case. Specify it as the main path |
>
> **What is unchanged and still worth building:** the held days are real and will suppress pay
> the moment DTC moves onto Alvora payroll; the Noida pattern and the six heaviest people will
> keep producing held days every month until the shift setup is looked at; and the banner was a
> genuine defect because it made a claim about pay its own data could not support.

## §1 Brief - 11 Dec 2026

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, SHA `9bca6f694` (= `origin/dev`). Files read: `alvoraa_portal/alvoraa_portal/hooks.py` (scheduler_events), `held_team.py`, `held_day.py`, `announcements.py`, `payroll_slip.py`, `payroll_reprocess.py`, `deploy/compose/docker-compose.app.yml`, `hrms/.../attendance.json`. **I did not touch dev or production.** Production figures (496 active, 456 held days, 196 people, 92 in November) are the ones you gave me from 11 Dec; I did not re-read them.

Labels: **Fact** = I read it in the files. **Estimate** = my arithmetic, not a measurement. **Not measured** = no number exists.

### Bad news first

1. **The reminder as specified cannot reach the people who most need it.** Email is muted on production, and I could not check whether DTC's frontline staff even have a login or an email address. **Not checked.** A "daily reminder" that goes to a bell nobody opens is a job that runs for ever and reaches no one. This is the real question of the slice, not the run cost.
2. **The arrear is money written into a later month.** It is the one part that needs Tier 1 care (pay), a dry run on a copy of DTC data, and an off switch that actually stops it mid-run.
3. **Four parts, four different risks.** Part 3 (the cap setting) is trivial. Part 1 and part 4 carry nearly all the risk. I would not ship them as one release.

### 1. The daily reminder - what it costs

**Volume (estimate, from your figures):**

| Day | Held days | People | What goes out |
|---|---|---|---|
| Today at DTC | 456 | 196 | 196 reminders a day, one per person |
| Your worked case | 300 | 139 | 139 reminders a day |
| A normal November | not measured | 92 people had one at some point | roughly 92 at the peak |

- One reminder per person per day, listing all their held days. **Never one per held day.** 456 held days as 456 messages would be 2.3 times as many for no gain.
- Over a 30-day month, 139 people a day is about 4,200 messages (estimate: 139 x 30). Today's real volume is near zero. That is the jump.

**The database cost is small. The email cost is not.**

- **Fact:** `Attendance` has an index on `status` and one on `attendance_date`, and `employee` (read in `attendance.json`). So "all Held days" is an indexed read, not a scan of the whole table.
- **Query shape that will not scan per employee (recommend):** one grouped query per company: Attendance where `status = Held`, `docstatus = 1`, date in the open period, joined to active Employees, `GROUP BY employee`, returning the count and the dates. One query, 139 rows back. **Refuse the shape "loop over active employees and ask each one".** That is 496 queries per tenant per day and it grows with headcount.
- Leave out days that already have an open request (the same test `held_team._open_filters` uses) and holidays (`held_day.held_dates` already does this). Reuse them. Do not write a third version of "is this day still held".
- Expected cost of the read: **not measured.** The bar I would hold it to is the NFR budget: a background job, so no 500 ms API limit applies, but I would want it under a minute per tenant on a copy of DTC data.

**Where it should sit:**

| Option | My view |
|---|---|
| `daily` list in `hooks.py` | **Recommend, with a guard.** `daily` already holds eight jobs (read in `hooks.py`). One more entry in a list that already runs is the cheapest rung. |
| A `cron` entry | Only if the time of day matters. **Fact:** a cron entry runs on the `default` queue, and the scheduler ticks every 3-4 minutes in practice, so "08:00" means 08:00-08:04. A frontline worker's phone cares about the hour, not the minute, so this is fine. I would pick a cron time (morning, before shift start) **only if** the business wants a set hour; otherwise `daily` is enough. Decision for you. |
| Enqueue to `long` | **Recommend: the scheduled entry only finds the people and hands the work on; it writes nothing itself.** This is the exact pattern `announcements.send_due_announcements` already uses (hands work to the `long` queue, writes nothing). **Fact:** production has a separate `worker-long` for this, so a slow reminder run cannot starve interactive jobs on `default,short`. |

- **Must switch off per company and return before any query** when the company's setting is off, as `ai_leads.intake` and `crm_summary` do (read in the hook comments). With the daily job on every tenant, a tenant that did not opt in must cost nothing.
- **Runs on every tenant, not just DTC.** The scheduler visits each site. Each site pays one cheap "is it on?" check per day. Not measured, but one setting read.

**One job, one email, or 139 of each? Recommend: one scheduled job per tenant per day, one worker job per company, and one message per person (139 messages) - never one email to HR with a list, because the point is to reach the person.** Send the messages in chunks of about 200 with a commit between, as `announcements.CHUNK` does, so a crash half-way does not lose or repeat everyone.

**Must be safe to run twice.** The scheduler can fire a job twice after a restart. Without a "sent today" stamp, 139 people get two reminders, and 4,200 messages become 8,400. Recommend one row or one marker per person per day, checked before sending. Smallest shape: reuse `Notification Log` (what announcements writes) and test for today's row. **Not checked:** whether `Notification Log` is good enough as the "already sent" memory. Engineer to confirm.

**Do not put the held-day dates, or anyone's name, in the job arguments or the log line.** Redis stores job arguments. Pass the company only. (Lesson 9.)

### 2. Email - what switching it on costs and risks

**Facts (read from memory notes and the repo, not re-checked on a live site today):**
- Outgoing mail goes through Brevo, set up 18 Sep. Brevo allows only a listed server IP. The Email Account row on the site beats the bench-wide settings.
- Production was muted again on 19 Sep. `announcements.email_is_active()` is the existing test: off when muted, or when no outgoing account exists. **Fact (read in `announcements.py`).** The reminder must use that test and queue no email when it is off, as slice 076 required.
- Tracking pixels and unsubscribe footers are off on purpose (retention decision).

**The risks of 140-200 messages a day, every day:**

| Risk | Why it matters | Cost of ignoring |
|---|---|---|
| **Domain reputation** | The sender is `support@alvoraa.co`, the same address that sends everything else. A bad run hurts all tenants' mail, including password resets. | Reset and invite mail lands in spam for every customer. |
| **Same text every day to the same people** | Repeated identical mail is exactly what spam filters learn to punish, and recipients mark it. | Complaint rate climbs; Brevo may suspend the account. |
| **No unsubscribe footer** | We turned it off deliberately. Bulk senders are increasingly expected to have one. | Gmail and Yahoo bulk-sender rules. **Not checked against today's rules; I would check before switching on.** |
| **Bad or missing addresses** | Frontline staff often have none, or a made-up one. Bounces count against the sender. | Bounce rate rises; sender score falls. |
| **Plan limits** | Brevo has a daily send cap on cheaper plans. **Not checked - I do not know DTC's plan.** | Mail silently stops mid-run. |
| **Stale queue on unmute** | Last time, 507 stale messages sat in the queue on one site and would all have gone at once. | A burst of old mail the moment email is switched on. |

**What I recommend, in order of cost:**
1. **Bell first, email second.** Write the reminder as a bell notice (the existing `Notification Log` route, free, no reputation cost). Treat email as a separate switch.
2. **Ask the one question that decides it:** do DTC's frontline staff have a login and an email address? If most do not, email is not the channel and WhatsApp or an SMS is a different, paid decision that needs its own approval. I would not build any of that inside this slice.
3. **If email is switched on:** empty the Email Queue first; send it at DTC only (not every tenant); a different text each day is not needed, but the **wording must differ from a marketing message** (no links to click except the portal, no images); add a **stop-after-N-days rule** (see below); and watch the bounce count for the first week.
4. **Do not unmute for this slice alone.** Unmuting is a bench-wide setting. It also un-mutes every other module's mail. **That is her decision and it spends reputation.**

**A cap I would add (it is a requirement, not a nice-to-have):** stop the daily reminder once the day is moved to the supervisor's list (part 2). Otherwise a person gets reminded for ever about a day they were told they cannot fix.

### 3. The arrear

**Fact:** the slip text already says held days are "released as an Arrear" (`payroll_slip._held_note`), and `payroll_reprocess` says a paid slip is never touched; correcting a payment "is a decision for next month - an Arrear or a deduction". **No code creates one today (read: the only matches for "Arrear" in `alvoraa_portal` are comments and that note).**

**The mechanism that already exists:** `payroll_slip._set_additional_salary` writes one Additional Salary per person, per line, per month, and **replaces** rather than adds (same amount: nothing written; different amount: cancel and re-make; nothing owed: cancel). It only touches records it made (`ENGINE_REF`). **Recommend the arrear reuses exactly this path.** That is the cheapest rung (reuse), and it gives "safe to run twice" for free. A second parallel mechanism would be the thing to refuse.

**What it does to the payroll run (not measured - estimate from shape):**
- The arrear adds at most one Additional Salary per person with a released day. At DTC that is the people with a held day that was later fixed: tens, not hundreds (92 people in November). Creating and submitting a document is slow in Frappe (several queries each). **Estimate: tens of documents, not a payroll-run slowdown. Not measured.** I would time it on a copy of the November data before agreeing.
- **It must not run inside the salary slip save.** Run it as its own job that finds fixed days and writes the Additional Salary records, so a failure cannot stop a slip from saving.

**What a half-finished run leaves behind:**
- Each Additional Salary is its own submitted document. If the job dies after 40 of 90, **40 people have an arrear and 50 do not**, and nothing says so. That is the silent half-migration this project has been bitten by before.
- Because the engine replaces and does not add, running the job again fixes it: the 40 are left alone and the 50 are made. **That only holds if the job is genuinely repeat-safe, so the test must run it twice and count.** Recommend a log line that says how many were made, how many left alone and how many failed, with no names.
- A **failed row must be visible**: a count in the log, and a line in the existing health collection, not just an Error Log nobody reads.
- **A paid slip is never reopened.** The arrear belongs in the month it is released, as an Additional Salary dated in that open month. If that month's slip is already submitted, the arrear has nowhere to go. **Decision needed from the engineer and the BA:** what happens then?

**Reprocess path:** `payroll_reprocess.apply` rewrites the verdict per Attendance row and skips submitted slips. An arrear written for a day, and then a reprocess that turns the day back to Held, would leave **money paid for a day that is held again**. This needs a rule: reprocess must cancel the engine-made arrear for any day it returns to Held. **Fact:** `reprocessing a month now holds odd days` is already in the project notes as a known trap. Red flag.

**Default ON, per company (part 4).** Pay logic that switches itself on for every company at the next migrate is the highest-risk line in the brief. **Recommend: the setting is ON by default only for companies where held days are already switched on (`alvoraa_hold_odd_punch_days`, default 0 in `held_day.py`).** A company that never holds days has no arrear to make, so "ON" costs it nothing. The brief should say this, so ON-by-default is not read as "changes every tenant's pay".

### 4. What this adds to run

| Item | New? | Run cost |
|---|---|---|
| New container, queue, worker | **No.** `worker-long` already exists | none |
| New scheduled entries | **Yes, 1-2** (reminder; arrear if it is a separate sweep) | one cheap check per site per day |
| New storage | A `Notification Log` row per person per day: **estimate 139/day, about 4,200 a month, about 50,000 a year at DTC.** Small rows, but it grows for ever | needs a clean-up rule or it is the next unbounded table |
| New secret | **None** | none |
| New settings (cap, switch, reminder on/off) | Company fields, same place as `alvoraa_hold_odd_punch_days` | none |
| New monitoring | **Yes: "did the daily job run, and how many did it send".** We have none for this. Two numbers a day, no names | small |
| Email reputation | **Only if email is switched on** | the real risk (section 2) |

**Part 3, the cap:** a per-company Int field, read at call time instead of the constants `MAX_ROWS = 50` and `BULK_MAX_ROWS = 20` (**fact: `held_team.py` lines 33-34**). Cost to run: zero. One risk: **a company that sets the cap to 5,000 makes one POST do 5,000 inserts** and ties up a web worker. Recommend a hard ceiling in code that the setting cannot exceed. (Not a new feature: one `min()`.) Measured time per request filed: not measured; the 096 notes should have it.

### What I would refuse to run as specified

1. **A per-employee loop for the reminder.** Replace it with one grouped query per company.
2. **A reminder with no "already sent today" memory.** A restart doubles the mail.
3. **Email as the default channel, switched on for this slice.** Start with the bell. Email is a separate decision about Brevo and the domain.
4. **The arrear inside the salary slip save, or as a second mechanism.** Reuse the Additional Salary path, and run it as its own job.
5. **An arrear with no rule for reprocess and for a month already paid.**
6. **A cap setting with no upper limit.**

### What I would run instead (the shortest safe shape)

- **Release 1:** part 3 (cap setting) and part 2 (move to supervisor's list at cutoff minus 5 days). Both are cheap, and part 2 reuses the filing route that is already live.
- **Release 2:** the daily reminder, bell first, one grouped query, one entry in `daily` that hands to `long`.
- **Release 3:** the arrear, after a dry run on a copy of the November data (`REHEARSAL.md`), with the reprocess rule written first.
- Email goes in only on her word, after the queue is empty and the bounce count is watched.

### Questions I could not resolve

| Must know | My reading | Default if you want me to keep moving |
|---|---|---|
| Do DTC's frontline staff have a login and an email? | **Not checked.** It decides whether the reminder reaches anyone | Assume many do not; design the bell as the main route |
| What is "the payroll cutoff"? | **I found no cutoff setting in `alvoraa_portal` (grep for cutoff and payroll lock found only expense and advance cutoffs).** Part 2 needs one | The BA/PM must say where the date comes from |
| Is Brevo's plan big enough for about 4,200 a month, and does it allow no unsubscribe link? | **Not checked** | Do not switch on until checked |
| Is DTC's `mute_emails` still 1 today? | Your brief says yes; **I did not read it** | Treat as muted |

### OPS rows

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Reminder: one grouped query per company, one `daily` entry that hands work to `long`, off = returns before any query | Fact: indexed `status`/`attendance_date`; existing pattern in `announcements` | 496 queries per tenant per day, growing | Recommend, P2 | |
| OPS-2 | One message per person per day, with an "already sent today" marker | A restart doubles the mail otherwise | Duplicate reminders; reputation | Recommend, P1 | |
| OPS-3 | Bell first. Email only on her word, after the Email Queue is empty | Bench-wide unmute; shared sender address; 4,200 messages a month is new | Spam marking hurts password resets for every tenant | Recommend, P1 | |
| OPS-4 | Check that DTC frontline staff have a login and an address before building the channel | Decides who is reached | A job that reaches nobody | Recommend, P2 | |
| OPS-5 | Arrear reuses the Additional Salary replace-not-add path, as a separate job, never inside slip save | Fact: `_set_additional_salary` | Duplicate or half-written money | Recommend, P1 | |
| OPS-6 | Write the reprocess rule and the "month already paid" rule before the arrear is built | A day returned to Held after an arrear is paid | Money paid for a held day | Recommend, P1 | |
| OPS-7 | Arrear dry run on a copy of November data, timed (`REHEARSAL.md`) | Duration is not measured | Unknown payroll impact | Recommend, P1 | |
| OPS-8 | Arrear ON by default only where held days are already on | Default ON changes pay on next migrate | Pay changes at companies that never held days | Recommend, P2 | |
| OPS-9 | Hard ceiling on the cap setting | One POST can tie up a web worker | A 5,000-row send | Recommend, P3 | |
| OPS-10 | Stop the daily reminder when the day moves to the supervisor's list | Else it nags about a day the person cannot fix | Nuisance and extra mail | Recommend, P3 | |
| OPS-11 | Two daily numbers (reminders sent, arrears made/failed), no names | No monitoring exists for this | A job that fails silently for weeks | Recommend, P2 | |
| OPS-12 | A retention rule for the daily Notification Log rows | About 50,000 a year at DTC (estimate) | Unbounded table | Consider, P3 | |
| OPS-13 | Release in three steps, not one | Risk is in parts 1 and 4 | One failure holds back the cheap parts | Consider | |

### Subtract pass

Removed: a suggested new "reminder" DocType, a separate arrear log table, and a retry/back-off scheme for email. Each one fails the "what breaks without it" test, since the existing Additional Salary and Notification Log rows already carry the facts. Kept the "already sent" marker, the reprocess rule and the ceiling, because each one stops a real failure.

### Left behind

Nothing. I wrote this one file. No containers, no site settings, no commands run against any bench, dev or production.

---

## §2 Design - 11 Dec 2026

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, SHA `76b40563e`. Files: `01b-ux-design.md`, `prototype-v1/index.html` (size only, 31,117 bytes, no external URL, no image, no font), `attendance_correction.py` (`month` at :512, `_totals` at :1063), `notices.py`, `announcements.py` (`_write_rows`), `held_day.py` (`held_dates`, `is_in_final_slip`), `held_team.py`, `hooks.py` (`scheduler_events`), `deploy/nginx.conf`, `portal.js` (size). **I did not touch dev or production, and ran no bench command.** Production figures (456 held days, 196 people, 13,818 queued mails) are yours from 11 Dec; I did not re-read them. Labels: **Fact** = read in a file or measured here. **Estimate** = my arithmetic. **Not measured** = no number exists.

### Bad news first

1. **The design's reminder says "renewed each morning" but my §1 sized it as a new row a day. They are different jobs.** If the build inserts a row per person per day, that is about 50,000 rows a year at DTC (estimate: 139 x 365). If it keeps **one row per person and renews it in place**, the growth is about zero. The design already says "one row per person". **I recommend building exactly that and I withdraw OPS-2 and OPS-12 below as written; OPS-14 replaces them.**
2. **A Notification Log row renewed in place keeps its old `creation` date.** Fact: `notices_feed` sorts by `creation` and hides read rows older than 30 days. So a renewed row would read "3 weeks ago", not "Today" as drawn, and it sorts below newer notices. The pin rule also pins only `ANNOUNCEMENT` rows (`shown.sort(key=lambda r: r.document_type != ANNOUNCEMENT)`). **The design's "pinned, Alvora - Today" needs three small edits in `notices.py` that the design does not mention** (see 3.3). Not a blocker; a trap if the engineer is not told.
3. **A new kind of notice is not free in `notices_feed`.** Fact (docstring): it has a **ceiling of 14 statements** and counts unread per kind. A new `document_type` must be added in `NOTICE_DOCTYPES`, `OWN_COPY` and the `unread_total` sum. Done carelessly it adds a statement and breaks the ceiling test. Done by folding it into the existing announcement count, it adds none.
4. **The cross-month check, as the design words it, is cheap only if it is not built by calling `held_dates` once per month.** Fact: `held_dates` also calls `_holidays` (a holiday-list lookup, several queries) on every call. Twelve months x that is the wrong shape. See section 1.
5. **Not checked: whether Frappe's own Log Settings deletes old Notification Log rows by age.** I could not find the Frappe source on this machine. If it does, a row renewed in place but with an old `creation` could be deleted under a live reminder. This is why 3.3 recommends resetting `creation` on renewal.

### 1. The cross-month check (the item you most needed)

**What it costs per page open (estimate from the code shape; Not measured):** about 4 indexed reads for one person, however many months are open:

| # | Read | Why it is cheap |
|---|---|---|
| 1 | Attendance where `employee = me`, `status = Held`, `docstatus = 1`, from a start date, **one query, all months**. Fact: `Attendance` is indexed on `employee`, `status` and `attendance_date` (read in my §1 from `attendance.json`) | A person has tens of Held rows at most (6 heavy people have up to 29 in a month, from the design) |
| 2 | Holidays for that range, **once for the whole range**, not once per month | One holiday-list lookup, not twelve |
| 3 | Attendance Requests still open for those dates (the `held_team._open_filters` test) | One query on the same person |
| 4 | Final Salary Slips for that person, one read for the range, instead of `is_in_final_slip` per day | One query |

Result is a handful of rows. **Estimate: 4 statements, flat for 1 month or 12, flat for 20 people or 2,000.** That meets the NFR rule that the query count is the same for twenty people as a thousand. **Pass condition for the test:** assert the statement count with 1 held month and with 6 held months and require the same number.

**Where it belongs: a separate whitelisted call. Recommend. Not in `month()`.**

| Reason | Detail |
|---|---|
| `month()` runs on every arrow tap | The answer does not change with the month on screen. Putting it in `month()` pays it again on every tap for nothing |
| The design needs the check to fail alone | State D (grey, "could not check") exists so a failed check never shows green. If it lives inside `month()`, a failure either breaks the whole calendar or must be swallowed there. A separate call fails on its own and the calendar still draws |
| It shortens nothing and costs nothing on the critical path | Fire it at the same moment as `month()`, in parallel. The banner area shows its skeleton until both answer (design 8: skeleton within 300 ms, no green while waiting) |
| It is also the one the notice link needs | "Open it" lands on the oldest held month; the same call tells the screen which month that is |

**Take the `employee` argument the way `month()` does** (`_subject` refuses anyone the caller may not open), so HR and a manager looking at someone else get that person's answer and nobody else's.

**Cache: none. Recommend no server cache and no client cache beyond the open panel.** Reasons: four indexed reads for one person is well under the 500 ms API budget (estimate, to be timed); and the design's whole point is that a stale green tick is a lie. A cache would need invalidation on every send, release, approval and reprocess, which is the exact failure this slice exists to remove. **Re-ask the server after a send or a fix** (the banner already moves to the next month). Cost of this advice if I am wrong: a slow page. Cost of a cache: a wrong all-clear.

**Failure mode (must be written into the spec):** a timeout or an error returns an error, never `0` and never an empty list. The screen shows grey. Same rule as FR-F10 in the budget: unknown is never zero.

**Effect on the Attendance panel load time, 3G phone (budget: <= 2.5 s p95, skeleton within 300 ms):**

- **Bytes added by the answer:** under 1 KB for 12 months (estimate: ~60 bytes a month). Below nginx's `gzip_min_length 1024`, so it goes uncompressed and that is fine.
- **Round trip added:** one request. **Not measured.** On a slow phone a request is dominated by waiting, not bytes. Because it runs beside `month()`, it should add close to nothing to the finish time, but I cannot prove that without a timing on a throttled phone profile.
- **Script weight (Fact, measured today):** `portal.js` is **1,597,770 bytes, 431,589 bytes gzipped** (gzip default level; nginx uses level 5, so near this). The new banner, notice text and supervisor line add well under 1 KB of that (estimate). **The 432 KB is the real 3G cost and it is already there.** It is paid once if the browser keeps the file, which I did not check. I flag it as FYI P3 for the reviewer, not for this slice.

### 2. Home

- **No new request.** Fact: the Notices card already reads `notices_feed`. The reminder is one more row in a list that is read anyway, capped at `CARD_ROWS = 5` and `READ_CAP = 100`. Extra bytes: one subject line, about 100 bytes.
- **Load time:** neutral if the three `notices.py` edits keep the count at or under 14 statements. **Degrades if they add a statement.** Test: the existing ceiling test must still pass.
- **Pin:** the design asks for the reminder pinned above announcements. The sort today pins only announcements. One line to change, and the order rule must be written (reminder first, or announcements first). Decision for Surbhi/PM, since two pinned items compete on a 5-row card.

### 3. The daily reminder job

**3.1 Cost per run (all estimates, Not measured).** At today's DTC volume: 196 people with a held day. After removing days that cannot be fixed (ALV-648 days, days with a request waiting), fewer. I would hold it to **under 60 seconds per tenant on a copy of DTC data** (my number, a bar, not a measurement). It is a background job, so the 500 ms API limit does not apply.

**The shape that keeps it cheap (Recommend):**

1. One query: all Held, submitted Attendance rows in the open range for the company's active employees, `GROUP BY employee`. One statement.
2. **Holidays by distinct holiday list, not by person.** Fact: `held_dates` calls `_holidays` per employee. Run for 196 people that is 196 x several holiday lookups, every day. DTC has more than one list (Ambala has its own, from memory notes), so the number of distinct lists is small. Look up each list once and reuse. **Do not call `held_dates` in a loop.**
3. Open requests in one query for the whole set (`employee in (...)` batch), not one `exists` per person.
4. **Write only on change** (budget section 2: "writes only on change"). Per person: no row and no days left, nothing; row exists and text is the same and it is still unread, nothing; otherwise one update. The only people who cost a write each morning are those who read it yesterday (it must go unread again) or whose text changed.

**3.2 Where it runs.** Recommend what I said in §1: one entry that only finds the companies and enqueues the work to `long`, writing nothing itself (the `send_due_announcements` pattern, Fact in `hooks.py`). One entry only; the supervisor hand-over (part 3) is **the same job**, not a second schedule. It already holds the people list and each person's supervisor. Do **not** write a second query for the supervisor count.

**3.3 Rows: one per person, renewed in place. Recommend. This answers the growth and retention questions.**

| Question | Recommendation |
|---|---|
| Growth over a year | **About zero.** One employee-notice row per person, one supervisor row per supervisor, while a held day exists. Compare 50,000 a year if a row is inserted each day |
| A day gets fixed | Fixing the last fixable day deletes the person's row **in the same request that files the fix**, so the screen never says "1 day not paid yet" for a day just sent (design 4.3: "the notice for that day goes away"). A failure in that step must be logged and must **never** block the punch fix. Without it the row lies until the next morning |
| Several days, some fixed | Rewrite the text with the new count |
| Nothing left | Delete the row. Do not leave read rows to age out |
| Leaver, leave, company switched off | Delete the row at the next run (design X5, X11) |
| Retention of the renewed row | **Reset `creation` and `modified` when the row is renewed**, so the 30-day window and any Frappe clean-up see it as new (point 5 above, unverified). Re-read the row after writing and check the value |
| The supervisor row | Same: one row, renewed, counts people and days only, no names (design 5.1) |
| **Dated history of reminders** | **Do not keep it.** A trail of "who was nagged" is the manager-watching view the design refused, and it is personal data held longer for no use. The held-days count already has its own record in Attendance |

**What I withdraw from §1:** OPS-2 (a "sent today" stamp per person) and OPS-12 (retention rule for daily rows). An in-place renewal that writes only on change is safe to run twice and does not grow, so neither is needed. The scheduler firing twice after a restart costs nothing: the second run finds nothing to change. **A test must prove this: run the job twice, count the writes on the second run, and require zero.**

**3.4 Every tenant.** The scheduler visits every site. A tenant that does not hold days must cost one read and return. **The design adds no reminder on/off setting** (the three new fields are cap, payroll day, arrear). **Recommend gating on the existing `alvoraa_hold_odd_punch_days` company setting** (Fact: `held_day.py`), so a company that never holds days pays nothing and no new field is needed. Return before any other query. Tell the BA, since this is a requirement the design is silent on.

**3.5 Timing.** The tick is 3-4 minutes (given). "Each morning" at a fixed hour needs a `cron` entry; **Fact: a cron entry runs on `default`**, so it must only enqueue to `long`. `daily` runs at an hour I did not check (server time zone **Not checked**), so if "before shift" matters, use `cron` and have the engineer set it in India time. Decision for the PM: a set hour or "once a day".

**3.6 Email and the queue.** **No change to the 13,818 queued mails, provided the build writes only Notification Log rows of type `Alert`.** Memory note `frappe-alert-notification-never-emails` says an Alert row never sends mail on its own; I could not re-check it in Frappe's source here, **so the test must assert that the job adds zero rows to `Email Queue`** (count before and after). The arrear must not call `frappe.sendmail` either. If anyone adds email later, `announcements.email_is_active()` is the gate (Fact in my §1) and the existing queue would be the first thing to go out on unmute. **Unmuting stays Surbhi's decision, bench-wide.**

**3.7 No push.** Fact: no push handler in the app. So "the bell and the Home card" reach only people who open the portal. The design already says so (238 of 457 have not signed in since before November). **This is not an ops fix. It is why the supervisor step matters more than the reminder**, and I would rank the supervisor notice's reliability above the daily job's cleverness.

**3.8 Secrets and logs.** Pass the company name only to the worker; never dates or names in job arguments or in the log line (lesson 9). Log two numbers a day with no names: rows written, rows deleted, and failures (OPS-11 stands). A failed person must not stop the rest: catch per person, count, continue, commit in chunks (the `announcements.CHUNK` pattern).

### 4. Caching and what must never be public

- **Fact:** `deploy/nginx.conf` has gzip settings only. My grep for `proxy_cache` and `Cache-Control` returned no match in that file, so nginx adds no shared cache of its own. **Not checked:** headers Frappe itself adds, and whether the browser's service worker caches API answers (my search for a fetch handler found none).

> **Corrected 11 Dec 2026 (Claude, main session).** `deploy/nginx.conf` does carry two `Cache-Control` directives, at lines 229 and 458. **Both are on `location ^~ /assets/` only** — static assets, `expires 30d`, `public, immutable`. No API answer is cached at the nginx layer, so the conclusion above stands unchanged; only the "no match" evidence line was wrong.
- **Never at a shared layer:** the new check, the notice rows and the arrear lines are one person's pay-related data. They must be a signed-in `POST` or an authenticated `GET` that is `private`. **Recommend `POST`** (as the portal's other calls do; Frappe's whitelisted methods allow it) so no proxy or CDN would ever store it if one is added later. A CDN is **not** recommended here; nothing in this slice needs one.
- **Never public:** nothing here is a public page. Guest access: none. The check is refused for `Guest` (as `notices_feed` does).
- **Notices carry dates only** (design 4.2). No amount, no reason, no supervisor name on the row. That also keeps names out of Notification Log `subject`, which is searchable on Desk by anyone with that doctype's read.
- **The arrear line shows an amount only on the payslip**, which the person opens deliberately.

### 5. Supervisor hand-over, cap, company fields, arrear

- **Hand-over (part 2):** costs nothing new. It reuses `/hrms-employee?held=team` and `held_team.send_held`. The "pay runs 8 Dec" line is a read of a company field the page already loads; confirm it does not add a request.
- **Cap field (part 3):** zero run cost. **Design 6 already gives the ceiling of 50 and refuses a value above it by name, range and value**, which is what I asked for in OPS-9. **OPS-9 is met by the design.** One check for the engineer: the server must read the field at call time, and `send_held` and `send_bulk` must both enforce it. `MAX_ROWS = 50` stays as the fixed page length.
- **Payroll day:** 1 to 28, empty = no hand-over. Fine; one Int, one read.
- **Arrear (part 4):** the design leaves the switch **off by default everywhere** (D4). That is safer than my §1 OPS-8 (on where held days are on). **I withdraw OPS-8 in favour of the design.** **→ OPS-8 is REINSTATED by Surbhi's decision of 11 Dec 2026: the switch defaults ON where held days are on, OFF elsewhere. Your original §1 position was the one she took. The designer's D4 and this withdrawal are both superseded; do not quote either as current intent.** Everything in my §1 section 3 still stands and the design does not answer it: **reuse the `_set_additional_salary` replace-not-add path; run as its own job, never inside slip save; write the reprocess rule and the "month already paid" rule first; dry run on a copy of November data.** The design says the arrear goes to "the next open month". It does not say what happens when the next month's slip is also final. **Still open: OPS-6.**

### 6. What degrades against the NFR budget, with numbers

| NFR | Verdict | Number |
|---|---|---|
| Employee surface on 3G <= 2.5 s, skeleton 300 ms | **Neutral if the check runs in parallel; degrades if it is put inside `month()` or called once per month** | +1 request, +under 1 KB; added time **Not measured** |
| API call <= 500 ms p95 | **Should meet** | ~4 statements, flat in headcount (estimate) |
| Queries per request: same for 20 as 1,000 | **Meets, if the loop shapes in 1 and 3.1 are avoided. Fails if `held_dates` runs per month or per person** | per-person loop at DTC: about 196 x several lookups a day (estimate) |
| `notices_feed` <= 14 statements | **At risk** | +0 if folded in; +1 or more if a new kind gets its own count |
| Recalculation writes only on change | **Meets with in-place renewal; fails with a daily rewrite or a daily insert** | 0 writes on a second run |
| Anything over 2 s of work is a background job | Meets: the reminder is a job, the check is under 2 s | |
| Observability: failed jobs visible | **Gap today**, no counter for this job | Two numbers a day (OPS-11) |
| Rollback <= 15 min, no deploy to disable | **Meets only if the reminder has an off switch.** The gate on `alvoraa_hold_odd_punch_days` is one; turning it off also switches off holding, which is too blunt for a rollback | see disagreement D-3 |

No number in the budget is **missed** by what is drawn. Three would be missed by the likely first build (a per-month check, a per-person holiday loop, a daily row insert).

### 7. Where I disagree with the designer

1. **The reminder has no off switch of its own.** The design's three fields are cap, payroll day and arrear. If the reminder misbehaves on production (wrong days listed, a person told about a day they cannot fix), the only way to stop it is to turn off held days for the company, which stops holding itself. **I recommend a fourth field or, cheaper, that "Payroll Runs On Day" empty also means "no reminder"** - but that conflates two things and I do not like it. My preference is **one Check field, "Remind about held days", default on only where held days are on.** One more row in the Company form. **I flag the rung: configuration; rejected cheaper rung is the existing hold setting, rejected because it is too blunt for a rollback.** Surbhi's decision.
2. **"Alvora - Today" on a renewed row is not true unless `creation` is reset** (bad news 2). Tell the engineer, or the screen says "21 days ago".
3. **Pinning:** the design pins the reminder like an announcement. The code pins only announcements. Not wrong, but the order between a real announcement and a held-day reminder on a 5-row card needs a rule.
4. **I agree with the designer, against my own §1,** on three things: bell only and no email (matches my OPS-3); arrear off by default (better than my OPS-8); and the notice carries dates only (better than my §1, which did not think about the shared phone).
5. **Where I would push the designer further:** the first-sight line (D2) is stored on the device. A phone cleared on a shared handset shows it again. Harmless, as the design says, and I do not object.

### 8. Questions I could not resolve

| Must know | My reading | Default to keep moving |
|---|---|---|
| Does Frappe's Log Settings delete old Notification Log rows, and after how many days? | **Not checked** (no Frappe source on this machine) | Reset `creation` on renewal, so it does not matter |
| What hour, and what time zone, do `daily` jobs fire at on the server? | **Not checked** | Use a `cron` entry in the hour the PM picks, and have the engineer confirm on dev |
| How big is the throttled-3G time for the Attendance panel today? | **Not measured** | Measure before and after on a throttled phone profile; see below |

### 9. Measure before approving the build (dev, read-only, **needs Surbhi's approval to run**)

I have not run any of these.

1. **Time `attendance_correction.month` and the new check on a copy of DTC data**, on dev, 20 calls each, p50 and p95; print the statement count with 1 held month and with 6. *(read-only; needs approval to touch dev)*
2. **Count how many distinct holiday lists** DTC's active employees use (one grouped read). It sets the cost of the daily job. *(read-only; dev)*
3. **Time the job's single grouped query** on the DTC copy. *(read-only; dev)*
4. **Chrome DevTools, Slow 3G profile**, signed in as a made-up person, record the Attendance panel finish time and the Home finish time before and after. *(local bench; I would ask the engineer to run it, since it needs a running portal)*
5. **Row count of `Email Queue` before and after** the first job run on the local bench. Must not move.

### OPS rows (§2)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-14 | One reminder row per person, renewed **in place**, written only on change, deleted when nothing is left; `creation` reset on renewal. Replaces OPS-2 and OPS-12 | Meets "writes only on change"; safe to run twice; no growth. Fact: `notices_feed` filters on `creation` | 50,000 rows a year (estimate) and a "21 days ago" label | Recommend, P2 | |
| OPS-15 | The cross-month check is a **separate call**, fired in parallel with `month()`, ~4 statements flat, no server cache, error means grey | Keeps `month()` cheap on every arrow tap; fail-alone is what state D needs; a cache would bring back the false all-clear | Per-month calls make 12 holiday lookups; a cache makes a stale green tick | Recommend, P1 | |
| OPS-16 | Daily job: one grouped read, holidays **per distinct holiday list**, requests in one batch; never `held_dates` in a loop | Fact: `held_dates` calls `_holidays` each time | ~196 x several lookups a day, growing with headcount | Recommend, P2 | |
| OPS-17 | `notices_feed` stays at or under 14 statements; fold the new kind into the existing count; write the pin order rule | Fact: the docstring ceiling and the announcement-only pin | The ceiling test fails, or the card shows the wrong order | Recommend, P2 | |
| OPS-18 | Test: the job adds **zero** `Email Queue` rows; run it twice and require **zero** writes on the second run | Queue holds 13,818 (given); memory says Alert never emails, I could not re-check | Silent mail into a muted queue; double work after a restart | Recommend, P1 | |
| OPS-19 | A reminder-only off switch (one Check field, default on only where held days are on) | A rollback with no deploy (budget section 3, 15 min) | Stopping a bad reminder means stopping holding | Recommend, P2 | |
| OPS-20 | Refresh the person's row in the same request that files a fix; a failure there is logged and never blocks the fix | Else the row lies until next morning | "1 day not paid yet" for a day just sent | Recommend, P3 | |
| OPS-21 | Check endpoints as `POST`, signed in, `Guest` refused; no CDN; dates only in notice text | Pay-related personal data; no shared cache exists today (Fact: nginx.conf) | A future proxy storing one person's answer | Recommend, P2 | |
| OPS-22 | Withdraw OPS-8 in favour of the design's default **off** for the arrear; keep OPS-5, OPS-6, OPS-7 | Design D4 is safer | | FYI | |
| OPS-23 | Measure items 1 to 5 in section 9 before the build is approved | No timing exists | Numbers in this section stay estimates | Recommend, P2 | |

### Subtract pass

Removed from my own first draft: a separate "check result" table and its cache; a per-person "sent today" stamp (OPS-2); a retention job for daily rows (OPS-12); a second schedule for the hand-over; a request to add a CDN. Each fails "what breaks without it", because in-place renewal makes the stamp and the clean-up unnecessary. Kept: the separate call, the per-list holiday rule, the zero-write and zero-mail tests, and the off switch, because each stops a real failure.

### Left behind

Nothing. I appended this section to `07-devops-inputs.md` and changed no other file. No container, site setting, bench command, dev or production call. The only commands I ran were reads and `gzip -c ... | wc -c` on `portal.js` (output to the pipe, no file written).

---

## §3 Requirements - 11 Dec 2026

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, SHA `76b40563e` (`git log -1` run today). Files read this stage: `01b-ux-design.md` (§5, §6, §7, §11), `01-product-brief.md` (§5, §6, §16, open questions), `nfr-budget.md` (§1 to §3), `hooks.py` (`scheduler_events`, lines 791-861), `announcements.py` (`email_is_active`, `send_due_announcements`), `payroll_slip.py` (`_set_additional_salary`, lines 216-290; `ENGINE_REF` at :87), `deploy/nginx.conf` (grep and lines 225-231, 296-320, 454-459). **I did not touch dev or production and ran no bench, docker or git-changing command.** Labels: **Fact** = read in a file today. **Inference** = drawn from a Fact. **Not checked** = I could not check it. Production figures (456 held days, 196 people, 13,818 queued mails) are Surbhi's from 11 Dec; I did not re-read them.

### Bad news first

1. **With the arrear switch ON at DTC by default, the arrear job runs on real pay the first time the scheduler ticks after the release reaches production.** Nobody is watching that tick unless we make it so. The dry run (OPS-49) and the candidate count (OPS-43) must happen **before** the main release, not after. This is the one P1 line in this stage.
2. **The existing replace-not-add path cannot hold one line per day.** Fact (`payroll_slip.py:226-272`): it finds every engine-made Additional Salary for that person, that component and that month, keeps one if the amount matches, and **cancels the rest**. If the arrear writes "Arrear: held day 4 Nov" and then "held day 9 Nov" as two records of one component, the second run cancels the first. The design (§7) draws one line per day. The two must be reconciled before the build (OPS-40).
3. **A new Check field with a default of 1 turns itself on at every company, not only at DTC.** Inference from how Frappe adds a column: the default is written into every existing row. D5 and decision 8 both say "on only where held days are already on". The default must be set by a one-time patch, never by the column default (OPS-44).
4. **A switch that a migrate turns back on is not a rollback.** Fact: this app already has an `after_migrate` hook (`attendance_correction.py:234`) and the project notes record permission rows being rewritten on every migrate. If the default were set in `after_migrate`, switching a part off in an emergency would be undone by the next deploy. Required: a patch that runs once.
5. **The "zero Email Queue rows" test can pass for the wrong reason.** Inference, from how Frappe mutes mail: on a muted site `frappe.sendmail` returns before it writes a row. Not read in source here (**Not checked**). If so, a stray `sendmail` in this slice would add zero rows on a muted test site and the test would be green and useless. The test needs a positive control (OPS-37).
6. **Part 0 has no off switch and cannot be rolled back in minutes without a deploy.** See OPS-52. It is read-only, and its failure state is grey, but I will not call it "feature-flagged".

### 1. Queues and the scheduler

| ID | Requirement (each is testable) | How a test proves it | Traces to | Level | Decision |
|---|---|---|---|---|---|
| OPS-24 | **One** `cron` entry in `hooks.py`, in the existing `cron` dict (precedent: `"30 6 * * *"` for `data_review.enqueue_morning_checks`, hooks.py:853). It reads each company's reminder switch and enqueues **one job per company to the `long` queue**. It writes nothing itself. The hand-over to supervisors (part 2) and the daily reminder (part 1) are **the same job**, not two entries. The arrear (OPS-40) is a second function, handed on by the same entry or a second line; the BA picks one trigger (OPS-40). | (a) Read `hooks.py`: exactly one new line for part 1+2. (b) After migrate on the local bench, read the `Scheduled Job Type` row back and quote its method and cron string. (c) Run the entry with the worker stopped; assert one queued job per company and zero rows written. | Part 1, Part 2; budget §2 "anything over 2 s is a background job" | P2 | |
| OPS-25 | **Hour: a set hour, chosen by the PM, in India time.** I recommend 07:00, one half hour after the existing 06:30 morning checks, so the two do not start on `long` together (my proposal, not a measurement). The scheduler tick is 3-4 minutes, so "07:00" means 07:00 to 07:04. **The time zone the cron string is read in is Not checked.** The engineer must read System Settings time zone and the server zone on dev, write both values in the implementation notes, and say whether 07:00 is India time. | Read-back on dev: the zone value, and one real run's `last_execution` time converted to India time. | Part 1 "each morning" | P2 | |
| OPS-26 | **The job is correct whenever in the day it runs.** It takes "today" from the clock when it starts, never from the tick it was meant for. **A missed tick is not backfilled for a past day.** If the scheduler was down at 07:00 and recovers at 11:00, the job runs once at 11:00 (Inference from how Frappe compares `last_execution` with the next cron time; **Not checked in source**, so the test decides). If it never runs that day, the notices keep yesterday's text, which is true except for a day fixed since; OPS-38 covers that case. | Test: set the job's `last_execution` to yesterday, call the scheduler tick at a time after the cron minute, assert the job is enqueued once. Second tick the same day: not enqueued again. | Part 1 | P2 | |
| OPS-27 | **Safe to run twice and safe to stop half-way.** Run the job twice in a row: the **second run writes zero rows, deletes zero, cancels zero**. Kill it after the first chunk of 200 and run again: the end state is identical to one clean run. This replaces my §1 "sent today" stamp (OPS-2 stays withdrawn). | Test: seed 20 people with held days; run; snapshot all reminder rows (name, `modified`, subject); run again; assert every `modified` is unchanged and the count of writes is 0. Then seed 450, raise inside chunk 2, rerun, compare with a clean run. | Part 1; budget §3 "re-running never double-counts" | P1 | |
| OPS-28 | **The company switch is read first.** Off (or held days off) means one read per company and a return: **no other query, no write**. The worker **re-reads the switch before each chunk**, so switching it off stops a running job within one chunk (at most 200 people). | Test: switch off, count statements: at most the company list plus one switch read per company. Test: flip the switch off between chunk 1 and 2, assert chunk 2 does nothing. | Decision 10 (D5); budget §3 rollback | P1 | |
| OPS-29 | **Chunks, per-person isolation, an explicit timeout.** Commit every 200 people (the `announcements.CHUNK` pattern, Fact). One person's failure is caught, counted and skipped; the rest go on. The enqueue sets a timeout; I propose 900 seconds (my number) against a bar of under 60 seconds on a DTC copy (measurement M3). A job that hits the timeout must be visible (OPS-47). | Test: make one person's data raise; assert the others are written and the failed count is 1. Read the enqueue call: `timeout` is set. | Part 1; budget §3 "every background job gets a timeout and a defined end state" | P2 | |
| OPS-30 | **Job arguments are the company name only.** No dates, no names, no employee ids, no amounts, in arguments, log lines or Error Log titles. Redis stores arguments (lesson 9). | Test: patch the enqueue call, assert the keyword arguments equal `{company}` and nothing else. Grep the log lines the job writes for any employee id pattern. | SEC and privacy; lesson 9 | P1 | |
| OPS-31 | **Query shape, restated from OPS-1 and OPS-16 so the BA can write the criterion:** one grouped read per company for Held rows; holidays once **per distinct holiday list**, never once per person; open requests in one batch; **the statement count is the same for 20 people as for 2,000**, and the scope stays in the database (no `IN (...)` list of ids built in Python). | Test: seed 20, then 200 people over 1 and over 3 holiday lists; assert the counts match across headcounts and rise only with the number of lists. | Budget §2 "queries per request", "a scope inside a query" | P2 | |

### 2. The cross-month check: route rules and rate

| ID | Requirement | How a test proves it | Traces to | Level | Decision |
|---|---|---|---|---|---|
| OPS-32 | **Route.** The check is a whitelisted method that accepts **POST only** (`methods=["POST"]`), is **not** `allow_guest`, and takes `employee` through `_subject` exactly as `month()` does. A signed-in person may ask about themselves; HR or a manager may ask about someone the existing rules let them open; **nobody else gets an answer.** `Guest` is refused. | **Test over a real HTTP request, not by calling the Python function** (the project's notes record that unit calls miss gates): (a) no session: refused; (b) GET: refused; (c) employee asks about a colleague: refused with the same words `month()` uses; (d) HR asks about a person in scope: answered. | Part 0; budget §4 "permissions server side on every path" | P1 | |
| OPS-33 | **Nothing is cached at a shared layer.** The check's response carries no `Cache-Control: public` and no positive `max-age`. **No CDN** is added. **`deploy/nginx.conf` is not changed by this slice.** Fact, read today: `proxy_cache` has no match in the file; `Cache-Control` appears twice, at lines 229 and 458, **both inside `location ^~ /assets/`** (`expires 30d`, `public, immutable`), so no API answer is cached at the nginx layer. I corrected §2's evidence line to match. Not checked: headers Frappe adds itself, and the service worker (my §2 search found no fetch handler). | Test: read the response headers of a real POST; assert no `public` and no `max-age` above 0. Check: `git diff origin/dev -- deploy/nginx.conf` is empty at release. If it is not empty, `scripts/check_nginx_parses.sh` must pass first (lesson 13). | Part 0; OPS-21 | P1 | |
| OPS-34 | **Call budget on the client: one check on opening the Attendance panel (in parallel with `month()`), one after a send or a fix. None on an arrow tap.** The answer is the same for every month on screen, so tapping six arrows must not make six calls. | Test (DOM or network log): open the panel, tap 6 arrows, count check calls: 1. Send a fix: 2. | Part 0; budget §2 3G budget | P2 | |
| OPS-35 | **Server cost:** about 4 statements, **identical with 1 held month and with 6**, under 500 ms p95 on a DTC copy. No server cache, no client cache beyond the open panel (§2 1; reasons stand). | Test: statement count equal across 1 and 6 held months. Time 20 calls (measurement M1). | Part 0; budget §2 API 500 ms | P2 | |
| OPS-36 | **Rate limit: no new limit of our own.** Fact: the check falls under `location /api/` with `limit_req zone=kinexus_api burst=30 nodelay`, zone rate **120 requests a minute per client address** (`nginx.conf:82` and `:310-311`; the second server block repeats it at `:529`). **Inference, a risk to name:** one DTC store on shared Wi-Fi is one address. 40 phones opening Attendance together is about 80 calls (`month()` plus the check) in seconds, which can pass 30 burst. **Not measured.** The build must therefore treat **HTTP 429, a timeout, or any error as "could not check" (grey)**, never green and never "0 days" (design D1; FR-F10). If M1 or a real store later shows 429s, raise it then; I do not recommend a new zone on suspicion. | Test: force the check to answer 429 and again to time out; assert the banner shows the grey state and the existing month still draws. | Part 0, D1; no new moving part | P2 | |



### 3. The email queue (ALV-652)

| ID | Requirement | How a test proves it | Traces to | Level | Decision |
|---|---|---|---|---|---|
| OPS-37 | **This slice adds zero rows to `Email Queue`.** None from the daily reminder, the supervisor notice, "your supervisor added a time", the arrear job, or HR's approve message. Notices are `Notification Log` rows of type `Alert` and nothing else. No call to `frappe.sendmail`, `frappe.enqueue(... sendmail ...)` or any Notification doctype with an email channel is added. **The slice does not unmute and does not clear the 13,818 queued messages.** Unmuting is bench-wide and is Surbhi's decision, separate (ALV-652). | **The test must be able to fail.** (1) Run it with email **not** muted (`mute_emails` off for the test) and with an enabled outgoing Email Account row present, so a real `sendmail` would insert a row. (2) **Positive control first:** in the same test call `frappe.sendmail` once and assert the row count rose by one; if it does not rise, the test setup cannot detect mail and the whole test is void. (3) Count `Email Queue` rows, run each of the five paths, count again: delta 0. (4) A static gate: `grep -rn "sendmail" ` over the files this slice changes returns nothing new. (5) On the local bench, measurement M5: the row count before and after the first real run, and the number is the same. | Part 1, 2, 4; `announcements.email_is_active` (Fact) | **P1** | |

### 4. The notice rows (carries OPS-14, OPS-17, OPS-20)

| ID | Requirement | How a test proves it | Traces to | Level | Decision |
|---|---|---|---|---|---|
| OPS-38 | **One row per person, renewed in place, written only on change, deleted when nothing is left.** A person with no held day has no row. On renewal `creation` and `modified` are reset to now, **and the value is read back** (the "Today" label and the 30-day window depend on it). The row carries dates only: no amount, no reason, no supervisor name. **Fixing the last fixable day deletes or rewrites the row in the same request that files the fix;** a failure there is logged and **never blocks the punch fix**. Leaver, person on leave, company switched off: row deleted at the next run. **No dated history of reminders is kept.** | Test: second run writes zero (OPS-27). Test: file the last fix, assert the row is gone in the same response. Test: make the row removal raise, assert the fix still saves and one log line names the row, not the person. Test: rows after 30 simulated days stay at one per person. | Part 1; budget §2 "writes only on change" | P2 | |
| OPS-39 | **`notices_feed` stays at or under its 14-statement ceiling**; the new kind is folded into the existing count, not given its own. The pin order between an announcement and a held-day row is written down before the build (**Decision for the PM**; my default: announcements first, then the held-day row, because an announcement is a deliberate message from HR). | The existing ceiling test passes unchanged. A new test seeds both kinds and asserts their order. | Home; budget §2 | P2 | |

### 5. The arrear: mechanism, rules, default (resolves OPS-5, OPS-6)

Pay is Tier 1. Everything here is **P1** unless marked.

| ID | Requirement | How a test proves it | Traces to | Decision |
|---|---|---|---|---|
| OPS-40 | **Mechanism (resolves OPS-5).** The arrear reuses the engine-made Additional Salary path in `payroll_slip.py` (`_set_additional_salary`, lines 216-272): same-amount means no write, a changed amount cancels and re-makes with `amended_from`, nothing owed cancels. **It runs as its own job on `long`, never inside salary-slip save or validate**, so a failure cannot stop a slip from saving. **One trigger only.** My recommendation: the daily sweep, because it is repeat-safe and heals itself. The approve button then **promises "added to December's salary"** and the write follows by the next morning, always before the next slip is made. That wording is the designer's (§7); **the BA and Surbhi confirm "by the next morning" is acceptable.** **The reconciliation the design missed (bad news 2):** because the path replaces by (person, component, month), **the job must compute the person's whole arrear total for the target month on each run and write one record per person and month**, with the days listed in the line's remarks and on the payslip text. It must use a component the red and green engine lines do not use, so their replace logic never touches it. The path also needs a Rule Set name for its reference (`ref_docname`, :266); the engineer says what is used. | Test: slip save with the arrear function forced to raise: the slip still saves. Test: two released days for one person in one month: **one** Additional Salary, total of both, still one after a second run. Test: a hand-typed Additional Salary of the same component is left alone (engine reference filter, :237). | Part 4; budget §3 | |
| OPS-41 | **Target month (resolves OPS-6, part a).** An arrear is **never written into a month whose salary slip for that person is submitted.** Fact: a submitted slip never takes a later Additional Salary, so the money would be silently lost. Target is the first month after the day's own month in which that person's slip is not submitted. **If there is none** (the person has left; Frappe refuses a payroll date after leaving, a rule `push_marks_to_additional_salary` already respects, :282-286; or the next month is also final): **write nothing, count it as "no open month", and show it on HR's close line** so HR pays by hand. Never quietly pick a closed month. Open for Surbhi/BA: the date for "the month after the open month" when no later slip exists yet (Q-A). | Tests: Nov final and Dec not: Dec. Nov and Dec both final: nothing written, counted, visible on HR's line. Leaver with relieving date in Nov: nothing written, counted. | Part 4; brief Q7 | |
| OPS-42 | **Reprocess rule (resolves OPS-6, part b).** When `payroll_reprocess` returns a day to Held, **the engine-made arrear for that day is removed from the total** (recomputed per OPS-40, so the record is amended or cancelled). **If the arrear's month slip is already submitted, nothing is cancelled**; the case is written to the log as a count and shown on HR's close line, because money was paid for a day that is held again and only a person can decide that. **Never silent in either case.** The rule is written and its tests are written **before** the arrear is built. | Test: release day, make arrear, reprocess to Held, slip not submitted: arrear gone. Same with slip submitted: arrear untouched, one flagged count. | Part 4; project note "re-running an old month holds odd days" | |
| OPS-43 | **No day-one backlog sweep.** The first run must not pick up every past held day that was approved after a final slip. It considers only days **approved on or after the release moment**, and **before the main release Surbhi is shown one number: how many days and how many people the job would touch** (a read-only count on a copy of production data, measurement M9). If the number is not the one she expects, the release waits. Open for the BA: where "approved at" is read from (Q-B). | Test: seed an old approved day with a final slip: not touched. The count query is in the dry-run notes. | Part 4; brief Q5 | |
| OPS-44 | **Defaults, and a switch a migrate cannot flip back.** Four new Company fields (cap, payroll day, arrear switch, reminder switch). The **column default for both Checks is 0**. **A one-time patch in `patches.txt`** sets both to 1 **only** for companies where `alvoraa_hold_odd_punch_days` (Fact, read in `held_day.py`) is on. **Not `after_migrate`.** Setting a default in an after-migrate hook would undo every emergency switch-off on the next deploy. The cap field default is 20; empty or 0 on the server falls back to 20; a value above 50 is refused on save by name, range and value (design §6; this meets OPS-9). | Test on a fresh site built as CI builds one (lesson 6): hold on gives both ON; hold off gives both OFF. **Then switch one OFF, run `bench migrate` again, read it back: still OFF.** Read back the stored values per company after the migrate on dev and quote them. | Decisions 8, 10; D5 | |
| OPS-45 | **Off switch for the arrear.** Off means the job returns before any query. It is read again before each person's write, so a switch turned off mid-run stops it within one person. **Turning it off does not cancel arrears already written.** The runbook gives HR the way to list and cancel them before the slip is made (read-only list: Additional Salary with the engine reference, the arrear component and a payroll date in the target month). The word "Arrear" is not shown to an employee while it is off (design §7). | Test: switch off between person 1 and 2 of a run, assert person 2 gets nothing. Test: switch off, run: zero statements beyond the switch read. | Part 4; budget §3 rollback | |
| OPS-46 | **Idempotency (the repeat-safe test, as asked).** Run the arrear job twice: **second run inserts zero, cancels zero, amends zero Additional Salary rows.** Kill it after 40 of 90 people and run again: the end state equals a clean run, and the 40 already made are untouched (their `modified` unchanged). The log line reads: made N, left alone N, failed N, **no names**. | Test: count Additional Salary rows by `docstatus` before and after each run; compare `modified` values. | Part 4; budget §3 | |

### 6. Backups and the dry run (resolves OPS-7)

| ID | Requirement | How a test proves it | Traces to | Level | Decision |
|---|---|---|---|---|---|
| OPS-49 | **Dry run on a copy, before the main release, per `REHEARSAL.md`** (file exists in the worktree; I did not read it today, so the engineer reads it first). On a restored copy of DTC data, never on production: (1) migrate, then read back the four fields per company; (2) run the arrear job for real **on the copy**; (3) run it again and require zero writes; (4) kill and rerun once; (5) tie out: the number of arrears and their total equal an independent count of the days that should be released, worked out with a separate query; (6) reprocess one day back to Held and read the result; (7) time the job. **The bar is the one in my §1: tens of documents in under a minute (my number, not a measurement).** There is no `dry_run` flag in the job: running for real on a copy is the cheaper rung. Kill criterion 4 in the brief (paid twice, or paid for a day that went back to Held) stops Part 4. | The notes record the commands run and their output, with the date and the copy's name. | Part 4; brief §16 | **P1** | |
| OPS-50 | **A backup that has been restored.** Before the main release: a database backup of the DTC site is taken, its size and file name are recorded, and it is **restored to a throwaway site** where the row counts of Salary Slip and Additional Salary match production's. The budget asks for a restore drill each quarter; this is the one for the first release that writes pay. Also record free disk on the server **before the image pull** (lesson 16): the disk gate must have run, and I could not check its current figure (**Not checked**). | Counts compared and quoted. | Budget §3 "a backup never restored is a hope" | **P1** | |
| OPS-51 | **Landing proof for each deploy** (lessons 2, 3, 14, 20): the pin file the stack reads names the new tag; every app container in the stack reports that tag; the new code is in the container; `assets.json` in the sites volume matches the image's. For dev the workflow is run from `dev` with `gh workflow run Deploy --ref dev`, not the automatic run from `main`. **The rollback tag must be read in the package we pull from before the deploy starts.** Do not call the deploy a landing from a green run alone. | Quoted outputs, below in section 9. | Release | P1 | |

### 7. Monitoring: what to watch, and the number that says it is going wrong

Fact: `health.collect_scheduled` already carries error counts and scheduler state up to the control plane, titles and counts only (read in the hook comment). I did not read its body, so the engineer confirms the two numbers below can ride on it; if not, one log line a day is enough. **No new dashboard.**

| ID | Requirement | Wrong number | Level | Decision |
|---|---|---|---|---|
| OPS-47 | Each daily run logs, with no names: reminder rows **written, deleted, failed, skipped (no change)**; arrears **made, left alone, failed, no open month, held again after payment**. A failed row must appear in the health collection, not only in Error Log. | **failed is not 0** on any day: look the same day. **"no open month" or "held again after payment" is not 0:** HR needs to see it that day. | P2 | |
| OPS-48 | Seven-day watch after the release, owner Surbhi or a person she names. The five checks: **(1)** `Email Queue` count equals its value before release (13,818 on 11 Dec, to be re-read); **any change is a stop-and-find-out (P0).** **(2)** The reminder job logged by 07:30 each day (if 07:00 is chosen). **(3)** Rows written today is never more than the people with a held day. **(4)** Arrears made today equals the days HR approved after a final slip, which HR can count by hand. **(5)** **One** report of a reminder about a day the person could not fix stops Part 1 (brief kill criterion 5): switch it off first, then find the cause. Also, after each deploy, the production worker check from lesson 15: `docker top` and the `rq:workers` registration for `worker-long`, never `docker ps` alone. | See each. | P2 | |

### 8. Off switches and rollback (15 minutes, no deploy, each part on its own)

Budget: rollback in 15 minutes or less, no deploy to disable. **Fact (lesson 22):** a rollback by redeploy has been measured at 6 min 54 s on dev and 7 min 09 s on production (run logs, 22 September), **not re-measured today**, and needs the old tag to exist in the package.

| ID | Part | How to stop it, with no deploy | What it leaves behind | Proof | Decision |
|---|---|---|---|---|---|
| OPS-52a | **0: cross-month check and banner** | **There is no off switch, and I do not recommend one:** it is read-only and its failure state is grey ("could not check"), which is safe. Rollback is a redeploy of the previous tag, about 7 minutes plus the pull (Fact above; the previous tag's presence in the package is **Not checked**). | A wrong banner in the meantime; no data changed. | **This misses "no deploy to disable". It is an intentional trade-off. The budget wants a named, dated exception. Surbhi accepts or asks for a switch.** | |
| OPS-52b | **1: daily reminder** | Untick **Send Daily Held-Day Reminders** on the Company (D5). The next run, or the next chunk of a running one, does nothing. | Existing reminder rows stay until deleted. The job deletes rows only when it runs, so **with the switch off the rows are not cleaned**. Requirement: a switch-off must make the job **delete that company's reminder rows on its next run, then stop** (one delete, nothing else), otherwise a stale "1 day not paid yet" sits on the bell for ever. | Test: switch off, run once, rows gone; run again, nothing. | |
| OPS-52c | **2: supervisor hand-over** | Empty **Payroll Runs On Day** (design: empty means no hand-over). Untick the reminder switch also stops the notice (D5 help text says so). | The supervisor notice rows, handled as 52b. The list's strip and the send path are existing code and stay. | Test as 52b. | |
| OPS-52d | **3: cap** | Set **Most People In One Bulk Send** to 20, or empty. The server falls back to 20 (OPS-44). | Nothing. | Test: field empty, server answers 20. | |
| OPS-52e | **4: arrear** | Untick **Pay A Late-Fixed Held Day As An Arrear**. The job stops within one person (OPS-45). | **Arrears already written stay** until HR cancels them (runbook in OPS-45). This is the one part where switching off is not a full undo, so the first real run is gated (OPS-43, OPS-49, OPS-50). | Test: switch off mid-run. | |

Each switch is read back after it is changed and the value quoted. **Do the rollback drill once on dev before the main release**: switch each off in turn, run the job, read the result, switch back on. Time it. (Command list, section 9, all need approval.)

### 9. Commands for Surbhi to approve. **None has been run.**

Every line is a read unless it says so. The site name and bench path are **not read by me today**; `<site>` and `<bench path>` are placeholders the engineer fills from `local-bench-setup`, and the Frappe table names are from my knowledge of Frappe (**Not checked on a site**). Dev lines need her word under CLAUDE.md §1; local-bench lines need only the engineer.

| # | What | Where | Command (shape) | Needs approval |
|---|---|---|---|---|
| M1 | Time `attendance_correction.month` and the new check, 20 calls each, p50 and p95; print statement count with 1 and 6 held months | dev, DTC copy | engineer's timing script with `frappe.db.sql` call counter | **Yes** |
| M2 | Count distinct holiday lists used by active DTC employees (sets the job's cost) | dev, DTC copy | one grouped read on Holiday List Assignment (`frappe-employee-holiday-list-column-stale`: read the Assignment table, not the Employee column) | **Yes** |
| M3 | Time the job's single grouped query | dev, DTC copy | `EXPLAIN` then run with timing | **Yes** |
| M4 | Slow-3G profile, signed in as a made-up person, Attendance panel and Home finish times, before and after | local bench, Chrome DevTools | the engineer's browser | Engineer, local |
| M5 | `Email Queue` row count before and after the first job run | local bench | `SELECT COUNT(*) FROM \`tabEmail Queue\`` | Engineer, local |
| M6 | Read back the four Company fields per company after migrate, and after a second migrate with one switched off | dev, then the copy | `SELECT name, <fieldnames> FROM tabCompany` (fieldnames set by the engineer) | **Yes** |
| M7 | Read the `Scheduled Job Type` row for the new entry, and System Settings time zone | local, then dev | `SELECT method, frequency, cron_format, last_execution FROM \`tabScheduled Job Type\` WHERE method LIKE '%held%'` | Local yes; dev **Yes** |
| M8 | Rollback drill: each switch off in turn, run, read, switch on | dev | Desk, then the M6 read | **Yes** |
| M9 | How many days and people the arrear would touch on first run | a restored copy, **never production** | read-only count (OPS-43) | **Yes** |
| M10 | Backup and restore to a throwaway site; compare Salary Slip and Additional Salary counts | the copy, never production | `bench --site <site> backup`, then restore (the user runs it) | **Yes** |
| M11 | After deploy: pin file, every app container's tag, the file inside the container, `assets.json` volume vs image; `docker top` and `rq:workers` for `worker-long` | dev, then production | read-only, the user runs it (lessons 2, 3, 15) | **Yes. Production is the user's, never mine.** |
| M12 | Dev deploy exercise | dev | `gh workflow run Deploy --ref dev` (lesson 14) | **Yes** |

### 10. Where each earlier OPS stands now

| ID | Status after this stage |
|---|---|
| OPS-1, OPS-16 | Restated as OPS-31 |
| OPS-2, OPS-12 | Stay withdrawn; replaced by OPS-14 and OPS-27, 38 |
| OPS-3, OPS-4 | OPS-37 (no email). **OPS-4 stays open:** do DTC's frontline staff have a login? Not checked. Q9 in the brief. |
| OPS-5 | **Resolved as OPS-40** (with the one-line-per-day trap) |
| OPS-6 | **Resolved as OPS-41 and OPS-42**; the month-after-next date is Q-A |
| OPS-7 | **Resolved as OPS-49** |
| **OPS-8** | **REINSTATED by Surbhi, 11 Dec.** Arrear ON where held days are on, OFF elsewhere. Built as OPS-44. **OPS-22's "withdraw OPS-8" is superseded; do not quote it.** |
| OPS-9 | Met by design §6 and OPS-44 |
| OPS-10 | Open for the BA: the reminder stops when the day moves to the supervisor's list. Text changes at hand-over (brief part 1); the job must follow |
| OPS-11 | OPS-47 |
| OPS-14 | OPS-38 |
| OPS-15 | OPS-32 to OPS-36 |
| OPS-17 | OPS-39 |
| OPS-18 | OPS-27 and OPS-37 |
| **OPS-19** | **APPROVED as D5.** Built as OPS-28 and OPS-52b |
| OPS-20 | OPS-38 |
| OPS-21 | OPS-32, OPS-33 |
| OPS-22 | **Superseded**, see OPS-8 |
| OPS-23 | The five measurements are M1 to M5 above |
| OPS-13 | Surbhi chose one slice. Order of work stays as the brief says (0, then 3 and 2, then 1, then 4 last). **A release in one piece means the arrear's first run happens in the same deploy as the rest: that is the P1 in bad news 1.** I recommend OPS-49 to OPS-51 happen before the main release, and that the arrear stays gated by its switch **until Surbhi reads the OPS-43 number**. If she wants the default ON to hold, the arrear job must be reachable only after that read. |

### 11. Questions

| # | Must know | My reading | Why it changes the plan | Default to keep moving |
|---|---|---|---|---|
| Q-A | When the arrear's month has no open slip yet (December final, January not made), which date does the Additional Salary take? | Nothing in the design says. Fact: the path needs a payroll date inside the slip's period | OPS-41 | Write nothing, count it, HR pays by hand. Safer than a guessed date |
| Q-B | Where is "approved at" read from, so the first run does not sweep the past? | Not checked | OPS-43 | Use the Attendance Request approval time; the engineer confirms it exists |
| Q-C | A company that turns held days on **after** this migrate: does its arrear switch start OFF? | With a patch, yes. The brief says "defaults ON where held days are on" | New tenants | Starts OFF, HR ticks it; simpler than a derived default. Tell the BA |
| Q-D | Is "added by the next morning" acceptable for the arrear, given HR's approve message says it is added? | Design §7 words imply at once | OPS-40 | Yes. One trigger, the daily sweep |
| Q-E | What hour? | PM | OPS-25 | 07:00 India time |

### Subtract pass

Removed from my own first draft of this stage: a `dry_run` flag on the arrear job (run for real on the copy instead); a second schedule for the arrear and one for the supervisor (one entry for part 1+2, one trigger for the arrear); a new nginx rate zone for the check (the `/api/` zone already applies); a per-person "sent today" stamp (stays withdrawn); a retention job for reminder rows (in-place renewal makes it unnecessary); a first-run ceiling on the number of arrears (Surbhi reading one number is cheaper and clearer); a Part 0 feature switch (read-only, safe grey state; I ask her to accept the exception instead). **Kept** because each stops a real failure: the positive control on the email test, the patch-not-after_migrate rule, the one-record-per-person-month rule, the target-month rule, and the backup restore before the first pay write.

### Left behind

Nothing. I changed one file, `07-devops-inputs.md`, by appending this §3. §1 and §2 are not rewritten. No container, site setting, bench command, git write, dev or production call. Reads only: files named at the top, `git log -1`, `grep` on `nginx.conf`, `hooks.py` and `payroll_slip.py`.

---

## §4 Strategy - 11 Dec 2026

I advise. Surbhi decides. I ran no command that changes anything and pushed and deployed nothing.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, SHA `76b40563e`. The engineer's `00-impact-analysis.md` in full; my §1 to §3; `held_day.py` (lines 23-146), `patches/v1_0/advance_accept_existing_095.py`, `hooks.py` (after_migrate list, lines 875-895), `.github/workflows/deploy.yml` (trigger, migrate lines), `build-image.yml` and `ci.yml` (triggers, concurrency). I ran `git fetch origin dev` (a read of the remote; it moves only the local `origin/dev` pointer) and `git diff --stat` / `git diff -U0` against it, and read the hunk lines of slice 175's uncommitted `ess/portal.js` in `/Users/mac/hr-app/.claude/worktrees/175-loan-one-click-payout`. **Not checked:** any timing, any site, any live server, the Frappe `run_patches` order directly (I rely on the repo's own patch comment, below), whether Build Image waits for CI.

### Bad news first

1. **P1. The patch cannot simply `set_value` on the new Company fields.** The new Company fields are made by `held_day.after_migrate` (`create_custom_fields(FIELDS)`), and the repo's own patch `advance_accept_existing_095.py` says in a comment: *"This patch runs before after_migrate, which is what creates the fields."* Fact: I read both. So on the **first** migrate the column does not exist when the patch runs, and the patch fails (inference from that comment; the test in OPS-53 proves it). The 095 patch's answer is to call `create_custom_fields` for its own fields at the top. The 104 patch must do the same. Fail here and `bench --site all migrate` stops on that site, and the sites after it are silently left behind (the 1,780-deletes lesson).
2. **P2. Defaults reach every tenant, not only DTC.** The patch applies to **every site** the deploy migrates and to every Company with held days on. I have not read which companies on which sites have the switch on (**not checked**). A demo or second tenant with it on would get reminder rows from the next 07:00 run. OPS-54 is the read-only count.
3. **P2. A tenant that turns held days on later gets the reminder OFF.** A patch runs once. Q-C in §3 already says this; the engineer's plan does not say who tells HR to tick the box. Needs one line in the field's help text.
4. **P2. Part 0b is the only part with no off switch, and it sits on the page every employee opens.** See OPS-52a restated below.
5. **P3. The engineer's base SHA is out of date.** The analysis says `origin/dev` is built on `c4acd35b5`. `git merge-base HEAD origin/dev` returns `76b40563e`, which is our own HEAD. So the rebase is a plain fast-forward of 23 commits under us, not a re-base across a fork. (Fact, command run today.)

### 1. Where I agree and disagree with the engineer

| # | Engineer's position | My position | Why |
|---|---|---|---|
| E1 | Two pushes: (1) Parts 1, 3, 4-lite, 0b; (2) Part 2 | **Agree** | See section 3. The reminder's "Open it" link (`?held=me`) waits for the check that 0b builds, so they cannot be split cleanly |
| E2 | Order: rebase, baseline, 4-lite, fields/patch/cap, Part 1, 0b, Part 2 | **Agree, with one move:** run the notices ceiling test **inside the baseline step as a gate**, and **build the patch before the job** | Section 4 and OPS-53. The rest of the order is right: Part 1 is urgent and 4-lite is smallest |
| E3 | Run the 14-statement test first | **Agree, and I make it a gate** | OPS-55 |
| E4 | Renew the row with `set_value`, resetting `creation` and `modified` | **Agree** | OPS-56 |
| E5 | One new `ignore_permissions` (1957 to 1958) with a ceiling row | **Agree, operationally acceptable** | OPS-57. I defer to the security engineer on whether it is acceptable as policy |
| E6 | Part 0b has no off switch; rollback is a redeploy | **Agree it is the right build. Disagree it can be silent.** Surbhi must name the exception | OPS-52a, restated in section 7 |
| E7 | Start date 1 Dec 2026 in the patch (S1) | **Agree, and it is the right fix.** It must be written as a plain date in the patch, not "the migrate date" | OPS-53 |
| E8 | Company gains four fields (cap, payroll day, switch, start date) | **Agree** (Surbhi's "three" counts the visible ones). No arrear field | Section 2 |
| E9 | Cap field default 20 with the server reading empty or 0 as 20 | **Agree.** An Int default of 20 is written into every existing Company row when the column is added, which is what we want | OPS-53 |

I found **no point where I would overrule the engineer.** I add gates and the patch order trap.

### 2. Image, Compose, nginx, pins

| Item | Answer | Evidence |
|---|---|---|
| Dockerfile, app list, Compose files | **No change.** No new app, container, volume, queue or dependency | Engineer §1: "No new DocType, no new app, no new page, no new dependency". I have not diffed `deploy/` for the finished branch; **the check is OPS-58, run at release** |
| `deploy/nginx.conf` | **No change expected.** The check call is an ordinary signed-in POST under `/api/`, covered by the zone that exists (§3 section 2). One-line proof at release: `git diff origin/dev -- deploy/nginx.conf` is empty, plus `scripts/check_nginx_conf.py` | Lesson 13: one nginx serves production and dev |
| New queue / worker | **None.** The job runs on `long`, which exists. After the deploy, prove `worker-long` is alive by `docker top` and `rq:workers`, not `docker ps` (lesson 15) | §3 section 1 |
| Scheduler | **One new cron line `"0 7 * * *"`.** It becomes a `Scheduled Job Type` row only when `bench migrate` runs (`sync_jobs()`, `frappe/migrate.py:162`, read in `a175-bench`). **A deploy with migrations off ships the code and no job.** Both automatic deploys set `migrate=true` (`deploy.yml:159`); a manual run asks for it (`:47`) | OPS-60 |
| Version pinning | **Nothing new to pin.** Image tag is the pin. Frappe itself: engineer read `v16.35.0` in `a175-bench`; production's version is **not checked**; read it at release | |
| Patch list | One line at the end of `patches.txt`. `origin/dev`'s 23 commits do not touch `hooks.py` or `patches.txt` (`git diff --stat`, empty), so the clash risk is with someone who pushes later | |

### 3. The push plan, with timing

**Facts from the files and your numbers.** CI and Build Image are separate workflows that start on the same push. Deploy starts only when **Build Image** completes (`deploy.yml:17-20`). CI cancels a running CI on a new push to the same branch (`ci.yml:16-18`, `cancel-in-progress: true`). **Deploy never cancels a running one** (`deploy.yml:181-183`). Last runs, as you gave them: CI about 15 min, Build Image about 15 min. The deploy adds the pull, the migrate and the known 7-minute wait (lesson 22). **Estimate:** a push reaches a deployed dev in about 30 to 40 minutes, and CI's verdict arrives at about 15. Whether Build Image waits for CI is **not checked**.

**Seven pushes** would mean each new push cancels the CI of the one before it, the 22-minute deploys queue behind each other, and dev would carry a half-built feature (a banner without its job) for hours. Two pushes is right.

**Why not split Part 1 from 0b.** I looked for a way to ship the urgent reminder alone, because every day adds about 24 held days. The cost: the reminder's **Open it** link for an employee (`?held=me`) sets the month to the oldest month using the check that Part 0b builds (impact analysis section 4, Part 1 step 7). Without 0b the link would open the current month and hide the earlier ones, which are the days that matter. **So one push, but the engineer should do Part 1 first and then 0b without a pause,** as the order already says. If 0b stalls, the fallback is to cut the `?held=me` listener and ship the link as plain "open Attendance". That is a real fallback, written here so nobody has to invent it.

**The plan I recommend (all pushes need Surbhi's word, each one separately):**

| Step | What | Who says go | Gate before it |
|---|---|---|---|
| 0 | Rebase onto `origin/dev` (fast-forward of 23), read the diffs, baseline tests incl. the notices ceiling | engineer, local | OPS-55 |
| A | Build everything for push 1 locally, tests, review, release readiness | Surbhi reads the report | CI-equivalent local run: `scripts/check_app_integrity.py`, `scripts/check_nginx_conf.py` |
| B | **Push 1 to `dev`**: 4-lite, Part 3, Part 1, Part 0b, the patch | **Surbhi: "push to dev"** | One push, then wait for the **whole** CI and the deploy; no second push meanwhile |
| C | Landing proof on dev (section 6), patch read-back, run the job once on dev | Surbhi approves the dev reads | OPS-61 |
| D | **Push 1 to `main`** | **Surbhi, after she tests on dev**, in the night window (her standing rule) | Landing proof on production, three ways |
| E | **Push 2 to `dev`**: Part 2 (dormant while Payroll Runs On Day is empty) | Surbhi | Same as B |
| F | Push 2 to `main`, then a person types the payroll day into the Company form | Surbhi; typing the day is a production configuration act and needs her word | Payroll run date (O-2) |

**December timing is the risk, not the push count.** The scheduler fires at 07:00. A deploy done on the morning of day N means the first reminder reaches people on morning N+1. **Recommend (Consider):** once the deploy is proven, Surbhi may approve a one-time run of the job for DTC so the first reminders do not wait a day. It is a production write of notification rows only, no money. Command in section 8, marked for approval.

### 4. The patch that sets the new Company fields

**Rung:** one patch, one file, about 20 lines. A column default cannot say "on only where held days are on", and `after_migrate` would undo every switch-off on the next deploy (OPS-44).

**Name (proposed, grep before use):** `alvoraa_portal.patches.v1_0.held_reminders_defaults_104`, one line at the end of `patches.txt`.

**What it does, in this order:**

1. `if not frappe.db.exists("DocType", "Company"): return`.
2. **`create_custom_fields({"Company": [the four new fields]})` first**, using the same field list `held_day.FIELDS` carries, so there is one definition, not two. This is the 095 precedent and it is the answer to bad news 1.
3. For each Company where `alvoraa_hold_odd_punch_days` is 1: `frappe.db.set_value("Company", name, {"alvoraa_send_held_reminders": 1, "alvoraa_reminders_from": "2026-12-01"}, update_modified=False)`. A plain date, written in the file. **Only where `alvoraa_reminders_from` is empty**, so a hand re-run can never overwrite a later edit. `db.set_value` skips the Company validate hook, so the "start date is server-owned" guard does not block the patch.
4. Companies with the switch off get nothing: the Check's column default is 0 and the cap's is 20.
5. **Read each Company back** and print one line per company: name, the three values. Counts and company names only; no person names.

**Not in the patch:** no arrear field, no payroll day (left empty on purpose: empty means Part 2 is off), nothing written to Attendance, Attendance Request, Salary Slip or Additional Salary. **Nothing in it writes money.**

**Migration risk.**

| Risk | Rating | Why / what stops it |
|---|---|---|
| `ALTER TABLE` on `tabCompany` | Low | Four columns on a table with a handful of rows per tenant. Estimate, not measured |
| First-migrate order trap | **P1 until tested** | Step 2 above. Test in OPS-53 |
| Failing on one site stops later sites | **P1 if it can fail** | Patch is short, each statement guarded; the dev migrate is run on the **same set of sites** as production first (OPS-54) |
| Second migrate flips a switch back on | Low | Patch Log records the run; step 3 also checks the date is empty. Test in OPS-53 |
| Applies to non-DTC tenants | P2 | OPS-54 |

**What a rollback of the patch looks like.**

- **There is nothing to undo for money or people.** The patch writes only Company values and Custom Field rows. The old image ignores unknown columns.
- A redeploy of the previous tag leaves the four columns and their values in place, harmless. Redeploying 104 again does **not** re-run the patch (Patch Log), so any company switched off during the pause **stays off**. That is the behaviour we want.
- To really remove: untick the reminder switch per company (OPS-52b, no deploy). Deleting the Custom Field rows and the Patch Log row is a **hand step on a live tenant and needs Surbhi's word**; I do not recommend it. The Custom Fields cost nothing to keep.

### 5. The three engineer questions you asked me, plainly

**The Notices ceiling (OPS-55).** `test_notices_076.py:187` asserts `assertLessEqual(big.n, 14)`; the comment says the true uncapped count was raised from 12 to 14 in slice 083 (read in the file). So the margin is already **at the ceiling by design**, and the engineer has not run it. Adding a kind to `NOTICE_DOCTYPES`, `OWN_COPY`, the unread count and `mark_all_seen` is the kind of change that adds a statement. **Recommend (P1 gate):** run that test, unchanged, on the engineer's own bench **before touching `notices.py`**, and quote the count it reports. If it is already 14, the plan "no new statements" must be proven by the test after the change, and **a fifteenth statement is a stop, not a number to raise** (raising 12 to 14 once was a decision; do it again only with Surbhi's word). Cost of ignoring: Home and the bell are the busiest read in the app and the Slow-3G budget is 2.5 s.

**Renewing the row in place with `set_value`, resetting `creation` and `modified` (OPS-56). I agree.**

| Question | Answer |
|---|---|
| Sort order | `notices_feed` sorts by `creation`; resetting it puts the renewed row first, which is the pin and the "Today" label §2 asked for. Without it the row would read "21 days ago" and sink. Agrees with my §2 concern |
| Audit | The row is a view of Held days, recomputed daily, and PRIV-6 says **no history of who was reminded**. Losing the first-notified time is the point. The wage record is the Attendance Request. Whether `Notification Log` keeps a Version history is **not checked**; the engineer's `update_modified=False` plus an explicit `modified` avoids a silent audit row only if track-changes is off. **Ask the engineer to read `track_changes` in `notification_log.json`.** |
| The 180-day clean-up | `clear_old_logs(days=180)` deletes by `creation` (engineer read `notification_log.py:71`). A renewed row is always young, so it survives. A D3 row (one per event) can be deleted after 180 days; that is fine, the request is the record |
| Sort or cap | The feed reads the newest 100 (`READ_CAP`). Renewed rows stay inside it. Heavy bell use could in theory push a held row below 100 newer rows in one day. Unlikely at DTC; **not measured** |
| What it breaks | The open bell does not jump when a row is renewed (no realtime event). Intentional, stated in the analysis |
| Read-back | The engineer's test re-reads `creation` (lesson: read a setting back). Keep it |

**`ignore_permissions` 1957 to 1958 (OPS-57).** Operationally acceptable. One extra counted line, one row in `CEILINGS` in `test_portal_security_010.py`, with the precedent `punch_change.py: 1`. The row is a notice the system writes on the employee's behalf. **The security call is the security engineer's**; I only say the ceiling test is the control and must be updated in the same commit, or CI fails.

### 6. CI gates and landing proof

**Must pass before Surbhi is asked to push to dev (local):**

1. `scripts/check_app_integrity.py` with a bench available (lesson 7).
2. `scripts/check_nginx_conf.py`, and an empty `git diff origin/dev -- deploy/nginx.conf deploy/compose Dockerfile`.
3. The baseline modules **before** and the same modules **after**: `test_notices_076.py`, `test_held_team_086.py`, `test_held_day_085.py`, `test_bulk_fix_096.py`, `test_portal_security_010.py`, one at a time (usage discipline).
4. The patch on a **fresh site built the way CI builds one** (lesson 6) and on **a site at the pre-slice state** (no Company fields), which is the case the first-migrate trap needs.
5. Each new test broken once and seen to fail for the right reason (commit first).

**Landing proof after any deploy, three ways (lesson, `deploy-pipeline-traps.md`):** the pin file (`.image.dev.env` for dev; production's `.image.env`), every app container on the same tag, and the file itself in the container (grep for the new function in `held_reminders.py`). Then `assets.json` in the sites volume against the image, because the portal change is JavaScript. **Then** the Scheduled Job Type row exists, and `worker-long` has a live process and an `rq:workers` registration.

### 7. Part 0b: the named exception, plainly (OPS-52a)

> **What Surbhi is being asked to accept.** Part 0b changes the Attendance banner for every employee at every company. **It has no switch.** If the banner is wrong, the only way to turn it off is to deploy the previous version, which takes about **7 minutes of the deploy itself** (measured from the 22 Sep run logs: 6 min 54 s on dev, 7 min 9 s on production), plus the image pull. **That is not 15 minutes with no deploy**, which is what the NFR budget wants.
>
> **Why I still recommend it.** It only reads. It changes no data. When the check fails it shows a **grey** "could not check", never a green tick, so its failure state is safe. The previous tag must exist in the package we pull from, which is **not checked** (OPS-62).
>
> **Her choices:** (1) accept the exception in writing with a date and the words "the banner has no switch"; or (2) ask for a Company tickbox, which the engineer says costs one more field and a read per page. I recommend (1). **The decision is hers.** It is the only item in this slice that fails a stated NFR.

### 8. Commands (none run; each needs Surbhi's approval)

**Read-only, dev, for her to approve:**

| # | Command (text only) | What it tells us |
|---|---|---|
| C1 | On the dev stack, for each site: `bench --site <site> execute frappe.db.sql --args '["select name, alvoraa_hold_odd_punch_days from tabCompany"]'` captured with stdout **and** stderr (lesson 8) | Which companies on which sites would get the reminder switched on (OPS-54). **Prefer `frappe.get_all`**; the column exists on every site where `held_day.after_migrate` has run |
| C2 | `df -h` on the server and `docker system df` before the deploy | Disk headroom gate (lessons 15, 16, 23) |
| C3 | `docker top <worker-long container>` and `redis-cli smembers rq:workers` | The long worker is alive, not just "Up" |

**State-changing, for Surbhi to approve one by one:**

| # | Step | Stage |
|---|---|---|
| S1 | `git push origin slice/104-held-days-month-end:dev` (after rebase) | dev, **her word** |
| S2 | After the deploy: read back Company values on dev: `bench --site <dev site> execute frappe.client.get_value --args '["Company","<name>",["alvoraa_send_held_reminders","alvoraa_reminders_from","alvoraa_bulk_send_max"]]'` | dev, her word |
| S3 | Switch one Company off, run `bench --site <dev site> migrate` again, read back that it is **still off** (lesson 21: never trust the write) | dev, her word |
| S4 | `bench --site <dev site> execute alvoraa_portal.held_reminders.run_company --kwargs '{"company":"<name>"}'` twice; second run must write 0 rows | dev, her word |
| S5 | Production push to `main` and the deploy through the Deploy workflow (`gh workflow run Deploy --ref dev` is for dev only, lesson 14) | production, **her word, night window** |
| S6 | One-time run of S4 on DTC production so reminders do not wait a day | production, **her word** |

**Rollback (production).** `gh workflow run Deploy` with the **previous tag** and `run_migrations` false. Time: about 7 min + pull (22 Sep logs). **Whether the previous tag exists in `alvoraa-app`, the package we pull from, is not checked** (lesson 20). OPS-62 reads it **before** push 1 reaches `main`.

### OPS rows (§4)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-53 | The defaults patch as in section 4: **`create_custom_fields` first**, then set switch=1 and start date `2026-12-01` where held days are on and the date is empty, read back. Test on a fresh CI-style site, on a **pre-slice** site (fields absent), then flip one off and migrate again | The fields are created after patches run (095 comment) | The first migrate fails on one site and later sites are skipped | Recommend, P1 | |
| OPS-54 | Before push 1 to dev, read **which Companies on every dev and production site have held days on** (C1). Surbhi decides whether each gets reminders | The patch reaches every tenant | A demo or second tenant gets reminder rows unasked | Recommend, P2 | |
| OPS-55 | **Gate:** run `test_notices_076.py` unchanged before editing `notices.py`; quote the statement count. A 15th statement is a stop | Margin unknown and at 14 by design | Home and bell, the busiest read, slows past the 2.5 s budget | Recommend, P1 | |
| OPS-56 | In-place renewal with `creation` reset: agreed. Ask the engineer to read `track_changes` on Notification Log and keep the read-back test | Section 5 | A silent version row per renewal, about 200 a day | Recommend, P3 | |
| OPS-57 | Accept 1957 to 1958 with the ceiling row in the same commit; security engineer rules on policy | Section 5 | CI fails on the ceiling test | Recommend, P3 | |
| OPS-58 | At release: empty `git diff origin/dev -- deploy/ Dockerfile .github` for this slice, plus `check_nginx_conf.py` | I have not seen the finished diff | A stray proxy or workflow change reaching production | Recommend, P2 | |
| OPS-59 | **One push to dev, then wait** for CI, Build Image and the deploy. No second push on top | A new push cancels CI; deploys queue | Dev two commits behind what was built (10 Sep) | Recommend, P2 | |
| OPS-60 | Deploy push 1 **with migrations on**; confirm the Scheduled Job Type row for the 07:00 job exists afterwards | The cron line becomes a row only at migrate | Code lands, no reminder ever runs, nobody notices | Recommend, P1 | |
| OPS-61 | After deploy, run the job twice on dev: first writes, second writes **0**; read `Email Queue` before and after | Repeat-safe and no email | A daily duplicate write, or email to a muted tenant | Recommend, P1 | |
| OPS-62 | Read, before push 1 reaches `main`, that the **previous production tag exists in `alvoraa-app`** | Rollback is a redeploy | A rollback that cannot pull | Recommend, P1 | |
| OPS-63 | Surbhi to **name the OPS-52a exception** (Part 0b has no switch), or ask for a tickbox | Section 7 | The one NFR miss goes unrecorded | Recommend, P2 | |
| OPS-64 | Add one sentence to the reminder switch's help text: **a company that turns held days on later must also tick this** | Patch runs once | A tenant turns holding on and never gets a reminder | Recommend, P3 | |
| OPS-65 | Rebase read list in section 9 before building | Shared hot files | Silent merge of someone's work | Recommend, P2 | |
| OPS-66 | Consider a one-time run of the job on DTC after deploy (S6) | Each day adds about 24 days | Reminders wait up to 24 h after landing | Consider | |

### 9. The rebase, and what to read first

**Facts, run today.** `git rev-list --count HEAD..origin/dev` = 23. `git merge-base HEAD origin/dev` = our own HEAD `76b40563e`: a straight fast-forward. The 23 commits touch **30 files**. Of the files this slice edits, only `alvoraa_portal/public/js/ess/portal.js` is changed (62 lines, all in `advHistory` to `advAcceptSheet`, lines 15296-15567) and the advance JS test. **`hooks.py`, `patches.txt`, `held_day.py`, `held_team.py`, `notices.py`, `attendance_correction.py`, `payroll_slip.py`, `payroll_month.py` and `test_portal_security_010.py` are not touched** (empty `git diff --stat`).

**Slice 175's uncommitted `ess/portal.js` hunks** (read from `git diff -U0` in its worktree today) sit at the **same lines, 15296-15567, in the same functions**. So 175 stays in the advance block too. **Inference:** no line overlap with 104's regions (engineer: 5700-6600, 9310-9400, 18404, 19950-20290). **Rating: low.**

**The real risk is not conflict, it is stale line numbers.** 174 adds 50 lines and removes 12 inside that block, and every line above 15296 is unchanged, but **`:18410`, `:20065` and everything past 15567 move down by about 38 lines** (arithmetic from the diff stat; the real shift must be read). The engineer's notes quote many line numbers. **Re-`grep` every function name after the rebase and never build from a remembered line number.**

**Read before building (OPS-65):**
1. `git diff 76b40563e origin/dev -- alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` in full (62 lines), and name it aloud as someone else's work arriving.
2. The `hr_api.py` hunk. The engineer says one hunk and that 104 does not touch it.
3. The work board `.claude/work-in-progress.md`: add a row for 104 for `portal.js` regions, `hooks.py` and `patches.txt`.
4. Fetch again before every commit and again before push; slice 175 is still moving.
5. `scripts/run_dom_tests.js` changed in 174 (4 lines): read it; the DOM tests for 104 run through it.

### 10. Capacity and monitoring (short; detail in §3)

- Job: about 25 reads and one write per person with days, per run, at DTC (engineer's **estimate**, not measured). Bar: under 60 s. **Measure on dev copy before main (M3).**
- First 07:00 run after deploy: about 200 rows written at once (**estimate**). Later days: about 200 renewals. Trivial for the database.
- Watch for seven days after production: the counts-only daily line, `worker-long` registered, no rows in `Email Queue` from this job, 429 or 5xx rate on the check call. Whether the count rides `health.collect_scheduled` is **not read**; if not, one log line a day.
- **P0 stop conditions:** disk under the headroom gate before the pull (lessons 15, 16); a reminder that carries a name, amount or reason; any email from the job.

### Subtract pass

Removed from my own draft: a dry-run flag on the patch; a second patch for the payroll day; a Company switch for Part 0b (offered as Surbhi's choice, not recommended); a recommendation to split Part 1 into its own push (dropped once I found the `?held=me` dependency on the check); a proposal for a backfill job for missed 07:00 ticks. Kept: the notices ceiling gate, the patch-order test, the previous-tag read. Removed from §3 now that the arrear is out: OPS-40 to OPS-46 and OPS-52e. **OPS-8 is parked for the arrear slice, not cancelled.**

### Left behind

Nothing outside this file. I appended this §4 to `07-devops-inputs.md` and rewrote nothing. I ran `git fetch origin dev` (moves only the local `origin/dev` pointer) and read-only `git`, `grep`, `sed` and `docker exec ... grep` commands in the worktree, in `a175-bench`, and in slice 175's worktree. No container started or stopped, no site setting changed, no file written anywhere else.

---

## §5 Release readiness - 12 Dec 2026

I advise. Surbhi decides and runs every command below. **I ran no deploy command, no `bench`, no `docker`, and nothing against `a104t-bench` or `test_site`.** Dev and production were not contacted.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`. `git rev-parse` today: **HEAD `239fea23ed65e32d655f0181c733fc5ac519c74d`**, and **local `origin/dev` = `c7458e3007654f942e9ea401a6f0ec3150dadc29`** (the local pointer; I did not fetch, so it may be older than the real remote). The **merge base is `28ccf62e106be101e0affe621b91528755d4318d`**, so `origin/dev` has moved 12 commits past the base the brief named. Read: `held_reminders.py` (all 429 lines), `patches/v1_0/held_reminders_start_104.py`, `held_day.py` (fields, `after_migrate`), the `hooks.py` and `scripts/run_dom_tests.js` diffs, `03-implementation-notes.md`, my §1 to §4, `.github/workflows/deploy.yml` (backup, disk gate and worker-check steps), `REHEARSAL.md` (first 60 lines). Labels: **Fact** = read or run today and named. **Inference** = drawn from a Fact. **Not checked** = I could not check it. **Estimate** = not measured.

### Bad news first

1. **P1. A rebase onto today's `origin/dev` conflicts in `scripts/run_dom_tests.js`, and the correct number is 58, not 57.** Fact: `git merge-tree --write-tree origin/dev HEAD` (writes loose objects only; no ref, no working tree) reports one conflict, in that file. `origin/dev` already says `EXPECTED_BROWSER_TESTS = 57` (slice 175 added `portal_loan_reminders_175_test.js`), and this branch also says 57 (it added `portal_held_months_104_test.js` to the base's 56). **Both sides moved 56 to 57. The merged file must say 58.** A hand-resolve that keeps either side gives 57, and CI's own gate (a count that fails when a test is missing or extra) will fail. That is the gate doing its job, but it costs a 15-minute CI run and a second push (which cancels the first CI run). Resolve it locally and run the DOM suite once after the rebase. `portal.js` and `test_notices_076.py` merge without a conflict (Fact, same command). **A clean text merge is not a working merge.**
2. **P1. The numbers the notes quote were taken before this rebase.** The notes say `notices_feed` = 12 statements on both refs and `mark_all_seen` = 6. Slice 175 (now on `origin/dev`) changed `inbox_api.py` and put "HR's two loan reminders" on the Home list and the bell number, and it edited `test_notices_076.py` and `test_home_076.py`. **Not checked: whether those counts still hold on the merged tree.** After the rebase, run `test_notices_076`, `test_home_076` and `test_held_statement_ceiling_104`, one at a time, on the engineer's own stack, and quote the counts. A 7th `mark_all_seen` statement is a stop (the notes say so).
3. **P1. The full-app test run on `a104t-bench` has not finished** (about four hours left, per the brief), so **I cannot call the tests green.** Nothing below is "ready" until its result is read and the failures named. The notes already list 13 `test_portal_security_010` errors (goals app missing on the engineer's site) and 6 `test_held_day_085` failures (bench does not mount `scripts/`); both were **not checked against a baseline**. Run them on a baseline site, or accept the risk in writing.
4. **P2. Nobody has timed the job or read its time zone.** The notes say "Not timed" and "I did not read dev's or production's value" for System Settings `time_zone`. If that value is UTC, `0 7 * * *` fires at 12:30 India time, not in the morning. Needs one read on dev (R3 below).
5. **P2. The patch was tested only on a site where the Company fields already existed** (`test_held_qa_104.py:346`, reads fine: sets 1 and `2026-12-01`, leaves a switched-off company alone, survives a second run and `after_migrate`). The case that matters on a real tenant, **fields absent before the first migrate**, is covered only by the patch's own first line (`hd.after_migrate()`), which I read, not ran. The rehearsal below is what proves it.

**No blocker found that I can prove today.** Items 1 to 3 stop me calling it ready.

### 1. Rollout, local, then dev, then main

**Three separate words from Surbhi:** "push to dev", then (after she tests on dev) "push to main". Each is its own approval; "go ahead" about local work is neither. **Every command below needs Surbhi's approval. I have run none of them.** Only one push at a time, then wait for the whole CI, Build Image and Deploy before the next (OPS-59).

**Push list she should see before dev.** The branch carries 15 non-doc files (Fact: `git diff origin/dev...HEAD --name-only`). One is **not the engineer's work**: `.claude/context/ux-learnings.md` (the UX designer's 8 lines, commit `d09fcf841`). It must be named in the push list. `deploy/`, `Dockerfile` and `.github/` are **unchanged** (Fact: `git diff origin/dev...HEAD --stat -- deploy Dockerfile .github` empty), so there is no nginx, Compose, image or workflow change (OPS-58 met for the branch as it stands today; re-run it after the rebase).

**Stage 1 - Local (needs the engineer, not a push; wait until `a104t-bench` has finished):**

| # | Step | Command (text only) | Good answer |
|---|---|---|---|
| L1 | Fetch, read what came in, rebase | `git fetch origin dev` then `git log --oneline HEAD..origin/dev`, `git diff --stat HEAD...origin/dev`, then `git rebase origin/dev` | The 12 slice-175 and ALV-649 commits are named aloud; the one conflict is `run_dom_tests.js` |
| L2 | Fix the count | Set `EXPECTED_BROWSER_TESTS = 58` and keep **both** new test names in the comment and in `RUN` | `git diff` shows 58 and both test files in `RUN` |
| L3 | Re-measure the statement gates | `test_notices_076`, `test_home_076`, `test_held_statement_ceiling_104`, one at a time, own stack | `notices_feed` and `mark_all_seen` printed and within 14 and 6 |
| L4 | Whole DOM suite | `node scripts/run_dom_tests.js` (the invocation is the engineer's; I did not read how CI calls it) | `58 run, 0 not run, 0 failed` |
| L5 | CI's static checks | `python scripts/check_app_integrity.py`, `python scripts/check_nginx_conf.py`, `bash scripts/check_nginx_parses.sh` per its header | Exit 0 **and** a printed pass line each (lesson 19: do not read the exit code alone) |
| L6 | Migration rehearsal | Section 2 | Section 2 |
| L7 | Read the full-app run's result | Whatever the engineer logged | Failures listed by name, each tied to this slice or to a baseline |

**Stage 2 - Dev (needs "push to dev"):**

| # | Step | Command (text only) | Good answer |
|---|---|---|---|
| D1 | Disk headroom before the pull (lessons 15, 16) | `df -h /` and `docker system df` on the server, run by Surbhi over Tailscale `100.127.29.62` | The workflow's own gate wants about 25 GB free (read in `deploy.yml`, lines 272-283) |
| D2 | Previous dev tag exists in the package | Surbhi reads the current pin: `cat deploy/compose/.image.dev.env` on the server, then confirms that tag in the `alvoraa-app` package page | The tag is listed. **Not checked.** (lesson 20) |
| D3 | Push | `git push origin slice/104-held-days-month-end:dev` **after** L1 to L5 | One push; then wait for CI, Build Image and Deploy to finish. No second push |
| D4 | If the automatic deploy misbehaves, run dev's own workflow copy | `gh workflow run Deploy --ref dev` with environment `dev` and `run_migrations` true (lesson 14: the automatic run uses `main`'s copy) | Run starts from `dev` |
| D5 | Landing proof, three ways | Section 4 | Section 4 |

Fact from `deploy.yml`: before the migrate, the workflow takes `bench --site all backup --with-files` for dev as well as production, and runs `scripts/check_workers.sh` at the end. So the workflow already gives a backup and a worker check; **I still want the three-way proof by hand**, because a green run of an old tag looks the same.

**Stage 3 - Main (needs "push to main", after she has tested on dev, in her night window):**

| # | Step | Command (text only) | Good answer |
|---|---|---|---|
| M1 | Read the environment's protection rules | GitHub: Settings, Environments, `production` | Say what is really set. `deploy.yml` line 9 says "Required reviewers", but **lesson 18 says that is a paid feature on a private repository; I did not check**, so assume the only gate is Surbhi starting it |
| M2 | Previous production tag exists in `alvoraa-app` | Same read as D2, for `.image.env` | Listed (**Not checked**) |
| M3 | Disk gate | As D1 | As D1 |
| M4 | Push or merge | `git push origin <the dev-proven SHA>:main` | Only what was proven on dev. Name the SHA |
| M5 | Landing proof on production | Section 4 | Section 4 |
| M6 | Optional one-time first run | Section 3 | Rows appear today, not tomorrow |

**Recommend (Consider):** do not push to `main` the same night as the first dev deploy. The first 07:00 run on dev should be seen with her own eyes before production gets it.

### 2. The migration dry run

**What the patch does (Fact, read in full):** calls `held_day.after_migrate()` (creates the property setter and the four Company fields), then, for each Company where `alvoraa_hold_odd_punch_days` = 1 **and** `alvoraa_reminders_from` is empty, sets `alvoraa_send_held_reminders` = 1 and `alvoraa_reminders_from` = `2026-12-01` with `update_modified=False`. Nothing else. **It writes no money, no person, no Attendance, no Attendance Request, no Salary Slip.** It does not read back; I ask for the read-back below.

**Safe to run twice? Yes (Inference from the code, plus the engineer's test at `test_held_qa_104.py:346`).** On a second run no Company has an empty start date any more, so the loop finds nothing. `after_migrate()` is guarded (the property setter only when `Held` is missing; `create_custom_fields` is idempotent). A company that ticked the reminder off keeps its off and its date (the test shows 0 and `2026-12-03` surviving a second patch run and `after_migrate`). Patch Log also stops Frappe running it again.

**One thing the patch cannot do:** a company that turns held days on **after** this migrate gets no reminder until somebody ticks it (the server then stamps the start date; `held_day.py:231`). The field's help text does **not** say that (I read it). **FYI, P3 (OPS-64).**

**How to rehearse on a copy, never on dev itself.** `REHEARSAL.md` is the repo's written method: a throwaway stack with `COMPOSE_PROJECT_NAME=rehearsal`, site `rehearsal.alvoraa.co`, a spare port, not added to nginx, restored from a recent dump of `dev.alvoraa.co`. It needs the dev image tag, which exists only after a dev push, so it **cannot run before push 1**. Two rungs, cheapest first:

| Rung | Where | Why this one | Needs approval |
|---|---|---|---|
| **R-local (do this before dev)** | The engineer's own local stack, a **new** site built at `origin/dev`'s code (no Company fields), then the branch checked out and `bench --site <new site> migrate` | It is exactly the "fields absent" case. Costs nothing on the server | Engineer only, **after** `a104t-bench` has finished; never on `a104t-bench` or `test_site` |
| **R-copy (do this before main)** | `REHEARSAL.md` method on a restored dev dump, with the dev image tag from push 1 | Real company rows and the real migrate order | Yes, and taking the dump on the server needs her word |

Commands, all text only, for R-local (the site name is a placeholder; I did not read the bench path):

1. `bench new-site rehearse104.localhost --install-app erpnext --install-app hrms --install-app alvoraa_portal` on the pre-slice code **(not checked that this is how the engineer builds a CI-style site; lesson 6 says build it the way CI does)**.
2. Read before: `bench --site rehearse104.localhost execute frappe.db.exists --args '["Custom Field","Company-alvoraa_send_held_reminders"]'` **(the record name is my guess from Frappe's `<doctype>-<fieldname>` pattern; not checked)**. Expect `None`/empty.
3. Check out the branch, then `bench --site rehearse104.localhost migrate 2>&1 | tee <file>` (capture stdout and stderr, lesson 8).
4. Read after, per Company: `bench --site rehearse104.localhost execute frappe.get_all --kwargs '{"doctype":"Company","fields":["name","alvoraa_hold_odd_punch_days","alvoraa_send_held_reminders","alvoraa_reminders_from","alvoraa_bulk_send_max","alvoraa_payroll_day"]}'`.
5. Tick one Company's reminder off, run `migrate` again, read step 4 again: that Company must still read 0 and keep its date.

**A good result:** `migrate` exits 0; the four columns exist; every Company with held days on reads `1` and `2026-12-01`; every Company with held days off reads `0` and empty; `alvoraa_bulk_send_max` is 20 everywhere; `alvoraa_payroll_day` is empty everywhere; second migrate changes nothing; one `Patch Log` row for `alvoraa_portal.patches.v1_0.held_reminders_start_104`.

**A bad result looks like:**
- the migrate stops with an error naming `alvoraa_send_held_reminders` or `alvoraa_reminders_from` as an unknown column (the patch-order trap; **P1**, and on `bench --site all migrate` later sites would be silently left behind);
- a Company without held days reads `1` (the patch is reaching tenants it should not; **P1**);
- the second migrate re-ticks a switched-off company (the 10 Dec lesson: `after_migrate` must never set a switch);
- `alvoraa_payroll_day` is not empty (Part 2 would wake up unasked).

**Production note (Inference):** the patch loop is `bench --site all migrate`, so it reaches **every site on that bench**, not only DTC. I have not read which Companies on which sites have held days on (**Not checked**; OPS-54, read-only count, in section 7). Whatever that read shows is who gets reminder rows at their next 07:00.

### 3. The new daily job

**What it is (Fact, `held_reminders.py` and `hooks.py` read today).** One cron line `0 7 * * *` calls `enqueue_daily`, which loops **every Company on the site** and queues one job per company on the `long` queue: `frappe.enqueue(run_company, queue="long", timeout=900, job_id="held-reminders::<company>", deduplicate=True, company=<name>)`. The argument is the company name only (no date, name or amount, which meets lesson 9 and OPS-30). A company with held days or the reminder switched off costs: one read of its settings, one read of its people, one delete of any leftover reminder rows, one commit, and returns.

**When it fires.** The scheduler ticks about every 4 minutes (memory note, **not re-measured today**), so "07:00" means **07:00 to about 07:04** (Inference). It fires **once a day**. **The zone the cron is read in is Not checked** (OPS-25, still open). If the scheduler was down at 07:00, Frappe should run it at the next tick after the cron time (Inference, **not checked in source**), and the job takes "today" from the clock when it starts, so a late run is still correct for that day. A missed day is not made up.

**Cost per run at DTC (all Estimates, nothing timed, nothing measured today).** Facts for the sizing: 496 staff, 6 branches, about 272 held days across 154 people, growing by roughly 25 days a day (Surbhi's figures from 11-12 Dec; I did not re-read them). Employees with a login are read in chunks of 200, so **3 chunks** for 496 people. Per chunk: about 8 batched reads, plus one holiday-list read per distinct list (at most about 6 if each branch has its own; **not counted**, M2 in §3), plus **one write per person whose row changes** (Fact: the code's own comment and the notes). The scans read (`Employee Checkin`) is the largest: it covers only people who hold a day, from the oldest to the newest held day, so today it is about 154 people over about 12 days, a few thousand rows, and it grows toward the 92-day look-back cap (`WINDOW_DAYS`) as days pile up. **Estimate: 5 to 30 seconds on a normal day, a little more on the first run, which inserts up to 154 rows** (one per person who has a fixable day; the engineer's notes say about 90 on day one, **not verified**). **The bar is under 60 seconds** (my §3 number, not a measurement); the hard stop is the 900-second timeout. **Measure it on dev, section 7 R5, before main.**

**Growth.** Days are never dropped from the reminder until they are fixed or pass the 92-day window, because the start date never moves (Fact in the notes: "intentional trade-off"). So the work rises with the held pile for about three months, then levels. It is rows-per-person, not rows-per-day: one row per person, renewed in place.

**Overlap.** Four cases, each read in the code:
- **Next tick the same day:** the scheduler records `last_execution`, so the cron does not fire again until 07:00 tomorrow (Inference; Frappe's design, not checked in source). The next tick is 24 hours away, so a run cannot overlap "the next tick".
- **Two copies queued for one company** (a scheduler restart, a hand-run on top): `deduplicate=True` with a fixed `job_id` means Frappe will not queue a second while one is queued or running (Inference from Frappe's enqueue; **not checked**; section 7 R4 proves it on dev).
- **Two copies really running at once** (hand-run during the 07:00 job): the end state is the same. The notes record that the second run writes zero. The one thing that could go wrong is two inserts for a person with no row, giving a duplicate; `_put` deletes duplicates and keeps the newest on the next run (Fact, `held_reminders.py`, `_put`), and the check in section 7 R6 counts them.
- **Killed at the 900-second timeout:** each chunk of 200 commits as it finishes and each person has a savepoint, so completed chunks stay and the chunk in flight rolls back. The **supervisor rows and the repair pass run only after all chunks finish** (`if complete:`), and **the log line is not written**. So the symptom of a timeout is **no log line for that company that day**, and the fix is that tomorrow's run completes it. Nothing is lost; nothing is corrupted.

**The switch is re-read before every chunk** (Fact), so unticking the company box stops a running job within one chunk of 200.

**Queue.** The job is on `long`, which the production workers already serve (Fact in my §4, lesson 1: the bare `up -d`). **Not checked:** what else runs on `long` at 07:00. The 06:30 `data_review.enqueue_morning_checks` is 30 minutes earlier, which is why I recommended 07:00.

**First run after deploy.** A deploy on the evening of day N: the first rows appear on the morning of day N+1. **Consider (OPS-66):** one approved manual run so day one does not wait. Command, for Surbhi to approve, **on dev first, production only on her separate word:** `bench --site <site> execute alvoraa_portal.held_reminders.run_company --kwargs '{"company":"<company name>"}' 2>&1 | tee <file>` (lesson 8). It writes notification rows only, **no money, no email** (type Alert; the notes say no `sendmail` in the module, tested). Run it twice; the second must say `written 0`. **A manual run does not change any schedule.**

### 4. Checks to run after deploying

**Landing proof first (lessons 2, 3, 14, 15, 20; none run):**

| # | Check | Command (text only) | A good answer |
|---|---|---|---|
| P1 | The pin file names the new tag | `cat deploy/compose/.image.dev.env` (dev) or `.image.env` (production) on the server | Same tag as the Build Image run for the pushed SHA. Dev uses its own file; production reads its own when nginx is recreated |
| P2 | Every app container reports that tag | `docker ps --format '{{.Names}} {{.Image}}'` filtered to the stack | **Every** backend, worker, scheduler and socketio line shows the same tag. One old one is the lesson-2 crash |
| P3 | The file is in the container | `docker exec <backend> grep -c "def run_company" /home/frappe/frappe-bench/apps/alvoraa_portal/alvoraa_portal/held_reminders.py` | `1` (the bench path is the image's; **not read by me**). Also grep `patches.txt` for `held_reminders_start_104` |
| P4 | Assets landed (the portal is JavaScript and CSS) | Compare `assets.json` in the sites volume with the image's copy; then `grep -c "held=me" ` in the built `portal.js` the volume serves | Same hashes; the new string is present. Lesson: the volume hides the image's assets |
| P5 | The long worker is alive, not just "Up" (lesson 15) | `bash scripts/check_workers.sh <project>`; or `docker top <worker-long>` and `redis-cli smembers rq:workers` | A live process and a registration with a fresh heartbeat for `long` |
| P6 | nginx restarted and answering | Restart nginx after the backend swap (lesson 4); open the portal | A 200, not a 502 |

**Feature checks (dev first):**

| # | Check | Command or screen | A good answer |
|---|---|---|---|
| F1 | The scheduler row exists. **A deploy with migrations off ships the code and no job** (OPS-60) | Desk, Scheduled Job Type list filtered to method containing `held_reminders`; or `bench --site <site> execute frappe.get_all --kwargs '{"doctype":"Scheduled Job Type","filters":{"method":["like","%held_reminders%"]},"fields":["method","cron_format","stopped","last_execution"]}'` | One row: method `alvoraa_portal.held_reminders.enqueue_daily`, cron `0 7 * * *`, `stopped` 0 |
| F2 | The patch landed on this site. Run the read-back of §2 step 4 on **each** site | As §2 | Held-days companies read `1` and `2026-12-01`; the others `0` and empty; payroll day empty |
| F3 | The Patch Log row | Desk, Patch Log, search `held_reminders_start_104` | One row |
| F4 | The time zone | Desk, System Settings, Time Zone; and the real `last_execution` of F1 after the first scheduled run, converted to India time | The zone is India time **or** Surbhi has chosen a different hour on purpose |
| F5 | First run is clean and repeat-safe | The one-time run in §3 twice, or the first 07:00 run | First run `failed 0`; second run `written 0, renewed 0`, `kept` = the first run's total |
| F6 | No email left the building | `Email Queue` count before and after the first run (**read the count before the deploy**; 13,818 on production on 11 Dec, to be re-read) | **Identical.** Any change is stop and find out (P0). A positive control for this check is still missing (OPS-37 in the notes' gaps), so also confirm the counter works by reading a number that is known to move on that site |
| F7 | One person's real screen | Sign in as a made-up person with a held day: bell, Home, Attendance banner, `?held=me` | A reminder with dates only, no name, amount or reason; **Open it** lands on the oldest earlier month; the banner is never green when the check fails |
| F8 | Part 2 is dormant | A supervisor of a person with a held day | **No** supervisor row and **no** strip while `Payroll Runs On Day` is empty |
| F9 | Duplicates | Desk or SQL: `select for_user, count(*) from \`tabNotification Log\` where document_type='Attendance' and document_name='held-days-employee' group by for_user having count(*)>1` | Zero rows. The column and marker names are read from `held_reminders.py`; the SQL is mine, **not run** |

### 5. Rollback

**Money and people are never touched** (no payroll at DTC from Alvora; zero salary slips ever, per Surbhi's note), so every rollback below is about notices and a banner, not wages. Order the steps from cheapest:

| # | What to stop | How | Time | What it leaves behind |
|---|---|---|---|---|
| RB1 | **The reminder, per company, no deploy** | Untick **Send Daily Held-Day Reminders** on the Company form; read the value back | A minute | The existing rows stay until the job next runs (the job deletes that company's rows when the switch is off, per notes AC-26). To clean at once, run §3's command for that company once; it deletes the rows and stops. The start date is kept |
| RB2 | **Part 2** | It is dormant while `Payroll Runs On Day` is empty; never type it until she decides. If typed: empty it again | A minute | Supervisor rows, deleted the same way as RB1 |
| RB3 | **The cron line, no deploy** | Desk, Scheduled Job Type, the held row, tick **Stopped** (I believe `sync_jobs` keeps that flag on a later migrate; **Inference, not checked**: read it back after the next migrate on dev) | A minute | Nothing; rows already written stay |
| RB4 | **The whole slice, by redeploy** | `gh workflow run Deploy` with the **previous tag**, `image_package` = `alvoraa-app`, `run_migrations` **false** (lesson 20). About 7 minutes of deploy plus the pull (6 min 54 s dev, 7 min 09 s production, from the 22 Sep run logs; **not re-measured**) | 7 to 10 minutes | See below |
| RB5 | **The Part 0b banner** | Only RB4. **It has no switch** (OPS-52a) | As RB4 | A wrong banner in the meantime; no data |

**Do RB3 before RB4. This matters.** Inference, not checked: the old image has no `held_reminders` module, but the `Scheduled Job Type` row stays in the database after a redeploy with migrations off. At 07:00 the scheduler would try to run a method that no longer exists and write an error every day. Either stop the row first (RB3), or redeploy with migrations on so Frappe's job sync removes it. **Rehearse this on dev once** (the §3 drill in my earlier section) and write what happened.

**Does the patch need undoing? No.** It writes only Company values and Custom Field rows (Fact: read). The previous image ignores columns it does not know. A redeploy of 104 later does **not** re-run the patch (Patch Log), so a company switched off during the pause stays off. Deleting the Custom Fields and the Patch Log row is a hand step on a live tenant: **I do not recommend it; it needs Surbhi's word.**

**Do the notices already written need cleaning up? Not for safety; yes for tidiness.**
- Reminder rows (`document_name` = `held-days-employee`) and supervisor rows (`held-days-supervisor`) stay in `Notification Log`. Inference: with the previous image's `notices.py`, which does not know the held kind, they do not show on the portal bell or Home. **Not checked on the old image.** A Desk user would see them in Frappe's own bell. They are type Alert, so no email was or will be sent.
- Cheapest clean-up: RB1's one-time run per company **before** RB4 (the job removes its own rows). After RB4 the code that removes them is gone; then it is one delete by the two marker names, **a data deletion, needs Surbhi's word** and a count before and after.
- The employee's "Your supervisor added ..." rows (D3) record a real event. Leave them. Frappe clears Notification Logs after 180 days by `creation` (Fact in notes), and a stopped job's rows stop being renewed, so they age out.

### 6. Monitoring

**Where the numbers come from.** `held_reminders.py` lines 335-336 write, once per company per run: `held_reminders company=<name> written N, renewed N, kept N, deleted N, failed N, told N`. **Company name and counts only, no person** (Fact). It goes to a Frappe logger named `held_reminders`. **Not checked:** the log file's path and that it actually receives lines on this deployment. Frappe's file loggers have already turned out empty on this project once (the security log, 0 bytes, ALV-391), so **prove on dev that a real line appears in the file before relying on it** (R3). Errors go to Error Log under three titles (Fact): `Held reminder failed`, `Held notice repair failed`, `Held reminder refresh failed`. Each carries an employee or request id, which is acceptable inside the Error Log but must never be copied into a ticket or a chat.

| Watch | Where | Good | **Trouble** |
|---|---|---|---|
| The line exists for each company with reminders on | the `held_reminders` log, daily by 07:30 (07:15 is enough to look) | One line per company, every day | **No line by 07:30**: job not run, killed at 900 s, or the cron missing (F1) |
| `failed` | The line, and Error Log titles above | 0 | **Anything above 0**: look the same day. More than a handful out of 154: stop and find the cause |
| Rows written or renewed | The line | At most the number of people with a fixable held day (DTC: no more than 154 today; about 90 on day one per the engineer, unverified) | **More than the number of people with a held day**: duplicates or a scope leak |
| Duplicates | F9 | 0 rows | Any row |
| Job time | `last_execution` and the job's end in the RQ log; or time one run by hand | Under 60 s at DTC | Over 60 s: P2. Near 900 s: timed out, P1 |
| `Email Queue` count | Desk list count | Unchanged from before the deploy | **Any change: P0**, switch the reminder off first (RB1), then find the cause |
| `worker-long` | `scripts/check_workers.sh` (also runs inside the deploy and on `worker-health.yml`) | Live process, fresh heartbeat | A dead worker or a deep `long` queue |
| Disk | `df -h /` | The deploy gate's 25 GB free before a pull | Below it, or any "MISCONF" in redis (lessons 15, 16) |
| A wrong reminder | A person tells HR | None | **One** report of a reminder about a day the person could not fix stops Part 1 (the brief's kill criterion 5): switch it off first |
| Held pile, for context | Count of held days, as Surbhi already reads it | Falling after the first week of reminders | Rising faster than about 25 a day, or no fix requests after reminders: the reminders may not be reaching people (OPS-4: do frontline staff have a login? still open) |

**Seven-day watch** (OPS-48): owner Surbhi or a person she names; the five checks in my §3 stand.

### 7. Measure before main (dev or a copy; each needs Surbhi's approval; none run)

| # | What | How | Why |
|---|---|---|---|
| R1 | Rehearsal of the patch on a pre-slice site | §2, R-local, then R-copy | The only proof of the first-migrate order |
| R2 | Count the Companies with held days on, every site, dev and production | `frappe.get_all("Company", fields=["name","alvoraa_hold_odd_punch_days"])` per site, captured with stderr (lesson 8). **Read-only; production read is hers to run** | Who gets reminders (OPS-54) |
| R3 | The time zone, and one real log line | Dev: System Settings value; then the log file after the first run | Is 07:00 India time; does the log work |
| R4 | Overlap and dedupe | On dev: queue the job twice quickly; read RQ for how many ran | Proves `deduplicate=True` |
| R5 | Time a run on a DTC-sized copy | One run of `run_company` with a stopwatch, 3 times | Replaces my estimate with a number |
| R6 | Duplicate check | F9 after R4 | Zero |

### 8. OPS items from earlier stages still waiting on Surbhi

Decision column is blank for her. Recommend / Consider labels are mine.

| ID | Item | Level | Decision |
|---|---|---|---|
| OPS-52a / OPS-63 | Part 0b has no switch; rollback is a redeploy (7+ min). The only stated NFR this slice misses. She names the exception in writing with a date, or asks for a Company tickbox. I recommend accepting the exception | P2 | |
| OPS-54 | Read which Companies on which sites have held days on (R2) before dev. She decides whether each gets reminders | P2 | |
| OPS-25 | The 07:00 hour and its time zone. I recommend 07:00 India time, once R3 shows the zone | P2 | |
| OPS-62 | Read that the previous production tag exists in `alvoraa-app` before push to main | P1 | |
| OPS-66 / S6 | One-time first run on DTC so day one does not wait a day | Consider | |
| OPS-48 | Name the owner of the seven-day watch | P2 | |
| OPS-64 | One sentence in the reminder switch's help text: a company that turns held days on later must also tick this. **Not in the code today (read)** | P3 | |
| OPS-37 | Positive control that the Email Queue test can fail. **Not built** (the notes list it as a gap). I recommend building it before dev: it is a test that could pass for the wrong reason | P2 | |
| OPS-59 | One push to dev, then wait for the whole pipeline | P2 | |
| OPS-4 | Do DTC's frontline staff have a login? Not checked; if not, the reminder reaches nobody | P2 | |
| OPS-8 | The arrear: parked for its own slice, not cancelled | FYI | |

**Open question for Surbhi (must know, not a guess): when does DTC's December payroll run?** DTC runs **no payroll from Alvora at all** (zero salary slips ever), so this slice withholds no wages there and is **preparation, not rescue**. Part 1 (the daily reminder) does not need the date. **Part 2 (supervisors asked five days before payroll) goes live only when someone types `Payroll Runs On Day` on the Company form**, and the right day depends on when the December run really is. I do not know the date and will not guess it. *My reading:* Part 2 stays dormant until she tells us. *Why it matters:* typing a day in the wrong month would send supervisors a notice about pay that does not run from here, which is noise for 154 people's managers. *Default to keep moving:* ship Part 1 and the dormant Part 2 now; type nothing.

### 9. Verdict

**Not ready for dev yet. One blocker: the full-app test run has not finished.** Three items must be done first (the rebase and DOM count of 58, the statement counts re-measured on the merged tree, and the test run read). I found no blocker that is a defect in the design; the release path is short (one patch, one cron line, no image, Compose, nginx or workflow change). **Dev only after those, with a patch rehearsal on a pre-slice site. Main only after she has watched one real 07:00 run on dev.**

### Subtract pass

Removed from this draft: a staged rollout flag for Part 1 (the company switch already is one); a recommendation for a new alert or dashboard (the one log line and the Error Log are enough); a separate backfill for a missed 07:00 (the job reads "today" itself); a plan to time with a profiler (a stopwatch on three runs is enough); an offer to delete the Custom Fields on rollback (they cost nothing to keep). **Kept:** the rebase count, the post-rebase statement counts, the rehearsal on a pre-slice site, RB3 before RB4, and the "previous tag exists" read, because each prevents a failure I can point to in this repo's history.

### Left behind

Only this appended §5 in `07-devops-inputs.md`. §1 to §4 are unchanged. I ran read-only `git rev-parse`, `git log`, `git diff --stat`, `git merge-tree --write-tree` (which wrote a few loose objects into the git store and nothing else; no ref, index or working-tree change), `grep`, `sed`. **No `bench`, `docker`, `gh`, network call or deploy command. Nothing was run against `a104t-bench` or `test_site`.** Not touched: dev, production, `/var/www/html/hr-app`, `deploy/server.env`.
