---
slice: 201-portal-chrome-push
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-22
status: draft
inputs: [00-source-request.md, 00-decisions.md, 01-product-brief.md, 01-flowchart.mmd, 01a-ux-opportunities.md, 01b-ux-design.md, prototype-v3/index.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md]
---

# Slice 201 - Chrome push for the portal: functional spec

Ticket ALV-764. **Risk tier 1** (it puts words on a lock screen and decides who gets what on a shared phone). Spec only. No code, no key, no push, no change to any server, tenant or bench. I am not a lawyer; every point marked ⚠ COMPLIANCE needs a human.

**Bad news first.**
1. **This spec is not fully ready to build.** Nine things wait for you (section 15). Three of them change what gets built: whether the push carries no text (decision 1), where the stop-all switch lives (decision 2), and whether the "last good send" line is shown as drawn (decision 3). I wrote the acceptance criteria so they hold either way, and mark the few that do not.
2. **Two of the inputs disagree with each other and I did not pick.** The security list of allowed stored fields (PRIV-3) leaves out the "key id" that DevOps needs (OPS-39). The DevOps "dead-channel line for HR" (OPS-47) has no agreed words in the prototype. Both are in section 15.
3. **Nothing about a real Android phone has been run.** Not the body-less push, not the Chrome unblock steps (W-18), not the iPhone steps (W-23, W-24). They are release checks (AC-R5, AC-R6).

## 0. What I read, and how I label it

| What | Where | Label |
|---|---|---|
| The slice inputs | `/Users/mac/hr-app/docs/slices/201-portal-chrome-push/`: `00-decisions.md`, brief, `01b`, `prototype-v3/index.html` (screen list, strip and sheet code, HR card code), `01c`, `07` §1-§3 | proven (read this session) |
| Code | `origin/dev` at **e6b5af8e** after `git fetch origin dev` (22 Dec 2026), read with `git show origin/dev:<path>`. Files: `alvoraa_portal/alvoraa_portal/announcements.py`, `field_app_pwa.py`, `held_day.py`, `hooks.py`, `field_app_limits.py`, `subscription.py`, `public/js/ess/portal.js`, `templates/includes/ess/frame.html`, `templates/includes/ess/parts/notifications.html`, `parts/org-settings.html`, `www/hrms-employee-next.html`, `hrms/hrms/alvoraa_hr_core/access.py`, `alvoraa_portal/requirements.txt` | proven (that commit only) |
| Frappe | Local container `hrlocal-bench`, read-only `find` and `grep` of `frappe` and `hrms`: no DocType or file with "vapid"; the only push code is `frappe/push_notification.py` and the `Push Notification Settings` DocType (the relay, per DevOps F4) | proven (local bench only). I did not re-read the relay code; I rely on DevOps F4 for what it does |
| dev, production, any tenant, any real phone or browser | not touched | **not checked** |

**Cross-module reach.** `alvoraa_portal` (all the new work: send path, DocType, endpoints, worker, portal page, Org Settings card). `hrms` (read only: `permitted_companies` in `access.py`, `HR Manager` role). `frappe` (read only: `Notification Log`, `Company`, `User`, `Employee`, site config, background queue). `erpnext` (nothing). `alvoraa_goals`, `alvox_compensation` (nothing). **HRMS domains:** none of leaves, attendance, payroll, appraisals, goals, compensation or learning change. **Org structure** is read (Employee company, status and login decide who may be pushed). Notices (slice 076, ALV-240) are the one source.

**Personas.** Employee (frontline on a phone first), HR Manager of a company, System Manager (Alvora staff, treated as CXO in `access.py`), line manager (no change), Notice Sender (the role that sends HR notices). CXO: no change.

## 1. Question the ask

The brief's problem is real and traced: email is muted on production and tenant login domains have no mailbox, so the bell is the only channel, and a person must already be in the portal to see it (brief §2). **Cause, not symptom:** the bell cannot reach a closed portal. Push answers that. **What happens after:** the HR count and "last good send" line drive one action, "tell your Alvora contact", and nobody is named for it yet (decision 10 is half-open). I do not turn that into a dashboard; I carry the open name to section 15. **Demand evidence is thin** (one request, brief §5). I do not challenge it; the brief's kill criteria already say what ends it.

## 2. Gap analysis

Cost ladder: already there, configuration, customisation, new code, new DocType, new app. No new app is proposed.

| Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|
| Know which notices to push | `_write_rows` writes one `Notification Log` row per person for each `Announcement` (type "Alert", `document_type` "Announcement") and `_send` moves the notice to Sent and commits (`announcements.py`, e6b5af8e) | **Extend**: one call after the final commit in `_send`. No new hook on the shared `Notification Log` DocType, so no other feature can push by accident (SEC-2) | S |
| Send a push to a browser | Frappe's own push goes through a relay and Firebase (`frappe/push_notification.py`, `Push Notification Settings`; DevOps F4). No web-push code or library in Frappe or `hrms` (my grep of the local bench found no "vapid") | **Drop the relay** (decision 4). **Build new**: direct sending with our own key. One new Python package, pinned (OPS-31: `py-vapid`, 1 package, or OPS-32: `pywebpush`, 11 packages, depending on decision 1) | M |
| Store a person's browser address, several per person | Nothing existing holds a list of browser addresses per person. A field on `User` or `Employee` holds one value, not up to 5 | **Build new: one DocType** (decision 5 of the brief says so; cheaper rung rejected because a Custom Field cannot hold several rows per person and any field on `Employee` or `User` would put the address where HR roles can read it). No role permission rows | M |
| Per-company switch, default off | Company custom fields with a Company `validate` hook guard are the repo's pattern (`held_day.py`: `SWITCH`, `guard_company_settings`, `_may_change_settings`; the hook list at `hooks.py` ~587-597 holds six such guards) | **Configure**: one Check custom field on `Company`, default 0, and add it to a guard with the same rule. No new settings screen | S |
| Stop-all switch without a deploy | `frappe.conf` site config; nothing for push exists | **Configure** (a config key, name chosen by the engineer) plus a read at send time. Where the key lives is open decision 2 | S |
| Show a fixed notification and open the portal on tap | The portal worker is three lines in `_PORTAL_SERVICE_WORKER` (`field_app_pwa.py`), served by `portal_service_worker` with `Cache-Control: no-cache, no-store, must-revalidate` | **Extend** that string. Nothing else registers a worker for push. The `/checkin` worker stays as it is | S |
| The ask, On, Off and error states for the employee | `panel-notifications` is drawn by `nfPaint` in `portal.js` through `drT()`; the part file holds no template words (`notifications.html` comment) | **New code** in `portal.js` on the existing panel. No new page | M |
| HR switch, count and last send | `org-held-card` in `parts/org-settings.html`, `orgLoadHeld` and `held_settings`/`save_settings` in `portal.js` and `held_day.py` are the exact shape. They save three held-day fields, so cannot be reused as they are | **New code**: one more card in the same panel, two small endpoints (read, save) | M |
| Night hint when sending a notice | `ncOpen` builds the "When" group (`Send now`, `Send later`) in `portal.js`; `notice_reach` returns what the sheet offers (`announcements.py`) | **Extend** `notice_reach` by one flag and `ncOpen` by one line | S |
| Remove push on sign-out | Both sign-out links in `frame.html` (lines 217-218 "Log out", 243-244 "Sign out") are plain links to `/logout` with an `onclick` that already clears one browser key | **Extend** both `onclick` handlers | S |
| Remove a leaver's or disabled login's rows | `hooks.py` already lists User `on_update` and Employee `on_update` handlers (for example `block_phones_for_disabled_login`, `block_devices_for_leaver`) | **Extend**: one more handler in each list, written so it cannot fail the save | S |
| Rate limit on subscribe and remove | `field_app_limits._limited(field, source, limit, window)`; `source = "user"` limits by the signed-in user, hashed | **Reuse** | S |
| Send log, count, last good send | `announcements._log` writes `frappe.logger("notices").info(...)`; 01c C9 says an `.info()` line writes nothing unless `log_level` is set | **Extend** with a line that is proven to land (SEC-16). "Last good send" is one datetime custom field on `Company`, written with a direct update (not a save, so no guard runs) | S |
| Quiet hours 9 pm to 7 am | Nothing | **New code**, small. Use Frappe's site-aware `now_datetime()` | S |
| **Recommended drop** | | | |
| Per-browser "last success" field (OPS-3) | Nothing reads it; "last good send" is per company (OPS-47) | **Drop** (security PRIV-3 asks; open decision 9; the spec builds without it) | - |
| HR "channel failing" line (second sentence of OPS-47) | The prototype has W-37, W-38, W-39 only; no words exist for it | **Hold, do not build** until you pick (open decision 12). W-37 plus W-39 already tell HR when the time did not move | - |
| Per-person send cap, per-phone log line, alert tool, 7 am catch-up, audit trail of turn-on, second key for rotation, "Send me a test notice" button | Marked optional or refused in 07 §3, 01c §10 and 01b §11 | **Not adopted** (already out in the inputs; listed so none is silently dropped) | - |

**Single source of truth.** The bell (`Notification Log`) stays the full record. Push is only a prompt to open it. The subscription table is the only place a browser address lives.

**Totals (14 requirement rows).** Reuse 1, configure 2, extend 6, new code 3, new DocType 1, new package 1 (the relay is dropped), new app 0. Dropped or held: 2 items plus the optional extras.

## 3. Process flow

### 3.1 The send, end to end (carried from the brief and completed)

Every decision shows every branch: yes, no, stopped, no answer, leaver. "Who may act / who waits" is in the table under the chart.

```mermaid
flowchart TD
  EX["EXAMPLE. Anita Verma packs orders at a made-up distributor. Last week she tapped Turn on in Notifications. On Monday at 11:00 HR sends a notice: Holiday on Friday. Her phone is locked in her pocket."]
  EX --> S1["HR sender (holds Notice Sender) sends the notice. Every person in the audience gets a bell row, as today."]
  S1 --> S1b["Notice reaches Sent. Last step of the send: queue the push once, after the final commit. A failure here never changes the notice."]
  S1b --> D0{"Stop-all key set, or private key missing?"}
  D0 -- "Yes" --> B1["No call leaves. Log line says stopped. Bell holds the notice."]
  D0 -- "No" --> D1{"Batch of up to 50 browsers: is it 9 pm to 7 am by the site clock?"}
  D1 -- "Yes" --> B2["No call. Counted as skipped quiet. No catch-up later. Notice stays in the bell."]
  D1 -- "No" --> D2{"For each browser: is the address on the allow-list, and was it made with the current key?"}
  D2 -- "Wrong host" --> B3["No call. Row deleted."]
  D2 -- "Other key" --> B4["No call. Row kept. Counted skipped."]
  D2 -- "Yes" --> D3{"Is the login enabled, the Employee Active, and exactly one company in this notice's audience with the switch on?"}
  D3 -- "No (leaver, disabled, switch off, company unclear)" --> B5["No call. Row kept (deleted only by the leaver rules)."]
  D3 -- "Yes" --> S2["Send one push with no words, time-to-live = min(2 hours, time left before 9 pm). 3 s to connect, 5 s to read."]
  S2 --> D4{"What does the push service answer?"}
  D4 -- "2xx accepted" --> S3["Counted sent. Phone shows: Alvora - You have a new notice. Last good send moves only under the rule in decision 3."]
  D4 -- "404 or 410 gone" --> B6["Row deleted at once. Next visit, Anita sees the ask strip again."]
  D4 -- "429, 5xx, timeout" --> B7["One retry after min(Retry-After, 10 s). Then counted failed. Never queued again."]
  D4 -- "400, 401, 403" --> B8["Row kept. Counted rejected (our key or request is wrong, not the phone)."]
  S3 --> D5{"Does Anita tap it?"}
  D5 -- "Yes, signed in" --> S4["Portal opens on Notifications. Tapping marks nothing read; the page does, as today."]
  D5 -- "Yes, signed out" --> S5["Sign-in page first, then Notifications if the return address survives (open item 11 in section 15)."]
  D5 -- "No" --> B9["Notice stays unread in the bell. No second push."]
  SH["SHARED PHONE. Anita lends her phone to Ravi."] --> D6{"Did Anita use a portal sign-out link?"}
  D6 -- "Yes" --> S6["Her row for this browser is deleted and the browser unsubscribed, then sign-out. Ravi signs in and sees his own ask strip."]
  D6 -- "No (session expired, Desk logout, admin ended it)" --> D7{"Does Ravi open the portal on that browser?"}
  D7 -- "Yes" --> S7["On the first page load of his session the page sees an address that is not his, unsubscribes it and asks the server to delete it. Ravi sees the ask strip."]
  D7 -- "No" --> B10["Anita keeps getting the fixed line on that phone. Accepted by you, decision 3."]
  LV["LEAVER. Login disabled or Employee set to Left."] --> S8["Their rows are deleted by the save. If a disable skipped the hook, the send-time check still sends nothing."]
```

| Step | Who may act | Who must wait |
|---|---|---|
| Send the notice | A person holding `Notice Sender` (read in `announcements.py`, `ROLE`) | Recipients |
| Turn on | Only the person, on their own browser | HR cannot turn it on for anyone |
| Switch for a company | HR Manager of that company, System Manager, Administrator | Everyone else; a person cannot turn on while the switch is off |
| Stop-all | Alvora staff who can edit site config | HR sees the banner (W-40), cannot change it |
| Turn off | The person | Nobody |

### 3.2 State diagram A: one person's push on one browser

States are what the person sees on the Notifications page and what the server holds. "Row" means one record in the subscription table.

