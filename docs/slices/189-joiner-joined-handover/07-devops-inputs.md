# Slice 189 — DevOps inputs

Advice only. The Decision column is Surbhi's. Nothing was deployed, no live site probed, nothing committed.

## §1 Brief — first look (19 Dec 2026)

**Risk tier: 1.** It holds personal documents (CV, offer letter), creates an Employee, and sends notices to everyone.

**What I read:** worktree `189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `b0553902`. Files: `alvoraa_portal/alvoraa_portal/joiner_public.py` (upload limits, lines 95-101, 660-790), `joiner_to_employee.py` (link and copy, 186-412), `joiner_housekeeping.py` (`_tell`, 295-325), `announcements.py` and `notices.py` (docstrings), `deploy/compose/docker-compose.app.yml:212`, memory `email-sending-brevo.md`, slice 182 `07-devops-inputs.md`. **Not checked:** any bench, site or live tenant; real file sizes; headcount per tenant; whether `mute_emails` is on today.

### Headline

**1. Nothing new to run.** No new app, queue, worker, container or volume. Everything fits existing code and tables [inferred; the slice code does not exist yet].
**2. Do not rely on e-mail for any of this.** E-mail is muted bench-wide (set from `MUTE_EMAILS` in the compose file) and `dtc.alvoraa.co` has no MX [from memory, not re-checked]. Use `Notification Log`, as slices 076 and 083 do.
**3. The biggest risks are logic, not load:** a second press on "Joined", and a past or future joining date against payroll.

### What it adds, with cost

| Item | Reading | Label |
|---|---|---|
| CV and offer letter, HR side | Joiner uploads today cap at 5 MB a file, 12 files and 20 MB per joiner, stored `is_private: 1` (`joiner_public.py`). HR's uploads should reuse that cap and the same private path, not a new one | proven (read) |
| Storage | Two mandatory files plus optional ones: about 1-5 MB a joiner [estimate]. 100 joiners a month is roughly 0.1-0.5 GB a month before copying. Not a cost you will see | estimate |
| Copy to Employee | Today the copy makes **a new private `File` row**; the photograph shares bytes, the documents are re-stored (`store_a_copy`). So each document costs its size twice until the joiner row is erased by the nightly job | proven for the pattern; the doubling is inferred |
| Request or background job | One press = one lock, one Employee insert, up to 12 file copies. Estimate 1-3 s [not measured]; the 500 ms API budget in `nfr-budget.md` will probably be missed if copies run in the request. **Recommend:** measure with 12 x 5 MB on the local bench first. Only if it misses, move the copy (not the Employee insert) to the existing `default` queue, and **never pass file content or secrets as job arguments** | inference |
| Notices: Payroll, Leadership, HR | A few dozen rows per hire. Trivial | estimate |
| Home notice to everyone, DTC about 500 people | **One Notification Log row per person, as slice 076 does it** (commit every 200 rows, skip anyone who already has one). 500 rows per joiner, about 50 joiners a month at one tenant = 25,000 rows a month [estimate, rows are small]. A **single shared "who joined" row read by all** would cost 1 row, not 500. **Recommend the shared read** for the Home card, and per-person rows only for the manager, payroll, HR and the joiner | inference; **Consider** |
| Realtime | **Not needed.** Home loads on page open; the manager's "joinings soon" list and the Home card can wait for the next load. Realtime adds socket load for no gain on a phone that opens the app once a day | recommend |
| Welcome note from colleagues | Plain text, **cap 300 characters**, one note per sender per joiner, and a cap of, say, 100 notes per joiner [numbers are my proposal, not a measured need]. Rate limit: 10 notes per sender per hour. Stored as a `Notification Log` row for the joiner (type Alert, so no e-mail). 500 notes x 1 KB = 0.5 MB. Storage trivial | estimate |

### Red flags (each one needs an owner before the spec)

| ID | Flag | Recommendation | Level | Decision |
|---|---|---|---|---|
| OPS-1 | **Manager presses "Joined" twice, or HR and the manager both act.** Two Employees for one person is the worst outcome and cannot be undone | Re-read the joiner row under a lock (the pattern `link_the_employee` already uses: `for_update`), refuse if `employee` is already set, name the existing Employee in the refusal. A test must press twice | P1 · Recommend | |
| OPS-2 | **Joining date versus payroll.** Today's date as joining date may fall in a month whose payroll is already run, or the agreed date may be days earlier or later than the press. Backdated attendance and salary for a closed period are money | Agreed date from HR is information only; the Employee gets the press date, as asked. Show the manager both dates and say plainly if the press is late. Ask payroll for the cut-off day. **Question for Surbhi:** what if the press comes after the agreed date? | P1 · Recommend | |
| OPS-3 | **Documents must never become public.** Copies from private joiner files must stay `is_private: 1` | Reuse `store_a_copy`; add a test that no copied `File` has `is_private = 0` and that the URL needs a login. Never take a document from a public path | P1 · Recommend | |
| OPS-4 | **Notification text must name a reference, not a person or a document.** Slice 079 chose this on purpose: a notification can be copied into e-mail or a screenshot | Say "A joining is ready: JS-xxxx", not the name, salary or file name. The welcome card on the joiner's Home may name them: they are an employee by then | P2 · Recommend | |
| OPS-5 | **"Shown so it is not ignored" must not mean e-mail.** Muted e-mail looks like success and nothing arrives | Use a Home card the manager cannot miss (count on the bell plus a pinned card until pressed). **Read the mute switch on each tenant before you promise anything else** | P2 · Recommend | |
| OPS-6 | **Notes: spam and abuse.** 500 people can fill one joiner's bell with notes; one note can say anything | Size cap, one note per sender per joiner, per-sender rate limit, plain text escaped on the way in and out (slice 076 stores HTML-escaped), sender name shown, HR can delete. No attachments in notes | P2 · Recommend | |
| OPS-7 | **Scope: multi-company.** The Home card and the notes must reach only the joiner's company. A group-level tenant can hold several | Use the same audience rule as notices (`access.notice_audience_conditions`); never "all enabled users" | P1 · Recommend | |
| OPS-8 | **Welcome message "for a week, can switch off".** Needs one stored flag per user and a date check; no job | Compute from Employee `date_of_joining` plus 7 days at read time. Store only the switch-off. No scheduled job | P3 · Consider | |
| OPS-9 | **Retention.** The nightly job erases joiner data after the Employee is made. CV and offer letter now sit on the Employee under the existing document rules | Counsel's slice 182 answers cover what is kept and for how long [not re-read]. Ask: do HR's mandatory CV and offer letter fall under the same rule? | P2 · Ask | |
| OPS-10 | **Migrate.** New fields (joining date, manager) on the joiner row need a migrate on every tenant | Rehearse on a copy (`REHEARSAL.md`) at §5. No data patch; do not put anything in `patches.txt` | P2 · Recommend | |

### Subtract pass

I removed: a realtime channel, a background-job recommendation (kept only as "if measured to miss"), a new notes doctype (reuse `Notification Log`), any new scheduled job, an e-mail path. Nothing else removed.

### Questions

1. **(Must know, Surbhi)** If the manager presses "Joined" after the agreed date, which date do payroll and attendance start from? Default: the press date, with a visible warning.
2. **(Should know)** Is one shared Home card for everyone acceptable, or must every employee have their own row to mark as read? Default: shared card, each person can hide it for themselves.
3. **(Should know)** Real payroll cut-off day per tenant.

Left behind: this one file. I ran only read commands.

## §2 Design (19 Dec 2026)

Advice only. Decision column is Surbhi's. I ran read-only commands. No bench, no site, no server was touched. Nothing was timed.

**Read:** worktree `189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `24af032a`. Files: brief (to the end, with her 19 Dec decisions), `01b-ux-design.md` (4.3-4.9, 5-7, 9), `prototype-v1/index.html`, `alvoraa_portal/home_api.py`, `joiner_public.py` (lines 95-101, 712-731), `joiner_to_employee.py` (line 242), `deploy/nginx.conf` (lines 213, 442), `nfr-budget.md` §2. **Not checked:** any real timing, any real file size, any Home query count, headers a live site really sends.

### Headline

**1. No new moving part is needed for the design as drawn.** No cache, queue, worker, volume or realtime channel. The rest is limits and locks.
**2. The 500 ms question cannot be answered by reading.** A press that makes an Employee and copies up to 12 files may miss it. Measure first (OPS-13). Do not build a queue on suspicion.
**3. The password is the one item that must be made un-cacheable and un-loggable on purpose** (OPS-16).

