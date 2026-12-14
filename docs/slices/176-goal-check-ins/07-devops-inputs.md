# 176 Goal check-ins — DevOps inputs

Author: `hrms-devops-engineer`. Advice only. Every Decision cell is blank for the user.

## §1 Brief — 13 Dec 2026

**What I read:** the shared checkout `/Users/mac/hr-app`, branch `dev`, SHA `d009a17a6` (Fact: `git rev-parse`). I did not run anything on any bench, dev or production. Nothing was changed except this file. Files read: `alvoraa_goals/alvoraa_goals/alvoraa_goals/doctype/goal_check_in/goal_check_in.json` and `.py`, `alvoraa_goals/alvoraa_goals/hooks.py`, `alvoraa_goals/alvoraa_goals/scheduled_jobs.py`, `alvoraa_portal/alvoraa_portal/goals_api.py` (lines 1097-1170), and the memory notes `email-sending-brevo`, `production-no-live-customers`, `scheduler-tick-four-minutes`, `demo-scheduler-off`, `dtc-demo-email-domain-ok`.

### Bad news first

**P1 — Goal Check-In has no row-level permission rule today.** (Fact: `hooks.py` lists `permission_query_conditions` and `has_permission` for Individual Goal, KPI, Appraisal and others, and not for Goal Check-In. The doctype JSON gives the Employee role `read` with no condition.) Inference, not run: any employee who calls `/api/resource/Goal Check-In` could read everyone's check-ins. Today that is only a progress note. After this slice it becomes a private employee and manager conversation that feeds appraisals. It must be fixed in the same slice, before manager replies exist. Owner: `hrms-security-privacy-engineer`.

**P1 — The doctype is missing the columns the code writes (ALV-662).** (Fact: the JSON has no `completion_pct` or `trajectory`; `create_checkin` sets both; `get_checkins` selects both.) Inference, not run: `create_checkin` drops the two values without an error, and `get_checkins` asks the database for columns that do not exist. I could not check which on a live site. Fix the schema first. Adding columns to a small table is a cheap migrate, but `bench migrate` needs the user's approval and a dry run per `REHEARSAL.md`.

**P2 — The reminder job that exists today would be copied badly.** (Fact: `send_progress_reminders` in `scheduled_jobs.py` runs daily. It emails the employee of every Active at-risk goal, and keeps no record of who was reminded.) Run daily, it repeats the same email every day until the goal changes. A new check-in reminder must remember when it last reminded each person, and send once per due date. (Whether the existing job should change is not for this slice. I flag it. Not checked: which tenants have this running today.)

**P2 — Email cannot be the reminder channel.** (Fact, from memory, last confirmed 19 Sep 2026: production mutes outgoing email bench-wide; only `aahr.alvoraa.co` was unmuted per site. DTC logins use a stand-in email domain on purpose.) Unknown: today's mute state on `dtc.alvoraa.co`. I could not check that and will not probe production. Inference: the bell (Frappe's in-app notification) is the only channel that reaches DTC for sure. Email is a bonus where a tenant has it on. Do not make email the thing a requirement depends on.

### What this adds to run

| Piece | What it is | Runtime cost |
|---|---|---|
| Reminder job | One daily job added to `scheduler_events["daily"]` in `alvoraa_goals/hooks.py`. It finds who is due, per company rhythm. | **None new to run.** The daily scheduler already exists. No new container, queue or worker. |
| Rhythm setting | A company setting (weekly, monthly or quarterly). | A field on an existing settings doctype, not a new doctype. `HR Settings` already holds the review settings (Fact: `after_migrate` in `hooks.py` writes them). |
| Check-in fields | Fix ALV-662 columns. Add a manager reply as a second text field, or a small child table. | Estimate: a few KB per row. See volume below. |
| History read | One call for a manager's reports, one for HR. | The only real load risk. See below. |

**Rung on the cost ladder (`no-over-engineering.md`): configuration plus a small customisation.** No new app, queue, broker or container. A new DocType is not needed. Whether the reply is a field or a child table is the engineer's call; the cheaper rung is one reply field on the existing Goal Check-In, unless the spec needs several replies per check-in. That is an open question for the PM, not a decision for me.

### Rough run cost

All figures are **estimates**, not measurements. Basis: 500 employees (DTC), 8 goals each (`nfr-budget.md` §1 median), and the check-in written per goal. I measured nothing.

- **Rows:** if a check-in is per goal, weekly: 500 × 8 = 4,000 rows a week, about 208,000 a year. Monthly is about 48,000 a year. If it is one conversation per employee, divide by 8. **Question for the PM: per goal or per employee?** It changes volume 8 times and changes the manager's workload.
- **Disk:** at roughly 1-2 KB a row, weekly per-goal comes to a few hundred MB a year at most. Small next to the disk-full incidents already paid for (lessons 15 and 16). Not a reason to design anything.
- **Reminder job:** one query for the due list, per company, then one bell row per person due. 500 rows at most per run. Well inside a daily slot. The 4-minute scheduler tick (Fact, memory `scheduler-tick-four-minutes`) does not matter for a daily job.
- **Money:** none new. No new service. Email through the existing Brevo relay costs nothing extra to run; I did not check the Brevo plan's daily send limit, and weekly mail to 500 people is a small volume against it.
- **Noise cost, not machine cost:** weekly means 500 bell items a week for the manager's team. This is a product question. Recommend the PM sets a default of monthly.

### The history read — the one place to watch

NFR budget (Fact, `nfr-budget.md` §2): whitelisted call p95 ≤ 500 ms; core manager view ≤ 1.5 s; the query count must be the same for 20 people as for 1,000; scope stays in the database, never a list of ids shipped back as `IN (...)`.

`get_checkins` today takes one goal. A manager or HR view across many people, built by looping that call, would be the N+1 trap the budget names. Recommend:

- one query per screen, joined to Employee through `reports_to` (manager) or company (HR), with a page limit;
- an index on `goal` and `employee` plus `checkin_date`. **Only after** a measured timing at 500 employees misses the budget. No index on suspicion. (Unknown: whether Frappe already indexes the `goal` Link field. I did not check. Frappe does not index Link fields by default.)
- measure with seeded data at the Typical column (250) and the Design-for column (1,000), not three rows.

### Other red flags

- **P2 — Manager reply authorship.** `create_checkin` uses `ignore_permissions=True` and ties the check-in to the caller's own employee. The reply is a second write path. It must be refused to anyone but the goal owner's `reports_to`. (`get_checkins` already limits managers to direct reports. Skip-level managers get nothing today. Decide if that is intended.)
- **P2 — Retention.** The history is personal performance data, visible to HR. Memory `legal-retention-rules-2026-09` says performance data is kept for employment plus 6 months. Tell the BA so retention is traced into a story. I have not re-read that note in full this session; check it before writing the requirement.
- **P3 — Tests.** Per lessons 6 and 7, the build must be tested on a fresh site built the way CI builds one, and `scripts/check_app_integrity.py` must pass. New fields go on our own doctype only, never a redefined Frappe doctype.
- **FYI — `demo.alvoraa.co` has its scheduler off by the user's decision (6 Dec 2026).** The reminder job will not run there. That is expected. Do not report it as a fault and do not propose switching it on.
- **FYI — Release path.** Local, then dev, then main, each on the user's word. A migrate runs on every tenant when it ships; this slice adds columns only, so I rate it low risk, but the dry run on a copy is still required in §5.

### Rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Add a row-level read rule for Goal Check-In (owner, direct manager, HR) in the same slice, before manager replies ship. | Today the Employee role reads the whole table. The slice makes it private conversation. | One employee reads another's private check-ins. | Recommend (P1) | |
| OPS-2 | Fix ALV-662 first: add `completion_pct` and `trajectory` to the doctype JSON. Dry-run the migrate on a copy of dev data. | The code writes and reads columns that are not in the JSON. | Check-ins fail or lose values; history shows blanks. | Recommend (P1) | |
| OPS-3 | New reminder: one daily job in the existing scheduler. It records the last reminder per person and sends once per due date. Bell first, email only where the tenant has it on. | No new container needed. Copying the daily at-risk email repeats mail every day. Email is muted on some tenants. | Spam where mail works; silence where it does not. | Recommend (P2) | |
| OPS-4 | Put the rhythm on an existing settings doctype (HR Settings), not a new DocType. Default monthly. | Cheapest rung. Weekly for 500 people is 500 bell items a week. | A new doctype to migrate and maintain for one field. | Consider | |
| OPS-5 | History read for managers and HR: one joined query per screen, paged, same query count for 20 or 1,000 people. Add an index only if a timing at 500-1,000 employees misses the budget. | `nfr-budget.md` §2. | N+1 at DTC size; slow manager page. | Recommend (P2) | |
| OPS-6 | PM to answer: one check-in per goal, or one conversation per employee? | Changes row volume 8 times (about 208,000 against 26,000 a year at 500 people, weekly; estimate). | Wrong sizing, wrong workload for managers. | Recommend | |
| OPS-7 | BA to trace the performance-data retention rule into a story. | Personal data seen by HR. | A retention gap found at audit. | Consider (P3) | |

### Subtract pass

I removed a proposed index list, a queue/worker discussion and a Brevo plan comparison. None is justified without a measurement or a new moving part. I kept the run cost as one table with the basis stated. Nothing left behind: no container, file or setting was changed outside this document.

### Not checked

Today's mute state per tenant; whether `goal` is indexed; whether any live tenant already has Goal Check-In rows; what the portal front end sends to `create_checkin`; the Brevo send limit. Each is cheap to check later; none changes the P1 findings above.

## §2 Design — 13 Dec 2026

