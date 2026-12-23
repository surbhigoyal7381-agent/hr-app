---
slice: 201-portal-chrome-push
artifact: 02-functional-spec-v2
author: hrms-business-analyst
date: 2026-12-23
status: draft (revision of 02-functional-spec.md after the scope widening of 22-23 Dec 2026)
supersedes: 02-functional-spec.md (v1 is left untouched; the engineer reads only this file)
inputs: [00-decisions.md (to the end), 01-product-brief-v2.md, 01-flowchart.mmd, 01b-ux-design.md section 0c, prototype-v4/index.html, 01c-security-privacy-requirements.md revision 2, 07-devops-inputs.md sections 3 and 3b, 02-functional-spec.md]
---

# Slice 201 - Chrome push for the portal: functional spec, version 2

Ticket ALV-764. **Risk tier 1** (words reach a lock screen, a push can reveal that something happened to a person, and a background job reads every opted-in person's bell and work queue). Spec only. No code, no key, no push, no change to any server, tenant or bench. I am not a lawyer; every point marked ⚠ COMPLIANCE needs a human.

## Corrections after the build (23-24 Dec 2026) - these win over the text below

Her decisions during the build changed what this spec says. The text below is left as written, so its history can be read. Where it disagrees with this table, **this table is right**. Source: `00-decisions.md`.

| What the text below says | What is true now | Her decision |
|---|---|---|
| A "last good send" time per company: the Company field, AC-48, AC-89, words W-37, W-38, W-39, release check AC-R11's "watches the last good send line", and every trace row that names them | **Withdrawn. Not built.** No field, no HR-card line, no per-check write. The only dead-channel signal is the send log `sites/<site>/logs/web_push.log`, which a named person must watch | "Last good send dropped", 23 Dec |
| AC-65: the "Not now" flag is kept in the browser under a hash of the login | The flag is kept **on the server, per login**. Nothing is written to browser storage. Another person signing in on that browser still sees the full offer | Seven decisions, no. 1 |
| Work figures are kept on the subscription row (`work_counts`) | Kept **in short-lived memory (Redis) only**, per login, until 9 pm site time each day. No field and no column | Seven decisions, no. 2; "until 9 pm each day" |
| The gap rule: after a long stop, work is not pushed | Work is dropped **only across the night**. After a daytime stop of any length, a rise in waiting work still pushes. The first check of a day takes the figures and pushes nothing for work | Seven decisions, no. 5 |
| AC-115: only rows made in the last 30 minutes can be pushed | Unchanged: **30 minutes**. A row must also have been made in daytime (7 am to 9 pm site time) | Seven decisions, no. 4 |
| A row whose push host is not on the list, or that was made under another key, is deleted | **Kept and skipped, never deleted.** Counted as `skipped_host` and `skipped_key` in the log line. 404 and 410 answers, sign-out, leaver and disabled login still delete | Seven decisions, no. 6 |
| AC-152: office logins | Every unread row addressed to an office login in the Desk bell is pushed (her answer B to D-3) | D-3 = B |
| HR card, a failed save | "Could not turn on. Nothing changed." or "Could not turn off. Nothing changed.", by direction. A server refusal shows the server's own sentence | Seven decisions, no. 7 |
| The employee's own Turn off | When both steps fail (the server call and the browser's own), the strip stays "On" and shows "Could not turn off. Nothing changed." When either step worked, it reads off | Her yes, 24 Dec |

## What changed from v1 (read this first)

| | v1 (22 Dec) | v2 (this file) |
|---|---|---|
| What is pushed | HR notices only | Everything the portal bell holds: the 8 kinds of saved notice, and work waiting for you (11 parts); for people who can open the office (Desk) screens, also every row in their Desk bell. Loans, grooming and waive-offs stay in. Held day: a push every morning until fixed |
| Trigger | One call when a notice reaches Sent | One check about every 5 minutes (a "sweep") that looks at stored rows and counts work. **This is DevOps's recommendation; it needs her yes on the delay (open decision a)** |
| Lock-screen line | "You have a new notice" | "You have something new" (L3). Never the kind. Title "Alvora" |
| Limits | 5 notices a day per sender (existing) | No daily limit per person (her word). Quiet hours 9 pm to 7 am stay, no catch-up |
| Stories and points | 19 stories, 55 points | **25 stories, 75 points** (the send path is now four stories, three new must-nots) |
| Acceptance criteria | 107 plus 16 release checks | **161 numbered ACs plus 17 release checks = 178.** Of v1's 123 (107 plus 16): **86 kept, 35 changed (reworded or re-traced), 2 withdrawn (AC-31, AC-37)**; **57 new** (56 numbered, plus AC-R17) |
| Words | W-1 to W-46 (v3) | v4 table in section 11 (16 words changed, W-47 to W-50 **not adopted**) |
| Open decisions | 16 | Section 15: a to h are new or changed, plus the v1 items that still stand |

**Bad news first.**
1. **This spec is not fully ready to build.** Eight items wait for her (section 15, a to h). Four change what gets built or shown: the delay (a), the "last good send" line (d), what a person misses when one job finishes and another arrives (e), and where a tap on an office-only item lands (f). I wrote the acceptance criteria to hold either way where I could, and gave the fail-closed default where I could not. Days one to three (stop-all, company switch, the closed store) can start now.
2. **Two inputs disagree and I did not pick** (b and e below). One agent stores a count per kind of waiting work, the other stores one number; one agent wants a minimum gap between pushes, the other does not.
3. **A push is no longer instant.** It reaches the phone about 5 to 8 minutes after the row is written, including an HR notice sent with "Send now" (DevOps OPS-59). v1's "within a minute" was never an AC; it is now clearly not available.
4. **Two places a person can miss a push that nobody has agreed words for** (my finding, section 15 h): a row written between about 8:52 pm and 8:59 pm is swept after 9 pm and never pushed; work that arrives between 7:00 am and the first check after 7:00 am may be absorbed into the starting count and not pushed.
5. **A tap on a push about an office-only row opens a page that does not list it** (security section 8 item 7). For an office login, "You have something new" can lead to a page with nothing new on it (open decision f).
6. **Nothing about a real Android phone has been run.** Not the body-less push, the one-tag replacement without a second buzz, the unblock steps (W-18) or the iPhone steps (W-23, W-24). Release checks AC-R5, AC-R6.

## 0. What I read, and how I label it

| What | Where | Label |
|---|---|---|
| Slice inputs | `/Users/mac/hr-app/docs/slices/201-portal-chrome-push/`: `00-decisions.md` (all), `01-product-brief-v2.md` (all), `01-flowchart.mmd`, `01b-ux-design.md` sections 0c, 4 to 8, `prototype-v4/index.html` (the word table W-1 to W-50 and the screen list), `01c` revision 2 (all), `07` sections 3 and 3b (all), my v1 `02-functional-spec.md` (sections 1 to 17) | proven (read this session) |
| Code | `origin/dev` at **ba9ba4ad86316473dccc0d46723e1261a7473574** after `git -C /Users/mac/hr-app fetch origin dev` on 23 Dec 2026, read with `git show origin/dev:<path>`: `alvoraa_portal/alvoraa_portal/inbox_api.py` (`PARTS` line 74, the twelve `_part_*` builders, `parts()` line 1381, `get_nav_counts()` line 1425), `notices.py` (`NOTICE_DOCTYPES` line 65, `notices_feed` lines 73 to 187), `held_reminders.py` (`_put`, line 288 `frappe.db.set_value` renewal), `hooks.py` (cron at lines 936 to 952), `field_app_portal_bridge.py` lines 84 to 102 (the Desk test), `public/js/ess/portal.js` lines 9265 to 9330 (`NT_SKIP`, `ntWorkOwed`) | proven (that commit only) |
| Names of writers | `grooming._notify` (grooming.py:840), `leaver_report._tell` (:306), `advance_loans._notice` (:1047), `goal_checkins._tell` (:1199), `attendance_waiver.tell` (:290), `announcements._write_rows` (:445), `held_reminders.enqueue_daily` (:40) and `run_company` (:299): names and line numbers only, bodies not read by me | proven (names); behaviour is from `01-product-brief-v2.md` and `01c` |
| What v1 read | `announcements.py`, `field_app_pwa.py`, `held_day.py`, `field_app_limits.py`, `subscription.py`, `frame.html`, `parts/notifications.html`, `parts/org-settings.html`, `access.py` at e6b5af8e. **Not re-read at ba9ba4ad** | proven at e6b5af8e; not re-checked |
| Frappe | Local `hrlocal-bench`, Frappe 16.33.1, as read by security and DevOps (C20 to C26, relay code). **I did not re-read it myself in this revision** | taken from `01c` and `07`; not re-checked by me |
| DTC figures | `00-decisions.md`, "What the count on DTC showed" (read-only count by the coordinator session, 23 Dec) | stakeholder statement; not run by me |
| dev, production, any tenant, any real phone | not touched | **not checked** |

**Cross-module reach.** `alvoraa_portal` (all the new work). `hrms` (read only: Employee, `HR Manager`, `permitted_companies`; the 3 am `employee_documents` writer is read by DevOps only). `frappe` (read only: `Notification Log`, `User.user_type`, `Company`, site config, queue, scheduler, `set_user`). `erpnext`, `alvoraa_goals`, `alvox_compensation`: nothing written. **HRMS domains touched as sources of waiting work or notices:** leaves, attendance, appraisals and goals (check-ins, KPI updates), payroll-adjacent (loans and advances), org structure (joiners, reporting lines, company), grooming (discipline). **No domain's data changes.** Nothing is read except counts and row ownership; no figure is sent.

**Personas.** Employee (frontline, phone first, may share a phone), line manager (approvals, check-in replies, joiners), HR Manager of a company (waive-offs, loans, grooming, check-in "no manager"), Notice Sender (sends HR notices), CXO (all companies; the bell counts kinds, 1 to 5), System Manager (Alvora staff), and **two logins that matter in this version: a portal-only login (Website User) and an office login (can open Desk)**.

## 1. Question the ask

- **The need is real and traced.** Email is muted on production and tenant login domains have no mailbox, so the bell is the only channel, and the bell cannot reach a closed portal (brief v1 §2). She asked for "everything that goes to the bell" twice (22 Dec). **Symptom or cause?** The cause is the closed portal, so a prompt to open it is the right fix.
- **What decision does the push drive?** None by itself. It is a prompt to open Notifications, where the page already lists what needs the person first. The system does not decide anything about a person (section 14.4).
- **What the data says about "everything".** DTC, last 30 days: 6,762 rows for 371 people. **96% of them (6,475) are one 3 am "document expired" job**, 5,782 of them to 10 office logins. At 3 am they are silent by quiet hours; moved to daytime they would push each office login every check. She decided "everything", with that count in front of her, for office logins too. **I record it and add one guard that drops nothing** (one push per person per check). I recommend the 3 am job stays at night and its volume becomes its own ticket (DevOps P4).
- **Automating a good process or chaos?** The held-day reminder renewed every morning until fixed is a nudge on something a person may not be able to fix (DTC: 40% of November held days are people with no reader where they start). It is her decision, and residual risk R8 asks her to accept it in writing. The spec builds it.
- **Success cannot be measured as the brief asks** (brief v2 §8: pushes per person per week by persona) without a per-person history, which security forbids (PRIV-3, 01c section 10). Open decision h3.

## 2. Gap analysis

Cost ladder: already there, configuration, customisation, new code, new DocType, new app. No new app is proposed. "Proven" = read at `origin/dev` ba9ba4ad.

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| 1 | Decide which stored rows would show in the person's bell | `notices_feed` keeps rows with `for_user` = caller and `document_type` in `NOTICE_DOCTYPES` (8 types, `notices.py:65`), drops rows that are not "ours" kind by kind, and gates grooming through `grooming._readable` (`notices.py:73-187`). The filters sit **inside** `notices_feed`; no function a job can call (01c C17) | **Extend**: move those filters into one function that both `notices_feed` and the check call, so the bell and the phone cannot disagree (SEC-17). Not a copy | M |
| 2 | Know a row is new, including the held-day renewal | `held_reminders._put` renews a row **in place** with `frappe.db.set_value(... "read": 0, "creation": now ...)` (`held_reminders.py:288`): no document hook runs (inferred, not tested). Doc events on `Notification Log` would also fire 6,475 times in one night; 15 writers write to it (DevOps count by grep, not read one by one) | **Build new (small)**: one scheduled entry that only queues one job per site (precedent: `held_reminders.enqueue_daily`, queue `long`; cron `*/5` precedent at `hooks.py:952`). Rung rejected: hook (misses the renewal, 6,475 calls), a call in each writer (15, and the next is missed) | M |
| 3 | Know that work waiting rose | `parts(user)` builds the 12 parts the bell counts; `get_nav_counts` calls the same function (`inbox_api.py:1381`, `:1425`). Nothing is stored and no event fires when work arrives. `parts()` uses the **session's** rights in several places (01c C23), so it must be called as the person | **Extend**: call the same `parts()` as each opted-in person (session switched and restored), count only. Rung rejected: a hook at each of 12 places work is made (copies the Inbox's rules 12 times) | M |
| 4 | Push to office logins what lands in their Desk bell | Desk shows every `Notification Log` row for the user (01c C20). Our code already tests "can open Desk" as `User.user_type` is not "Website User", read from the User table (`field_app_portal_bridge.py:91-99`, proven) | **Extend**: use that same test, read at send time. No new field | S |
| 5 | Store a browser address, up to 5 per person | Nothing existing holds a list per person | **Build new: one DocType** (unchanged from v1) | M |
| 6 | Remember per person the last pushed row time and the last work-waiting figure | Nothing existing | **Extend** the same new DocType by fields (DevOps OPS-41), or a place the engineer chooses (security PRIV-3 says per person, not per browser). **No new table.** Which fields: open decision e | S |
| 7 | Per-company switch, off by default | Company custom field with a Company `validate` guard is the repo's pattern (`held_day.py`, per v1) | **Configure**: one Check field (unchanged) | S |
| 8 | Stop-all without a deploy | `frappe.conf` key; nothing for push exists | **Configure** (unchanged); now read at the start of every check, before every batch of 50 sends and between chunks of 200 people counted | S |
| 9 | Fixed notification, tap opens Notifications | `_PORTAL_SERVICE_WORKER` is three lines (`field_app_pwa.py`, v1) | **Extend** that string (unchanged; text now "You have something new") | S |
| 10 | Employee strip and HR card | `panel-notifications`, `org-held-card` pattern (v1) | **New code** (unchanged) | M |
| 11 | Night hint, sign-out removal, leaver removal, rate limit | Same hooks and links as v1 | **Extend / reuse** (unchanged) | S |
| 12 | Quiet hours | Nothing | **New code, small**; now two clocks (the row's creation time and the check's time) | S |
| 13 | Log, "last good send" | v1 plan | **Extend**; grain now one line per check and one per batch (OPS-61); who sees the time is open decision d | S |
| **Dropped, held or not adopted** | | | | |
| 14 | A Notification Log hook (v1 brief option A as the trigger); a per-writer call; per-kind or per-part allow-list; per-person daily cap; per-person per-kind settings screen; digest; pictures or buttons; 7 am catch-up; separate store for work counts; Desk-bell hook | Out in the inputs (brief v2 §10, 07 3b subtract pass, 01c section 10) | **Not adopted** | - |
| 15 | HR "channel failing" line; per-browser "last success" | No words agreed; nothing reads it | **Held / dropped** as in v1 (items 9 and 12) | - |

**Single source of truth.** The bell stays the full record. The shared function (row 1) is the one definition of "would your bell show this"; the check never has its own idea. The subscription table is the only place a browser address lives.

**Totals (13 build rows).** Reuse 1 (rate limit, inside row 11), configure 2, extend 7, new code 3, new DocType 1, new package 1, new app 0. **v1 had 14 rows: the biggest change is rows 1 to 4.**

