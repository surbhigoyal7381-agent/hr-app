# Slice 184 — Automatic attendance by geofence: UX opportunities scan

**Mode:** opportunities scan (UX designer), 17 Dec 2026. No screens designed, no prototype, no code.
**Risk tier:** none was named in my brief. I treat it as **Tier 1** (location data, pay) — `usage-discipline.md` §1, "when unsure go one up".
**What I read:** the shared checkout `/Users/mac/hr-app`, HEAD `d009a17a6`. Code and docs only.
**What I did not do:** I did not open the portal or the field app in a browser, and I did not query any tenant. Every "today" statement below is read from a file, and the file is named. Nothing was seen on a running screen. Which login or tenant: none.

**Labels used:** **Fact** (read in a file or page this session, named) · **Inferred** (reasoned from facts, basis stated) · **Not checked** · `[recall — verify]` · ⚠ DECISION (needs Surbhi, owner named).

---

## 1. Frame

A shop-floor or site worker, on a shared or low-end Android phone, arrives at work at 9, is busy by 9:02 and leaves at 9 pm with the phone in a pocket. They want to be marked present for the right hours without thinking about it, and never to lose a day's pay because of something their phone did while they were not looking.

**Persona I design for:** the frontline employee at a site that has a pin on its Branch. **Left out on purpose:** drivers and field staff on the HR Settings field-worker list (they have no fence today — see 3.2), and iOS (the app is Android only today).

---

## 2. The short version

1. **Full automation (the request) is the riskiest of the shapes available, and its worst failure is silent.** A missed OUT is loud: the day is held and somebody notices. A **wrong early OUT is silent**: the day has two punches, is not held, and quietly pays for fewer hours. The request's hysteresis stops flipping; it does not stop a phone in a mall back room drifting outside a 100 m fence. (Inferred; basis: held rule counts odd punches, `held_day.py:285`; Android's own note that geofence position is usually network-based, §5.)
2. **There is a materially better shape.** *Arrival is automatic. Leaving is automatic only after the shift has ended, using the time you last left. Anything in between stays on the phone and is not sent.* Call it **Shape B**. It removes the silent failure, removes the "you were out 47 minutes" break-spying risk, and needs no OUT during the day. The employee sees every event and can say "wrong" in one tap. §8.
3. **The employee can stay in control and it can still work, but only if the button never goes away.** greytHR's own help page lists manual sign-in/out as *not supported* once auto geofence is on. We should do the opposite: auto is an offer, the Check In button stays beside it, and refusing the permission costs nothing. §6.
4. **Today an employee finds out a day is held only by opening My Attendance after the fact.** The field app says nothing about held days. The slice must add two moments: a **warning before the day is judged** and a **card the next morning**. §7.
5. **This reverses promises we have already made in words, in code and in signed paper.** Five places say "never in between" or "no background location", including the build check that fails if the permission appears. §3.4. That is a decision for Surbhi, security and counsel before any screen is drawn.

---

## 3. How it works today (Fact — read in files)

### 3.1 What a frontline employee does now

| Step | What happens | Source |
|---|---|---|
| Open the field app (Android, `co.alvoraa.app`, "Alvora Attendance") | Home shows a status card with a rule line ("Check in within 200 m of …"), today's punches, and one large **Check In / Check Out** button | `mobile/field-app/web/index.html:337-373` |
| First Check In | A screen explains location, asking for "While using the app" and "Precise". It says: **"Your location is read only at the moment you press Check In or Check Out. Never in between."** | `index.html:375-390` (line 385) |
| Press the button | Photo, then the position with its accuracy is sent. A fix worse than **50 m** is refused with a sentence about stepping outside | `field_checkin.py:124`, `_require_position` at 850-880 |
| Result | The punch becomes an `Employee Checkin` beside machine punches. The page footnote reads "A photo and your location are taken when you press the button." | `field_checkin.py:1-6`; `index.html:368` |
| Settings | Workplace, language, **Privacy → What this app records**, **Stop agreeing to the notice**, **Remove this phone** | `index.html:475-515` |