```mermaid
stateDiagram-v2
  [*] --> Hidden: page loads (company switch off, or inside the Alvora phone app)
  [*] --> Unsupported: browser cannot do push
  [*] --> NeedsHomeScreen: iPhone, not added to Home Screen
  [*] --> Blocked: Chrome permission is denied
  [*] --> Asking: switch on, able, no row for me, no Not-now flag
  [*] --> Quiet: switch on, able, no row for me, Not-now flag set for me
  [*] --> On: server says this browser's address is mine
  Asking --> Explaining: Turn on tapped (person). Guard: none, opens sheet only
  Quiet --> Explaining: Turn on tapped (person)
  Asking --> Quiet: Not now tapped (person). Page writes flag
  Explaining --> Quiet: Not now tapped (person)
  Explaining --> ChromeBox: Continue tapped (person)
  ChromeBox --> Turning: Allow in Chrome (person)
  ChromeBox --> Blocked: Block in Chrome (person)
  Turning --> On: subscribe accepted. Guard: session user, Active Employee, company switch on, allowed host, under 5 rows
  Turning --> Failed: subscribe refused or network lost. Nothing stored
  Failed --> Turning: Try again (person)
  Blocked --> On: Check again finds permission allowed, then subscribe accepted
  On --> Quiet: Turn off (person). Server row deleted, browser unsubscribed, flag written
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
| Hidden | Subscribe is refused by the server when no Active Employee record sits in a company with the switch on (AC-14). The page draws nothing |
| Unsupported, NeedsHomeScreen | No button exists. Nothing the person can press would help (01b) |
| Blocked | No Turn on button; a subscribe would fail in Chrome. The server still refuses by the same guards if called |
| Asking, Quiet | A row cannot exist for me. A subscribe call is allowed only by the person's own taps; no HR, import or script path exists (AC-13) |
| Turning | The explain sheet came first: the page never opens Chrome's box before Continue (AC-61) |
| On | A second row for the same address moves to the later person (AC-16). A 6th browser replaces the oldest (AC-17). HR cannot read it (AC-20) |
| Removed, Gone | Nothing is sent: no row, or the send-time check refuses (AC-33) |

### 3.3 State diagram B: one notice's push

```mermaid
stateDiagram-v2
  [*] --> NotQueued: notice not yet Sent
  NotQueued --> Queued: notice reaches Sent (system, in _send). Guard: Sent only; Not sent, Cancelled and Failed never queue
  Queued --> Stopped: stop-all set or private key missing at batch start (system)
  Queued --> SkippedQuiet: batch starts between 21:00 and 07:00 site time (system)
  Queued --> Sending: a batch of up to 50 starts
  Sending --> Sending: next batch (re-reads stop-all and the clock first)
  Sending --> Stopped: stop-all appears between batches
  Sending --> SkippedQuiet: clock passes 21:00 between batches
  Sending --> Done: last batch ends (one log line per batch)
  Stopped --> [*]
  SkippedQuiet --> [*]
  Done --> [*]