**Subtract pass on the ladder.** I tried "no new check, use the doc event" (rejected: it misses the renewal), "per-person cap" (rejected: her decision), "store counts per part" (rejected as default: it records a person's role; open decision e).

## 3. Process flow

### 3.1 One check, end to end (in plain words, with every branch)

```mermaid
flowchart TD
  EX["EXAMPLE. Anita Verma packs orders at a made-up distributor. Last week she tapped Turn on for her phone. Today at 11:02 HR sends a notice 'Holiday on Friday'. At 11:03 her monthly goal check-in becomes due. Her phone is locked in her pocket."]
  EX --> T0["Every 5 minutes the scheduler queues ONE check for the site. It only queues. Nothing is sent in the page or in the save that made the row."]
  T0 --> D0{"Stop-all key set, or private key missing?"}
  D0 -- "Yes" --> B0["Check ends. Log line says stopped. Bell holds everything."]
  D0 -- "No" --> D1{"Is anybody in a switched-on company subscribed? (cached flag)"}
  D1 -- "No" --> B1["Check ends. Zero database statements."]
  D1 -- "Yes" --> D2{"Is the site clock 07:00:00 to 20:59:59?"}
  D2 -- "No, it is night" --> B2["No push. Nothing counted. Rows written at night are never pushed later. First check after 07:00 takes a starting count and sends nothing for it."]
  D2 -- "Yes" --> P["For each subscribed person, 200 at a time (stop-all re-read between chunks):"]
  P --> D3{"Login enabled? Active Employee? Every Active Employee record in a company with the switch on? Address on the allow-list and made with the current key?"}
  D3 -- "No" --> B3["Skip this person. Nothing sent. A bad address row is deleted."]
  D3 -- "Yes" --> S1["STORED HALF: unread bell rows made in the last 10 minutes (never older than 30), made between 07:00:00 and 20:59:59, newer than this person's last pushed row, that pass the SHARED 'would your bell show it' test. Office logins: also any row addressed to them (Desk bell)."]
  D3 -- "Yes" --> S2["WORK HALF: count this person's waiting work as the person (session switched, then restored), the same parts() the bell uses, without 'my own requests'. Compare with the stored figure. A fall is stored silently."]
  S1 --> D4{"Anything new from either half?"}
  S2 --> D4
  D4 -- "No" --> B4["No push for this person."]
  D4 -- "Yes, from one or both" --> S3["ONE push for this person, to each of up to 5 browsers. No words in it. Time to live = smaller of 2 hours and the time left before 9 pm. Same size and headers for every kind."]
  S3 --> D5{"What does the push service say?"}
  D5 -- "2xx" --> S4["Counted sent. Phone shows 'Alvora / You have something new'. A second push replaces the first on the lock screen."]
  D5 -- "404 or 410" --> B5["That browser's row is deleted at once."]
  D5 -- "429" --> B6["The sends of THIS check stop. Next check tries again."]
  D5 -- "5xx or timeout" --> B7["One retry after at most 10 s, then counted failed. Never queued again."]
  D5 -- "400, 401, 403" --> B8["Row kept. Counted rejected (our key or request is wrong, not the phone)."]
  S4 --> D6{"Does Anita tap it?"}
  D6 -- "Yes, signed in" --> S5["Portal opens on Notifications. Nothing is marked read by the tap."]
  D6 -- "Yes, signed out" --> S6["Sign in first, then Notifications if the return address survives (v1 item 11)."]
  D6 -- "No" --> B9["Everything stays in the bell. No second push for the same thing."]
  LV["LEAVER or disabled login, or approver role removed after the event"] --> LV2["Not in the check's list, or the count no longer includes the work. No push."]
  OFF["PORTAL-ONLY login and a Desk-only row (for example 'document expired')"] --> OFF2["Never pushed. Same as today: Desk bell only."]
  SH["SHARED PHONE. Anita lends her phone to Ravi."] --> SH2["Same as v1: sign-out removes her push; next person's first load removes it silently; a person who never signs out keeps getting the one fixed line (accepted)."]
```

| Step | Who may act | Who must wait |
|---|---|---|
| Write a bell row (a notice, a mark, a loan step, a held day) | The product's own writers, as today | Nothing waits: the push comes from the next check |
| Work waiting rises | Anyone filing leave, an expense, a shift change, a correction, and so on | The approver is pushed at the next check |
| Turn on | Only the person, on their own browser | HR cannot turn it on for anyone |
| Switch for a company | HR Manager of that company, System Manager, Administrator | Everyone else |
| Stop-all | Alvora staff who can edit site config | HR sees the banner W-40 |
| Turn off | The person | Nobody |

**Worked numbers (DTC, 23 Dec count).**
- 6,475 "document expired" rows written at 3 am: **0 pushes** at 3 am, 0 later (AC-111). The same rows at 11:00: at most one push per opted-in person per check (AC-110).
- One office login with 308 rows in a day: at most one push per check in daytime (AC-112), however many rows.
- 179 people with a held day on a morning: at most 179 pushes, one each (AC-130).
- 290 portal-only logins had 693 Desk-only rows: **0 pushes** (AC-155).

### 3.2 State diagram A: one person's push on one browser

Unchanged in shape from v1. Only the words in the strip changed (v4).

```mermaid
stateDiagram-v2
  [*] --> Hidden: page loads (company switch off, or inside the Alvora phone app)
  [*] --> Unsupported: browser cannot do push
  [*] --> NeedsHomeScreen: iPhone, not added to Home Screen
  [*] --> Blocked: Chrome permission is denied
  [*] --> Asking: switch on, able, no row for me, no Not-now flag
  [*] --> Quiet: switch on, able, no row for me, Not-now flag set for me
  [*] --> On: server says this browser's address is mine
  Asking --> Explaining: Turn on tapped (person). Opens the sheet only
  Quiet --> Explaining: Turn on tapped (person)
  Asking --> Quiet: Not now tapped (person). Page writes flag
  Explaining --> Quiet: Not now tapped (person)
  Explaining --> ChromeBox: Continue tapped (person)
  ChromeBox --> Turning: Allow in Chrome (person)
  ChromeBox --> Blocked: Block in Chrome (person)
  Turning --> On: subscribe accepted. Guard: session user, Active Employee, company switch on, allowed host, at most 5 rows
  Turning --> Failed: subscribe refused or network lost. Nothing stored
  Failed --> Turning: Try again (person)
  Blocked --> On: Check again finds permission allowed, then subscribe accepted
  On --> Quiet: Turn off (person). Row deleted, browser unsubscribed, flag written
  On --> Asking: push service says gone (server deletes row) and person revisits
  On --> Removed: portal sign-out link (person), or next person signs in on this browser
  Removed --> Asking: next sign-in, first load
  On --> Hidden: company switch turned off (rows kept)
  Hidden --> On: company switch turned on again
  On --> Gone: login disabled or Employee not Active (server deletes rows)
  Gone --> [*]
```

| State | Refused in this state, and by what |
|---|---|
| Hidden | Subscribe refused by the server when no Active Employee record sits in a company with the switch on (AC-14). Page draws nothing |
| Unsupported, NeedsHomeScreen | No button exists |
| Blocked | No Turn on button. Server still refuses by the same guards |
| Asking, Quiet | A row cannot exist for me. Only the person's own taps create one (AC-13) |
| Turning | The explain sheet came first (AC-61) |
| On | A second row for the same address moves to the later person (AC-16). A 6th browser replaces the oldest (AC-17). HR cannot read it (AC-20) |
| Removed, Gone | Nothing is sent: no row, or the check refuses (AC-33) |

### 3.3 State diagram B: one check run (replaces v1's "one notice's push")

```mermaid
stateDiagram-v2
  [*] --> Queued: cron entry queues the job (system). One job per site; a second queue while one runs is refused by the job id
  Queued --> Stopped: stop-all set or private key missing (system)
  Queued --> NothingToDo: no subscription in a switched-on company (cached flag). Zero statements
  Queued --> NightSkip: site clock 21:00:00 to 06:59:59 (system). Nothing counted or sent
  Queued --> Checking: daytime and at least one subscriber
  Checking --> Checking: next chunk of 200 people (re-reads stop-all and the clock first)
  Checking --> Sending: a batch of up to 50 pushes is ready
  Sending --> Sending: next batch (re-reads stop-all and the clock)
  Sending --> Stopped: stop-all appears between batches or chunks
  Sending --> NightSkip: clock passes 21:00 between batches
  Sending --> RateLimited: a 429 from the push service (ends this run's sends)
  Sending --> ChannelFailing: 10 or more attempts and no 2xx in the run (stop, one warning line)
  Checking --> RanOutOfTime: 240 s used (leftovers go to the next run)
  Sending --> Done: last batch ends
  Checking --> Done: nobody had anything new
  Stopped --> [*]
  NothingToDo --> [*]
  NightSkip --> [*]
  RateLimited --> [*]
  ChannelFailing --> [*]
  RanOutOfTime --> [*]
  Done --> [*]
```

| State | Refused, and by what | AC |
|---|---|---|
| Queued | A second run of the same site while one is queued or running: refused by the job id with deduplicate. The job takes no arguments | AC-116 |
| Stopped, NightSkip | Terminal. **Not reversible:** nothing is re-queued and there is no 7 am catch-up, for rows or for work | AC-1, AC-4, AC-56, AC-151 |
| NothingToDo | Zero statements | AC-108 |
| Checking | A person failing the send-time checks is skipped. A row older than 30 minutes, created at night, already pushed, already read, or not shown by the bell is never pushed | AC-33, AC-109, AC-115, AC-131, AC-132, AC-156 |
| Sending | One push per person per run, whatever the rows. A bad address is not called | AC-40, AC-110 |
| RateLimited, ChannelFailing, RanOutOfTime | Terminal for this run only; the next run is a fresh run | AC-117, AC-118, AC-51 |

The per-person outcome inside a batch is one of: sent, gone, failed, rejected, skipped for quiet hours, skipped for key id.

## 4. Epic and user stories

**Epic E-201: What reaches a person's bell also reaches their phone, in Chrome, when the portal is closed, without ever showing anything private, and without anyone being pushed who did not choose it or who could not see the item in their own bell.**

Personas: Anita Verma (Employee, frontline, shared Android phone, portal-only login), Ravi Rao (second person on that phone; also a line manager), Meera Shah (HR Manager), Kiran Mehta (an office login: a manager who also opens Desk; made-up), Alvora staff (System Manager), the Notice Sender, a CXO. Sizes follow the YouTrack scale (1, 2, 3, 5, 8). No story is 8. **INVEST check:** the send path of v1 (one story of 5) is now four stories (US-5, US-23, US-24, US-25) because one story of 8 or more failed "small".

| ID | Story | Pts | Prototype screen | Carries | ACs | v1 |
|---|---|---|---|---|---|---|
| US-1 | As **Alvora staff** I want a stop-all switch, built and tested first, so that I can stop every push without a deploy. | 3 | 20 | SEC-1, OPS-8, OPS-24, OPS-49 | AC-1 to AC-6 | kept |
| US-2 | As **Meera (HR Manager)** I want a per-company switch that is off by default, so that nobody in my company can be asked until I allow it. | 3 | 16 | PRIV-1, OPS-16 | AC-7 to AC-11 | kept |
| US-3 | As **the system** I want a closed store of browser addresses (and the small per-person state the check needs) and endpoints that only act for the signed-in person, so that nobody can create, read or remove another person's push. | 5 | none | SEC-6, SEC-8, SEC-9, PRIV-2, PRIV-3, OPS-13, 15, 39, 41, 42, 43 | AC-12 to AC-24, AC-159 | changed |
| US-4 | As **Anita** I want my phone to show one fixed line, "You have something new", and open Notifications when I tap it, so that nothing private is on my lock screen. | 3 | 12, 13, 13b, 14 | SEC-4 (worker half), SEC-5, OPS-9, 30, 45 | AC-25 to AC-30, AC-163 | changed |
| US-5 | As **Anita** I want one check about every 5 minutes that sends me at most one push per check, only while my login, job and company are valid at that moment, so that I am never pushed what I should not get and never flooded. | 5 | 12 | SEC-2, 3, 4 (server half), 7, 15, 20, OPS-25, 26, 36, 52 to 55, 57, 60, 63 | AC-32 to AC-36, AC-38 to AC-44, AC-108 to AC-121 | changed (replaces v1 US-5) |
| US-6 | As **Alvora staff** I want every send result handled and logged without leaking an address or a kind, so that a dead channel is seen and dead rows are removed. | 3 | 18, 19 | SEC-14, 16, PRIV-5, OPS-27, 46 to 48, 61 | AC-45 to AC-52, AC-160 | changed |
| US-7 | As **Anita** I want no notification between 9 pm and 7 am, for any kind, even from a push that waited, and nothing saved up for 7 am, so that work does not follow me home. | 3 | 21 | PRIV-6, OPS-19, 22, 28, 29, 53, 59 | AC-53 to AC-57, AC-111, AC-151, AC-158 | changed |
| US-8 | As **Anita** I want a calm one-strip ask on my Notifications page that explains before Chrome asks, so that I choose with full knowledge. | 5 | 1, 1b, 2, 3, 4, 4b, 5, 6 | PRIV-2, PRIV-8 | AC-58 to AC-67, AC-74 to AC-76, AC-161 | changed (v4 words) |
| US-9 | As **Anita** I want clear states when Chrome is blocked, the browser cannot do it, I am on an iPhone, or my company has it off, so that I know why nothing happens. | 3 | 7, 7b, 8, 8b, 9, 9b, 10, 11 | design decision 6 | AC-68 to AC-73 | kept |
| US-10 | As **Ravi** I want Anita's push removed when she signs out or when I open the portal on her phone, so that I never get her pushes. | 3 | 15 | SEC-11, 12, PRIV-7, 8 | AC-77 to AC-83 | kept |
| US-11 | As **Meera** I want one card in Org Settings with the switch, a head-count (hidden under 5) and, if she agrees, the last notification time, so that I can roll out and watch it without seeing who. | 5 | 16 to 20 | PRIV-4, PRIV-5, OPS-18, 47, 61 | AC-84 to AC-92 | changed (open decision d) |
| US-12 | As **a Notice Sender** I want a line when I send at night, so that I do not think phones were notified. | 2 | 21 | OPS-23 | AC-93 to AC-96 | kept |
| US-13 | As **HR** I want a leaver's or disabled person's push removed, so that a phone does not keep showing items after exit. | 2 | none | SEC-10, PRIV-7 | AC-97 to AC-99 | kept |
| US-14 | As **the engineering team** I want the dependency pinned, the key kept out of git, nginx untouched and the CI tests seen to fail first, so that a bad release is caught before it ships. | 3 | none | SEC-13, OPS-1, 10, 11, 33, 36, 44, 51, 63 | AC-100 to AC-104, AC-162 | changed |
| US-15 | As **Alvora staff** I want the release steps done and written down (key, egress, time zone, restore rules, timed check, real-phone checks), so that nothing silent breaks on dev or a tenant. | 3 | none | OPS-2, 6, 7, 12, 34 to 38, 40, 48, 50, 57, 62 | AC-R1 to AC-R17 | changed |
| **US-23** | As **Anita** I want a push when something new lands in my bell as a saved notice (any of the 8 kinds), including a held day every morning until it is fixed, so that I do not need to open the portal to find out. | 5 | 12, 13 | SEC-2, 15, 17, OPS-52, 53, 58 | AC-122 to AC-132, AC-162 | **new** |
| **US-24** | As **Ravi (a line manager) or Meera (HR)** I want a push when work waiting for me rises (11 parts), counted as me at that moment, so that an approval is not left for days. | 5 | 13b | SEC-19, OPS-56 | AC-133 to AC-151, AC-158 | **new** |
| **US-25** | As **Kiran (an office login)** I want a push for what lands in my Desk bell, so that "everything in the bell" is true for me too. | 3 | 13b | SEC-17 (Desk half), SEC-18, OPS-63 (8) | AC-152 to AC-154 | **new** |
| **Must-not stories** | | | | | | |
| US-16 | As **an HR user, manager or Notice Sender** I must **not** learn who turned push on or off, any count under 5, or whether a push reached a named person, so that nobody is judged for a choice. | 2 | 17, 18 | PRIV-4, 5, SEC-9 | AC-20, AC-87, AC-91, AC-92, AC-160 | changed |
| US-17 | As **Ravi** I must **not** see Anita's items, name or push status after she leaves the phone, so that her private items stay hers. | 2 | 14, 15 | SEC-5, 12 | AC-80, AC-105 | kept |
| US-18 | As **anyone looking at a locked phone** I must **not** see a name, pay, leave reason, approval, title, sender **or the kind**, so that the screen stays safe. | 1 | 12 | SEC-4, decision 8 | AC-32, AC-106, AC-120 | changed |
| US-19 | As **Meera of company B** I must **not** change or read company A's switch or count, so that each company is its own. | 1 | 16 | PRIV-1, 4 | AC-8, AC-86 | kept |
| **US-20** | As **Anita (a portal-only login)** I must **not** be pushed for an office-only row, so that I am never told about something my own bell does not show. | 2 | none | SEC-17, 18 | AC-155 | **new** |
| **US-21** | As **a manager whose approver role was removed** I must **not** be pushed for work I can no longer act on, so that a push never points at something I cannot see. | 2 | none | SEC-19 | AC-148 | **new** |
| **US-22** | As **a person who may not read a grooming mark** I must **not** be told one exists, so that a push never reveals a hidden row. | 1 | none | SEC-17 | AC-156, AC-157 | **new** |

**Total: 25 stories, 75 points** (3+3+5+3+5+3+3+5+3+3+5+2+2+3+3+5+5+3+2+2+1+1+2+2+1 = 75). v1: 19 stories, 55 points. Order of build: US-1 first (it is the rollback), then US-3, US-2, US-4, then US-5 (the check) with US-23, US-24 and US-25 behind it, then the screens.

### YouTrack-ready table (do not create the issues; that is your call)

| Summary | Description | Persona | Pts | Linked ACs | Linked requirements |
|---|---|---|---|---|---|
| Push: stop-all switch | Config key read at start of every check, before every batch of 50, between chunks of 200; zero calls when set or key missing | Alvora staff | 3 | AC-1..6 | SEC-1, OPS-8, OPS-24 |
| Push: company switch | Company check field, default off, guarded like held-day switches | HR Manager | 3 | AC-7..11 | PRIV-1, OPS-16 |
| Push: store, state and endpoints | Closed DocType; per-person state; state, subscribe, unsubscribe; session user only | System | 5 | AC-12..24, 159 | SEC-6/8/9, PRIV-2/3, OPS-13/15/39/41-43 |
| Push: service worker | Fixed title and text "You have something new", one tag, one tap path, no cache | Employee | 3 | AC-25..30, 163 | SEC-4/5, OPS-9/30/45 |
| Push: the check | One job per site every ~5 min; one push per person per check; baseline; look-back; commit-lag guard | Employee | 5 | AC-32..36, 38..44, 108..121 | SEC-2/3/4/7/15/20, OPS-25/26/52-55/57/60/63 |
| Push: results and log | 404/410 delete; retries; per-check and per-batch lines; no kind in any record | Alvora staff | 3 | AC-45..52, 160 | SEC-14/16, PRIV-5, OPS-27/46-48/61 |
| Push: quiet hours and lifetime | Two clocks; TTL cap; no catch-up for rows or work | Employee | 3 | AC-53..57, 111, 151, 158 | PRIV-6, OPS-19/22/28/29/53/59 |
| Push: ask strip, On, Off, Not now | One strip, explain sheet first, 62 px, v4 words | Employee | 5 | AC-58..67, 74..76, 161 | PRIV-2/8 |
| Push: blocked, unsupported, iPhone, off, in-app | Five no-ask states | Employee | 3 | AC-68..73 | design |
| Push: sign-out and next-person clean-up | Two sign-out links; first-load clean-up | Employee | 3 | AC-77..83 | SEC-11/12, PRIV-7/8 |
| Push: HR card | Switch, count (hidden under 5), stop-all banner; last time per decision d | HR Manager | 5 | AC-84..92 | PRIV-4/5, OPS-18/47/61 |
| Push: night hint when sending | W-41, W-42 in Send a notice | Notice Sender | 2 | AC-93..96 | OPS-23 |
| Push: leaver and disabled login | Delete rows on disable or leave | HR | 2 | AC-97..99 | SEC-10, PRIV-7 |
| Push: build guards | Pin, key guard, nginx untouched, CI tests | Engineer | 3 | AC-100..104, 162 | SEC-13, OPS-1/10/11/33/36/44/51/63 |
| Push: release steps | Key, egress, tz, restore lines, timed check, real-phone checks | Alvora staff | 3 | AC-R1..R17 | OPS-2/6/7/12/34-38/40/48/50/57/62 |
| Push: stored half (8 kinds, held day) | One shared "would your bell show this" test; every morning for a held day | Employee | 5 | AC-122..132, 162 | SEC-2/15/17, OPS-52/53/58 |
| Push: work waiting (11 parts) | Count as the person; push on a rise; no night catch-up | Manager, HR | 5 | AC-133..151, 158 | SEC-19, OPS-56 |
| Push: Desk half for office logins | `user_type` not Website User, read at send | Office login | 3 | AC-152..154 | SEC-17/18, OPS-63 |
| Push: must-nots (7) | HR cannot learn who; Ravi cannot see Anita's; lock screen safe incl. kind; company B walled; portal-only never Desk-only; no push after losing the right; hidden row never pushes | HR, Employee, Manager | 11 | AC-8, 20, 80, 86, 87, 91, 92, 105, 106, 120, 148, 155..157, 160 | PRIV-1/4/5, SEC-4/5/9/12/17/18/19 |

## 5. Data model

**Rung: one new DocType (unchanged), two Company custom fields (unchanged), a few more fields. No new table.** Every name (the DocType, its fields, the Company fields, the stop-all key, the endpoints, the scheduled entry, the shared function) is **"name to be chosen by the engineer"**; I typed none I had not read. The repo rule: a new DocType needs an `en.csv` row and a classification in `subscription.py` (v1 read `subscription.py`; CI gates: lint brand check and `test_invoicing`).

### 5.1 New DocType: one browser address (working name "push subscription")

| Field (purpose) | Type | Mandatory | Why no existing field can carry it | Source |
|---|---|---|---|---|
| Login (the person) | Link to `User` | yes | A person has up to 5 browsers; `User` holds one value per field | PRIV-3 |
| Address | long text, unique | yes | Does not exist anywhere. A bearer capability (01c C16), so no role may read it | SEC-6 |
| Key id (a few characters of a hash of the public key; not secret) | short text | yes | Production rows restored on dev, and old rows after a rotation, are never sent to | OPS-39, PRIV-3 (rev 2 includes it; this closes v1's conflict) |
| The two browser keys | text, text | **only if the chosen library cannot send an empty push without them** | Not needed if the push carries no body (inferred, not tested) | PRIV-3 |
| Created time | standard creation time | automatic | Needed to drop the oldest of 5 | SEC-6 |

**Not stored, on purpose:** browser name, user agent, IP, device name, per-row last success, delivery history, read receipt, any notice text. **Also never stored (rev 2):** which kind was pushed, a count per kind or per part (unless open decision e picks it), a row name or document name, a list of what was pushed to whom (01c section 2).
**Settings of the DocType (checkable):** no role permission rows (no Desk list, report, export or REST read for any role), change tracking off, not in global search, hard delete only (no `Deleted Document` copy), in `en.csv` and `subscription.py`.

### 5.2 Per-person state the check needs (new in v2)

| Item | Type | Why | Holds | Source |
|---|---|---|---|---|
| Last pushed row time | datetime | Stops a row being pushed twice across checks and stops a restore or flush pushing old rows | Time only. An empty value means "nothing yet": the first check for a new subscriber sets it to now and pushes nothing for old rows | OPS-41, OPS-53 (f) |
| Last work-waiting figure | **one whole number** (security) **or a small set, one number per part** (DevOps) | To push only when work rises, and never on a flush | **Open decision e.** Meanwhile: one whole number (security's PRIV-3), the fail-closed choice | OPS-41, OPS-56, PRIV-3 |
| Last checked time (optional) | datetime | Security allows at most one | A time only | PRIV-3 |

**Where it lives is the engineer's choice:** security says per person, not per browser (PRIV-3); DevOps puts the two fields on the subscription row (OPS-41). Either is acceptable if the value is the same for every browser of that person and goes when the person's last row goes (AC-159). Why no existing field: nothing else holds a value per person that is deleted with the push address.

### 5.3 Two custom fields on `Company` (unchanged from v1)

| Field | Type | Default | Why | Source |
|---|---|---|---|---|
| Push switch | Check | 0 | Per company, off by default; HR Settings is site-wide | PRIV-1, OPS-16 |
| Last good send | Datetime, read-only | empty | One time per company (OPS-47). **Who may see it: open decision d. The field is still needed, because the 24-hour dead-channel signal reads it** | decision 10 |

Same method and guard as the held-day fields (v1). Written with a direct update (no save, no guard). Risk (01c W2): that write may clear a Company cache or fire a hook; sends are now far more frequent, so the engineer checks the cost (OPS-61 limits the write to once per 30 minutes).

### 5.4 What the check reads (no new fields)

| Read | Fields (read in code) | Use |
|---|---|---|
| `Notification Log` | `for_user`, `document_type`, `type`, `read`, `creation`, `subject`, `document_name` (as `notices_feed` reads them, `notices.py:111-115`) | Which rows are new and unread. **`creation`, not `modified`:** the held-day renewal sets `read` to 0 and `creation` to now (`held_reminders.py:288`) |
| `User` | `enabled`, `user_type` (`field_app_portal_bridge.py:91-99`) | Login enabled; "can open Desk" = `user_type` is not "Website User" |
| `Employee` | status, company (v1 AC-33 rule) | Active, and which company's switch applies |
| The 12 parts | `inbox_api.parts()` | The work-waiting figure, as the person |

### 5.5 Site config and browser storage (unchanged)

Private key, public key, contact for the key (`sub`), stop-all key: site or common config only, never the database, a job argument, a log or a reply (SEC-13, OPS-36). Stop-all placement: one key in the shared config for the whole environment (DevOps OPS-24) or one per site: v1 item 2, still open. "Not now" flag: browser only, named by a one-way hash of the login (PRIV-8).

## 6. Permission and visibility matrix

Roles read in code: `Notice Sender` (`announcements.py`), `HR Manager`, `System Manager`, `Administrator`. HR User is inside `HR_ROLES` in `access.py` for reading `permitted_companies`, but `_may_change_settings` refuses it (v1 reading at e6b5af8e).

| Who | Subscription table and per-person state | Company push switch | HR card: count | HR card: last good send | Stop-all key | Own subscribe / unsubscribe / state | Receives a push for |
|---|---|---|---|---|---|---|---|
| Employee (portal-only login) | no read, list or export | cannot change | no | no | no | own browser only | the 8 saved kinds addressed to them and shown by their bell; their waiting work |
| Line manager | same as Employee | no | no | no | no | same | same, plus their approvals and check-in replies |
| HR User | none | cannot change; sees no push card | no | no | no | as Employee | as Employee |
| HR Manager | **none**, although HR Manager reads most HR data | own companies only | own companies, only 5 or more | **no (default, open decision d)** | no | as Employee | as Employee, plus loan reminders, waive-off, check-in "no manager" |
| System Manager | none through Desk, list or REST. **Can read addresses by System Console SQL (01c C10, R2)** | all companies | all companies | **yes (default)** | no (site config) | as Employee | office login: also Desk rows |
| Administrator | same as System Manager | all | all | yes | no | as Employee | same |
| Office login (any role, `user_type` not Website User) | none | per role | per role | per role | no | as Employee | **everything in the portal list above, and every row in their Desk bell** (assignments, shares, mentions, energy points included: 01c section 8 item 8) |
| CXO | none | per role | per role | per role | no | as Employee | their parts (the bell counts kinds, 1 to 5; open decision e) |
| Notice Sender | none | no | no | no | no | as Employee | as Employee. Gets no per-notice push count; `my_sent_notices` stays the bell count |
| Guest | none | none | none | none | none | refused on every push endpoint | nothing |
| The check itself (system) | reads and deletes rows | no | no | writes it | reads it | no | decides per person at send time |

**Row-level rules.** Own record only (login = session user). HR scope is `permitted_companies`. **The recipient is never chosen by an argument:** the check reads the subscription table and the person's own bell rows (`for_user`) and own count.

### Negative cases, stated

| Who | Must not |
|---|---|
| Any HR user, manager, Notice Sender | See who turned push on or off; a count under 5 (the server returns no number); whether a named person has push on; a per-notice push count |
| HR Manager (default) | See the "last good send" time (D-1) |
| HR Manager of company B | Read or change company A's switch or count |
| Ravi on Anita's browser | See Anita's name, login, or push status; read her items by tapping |
| A guest | Call any push endpoint |
| Anyone with a locked phone in view | See anything but "Alvora" and "You have something new", **and so not the kind** (Chrome adds the site address: R4) |
| Google, Apple, other push services | See any words or the kind: same size, headers and tag for every kind |
| A portal-only login | Receive a push for a Desk-only row |
| Anyone | Receive a push for a row their own Notices page hides (a grooming row they may not read) |
| A person who lost the right to act | Receive a push for work they can no longer see |
| Error Log, job records, log files, the send log | Hold an address, key, login, name, text, **document type, row name, or a count per kind or part** |
| A server operator reading job arguments | Find any argument (the check takes none) |

## 7. Acceptance criteria

**How to read.** "Captured request" = the test replaces the outgoing HTTP call and records what would have gone out. "Pinned clock" = the test sets Frappe's site time. "Check" = one run of the job of section 3.3. "Bench test" = a Python test on a fresh site built the way CI builds one. "Dev test" = on dev.alvoraa.co with made-up people (Anita Verma, Ravi Rao, Meera Shah, Kiran Mehta) in two made-up companies "Test Co A" and "Test Co B". **Anita is a portal-only login; Kiran is an office login.** UI tests start at **`/hrms-employee`** (the portal, not Desk). Every AC must be seen to **fail first** before it counts (OPS-51). The column **v1** says: kept (same as v1), changed (reworded or re-traced), new. **[D x]** points to an open decision in section 15 and gives the default that holds if she says nothing.

**Common checks for every "kind" and "part" AC below (AC-122 to AC-143)**: the test (a) uses a made-up row or item whose text is "Salary 50000 for Anita Verma" where text exists, (b) asserts **one** captured request for the person, (c) asserts the request body is empty (or the one fixed constant under v1 item 1) and the headers are those of AC-120, (d) asserts nothing about the kind is in the request, the job record or the log (AC-50), and (e) for the stored half, asserts the row is on Anita's Notifications page.

### A. Stop-all and the key (US-1)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-1 | **Given** a company with the switch on, Anita subscribed, and the stop-all key set. **When** one row of each pushing source exists for her (an HR notice row, a held-day row, a rise in work waiting) and a check runs. **Then** the captured request list is empty, her bell rows exist, and nothing failed. | Bench test. Written and passing before any other push code merges (SEC-1) | changed |
| AC-2 | **Given** the same set-up with the key unset. **Then** exactly one captured request exists (this proves AC-1 did not pass by accident). | Bench test | kept |
| AC-3 | **Given** the private key is missing, or site config cannot be read. **When** a check runs. **Then** zero requests, one log line says push is off (no key value in it). | Bench test; repeat with the key removed | kept |
| AC-4 | **Given** 120 subscribed people (3 batches of 50) and 600 people to count (3 chunks of 200). **When** stop-all is set after batch 1 ends, and, in a second run, after chunk 1. **Then** batches 2 and 3 send 0, chunks 2 and 3 count nobody, and the log says stopped. | Bench test with a fake sender | changed |
| AC-5 | **Given** stop-all is set. **Then** the subscription table row count is unchanged, Anita's strip still reads W-8 "On for this phone, for Anita", and Meera's HR card shows W-40 above the checkbox, which stays usable. | Bench test + dev test: portal → sidebar **Org Settings** | kept |
| AC-6 | **Given** dev with stop-all set by hand. **Then** the seconds between setting it and the first check or batch that sends 0 are measured and written in `07` §5. | Release check, dev | kept |

### B. Company switch (US-2)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-7 | **Given** a new company, and an existing company after migrate. **Then** the push switch is 0 on both. | Bench test | kept |
| AC-8 | **Given** Meera is HR Manager of Test Co B only. **When** she saves Test Co A's push switch by REST. **Then** refused. Also refused for an HR User. Allowed for HR Manager of Test Co A, System Manager, Administrator. | Bench test (PRIV-1) | kept |
| AC-9 | **Given** Test Co A switch on, then turned off. **When** the next check runs with a fresh row and a work rise for Anita. **Then** zero requests (no stale cached switch). | Bench test | changed |
| AC-10 | **Given** Anita subscribed, the switch turned off then on. **Then** her row was never deleted and the next new item reaches her (W-34's promise). | Bench test | kept |
| AC-11 | **Given** Test Co A switch off. **When** Anita's page calls subscribe. **Then** refused and no row exists. | Bench test | kept |

### C. Store and endpoints (US-3)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-12 | **Given** a guest, or a GET. **When** any push call (state, subscribe, unsubscribe, HR read, HR save) is made. **Then** refused. | Bench test of each endpoint | kept |
| AC-13 | **Given** Ravi signed in. **When** he calls subscribe with Anita's login or employee id in the body. **Then** the new row is Ravi's; the value sent is ignored or refused. | Bench test | kept |
| AC-14 | **Given** a person with no Active Employee record, or only in a company with the switch off. **When** subscribe is called. **Then** refused, no row. | Bench test | kept |
| AC-15 | **Given** an address that is `http://`, an IP address, has a port, has a user and password, is longer than the limit, or is on a host not on the allow-list (for example `https://127.0.0.1/x`, `https://example.com/x`). **Then** refused. The allow-list hosts are read from the first real dev rows (OPS-34: do not trust a recalled list). | Bench test | kept |
| AC-16 | **Given** Anita holds address X. **When** Ravi subscribes with X. **Then** the row is Ravi's and Anita has 0 rows for X. | Bench test | kept |
| AC-17 | **Given** Anita holds 5 rows. **When** a 6th browser subscribes. **Then** she has 5 and the oldest by created time is gone. | Bench test | kept |
| AC-18 | **Given** unsubscribe for an address that exists, and for one that does not. **Then** the two answers are identical and name nobody. After the delete, `Deleted Document` has no row for this DocType. | Bench test | kept |
| AC-19 | **Given** Ravi signed in and Anita's address. **When** state is called with it. **Then** the answer is only "not mine". For Ravi's own address: "mine" with Ravi's own first name, the switch answer and the public key. | Bench test | kept |
| AC-20 | **Given** an HR Manager and a System Manager (not Administrator). **When** each lists the table by `frappe.get_list`, `/api/resource/<table>`, a report or an export. **Then** refused or empty. After subscribe and re-subscribe, `Version` has 0 rows for it. | Bench test (SEC-9) | kept |
| AC-21 | **Given** the DocType and the per-person state. **Then** a test lists the fields and **fails on any field outside the agreed list**: login, address, key id, created time, the two browser keys only if needed, last pushed row time, the work-waiting figure as chosen in [D e], and at most one last-checked time. No kind, no per-part count (unless [D e] picks it), no row or document name, no user agent. | Bench test (PRIV-3). **v1 conflict closed: the key id is in the list** | changed |
| AC-22 | **Given** Anita calls subscribe or unsubscribe 11 times in an hour. **Then** the 11th gets the existing "Too many tries" refusal. **10 is OPS-43's estimate [ASSUMPTION].** | Bench test; limit pinned like other endpoints | kept |
| AC-23 | **Given** the new DocType. **Then** the lint brand check (an `en.csv` row) and `test_invoicing` (classification in `subscription.py`) pass. | Run both explicitly before any push | kept |
| AC-24 | **Given** a signed-in person. **When** state is called. **Then** the public key comes back. For a guest nothing. On a second tenant of the same environment the key is identical (OPS-7). | Bench test + dev test with two test tenants | kept |

### D. The service worker (US-4)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-25 | **Given** the text `portal_service_worker` returns. **Then** it holds a push handler that shows title **W-27 "Alvora"** and text **W-28 "You have something new"** from constants, **one** fixed tag, `renotify` not on, a click handler with one constant same-origin path, no use of the push event's data and no `caches` use. Response headers are still `Service-Worker-Allowed` for `/hrms-employee` and `Cache-Control: no-cache, no-store, must-revalidate`. **Break it** (show the data), watch this fail, restore. | Bench test: fetch the route, assert text and headers (OPS-45) | changed |
| AC-26 | **Given** a registered worker. **When** a push arrives with an empty body, and when one arrives with the body "Salary 50000 for Anita Verma". **Then** each shows exactly one notification reading "Alvora / You have something new", and never none (Chrome would show its own generic line). | Dev test, real Chrome on Android: send from a dev shell | changed |
| AC-27 | **Given** the notification. **When** Anita taps it with the portal open, and when closed. **Then** the open tab is focused, or a new one opens, on `/hrms-employee#notifications`. No query string, no id, no login in the address. **The same for every kind and for work waiting.** | Dev test; static check the target is a constant | changed |
| AC-28 | **Given** three pushes in a row (any kinds). **Then** one tray entry shows (same tag), and the second does not buzz again while the first is shown. | Dev test, real phone | changed |
| AC-29 | **Given** the `/checkin` worker. **Then** it is unchanged and holds no push code. | Static check in the diff | kept |
| AC-30 | **Given** a phone that already runs the old worker. **When** it opens `/hrms-employee` after the release. **Then** the new worker is active within that visit, the portal loads, nothing is cached. **Kill criterion 5 if not.** | Dev test, real Chrome | kept |

### E. The check: send path (US-5)

**Withdrawn from v1: AC-31** ("a row of another `document_type` gives zero requests") is false now; replaced by AC-122 to AC-143 and AC-155 to AC-157. **AC-37** (a job per notice name) is replaced by AC-116.

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-32 | **Given** a row or item whose text is "Salary 50000 for Anita Verma" and, in separate runs, a loan sentence and a grooming mark text. **When** the check pushes for each. **Then** the captured body is empty (or the one fixed constant) and contains none of those words or her login. | Bench test (SEC-4) | changed |
| AC-33 | **Given** a subscribed person. **When** (a) the login is disabled with `db.set_value` (no hook runs); (b) the Employee is set to Left; (c) the company switch is off; (d) the person has two Active Employee records in companies with different switches. **Then** zero requests in each. **Rule for every row and for work waiting: every Active Employee record of the login must be in a company with the switch on; otherwise no push** (fail-closed; v1 item 16 now applies to all kinds). | Bench test (SEC-3; filter `status = "Active"`) | changed |
| AC-34 | **Given** a row, or a rise in work, that two checks in a row both see (the second within the look-back, or a re-run of the same check). **Then** each person has exactly one captured request for it. For HR notices: a notice send stopped after one chunk and resumed still gives one push per person per notice. | Bench test (SEC-15) | changed |
| AC-35 | **Given** "Send now" to 3 people (the in-request path). **Then** no outgoing call ran inside the request, and nothing was queued by the notice: the push comes from the next check. | Bench test (SEC-15) | changed |
| AC-36 | **Given** the scheduler cannot queue the check, or the check fails part way. **Then** every notice stays Sent, bell rows are kept, and no "Notice send stopped" error is logged for any notice. | Bench test | changed |
| AC-38 | **Given** 120 subscribed people with something new. **Then** pushes go in batches of at most 50, serial, the job timeout is 300 s, connect 3 s, read 5 s, read from the call arguments. | Bench test | changed |
| AC-39 | **Given** a row with a key id that differs from the current key's. **Then** no call, row kept; counted "skipped for key id". | Bench test (OPS-39) | kept |
| AC-40 | **Given** a row written straight into the table with a host not on the allow-list. **Then** no call and the row is gone; allowed rows are called with redirects off. | Bench test (SEC-7) | kept |
| AC-41 | **Given** a notice that ends Not sent, Cancelled or Failed. **Then** no bell row exists for it and no push (a notice that never reached Sent is never pushed). | Bench test | changed |
| AC-42 | **Given** a subscribed person who is not in a notice's audience. **Then** zero requests for her (no row has her name). | Bench test | kept |
| AC-43 | **Given** Anita with 3 browsers. **Then** 3 requests, and she counts as 1 person in the totals. | Bench test | kept |
| AC-44 | **Given** the sender holds a subscription. **Then** the sender gets no push for their own notice (the audience never includes the sender). | Bench test | kept |
| AC-108 | **Given** a site with no subscription in a switched-on company. **When** the check runs. **Then** it ends at once and a statement counter reads **0**. | Bench test (OPS-52, OPS-63 (1)) | new |
| AC-109 | **Given** Anita's bell holds 12 unread rows from yesterday and 3 waiting items, and (a) the cache is flushed, (b) the site is restored from a backup, (c) she subscribes just now. **When** the next check runs. **Then** **no push to anyone for those old rows or counts**; the stored starting values are set; the next new item pushes once. | Bench test (OPS-53 (f), OPS-56 (4), OPS-63 (6)) | new |
| AC-110 | **Given** 300 new rows for one person within one minute, **and** 6,475 rows written at 11:00 in one transaction for 300 people (the DTC shape), **and** Ravi with 40 reports filing 40 requests at once. **When** the check runs. **Then** each person has **at most one** captured request in that check (two in the run if one was already in flight). | Bench test (SEC-20, OPS-54, OPS-60) | new |
| AC-111 | **Given** 6,475 rows for 300 people written at 03:00 (pinned clock). **When** checks run at 03:05, at 06:55, at 07:00 and at 07:05 and every five minutes to 11:00. **Then** **0 pushes for those rows, ever**, and the rows were read in at most 3 statements. | Bench test (PRIV-6, OPS-54) | new |
| AC-112 | **Given** Kiran (an office login) gets 308 rows in one day (DTC's heaviest day). **Then** in daytime he gets **at most one push per check**, and no row is refused for being the 6th or the 308th. | Bench test over a pinned day | new |
| AC-113 | **Given** Anita gets one new row in each of 20 separate checks in one day. **Then** she gets 20 pushes. **No count per person per day exists anywhere in the code** (her decision: no daily limit). | Bench test; a grep at review for any per-day counter | new |
| AC-114 | **Given** a writer inserts a row at 07:00:10 and commits it at 07:01:40 (a chunk of 200). **When** a check runs at 07:00:30 and the next at 07:05. **Then** the row is pushed exactly once, at the second check. | Bench test (OPS-53 (c), OPS-63 (5)) | new |
| AC-115 | **Given** the scheduler stopped for 2 hours (or a deploy), and 40 unread rows made in that time. **When** it restarts. **Then** only rows made in the last 30 minutes can be pushed; the older ones never are. | Bench test (OPS-53 (b)) | new |
| AC-116 | **Given** a check is queued twice, or queued while one is running. **Then** one job runs. The job takes **no arguments**, read back from the queue. | Bench test (OPS-25; replaces v1 AC-37) | new |
| AC-117 | **Given** a check that has used 240 s. **Then** it stops itself, logs "ran out of time", and the people left are handled by the next run. | Bench test with a fake clock | new |
| AC-118 | **Given** the push service answers 429 in a batch. **Then** the sends of this run stop (no wait); the next run tries again. | Bench test (OPS-27, OPS-60 (2)) | new |
| AC-119 | **[D a]** **Given** a row written at 11:00:00 (any kind, including an HR notice sent with "Send now") and a subscribed, valid Anita. **Then** her request is sent **no later than 11:08:00** (dev: no later than 11:05:30). **If she asks for an instant push for HR notices, one more AC is added for the extra queue call (the same job id, so it cannot double).** | Bench test with the scheduler tick; dev test measures and writes the real number | new |
| AC-120 | **Given** one row of each of the 8 kinds, one Desk-only row and one rise in work waiting. **Then** the captured requests are **identical apart from the address and the TTL**: same body, same size, same Urgency, same Topic (if used), same tag. TTL depends only on the clock. | Bench test (SEC-4) | new |
| AC-121 | **[D b]** *Only if she adopts the 10-minute gap.* **Given** rows for Anita at minute 0 and minute 3. **Then** one request at minute 0 and one at minute 10; no row is left without a push unless quiet hours began. **If not adopted: not built; AC-110 still holds.** | Bench test | new |

### F. Results, log, last good send (US-6)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-45 | **Given** the fake push service answers 404, then 410. **Then** the row is permanently deleted at once (no `Deleted Document`). | Bench test (OPS-27) | kept |
| AC-46 | **Given** answers 429 with Retry-After 30, 503, and a timeout. **Then** 429 ends the run's sends (AC-118); 503 and timeout get one retry after min(Retry-After, 10 s), then are counted failed, never queued again, no 7 am catch-up. | Bench test, fake clock | changed |
| AC-47 | **Given** answers 400, 401, 403. **Then** the row is **kept** and counted rejected. | Bench test | kept |
| AC-48 | **[D d]** **Given** the default (the time is for System Manager only): a push accepted (2xx) for anyone in a company moves that company's last good send to now, written at most once per 30 minutes. **If she instead keeps the time on the HR card**, the floor is the DevOps rule: it moves only when 5 or more distinct people of that company had a 2xx in one check (and residual risk R3b is accepted in writing). | Bench test | changed |
| AC-49 | **Given** a check that looked at anybody. **Then** one log line per check and one per batch exist with time, company count, people checked, pushed (stored / work / both), skipped for quiet hours, skipped for key id, gone, failed, rejected, 2xx count, seconds, and "stopped" or "ran out of time". **No** login, address, text, document type, row name, or count by kind or part. A check that looked at nobody writes **no** line. On the local bench and again on dev the line is read back from where it is written (an `.info()` line that is dropped does not count: 01c C9). | Bench test + dev test (SEC-14, SEC-16, OPS-61) | changed |
| AC-50 | **Given** an error forced inside the send while the code holds a known fake address, a made-up key and a grooming row. **Then** `Error Log`, the job record (arguments and result) and the log line contain neither the address nor the key, nor the text, nor the login, nor the strings "Grooming", "Employee Advance" or the row name. **Break it** (log the full traceback), watch it fail, restore. | Bench test (SEC-14) | changed |
| AC-51 | **Given** a run with 10 or more attempts and zero 2xx. **Then** the run stops sending and one warning line "channel failing" is written (no address, text or login). | Bench test (OPS-47, OPS-60 (3)) | changed |
| AC-52 | **[v1 item 12, waiting]** The HR line for "subscriptions exist, a send was attempted in the last 24 hours, no 2xx for 24 hours" is **not built** until words are agreed. | Not a test | kept |

### G. Quiet hours and lifetime (US-7)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-53 | **Given** a pinned clock and a row made at, and a check run at, 06:59:59, 07:00:00, 20:59:59 and 21:00:00 site time (each for **the row's creation time and the check's time**). **Then** a push is possible only when **both** times are from 07:00:00 to 20:59:59. | Bench test (OPS-59, OPS-63 (3)) | changed |
| AC-54 | **Given** a row made at 20:55 and a check run at 21:01 (or a row at 20:58 swept at 21:03). **Then** zero sends, counted skipped for quiet hours. | Bench test | changed |
| AC-55 | **Given** a send at 20:50. **Then** the captured time-to-live is 600 seconds or less. A send at 12:00: 7200 seconds **[v1 item 7: the 2 hours is an estimate]**. A value that rounds to 0 sends nothing. | Bench test | kept |
| AC-56 | **Given** any kind of row made at 21:05, and a rise in work at 21:05. **When** the clock reaches 07:00 and every check runs until 11:00. **Then** no push has ever been sent for them. | Bench test (design decision 2) | changed |
| AC-57 | **Given** a site whose time zone is another zone. **Then** quiet hours follow that site's setting (Frappe's site time), not the container clock. | Bench test with a changed System Settings zone | kept |

### H. The employee strip (US-8)

Navigation: sign in to **`/hrms-employee`** as Anita on a 360 x 740 window, then **bell, or sidebar Notifications, or Home → Notices card → See all**. Words are the ids in section 11 (v4).

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-58 | **Given** Test Co A switch on, Chrome able, no row for Anita, no Not-now flag. **When** she opens Notifications. **Then** one strip shows W-1 "Get notifications on this phone", buttons W-6 "Not now" then W-5 "Turn on" (primary last). | Dev test, Android Chrome; browser test locally | changed |
| AC-59 | **Given** the same state. **When** Anita loads the portal, signs in and lands on Home. **Then** no strip and no Chrome box; the page never calls Chrome's permission box before Continue. | Browser test | kept |
| AC-60 | **Given** any strip state at 360 x 740. **Then** the strip is 74 px or less tall (prototype v4: 62 px = 8.4%; off line 52 px). Buttons 44 px or taller; text 12 px or larger. | Browser test, light and dark | kept |
| AC-61 | **When** Anita taps **Turn on**. **Then** a bottom sheet opens: title W-43 "Get notifications on this phone?", lines W-2, W-3, W-4, buttons **Not now** (W-6) and **Continue** (W-44). Chrome's box has not opened. | Browser test | changed |
| AC-62 | **When** she taps **Continue**, then **Allow** in Chrome. **Then** the button reads W-7, then the strip reads W-8 "On for this phone, for Anita" with W-12; toast W-25 "Notifications are on for this phone."; one row exists. Three taps after the page opens. | Dev test | kept |
| AC-63 | **When** she taps the On strip. **Then** a sheet shows W-8, W-9, W-10, W-12, buttons **Turn off** (W-11) and **Close** (W-46). | Browser test | kept |
| AC-64 | **When** she taps **Turn off**. **Then**, with no confirm, the row is gone, the browser is unsubscribed, the strip becomes W-13 "Notifications on this phone are off" with **Turn on** (W-14), toast W-26. | Browser test | changed |
| AC-65 | **When** she taps **Not now** or Turn off. **Then** the quiet line shows and stays after a reload. The flag is stored under a one-way hash of the login. **When** Ravi signs in on that browser. **Then** he sees the full ask strip. | Browser test; storage inspected | kept |
| AC-66 | **Given** Anita allows in Chrome but the save is refused or the network drops. **Then** the strip reads W-15 with **Try again** (W-16); no row exists. | Browser test with the call blocked | kept |
| AC-67 | **When** she taps **Turn on** on the quiet line. **Then** the explain sheet (W-43) opens first, never Chrome's box. | Browser test | kept |
| AC-74 | **Given** the strip and the sheets. **Then** the card is a labelled section; the status line announces W-25 (`role="status"`); focus moves to the new heading after Turn on and to the quiet line's button after Turn off or Not now; state is never colour alone. The strip's accessible label "Notifications on this phone" is **not in the agreed table** (v1 item 14). | Browser test; real TalkBack and keyboard pass = AC-R13 | kept |
| AC-75 | **Given** Anita is On but her row was deleted (the push service said gone). **When** she next opens Notifications. **Then** the dead subscription is dropped and she sees the ask strip (W-1) again (**v1 item 14: differs from the brief's "a plain line"**). | Bench + browser test | kept |
| AC-76 | **Given** Anita double-taps Turn on, or Continue. **Then** one row exists. | Browser test | kept |

### I. Blocked, unsupported, iPhone, off, in-app (US-9)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-68 | **When** Anita taps **Block** in Chrome's box, or Chrome already denies Alvora. **Then** a strip shows W-17 with **How to fix** (W-45) and no Turn on button. | Dev test | kept |
| AC-69 | **When** she taps How to fix. **Then** a sheet shows W-17, W-18, **Close** (W-46) and **Check again** (W-19). Check again with permission still denied shows W-20; with permission allowed the strip becomes On via a normal subscribe. **W-18 steps must be run on a real phone (AC-R6).** | Dev test | kept |
| AC-70 | **Given** a browser with no push support. **Then** the strip reads W-21 and its sheet W-22 and Close; no action button. | Browser test | kept |
| AC-71 | **Given** an iPhone browser not on the Home Screen. **Then** the strip reads W-23 and its sheet W-24 and Close. **From memory; AC-R6.** | Dev test, real iPhone | kept |
| AC-72 | **Given** Test Co A switch off. **Then** nothing is drawn. **Given** Anita was On and the switch is turned off. **Then** her strip disappears and her row stays. | Bench + browser test | kept |
| AC-73 | **Given** the portal inside the Alvora phone app (`html.in-my-hr-app`). **Then** nothing is drawn and nothing is said. | Browser test with the class set | kept |

### J. Sign-out and next person (US-10)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-77 | **Given** Anita On. **When** she clicks **Log out** (account menu, desktop) or **Sign out** (phone bar). **Then** her row for this browser is deleted, the browser unsubscribed, then she is signed out. | Browser test on both doors | kept |
| AC-78 | **Given** the network is down or slow. **When** she signs out. **Then** sign-out still happens after at most about 2 seconds. | Browser test | kept |
| AC-79 | **Given** a real Chrome on dev, Anita On, then signs out. **When** a test send is made to her old address. **Then** the push service answers 404 or 410 (inferred until this runs). | Dev test (SEC-11) | kept |
| AC-80 | **Given** Anita On, no sign-out, the session switched to Ravi. **When** Ravi loads the portal. **Then** Anita's row is gone, Ravi sees the ask strip, and no page text or response names Anita. Once per session; never slows first paint. | Browser test (SEC-12) | kept |
| AC-81 | **Given** Anita pressed Not now. **Then** no browser storage key or value contains her login, first name or email. | Browser test (PRIV-8) | kept |
| AC-82 | **Given** a session that expires, a Desk logout, or an admin ending sessions. **Then** Anita's row stays until Ravi's next sign-in cleans it (AC-80). **The stated limit of W-12 [v1 item 4: accepted as is].** Office logins sign out from Desk more often (01c section 8 item 2). | Dev test | kept |
| AC-83 | **Given** `/hrms-employee-next`. **Then** [v1 item 10, waiting]. | Needs her decision | kept |

### K. HR card (US-11)

Navigation: sign in to **`/hrms-employee`** as Meera Shah → sidebar **Org Settings** → the card titled W-29 "Phone notifications".

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-84 | **Given** a caller who may change at least one company's switch. **Then** the card is drawn with only those companies in the picker. An HR User or an employee: not drawn, endpoint returns nothing. | Bench + browser test | kept |
| AC-85 | **Given** the switch is off. **Then** the card shows W-29, W-30, the Company picker, the checkbox W-31 unticked and **Save** (W-32). | Browser test | kept |
| AC-86 | **When** Meera ticks and saves: W-33. Unticks and saves: W-34. A save for a company outside her scope is refused (AC-8). | Browser + bench test | kept |
| AC-87 | **Given** 4 people subscribed in Test Co A. **Then** the card shows W-36 and the server response holds **no number**. **Given** 5 or more (41). **Then** W-35 "41 people have turned this on". Counts distinct **people**, not browsers. | Bench test inspecting the response + browser test; 5 test people needed | kept |
| AC-88 | **Given** one person with 5 browsers. **Then** she counts as 1. A person who left is not counted. | Bench test | kept |
| AC-89 | **[D d]** **Default:** for **System Manager** the card shows W-37 "Last notification that reached a phone: {when}", or W-38 when none yet. **For an HR Manager the card shows neither W-37, W-38 nor W-39** (the time is not returned to them). **If she chooses to keep it on the HR card**, W-37 to W-39 show to HR as drawn. | Browser test as each role | changed |
| AC-90 | **Given** stop-all. **Then** W-40 shows above the checkbox, which stays usable. | Browser test | kept |
| AC-91 | **Given** the HR card endpoint. **Then** its response holds only: company, switch, can-change, the count or null, **the last send time only for System Manager (default)**, and the stop-all flag. No list, no names, no split by branch, department or role, no per-notice count. A test pins the keys. | Bench test | changed |
| AC-92 | **Given** pushes reach people. **Then** `my_sent_notices` returns the same fields and numbers as before this slice. | Bench test: compare | kept |

### L. Night hint (US-12)

Navigation: **`/hrms-employee` → Home → Notices card → Send a notice → the When group.**

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-93 | **Given** push on for a company the sender reaches and it is 21:00 to 06:59 site time. **When** the sender looks at When with **Send now**. **Then** W-41 shows. | Browser test, pinned clock | kept |
| AC-94 | **When** **Send later** is chosen with a time from 21:00 to 06:59. **Then** W-42 shows and changes as the time changes. 21:00 shows it; 07:00 does not. | Browser test | kept |
| AC-95 | **Given** daytime, or no company in reach has push on. **Then** no hint. | Browser test | kept |
| AC-96 | **Then** the hint never blocks a send. | Browser test | kept |

### M. Leaver and disabled login (US-13)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-97 | **Given** Anita On. **When** her User is disabled by a save, **then** 0 rows. **When** her only Employee record is set to Left, **then** 0 rows. Two Employee records, one Left, one Active: rows kept. A failing delete never stops the save. | Bench test (SEC-10) | kept |
| AC-98 | **Given** the login is disabled by `db.set_value`. **Then** rows remain but AC-33 (a) shows no push. | Bench test | kept |
| AC-99 | **Given** Anita moves to a company with the switch off. **Then** no push; rows kept. | Bench test | kept |

### N. Build guards (US-14)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-100 | **Then** `alvoraa_portal/requirements.txt` holds one new line pinned with `==`, and the CI image step imports the library so a missing install fails loudly. Which package depends on v1 item 1 (`py-vapid` 1 package, or `pywebpush` 11 packages). | Diff check + CI | kept |
| AC-101 | **Then** `*.pem` and `private_key*` are in `scripts/check_tracked_keys.py`; a made-up key in a scratch commit is caught by the key guard. Never a real key. | CI on a scratch branch | kept |
| AC-102 | **Then** `deploy/nginx.conf` is not in the diff. | Diff check | kept |
| AC-103 | **Then** each test named in OPS-51 (10) **and in OPS-63 (10)** exists and has been seen to fail once before it went green. | Test report `04` shows the failing run | changed |
| AC-104 | **Then** a repo search finds no private key, and no key value in logs. | CI | kept |
| AC-162 | **Given** the list `NOTICE_DOCTYPES` (8 types: Grooming Mark, Grooming Review, Announcement, ToDo, Employee Advance, Attendance, Goal Check-In, Alvoraa Attendance Waiver). **Then** a test **names those 8** and fails if a ninth appears without this spec's list being updated, so a new kind cannot start pushing by accident. | Bench test (brief v2 §7 "a kind added later") | new |

### O. The kinds: saved notices (US-23)

Each AC is for **Anita** (portal-only, switch on, subscribed, company valid), pinned clock 11:00, unless it says otherwise. All "common checks" above apply. Each writer is the product's own code, read at ba9ba4ad by name.

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-122 | **HR notice (Announcement).** **Given** Meera (a Notice Sender) at `/hrms-employee` → Home → Notices card → **Send a notice** sends "Holiday on Friday" to Anita with **Send now**. **Then** Anita gets one request within the AC-119 delay, and the row (written by `announcements._write_rows`) is on her Notifications page. Meera gets none for her own notice (AC-44). | Bench + dev test | new |
| AC-123 | **Grooming mark (Grooming Mark).** **Given** a mark is made, removed or kept for Anita (written by `grooming._notify`) and `grooming._readable` lets her read it. **Then** one request to Anita; and to HR or the manager for the "asked HR", "raised" and "flag" rows, one request each. | Bench test | new |
| AC-124 | **Grooming review recorded (Grooming Review).** **Given** a review is recorded for Anita. **Then** one request to Anita and one to her manager. | Bench test | new |
| AC-125 | **Leaver report outcome (ToDo).** **Given** a manager Ravi's leaver report gets its outcome line (written by `leaver_report._tell`). **Then** one request to Ravi. A ToDo row that is not a leaver outcome line (a Frappe assignment or mention) gives none (AC-156). | Bench test | new |
| AC-126 | **Advance or loan (Employee Advance).** **Given** a loan step (written by `advance_loans._notice`): to the borrower (declined, not accepted, lapsed, approved, "your monthly amount is now ..."), and to HR and approvers (waiting for decision, accepted, not accepted, not accepted in time). **Then** one request to each recipient, none carrying an amount. A Frappe assignment or share on an Employee Advance gives none (AC-156). | Bench test | new |
| AC-127 | **Held day (Attendance).** **Given** the 07:00 daily job (`held_reminders.enqueue_daily` then `run_company`) writes a row for Anita for a day not paid yet, and a counts-only row for her supervisor. **Then** one request to each, in the first check after the rows commit (about 07:05 to 07:08, never before 07:00:00). | Bench test with pinned clock | new |
| AC-128 | **Goal check-in (Goal Check-In).** **Given** the 07:15 job (`goal_checkins.enqueue_daily`) writes the due row for Anita, the manager's "sent you a check-in" or 7-day nudge, or HR's "people with no manager" row (written by `goal_checkins._tell`). **Then** one request per recipient. | Bench test | new |
| AC-129 | **Waive-off (Alvoraa Attendance Waiver).** **Given** a waive-off request is raised for Anita's grooming mark: rows (written by `attendance_waiver.tell`) go to the approvers, an FYI to her manager ("you do not need to do anything"), the person, and every HR user of the company on a waive. **Then** one request to each recipient, **including the FYI** (her decision: "everything"). A "closed" row, written when the person next opens the app, may push while she is already in the app: accepted. | Bench test | new |
| AC-130 | **Held day, every morning until fixed.** **Given** Anita's held day is still open on day 1, 2 and 3. **When** the 07:00 job renews her row each morning (a direct database write with `creation` moved to now and `read` set to 0). **Then** she gets **one push each morning**, never two on the same morning (a second run of the job the same day writes nothing and pushes nothing), and **none on the morning after the day is fixed**. DTC: 179 people with an open held day give at most 179 pushes on a morning. | Bench test over 3 pinned days (SEC-15, OPS-58, OPS-63 (4)) | new |
| AC-131 | **Parity of the stored half.** **Given** 20 mixed unread rows for a portal-only login (all 8 kinds, plus assignments, shares, a hidden grooming row, a ToDo mention). **Then** the set the check would push equals the unread set `notices_feed(see_all=1)` returns for her. Change one filter in the shared function only: both change together. Copy the filter into the push instead: this test fails. Restore. | Bench test (SEC-17 (5)) | new |
| AC-132 | **Given** Anita read the row in the portal before the check ran. **Then** no push for it. | Bench test (SEC-3) | new |

### P. Work waiting (US-24)

Each AC: **Given** the person holds the right to act, is subscribed, and the stored figure is already set (AC-109); **when** an item that the part counts arrives at 11:00 through the product's normal save by someone else; **then** the next check sends **one** request, with no stored bell row needed. The part keys are `PARTS` in `inbox_api.py` at ba9ba4ad (12 keys; 11 are pushed). The "who" is from the part's builder, read at that commit.

| AC | Part (key) and who | Then | How tested | v1 |
|---|---|---|---|---|
| AC-133 | `leave_approvals`: Ravi is the named `leave_approver` of a new Open, draft Leave Application of **another** employee | one request to Ravi. His own leave gives none (AC-144) | Bench test | new |
| AC-134 | `expense_approvals`: Ravi is the named expense approver of a draft claim of another employee, approval status Draft | one request | Bench test | new |
| AC-135 | `goal_updates`: Ravi (manager) or Meera (HR) is in the employee scope of `goals_api._pending_approvals_scope` and a KPI or goal progress update arrives | one request | Bench test | new |
| AC-136 | `attendance_fixes`: Ravi or Meera may review attendance corrections (submit right on Attendance Request, or manager rows of slice 177) and a correction in scope arrives | one request | Bench test | new |
| AC-137 | `shift_requests`: Ravi is the named approver of a Shift Request of another employee **that has not started**. A request already started adds nothing to the bell (portal.js comment), so **no push** | one request; none for a started request | Bench test | new |
| AC-138 | `waiver_requests`: Meera holds the waive-off approver role of the company and a waiting request arrives that is not about her and not raised by her, with a cutoff date of today or later | one request. **The stored row of AC-129 is written at the same moment: Meera still gets one push, not two (AC-110)** | Bench test | new |
| AC-139 | `policies`: Anita may read a policy and has not acknowledged its current version; a new version is published | one request. (The new-version row is Desk-only, so no stored push; the count rise is the trigger) | Bench test | new |
| AC-140 | `documents`: the daily chase switch is on (the default `alvoraa_document_chase_on` is "1") and Anita has a document to send. **With the switch off the count is 0 and nothing pushes** | one request with the switch on; none with it off | Bench test (both) | new |
| AC-141 | `loan_reminders`: Meera is HR Manager of the company; an accepted request has no payment recorded, or a repaid loan's documents are to be given back, or a batch of old loans is on hold. Never her own request | one request. Rows from `advance_loans.hr_home_rows` | Bench test | new |
| AC-142 | `checkin_replies`: Ravi is the manager (`reports_to`, both Active) of a report who writes a note that says something and has no reply | one request | Bench test | new |
| AC-143 | `joiners`: Ravi (the reporting manager of a joiner marked Joined), or Meera (HR of the company), or the payroll role, has a new joiner to act on. **Brief v2 states `joiner_joined` writes no bell row on purpose** (not re-read by me) | one request | Bench test | new |
| AC-144 | **[D c]** `my_requests`: **Given** Anita files her own leave request. **Then** no push to her. (The bell itself does not count this part: `NT_SKIP = {my_requests: 1}`, `portal.js:9287`.) If she says yes to including it, this AC flips and the part is counted like the others. | Bench test | new |
| AC-145 | **[D e] default (one whole number).** **Given** Ravi has 1 leave and 1 expense waiting (stored figure 2). **When**, inside one 5-minute window, he decides the leave and a shift request arrives. **Then** the figure is 2 again and **no push**. The shift request is in the bell and on the page. | Bench test | new |
| AC-146 | **[D e] only if she picks one number per part.** Same set-up. **Then** `shift_requests` rose 0 to 1: **one push**. A fall in one part never cancels a rise in another. | Bench test (OPS-63 (9)) | new |
| AC-147 | **[D e] CXO.** **Given** a CXO whose bell counts **kinds** (`ntWorkOwed`, `portal.js` from line 9288: 1 per kind with a count). **When** a 4th leave request arrives (kind already on). **Then** default: the check uses the same figure it uses for everyone (the rows total), so one push; a rule "push only when a kind turns on" is the alternative she may choose. | Bench test | new |
| AC-148 | **Given** Ravi is the named approver of a new leave request, and his approver right (his read on Leave Application, or the approver name on the request) is removed before the check. **Then** his count does not include it and **no push**. Run the same check as Administrator without the user switch: the count would have risen (the test proves the switch matters). | Bench test (SEC-19 (1)) | new |
| AC-149 | **Parity of the work half.** **Given** 5 seeded people: an employee, a manager, an HR Manager, a CXO, and a leaver. **Then** the count the check sees equals the count `get_nav_counts` returns in that person's own session, part by part. | Bench test (OPS-56, OPS-63 (7)) | new |
| AC-150 | **Given** the count raises an error for Ravi. **Then** after the check `frappe.session.user` is the job's own user, and the next person's count is still right. **While switched to a person the job only counts**: no write, no queueing, no log line (the stored figure is written after switching back). Never run for Administrator or Guest, never from an endpoint. | Bench test (SEC-19 (3), (4)) | new |
| AC-151 | **Given** a rise in Ravi's waiting work at 03:00, and a fall at 03:05. **When** the clock reaches 07:00 and checks run. **Then** no push at 07:00 or later for the 03:00 rise; the first check after 07:00 takes a starting figure and sends nothing for it; a later fall is stored silently and a later rise pushes. | Bench test (OPS-56 (5), PRIV-6) | new |

### Q. Office (Desk) half (US-25)

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-152 | **Given** Kiran (an office login: `user_type` not "Website User") is subscribed. **When** a row addressed to him exists in the Desk bell that is **not** in the 8 kinds: an Employee "... document expired: ..." row, a Report "... report is ready.", a Data Review Item "... may have stopped sending punches", a Leave Application "... will be away on ...", and a Frappe assignment, share, mention or energy-point row. **Then** one push per check, in daytime only. (The DTC shapes, by document type.) | Bench test | new |
| AC-153 | **Given** Kiran's `user_type` is changed to "Website User" with `frappe.db.set_value` (no save, no hook). **When** another Desk-only row arrives. **Then** no push (the value is read from the User table at each send, not from a session or cache). Set it to an empty value: push (matches Desk). A login of type "Website User" whose roles carry desk access, without a save: no push. | Bench test (SEC-18) | new |
| AC-154 | **[D f]** **Given** Kiran is pushed for a Desk-only row and taps it. **Then** the portal opens on Notifications (as AC-27), **that row is not listed there**, and there is no error. **This AC is the "accept" option.** If she picks "open Desk's notification list for office logins" or "show office-bell rows on the portal page", this AC is replaced; both need new agreed words and a design change. | Dev test | new |

### R. The must-not ACs (US-16 to US-22) and words

| AC | Given / When / Then | How tested | v1 |
|---|---|---|---|
| AC-105 | **Given** Anita On and Ravi signed in on the same browser. **When** an item for Anita arrives and Ravi taps it. **Then** the portal shows Ravi's own items only. Signed out: the sign-in page. | Dev test, real phone (SEC-5) | kept |
| AC-106 | **Given** a private text (a grooming mark, a loan sentence). **Then** the notification Android actually shows reads only "Alvora / You have something new". | Dev test, real phone, screenshot kept outside the repo | changed |
| AC-107 | **Given** a manager holding `Notice Sender` who is not HR. **When** they send. **Then** Anita is pushed. **Every kind pushes now, so who sent it no longer matters** (security D-5 withdrawn). | Bench test | changed |
| AC-155 | **Given** Anita is portal-only with a Desk-only row (an Employee "document expired" row; DTC: 290 such logins had 693 of them in 30 days). **Then** **0 pushes**, even though Kiran, an office login, gets a push for the same kind of row (AC-152). | Bench test (SEC-18, OPS-63 (8)) | new |
| AC-156 | **Given** a row that her Notices page hides: a grooming row that `grooming._readable` no longer lets her read; a Frappe assignment or share on Employee Advance, Attendance or Grooming; a ToDo mention; a waiver row of `type` other than Alert. **Then** no push, so a push never reveals that a hidden row exists. | Bench test (SEC-17 (2), (3)) | new |
| AC-157 | **Given** a row whose `for_user` is Kiran, with Anita subscribed. **Then** Anita gets nothing. No row ever pushes to a manager, HR or a "watcher" unless it is addressed to them. | Bench test (SEC-17 (4)) | new |
| AC-158 | **Given** work waiting rose at 20:58 and the check ran at 21:03; and work that arrived at 07:01 before the first check of the day at 07:05. **Then** none for the first. **For the second the engineer's choice decides (starting count at 20:59, or a starting count at the first daytime check); the cost is stated in section 15 h2. This AC pins whichever is chosen.** | Bench test | new |
| AC-159 | **Given** the per-person state. **When** the person's last subscription row goes (any path of PRIV-7). **Then** the per-person state goes with it and a hard delete leaves no copy. A person with 3 browsers holds one value, not three different ones. | Bench test | new |
| AC-160 | **[D d]** **Given** an HR Manager of the company and a System Manager. **Then** the HR Manager's card response holds **no time**; the System Manager's holds it. (Fail-closed default until she decides.) | Bench test (PRIV-5) | new |
| AC-161 | **Given** every string this slice adds or changes. **Then** none says that **only HR notices** are pushed; the strings **"You have a new notice", "Something is waiting for you" and the "no more than 5 in a day" line (W-47 to W-50) do not exist** in the shipped product; and every other word is exactly the v4 table (section 11). | Bench test: search the shipped strings (design AC (5)) | new |
| AC-163 | **Given** Anita taps a push. **Then** no row is marked read by the tap; the Notifications page marks rows read as today. | Dev test | new |

### S. Release checks (US-15). Each has an owner and a written result in `07` §5

| AC | Check | Owner | Oracle | v1 |
|---|---|---|---|---|
| AC-R1 | Key pair for **dev first** only on her word; production on a second word. Private half only in site or common config; read back from outside | She approves; DevOps advises; Alvora staff run | Read-back result, date | kept |
| AC-R2 | The key's contact address is the one she chooses (not a tenant login domain, not a person) | She | The value in config | kept |
| AC-R3 | One read-only HTTPS request from a dev `worker-long` to the Chrome push host gets an HTTP answer, not a timeout. Production only on her word. Real hosts read from the first pilot rows | DevOps | Result, date | kept |
| AC-R4 | The time zone of dev.alvoraa.co and of the pilot company's tenant is read and written down. **Both clocks of AC-53 follow it** | DevOps | The two values | kept |
| AC-R5 | A push with no body shows the fixed notification on a real Android Chrome; **one tag replaces the first line without a second buzz**; `Topic` (if used) behaves. If not, the fallback package is chosen and she is told | Engineer | Phone test note | changed |
| AC-R6 | W-18 on a real Android; W-23 and W-24 on a real iPhone | Designer or she | Photo outside the repo | kept |
| AC-R7 | Restore rules are in the runbook: no other environment's site config; delete all rows once after a restore onto another environment | Engineer | The two lines | kept |
| AC-R8 | Rotation steps written: new key, all rows removed, people tap Turn on again, in quiet hours, HR told | DevOps | The steps in `07` §5 | kept |
| AC-R9 | Whether `BACKUP_BUCKET` is set is read and written down | DevOps | The answer | kept |
| AC-R10 | The migration is rehearsed on a copy per `REHEARSAL.md` before any real company | Engineer | Rehearsal note | kept |
| AC-R11 | A named person at Alvora watches the dead-channel signal and the `worker-health` run once a day during the pilot | **She** | The name | kept |
| AC-R12 | Counsel has answered Q-C1, Q-C2, Q-C3 **and Q-C4** before any real company switches on | She | The answers | changed |
| AC-R13 | Usability test on dev: 5 frontline people on their own Android phones; 4 of 5 turn on in under 2 minutes; 5 of 5 can say pay and leave reasons are not shown; 5 of 5 turn off in one try. Includes TalkBack and 200% text. Task 2 asks which lock line they want | UX designer | Results | kept |
| AC-R14 | **A timed check on dev with at least 50 seeded opted-in people.** The seconds are written down (DevOps estimate 30 statements and 0.1 s per person: 50 people about 5 s; 300 about 30 s; normal run at most 60 s; hard stop 240 s). The cold first call (3.4 s for one HR user locally) is budgeted | Engineer | Seconds | changed |
| AC-R15 | The previous image tag exists in the package registry | DevOps | Yes or no | kept |
| AC-R16 | During the dev pilot, count 429 answers from the `/api/` zone at **07:05 to 07:15** and when many people turn on in the same minute. Fix only if seen (OPS-44, OPS-62) | DevOps | Pilot note | changed |
| AC-R17 | Before any real company: the real number of opted-in people on that site against the OPS-57 ceilings (acceptable to about 300, review at 500, not beyond 1,000) | DevOps | The number | new |

## 8. Edge cases and boundaries

Only cases that can happen here. Each points to an AC. HR's usual edge cases that do not touch this slice are marked "not applicable".

| Case | What the spec says | AC |
|---|---|---|
| HR notice sent at 8:55 pm | Row made 20:55, first check after it may run after 21:00: **not pushed, never** (two clocks). W-41 and W-42 cover only 21:00 to 06:59 (open decision h1) | AC-53, AC-54 |
| A notice or any row at 9:05 pm | Never pushed, not at 7 am either | AC-56 |
| 3 am bulk job (6,475 rows, DTC) | Silent. If that job ever moves to daytime, each office login with push on gets one push per check (allowed by her answer). I recommend it stays at night (DevOps P4) | AC-111 |
| Work arrives 07:01, first check 07:05 | Depends on how the starting count is taken. Cost stated; open decision h2 | AC-158 |
| Exactly 07:00:00 and 21:00:00 | 07:00:00 is outside quiet (a push may go); 21:00:00 is inside | AC-53 |
| Held day still open | One push each morning, from the first check after 07:00 (about 07:05 to 07:08), until fixed. Synchronises people opening the portal at 07:05 (nginx 120 requests a minute per address) | AC-130, AC-R16 |
| Held-day row renewed by a direct database write | The check reads `creation` and `read`, so it sees a renewal and only a renewal; the same day, nothing changed: no push | AC-130 |
| A writer commits late (200-row chunks) | Look-back 10 minutes and the person's last-pushed-row time; no miss, no repeat | AC-114 |
| Scheduler stopped or deploy | Nothing older than 30 minutes ever pushes | AC-115 |
| Cache flushed, restore, new subscriber | Baseline; no push for old rows or counts | AC-109 |
| Person approved one item and another arrived in the same 5 minutes | Default (one whole number): total unchanged, no push, both visible in the bell. Per-part (if chosen): push | AC-145, AC-146 |
| Item done then new one arrives in a later check | Fall stored silently at the first check; the rise at the second check pushes | AC-151 |
| Approver role removed after the request | No push: counted as the person at send time | AC-148 |
| Approver is the requester | Counted once under "my requests" (not pushed), not under approvals (042 AC-9 rule in `_part_leave_approvals`) | AC-133, AC-144 |
| Shift request that already started | Not in the count, so no push | AC-137 |
| `documents` part with the chase switch off | Count 0, no push | AC-140 |
| CXO | The bell counts kinds; which rise pushes is open decision e | AC-147 |
| Manager with 40 reports filing at once | One push per check | AC-110 |
| HR user, one row per waive-off decision for every HR user | One push per check per person; a person filing 50 requests cannot buzz HR 50 times | AC-110 |
| Office login with 308 rows in a day | At most one push per check | AC-112 |
| Portal-only login with a Desk-only row | Never | AC-155 |
| Office login whose type is changed by a script that skips hooks | The next check reads the User table; effect at once | AC-153 |
| Office login pushed for an office-only row, taps | Lands on Notifications, row not there (open decision f) | AC-154 |
| Row hidden by the Notices page | Never pushed | AC-156 |
| Row read before the check | Not pushed | AC-132 |
| Person with phone and laptop | Two rows; both pushed once; turn off removes only this browser | AC-43, AC-64 |
| One address, two people (lent phone, no sign-out) | The later person owns it | AC-16, AC-80 |
| More than 5 browsers | Oldest replaced | AC-17 |
| Two Active Employee records in two companies | Every record's company must have the switch on, or no push (**v1 rule extended from notices to every kind**) | AC-33 |
| Re-hired employee | Old rows were deleted at leaving; they must turn on again | AC-97 |
| Transfer to a company with the switch off | No push; rows kept | AC-99 |
| Login disabled by a script that skips hooks | The check sends nothing | AC-33, AC-98 |
| Push service says gone while the person sees "On" | Row deleted; next visit shows the ask strip | AC-45, AC-75 |
| Our key wrong (403) | Rows kept, counted rejected | AC-47 |
| Key rotated, or production restored on dev | Old rows skipped by key id | AC-39, AC-R7, AC-R8 |
| Queue or scheduler down | Nothing is pushed; bell has everything | AC-36 |
| Stop-all set mid-run | Takes effect at the next batch (at most 50 sends) or chunk (200 people) | AC-4 |
| Switch turned off then on | Same people pushed again (W-34) | AC-10 |
| Person taps Block, then fixes in Chrome | Check again reads the browser | AC-69 |
| Signed-out tap | Sign-in first; return address is the engineer's check (v1 item 11) | AC-105 |
| Sender is also a recipient | Never a recipient of their own notice | AC-44 |
| A kind added to `NOTICE_DOCTYPES` later | A test names the 8; a ninth fails it | AC-162 |
| Time zone not Asia/Kolkata | Both clocks follow the site's setting. India has no daylight saving; for another zone the site setting decides | AC-57, AC-R4 |
| Mid-period joiners, probation, half-days, holidays, leave balances, payroll, cancelled or amended documents, bulk imports of employees, circular reporting lines, no manager, concurrent approvals | **Not applicable.** No figure is read or sent. The check reads counts and row ownership. An approval already taken by another approver simply lowers the count | - |

## 9. Non-functional requirements for this slice

Budget numbers: `nfr-budget.md` (v1 read: employee-facing p95 <= 2.5 s on a 3G phone; self-service action p95 <= 1.5 s; whitelisted API call p95 <= 500 ms) and DevOps 3 and 3b. Estimates are marked.

| Item | Number | How checked |
|---|---|---|
| Volume (DTC, 30 days, read-only count) | 6,762 rows for 371 people; 993 person-days; median 1 row, 90th percentile 1, 99th percentile 277, most 308; 59 person-days above 5; the five heaviest are office logins with about 746 rows each | Stakeholder statement (not run by me) |
| Subscriptions | 1 to 3 rows per person; a few MB at 2,000 people (estimate) | Not measured |
| Check frequency and delay | A cron entry `*/5`; on production the scheduler ticks about every 4 minutes (memory note, not re-checked), so the check runs every 4 to 8 minutes; **a row reaches the phone about 5 to 8 minutes after it is written** (DevOps OPS-59) | AC-119 [D a] |
| Cost with nobody opted in | **0 statements** | AC-108 |
| Cost of a run | **Estimate:** 30 statements and 0.1 s per opted-in person (could be 3 times off; not measured on `origin/dev` or any tenant). 50 people about 5 s; 300 about 30 s; 500 about 50 s. Normal run at most 60 s; hard stop 240 s. Acceptable to about 300 opted-in on one site and about 600 across the server; **review at 500; not acceptable beyond about 1,000** | AC-R14, AC-R17 |
| Daily cost at 500 people | About 168 runs a day (07:00 to 21:00), about 2.5 million statements (estimate) | Reviewed at AC-R17 |
| Reads for the stored half | A grouped read per chunk of 200 people; the `for_user` and `creation` indexes exist (DevOps, local bench); a 6,475-row night is read in at most 3 statements | AC-111 |
| Sends | Serial, batches of 50, connect 3 s, read 5 s, about 3 a second at most (estimate); 07:05 peak for 500 people about 150 s, inside the window | AC-38, AC-117 |
| Queue | `long`, one job per site, `job_id` per site, `deduplicate`, timeout 300 s, no arguments; `worker-health.yml` (every 15 minutes) goes red if the `long` worker is dead | AC-116 |
| Whitelisted calls (state, subscribe, unsubscribe, HR read, HR save) | p95 <= 500 ms | Timed test |
| The ask strip | <= 74 px on 360 x 740 (10% rule); 3 to 6 KB gzipped added (estimate) | AC-60 |
| Save paths | Nothing runs inside a save or a request; no hook on `Notification Log` | AC-35 |
| Retention | Row: until turn off, sign-out, next person, "gone", leaver, rotation. Per-person state goes with the last row. Send log: container log, 3 files of 50 MB, so days, **not** the 180-day record. About 30 to 40 KB a day per site (estimate) | AC-45, AC-97, AC-159 |
| Personal or sensitive data | Push address is sensitive (bearer capability): no-role table, hard delete, never logged. The per-person figure hints at a role (an approver has a number): same closed table rules | AC-20, AC-21, AC-50 |
| Accessibility | WCAG 2.2 AA; 44 px targets; 12 px text; not colour alone | AC-60, AC-74, AC-R13 |

## 10. Data migration and backfill

| What | Action | Rollback |
|---|---|---|
| New DocType (with the per-person fields) | Created by migrate on every tenant. Empty | Leave it; harmless and unread |
| Company switch field | Added, default 0, on every company. **Nothing is switched on** | Leave |
| Last good send field | Added empty | Leave |
| Existing rows and counts | **Nothing is pushed for anything that exists today.** The first check for a new subscriber stores a starting value and pushes nothing for old rows or counts (AC-109) | None needed |
| Existing people | **Nobody is subscribed.** No row is created for anyone (PRIV-2) | None |
| Keys | Not created by migrate. By hand, on her word (AC-R1) | Unset them: the feature is off (AC-3) |
| Scheduler entry | Added with the app. Returns at once when stop-all is set or nobody is subscribed | Set stop-all; the entry may stay |
| Rehearsal | Dry run on a copy per `REHEARSAL.md` before any real company (AC-R10). Migrate time not measured | Redeploy the previous tag with migrations off (about 7 minutes, lesson 22); stop-all is the faster rollback |

Fast rollback order: stop-all (stops within one batch or one chunk, AC-6), then untick a company (HR), then redeploy the previous image.

## 11. Notifications and messages, and the agreed words (v4)

**The only thing sent to a person is the push.** Everything on screen is the table below. She agreed the v4 words on 23 Dec 2026 ("**Agreed**", `00-decisions.md`, "Scope v2 settled", question 3), with option L3. **I quote by id; any later change of a word or the layout needs her yes.** **W-47 to W-50 are not adopted** (the two-line option and the daily-limit line).

| What | Trigger | Recipient | Exact words | Must never carry |
|---|---|---|---|---|
| The push (every kind and work waiting) | A check finds something new for the person (section 3.1) | Each subscribed person, once per check | Title **W-27** "Alvora"; text **W-28** "You have something new" | Name, pay, leave reason, approval, title, sender, count, **or the kind** (Chrome adds the site address: R4) |
| Toast after turning on / off | AC-62, AC-64 | The person | **W-25**, **W-26** | - |
| HR save messages | AC-86 | HR | **W-33**, **W-34** | - |
| Night hint | AC-93, AC-94 | Sender | **W-41**, **W-42** | - |
| Email | **None.** Email is muted on production; push never sends or replaces email | - | - | - |

**Words that are not in the table (v1 item 14, still waiting).** (a) The strip's accessible label "Notifications on this phone" (prototype). (b) Refusal sentences when a server call is refused; the engineer reuses an existing portal wording, and a new sentence needs her yes. (c) The HR "channel failing" line (v1 item 12). (d) **Any word for the office-only tap (open decision f) and for what HR sees if the last time is for Alvora only (open decision d).** (e) **"Your bell" in W-2 and W-9 means the portal bell; for an office login a push can come from the Desk bell, a different bell (open decision h3).**

**Lock-screen order.** Title "Alvora" (W-27), text "You have something new" (W-28), as in `01b` section 0c. Same for every kind.

| Id | Words (exact, from `prototype-v4/index.html`) | Where | Changed from v3 |
|---|---|---|---|
| W-1 | Get notifications on this phone | Ask strip, one line | **v4** |
| W-2 | This phone will show a notification when something new comes to your bell, such as a notice or work waiting for you. | Explain sheet, says what IS sent | **v4** |
| W-3 | It never shows your pay, anyone’s name, a reason, or what it is about. | Explain sheet, says what is NOT sent | **v4** |
| W-4 | The notification only says “You have something new.” You can turn it off on the Notifications page at any time. | Explain sheet, last line (option L3) | **v4** |
| W-5 | Turn on | Ask strip, main button (opens the explain sheet first) | v3 |
| W-6 | Not now | Ask card, second button | v3 |
| W-7 | Turning on… | Button while working | v3 |
| W-8 | On for this phone, for {name} | On state, title (first name) | v3 |
| W-9 | This phone shows a notification when something new comes to your bell. Everything is also in the bell. | On sheet, line 1 | **v4** |
| W-10 | No notifications between 9 pm and 7 am. Anything new at night waits in the bell. | On sheet, line 2 (quiet hours) | **v4** |
| W-11 | Turn off | On state, button | v3 |
| W-12 | Sign out removes this. | On strip second line, and on the On sheet | v3 |
| W-13 | Notifications on this phone are off | One quiet line after Not now or Turn off | **v4** |
| W-14 | Turn on | Button on the quiet line (opens the ask card again) | v3 |
| W-15 | Could not turn on. Nothing changed. | Failure strip | v3 |
| W-16 | Try again | Failure button | v3 |
| W-17 | Chrome is blocking notifications from Alvora | Blocked, title | v3 |
| W-18 | To turn them on, tap the icon next to the web address, then Permissions, then set Notifications to Allow. Then tap Check again. | Blocked sheet, steps (to verify on a real phone) | v3 |
| W-19 | Check again | Blocked sheet, button | v3 |
| W-20 | Chrome still says no. Nothing has changed. | Blocked sheet, after Check again fails | v3 |
| W-21 | This browser cannot show phone notifications | Not supported, title | v3 |
| W-22 | Everything is still in the bell. Chrome on an Android phone or a computer can show notifications. | Not supported sheet | **v4** |
| W-23 | To get notifications on an iPhone, first add Alvora to your Home Screen | iPhone, title (to verify) | **v4** |
| W-24 | In Safari, tap Share, then Add to Home Screen. Open Alvora from the new icon, then come back to this page. | iPhone sheet (to verify on a real iPhone) | v3 |
| W-25 | Notifications are on for this phone. | Toast after turning on | **v4** |
| W-26 | Notifications are off for this phone. | Toast after turning off | **v4** |
| W-27 | Alvora | Lock screen, title | v3 |
| W-28 | You have something new | Lock screen, text, option L3 (one line for everything). Fixed. Never changes. | **v4** |
| W-29 | Phone notifications | HR card, title | v3 |
| W-30 | People in this company can choose to get a notification on their phone or computer for what comes to their bell: notices and work waiting for them. It never shows names, pay or what it is about. Each person chooses for themselves. | HR card, explanation | **v4** |
| W-31 | Let people in this company turn on phone notifications | HR card, checkbox | v3 |
| W-32 | Save | HR card, button | v3 |
| W-33 | Saved. People can now choose to turn this on. | HR card, after switching on | v3 |
| W-34 | Saved. Phones stop showing notifications now. Everything is still in the bell. If you switch this on again, people who turned it on get notifications again. | HR card, after switching off | **v4** |
| W-35 | {n} people have turned this on | HR card, count of 5 or more | v3 |
| W-36 | Not shown: fewer than 5 people have turned this on, which is too few for a fair picture. We never show who. | HR card, count under 5 | v3 |
| W-37 | Last notification that reached a phone: {when} | HR card, last good send | v3 |
| W-38 | No notification has reached a phone yet. | HR card, nothing sent yet | v3 |
| W-39 | If this time did not move after a notice you sent by day, tell your Alvora contact. | HR card, dead-channel hint | v3 |
| W-40 | Notifications on phones are paused by Alvora. None are shown now; everything is still in the bell. Your setting is kept. | HR card, stop-all banner | **v4** |
| W-41 | It is night, so phones will not show a notification. People will see this in the bell. To show one, use Send later and a time after 7 am. | Send a notice, Send now at night | v3 |
| W-42 | Quiet hours (9 pm to 7 am): phones will not show a notification. People will see this in the bell. Pick a time after 7 am to show one. | Send a notice, Send later at night | v3 |
| W-43 | Get notifications on this phone? | Explain sheet, title | **v4** |
| W-44 | Continue | Explain sheet, button (then Chrome asks) | v3 |
| W-45 | How to fix | Blocked strip, button (opens the steps) | v3 |
| W-46 | Close | Blocked sheet, second button | v3 |
**Not adopted, so not built (AC-161):** W-47 "You have a new notice" and W-48 "Something is waiting for you" (the two-line option L2), W-49 (explain-sheet last line for L2), W-50 "No notifications between 9 pm and 7 am, and no more than 5 in a day. Anything else waits in the bell." (the daily limit; she said no daily limit).

## 12. Localisation and accessibility

- English only in this slice (all users are "en" today). Every string goes through the portal's `drT()` (the notifications part holds no template words). New server sentences are wrapped for translation. No sentence is built by joining pieces: W-8, W-35 and W-37 use `{name}`, `{n}` and `{when}`.
- `{when}` in W-37: the portal's usual date style in the site's time zone [ASSUMPTION].
- Hindi: out of scope. DPDP notice-language question is in Q-C1.
- Frontline on a phone: the strip is one 62 px line; sheets hold the longer text; adds under 6 KB. Inside the Alvora phone app nothing is shown (and push there is out of scope).
- **The lock-screen line is one fixed English line** and a push that arrives in the middle of the night cannot happen (quiet hours). Accessibility: AC-74, AC-60, AC-R13.

## 13. Audit and traceability of data

**Follows security (01c section 10): no audit trail of who turned push on or off, and no history of what was pushed to whom.** A year later you can reconstruct only: that an item existed in the bell (the source records: `Announcement`, the grooming marks, the advance, and so on), the Company switch change (`Version` on `Company` if tracking is on there: **not checked**), and the per-check log lines (days only, counts only, no kind). **You cannot reconstruct who had push on, or what was pushed to whom, at a given time. This is a stated consequence, and it is why the brief's per-person-per-week measure cannot be built as written (open decision h3).**

## 14. Compliance-impact sub-analysis (one page)

I am not a lawyer. Built on `01c` revision 2; not re-derived. `compliance-feature-map.md` was cited by `01c` (A1, D4, I4); **I did not re-open it** (not checked).

### 14.1 Data touched

| Field or object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Push address (and, only if needed, two browser keys) | sensitive | Send one push to one browser | **Not recorded.** ⚠ Q-C1 | Yes |
| Login on the row; key id | internal | Own the row; skip other environments' rows | n/a | Yes |
| **Per-person state: last pushed row time; one work-waiting figure (or one per part, [D e])** | internal; hints at a role | Push only when something rises | n/a | **Yes (new in v2)** |
| Company switch; last good send | internal; the time can identify a person (PRIV-5) | Decision 2; decision 10 | n/a | Yes |
| "Not now" flag (browser) | internal | Do not nag | n/a | Yes (browser only) |
| Send log line | internal | Dead-channel watch | n/a | Yes |
| **A bell item's existence, read by the check** (Notification Log row owner and time; work counts) | the item itself may be sensitive (a loan, a grooming mark) | To decide whether to push | **Not recorded. ⚠ Q-C4** | **No new data; a new reader** |
| What the push service sees | sensitive metadata (address, time, size, and now a daily 7 am pattern while a held day is open) | Delivery | ⚠ Q-C3 | Yes |

**Why the outcome is impossible without it:** a push cannot reach a closed browser without its address; "push only on a rise" cannot be done without remembering the last figure. Nothing else is stored (no browser name, IP, device, history, read receipt, kind).

### 14.2 Obligations engaged

| Obligation | Source | What this slice does | Feature |
|---|---|---|---|
| DPDP: notice and consent or legitimate use | Baseline section 2 (verified 23 Nov 2026 per 01c) | Per-person opt-in; plain words before Chrome asks; off as easy as on | AC-58 to AC-67, AC-84 |
| DPDP: minimisation | same | Store address, login, key id, created time, and the per-person state only | AC-21, AC-159 |
| DPDP: erasure | same | Hard delete on every removal path, including the per-person state | AC-18, AC-45, AC-97, AC-159 |
| DPDP: reasonable security | same | No role reads the table; key off the database; no secret, kind or text in any log | AC-20, AC-50, AC-101 |
| CERT-In ICT logs, 180 days, India | Baseline section 3 (**[stale - re-verify]**, 24 Aug 2026) | No new requirement; the log holds no personal content. **It is not a 180-day record** | AC-49 |
| GDPR | Baseline section 1: not confirmed | Not engaged unless she says yes | - |

### 14.3 Visibility delta

**After this slice a person's lock screen can show "Alvora / You have something new" for any kind**, including loans and grooming marks (the fact and time of the push, never the kind). HR Managers see a count (5 or more only) and, if she decides so, a last-send time; the default is that only the System Manager sees the time. **Nobody gains the ability to see who has push on, any item text, any read status or the kind of a push.** **A new reader:** the check reads every opted-in person's bell rows and work count (as that person), but writes nothing visible to anyone. **Negative cases: section 6.** The most important: a portal-only login never learns that a Desk-only row exists (AC-155); a hidden grooming row never causes a push (AC-156); a person who lost the right to act is not pushed (AC-148).

### 14.4 Decision automation

**No decision about a person is automated or influenced.** The system sends a fixed line to people who chose it, about something already in their own bell. No AI, no scoring, no behavioural monitoring, no read tracking. **One thing to say plainly:** the held-day reminder pushed every morning until fixed is a nudge about a pay-related item. The accountable human for the underlying decision (the manager who fixes it, HR who holds the day) is unchanged; the person is told by the existing bell row what to do. Prohibitions in the baseline: **none triggered.**

### 14.5 Retention and deletion

Row and per-person state: deleted on turn off, sign-out, next person, "gone", leaver or disabled login, rotation. Rows stay while a company switch is off (W-34 promises resume). Nothing decision-bearing is kept: **an erasure request leaves nothing behind in this slice.** Send log: days. Bell rows: unchanged.

### 14.6 ⚠ Open compliance questions (flag, not rule)

| Question | Who must decide | What it blocks |
|---|---|---|
| ⚠ **Q-C1** Consent or legitimate use (DPDP s.7(i) per the baseline)? Is the v4 sheet (W-2, W-3, W-4, W-43) in English only, enough notice **for every kind, including Desk rows from other apps**? Nobody has opted in yet, so no re-consent is owed | Counsel; question owner: she (the named compliance owner is still a TODO in `product-context.md`) | Any real company switching on. **Not dev** |
| ⚠ **Q-C2** Is the push address personal data to delete at leaving, and is anything owed beyond deleting it? Default: delete | Counsel | Any real company |
| ⚠ **Q-C3** Must the notice name Google or Apple as carrying the signal, outside India? Is the push service a processor? Now includes the daily 7 am pattern | Counsel | Any real company |
| ⚠ **Q-C4 (new)** **Money (advances and loans) and discipline (grooming marks, waive-offs) now cause a phone notification.** The words are one fixed line, never the kind. Is a generic line on a lock screen, plus the fact and time of it, acceptable for these kinds, or must they be excluded or have their own opt-in? She chose to keep them in on 23 Dec | Counsel; owner: she | Any real company with these kinds on. **Not dev** |
| ⚠ Residual risks R2, R3, R4, R5, **R7 (timing), R8 (daily 7 am pattern), R9** are **not yet accepted** by her; R1 and decision 3 she accepted; R6 stays open until a watcher is named; R3b only if D-1 keeps the time on the HR card | She | Pilot sign-off |

### 14.7 AI features

None. Nothing to guard.

## 15. Open decisions for the user

**I do not decide any of these.** Each spec line that depends on one says **[D x]** and holds the fail-closed default meanwhile. Items a to f are the points where the inputs differ or she has not yet decided; g carries v1's items that still stand; h are things I found while writing.

| # | Decision | Options | Each agent's recommendation | What the spec does meanwhile |
|---|---|---|---|---|
| **a** | **The send mechanism and the delay.** A push is no longer instant: it arrives 5 to 8 minutes after the row is written, **including an HR notice sent with "Send now"** | **A)** One check about every 5 minutes for all three sources (stored rows, Desk rows, work waiting). **B)** A, plus one extra queue of the same check right after an announcement job commits (same job id, so it cannot double): instant for HR notices only. **C)** A hook on each new row, and a call in each writer | **DevOps (OPS-52, 59): A**; B only if she asks; C rejected (misses the held-day renewal, 6,475 calls in a night, 15 writers). **Security (SEC-15): neutral**: the trigger is the engineer's choice if it sees the held-day renewal and any bulk insert. **PM brief v2: A for stored rows, a polling check for work.** Me: A | ACs hold for any mechanism that meets AC-119 (no later than 8 minutes). AC-119 is written for A. **If she picks B, one AC is added; if C, AC-108, 109, 114, 115, 116 change** |
| **b** | **A bound per person that is not a daily limit.** Her "no daily limit" stands | **1)** At most one push per person per check (DevOps OPS-60); security SEC-20 first half: one waiting push per person at a time (it treats this as required, not a limit). **2)** Plus a minimum gap of 10 minutes between pushes to one person (security D-6, a number that is security's guess). **3)** Every row its own push | **DevOps: 1** (and says the gap is not needed because the check does the job). **Security: 1 required, 2 recommended, not required.** Me: 1; 2 is hers to add | **1 is built** (AC-110, AC-113). **AC-121 is built only if she picks 2.** Without 2, a steady stream gives up to about 12 pushes an hour to one person, shown as one replaced line (DevOps) |
| **c** | **The person's own open requests (`my_requests`)** are shown on the page but **not counted in the bell** (`NT_SKIP = {my_requests: 1}`, `portal.js:9287`, proven). **Left out of push by both agents.** This narrows "everything in the bell goes to the phone" | **A)** Leave out. **B)** Include (a push 5 minutes after you file your own leave) | **DevOps (OPS-56): A.** **Security: A** (SEC-19: skipped as the bell skips it). Me: A. **Note: the bell's badge already leaves it out**, so A matches the number she sees | **A is built** (AC-144). If she says B, the AC flips and the part is counted like the others |
| **d** | **"Last good send" on the HR card (W-37 to W-39).** "5 or more people" cannot work when most sends go to one person, so the time would almost never move for HR and W-39 would mislead daily; and a Notice Sender can test one person by sending to her alone. This changes **who sees agreed words** | **A)** Show the time to Alvora's System Manager only; W-37 to W-39 leave the HR card (words and layout change). **B)** Keep on the HR card with the "5 or more people in one check" floor and accept the leak in writing (R3b). **C)** Keep as drawn with no floor | **Security (PRIV-5, D-1): A**, and calls the old plan "the one item still unsafe as drawn". **DevOps (OPS-61): B** (floor per check, written at most once per 30 minutes; fewer than 5 opted-in: never shown). Me: A | **A is built (security's fail-closed default)** (AC-48, AC-89, AC-91, AC-160). HR sees W-29 to W-36 and W-40 only. W-39 "tell your Alvora contact" has no reader in the HR card until she decides; **the card needs new words or a layout she has not seen** |
| **e** | **What "work waiting rose" means, and what is stored.** | **A)** One whole number per person: the total of the parts the bell counts (security PRIV-3). **B)** One number per part, push on a rise in any part (DevOps OPS-56 (3), OPS-41) | **Security: A** (storing counts per part would record a person's role; one total per person). **DevOps: B** (one part up and one down would cancel in a total). **What each means for a person:** under A, one item done and another arriving in the same 5-minute window leaves the total unchanged, **so no push**, though the new item is in the bell. Under B, that case pushes. **For a CXO** (the bell counts kinds) A and B give different pushes (AC-147). | **A is built** (smaller store; AC-145). **AC-146 is built only if she picks B**, and then AC-21 and AC-159 widen the allowed fields |
| **f** | **A push about a Desk-only row opens the portal's Notifications page, which does not list that row** (01c section 8 item 7). For an office login "You have something new" can lead to a page with nothing new | **A)** Accept. **B)** Office logins land on Desk's own notification list (a second tap path to guard; the worker holds no per-person data, so it cannot choose by kind or person: the page would have to redirect after the tap). **C)** Show office-bell rows on the portal Notifications page (a design change) | **Security: no change to SEC-5**; "a second tap target would be a second path to guard"; for the designer. **DevOps: no view.** **PM: ask for design** (brief v2 §7). Me: A for the pilot, measure | **A is built** (AC-154). **No words exist for B or C**; both need a design and her yes |
| **g** | **Still open from v1, unchanged** (v1 item numbers) | **1** a push with no body: not proven on a real Android Chrome (AC-R5). **2** where the stop-all key lives (one per environment or one per site). **4** W-12 "Sign out removes this" is true only for the two portal sign-out links (accepted as part of decision 3). **6** log grain: now one line per check and one per batch (OPS-61), still waiting. **7** the 2-hour push lifetime capped at 9 pm (AC-55). **8** the watcher's name, the pilot company, the key's contact address, her word to create the key (dev first, production second), her word for the one production outbound request, counsel Q-C1 to Q-C4. **9** drop the per-browser "last success" (recommended). **10** `/hrms-employee-next` (AC-83). **11** return address after sign-in. **12** the HR "channel failing" line (no words). **13** residual risks R2 to R5 and the new R7, R8, R9 (R7 timing, R8 daily 7 am pattern, R9 push services see the pattern) | See `01c` and `07` | Defaults as in v1 and in `01c` section 9. **v1 item 5 (who may send) is withdrawn**: every kind pushes now. **v1 items 3 and 15 are replaced by d and h3** |
| **h1** | **Evening edge (my finding).** A row made between about 8:52 pm and 8:59 pm is checked after 9 pm and **never pushed** (both the row's time and the check's time must be inside 07:00:00 to 20:59:59). W-41 and W-42 speak only about sending from 9 pm | **A)** Accept; a sender can use Send later. **B)** Reword the hint to start earlier (needs her yes on new words) | None (not seen by either agent). Me: A | A: AC-54 pins it |
| **h2** | **Morning edge (my finding).** DevOps: "nothing is counted in quiet hours; the first check after 07:00 stores counts and pushes nothing for them" (OPS-56 (5)). So work that arrives between 07:00 and the first check (about 07:05) is absorbed into the starting count and **not pushed**. Security allows another way: keep the stored figure up to date through the night without sending (PRIV-6), which costs checks at night | **A)** Take the starting count at the first daytime check (DevOps). **B)** Keep counting at night without sending | DevOps: A. Security: either. Me: A (cheaper; the loss is 5 minutes of arrivals) | AC-158 pins whichever the engineer picks |
| **h3** | **Success measures cannot be built as written.** Brief v2 §8: "pushes per opted-in person per week, by persona, from the send log (counts, no words)". The log holds counts per check, not per person, and security forbids a per-person history (PRIV-3, 01c section 10). Also **"your bell" in W-2 and W-9** means the portal bell; for an office login the push may come from the Desk bell | **A)** Measure in total only: pushes a week from the log divided by the head-count (visible to the System Manager). **B)** Add a per-person weekly counter (against security). **C)** Drop the measures. **For the wording:** keep, or reword for office logins (needs her yes) | PM brief v2: the measure. Security: no per-person history. Me: A; keep the words and let counsel (Q-C1) judge | Nothing built for the per-persona measure; **brief v2 kill criteria 7 and 8 cannot be read from data until she decides** |