The web portal has its own door, `hr_api.do_checkin`, which stores the position at the moment of pressing and carries the comment **"there is no continuous tracking anywhere in this product"** (`hr_api.py:1901-1903`).

### 3.2 The geofence rule that exists (ALV-338)

- It measures a person's own phone punch against the **Branch** pin and radius, only when HR Settings "Allow Geolocation Tracking" is on, and only for the two phone doors (`branch_geofence.py:1-22`, `PHONE_SOURCES`).
- **A designation on the field-worker list is not measured at all** (`branch_geofence.py`, `branch_site` returns None for them). A branch with no pin, or radius 0, means no limit.
- **Consequence for this slice (Inferred):** a fence can only exist for people who have a Branch pin and are *not* on the field-worker list. A project note from 13 Nov says DTC's list "is too wide (Housekeeping, Pantry, EA, Payroll)" and that Ambala's radius is 0. **Not re-checked today.** If still true, the DTC staff most affected by missing morning scans may be exactly the people with no fence. ⚠ Q1 below.
- **The phone never receives the pin today:** "An APP phone never receives the branch's coordinates (PRIV-6)" (`field_checkin.py`, docstring of `field_status`). A phone-side geofence needs the coordinates on the phone, so the request's `get_geofence_config` **reverses PRIV-6**.

### 3.3 What an employee is told about their day

- The field app Home has no mention of held or missing check-outs. I searched `mobile/field-app/web/js/checkin*.js` and `field_checkin.py` for "held"; the one hit was an unrelated comment. (Fact; surfaces searched: those files.)
- In the ESS portal, a held day shows as the word **"Held"** (amber) or **"Missing scan"** on My Attendance (`portal.js:6213-6222`, `acOwnStatus`). That page is where the person finds out, after the day.
- The Home "Your day" banner (`day_marks.py`) tells people what their shift is worth in clock times. It does not warn about a missing OUT. It also decides **late** and **green/red** marks from the first punch. In this product **a red mark can cost money** (Surbhi, 25 Nov, P10 in `ux-learnings.md`).
- Slice 085's own design listed "Home strip '2 days Held', reminders, month-end warning" under **Not in this slice** (`085/01b-ux-design.md`, §7). So the warning this slice needs was never built.
- **When** a day is judged and becomes Held (how long after shift end) — **not checked.** ⚠ Q2.

### 3.4 Words and controls that this slice makes false (Fact — files found by search)

| Place | What it says or does |
|---|---|
| `mobile/field-app/web/index.html:385` | "Never in between." |
| `AndroidManifest.xml` comment and `scripts/check_app.mjs` | The build **fails** on any permission outside five; `ACCESS_BACKGROUND_LOCATION` is "deliberately absent" (SEC-20, PRIV-8) |
| `hr_api.py:1901-1903` | "no continuous tracking anywhere in this product" |
| `docs/product/legal/data-processing-agreement-template.md:685` (S32) | "App collects … no background location" as a minimisation control |
| `docs/product/legal/employee-privacy-notice-template.md:89`; DPA line 165 | Says the app does not run in the background |

I searched the repo for those phrases and the permission name; the list is what the search returned, not a promise it is complete. **Every one must change together, and the legal papers are things customers may already have signed.** ⚠ Decision 3.

### 3.5 Where the DTC problem actually sits (Inferred from project notes, not re-counted)

Two notes say the DTC pain is the **missing morning scan** (shape A: one scan after 18:00), and that Surbhi decided on 12 Dec these staff will punch IN on the phone app. A phone IN plus an evening machine scan is an even count, so the day is not held. **That points to arrival as the high-value event and leaving as the low-value, high-risk one.** The source request puts the same weight on both.

---

## 4. Prior art in our own repo — do not start from zero

`docs/slices/008-field-checkin/10-native-app-background-geofence.md` (13 Sep 2026, status "not started") already sets out a Capacitor shell and an OS geofence. Surbhi chose a native app then. Its asks differ from this request:

