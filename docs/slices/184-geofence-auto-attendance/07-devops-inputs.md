# 07 DevOps inputs - slice 184, automatic attendance by geofence

Author: `hrms-devops-engineer`. **Advice only. Nothing here is approved. The Decision
column is blank for Surbhi.** Later stages append §2, §3, §5 below; never rewrite §1.

---

## §1 Brief - 17 Dec 2026

**What I read (all Fact, read today):** the shared checkout `/Users/mac/hr-app`. My first
call printed branch `dev`, short SHA `d009a17a6`; the session's start-up status had said
`fix/alv684-line704`, so another session moved the branch while I worked. Nothing I read
below sits in a file that differs between the two as far as I checked. Files:
`00-source-request.md`, `mobile/field-app/capacitor.config.json`, `AndroidManifest.xml`,
`variables.gradle`, `README.md`, `releases.json`, `scripts/check_app.mjs`,
`alvoraa_portal/alvoraa_portal/branch_geofence.py`, `field_checkin.py`,
`field_app_notice.py`, `.github/workflows/mobile.yml`, `ci.yml` (version and 90-day
steps), `nfr-budget.md`, `retention` memory note. I ran no command on any bench,
container, dev or production, and started nothing. I left nothing behind except this file.

### Bottom line (bad news first)

**1. No. A background service on a phone cannot, on its own, carry a standard where wages
depend on it.** I have no Alvora measurement to prove how often it fails; I have the
design: Android lets the phone maker kill a background service, and a killed service
produces exactly the failure that already costs pay (one punch = held day). See "Can it
meet a wage standard" below.

**2. This slice reverses a promise already made to staff.** The consent notice every
enrolled employee has accepted says, in `field_app_notice.py` lines 56 and 79: "Nothing
between punches. You are not tracked while you work." Background location contradicts
it word for word. And `check_app.mjs` fails the build on any permission outside five, with
`ACCESS_BACKGROUND_LOCATION` deliberately banned (SEC-20, PRIV-8). Both were chosen on
purpose. Changing them is a decision, not a code change.

**3. We have never shipped to a store, and the source request needs the hardest kind of
store review.** `releases.json` has `"releases": []`; the README says the pilot signing
key "does not exist yet"; `mobile.yml` has no Android SDK, so no APK has ever been built
in CI. Correction to the framing I was given ("no mobile release pipeline of any kind"):
slice 013 did build *source* checks (permission allow-list, version must rise, Gradle
wrapper check, no tracking libraries, a 90-day floor rule). What is missing is everything
that produces and signs an app and gets it onto a phone.

**4. Server side is cheap and is not the problem.** Almost everything the server needs
(per-phone revocable secret, leaver block, duplicate guard, accuracy cut, mock-location
flag, branch pin and radius) already exists. The risk is on the phone and in the law.

### 1. What this adds to ship and run

What we have never done: **release an Android app.**

| ID | Recommendation | Why (evidence) | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Pick the distribution route before anything else: (a) Google Play, (b) Managed Google Play private app, (c) a signed APK installed directly on company phones. Recommend (c) for the measurement pilot, and decide Play only after the pilot passes. | Play reviews background location for **every** track, closed ones included (Google help page 9799150, read 17 Dec). Route (c) has no Play review, but no auto-update either, and the 90-day floor rule in `releases.json` assumes a store. | Weeks spent on a Play submission for an app that then fails its own pilot. | P2 Recommend | |
| OPS-2 | Find out whether a Play Console developer account exists, and in whose name. A company account needs a D-U-N-S number (a free business ID from Dun & Bradstreet); Google says verification can take 30 days or more (help page 14151465, read 17 Dec). A personal account created after 13 Nov 2023 must run a closed test with 12 testers for 14 days first (same page). One-time fee: **estimate** about US$25, from memory, not checked today. | Nothing in the repo shows an account. `product-context.md` still says "Named compliance owner: TODO" (source request point 4). | The calendar, not the money: 2-6 weeks before the first upload is possible. | P2 Recommend | ⚠ DECISION |
| OPS-3 | Signing keys: use **Play App Signing** (Google holds the final key; we hold an *upload* key). Keys are made outside every git folder, kept in Bitwarden plus one offline copy - already the README's rule (OPS-39). In GitHub, only as a secret on the protected `mobile-pilot` environment. | README: "needs a real signing key, which does not exist yet". Lose a non-Play-signed key and every phone must reinstall under a new app ID. | Un-updatable installed base. One-way. | P2 Recommend | |
| OPS-4 | Check the `mobile-pilot` environment's real protection rules before relying on it. I did **not** check them. The README says the repo is public; lesson 18 says required reviewers are a paid feature on a private repo. Do not write a plan that assumes an approval prompt. | Two files in this repo disagree about repo visibility. **Not checked.** | A signing key behind a gate that does not exist. | P1 Recommend | |
| OPS-5 | Add a CI runner with the Android SDK and read the **merged** manifest of an unsigned release APK (`apkanalyzer`), plus package size. This is already listed as "still to add" in `mobile.yml`. | A geofencing library merges in permissions and services of its own; `check_app.mjs` reads only our source manifest. | A permission or service appears in the built app that no check ever saw. | P2 Recommend | |
| OPS-6 | Keep the manifest guard. Change it only by naming each new permission in the allow-list (background location, foreground service, foreground-service-location, notifications, boot-completed), and keep the ban on Firebase/analytics libraries. | `check_app.mjs` is the one control that stops silent scope growth. Editing it to "allow anything location" is the failure mode. | Permission creep with no CI failure. | P3 Recommend | |
| OPS-7 | Plan for Play review as weeks, with at least one rejection. Needed: a permission declaration form, a **demo video** of the flow including the in-app prominent disclosure, a privacy-policy URL, the Data-safety form (UX note MA-27 already warned the store label must match the notice), and a foreground-service type declaration. **Review time: I could not find a published figure.** "Routinely rejected" is your word, not a number I can verify. Google's own test is whether background location is "important to the app's core functionality" - for attendance that argument is defensible but not guaranteed. | Google help page 9799150 (read 17 Dec). | A launch date promised to a client before Google answers. | P2 Recommend | |
| OPS-8 | Rollback of an app is not instant: a bad build stays on phones until they update. The only fast stop is server-side: `get_geofence_config` returns an empty list, and the app must unregister its geofences and stop the service when it gets that (or a 401). The master switch already exists (HR Settings "Allow Geolocation Tracking"; radius 0 = no limit). | NFR rollback target is 15 minutes with no deploy (`nfr-budget.md` §3). A server refusal alone does **not** stop the phone collecting location. | Phones keep tracking after HR "turns it off". That is a privacy incident, not just a bug. | P1 Recommend | |
| OPS-9 | Target level: `targetSdk` is 36 today (`variables.gradle`), minSdk 24. Android 10+ asks background location in a separate step; Android 11+ sends the person to Settings to choose "Allow all the time". Plan the install flow and the video around that. Engineer to verify the foreground-service-start rules on Android 12-15 from the Android docs - I have not read them this session. | Inference from general Android knowledge. | A first-run flow nobody finishes. | P3 FYI | |