**Residual risks she has not accepted** (01c section 12): R2 (Administrator and a tenant System Manager can read push addresses by SQL; useless without our key; also the per-person figure), R3 (HR watches the count change), R4 (Chrome shows the site address on the lock screen), R5 (a leaked key shows the fixed line on every tenant of that environment), **R7 (a phone lights up close to the moment a colleague files a request or HR decides)**, **R8 (a daily 7 am push while a held day is open, visible on a shared phone)**, **R9 (the push services see that pattern)**. Security recommends accepting R2, R3, R7, R8; R4 cannot be removed; R5 is bounded. R6 (no watcher) is open.

## 16. Traceability

**Status key:** **covered** = has an AC (named). **release check** = an `AC-R`. **waiting** = waiting for the user's decision (item). **not adopted** = out by her recorded decision. **superseded** = replaced by a later item (named). Nothing is "covered" unless a test or check is named.

### 16.1 Her decisions (`00-decisions.md`)

| Source | Story | ACs | Status |
|---|---|---|---|
| Brief gate 1 (HR announcements only) | - | - | **superseded** by "Scope v2 settled" |
| Brief gate 2: opt-in per person, switch per company, both off | US-2, US-8 | AC-7, AC-11, AC-13, AC-58 | covered |
| Brief gate 3: sign-out removes; never-signed-out accepted | US-10 | AC-77, AC-80, AC-82 | covered (limit: waiting g4) |
| Brief gate 4: direct web push, own key, no relay | US-3, US-5 | AC-32, AC-100 | covered (package: waiting g1) |
| Brief gate 5: one key pair per environment, on her word | US-15 | AC-24, AC-R1 | release check |
| Brief gate 6: no sending 9 pm to 7 am | US-7 | AC-53, AC-54, AC-56 | covered |
| Brief gate 7: HR count, hidden under 5 | US-11, US-16 | AC-87, AC-91 | covered |
| Brief gate 8: one fixed line | US-18 | AC-25, AC-26, AC-32, AC-106, AC-120 | covered |
| Brief gate 9: stop-all, built first | US-1 | AC-1 to AC-6 | covered (place: waiting g2) |
| Brief gate 10: log line per send; "last successful send"; watcher not named | US-6, US-15 | AC-49, AC-48, AC-89, AC-R11 | covered; watcher waiting g8; who sees the time waiting d |
| Brief gate 11: dev then one company | US-15 | AC-R10, AC-R11 | release check; company waiting g8 |
| Brief gate 12: counsel before a real company | US-15 | AC-R12 | release check; waiting g8 |
| Design Q1 "Not now" in the browser | US-8 | AC-65, AC-81 | covered |
| Design Q2 no 7 am catch-up | US-7 | AC-56, AC-111, AC-151 | covered |
| Design Q3 tell HR at night | US-12 | AC-93, AC-94 | covered (edge h1) |
| Design Q4 next person removes first person's silently | US-10 | AC-80 | covered |
| Design Q5 who watches | US-15 | AC-R11 | waiting g8 |
| Design Q6 no card in the phone app | US-9 | AC-73 | covered |
| Design Q7 words agreed (v3, then v4) | all UI | AC-58 to AC-96, AC-161 | covered (section 11) |
| Design Q8 explain sheet before Chrome | US-8 | AC-61, AC-62 | covered |
| Scope change: "everything that goes to the bell goes to the phone" | US-5, US-23, US-24, US-25 | AC-108 to AC-158 | covered |
| Brief v2 gate 1: both halves in this slice | US-23, US-24 | AC-122 to AC-151 | covered |
| 23 Dec answer 1: both bells (portal and office) | US-25 | AC-152, AC-153 | covered |
| 23 Dec answer 2: loans, grooming, waive-offs stay in | US-23 | AC-123, AC-124, AC-126, AC-129 | covered; counsel Q-C4 waiting |
| 23 Dec answer 3: held day every morning until fixed | US-23 | AC-130 | covered; R8 waiting |
| 23 Dec answer 4 / "keep quiet hours, no daily limit" | US-5, US-7 | AC-113, AC-53, AC-56 | covered |
| 23 Dec answer 5: read-only count run on DTC | - | - | done (section 9); not run by me |
| Scope v2 q2: Desk rows only to office logins | US-20, US-25 | AC-152, AC-155 | covered |
| Scope v2 q3: v4 words, L3 "You have something new"; W-47 to W-50 not adopted | US-4, US-8 | AC-25, AC-26, AC-106, AC-161 | covered |
| Out of scope: push in the Android app | - | AC-73 | not adopted, her decision |