```

| State | Refused, and by what |
|---|---|
| NotQueued | No push, from any other feature's notice, by structure: only the notice send path queues (AC-31) |
| Queued, Sending | A second queue of the same notice: refused by the job id with deduplicate (AC-37). A person with two rows gets both pushes but counts once (AC-43) |
| Stopped, SkippedQuiet | Terminal. **Not reversible:** no re-queue, no 7 am catch-up (AC-56, AC-1) |
| Done | Terminal |

The per-person outcome inside a batch is one of: sent, gone, failed, rejected, skipped for quiet hours, skipped for key id (OPS-46).

## 4. Epic and user stories

**Epic E-201: HR notices reach a person's phone, in Chrome, when the portal is closed, without ever showing anything private and without anyone being pushed who did not choose it.**

Personas: Anita Verma (Employee, frontline, shared Android phone), Ravi (second person on that phone), Meera Shah (HR Manager), Alvora staff (System Manager), the Notice Sender. Sizes follow the YouTrack scale (1, 2, 3, 5, 8). No story is 8. INVEST was checked: the send path (US-5 to US-7) is split in three because one story of 8 failed "small".

| ID | Story | Pts | Prototype screen | Carries | ACs |
|---|---|---|---|---|---|
| US-1 | As **Alvora staff** I want a stop-all switch, built and tested first, so that I can stop every push without a deploy. | 3 | 20 | SEC-1, OPS-8, OPS-24, OPS-49 | AC-1 to AC-6 |
| US-2 | As **Meera (HR Manager)** I want a per-company switch that is off by default, so that nobody in my company can be asked until I allow it. | 3 | 16 | PRIV-1, OPS-16 | AC-7 to AC-11 |
| US-3 | As **the system** I want a closed store of browser addresses and four endpoints that only ever act for the signed-in person, so that nobody can create, read or remove another person's push. | 5 | (none) | SEC-6, SEC-8, SEC-9, PRIV-2, PRIV-3, OPS-13, OPS-15, OPS-41, OPS-42, OPS-43 | AC-12 to AC-24 |
| US-4 | As **Anita** I want my phone to show one fixed line and open Notifications when I tap it, so that nothing private is on my lock screen. | 3 | 12, 13, 14 | SEC-4 (worker half), SEC-5, OPS-9, OPS-30, OPS-45 | AC-25 to AC-30 |
| US-5 | As **Anita** I want a push only for HR notices sent to me, only while my login, job and company are valid at that moment, once per notice, so that I am never pushed what I should not get. | 5 | 12 | SEC-2, SEC-3, SEC-4 (server half), SEC-7, SEC-15, OPS-25, OPS-26, OPS-36, OPS-39 | AC-31 to AC-44 |
| US-6 | As **Alvora staff** I want every send result handled and logged without leaking an address, so that a dead channel is seen and dead rows are removed. | 3 | 18, 19 | SEC-14, SEC-16, PRIV-5, OPS-27, OPS-46, OPS-47, OPS-48 | AC-45 to AC-52 |
| US-7 | As **Anita** I want no notification between 9 pm and 7 am, even from a push that waited, so that work does not follow me home. | 2 | 21 | PRIV-6, OPS-19, OPS-28, OPS-29, OPS-22 | AC-53 to AC-57 |
| US-8 | As **Anita** I want a calm one-strip ask on my Notifications page that explains before Chrome asks, so that I choose with full knowledge. | 5 | 1, 1b, 2, 3, 4, 4b, 5, 6 | PRIV-2, PRIV-8 | AC-58 to AC-67, AC-74 to AC-76 |
| US-9 | As **Anita** I want clear states when Chrome is blocked, the browser cannot do it, I am on an iPhone, or my company has it off, so that I know why nothing happens. | 3 | 7, 7b, 8, 8b, 9, 9b, 10, 11 | decision 6 (design) | AC-68 to AC-73 |
| US-10 | As **Ravi** I want Anita's push removed when she signs out or when I open the portal on her phone, so that I never get her notices. | 3 | 15 | SEC-11, SEC-12, PRIV-7, PRIV-8 | AC-77 to AC-83 |
| US-11 | As **Meera** I want one card in Org Settings with the switch, a head-count (hidden under 5) and the last notification time, so that I can roll out and watch it without seeing who. | 5 | 16 to 20 | PRIV-4, PRIV-5, OPS-18 | AC-84 to AC-92 |
| US-12 | As **a Notice Sender** I want a line when I send at night, so that I do not think phones were notified. | 2 | 21 | OPS-23, design decisions 2 and 3 | AC-93 to AC-96 |
| US-13 | As **HR** I want a leaver's or disabled person's push removed, so that a phone does not keep showing notices after exit. | 2 | (none) | SEC-10, PRIV-7 | AC-97 to AC-99 |
| US-14 | As **the engineering team** I want the dependency pinned, the key kept out of git, nginx untouched and the CI tests seen to fail first, so that a bad release is caught before it ships. | 2 | (none) | SEC-13, OPS-1, OPS-10, OPS-11, OPS-33, OPS-36, OPS-44, OPS-51 | AC-100 to AC-104 |
| US-15 | As **Alvora staff** I want the release steps done and written down (key, egress, time zone, restore rules, real-phone checks), so that nothing silent breaks on dev or a tenant. | 3 | (none) | OPS-2, OPS-6, OPS-7, OPS-12, OPS-34 to OPS-38, OPS-40, OPS-48, OPS-50 | AC-R1 to AC-R16 |
| **Must-not stories** | | | | | |
| US-16 | As **an HR user, manager or Notice Sender** I must **not** be able to learn who turned push on or off, any count under 5, or whether a push reached a named person, so that nobody is judged for a choice. | 2 | 17, 18 | PRIV-4, PRIV-5, SEC-9 | AC-20, AC-87, AC-91, AC-92, AC-48 |
| US-17 | As **Ravi** I must **not** see Anita's notices, name or push status after she leaves the phone, so that her private notices stay hers. | 2 | 14, 15 | SEC-5, SEC-12 | AC-80, AC-105 |
| US-18 | As **anyone looking at a locked phone** I must **not** see a name, pay, leave reason, approval, notice title or sender, so that the screen stays safe. | 1 | 12 | SEC-4, decision 8 | AC-32, AC-106 |
| US-19 | As **Meera of company B** I must **not** be able to change or read company A's switch, count or last send, so that each company is its own. | 1 | 16 | PRIV-1, PRIV-4 | AC-8, AC-86 |

**Total: 19 stories, 55 points** (3+3+5+3+5+3+2+5+3+3+5+2+2+2+3+2+2+1+1 = 55).
Order of build: US-1 first (it is the rollback), then US-3, US-2, US-4, US-5 to US-7, then the screens.

### YouTrack-ready table (do not create the issues; that is your call)

| Summary | Description | Persona | Pts | Linked ACs | Linked requirements |
|---|---|---|---|---|---|
| Push: stop-all switch | Config key read fresh before every batch; zero calls when set or when key missing | Alvora staff | 3 | AC-1..6 | SEC-1, OPS-8, OPS-24 |
| Push: company switch | Company check field, default off, guarded like held-day switches | HR Manager | 3 | AC-7..11 | PRIV-1, OPS-16 |
| Push: subscription store and endpoints | New closed DocType; state, subscribe, unsubscribe; session-user only | System | 5 | AC-12..24 | SEC-6/8/9, PRIV-2/3, OPS-13/15/41-43 |
| Push: service worker | Fixed title and text, fixed tag, fixed tap path, no cache | Employee | 3 | AC-25..30 | SEC-4/5, OPS-9/30/45 |
| Push: send path | Queue once at Sent; recheck each person; no words; once per notice | Employee | 5 | AC-31..44 | SEC-2/3/4/7/15, OPS-25/26/36/39 |
| Push: results and log | 404/410 delete; retries; per-batch line; leak-free errors | Alvora staff | 3 | AC-45..52 | SEC-14/16, PRIV-5, OPS-27/46-48 |
| Push: quiet hours and lifetime | 21:00-07:00 site time, TTL cap, no catch-up | Employee | 2 | AC-53..57 | PRIV-6, OPS-19/22/28/29 |
| Push: ask strip, On, Off, Not now | One strip, explain sheet first, 62 px | Employee | 5 | AC-58..67, 74..76 | PRIV-2/8 |
| Push: blocked, unsupported, iPhone, off, in-app | Five no-ask states | Employee | 3 | AC-68..73 | design |
| Push: sign-out and next-person clean-up | Two sign-out links; first load clean-up | Employee | 3 | AC-77..83 | SEC-11/12, PRIV-7/8 |
| Push: HR card | Switch, count (hidden under 5), last send, stop-all banner | HR Manager | 5 | AC-84..92 | PRIV-4/5, OPS-18 |
| Push: night hint when sending | W-41, W-42 in Send a notice | Notice Sender | 2 | AC-93..96 | OPS-23 |
| Push: leaver and disabled login | Delete rows on disable or leave | HR | 2 | AC-97..99 | SEC-10, PRIV-7 |
| Push: build guards | Pin, key guard, nginx untouched, CI tests | Engineer | 2 | AC-100..104 | SEC-13, OPS-1/10/11/33/36/44/51 |
| Push: release steps | Key, egress, tz, restore lines, real-phone checks | Alvora staff | 3 | AC-R1..R16 | OPS-2/6/7/12/34-38/40/48/50 |
| Push: must-not stories (4) | HR cannot learn who; Ravi cannot see Anita's; lock screen safe; company B walled | HR, Employee | 6 | AC-20,48,80,86,87,91,92,105,106 | PRIV-1/4/5, SEC-4/5/9/12 |

## 5. Data model

**Rung: new DocType (one) plus two Company custom fields.** Why not cheaper: see gap analysis row 3. Field names, the DocType name and the stop-all key name are **"name to be chosen by the engineer"**; I have not typed any I have not read. Rules from the repo: a new DocType needs an `en.csv` row and a classification in `subscription.py` (memory note `new-doctype-needs-two-registrations`; I read `subscription.py` and it lists `Announcement` under `TENANT_DOCTYPES`; the CI tests that fail without them are the lint brand check and `test_invoicing`).

### 5.1 New DocType: one browser address (working name "push subscription")

| Field (purpose) | Type | Mandatory | Why no existing field can carry it | Source |
|---|---|---|---|---|
| Login (the person) | Link to `User` | yes | A person has up to 5 browsers; `User` holds one value per field | PRIV-3 |
| Address (the push address) | long text, unique | yes | Does not exist anywhere. It is a bearer capability (01c C16), so it must be unreadable by any role | SEC-6 |
| Key id (first characters of a hash of the public key; not secret) | short text | yes | Closes two holes: production rows restored on dev, and old rows after a rotation (OPS-39) | OPS-39 |
| The two browser keys | text, text | **only if the chosen library cannot send without them** | If the push carries no text, they are not needed (inference, not tested; decision 1) | PRIV-3 |
| Created time | the standard creation time | automatic | Needed to drop the oldest of 5 | SEC-6 |

**Not stored, on purpose:** browser name, user agent, IP address, device name, per-row last success, delivery history, read receipt, any notice text (01c §2).
**Settings of the DocType (checkable):** no role permission rows at all, so no Desk list, report, export or REST read for any role (SEC-9); change tracking off, so no `Version` row copies an address; not in global search; never deleted through a path that keeps a `Deleted Document` copy (01c C8: use a permanent delete); in `en.csv` and in `subscription.py`.
**Conflict flagged:** 01c PRIV-3 lists the allowed fields as login, address, created time (plus keys only if needed). It does not list the key id that OPS-39 requires. I adopted both (key id included) and ask security to confirm at spec review (section 17).

### 5.2 Two custom fields on `Company`

| Field | Type | Default | Why | Source |
|---|---|---|---|---|
| Push switch (name chosen by the engineer) | Check | 0 | Per-company, off by default; HR Settings is site-wide so it cannot hold it (01b §2, `field_app_settings.py`, labelled proven in 01b, not re-read by me) | PRIV-1, OPS-16 |
| Last good send (name chosen by the engineer) | Datetime, read-only | empty | One time per company (OPS-18, OPS-47); nothing existing holds it | decision 10 |

Created by the same method as held-day fields (`create_custom_fields` from an `after_migrate` entry in `hooks.py`: that list exists, line ~976). The switch joins a Company `validate` guard with the held-day rule (`_may_change_settings`): an HR Manager of that company (`permitted_companies`), a System Manager or Administrator. The "last good send" field is written by the send job with a direct update, which skips the guard. **Risk (01c W2):** that write may clear a Company cache or fire a hook; the engineer checks the write path and the held-day cache (`frappe.get_cached_value` is used in `held_day.py`, so the switch read must not be stale: AC-9).

### 5.3 Site config (no DocType)

| Item | Where | Note |
|---|---|---|
| Private key | site or common config only, never the database, a job argument, a log or a reply | SEC-13, OPS-12, OPS-36 |
| Public key | same config; sent to the browser only through a signed-in call | SEC-13 |
| Contact for the key (`sub`) | same config; the address you choose (decision in section 15, item 8) | OPS-35 |
| Stop-all | one key, name chosen by the engineer; place per open decision 2 | OPS-24 |

### 5.4 Browser storage (no server)

One key holding only a yes for "Not now / turned off", named by a one-way hash of the login, never the login, name or email (PRIV-8).

## 6. Permission and visibility matrix

Roles read in code: `Notice Sender` (`announcements.py`), `HR Manager`, `System Manager`, `Administrator` (`held_day._may_change_settings`). HR User is inside `HR_ROLES` in `access.py` (read `permitted_companies`: "HR Manager / HR User") but `_may_change_settings` refuses it, so it cannot change anything here.

| Who | Subscription table | Company push switch | Count and last send | Stop-all key | Own subscribe / unsubscribe / state |
|---|---|---|---|---|---|
| Employee (any signed-in person with an Active Employee record) | no read, no list, no export | cannot change; sees only whether the card is drawn | no | no | yes, own browser only |
| Line manager | same as Employee | no | no | no | same as Employee |
| HR User | none | cannot change; sees no push card (the card is drawn only for companies the caller may change) | no (never sent) | no | as Employee |
| HR Manager | **none**, even though HR Manager may read most HR data | change for companies in `permitted_companies` only | count and last send for those companies only; count only when 5 or more | no | as Employee |
| System Manager | none through Desk, list or REST. **Can still read addresses through System Console SQL (01c C10, residual R2)** | all companies | all companies | no (site config) | as Employee |
| Administrator | same as System Manager | all | all | no | as Employee |
| Notice Sender | none | no | no | no | as Employee. Gets no per-notice push count; `my_sent_notices` stays the bell count |
| Guest | none | none | none | none | refused on every push endpoint. The worker file itself stays guest-readable and holds no secret |
| Alvora staff with server access | n/a | n/a | n/a | set and unset | n/a |

**Row-level rules.** Own record only (login = session user). Company scope for HR is `permitted_companies`. A person pushed is chosen by the notice's audience, never by this table.

### Negative cases, stated

| Who | Must not |
|---|---|
| Any HR user, manager, Notice Sender | See who turned push on or off; see a count under 5 (the server returns no number); learn whether a named person has push on (see decision 3); see a per-notice push count |
| HR Manager of company B | Read or change company A's switch, count or last send |
| Ravi on Anita's browser | See Anita's name, login, or whether she had push on; read her notices by tapping |
| A guest | Call subscribe, unsubscribe, state or the HR card endpoints |
| Anyone with a locked phone in view | See anything but "Alvora" and "You have a new notice". (Chrome adds the site address: residual R4) |
| Google, Apple, other push services | See any words; they see address, time and size |
| Error Log, job records, log files | Hold an address, key, login, name or notice text |

**Who is pushed vs who sends.** "HR announcements only" in practice means notices from any holder of `Notice Sender`, including managers (01c section 8 item 3, decision 5 in section 15). W-2 already says "HR or management".

## 7. Acceptance criteria

**How to read.** "Captured request" = the test replaces the outgoing HTTP call and records what would have gone out (01c §7). "Pinned clock" = the test sets Frappe's site time. "Bench test" = a Python test on a fresh site built the way CI builds one; the test file names are for the engineer to choose. "Dev test" = on dev.alvoraa.co with made-up people (Anita Verma, Ravi Rao, Meera Shah) in two made-up companies "Test Co A" and "Test Co B". UI tests start at **`/hrms-employee`** (the portal, not Desk). Every AC must be seen to **fail first** (break the feature, watch the test fail, restore) before it counts (OPS-51).

Where an AC depends on an open decision it says **[D n]** and gives the default that holds if you say nothing (the fail-closed one).

### A. Stop-all and the key (US-1)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-1 | **Given** a company with the switch on and Anita subscribed, **and** the stop-all key set. **When** HR sends a notice to Anita. **Then** the captured request list is empty, Anita has her bell row, and the notice status is Sent. | Bench test. Written and passing before any other push code merges (SEC-1) |
| AC-2 | **Given** the same set-up with the key unset. **When** the same notice is sent. **Then** exactly one captured request exists (this proves AC-1 was not passing by accident). | Bench test |
| AC-3 | **Given** the private key is missing, or site config cannot be read. **When** a notice is sent. **Then** zero requests, one log line says push is off (no key value in it), and the notice is Sent. | Bench test; repeat with the key removed |
| AC-4 | **Given** 120 subscribed people (3 batches). **When** the stop-all key is set after batch 1 ends. **Then** batches 2 and 3 send 0 and their log lines say stopped. | Bench test with a fake sender |
| AC-5 | **Given** stop-all is set. **Then** the subscription table row count is unchanged, Anita's strip still reads W-8 "On for this phone, for Anita", and Meera's HR card shows W-40 above the checkbox with the checkbox still usable. | Bench test + dev test: portal → sidebar **Org Settings** |
| AC-6 | **Given** dev with stop-all set by hand. **When** a test notice is sent. **Then** the number of seconds between setting the key and the first batch that sends 0 is measured and written in `07` §5. | Release check, dev |

### B. Company switch (US-2)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-7 | **Given** a new company, and an existing company after migrate. **Then** the push switch is 0 on both. | Bench test |
| AC-8 | **Given** Meera is HR Manager of Test Co B only. **When** she saves Test Co A's push switch by REST (`/api/resource/Company/Test Co A`). **Then** refused. **Also** refused for an HR User. **Allowed** for an HR Manager of Test Co A, a System Manager, Administrator. | Bench test (01c PRIV-1) |
| AC-9 | **Given** Test Co A switch on, a notice sent, then the switch turned off in the same minute. **When** a second notice is sent. **Then** zero requests for that company (no stale cached switch). | Bench test |
| AC-10 | **Given** Anita subscribed, the switch turned off then on. **Then** her row was never deleted and a notice sent after switching on reaches her (W-34's promise). | Bench test |
| AC-11 | **Given** Test Co A switch off. **When** Anita's page calls subscribe. **Then** refused and no row exists. | Bench test |

### C. Store and endpoints (US-3)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-12 | **Given** a guest, or a GET. **When** any of the push calls (state, subscribe, unsubscribe, HR read, HR save) is made. **Then** refused. None is open to guests. | Bench test of each endpoint |
| AC-13 | **Given** Ravi signed in. **When** he calls subscribe with Anita's login or employee id in the body. **Then** the new row is Ravi's; the value sent is ignored or refused. | Bench test |
| AC-14 | **Given** a person with no Active Employee record, or only in a company with the switch off. **When** subscribe is called. **Then** refused, no row. | Bench test |
| AC-15 | **Given** an address that is: `http://`, an IP address, has a port, has a user and password, is longer than the limit, or is on a host not on the allow-list (for example `https://127.0.0.1/x`, `https://example.com/x`). **When** subscribe is called. **Then** refused. The allow-list hosts are read from the first real dev rows (OPS-34: **do not trust a recalled list**). | Bench test |
| AC-16 | **Given** Anita holds address X. **When** Ravi subscribes with X. **Then** the row is Ravi's and Anita has 0 rows for X. | Bench test |
| AC-17 | **Given** Anita holds 5 rows. **When** a 6th browser subscribes. **Then** she still has 5 and the oldest by created time is gone. | Bench test |
| AC-18 | **Given** unsubscribe is called for an address that exists, and for one that does not. **Then** the two answers are identical and name nobody. After the delete, `Deleted Document` has no row for this DocType. | Bench test |
| AC-19 | **Given** Ravi signed in and Anita's address. **When** state is called with it. **Then** the answer is only "not mine" (no name, login or time). For Ravi's own address the answer is "mine" and carries Ravi's own first name, the switch answer and the public key. | Bench test |
| AC-20 | **Given** an HR Manager and a System Manager (not Administrator). **When** each lists the table by `frappe.get_list`, `/api/resource/<table>`, a report or an export. **Then** refused or empty. After subscribe and re-subscribe, `Version` has 0 rows for it. | Bench test (01c SEC-9) |
| AC-21 | **Given** the DocType. **Then** a test lists its fields and fails on any field outside the agreed list in section 5.1 (so a per-row "last success" or a user-agent cannot creep in). | Bench test |
| AC-22 | **Given** Anita calls subscribe or unsubscribe 11 times in an hour. **Then** the 11th gets the existing "Too many tries" refusal. **The 10 is OPS-43's estimate [ASSUMPTION], to confirm on dev.** State uses a looser limit that the engineer proposes and pins in the same test; it is a POST so the address never appears in a URL or access log. | Bench test; limit table pinned like other endpoints (`__alvoraa_limit__`) |
| AC-23 | **Given** the new DocType. **Then** the repo's two gates pass: the lint brand check (an `en.csv` row) and `test_invoicing` (classification in `subscription.py`). | Run both explicitly before any push (memory note) |
| AC-24 | **Given** a signed-in person. **When** state is called. **Then** the public key comes back. **For a guest nothing.** On a second tenant of the same environment the key is identical (OPS-7). | Bench test + dev test with two test tenants |

### D. The service worker (US-4)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-25 | **Given** the text `portal_service_worker` returns. **Then** it holds a push handler that shows title "Alvora" (W-27) and text "You have a new notice" (W-28) from constants, one fixed tag, and a click handler with one constant same-origin path; it never reads the push event's data; it holds no `caches` use. The response headers are still `Service-Worker-Allowed` for `/hrms-employee` and `Cache-Control: no-cache, no-store, must-revalidate`. **Break it** (show the data), watch this fail, restore. | Bench test: fetch the route, assert the text and headers (OPS-45 d) |
| AC-26 | **Given** a registered worker. **When** a push arrives with an empty body, and when one arrives with the body "Salary 50000 for Anita Verma". **Then** each shows exactly one notification reading "Alvora / You have a new notice", and never none (Chrome would otherwise show its own generic line). | Dev test, real Chrome on Android: send from a dev shell |
| AC-27 | **Given** the notification. **When** Anita taps it with the portal open in a tab, and when closed. **Then** the open tab is focused, or a new one opens, on `/hrms-employee#notifications` (the hash route read at `portal.js` ~4814, ~9954). No query string, no id, no login in the address. | Dev test; static check the target is a constant |
| AC-28 | **Given** three notices pushed in a row. **Then** one tray entry shows (same tag), not three. | Dev test |
| AC-29 | **Given** the `/checkin` worker (`field-checkin.html`). **Then** it is byte-for-byte unchanged and holds no push code. | Static check in the diff |
| AC-30 | **Given** a phone that already runs the old worker. **When** it opens `/hrms-employee` after the release. **Then** the new worker is active within that visit, the portal loads, and nothing is cached. **Kill criterion 5 if not.** | Dev test, real Chrome (installed and not installed) |