| 13 Sep plan | 17 Dec request |
|---|---|
| Auto-**checkout** only, when outside the site longer than a set time (default 5 min); **the person checks in again by hand** | Auto IN and auto OUT |
| **N5: track only while checked in** (strongly recommended) | Must watch **before** check-in to catch arrival, so N5 cannot hold as written |
| **N3: is auto-checkout time paid?** Needs a policy | Not mentioned |
| **N4: the employee sees their own exits** — "the difference between a tool and surveillance" | Not mentioned |
| Store approval is "the long pole"; Indian handsets "will fight it" | Same, not mentioned |

The two principles worth carrying forward are **N4** (the employee sees what was recorded) and a replacement for N5: **watch only inside a time window the person can read.** Counsel's 18 Sep rule for driver location already uses the same idea: tracking only while on duty, the server refusing outside working hours, and a persistent on-screen indicator, GPS trail kept 30 days (`legal-retention-rules-2026-09`, from my memory index; not re-read today).

---

## 5. Competitors — whole products (17 Dec 2026)

Without trial accounts. Ratings reflect what each company publishes.

| Product | What it does | What it deliberately does not do | Label |
|---|---|---|---|
| **greytHR** | True auto geofence: signs in on entering, out on leaving. Needs "Allow all the time", precise location, battery optimisation off, high-accuracy location, app in background, internet. Says "It does not continuously track your location." | **Manual sign-in/out in the mobile app is listed as "not supported"** once auto is on. No selfie. Says nothing about telling the employee, about battery saver, about turning it off, or about delays. | **read** — page fetched 17 Dec 2026, `greythr.com/help-ess-mobile/attendance-updates/geofence-auto-signin` |
| **Zoho People** | Location tracking only **between check-in and check-out**, at admin-set intervals. Employee can open **their own timeline**, including failed captures. After N failed captures it **checks the person out automatically, using the last good capture as the time**; admin can notify employee or manager on a failed capture. Employee may switch location off on the device. | I found no auto check-in on arrival. | **read** — page fetched 17 Dec 2026, `help.zoho.com/.../location-tracking-using-zoho-people-mobile-application` |
| **Keka** | Geofenced clock-in from the app near a set location. A marketing PDF describes a store fence that records a salesperson's arrival and departure with no manual input. App Store text says it "may use your location even when it isn't open"; one user review complains of location notifications while away from the office. | No Keka help article I could find spells out background auto punching. | **read** via search summary only, 17 Dec 2026; pages not opened by me |
| **Darwinbox** | Geo-fencing and geo-tagging on mobile punch; blocks several punches from different phones at one site. | I found nothing on background or automatic punching. | **read** via search summary only, 17 Dec 2026 |
| **Frappe HR standard** | Measures a manual punch against a Shift Location radius. No background mode. | — | **read** in our own code's description (`branch_geofence.py:1-12`); the app itself `[recall — verify]` |
| **CatalystOne** | **Not researched.** | — | not checked |

**Platform facts that shape every one of these (read 17 Dec 2026):**

- Android's geofence guide: events can be **late by under 2 minutes, about 2–3 minutes under background limits, up to 6 minutes if the phone has been still**; **minimum radius 100–150 m** is advised; indoors Wi-Fi accuracy is "about 50 meters"; on most devices the service uses **network location**; geofences are **lost on reboot** and the app must re-register them. (`developer.android.com/develop/sensors-and-location/location/geofencing`.)
- **Our own numbers are tighter than the platform's.** The request debounces entry at 90 s and discards fixes over 50 m; DTC's saved radii are 100 m (project note, 13 Nov, not re-checked). A 100 m fence with 50 m of normal indoor error is a coin toss at the edge. (Inferred.)
- Google Play: background location needs a declaration, a video of the in-app disclosure, and a privacy policy; Google "prefers foreground over background" and rates convenience uses as minimal benefit; time tracking is not one of its named examples. (Search summary of `support.google.com/googleplay/android-developer/answer/9799150`, not opened by me. The 13 Sep doc already says approval is "commonly rejected first time".)
- Battery managers: dontkillmyapp.com rates Xiaomi 5, Samsung 5, Oppo 4, Vivo 3, Realme 3 out of 5 for killing background apps (fetched 17 Dec 2026; the page says nothing about geofences). **Which phones our workers carry: not checked.** The device record may hold the model; a read-only count by brand is the one number I would want.