### 16.2 Brief v2 lines (`01-product-brief-v2.md`)

| Brief line | Story | ACs | Status |
|---|---|---|---|
| §0 Bad news 1: the bell is two things, only one stored | US-23, US-24 | AC-122 to AC-151 | covered |
| §0 Bad news 2: reversing "no hook on the shared DocType" | US-5 | AC-108, AC-116, AC-35 | covered (a check, not a hook; waiting a) |
| §0 Bad news 3: renewed rows | US-23 | AC-130 | covered |
| §0 Bad news 4: Desk-only rows | US-25 | AC-152, AC-155 | covered |
| §1 rows 1 to 8: the 8 kinds | US-23 | AC-122 (1), AC-123 (2, 2b), AC-124 (3), AC-125 (4), AC-126 (5), AC-127 (6), AC-128 (7), AC-129 (8) | covered |
| §1 Desk-only list (policy new version, "away", KPI update, missing KRA, data review, app-code alerts, joiner copies, expense bills, locked objectives, document chase) | US-25 | AC-152, AC-155 | covered by type for office logins; **not tested one writer at a time** (11 writers, 2 not opened by PM) |
| §2 the 12 parts: leave, expense, goal updates, attendance fixes, shift, waive-off, policies, documents, loans, check-ins, joiners | US-24 | AC-133 to AC-143 | covered (one AC per part) |
| §2 "My requests (not counted)" | US-24 | AC-144 | covered; waiting c |
| §3 options A, B1, B2, C | US-5 | AC-108 to AC-121 | **superseded** by her choice "both in this cycle" and DevOps's sweep (waiting a) |
| §4 lock-screen L1 to L4 | US-4, US-18 | AC-25, AC-26, AC-106, AC-120, AC-161 | covered: L3 agreed; L1, L2, L4 not adopted |
| §5 volume: merge needed | US-4, US-5 | AC-28, AC-110, AC-R5 | covered |
| §5 cap needed for HR | US-5 | AC-110, AC-113 | covered as one push per check; **no cap**: her decision |
| §5 per-kind off switch not doing | - | - | not adopted (her "everything") |
| §5 quiet hours; time zone | US-7 | AC-53, AC-57, AC-R4 | covered |
| §5 a 5,000-person notice | US-5 | AC-38, AC-110, AC-117, AC-R14 | covered |
| §6 words that must change | US-8 | AC-161, section 11 | covered (v4) |
| §7 persona scenarios | - | see 16.7 | covered, with waiting |
| §8 Kano; success; kill criteria 7 to 10 | - | AC-110 (7 partly), AC-120 (9), AC-R17 and section 9 (10) | 7 and 8 **waiting h3**; 9 covered; 10 covered by section 9 numbers |
| §8 out of scope (Android app push, per-person settings, dashboard, digest, pictures, email, Hindi) | - | AC-73, AC-161 | not adopted; **the Desk bell is now IN scope by her answer** |
| §9 what this does to the documents | - | - | information |
| §10 subtract pass | - | - | information |
| §11 asks 1 to 8 | - | section 15 | answered by her 23 Dec (1 to 7; 8 words: v4 agreed) |
| v1 brief lines still standing | | | |
| §1 Job; §2 Pain (email muted; bell the only channel) | US-5 | AC-1, AC-26, section 11 "no email" | covered |
| §3 Will NOT do: off switch to phone settings; admin switches on for all; names, pay, reasons on the lock screen | US-8, US-18 | AC-64, AC-13, AC-14, AC-58, AC-32, AC-106 | covered |
| §6 Employee: calm ask never at load; turn off in one tap; shared phone "On for Anita"; HR switch and count | US-8, US-10, US-2, US-11 | AC-58, AC-59, AC-64, AC-62, AC-77, AC-7, AC-87 | covered |
| §6 Hindi; line manager grouped push; HR push for joiner steps and data to review; CXO anything | - | - | Hindi and grouped push: **not adopted**, her decision. HR joiner and data-review: now covered by AC-143 and AC-152. CXO: now covered by AC-147 |
| §7 WOW: lock screen, tap opens Notifications; "within a minute" | US-4 | AC-26, AC-27, AC-106 | covered; "within a minute" **is not an AC** (5 to 8 minutes, AC-119) |
| §7 iPhone line | US-9 | AC-71, AC-R6 | covered |
| §8 Validate / Before shipping (push listener, one table, switch, stop-all, log line, dead phones deleted, queue not in a save, counsel on ask wording, one library, own key) | US-1 to US-6, US-14, US-15 | AC-1 to AC-30, AC-45, AC-35, AC-100, AC-R1, AC-R12 | covered |
| §9 Adoption measure | US-11 | AC-87 | covered in part; waiting h3 |
| §9 Quality measure: 0 wrong-person pushes | US-17, US-20, US-21, US-22 | AC-33, AC-80, AC-105, AC-148, AC-155, AC-156 | covered |
| §11 Regulatory: DPDP notice; address personal; delete on leaving | US-8, US-13 | AC-58 to AC-62, AC-97, AC-R12 | covered; ⚠ Q-C1, Q-C2 |
| §15 Risks 1 to 6; Kill 1 to 6 | all | AC-105, AC-25, AC-30, AC-R3, AC-R1, AC-68, AC-93, AC-R12 | covered; kill 2 and 3 (adoption, turn-offs) waiting h3 |