### E. The send path (US-5)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-31 | **Given** Anita subscribed. **When** a `Notification Log` row of another `document_type` is inserted for her (a held-day or loan reminder, a punch-fix result). **Then** zero requests. **When** an Announcement is sent to her. **Then** one. | Bench test (SEC-2) |
| AC-32 | **Given** a notice whose text is "Salary 50000 for Anita Verma". **When** it is sent. **Then** the captured body is empty (or the one fixed constant under [D 1]) and contains none of those words, none of her login. | Bench test (SEC-4) |
| AC-33 | **Given** a subscribed person. **When** (a) the login is disabled with `db.set_value` (no hook runs); (b) the Employee is set to Left; (c) the company switch is off; (d) the person has two Active Employee records in companies with different switches and the notice was not aimed at one company. **Then** zero requests in each. Rule used: push only if the notice's audience puts the person in **exactly one** company and that switch is on. | Bench test (SEC-3; lesson: filter `status = "Active"`) |
| AC-34 | **Given** a send stopped after one chunk and resumed (the existing stale-resume rule). **Then** each person has exactly one captured request per notice. | Bench test (SEC-15) |
| AC-35 | **Given** "Send now" to 3 people (the in-request path, `SEND_IN_REQUEST`). **Then** no outgoing call ran inside the request; the push was only queued. | Bench test (SEC-15) |
| AC-36 | **Given** queuing the push fails (queue unreachable). **Then** the notice stays **Sent**, bell rows are kept, and no "Notice send stopped" error is logged for it (the existing `send_one` would roll back and log that falsely, so the queue call is guarded on its own). | Bench test |
| AC-37 | **Given** a notice name. **When** its push is queued twice. **Then** one job runs. The job arguments hold the notice name (and a batch number) only: no address, key, login or text, read back from the queue. | Bench test (OPS-25) |
| AC-38 | **Given** 120 subscribed people. **Then** batches are at most 50 sends, job timeout 300 s, connect time-out 3 s, read time-out 5 s, read from the call arguments. | Bench test |
| AC-39 | **Given** a row with a key id that differs from the current key's. **Then** no call, row kept; counted "skipped for key id". | Bench test (OPS-39) |
| AC-40 | **Given** a row written straight into the table with a host not on the allow-list. **When** a notice is sent. **Then** no call, the row is gone, and the call is made with redirects off for allowed rows. | Bench test (SEC-7) |
| AC-41 | **Given** a notice that ends Not sent, Cancelled or Failed. **Then** zero requests. | Bench test |
| AC-42 | **Given** a subscribed person who is not in the notice's audience. **Then** zero requests for her. | Bench test |
| AC-43 | **Given** Anita with 3 browsers. **Then** 3 requests, and she counts as 1 person in the batch totals. | Bench test |
| AC-44 | **Given** the sender holds a subscription. **Then** the sender gets no push for their own notice (the existing audience never includes the sender). | Bench test |

### F. Results, log, last good send (US-6)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-45 | **Given** the fake push service answers 404, then 410. **Then** the row is permanently deleted at once (no `Deleted Document`). | Bench test (OPS-27) |
| AC-46 | **Given** answers 429 with Retry-After 30, 503, and a timeout. **Then** one retry after min(Retry-After, 10 s), then counted failed, never queued again, no 7 am catch-up. | Bench test, fake clock |
| AC-47 | **Given** answers 400, 401, 403. **Then** the row is **kept** and counted rejected. | Bench test |
| AC-48 | **[D 3, default = recommended]** **Given** a notice where pushes were accepted (2xx) for fewer than 5 distinct people of a company in a batch. **Then** that company's last good send does not move. **Given** 5 or more. **Then** it moves to now. | Bench test; 1-person notice leaves the time unchanged |
| AC-49 | **Given** a batch ends. **Then** exactly one log line exists with time, notice id, company, and counts sent / gone / failed / rejected / skipped_quiet / skipped_keyid; no text, name, address or user id. **And** on the local bench and again on dev the line is read back from where it is written (an `.info()` line that is dropped does not count: 01c C9). | Bench test + dev test: read the line from the worker log (SEC-16) |
| AC-50 | **Given** an error forced inside the send while the code holds a known fake address and a made-up key. **Then** `Error Log`, the job record and the log line contain neither, nor the notice text, nor the login. **Break it** (log the full traceback), watch this fail, restore. | Bench test (SEC-14, OPS-36) |
| AC-51 | **Given** a batch of 10 or more attempts with zero 2xx. **Then** one warning line "channel failing" (no address, text or login). | Bench test (OPS-47) |
| AC-52 | **[D 12, waiting]** The HR line for "notice sent by day, no 2xx for 24 h, subscriptions exist" is **not built** until words are agreed. W-37 and W-39 stand as the only signal. | Not a test; listed in the traceability table |

### G. Quiet hours and lifetime (US-7)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-53 | **Given** a pinned clock. **When** a batch starts at 20:59, 21:00, 06:59 and 07:00 site time. **Then** it sends at 20:59 and 07:00, and sends 0 at 21:00 and 06:59. | Bench test |
| AC-54 | **Given** a notice written at 20:55 whose batch starts at 21:01 (delayed in the queue). **Then** zero sends, counted skipped_quiet. | Bench test |
| AC-55 | **Given** a send at 20:50. **Then** the captured time-to-live is 600 seconds or less. **Given** a send at 12:00. **Then** it is 7200 seconds **[D 7: the 2 hours is OPS-29's estimate]**. A value that rounds to 0 sends nothing. | Bench test |
| AC-56 | **Given** a notice sent at 21:05. **When** the clock is moved to 07:00 and all queued jobs run. **Then** no push has ever been sent for it. | Bench test (design decision 2) |
| AC-57 | **Given** a site whose time zone is set to another zone. **Then** the quiet window follows that site's setting (Frappe's `now_datetime()`), not the container clock. | Bench test with a changed System Settings zone |

### H. The employee strip (US-8, US-9)

Navigation for every test here: sign in to **`/hrms-employee`** as Anita on a phone-size window (360 x 740), then **bell, or sidebar Notifications, or Home → Notices card → See all**. All words are exactly the ids in `01b` §8 (W-1 to W-46).

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-58 | **Given** Test Co A switch on, Chrome able, no row for Anita, no Not-now flag. **When** she opens Notifications. **Then** one strip shows: W-1 "Get HR notices on this phone", buttons W-6 "Not now" then W-5 "Turn on" (primary last). | Dev test, Android Chrome; browser test locally |
| AC-59 | **Given** the same state. **When** Anita loads the portal, signs in, and lands on Home. **Then** no strip and no Chrome box is shown there; the page never calls Chrome's permission box before Continue. | Browser test; search the page code for the permission call path |
| AC-60 | **Given** any strip state at 360 x 740. **Then** the strip is 74 px or less tall (prototype: 62 px, 8.4%; off line 52 px). Buttons 44 px or taller; text 12 px or larger. | Browser test measuring heights, light and dark |
| AC-61 | **When** Anita taps **Turn on**. **Then** a bottom sheet opens: title W-43 "Get HR notices on this phone?", lines W-2, W-3, W-4, buttons **Not now** (W-6) and **Continue** (W-44). Chrome's own box has not opened. | Browser test |
| AC-62 | **When** she taps **Continue**, then **Allow** in Chrome. **Then** the button reads W-7 "Turning on…", then the strip reads W-8 "On for this phone, for Anita" with W-12 "Sign out removes this."; toast W-25; one row exists for Anita. Three taps from the open page (Turn on, Continue, Allow). | Dev test |
| AC-63 | **When** she taps the On strip. **Then** a sheet shows W-8, W-9, W-10, W-12, buttons **Turn off** (W-11) and **Close** (W-46). | Browser test |
| AC-64 | **When** she taps **Turn off**. **Then**, with no confirm, the row is gone, the browser is unsubscribed, the strip becomes W-13 "Notices on this phone are off" with **Turn on** (W-14), toast W-26. | Browser test |
| AC-65 | **When** she taps **Not now** (strip or sheet), **or** Turn off. **Then** the quiet line shows and stays after a reload. The flag is stored under a one-way hash of the login. **When** Ravi signs in on that browser. **Then** he sees the full ask strip, not the quiet line. | Browser test; browser storage inspected |
| AC-66 | **Given** Anita allows in Chrome but the save is refused or the network drops. **Then** the strip reads W-15 "Could not turn on. Nothing changed." with **Try again** (W-16); no row exists; Try again repeats the call. | Browser test with the call blocked |
| AC-67 | **When** she taps **Turn on** on the quiet line. **Then** the explain sheet (W-43) opens first, never Chrome's box. | Browser test |
| AC-74 | **Given** the strip and the sheets. **Then** the card is a labelled section; the status line announces W-25 (`role="status"`); focus moves to the new heading after Turn on, to the quiet line's button after Turn off or Not now; state is never colour alone. The strip's own label "Notices on this phone" is **not in the agreed word table** (item 14 in section 15). | Browser test; a TalkBack and keyboard pass on a real phone are **release check AC-R13** |
| AC-75 | **Given** Anita is On but her row was deleted (the push service said gone). **When** she next opens Notifications. **Then** the browser's dead subscription is dropped and she sees the ask strip (W-1) again. (**Difference from the brief's flowchart wording** "a plain line: push is off": see item 14 in section 15.) | Bench + browser test |
| AC-76 | **Given** Anita double-taps Turn on, or Continue. **Then** one row exists (one address, one owner). | Browser test |

### I. Blocked, unsupported, iPhone, off, in-app (US-9)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-68 | **When** Anita taps **Block** in Chrome's box, or Chrome already denies Alvora. **Then** a strip shows W-17 with **How to fix** (W-45) and **no Turn on button**. | Dev test |
| AC-69 | **When** she taps How to fix. **Then** a sheet shows W-17, W-18, buttons **Close** (W-46) and **Check again** (W-19). Check again with permission still denied shows W-20 "Chrome still says no. Nothing has changed."; with permission now allowed the strip becomes On via a normal subscribe. **W-18 steps are from memory and must be run on a real phone (AC-R6).** | Dev test |
| AC-70 | **Given** a browser with no push support (a desktop browser that lacks it). **Then** the strip reads W-21 and tapping it opens a sheet with W-22 and Close; no action button. | Browser test with the feature removed |
| AC-71 | **Given** an iPhone browser not on the Home Screen. **Then** the strip reads W-23 and its sheet W-24 and Close; no action button. **W-23 and W-24 are from memory; real iPhone check = AC-R6.** | Dev test, real iPhone |
| AC-72 | **Given** Test Co A switch off. **Then** nothing is drawn on Notifications. **Given** Anita was On and the switch is then turned off. **Then** her strip disappears and her row stays. | Bench + browser test |
| AC-73 | **Given** the portal inside the Alvora phone app (`html.in-my-hr-app`, `portal.js` ~13547). **Then** nothing is drawn and nothing is said. | Browser test with the class set |