### Page weight and 3G (budget: 2.5 s, skeleton within 300 ms)

| Claim | Reading | Label |
|---|---|---|
| The prototype is one HTML file of 39,088 bytes, with no `<img>`, no web fonts and no outside links | Weight of the prototype says nothing about the real page. The real Home is the existing `get_home` | proven (read) for the prototype |
| Manager rows and joiner card add **text only**: up to 5 rows (footer "See all"), about 200-300 bytes each, so about 1-2 KB of JSON in the Home reply | Trivial against 3G (about 400 kbit/s, so 1-2 KB is well under 0.1 s) | estimate |
| Home is **one** whitelisted call, `get_home`, with a per-request cache that is opened and closed inside the call (`home_api.py` lines 728-757) | The new rows must be added **inside that call**, not as a second call. A second call costs a second round trip, about 300-600 ms on 3G | proven (read) for the structure; round-trip figure is an estimate |
| No icon font, no photo on the joiner card | Keep it so. A photo would make the card the heaviest thing on Home | recommend |
| Real load time against 2.5 s | **Not measured.** Home's own current time is the unknown | not checked |

### Is Home's Pending count still cheap?

**Probably, if built as a count and not a list.** The count for the bell must be one grouped query on the joiner table, by reporting manager, with the date test in the database, and the query count must be the same for 1 joiner as for 500 (the `nfr-budget.md` rule). Do not read manager ids into Python and send them back as `IN (...)`. **No new cache.** `get_home` has no cross-request cache today, and a cache here would show a stale "Joined" row after the press, which is the one row that must disappear at once [inferred]. If the count misses the budget when measured, say so before anyone adds a cache.

### CV and offer letter, HR side

| Item | Recommendation | Label |
|---|---|---|
| Size caps | **Reuse the joiner caps exactly:** 5 MB a file, 12 files, 20 MB a joiner (`joiner_public.py` 95-101). Check the cap on the server, not just in the browser. Count HR's two mandatory files inside the same 12 and 20 MB, not on top | proven (read) for the numbers; the "same bucket" is my advice |
| Type check | Allow PDF, JPG, PNG (what the joiner path allows; **check the list** in the code before the spec copies it) | not checked |
| Transport | The joiner path sends files as base64 text in JSON, so a 5 MB file travels as about 6.7 MB. On a phone that is the slow part, but HR uses Desk on a PC, so the cost sits on office broadband. nginx allows 50 MB bodies (`nginx.conf` 213, 442), so the cap is not the proxy | proven (read) for 5 MB and 50 MB; "about 6.7 MB" is arithmetic (5 x 4/3) |
| Storage | 2 mandatory files, about 1-5 MB a joiner, **and again on the Employee after the press**, so twice. 100 joiners a month is roughly 0.2-1 GB a month. Not a cost you will see this year | estimate |
| Scanner or phone photo | Phone photos of an offer letter can be 4-8 MB and fail the 5 MB cap. Say the cap in the form, and say what to do ("scan as PDF"). Do not raise the cap | inference |
| Never public | Files are `is_private: 1` from the first save (below) | recommend |

### The Joined press: one request or a background job?

**Recommendation: build it as one request. Measure. Only then decide.** Order inside the request, as the UX design already draws it:

1. Take the row lock on the joiner row and check no Employee is linked (the `for_update` pattern at `joiner_to_employee.py` line 242).
2. Insert the Employee. Commit.
3. Copy the files (up to 12, up to 20 MB).
4. Write the notices.