### 2. Rough run cost, server side

Basis: DTC has about 495 enrolled staff and 585 users (memory notes, not re-read today);
NFR design size is **1,000 employees** (`nfr-budget.md` §1). The code comment in
`field_checkin.py` already budgets "~52 rows per person per month". All figures below are
**estimates**; the row size (0.5-1 KB with indexes) is my assumption, not a measurement.

| Design | Rows per day (1,000 people) | Rows per month | Size per month | Verdict |
|---|---|---|---|---|
| One IN and one OUT per person, as the request's event model | about 2,000 | about 52,000 | 26-52 MB | Fine. Same as a person tapping twice a day. |
| The same, with flapping at gates (3 extra pairs a day) | about 8,000 | about 208,000 | 100-200 MB | Fine, but hysteresis exists to prevent it. Measure it. |
| **Also send a verification fix every 5 min over a 10-hour day** | about 120,000 | about 3.1 million | 1.5-3 GB | **Do not.** Slows Frappe HR's attendance processing, which reads these rows; backups grow; 30-day retention keeps about 3 million rows live. |

- **Recommend (P2): fixes taken for verification stay on the phone and are discarded
  there. Only enter, exit and a rare "verified inside" event go to the server.** Nothing
  I can see in the request needs a server-side location trail, and not storing it is the
  cheapest way to meet a 30-day rule.
- **Request rate:** a gate-time burst of 1,000 people in 15 minutes is about 1 request a
  second. The NFR budget is 500 ms p95 per call; the existing endpoint inserts one row.
  No queue, no new worker, no new container (rung 4, "new code": two endpoints).
- **Storage of points under a 30-day rule:** the punch rows already carry
  `latitude`/`longitude` and `alvoraa_gps_accuracy`. **I found no job that blanks them
  after 30 days** (grep of `alvoraa_portal/alvoraa_portal/*.py`, 17 Dec; not exhaustive).
  A photo purge job exists (`purge_old_checkin_photos`, daily) and is the pattern to copy.
  Recommend (P2) a small daily job that nulls coordinates on phone punches older than the
  counsel-approved period. **Question for counsel first** (OPS-11).
- **Mobile cost not on a server bill:** battery on the employee's own phone. Measure it
  (see §4). **A person paying in battery and data for their employer's tracking is a
  grievance risk** [ASSUMPTION - Surbhi/counsel to judge].
- **Email cannot be your alert channel:** my memory notes say email is muted bench-wide
  and DTC logins have no mailbox (not rechecked today). Alerts must be in-product lists.

### 3. Red flags, ranked