### J. Sign-out and next person (US-10)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-77 | **Given** Anita On. **When** she clicks **Log out** (account menu, desktop, `frame.html` 217) or **Sign out** (phone bar, `frame.html` 243). **Then** her row for this browser is deleted, the browser is unsubscribed, then she is signed out. | Browser test on both doors |
| AC-78 | **Given** the network is down or the server is slow. **When** she signs out. **Then** the sign-out still happens, after at most about 2 seconds of waiting. | Browser test with the calls failing |
| AC-79 | **Given** a real Chrome on dev, Anita On, then signs out. **When** a test send is made to her old address. **Then** the push service answers 404 or 410. (This settles whether browser-side unsubscribe really kills the address; until it runs it is **inferred**.) | Dev test (SEC-11) |
| AC-80 | **Given** Anita On, no sign-out, the session switched to Ravi. **When** Ravi loads the portal. **Then** Anita's row is gone, Ravi sees the ask strip, and no page text or response names Anita. It runs once per session, never slows first paint. | Browser test (SEC-12) |
| AC-81 | **Given** Anita pressed Not now. **Then** no browser storage key or value contains her login, first name or email. | Browser test (PRIV-8) |
| AC-82 | **Given** a session that simply expires, or a Desk logout, or an admin ending sessions. **Then** Anita's row stays until Ravi's next sign-in cleans it (AC-80). **This is the stated limit of W-12 [D 4]. Default: accepted as is.** | Dev test; documented behaviour |
| AC-83 | **Given** `/hrms-employee-next` (it registers no worker and I found no sign-out link in its frame; the portal worker's scope `/hrms-employee` still covers its address by name). **Then** [D 10, waiting]. | Needs your decision |

### K. HR card (US-11)

Navigation: sign in to **`/hrms-employee`** as Meera Shah → sidebar **Org Settings** (the page the design calls Organisation settings) → the card titled W-29 "Phone notifications".

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-84 | **Given** a caller who may change at least one company's switch (HR Manager of it, System Manager, Administrator). **Then** the card is drawn with only those companies in the picker. **Given** an HR User or an employee. **Then** the card is not drawn and the endpoint returns nothing. | Bench + browser test |
| AC-85 | **Given** the switch is off (screen 16). **Then** the card shows W-29, W-30, the Company picker, the checkbox W-31 unticked, and **Save** (W-32). | Browser test |
| AC-86 | **When** Meera ticks and saves. **Then** the message is W-33. **When** she unticks and saves. **Then** W-34. A save for a company outside her scope is refused by the server (AC-8). | Browser test + bench test |
| AC-87 | **Given** 4 people subscribed in Test Co A (screen 17). **Then** the card shows W-36 and the server response holds **no number** at all. **Given** 5 or more (41 in screen 18). **Then** W-35 "41 people have turned this on". | Bench test inspecting the response + browser test. Needs 5 test people on dev before it can show a number (01c §11) |
| AC-88 | **Given** one person with 5 browsers. **Then** she counts as 1. **Given** a person who left (Employee not Active). **Then** she is not counted. | Bench test |
| AC-89 | **Given** a send has moved the time. **Then** W-37 shows "Last notification that reached a phone: {when}". **Given** none yet (screen 19). **Then** W-38. W-39 shows beside a time. | Browser test |
| AC-90 | **Given** stop-all (screen 20). **Then** W-40 shows above the checkbox, which stays usable. | Browser test |
| AC-91 | **Given** the HR card endpoint. **Then** its response holds only: company, switch, can-change, the count or null, the last send time or null, and the stop-all flag. No list, no names, no split by branch, department or role, no per-notice count. A test pins the response keys. | Bench test |
| AC-92 | **Given** a notice reaches pushed people. **Then** `my_sent_notices` returns the same fields and numbers as before this slice (reached and read stay bell counts). | Bench test: compare before and after |

### L. Night hint (US-12)

Navigation: **`/hrms-employee` → Home → Notices card → Send a notice** (the button the code draws when `can_send`; `portal.js` ~9891) → the **When** group.

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-93 | **Given** push is on for a company the sender reaches and it is 21:00 to 06:59 site time. **When** the sender looks at the When group with **Send now** chosen. **Then** W-41 shows under it. | Browser test with a pinned clock |
| AC-94 | **When** **Send later** is chosen with a time from 21:00 to 06:59. **Then** W-42 shows and changes as the time changes. 21:00 shows it; 07:00 does not. | Browser test |
| AC-95 | **Given** daytime, or no company in reach has push on. **Then** no hint. | Browser test |
| AC-96 | **Then** the hint never blocks a send. | Browser test |

### M. Leaver and disabled login (US-13)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-97 | **Given** Anita On. **When** her User is disabled by a normal save, **then** 0 rows. **When** her only Employee record is set to Left, **then** 0 rows. **Given** two Employee records, one Left and one Active. **Then** rows are kept. A failing delete never stops the save. | Bench test (SEC-10, PRIV-7) |
| AC-98 | **Given** the login is disabled by `db.set_value` (no hook). **Then** rows remain but AC-33(a) shows no push. | Bench test |
| AC-99 | **Given** Anita moves to a company with the switch off. **Then** no push; her rows are kept. | Bench test |

### N. Build guards (US-14)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-100 | **Then** `alvoraa_portal/requirements.txt` holds one new line pinned with `==` (not a range; the existing `anthropic>=1.8,<2` line is a range and is not the model), and the CI image step imports the library so a missing install fails loudly. Which package depends on [D 1]. | Diff check + CI |
| AC-101 | **Then** `*.pem` and `private_key*` are in `scripts/check_tracked_keys.py`; a made-up key in a scratch commit is caught by the key guard (gitleaks in `ci.yml`). Never a real key. | CI run on a scratch branch |
| AC-102 | **Then** `deploy/nginx.conf` is not in the diff. | Diff check (OPS-10, OPS-44) |
| AC-103 | **Then** each test named in OPS-51 (10 tests) exists and has been seen to fail once before it went green. | Test report `04` shows the failing run |
| AC-104 | **Then** a repo search finds no private key, and no key value in logs. | CI |

### O. The must-not ACs (US-16 to US-19)

| AC | Given / When / Then | How tested |
|---|---|---|
| AC-105 | **Given** Anita On and Ravi signed in on the same browser. **When** a notice for Anita arrives and Ravi taps it. **Then** the portal shows Ravi's own notices only. (Signed out: the sign-in page.) | Dev test, real phone (SEC-5) |
| AC-106 | **Given** a notice whose text is private. **Then** the notification actually shown by Android reads only "Alvora / You have a new notice". | Dev test, real phone, screenshot kept outside the repo |
| AC-107 | **Given** a manager holding `Notice Sender` who is not HR. **When** they send. **Then** Anita is pushed **[D 5 default: any holder of the role]**. If you choose HR Managers only, the send path also checks the sender's role and this AC flips. | Bench test |

### P. Release checks (US-15). Each has an owner and a written result in `07` §5

| AC | Check | Owner | Oracle |
|---|---|---|---|
| AC-R1 | The key pair is made for **dev first** only on your word; production only on a second word. Private half only in site or common config; read back from outside. | You approve; DevOps advises; Alvora staff run | Read-back result, date |
| AC-R2 | The key's contact address is the one you choose (not a tenant login domain, not a person). | You | The value in config |
| AC-R3 | One read-only HTTPS request from a dev `worker-long` container to the Chrome push host gets an HTTP answer, not a timeout. Production: same request **only on your word**. Real hosts are read from the first pilot rows. | DevOps | Result, date |
| AC-R4 | The time zone of dev.alvoraa.co and of the pilot company's tenant is read and written down. | DevOps | The two values |
| AC-R5 | **[D 1]** A push with no body shows the fixed notification on a real Android Chrome. If it does not, the fallback package is chosen and you are told before any real company. | Engineer | Phone test note |
| AC-R6 | W-18 (Chrome unblock steps) on a real Android; W-23 and W-24 on a real iPhone. A step that is wrong changes the words and needs your yes. | Designer or you | Photo kept outside the repo |
| AC-R7 | Restore rules are in `DEPLOYMENT_RUNBOOK.md` or `REHEARSAL.md`: no other environment's site config on restore; delete all rows once after a restore onto another environment. | Engineer | The two lines |
| AC-R8 | The rotation steps are written: new key, all rows removed, people tap Turn on again, done in quiet hours, HR told. | DevOps | The steps in `07` §5 |
| AC-R9 | Whether `BACKUP_BUCKET` is set is read and written down (the key sits in the config backup). | DevOps | The answer |
| AC-R10 | The migration is rehearsed on a copy per `REHEARSAL.md` before any real company (the Company fields touch every tenant). | Engineer | Rehearsal note |
| AC-R11 | A named person at Alvora watches the "last good send" line and the `worker-health` run once a day during the pilot. | **You** | The name |
| AC-R12 | Counsel has answered Q-C1, Q-C2, Q-C3 before any real company switches on. | You | The answers |
| AC-R13 | The usability test of `01b` §12 on dev: 5 frontline people on their own Android phones; 4 of 5 turn on in under 2 minutes; 5 of 5 can say pay and leave reasons are not sent; 5 of 5 turn off in one try. Includes a TalkBack and 200% text pass. | UX designer | Results |
| AC-R14 | On dev, a batch of 50 test rows is timed; the figure is written down (OPS-26's 90 s for 300 people is an estimate). | Engineer | Seconds |
| AC-R15 | The previous image tag exists in the package registry (OPS-49). | DevOps | Yes or no |
| AC-R16 | The pilot's key facts are noted: a 429 seen from the `/api/` limit when many people turn on in the same minute (OPS-44 watch-point). Fix only if seen. | DevOps | Pilot note |

## 8. Edge cases and boundaries

Only cases that can happen here. Each points to an AC. "Not applicable" is said where HR's usual edge cases do not touch this slice.

| Case | What the spec says | AC |
|---|---|---|
| Notice sent at 8:55 pm, phone offline until 10 pm | The push has a time-to-live that ends by 9 pm, so the phone does not show it at 10 pm | AC-55 |
| Notice sent at 9:05 pm | Never pushed, not at 7 am either. HR is told (W-41, W-42) | AC-56, AC-93 |
| "Send later" for 8:30 pm, picked up by the scheduler at 8:34 pm | Fine: quiet hours are checked when each batch starts; TTL shortens | AC-53, AC-55 |
| Exactly 21:00 and 07:00 | 21:00 is in quiet hours, 07:00 is out | AC-53, AC-94 |
| Site time zone is not Asia/Kolkata | Quiet hours follow the site's setting; read each pilot tenant's zone first | AC-57, AC-R4 |
| Person with phone and laptop | Two rows; turn off removes only this browser; both are pushed once each | AC-43, AC-64 |
| One address, two people (lent phone, no sign-out) | The later person owns it; the earlier loses it | AC-16, AC-80 |
| More than 5 browsers | Oldest replaced | AC-17 |
| Person with two Active Employee records in two companies | Pushed only if the notice's audience puts them in exactly one company and that switch is on; otherwise bell only. **Cost: such a person gets no push from an "everyone" notice.** (item 16 in section 15) | AC-33 |
| Re-hired employee | Old rows were deleted at leaving; they must turn on again | AC-97 |
| Transfer to a company with the switch off | No push; rows kept, so a switch-on later resumes | AC-99 |
| Login disabled by a script that skips hooks | Send-time check sends nothing | AC-33, AC-98 |
| Notice resumed after a stalled worker | One push per person, not two | AC-34 |
| Two notices in a row | One tray entry (fixed tag) | AC-28 |
| Push service says gone while the person sees "On" | Row deleted; next visit shows the ask strip | AC-45, AC-75 |
| Our key wrong (403) | Rows kept, "rejected" counted; no mass delete | AC-47 |
| Key rotated | Old rows skipped by key id; people tap Turn on again | AC-39, AC-R8 |
| Production backup restored on dev | Rows have another key id and send nothing; delete all rows once after restore | AC-39, AC-R7 |
| Queue or Redis down at send | Notice stays Sent; no push; bell has it | AC-36 |
| Stop-all set during a 300-person send | Takes effect at the next batch (at most 50 sends later) | AC-4 |
| Company switch turned off, then on | Same people are pushed again (W-34) | AC-10 |
| Person taps Block, then fixes in Chrome | Check again reads the browser's answer | AC-69 |
| Signed-out tap | Sign-in page first; whether the return address survives is the engineer's check (item 11 in section 15) | AC-105 |
| Notice Sender is also a recipient | Never a recipient of their own notice | AC-44 |
| Concurrent approvals of the same request | **Not applicable**: push has no approval step | - |
| Mid-period joiners, probation, half-days, holidays, leave balances, payroll, cancelled or amended documents, bulk imports of employees | **Not applicable**: no pay, attendance, leave or document figure is read or sent. A new joiner is reachable the moment they are Active with a login and have turned push on | - |
| Circular reporting lines, employees with no manager | **Not applicable**: push does not use the reporting line | - |

## 9. Non-functional requirements for this slice

Budget numbers from `nfr-budget.md` (lines read: employee-facing surface on a 3G phone profile p95 <= 2.5 s; employee self-service action p95 <= 1.5 s; whitelisted API call p95 <= 500 ms) and DevOps §2, §3.

| Item | Number | How checked |
|---|---|---|
| Volume | One row per browser, up to 5 per person; 1 to 3 per person expected; a few MB at 2,000 people (DevOps estimate) | Not measured |
| Whitelisted calls (state, subscribe, unsubscribe, HR read, HR save) | p95 <= 500 ms | Timed test; the HR count is a grouped query on the new table joined to Active employees of one company, run only on card open |
| The ask strip must not slow first paint | Draws only when Notifications opens; adds about 3 to 6 KB gzipped to a 477 KB file (DevOps estimate, not measured) | AC-59; page-weight check |
| Strip height | <= 74 px on 360 x 740 (10% rule) | AC-60 |
| Recipient reads | A list of at most 200 logins per read, as the send already does (`CHUNK`); no unbounded `IN (...)` list (nfr-budget line 65) | Review |
| Send | Never inside a web request. Queue `long`, batches of 50, timeout 300 s, connect 3 s, read 5 s. About 15 s a batch, about 90 s for 300 people (estimate; measure: AC-R14). Ceiling: revisit above about 500 recipients in one notice, or if tenant provisioning is seen waiting | AC-35, AC-38, AC-R14 |
| Time from stop-all set to the next batch stopping | Measured on dev and written down, not assumed | AC-6 |
| Retention | Row: until turn off, sign-out, next person, "gone", leaver, rotation. Send log: container log, 3 files of 50 MB per container, so days, **not** the 180-day CERT-In record | AC-45, AC-97; section 14 |
| Personal or sensitive data | The push address is sensitive (bearer capability); protected by no-role table, hard delete, never logged | AC-18, AC-20, AC-50 |
| Accessibility | WCAG 2.2 AA; 44 px targets; 12 px text; not colour alone | AC-60, AC-74, AC-R13 |
| Queue health | `worker-health.yml` (every 15 minutes) already goes red if the `long` worker is dead | OPS-48 |

## 10. Data migration and backfill

| What | Action | Rollback |
|---|---|---|
| New DocType | Created by migrate on every tenant. Empty | Leave it; it is harmless and unread |
| Company switch field | Added with default 0 on every company by `after_migrate`. **Nothing is switched on for anyone** | Leave the field |
| Last good send field | Added empty | Leave |
| Existing notices | **Nothing is pushed for old notices.** No backfill | None needed |
| Existing people | **Nobody is subscribed.** No row is created for anyone (PRIV-2) | None |
| Keys | Not created by migrate. By hand, on your word (AC-R1) | Unset them: the feature is off (AC-3) |
| Rehearsal | Dry run on a copy per `REHEARSAL.md` before any real company (AC-R10). The Company fields touch every tenant. Migrate time not measured | Redeploy the previous tag with migrations off (about 7 minutes); stop-all is the faster rollback |

Fast rollback order: stop-all (seconds, AC-6), then untick a company (HR), then redeploy the previous image (about 7 minutes, lesson 22 read on 22 Sep).

## 11. Notifications and messages

Only one thing is sent to a person: the push. Everything on screen is the word table in `01b` §8, which **you agreed on 22 Dec 2026 ("yes, agreed")**. I quote by id and do not reword. Any later change to a word or layout needs your yes.

| What | Trigger | Recipient | Exact words | Must never carry |
|---|---|---|---|---|
| The push | An HR notice reaches Sent; the person has a row; every check passes | Each subscribed person in the audience | Title **W-27** "Alvora"; text **W-28** "You have a new notice" | Name, pay, leave reason, approval, notice title or text, sender, count. Chrome adds the site address itself (residual R4) |
| Toast after turning on | AC-62 | The person | **W-25** "Notices are on for this phone." | - |
| Toast after turning off | AC-64 | The person | **W-26** "Notices are off for this phone." | - |
| HR save messages | AC-86 | HR | **W-33**, **W-34** | - |
| Night hint | AC-93, AC-94 | Sender | **W-41**, **W-42** | - |
| Email | **None.** Email is muted on production; push never sends or replaces email | - | - | - |

**Lock-screen order.** The brief §8 wrote "You have a new notice in Alvora"; the agreed words W-27 and W-28 are two parts, title "Alvora" and text "You have a new notice". Your yes on prototype-v3 agreed the two-part form, so I use it. If you meant the brief's single line, say so.

**Words not in W-1 to W-46 (item 14 in section 15).** (a) The strip's accessible label "Notices on this phone" (prototype). (b) The refusal sentences when a server call is refused (subscribe refused, HR save refused). The engineer reuses an existing portal refusal wording where one fits; any new sentence needs your yes before it ships. (c) The HR "channel failing" line (D 12). The HR card's "Company" label already exists in the portal.

## 12. Localisation and accessibility

- English only in this slice (all users are "en" today; brief). Every string goes through the portal's `drT()` (the notifications part file holds no template words). New server sentences are wrapped for translation. No sentence is built by joining pieces: W-8, W-35 and W-37 use `{name}`, `{n}` and `{when}` placeholders.
- `{when}` in W-37: the portal's usual date style, in the site's time zone (prototype "today, 2:12 pm"). Not decided beyond that [ASSUMPTION].
- Hindi: out of scope. DPDP notice language question is in Q-C1 (section 14).
- Frontline on a phone: the strip is one 62 px line; sheets for the longer text; works on a low-end phone since it adds under 6 KB. Inside the Alvora phone app nothing is shown.
- Accessibility: AC-74, AC-60, AC-R13 (TalkBack, keyboard, 200% text not yet run).

## 13. Audit and traceability of data

**Decided by security, and I follow it:** no audit trail of who turned push on or off (01c §10: it would make a per-person history, against decision 7). So a year later you can reconstruct **only**: that a notice was sent (the existing `Announcement` record: sender, time, status, reached), the Company switch change (`Version` on `Company` if change tracking is on there: **not checked**), and the per-batch log lines (days only). You cannot reconstruct who had push on at a given time. **This is a stated consequence, not an oversight.**

## 14. Compliance-impact sub-analysis (one page)

I am not a lawyer. Built on `01c`; I do not re-derive it.

### 14.1 Data touched

| Field or object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Push address (and, only if needed, two browser keys) | sensitive | Send one push to one browser | **Not recorded.** ⚠ Q-C1 | **Yes** |
| Login (link to User) on the row | internal | Own the row | Same | Yes (new link) |
| Key id | internal | Skip rows made with another key | n/a | Yes |
| Company switch | internal | Decision 2 | n/a | Yes |
| Last good send (per company) | internal, can identify a person (PRIV-5) | Dead-channel watch | n/a | Yes |
| "Not now" flag in the browser | internal | Do not nag | n/a | Yes (browser only) |
| Send log line | internal | Dead-channel watch | n/a | Yes |
| What the push service sees | sensitive metadata (address, time, size) | Delivery | ⚠ Q-C3 | Yes |

**Why the outcome is impossible without it:** a push cannot reach a closed browser without its address. Nothing else is collected (no browser name, IP, device, history, read receipt).

### 14.2 Obligations engaged

| Obligation | Source | What this slice does | Feature |
|---|---|---|---|
| DPDP: notice and consent or legitimate use | Baseline §2 (verified 23 Nov 2026, per 01c) | Per-person opt-in, plain words before Chrome asks, off as easy as on | AC-58 to AC-67, AC-84 |
| DPDP: minimisation | same | Store address, login, key id, created time only | AC-21 |
| DPDP: erasure | same | Hard delete at leaving and on every removal path | AC-18, AC-45, AC-97 |
| DPDP: reasonable security | same | No role can read the table; private key off the database; no secret in logs | AC-20, AC-50, AC-101 |
| CERT-In ICT logs, 180 days in India | Baseline §3 (**[stale - re-verify]**, 24 Aug 2026) | No new requirement; the log holds no personal content. It is **not** a 180-day record | AC-49 |
| GDPR | Baseline §1: EU exposure not confirmed | Not engaged unless you say yes | - |
| Check `compliance-feature-map.md` | I did not re-open it; 01c cites its A1, D4, I4 patterns | **Not checked by me** | - |

### 14.3 Visibility delta

After this slice a person's **lock screen** can show "Alvora / You have a new notice" (and Chrome's site address). HR Managers see a count (5 or more only) and a last-send time for their own companies. **Nobody gains the ability to see who has push on, or any notice text, or any read status.** Negative cases: section 6.

### 14.4 Decision automation

**No.** Nothing about a person is decided. The system sends a fixed line to people who chose it. No AI, no scoring, no behavioural monitoring, no read tracking per person. Prohibitions in the baseline: **none triggered.**

### 14.5 Retention and deletion

Row: deleted on turn off, sign-out, next person, "gone", leaver or disabled login, rotation. Rows stay while a company switch is off (W-34 promises they resume). Nothing decision-bearing is kept: **no erasure request leaves anything behind in this slice.** Send log: days. Bell rows: unchanged.

### 14.6 ⚠ Open compliance questions

| Question | Who must decide | What it blocks |
|---|---|---|
| ⚠ Q-C1: consent or legitimate use (DPDP s.7(i) per the baseline)? Is the in-portal sheet (W-2, W-3, W-4, W-43), in English only, enough notice? | Counsel; question owner: you (the named compliance owner is still a TODO in `product-context.md`) | Any real company switching on. **Not dev** |
| ⚠ Q-C2: is the push address personal data to delete at leaving, and is anything more owed? Until answered the default is delete | Counsel | Any real company |
| ⚠ Q-C3: must the notice name Google or Apple as carrying the signal, outside India? Is the push service a processor for us? | Counsel | Any real company |
| ⚠ Does the send log need to meet the 180-day rule? (01c says no new requirement; baseline gap A3 is already open) | Security and you | Nothing in this slice |
| ⚠ Residual risks R2 to R5 in `01c` §12 are **not yet accepted** by you | You | Pilot sign-off |

### 14.7 AI features

None. Nothing to guard.

## 15. Open decisions for the user

I do not decide any of these. Each spec line that depends on one says **[D n]** and holds the fail-closed default in the meantime. Items 1 to 10 are the ten you listed; 11 to 16 are what I found while writing.

| # | Decision | Options | Each agent's recommendation | What the spec does meanwhile |
|---|---|---|---|---|
| **1** | Does the push carry **no text at all**? Not confirmed by you. **Whether a body-less push shows on a real Android Chrome is not checked.** | A) No body. The worker shows the fixed line; 1 new package (`py-vapid`, exact pin). B) A fixed constant body; `pywebpush`, 11 new packages (10 more to patch for ever, 1 of them an async library we do not use) | Security (SEC-4) and DevOps (OPS-31): **A**, proved on a real phone in the pilot (AC-R5). Me: A, with B kept as the named fallback if AC-R5 fails | ACs are written to hold for A or B (AC-32 says "empty or one fixed constant"). The package line (AC-100) and the browser keys in the table (section 5.1) depend on it |
| **2** | **Stop-all switch**: where does it live? Your decision 9 says only "settable without a deploy". | A) One key in the shared config file: one edit stops every tenant in that environment (DevOps OPS-24). A tenant's own key may override. B) One key per site: one command per tenant, each read back (DevOps's earlier OPS-17, now corrected) | DevOps: **A**. Security: no view. UX: engineer names the key. Me: A | Both are read from the merged config the code already sees [inferred: a key in either place is visible to the code; engineer confirms]. ACs hold either way. How long it takes to bite is measured on dev (AC-6) |
| **3** | **"Last good send" (W-37, W-39) can reveal whether one named person has push on** (a Notice Sender sends to one person; the time moves or not). | A) The time moves only when pushes were accepted for 5 or more distinct people. B) Show it only to Alvora staff (changes who sees W-37 to W-39, so words and the card change). C) Leave as drawn | Security (PRIV-5): **A**, and calls C the one item "unsafe as drawn". Me: A, with a note that W-39 can mislead after a small notice | AC-48 builds A. **My refinement:** because sends run in batches of 50, "5 or more" is counted per company inside a batch. Security to confirm it is the same intent |
| **4** | **W-12 "Sign out removes this" is true only for the two portal sign-out links.** Not for expiry, Desk logout, an admin ending sessions, or a password change. | A) Accept, keep the words (the next person's sign-in cleans up, AC-80). B) Add a script to Desk sign-out. C) Reword W-12 (needs your yes on words) | Security: **A**. DevOps: agrees the page step is a clean-up, not a guarantee (OPS-21) | AC-82 states the limit. Default: A |
| **5** | **Who may send a push-producing notice?** Any holder of `Notice Sender` (HR Managers got it at install; it can be given to managers). | A) Any holder (what W-2 "HR or management" says). B) HR Managers only (the send path also checks the sender's role) | Security: **A** as default. Me: A | AC-107 builds A |
| **6** | **Send log grain.** Your decision 10: "a log line per send". | A) One line per batch of 50 (counts only). B) One line per phone | DevOps (OPS-46): **A**; per phone is optional and not recommended (a line per phone cannot hold the address or login, so it adds nothing). Me: A | AC-49 builds A |
| **7** | **Push lifetime.** A phone offline at 8:50 pm would otherwise show the push when it reconnects at 10 pm. | A) Time-to-live = the smaller of 2 hours and the time left before 9 pm. B) Another length. C) None (then "nothing from 9 pm" is false on the phone) | DevOps (OPS-29): **A**; the 2 hours is its estimate. Security (PRIV-6): requires a limit that ends by 9 pm. Me: A | AC-55 uses 2 hours |
| **8** | **Names and steps only you can give.** (a) Who at Alvora watches for a dead channel (W-39 promises "tell your Alvora contact"). (b) Which company pilots after dev. (c) The contact address in the key's `sub` field (not a tenant login domain; not a person). (d) Your word to create the dev key pair, and later the production one. (e) Your word for the one production outbound request. (f) Counsel's answers to Q-C1 to Q-C3. | each is a name, a yes or an answer | Security and DevOps both: needed. Owners: you. | (a) blocks the pilot; (b) blocks that company's switch-on; (c) blocks creating the key; (d) blocks any push; (e) blocks production only; (f) blocks **any real company, not dev** |
| **9** | **Drop the per-browser "last success" field** that OPS-3 listed? | A) Drop. B) Keep | Security (PRIV-3): **A**. DevOps: its own OPS-47 keeps one time per company, so nothing reads a per-browser one. Me: A | Not in the field list (AC-21). If B, one field is added |
| **10** | **`/hrms-employee-next`** sits under the same worker (its address starts with `/hrms-employee`; inferred) and I found no sign-out link in its frame (`next/frame.html`, grep on e6b5af8e). It registers no worker itself. **Not checked:** whether anyone uses it, or whether it loads the Notifications panel. | A) Do nothing; accept. B) The engineer first reads whether production uses it; if yes, add the same cleanup to its sign-out | Security: spec must list its door if used. Me: B first, then A or add | AC-83 waits |
| 11 | **Tap while signed out**: does the return address survive sign-in? [UNVERIFIED, engineer to confirm] | A) If it survives, land on Notifications. B) If not, land on Home after sign-in (no build). C) Carry the page address through sign-in (a change) | UX lists it for the engineer. Me: A if free, else B | AC-105 tests what happens and records it |
| 12 | **OPS-47's second sentence**: an HR line when a daytime notice got no 2xx for 24 hours. **No words exist in the agreed table.** | A) Do not build it; W-37 with W-39 already signals it. B) Design and agree new words (a change to the prototype) | DevOps: wants the line. UX: none drawn. Me: A (smallest; no new words) | AC-52 not built; AC-51 (log warning) is built |
| 13 | **Residual risks you have not accepted** (`01c` §12): R2 Administrator and a tenant's System Manager can read push addresses by SQL (useless without our key); R3 HR can watch a count change over time; R4 Chrome shows the site address (so the employer) on the lock screen; R5 a leaked key shows the fixed line on every tenant of that environment until rotated. R1 and decision 3 you accepted. | Accept each, or not | Security: accept R2, R3, R4 (cannot be removed), R5 (bounded) | Not blocking dev |
| 14 | **Words not in W-1 to W-46** (section 11), and one difference from the brief: a person whose row died sees the **ask strip again** (AC-75), not "a plain line: push is off" as the brief's flowchart said. | Agree the ask strip, or ask for a plain line | Me: ask strip (no new state, no new words) | New server sentences are held for your yes |
| 15 | **Success measures.** Adoption is the HR count (visible at 5 or more). "Speed" needs a read-time comparison of push-on vs push-off groups. "Annoyance" (turn-offs within 14 days) needs a turn-off count, **but security rules out any history of who turned push on or off.** | A) No new build: at the pilot the engineer runs a one-off read-only query for speed (groups of 5 or more), and annoyance is read from the HR count falling after day 14. B) Add a per-company turn-off counter. C) Drop the two measures | Me: A | Nothing built; AC-87 covers adoption |
| 16 | **A person with two Active Employee records in two companies** gets no push from an "everyone" notice (AC-33 rule: exactly one company). Both on would be unambiguous. | A) Keep the strict rule (01c SEC-3: "company cannot be told: no push"). B) Push if every company in the audience has the switch on | Security: A. Me: A (rare case) | AC-33 builds A |