**Where the time probably goes:** step 3, the file copies, and the Employee insert (Frappe's own hooks). Notices are a few dozen rows. [inference, not timed]

| Test to run on the local bench (OPS-13) | Pass | If it fails |
|---|---|---|
| Press with **2 files** (CV and offer letter, the normal case) | p95 under 500 ms over 20 presses | Look at the Employee insert first |
| Press with **12 files at 5 MB** (the worst case, 20 MB cap) | p95 under 500 ms, or under 2 s with the button locked and "Saving..." shown | Move **only step 3** to the existing `default` queue. The Employee still exists when the manager's screen says Done. HR's file row says "Copying..." until done. UX 9 already allows this |

Rules if it moves to a queue: pass only the joiner row name and the Employee name as arguments, **never file bytes, never the password**. Add a failure callback that tells HR which file failed. Check that a worker is listening on `default` and is alive (`docker top`, not `docker ps`). [lessons 15, 1]

The normal case (2 files) is probably fine in one request. I have no number. **Do not ship the queue unless the 12-file figure misses.**

### The double-press lock (OPS-1, P1)

| Layer | What | Label |
|---|---|---|
| Button | Disabled on press, reads "Saving...", with the "do not press again" line (UX 4.4). This stops a nervous thumb. It stops nothing else | design |
| Server | Re-read the joiner row `for_update` inside the transaction. If `employee` is already set, **refuse and name who made it and when**. The lock lives in the database, so it holds across two web workers and two phones | recommend; the pattern is proven (read) in `joiner_to_employee.py` |
| Lock must cover the Employee insert | If the lock is released before the insert commits, a second press waits, then sees an empty `employee` field. Read the field **after** acquiring the lock, and keep the lock to the commit | inference |
| HR and manager together | Same lock, same refusal, whoever is second. HR's existing link path must use the same check | recommend |
| Network retry | A phone on 3G may resend after a timeout. The second request gets the refusal above. The screen must show "Already done by ..." as a success-like state, not an error, because the first press may have worked and the manager never saw it | inference |
| Test | Two real presses in two threads, assert exactly one Employee. **Break the lock once and watch the test fail** (CLAUDE.md §0, habit 5) | required |

### What must never be public or cached

| Item | Rule | Why | Label |
|---|---|---|---|
| CV, offer letter, other HR uploads, and their copies on the Employee | `is_private: 1` on **every** copy, `/private/files/` only, served by Frappe after a permission check. Add a test: no `File` row made by the press has `is_private = 0`. The manager is not in the permission set | The copy step makes a new `File` row. A default of public on the new row would expose it | proven (pattern from the brief); test not yet written |
| Temporary password | Returned **once**, in the press reply (or one follow-up call), never stored in plain form, never in a notice, never a job argument, never in a log. **Response header `Cache-Control: no-store`** on that reply. Do not put it in a URL, a query string or a deep link to WhatsApp that is also logged. Note: WhatsApp's own `wa.me` link carries the message text in the URL. That URL is opened on the phone and not sent through our server, but it can sit in the phone's browser history | Her D3 accepts the password in a WhatsApp chat. This does not accept it in our logs | recommend; WhatsApp link behaviour not checked |
| nginx and the app logs | Check that the request and reply body of the press is not logged. **I did not check the log format** in `nginx.conf` | A body in a log outlives the 7-day password | not checked |
| "Not here yet" reason | Stored on the joiner row only. Shown to HR only. **Not in any notification text**, not in the bell, not in the manager's own Home row after sending (the row says "you told HR", not the reason). Not in the audit log text | Free text that may hold health or family details (UX 4.6) | recommend |
| Notices and the bell | Name a reference, not a person or file (OPS-4). Payroll, HR and Leadership rows carry name, job, branch, first day, as UX 7 says, and never pay, phone or file name | A notification can be copied into a screenshot | recommend |
| Manager's Joined row | Name, job, branch, dates. **No CV, offer letter, pay, phone.** The server must return only those fields. Hiding a field in the page is not enough, because the reply is visible in the browser | UX 7 | recommend |
| Home reply | `get_home` is per-user, so the reply must carry no shared cache header. **No CDN or nginx cache for `/api/` and `/private/`.** I did not read the nginx location blocks for caching | A shared cache could hand one manager's rows to another | not checked |
| Browser cache for the joiner card | Fine to cache the static page. The Hide flag is read from the server on each Home open | | inference |

### Media and caching, in one line each

- **Nothing new is cached.** No CDN, no object storage, no image resizing. The two mandatory files are documents, not media, and are opened rarely by HR.
- **Welcome card has no media.** Text from the Employee row and the manager's name.
- **Rows reflect the press at once.** That is a reason to avoid a cache, as above.
- **Hide flag and the 7 days** are read at open time from `date_of_joining` plus 7 (OPS-8), so no scheduled job.

### Risks I could not close in §2

| ID | Item | Recommendation | Level | Decision |
|---|---|---|---|---|
| OPS-11 | **3G load of Home is unmeasured.** No number exists for Home today with or without the new rows | Time `get_home` on the local bench with a throttled network profile, before and after the new rows. Only the delta matters here | P2 · Recommend | |
| OPS-12 | **Home Pending count query shape.** If written as a loop per joiner, it breaks the "same count for 20 and 1,000" rule | Single grouped query; assert query count is equal for 1 and 50 joiners | P2 · Recommend | |
| OPS-13 | **500 ms against one-request press.** Not measured | Run the two timing tests above on the local bench at the build stage; queue only if the 12-file case misses | P2 · Recommend | |
| OPS-14 | **Double-press lock.** Described above | Server row lock held to commit, refusal names who and when, two-thread test that has been seen to fail once | P1 · Recommend | |
| OPS-15 | **Every copied file private.** | Test on `is_private`; HR and manager roles only, manager excluded | P1 · Recommend | |
| OPS-16 | **Password: no-store, not logged, not in a job.** | `Cache-Control: no-store` on the reply, check log format, check the press reply body is not in nginx or app logs. Ask the security engineer to confirm | P1 · Recommend | |
| OPS-17 | **Manager reading CV or offer letter on the Employee** through slice 100's "which document types a manager may read" switch (UX 7 compliance note) | Lock these two types away from that switch. Owner: `hrms-security-privacy-engineer` | P1 · Ask | |
| OPS-18 | **Reason text leaking into notices or logs.** | Keep it out of every notification and every audit line; test | P2 · Recommend | |

### Questions

1. **(Should know, build stage)** Is the 12-file press worth caring about? In practice HR uploads two or three files. If you accept "one request, queue only if measured to miss", nothing more is needed now.
2. **(Should know, security engineer)** Can the Employee insert keep the manager from reading the CV and offer letter, where a tenant has ticked those types in slice 100's switch (OPS-17)?

### Subtract pass

I removed: a recommended cache for the Pending count, a CDN or object storage, a thumbnail or image resize step, a realtime update of the manager's list, and a separate file-scan service. I kept the background job only as "if the 12-file test misses". Nothing else removed.

Left behind: edits to this one file. No containers, no commits, no changes to any site.

## §3 Requirements (19 Dec 2026)

Advice only. The Decision column is Surbhi's. I ran read-only commands. No bench, site or server was touched, nothing was timed, nothing was committed.

**Read:** worktree `189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `c53fbe3a`. Files: `01-product-brief.md` and `01b-ux-design.md` to the end (her decisions included), `prototype-v3/index.html` (grep for the cards only, not the whole file), `deploy/nginx.conf` (lines 108-121, 200-213, 238-372), `alvoraa_portal/joiner_to_employee.py` (186-275), `field_app_limits.py` (import and use of `rate_limit`, lines 23-115), `REHEARSAL.md` (top), `deploy/compose/docker-compose.app.yml:36,192,212`. **Not checked:** any live site, real timings, the `main` log format (nginx.conf names `main` at line 201 but I found no `log_format main` in that file), whether backups include private files, what the Frappe response-header call looks like, whether the engineer's field list exists yet.

### Headline

**1. Two things from her last answers change my earlier advice.** D12 (first day is today only) removes the manager's date picker and, as I read it, the back-dated Absent backfill from the press. That narrows OPS-2. D13 (HR gets its own New joiners card) means **two** Home counts to keep flat, not one (OPS-12).
**2. Still nothing new to run.** No queue, worker, container, nginx route or cache is required. Each recommendation below is a limit, a log line or a test.
**3. A double-press test can pass for the wrong reason.** Two threads in one test process share one database connection and never really compete for the lock. See OPS-33.

### What changed in OPS-1 to OPS-18 after her decisions

| ID | Now | Label |
|---|---|---|
| OPS-1, 14 | Unchanged. Tested in OPS-33. | P1 |
| OPS-2 | **Narrowed.** The press date is always today (D12), so no back-dated joining date comes from the press. What is left is a press **after** a closed month: the payroll warning (UX 4.8) covers it. No cut-off setting. | inference: depends on Frappe's backfill using `date_of_joining`; the code header on the Desk file records that fault [read by the designer, not by me] |
| OPS-5 | **Settled by D13**: a counted card the person cannot miss. E-mail is not used. | design |
| OPS-8 | Same idea. Welcome shows for 7 days from the press. The Employee's `date_of_joining` is the press date, so plus 7 days is read at open time. No job. | inference |
| OPS-9 | **Answered by her:** same retention as the joiner's other documents (45 days for a joiner who never joins, `alvoraa_joiner_document_days`; the Employee copy follows the employee's document rules). Ask the engineer to confirm the not-here-yet reason is erased with the joiner row (OPS-31). | her answer; erase code not checked |
| OPS-11, 12 | Two cards to measure, manager and HR, not one. | see OPS-34 |
| OPS-13 | Still the test to run; see OPS-30. | |
| OPS-16 | Becomes OPS-28 and OPS-29. | |

### Requirements

| ID | Requirement | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| **OPS-19** | **Run the file copy inside the press request.** Order: lock the joiner row, insert the Employee, commit, copy the files, then write the HR task state. No job at first. | One request keeps the screen honest: "Done" means done. The common case is 2 files (CV and offer letter). A job adds a worker to check (lesson 15) and a "Copying..." state nobody has asked for. | A queue built on suspicion is a new thing to fail at 2am. | P2 · Recommend | |
| **OPS-20** | **Move only the copy (step 3) to the existing `default` queue, and only if OPS-30 misses.** Arguments: the joiner row name and the Employee name. Never file bytes, never the password. Add a failure callback that sets the HR "file did not copy" row. Retry must skip files already copied: the code already counts `already` copied (`joiner_to_employee.py:270`), so a retry is safe [inference, not tested]. Before switching on, check a worker listens on `default` with `docker top` and the `rq:workers` registration, not `docker ps`. | Lessons 1, 15, 16. | A queued job on a dead worker leaves an Employee with no files and no error. | P2 · Consider (conditional) | |
| **OPS-21** | **Rate limit the two manager endpoints in the app, per signed-in user, POST only.** Proposal: Joined 10 a hour per user; Not here yet 10 a hour per user. Use Frappe's `rate_limit` the way `field_app_limits.py` does. Numbers are my proposal, not measured: a manager with 6 joiners in one week presses 6 times plus a few retries on 3G. | The press is idempotent (OPS-1) so repeats do no harm; the limit stops a stuck script or a retry loop from hammering the lock and the database. | Without it, only the nginx limit applies (next row). | P3 · Consider | **Waiting for Surbhi** (the numbers only) |
| **OPS-22** | **Know what already limits it.** `location /api/` in `deploy/nginx.conf:347` allows 120 requests a minute per address, burst 30 (`kinexus_api`), for every endpoint here [proven, read]. Many phones can share one carrier address [inference], so this limit is about shared traffic, not about one manager. It is why OPS-21 must be per user. A 429 from nginx must show the manager "Try again in a minute", not "Could not save". | A retry that gets a 429 and reads as a save failure invites a second press. | Confusing error screens. | P3 · Recommend | |
| **OPS-23** | **Rate limit must be POST.** Frappe's `rate_limit` skips any other method (`expense_evidence.py:638-640`, read). Declare both manager endpoints as POST and add a test that the 11th POST in the hour is refused. | A GET endpoint is silently unlimited. | A limit that exists on paper only. | P2 · Recommend | |
| **OPS-24** | **No new nginx route, no new location, no `nginx.conf` edit.** Both endpoints sit under `/api/method/` and are already covered by `location /api/` [proven]. Body size is 50 MB for `/api/` (lines 213, 442); the manager calls are tiny, so the server must check the 100-letter reason length itself. Do not add a per-route 16 KB cap: it would edit the one nginx file that serves production and dev (lesson 13). If the engineer finds an nginx edit is needed after all, it must pass `scripts/check_nginx_parses.sh` first, and I want to see it. | One nginx file serves both stacks. | A bad edit takes the live proxy down. | P1 · Recommend | |
| **OPS-25** | **Files stay on the existing private path.** HR's CV, offer letter and other files use the joiner caps (5 MB a file, 12 files, 20 MB a joiner, same bucket as the joiner's own files) and `is_private: 1` from the first save, checked on the server. The copy on the Employee is also private. I did not read the `/private/` route in nginx. **Check from outside** after the build: an unsigned request for a copied file's URL is refused, and a manager's request is refused. | OPS-3, 15, 17. | A public file is a data breach (DPDP). | P1 · Recommend | |
| **OPS-26** | **Backups: no new job, but check two things before release.** (a) The CV and offer letter are private files on the sites volume, plus rows in the database; confirm the nightly backup includes private files `[not checked: whether the backup runs with files]`. (b) **Do not write a rollback that restores a backup.** Restore is broken today (MariaDB 11.8 client against a 10.8 server, memory note, ALV-720, not re-checked). The slice's rollback is: redeploy the previous image tag with migrations off (lesson 20), after confirming that tag exists in the package the server pulls from. The new fields only add columns, so older code ignores them [inference]. | A backup you cannot restore is not a backup (priority 1). | A release plan with a rollback step that does not work. | P1 · Recommend | |
| **OPS-27** | **Who gets the HR and payroll task.** Until she names a payroll role, it goes to the company's HR Managers, scoped to the joiner's company only (OPS-7). Leadership: the existing role `Leadership`, own company, one line, no task. | Her D4 and the open payroll-role question. | A group tenant shows one company's joiner to another. | P1 · Recommend | **Waiting for Surbhi**: the payroll role name |
| **OPS-28** | **Secrets, the password.** It is made by the existing `joiner_login.link`, returned once in the press reply, held in memory on the manager's phone, and never: stored in a notice, written to a log line, passed as a job argument, put in a URL or query string, kept in browser storage, or saved with any "draft". The reply carries `Cache-Control: no-store`. Her D3 accepts the password in a WhatsApp chat. It does not accept it in our logs or caches. Say so to the security engineer. | Lessons 9, 21. | A password in a log outlives the 7-day expiry. | P1 · Recommend | |
| **OPS-29** | **Prove the no-store header from outside.** I do not know the call that sets a response header in this app's whitelisted methods `[not checked]`. After the build, run a request as the manager on the local bench and read the headers back (`curl -si` with the session cookie, capture stdout and stderr). Do not read the exit code alone (lesson 19). Also check the `/api/` location adds no cache header of its own: a header added inside a location replaces the server block's headers (`nginx.conf:308`, comment, read). The WhatsApp link carries the text in its URL, and is opened on the phone: the page must open it directly, never through a redirect on our server, so the URL is never in our access log. | OPS-16, now split. | Header lost silently. | P1 · Recommend | |
| **OPS-30** | **Timing tests, local bench, before any queue is built.** (1) Press with 2 files: p95 under 500 ms over 20 presses. (2) Press with 12 files of 5 MB: p95 under 500 ms, or under 2 s with "Saving..." shown. State the bench, the commit SHA and the date beside each figure. If (2) misses, OPS-20 applies. If (1) misses, look at the Employee insert before the copy. | `nfr-budget.md` API budget (500 ms, as I quoted in §1). Never recommend a queue without a number. | Either a slow press or a queue nobody needed. | P2 · Recommend | |
| **OPS-31** | **Logs: what to write, and what never to write.** Use `frappe.logger("alvoraa")`, as `joiner_to_employee.py:269` does: a reference, a count, an outcome, the signed-in user id. Lines to add: `joined: <joiner ref> by <user>, employee made, <n> files copied, <n> already, <n> failed`; `joined refused: <joiner ref> by <user>, already marked`; `not here yet: <joiner ref> by <user>, reason length <n>`; `sign-in password issued: <joiner ref> by <user>, expires in 7 days`; `rate limited: <endpoint> by <user>`. **Never** a person's name, a file name, a file's contents, the reason text, the password, a phone number, or pay. Use the document-type word ("CV"), never the file name. Failures: `frappe.log_error` with the joiner ref and the document type, and scrub the exception text first, because a file error can carry a path or name `[inference, not checked]`. The "not here yet" reason is erased with the joiner row on the nightly 45-day job; **confirm the erase code clears it** `[not checked]`. It must not be copied to the Employee. | Brief §11, OPS-4, OPS-18. A log outlives the data it describes. | Personal data in a log file nobody erases. | P1 · Recommend | |
| **OPS-32** | **Watching it work, with no new tool.** Four read-only counts, run by hand after release and weekly for a month; no new job, no dashboard: (a) joiners with more than one Employee (must be 0; success measure); (b) joiners whose files did not all copy, older than 1 day; (c) joiners past the agreed date and not marked, older than 2 days (kill criterion d); (d) HR tasks open more than 3 days. If any of (a) is not 0, stop and tell her. | A change you cannot see working is not finished (priority 6). | Failure found by a user, not by us. | P2 · Consider | **Waiting for Surbhi**: whether she wants the weekly check |
| **OPS-33** | **The double-press test must really compete.** Two presses from two separate database connections (two processes, or two threads each doing `frappe.init` and `frappe.connect`), not two calls in one connection. Assert exactly one Employee for the joiner. Also assert: (a) a manager and HR's own link step at the same time make one Employee; (b) a retry after a successful press returns "Already marked, you did" and makes nothing; (c) **the server refuses a first day that is not today**, whatever the browser sent (D12), and "today" is the site's time zone, not the server's UTC date; at 00:30 IST the UTC date is yesterday `[inference, not tested]`. **Break the lock once** (remove `for_update`), commit first, and watch the test fail, then restore it (CLAUDE.md §0, habit 5). | A test that cannot fail is not evidence. The cost of one duplicate Employee is the worst outcome in the slice. | A green test that proves nothing. | P1 · Recommend | |
| **OPS-34** | **Query count and timing tests for Home.** On the local bench, with a fresh site built the way CI builds one (lesson 6): (a) `get_home` for a manager with 1 joiner and with 50 joiners makes the **same number of queries**; (b) the same for an HR Manager's New joiners card with 1 and 50 joiners; (c) a person who manages nobody and holds no HR role adds **zero** new queries beyond a flat count (this is almost everyone: do not slow the 99% for the 1%); (d) the joiner rows and the count are added **inside** `get_home`, not as a second call; (e) the manager's reply holds only name, job, branch and dates: no CV, offer letter, pay, phone, reason or password; (f) time `get_home` with and without the new cards on a throttled profile and report only the difference (OPS-11). No new cache: a cached row would show a stale "Joined" after the press. | OPS-11, 12 and the "same count for 20 and 1,000" rule in `nfr-budget.md`. | N+1 on the page every employee opens. | P2 · Recommend | |
| **OPS-35** | **Migrate rehearsal for the new fields**, at §5 and before any dev push, following `REHEARSAL.md`. Steps: restore a recent dev dump into a throwaway site with its own `COMPOSE_PROJECT_NAME` (the one mistake that would hurt is reusing the live one); read the project name back before every command; run migrate and time it; count rows on the joiner table before and after (must match); confirm **no** entry in `patches.txt` and no data patch; open an old joiner (made before this slice, no date or manager) and check the manager's list and HR card do not break or list it by mistake; run `get_home` as a manager; run `scripts/check_app_integrity.py`. Known traps from slice 182 (memory, not re-checked): the scope check fails on a clean dev site, and the dump and the server version differ. Say plainly that the second one may block the restore. | New fields on a table every tenant has. | A migrate that stops half-way on one tenant (1,780 queued deletes once did). | P1 · Recommend | |
| **OPS-36** | **Release path.** Local, then dev, then main, each on her word. The deploy commands go in §5 for her to approve; I run none. After a dev deploy, read the pin file, `docker top` on every app container, and the new file itself in the container (lesson 2, 3, `deploy-pipeline-traps.md`), and compare `assets.json` in the volume with the image if JavaScript changed. The sign-off for main is a **fresh** check, not a green run. | Lessons 2, 3, 14, 15. | A green deploy of an old tag. | P1 · Recommend | |

### Questions

1. **(Should know, Surbhi)** The rate limit numbers in OPS-21 and whether she wants the weekly counts in OPS-32. Default if she does not answer: 10 an hour, and the counts run by hand for a month after release.
2. **(Must know before the spec, Surbhi)** The payroll role name per tenant (OPS-27). Default: the company's HR Managers.
3. **(Engineer)** Does the nightly erase clear the not-here-yet reason (OPS-31)?
4. **(Should know, someone with server access)** Do the nightly backups include private files (OPS-26a)? I could not check that.

### Subtract pass

I removed: a per-route nginx cap, a new nginx location, a background job as the first design, a dashboard, a monitoring tool, an e-mail path, a cache for the Home counts, and a new alert system. I kept the four hand counts as **Consider**, because "nobody checks" is how a duplicate or a stuck task would go unnoticed. I dropped my §1 recommendation of a shared "who joined" row for everyone: that belongs to slice 190.

Left behind: edits to this one file. No containers, no commits, no changes to any site.

## Her decisions on §3 (19 Dec 2026, in chat): "yes to payroll role, 10 an hour ok, no weekly count"

- **OPS-27:** the payroll task goes to the payroll role each company names; DTC names "Payroll team". If none is named, it goes to HR Managers. Where the setting lives is for the engineer to find, reusing an existing settings place.
- **OPS-21:** 10 presses an hour per user on each endpoint. **Accepted.**
- **OPS-32:** weekly hand counts. **Not adopted** (her decision).

## §4 Strategy (19 Dec 2026)

Advice only. The Decision column is Surbhi's. I ran read-only commands: reads, `git fetch`, `git diff --stat`, `grep`. No bench, site, container or server was touched. Nothing was timed. Nothing was committed.

**Read:** worktree `189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `4f301d7f`, against `origin/dev` fetched today. The engineer's `00-impact-analysis.md` in full; my §1-3; the spec's last two sections (her OQ-2 decision and her remaining answers); `joiner_invite.py` 660-712; `alvoraa_joiner_submission.py` (`JOINER_FIELDS`, line 44); `test_joiner_078.py` 375-392; `REHEARSAL.md` 1-40; `scripts/check_*` names; the `build-image.yml` diff that came in. **Not checked:** any bench or site, real timings, any live tenant, ERPNext's `Employee.update_user`, whether the nightly backup holds private files.

Label key: **proven** = I read it. **inferred** = follows from what I read. **not checked** = I did not look.

### Where I agree and disagree with the engineer (first)

| # | Topic | Verdict | Plain reading | Label |
|---|---|---|---|---|
| 1 | 500 ms against the measured 2,289 ms link press | **Agree it cannot be 500 ms. Disagree that "about 2.5 s" is a number to promise.** | The 2,289 ms is one Employee save on dev, no network (commit `92c0d821`, quoted by the engineer; I did not re-read the commit). The press adds an insert, a user save, a password, and files. So 500 ms is out. But "2.5 s" is an estimate with nothing under it. Say "slower than 500 ms, number to be measured". Her accepting a figure should wait for the local-bench timing. I would hold the line at **2 s over the one-Employee-save baseline for the 12-file case** (my §2 test), not at an absolute 2.5 s. | proven for 2,289 ms (quoted); inferred for the rest |
| 2 | Move the file copy to a queue? | **Agree: no queue now.** | Same as my OPS-19/20/30. Tens of joiners a month, 2 files is the normal case. Build the queue only if the 12-file timing misses. | inferred |
| 3 | One transaction, copy files first, one commit at the end (engineer) versus commit the Employee first, then copy (my OPS-19) | **Agree with the engineer, with one catch.** | One commit gives "Done means done" and no half-made person. The catch: if the transaction rolls back after files were written to disk, the private file bytes stay on disk with no `File` row. A database rollback does not delete them. The nightly job reaps by `File` row, so these would never be found. Ask the engineer: write the file bytes last, or delete them in the failure path. Small, tens a month, but it is personal data (a CV, an offer letter). | inferred; **not checked** whether any reaper exists |
| 4 | Reopening a closed account at the press | **Agree it is needed. It is the riskiest new path.** | Her OQ-2 makes a closed link and a waiting row both true, so the press must turn the account back on. Nobody wrote that path, and the engineer says the Employee-role behaviour is **not checked**. Cost of getting it wrong: a manager presses, the joiner has a password that cannot sign in. Make it a rehearsal case (below), not just a unit test. | proven for the gap (`end_the_sign_in` removes all roles and destroys the password, read); inferred for the rest |
| 5 | Nightly job Error Log noise | **Agree on the quiet return. Disagree that "already closed" is enough to key it on.** | Today's refusal log for "not a joiner's account" (`joiner_invite.py` ~700-706, read) exists for a reason: ALV-590, a row naming somebody else's account. If the quiet return is "account is disabled", a row that names a disabled **staff** account will also go quiet. Key it on the account being a joiner's closed shell: generated name pattern (`joiner-...@joiner.invalid`, per the engineer) **and** disabled **and** no roles. Add a test that a disabled non-joiner account still logs. | proven for the guard; inferred for the risk |
| 6 | Hot files `portal.js`, `hooks.py` (slices 186, 187, ALV-734) | **Agree: rebase first, small hunks.** One addition. | The 14 incoming commits touch `portal.js` (7 added, 3 removed) and `hr_api.py` (9 lines). They do **not** touch `hooks.py` or any joiner file (`git diff --stat HEAD...origin/dev`, read). So `hooks.py` is still clean today, but 187 and ALV-734 are open on it. Rebase right before the build starts and again right before the commit; say out loud what came in each time (CLAUDE.md §1). | proven |
| 7 | 14 commits behind | **Agree: rebase before build, not now.** One extra thing to watch. | `build-image.yml` came in with major-version bumps of five Docker actions (setup-qemu v4, setup-buildx v4, login v4, metadata v6, build-push v7). **The first image build after this rebase is the first run of those actions on this branch's push.** If a dev build fails, it may not be our code. I did not check whether they already built green on `origin/dev`. | proven for the diff; **not checked** for its CI result |
| 8 | Company scope on the joiner row (C9), made as a doctype hook | **Agree it is right. Disagree it is needed for this release's safety. It is the one change that is live the moment it deploys.** | The read-only check on 19 Dec says every site's joiner rows belong to one company (Grace: 4 companies, 1 row; alvoraa.co: 5 companies, 0 rows). So C9 closes a **latent** gap. But the new hook changes what every HR user sees on Desk **at deploy**, not at switch-on. Its only live effect today is to hide rows from an HR user whose `permitted_companies()` is empty. **Do not call C9 P1.** It is P2: ship it with the per-tenant count of empty-list HR users already read (engineer's Q7), or ship it one release later. I would not hold the slice for it. | the production check is the caller's, not mine: **not checked** by me |
| 9 | `JOINER_FIELDS` 10 to 12 | **Disagree: the arithmetic does not add up. Ask before building.** | `JOINER_FIELDS` has 10 names today (read, `alvoraa_joiner_submission.py:44-55`). The engineer's §4 adds three: gender, date of birth, `not_here_reason`. That is 13, not 12. Either one is not going on the list, or the pin is 13. Also `test_joiner_078.py:381-382` says `date_of_birth` must **never** be in `JOINER_FIELDS`. That line has to change on purpose, as the test's own docstring says. | proven |
| 10 | Spec count: 13 fields in the spec, 14 in the plan | **Agree.** | `files_not_copied` and `mistake_told_on` are fair additions; `not_here_by` is rightly gone. | inferred |

### Install order (build and release)

| Step | What | Why this place | Label |
|---|---|---|---|
| 1 | Rebase on `origin/dev`; read the incoming diff aloud | Hot files (rows 6, 7) | recommend |
| 2 | `Employee Document Type` Check `hr_only` (in the hrms copy) | Every reader of the three new types depends on it, so the Check must exist first | inferred |
| 3 | Joiner DocType: 14 fields; access log: 7 more `source` options | Columns only | proven (engineer's plan) |
| 4 | The one function that creates the three HR document types, in `after_migrate` **and** `after_install`; create if missing, never flip an existing one | `test_install_hooks_parity.py` fails a migrate-only entry (engineer, **not re-read by me**) | inferred |
| 5 | Settings key `alvoraa_payroll_role` (blank = HR Managers) | The row builder reads it | inferred |
| 6 | New module `joiner_joined.py`, then the changes to the existing joiner files | New code has no caller until step 7 | inferred |
| 7 | Inbox part `joiners`, then `portal.js` | The page must not call a part the server does not know | inferred |
| 8 | **Last:** doctype company-scope hooks (C9) | The only step that changes behaviour for existing users at deploy; keep it separable so it can be left out | recommend |

Everything is one image and one deploy. There is **no** step that can be applied separately to a running site, so "install order" here means build order and test order. The deploy itself is one migrate.

### Image and Compose

**No change expected. Proven for this plan:** the engineer lists no new app, queue, worker, container, volume or nginx edit (§2, §5), and I find none in §1-3 either. **Consequence to keep:** because there is no `deploy/nginx.conf` edit, the nginx gate `scripts/check_nginx_parses.sh` does not need to run for this slice. If anyone adds an nginx line later, it must (lesson 13). **Lesson 1:** the deploy uses the bare `docker compose up -d`, no hand-written service list.

### Migration risk, and the rehearsal on a copy

| Item | Risk | Level | Label |
|---|---|---|---|
| 14 columns on the joiner table | Small table (tens of rows a month, kept for ever as shells). The time is **not measured**. Expect seconds, not minutes | P3 | estimate |
| One Check on `Employee Document Type`, 7 select options on the access log | Tiny tables | P3 | estimate |
| `after_migrate` creates three document types | **A tenant with its own "CV" or "Offer letter".** The engineer's plan (never flip an existing one) is safe for the tenant but means HR's CV upload will then be treated as the tenant's own type, visible to the joiner and to managers who may read that type today. Count the clashes per tenant first | **P2** | not checked on any tenant |
| Old joiner rows | They have no agreed date, so every new filter skips them (engineer, by design). The rehearsal must **show** that, not trust it | P2 | inferred |
| Reopening a closed account | See row 4 | P2 | not checked |
| `patches.txt` | Nothing goes in it. If a patch appears in the diff, stop | P1 gate | proven for the plan |

**Rehearsal (for the user to approve; I run none of this).** Follow `REHEARSAL.md` §1: its own `COMPOSE_PROJECT_NAME` (read back before every command), a throwaway site name, a spare port, not in nginx. Steps, in order:

1. Take a dump of a dev site and restore it into the throwaway site. **Known trap, from memory, not re-checked:** the MariaDB 11.8 client against the 10.8 server (ALV-720) may stop the restore. **If it does, say so and do not skip the rehearsal in silence.** The fallback is a fresh site built the way CI builds one (lesson 6), seeded with a few old-shape joiner rows. That proves columns and old rows, but **it does not prove a real tenant's data**. Say which one was used.
2. Count rows in the joiner table and `Employee Document Type` before.
3. Run migrate. Time it. Read the output, stdout and stderr (lesson 8).
4. Count again. The joiner rows must match. Three new document types exist, or each clash is listed by name.
5. Run migrate **a second time**. Nothing changes and no error (the one-time function must be safe to repeat).
6. Open an old joiner row. It must not appear on any manager's or HR's card.
7. Walk the close-then-reopen case: a waiting row, account closed by the nightly job, then the press. Read back: user enabled, roles, one new password, a fresh 7 days.
8. Run the nightly job twice on the closed account. Read the Error Log count before and after (must not grow; row 5).
9. `scripts/check_app_integrity.py`.
10. Time the press with 2 files and with 12 files of 5 MB. State bench, SHA, date beside each figure.
11. Tear the throwaway stack down and list what was left.

### CI gates and pinned tests that move

| Pin | Today | Becomes | Label |
|---|---|---|---|
| `len(JOINER_FIELDS)` (`test_joiner_078.py:383`) | 10 | **12 or 13, ask (row 9)** | proven for 10 |
| `test_joiner_078.py:381-382` "never in the list" tuple | holds `date_of_birth` | `date_of_birth` removed from that tuple, on purpose | proven |
| `len(COLUMN_FOR_TICK)` (`test_joiner_098_files.py:355`, `test_joiner_098_pins.py:61`) | 9 | **stays 9.** Gender and DOB must not go in it (engineer's finding 10) | proven for 9 |
| `len(inbox_api.PARTS)` pins | the tests I read use `len(inbox_api.PARTS)`, not a number (`test_loan_reminders_inbox_175.py:110`, `test_inbox_parts_042.py:181, 877`), so they follow the new part by themselves | **No edit needed in those three.** The engineer says "PARTS 10 to 11" is a pin; I could not find a literal 10 in the files I grepped. **Not checked:** every test file. | proven for the three; not checked for the rest |
| `CEILINGS` entry (`test_portal_security_010.py:731`) | none for the new module | one line, counting the reads too (engineer, Bad news 12) | engineer's, not re-read |
| `test_install_hooks_parity.py` | | forces the doc-type function into both lists | engineer's, not re-read |
| Chip test `portal_home_076_test.js` | | must pass **before** the chip is changed (R-CHIP) | engineer's |

**Gates to add, each is a test that must be seen to fail once (CLAUDE.md §0, habit 5):**

- Two presses from two real connections make one Employee. Break `for_update`, watch it fail, restore (OPS-33).
- No `File` made by the press has `is_private = 0` (OPS-25).
- The reply to the press carries `Cache-Control: no-store`, read back with `curl -si`, not by exit code (OPS-29).
- `get_inbox` query count is the same for 1 and 50 joiners, for a manager and for HR (OPS-34). Note: this moves from `get_home` to `get_inbox`, which the engineer found is the page managers really use (engineer's finding 1; proven by their `grep get_home portal.js`, which I did not repeat).
- A disabled non-joiner account named on a row still writes the refusal (row 5).
- Check `scripts/check_scope_traps.py`, `check_api_paths.py` and `check_undefined_js.js` still pass after the `portal.js` edit. **Not run.**

### Version pinning

**Nothing to pin.** No new app or upstream dependency. `scripts/check_version_pins.py` is untouched by this slice. Proven for the plan, not by running the script.

### The release path (shape only; commands go in §5)

Local, then `dev`, then `main`, each on her word. Rollback is the previous image tag with migrations off (lesson 20). New columns are ignored by older code `[inferred]`, so the rollback works **only if** that tag exists in the private package the server pulls from. **I have not checked that tag.** Do not write a restore-from-backup rollback; it does not work (ALV-720, memory, not re-checked). **A real rollback must undo C9 too**: with the old image, the hook is gone and HR sees everything again, which is the same as today.

### Findings, sorted

| ID | Finding | Level | Recommend / Consider | Decision |
|---|---|---|---|---|
| OPS-37 | Do not promise "about 2.5 s". Measure on the local bench; hold the 12-file case to 2 s over the one-save baseline; no queue unless it misses | P2 | Recommend | |
| OPS-38 | Rolled-back press can leave private file bytes on disk with no `File` row. Write bytes last, or remove them on failure | P2 | Recommend | |
| OPS-39 | Reopening a closed account is a rehearsal case, not only a unit test | P2 | Recommend | |
| OPS-40 | Narrow the nightly quiet return to a closed joiner shell; keep the ALV-590 log for any other account | P2 | Recommend | |
| OPS-41 | C9 is latent today (19 Dec read-only check) but live at deploy. Treat as P2; ship with the per-tenant empty-list count, or one release later | P2 | Recommend | |
| OPS-42 | `JOINER_FIELDS` pin: 12 or 13 (three fields added to 10); also edit the `date_of_birth` "never" test on purpose | P2 | Recommend | |
| OPS-43 | Watch the first dev build after rebase: five Docker actions moved a major version | P3 | FYI | |
| OPS-44 | Per tenant, read-only, before switch-on: HR users with an empty company list; tenants already holding a document type named CV, Offer letter or interview documents; tenant Custom Fields that make more Employee fields mandatory | P2 | Recommend (needs her to approve any live read) | |

### Questions (smallest first)

1. **(Must know, engineer)** `JOINER_FIELDS`: is the target 12 or 13? Default: 13, with `not_here_reason` included, because it must be erased with the row (OPS-31).
2. **(Should know, Surbhi)** Accept "slower than 500 ms, number to be measured on the local bench" instead of a promised 2.5 s? Default: yes.
3. **(Should know, Surbhi)** Ship C9 in this release or the next? Default: this release, **last** in the build, after the empty-list count.

### Subtract pass

I removed: a recommendation to run `check_nginx_parses.sh` (no nginx edit), a pin-bump step, and any second rehearsal. I did not add a queue, a cache, a job or a new check script. Nothing else removed.

Left behind: edits to this one file. No containers, no commits, no changes to any site.

## §5 Release readiness (20 Dec 2026)

Advice only. Decision column is Surbhi's. I pushed, deployed and probed nothing. Every command below is **FOR HER APPROVAL**, and I ran none of them.

**Read:** worktree `189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, head `d383838f`, 0 commits behind and 68 ahead of `origin/dev` (`590d49fd`, fetched today). Bench: `a189-bench`, site `test_site` only (its mounts are this worktree). **Not checked:** dev, production, any real tenant, the package list (my token lacks `read:packages`), the live disk.

### Verdict: READY WITH CONDITIONS for dev. NOT READY to switch the deletion on anywhere.

Bad news first:

1. **The daily deletion job is armed by the migrate itself.** `make_the_hr_only_types` calls `set_the_clocks()` (`joiner_joined.py:134-136`), which writes the three clocks on every site. I ran migrate on `test_site` and read them back: CV 6 months from exit, Offer letter 60 from exit, Other interview documents 12 from joining. So the first nightly run after a deploy deletes on every tenant. [proven]
2. **The audit-trail pass (C9) has no switch at all.** [proven, read `employee_document_retention.py` 125-160]
3. **A file can vanish the night it is uploaded.** The clock counts from the person's date, not the upload date. HR attaching interview notes to someone who joined over 12 months ago, or a CV to someone who left over 6 months ago, loses that file at the next run. That is what counsel's numbers say, but HR will not expect it. [proven by reading `_due_rows`; not run]
4. **Dev's last CI run failed** (run 50567475809, head `590d49fd`, job "Python tests (4)", `test_manager_release_audit`). It is not our code: slice 187's tip. On `a189-bench` the same module passes (20 tests OK), so I cannot say why CI failed. Pushing on top of a red `dev` needs her eyes. [proven for the CI result; cause not checked]
5. **Restore is broken (ALV-720), so the deletion cannot be undone from a backup.** [memory, not re-checked today]

### What I ran today (all on `a189-bench`, `test_site`)

| Check | Result | Label |
|---|---|---|
| `bench --site test_site migrate`, second run, stdout and stderr captured | exit 0, **57 s**, no error. Small site: not a tenant timing | proven |
| `test_joiner_joined_189_proof` (holds the three defects D2, D3, D4) | 22 OK. The three defects are fixed | proven |
| `test_employee_document_retention_189` | 14 OK | proven |
| `test_inbox_parts_042` (D1, the 26-query budget) | 32 OK | proven |
| `employee_document_clock_count.py` | 0 files, 0 audit rows, 0 left-with-no-date | proven for `test_site` only |
| `gender_list_check_189.py` | "Prefer not to say" present | proven for `test_site` only |
| `joiner_scope_count_189.py` | 0 joiner rows; 486 HR logins, **19 with no company**; 0 would lose rows | proven for `test_site` only |

`test_site` already holds old joiner audit rows (for example 560 "handed over", 66 "wrong number"), so C9 has real rows to act on once five years pass. The feature is under a year old, so none are due yet [inferred; a real tenant is not checked].

### 1. Rollout, shortest safe path

| Step | What | Stop if |
|---|---|---|
| A | Fix the two things in section 7 (arm nothing by default; C9 guard). Re-run the retention and proof tests | tests red |
| B | Local: nothing more. Re-read the head and `git fetch origin dev` | dev moved, or CI is still running |
| C | **Dev push** on her word, after `gh run list --branch dev` shows no run in flight (`feedback-wait-for-ci-before-next-push`) | dev CI red for a cause that is not ours, until she says go |
| D | Dev deploy runs by itself after Build Image. Then run the checks in section 4 | any check fails |
| E | On dev only: run the three dry-run scripts, with her | a count she does not recognise |
| F | **Main** only on her word, after she has tested dev. **Main carries 25 commits of slice 187 as well** (`origin/main..origin/dev`, counted), including "an index on `tabSessions.user`, made by every migrate". Session table size on production is not checked | she wants 189 alone: then it needs a cherry-pick, her call |
| G | Production deploy needs her click. The only gate is that click (lesson 18) | |

### 2. Migrate dry run on a copy, given restore is broken

The ordinary `bench restore` fails: MariaDB 11.8 client against a 10.8 server dies on the `NOTE_VERBOSITY` line. The workaround was proven on dev on 18 Dec (memory, not re-run today): `gzip -dc <backup>.sql.gz | grep -v NOTE_VERBOSITY | mariadb ...`, run **from the backend container**, not the mariadb one.

Plan, **FOR HER APPROVAL**, following `REHEARSAL.md` §1-4:

1. Take a dump of `dev.alvoraa.co` (read-only on the live stack): `docker exec devstack-backend-1 bash -lc "cd /home/frappe/frappe-bench && bench --site dev.alvoraa.co backup"`. Use the dev stack's real container name; I did not check it.
2. Start a throwaway stack with `COMPOSE_PROJECT_NAME=rehearsal` (read it back before every command), only `configurator` and `backend`, a spare port, not in nginx, **scheduler off** so the new job cannot run on the copy.
3. Restore with the workaround. Count the joiner table, `Employee Document Type` and the three clocks before.
4. Migrate; time it; read stdout and stderr. Migrate again: no change, no error. The migrate also puts the `tabSessions.user` index (slice 187), so time that too.
5. Read back: three types exist (or each clash named), joiner row count unchanged, old joiner rows appear on no card.
6. Run the three dry-run scripts on the copy. This is the closest to a real tenant count that does not touch a real tenant.
7. `scripts/check_app_integrity.py`. Tear the stack down and list what was left.

If the restore still fails, **say so**. The fallback (a fresh site built the way CI builds it) proves columns, not a tenant's data. I did the nearest thing already: two migrates on `test_site`.

### 3. Deploy commands, each FOR HER APPROVAL (I ran none)

| # | Command | Stage |
|---|---|---|
| 1 | `git fetch origin dev && git rebase origin/dev` (read the incoming diff aloud) | local |
| 2 | `gh run list --branch dev --limit 4 --json name,headSha,status,conclusion` (no run in flight) | local, read-only |
| 3 | `git push origin HEAD:dev` | **dev push** |
| 4 | Deploy runs by itself from `main`'s copy of `deploy.yml`, tag `dev-<7 sha>`, pin file `.image.dev.env`, migrate on. Bare `docker compose up -d`, never a service list | dev, automatic |
| 5 | Arm the job on dev only: see section 7, option "arm" | dev data change, her word |
| 6 | Merge to `main` and push | **main push**, her word |
| 7 | She starts the production Deploy. Tag `prod-<7 sha>`, pin file `.image.env`, `bench --site all migrate` | **production** |

No nginx edit, no new container or volume, so `check_nginx_parses.sh` is not needed [proven for the diff: no `deploy/` file changed, `git diff --stat` read].

### 4. Checks after each deploy (do not trust "green"; lesson in `deploy-pipeline-traps`)

1. **Three ways:** `deploy/compose/.image.dev.env` (production: `.image.env`) names the new tag; `docker inspect <stack>-backend-1` runs that tag; the file `employee_document_retention.py` exists inside the container (a file only the new commit has).
2. Every app container in the stack reports the same tag (backend, scheduler, all workers, socketio).
3. `docker top` and `rq:workers` registration on workers, not `docker ps` alone (lesson 15). Disk headroom read before the pull (lesson 16).
4. Assets: compare `assets.json` in the sites volume with the image's; `portal.js` changed by about 312 lines.
5. Read back on each site: the three types, their `hr_only`, `person_may_see`, `keep_months` and `counted_from` values (said as read, not as intended). On a tenant with a clash, the clash is named and its type is untouched.
6. `Error Log` count before and after; the scheduler's next daily run writes no new "Employee document retention" error.
7. Smoke: `/api/method/ping` on a site that exists in that stack (`HEALTH_HOST`); one manager Home and Inbox load; HR Desk opens a joiner row.
8. **Known gap:** the deploy swaps containers before migrate finishes (memory, 18 Dec). For a few minutes new code reads columns that are not there yet. Do not run the nightly job or press Joined in that window.

### 5. Rollback

- **Code:** redeploy the previous tag with migrations off (lesson 20). Production's last release was `prod-2012118` (main `2012118b`, 20 Dec, from `releases-2026`). **I could not check that the tag is in `alvoraa-app`**: my token lacks `read:packages`. Someone with access must confirm before the release. The deploy's 60-turn `bench version` wait costs about 7 minutes (lesson 22).
- New columns are ignored by older code [inferred]; the extra hook entries vanish with the old image, so C9's company rule vanishes too (HR sees what it saw before).
- **Deleted files do not come back.** There is no data rollback for the retention job, which is the whole reason for section 7. Do not write "restore from backup" into any plan.

### 6. Monitoring

Nothing new to buy or run. Use what exists: `Error Log` titled "Employee document retention"; the daily line in the `alvoraa` logger ("N file row(s) deleted, N kept for no exit date, N joiner audit trail(s) ended"); the existing worker-health workflow; the audit source "Employee document deleted by retention" (one row per deleted file, no name). **Alert recommended (P2):** after arming a tenant, read the log line next morning; a count above the dry-run's nightly figure means stop. A run of more than 200 a night cannot happen (batch cap) [proven].

### 7. Should the deletion ship OFF? Yes (P1 for the release; Recommend)

**Smallest mechanism that already exists:** the job already ignores any document type whose `keep_months` is blank (`_types()` filters `keep_months > 0`; proven by reading). So:

- **Off:** remove the `set_the_clocks()` call from the migrate hook, so no type gets a clock at deploy. Add one line at the top of `delete_the_audit_rows()`: return 0 when `_types()` is empty, so C9 is off by the same switch. No new setting, no new key. About 3 lines; the engineer must also update the tests that rely on migrate setting the clocks.
- **On, per tenant, only after its dry-run count and her word:** a System Manager sets "Keep for (months)" and "Counted from" on the three types in Desk, on that tenant, and reads them back. Turning off again is blanking them. That is configuration, which is the cheapest rung.
- **Rejected:** a new setting key (more code for the same effect); pausing the scheduler per site (stops every other daily job: payroll, attendance, check-in photo retention); a feature flag.

Also recommend (P2, Consider): HR sees a plain line on the attach screen that a file whose date has already passed is deleted that night (finding 3). That is for the engineer and her to weigh; it is not a DevOps change.

### 8. Switch-on blockers: **not clear**

| Blocker | State | Label |
|---|---|---|
| Dry-run count (`employee_document_clock_count.py`) per real tenant | Run only on `test_site` (0). **None on dev, DTC, Grace, minda, alvoraa.co** | not checked |
| Company-scope count (`joiner_scope_count_189.py`, Q7) | `test_site`: 19 HR logins have no company, 0 would lose rows. Real tenants not run | not checked |
| Existing "CV", "Offer letter", interview types (Q5) | Not run on any real tenant. `make_the_hr_only_types` returns clashes by name when run | not checked |
| "Prefer not to say" (`gender_list_check_189.py`) | Present on `test_site`. Adding it to a tenant that lacks it needs her word at release | not checked on tenants |
| Counsel: C2 deadline wording shown "as built" | Plan says to show it once; no record that it was | not checked |
| Privacy notice (`10-privacy-notice-draft.md`) | A draft only | proven (file is a draft) |
| Independent re-test after fix round 1 | `04-test-report.md` still says FAIL. I re-ran the three defect tests and they pass, but that is not the tester's re-verdict | proven for my runs |
| Backups restorable | No (ALV-720) | memory |

### Findings, sorted

| ID | Finding | Level | Rec | Decision |
|---|---|---|---|---|
| OPS-45 | Deletion is armed by migrate on every tenant. Ship it off (section 7) | P1 | Recommend | |
| OPS-46 | C9 pass has no switch; tie it to the same one | P1 | Recommend | |
| OPS-47 | Dev CI red on `590d49fd` (`test_manager_release_audit`, not ours, passes on `a189-bench`). Look before pushing on top | P2 | Recommend | |
| OPS-48 | Main would carry all of slice 187 (25 commits, a `tabSessions` index on every migrate). Decide that on purpose | P2 | Recommend | |
| OPS-49 | A file uploaded for someone past its date is deleted that night | P2 | Consider | |
| OPS-50 | Rollback tag `prod-2012118` not confirmed in `alvoraa-app` | P2 | Recommend | |
| OPS-51 | Dry-run scripts and the Q5 clash check run per tenant before arming; the rehearsal copy first | P2 | Recommend | |
| OPS-52 | Wait for dev's CI to finish before any second push | P3 | FYI | |

### Questions (smallest first)

1. **(Must know, her)** Ship the deletion off, as in section 7? Default: yes.
2. **(Must know, her)** Should main carry slice 187 with this, or is 187 already approved to go? Default: ask; I did not check.
3. **(Should know, someone with package access)** Is `prod-2012118` in `alvoraa-app`?

### Subtract pass

Removed: a second rehearsal, any new alert tool, any new setting key, a hold-the-queue plan. Left in place: nothing else. Left behind: this file edited; on `a189-bench` a second migrate, four test modules and three read-only scripts (all on `test_site`, no data written beyond what the tests make and remove); no containers started. Scratch files only in the scratchpad.

## §5 re-check after fix round 2 (20 Dec 2026)

Read: worktree `189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, head `efe5e66f`. `origin/dev` is `be6b29ba` (fetched today); 0 behind, 79 ahead. Code read only. I ran no bench, no deploy, no push.

**Verdict: READY for dev, on her word. Still NOT READY for main and for any switch-on.**

### Her four questions

1. **Migrate on a site with data sets no clock and deletes nothing: proven by reading.** `make_the_hr_only_types` (`joiner_joined.py:112`) only inserts a missing type, with no `keep_months`; it skips any type that already exists. `let_system_managers_set_the_clocks` (`employee_document_retention.py:58`) only adds permission rows. A search of the app's `.py` and `patches.txt` for `keep_months` finds no writer. `_types()` returns only types with a number, so a blank site gives an empty list, and `_due_audit_rows` returns `[]` at once. Test `test_the_migrate_function_sets_no_clock_and_a_blank_site_deletes_nothing` (AC-99) asserts this. Not proven: a migrate run today on a copy of a real tenant (not checked).
2. **Safe to run twice: proven by reading.** Type maker checks `exists` first. Permission function checks for each Custom DocPerm row first, and does nothing on a site with none. Both are in the migrate list and the install list (`hooks.py` 1072, 1200). The branch adds no entry to `patches.txt` against `origin/dev`. Not proven: I did not run migrate twice.
3. **`gh run list --branch dev --limit 3`: quiet.** Top two are `be6b29ba`, both completed success: Build Image 50629365056 and CI 50629365060. Third is cancelled (50628986476, an older push, superseded). Nothing running.
4. Steps are below.

### Dev push steps (for her approval; none run)

1. Confirm folder and branch. Run `git fetch origin dev`, then `git rev-list --left-right --count origin/dev...HEAD`. Expect `0 79`. If it is not 0 on the left, stop, read what came in, then rebase.
2. Run `python3 scripts/check_app_integrity.py` and the ci.yml static checks (needs a bench). Not run by me.
3. **One push only:** `git push origin slice/189-joiner-joined-handover:dev`. Do not push again until the run ends.
4. Watch our own run: `gh run list --branch dev --limit 3`, then one `gh run watch <id>` (never two). Confirm the run's head SHA is `efe5e66f`. **Cancelled is not a pass.** Wait for Build Image and CI success, then the Deploy that follows.
5. Deploy is not a landing. Prove it three ways: the dev pin file `.image.dev.env` holds the new tag; every dev app container reports that same tag (`docker ps` plus `docker top`, not `ps` alone); and the new file is inside the container.
6. Assets: compare `assets.json` in the sites volume with the image's before saying the build landed.

### Post-deploy checks on dev.alvoraa.co (read-only unless she says otherwise)

- `bench version` crashes on our image; the deploy loop wastes about 7 minutes (lesson 22). Expect it.
- Read back on dev: `keep_months` is blank on CV, Offer letter, Other interview documents (all three). **Any number there means deletion is on.**
- The three types exist and are HR only; any clash by name is in the `alvoraa` log (Q5).
- Workers registered and heartbeating (`rq:workers`); queue not growing. Disk headroom before the pull.
- nginx file unchanged from main's (`scripts/check_nginx_parses.sh`); if the push changed `deploy/nginx.conf`, stop.
- Sign in as a System Manager: can edit "Keep for"; as an HR Manager: cannot. Then one Joined press with a made-up person, if she wants it.
- Tomorrow, log line "employee document retention" must not appear, because nothing is due.

### What still blocks main and switch-on

| Item | State | Label |
|---|---|---|
| Main would carry slice 187 (25 commits, a `tabSessions` index on every migrate) | She has said 187 may go with 189, on her word | proven (her message); index effect not checked |
| Rollback tag `prod-2012118` in `alvoraa-app` | Not confirmed | not checked |
| Backups restorable | No (ALV-720). Deletion is irreversible | memory |
| Migrate rehearsal on a copy of production data (`REHEARSAL.md`) | Not done for 187+189 together | not checked |
| Independent test re-verdict after fix rounds 1 and 2 | `04-test-report.md` was FAIL; dev CI green is not the tester's verdict | not checked |
| Per tenant, before filling a clock: dry-run count, company-scope count (Q7), Q5 clash check, "Prefer not to say" | Only `test_site` run | not checked on real tenants |
| Counsel C2 wording shown; privacy notice | Notice is a draft | proven (draft) |
| `production` environment has 2 protection rules | I read the count, not what they are | not checked |

Switch-on is configuration: a System Manager types "Keep for" and "Counted from" on one tenant, reads them back; blanking them turns it off.

### Findings

| ID | Finding | Level | Rec | Decision |
|---|---|---|---|---|
| OPS-53 | OPS-45, 46, 47 closed: deletion ships off, the audit pass waits on the same switch, dev CI green | closed | FYI | |
| OPS-54 | Confirm `prod-2012118` exists in `alvoraa-app` before main | P2 | Recommend | |
| OPS-55 | Run the migrate rehearsal on a copy before main | P2 | Recommend | |
| OPS-56 | Read what the two `production` protection rules are before writing a main plan | P3 | Recommend | |

Subtract pass: I added no new tool or check. Left behind: this file edited; no containers started.