### 16.3 Prototype v4 screens and words in use

Every screen of `prototype-v4` (the "Screens" list, 26 entries) and the ids it shows.

| Screen | ACs | Words | Status |
|---|---|---|---|
| 1 Ask strip | AC-58, AC-59, AC-60 | W-1, W-5, W-6 | covered |
| 1b Explain sheet | AC-61 | W-43, W-2, W-3, W-4, W-6, W-44 | covered |
| 2 Chrome's own box (not ours) | AC-59, AC-62 | none | covered |
| 3 Turning on | AC-62 | W-7 | covered |
| 4 On | AC-62 | W-8, W-12 | covered |
| 4b On, details | AC-63 | W-8, W-9, W-10, W-12, W-11, W-46 | covered |
| 5 Could not turn on | AC-66 | W-15, W-16 | covered |
| 6 After Not now | AC-64, AC-65, AC-67 | W-13, W-14 | covered |
| 7 Blocked | AC-68 | W-17, W-45 | covered |
| 7b Blocked, How to fix | AC-69 | W-18, W-19, W-20, W-46 | covered; AC-R6 |
| 8 / 8b Browser cannot do it | AC-70 | W-21, W-22, W-46 | covered |
| 9 / 9b iPhone | AC-71 | W-23, W-24, W-46 | covered; AC-R6 |
| 10 Company switch off | AC-72 | none | covered |
| 11 Inside the Alvora phone app | AC-73 | none | covered |
| 12 Lock screen, L3 | AC-25, AC-26, AC-106, AC-120 | W-27, W-28 | covered |
| 12b Lock screen, L2 (two lines) | AC-161 | W-47, W-48 | **not adopted** (her decision 23 Dec) |
| 13 Tap a notice, signed in | AC-27, AC-105, AC-163 | none | covered |
| 13b Tap work waiting, signed in | AC-27, AC-154 | none | covered; office-only tap **waiting f** |
| 14 Tap while signed out | AC-105 | none | covered; return address waiting g11 |
| 15 Anita signs out, Ravi signs in | AC-77, AC-80 | W-1, W-8 | covered |
| 16 HR switch off | AC-84, AC-85, AC-86 | W-29, W-30, W-31, W-32, W-33 | covered |
| 17 HR on, under 5 | AC-87 | W-36 | covered |
| 18 HR on, 41 people, last send | AC-87, AC-89 | W-35, W-37, W-39 | covered for System Manager; **for HR waiting d** |
| 19 HR on, nothing sent yet | AC-89 | W-38 | same as 18 |
| 20 HR stop-all | AC-5, AC-90 | W-40 | covered |
| 21 Send a notice at night | AC-93, AC-94, AC-95, AC-96 | W-41, W-42 | covered; edge h1 |
| Top-bar review switches (lock option, daily limit) | AC-161 | W-47 to W-50 | **not adopted** |