## 16. Traceability

Status key: **covered** = has an AC. **release check** = covered by a numbered `AC-R`. **waiting** = waiting for your decision (item number). **not adopted** = out by your recorded decision.

### 16.1 Your decisions (`00-decisions.md`)

| Source | Story | ACs | Status |
|---|---|---|---|
| Brief gate 1: HR announcements only | US-5 | AC-31, AC-41 | covered |
| Brief gate 2: opt-in per person, switch per company, both off by default | US-2, US-8 | AC-7, AC-11, AC-13, AC-58 | covered |
| Brief gate 3: sign-out removes; never-signed-out accepted | US-10 | AC-77, AC-80, AC-82 | covered (limit: waiting item 4) |
| Brief gate 4: direct web push, own key, no relay | US-3, US-5 | AC-32, AC-100 | covered (package: waiting item 1) |
| Brief gate 5: one key pair per environment, on her word | US-15 | AC-24, AC-R1 | covered, release check |
| Brief gate 6: no sending 9 pm to 7 am; notice stays in bell | US-7 | AC-53, AC-54, AC-56 | covered |
| Brief gate 7: HR count, hidden under 5, never who | US-11, US-16 | AC-87, AC-91 | covered |
| Brief gate 8: one fixed line | US-18 | AC-25, AC-26, AC-32, AC-106 | covered |
| Brief gate 9: stop-all without a deploy, built first | US-1 | AC-1 to AC-6 | covered (place: waiting item 2) |
| Brief gate 10: log line per send and "last successful send"; watcher not named | US-6, US-15 | AC-49, AC-48, AC-89, AC-R11 | covered; watcher waiting item 8a; grain waiting item 6 |
| Brief gate 11: dev then one company | US-15 | AC-R10, AC-R11 | release check; company waiting item 8b |
| Brief gate 12: counsel before real company | US-15 | AC-R12 | release check, waiting item 8f |
| Design Q1: "Not now" in the browser per person | US-8 | AC-65, AC-81 | covered |
| Design Q2: no 7 am catch-up | US-7 | AC-56 | covered |
| Design Q3: tell HR at night | US-12 | AC-93, AC-94 | covered |
| Design Q4: next person removes first person's silently | US-10 | AC-80 | covered |
| Design Q5: who watches for a dead channel | US-15 | AC-R11 | waiting item 8a |
| Design Q6: no card inside the phone app | US-9 | AC-73 | covered |
| Design Q7: words of prototype-v3 agreed (W-1 to W-46) | all UI | AC-58 to AC-96 | covered (table 16.3) |
| Design Q8: explanation sheet before Chrome, 3 taps | US-8 | AC-61, AC-62 | covered |
| Round 3: "yes, agreed, move on" | - | - | recorded; no build, no key, no push implied |
| Out of scope: Android app push | - | - | not adopted, your decision (brief gate) |