**What I read:** shared checkout `/Users/mac/hr-app`, branch `dev`, SHA `d009a17a6` (Fact: `git branch`, `git rev-parse`). Read: `01b-ux-design.md`, the prototype's draft code (`prototype-v1/index.html` lines 164, 352, 429), `deploy/nginx.conf` (gzip, `/assets/`, `/api/`), `alvoraa_portal/public/js/ess/portal.js` (size only), `www/hrms-employee.html` and `field_app_pwa.py` (service worker), `goals_api.get_checkins`. I ran nothing on any bench, dev or production, and changed nothing but this file. I did not open the prototype in a browser.

### Bad news first

**P2 — The "saved on this phone" draft is readable by the next person on a shared phone, and the design never clears it on sign-out.** (Fact: the prototype writes the whole form, every note typed, to `localStorage` under one fixed key, `ci176-draft`, with no user in the key. Fact: the real portal has no sign-out code that clears `localStorage`; `grep` found none in `portal.js`. Inference: if Asha closes the form unsent and Imran signs in on the same phone and browser, the form restores Asha's words. Not tested.) The notes may hold a health reason (design §7). See OPS-12.

### Page weight and load time (3G budget: employee surface p95 ≤ 2.5 s, skeleton ≤ 300 ms)

- **Fact (measured today, this checkout):** `portal.js` is 1,480,878 bytes raw and 397,863 bytes gzipped (`ls -l`, `gzip -c | wc -c`; file dated 8 Dec). nginx compresses `text/javascript` and `application/javascript` (Fact: `gzip_types` in `deploy/nginx.conf`), and serves `/assets/` with `Cache-Control: public, immutable` for 30 days.
- **Inference:** the 398 KB is paid once per phone per release, then comes from the phone's cache. A cold first visit on 3G is already heavy and this slice does not cause that. I did not time it on a throttled link.
- **Estimate (not measured):** the four pieces (form, history section, manager list, company card) add about 15-25 KB raw, 4-7 KB gzipped, so about 1.5% of today's download. The prototype is 45 KB, but that includes the demo bar, sample data and its own CSS. **No new page, no new file, no new request on load. Recommend no change to the bundle.**
- **What the phone fetches when it opens a form:** one call returning open goals, KRA names and last percent (design §9). Estimate 2-4 KB for 8-20 goals. Nothing is fetched per goal. A skeleton within 300 ms is feasible because the saved draft is local.
- **Release trap:** a rebuilt `portal.js` reaches phones only if `assets.json` in the sites volume points at the new file. Compare `assets.json` in the volume with the image before saying it landed (lesson in the role file). `bench build` is a deploy-approval command.
- **Not checked:** the real time to interactive on a throttled phone, and whether `portal.js` carries a hashed URL. Both are cheap to check on the local bench; ask me.

### Media

None. No image, file or video in the design (Fact: the design names none). No volume, upload or nginx size-limit change. Notes and replies are text, 500 characters each (D7).

### Caching

- **Fact:** `/api/` in nginx adds no cache header (lines 310-320). The service worker does no caching: its `fetch` handler returns at once (Fact: `field_app_pwa.py` lines 180 and 408). So nothing in our stack stores check-in answers. **Not checked:** what header Frappe puts on a whitelisted read. I have not run one.
- **Recommend:** the new reads (open goals, history, waiting list, count) are personal, so each answer must carry `Cache-Control: no-store`. The test engineer asserts the header on a real response from the local bench; only if it is missing does the engineer set it, in the endpoint, in one line. No cache layer, no Redis cache for these.
- Counts in the bell and Needs-you card must come from the same query as the list, so they cannot disagree (design §15 item 8 says the same for "Next due").

### Never public, never guest

- Every new endpoint is signed-in only. No `allow_guest`, no public page, no route added to the exact-match HTML list in nginx. (Recommend a test: each new endpoint called without a session returns 403.)
- Nothing new goes in `/files/`, a link, a search index or a notification body. The bell says "Imran Khan sent a check-in", never the words (design §7).
- Notes and replies never enter a log line, error message, job argument or Redis payload. The reminder job passes ids, never text (lesson 9).
- Nothing about the notes goes to email. Email is muted on some tenants, and a note in a mail leaves our control.
- The row-level rule for Goal Check-In (§1 OPS-1) is the real wall. Until it exists, a Desk or REST read bypasses everything in this design.

### Waiting list: query count at 18 and 400 reports

**Estimate, not measured. I wrote no query and ran none.** This is what the design allows, and what the build must assert.

| | 18 reports | 400 reports |
|---|---|---|
| Notes that can be waiting (monthly, 8 goals, ceiling) | up to 144 | up to 3,200 |
| Realistic (1-2 notes per person) | 18-36 | 400-800 |
| Queries to draw the list page | **3** | **3** |
| Rows sent to the phone | up to 20 people, up to 160 notes | up to 20 people, up to 160 notes |

The 3 queries: (1) one count for the Needs-you card and the bell: notes waiting, people, oldest date; (2) the 20 oldest people; (3) their notes joined to Goal and KRA names. The manager's team is a join on `Employee.reports_to` inside the query, so the scope stays in the database (`nfr-budget.md` §2). Nothing runs per person or per note.

- **The gate is that the count is the same at 18 and 400.** Recommend the test seeds both sizes and asserts equal counts, as slice 044 did. The number 3 is a note, not the test.
- **Not allowed:** looping `get_checkins` per report (it does 2-3 queries per call: one for the goal, one for the manager check, one for the rows). That would be about 54 queries at 18 and 1,200 at 400.
- **Budget:** whitelisted call p95 ≤ 500 ms; manager view ≤ 1.5 s. No index until a timing at 400 reports misses it. Goal Check-In at this size is small (§1 estimate: tens of thousands of rows a year), so I expect none is needed, but that is a guess, not a result.
- **Open for the BA:** the count must follow "notes waiting", D5. It must not count a person's notes as one, or the bell and list will differ.

### Rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-8 | Add nothing to the page-load path: no new page, file, request or image. The four pieces ride in `portal.js` (about 4-7 KB gzipped, estimate). Check `assets.json` after any deploy. | The bundle is already 398 KB gzipped (Fact). This slice adds about 1.5%. | A new request on a 3G phone for no gain. | Recommend (P3) | |
| OPS-9 | The new reads carry `Cache-Control: no-store`; the test asserts the header on a real response. Set it in the endpoint only if it is missing. | Personal data. We store nothing, but a shared phone's browser might. | A private note kept in a browser cache. | Recommend (P2) | |
| OPS-10 | Every new endpoint: signed-in only, no guest access, no note text in logs, bells, errors or job arguments. One test per endpoint without a session. | HR data, free text that may hold a health reason. | A leak that CERT-In and DPDP clocks then apply to. | Recommend (P1) | |
| OPS-11 | Waiting list = 3 queries at any size, scope by join, paged at 20 people. The test asserts the count is equal at 18 and 400 and records the number. Never loop `get_checkins`. | `nfr-budget.md` §2. | About 1,200 queries at 400 reports. | Recommend (P2) | |
| OPS-12 | Draft on a shared phone: (a) put the signed-in user's id in the `localStorage` key, (b) delete the draft on send and on Cancel-and-discard, (c) expire a draft after 7 days, (d) tell the person on the form. A sign-out sweep of the key is optional. Alternative if the security engineer disagrees: no saved draft at all. | The key has no user, so the next person on the phone can see it. Notes are private and may be sensitive. | Asha's note shown to Imran, a privacy breach found by a user. | Recommend (P2). Owner for the call: `hrms-security-privacy-engineer` | |
| OPS-13 | Do not add a service worker cache, a CDN or a Redis cache for check-in data. | Nothing measured misses a budget. | A second copy of private data to protect. | FYI | |

### Who could read the draft (the shared store phone)

- **Can read it:** whoever uses the same browser profile on that phone afterwards, by reopening the form; anyone who opens the browser's developer tools; a phone backup that includes browser storage `[ASSUMPTION — varies by phone]`.
- **Cannot read it:** another website (browsers keep `localStorage` per site address); anyone over the network; us. It never reaches the server until Send.
- **Not covered by any of the above:** a phone that is locked and has only one user. The risk is the shared phone the design is built for, so the fix is needed, not optional. The cost of the fix is a few lines in one function (key name, expiry, delete on send).
- **Decision for the user and security:** keep the draft with the four guards (OPS-12), or drop it. Dropping it costs the "words are never lost" promise in S10, so I recommend the guards.

### Subtract pass

Removed from my draft: a CDN and image-resizing section (no media), an index proposal for the list (no measurement), a request for a service worker cache, and a per-endpoint rate-limit rule (the existing `/api/` zone covers it, Fact: `limit_req zone=kinexus_api`; I did not check it fits a note-typing burst). Kept: the draft guard, because it is a real exposure, not a guess.

### Not checked

Real time on a throttled phone; the header Frappe sends on a whitelisted read; whether `portal.js` has a hashed URL; how the bell and Inbox count today (D4); browser backup behaviour; any query timing. Nothing left behind: no container, branch, setting or file was changed outside this document.

## §3 Requirements — 13 Dec 2026

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, SHA `669ec2296`; `origin/dev` was also `669ec2296` after `git fetch` (Fact: `git rev-parse`; §1 and §2 read an older `dev`, `d009a17a6`). The slice documents live in the shared checkout `/Users/mac/hr-app/docs/slices/176-goal-check-ins/`, and this section is written there. Files read: `01-product-brief.md` and `01b-ux-design.md` (including her design-gate decisions), `alvoraa_goals/hooks.py` (scheduler block), `scheduled_jobs.py`, `goal_check_in.json`, `goals_api.py` `create_checkin`, `review_items.py` `remind_hr_of_held_items`, `leave_rules.py` `told_for`, `joiner_housekeeping.py` (bell helper), `held_day.py` (Company field pattern), `deploy/nginx.conf` (rate limits), `deploy/compose/docker-compose.app.yml` (scheduler, workers), `REHEARSAL.md` (top), `scripts/check_workers.sh` (header), `nfr-budget.md` §1-§3. **I ran nothing on any bench, dev or production, and changed nothing but this file.** Every number below is an **estimate** unless marked Fact.

### Bad news first

**P1 — On release day every old check-in would become "waiting for your reply".** (Inference from the design, not run.) Goal Check-In rows already exist on tenants that use the old one-way note (how many, I could not check). None has a reply. Under D8 the waiting list is "notes with a reply owed and none given". If that is computed from "reply is empty", every old row lands in every manager's list and in the Inbox badge on the first load, and the 7-day nudge fires for all of them on the first run. OPS-14.

**P2 — A "Needs help" check-in feeds an existing daily email.** (Fact: `create_checkin` copies the outlook onto the goal as `goal.trajectory`, accepting only "On Track" or "At Risk", `goals_api.py` lines 1122-1133. Fact: `send_progress_reminders` runs daily and emails the employee for every Active goal whose trajectory is At Risk or Off Track, with no record of who was told.) So wherever mail works, one "Needs help" could produce a "Goal Alert: … is At Risk" email **every day** until the goal changes. That is the nagging the brief refuses, and it contradicts "Needs help is an offer, not a verdict". **Not checked:** how "Needs help" will be stored (the engineer decides the mapping), and which tenants have mail on and this job running. **This is the one item that needs her decision (OPS-15).**

### Requirements

| ID | Requirement for the analyst to trace into stories | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-14 | **Only rows written by the new form can wait for a reply.** The row stores "reply owed" as a field set when it is saved (on for a note with words or "Needs help"; off for an On-track goal with no note, which is D8). Old rows default to off. The waiting list, Inbox badge, nudge and HR count all read that one field. A test seeds old-style rows with no reply and asserts they appear nowhere. | Stops the release-day flood, and is also how D8 is stored. | Every manager opens the portal to a badge of old notes; nudges fire for months-old notes. | Recommend (P1) | |
| OPS-15 | **Decide what the daily at-risk email does once check-ins can set At Risk.** Options: (a) leave it and accept a daily mail where mail is on; (b) the check-in outlook does not change the goal's trajectory; (c) change `send_progress_reminders` to mail once per change, not daily. My view: (b) if the engineer can keep the goal tree live without it, else (c). (a) breaks the design's own promise. | See bad news above. The brief put this job out of scope before check-ins could trigger it. | A daily email to a person who just asked for help. | Recommend (P2). **Needs Surbhi.** | |
| OPS-16 | **The reminder is one function added to `scheduler_events["daily"]` in `alvoraa_goals/hooks.py`.** No new queue, worker, container or cron. The daily slot runs on the `default,short` worker (Fact: compose line 305). Time it on the local bench seeded to 1,000 people; if it takes over 60 s, move it to `daily_long` (the `long` worker, compose line 312). The function takes an optional `today` argument so a test can run any due date. | Cheapest rung. Frappe's default queue has a time limit of 300 s `[recall — verify in the installed version]`; 1,000 bell inserts is an estimate of well under that, not a measurement. | A job killed mid-run. | Recommend (P2) | |
| OPS-17 | **Once per due date, and safe to run twice.** The record of what was sent is the bell itself: before sending, one query per company lists who already has a bell for this company and due date (same pattern as `told_for` in `leave_rules.py`, Fact), and the job skips them. The 7-day nudge records itself on the note (a `nudged_on` date among the new columns, no new table). **Check on the local bench whether an Employee can delete their own bell** (not checked). If they can, the person may get the bell again inside the window in OPS-18; accept that, or the engineer puts a date on the Employee row instead. Never a new DocType. | One mechanism that already exists; no new storage. | The same bell every day, or a rerun after a crash that doubles the first half. | Recommend (P2) | |
| OPS-18 | **Send only on the due date and up to 2 days after** `[ASSUMPTION: 3 days]`. Never "everything since the start of the period". Due date = the latest calendar period start on or before today (Monday, the 1st, or 1 Jan, 1 Apr, 1 Jul, 1 Oct). Use `frappe.utils.nowdate()`, never the server's `date.today()`. **Why:** on the first run after release (say 20 Dec), a catch-up rule would bell everyone for "December" at once. A scheduler that was off for a month would do the same. **When the scheduler is off** (demo, by her decision of 6 Dec; or any site): nothing runs, nothing queues, nothing errors. The Home Needs-you card and "Next due" are computed live from the same "who is due" function, so the person can still check in without a bell. The bell is a convenience, not the gate. | Prevents a flood, and keeps demo quiet without a special case. | 363 bells on the day someone switches a scheduler back on. | Recommend (P2) | |
| OPS-19 | **Loop per Company, one set-based query per company, never one query per person.** Read each Company's rhythm with `get_cached_value` (Monthly when blank). "Who is due" = active employee with a user, at least one open goal, no check-in row since the period start, no bell yet. One shared function does this for the job, the Home card and the HR setting line "Next due, n people" (design AC 8). A failure in one company is logged (company name and counts only) and the next company still runs. Commit every 100 bells so a crash keeps what was sent. | One function means the count cannot disagree with the bell, and there is one place to tune. | A slow job at DTC size; one bad company stops the rest. | Recommend (P2) | |
| OPS-20 | **One bell per manager per run for the 7-day nudge**, wording by count only: "4 check-ins have waited 7 days". Not one per note. Same for HR: one bell per HR Manager per company per due date, "3 people have no manager on record". The brief says "Asha's check-in is waiting" per check-in; a manager with 18 reports could get 18 bells in one run. **Decision: count-only or per-person wording.** | Noise on the manager's phone, and no names on a lock screen. | 18 bells at once; names in a notification. | Consider. **Wording is Surbhi's.** | |
| OPS-21 | **Bells carry no note or reply text, and no email goes out from this slice.** A bell names the reference and, at most, the person's name (design §7). A test creates a check-in, runs the job, and asserts the count of `Email Queue` rows is unchanged. **I could not check whether inserting a `Notification Log` also queues an email on this Frappe version; this test settles it.** Job arguments are ids and dates only (lesson 9). | Mail is muted on some tenants and a note in a mail leaves our control. | A private note in someone's inbox. | Recommend (P1) | |
| OPS-22 | **The two write endpoints (send check-in, send reply) are capped by validation, not by new nginx rules.** (a) Rows per send never exceed the person's open goals (20 is the ceiling in `nfr-budget.md` §1); each note and reply at most 500 characters, counted on the server; (b) one send is **all rows or none**; (c) a repeated send with the same client key creates nothing new (S11, "check if it went through"); (d) a reply is written only if the note has none yet, in one statement, so a double tap, or the old and new manager together, cannot overwrite it; (e) signed-in only; refusal for anyone but the owner (check-in) or the person's current `reports_to` (reply). The existing `/api/` limit applies: 120 requests a minute per IP, burst 30 (Fact: `kinexus_api`, `nginx.conf` line 310; there is no `limit_req_status` there, so a refusal is nginx's default 503, not 429). **No new limiter and no new location.** | A new location changes the one nginx file shared by production and dev (lesson 13). The caps are what protect the data. | A double-tap that overwrites a reply; a check-in sent twice. | Recommend (P2) | |
| OPS-23 | **Routes: nothing to add.** All new calls are `/api/method/alvoraa_portal.…` under the existing `/api/` location. No new HTML route in the exact-match list (`nginx.conf` lines 364 and 540), no guest access, no change to `deploy/nginx.conf`. A change to `nginx.conf` in this slice is a red flag. CI: `scripts/check_api_paths.py` must pass (every dotted path the portal calls is a real whitelisted function). | Keeps the slice off the nginx gate and the shared restart. | An nginx change on a live proxy for no gain. | Recommend (P3) | |
| OPS-24 | **Migration.** New columns on Goal Check-In: `completion_pct`, `trajectory` (ALV-662), reply text, who replied and when, "Seen", the "reply owed" field (OPS-14), `nudged_on`, the manager on record when the note was written, and a client key for OPS-22(c). One Custom Field on Company (rhythm, default Monthly), created by the `after_migrate` pattern in `held_day.py` lines 113-132 (Fact). **Read the default back from a Company nobody has touched, and say the value you read.** The migrate adds columns only and backfills nothing. **Old rows keep blank percent and outlook: ALV-662 lost them and they cannot come back. Say so in the release note.** The ALV-663 permission rule ships in the same release. **Dry run per `REHEARSAL.md` §3-§4 before dev (for the user to approve; not run):** back up dev, restore into a throwaway `rehearsal` stack (never the live project name), run `bench migrate` with the new image tag, then read back (1) Goal Check-In row count before and after, (2) the new columns exist, (3) the Company field and its default, (4) migrate time, (5) `scripts/check_app_integrity.py` passes, (6) the reminder function run with `today` set to a due date, stdout and stderr both captured (lesson 8), (7) an Employee login cannot read another person's row. | Columns on a small table should be a cheap migrate (estimate, not measured). It still runs on every tenant. | A migrate surprise on a live tenant. | Recommend (P1) | |
| OPS-25 | **Backups and retention: nothing new to run.** Rows are text only, no files, so no volume, upload or backup-size change. Size (estimate, 500 people): about 1,000 rows a week (brief assumption, 2 lines each) is about 52,000 rows a year. A row is at most about 3.5 KB with a 500-character note and reply (Hindi is 3 bytes a character), so about 100 MB a year weekly, a quarter of that monthly. The site backup already covers it. **Known gap, temporary debt:** purging performance notes 6 months after an employee leaves is a separate retention slice, not built (memory note, counsel 18 Sep); do not let this slice imply it. The HR "history opened" record is personal data too: security decides how long it is kept and where it lives (reuse what exists), never in a log file. | Keeps the plan honest about what is and is not covered. | A retention claim that is not true. | FYI (debt) | |
| OPS-26 | **Query budgets** as the table below. The gate is the **same count at 20 and at 1,000 people**; the numbers are notes. Seed to 1,000, not three rows. | `nfr-budget.md` §2. | A page that works in the demo and not at DTC. | Recommend (P2) | |
| OPS-27 | **Monitoring after deploy**, the list below. | The scheduler container can say "Up" without firing cron jobs (lesson 15; the `check_workers.sh` header says it cannot prove cron fires). | A silent reminder job nobody notices for a month. | Recommend (P2) | |
| OPS-28 | **Secrets: none.** No key, no outbound call, no new service, no new setting beyond the Company rhythm. Nothing here is written to a file. | | | FYI | |

### Query budgets (estimate; the test records the real number)

| Screen | What it must be | At 20 people | At 1,000 people |
|---|---|---|---|
| Manager's waiting list (§2 OPS-11 still holds) | 3 queries plus the fixed session lookups; paged 20 people; scope by join on `reports_to`; reads the "reply owed" field only | same | same |
| Inbox badge "Check-in replies" (D4) | **One `COUNT` with a join, no list.** It runs on every portal load for every manager, so it is the hot path | same | same, timed |
| HR Check-ins page: the four counts | One grouped query per company (conditional sums), not four | 1 | 1 |
| HR page: the people under a count | One query, 20 per page, longest-waiting first, names only | 1 | 1 |
| One person's history (employee, manager or HR) | One query for the rows with the reply writer's name joined, 50 per page; plus one audit insert when HR opens it. **No per-row name lookup, no scan of `Version` rows per line** | 1 + 1 | 1 + 1 |
| The form (open goals, KRA names, last note and reply) | Two queries, never per goal: goals with KRA names; latest note per goal as one grouped subquery | 2 | 2 |
| Send check-in | Linear in the rows the person writes (at most 20), **not** in company size; one transaction | n | n |
| Reminder job | One "who is due" query and one "already told" query per company, then one insert per person | 2 per company | 2 per company |

Two things I could not check, for the BA to close: **how the dashed line "Your manager changed on 1 Dec" gets its date** (the design shows an exact date; if it needs `Version` rows that is a query per history, so it should come from the manager stored on each note), and **whether `Individual Goal.employee` is indexed** (Frappe does not index Link fields by default; add an index only if the 1,000-person timing misses 500 ms).

### Monitoring after deploy (read-only; each for the user to approve on the stack it names)

1. **Did the job fire?** `Scheduled Job Log` for the new job: one row a day, status Complete. Read it the day after deploy, and on the first due date. `docker ps` is not proof (lesson 15).
2. **Did it send the right number?** On the first due date, bells created = the "n people" the setting card showed, minus people who had already checked in or have no user. Far higher, or zero, is the alarm.
3. **Errors:** Error Log rows for this job over the first three days. Titles carry a company name and a count, never a note.
4. **No email:** `Email Queue` rows from this job stay at 0 (OPS-21).
5. **First of the month and first Monday:** the nginx error log for `limiting requests` between 09:00 and 11:00. The limit is per IP and a store's phones may share one `[ASSUMPTION: shared Wi-Fi; not checked]`. One refusal reads to the user as S11 "no answer", so a cluster is a real signal.
6. **The waiting badge:** the first manager load after deploy shows 0 old notes (OPS-14). Anything else, stop.
7. **Demo:** no job run is expected on `demo.alvoraa.co`. Do not report it as a fault.

**Rollback (§5 writes it in full):** the migration only adds columns, so rollback is "redeploy the previous image tag with migrations off" (lesson 20); the new columns stay unused and harmless. The tag must exist in the private package being pulled from; §5 will check that, not assume it. The ALV-663 rule rolls back with the image, so a rollback re-opens that hole: say so before choosing it.

### Where this differs from earlier sections

§1 OPS-4 said the rhythm could sit on `HR Settings`; the brief and her decision put it per Company, so §3 follows that and OPS-24 uses the existing Company-field pattern. §2's "no per-endpoint rate-limit rule" still stands (OPS-22). The `daily` slot in OPS-16 is the one §1 proposed.

### Subtract pass

Removed from my draft: a new `Check-In Reminder Log` DocType (the bell is the record, OPS-17); a `daily_long` job by default (only if measured, OPS-16); a per-user rate limiter and a small-body nginx location (validation does the work, OPS-22); an index list; a Redis cache for the badge; an email fallback; a per-person "last reminded" column on Employee (kept only as the fallback in OPS-17). Kept: the release-day flood guard, the 3-day window, the duplicate-send and reply-overwrite guards, because each one is a real failure, not a tidy-up. Nothing left behind: no container, branch, setting or file changed outside this document.

### Not checked

Today's mute state per tenant; how many Goal Check-In rows exist on any tenant; whether an Employee can delete their own bell; whether a `Notification Log` insert queues mail on this Frappe version; what time of day the daily slot fires on production, and the queue time limit; how "Needs help" will be stored; whether `Individual Goal.employee` is indexed; whether DTC or PPJ hold more than one Company; whether a store shares one IP. None was probed; production was not touched.

## §4 Strategy — 13 Dec 2026

**What I read:** engineer's worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, HEAD `bba61277f` (Fact: `git rev-parse`; `origin/dev` after `git fetch` is the same SHA). Files: `00-impact-analysis.md`, the end of `02-functional-spec.md` (her decisions of 13 Dec), `alvoraa_portal/hooks.py` 862-876, `held_reminders.py` 30-46, `tests/test_portal_security_010.py` 731-756 and 1101-1116, `scripts/run_dom_tests.js` (list format), `deploy/compose/docker-compose.app.yml` 296-312, Frappe `workspace_sidebar.py` on container `alv659-bench`. Read-only `docker ps`, `docker stats`, `docker system df`, `df` on this Mac. **I ran no migrate, build, deploy or write. Nothing outside this file changed.** Nothing was checked on dev or production.

### Bad news first

**P1 — The second push must not carry a schema change.** (Inference from the engineer's cut line.) If `reply_read_on` or any other column comes in a second push, that push is a second migrate on every tenant for a change that costs nothing to include now. Put every column in the first push; cut only code. See OPS-33.

**P2 — The `Alvoraa Photo Access Log.source` Select is edited by two sessions.** (Fact: engineer §8 and §11 item 9.) A rebase that keeps one option list makes `migrate` rewrite the field with one option missing. The next write of the dropped value then fails validation, and the HR read here is written to fail closed, so HR would silently lose the history. Needs a test (OPS-31).

**FYI — This slice adds no image, Compose, nginx or workflow change.** (Inference from engineer §1, §8 and the build order; I read no diff because nothing is built.) If `deploy/nginx.conf`, a `deploy/compose/*.yml` or `.github/workflows/*` appears in the diff, stop: it is outside the plan (lesson 13).

### Install order (for the user to approve at each step; none run)

1. Local, own stack: write red tests, migrate, build the form, one commit that removes `create_checkin`, `get_checkins`, the modal and the JS caller together (so `check_api_paths.py` passes).
2. Everything else in the engineer's build order, local only.
3. Before dev: `check_app_integrity.py`, `check_api_paths.py`, `check_scope_traps.py`, DOM tests, the CI static checks, then the `REHEARSAL.md` dry run (OPS-24, §3).
4. On dev (after her word): normal deploy; migrate adds columns and the Company field; then OPS-27 reads. Read `assets.json` in the volume against the image (OPS-8).
5. Main only on her separate word, one batch.

### Where I agree and disagree with the engineer

| Point | View |
|---|---|
| One new module `goal_checkins.py`; no new DocType, queue, cache, rate limiter or patch | **Agree.** Lowest rung that meets the spec. |
| Check-in writes nothing to the goal; at-risk email cannot fire (OPS-15 b) | **Agree.** Removes the daily-email nagging at the root. |
| Bell marker class in `notices.py`; "Alert" never emails (Frappe v16.35.0 `notification_skip_email_types`) | **Agree.** Closes my OPS-21 question by reading. Keep the `Email Queue` assertion: the proof is tied to this Frappe version. |
| Q1 job shape | **Agree, and it replaces my OPS-16** (see below). |
| Q5, Q6, cut line | See below. Q6 and the cut line: agree with a condition. |
| "No patch" because live rows are 0 | **Agree, conditional.** The 0 is her 13 Dec read, not re-run by the engineer or me. Re-read the count on dev and on each live tenant just before release; a non-zero count only matters for OPS-14 (default off), so it would not block. |
| Test-engineer scope: engineer says "ceiling row for goals_api goes down" | **Agree, and add the new module's row.** The `CEILINGS` loop walks only the files listed (Fact: lines 1101-1116 loop over the dict), so an **unlisted** `goal_checkins.py` is not counted at all. Add `("alvoraa_portal", "goal_checkins.py"): <exact count>` and lower `goals_api.py`. A 14th bypass nobody counts is the failure it exists to stop. |

### Answers to the engineer's questions

**Q1 — cron entry that queues one job per company on `long`: yes, advise adopting. Supersedes my §3 OPS-16** (the bare `daily` entry). Reasons: Fact — `held_reminders.enqueue_daily` does exactly this (`queue="long"`, `timeout=900`, `job_id` per company, `deduplicate=True`), so a failed company cannot stop the rest and a re-queue while one is running is dropped. The scheduler and workers are in compose (`worker-long`, one service; Fact: lines 308-312). Conditions: (a) cron `15 7 * * *`, not 07:00, to stay off held reminders; (b) copy the held job's logger fix (INFO is dropped in our images) so the per-company line is really written; (c) **one `worker-long` also runs the hourly goal recalculation** (compose comment says it iterates every goal across every tenant). Not checked: how long that run takes at 07:15, so a bell job may wait. It waits, it is not lost, and the 3-day window covers it. Measure at 1,000 seeded people. Edit the cron entry in `alvoraa_portal/hooks.py` only; no `alvoraa_goals/hooks.py` change.

**Q5 — own `gci-` stack: yes.** Fact (read-only, today): Docker has 7.75 GiB, 32 containers are running, and their memory adds up to about 5.5 GiB. A stack is about 1 GB (lesson 24). One more fits; two do not, with other sessions running. Disk is fine: this Mac shows 610 GiB free; Docker shows 12.7 GB of reclaimable build cache. Ask: one stack, three containers, `gci-` prefix (Fact: the live prefixes today are `a176-`, `a174`, `a175`, `alv659`, so `gci-` clashes with none), stop it when done, never touch `a176-*`, and do not seed 400,000 rows into a shared site.

**Q6 — index on `employee` now: agree, with the test as written.** It is added when the table has no rows (live count 0), so the build and migrate cost is nil; adding it later to a big table is the only expensive way. The engineer's own plan (EXPLAIN and timing on 400,000 seeded rows, with and without) is the number I asked for in §1. Condition: if there is no difference, remove it in the same commit, not later. Estimate: the index is tens of MB at 400,000 rows. No second index.

**Q4 — the number 176 is used twice. Advice, not a decision:**
- Fact: the other session is `176-loan-counsel-gates`, uncommitted edits in `portal.js`, `advance_loans.py`, two loans JS files. Its containers are `a176-*`. Ours is `slice/176-goal-check-ins` and `docs/slices/176-goal-check-ins`; **no branch, folder or container name collides today** (the engineer's `gci-` keeps it so).
- The real risk is `portal.js` (about 29,000 lines), not the name. The git merge is by lines, so far-apart edits merge cleanly. The danger is a hunk that deletes the old modal block (28673-28710) next to someone else's edit, and a **silent** loss when a conflict is resolved by taking one side.
- Do this: one contiguous new block; no reformatting; `git fetch origin dev` and rebase before every commit and before the push; read every incoming `portal.js` diff; **after each rebase grep that the new function names are present and `gpSubmitCheckin`/`create_checkin` are absent**, and run the DOM test (that is the pin the engineer plans). `hooks.py`: one line per list at the end of each list.
- Names: test files, functions, commit messages and board rows use "goal check-ins" and ALV-662 / ALV-663, never "176". **Whether to renumber one slice is Surbhi's call.** My view is to leave both folders as they are; they are different names, and renaming mid-build costs more than the clash does.

**Cut line and release batching.** Her rule is to batch related revisions into one considered change. My view:
- **One push to dev when steps 1-4, 6-10 pass.** Two pushes are acceptable only if the second follows within the day; each push is a full deploy, and on 10 Sep six pushes in an hour made deploys cancel each other.
- **Cut code, never schema.** Keep `reply_read_on` as a column in the first migrate even if `mark_replies_read` waits. An unused column is harmless; a second migrate on every tenant is not free.
- **The engineer's cut line contradicts itself (inference):** "the HR page can follow" and "I would not cut the logged HR read". If the HR page is the only entry to the logged history, then without it HR cannot read. Either the page goes in the first push, or HR has no read path and that must be said in the release note. My view: keep the page; it is names only and one query. Surbhi to confirm.
- **Main is one release.** Whatever number of dev pushes, one `main` push after she has tested all of it on dev.

### Migration risk (read-only reasoning; dry run per `REHEARSAL.md` is for her approval, not run)

| Change | Risk | Check |
|---|---|---|
| 11 new fields on Goal Check-In | **Low.** Live rows are 0 (her count, not re-run), so the `ALTER` is near-instant. Estimate, not measured. A tenant with rows is also fine, as old rows default to `reply_owed` 0. | Dry run: row count before and after, columns exist (OPS-24 items 1-2) |
| `note` no longer required | **Low.** (Inference) `reqd` is a form rule, not a database constraint, on a text column; old rows are unaffected. The risk is the other way: some code assumes a non-empty note. | Test: an On-track row with no note saves |
| Index on `employee` | **Low** on 0 rows. | `SHOW INDEX` read back after migrate |
| Company Custom Field | **Low**, but it runs on **every tenant** including DTC with its hand-made rows; the engineer adds no DocPerm. A blank is treated as Monthly. | Read the default from an untouched Company and say the value (OPS-24) |
| New option on `Alvoraa Photo Access Log.source` | **Medium.** Two sessions edit one list (above). | Test asserts **both** options exist after migrate (OPS-31) |
| Sidebar link removed | **Low.** (Inference, not proven) Frappe re-imports the sidebar file on migrate and replaces its child rows, so a removed item should go. I read `workspace_sidebar.py` but did not run a migrate. If it stays, it opens a list that ALV-663 already empties. | Engineer proves it on the own stack after the first migrate; not a release blocker |
| `create_checkin` / `get_checkins` removed | **Low.** No live caller outside the old modal (engineer's grep). **Not checked:** a phone holding an old cached `portal.js` (assets are cached 30 days, `immutable`) could still call `create_checkin` and get an error until it fetches the new file. The old call already lost its values (ALV-662), so the harm is a failed save on an old tab. P3. | Check how `portal.js` is versioned in `hrms-employee.html`; ask me |
| Rollback | "Redeploy the previous image tag with migrations off" (lesson 20). Columns stay unused. **Rolling back to before ALV-663 re-opens Desk read**; say so before choosing it. The old tag must exist in the package pulled from; §5 checks, not now. | |

### CI gates for this slice

1. `scripts/run_dom_tests.js`: add the new DOM test file as a `{ file: "..." }` entry in its list. A test file that is not in the list never runs in CI (Fact: the runner is a fixed list, lines ~60-75). Drop any entry whose file the removal makes dead (engineer found no `gp-checkin` in the tests).
2. Inbox contract tests: add the new part in every place that lists the parts, in one commit (`inbox_api.py` built-vs-PARTS check, `test_home_076`, `test_notices_076`, `test_loan_reminders_inbox_175`, `portal.js` label and render). Keep the statement-count ceiling in `test_notices_076` unchanged; do not raise it to fit.
3. `test_portal_security_010` `CEILINGS`: add the `goal_checkins.py` row, lower `goals_api.py` (above).
4. `check_api_paths.py`, `check_scope_traps.py`, `check_app_integrity.py`: run before commit. No new gate script needed.
5. New test: after migrate, both `Alvoraa Photo Access Log.source` options are present, and a Goal Check-In row without a note saves.
6. No change to `ci.yml`, `deploy.yml` or `build-image.yml`.

### Version pinning

No new app, package or image. Frappe on the engineer's bench is v16.35.0 (Fact, engineer's `git describe`). Two decisions rest on that version: Notification Log "Alert" is not emailed, and `get_value(..., for_update=True)` exists. Both have tests (`Email Queue` count; the two-connection reply race), so a Frappe upgrade fails loudly. Nothing to pin.

### The scheduler job and cost at scale; OPS-25 restated

Job cost is **by people, not rows** (Fact from design; the job reads "who is due" per company, then one bell per person). Mandatory goals do **not** make the job 2.5 times heavier: 1,000 people is about 1,000 bell inserts on a due day, the same as before. Engineer's estimate is 10-30 s at 1,000 people; I record it as unmeasured; the build times it. The held-reminder job's `timeout=900` is ample.

**OPS-25 restated.** All **estimates, not measured**. Basis: engineer §7 (every open goal is a row) and my §3 sizing (about 1 KB real, 3.5 KB worst case with 500 Hindi characters in note plus reply).

| Case | Rows a year | Typical size | Worst case |
|---|---|---|---|
| §3: 500 people, 1,000 rows a week | 52,000 | about 50 MB | about 180 MB |
| **Now: 500 people, 5 open goals, weekly (2.5x)** | **130,000** | **about 130 MB** | **about 455 MB** |
| Same, monthly (the default) | 32,500 | about 33 MB | about 114 MB |
| Design size: 1,000 people, 8 goals, weekly | 416,000 | about 416 MB | about 1.45 GB |
| Same, monthly | 104,000 | about 104 MB | about 364 MB |

- The `employee` index adds tens of MB at 416,000 rows (estimate). Bell rows are deleted by Frappe after 180 days (Fact, engineer), so they do not grow.
- Cost: still no new volume, container or backup type. **Not checked:** free disk on the server and the size of the live backup. Lesson 16 says the disk gate sits before the image pull; nothing here changes it.
- The real cost of 2.5 times is **reads on a bigger table**: the Inbox COUNT on every manager load (hot path) and the history page. Gate: the same statement count at 20 and at 1,000 people, plus the EXPLAIN timing in Q6. Purging old check-ins stays the known gap (OPS-25 debt, her decision 5).
- Unmeasured: the real row size. Ask me to measure on a seeded local site when the form exists.

### Rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-29 | Accept the engineer's job shape: cron `15 7 * * *` in `alvoraa_portal/hooks.py` queueing one job per company on `long`, `timeout=900`, `deduplicate=True`, with the logger fix. This **replaces OPS-16**. | Same proven shape as held reminders; one bad company cannot stop others. | A job killed or silent in a shared worker. | Recommend (P2) | |
| OPS-30 | Add a `CEILINGS` row for `goal_checkins.py` with its exact count, and lower `goals_api.py`. | An unlisted file is never counted (Fact, test lines 1101-1116). | Uncounted permission bypasses. | Recommend (P2) | |
| OPS-31 | Add a test that both `Alvoraa Photo Access Log.source` options exist after migrate; re-read the JSON after each rebase. | Two sessions edit one Select. | HR history refuses to open after release. | Recommend (P2) | |
| OPS-32 | Add the new DOM test to the `run_dom_tests.js` list and the new Inbox part to every contract test in one commit; do not raise any statement ceiling. | A test outside the list never runs. | A green CI that skipped the slice's own DOM test. | Recommend (P2) | |
| OPS-33 | One considered push to dev. If cut, cut code, not schema: ship every column, including `reply_read_on`, in the first migrate. Keep the HR page with the logged read, or say HR has no read path. | One migrate per tenant; her batching rule. | A second migrate and a release where HR cannot read. | Recommend (P1 for the schema point). **Needs Surbhi** on the cut line | |
| OPS-34 | Own stack `gci-` (Q5); stop it when finished; never touch `a176-*`. | 5.5 of 7.75 GiB used today. | Another session's run broken. | Recommend (P3) | |
| OPS-35 | Rebase before every commit; after each rebase, grep that the new JS names exist and the old ones are gone; never resolve a `portal.js` conflict by taking one side whole. Leave slice numbering as is unless Surbhi renames one. | Loans session edits `portal.js` now. | Silent loss of either side's work. | Recommend (P2). **Naming is Surbhi's** | |
| OPS-36 | Re-read live Goal Check-In row counts on dev and each tenant just before release. | The 0 is her 13 Dec count; nobody re-ran it. | A "no patch needed" claim gone stale. | Consider (P3) | |

### Needs Surbhi

1. Cut line: one push to dev, or two? And does the HR page stay in the first push (OPS-33)?
2. Whether to renumber one of the two "176" slices (OPS-35). I advise no.
3. Approval for the engineer's `gci-` stack (OPS-34).

### Subtract pass

Removed from my draft: a Compose or `worker-long` scaling proposal (no measurement), a new CI script, a pinning step for Frappe, a second stack for the 400,000-row test (use a throwaway site on the one stack), and a rename plan for slice 176. Kept: the schema-in-first-push rule, the unlisted-ceiling gap and the two-option test, because each is a real, named failure. Nothing left behind: no container, file, setting or branch changed outside this document.

### Not checked

Live row count today; migrate time on a copy; whether the removed sidebar link goes on migrate; how `portal.js` is versioned for phones; the bell job time at 1,000 people and the 07:15 load on `worker-long`; free disk on the server; whether an Employee can delete their own bell (open from §3).

**Decisions on OPS-29 to OPS-36 (Surbhi, 13 Dec 2026):** "yes to all recommendations". All adopted as written in §4. One push to dev, with the HR page included.

## §5 Release readiness — 14 Dec 2026

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, HEAD `065d91c174d7` (Fact: `git rev-parse`). `git fetch origin dev` gave `bba61277f`, the same SHA the branch was built on, so nothing has come in. The branch is 8 commits ahead of `origin/dev` (Fact: `git log`) and touches 26 files. Read: `deploy.yml`, `ci.yml` (lines 580-700), `REHEARSAL.md`, `docker-compose.app.yml` (MariaDB image), the diff of `hooks.py`, `goal_check_in.json`, the Photo Access Log JSON, `goal_checkins.py` (job, install, constants), `run_dom_tests.js`, `test_portal_security_010.py`, `03-implementation-notes.md`, `04-test-report.md` §4 and §10, and §1-§4 above. **Ran, read-only:** `git fetch`, `git diff`, `gh run list`, one `gh api` call (refused, see below), `docker ps` and `df` on this Mac, and a row count on the local `hrlocal-bench` (below). **I deployed nothing, started no container, touched no `a176-*` or `alv659-*` container, and changed nothing but this file.** Nothing was read on dev or production.

### Verdict: READY WITH CONDITIONS. No P0. No technical blocker to a push to dev.

The conditions, in order (details below):
1. **Run the AC-79 migrate dry run on a copy of dev before the push (OPS-37, P1).** It has not been run by anyone. It needs your word.
2. **CI must be green on the pushed SHA, including the 6 `alvoraa_portal` test parts** (OPS-39). Nobody has run the whole app locally (about 7,283 test methods); CI is the first time it runs together.
3. **Fix round 2 has not been re-tested by the test engineer** (OPS-42, P2). The engineer's own browser run passed; the tester's HC-9 and HC-10 are still to walk on dev. This does not block dev. It blocks main.
4. **For main, not dev: this branch has never been on `main`, and neither has ALV-663** (OPS-41). That is one release of the 61 commits on `dev` plus this slice's 8. Decide that on its own.

### Bad news first

**P2 — `main` does not have ALV-663 yet.** (Fact: `git log origin/main --grep=663` returns nothing; `origin/dev` has `76cdc5289` and `bba61277f`; `origin/dev` is 61 commits ahead of `origin/main`.) The slice depends on ALV-663 (Goal Check-In closed to Desk and REST). A push to main therefore ships the 61 commits already on `dev` (ALV-663 among them) plus this slice's 8, as one release. I read none of the 61. Your rule is one considered push to main after you have tested all of it on dev. This note only makes the size visible.

**P2 — The tester has not seen fix round 2.** (Fact: `04-test-report.md` §10 covers rounds before `db5c1ea40`; the HR-with-no-Employee history fix N-1, the radio rows D-6 and the Home card move are in `065d91c17`, tested only by the engineer's own run.)

**P3 — OPS-27 read 1 was written wrongly in §3.** The cron entry is `goal_checkins.enqueue_daily`; **that** is the only thing that appears in `Scheduled Job Log`. The per-company job runs through the queue, so it leaves no row there. Its outcome is the one log line `goal_checkins company=… due=… belled=…` and, on failure, an `Error Log` row. The monitoring list below is corrected.

### The migrate: what it does, and whether it locks

`bench --site all migrate` (Fact: `deploy.yml` line 570) runs on **every site on that stack**, one after another. Migrate also runs `premigrate_rename` first on each site; it skips a site with no goals app (Fact: `deploy.yml` 564-566).

| Change | What the database does | Lock and time |
|---|---|---|
| 11 new fields on `Goal Check-In` (`completion_pct`, `trajectory`, `reply_owed`, `reply_text`, `reply_seen`, `replied_by`, `replied_on`, `reply_read_on`, `nudged_on`, `manager_at_write`, `client_key`; Fact: counted from the JSON diff) | `ALTER TABLE` adds columns | **Inference:** MariaDB 10.8 (Fact: compose line 145) adds columns without blocking reads and writes. It can be near-instant, or a table rebuild if Frappe sends columns and indexes in one statement. I did not read which. **Either way not a long lock at the sizes below.** |
| Index on `employee` and on `goal` (Fact: `search_index: 1` on both, JSON) | `ADD INDEX`; no rebuild of the table | **Inference:** InnoDB builds it with reads and writes allowed, with a short lock at the start and end. **Not timed by anyone.** The engineer timed the *query* on 400,000 rows (10.2 ms with, 1,542.8 ms without; Fact, `03-implementation-notes.md`), not the build. **Estimate:** seconds at 400,000 rows, instant at 0. The dry run times it. |
| Company Custom Fields (`alvoraa_checkin_section`, `alvoraa_checkin_rhythm`, default Monthly; Fact: `FIELDS` in `goal_checkins.py`) | One column on `tabCompany`, a handful of rows on any tenant | Instant. Runs on every site. Read the default back (OPS-24). |
| New option "Check-in history" on the Photo Access Log `source` Select (Fact: JSON diff, one line) | **Inference:** a Select is stored as text, so no table change; only the DocType definition updates | Instant. The test that both options exist is in the diff (Fact: break-test 12). |
| Scheduled Job Type row for the new cron entry | Frappe adds it on migrate **[recall: verify on the dry run]** | Instant. Read it back (post-deploy check 6). |
| Removed sidebar link | See §4; engineer proves it | Not a release blocker. |

**How many rows does each tenant hold? Not checked for any tenant.** The only count I have is her 13 Dec figure of 0 live rows (§4, her read, not re-run by me). What I did read: **0 rows in `tabGoal Check-In` on the local `hrlocal-bench`, sites `ppj.localhost` and `test_site`** (Fact: `bench --site <site> execute frappe.db.sql` on `SELECT count(*)`, today). That is a seed bench, not a tenant, so it tells you nothing about DTC or Grace. The count to read, for you to approve on each stack and each site (read-only, `execute` swallows errors so keep stderr):

```
docker exec <devstack-backend-1 | compose-backend-1> bash -lc "cd /home/frappe/frappe-bench && \
  bench --site <site> execute frappe.db.sql --args \"['select count(*) from \`tabGoal Check-In\`']\" 2>&1"
```
(The local form of this command ran and returned `[[0]]`. The container names are from `deploy.yml` lines 108-120; I did not run them on a server.) **Needs Surbhi's approval, per stack.** A non-zero count does not block: old rows default to `reply_owed = 0` and appear nowhere (OPS-14; engineer's test seeds an old-style row, Fact: `test_goal_checkins.py` line 383). It only changes the index time, which the dry run reads.

### OPS-37 · Migration dry run on a copy (AC-79) — for her approval, not run

Follow `REHEARSAL.md` §3-§8. Deploy order to copy: **`premigrate_rename`, then `migrate`** (deploy.yml does both). `REHEARSAL.md` still describes the Alvox-to-Alvoraa rename; treat the "expect `alvox_*`" lines as history, not as a check (Inference: the current dev dump already has Alvoraa names; not read).

| Step | Command (each needs Surbhi's approval) | Read back |
|---|---|---|
| 1 | Backup dev: `docker exec devstack-backend-1 bash -lc "cd /home/frappe/frappe-bench && bench --site dev.alvoraa.co backup"` | The path it prints. Read-only on the live stack. |
| 2 | Start `COMPOSE_PROJECT_NAME=rehearsal` with `KINEXUS_IMAGE=<the new dev-<sha7> tag>`; `configurator` and `backend` only (no scheduler, no workers: nothing can mail or run a job) | `docker volume ls \| grep rehearsal` shows `rehearsal_sites`, not a live volume |
| 3 | `bench new-site rehearsal.alvoraa.co`, restore the dump (`REHEARSAL.md` §5) | |
| 4 | Row counts **before**: `Goal Check-In`, `Individual Goal`, `Company` | |
| 5 | `premigrate_rename`, then `bench --site rehearsal.alvoraa.co migrate`, **timed**, stdout and stderr both kept (lesson 8). Watch for "Orphaned DocType(s)": `Mode of Payment` is known; **any of ours is a stop** | migrate seconds |
| 6 | **After:** `Goal Check-In` count equals step 4; `show index from \`tabGoal Check-In\`` lists `employee` and `goal`; `describe` shows the 11 columns; `Company.alvoraa_checkin_rhythm` read from an untouched Company, **say the value you read** (expect `Monthly`); a `Scheduled Job Type` row for `goal_checkins.enqueue_daily` with cron `15 7 * * *` | |
| 7 | `scripts/check_app_integrity.py` with the bench available | exit code and the line it prints |
| 8 | Run `alvoraa_portal.goal_checkins.run_company` once with `today` set to a real due date, for one Company, by `bench execute`; then again. Read the two returned counts | First belled > 0 (or 0 if no one is due), second **0 belled** |
| 9 | Log in as an Employee: `GET /api/resource/Goal Check-In` is refused (ALV-663) | |
| 10 | Tear down with the project name `rehearsal` only: `COMPOSE_PROJECT_NAME=rehearsal docker compose ... down -v` (read the variable before pressing enter) | `docker volume ls \| grep rehearsal` empty |

The copy has mail and workers off, so step 8 cannot email anyone. Estimate of the whole dry run: 20-30 minutes plus restore time `[estimate; not measured]`.

### Rollout: local → dev → main

1. **Local (done).** Branch built and tested on the `gci-*` stack, now stopped. Fix round 2 is on `065d91c17`.
2. **Before the push (all for her word):** the dry run above; `git fetch origin dev` again; if anything came in, read every incoming `portal.js` and `hooks.py` diff, rebase, then grep that `ciOpenForm`, `ciOpenWaiting`, `ciOpenHr`, `ciHome` are present and `gpSubmitCheckin` and `create_checkin` are absent (OPS-35); re-read the Photo Access Log JSON for both options (OPS-31).
3. **One push to dev** (her decision of 13 Dec, HR page included). **CI must pass** (OPS-39):
   - `ci.yml` Python tests, all 6 `alvoraa_portal` parts, plus `alvoraa_goals` (Fact: lines 693-705).
   - `scripts/run_dom_tests.js`: 61 run, 0 not run, 0 failed (the new file is in the list and `EXPECTED_BROWSER_TESTS` is 61; Fact: diff).
   - `check_app_integrity.py`, `check_api_paths.py`, `check_scope_traps.py`, `ruff` (the engineer could not run `ruff` or `check_event_refusals.sh` locally, Fact, so CI is their first run).
   - `test_portal_security_010` `CEILINGS`: the `goal_checkins.py` row (3) and `goals_api.py` 13 to 11 are in the diff (Fact), so the OPS-30 gap is closed.
   - **No `deploy/`, `.github/`, `Dockerfile`, nginx or compose file in the diff** (Fact: `git diff --name-only origin/dev...HEAD` filtered for those paths printed nothing). The nginx gate and the image are untouched.
4. **Dev** gets the image `dev-<first 7 of the pushed SHA>` and a full `migrate` (Fact: `deploy.yml` 148-159). **Read the SHA from the run, never assume it.** She tests there: HC-1 to HC-10 (`04-test-report.md` §8 and §10.7).
5. **Main** only on her separate word, after the test on dev, in a batch. Night window per her rule. Before it, re-read the live row counts (OPS-36) and agree the size (61 commits on dev plus this slice) (OPS-41).

### Deploy commands (the push is the deploy; none run; each needs Surbhi's approval)

| # | Command | Where | Needs Surbhi's approval |
|---|---|---|---|
| 1 | `cd /Users/mac/hr-app/.claude/worktrees/176-goal-check-ins && git fetch origin dev && git rebase origin/dev` | worktree | yes (any incoming commit is named first) |
| 2 | From the shared checkout on `dev`: `git merge --ff-only slice/176-goal-check-ins` | `/Users/mac/hr-app` | yes |
| 3 | `git push origin dev` | GitHub | **yes. This starts CI, the image build and the dev deploy.** |
| 4 | Watch: `gh run list --workflow Deploy --limit 3` and read the SHA in the run title | read-only | no |
| 5 | Dev fallback if the automatic run fails: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<tag> -f image_package=alvoraa-app -f run_migrations=true` (the automatic run uses `main`'s copy of the workflow, lesson 14; input names are Fact from `deploy.yml` lines 25-47) | GitHub | yes |
| 6 | `git push origin main` (or the merge she chooses) | GitHub | **yes, her separate word.** Starts the production deploy: `prod-<sha7>`, pin file `.image.env`, project `compose`. |

### The daily job

- **Schedule.** Cron `15 7 * * *` in `alvoraa_portal/hooks.py` (Fact: diff). The scheduler ticks about every 4 minutes (memory note), so it fires between 07:15 and about 07:19, **in the scheduler container's clock. Which timezone that is, I did not check.** The held reminders run at 07:00 on the same pattern (Fact: hooks, `0 7 * * *`).
- **Queue and worker.** The cron entry only queues; one job per Company goes to `long`, `timeout=900`, `job_id` per company, `deduplicate=True` (Fact: `enqueue_daily`, line 793). `worker-long` also runs the hourly goal recalculation (Fact: compose comment, §4). A busy worker delays the bells, it does not lose them: the bell window is the due day and the two days after (Fact: `BELL_DAYS = 2`; §3 had assumed 3, the design settled on 2).
- **Size.** Measured on the engineer's `gci-bench` (MariaDB, 1,000 made-up people, one company, all due): **20.2 s, 4,362 statements, 1,000 bells.** Second run: **0.06 s, 0 belled.** That is about 4.4 statements a person; **inference:** the "who is due" and "already told" reads are 2 per company, and the rest is Frappe's own insert of each bell. It is about 4.5% of the 900 s timeout. Not measured on a server.
- **Run twice sends nothing extra. Proven locally** (second run 0 belled, above; `test_ac33` per `03-implementation-notes.md`). The record is the bell itself, read before sending. **OPS-17's open question is answered by reading:** an Employee cannot delete their own bell, because `Notification Log` grants role "All" `read` only (Fact: the JSON in the `hrlocal-bench` copy of Frappe; **this bench's Frappe may differ from the server image, so repeat the read on the dev copy**).
- **If it fails.** `run_company` catches the error, rolls back, writes an `Error Log` row titled "Goal check-in job failed for <company>" (company name only, no note text) and the next company still runs (Fact: lines 811-814; `test_ac33`). **The job still ends as "finished" in the queue**, so the queue's failed list will not show it. Only the `Error Log` row and a missing log line show it. Bells already sent are kept (commit every 100) and the next day's run skips them. A crash of the cron entry itself shows as a `Failed` row in `Scheduled Job Log`.
- **Off tenants.** A site with the scheduler off (demo, her decision of 6 Dec) runs nothing and errors nothing. A tenant without the Goals feature returns at once (Fact: `feature_on()`).
- **First bells.** Every Company defaults to Monthly (blank counts as Monthly), so on a Monthly tenant the first bell goes on the first 1st, 2nd or 3rd after deploy, **to everyone with an open goal, on the same morning.** Dev: 1 Jan 2027 unless a dev Company is switched to Weekly (a dev data change, her word), then Monday 21 Dec. Tell the tenants before main (release note, OPS-24).

### Checks after deploying (each read-only; for dev, only when she asks; for production, only on her word)

Dev is `devstack-*`, site `dev.alvoraa.co`, pin file `.image.dev.env`. Production is `compose-*`, pin file `.image.env`. A green run of an old tag proves nothing, so prove the landing three ways (lesson, `deploy-pipeline-traps.md`):

1. **Pin file:** `.image.dev.env` on the server names `dev-<the SHA you pushed>`.
2. **Container:** every app container in the `devstack` project (backend, scheduler, `worker-long`, the other workers) reports that same tag; `docker top` on `scheduler` and `worker-long` shows live processes; `scripts/check_workers.sh` reports a live `long` registration with a recent heartbeat (never `docker ps` alone, lesson 15).
3. **File:** `grep -c "def enqueue_daily"` on `goal_checkins.py` inside the running backend returns 1, and `assets.json` in the sites volume matches the image's (OPS-8). `assets.json` is not in the diff (Fact), so it should equal the previous one only if the build did not change it; compare, do not assume.
4. **Schema:** the count of rows equals the count before; `show index` lists `employee` and `goal`; the 11 columns exist; `alvoraa_checkin_rhythm` read from an untouched Company, value stated.
5. **Photo Access Log** has both "Check-in history" and "Attendance export" in `source` (Desk, `/app/alvoraa-photo-access-log`).
6. **Scheduled Job Type** row for `goal_checkins.enqueue_daily`, `15 7 * * *`, not stopped.
7. Smoke: an Employee reading `/api/resource/Goal Check-In` is refused; the portal's Home shows no card for old notes; the first manager load shows **0 waiting** (OPS-14).

### Monitoring: OPS-27's seven reads, corrected and ordered

| # | Read | Where it lives | Alarm |
|---|---|---|---|
| 1 | Did the cron fire? | `Scheduled Job Log` for `goal_checkins.enqueue_daily`: one row a day, Complete. Read it the morning after deploy (**this fires daily even when nobody is due**, so it proves the scheduler, which a due-day bell cannot) | no row, or Failed |
| 2 | Did each company run? | Log file `goal_checkins.log` in the site's logs folder: one line per company per day (line comes from `run_company`; INFO is raised on purpose, Fact: `_log()`) | a company missing |
| 3 | Right number sent? | On the first due day, bells created = the "Next due, n people" the HR setting card shows, minus people who already checked in or have no user | zero when n > 0, or far above n |
| 4 | Errors | `Error Log` titled "Goal check-in job failed for …", three days | any row |
| 5 | No email | `Email Queue` rows from this job stay at the count before (the test pins it to this Frappe, Fact) | any increase |
| 6 | Load | nginx error log for `limiting requests` 09:00-11:00 on the first 1st and first Monday; the limit is 120 a minute per IP (Fact, OPS-22) | a cluster |
| 7 | Waiting badge | First manager load after deploy shows 0 old notes | anything else: stop |

Demo (`demo.alvoraa.co`): no run is expected; not a fault.

### Rollback

**Rollback is "redeploy the previous image tag with migrations off" (lesson 20).** For dev:
`gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<previous dev tag> -f image_package=alvoraa-app -f run_migrations=false` (**needs Surbhi's approval**). For production the same with `--ref main -f environment=production`.

- **Is the previous tag where it will be pulled from? Not checked.** My token lacks `read:packages` (Fact: `gh api user/packages/container/alvoraa-app/versions` returned 403; I used the output, not the exit code). Nor did I read the pin files, because they live on the server. **Before the push, read the current pin file on each stack and confirm that exact tag is in `alvoraa-app`.** The recent Deploy runs I listed (Fact: `gh run list`) were all `main`/`c9c4c3c2d` on 12-13 Dec; I could not tell from them which tag dev runs now.
- **Time.** The loop that waits for `bench version` has run its full 60 turns on every deploy and rollback (6 min 54 s dev, 7 min 09 s production, 22 Sep, read from run logs; **not re-measured today**). Plan on about 7 minutes, not 2.
- **What a rollback does to rows written with the new fields** (inference, to be confirmed on the dry run):
  - The columns, indexes, Company field and bell rows **stay**. The migration only adds, so nothing is dropped. The old code ignores them.
  - New check-in rows with an empty note, replies, "Seen" and the HR read log rows **stay and are not lost**. The old image has no screen for a reply, so replies become invisible but are not deleted. The Photo Access Log rows with source "Check-in history" must be **kept** (audit; never delete them to tidy a rollback).
  - **The cron row stays in the database** while the old image has no `enqueue_daily`. Expect a daily `Failed` row in `Scheduled Job Log` until the next migrate removes it. That is noise, not damage. **Inference; I did not read how Frappe treats a stale cron method.**
  - The old image's `get_checkins` selects `completion_pct` and `trajectory`; those columns exist now, so it will not error on them (the ALV-662 fault is gone as a side effect).
  - **Bells already sent stay**; their link opens the portal, where the old code ignores the check-in parameter.
  - **Rollback to a tag before ALV-663 re-opens Desk and REST read of every check-in to every employee** (inference from §1; the rule is not in the old code). On dev the previous tag has ALV-663 only if it was built from `bba61277f` or later (not checked). On main, the previous tag is the state today: no ALV-663 (Fact above). So a main rollback is a return to today's exposure, not a new one.
  - Data written after the release is not undone by any image change. If you ever want the table as it was, restore the pre-deploy backup the workflow takes (`bench --site all backup --with-files`, Fact: `deploy.yml` 304-313) **and say plainly that it also rolls back every other thing written on that site since**. That is a decision for you, never a default.

### Capacity and the disk (from §4, unchanged)

No new container, volume, queue or backup type. Rows are text only. Estimates from §4 stand (monthly, 500 people, 5 goals: about 33 MB a year, worst case about 114 MB). **Free disk on the server and the size of the live backup: not checked.** The deploy gate stops before the image pull when disk is short (Fact: `deploy.yml` 258-300).

### The `throttle_user_limit` note: CI does not need anything new

- **Fact:** `ci.yml` already sets `throttle_user_limit` to 1000 on `test_site` (line 652) and on `hrms_test_site` (line 723), each a fresh throwaway site per test part.
- **Fact:** the engineer set 100000 only in his own local `test_site` config, not in any commit (`03-implementation-notes.md`). The new test file `test_goal_checkins_qa_176.py` says it does not depend on the key (Fact: its header line 10); `test_goal_checkins.py` has no `"User"` string (Fact: grep 0).
- **Inference:** CI is safe. **Not measured:** how many users the two new modules add to a shard that already makes "a few hundred" (Fact: ci.yml comment). If a part ever dies in `setUpClass` with "Throttled", that is the cause, and the fix is a bigger number in `ci.yml` for the throwaway site only. Do not pre-empt it.
- Anyone running these tests on a local bench needs the same key; `fixtures_scale_044.py` already says so (Fact: line 54).

### Rows (Decision left blank for the user)

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-37 | Run the AC-79 dry run on a copy of dev (table above) **before** the push to dev. For her approval. | Nobody has timed the index build or migrated this schema on a real copy. | A migrate surprise on a live stack, where migrate runs on every site. | Recommend (P1). **Needs Surbhi** | |
| OPS-38 | Read the Goal Check-In row count on each stack and site before the push, and again before main (the command above). Restates OPS-36. | The 0 is her 13 Dec read; the only count I took is a seed bench. | A "no data risk" claim gone stale. | Recommend (P3). **Needs Surbhi**, read-only | |
| OPS-39 | Do not push until `origin/dev` has been fetched and read; push once; CI must be green on all 6 portal parts, `alvoraa_goals`, DOM 61/61, and the static checks. | One considered push; the whole app has never run together. | Two deploys cancelling each other, or a green-looking run that skipped a part. | Recommend (P2) | |
| OPS-40 | Before the push, read the pin file on dev and production and confirm the tag exists in `alvoraa-app`; give a token with `read:packages` or have someone with it read the list. | Rollback must pull something that exists (lesson 20). | A rollback that cannot pull. | Recommend (P2). **Needs Surbhi** | |
| OPS-41 | Treat the main push as one release of the 61 commits on `dev` (ALV-663 among them) plus this slice; test all of it on dev first; tell the tenants about the first-bell morning (the 1st, 2nd or 3rd of the month). | Neither this slice nor ALV-663 has been on main. | A surprise to a customer on the first of the month. | Recommend (P2). **Needs Surbhi** | |
| OPS-42 | Have the tester walk HC-9 and HC-10 and re-run the round-2 changes on dev before main. | Fix round 2 is tested by its author only. | A regression nobody else saw. | Recommend (P2) | |
| OPS-43 | Replace OPS-27 read 1 with the corrected table above: the cron row proves the scheduler, the log line proves each company, the `Error Log` proves failure. | The per-company job leaves no `Scheduled Job Log` row and ends "finished" even when it caught an error. | A silent failure that looks green. | Recommend (P2) | |
| OPS-44 | Rollback = previous tag, `run_migrations=false`, plan 7 minutes; never delete the Check-in history rows; a main rollback returns to today's exposure. | Reversibility. | A rollback that deletes audit or surprises you. | Recommend (P2) | |

### Items from earlier sections not met or not yet checkable

| Item | State |
|---|---|
| OPS-24 / OPS-37 dry run | **Not run (open, P1).** |
| OPS-36 live counts | **Not checked** on any tenant. |
| OPS-27 monitoring | **Cannot be read until after a deploy.** Corrected as OPS-43. |
| OPS-19 "never one query per person" | Met for the reads (2 a company, Inference). The insert of each bell is about 4 statements a person (Fact: 4,362 for 1,000). Accepted, inside the 900 s timeout. |
| OPS-18 3-day window | The design uses 2 days. Different from my assumption, **not a fault**. |
| OPS-17 delete-own-bell question | **Answered on the local Frappe only** (see the job section). Repeat on the dry-run copy. |
| OPS-8 assets compare | Post-deploy check 3; **not run**. |
| OPS-14, 15, 21, 22, 23, 29, 30, 31, 32, 33, 35 | **Met in the diff** (Fact where I read it: OPS-23 no deploy/nginx file; OPS-29 cron entry; OPS-30 ceiling rows; OPS-32 DOM list; OPS-33 `reply_read_on` and the HR page are in the first push). The others rest on the tester's table (`04-test-report.md` §4); **I did not re-run them.** |
| OPS-34 `gci-` stack | Met: stopped (Fact: `docker ps` shows no `gci-*`). I touched no `a176-*` or `alv659-*`. |
| `test_expense_birthdays_076` | Fails on clean `origin/dev` too, on the local `test_site` (tester, Fact). Not ours. **Not known whether CI's fresh site shows it.** P3. |

### Not checked

Row counts on any tenant; migrate and index time on a real copy; which tag each stack runs now; whether that tag is in `alvoraa-app`; the scheduler's timezone; free disk and backup size on the server; how Frappe handles a stale cron row after rollback; whether the Frappe on the server has the same `Notification Log` permissions as the local bench; the whole `alvoraa_portal` suite; the 07:15 load on `worker-long`; the portal's `?v=` cache-bust (`get_build_version()` in `hrms_employee.py`, Fact it exists; **inference** that it changes with each build, so an old tab loads the new `portal.js` on reload; not read).

### Subtract pass

Removed from my draft: a second dry-run stack for the 400,000-row index build (the copy of dev is enough, and live counts are 0 by her read), a Grafana-style alert for the job (the cron row and one log line already prove it), a `throttle_user_limit` change to `ci.yml` (already 1000), and a timing test for rollback (22 Sep numbers are enough until a rollback is real). Kept: the dry run, the tag-exists check, the corrected monitoring read and the ALV-663 fact, because each is a named failure. **Left behind:** nothing. No container, branch, setting or file outside this document. `git fetch` updated remote-tracking refs in the shared checkout only.