**Words not on any screen row above:** W-25 (AC-62), W-26 (AC-64), W-34 (AC-86), W-10 (AC-63). **W-1 to W-46: 46 of 46 appear in a row or an AC. W-47 to W-50: not adopted (AC-161).**

### 16.4 Security (`01c` revision 2)

| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 | US-1 | AC-1 to AC-4 | covered |
| SEC-2 | US-5, US-23, US-24 | AC-108, AC-122 to AC-143, AC-155 to AC-157 | covered |
| SEC-3 | US-5 | AC-33, AC-132 | covered |
| SEC-4 | US-4, US-5, US-18 | AC-25, AC-26, AC-32, AC-106, AC-120 | covered (waiting g1 for the body) |
| SEC-5 | US-4, US-17 | AC-27, AC-105, AC-163 | covered; section 8 item 7 = waiting f |
| SEC-6 | US-3 | AC-12 to AC-17 | covered |
| SEC-7 | US-5 | AC-40 | covered |
| SEC-8 | US-3 | AC-18, AC-19 | covered |
| SEC-9 | US-3, US-16 | AC-20 | covered |
| SEC-10 | US-13 | AC-97, AC-98 | covered |
| SEC-11 | US-10 | AC-77, AC-78, AC-79 | covered |
| SEC-12 | US-10, US-17 | AC-80 | covered |
| SEC-13 | US-14 | AC-101, AC-104, AC-50 | covered |
| SEC-14 | US-6 | AC-49, AC-50 | covered |
| SEC-15 | US-5, US-23 | AC-34, AC-35, AC-130 | covered |
| SEC-16 | US-6 | AC-49 | covered |
| SEC-17 | US-23, US-22 | AC-131, AC-155, AC-156, AC-157 | covered |
| SEC-18 | US-25, US-20 | AC-152, AC-153, AC-155 | covered |
| SEC-19 | US-24, US-21 | AC-148, AC-149, AC-150, AC-144 | covered |
| SEC-20 | US-5 | AC-110 (first half, built); AC-121 (second half) | first half covered; **second half waiting b** |