### 16.2 Brief lines (`01-product-brief.md`)

| Brief line | Story | ACs | Status |
|---|---|---|---|
| §1 Job: Anita is told when HR sends a notice and the portal is closed | US-4, US-5 | AC-26, AC-27 | covered |
| §2 Pain: email muted; bell is the only channel | US-5 | AC-1 (bell row kept), section 11 "no email" | covered |
| §3 Will NOT do: leave off switch to phone settings | US-8 | AC-64 | covered |
| §3 Will NOT do: admin switches on push for all with no employee choice | US-2, US-3 | AC-13, AC-14, AC-58 | covered |
| §3 Will NOT do: names, pay, reasons on the lock screen | US-18 | AC-32, AC-106 | covered |
| §4 Approach: one hook on a stored notice; new DocType and library | US-3, US-5 | AC-12 to AC-24, AC-31 | covered |
| §5 Kano / demand | - | - | information, no build |
| §6 Employee: push for a notice | US-5 | AC-31, AC-27 | covered |
| §6 Employee: calm ask on Notifications, never at load | US-8 | AC-58, AC-59 | covered |
| §6 Employee: turn off in one tap plus a line about Chrome settings | US-8, US-9 | AC-64, AC-68, AC-69 | covered |
| §6 Frontline shared phone: off by default, "On for Anita", sign-out removes | US-8, US-10 | AC-62, AC-77 | covered |
| §6 Hindi wording | - | - | not adopted, your decision (brief gate: later) |
| §6 Line manager grouped push | - | - | not adopted, your decision (later) |
| §6 HR switch and head-count | US-2, US-11 | AC-7, AC-87 | covered |
| §6 HR push for joiner steps, data to review | - | - | not adopted, your decision (later) |
| §6 CXO: anything | - | - | not adopted, your decision (no) |
| §7 WOW: locked phone shows "Alvora / You have a new notice"; tap opens Notifications on the notice | US-4 | AC-26, AC-27, AC-106 | covered; "within a minute": **not an AC**: no number can be promised (the scheduler ticks about every 4 minutes for "Send later", and "Now" waits in a queue). To be measured on dev (AC-R14) |
| §7 iPhone line | US-9 | AC-71 | covered, release check AC-R6 |
| §8 Validate: announcements only via one writer | US-5 | AC-31 | covered |
| §8 Validate: ask card, turn-off, "On for <name>" | US-8 | AC-58 to AC-64 | covered |
| §8 Validate: sign-out removes | US-10 | AC-77 | covered |
| §8 Validate: push listener and tap handler in the portal worker | US-4 | AC-25 to AC-27 | covered |
| §8 Validate: one new table | US-3 | AC-12 to AC-21 | covered |
| §8 Validate: company switch and stop-all | US-1, US-2 | AC-1 to AC-11 | covered |
| §8 Validate: HR head-count | US-11 | AC-87 | covered |
| §8 Validate: a log line per send, no words | US-6 | AC-49 | covered (grain: item 6) |
| §8 Before shipping: direct push with own key | US-5, US-15 | AC-R1, AC-32 | release check |
| §8 Before shipping: one library, image rebuild | US-14 | AC-100 | covered (item 1) |
| §8 Before shipping: dead phones deleted on "gone" | US-6 | AC-45 | covered |
| §8 Before shipping: send through the queue, never inside a save | US-5 | AC-35, AC-36 | covered |
| §8 Before shipping: counsel's view on ask wording | US-15 | AC-R12 | release check, item 8f |
| §8 Later / Not doing (per-event settings, dashboard, digest, pictures, buttons, check-in worker push, per-tenant keys, nginx change) | US-14 | AC-29, AC-102 | not adopted (checkable parts covered) |
| §8 Out of scope: push in the Android app | - | AC-73 (nothing drawn) | not adopted, your decision |
| §9 Adoption measure | - | AC-87 | covered in part; item 15 |
| §9 Speed measure | - | - | waiting item 15 |
| §9 Quality measure: 0 wrong-person pushes | US-17 | AC-33, AC-80, AC-105 | covered |
| §9 Annoyance measure | - | - | waiting item 15 |
| §11 Regulatory: DPDP consent and notice | US-8 | AC-58 to AC-62, AC-R12 | covered; ⚠ Q-C1 |
| §11 Stored push address personal? delete on leaving? | US-13 | AC-97 | covered; ⚠ Q-C2 |
| §13 Flowchart: every branch | all | sections 3.1 to 3.3; AC-1 to AC-107 | covered |
| §14 Decisions 1 to 12 | - | table 16.1 | see 16.1 |
| §15 Risk 1 wrong person on shared phone | US-10, US-17 | AC-77, AC-80, AC-105 | covered |
| §15 Risk 2 bug in the worker | US-4 | AC-25, AC-30 | covered |
| §15 Risk 3 outbound blocked | US-15 | AC-R3 | release check |
| §15 Risk 4 low opt-in | - | - | waiting item 15 |
| §15 Risk 5 leaked private key | US-14, US-15 | AC-25, AC-101, AC-R1, AC-R8 | covered |
| §15 Risk 6 "I turned it on and got nothing" | US-9, US-12 | AC-68, AC-71, AC-72, AC-93, AC-94, AC-R13 | covered |
| Kill 1 one push to the wrong person | US-17 | AC-105, AC-80 | covered, plus a pilot read |
| Kill 2 and 3 under 10% turn on; over 25% turn off | - | - | waiting item 15 |
| Kill 4 workers cannot reach push services | US-15 | AC-R3 | release check |
| Kill 5 listener stops the portal loading | US-4 | AC-30 | covered |
| Kill 6 counsel says in-portal opt-in is not enough | US-15 | AC-R12 | release check |

### 16.3 Prototype screens (`prototype-v3`, 26 screens and states)

| Screen | ACs | Words | Status |
|---|---|---|---|
| 1 Ask strip | AC-58, AC-59, AC-60 | W-1, W-5, W-6 | covered |
| 1b Explain sheet | AC-61 | W-43, W-2, W-3, W-4, W-6, W-44 | covered |
| 2 Chrome's own box (not ours) | AC-59, AC-62 | none (Chrome's) | covered |
| 3 Turning on | AC-62 | W-7 | covered |
| 4 On | AC-62 | W-8, W-12 | covered |
| 4b On, details sheet | AC-63 | W-8, W-9, W-10, W-12, W-11, W-46 | covered |
| 5 Could not turn on | AC-66 | W-15, W-16 | covered |
| 6 After Not now | AC-64, AC-65, AC-67 | W-13, W-14 | covered |
| 7 Blocked | AC-68 | W-17, W-45 | covered |
| 7b Blocked, How to fix | AC-69 | W-18, W-19, W-20, W-46 | covered; W-18 real-phone check AC-R6 |
| 8 Browser cannot do it | AC-70 | W-21 | covered |
| 8b Cannot do it, details | AC-70 | W-22, W-46 | covered |
| 9 iPhone, not on Home Screen | AC-71 | W-23 | covered |
| 9b iPhone, details | AC-71 | W-24, W-46 | covered; real-iPhone check AC-R6 |
| 10 Company switch off (no card) | AC-72 | none | covered |
| 11 Inside the Alvora phone app (no card) | AC-73 | none | covered |
| 12 Lock screen | AC-25, AC-26, AC-106 | W-27, W-28 | covered |
| 13 Tap while signed in | AC-27, AC-105 | none | covered |
| 14 Tap while signed out | AC-105 | none | covered; return address item 11 |
| 15 Anita signs out, Ravi signs in | AC-77, AC-80 | W-1, W-8 | covered |
| 16 HR: switch off | AC-84, AC-85, AC-86 | W-29, W-30, W-31, W-32, W-33 | covered |
| 17 HR: on, under 5 | AC-87 | W-36 | covered |
| 18 HR: on, 41 people, last send | AC-87, AC-89 | W-35, W-37, W-39 | covered |
| 19 HR: on, nothing sent yet | AC-89 | W-38 | covered |
| 20 HR: stop-all is on | AC-5, AC-90 | W-40 | covered |
| 21 Send a notice at night | AC-93, AC-94, AC-95, AC-96 | W-41, W-42 | covered |

Words not on any screen row above: W-25 (AC-62), W-26 (AC-64), W-34 (AC-86). **Every id W-1 to W-46 appears in a row above or in AC-62, AC-64, AC-86: 46 of 46.**

### 16.4 Security (`01c`)

| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 | US-1 | AC-1 to AC-4 | covered |
| SEC-2 | US-5 | AC-31 | covered |
| SEC-3 | US-5 | AC-33 | covered (item 16) |
| SEC-4 | US-4, US-5, US-18 | AC-25, AC-26, AC-32, AC-106 | covered (item 1) |
| SEC-5 | US-4, US-17 | AC-27, AC-105 | covered |
| SEC-6 | US-3 | AC-12 to AC-17 | covered |
| SEC-7 | US-5 | AC-40 | covered |
| SEC-8 | US-3 | AC-18, AC-19 | covered |
| SEC-9 | US-3, US-16 | AC-20 | covered |
| SEC-10 | US-13 | AC-97, AC-98 | covered |
| SEC-11 | US-10 | AC-77 to AC-79 | covered (item 4) |
| SEC-12 | US-10, US-17 | AC-80 | covered |
| SEC-13 | US-14, US-15 | AC-3, AC-24, AC-50, AC-101, AC-104, AC-R1, AC-R2, AC-R8 | covered |
| SEC-14 | US-6 | AC-50 | covered |
| SEC-15 | US-5 | AC-34, AC-35 | covered |
| SEC-16 | US-6 | AC-49 | covered |

### 16.5 Privacy (`01c`)

| ID | Story | ACs | Status |
|---|---|---|---|
| PRIV-1 | US-2, US-19 | AC-7, AC-8 | covered |
| PRIV-2 | US-3, US-8 | AC-13, AC-58, AC-59, AC-62 | covered; ⚠ Q-C1 AC-R12 |
| PRIV-3 | US-3 | AC-21 | covered; key id conflict in section 17 |
| PRIV-4 | US-11, US-16 | AC-87, AC-88, AC-91, AC-92 | covered |
| PRIV-5 | US-11, US-16 | AC-48 | covered; waiting item 3 |
| PRIV-6 | US-7 | AC-53 to AC-56 | covered |
| PRIV-7 | US-3, US-10, US-13 | AC-18, AC-45, AC-64, AC-77, AC-80, AC-97 | covered; ⚠ Q-C2 AC-R12 |
| PRIV-8 | US-8 | AC-65, AC-81 | covered |

### 16.6 DevOps (`07` §1 to §3; where a later item corrects an earlier one, the later item governs)