---

## 6. Trust: what the employee sees, controls and understands

**The question Surbhi asked:** is there a design where the employee stays in control and it still works? **Yes — if these hold.** They are recommendations; each is marked where it needs a decision.

| # | Rule | Why | Label |
|---|---|---|---|
| T1 | **It is an offer, and the Check In button stays on Home.** Turning auto off puts the person exactly where they are today. No "manual punches are flagged" wording, no pressure line. | greytHR removes manual; Zoho lets the employee switch location off. A worker who feels trapped is being tracked. Also Play prefers the narrowest access. | Recommendation ⚠ Decision 2 |
| T2 | **Watching only in a window the person can read**: "Auto check-in watches Sector 34 from 8:00 am to 10:00 pm. Outside those hours, nothing." | Replaces N5 from the 13 Sep plan, which cannot hold if arrival is to be caught. | Recommendation |
| T3 | **One line on Home, always true, in words:** "Auto check-in is on. Alvora notices when you arrive at or leave Sector 34. It does not record where you go." Beside it a plain on/off. | A status the person can read in one look in sunlight (existing pattern: status card, words beside colour). | Recommendation |
| T4 | **A "What was recorded" list the person owns.** Each row: time, what happened, who did it. "Arrived at Sector 34 · 9:07 am · automatic", "Checked out · 9:12 pm · automatic, from when you left at 9:10". Beside each: **"This is wrong"**. Same words HR and the manager would see. | Zoho shows the employee their own timeline; N4 of the 13 Sep plan. Provenance matters: "you pressed" and "your phone noticed" are different claims. | Recommendation |
| T5 | **Send the least.** Ideal: the phone sends *"arrived at site X at time T, accuracy A"* and **no latitude or longitude**; mid-day exits **never leave the phone**. | Matches counsel's "30-day GPS" line by having no GPS to keep, and answers "can a manager see where I went". Cost: the server cannot check a position itself, so it relies on the phone's own fence and the mock-location flag. | Recommendation ⚠ Decision 4 (security, counsel) |
| T6 | **A visible indicator while the window is open** (a quiet standing notification). | Android needs one for a foreground service; the driver rule from counsel asked for a persistent indicator. Whether the geofence API needs a service at all: the guide shows it does not, so the indicator would be our choice, not a platform cost. | Question for the engineer |
| T7 | **The consent screen is separate, plain, and shown before the system prompt.** It names the purpose, the hours, what is and is not sent, who sees it, and says **"You can say no. Check In still works."** A new notice version, with the existing "notice changed" screen. | Play's prominent-disclosure rule; our own pattern "explain before the system asks" and "design records something new → notice version". | Recommendation |
| T8 | **Ask once.** "Not now" is remembered; the app does not re-ask on a timer. A reminder lives only in Settings. | Refusal list: no nagging loops, no guilt wording. | Recommendation |
| T9 | **No manager view of position, ever.** Managers see presence as they do today. They never see "left at 2:14 pm", an exit count, or minutes away. | Refusals: no watching or inferring about one person; passive monitoring as a performance signal. A mid-day exit becoming a punch would turn lunch into a break-length report (`day_marks.py` imports `break_gaps` from `payroll_rules`, so gaps between punches are already read as breaks — inferred from the name and import, body not read). | Recommendation — firm |

**What proves it was the person (Fact + Inferred).** Today the evidence is a photo and a fix. An automatic punch has no photo. A friend carrying a phone to the gate would sign someone in. The DPA says no face matching (S32), so I do not suggest adding any. **HR should be told in plain words that auto events carry less proof than a photo punch**, and the flag for a mock location is a signal for HR to review, never an automatic penalty.