### 16.5 Privacy (`01c` revision 2)

| ID | Story | ACs | Status |
|---|---|---|---|
| PRIV-1 | US-2, US-19 | AC-7, AC-8 | covered |
| PRIV-2 | US-8 | AC-13, AC-58, AC-59 | covered; ⚠ Q-C1 |
| PRIV-3 | US-3 | AC-21, AC-159 | covered; waiting e (what is stored) |
| PRIV-4 | US-11, US-16 | AC-87, AC-88, AC-91 | covered |
| PRIV-5 | US-11, US-16 | AC-48, AC-89, AC-160 | **waiting d**; fail-closed default built |
| PRIV-6 | US-7 | AC-53, AC-54, AC-55, AC-56, AC-111, AC-151, AC-158 | covered |
| PRIV-7 | US-13 | AC-45, AC-97, AC-159 | covered; ⚠ Q-C2 |
| PRIV-8 | US-8, US-10 | AC-65, AC-81 | covered |

### 16.6 DevOps (`07` sections 1 to 3b; the later item governs; "superseded" is stated)

| ID | ACs | Status |
|---|---|---|
| OPS-1 | AC-100 | covered |
| OPS-2 | AC-R3 | release check (superseded by OPS-34) |
| OPS-3 | AC-21 | covered (per-browser last success dropped, g9) |
| OPS-4 | AC-45 | covered |
| OPS-5 | AC-35, AC-38 | covered (re-aimed at the check by OPS-25) |
| OPS-6 | AC-3, AC-R1, AC-104 | covered |
| OPS-7 | AC-24, AC-R1 | covered |
| OPS-8 | AC-1 to AC-11 | covered |
| OPS-9 | AC-25 to AC-29 | covered |
| OPS-10 | AC-102 | covered |
| OPS-11 | AC-103 | covered |
| OPS-12 | AC-50, AC-104, AC-R1 | covered |
| OPS-13 | AC-12, AC-13, AC-20 | covered |
| OPS-14 | AC-49, AC-50 | covered (grain by OPS-61) |
| OPS-15 | AC-12 | covered |
| OPS-16 | AC-7, AC-8, AC-9 | covered |
| OPS-17 | AC-1, AC-4 | superseded by OPS-24; g2 |
| OPS-18 | AC-48, AC-89 | superseded by OPS-47 and OPS-61; waiting d |
| OPS-19 | AC-53, AC-57 | covered |
| OPS-20 | AC-65, AC-81 | covered |
| OPS-21 | AC-80 | covered |
| OPS-22 | AC-56 | covered |
| OPS-23 | AC-93 to AC-96 | covered |
| OPS-24 | AC-1, AC-4, AC-6 | covered (3b: read at every check, batch, chunk) |
| OPS-25 | AC-35, AC-36, AC-116, AC-117 | covered (3b: the per-notice job **withdrawn**; one check per site) |
| OPS-26 | AC-38, AC-R14 | superseded by OPS-56 and OPS-57 |
| OPS-27 | AC-45, AC-46, AC-47, AC-118 | covered |
| OPS-28 | AC-53, AC-54, AC-R4 | covered (two clocks) |
| OPS-29 | AC-55 | covered; waiting g7 |
| OPS-30 | AC-28, AC-120 | covered (tag); the per-person cap part **withdrawn** |
| OPS-31 | AC-32, AC-100, AC-R5 | covered; waiting g1 |
| OPS-32 | AC-100 | fallback; waiting g1 |
| OPS-33 | AC-100 | covered |
| OPS-34 | AC-R3 | release check; production waiting g8 |
| OPS-35 | AC-R1, AC-R2 | release check; waiting g8 |
| OPS-36 | AC-3, AC-50, AC-101 | covered |
| OPS-37 | AC-R9 | release check |
| OPS-38 | AC-R8 | release check |
| OPS-39 | AC-39, AC-21 | covered |
| OPS-40 | AC-R7 | release check |
| OPS-41 | AC-17, AC-18, AC-97, AC-21, AC-159 | covered (3b: two more fields); leaver rule: Q-C2 |
| OPS-42 | AC-20, AC-23 | covered |
| OPS-43 | AC-22 | covered |
| OPS-44 | AC-102, AC-R16 | covered; release check |
| OPS-45 | AC-25, AC-26, AC-30 | covered |
| OPS-46 | AC-49 | superseded by OPS-61 |
| OPS-47 | AC-48, AC-51, AC-89; second sentence AC-52 | covered in part; waiting d and g12 |
| OPS-48 | AC-R11 | release check; waiting g8 |
| OPS-49 | AC-6, AC-R15, section 10 | covered; release check |
| OPS-50 | AC-R10 | release check |
| OPS-51 | AC-103 | covered |
| OPS-52 | AC-108, AC-116 | covered; waiting a |
| OPS-53 | AC-53, AC-109, AC-114, AC-115 | covered |
| OPS-54 | AC-110, AC-111 | covered |
| OPS-55 | AC-28, AC-110, AC-120, AC-R5 | covered (Topic: "Consider", proved on a phone) |
| OPS-56 | AC-133 to AC-151 | covered; per part vs total waiting e |
| OPS-57 | AC-R14, AC-R17 | release check |
| OPS-58 | AC-127, AC-130 | covered |
| OPS-59 | AC-53, AC-119 | covered; **waiting a** (the 5 to 8 minutes) |
| OPS-60 | AC-110, AC-118, AC-51, AC-117 | covered; **waiting b** |
| OPS-61 | AC-48, AC-49, AC-51, AC-89 | covered; "last successful send" visibility waiting d |
| OPS-62 | AC-R16 | release check |
| OPS-63 | AC-103 and the ten: (1) AC-108, (2) AC-110 and AC-111, (3) AC-53, (4) AC-130, (5) AC-114, (6) AC-109, (7) AC-149, (8) AC-155 and AC-152, (9) AC-146 (only if per part), (10) AC-4 | covered |