| ID | ACs | Status |
|---|---|---|
| OPS-1 | AC-100 | covered |
| OPS-2 | AC-R3 | release check (superseded by OPS-34) |
| OPS-3 | AC-21 | covered; per-browser last success dropped, item 9; keys conditional, item 1 |
| OPS-4 | AC-45 | covered |
| OPS-5 | AC-35, AC-37, AC-38 | covered |
| OPS-6 | AC-3, AC-R1, AC-104 | covered |
| OPS-7 | AC-24, AC-R1 | covered (your decision 5) |
| OPS-8 | AC-1 to AC-11 | covered |
| OPS-9 | AC-25 to AC-29 | covered |
| OPS-10 | AC-102 | covered |
| OPS-11 | AC-103 | covered |
| OPS-12 | AC-50, AC-104, AC-R1 | covered |
| OPS-13 | AC-12, AC-13, AC-20 | covered |
| OPS-14 | AC-49, AC-50 | covered (grain set by OPS-46, item 6) |
| OPS-15 | AC-12 | covered |
| OPS-16 | AC-7, AC-8, AC-9 | covered |
| OPS-17 | AC-1, AC-4 | corrected by OPS-24 (one per environment); item 2 |
| OPS-18 | AC-48, AC-89 | covered (per OPS-47) |
| OPS-19 | AC-53, AC-57 | covered |
| OPS-20 | AC-65, AC-81 | covered |
| OPS-21 | AC-80 | covered |
| OPS-22 | AC-56 | covered |
| OPS-23 | AC-93 to AC-96 | covered |
| OPS-24 | AC-1, AC-4, AC-6 | covered; item 2 |
| OPS-25 | AC-35, AC-37, AC-38 | covered |
| OPS-26 | AC-38, AC-R14 | covered, release check |
| OPS-27 | AC-45 to AC-47 | covered |
| OPS-28 | AC-53, AC-54, AC-R4 | covered, release check |
| OPS-29 | AC-55 | covered; waiting item 7 (the 2 hours) |
| OPS-30 | AC-28 | covered (tag); per-person cap is OPT, not adopted |
| OPS-31 | AC-32, AC-100, AC-R5 | covered; waiting item 1 |
| OPS-32 | AC-100 | fallback; waiting item 1 |
| OPS-33 | AC-100 | covered |
| OPS-34 | AC-R3 | release check; production waiting item 8e |
| OPS-35 | AC-R1, AC-R2 | release check; waiting item 8c, 8d |
| OPS-36 | AC-3, AC-50, AC-101 | covered |
| OPS-37 | AC-R9 | release check |
| OPS-38 | AC-R8 | release check |
| OPS-39 | AC-39 | covered; field list conflict section 17 |
| OPS-40 | AC-R7 | release check |
| OPS-41 | AC-17, AC-18, AC-97 | covered; leaver rule waiting Q-C2 (AC-R12) |
| OPS-42 | AC-20, AC-23 | covered |
| OPS-43 | AC-22 | covered (10 an hour is an estimate) |
| OPS-44 | AC-102, AC-R16 | covered, release check |
| OPS-45 | AC-25, AC-26, AC-30 | covered |
| OPS-46 | AC-49 | covered; waiting item 6 |
| OPS-47 | AC-48, AC-51, AC-89; second sentence AC-52 | covered in part; second sentence waiting item 12 |
| OPS-48 | AC-R11 | release check; waiting item 8a |
| OPS-49 | AC-6, AC-R15, section 10 | covered, release check |
| OPS-50 | AC-R10 | release check |
| OPS-51 | AC-103 | covered |

### 16.7 Persona scenarios (20 from the brief, plus 12 I added)

**Cross-functional impact**

| Scenario | Story | ACs | Status |
|---|---|---|---|
| CF-1 Person leaves or login disabled | US-13 | AC-97, AC-98, AC-33 | covered |
| CF-2 Manager change or transfer to a company with the switch off | US-5, US-13 | AC-99, AC-33 | covered |
| CF-3 Other features write notices (grooming, held-day, loan, punch-fix) | US-5 | AC-31 | covered |
| CF-4 Email stays muted; bell stays the record | US-5 | AC-1 | covered |
| CF-5 Exports and reports unchanged | US-11 | AC-91, AC-92 | covered |
| CF-6 Payroll, attendance, appraisals: no pay figure ever sent | US-18 | AC-32, AC-106 | covered |
| CF-7 Push from a scheduled job can be minutes late | US-7 | AC-54, AC-55 | covered (accepted in the brief) |

**Persona usage bias**

| Scenario | Story | ACs | Status |
|---|---|---|---|
| UB-1 Shared phone, second person signs in | US-10, US-17 | AC-77, AC-80, AC-105; never-signed-out AC-82 | covered; item 4 |
| UB-2 One person on phone and laptop | US-8 | AC-43, AC-64 | covered |
| UB-3 Person taps Block | US-9 | AC-68, AC-69 | covered |
| UB-4 iPhone user | US-9 | AC-71 | covered |
| UB-5 Hindi-first | - | - | not adopted, your decision (brief gate: later) |
| UB-6 HR never opens Desk, works in bulk | US-11 | AC-84 (portal, Org Settings) | covered |
| UB-7 Manager with 40 reports, CXO once a month | US-5 | AC-31, AC-107 | covered |

**Persona psychology**

| Scenario | Story | ACs | Status |
|---|---|---|---|
| PS-1 "My company is watching my phone" | US-8, US-16 | AC-61, AC-32, AC-91 | covered |
| PS-2 HR sees who turned push on | US-16 | AC-87, AC-91 | covered |
| PS-3 Blocked or off: simply not told | US-9 | AC-64, AC-68 | covered |
| PS-4 Ignored or turned off: no blame, no repeat, no "ignored" mark | US-5, US-8 | AC-34, AC-46, AC-21, AC-65 | covered |
| PS-5 A manager asks HR "did she see it?" | US-16 | AC-91, AC-92 | covered (refused by structure) |
| PS-6 Night buzz feels like work after hours | US-7 | AC-53, AC-55, AC-56, AC-93 | covered |

**Added by me** (found in the gap analysis and cross-module check)

| Scenario | ACs | Status |
|---|---|---|
| X-1 Two Active Employee records in two companies | AC-33 | covered; item 16 |
| X-2 Stalled send resumed: double push | AC-34 | covered |
| X-3 Queue down at send | AC-36 | covered |
| X-4 Production backup restored on dev | AC-39, AC-R7 | covered |
| X-5 Row dies while the person sees "On" | AC-75 | covered; item 14 |
| X-6 Key rotated or leaked | AC-39, AC-R8 | covered |
| X-7 Ravi taps Anita's notification | AC-105 | covered |
| X-8 One address, two people | AC-16 | covered |
| X-9 Notice Sender who is a manager, not HR | AC-107 | covered; item 5 |
| X-10 Chrome shows the employer's site on the lock screen | - | waiting item 13 (R4); cannot be removed |
| X-11 8:55 pm push shown at 10 pm on a reconnecting phone | AC-55 | covered; item 7 |
| X-12 Double tap on Turn on | AC-76 | covered |

### 16.8 Gaps (items with no AC)

- Brief §9 speed and annoyance measures, §15 risk 4, kill 2 and 3: **no AC; waiting item 15**.
- OPS-47 second sentence: **not built; waiting item 12**.
- Brief §7 "within a minute": **no AC** (no number can be promised; see WOW row).
- AC-83 (`/hrms-employee-next`): **waiting item 10**.
- X-10 / R4: **cannot be removed; waiting item 13**.

No other brief line, screen, SEC, PRIV, OPS or scenario is without an AC.

## 17. Open questions, assumptions, handoff

### Open questions (owner and what each blocks)

| Question | Owner | Blocks |
|---|---|---|
| Items 1 to 16 of section 15 | You (security, DevOps and the engineer advise as listed) | Item 1: the package and the table fields. Item 3: the HR card behaviour. Others: pilot or real company, not the first day |
| Does the allowed field list include the **key id**? 01c PRIV-3 omits it; OPS-39 needs it. I adopted both | Security | Field-list test AC-21 |
| I changed the push trigger from "rows written in this run" (SEC-2, SEC-15) to **"queued once, when the notice reaches Sent, to the people holding a bell row for it"**, because the batch jobs carry only the notice name (OPS-25) and cannot otherwise know which rows are new. Same result: one push per person per notice (AC-34). A notice that ends Failed after 3 stalls never pushes | Security | AC-31, AC-34 |
| OPS-25 says job arguments are the notice name and a batch number only, but deleting dead rows shifts any "rows 51 to 100" slice. How a batch finds its rows is the engineer's design; it must pass AC-34, AC-37, AC-38 | Engineer | US-5 |
| Is the HR card guard (`can change` = HR Manager of that company, System Manager, Administrator) what 01b asked (not HR User)? Read: `_may_change_settings` refuses HR User; `permitted_companies` includes HR User | Engineer to confirm | AC-84 |
| Frappe's `frappe.conf` merges site config over the shared config (so a key in either place is seen) | Engineer | Item 2 |
| Did the UX learnings file get the 10% rule and P13? 01b says so; I did not open it | UX designer | nothing |

### Assumptions

- `[ASSUMPTION]` The ask strip shows to every signed-in portal person in a company with the switch on, including CXO and HR (01b).
- `[ASSUMPTION]` 10 subscribe calls an hour per person (OPS-43's estimate).
- `[ASSUMPTION]` 2 hours of push lifetime (OPS-29's estimate).
- `[ASSUMPTION]` The night hint uses "push is on for any company the sender reaches" (01b design decision 3 fallback).
- `[ASSUMPTION]` `{when}` in W-37 uses the portal's usual date style.
- `[ASSUMPTION]` Chrome on Android, desktop and a home-screen install behave alike (brief; not tested).

### Subtract pass

Removed from my own first draft: a separate story for each of the six SEC/OPS release steps (merged into US-15); a state for "turning on" on the server (it is a page state only); a "Send me a test notice" button (already out); an HR "channel failing" line (held, item 12); a separate store for the turn-off count (item 15); a per-person cap and a per-phone log line (optional in `07`, not adopted); a catch-up job. Kept: one DocType, two Company fields, five endpoints, one worker extension, one card, one hint. **Nothing else could go and still meet the approved brief.**

### Not checked by me

dev, production and every tenant (version, time zone, log level, egress, `BACKUP_BUCKET`); any real phone or browser (body-less push, unblock steps, iPhone steps, sign-out unsubscribe); the real push-service host names; whether `hrms-employee-next` is used; `compliance-feature-map.md` (cited by 01c, not opened by me); the unchanged-ness of `origin/dev` after e6b5af8e; `ux-learnings.md`; Company change tracking; whether `frappe.conf` merges both config files; the real Desk look of any Company field.

### Ready check (Definition of Ready, `definition-of-ready-done.md`)

| Box | Result | What is missing |
|---|---|---|
| Brief: one named user, one outcome | pass | |
| Brief: job in user's words | pass | |
| Brief: competitive analysis, labelled | pass | |
| Brief: Kano class, proxy marked | pass | |
| Brief: persona enhancements decided | pass | |
| Brief: WOW named | pass | "within a minute" has no number I can test |
| Brief: workflow flowchart, every branch | pass | Completed in 3.1 |
| Brief: out of scope written | pass | |
| Brief: you approved | pass | 22 Dec, "build this as recommended" |
| Design: clickable prototype reviewed | pass | v3, "yes, agreed" |
| Design: feedback logged in `ux-learnings.md` | **not checked** | I did not open the file; 01b says it was updated |
| Design: every state designed | pass | empty, loading, error, blocked, no-permission (HR User: card not drawn), first-time all covered |
| `01c` written, SEC and PRIV numbered | pass | 16 SEC, 8 PRIV |
| `07` §1 to §3 written, OPS numbered | pass | 51 OPS |
| Gap analysis verified in source | pass | Against e6b5af8e; Frappe checked on the local bench only |
| Epic and stories: personas, INVEST, sized, linked | pass | 19 stories, 55 points, none is 8 |
| Every story has a Given/When/Then with an oracle | pass | 107 AC plus 16 release checks |
| Traceability complete | **partial** | Every item is traced, but 5 gaps are marked "waiting" (section 16.8: the two measures and risk 4 and kills 2-3 under item 15, the OPS-47 line under item 12, AC-83 under item 10, X-10 under item 13); the brief allows "waiting for the user's decision" |
| Permission matrix with negatives | pass | Section 6 |
| State diagram with actors, guards, refused actions, ACs | pass | Two diagrams (3.2, 3.3) |
| Edge cases listed | pass | Many HRMS edge cases are marked not applicable, with a reason |
| NFR numbers specific | pass | Several are estimates and say so |
| Migration stated | pass | |
| Compliance sub-analysis present | pass | Section 14 |
| ⚠ COMPLIANCE questions have a named decider and what they block | pass | Q-C1 to Q-C3 |
| No prohibited capability | pass | No AI, no behavioural monitoring, no read tracking |
| Existing Frappe app installed? | not applicable | One pip package, no app |
| Open questions have owners; none blocks day one | pass | US-1, US-2, US-3 can start now; item 1 and item 3 block the later stories |

**Verdict: conditionally ready.** One box is unchecked (the learnings log), one is partial (items waiting). Day one (stop-all, company switch, the closed store) can start without any answer. Before the send path and HR card are finished, you must answer items 1 and 3. Before the dev pilot: items 8a, 8c, 8d. Before any real company: Q-C1 to Q-C3 and items 8b, 13.

### Handoff note

**To the engineer.** Build US-1 first and prove it fails before it passes. Names of the DocType, its fields, the Company fields, the stop-all key and the endpoints are yours to choose; I typed none I had not read. Two traps: `send_one` rolls back and logs "Notice send stopped" on any error, so the push queue call must have its own guard (AC-36); and the existing `notices` log line may write nothing outside the dev server (01c C9), so prove the new line lands (AC-49). Keep the push address out of every URL (POST bodies only) and out of every traceback. **To the test engineer.** Every AC must be seen to fail first. Use the navigation in section 7. **To security and the reviewer.** Please read the two "I changed" lines in section 17. I disagree with nothing in `01c`; I raised two conflicts, not decisions.
