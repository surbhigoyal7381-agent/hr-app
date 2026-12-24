# Slice 201 - Chrome push for the portal: DevOps inputs

## Section 1 - Brief (22 Dec 2026)

Advice only. Nothing deployed, no key created, nothing changed on any bench.
Every row has a blank Decision column for Surbhi.

What I read: code at `origin/dev` 8f986b52 (the worktree `.claude/worktrees/193-one-app`
reads as 8f986b52; `origin/dev` has since moved to 15dffc80 - not re-diffed). Frappe
source inside the local container `hrlocal-bench`, read with grep and cat only.
I did not touch dev or production.

### Headline

**Frappe's built-in push cannot be used as it is. It sends through Frappe's own
server and Google Firebase, and it does not fit a plain browser push.** The smallest
fit is web push with our own key pair, sent from our own workers. Web push itself
costs nothing.

### Facts (each one read this session)

| # | Finding | Label |
|---|---|---|
| F1 | Local `hrlocal-bench` runs Frappe **16.33.1**. Production and dev versions not checked. | proven (local only) |
| F2 | The portal registers `/api/method/alvoraa_portal.field_app_pwa.portal_service_worker`, scope `/hrms-employee` (hrms-employee.html line 106). The check-in page registers a second worker, scope `/checkin` (field-checkin.html line 1362). | proven |
| F3 | The portal worker today has three lines: install, activate, and an empty fetch handler. No push listener. It is served by a Python function with `Service-Worker-Allowed` and `Cache-Control: no-cache, no-store`. So a changed worker reaches phones at the next load - no stale-cache risk. | proven |
| F4 | `frappe/push_notification.py` sends to a **central relay server** whose URL must be set as `push_relay_server_url` in site config. Calls are `notification_relay.api...` and tokens are `fcm_token`. That is Firebase Cloud Messaging through the relay. The Push Notification Settings doctype exists (`integrations/doctype/push_notification_settings`). | proven |
| F5 | In `hrlocal-bench` common_site_config, `push_relay_server_url` is absent (count 0). So the relay is not switched on locally. Dev, production, tenants: not checked. | proven local / not checked elsewhere |
| F6 | The HRMS app's own phone page has `hrms/frontend/src/utils/pushNotifications.js` and `public/frappe-push-notification.js`. That is the relay route, for the `/hrms` PWA, not our `/hrms-employee` portal. Not read in depth. | proven exists / inferred not usable by our portal |
| F7 | `pywebpush` / VAPID libraries are **not installed** in `hrlocal-bench`. | proven (local) |
| F8 | `alvoraa_portal/requirements.txt` exists and the Dockerfile installs the app with `pip install -e apps/alvoraa_portal` (line 297). So a new Python library goes in that file and needs **no Dockerfile edit, but a new image build**. | proven |
| F9 | `deploy/nginx.conf` has no `Content-Security-Policy` header (searched, none). `Permissions-Policy` lists only geolocation and camera, so it does not block notifications. Nothing in nginx stops a push subscription. | proven (grep of nginx.conf; app-level headers in hooks.py not found either) |

### Frappe-first answer

- **Frappe relay route:** the text of each notice leaves our servers, goes to Frappe's
  relay, then to Firebase, then to Google. We would depend on a third party staying up,
  on each tenant being registered with it, and on Firebase. It is built for the Android
  app route (FCM tokens), which is the *later* slice, not Chrome web push. [inference:
  from F4 and F6; I did not test it.] Recommend: **not for this slice.** Revisit it for
  the Android app slice.
- **Frappe Notification Log** (the bell) already exists as the *source* of notices.
  Reuse it as the trigger - send a push when a log row is made. Which events qualify is
  an open question in the source request, not mine.
- **Self-hosted web push:** the browser gives us an address on Google's, Mozilla's or
  Apple's push service. Our worker posts to that address, signed with our private key.
  The payload is **encrypted so only the person's browser can read it** (that is how the
  web push standard works - I am stating the standard, not testing it). Google, Mozilla
  and Apple see that a push happened, to which browser, and its size. They cannot read
  the words. No Frappe server and no Firebase account are needed.

### What this adds to run

| ID | Item | Cost / risk | Level | Decision |
|---|---|---|---|---|
| OPS-1 | One Python library (pywebpush or similar) in `alvoraa_portal/requirements.txt`. Needs an image rebuild and a normal deploy. Pin an exact version. | Small, one-off; then patched with the image like the rest. | Recommend | |
| OPS-2 | Outbound HTTPS from workers to push services (fcm.googleapis.com, Mozilla, Apple). Not checked: whether the server or Docker network blocks outbound. | A blocked port means silent no-send. Test from a dev worker first. | Recommend | |
| OPS-3 | One new table: a subscription per person per browser (address, two keys, user, when added, last success). | About 1 to 3 rows per employee, a few hundred bytes each. At 2,000 employees, a few MB. Tiny. [estimate, from row size and headcount] | FYI | |
| OPS-4 | Dead-subscription cleanup: when a push service answers 404 or 410 Gone, delete that row at once. Avoid a separate scheduled job - do it in the send path. | Without it, the table fills with dead rows and every send wastes time. | Recommend | |
| OPS-5 | Send through the existing background queue, never inline in a save. Pick a queue that a running worker listens on (lesson 1: `worker-long` once missing left jobs queued forever). Retries bounded; timeout set. | A slow push service must not slow an approval click. | Recommend | |
| OPS-6 | **The private key is a new secret in every environment.** Keep it in site config (not in code, not in a job argument, not in a log, no fallback default). Generate and set it by hand per environment; I will not write it into a file. Read back from outside that it took effect. | Lost or leaked key = anyone can send as us, or all subscriptions must be redone. | Recommend (P2 before any dev use) | |
| OPS-7 | **One key pair or one per tenant?** Each tenant is its own address (dtc.alvoraa.co, dev.alvoraa.co), and a subscription is tied to the key it was made with. Recommend **one key pair per environment** (one for dev, one for production), shared by its tenants. The public half is not secret. It is simpler to run, with one thing to rotate. Trade-off: rotating the key means everyone must re-allow. | Per-tenant keys multiply secrets with no gain I can see. [inference] | Recommend, needs your yes | |
| OPS-8 | Per-company on/off switch, off by default, plus a stop-all switch we can flip without a deploy. This is the rollback: flip the switch and sending stops, the table stays. | Without it, rollback means a redeploy (about 7 min wasted on every deploy, lesson 22). | Recommend (P1) | |
| OPS-9 | Service worker change: add a push listener and a click handler to the worker text in `field_app_pwa.py` (and decide whether `/checkin` also needs it - probably not, to stay small). Scope stays `/hrms-employee`. | Small. Because the worker is never cached (F3), a bad worker can be fixed fast. | FYI | |
| OPS-10 | nginx: probably **no change**. If nothing needs changing, do not edit `nginx.conf` - one file serves production and dev (lesson 13). If a change appears, it must pass the nginx test gate first. | Avoids touching the live proxy. | Recommend | |
| OPS-11 | CI: a test that a failed send does not break the action that caused it; one that dead rows are deleted; a static check that no key value is in the repo. Slice runs on a fresh site (lesson 6). | Without them, the first sign is a broken approval. | Recommend | |

### Run cost (rough)