---

## 7. The failure that costs money

There are **three** ways this goes wrong, not one. Each needs its own screen moment.

| Failure | What happens | Loud or silent | Inferred from |
|---|---|---|---|
| **F1. Missed OUT** (phone killed, off, dead battery, no signal, geofence lost after a reboot) | One punch. Odd. Day **Held**, unpaid until a human fixes it | Loud, but only on My Attendance after the fact | `held_day.py:285` |
| **F2. Wrong early OUT** (fix drifts outside a 100 m fence; person at a back counter, mall food court, basement) | Two punches, even count. **Not held. Paid for fewer hours.** Late OUT arrives as a "short day" and a possible red mark | **Silent.** Nobody is told until pay | held rule counts odd only; Android network-location accuracy |
| **F3. Double IN** (phone auto-IN plus a machine scan) | Three punches, odd. **Held.** Repeat scans within **2 minutes** are folded (`payroll_rules.py:136`), a later one is not. I did not read whether the hold count itself uses that fold | Loud, but caused by the feature, not the worker | ⚠ Q3 |

A fourth, smaller one: **F4, the clock.** The OS can report an arrival up to 6 minutes late (§5). An arrival at 9:29 for a 9:30 shift, noticed at 9:33, could read as late. The stored time must be the **event time the OS reports**, never the time the server received it (the app already sends `captured_at`; `field_checkin.py:887`). And the other direction: a 100 m fence is entered *before* the person is at their counter, which flatters an "early" mark. One rule, said on screen, for which clock pay uses. ⚠ Decision 5.

### What the employee should see, and when

| Moment | What they see | Where | Rules it follows |
|---|---|---|---|
| **A. Shift has ended, no OUT yet, phone still inside the fence** | Nothing. They are still at work. | — | no nag |
| **B. Shift ended; phone sees you leave** | OUT is recorded automatically at the time of the last exit. Quiet notice: "Checked out at 9:10 pm. Wrong? Tap to fix." | notification + "What was recorded" | Shape B |
| **C. Shift ended plus a short wait set by the engineer; still no OUT** | **"We have no check-out for today. If it stays like this, pay for today waits until HR fixes it. [Check out now] [I'm still at work]"** | notification, then banner on Home | P9: a consequence already incurred that changes what the person should do may stay visible. Amber with the word "waits", **no rupee figure** (P10), no red |
| **D. Next morning, day is Held** | A card on Home above the button: "Yesterday has no check-out, so its pay is on hold. Tell us when you left. [Fix yesterday]" | field app Home | reuses the one-sheet punch fix (`alv-punchfix-simplify`); opens only if the person can reach it — see ⚠ Q4 |
| **E. Held and fixed** | "Yesterday's pay is no longer on hold." | same card, one line | closes the loop |

**Where can the fix be made? (Not checked → ⚠ Q4).** The punch fix lives in the portal, which needs a login. Many field-app phones joined with a code, no login (`phone-app-answers-missing-morning-scan` note: "No login needed"). A card that says "Fix yesterday" and leads to a sign-in the person does not have is the worst possible button. Either the fix is reachable from the field app, or the card says "Tell your supervisor or HR" with the day and time already written.

---

## 8. Options compared

Climb the ladder from the bottom (`no-over-engineering.md` §1): each shape is a rung.

| | **D. Time reminders only** | **C. Offer on arrival and leaving** | **B. Auto-IN, OUT after shift end (recommended)** | **A. Silent auto both (the request)** |
|---|---|---|---|---|
| What happens | At shift start a notice says "Check in?"; at shift end plus a few minutes, "Check out?" One tap opens the existing check-in | Phone notices arrival, sends "You're at Sector 34. Check in? [Yes]". Same on leaving | Arrival recorded by itself. Leaving recorded by itself **only after shift end**, from the last exit. Mid-day exits never sent | Both by themselves at any time in the window |
| Background location | **No** | Yes | Yes | Yes |
| Play declaration, build-gate reversal, notice, DPA edit | **No** | Yes | Yes | Yes |
| Worker taps per day | 2 (existing) | 2 (shorter) | 0 | 0 |
| F1 missed OUT | Reminder gives a second chance | Same | Warning (C) and card (D) | Same warning needed |
| **F2 silent wrong OUT** | **None** | **None** (person confirms) | **None before shift end** | **Present** |
| Breaks become punches | No | No | No | **Yes** unless OUT is held back |
| Photo evidence | Kept | Kept if tap opens camera | Lost | Lost |
| Kill risk | Alarm survives most killers `[recall — verify]` | Same as A | Same as A | Highest — pay depends on it |