| Rank | ID | Red flag | What I know, and what I do not | Mitigation (smallest) | Level | Decision |
|---|---|---|---|---|---|---|
| 1 | OPS-10 | **Phone-maker battery killers** stop the background service silently | **Fact:** Android lets the maker do this and apps cannot override it. **Unknown:** what fraction of *our* phones do it - I have no number and will not invent one. **[ASSUMPTION]** a large share of a typical Indian workforce uses the brands usually reported as aggressive (Xiaomi/Redmi, Oppo, Vivo, Realme, OnePlus, Samsung); the pilot phone table (AC-231, slice 013) was meant to record maker and Play-services-yes/no per phone - check whether it was ever filled. | "Ask them to whitelist us" is a request, not a control: it can be undone by an OS update or by the person. Real mitigations, none perfect: do not rely on the service alone; detect a silent phone (missing heartbeat, below); keep the manual tap as the always-works path; measure per brand and exclude brands that fail. | P1 | |
| 2 | OPS-11 | **Reverses the staff notice and exceeds counsel's approval** | **Fact:** notice says "You are not tracked while you work" (`field_app_notice.py`). **Fact (memory note, 18 Sep 2026):** counsel's 30-day GPS rule was for **driver delivery trails**, "tracking only while an open delivery is assigned", server refuses outside working hours, on-screen indicator. Office and store staff are a different group and purpose. **Unknown:** whether 30 days, or any period, is approved for always-on site tracking. | Needs a new counsel answer and a new consent version (the app already refuses a punch until the current notice version is accepted - reuse that, do not build a second consent). Server should refuse events outside the person's shift window, as counsel required for drivers. | P1 | ⚠ DECISION |
| 3 | OPS-12 | **A missed sign-out stops pay** | **Fact:** source request standing point 1; one punch = odd count = held. DTC December: 272 held days, 154 people. **Arithmetic:** 1,000 people x 26 days = 26,000 person-days a month; **1% unrecovered misses = 260 held days a month, about today's DTC level; 2% about double.** | Same-day catch (OPS-13). Do not wire auto-OUT to pay until the pilot miss rate is known. | P1 | ⚠ DECISION |
| 4 | OPS-13 | **No same-day signal today** | Held days are found after processing, at month end in practice. | **Smallest thing:** a scheduled query on data we already have - anyone with an IN today, no OUT, and shift end + about 45 min passed - shown to HR/manager as an in-product list (rung 4, no new store). Plus a coarse "phone alive" stamp (one field on the device row, updated by the phone about every 30-60 min, no coordinates, **no new table**) so a dead phone looks different from someone still working. Build the stamp **only if the pilot shows misses**. | P2 | |
| 5 | OPS-14 | **Late and duplicate events** (offline queue flush) | **Fact:** `field_checkin` writes `time = now()`, i.e. **arrival time, not event time**; the phone's claim (`captured_at`) is kept beside it and dropped if more than 24 h off. So today a punch that arrives three days late is stamped three days late. That fits a manual tap; it is wrong for a queue that flushes later. **Fact:** the duplicate guard is "same log_type within 60 s", not `event_uuid`. Memory notes also record that a late punch does not re-hold or rebuild an already-processed day, and that reprocessing an old month can newly hold odd days. | (a) `event_uuid` unique, so a replay returns success and writes nothing. (b) Per phone, accept events in order only. (c) Any event whose day is already processed is **not written as a punch**; it goes to HR through the existing punch-fix route (ALV-490). (d) Test on a copy of a processed month first (`REHEARSAL.md`). Engineer to decide how event time is bounded (next row). | P1 | |
| 6 | OPS-15 | **Phone clock trust** | **Fact:** today a wrong phone clock cannot write a wrong time, because the server stamps arrival. That protection disappears the moment event time matters. The server can *bound* a claimed time, never *verify* it. | Ask the engineer whether the phone can send "seconds since boot" at event and at send (Android's elapsed-realtime clock ignores wall-clock changes), so the server derives event time from its own receipt time. Weak point: a reboot resets that clock. Keep the 24 h plausibility cut; reject events later than receipt time; keep `mock_location` flagged. **Flag-only is the standing decision (Q-15); reconfirm it, because here a spoof is automatic, not deliberate.** | P2 | |
| 7 | OPS-16 | **Geofence latency and reliability** | **Inference from Android docs knowledge, not read today:** Google's own geofence service reports transitions with delay (order of minutes), loses geofences on reboot or when location is turned off, caps registrations per app, and needs Google Play services - our pilot table already tracks "Play services yes/no". Our branch radius floor is 100 m and our accuracy cut is 50 m (`MIN_RADIUS_M`, `MAX_ACCURACY_METRES`), which fits a 100 m minimum. The request's 90 s and 120 s debounce add to the delay. | Delay of a few minutes does not change a day's pay by itself; **a missing event does**. So measure the *miss* rate, not the latency. Re-register at boot, at app start, and on each config fetch. | P2 | |
| 8 | OPS-17 | **Per-phone token and revocation** | **Mostly already there (Fact, read today):** the `Alvoraa Field Device` record stores only a hash of the secret, HR can block it, and `block_devices_for_leaver` blocks every phone when the employee stops being Active. Rate limit is per phone (30 an hour). | New: make both new endpoints reuse `_device_from_token`; on a refusal the app must stop collecting and clear its geofences (OPS-8). A lost phone keeps collecting until its next contact - **not checked how long that is**. Engineer to confirm the library choice for secure storage (I believe the AndroidX one was deprecated in 2025 - **verify, I did not**). | P3 | |
| 9 | OPS-18 | Notification channel | **Fact:** the app bans Firebase/analytics libraries (`check_app.mjs`), so there is no way to push a message to a phone. The foreground service can post a local notice, but a dead service posts nothing - the exact failure. | Do not plan on phone nudges. Alert HR and the manager instead (OPS-13). | P3 FYI | |

### Can it meet a wage standard? And what design would

**No, not as the only mechanism.** Reasons: (1) the maker can kill it and neither we nor the
employee will know until pay is held; (2) the miss is silent, because a missing event
looks the same as a person who never left; (3) the only fix after the fact is a human.

Designs that do meet the standard, cheapest first. **These are options for Surbhi, not
decisions:**

| Option | What it is | Background location? | Play declaration? | Meets wage standard? |
|---|---|---|---|---|
| A. Gate QR or NFC tag | Employee taps or scans at the gate with the camera the app already has | No | No | Yes - a person acts; same trust model as today |
| B. Keep today's tap, add a nearby prompt | Opening the app near the branch pre-selects Check In | No (foreground only) | No | Yes |
| C. Geofence as a *helper* only | Auto IN/OUT writes a normal punch, but the existing manual path always works, and a missed OUT is caught the same day (OPS-13) and fixed by the person or manager before month end | **Yes** | **Yes** | Yes **only if** OPS-13 is live and the pilot miss rate is low |
| D. Geofence as the *only* source | The request as pasted | Yes | Yes | **No** |

Recommend (P2) the order **A or B first** if the real goal is "less tapping", and **C** only
if the pilot passes. This is rung 3-4 of the ladder (config and a small endpoint); D needs
a new permission class, a service, a receiver, a store release and a legal basis. I cannot
name what D buys that C does not, once OPS-13 exists.

### 4. Measure before building; proposed kill criteria

**Spike (throwaway):** a side-loaded pilot-type build (OPS-1 route c) that only logs
geofence events and phone-alive stamps, on **10-15 real phones at a real branch, 2 weeks**,
brand mix matching the staff, compared with the machine/manual punch as ground truth. It is
**not** the production app. Needs counsel's yes first (OPS-11), even for a pilot.

| Measure | Why |
|---|---|
| Per phone brand: share of person-days with both IN and OUT detected within 10 min of the real punch | The only number that tells us the held-day cost |
| Missed or wrong exits, split: service killed, no fix, geofence lost | Tells us whether a fix exists |
| Median and slowest event delay | Debounce settings |
| Battery used by the app per day; data used | Employee grievance risk |
| Phones without Google Play services | Geofence cannot work there |
| Play review: one dry-run of the declaration and video text before any code is built | The cheapest test of "will Google say yes" |

**Proposed kill criteria - numbers are mine, Surbhi to set:**

| If | Then |
|---|---|
| Overall unrecovered misses are more than **0.5%** of person-days after the OPS-13 catch | Stop. Do not use for pay. (1% is about today's DTC held volume.) |
| Any phone brand above **2%** | Exclude that brand and keep it on the manual path; if that is most of the workforce, stop |
| App uses more than **5%** battery a day [ASSUMPTION threshold] | Stop or redesign |
| Counsel does not approve continuous background tracking, or requires terms we cannot meet | Stop. Go to option A or B |
| Play rejects the declaration twice | Stay on route (c), or stop |

### Decisions and questions

**Must know (blocks the stage):**
1. Does a Play Console account and a D-U-N-S number exist, and in whose name? (OPS-2)
   Default if unknown: assume no, plan 2-6 weeks.
2. Is Surbhi willing to reverse the "not tracked while you work" notice, subject to
   counsel? (OPS-11) Default: no; recommend A or B until counsel answers.
3. Is repo visibility public or private, and what protection does `mobile-pilot` have?
   (OPS-4) Default: assume **no** approval prompt.

**Should know:** which tenant and branch hosts the pilot; how many phones lack Play
services; whether the pilot phone table (AC-231) was ever filled.

### Labels, and what I removed

- **Fact (read):** manifest, config, notice text, endpoint behaviour, CI file contents, `releases.json` empty, README claims.
- **Fact (searched 17 Dec):** background-location declaration needs form, video, in-app disclosure, applies to all tracks; D-U-N-S and 12-tester rule. **Not found:** a review-time figure.
- **From memory notes, not rechecked:** DTC headcount, 272/154 held days, email muted, counsel's driver ruling.
- **Estimate:** all row counts, sizes, the US$25 fee, 2-6 weeks.
- **Not checked:** any Android API rule I attributed to "docs knowledge"; repo visibility; the `mobile-pilot` rules; the pilot phone table.

**Subtract pass - removed from my own draft:** a separate location-points DocType, a
heartbeat DocType (now one field, and only if the pilot needs it), a dashboard, a queue or
worker for event intake, an MDM product, a CDN, a log stack. Removed nothing from the
red-flag list. Section is advice only; no deploy commands exist yet, so none are written.

**Top 5 points for Surbhi** are in the covering report, not repeated here.

---

## §2 Design - 17 Dec 2026

Advice only. **Decision column is blank for Surbhi.** No command was run on any bench,
container, dev or production. I changed nothing except this file.

**What I read (Fact):** shared checkout `/Users/mac/hr-app`, branch `dev`, SHA `d009a17a6`
(read with `git rev-parse` at the start of this pass; other sessions share the checkout, so it
may have moved). Files: `01b-ux-design.md`, `01d-counsel-answer.md`,
`prototype-v1/index.html`, `mobile/field-app/web/**`, `capacitor.config.json`,
`AndroidManifest.xml`, `scripts/check_app.mjs`, `releases.json`, `README.md`,
`alvoraa_portal/alvoraa_portal/field_checkin.py`, `branch_geofence.py`,
`public/js/ess/portal.js`, `www/hrms-employee.html`, `deploy/nginx.conf`,
`.github/workflows/mobile.yml`. Web page read: Android developer geofencing guide
(`developer.android.com/.../geofencing`, read 17 Dec 2026).

### Headline

**The design holds on weight. It does not yet hold on three run-side points: the phone must
carry the branch pin (conflicts with PRIV-6), "shift window only" needs a scheduler the design
does not draw, and the battery cost will not show under our app's name.** Nothing in this
design needs a new server, queue or container.

### 1. Page weight and load time (3G phone, budget <= 2.5 s)

| Surface | Measured today (bytes) | What the design adds | Verdict |
|---|---|---|---|
| Field app screens (bundled inside the app) | `mobile/field-app/web/`: HTML 35,677 + CSS 29,710 + JS about 203,000 = **268,819 B raw, 167,507 B gzipped** including logos | The prototype is **46,549 B raw / 13,816 B gzipped for all 21 screens, with zero external requests** (grep for `src=`, `http` URLs, fonts: none). **Estimate:** real screens add 15-30 KB raw, about 5-10%. | **Holds. These files ship inside the app, so a cold 3G phone downloads none of them to open Home.** Only the API answers cross the network. |
| API calls (new) | not built | One config fetch (branch name, pin, radius, window; **estimate** under 1 KB) and one event post (6 fields counsel allows: `event_uuid`, `event_type`, `device_timestamp`, `geofence_id`, `trigger_source`, `is_mock`; **estimate** about 250 B with headers excluded). | Holds. A few hundred bytes survives any 3G link. |
| ESS held-day card + HR approval line | `public/js/ess/portal.js` (the file `www/hrms-employee.html` loads): **1,480,878 B raw, 397,863 B gzipped** | **Estimate** 2-4 KB raw for one card, one pre-fill and one line (under 0.3%). | **The "no new ESS screen" claim holds. But the baseline already looks too heavy for the 2.5 s budget on a cold cache** (398 KB gzipped is roughly 5-8 s on a real 3G link; **estimate** from throughput arithmetic, not a timed run). This is **not caused by this slice** and warm loads are cached by `?v={{ asset_version }}`. |

- **Not checked:** whether production serves portal.js gzipped or brotli; real 3G timing on a
  device; the HR approval card's own file.
- Two flags for the build: the field app has **no offline queue today** (one grep of `api.js`
  and `checkin.js`; not exhaustive), so section 4 below is new code; and a 3G budget does not
  apply to the field app screens, because they are local files.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-19 | Add a CI size check on the field app `web/` folder and on `portal.js` (fail if either grows more than, say, 10% in one slice). Do **not** split or minify `portal.js` in this slice. | Weight is fine now; a guard keeps it fine. The 398 KB baseline is an existing issue and a separate slice. | Silent growth. | P3 Consider | |

### 2. Battery and wake-up cost

**Measured: nothing. I have no phone and no number, so I will not give one.** What I can state:

- **Fact (Android guide, read today):** geofence alerts "usually" arrive in under 2 minutes,
  2-3 minutes under background limits, **up to 6 minutes if the phone has been still for long**.
  There is a limit of 100 fences per app. Minimum radius advised: **100-150 m**; a larger
  radius lowers power use. Most phones use **network location (Wi-Fi and cell)**, not GPS,
  to decide a crossing. Alerts "might not be generated" without a data connection.
- **Inference:** one fence for one branch, 100 m or more, with enter/exit only, is the cheap
  end of what the API can do. Our branch radius floor is already 100 m (`MIN_RADIUS_M = 100`,
  `field_checkin.py`).
- **What makes it worse:** a radius near 100 m in a dense area (more false crossings); several
  fences instead of one; a dwell or loiter setting that is too short; Wi-Fi switched off;
  a phone that sits still all shift (longer, rarer wake-ups, so cheaper) versus a person who
  walks the boundary all day, such as a gate guard or a driver (many crossings, dearer).
  Phone brand changes the cost mostly by killing the work, not by spending battery (section 5).
- **The trap in measuring it: the cost will not appear under our app's name.** Registered
  fences live in Google Play services (`com.google.process.location`, Android guide).
  So the phone's Battery screen will show our app as tiny and Play services as slightly
  bigger. **Inference:** a test that reads only our app's line will pass when it should not.

**How to measure it in the pilot (for the user to approve; I ran none):**

| Step | How |
|---|---|
| Control | On the same 10-15 phones, same days, run the app with Boundary Check **off** for one week and **on** for the next. The cost is the *difference* in whole-phone battery drain over a full unplugged day. |
| Read | `adb shell dumpsys batterystats` after `--reset`, per uid, for **both** our app and Play services; plus the phone's own battery percentage at shift start and end. [Command not run; engineer to confirm flags per Android version.] |
| Kill line | The brief's **5% of battery a day**, defined as the on-minus-off difference. State this definition in the spec, or the number cannot fail. |
| Pilot phones | Per brand, not a pool. Record the fence's own errors (`GEOFENCE_NOT_AVAILABLE`) too. |

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-20 | Define the 5% battery test as the **whole-phone on-minus-off difference**, not our app's line in Settings. | Cost sits in Play services. | A pass that means nothing. | P2 Recommend | |
| OPS-21 | **One fence per person (their own branch), radius at least the branch's stored radius, never below 100 m.** Do not register every branch. | Cheapest case for power and for privacy at once. | More wake-ups, and more pins on one phone. | P2 Recommend | |

### 3. What must never be public, and the PRIV-6 conflict

**The conflict, plainly.** Slice 013's PRIV-6 says the workplace's coordinates are never sent to
an app phone. **Today that is true in code:** `field_checkin.py` returns name and radius only
(`_workplace`, line 798), and the coordinates go only to web-joined devices (line 1085, inside
`if device.join_method not in APP_JOIN_METHODS`). An on-phone fence cannot work unless the phone
holds the pin. **PRIV-6 cannot survive this slice. It must be amended on the record**, as
counsel already said, not edited quietly.

What the pin is, and is not: a **business address**, not a person's position. The privacy gain
of this slice is that *staff* positions never leave the phone; the branch pin is far less
sensitive. That is why a narrow amendment is defensible. It is **inference**, and counsel
should hear it.

**Least-exposing shape (recommend):**

1. Send **only the person's own branch** (one pin, one radius, one window), never a list of branches.
2. Only to a phone that proves itself with its secret (`_device_from_token`, Active only), over
   the same HTTPS call. **Never** on a guest or public page, a cached response, or in a log line.
3. **Fact:** `deploy/nginx.conf` has no `proxy_cache` or `fastcgi_cache` line (grep today), so
   no layer caches this today. Keep it that way; send `Cache-Control: no-store` on the answer.
4. On the phone: handed straight to the fence registration and kept in the app's private
   storage only. `android:allowBackup="false"` is already set (manifest, read today), so no cloud backup carries it.
   Cleared when the phone is blocked, signs out, or the server sends an empty list (OPS-8 in §1).
5. Radius and window go with it; no coordinates of *other* people ever. The new event call carries none.
6. A leaver's phone is blocked by the existing `block_devices_for_leaver`; the app must clear the fence when it next hears "blocked". **Not checked:** how long a lost phone keeps its fence before it next calls.

**Honest limit:** a rooted phone or a modified build can read the pin and can send a false
`Entered`. Counsel's note B says the same. Mitigation is the existing flag-only `is_mock` and
HR's review of every automatic mark, not secrecy.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-22 | Write the PRIV-6 amendment in the spec: "assigned branch only, device-authenticated, no-store, never to any other reader". Keep the existing web-join behaviour unchanged. | Counsel said each change needs a recorded amendment. | A silent exposure that a reviewer later reads as a breach. | P1 Recommend | |
| OPS-23 | A test that the config answer contains exactly one workplace and no coordinates for a non-app device. | The line 1085 branch is the only place coordinates leave today. | Regression. | P2 Recommend | |

### 4. Caching and offline

**Not designed yet. These are the rules I recommend the spec carries.**

- **What queues:** `Entered` / `Exited` events on the phone, in app storage, each with its
  `event_uuid` and the phone's time. Nothing else. No coordinates (counsel).
- **How long:** until the shift window for that event's day ends plus a short grace (**suggest
  2 h**, my number). After that the phone drops it. **Do not keep a queue for days.**
- **Stale Entered after the shift ended:** **today's server stamps `time = now()`, i.e. arrival
  time**, and keeps the phone's claim only if within 24 h (`_validated_captured_at`, read
  today). Applied to a queue, a late flush would stamp an old event with today's time. So: the
  server must reject an event whose claimed time falls outside that day's shift window, and an
  event for an **already-processed day must never become a punch** - it goes to HR through the
  existing punch-fix route (§1, OPS-14). Memory notes say a late punch does not re-hold a
  processed day; test on a copy of a processed month (`REHEARSAL.md`).