- Web push service itself: **free** from Google, Mozilla and Apple. [estimate; web push
  has no per-message fee as far as I know - I did not check today's pricing pages.]
- Extra server cost: a few MB of data, a few seconds of worker time per notice. No new
  container, no new broker, no new vendor, no new bill.
- Not free: **build and test time, one image rebuild, a permanent library to patch, and
  one more secret to guard.**
- Frappe relay route would add a dependency on a third-party service. I did not check
  its terms or pricing.

### Red flags

1. **P1 - no kill switch, no rollback.** See OPS-8. Build the stop switch first.
2. **P2 - locked-screen text.** A push shows on a locked phone, and phones are sometimes
   shared. Recommend the text says only "You have a new notice in Alvora" - no pay
   figures, no leave reasons, no names. Decision is Surbhi's (open question 2).
3. **P2 - shared phone or browser.** A subscription belongs to a browser, not a person.
   If a second person signs in, the first person's notices can still arrive there.
   Sign-out must delete that browser's subscription. Open question 4.
4. **P2 - the key pair.** It does not exist yet. Creating it is a step for Surbhi to
   approve; I give the commands at the release stage.
5. **P3 - scheduler ticks about every 4 minutes** (memory note). Anything meant to
   arrive "on time", like a shift reminder, can be minutes late. Event-triggered pushes
   (a request approved) are not affected, because they go out through the queue at once.
6. **P3 - email is muted on production,** and tenant login domains have no mailbox. So
   push may be the only outside channel. That makes a silent failure matter more:
   recommend a log line per send (who, when, result - no text) so a dead channel is seen.
7. **P3 - iPhone only works when the portal is added to the home screen.** Not an ops
   problem, but it sets expectations. [inference, from the source request]
8. **Not checked:** Frappe version on dev and production; whether outbound traffic from
   workers is open; what other code already creates notices; Android app push (out of
   scope).
9. **Chrome notice permission** is asked in the browser by a person's click. It should
   never be requested on page load.

### Subtract pass

Removed: any proposal for a retry queue of its own, a push dashboard, per-tenant keys,
a new container, a cache, and an nginx change. Kept: the key, the table, the library,
the switch. Four items; nothing else is needed to meet the request.

### Open questions for Surbhi (smallest set)

1. One key pair per environment (OPS-7) - yes?
2. Is it right to stay off Frappe's relay for this slice? (My recommendation: yes.)


## Section 2 - Design (22 Dec 2026)

Advice only. No deploy, no key made, nothing changed. Read: worktree `.claude/worktrees/193-one-app` at 8f986b52 (proven by `git log`), plus the local bench `hrlocal-bench`, site `ppj.localhost`, read-only. I did not touch dev or production. Decision column is blank for Surbhi.

### Page weight and load time (3G phone)

- **Proven:** `portal.js` is 1,760,119 bytes raw, 477,257 gzipped (local file). The ask card is a few hundred lines of JS inside it. Estimate: +3 to 6 KB gzipped, under 1% of what the phone already loads. A phone on 3G (about 400 KB/s, estimate) pays under 0.02 s. Not measured; no phone or throttled run was done.
- The ask card only draws when the person opens Notifications, and asks nothing on load. So the 2.5 s budget is not touched at first paint. **Inference.**
- **The worker is served `no-cache, no-store, must-revalidate`** (proven, `field_app_pwa.py` ~427). Today it is 3 lines (~250 bytes). Adding push and click handlers makes it roughly 1 KB. The phone re-fetches it on each portal open, so every phone picks up a changed worker within one visit. Small cost, and a bad worker can be fixed fast.
- **Trap, proven by the code comment (~396):** the worker must keep caching nothing. The push code must not add a cache.
- **A changed worker means:** the phone installs it, and `skipWaiting` + `clients.claim` make it live at once (proven). There is no permission prompt for that. But a push permission and subscription belong to the worker's scope `/hrms-employee`, so nothing to redo for people. **Do not widen scope** (the code says why). Not checked: how Chrome treats a worker that is byte-different but only on the next open; fine either way.

### Caching

- **No cache on push data at all.** The status call the card makes (on, off, company switch) must be a plain uncached GET/POST. The company switch is already read through a cached value in held-day code (proven `held_day.py` 201), so flipping it must clear that cache the way those switches do. **Inference; engineer confirms.**
- The head-count and "last good send" are computed on the HR card only, a handful of opens a day. No cache needed. [ASSUMPTION: HR opens it rarely.]

### What must never be public

| ID | Item | Rule | Level | Decision |
|---|---|---|---|---|
| OPS-12 | VAPID private key | Site config only. Never in git, a log, a job argument, a page or an API reply. Only the **public** half is sent to the browser. I will not create it; user-run commands come in section 5. | P1 | |
| OPS-13 | Subscription table (push address + two keys) | Not readable by any role through the normal list or API. Only the owner may add or delete their own row (server checks the user, not a value sent by the page). No export, no report. HR sees only a count. | P1 | |
| OPS-14 | Send log | One line per send: when, result code, company. No notice text, no name, no push address. Same for errors (keep the push address out of tracebacks). | P1 | |
| OPS-15 | The subscribe and unsubscribe calls | Signed-in only, never `allow_guest`. The worker route is guest by necessity (like today's); it holds no secret. | P1 | |

### The designer's proposals that touch operations

| ID | Proposal | My view | Level | Decision |
|---|---|---|---|---|
| OPS-16 | Per-company switch as a **Company custom field** | **Agree.** Same pattern as held days (proven `held_day.py` SWITCH, `hold_odd_punch_days` style Check field, default 0). Needs a patch or fixture to add the field, and the cached-value clear above. | Recommend | |
| OPS-17 | Stop-all as a **site-config key**, HR sees a banner | **Agree, one change.** Site config is per site, so "stop all companies" on a tenant works, but for dev and production it is one flip per site. Say that to Surbhi: one command per tenant, and a read-back each. Needs no deploy. Without a site-config read at send time, it does nothing, so test that a flipped key stops the next send. Build and test first (decision 9). | Recommend | |
| OPS-18 | "Last good send" line | **Agree, with limits.** Store only one timestamp (on the send path, set when a push service says accepted). Reading it is one cheap read. It shows a dead channel only if someone looks. **Not checked:** who looks (still unnamed, her decision 10). W-39 promises "tell your Alvora contact", so someone must be named before the pilot. | Recommend, P2 | |
| OPS-19 | **Quiet hours 9 pm to 7 am** | **Agree**, with the time zone fixed by the server, not the phone. **Proven (local):** `ppj.localhost` System Settings time zone reads `Asia/Kolkata`. Frappe's `now_datetime()` follows that setting per site. **Not checked: dev, production and every tenant** (I did not touch them). Docker compose files set no `TZ` (grep, no match), so the container clock is probably UTC [inference]. **Recommend:** use Frappe's site-aware "now", never Python `datetime.now()`, and read each tenant's time zone before the pilot. A tenant not set to Asia/Kolkata would buzz people at the wrong hour. Also a test at 8:59 pm, 9:00 pm, 6:59 am, 7:00 am (designer says 9:00 in, 7:00 out). | Recommend, P2 | |
| OPS-20 | "Not now" remembered in the browser under the person's id | **Agree.** Costs the server nothing. Browser storage is cleared if the person clears site data; then the card shows again. Acceptable. Security confirms (designer's question). | FYI | |
| OPS-21 | Removing an earlier person's push address when another signs in | **Agree, and I would do it, but call it a clean-up, not a guarantee.** The page can only drop an address it can see in that browser, and the server must check that the address belongs to the previous user. Cost: one extra call at sign-in, small. Does not fix a phone where the browser data was lost, and does not fix a person who never opens the portal. Delete on the server must not fail the sign-in if it errors. | Recommend | |
| OPS-22 | Designer's decision 2: no 7 am catch-up push | **Agree.** A catch-up needs a scheduled job (and the scheduler ticks about every 4 minutes, memory note), plus a state. Not for this slice. | Recommend | |
| OPS-23 | Night hint for HR in "Send a notice" (W-41, W-42) | **Agree.** Cheap, and stops HR believing phones buzzed. The server tz in OPS-19 decides what the hint shows. | Recommend | |

### Where I disagree or want more
- I do not disagree with any placement. My one change is OPS-17 (be clear that stop-all is per site) and OPS-19 (check time zone per tenant before relying on 9 to 7).
- **Not checked, still open from section 1:** outbound HTTPS from workers (OPS-2), worker queue for sends (OPS-5), nginx (OPS-10, no change expected).

### Subtract pass
Removed: any suggestion of a cache for push data, a status dashboard, a catch-up job, a table of send log rows (a log line is enough). Nothing else could go.


## Section 3 - Requirements (22 Dec 2026)

Advice only. No code, no key made, no push, no deploy, nothing changed on any server, tenant or bench. The Decision column is blank for Surbhi.

**What I read:** `origin/dev` at **e6b5af8e** (fetched 22 Dec; files read with `git show origin/dev:<path>`), the slice folder in the shared checkout (`00-decisions.md`, brief, design, prototype-v3 not opened beyond the design text), and the local container `hrlocal-bench` (Python 3.14.7, cryptography 50.0.1), read-only. One read-only `pip install --dry-run` ran inside `hrlocal-bench`; it installed nothing. I did not touch dev or production. I did not read `01c-security-privacy-requirements.md` (the security engineer is writing it).

Labels: **proven** = I read it or ran it today. **inferred** = follows from something I read. **not checked** = I could not.
Gate column: **MD** = must before dev pilot. **MC** = must before a real company. **OPT** = optional. **WAIT** = waiting for Surbhi's decision.

### Things to know first

1. **Nothing here is a blocker, but three items need her before dev:** the contact address that goes into the key's `sub` field (OPS-35), the named watcher (OPS-42, already open), and her word to create the key (OPS-34).
2. **Smaller dependency possible (OPS-30, OPS-31).** Because the locked-screen line is fixed, the push can carry **no text at all**; the worker shows the fixed line. Then we need **1 new package, not 11**. Engineer and security must confirm.
3. **Production egress and each tenant's time zone are not checked.** Both can silently stop the whole feature (OPS-32, OPS-28).

### A. Sending: queue, workers, batches, retries

| ID | Requirement (testable) | Why / evidence | Gate | Decision |
|---|---|---|---|---|
| OPS-24 | **Stop-all switch, built and tested first.** One config key, read with `frappe.conf` (the engineer names it). Checked (a) when the push is queued and (b) at the **start of every batch job**. Test: set it, then the next batch sends 0 and logs "stopped". Read the value back after setting it. Recommend it lives in **`common_site_config`** so one edit stops every tenant in that environment; a site-level key may override for one tenant. Takes effect when the batch running now ends (at most 50 sends, OPS-25), not at the next deploy. **Measure the real delay on dev** and write the number down. | Decision 9. Sends happen in a new job per batch, so each batch re-reads config (inferred: Frappe reads config at the start of each job; the delay is to be measured, not assumed). **Correction to my OPS-17:** I said one flip per site. `common_site_config` makes it one flip per environment. | MD | |
| OPS-25 | **Where sends run.** Never in the request that saves the announcement. The announcement already sends in a background job: `send_one`, queue `long`, `job_id="announcement-"+name`, `deduplicate=True` (proven, `announcements.py` ~426, `origin/dev` e6b5af8e). The push is queued from there **after the Notification Log rows are written and committed**, as batch jobs of **50 subscriptions** on queue `long`, with a `job_id` made from the notice name + batch number and `deduplicate=True`. Job timeout **300 s**. Each push request: connect 3 s, read 5 s. Job arguments hold only the notice name and a batch number, **never an address, key or text** (Redis stores arguments). | `worker-long` listens on `long` (proven, `docker-compose.app.yml`: `bench worker --queue long`); dev uses the same app file plus its overlay (devstack overlay lists no worker of its own: proven by grep, so it inherits). `send_one` can be re-run when a "Sending" notice goes stale after 10 min (proven, `STALE_MINUTES`), so without the `job_id` a re-run would **push twice**. | MD | |
| OPS-26 | **Capacity and the shared queue.** One `long` worker runs one job at a time, and the same queue carries tenant provisioning and `recalculate_all_progress` (proven, compose comment). Estimate: 50 sends at about 0.3 s = about 15 s a batch; 300 people = 6 batches = about 90 s [estimate, not measured; **measure on dev with 50 test rows**]. Fine for "a few hundred people per tenant". **Ceiling:** above about 500 recipients per notice, or if provisioning is seen waiting, revisit (a second `long` worker is a compose change, not for now). | Stated so nobody finds the limit by surprise. nfr-budget has no number for push; the only budget that touches it is "whitelisted API call p95 <= 500 ms" (section 2), which holds because the save never waits for the push. | MD | |
| OPS-27 | **Retries and dead rows.** Push service answers **404 or 410** -> delete that subscription row at once. **429, 5xx, timeout** -> retry **once** after `min(Retry-After, 10 s)`, then give up and count it failed; **never re-queue** (there is no catch-up). **400, 401, 403** -> **do not delete** (it means our key or request is wrong, not that the phone is gone); count as "rejected". Test each code with a fake push server. | Deleting on 403 would wipe every subscription after a bad key change. | MD | |
| OPS-28 | **Quiet hours, in the site's time zone.** Re-check the clock **when the batch starts**, not when the notice was saved: a job delayed in the queue past 9 pm sends nothing. Use Frappe's site-aware now, never `datetime.now()`. Tests at 20:59, 21:00, 06:59, 07:00 (21:00 in, 07:00 out, as the design says). **Before the pilot, read the time zone of dev.alvoraa.co and of the chosen company's tenant.** | Proven earlier: local `ppj.localhost` = `Asia/Kolkata`. **Not checked: dev, production, any tenant.** Compose sets no `TZ` (grep, no match), so container clocks are probably UTC (inferred). A tenant not on Asia/Kolkata would push at the wrong hour. | MD (dev tz), MC (company tz) | |
| OPS-29 | **Push lifetime (TTL) must not run into the night.** Send each push with a time-to-live of `min(2 hours, time left before 9 pm)`. | A phone that is offline at 8:50 pm gets the push **when it comes back online** (the push service holds it). Without a TTL, "nothing is sent 9 pm to 7 am" is true for our server but false for the phone in her pocket. This is a gap in how decision 6 reads; I think it is the intended meaning. 2 hours is my estimate of a useful life for a notice. | MD | **WAIT** (confirm the 2 h) |
| OPS-30 | **One fixed tag on the notification** so three notices in a row show one line, not three. Worker-side, no server state. | Cheaper than a per-person send cap, and stops "buzz fatigue" that makes people turn it off. A per-person cap (a Redis counter, e.g. 3 an hour) is **OPT**; add it only if the pilot shows a flood. | MD (tag), OPT (cap) | |

### B. The new Python dependency

| ID | Requirement | Evidence | Gate | Decision |
|---|---|---|---|---|
| OPS-31 | **Preferred: `py-vapid` only, no message body.** Pin `py-vapid==1.9.6` (exact) in `alvoraa_portal/requirements.txt`. The push carries no text; the worker shows the fixed line ("Alvora / You have a new notice") and ignores any body. Sending is one HTTPS POST with the VAPID header, using `requests`, which is already installed. | **Proven today (22 Dec) on PyPI:** py-vapid 1.9.6 needs only `cryptography>=46`. **Proven (dry run in `hrlocal-bench`):** `pip install --dry-run py-vapid==1.9.6` would install **1 package** (py-vapid itself). **Inferred, not tested with a real phone:** the web push standard allows a push with no body, and Chrome accepts it if the worker then shows a notification. **Prove on a real Chrome on Android in the pilot.** Fixed text is why this works; if she later wants per-person text, this choice must be reopened. | MD | **WAIT** (engineer + security confirm) |
| OPS-32 | **Fallback: `pywebpush==2.5.0`** (released 30 Aug 2026, PyPI, checked 22 Dec). **Proven by dry run:** it would install **11 packages**: aiohappyeyeballs 2.7.1, aiohttp 3.14.5, aiosignal 1.4.0, attrs 26.1.0, frozenlist 1.8.0, http_ece 1.2.3, multidict 7.3.0, propcache 0.5.4, py-vapid 1.9.6, pywebpush 2.5.0, yarl 1.25.1. It needs `cryptography>=47`; the local image has **50.0.1** (Frappe pins `~=50.0.0`: proven in the local Frappe `pyproject.toml`), so no conflict and nothing downgraded. Cost of choosing it: 10 extra packages to patch for ever, and `aiohttp` is for async sending we do not use. | Use only if OPS-31 fails on a real phone. | OPT | |
| OPS-33 | **What the dependency does to the image and to CI.** The Dockerfile installs the app with `pip install --no-cache-dir -e apps/alvoraa_portal` (proven, `deploy/Dockerfile` ~297), so a line in `requirements.txt` needs **no Dockerfile edit but a full image rebuild and a normal deploy** (no extra time estimated; I did not time a build). CI re-runs `pip install -q -e ... apps/alvoraa_portal` on every run, **even when the bench cache hits** (proven, `ci.yml` "Install this repo's apps"), so CI will pick the new line up. Gate: `python -c "import py_vapid"` in the CI image step so a missing install fails loudly, not as a swallowed send error. Production's installed `cryptography` version is **not checked**; same Dockerfile, so same pin (inferred). Do not use a range: the existing `anthropic>=1.8,<2` line is a range and I recommend the new line is not. | | MD | |

### C. Network and key

| ID | Requirement | Evidence | Gate | Decision |
|---|---|---|---|---|
| OPS-34 | **Outbound reach from the workers.** One read-only HTTPS request from a **dev** `worker-long` container to `fcm.googleapis.com` (the Chrome push host, from memory of how Chrome subscriptions look; **read the real hosts out of the first pilot rows**, do not trust my list). Edge uses a Windows host, Firefox a Mozilla host; Chrome is the scope. Production: same one request, **only with her word** (the wall). Result is written down with date. Expect **HTTP 200/400-class answers, not a timeout**. | **Not checked on dev. Not checked on production.** I know of no egress filter on the server; I did not look. A blocked port is a silent "no send" (OPS-2 earlier). | MD (dev), MC (prod) | **WAIT** (prod request) |
| OPS-35 | **Her step: the key pair, and one decision with it.** (a) **Her word to create** one pair for dev now, one for production later (decision 5). Commands will be in §5 for her to approve; I do not run them. (b) **The `sub` contact:** the push services want a contact address or URL in every signed request. It is not secret but the push service sees it. She chooses it (an Alvora mailbox or `https://alvoraa.co`-style page; **not** a tenant's login domain, which has no mailbox). Without it some push services refuse the send (from memory of the standard; not checked today). | Creation is a one-way-ish act only in the sense that it fixes who we are to the push service. | MD | **WAIT** (both) |
| OPS-36 | **Where the key lives, and how it stays out of things.** Private key in site/common config only, read at send time. **Never** in: git, the image, a job argument, a log or Error Log line, an API reply, the page. Only the public half goes to the browser. No fallback default (lesson 11): a missing key means "feature off, say so in the log once", not a default. **Log hygiene (new):** a failed send raises an exception whose text can contain the **push address** (the `requests` error text names the URL). So catch it and log **only the status code or the exception class**, never `str(e)` and never `frappe.log_error(...)` with the traceback. Test: force a connection error and grep the log and Error Log for the fake address. CI: add `*.pem` and `private_key*` to `scripts/check_tracked_keys.py` (proven: the list has `*.jks, *.p12, *.p8 ...` but **no `*.pem`**). gitleaks already runs on new commits (proven, `ci.yml` Key guard). | `py-vapid` writes `private_key.pem` when it generates a pair, so the file name is a real risk. | MD | |
| OPS-37 | **Backup of the key.** The pre-deploy backup already tars `sites/*/site_config.json` and `common_site_config.json` into `.config-backups` and copies it to S3 **if `BACKUP_BUCKET` is set** (proven, `deploy.yml` ~331-340; otherwise it only warns). So the key is covered by the existing backup. **No separate vault, no second copy.** Losing the key costs "everyone taps Turn on again" (a few hundred people), not data. **Not checked: whether `BACKUP_BUCKET` is set.** The config tarball is therefore a secret file: security owns who may read the bucket. | Subtract: no new backup job. | MC | |
| OPS-38 | **Rotation.** Only on a leak or a lost key. **Effect, stated plainly:** every existing subscription is tied to the old key. The new key's signature is refused by the push service (400/403, not 410), so **every person must turn it on again**. Rows are not deleted by the send path (OPS-27); they are skipped (OPS-39) and cleaned by one command. No overlap period of two keys (not worth building for a few hundred people). Do it outside 7 am to 9 pm... i.e. in quiet hours, and tell HR. Rotation is per environment and changes nothing in the other. | Consistent with her decision 5 and my OPS-7 trade-off. | OPT (procedure written in §5) | |

### D. Data, backups, restore, subscriptions

| ID | Requirement | Why | Gate | Decision |
|---|---|---|---|---|
| OPS-39 | **Each subscription row stores a short key id** (for example the first 8 characters of a hash of the public key; not secret). A send uses **only rows whose key id equals the current key's id**. | One column closes two holes: (1) **production data restored onto dev** brings production phone addresses; dev has its own key, so those rows do not match and nothing is sent (even a mistaken one); (2) after a rotation the old rows are skipped. Cost: one field. | MD | |
| OPS-40 | **Restore rules, written in `DEPLOYMENT_RUNBOOK.md` or `REHEARSAL.md` (engineer or I add the line; I have not edited either).** (a) A restore onto another environment must **not** bring the other environment's site config (the backup tarball holds the **production private key**; copying it to dev would make dev able to push to real phones). (b) After any restore onto a different environment, delete all subscription rows once. Both lines also go in §5. **Not checked:** whether anyone restores production onto dev today; I found no script that does (`scripts/prove_backup_restores.sh` restores into a throwaway database only: proven by reading its header). | | MC | |
| OPS-41 | **The new table and the backups.** The subscription table is in the normal dump, so it is restored with the site and covered by `prove_backup_restores.sh` (it counts tables; at least 100: proven). Size: 1 to 3 rows per person, a few hundred bytes each: for 2,000 people a few MB (estimate; the same as my OPS-3). No retention job: rows go on 404/410, on sign-out, on a second person signing in (OPS-21), and when the person leaves (**counsel question, decision 12, still open: WAIT**). A **row cap of 5 per person** (oldest dropped) stops one person filling the table. | The "delete on leaving" rule needs counsel before a real company (decision 12). | MD (cap), MC (leaver rule) | **WAIT** (leaver rule) |
| OPS-42 | **A new DocType needs its two registrations** (the repo's memory note says `en.csv` row and a class in `subscription.py`). I did not re-read that note's detail; the engineer must. Also: no role may read the table through the list or API (my OPS-13); a test asserts it from a normal HR Manager session. | | MD | |

### E. Endpoints, rate limits, service worker, nginx

| ID | Requirement | Evidence | Gate | Decision |
|---|---|---|---|---|
| OPS-43 | **Rate limits on subscribe and unsubscribe.** Use Frappe's `rate_limit` through the repo's own hashed wrapper (`field_app_limits.py`; it exists because Frappe writes the raw value into the Redis key; it already has a `SELF_KEY` for "a signed-in employee about their own records": proven). POST only (a GET is skipped by the limiter: proven, comment in `expense_evidence.py` ~640). Start at **10 calls an hour per person** [estimate: a person turns it on once, retries a few times]. The status read (what the card asks on opening Notifications) is **not** limited tightly; it is a read. | | MD | |
| OPS-44 | **nginx: no change, and the reason.** Proven (`origin/dev` e6b5af8e): `deploy/nginx.conf` has **no** `Content-Security-Policy`, and none is set in `alvoraa_portal/hooks.py` or `deploy/` (grep, no match). `Permissions-Policy` lists geolocation and camera only. The new calls go through `location /api/` (120 requests a minute per address, burst 30: proven, lines 111 and 347). **Watch-point (inferred):** the file's own comment says a depot of 400 phones on one Wi-Fi is refused at that zone. If many people at one site turn push on in the same minute during a pilot wave, some get a 429. Pilot first; **if a 429 is seen, add a path to the existing 600-a-minute device zone, which is an nginx edit and so must pass `scripts/check_nginx_parses.sh` first (lesson 13)**. Do not edit `nginx.conf` pre-emptively. | The one nginx file serves production and dev. | MD (no edit), OPT (the edit) | |
| OPS-45 | **Service worker: no old worker lingers.** Keep exactly what exists (proven, `field_app_pwa.py` ~206-210): served with `Service-Worker-Allowed` and `Cache-Control: no-cache, no-store, must-revalidate`; `skipWaiting` + `clients.claim`. Rules: (a) the worker adds **no cache**; (b) the push handler **always** calls `showNotification` (Chrome shows its own generic "updated in the background" notice if a push arrives and we show nothing); (c) scope stays `/hrms-employee`; (d) the worker's text carries a version comment so a test can assert the served worker contains the push and click handlers and the header is unchanged. A test fetches the route and asserts the header string. A phone fetches the worker on each portal open (inferred from the header), so a bad worker is fixed in one visit; **a phone that never opens the portal keeps the old one**, which is harmless (old worker has no push handler, so it shows nothing). | | MD | |

### F. Monitoring, the dead channel, rollback, CI

| ID | Requirement | Evidence | Gate | Decision |
|---|---|---|---|---|
| OPS-46 | **The send log.** My reading of "a log line per send": **one line per batch job**, not one per phone (300 phones would be 300 lines): time, notice id, company, counts `sent / gone / failed / rejected / skipped_quiet / skipped_keyid`. No text, no name, no address, no user id. A line **per phone is OPT** if she wants it; I do not recommend it. Lines go to the container log, which is capped at 3 files of 50 MB per container (proven, compose `logging`), so `docker logs` reaches back only days on a busy worker. That is enough for debugging. **It is not a CERT-In 180-day record** and I do not claim it is; security owns that question. | | MD | **WAIT** (per batch or per phone?) |
| OPS-47 | **"Last successful send"** = one timestamp per company, written when a push service answers 2xx. Shown to HR (design W-38/39). **Dead-channel signal:** if a notice was sent in daytime and no 2xx came back in the next 24 h while subscriptions exist, the HR line says so. If a batch has **10 or more attempts and zero 2xx**, write one warning log line "channel failing" (outbound blocked or key wrong). | A silent channel is the main risk (email is muted on production: brief). | MD | |
| OPS-48 | **Who watches it: not named.** The line W-39 tells HR to "tell your Alvora contact". Until a person is named, nobody is told. I recommend **no alert tool** (no new observability stack). The existing `worker-health.yml` (every 15 minutes; proven) already turns red if the `long` worker is dead, which is the other way push dies. The named person looks at the "last successful send" line and at `worker-health` once a day during the pilot. | Open since decision 10 and design question 5. | MD | **WAIT** (a name) |
| OPS-49 | **Rollback.** Fast: set the stop-all key (OPS-24); the table stays; takes effect in the time measured on dev. Per company: untick the switch (HR). Full: redeploy the previous image tag with migrations off (lesson 20); the new table and Company field stay and are harmless. **Measure rather than assume:** a rollback redeploy takes about 7 minutes today (lesson 22: 6 min 54 s dev, 7 min 09 s production, read 22 Sep), so stop-all, not redeploy, is the real rollback. The previous tag existing in the package we pull from: **not checked** (§5). | | MD | |
| OPS-50 | **Migration.** Two additions: a Company check field (default 0) and the subscription table. **Dry run on a copy per `REHEARSAL.md` before any real company** (the Company field touches every tenant). Not run; no tenant touched. A rehearsal figure for migrate time is **not measured**. | | MC | |
| OPS-51 | **What CI must gate** (smallest set; each a test that **must be seen to fail first**: break it, watch it fail, restore): (1) stop-all stops the next batch; (2) 404 and 410 delete the row, 403 does not; (3) a send failure does not break the announcement save; (4) quiet-hours edges 20:59, 21:00, 06:59, 07:00 in the site zone; (5) rows with a different key id are skipped; (6) no log or Error Log line holds the fake push address after a forced error; (7) `*.pem` in the key guard; (8) the worker route's cache header; (9) subscribe is not `allow_guest` and a user can delete only their own row; (10) the table is unreadable to HR through the API. Run on a fresh site built the way CI builds one (lesson 6). No new CI job; these join the existing Python tests. | | MD | |

### Red flags (bad news first)

- **P1 before a real company: production egress and every tenant's time zone are not checked** (OPS-28, OPS-34). Either one makes the feature fail silently or push at the wrong hour.
- **P2: no named watcher** (OPS-48). A dead channel has no one to be told.
- **P2: TTL gap** (OPS-29). Without it a phone can show a notice at night.
- **P3: the production private key sits in the config backup tarball** (OPS-37, OPS-40). Fine today; becomes a leak if that file is restored onto dev.
- **P3: `*.pem` is not in the tracked-key guard** (OPS-36).

### Where I expect to disagree with the design

1. **OPS-31:** the design and brief say pywebpush or equivalent. I recommend no text in the push, so only `py-vapid`. If the engineer finds a real reason for a body, say it.
2. **OPS-46:** "a log line per send" read as per batch.
3. **OPS-24:** stop-all at environment level (`common_site_config`), not per site as I wrote in OPS-17.

### Not checked

Dev and production: time zone, egress, `BACKUP_BUCKET`, Frappe version, whether the previous image tag exists in the package. The real push hosts a Chrome subscription uses. Whether a body-less push works on a real Android Chrome. Config re-read speed (to be measured on dev). Timing of a build or a migrate. `01c` (written in parallel). Prototype-v3 file itself (I read the design text only).

### Subtract pass

Removed from my own first draft: a per-person send cap (now OPT, tag instead), a per-phone log line, an alert tool, a second key for overlap on rotation, a separate key vault, a retry queue, an nginx edit. Not removed: the key id column (one field, closes two holes). I also shrank the dependency from 11 packages to 1 (OPS-31), pending proof on a phone.


## Section 3b - Requirements revision (23 Dec 2026)

Advice only. No code, no key, no push, no deploy, no change to any server, tenant or the local bench. The Decision column is blank for Surbhi. §1 to §3 above are not edited; where 3b changes an item, **3b governs**.

**What I read.**
- `origin/dev` after `git fetch origin dev` on 23 Dec: **ba9ba4ad86316473dccc0d46723e1261a7473574**, files read with `git show origin/dev:<path>`: `alvoraa_portal/hooks.py` (scheduler entries), `held_reminders.py`, `inbox_api.py` (all), `notices.py` (the `NOTICE_DOCTYPES` line), `hrms/.../employee_documents.py` (the 3 am writer), plus a grep of every `Notification Log` writer.
- Slice folder: `00-decisions.md` to the end, `01-product-brief-v2.md` section 5, `02-functional-spec.md` sections 9 and 17 (and the lines on "last good send").
- Local container `hrlocal-bench`, site `ppj.localhost`, Frappe **16.33.1**, read-only.
- Not production, not dev, not any tenant.

**Two things I did on the local bench, so you know.** (1) I ran two read-only Python scripts (count the SQL statements of the inbox counts; list the indexes of `Notification Log`). They wrote nothing to the database. The inbox helper may set a small cache value. (2) I copied the two scripts into `/tmp` inside `hrlocal-bench` as `q.py` and `q2.py`. **I could not delete them** ("Operation not permitted"). They are harmless text files; the engineer can ignore them.

Labels: **proven** = I read it or ran it today. **inferred** = follows from what I read. **not checked**. Gate: **MD** = before the dev pilot, **MC** = before a real company, **OPT**, **WAIT** = waiting for the user's decision.

### The short answer (bad news first)

1. **A hook on every new row is the wrong trigger. I recommend a small check that runs every 5 minutes instead (a "sweep").** Measured on DTC, one office login got 308 rows in a day and the 3 am job wrote 6,475 rows in 9 days. A hook that queues one send per row would queue thousands of sends. The sweep sends **at most one push per person per run**, however many rows there are. It also sees the held-day rows, which a hook cannot see (see OPS-58).
2. **For "work waiting for you", recommend B2 (the same sweep compares counts).** B1 (a hook at each of 12 places work is created) would copy the Inbox's rules 12 times and drift from the bell. Cost of B2 at 300 people is about 30 seconds of one `long` worker per run (estimate). Table in OPS-56.
3. **One message from you is still needed:** a push is no longer instant. The phone gets it up to about 5 to 8 minutes after the row is written (OPS-59). The brief already accepted "minutes late" for "Send later"; "Now" is the new case.
4. **Nothing here conflicts with "no daily limit".** The only bound I add is one push per person per run, a rate and not a daily limit (OPS-60). It is marked WAIT so you can say if you meant something stricter.

### Changed and unchanged: OPS-24 to OPS-51

**Counts: 16 unchanged, 12 changed, 0 withdrawn whole. Two parts of items are withdrawn (stated inside OPS-25 and OPS-30). 12 new: OPS-52 to OPS-63.**

| ID | Verdict | New text (only where changed) |
|---|---|---|
| OPS-24 stop-all | **changed** | The key is read (a) at the start of every sweep, (b) before every batch of 50 sends, (c) between every chunk of 200 people counted. (a) replaces "when the push is queued", because nothing is queued per row now. Measure the delay on dev as before. |
| OPS-25 where sends run | **changed** | **Withdrawn part:** the per-notice send job (`job_id` from the notice name, batches by notice) and the "queue the push once when the notice reaches Sent" step. **New:** one sweep job per site, queue `long`, `job_id="push-sweep::<site>"`, `deduplicate=True`, timeout 300 s, **no job arguments at all** (the precedent is `held_reminders.enqueue_daily`: proven, same call shape). The cron entry only queues it. Sends go in batches of 50 inside the job, connect 3 s, read 5 s. It stops itself at 240 s and logs "ran out of time"; whoever is left is handled by the next run. This changes spec AC-31, AC-34 and AC-35: the business analyst must re-trace. |
| OPS-26 capacity | **changed** | Redone in OPS-56 and OPS-57. |
| OPS-27 retries | **changed (one line added)** | A 429 from the push service ends the sends of this run (do not wait; the next run tries). 404/410 delete, 400/401/403 do not, one retry on 5xx or timeout: all unchanged. |
| OPS-28 quiet hours | **changed** | Two clocks, both site time: the **row's creation time** and the **sweep's send time** must each fall in 07:00:00 to 20:59:59. See OPS-53. Tests in OPS-63. Reading the time zone of dev and of the pilot company is still a must (**not checked**; DTC measured as Asia/Kolkata on 23 Dec). |
| OPS-29 TTL | unchanged | Still **WAIT** (confirm the 2 hours). |
| OPS-30 tag | **changed** | **One fixed tag for every push**, as decided. No `renotify`, so a second push replaces the first silently on the lock screen. **Withdrawn part:** the optional per-person send cap; her decision is no daily limit and OPS-55 does the coalescing. |
| OPS-31 py-vapid only | unchanged | The push still carries no body. The worker shows the one fixed line "You have something new" (agreed words, option L3). Still to be proven on a real Android Chrome. |
| OPS-32 fallback | unchanged | |
| OPS-33 dependency and CI | unchanged | |
| OPS-34 egress | unchanged | Still **not checked** on dev and production. |
| OPS-35 key and `sub` | unchanged | Still her word. |
| OPS-36 key hygiene | unchanged | |
| OPS-37 key backup | unchanged | |
| OPS-38 rotation | unchanged | |
| OPS-39 key id column | unchanged | |
| OPS-40 restore rules | unchanged | |
| OPS-41 table and backups | **changed** | The new subscription DocType gets **two more fields**: the person's last pushed row time and the person's last counts (small JSON). No new table. Still a few MB at 2,000 people (estimate). Both fields hold no names and no text. |
| OPS-42 two registrations | unchanged | |
| OPS-43 rate limits | unchanged | |
| OPS-44 nginx | unchanged | Plus a watch-point, OPS-62. |
| OPS-45 service worker | **changed** | The click opens the Notifications page; the one fixed line is "You have something new"; the worker still always calls `showNotification`. The test asserts the served worker holds both strings. |
| OPS-46 send log | **changed** | OPS-61. |
| OPS-47 last successful send | **changed** | OPS-61. |
| OPS-48 watcher | unchanged | Still **WAIT** for a name. |
| OPS-49 rollback | **changed** | Add: stop-all stops the sweep within one batch or one chunk. The cron entry can stay; the sweep returns at once when stopped. Redeploy of the previous tag is still about 7 minutes (lesson 22; not re-measured). The two new fields stay and are harmless. |
| OPS-50 migration | unchanged | The two fields ride on the same new DocType. The Company field still touches every tenant, so the dry run per `REHEARSAL.md` still comes before any real company. |
| OPS-51 CI gates | **changed** | OPS-63 adds the list. The ten gates stay; the two about "the announcement job" are re-aimed at the sweep. |

### New items

#### A. The trigger (your points 1 and 2)

| ID | Requirement (testable) | Why and evidence | Rec | Gate | Decision |
|---|---|---|---|---|---|
| OPS-52 | **One trigger for the stored half and the Desk half: a sweep, not a hook and not a call in each writer.** One scheduled entry `*/5 * * * *` that **only queues** the job of OPS-25 (precedent in `hooks.py`: `ai_leads.intake.sweep` at `*/5`, "returns before any query on a site that has not switched it on": proven). **Cost when nobody has opted in: zero SQL statements.** First line checks stop-all (config read), then a cached "this site has at least one subscription in a switched-on company" flag. The flag is cached in Redis for 10 minutes and **deleted** whenever someone subscribes, unsubscribes, signs out, or a Company switch changes. If the cache is flushed, the flag is rebuilt with one query on the next run. **A flush therefore costs one query and sends nothing.** Test: a site with no subscription runs the sweep and a statement counter reads 0. On production the scheduler ticks every 4 minutes by default (memory note from Sep; production **not re-checked**), so a `*/5` entry runs every 4 to 8 minutes; dev ticks at 60 s and `*/5` keeps it at 5. | **Rungs rejected.** *Doc event on Notification Log:* the Frappe path that bulk writers use does fire events (proven below), but a hook (a) never sees the held-day renewal, which is a direct database write (OPS-58), (b) needs a cached opted-in set to be near zero cost, (c) needs its own per-person coalescing state, and (d) is called 6,475 times in one night. *A call in each writer:* 15 writers (I counted the `Notification Log` writers in `alvoraa_portal`, `alvoraa_goals` and `hrms`) and the next one added is missed. **Proven (read in local Frappe 16.33.1):** `make_notification_logs` builds each row with `frappe.new_doc("Notification Log")` and calls `.insert(ignore_permissions=True)`, so it goes through the ORM and events fire. **Proven:** the writers I read (`held_reminders._insert`, `employee_documents._notify`, `review_items`) use `frappe.get_doc({...}).insert()`. The sweep does not depend on either fact. | **Recommend** | MD | |
| OPS-53 | **What the sweep reads, so the right rows push and no old row does.** (a) For opted-in people in switched-on companies only. (b) Rows with `read = 0`, created inside the last **30 minutes** (a hard look-back cap: after a stopped scheduler or a deploy nothing older than that is ever pushed; no flood after a restart). (c) **A commit-lag guard:** a job can insert a row at 07:00:10 and commit at 07:01:00 (`run_company` commits after each chunk of 200: proven). A sweep at 07:00:30 would not see it, and a plain "since last run" mark would then skip it for ever. So the read always looks back **10 minutes** and each person's **last pushed row time** (OPS-41 field) stops repeats. (d) **Pushable only if the row was created between 07:00:00 and 20:59:59 site time AND the sweep is also in that range.** A row created at 03:00 is never pushed, at any later hour (her "no catch-up"). A row created at 20:58 and swept at 21:03 is never pushed. (e) One grouped read per 200 people; the `for_user` and `creation` indexes exist (proven on the local bench: `show index` lists both). (f) A person with an empty last-pushed field is treated as "nothing yet", and the **first run for a new subscriber sets the field to now and pushes nothing for old rows.** | A silent miss and a silent flood both look like "it works" in a demo. | **Recommend** | MD | |
| OPS-54 | **Bulk writers.** Test with 6,475 rows written in one transaction for 300 people (the real DTC 3 am shape, 9 days of it): at 03:00 the sweep sends **0** and reads the rows in at most 2 to 3 statements. The same rows written at 11:00 give **at most one push per opted-in person per sweep, not 6,475**. On DTC today that is at most 10 office logins plus any portal person with a pushable row (the real distribution: 10 logins hold 5,782 of 6,475). | The measured shape is the worst case in this slice. | **Recommend** | MD | |
| OPS-55 | **Coalescing.** The window is **one sweep: 5 minutes nominal, 4 to 8 on production** (state it so nobody promises "within a minute"). In one run a person who has new rows **and** a higher work count gets **one push**, not two. Two pushes 15 minutes apart (07:00's held row and 07:15's check-in row) are not merged by the server; the phone's single tag replaces the first on the lock screen. **Also send a `Topic` header** (one fixed short string) so the push service keeps only the newest undelivered message for a phone that is offline. This comes from the web-push standard as I remember it; **not checked against Chrome's push service, test on a real phone**. | One fixed line and one tag mean a second push in the same window tells the person nothing new. | **Recommend** (Topic: Consider) | MD | |

#### B. Work waiting for you (your point 2)

| ID | Requirement (testable) | Why and evidence | Rec | Gate | Decision |
|---|---|---|---|---|---|
| OPS-56 | **Recommend B2: the same sweep counts each opted-in person's work and pushes when a part's count goes up.** Rules: (1) it calls the same `parts()` that `get_nav_counts` calls, counts only (never `get_inbox` rows), so there is **one filter expression for the bell and the push** (the file's own docstring says that is its whole purpose). (2) It runs **as the person** (`parts()` counts under the caller's own permissions with `get_list`: proven by reading `_count_rows`), so the job must set the user per person and put it back. **Parity test the engineer must pass:** for 5 people on a seeded site (employee, manager, HR, CXO, a leaver) the count the sweep sees equals the count `get_nav_counts` returns in that person's own session, part by part. (3) **Push only when a part's count is higher than the stored count for that same part** (not the total: one part up and one down would cancel). A fall is stored silently. (4) The last counts live in the **database** (OPS-41 field), **not in the cache**. A cache flush (every deploy and `clear-cache`) then changes nothing. An empty stored count = baseline, **no push** (so a flush, a restore or a new subscriber never pushes everyone). (5) **Nothing is counted in quiet hours.** The first sweep after 07:00 stores counts and pushes nothing for them (no 7 am catch-up; that work is in the bell). (6) Skip a person with no Active employee record or a disabled login. | **B1 rejected:** 12 parts (proven: `PARTS` has 12 keys), each made by a different doctype; hooks must work out the approver for each, the same as the Inbox filters do, a second copy of the rules. A missed hook is a silent miss. **Measured today on `hrlocal-bench`, `ppj.localhost`, 6 people, running `parts()` plus every `count()`:** 11 to 25 SQL statements and 14 to 88 ms per person once warm; the first call for one HR user took 3,356 ms cold. **Caution:** the local bench holds an older `alvoraa_portal` with **7 parts, not 12** and about 20 employees. **Estimate for `origin/dev` (12 parts): 20 to 45 statements per person; planning figure 0.1 s per person on real data, could be 3 times off.** Not measured on `origin/dev` or on any tenant. | **Recommend** | MD | |
| OPS-57 | **Cost and the point where B2 stops being acceptable.** Table: opted-in people per site, then the work of **one** run (estimate: 30 statements and 0.1 s each). **50: about 1,500 statements, 5 s. 300: about 9,000, 30 s. 500: about 15,000, 50 s.** Runs only 07:00 to 21:00, so about 168 runs a day: at 500 people about 2.5 million statements a day on that tenant (estimate). Queue `long` (the sweep's own `job_id` stops two runs overlapping; `worker-long` runs one job at a time: proven in OPS-26). Time budget: **the whole sweep at most 60 s in a normal run; hard stop at 240 s** (OPS-25). **Acceptable** up to about 300 opted-in people per site and about 600 in total across tenants on the server (60 s per run). **Review at 500 on one site.** **Not acceptable** beyond about 1,000 (100 s, a third of the 5 minutes, and it then delays provisioning by minutes): then count every 10 minutes, or add B1 hooks for the two or three parts that need it. A peak of sends (OPS-26 estimate 0.3 s each) at 07:05 for 500 people is about 150 s: inside the window, and the dedupe skips the next run if it is still going. **What the engineer must prove:** the parity test (OPS-56), a timed run on dev with at least 50 seeded opted-in people (write the seconds down), and that a flush sends nothing. | The time is an estimate; the point is that the number is checked before a real company, not guessed. | **Recommend** | MD (dev timing), MC (a real company's number) | |

#### C. The held-day push (your point 3)

| ID | Requirement (testable) | Why and evidence | Rec | Gate | Decision |
|---|---|---|---|---|---|
| OPS-58 | **The held-day row is renewed in place by a direct database write, so an insert hook never sees it.** Proven in `held_reminders._put`: a returning person's row is changed with `frappe.db.set_value("Notification Log", ..., {"subject", "title", "description", "link", "read": 0, "creation": now, "modified": now})`; only a first-ever row uses `.insert`. Because it moves **`creation` to now and sets `read` to 0**, the sweep of OPS-53 sees every renewal, and **only a renewal**: a second run the same day with nothing changed returns "kept" and touches nothing (proven in `_put`), so it is not pushed twice. **Requirements:** (a) the sweep must use `creation`, not `modified` and not "insert events"; (b) a test renews a row with `set_value` and asserts one push; (c) a test runs `run_company` twice in a day and asserts one push; (d) the 07:00 job queues one job per company on `long` (proven) and commits after each chunk of 200, so the commit-lag guard of OPS-53(c) is **a must**, not a nicety. **Order of events on a normal morning:** rows written 07:00 to about 07:02; the sweep at the next `*/5` tick (about 07:05 to 07:08) pushes. | Her decision 3: every morning until fixed. | **Recommend** | MD | |
| OPS-59 | **The 07:00:00 edge, and the delay she should know about.** Quiet = 21:00:00 up to but not including 07:00:00 site time. **07:00:00 is outside quiet (a push may go); 21:00:00 is inside (none).** Pin it with tests at 06:59:59, 07:00:00, 20:59:59 and 21:00:00, each for the row's creation time **and** for the sweep's time (OPS-53 d). **Delay:** a notice or held row reaches the phone **about 5 to 8 minutes after it is written** (one sweep, plus the push service). Withdrawn by this: the "queue the push right after the notice is Sent" step. | **WAIT.** The brief accepted "minutes late" for Send later and the 07:00 jobs (spec CF-7). It has not been said for a "Send now" announcement. If she wants instant for announcements only, the smallest extra is one `enqueue` of the sweep after the announcement job commits (the same `job_id`, so it cannot double); say so and I will write it. | **WAIT** | MD | |

#### D. Her decisions and the minimum bound (your point 5)

| ID | Requirement (testable) | Why | Rec | Gate | Decision |
|---|---|---|---|---|---|
| OPS-60 | **No daily limit stays. The bounds I still need are not daily limits:** (1) **one push per person per sweep**, so a writer that loops cannot make more than one every 4 to 8 minutes for one person (about 12 an hour at worst, shown as one replaced line on the phone). (2) **A 429 ends the sends of that run** (OPS-27). (3) **10 or more attempts and no 2xx in a run: stop sending for that run** and log "channel failing" (OPS-47). (4) The sweep's own 240 s stop. (5) Serial sending, no parallel threads: about 3 sends a second at most, which is gentle for the push service (the 0.3 s per send is an estimate). | These keep the worker alive and the push service from refusing us, without limiting what a person receives in a day. **Marked WAIT, to be safe:** it is "at most one every sweep", not "every row at once". If she meant every single row must make its own push, the answer is no, and the lock screen would show one line anyway. | **WAIT** | MD | |
| OPS-61 | **Log line and "last successful send" at the new volume.** **Grain: one line per sweep per site, and one line per batch of 50 sends**, no per-phone line. A sweep that checked nobody writes **no** line. Fields: time, site's company switch count, people checked, pushed (stored / work / both), `skipped_quiet`, `skipped_keyid`, `gone`, `failed`, `rejected`, 2xx count, seconds taken, "stopped" or "ran out of time". No name, no address, no user id, no text. Daily size: at most about 170 sweep lines and, with 300 pushes a day, 6 to 10 batch lines: **about 30 to 40 KB a day per site (estimate, about 200 bytes a line)**; the container log cap is 3 files of 50 MB (proven earlier), so it holds weeks, **not 180 days**. **"Last successful send" (per company):** written when the run had **5 or more distinct people with a 2xx in that company in one sweep**. The old rule counted per notice batch; with sweeps the 5-person floor is on the sweep. Written at most once per 30 minutes to avoid a write every run. **Dead channel:** subscriptions exist, at least one send was attempted in the last 24 hours, and the last-successful-send is older than 24 hours -> HR line and one warning log line. A company with fewer than 5 opted-in people can never show a "last good send" (as before). | The privacy reason for 5 (one named person's state) is unchanged and is security's call; only the grain moved. | **Recommend** | MD | |

#### E. Edges, capacity, release (your points 4 and 7)

| ID | Requirement | Why | Rec | Gate | Decision |
|---|---|---|---|---|---|
| OPS-62 | **The 07:05 morning peak and the nginx per-IP zone.** The push makes people open the portal at the same minutes (DTC: 179 held-day people in 5 mornings). `location /api/` allows 120 requests a minute per address with a burst of 30 (proven earlier, `nginx.conf`). **Inferred:** a branch with 40 people on one shop Wi-Fi opening the page in 5 minutes may hit it. **Not checked:** how many calls a tap makes, and how many DTC people are on shop Wi-Fi. Pilot first; during the dev pilot count 429s at 07:05 to 07:15. If any appear, add a path to the existing 600-a-minute device zone, which is an nginx edit and must pass `scripts/check_nginx_parses.sh` first (lesson 13). **No pre-emptive edit.** | | **Consider** | MD (watch), OPT (edit) | |
| OPS-63 | **Tests CI must add (each seen to fail first), on top of OPS-51.** (1) Zero statements and no push on a site with no subscription. (2) 6,475 seeded rows: 0 pushes at 03:00, at most one per person at 11:00 (OPS-54). (3) Edges at 06:59:59, 07:00:00, 20:59:59, 21:00:00 for row time and for sweep time. (4) A `set_value` renewal pushes once; `run_company` twice pushes once. (5) A row committed 90 s after its creation time is still pushed once (the commit-lag guard). (6) Flush the cache between two sweeps: no push to anyone. (7) Parity of `parts()` counts under the person versus their own `get_nav_counts` (5 roles). (8) A portal-only login gets no push for a Desk-only row (the "document expired" kind); a person who can open the office screens gets one. The engineer names the rule from the code. (9) A count falling and rising in the same run does not cancel (per part). (10) Stop-all stops the sweep mid-run. | | **Recommend** | MD | |

### What I would do about the 3 am "document expired" rows (FYI)

`hrms/.../employee_documents.py` writes them at 3 am (proven: `_notify`, `frappe.get_doc({...}).insert()` per recipient). The sweep ignores them at night. **If that job ever moves to daytime, each office login with push on gets a push every run.** That is allowed by her answer; it is also the 308-rows-a-day person. I recommend leaving the job at night and raising the volume as its own ticket. **FYI, P4.**

### Items waiting for the user's decision

| Item | Question | My default |
|---|---|---|
| OPS-59 | Is "5 to 8 minutes" fine for a "Send now" announcement? | Yes; add the one extra queue call only if she says no. |
| OPS-60 | Is "at most one push per person per sweep (every 4 to 8 minutes)" inside "no daily limit"? | Yes. |
| OPS-56 (my_requests part) | **A person's own open requests are part of the bell's total (`my_requests`).** Pushing "You have something new" 5 minutes after you file your own leave request is silly. **Recommend: leave the `my_requests` part out of the push trigger, but keep it in the bell.** This narrows "everything in the bell goes to the phone", so it needs her yes. | Leave it out. |
| OPS-29, OPS-35, OPS-48, OPS-31 | Unchanged from §3: the 2 hours, the key and contact, a named watcher, no-body push. | |
| OPS-61 | Fewer than 5 opted-in people: no "last good send". Same as before. | Keep. |

### Must before the dev pilot (MD)

OPS-52, 53, 54, 55 (tag), 56, 57 (dev timing), 58, 59 (tests), 61, 63, plus the §3 items OPS-24, 27, 28 (dev time zone), 31, 34 (dev egress), 35, 39, 42, 43, 44, 45, 49, 51, and a watcher's name (OPS-48).

### Red flags (bad news first)

- **P1: the commit-lag miss (OPS-53c, OPS-58d).** A "since the last run" mark loses held rows silently on a normal morning, because `run_company` commits each chunk of 200 after the rows get their creation time. A test must show it (OPS-63 test 5).
- **P1: count parity (OPS-56).** If the sweep's counts differ from the person's own bell, a person is pushed for something they cannot see, or not pushed for something they can. A single call that "runs as the person" is the thing to prove.
- **P2: B2's numbers are estimates** from an older code copy on a 20-person site. **Not measured on `origin/dev` or any tenant.** Measure on dev before any real company.
- **P2: the cold first call took 3.4 s for one HR user locally.** The sweep's first run after a restart will be slow; budget for it (OPS-25's 240 s stop covers it).
- **P3: the held-day push synchronises people opening the portal (OPS-62).**
- **P3: spec AC-31, AC-34, AC-35 and the "last good send" rule (AC-48) are written for the per-notice job and must be re-traced** by the business analyst.

### Not checked

Production and dev: Frappe version, scheduler tick (last read on 25 Sep, production at 4 minutes then), time zone of any tenant except DTC, egress, `BACKUP_BUCKET`. Any run of the sweep or of `parts()` on `origin/dev` code or on real data. How many calls a tap makes. How Chrome's push service treats `Topic`. The exact rule for "can open the office screens" in this repo's code (the engineer names it). Whether any writer inserts a `Notification Log` row with raw SQL (I read the ORM ones; a raw write would still be seen by the sweep). The other `*.localhost` sites and `test_site`. The 15 writer count was by grep of `Notification Log` in `.py` files, not by reading each one.

### Subtract pass

Removed from my own first draft: a doc event on Notification Log with a cached opted-in set; a per-person minimum gap of 15 minutes (the sweep window does the job); a separate send job per notice; per-batch jobs with cursors and job arguments; a Redis "last counts" store; a second table; a per-phone log line; a "baseline job" for the night (the first daytime sweep baselines instead). Kept: one sweep, two fields on the table that already exists, one `Topic` header (Consider). **Net effect on what the engineer builds: one scheduled entry and one job instead of a hook plus a notice job plus per-notice batches.**


## Section 4 - Strategy (23 Dec 2026)

Advice only. No code, no key, no push, no deploy command, nothing changed on any server, tenant or bench. The Decision column is blank for Surbhi. §1 to §3b are not edited; where §4 changes an item, **§4 governs**.

**What I read.** `origin/dev` after `git fetch origin dev` on 23 Dec: **ba9ba4ad** (files read with `git show origin/dev:<path>`, never the shared checkout). In this folder: `00-impact-analysis.md` (all), `00-decisions.md` (all, "Spec v2 decisions" a to f), my §3 and §3b, and the OPS rows of §3b. Not read in full this time: `02-functional-spec-v2.md` and `01c` (I used the engineer's own summary of where they differ; **not checked** against the originals). One read-only look inside `hrlocal-bench` (Frappe 16.33.1): `pip list` and Frappe's `pyproject.toml`. Nothing was written inside any container. **Not repeated:** I did not try again to remove `/tmp/q.py` and `/tmp/q2.py` left in `hrlocal-bench` on 23 Dec (they could not be deleted then; I have not re-checked that they are still there).

Labels: **proven** = I read it or ran a read-only command today. **inferred** = follows from what I read. **not checked**.

### Bad news first

1. **P1 - the Company fields are planned for `after_migrate` only.** `hooks.py` has two lists, `after_migrate` and `after_install`, and every Company field precedent is in **both** (proven: `goal_checkins.after_migrate` is in both, with the comment "Both lists, because a fresh install never runs a migrate"; the `after_install` block says CI builds its site with `install-app` and nothing else). The impact analysis names only `after_migrate`. A tenant built by `provision_tenant.sh`, and CI's site, would have no column. Add the call to both lists.
2. **P2 - "last good send" on Company would be readable by HR.** A custom field is returned to anyone who can read Company, and HR can. Decision (d) says System Manager only. The repo already has the fix: `held_day.PROOF_LEVEL = 1` puts three HR fields at permlevel 1 (slice 185), with a function that makes sure a role has the level-1 row. That adds a permission row on Company on every tenant, so it belongs in the migration rehearsal. **Inferred** (not run) that HR can read Company; one test as an HR Manager settles it.
3. **P2 - a job killed mid-run can push twice, every five minutes.** The engineer writes `last_pushed` and `work_counts` after each person but does not say when they are committed. If nothing commits until the job ends, a kill (the 300 s timeout, or a deploy replacing `worker-long`) rolls the state back after the pushes were already sent, and the next check pushes the same people again. `held_reminders` already commits per chunk (proven, three `db.commit()` calls). Commit after each chunk of 200, never while the session is switched.
4. **P3 - a log line on every tenant, every 5 minutes, from day one.** The engineer's entry reads "stop-all or key missing: log one 'stopped' line; return" *before* the "any subscriber?" flag. After the first deploy no tenant has a key, so every site would log every 5 minutes (about 288 lines a day per site, estimate). Put the flag test first: nobody opted in = return, no line.

### Point by point (the 8 you asked for)

| # | Engineer's strategy | My view | Reason |
|---|---|---|---|
| 1 | No new package; sign VAPID with PyJWT + cryptography + requests | **AGREE. I withdraw OPS-1, OPS-31, OPS-32 and OPS-33.** | **Proven:** `alvoraa_portal/pyproject.toml` is only `[build-system]` (no dependencies list); `requirements.txt` holds `frappe` and `anthropic>=1.8,<2`; `deploy/Dockerfile` installs the apps with `pip install -e apps/alvoraa_portal` and never `-r requirements.txt`. So my OPS-33 route ("a line in requirements.txt needs no Dockerfile edit") **does not exist**; I was wrong. A package would need a Dockerfile edit, an image rebuild and a CI change. **Proven (hrlocal-bench):** PyJWT 2.13.0, cryptography 50.0.1, requests 2.33.1 are installed, and Frappe pins `PyJWT~=2.13.0` and `cryptography~=50.0.0` (pyproject lines 19, 39). Nothing new to patch for ever; the three libraries are patched with Frappe. |
| 1b | Is ES256 in PyJWT enough for RFC 8292? | **AGREE, with a test list below (OPS-65).** | RFC 8292 needs an ES256 JWT with `aud`, `exp` (at most 24 h), `sub`, and the header `Authorization: vapid t=<jwt>, k=<public key>`. PyJWT with `cryptography` signs ES256 in the raw 64-byte form the RFC wants. The part we own is the header text and the claims, not the maths. **Inferred.** Not proven with any real push service until a key exists. |
| 2 | `*/5` cron entry, one job on queue `long`, fixed job id with dedupe, 300 s timeout, 240 s self-stop | **AGREE, with one reordering (bad news 4) and one number.** | **Proven:** there is one `worker-long` (`bench worker --queue long`, compose `app.yml`), it runs one job at a time, and it also carries provisioning. A check of at most 60 s normally and 240 s at worst delays a tenant creation by at most 4 minutes; a provisioning job delays the check by its own length. Both acceptable. **Numbers:** comfortable to about 300 opted-in people per site and about 600 per server, review at 500 on one site, no more than 1,000 (my §3b OPS-57). **All of these are still estimates:** `parts()` has not been timed on `origin/dev` (OPS-73). If `parts()` costs more than 0.1 s a person, the 300 shrinks in proportion. DTC has 371 people with bell rows and about 441 logins on shared handsets, so even a third opting in is about 150 on one site. |
| 2b | Skip the whole check (zero SQL) on sites with no opted-in company, via one Redis flag | **AGREE.** | The flag holds only "yes/no, 10 minutes". **A cache flush** (every deploy runs `clear-cache`): one query rebuilds it; nothing is sent. **A restore** does not touch Redis: a stale "no" can delay the first check by at most 10 minutes; a stale "yes" costs one empty query. Neither can send anything wrong. **Inferred** that the cache key is per site (Frappe's cache is site-prefixed); the engineer should prove it with two sites in one test. |
| 3 | `db.set_value(..., update_modified=False)` on Company, at most once per 30 minutes | **AGREE on the write, DISAGREE on where the field lives (bad news 2).** | **Proven by the engineer** (Frappe `database.py` 993/996): it clears that one Company's document cache and fires no `validate` or `on_update`. I find no hook, replication or cache risk on a shared DocType. `update_modified=False` also means Desk's "last modified" does not move, which is right. The open point is who can **read** the field, not the write. |
| 4 | `frappe.set_user(person)` in the job, undone in `finally`, nothing written while switched | **AGREE; precedent exists, three gaps (OPS-68, OPS-69).** | **Proven:** `ai_leads/intake._as_service_user` does the same switch-and-restore in a `finally`. `finally` runs on a normal exception and on the 300 s timeout (which raises inside the job). It does **not** run if the process is killed (deploy, out of memory); that loses only a switched session, which dies with the process, but it also rolls back uncommitted state (bad news 3). **Error Log:** `inbox_api.py` lines 1240 and 1283 are the two `frappe.log_error` calls in the count path (proven; line 473 is in the row-enrichment path of `get_inbox`, which the check does not call: inferred). Today a failing part writes one row when a person opens their bell. The check would write it **once per person per 5 minutes**: worst case 300 people x 2 paths x 168 runs = about 100,000 rows a day (estimate) if a part is broken for everyone. Accepting the two paths is fine; add one cheap stop (OPS-69). |
| 5 | One JSON of counts per kind of work on each subscription row | **AGREE, with two rules (OPS-70).** | **Size:** 11 parts x about 25 bytes is under 300 bytes a row (estimate), up to 5 rows a person. **Write only when the JSON or `last_pushed` actually changed**, not once per person per check: most checks change nothing, so most checks write nothing. **A restore** brings back old counts. Counts that are now higher than the restored ones read as a rise, so the first check after a restore would push everyone whose work changed since the backup, once each. The engineer's "a restore never pushes old things" is true for **empty** state (new subscribers) but not for restored non-empty state. Fix is a runbook line, not code (OPS-70). |
| 6 | Own stack `alv201-*` on image `dev-52f54cf`, worktree bind mounts, throwaway local key pair | **AGREE, on four conditions (OPS-72).** | The pair never leaves the stack if the site config is on a stack volume and not under the worktree. **Proven:** `.gitignore` has no rule for `site_config.json` (it lists `deploy/envs/*.env`, `deploy/.env`, `deploy/server.env`, `deploy/compose/.image.env`), and `check_tracked_keys.py` matches **file names** (`*.jks`, `*.p12`, `*.p8`, ...) so it would not catch a key written into a `.py` or a `.json`. Her word first, as the engineer says. |
| 7 | About 16 working days; stop-all first | **AGREE with the size; MOVE three things earlier (OPS-73, OPS-75).** | See "Build order" below. |
| 8 | Land without clashing in `portal.js` (6 worktrees) and `hooks.py` (3) | **AGREE, plus five rules (OPS-74).** | See OPS-74. |

### Install order, image and Compose, migration (my view)

**Image and Compose: no change.** No Dockerfile edit (first-party apps arrive by `COPY`, so new Python files, the DocType and the worker string ride the normal image), no compose edit (`worker-long` exists), no nginx edit (so `scripts/check_nginx_parses.sh` is not triggered; lesson 13 stays quiet), no new package, no new container. **Proven** by reading the three files above; the engineer's plan changes none of them.

**Install order for the dev pilot (all "for the user to approve", none run by me):**
1. Push to dev (her word). The deploy runs `migrate` on every site (`deploy.yml` `run_migrations`): the DocType and two Company columns appear **everywhere**, switched off, no key, no subscribers. At this point the feature is inert: the cron entry returns at the flag. **Count it:** read the DocType and both columns on each dev site and say "N of N", not "all".
2. Read the same three things back: pin file `.image.dev.env`, every app container on one tag, the file in the container (lessons 2, 3, 15). A green deploy is not a landing.
3. Her word: create the **dev** key pair and set it in dev site config by hand, then read back from outside that sending is "ready" (lesson 21; I do not write the command with the value).
4. Her word: one test company's switch on, with test people only.
5. Production: not until counsel, her written yes on R3 to R9, and the production key (second word).

**Migration risk (what I can say, what I cannot):**
- Two `ALTER TABLE tabCompany ADD COLUMN` and one `CREATE TABLE`, on every tenant sharing the bench. Small tables; expected quick; **not measured**. A long-open transaction on `tabCompany` could make the ALTER wait: low, unmeasured.
- **Rehearse on a copy per `REHEARSAL.md` before any real company** (the Company field touches every tenant). Move the rehearsal to **after build step 4** (Company fields + DocType exist) instead of the end (OPS-75).
- **Rollback:** stop-all key (seconds, measured on dev as AC-6), the company switch (HR), or redeploy the previous image tag with migrations off (about 7 minutes: lesson 22, **not re-measured**). The new table and the two columns are harmless to leave behind. Before §5 I must confirm the previous tag exists in the package the deploy pulls from (lesson 20): **not checked**.

### CI gates and every pinned list a new file or DocType can trip

The repo has had a slice keep dev red for hours on these (slice 188, memory note `run-every-ci-group-before-a-slice-push`). I read each one on `origin/dev` ba9ba4ad; this is the list for this slice:

| # | List or gate | Where (proven to exist) | What this slice does to it |
|---|---|---|---|
| L1 | Brand row for a new DocType name | `translations/en.csv`, checked by `scripts/check_brand_spelling.py` (CI Lint) | The working name "Alvoraa Push Subscription" needs a row that spells it "Alvora ...". Runs in Lint, not in any test suite |
| L2 | Tenant / control-plane list | `subscription.py` `TENANT_DOCTYPES` (line 569), checked by `test_invoicing.py` line 298 (`known = CONTROL_PLANE + TENANT`) | One name must be added. Fails with "Lists differ" otherwise |
| L3 | Desk tile rule | `test_desk_tiles_alv480.py`: every DocType must be on a sidebar, or named in `NOT_ON_DESK` (today `{"Goal Check-In"}`) | A closed DocType goes in `NOT_ON_DESK`, same as Goal Check-In |
| L4 | Whitelisted-function registry | `test_frame_endpoint_registry_034.py` `MODULES` (lists `frame_api.py`, `inbox_api.py`, `staff_api.py`; "one line in MODULES" adds a file) | Not forced for a new file, but I recommend adding `web_push.py` so Guest-refused, wrong-person and scope tests are owed for every endpoint |
| L5 | `ignore_permissions` ceiling per file | `test_portal_security_010.py` (new files start at zero) | `web_push.py` must hold zero literal `ignore_permissions`. `frappe.get_all` is fine; the push does not need the word |
| L6 | Service-worker body rules | `test_portal_pwa_062.py` (forbids `caches`, `cache.put`, `respondWith`, `CacheStorage` in the worker text) | The new `push` and `notificationclick` handlers must avoid all four words |
| L7 | Notices page ceiling | `test_notices_076.py` line 187 (14 statements) and the 12 files that call `notices_feed` | Run all before and after the `bell_rows` move |
| L8 | Scheduler list | `test_ai_leads_043.py` line 327 uses `assertIn` on the `*/5` list | Adding a second name is safe (proven: it is `assertIn`, not an equality). I found no test that pins the exact list: **not checked** for the Company `validate` list |
| L9 | Group cuts | `scripts/ci_test_part.py` + `scripts/ci_test_timings.json`; a file missing from the timings counts as the **median**; CI has 6 portal parts + goals + payroll | New test files move the cuts and can land first on an empty site (slice 188's 485 errors). Run every part, on an empty site, in CI's order, before asking to push |
| L10 | Front-end gates in Lint | `check_api_paths.py --max 0` (every JS path must resolve to a whitelisted function), `check_portal_handlers.js`, `check_undefined_js.js`, `check_tag_balance.py` (the three HTML parts), `check_design_system.py` (any CSS; undefined tokens fail), `check_portal_assets_gate.py`, `run_dom_tests.js` | Fix the endpoint names before the JS calls them; every `onclick` needs its handler |
| L11 | Key guard | `scripts/check_tracked_keys.py` matches **file names** only; gitleaks 8.30.1 scans the commits | **Neither is certain to catch a raw 43-character key in a .py or .json.** The engineer's own "key static check" (SEC-13) is therefore needed, not optional (OPS-77) |
| L12 | Integrity | `scripts/check_app_integrity.py`, also run a second time with a bench in CI | Run both ways (lesson 7) |
| L13 | Semgrep | `ci.yml` Lint, `continue-on-error: true` | Not a gate today; read its output anyway |

**Version pinning.** Nothing new to pin. PyJWT and cryptography are Frappe's (`~=2.13.0` and `~=50.0.0`), and `scripts/check_version_pins.py` already ties the Frappe version across Dockerfile, `ci.yml` and `build-image.yml`. Add **one** test that fails loudly if `import jwt` or ES256 support disappears (a Frappe bump could drop it): that replaces the `import py_vapid` gate of the old OPS-33.

### New items (OPS-64 onward; each ends with a blank Decision)

| ID | Recommendation | Why / cost of ignoring | Rec | Urgency | Decision |
|---|---|---|---|---|---|
| OPS-64 | **No new package.** Withdraw OPS-1, 31, 32, 33. Keep `py-vapid` / `pywebpush` only as the fallback if a real Chrome refuses our header. | Proven above: the install route I wrote does not exist; one package would need a Dockerfile and CI edit. Cost of ignoring: an image rebuild for 40 lines | Recommend | P3 | |
| OPS-65 | **What the signing test must prove** (a test that verifies with **cryptography directly**, not with PyJWT's own `decode`, so the signer cannot grade itself): (1) the signature is 64 raw bytes, not DER, and verifies with the public key; (2) `alg` is ES256; (3) `aud` is only scheme + host of the push address (no path); (4) `exp` is in the future and at most 24 h, I suggest 12 h; (5) `sub` is the contact the config names, and sending refuses to start without it; (6) the header is exactly `vapid t=<jwt>, k=<public key>`, `k` is the 65-byte uncompressed point in base64url with no padding; (7) `TTL` is set, `Content-Length: 0`, no body, no `Authorization` text in any log. Then **once**, in the engineer's own container and a throwaway virtualenv (never the image), compare our header with `py-vapid`'s for the same key: an independent check, nothing installed in the repo | A test written against our own code passes even if our header is wrong. Cost of ignoring: "green" and Chrome answers 401/403 on the first real send | Recommend | P2 | |
| OPS-66 | **Company fields in `after_migrate` and `after_install`**, idempotent, with a name prefix unique to this feature (parallel-work §6). Test on a site built the way CI builds one (`install-app` only) | Bad news 1. Cost: no column on new tenants and in CI | Recommend | P1 | |
| OPS-67 | **"Last good send" at permlevel 1** (precedent `held_day.PROOF_LEVEL`), plus a test: an HR Manager's `get_doc` and `get_list` on Company return no value; a System Manager's does. Put the new permission row in the migration rehearsal. Alternative if she prefers no permission row on Company: show the time in the log line only and drop the on-screen line | Bad news 2; decision (d) | Recommend | P2 | |
| OPS-68 | **Commit after each chunk of 200 and after the last send, never while switched; write state after the send (at-least-once).** A kill then repeats at most one chunk of "You have something new", not the whole run each 5 minutes. A test kills the job after the first chunk and asserts the second run does not re-push chunk 1. Frappe's isolation level (a long job reading one snapshot) is **not checked**; the commit also renews the snapshot | Bad news 3. Cost: repeat pushes every 5 minutes after any deploy that lands mid-run | Recommend | P2 | |
| OPS-69 | **Error Log stop.** Accept the two `log_error` paths (agree with the engineer). Add: after each chunk, one count of Error Log rows created since the run began; above a small number (say 20) skip the work half for the rest of the run and write one warning line. Today a broken part costs one row per bell open; the check would multiply that by 168 runs a day | Section 4 point 4. Cost of ignoring: a table that grows by tens of thousands of rows a day, silently | Consider | P3 | |
| OPS-70 | **Two runbook lines (for `DEPLOYMENT_RUNBOOK.md`; I do not edit it).** (a) **Restore:** set stop-all first; after the restore clear `last_pushed` and `work_counts` on every subscription row (one UPDATE), then unset stop-all. (b) **Writes:** only when something changed. Key id (OPS-39) already stops a restored row being sent with another environment's key | Section 4 point 5. Cost: one burst of pushes after a restore | Recommend | P2 | |
| OPS-71 | **Run every list in the table above before asking to push dev**, in this order: Lint scripts (L1, L10, L11, L12), then the 6 portal parts and goals on an empty site with `mute_emails 1`. Name the SHA and say "7 of 7 groups" not "all green" | Slice 188 kept dev red 7 hours | Recommend | P1 | |
| OPS-72 | **Four conditions for the throwaway local key.** (1) Generated inside the `alv201` container and set only in that stack's site config, which lives on a **named volume, not under the worktree** (the engineer's analysis does not say where `sites/` lives: ask). (2) The private half never printed, pasted or put in a test file; the public half may be. (3) The stack never joins dev's or production's network and never reads `deploy/envs/*` or `server.env`. (4) At the end: remove the stack's volumes, then `git status` and a search of the worktree for the key text show nothing. Dev and production keys are made later, by her, by hand, on her word | Section 4 point 6; lesson 21 | Recommend | P1 | |
| OPS-73 | **Time `parts()` before building the work half** (a one-hour spike on `alv201`, 50 seeded people, `origin/dev` code): statements and milliseconds per person. My OPS-57 numbers come from an older copy on a 20-person site. If the number is above 0.1 s or 30 statements, tell her before the work half is built, because it moves the 300-person ceiling | Her scope includes both halves; the cost of the second half is still a guess | Recommend | P2 | |
| OPS-74 | **Landing without clashes** (read `parallel-work.md` §6, §8): (1) check **all** worktrees, not the 30 newest: a one-line loop over `git worktree list` and `git diff --name-only origin/dev...HEAD` for `portal.js`, `hooks.py`, `frame.html`; (2) keep the `portal.js` edit, the `hooks.py` edit and the `frame.html` edit **each in one late commit**, written just after a fresh `git fetch origin dev && git rebase origin/dev`, so they are not carried for 16 days; (3) `hooks.py`: only list ends, one comment, and read the diff on every rebase; (4) say out loud every incoming commit a rebase brings (CLAUDE.md §1); (5) the engineer's own container, "Bench in use" on the board (the board is stale, so ask her too); never `git add -A`. **Also advise one push to dev**, not a series; the Python half is inert until a key and a switch exist, so it can wait for the screens | Six worktrees touch `portal.js`. Cost: a clash found by CI after the push | Recommend | P2 | |
| OPS-75 | **Build order, three moves.** (a) Step 0, before step 1: the `parts()` timing (OPS-73) and a **read-only** egress check from a dev worker (my §3 OPS-34; needs her word because it is a dev action). (b) The migration rehearsal on a copy right after step 4, not at the end. (c) The `cron` line goes in the **last** commit of the Python half, so every earlier commit is inert. Stop-all first is already planned: agree | Findings that change the plan should come first | Recommend | P2 | |
| OPS-76 | **Memory before starting `alv201`.** 26 containers are running now (proven by `docker ps`, 23 Dec), 9 of them benches. **Proven (23 Dec):** Docker reports 8.32 GB total; `docker system df` shows 119.8 GB in volumes (79.7 GB reclaimable) and 55.6 GB in images, so disk is not the limit, memory is. A bench stack is about 975 MB (19 Nov measure). My `docker stats` total mixed MiB and GiB, so I do not trust it: read `docker stats` by hand first, and never stop another session's container (`parallel-work.md` §9) | A starved Docker makes tests time out, which reads as a code failure | Consider | P3 | |
| OPS-77 | **A raw-key check of our own** (SEC-13): one CI test that fails if a 43-character base64url string is assigned to a name containing `key`, `secret` or `private` in the two apps, or if a PEM header appears in tracked files. Seen to fail first | L11 | Recommend | P2 | |
| OPS-78 | **Order of the first lines of the entry:** flag test first, then stop-all and key. No line from a tenant with no subscriber | Bad news 4 | Recommend | P3 | |

### What still waits for her after decisions a to f

Settled (no more questions): OPS-59 delay (a); OPS-60 one push per person per check (b); OPS-56 `my_requests` left out (c); OPS-61 the "5 people" floor for HR (replaced by (d); the engineer calls the floor "not needed" once HR cannot see the time, and I agree, **but security should confirm the System Manager line needs no floor**); OPS-18/47 (d); the 3 am rows, no daily limit, quiet hours, stop-all first, own key pair per environment.

**Still open, as decisions:**

| Item | Question | My default |
|---|---|---|
| OPS-64 (replaces OPS-31 to 33) | Own signing code, no package? Engineer asks her yes | Yes |
| OPS-29 | Push lifetime: cap at 2 hours or the time left before 9 pm, whichever is less | Yes (engineer already builds it) |
| Engineer Q2 | Accept the two existing `log_error` paths (needs security's yes too) | Yes, with OPS-69 |
| Engineer Q3 | CXO rule: push on any rise in any kind of work | Yes, one rule |
| Engineer Q4 | Is another developer in `portal.js` or `hooks.py` this week | Her answer |
| OPS-67 | HR card redraw without "last good send" (she has not seen it) | Show it before the build of that part |
| OPS-62 | Watch for 429s at 07:05 on dev; edit nginx only if they appear | No edit now |
| Decision f | Office user taps a push about an office-bell message | Accepted for the pilot |

**Only she can give, before the dev pilot:** (1) her word to create the **dev** key pair and to set it in dev site config; (2) the contact address for the key (a mailbox, not a tenant login domain: DTC's has no mailbox); (3) her word for the read-only egress check on dev; (4) the **watcher's name** (OPS-48); (5) the throwaway local key pair on the engineer's stack; (6) a real Android phone and a person to hold it (iPhone steps need an iPhone); (7) her word to push to dev. **Before any real company:** the pilot company, counsel Q-C1 to Q-C4, written acceptance of R3 to R9, the production key (second word).

### Not checked

Anything on dev or production: scheduler tick, time zone, egress, `BACKUP_BUCKET`, Frappe's isolation level. A real push service, a real key, a real phone. `parts()` timing on `origin/dev`. Whether the `*/5` list or the Company `validate` list is pinned by any test other than `test_ai_leads_043`. Worktrees beyond the engineer's 30. `02-functional-spec-v2.md` and `01c` in full. Whether the previous image tag exists in the package the deploy pulls from. A clean per-container memory total (my `docker stats` sum mixed units).

### Subtract pass

Removed from my own earlier advice: OPS-1, 31, 32, 33 (the package and its install route); the `import py_vapid` CI gate; the per-batch log line (the engineer is right, one line per check); the `Topic` header stays out of version one (the engineer's reasoning holds). Added nothing that needs a new container, queue, package or service. Added eight small items, each a test, a runbook line or an ordering; OPS-69 and OPS-76 are the two I would drop first if she wants less.


## Section 5 - Release readiness (23 Dec 2026)

Advice only. Nothing pushed, nothing deployed, no key made, no server or tenant touched. §1 to §4 are not edited. Every command below is **for the user to approve**; I ran none of the server ones. The Decision column is blank for Surbhi.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, HEAD `38c9fcc6`, cut from `origin/dev` `99cfc7eb`. `git fetch origin dev` today: `origin/dev` is still `99cfc7eb` (proven). The 25-file diff, `web_push.py` (whole), the hooks and service-worker diffs, `.github/workflows/{ci,deploy,build-image,worker-health}.yml`, `deploy/compose/docker-compose.app.yml`, `scripts/ci_test_part.py` and its timings file, `00-decisions.md`, `03-implementation-notes.md` (Fix round 1), `04-test-report.md` (round 2). Frappe source read inside the **image** `alvoraa-app:dev-52f54cf` (a throwaway `docker run --rm`, read-only), not in any running container. Not read: `deploy/server.env`. Not touched: `hrlocal-*`, any other session's container, dev, production.

Labels: **proven** = I read it or ran it today. **inferred** = follows from what I read. **not checked**.

### Verdict: READY WITH FIXES

**The code is safe to put on dev, because after deploy it does nothing until a key and a switch exist. But do not push yet: fix D-14 first, and run (or accept in writing not running) the CI groups the tester did not finish.** Dev's deploy is not gated on CI, so a red CI would sit on dev while the code is already live there (memory: slice 188, 7 hours red).

### Bad news first

1. **P2 - D-14 must be fixed before the push, not after.** One person's bad data stops the run for everyone after them, every 5 minutes, and the only sign is one Error Log row per run. A fix after the push is a second push and a second deploy. (Row OPS-93.)
2. **P2 - CI groups 2 to 6 and payroll were not run** (tester: "Not run, and why"). The three loan failures and the two `test_frappe_reserved_key_753` failures are **probably not ours**: CI on plain dev `99cfc7eb` is **green** (proven: `gh run list --workflow=CI --branch dev`, run 51222139769, success), and the tester proved the 753 one is the stack's unpatched Frappe. But "probably" is not "proven" for groups nobody ran on this branch. (OPS-81.)
3. **P2 (inferred) - a busy `long` worker can make the 07:00 morning pushes vanish.** A row is only pushed if it is less than 10 minutes old when the check *runs* (`LOOK_BACK_MINUTES = 10`, read). The check waits in the same `long` queue as the 07:00 held-day jobs (up to 900 s each). If the check starts more than 10 minutes after the rows were written, those rows are skipped, no log line says so. Not measured. It must be timed on dev at 07:00 before any real company. (OPS-89.)
4. **P3 - the log is a file in the sites volume, not the container log.** My §3b OPS-46 said "container log". **Wrong.** The logger is `frappe.logger("web_push", allow_site=True)`; the real file on the dev stack's test site is `sites/<site>/logs/web_push.log` (proven: I read it on `fresh201`, volume `alv201-sites`, read-only). `docker logs` will not show it. (OPS-91.)
5. **P3 - `add_permission` can turn a tenant's Company permissions into "custom" ones.** My dry-run site already had 14 Custom DocPerm rows on Company, so the "copy the standard rows first" path did **not** run. A tenant with none would get 13 copied rows plus ours. Count them on every dev site before the deploy. (OPS-83.)

### What I proved on a copy (item 3 of your brief)

**Where:** the engineer's stack only (`alv201-bench` / `alv201-db` / `alv201-redis`; image `dev-52f54cf`; MariaDB 10.8). I made a COPY of `fresh201` as a new site `dry201`, then put it back into the **pre-slice shape** (deleted the DocType and its table, the 3 Company custom fields and their 2 columns, and Company's System Manager level-1 permission row). Then I ran `bench --site dry201 migrate` twice.

| Step | Result (all measured today, 23 Dec) |
|---|---|
| Copy of `fresh201` (backup 14 s, new-site from dump 34 s) | Tiny site: dump 1.6 MiB, 12 companies, 1,116 DocTypes, 336 Custom Fields |
| Pre-slice shape | No DocType, no table, no Company columns, 14 Company Custom DocPerm rows |
| **Migrate 1** | exit 0, **1 min 56 s** (user 41 s). Created: **1 DocType** (5 fields, 0 permission rows) and its table, **3 Custom Fields** on Company (`Phone Notifications` section, `alvoraa_web_push_on`, `alvoraa_web_push_last_good` at permlevel 1) and **2 columns** on `tabCompany`, **+1 Custom DocPerm** (System Manager, permlevel 1, read only). Totals 336 to 339 Custom Fields, 1,116 to 1,117 DocTypes, Company Custom DocPerm 14 to 15 |
| **Migrate 2** | exit 0, **1 min 06 s**. A snapshot of every row above, **with their `modified` times, is byte-identical to the snapshot after migrate 1** (diff empty). **A second migrate changes nothing.** |

**What this does not prove:** (a) it is a 1.6 MiB test site, so 2 minutes is the fixed cost of migrating, not a production figure (production runs `bench --site all migrate` over 7 sites; time **not measured**); (b) a tenant with **zero** Custom DocPerm rows on Company (OPS-83); (c) I did not query the Scheduled Job Type row; Frappe's `sync_jobs()` is called from `migrate.py` line 162 and `insert_single_event` creates a row per hook method (read in the image), so I **infer** one new row `alvoraa_portal.web_push.enqueue_check` per site; (d) the fresh-site (`after_install`) path was the engineer's test, not mine; (e) MariaDB 10.8 is production's engine; dev and CI run 10.11.20 (memory note ALV-720); the DDL is two `ADD COLUMN` and one `CREATE TABLE`, which both engines do.

**What I left behind, plainly:** I started the three `alv201-*` containers and **stopped them again** (all three read `Exited`). Site `dry201` dropped (database gone, archived folder deleted). Two throwaway scripts that I copied into `/tmp` of `alv201-bench` were deleted as root. The 2 backup files I made under `fresh201/private/backups` are deleted (folder now empty, as it was). The three queued `dry201` jobs I created in `alv201-redis` are cancelled (queue `long` count 0). `fresh201` was only read. The volumes `alv201-sites` and `alv201-dbdata` remain (the engineer's, to remove when the slice closes, OPS-72). Scratch files are in the session scratch folder, outside the repo. `git status` in the worktree is clean.

### 1. Rollout, local to dev to main

Each step needs the user's go-ahead. I have not run any step marked "server" or "push".

**Step 0 - before asking to push (local, no approval needed except where marked)**

| ID | What | Why / evidence | Rec | Urgency | Decision |
|---|---|---|---|---|---|
| OPS-79 | `git fetch origin dev` then `git rebase origin/dev` in the worktree, and **say out loud every commit it brings in**. Today nothing came in (still `99cfc7eb`). Read the diff of `hooks.py`, `portal.js`, `run_dom_tests.js` again if dev has moved | Six worktrees touch `portal.js`; `EXPECTED_BROWSER_TESTS` is a single number (now 79) that two slices both raising to 79 would silently clash on | Recommend | P2 | |
| OPS-80 | Pinned lists, read one by one on this branch. **Already done by the engineer, I checked each line in the diff:** DOM runner (`run_dom_tests.js` entry plus `EXPECTED_BROWSER_TESTS` 78 to 79), tray inventory (`check_portal_trays.js` `.wp-scrim`, `.wp-sheet`), brand row (`en.csv` "Alvoraa Push Subscription,Alvora Push Subscription"), tenant list (`subscription.py` `TENANT_DOCTYPES`), Desk tile rule (`test_desk_tiles_alv480.py` `NOT_ON_DESK`), `test_announcements_076` key list (`site_hour`). **Not needed:** `ci_test_timings.json` (a file missing from it counts as the median, 7.5 s of 259 files; the five new test files will really take longer, so one part may run a few minutes longer than its cut: harmless, refresh the timings later, P4). **No change to `deploy/`, `requirements.txt` or `pyproject.toml`** (proven: `git diff --stat 99cfc7eb..HEAD` on those paths is empty), so no image-recipe, no package, no nginx gate (lesson 13 stays quiet) | | FYI | |
| OPS-81 | **Run the CI groups before the push, and say "N of 7 groups" with the SHA.** Missing today: parts 2 to 6 and payroll, plus 27 reachable neighbour modules (list in the test report). Cheapest honest path: run the 27 unrun neighbour modules one at a time (they are the ones that touch the bell, the inbox, Company, `Employee`/`User` `on_update` and the scheduler list), then ask for **her written word** that parts 2 to 6 run only in CI, knowing dev will already be deployed when CI reports. The full local part takes over an hour each (tester), CI about 19 minutes | Slice 188 kept dev red 7 hours. CI on plain dev is green, so a red CI after this push is ours | Recommend | P2 | |
| OPS-82 | Lint scripts one more time on the final commit, in CI's order: `check_api_paths.py --max 0`, `check_app_integrity.py` (twice, with a bench too), `check_design_system.py`, `check_portal_handlers.js`, `check_undefined_js.js`, `check_tag_balance.py`, `check_portal_trays.js --static`, `check_portal_assets_gate.py`, `check_tracked_keys.py`, `check_brand_spelling.py`, `run_dom_tests.js`. The tester reports all exit 0 at an earlier commit. After D-14's fix, re-run them | A fix commit can break a pin | Recommend | P2 | |

**Step 1 - push to dev. NEEDS THE USER'S GO-AHEAD (a push).** One push, after D-14 is fixed and Step 0 is done (per CLAUDE.md §1: rebase, then `git merge --ff-only` into `dev`, then `git push origin dev`). Do not push twice in an hour (memory: pushes cancel each other's builds).

**What happens by itself (read in the workflows, not run):** `Build Image` fires on the push (it is not skipped: the diff holds app code, not only docs) and tags the image `dev-<first 7 characters of the commit>`. `Deploy` then starts through `workflow_run`, using the **main** copy of `deploy.yml` (lesson 14). This slice changes no workflow file, and `git diff origin/main origin/dev -- .github/workflows/deploy.yml` is empty (proven, with `origin/main` as last fetched), so main's copy and dev's copy are the same. The deploy: disk gate, backup of every site, backup-restore proof, pull, swap, `bench --site all migrate`, `clear-cache`, asset refresh, smoke test, "portal assets must be served".

Watch it with **one** `gh run watch <id>` at a time (memory: two trip GitHub's secondary limit): `gh run list --branch dev --limit 3` to get the id.

**Step 2 - prove it landed on dev (three ways, lesson "a green deploy is not a landing").** Server commands, read-only. **NEEDS THE USER'S GO-AHEAD (dev action, over Tailscale).** `<sha7>` is the pushed commit's first 7 characters. Container names follow the project labels read in `deploy.yml` (`devstack-backend-1`); confirm with `docker ps` first.

| # | Check | Command | Expect |
|---|---|---|---|
| 1 | The pin file | `cat /var/www/html/hr-app/deploy/compose/.image.dev.env` (read only; not `server.env`) | names `dev-<sha7>` |
| 2 | Every app container on one tag | `docker ps --format '{{.Names}} {{.Image}}' \| grep '^devstack-'` | every app container (backend, scheduler, worker-default, worker-long, socketio) shows `dev-<sha7>` |
| 3 | The file in the container | `docker exec devstack-backend-1 grep -c "alvora-new" /home/frappe/frappe-bench/apps/alvoraa_portal/alvoraa_portal/field_app_pwa.py` | 1 or more |
| 4 | The workers are really alive (lesson 15) | `docker top devstack-worker-long-1 \| grep -c "bench worker"` and the **Worker health** workflow run after the deploy | 1 or more; run green |
| 5 | **Assets: volume against image** | `docker exec devstack-backend-1 md5sum /home/frappe/frappe-bench/sites/assets/alvoraa_portal/js/ess/portal.js` against `docker run --rm --entrypoint md5sum ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-<sha7> /home/frappe/frappe-bench/apps/alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | the two sums are equal; and `assets/assets.json` in the volume has a newer date than before the deploy (the page asks for `portal.js?v=<that file's date>`, read in `frappe/utils/__init__.py` `get_build_version`) |
| 6 | What a phone is actually served | `curl -s https://dev.alvoraa.co/assets/alvoraa_portal/js/ess/portal.js \| grep -c wpSignOut` and `curl -sI https://dev.alvoraa.co/api/method/alvoraa_portal.field_app_pwa.portal_service_worker` | 1 or more; header has `cache-control: no-cache, no-store` and `service-worker-allowed` (proven in code, not yet on dev) |
| 7 | The migration, counted per site, "N of N" | for each dev site `docker exec devstack-backend-1 bench --site <site> mariadb -e "select (select count(*) from tabDocType where name='Alvoraa Push Subscription') d, (select count(*) from \`tabCustom Field\` where dt='Company' and fieldname like 'alvoraa_web_push%') f, (select count(*) from \`tabScheduled Job Type\` where method='alvoraa_portal.web_push.enqueue_check') j"` (list the sites the way `deploy.yml` does) | `d=1, f=3, j=1` on **every** site; say "N of N" |
| 8 | It is inert | `docker exec devstack-backend-1 sh -c 'ls sites/*/logs/web_push.log 2>&1'` and the stop-all/key keys absent | **no** `web_push.log` on any site (a site with nobody opted in writes no line: proven by the engineer's test and by my 0 statements below) |
| 9 | The scheduler is on for the pilot site | `docker exec devstack-backend-1 bench --site <pilot site> execute frappe.utils.scheduler.is_scheduler_inactive 2>&1` | `False`. A site with its scheduler off never runs the check and nothing says so |

**Cache busting and the service worker (item 1 of your brief).**
- **Build:** the app files are copied into the image and built there; the deploy then copies `assets/` and `assets.json` into the sites volume (`refresh_bench_files.sh`, read). **No hand `bench build` is needed or wanted** (lesson: `bench build` on a server can take portals offline).
- **portal.js:** the page names it `portal.js?v=<date of assets.json in the volume>` (read: `hrms_employee.html` line 85 and `get_build_version`). A new image means a new date, so a phone fetches the new file on its next page load. **Inference:** this holds only if the image build changed `assets.json`'s date; that is why check 5 compares the md5, not just the date.
- **Mixed versions are safe (proven by reading the diff):** the sign-out link is `return window.wpSignOut ? window.wpSignOut(event) : true;`, so an old cached `portal.js` with new HTML (or the reverse) still signs the person out. The tester saw Chrome hold a round-1 file; a hard reload fixes it.
- **Service worker:** served by a Python function with `no-cache, no-store` (proven in §2), so each phone gets the new worker on its next portal open. It needs no permission prompt. A phone that never opens the portal keeps the old worker, which has no push handler and shows nothing (harmless). The test `test_portal_pwa_062` forbids `caches`, `cache.put`, `respondWith`, `CacheStorage` in the worker text; the engineer ran it green.

**Step 3 - key and switches (all OFF until here).** See section 2 below.

**Step 4 - main.** Only after the dev pilot, counsel and her written yes, and a second word for production. The same deploy runs; the production key is made separately (section 2). **Production is not rehearsed by this report.** Rehearse the migrate on a **copy of the real tenant data** per `REHEARSAL.md` first (my copy above was a test site, not a tenant).

### 2. What stays off after deploy, and the exact switches, in order

**Proven (read in `web_push.py` lines 31-37):** the config keys are `web_push_private_key`, `web_push_public_key`, `web_push_contact`, `web_push_hosts` (a **list**), and `web_push_stop_all`. They are read with `frappe.config.get_site_config()`, which re-reads `site_config.json` and `common_site_config.json` each call (the code says so; **the delay to take effect is to be measured on dev**, AC-6). The Company switch is the custom field `alvoraa_web_push_on` (label "Phone Notifications On", default 0). The per-login "Not now" is a user default `alvoraa_web_push_quiet`. Cache keys: `alvoraa_web_push_any` (10-minute yes/no flag), `alvoraa_web_push_last_check`.

**After the deploy, with none of them set (proven by code and by my dry run):**
- `signing_key()` returns None, so `send` returns "not sent", `state` answers `on: false`, and **the strip never draws on any phone**.
- The cron entry returns at the flag: **0 SQL statements when the flag is warm, 1 statement when it is rebuilt** (measured on `dry201`: cold 1, warm 0, warm 0; the first-process cost of 34 statements and 0.8 s was Frappe loading Company's meta, not our code). The flag is rebuilt at most every 10 minutes.
- No log line, no Error Log row.

**Turn-on order (each step needs her word; none is run by me):**

| Step | What | How it is read back |
|---|---|---|
| A | **Her word + contact address.** She chooses the `web_push_contact` value (`mailto:` or an `https://` page; not a tenant's login domain, which has no mailbox) | |
| B | **Make the dev key pair, once, in dev's `common_site_config.json`** (one pair per environment, decision 5). Copy the file first: `docker exec devstack-backend-1 cp -p sites/common_site_config.json sites/common_site_config.json.before-push` (the copy holds no key). Then the script in the box below, which **prints only the public half**. The private half is never printed, never in a command-line argument, never in a log (lessons 9, 21) | Public key printed. Then, from outside the script: `docker exec devstack-backend-1 bench --site dev.alvoraa.co execute alvoraa_portal.web_push.public_key 2>&1` prints the **same** public key. `signing_key()` returns None unless the private key makes that public key, so this proves the pair is whole, not just present |
| C | `web_push_hosts`: start with **`["fcm.googleapis.com"]` only**. Chrome (Android and desktop) uses that host (web search 23 Dec confirms the pattern; I did not read a real dev subscription). Add another host only after seeing it in a real row, because the code matches `host == h` or `host.endswith("." + h)` and refuses everything else, including when the list is empty. **The list must be a real list**: a string or a typo makes every stored address look "off-list" and **deletes the rows** (D-15) | the printed list; `address_ok` is tested by the engineer |
| D | Read-only egress check from the dev worker (section 5 below) | HTTP status, not a timeout |
| E | **One test company's switch on** (`alvoraa_web_push_on`), through the HR card on the portal's Org Settings (the card's `hr_save`), test people only | `docker exec devstack-backend-1 bench --site <site> mariadb -e "select name, alvoraa_web_push_on from tabCompany"` shows 1 on that company only |
| F | A person turns it on, on a real Android Chrome (cases H1 to H15 in the test report) | the log file (section 7) |
| Stop | `web_push_stop_all`: **not part of turning on**; it is the brake. Anything that is not clearly off (None, "", 0, False, "0") counts as ON, so a typo stops the channel, which is the safe way round | read back with `cat`, grep the key name only |

```
# FOR THE USER TO APPROVE. Not run. Makes the DEV key pair and prints ONLY the public half.
# The contact line is the value she chooses (step A). Run once; it refuses if a key already exists.
docker exec -i devstack-backend-1 bash -c 'cd /home/frappe/frappe-bench && env/bin/python -W ignore -' <<'PY'
import base64, json
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
path = "sites/common_site_config.json"
conf = json.load(open(path))
assert "web_push_private_key" not in conf, "a key is already set: stop"
key = ec.generate_private_key(ec.SECP256R1())
b64 = lambda raw: base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
conf["web_push_private_key"] = b64(key.private_numbers().private_value.to_bytes(32, "big"))
conf["web_push_public_key"] = b64(key.public_key().public_bytes(
    serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
conf["web_push_contact"] = "<THE CONTACT SHE CHOOSES>"
conf["web_push_hosts"] = ["fcm.googleapis.com"]
json.dump(conf, open(path, "w"), indent=1)
print("public key:", conf["web_push_public_key"])
PY
```
(The shapes match what `signing_key()` reads: private = the 32-byte number in base64url, public = the 65-byte uncompressed point in base64url. **Not run by me. A mismatch makes `signing_key()` return None, which the read-back in step B shows.**) The **production** pair is the same script on `compose-backend-1`, on her second word, never copied from dev.

**One thing to know (inferred).** Dev's `common_site_config.json` is shared by **every dev tenant**. The key is not secret-per-tenant and a Company switch is still off by default, so no tenant sends until its own HR ticks it. Production's common config is shared by its 7 sites the same way.

### 3. Load on production as it is

**What I measured or read; nothing was run on production.**

| Question | Answer | Label |
|---|---|---|
| Cost of the `*/5` job per site when nobody opted in | **0 SQL statements warm, 1 when the flag is rebuilt (every 10 min)**, on `dry201`. Plus Frappe's own bookkeeping for any scheduled job: `db_set("last_execution")` and a commit when `create_log` is off (read in `scheduled_job_type.py`; **not measured**, and the same cost every existing cron job already pays). So about 84 tiny `default`-queue jobs an hour across 7 sites (7 x 12). The scheduler itself ticks about every 4 minutes on production (memory note, **not re-checked**), so `*/5` runs every 4 to 8 minutes | measured / read |
| Workers | One `worker-long` runs `--queue long` (proven, `docker-compose.app.yml` line 316). **One job at a time.** `default,short` is a different worker, so the cron entry (a few ms) never waits behind long jobs | proven |
| Dedupe across sites | `job_id="web-push-check"` is namespaced by site: Frappe makes it `<site>||web-push-check` (proven, `create_job_id`). Two sites do not block each other's *queueing*, but they still **run one after another** on the one `long` worker | proven |
| What else uses `long` | 06:30 `data_review` (timeout 900 s); **07:00 held-day reminders, one job per company, 900 s**; **07:15 goal check-ins, one job per company**; an announcement's send job; tenant provisioning (`tenant_api.py`); `recalculate_all_progress` (compose comment). All read in `hooks.py` / source | proven |
| Worst case: one tenant of about 500 people all opted in | **Tester measured 50 opted-in people = 1,525 statements, 3.8 s** (about 30 statements and 0.076 s a person; measured on the test stack, not on real tenant data). **Estimate** for 500: about 15,000 statements and about 38 s of counting, plus sends (**0.3 s each is an estimate, not measured**: about 150 s if all 500 get a push in one run). So up to about 190 s, inside the job's own 240 s stop, and the dedupe skips the next tick while it runs. A 500-person tenant therefore holds the `long` worker for most of one run at 07:05 | estimate |
| Across 7 sites | The runs queue behind each other. If the **sum** of runs is near 300 s per 5 minutes, checks start late. Keep the **total opted in across the server near 600 and one site at 300; review at 500** (my §3b OPS-57; the measured 0.076 s a person supports it, but only for counting) | estimate |
| 07:00 and 07:15 landing together | At 07:00 the held-day jobs queue one per company; they write rows from 07:00 to about 07:02 and commit per chunk of 200. The first check that can see them starts at the next `*/5` tick (about 07:05 to 07:08). At 07:15 the goal check-in jobs queue and the 07:15 or 07:20 check follows. **Two pushes 15 minutes apart show as one line on the phone** (one fixed tag). The risk is not volume, it is **the look-back window** (bad news 3, OPS-89) | inferred |

### 4. Egress: what the server must reach

| ID | Rec | Why | Level | Decision |
|---|---|---|---|---|
| OPS-84 | **The server must open HTTPS (port 443) to the push host of each browser a person uses. For the pilot that is Chrome only: `fcm.googleapis.com`.** Firefox is `updates.push.services.mozilla.com` (a Mozilla example URL in a web search today); Edge and Safari hosts I could **not** confirm from a current source: do not guess them. `web_push_hosts` should hold **only the hosts seen in real rows**, starting with Chrome's. Also needs DNS | An unreachable host is a silent "no send" (counts as `failed`; 10 attempts with no success end the run with `halt=failing`) | Recommend, before the pilot | P2 | |
| OPS-85 | **Check egress read-only, on dev first. NEEDS THE USER'S GO-AHEAD (a dev action).** From the worker that will send: `docker exec devstack-worker-long-1 /home/frappe/frappe-bench/env/bin/python -c "import requests; print(requests.head('https://fcm.googleapis.com/', timeout=8, allow_redirects=False).status_code)"` | Any HTTP number (200, 3xx, 4xx) means the host was reached. A timeout or a connection error means egress is blocked. It sends nothing to anyone. The container name is inferred from the project label pattern: confirm with `docker ps` | Recommend | P2 | |
| OPS-86 | Production: the same one command with `compose-worker-long-1`, **only with her word**, before the production key. **Not checked**, no access used | A blocked port on production would fail the first real company silently | Recommend, before any real company | P1 at that gate | |

No redirect is followed and the request has no body (proven in `_post`). `requests` honours proxy environment variables; I know of none on the server (**not checked**).

### 5. D-14 to D-18 from an operations view

| Defect | My ruling | Why | Decision |
|---|---|---|---|
| **D-14** (P2, no per-person catch) | **Fix before the push to dev.** | It is the failure that kills the channel for a whole tenant with almost no noise: one row in Error Log per run. Dev data and tenants are the messiest data we have, so it will happen. The fix is small (a catch around one person's decision, count it toward OPS-69 so a broken part still stops the run) and the tester already has the failing test (`expectedFailure`, turn it into a normal test) | |
| **D-15** (P3, a typo in `web_push_hosts` hard-deletes subscriptions) | **Before any real company. For dev, mitigate by procedure**: set the hosts with the script above, read the list back, never edit by hand. Her call on the rule: "skip, do not delete, when no row in the run is on the list" is the safer behaviour | On dev the cost is "people press Turn on again". On a real company it is a silent loss of every opted-in person | |
| **D-16** (P3, up to 200 Error Log rows per run before the stop looks) | **Before a real company, not before dev.** | A broken part for everyone writes 200 rows a run. On dev that is noise; on a tenant it is a growing table. A look every 10 people fixes it | |
| **D-17** (P3, a 20-minute daytime stop drops the work rise) | **Accept for dev, document it; her call before a real company.** | The new rule is one cache key; **every deploy clears the cache and pauses the worker** (`clear-cache` runs in every deploy), so after each daytime deploy the first check starts the work figures again and pushes nothing for work that rose in the gap. **Rows are still pushed.** It errs on the quiet side, never on a flood | |
| **D-18** (P4, the loan and joiner parts write their own Error Log text) | **Leave.** | Bounded by OPS-69 after a chunk. Revisit with D-16 | |

### 6. After deploy: checks, monitoring, the dead channel

**Where to look (proven: the file exists and holds lines; read on the engineer's stack):** `sites/<site>/logs/web_push.log` inside the backend container. On dev: `docker exec devstack-backend-1 tail -n 30 sites/<site>/logs/web_push.log`. The file rotates at about 100 KB (Frappe's usual rotating handler: I saw `database.log`, `.log.1`, `.log.2` at about 99 KB each; **not read from the web_push logger's own config**), so it covers days, not the 180 days CERT-In asks for (security's question, not mine).

**The line (read in `run_check`):** `web_push check people=N pushed=N sent=N gone=N failed=N rejected=N skipped_key=N halt=<why> seconds=S`. It is written only when someone was checked or the run halted. No name, address, login, text or kind.

| What you see | What it means | What to do |
|---|---|---|
| `people=0` lines, or no lines at all, while people ARE opted in | Check not running: scheduler off for the site, `long` worker dead, or the flag says nobody (a stale "no" lasts at most 10 minutes) | Item 4 and 9 above, then the `rq:workers` registration (lesson 15) |
| `halt=stopped` | stop-all set, or the key is missing or mismatched | Intended during a stop. Otherwise re-run the step B read-back |
| `halt=night` | a run ran into 21:00 | Normal at 21:00 |
| `halt=failing` and `failed` high | 10 attempts, none accepted: egress blocked or the push service is down | OPS-85 |
| `rejected` high | 400, 401 or 403 from the push service: our signature or key is wrong. **Rows are NOT deleted** (by design) | Check the key and the contact line |
| `halt=rate_limited` | the push service said 429 | Wait; the next run tries again |
| `halt=out_of_time` | the 240 s stop | Capacity (section 3) |
| `halt=error` | an unexpected error; one Error Log row titled "web_push: a check failed" with the error KIND only | Read that row |
| WARNING "stopped counting waiting work for this run" | OPS-69 tripped: a broken part writes errors for many people | Read the Error Log titles "counting waiting work failed" |

**"Last good send"** is the Company field `alvoraa_web_push_last_good`, written at most once every 30 minutes, **System Manager only** (permlevel 1). A dead channel is: people opted in and the field older than 24 hours, or a streak of `sent=0` lines. **Nobody is named to look at it (decision 10 / design Q5). That is still open and it blocks a real company, and I would not start the dev pilot without a name either, because nobody would be told.** The only existing automatic alarm is `worker-health.yml` (every 15 minutes), which covers a dead `long` worker, one of the two ways this dies.

**Checks for the pilot (each with the expected result):**

| # | Check | Expect |
|---|---|---|
| 1 | After steps B and C: the read-back of the public key | same key as printed |
| 2 | OPS-85 egress | an HTTP number, not a timeout |
| 3 | Company switch on, one made-up person turns it on on a real Android Chrome | the `fcm.googleapis.com` row exists (read the host from the real row to confirm the list, never the table of addresses in a report) |
| 4 | Post a "Send now" notice at 11:00 | a line `pushed=1 sent=1` within **5 to 8 minutes**; the phone shows "You have something new" (the delay is accepted, decision a) |
| 5 | Stop-all: set it, wait, post a notice | no new `sent`; line `halt=stopped`. **Write down how many seconds it took to take effect** (AC-6, still unmeasured) |
| 6 | **The 07:00 morning**, once: made-up held-day rows for a test company, watch 07:00 to 07:20 | the push arrives for rows written at 07:00; read the `halt=` and `seconds=` values. This settles OPS-89 |
| 7 | Seed 50 opted-in made-up people and time one check | `seconds=` near the tester's 3.8 s plus sends. Write it down (OPS-57 wants a dev number) |
| 8 | 429s at 07:05 to 07:15 on `/api/` (OPS-62) | none. If any, that is the nginx edit, which must pass `scripts/check_nginx_parses.sh` first |
| 9 | A flushed cache: `clear-cache` then wait one tick | no push to anyone (the engineer's test says so; confirm once on dev) |

### 7. Rollback

| Level | Action | Time | What it leaves |
|---|---|---|---|
| 1. Stop sending | **For the user to approve.** `docker exec devstack-backend-1 bench set-config -g -p web_push_stop_all 1` (`-g` writes `common_site_config.json`; **I did not run `bench set-config --help`, check the flag first**), then read back with `grep -c web_push_stop_all sites/common_site_config.json` | seconds, plus a delay to measure (check 5) | Everything. Subscriptions stay. `enqueue_check` then writes one "skipped: stopped" line per site per 5 minutes **only on sites where somebody is opted in** (about 288 lines a day each) |
| 2. One company | untick `alvoraa_web_push_on` (the HR card or Desk) and read it back | next check | Subscriptions stay |
| 3. Code | Redeploy the previous tag with migrations **off**: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=<previous dev tag> -f run_migrations=false` (input names read in `deploy.yml`). **For the user to approve.** The previous tag is the one dev runs today. **Not checked**: I cannot read dev's pin file, and my GitHub token lacks `read:packages`, so I could not list the package. **Indirect evidence:** `Build Image` for `99cfc7e` (dev's current head) succeeded on 23 Dec 01:49, so `dev-99cfc7e` was pushed, if that is what dev runs. About 7 minutes (lesson 22, read 22 Sep, **not re-measured**) | about 7 min | See the list below |
| 4. Full | Redeploy the previous tag **and** restore the pre-deploy backup of each site | long | Only if data was damaged. This slice writes no existing table, so I do not expect to need it |

**What a code rollback leaves behind, and what to do about it:**
- **The table `tabAlvoraa Push Subscription`, the 2 Company columns, the 3 Custom Fields, the System Manager level-1 permission row:** harmless to leave (the old code never reads them). Do not drop them by hand.
- **The `Scheduled Job Type` row for `enqueue_check` (inferred):** with migrations off nothing removes it. Each `*/5` run then fails to find the method, `execute()` catches it, and `run_scheduled_job` prints a traceback in the **worker-default container log**, once per site per run. Noise, not damage. It is removed by the next migrate (`clear_events`, read). P4.
- **The keys:** stay in `common_site_config.json`. They do nothing without the code. Leave them, or remove them in a separate step she approves. Never print them.
- **Phones already subscribed:** each keeps a browser subscription that nothing sends to. The worker the phone holds keeps working (it only shows a line when a push arrives). Nothing is shown. If the code comes back later, the rows (key id equal) work again. If the **key** is replaced, every row is skipped and people must press Turn on again (OPS-38).
- **Restore rules (OPS-70, unchanged):** a restore onto another environment must not bring the other environment's site config (the backup tarball under `sites/.config-backups` holds the production private key). After any restore, clear `last_pushed` and `work_counts` on every row so the first check does not push everyone once. `prove_backup_restores.sh` counts tables (at least 100): one more table is harmless. The new table is in the normal dump (inferred: `bench backup` dumps the whole database). `BACKUP_BUCKET` set or not: **not checked**.

### 8. What only the user can give

**Before the dev pilot**

1. A go-ahead to push to dev (after D-14 and Step 0), and a go-ahead for the read-only dev checks in Step 2.
2. Her word to create the **dev** key pair and the **contact address** for it (not a tenant login domain).
3. Her word for the read-only egress check on dev.
4. **The name of the person who watches the dead channel.** Still open since decision 10.
5. A real Android phone with Chrome, and a person to hold it, and made-up test people on a dev company; which dev company.
6. Her call on D-15's rule and D-17 (accept, or only after a night).
7. If the 5 unrun CI groups are not run locally: her **written** acceptance that CI is the first place they run.

**Before any real company**

8. The pilot company; counsel's answers (consent wording; deleting the push address when someone leaves); her written yes on the residual risks R3 to R9 in the security file (**not re-read by me today**).
9. The production key (a second word) and the production egress check (a second word).
10. A time-zone read of that company's tenant (DTC reads `Asia/Kolkata`, from the decisions file, 23 Dec; dev and the others: **not checked**).
11. A migration rehearsal on a copy of **that tenant's real data** per `REHEARSAL.md`, with Company's Custom DocPerm count before and after.
12. The 07:00 timing (check 6) and the 50-person timing (check 7) written down, and D-16 fixed.
13. Whether `BACKUP_BUCKET` is set (so the config backup holding the key is offsite and who can read it).

### Items not on the table above

| ID | Recommendation | Why / cost of ignoring | Rec | Urgency | Decision |
|---|---|---|---|---|---|
| OPS-83 | Before the deploy, on each dev site: `select count(*) from \`tabCustom DocPerm\` where parent='Company'`. After: expect +1 (or +14 on a site that had none). Write the numbers down | The copy-standard-rows step changes how Company's permissions are stored on that tenant. Not exercised on my copy | Recommend | P3 | |
| OPS-87 | Put the **key-ready check** into the step B read-back (`web_push.public_key` through `bench execute`, with `2>&1`, lesson 8) | A present but mismatched key looks "set" in the file and sends nothing | Recommend | P2 | |
| OPS-88 | Add the two runbook lines (restore rules, key never to dev from a production backup) to `DEPLOYMENT_RUNBOOK.md`. I did not edit it | Cost of ignoring: the production private key on dev | Recommend, before a real company | P2 | |
| OPS-89 | **Time the 07:00 morning on dev (check 6). If the check starts more than 10 minutes after the rows, either queue the check right after the 07:00 jobs commit, or lengthen the look-back (the code has a single constant). Do not change either without the number** | Rows silently never pushed (bad news 3) | Recommend | P2 | |
| OPS-90 | The `long` queue length is the thing to watch at 07:00 and during provisioning. One read-only look at it on dev during check 6 is enough | The only way to see a backlog | Consider | P3 | |
| OPS-91 | Correct my own §3b OPS-46: the log is `sites/<site>/logs/web_push.log`, not the container log | Someone would run `docker logs` and see nothing | FYI | P3 | |
| OPS-92 | The engineer's stack must be left as found: volumes removed at the end (decision 6 condition 4), and the worktree searched for the key text. I found no key in the worktree diff (`git status` clean; the test file only builds a fake `"A" * 43` key to prove the guard fails) | Condition of her approval of the local key | Recommend | P1 for her condition | |
| OPS-93 | D-14 fix before push (section 5) | The channel dies for a tenant | Recommend | P2 | |

### Not checked

Dev and production: pin files, running tags, time zones, scheduler state, egress, `BACKUP_BUCKET`, Frappe version, Custom DocPerm counts, whether the previous tag exists in the package (token lacks `read:packages`). A real push service, a real key, a real phone, and a body-less push on real Chrome (still the open inference from §3). `parts()` timing on tenant data. The `web_push` logger's own rotation settings. The Scheduled Job Type row after my dry run. CI parts 2 to 6 and payroll on this branch. `scripts/check_event_refusals.sh` on a CI image. A migrate on a site with no Company Custom DocPerm rows, and on a real tenant's data.

### Subtract pass

Removed from my own draft: a new alert, a dashboard, a nginx edit, a second `long` worker, a separate key vault, a per-company key, and a "set stop-all before the key" ritual (the Company switch is already the real gate, and nobody is opted in at that moment). Kept only what changes a decision: the fix order (D-14), the CI groups, the look-back timing, the log location, the Company permission count. Removed nothing the user needs to approve.


## Runbook line added 24 Dec 2026: after a deliberate key change (her yes; closes D-25 / R4-1 without code)

**Why.** A sign-up row is tied to the key it was made under. After the key pair in site config changes, the check skips every row made under the old key (counted as `skipped_key` in `web_push.log`) and deletes none of them (her decision 6). A person whose phone address did not change still sees "On" on the strip, and nothing arrives.

**The line, for whoever changes the key (not run by me; each step needs her word):**

1. Change the key only in quiet hours (9 pm to 7 am site time), per OPS-38.
2. Straight after the change, on that site, delete every `Alvoraa Push Subscription` row whose `key_id` is not the new key's id. This is what makes each person's strip show the offer again.
3. Tell HR that everyone on that site must turn notifications on again.
4. At the next daytime check, read the log line: `skipped_key` must be 0.

Checked: the DocType name and the `key_id` field were read in `web_push.py` on branch `slice/201-chrome-push`. Not checked: this procedure has never been run on any site.