**Recommendation (Recommendation, not a decision):**

1. **Shape B for sites with a pin**, with the five safety nets: pre-hold warning (§7 C), next-morning card (D), "What was recorded" with "This is wrong" (T4), honest-signal states (§9), and the button staying.
2. **If Surbhi wants the cheapest proof first, Shape D is the rung below.** It needs no background permission at all. It would tell us whether a nudge is enough for arrival before we take on store review and a legal rewrite. I found **no evidence either way**; that is an **Experiment**, not a finding. Failing evidence it would need: a share of held days still missing an IN after a month of reminders.
3. **Not A, as written.** If she wants A, the minimum is: no OUT before shift end, and the same safety nets. At that point it is B.

**Rung check for B:** new native code (a geofence receiver, a local store, a queue). Cheaper rungs rejected: *already there* — manual button exists but is the thing being replaced; *configuration* — no setting can notice an arrival; *customisation* — a Client Script cannot run with the app closed. So rung 4 (new code) is the lowest that does the job. A new DocType for events: **not needed** — events can land in `Employee Checkin` as today (inferred; the engineer to confirm). Nothing here needs a new app.

---

## 9. The honest signal — what the screen says when the phone cannot do it

One block on Home, replacing the line in T3 whenever auto is not working. Each has a reason, a result, and one action; none uses red.

| State (what the app can know) | Words (English first; Hindi at design) | Action |
|---|---|---|
| **Auto is on and healthy** | "Auto check-in is on. Watching Sector 34 until 10:00 pm." | Turn off |
| **Location is switched off on the phone** | "Location is off, so your arrival cannot be noticed. Check In still works." | **Turn on location** (opens settings) · or just use Check In |
| **Permission is only "while using the app"** (Android 10+ choice) | "Auto check-in is off. Alvora can see your location only while the app is open." | **Turn on auto check-in** · "Not now" (remembered) |
| **Approximate, not precise** | "Your phone shares only an approximate place. Arrival may be missed." | Open settings |
| **Battery saver stopped the app** (last 'heartbeat' older than a set time, noticed on next open) | "Your phone stopped Alvora at 2:10 pm, so arrivals and exits after that were not noticed. [Fix this — 3 steps with pictures for your phone]" | Brand-specific steps. A person with Hindi first reads them in Hindi |
| **No usable position** (indoors, basement) | "We could not find where you are (about 180 m off). Nothing was recorded. Step outside, or press Check In." | Check In |
| **No signal; saved on the phone** | "Saved on this phone at 9:07 am. Not sent yet. It will send when you have signal." | Retry |
| **Phone restarted and the fence was lost** | "Alvora was switched off when your phone restarted. Open it once to turn auto check-in back on." | Open |
| **A mock location was detected** | Employee: "This location cannot be used. Turn off any fake-location app, then press Check In." HR sees a flag to **review**, never an automatic refusal of pay. Wording must not accuse. | Check In |

Notes on these states:

- **Battery saver** is the one the app cannot report as it happens, because a killed app cannot speak. The first honest moment is the next time it is opened or the next time a server call notices silence. That is why the **pre-hold warning (§7 C)** must come from the **server** (it knows there is no OUT), not the phone. (Inferred; the engineer to confirm a push or notice route exists — I found no push service in the files I read; I did not search the app's dependencies for a push plugin — **not checked**.)
- Android 11 and later sends the person to a system Settings page to choose "Allow all the time"; it cannot be done from a pop-up `[recall — verify]`. For a Hindi-first worker on a low-end phone this is the hardest step of the whole feature. **Rollout will need supervisor-assisted set-up per phone**, as the 13 Sep plan also said.
- A permission the person has not used for months may be reset by Android `[recall — verify]`. An app meant to stay closed is exactly that.

---

## 10. Ideas, persona by persona

Size: S = small, M = medium, L = large. "Evidence" is the section that holds it.

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **Frontline employee** | **Status line on Home that says in words whether auto is working** (§9) | Know where I stand without guessing | Existing status-card pattern; greytHR is silent on this | S |
| Frontline employee | **Warning before the day is judged**, and **card next morning** (§7 C, D) | Never find out about lost pay a week later | 085 deferred it; field app shows nothing (§3.3) | M |
| Frontline employee | **"What was recorded", with "This is wrong"** (T4) | Challenge a number, not edit it | Zoho's own timeline; 13 Sep N4 | M |
| Frontline employee | **Rollout help card per phone brand** with pictures, in their language | Get through the system settings | dontkillmyapp ranking; 13 Sep "Indian handsets will fight it" | M |
| **Employee (portal)** | The same "What was recorded" rows appear on My Attendance, tagged "automatic" or "you pressed" | One story, two doors | `acOwnStatus` already says "Held" | S |
| **Line manager** | **No new view.** Keep the existing Held list (slice 086), which should shrink. One question, **not checked**: does the manager Home already say "not in yet" for someone past shift start? If not, that is the most useful manager idea and needs no location | Exceptions before lists, one person not eighteen | I did not read the manager Home for this | S |
| **HR Manager** | **A "who is ready" count per site, before anyone is switched on**: pin set? radius at least 100 m? how many phones have auto on, how many "while using only", how many not opened this week. **Counts per site; names only where HR must help fix a phone** | See who is not ready before a cycle opens | Android's radius advice; Ambala radius 0 | M |
| HR Manager | **A review list of flagged auto events** (mock location, poor accuracy), each with the evidence, correctable the way a punch is today. **Never an automatic penalty** | Defensible decisions | request's mock-location flag | S |
| HR Manager | **A per-branch "Offer automatic check-in" switch** | Roll out one site at a time | Branch already holds pin and radius (`branch_geofence.py`); a Custom Field is rung 3 | S |
| **CXO** | **No new screen.** The figure they already trust (held days) should fall. If a number is wanted: "days held for no check-out this month", company and branch, with the group-size rule | One number, trusted | `ux-learnings` slice 012 rules | S, not recommended now |
| CXO / IT reviewer | **A short page that says what the app does and does not do**, the retention, and who can read it | Customer IT sees privacy in the product | `compliance-feature-map`; DPA S32 | S |
| **Employee, all** | **Settings → Privacy gains "Automatic check-in" with the same withdraw route as the notice** | Take consent back | Checklist: every consent has a way back | S |

---

## 11. What we should deliberately not copy

| From | What | Why not |
|---|---|---|
| greytHR | **Removing the manual button** when auto is on | The worker with a dead battery, a killed app or no permission has no way to be paid. Our whole promise is a person can finish the task |
| greytHR | Saying nothing about what happens when location or battery fails | We have a pay rule that turns silence into a held day |
| Zoho | **Ticking location at fixed intervals** and **auto check-out after N failed captures** | A failed capture (basement, bad signal) becomes a punch-out. That is F2 with a name. Also an interval trail is what counsel capped at 30 days |
| Zoho | Telling the **manager** when a capture fails | Moves a worker's phone problem to their boss. Tell the worker |
| Keka, "may use your location even when it isn't open" in the store listing | A disclosure that lives only in the store | Ours must be in the app, before the system prompt |
| Any | An "attendance anywhere" feed or map for the manager | Refusals: no watching one person |
| Any | Punches from exits (lunch becomes a break length) | Turns attendance into a break report |

---

## 12. Not in this slice (for Surbhi to decide, not designed)

- iOS.
- Route tracking for drivers (the 13 Sep doc's second feature). Separate, larger, needs its own basis and notice (DPA line 614 says so).
- Work-from-home, or sites with no pin.
- Overtime or "stayed late" prompts (counsel has said bands are not lawful overtime; `ux-learnings` checklist on live prompts that pay people to stay).
- A face or voice check to answer "was it the person".
- Manager push alerts of any kind.

---

## 13. Decisions and questions

### ⚠ DECISIONS (Surbhi)

1. **Which people is this for, and which problem?** The notes say DTC's real gap is the missing morning scan, and they decided on 12 Dec that those staff punch IN on the phone. If the problem is arrival only, Shape B or even D is enough. If the problem is "no OUT either", say so — that is the expensive half. **Owner: Surbhi.** Blocks: the whole shape.
2. **Voluntary or required?** I recommend **voluntary, with the button always available** (T1). A required version moves a phone's battery policy into the pay path and, under Play and the DPDP Act, is harder to defend. Owner: Surbhi, with counsel. Blocks: the consent screen and the HR rollout list.
3. **Reverse the "no background location" promise on purpose.** It is in the build check, the manifest, the Home page words, the code comment and the signed DPA and notice templates (§3.4). That is a security control and a customer promise. **Owner: Surbhi, security (`hrms-security-privacy-engineer`), counsel.** I did not draw a screen that depends on it. P0 for the release, not for this scan.
4. **Send coordinates or not (T5)?** Recommend: the phone sends only "arrived at site, time, accuracy" and mid-day exits stay on the phone. This reverses PRIV-6 the other way too: the phone must hold the pin to run a fence. Owner: security, counsel. Blocks: the data model, the "What was recorded" wording and the retention line.
5. **Which clock decides late and early marks** (F4)? The OS event time, which may be minutes after the true arrival and is earlier than the counter. Owner: Surbhi with `hrms-business-analyst`. Blocks: any use of automatic times in the green/red rules. I would not let an automatic time earn a green mark until this is answered.
6. **Shape B's leaving rule**: OUT only after shift end, from the last exit, and mid-day exits never sent. Owner: Surbhi. If she wants a person who leaves at 6 pm for a 9 pm shift to be checked out at once, say so — that is F2 coming back for lunch hours.

### Questions for others

- **Q1 (engineer):** who is on the field-worker list at DTC today, and does every site that should auto-check-in have a pin and a radius of at least 100 m? Not re-checked since 13 Nov.
- **Q2 (engineer, BA):** at what time after shift end does a day become Held? That decides when the warning (§7 C) may be sent.
- **Q3 (BA):** does the hold count fold repeat punches under 2 minutes, and what happens with an auto-IN followed by a machine scan 4 minutes later (F3)?
- **Q4 (engineer):** can a person with no portal login fix a missed OUT from the field app? If not, the card must route to a supervisor, in words.
- **Q5 (engineer):** can the server warn a phone it cannot hear from (§9)? The repo has no push service that I found; I searched `field_app_alerts.py`, which is HR-only desk notices.
- **Q6 (security):** a read-only count of phone brands from the device records, to size the battery-killer risk.

---

## 14. Subtract pass (what I removed or declined)

Removed: a CXO live "present now" map or count, a manager arrival feed, a route-tracking idea, a per-person HR readiness list, iOS, an in-app brand-by-brand help library beyond "3 steps with pictures", a "quiet hours" settings screen, and a push-notification design (the repo has none; Q5 asks before I assume one). Kept: eleven ideas, each on a surface that exists. I did not remove the options table, because the decision turns on it.

---

## 15. What I could not check

Nothing was seen in a browser or on a phone. DTC held-day counts (272 / 154) are from the source request, not recounted. Brand mix of workers' phones, the time a day becomes Held, and whether `_punches` folds repeats are **not checked**. Keka and Darwinbox are from search summaries only; CatalystOne was not researched. Android 11 "settings page" and permission auto-reset are `[recall — verify]`.