**OPS items traced: 63 of 63** (superseded ones are marked; none without an AC).

### 16.7 Persona scenarios

Carried from v1 (all stand unless replaced) and from brief v2 section 7, under the three headings. **Scenarios I added while doing the gap analysis and the cross-module check are marked Z.**

**Cross-functional impact**

| Scenario | Story | ACs | Status |
|---|---|---|---|
| CF-1 Person leaves or login disabled | US-13 | AC-97, AC-98, AC-33 | covered |
| CF-2 Manager change or transfer to a company with the switch off | US-5, US-13 | AC-99, AC-33, AC-148 | covered |
| CF-3 Other features write notices (grooming, held-day, loan, punch-fix) | US-23 | AC-122 to AC-129 | covered (now pushed on purpose; was a "must not") |
| CF-4 Email stays muted; the bell stays the record | US-5 | AC-1, section 11 | covered |
| CF-5 Exports and reports unchanged | US-11 | AC-91, AC-92 | covered |
| CF-6 Payroll, attendance, appraisals: no figure ever sent | US-18 | AC-32, AC-106 | covered |
| CF-7 A push from a scheduled job can be minutes late | US-7 | AC-54, AC-55, AC-119 | covered; waiting a |
| CF2-1 A hook on the shared Notification Log sees every Frappe row (902 Desk rows at one tenant) | US-23 | AC-131, AC-156 | covered: one shared test, `for_user` only |
| CF2-2 Writers that insert one by one in a long job and commit later | US-5 | AC-114 | covered |
| CF2-3 Org change mid-flow (manager changes, transfer, leaver) | US-21 | AC-33, AC-148 | covered: checked at send time |
| CF2-4 Held-day renewals: bell lights daily, does the phone? | US-23 | AC-130 | covered (her answer: every morning); R8 waiting |
| CF2-5 "Closed" waive-off rows are written when the person next opens the app | US-23 | AC-129 | covered; accepted |
| CF2-6 A kind added to `NOTICE_DOCTYPES` later | US-14 | AC-162 | covered |
| CF2-7 Payroll, attendance, appraisal data unchanged | US-18 | AC-32, AC-106 | covered |
| Z-1 The 3 am "document expired" job writes 96% of all rows | US-7 | AC-111 | covered; job stays at night (FYI to her; ticket advised) |
| Z-2 Scheduler stopped, deploy, cache flush, restore | US-5 | AC-109, AC-115 | covered |
| Z-3 One scheduled check runs every site: cost with nobody opted in | US-5 | AC-108 | covered |
| Z-4 The check running `parts()` for a person uses the session's rights | US-24 | AC-148, AC-150 | covered |

**Persona usage bias**

| Scenario | Story | ACs | Status |
|---|---|---|---|
| UB-1 Shared phone, second person signs in | US-10, US-17 | AC-77, AC-80, AC-105; AC-82 | covered; waiting g4 |
| UB-2 One person on phone and laptop | US-8 | AC-43, AC-64 | covered |
| UB-3 Person taps Block | US-9 | AC-68, AC-69 | covered |
| UB-4 iPhone user | US-9 | AC-71 | covered |
| UB-5 Hindi-first | - | - | not adopted, her decision (later) |
| UB-6 HR never opens Desk, works in bulk | US-11 | AC-84 | covered |
| UB-7 Manager with 40 reports, CXO once a month | US-5 | AC-110, AC-147 | covered |
| UB2-1 HR person in bulk on a busy day (waive-off row per HR user) | US-5 | AC-110, AC-113 | covered; "they may switch push off" is the risk (waiting h3) |
| UB2-2 Manager with 40 reports (waive-off FYIs) | US-5 | AC-110, AC-129 | covered (her answer: FYIs stay in) |
| UB2-3 Employee who opens the portal daily: push for something already read | US-23 | AC-132, AC-163 | covered |
| UB2-4 CXO once a month: push on a kind turning on | US-24 | AC-147 | covered; waiting e |
| UB2-5 Shared phone, never signed out: more kinds on the wrong screen | US-17 | AC-82, AC-105 | covered; accepted v1 (R1) |
| UB2-6 Work-owed push opens where? | US-4 | AC-27, AC-154 | covered (Notifications); office-only tap **waiting f** |
| Z-5 Office login with 308 rows a day | US-5 | AC-112 | covered |
| Z-6 Portal-only login with a Desk-only row | US-20 | AC-155 | covered |
| Z-7 Office login taps and finds nothing new | US-25 | AC-154 | **waiting f** |

**Persona psychology**

| Scenario | Story | ACs | Status |
|---|---|---|---|
| PS-1 "My company is watching my phone" | US-8, US-16 | AC-61, AC-32, AC-91 | covered |
| PS-2 HR sees who turned push on | US-16 | AC-87, AC-91, AC-160 | covered |
| PS-3 Blocked or off: simply not told | US-9 | AC-64, AC-68 | covered |
| PS-4 Ignored or turned off: no blame, no repeat, no "ignored" mark | US-5, US-8 | AC-34, AC-46, AC-21, AC-65 | covered |
| PS-5 A manager asks HR "did she see it?" | US-16 | AC-91, AC-92 | covered |
| PS-6 Night buzz feels like work after hours | US-7 | AC-53, AC-55, AC-56, AC-93 | covered |
| PS2-1 "A phone buzz about a loan or a grooming mark": the fact of a buzz is a signal to a bystander | US-18 | AC-106, AC-120, AC-126, AC-123 | covered by the fixed line; **⚠ Q-C4 waiting for counsel** |
| PS2-2 Held-day push every morning feels like nagging and blame | US-23 | AC-130 | covered as her decision; **R8 waiting** |
| PS2-3 A push for "nothing for you to do" teaches people to ignore push | US-23 | AC-129 | covered as her decision ("everything"); kill criterion 7 and 8 waiting h3 |
| PS2-4 A manager's push about a report's grooming waive-off: the report may feel watched | US-18 | AC-32, AC-129 | covered (text is generic) |
| PS2-5 "Something is waiting for you" every few hours: work follows me home | US-7 | AC-53, AC-56, AC-110 | covered by quiet hours and one push per check; **no cap by her decision** |
| Z-8 Done one, new one arrives: the person misses a push | US-24 | AC-145, AC-146 | **waiting e** |
| Z-9 Row at 8:55 pm never pushed, no words about it | US-7 | AC-54 | **waiting h1** |
| Z-10 Work at 07:01 absorbed into the starting count | US-7 | AC-158 | **waiting h2** |
| Z-11 "Your bell" for an office login means two different bells | US-8 | section 11 (e) | **waiting h3** |

### 16.8 Gaps (items with no AC)

- Brief v2 §8 per-persona success measure and kill criteria 7 and 8: **no AC; waiting h3.**
- OPS-47 second sentence (the HR "channel failing" line): **not built; waiting g12.** AC-52 states it.
- AC-83 (`/hrms-employee-next`): **waiting g10.**
- Z-7 / AC-154 for options B and C of f: **no AC until she chooses.**
- Brief v2 §1 Desk-only list is covered **by type** (AC-152), **not one writer at a time.**
- R4 (Chrome shows the site address): **cannot be removed; accepted or not by her.**

No other brief line, screen, SEC, PRIV, OPS item or scenario is without an AC.

## 17. Open questions, assumptions, handoff

### Open questions (owner and what each blocks)

| Question | Owner | Blocks |
|---|---|---|
| Items a to f, g and h1 to h3 of section 15 | She (security, DevOps and the engineer advise as listed) | a: AC-119 and the trigger; b: AC-121; c: AC-144; d: the HR card; e: AC-21, AC-145 to AC-147, AC-159; f: AC-154. **None blocks days one to three (US-1, US-2, US-3)** |
| Where do the per-person fields live: on each subscription row (DevOps OPS-41) or per person (security PRIV-3)? Must hold the same value for every browser of one person | Engineer, security to confirm | AC-21, AC-159 |
| Does `grooming.hr_scope` use the session anywhere? If so SEC-17's portal test must also run with the session switched, as SEC-19 does (security says not read) | Engineer | AC-131 |
| Does any writer insert `Notification Log` rows with raw SQL or `bulk_insert`? The check reads rows so it would still see them; the check needs `creation` and `read` set correctly | Engineer | AC-130, AC-131 |
| How the DTC count classed "office" and "portal-only" logins (if not by `user_type`, its 10 and 290 may not match SEC-18) | Coordinator session who ran it | AC-111, AC-155 figures |
| Is the HR card guard "HR Manager of that company, System Manager, Administrator" what `01b` asked (not HR User)? v1 read it; `permitted_companies` includes HR User | Engineer | AC-84 |
| Frappe's `frappe.conf` merges site config over the shared config | Engineer | g2 |
| Did `ux-learnings.md` get the 10% rule and P13? | UX designer | nothing |

### Assumptions

- `[ASSUMPTION]` The ask strip shows to every signed-in portal person in a company with the switch on, including CXO and HR.
- `[ASSUMPTION]` 10 subscribe calls an hour per person (OPS-43's estimate); 2 hours of push lifetime (OPS-29's estimate).
- `[ASSUMPTION]` A held-day renewal fires no document hook (inferred from `frappe.db.set_value` at `held_reminders.py:288`; the check reads `creation`, so it does not depend on this).
- `[ASSUMPTION]` One tag with `renotify` off replaces a shown notification with no second buzz (needs a real phone, AC-R5).
- `[ASSUMPTION]` The production scheduler ticks every 4 minutes (memory note from Sep; not re-read).
- `[ASSUMPTION]` The DTC split of 10 office and 290 portal-only logins used `user_type`.
- `[ASSUMPTION]` The first call of `parts()` after a restart is slow (3.4 s locally); the 240 s stop covers it.
- `[ASSUMPTION]` Chrome on Android, desktop and a home-screen install behave alike.
- `[ASSUMPTION]` `{when}` in W-37 uses the portal's usual date style.

### Subtract pass

I read my own output once more asking only what I could delete and still meet her decisions.

**Removed:** a story and ACs for the 10-minute gap (it is one AC and optional, [D b]); an AC for a second tap target (no words exist; [D f]); a separate AC for each of the DTC "Desk-only" writers (AC-152 covers them by type); a per-kind tray entry, per-kind allow-list and per-person daily counter (her "everything" and "no daily limit"); an AC for "the brief's within a minute" (not true); an HR "channel failing" line (still held); v1's AC-31 and AC-37 (false or replaced). **Not removed because it fails the test:** the 11 per-part ACs (she said "one per part"), the 8 per-kind ACs, the parity tests (a bell and a phone that disagree is the biggest risk), the per-person state (without it a restore pushes everyone). **Cost ladder check:** nothing here needs a new app, a cache or a second table.

### Not checked by me

dev, production and every tenant (version, time zone, log level, egress, `BACKUP_BUCKET`, scheduler tick); any real phone or browser (body-less push, tag replacement, Topic, unblock steps, iPhone steps, sign-out unsubscribe); the real push-service host names; `hrms-employee-next`; the bodies of `grooming._notify`, `leaver_report._tell`, `advance_loans._notice`, `goal_checkins._tell`, `attendance_waiver.tell`, `joiner_joined` (I read names and line numbers, and what `01-product-brief-v2.md` and `01c` say they do); `grooming.hr_scope`; Frappe itself (I rely on `01c` C20 to C26 and `07` for how `Notification Log` writes, `set_user` and the Desk test behave); whether `origin/dev` moved after ba9ba4ad; `compliance-feature-map.md`; `ux-learnings.md`; Company change tracking; the DTC figures (not run by me); any cost number for the check on real data (all estimates).

### Ready check (Definition of Ready, `definition-of-ready-done.md`)

| Box | Result | What is missing |
|---|---|---|
| Brief: one named user, one outcome | pass | |
| Brief: job in the user's words | pass | "everything that goes to the bell goes to the phone" |
| Brief: competitive analysis, labelled | pass | In v1; brief v2 adds none |
| Brief: Kano class, proxy marked | pass | Proxy, two requests, both hers |
| Brief: persona enhancements decided | pass | v1 list stands; brief v2 §8 out of scope |
| Brief: WOW named | pass | "Within a minute" has no number I can test; the real number is 5 to 8 minutes (waiting a) |
| Brief: workflow flowchart, every branch | pass | `01-flowchart.mmd` and section 3.1 |
| Brief: out of scope written | pass | Android app push; Hindi; per-person settings; dashboard |
| Brief: she approved | pass | 22 Dec "build this as recommended"; 23 Dec "Both in this cycle"; "yes to all three, keep quiet hours, no daily limit" |
| Design: clickable prototype reviewed | pass | `prototype-v4`, "Agreed", L3 |
| Design: feedback logged in `ux-learnings.md` | **not checked** | I did not open it |
| Design: every state designed | **partial** | **Not designed:** the office-only tap (f); the HR card without the last-send lines (d); the words for the evening edge (h1) |
| `01c` written, SEC and PRIV numbered | pass | 20 SEC, 8 PRIV (revision 2) |
| `07` sections 1 to 3b written, OPS numbered | pass | 63 OPS |
| Gap analysis done, verified in source | pass | Against `origin/dev` ba9ba4ad; Frappe not re-read by me |
| Epic and stories: personas, INVEST, sized, linked | pass | 25 stories, 75 points, none is 8 |
| Every story has a Given/When/Then with an oracle | pass | See the counts at the top |
| Traceability complete | **partial** | Every brief v2 line, prototype v4 screen and word, SEC, PRIV, OPS 1 to 63 and persona scenario is traced; **waiting items:** a, b, c, d, e, f, h1 to h3, g (section 16.8) |
| Permission matrix with negatives | pass | Section 6 |
| State diagram with actors, guards, refused actions, ACs | pass | 3.2 and 3.3 |
| Edge cases listed | pass | Section 8 |
| NFR numbers specific | pass | Many are estimates and say so |
| Migration stated | pass | Section 10 |
| Compliance sub-analysis present | pass | Section 14 |
| ⚠ COMPLIANCE questions have a named decider and what they block | pass | Q-C1 to Q-C4 |
| No prohibited capability | pass | No AI, no behavioural monitoring, no read tracking |
| Existing Frappe app installed? | not applicable | One pip package, no app |
| Open questions have owners; none blocks day one | pass | US-1, US-2, US-3 can start now |

**Verdict: conditionally ready, not ready for the whole slice.** Missing before the **send path and HR card** are finished: her answers to a, d, e, f (they change what is built or shown), and b (adds one optional AC). Before the **dev pilot:** the key word, the watcher's name, the contact address, the dev egress check, dev time zone. Before **any real company:** Q-C1 to Q-C4, the pilot company, R7 to R9 accepted or not, and a timed check on real data (AC-R14, AC-R17).

### Handoff note

**To the engineer.** Build US-1 first and prove it fails before it passes. Names of the DocType, its fields, the Company fields, the stop-all key, the scheduled entry, the shared "would your bell show this" function and the endpoints are yours to choose; I typed none I had not read. **Traps:** (1) move the filters out of `notices_feed` into one function and call it from both; do not copy them. (2) The check must read `creation` and `read`, not `modified` or insert events: the held-day renewal is a direct database write. (3) `parts()` must run with the session switched to the person and switched back in a `finally`; count only; no write while switched. (4) A run commits per chunk of 200 elsewhere: use the 10-minute look-back and the person's last-pushed-row time (AC-114). (5) The existing `notices` log line may write nothing outside the dev server (01c C9): prove the new line lands (AC-49). (6) Keep the push address out of every URL and every traceback. **To the test engineer.** Every AC must be seen to fail first. The navigation is in section 7. Seed one person of each shape: portal-only, office, approver, HR, CXO, leaver. **To security and the reviewer.** Please read AC-109, AC-114, AC-131, AC-148 to AC-150, AC-155 to AC-157 and section 15 a to f first.