- **Replay:** the existing duplicate guard is "same `log_type` within 60 s", **not** by
  `event_uuid` (read in §1). Add `event_uuid` as a unique key so a resend returns success and
  writes nothing. A replay with a new UUID but old time is stopped by the window rule above.
- **Offline at the boundary:** the fence is decided on the phone, so it still fires offline
  **in principle**. **Fact:** the Android guide warns alerts may not fire without a data
  connection on phones that use network location. So "offline and no event" is a real miss, and
  the manual Check In must always work (counsel's mandatory fallback).
- **Shift window only needs a scheduler.** **Inference, not read in code:** to watch only during
  the person's shift, the app must register the fence at window start and remove it at the end,
  which needs a timer that survives the app being closed (an alarm, and the boot-completed
  receiver, since fences do not survive a reboot, Android guide). That may need two more
  manifest entries (`RECEIVE_BOOT_COMPLETED`, possibly an exact-alarm permission) and
  both must be added to `check_app.mjs` by name (OPS-6 in §1). **The designer's Home line "6:30
  am to 5:00 am" (decision 1) comes from this window** - I back option (c): once an `Exited`
  has been sent, remove the fence for that day.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-24 | Spec rules: queue expires with the shift window plus 2 h; event time must lie inside that day's window; processed-day events go to HR, never to a punch; `event_uuid` unique. | Closes stale and replay together. | A day silently re-stamped or a double punch. | P1 Recommend | |
| OPS-25 | Engineer to say how the fence is armed and disarmed by shift window and which manifest entries that needs. | The design assumes it and does not draw it. | A fence watching all day, which breaks counsel's rule 4. | P1 Recommend | |

### 5. Phone-brand reality

**Fact:** Android lets phone makers kill background work, and an app cannot override it
(§1, OPS-10). **Unknown: which of our staff's brands do it, and how often; I have no count and the
pilot phone table (AC-231) was not checked.** **[ASSUMPTION]** Xiaomi/Redmi, Oppo, Realme, Vivo and
OnePlus are the brands usually reported as the most aggressive; Samsung less so but not zero. Treat
this as a list to **test**, not a finding.

**Mitigating fact:** the fence is registered with **Google Play services**, not run by our app, and
the Android guide says the system restores fences after Play services restarts. So a geofence is
**more robust than our own background service**, but it is lost on reboot, on "clear data", on
a swipe-away "force stop" some makers do, and when our app is killed, the *receiver* can be blocked
from waking on some brands. A phone **without Play services** cannot use it at all.

**Fallback (already in the design and legally required):** the manual Check In and the
departure note. The weak spot is the **silent miss on a brand**: nothing tells anyone. §1's OPS-13
(an evening list: "IN today, no OUT, shift end + 45 min") is the catch. **I still recommend it
before pay depends on any of this.**

**Measuring the 2% line:** per brand, `person-days with an on-time real punch but no automatic IN` /
`person-days`. That needs a **ground-truth punch** to compare with, so the pilot must run where the
biometric or manual punch also exists. Brands with fewer than about 10 phones give a number too noisy
to act on (**estimate**); say "not enough data", not a pass.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-26 | Pilot report splits by brand and Android version, and stores brand and Play-services yes/no on the device record (it already collects phone model). | The kill criterion is per brand. | A pooled average hides one failing brand. | P2 Recommend | |
| OPS-27 | A guided "keep this app running" screen per brand in the field app (the designer parked it as a picture card). **Consider after the pilot**, not before. | It helps, but is a request the person can undo. | None for the pilot. | P3 Consider | |

### 6. The release blocker, restated

**Nothing can reach a phone until the following exist. Today none does (Fact):**

| Needed | Who | Evidence today |
|---|---|---|
| A **signing key** (upload key if using Play App Signing) made outside every git folder, held in Bitwarden plus one offline copy | **Surbhi (or whoever she names) creates it; I cannot** | README: "signing key, which does not exist yet" |
| A CI runner with the **Android SDK** that builds an unsigned and a signed release and reads the merged manifest | **Engineer** | `mobile.yml` has no SDK (grep today) |
| `releases.json` row for the first build | Engineer, at first release | `"releases": []` |
| A distribution route: signed APK on company phones for the pilot, or Play (OPS-1, OPS-2) | **Surbhi decides** | not decided |
| **Repo visibility is PUBLIC** (`gh repo view`, today). On a public repo, protected-environment reviewers are free; whether `mobile-pilot` has any rule is **not checked** (OPS-4) | Surbhi / engineer | |
| A reviewed edit to `check_app.mjs` allow-list naming each new permission (OPS-6) | Engineer | `ALLOWED_PERMISSIONS` has five entries, no background location |
| Counsel's yes on the follow-up (`01e`) and the briefing/signed-sheet process | Surbhi | open in `01d` |

**Disagreement with the designer:** none on the design. One caution: the 5% battery and 2% brand
kill criteria are in the brief but are measurable only with the control week and the ground-truth punch above.
Without those they cannot fail, and **a test that cannot fail proves nothing.**

### Decisions for Surbhi at the design gate

| ID | Decision needed | My default |
|---|---|---|
| OPS-22 | Accept amending PRIV-6 to "own branch only, to the phone, no-store" (counsel to hear it) | Yes, amend |
| OPS-25 | Accept that "shift window only" needs a phone-side timer and extra manifest entries | Yes, but engineer to confirm |
| OPS-2 / OPS-1 | Who creates the signing key, and pilot route: signed APK first | Signed APK on company phones |

### Subtract pass

Removed from my draft: a fallback location-fix upload, a heartbeat table, a CDN for the pin,
a battery dashboard. Kept the control week, because without it the 5% line cannot fail.
**Labels:** Fact = files and the Android guide read today; Estimate = KB for new screens,
3G seconds, payload bytes, 2 h grace, brand lists; Not checked = real device timing,
`mobile-pilot` rules, AC-231 table, gzip on production, lost-phone delay.

---

## §3 Requirements - 17 Dec 2026

Advice only. **The Decision column is blank for Surbhi.** She said "go with the design"; that
did **not** answer OPS-1, OPS-2, OPS-22 or OPS-25. All four stay **waiting for her decision**
below. §1 and §2 are untouched; `01c` (security) may cite these numbers, so they will not change.

**What I read (Fact, today):** shared checkout `/Users/mac/hr-app`, branch `dev`, SHA
`d009a17a6` at the start of the session (other sessions share it; not re-read after). Files:
`field_checkin.py` (rate limits at lines 512, 627, 1027; outcome logging at line 210),
`hooks.py`, `field_app_errors.py` (`MIN_APP_VERSION = "0.1.0"`), `scripts/check_app.mjs`,
`.github/workflows/mobile.yml`, `mobile/field-app/README.md`, `DEPLOYMENT_RUNBOOK.md`. GitHub, read-only
`gh api` calls on repo `surbhigoyal7381-agent/hr-app`: `/environments`, `/environments/mobile-pilot`,
`/branches/main/protection`, `/branches/dev/protection`. I ran no deploy command and changed no
setting. **Not checked:** backup retention settings on the server, and anything on dev or production.

### Branch protection and the `mobile-pilot` environment (Fact, `gh api`, 17 Dec)

**Bad news first: the `mobile-pilot` environment does not exist.** `gh api .../environments/mobile-pilot`
returned **404 Not Found**. The repo has exactly three environments: `dev` (0 rules), `test` (0 rules)
and `production` (2 protection rules; one is `required_reviewers` naming the repo owner, with
`prevent_self_review: false`, so the owner can approve her own run; the type of the second rule I did
not print). All three have `can_admins_bypass: true`. The README (line 36) and `build.gradle` (line 58)
both say the signing key will sit behind "the protected `mobile-pilot` environment". **That gate is
not built.** A signing key stored today as a plain repository secret would be readable by any workflow
run on any branch of this public repo.
Branch rules: `main` and `dev` both have protection (main requires the checks "Python tests" and
"Lint"; I did not read the rest of either rule). The repo is public (§2).

### Requirements

Level key as in the role file. "Traced to" says what I checked or what stated it.

| ID | Requirement (testable) | Traced to | Level | Decision |
|---|---|---|---|---|
| **OPS-1** (carried) | **Waiting for Surbhi.** Choose the distribution route before any build: signed APK on company phones for the pilot (my recommendation), or Play. Until chosen, no release step is written. | §1 OPS-1; Google Play background-location rules read 17 Dec | P2 | WAITING |
| **OPS-2** (carried) | **Waiting for Surbhi.** Say whether a Play Console account and a D-U-N-S number exist and in whose name. Default if unknown: assume none, plan 2-6 weeks (estimate). Not needed for the signed-APK pilot. | §1 OPS-2 | P2 | WAITING |
| **OPS-22** (carried) | **Waiting for Surbhi.** The spec must record an amendment of PRIV-6: "the phone receives its own assigned branch's pin and radius only, on a device-authenticated call, never cached, never to any other reader". Test: see OPS-33. | §2 section 3; `field_checkin.py` lines 798, 1085 | P1 | WAITING |
| **OPS-25** (carried) | **Waiting for Surbhi.** The engineer states how the phone arms the fence at window start and removes it at window end, and which manifest entries that needs. Each entry is then named in OPS-44. Until answered, the "shift window only" rule has no mechanism. | §2 section 4 | P1 | WAITING |
| OPS-28 | **Rate limit.** The new event endpoint is limited **per phone, not per IP**, at **30 events an hour**, the same as the existing punch call (`_limited(PHONE_KEY, "token", limit=30)`, line 627). Reason: an honest phone sends 2-4 events a day, even 8 with gate flapping. Test: the 31st call in an hour is refused with the existing "too many" answer and is counted in OPS-43. The config fetch keeps the existing 60 an hour (line 1027). | `field_checkin.py` 627, 1027; §1 row sizes | P2 | |
| OPS-29 | **No new moving parts.** Two endpoints (config, event), no new queue, worker, container, volume or scheduled job for intake. Capacity: 1,000 people produce about 2,000-8,000 events a day, about 1 request a second at a gate burst (§1 estimates), against the 500 ms p95 budget. The pilot confirms with one timed burst test on dev (command for the user to approve, not run). | §1 OPS-13; `nfr-budget.md` | P2 | |
| OPS-30 | **Replay rule.** `event_uuid` is a **unique key**. A second post with the same UUID returns the same success answer and **writes nothing**. A new UUID with an old time is stopped by OPS-31, not by this rule. Test: post the same event twice; one row exists; both calls return success. Keep the UUID as long as the event row. | §1 OPS-14 (today's guard is "same log_type within 60 s", `_refuse_duplicate`) | P1 | |
| OPS-31 | **Time window (the actual numbers).** An event is accepted only if all three hold: (a) its phone time lies between the **start of that person's shift window and the end of it plus 2 hours**; (b) it is **no more than 24 hours before the server's receipt time**, the cut `_validated_captured_at` already uses; (c) it is **not later than receipt time plus 5 minutes** (clock skew). Anything else is refused with a reason code and counted. The phone drops its own queued events after the same 2 hours. The 2-hour and 5-minute figures are **my proposal**, not measured; the pilot's delay numbers (OPS-41) may change them. Test: one case on each side of each boundary. | `field_checkin.py` `_validated_captured_at`; §2 section 4 | P1 | |
| OPS-32 | **An event for an already-processed day is never written as a punch.** It is kept as a note for HR and reaches HR through the existing punch-fix route (ALV-490); the day's pay is unchanged. Rehearse on a **copy of a processed month** first (`REHEARSAL.md`): count held days before and after; the number must not move. | memory notes (a late punch never re-holds; reprocessing holds odd days); counsel rule 5 | P1 | |
| OPS-33 | **Pin route rules.** The config answer (a) carries **one** workplace (name, pin, radius, window) for the calling phone's own branch; (b) carries **no coordinates** to a device whose join method is not an app one (today's line-1085 rule is unchanged); (c) sends `Cache-Control: no-store`; (d) is never logged with its body. Test: assert the header and the exact keys; assert a second branch is never present. `deploy/nginx.conf` has no cache directive today; add a check that stays true (`grep` for `proxy_cache` in the CI nginx gate). | §2 section 3; `deploy/nginx.conf`; `field_checkin.py` | P1 | |
| OPS-34 | **Kill switch works without a deploy.** When HR switches the feature off, or the phone is blocked, the config answer is an **empty list** or a refusal, and the phone **removes its fences and stops the receiver** at its next contact. Test on a built debug app. Measure the delay from switch to fence removal during the pilot; the NFR target for a rollback is 15 minutes with no deploy, so a phone that stays offline longer than that is a known gap, to be stated, not hidden. Lost-phone delay: **not checked**. | §1 OPS-8; `nfr-budget.md` | P1 | |
| OPS-35 | **Signing key custody.** The key is made **outside any git folder**, stored in Bitwarden plus one offline copy, and **named holder: Surbhi unless she names another** (a decision for her, not mine). Agents never generate, write or print it (lesson 21): I will give the commands, she runs them, and I verify only from outside (the signed APK's certificate fingerprint matches the one recorded). If Play is chosen, use Play App Signing with an upload key. Losing a non-Play key means every phone reinstalls under a new app ID. | README line 9, 37; §1 OPS-3 | P1 | |
| OPS-36 | **Create the gate before the key exists.** Create the `mobile-pilot` environment with a required reviewer and a branch restriction, **then** add the signing secrets to it, never to the repository. On a public repo, environment reviewers are free. Because `prevent_self_review` is false on `production`, say plainly in the README that this is a **pause for the owner, not a second pair of eyes**. **Command for Surbhi to approve (not run):** `gh api -X PUT repos/surbhigoyal7381-agent/hr-app/environments/mobile-pilot` with her reviewer id and a `deployment_branch_policy`; then read it back with `gh api .../environments/mobile-pilot` and check `protection_rules` is not empty (lesson 19: read it back). | `gh api` 404 today; README line 36 | P1 | |
| OPS-37 | **Secrets never travel.** The device secret and the keystore passwords are never in a job argument, a command-line argument, a URL or a log line (lessons 9, 21). The event payload is exactly the six fields counsel set. Reuse `_device_from_token`; no second token scheme. | `field_checkin.py` line 309; counsel §"event payload" | P1 | |
| OPS-38 | **Backups.** The new events are ordinary `Employee Checkin` rows, so the existing `bench --site <site> backup --with-files` (runbook, lines 41, 176) carries them. Nothing new to back up and no new volume. **Estimate:** 1,000 people give about 52,000 rows a month, so about 3.1 million rows in 5 years, roughly 1.6-3 GB (row size 0.5-1 KB is my assumption). Before the pilot ends, **prove one restore** of a backup onto a throwaway site and count a known day's rows (a backup not restored is not a backup). **Not checked:** how long the server keeps its own backups, or where they are copied. | `DEPLOYMENT_RUNBOOK.md`; §1 row sizes | P1 | |
| OPS-39 | **What the backups must not hold.** This feature writes **no raw coordinates and no accuracy**, so a backup of it holds only Entered/Exited, a time and the phone id. The 5-year clock applies to those timestamps (counsel). **Open, counsel's item A:** the existing manual phone punches already store coordinates (74,259 rows hold a coordinate on `dtc.alvoraa.co`, 91 distinct phone positions, per `01d`); whether the new principle applies backwards is Surbhi's decision. If yes, a purge job like `purge_old_checkin_photos` (hooks line 743) is the pattern. I found no job today that blanks them (§1). | `01d-counsel-answer.md`; `hooks.py` | P2 | ⚠ DECISION |
| OPS-40 | **Metric M1: overall misses (kill line 0.5%).** *Measure:* of all **person-days where Boundary Check was on and the person had a shift**, the share that **ended with no automatic IN and no manual IN from that person**, i.e. the person-day has to be fixed by HR or stays held. Source: `Employee Checkin` rows by source tag, joined to the day's attendance. A person-day with a real machine or manual IN is not a miss of this feature. **The row source tag and the device's brand field are fields I have not read in code; the engineer names them.** Run as one read-only query per day on a copy or on dev; **no new dashboard**. | §1 section 4; brief kill criteria | P1 | |
| OPS-41 | **Metric M2: per brand (kill line 2%).** Same as M1, grouped by phone maker and Android version, with the count of phones in each group. **A group with fewer than about 10 phones reports "not enough data", never a pass** (my threshold, an estimate). Also report median and slowest delay between a real punch and the event, and phones without Play services. Source: the Alvoraa Field Device record (phone model is collected) plus the manufacturer, which the app must send once at join; **not read in code, engineer to confirm**. | §2 section 5 | P1 | |
| OPS-42 | **Metric M3: battery (kill line 5% a day).** Not a server number. Source: the pilot phones, on-minus-off whole-phone drain from `adb shell dumpsys batterystats` plus the phone's own percentage at shift start and end, one control week with Boundary Check off, one week on. Recorded in a sheet by the person running the pilot. Includes Play services' share. **Command not run; engineer confirms flags per Android version.** | §2 section 2 | P2 | |
| OPS-43 | **Health counts, in-product.** Reuse the existing outcome log (`housekeeping.record_outcome`, line 210) to count per day: events accepted, refused (by reason: window, duplicate, rate, blocked, mock), and fence-off answers. A refusal-reason spike is the alert. **No email** (muted bench-wide per memory; DTC logins have no mailbox); the list lives where HR already looks. | `field_checkin.py` lines 210-224 | P2 | |
| OPS-44 | **CI gate 1: the permission list, replacing the ban.** In `check_app.mjs`, `ALLOWED_PERMISSIONS` (today five entries, no background location; the error message at line 181 prints that list) gains **only** the entries OPS-25 names. **Starting list, to confirm with the engineer:** `ACCESS_BACKGROUND_LOCATION` and `RECEIVE_BOOT_COMPLETED`; an exact-alarm entry only if the engineer proves it is needed. Each new line carries a comment naming slice 184 and counsel's 17 Dec answer. **The check stays an exact allow-list; it never becomes "anything location".** Test: a manifest with an extra, unlisted permission still fails. | `check_app.mjs` 28-34, 180; counsel §"what must change" | P1 | |
| OPS-45 | **CI gate 2: the built app.** Add the Android SDK runner (already listed as "still to add" in `mobile.yml`) and read the **merged** manifest of an unsigned release APK, because a library can add permissions the source manifest never shows. Fail on any permission outside the OPS-44 list. Report APK size; record it as the baseline. | `mobile.yml`; §1 OPS-5 | P2 | |
| OPS-46 | **CI gate 3: the payload.** A test that captures the event the phone sends and asserts its keys are **exactly** `event_uuid`, `event_type`, `device_timestamp`, `geofence_id`, `trigger_source`, `is_mock`, with no latitude, longitude, accuracy, altitude or address. It must be seen to **fail** once, with a coordinate added, before it is trusted. | counsel §"the event payload loses its coordinates" | P1 | |
| OPS-47 | **CI gate 4: ask only after consent.** A test that the phone's background-location prompt is never requested before the person has pressed Yes on the offer screen, and never on a phone whose company has the feature off. The manifest holds the permission for every tenant (one app), so the **runtime request**, not the manifest, is the control. | `01b` flow; one APK for all tenants | P1 | |
| OPS-48 | **CI gate 5: dependencies.** Keep the `DENIED_DEPENDENCY` list (Firebase, analytics and the rest). Allow exactly one new location artifact (the Google Play services location library) by name; any other new dependency fails until reviewed. Check the library's own merged manifest entries (OPS-45). Pin versions; never a moving range. | `check_app.mjs` line 36; §1 OPS-6 | P2 | |
| OPS-49 | **Rollout and rollback.** Local, then a signed pilot APK to the 10-15 phones, then widen only on the numbers in OPS-40 to OPS-42. Rollback of a bad app is **server-side** (OPS-34); an old app build stays on phones until updated. `MIN_APP_VERSION` is `"0.1.0"` and rises only to a version listed in `releases.json` that is 90 days old, so **it cannot be used to force an update on a pilot build** (the pilot builds are not listed). Say this to Surbhi before the pilot. | `field_app_errors.py` line 216; `releases.json` | P2 | |
| OPS-50 | **Same-day catch before pay depends on any of it.** The evening list of "IN today, no OUT, shift end plus 45 minutes" (§1, OPS-13) is live before Boundary Check is allowed to affect a day's pay, or the pilot runs with HR reading it by hand. | §1 OPS-13; counsel rule 5 | P1 | |

### What still needs Surbhi's word

**OPS-1, OPS-2, OPS-22, OPS-25** (carried, waiting) and **OPS-39** (do coordinates already stored
from manual phone punches get the new rule too). Also her sign-off for **OPS-36**: creating the
`mobile-pilot` environment, and **OPS-35**: who holds the signing key.

### Subtract pass

Removed from my draft: a metrics dashboard, an alert email, a dead-letter queue, a separate
`geofence_event` table, a heartbeat field (kept only as "build if the pilot shows misses", §1 OPS-13),
and a new backup job. Kept nothing that is not tied to a file or number above.
**Labels:** Fact = the `gh api` reads and files named above, today; Estimate = row counts, sizes,
2 h, 5 min, 10-phone threshold; Not checked = backup retention, lost-phone delay, second protection rule's type, fields named in OPS-40/41.
