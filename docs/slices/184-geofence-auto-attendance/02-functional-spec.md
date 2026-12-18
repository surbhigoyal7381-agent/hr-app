---
slice: 184-geofence-auto-attendance
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-17
status: draft for Surbhi
risk_tier: 1 (location data, consent, pay)
inputs: [00-decisions.md, 01d-counsel-answer.md, 01e-counsel-followup.md, 01-product-brief.md, 01b-ux-design.md + prototype-v1, 01c-security-privacy-requirements.md, 07-devops-inputs.md §3]
---

# 184 - Functional spec: Boundary Check (automatic morning check-in)

**Recommendation only. Surbhi decides. I am not a lawyer. No code written, nothing pushed, nothing run on any bench.**

**What I read:** shared checkout `/Users/mac/hr-app`, branch `dev`, SHA `d009a17a6` (read at the start of this run; other sessions share it, so I did not re-read it later). I did not fetch `origin/dev`: **not checked** how far behind it is. I did not open a phone, a bench or a tenant. Everything below is from files. Label key: **Confirmed** (file and line read today) · `[ASSUMPTION]` · `[UNVERIFIED - engineer to confirm]` · **Not checked** · **Open** (OQ-n, section 17).

---

## 0. Bad news first

1. **CLOSED by decision 16 (18 Dec 2026), and it must stay visible.**  The brief says an automatic IN is written "only if the day has no punch yet". That protects a worker whose machine scan came *first*. It does **not** protect one whose machine scan comes *after* the phone's. Example: phone IN 10:21, machine scan 10:25, evening scan 20:35. The engine folds scans only when they are 2 minutes or less apart (`payroll_rules.py:136`, `collapse_duplicate_punches` at `:139-151`). So 10:21 and 10:25 are two punches, the day has three, three is odd, and the day is **Held because of this feature**. This does not hurt DTC's target group (staff with no reader where they start, `00-decisions.md`, memory 12 Dec). It does hurt anyone who has a reader and still says yes. I cannot close it without inventing a rule, so it is an open question with a recommendation. AC-42 pins today's result so nobody is surprised. **Surbhi's answer: the pilot cohort is staff with no reader where they start; the 2-minute fold is not changed.** The analysis stays because it is why the cohort is what it is. **Reader-site condition: see section 4a. The pilot passing says nothing about a site with a reader.**
2. **"HR adds the time" needs two HR people.** The existing route refuses approval by the person who raised the request: `attendance_correction.py:1946-1948` ("You raised this request, so someone else decides it."). Under decision 1, if HR files the time for a worker with no login, a *second* HR user must approve it. A pilot site with one HR user cannot finish a departure note. (OQ-7.)
3. **The mock-location flag cannot be hidden from a manager if it sits on the punch.** `alvoraa_mock_location` is an existing field on Employee Checkin (`field_checkin.py:1171-1182`). A manager can read their reports' punches (`field_app_access.py:248-270`), and permission levels cannot tell a manager from an employee (both hold the Employee role; `employee_checkin.json` level-1 rows: System Manager, HR Manager, HR User, Employee). `01c` PRIV-9 says a manager must never see the flag. I resolve this for departure notes (flag lives on the HR-only note). For an automatic IN I **reuse the existing field and flag the conflict** (OQ-4). Hiding it would need a second store for every IN, which I will not build without Surbhi's yes.
4. **The new notice reaches every tenant at once.** `CURRENT_VERSION` is one global string (`field_app_notice.py:43`), read at 8 places outside the notice file (`field_checkin.py:761,1078`; `field_app_join.py:343,455,499,509,510,847`) and pinned by 8 test files. A new version makes **every app phone at every company** see "The notice has changed" on its next open, even where the switch is off. Making it per-company touches all of those. I recommend one global version (OQ-2).
5. **The phone-side build is the big part and I cannot spec it from the server code.** The native fence, the Android permissions, the signing key (`mobile-pilot` does not exist; `07` §3) and the release route are still waiting for Surbhi (OPS-1, 2, 22, 25, 35, 36). The server and ESS work can be built and tested first. The phone ACs are marked **device test** where CI cannot prove them.

---

## 1. Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, nearly all of it** | new `boundary_check.py` (3 calls), one new DocType, edits to `field_checkin.py` (status answer), `overrides/employee_checkin.py`, `field_app_notice.py`, `punch_fix.py` (day sheet), the ESS `portal.js`, the Company hook |
| `mobile/field-app` | **Yes** | consent, permission step, Home, Settings, native fence, `scripts/check_app.mjs` |
| `hrms` | **Read only, no edit** | `employee_checkin.py:122-127` (the refusal), `hr/utils.py:1004-1023` (GeoJSON copy), shift timings. No file in the vendored tree is edited. |
| `erpnext` | Company DocType (custom fields only). Not in this checkout, so its own settings **not checked**. |
| `frappe` | None |
| `alvoraa_goals`, `alvox_compensation` | None |

HRMS domains: **attendance** (the IN, the held day, the fix), **payroll** (a held day is unpaid until fixed; the note must never change pay), **org structure** (branch pin, branch transfer, leavers), **leaves** (a leave day refuses the event). Not touched: appraisals, goals, compensation, learning.

Personas: **Employee (frontline)** is the user. **HR Manager / HR User** gets the switch, the note and the review. **Line manager** gets nothing, on purpose. **CXO** gets nothing new (the held-day number should fall).

## 2. Question the ask

- **Symptom or cause?** 272 held days across 154 people in Dec (brief §1, from the source request, **not re-read by me on a tenant**). The cause is stated and decided: no reader where they start, one evening scan is the record (memory 12 Dec: her answer A). So the fix targets the right cause.
- **Cheaper rung?** A shift-start reminder was rejected in the brief: the repo has no push service. I do not reopen it.
- **What happens after?** The only screens are ones that already drive an action: the note leads to "Add missing time" (worker) or HR's fix. I add no report nobody acts on. The pilot read-outs (US-17) drive one decision: widen, hold or stop.

## 3. Gap analysis

Source checked for every row. "Already there" means I read it.

| # | Requirement | What exists today (file, line) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Phone knows the workplace boundary | App phone gets name + radius only, **never** coordinates: `field_checkin.py:798-801` (`_workplace`). A web-joined phone gets coordinates at `:1085-1091`. Pin lives on Branch: `branch_geofence.py:34-36` (`custom_latitude`, `custom_longitude`, `custom_geofence_radius_meters`), read by `branch_site()` `:53-72` | **Build new** (one small read call) + **amend PRIV-6** (01c §6) | S |
| G2 | Server checks the person is near the branch | `branch_geofence.check_phone_punch` `:107-139` measures a manual phone punch **on the server** using the coordinates sent. A punch with no coordinates is skipped at `:123-126` | **Already there for manual punches; unchanged.** Boundary punches are not measured (nothing to measure) - that is the trust trade (01e §3, R1) | none |
| G3 | Write a punch with no coordinates | Refused by `hrms employee_checkin.py:122-127` when HR Settings "Allow Geolocation Tracking" is on (DTC has it on). An existing, tested way round: `overrides/employee_checkin.py:23-27` skips that one method while `frappe.flags.in_punch_fix_apply` is set; wired at `hooks.py:1069`; pinned as the only override by `tests/test_punch_fix_location_alv475.py:81-83` | **Extend** the same method with one more flag (`in_boundary_check_write`), set only by the new call and cleared in `finally`. No second override class. | S |
| G4 | Write the IN as a phone punch | `field_checkin.py:662-688` builds the row for a pressed punch (device_id `"alvoraa-field-app"`, time = **server** `now()`, `alvoraa_field_device`, `alvoraa_mock_location`). `branch_geofence.PHONE_SOURCES` `:31` measures that device_id | **Extend**: new source value `"alvoraa-boundary-check"` (not in `PHONE_SOURCES`, so never measured, SEC-6). Time = the phone's event time, not server now (see AC-33, `[ASSUMPTION]`) | S |
| G5 | Refuse a resend | `_refuse_duplicate` `field_checkin.py:925-945`: same `log_type` within 60 s only | **Not enough** (a resend an hour later passes). New: the day-has-a-punch rule makes ENTERED safe on its own; EXITED gets a unique `event_uuid` on its note row | S |
| G6 | Per-phone rate limit, no personal data in logs, refusal codes counted | `@_private_request`, `@_limited(PHONE_KEY,"token",limit=30)` at `field_checkin.py:626-627`; outcome counting `housekeeping.record_outcome` at `:210-224` counts every refusal code for any wrapped call | **Already there.** New calls reuse the decorators; refusal counts (OPS-43) come free | none |
| G7 | Notice-changed screen | `field_app_notice.py` versions + `NOTICE_CHANGED` refusal `field_checkin.py:751-766`, `field_app_join.py:485-518` (`acknowledge_notice`) | **Already there.** New version text only. Old versions must stay (module docstring) | S |
| G8 | Record who said yes/no | `Alvoraa Notice Acknowledgement`: insert-only, server-written, HR-read only, company-scoped query `field_app_access.py:475-480`. Fields: employee, device, notice_version, acknowledged_at, language, channel (App / Web check-in page / Backfill), app_version. **No answer field.** | **Extend**: one new Select field `boundary_answer` (Yes / No / Withdrawn). No new consent DocType (01c PRIV-5) | S |
| G9 | Per-Company switch | Pattern is live: custom Check on **Company**, `punch_fix.py:118-130` (`CONFIRM_SWITCH`), held-day switches `held_day.py:25`, guarded on save by `held_day.guard_company_settings` `:113-130` via `hooks.py:496-505` | **Configure + small hook** (rung 2-3). HR Settings is one record for the whole site, so it cannot be per Company | S |
| G10 | Departure note storage | A custom field on Employee Checkin would **count as a punch** and be readable by managers (`alvoraa_mock_location` problem in section 0, item 3). Attendance may not exist yet. | **Build new: one small DocType** `Alvoraa Departure Note`. One sentence of justification: it is the only place that can be unreadable to a manager by ordinary permission rows and can never be mistaken for a punch. | S-M |
| G11 | Show the note and fix it | Worker's own day sheet `punch_fix.day_sheet` `:842`; "Add missing time" `portal.js:6788-6815`, reasons "Forgot to scan / Machine not working / Other" at `:6799` and `:18099` (`HDL_WHY`); request stores reason `"Forgot to Punch Out"` when the added time is an OUT `punch_fix.py:806-810`. `can_be_short(row)` `:270-273` and `day_state` `:297-329` already let a Held day be fixed | **Extend**: one card + pre-filled time on the **existing** sheet. No new screen | S |
| G12 | HR sees the note, HR adds the time | HR decides requests at `attendance_correction.decide` `:2129`, ESS `portal.js:7567` (`acPfDecide`). HR may file a request for someone (`held_day._filed_by_hr`, used at `punch_fix.py:621`). Manager's held-day panel `held_team.py` / `portal.js:17930-18015` is **manager-only and must not carry the note** | **Extend**: one line on the existing approval card, HR roles only | S |
| G13 | Window for the phone | `Shift Type` before/after allowances: `hrms shift_type.py:117-118`. Shift for a time: `fetch_shift` `employee_checkin.py:94-96` | **Already there** (read only): `shift_assignment.py:644-645`. Used as is, no margin (decision 5) | S |
| G14 | Night-shift day | `payroll_rules_apply.shift_day` `:626-634` | **Already there**; reuse | none |
| G15 | Odd punches held | `held_day.hold_odd_punch_day` `:272`, switch `alvoraa_hold_odd_punch_days` `:25`; 2-min fold `payroll_rules.py:136` | **Already there; unchanged.** Interaction closed by decision 16 (cohort has no morning reader; fold not changed); live again at any reader site, see 4a | none |
| G16 | CI permission gate | `mobile/field-app/scripts/check_app.mjs:28-34` (five entries), fail at `:180-181` | **Extend** exactly as `01c` §6 | S |
| G17 | Native fence, arm/disarm, stop for day, reboot | Nothing in repo (grep for `geofence_event`, boundary in `alvoraa_portal` and `mobile`: only unrelated hits, **no feature code**) | **Build new**, device-only | **L** |
| G18 | Evening "IN, no OUT" list; M1-M3 read-outs | No such list found (07 §1 OPS-13). | **Build new, smallest**: one saved read-only query, no dashboard | S |
| G19 | Purge of unconfirmed notes after 1 year | `purge_old_checkin_photos` `field_app_photos.py:124`, wired daily at `hooks.py:743` (skips on 0, skips legal hold, logs a count) | **Extend, now IN SCOPE** (decision 12). One daily job, same shape. Confirmed notes keep 5 years | S |

### What I recommend dropping (subtract list)

| Dropped | Why it is safe |
|---|---|
| Option B (button "Add 4:20 pm for HR") | Surbhi's decision 1. The prototype's `l_btn` is **not built**. |
| A separate event table / raw-event purge job | Nothing raw is stored. The call writes either one IN or one note and nothing else (AC-33, AC-54). There is nothing to purge sooner than the day it belongs to. |
| ~~A purge job for notes~~ | **Back in scope by decision 12 (18 Dec):** an unconfirmed note is kept 1 year. See US-10 and AC-86. |
| `event_uuid` column on Employee Checkin | A second ENTERED cannot write: the day already has a punch. Only EXITED needs the unique key, and it is on the note. |
| Per-person recording of signed sheets | Decision 3 says "recorded"; counsel left who holds them open (C6). Company level (reference, count, date) is the smallest thing that can refuse switch-on. Grain is OQ-3. |
| A new "channel" value on the acknowledgement | Not needed once sheets are recorded at Company level. |
| "The time came from the worker's phone note" (prototype `hr_src`) | Needs a new field on Attendance Request to remember where a time came from. I show HR the note itself instead (AC-63). **Deviation from the prototype: Surbhi's yes needed (D-2).** |
| Per-company notice version | OQ-2. |
| A manager view, break detection, a heartbeat, a dashboard | Already out in the brief. |

**Rungs for the whole slice:** setting = rung 2-3 (custom Check on Company + the existing guard pattern). Departure note = rung 5 (one DocType), because rungs 1-4 cannot hide a field from managers. Server calls = rung 4 (3 whitelisted calls in one new file). Phone = rung 4/native. No new app, queue, worker, cache or scheduled job.

---

## 4. Process flow (real-world order)

1. HR at the client runs the briefing in person, in the local language, with the new notice. Each worker signs or thumb-prints a sheet, or says No. The **employer keeps the sheets** `[ASSUMPTION - OQ-3 / counsel C6]`.
2. HR opens **Desk > Company > (the company) > section "Boundary Check"** and fills sheet reference, sheet count, briefing date. Then ticks the box. **Decision point:** the save is refused until all three are filled (US-1).
3. Each worker's app shows "The notice has changed" once. They agree to the notice. *(That is information, not the Boundary Check answer.)*
4. The app shows the Offer. **Decision point:** Yes, or No / Back / close (all = No, never asked again).
5. Yes: the app explains, then the phone's own permission screen. **Decision point:** "Allow all the time" / "Only while using" / "Don't allow". Only the first arms the fence.
6. Each work day, inside the person's window only, the phone checks inside/outside on the phone. It sends one word and a time. **Unhappy paths:** phone dead or app killed (nothing sent, same as today); no signal (event queued up to 2 hours, then dropped); day already has a punch (ignored); leave day or no shift (refused); processed day (refused).
7. First ENTERED on an empty day = one IN punch, labelled "by your phone". The worker presses Check In whenever they like; that always works.
8. First EXITED: the phone **stops for the day** (decision 2). The server keeps a **note**, never a punch.
9. Worker scans out for real = note stops showing. Day is paid as today.
10. Worker does not scan out = day is Held (as today). The worker (words in the app; sheet in the portal if they have a login) and HR see the note. Worker with a login taps "Add missing time"; the sheet is pre-filled; HR approves. Worker **without** a login: HR files the time (Desk) and a second HR user approves (decision 1). Nobody answers: the day stays Held. Nothing is cut or filled in.
11. The worker can switch Boundary Check off in Settings any time (one tap). HR can switch the company off any time (no conditions).

## 4a. Condition on widening the pilot - READ THIS BEFORE ADDING A SITE

**Pilot scope (decision 16, 18 Dec 2026): staff with no reader where they start.** The 2-minute fold (`payroll_rules.py:136`) is **not** changed.

**The moment a site WITH a reader joins, the three-punch problem is live again and must be decided first:** phone IN 10:21 + machine scan 10:25 + evening scan 20:35 = three punches = Held, caused by this feature (AC-42 proves today's engine does this). **The pilot passing says nothing about a reader site.** Before any site or person with a morning reader is switched on: Surbhi decides the rule (not decided; options not specified here), the rule is written into this spec, and AC-42 is changed on purpose. Rollout owner checks this at every widening step.

**Legal basis that must not be weakened (decision 13):** counsel approved the wide window **because** the check is local with no coordinates stored **and because** it stops as soon as Exited fires. If either is weakened the window must narrow (AC-24, AC-33, AC-85).

## 5. State diagram - one worker's day (and the setting)

```mermaid
stateDiagram-v2
    [*] --> SwitchOff : Company box unticked (default)
    SwitchOff --> SwitchOn : HR Manager of the company or System Manager ticks box AND sheet reference + count + date valid (guard: Company validate)
    SwitchOn --> SwitchOff : same people, no conditions

    state "Worker, one shift day (switch on, answer Yes, permission all-the-time)" as Day {
        [*] --> Waiting : inside window start (phone arms, server config says enabled)
        Waiting --> AutoIn : ENTERED accepted, day empty (guard: window, not processed, not leave, has shift, no punch)
        Waiting --> Waiting : ENTERED ignored (day already has a punch)
        Waiting --> Silent : window ends, nothing arrived (same as today)
        AutoIn --> Stopped : EXITED sent, phone stops for the day (decision 2)
        Stopped --> NoteShown : counted punches odd, note stored
        NoteShown --> Paid : worker scans out OR HR approves a fix
        NoteShown --> HeldNoAnswer : nobody answers, day stays Held, nothing cut
        AutoIn --> Paid : worker scans out as usual
        Silent --> HeldDay : one evening scan only, as today
        HeldNoAnswer --> Paid : HR files time, a second HR user approves
    }
    Day --> [*] : window ends / leaver / blocked / switch off (phone unregisters at next contact)
```

| State | Refused or impossible in it | Maps to |
|---|---|---|
| SwitchOff | config returns nothing; any event refused `NOT_ENABLED`; Offer never shown | AC-2, 14, 30 |
| SwitchOn | cannot be left invalid while on (sheet fields cannot be blanked) | AC-5, 6 |
| Waiting | event outside window; before/after window refused | AC-27 |
| AutoIn | a second ENTERED writes nothing | AC-28, 34 |
| Stopped | server accepts no more events from that phone for the shift day `[ASSUMPTION: server also refuses, belt and braces]` | AC-46 |
| NoteShown | note never becomes a punch, never reaches a manager | AC-54, 71 |
| HeldNoAnswer | no automatic fill; held-day outcome identical to a day with no note | AC-54 |
| Paid | note no longer served | AC-55 |

---

## 6. Epic and user stories

**Epic 184:** *A frontline worker who agrees, in person, has their morning arrival noticed by their own phone, so a forgotten scan does not hold their pay. The phone checks only "inside or outside", only in shift hours, sends one word and a time, and never cuts pay.*

Persona for all stories is named in the table. INVEST: each story is independently testable; the 5-point ones (US-5, US-6) are at the edge of "small" and I kept them whole because splitting the call from its write would leave a half-built endpoint with nothing to test. The native work (US-7, US-8) is device-only and larger than its 3 points suggest - **see warning in 6.1**.

| US | Story | Persona | Pts | Prototype screens | SEC / PRIV / OPS |
|---|---|---|---|---|---|
| US-1 | As an **HR Manager** I want the company switch to refuse to turn on until the signed sheets are recorded, so that no company is processed without a briefing | HR Manager | 3 | - (Desk) | SEC-14, PRIV-5, PRIV-14, decision 3 |
| US-2 | As an **employee** I want to read an honest new notice in my language, so that I know what changed | Employee | 2 | notice | PRIV-4 |
| US-3 | As an **employee** I want a Yes and a No of equal weight, so that saying No is easy and costs nothing | Employee | 3 | offer | PRIV-5, PRIV-7 |
| US-4 | As an **employee** I want the phone's permission step explained, with three outcomes none a dead end | Employee | 2 | perm, sys, granted, partial, refused | OPS-47, OPS-44 |
| US-5 | As the **phone** (on the employee's behalf) I want to fetch my one workplace and send one event of six fields, so that nothing but a word and a time reaches Alvoraa | Employee | 5 | - | SEC-1,2,3,4,8; PRIV-1,6,8,10; OPS-22,28,29,30,31,33,37 |
| US-6 | As an **employee** I want my arrival written as an IN only when my day is empty, with no coordinates, so that my day is not held | Employee | 5 | h_auto, records | SEC-5,6,7,11; PRIV-1,12; OPS-32 |
| US-7 | As an **employee** I want my phone to watch only inside my own shift window | Employee | 3 | h_wait | SEC-10; PRIV-8; OPS-25, 44 |
| US-8 | As an **employee** I want my phone to stop for the day once it says I left, and to stop at once when HR switches off or I leave the company | Employee | 3 | settings | SEC-9; OPS-34; decision 2 |
| US-9 | As an **employee** I want Home to say honestly what the phone did, and Check In to always work | Employee | 3 | h_off, h_wait, h_auto, h_silent, h_part | PRIV-7, PRIV-12 |
| US-10 | As an **HR Manager** I want a "left" note that is never a punch, never touches pay, and is deleted after 1 year if nobody acted on it | HR Manager | 5 | h_left | PRIV-11, PRIV-3 |
| US-11 | As an **employee** I want to see the note and fix my day from it | Employee | 3 | h_left, e_list, e_day, e_fix, e_sent | PRIV-11, PRIV-12 |
| US-12 | As an **HR User** I want to see the note, add the time for a worker with no login, and have it approved by someone else | HR User | 3 | hr_a, hr_b | PRIV-9, SEC-11 |
| US-13 | As an **employee** I want to turn Boundary Check off in one tap and see what was recorded | Employee | 2 | settings, records | PRIV-5, PRIV-12 |
| US-14 | **Must not:** As a **line manager** I must not see my reports' notes, answers or flags, and as an **employee** I must not see a colleague's | Line manager, Employee | 3 | hr_b ("HR only") | PRIV-7, PRIV-9, SEC-8 |
| US-15 | As an **HR Manager** I want a daily list of "IN today, no OUT" and of refused events, so that silent failure is found by us, not by a worker | HR Manager | 2 | - | SEC-13; OPS-43, 50 |
| US-16 | As the **engineer** I want CI to fail if the app asks for an unlisted permission or sends a coordinate | (build) | 3 | - | SEC-10; OPS-44,45,46,47,48 |
| US-17 | As **Surbhi** I want the pilot numbers (misses, per phone brand, decliners' held-day rate) so that I can decide widen / hold / stop | Surbhi (CXO role) | 2 | - | PRIV-7; OPS-40,41,42; brief §10, §16 |
| | **Total: 17 stories, 52 points** | | | | |

### 6.1 Warnings
- **US-7 and US-8 are device work.** CI cannot prove a fence was registered or removed (01c §12). Their ACs say "device test" and stay **partial** until seen on a real phone in the pilot. The 3-point sizes are for the app code; the native fence library and the Android permissions are the unknown (OPS-25 waiting).
- **US-17 is not a dashboard.** One read-only query run by hand on a copy or dev (OPS-40).
- Stories not needed (cut): a "who is ready" HR screen, a manager notification, audio on the offer, per-brand help cards (all "later" in brief/design).

### 6.2 YouTrack-ready table (do not import - Surbhi's call)

| Summary | Description (one line) | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| Company switch refuses until sheets recorded | Custom fields + Company validate guard | HR Manager | 3 | AC-1..8 | SEC-14, PRIV-5, decision 3 |
| New notice version, EN + HI | Replace "Nothing between punches" | Employee | 2 | AC-9..13 | PRIV-4 |
| Offer and answer, equal weight | Yes/No same component; answer row | Employee | 3 | AC-14..18 | PRIV-5, PRIV-7 |
| Permission step, three outcomes | Ask only after Yes | Employee | 2 | AC-19, 20 | OPS-47 |
| Config + event calls | Six-field payload, window, replay | Employee | 5 | AC-21..32 | SEC-1..4,8 |
| Automatic IN | Coordinate-free write, extend override | Employee | 5 | AC-33..42 | SEC-5,6,7,11 |
| Phone arms in window only | Device | Employee | 3 | AC-43..45 | PRIV-8 |
| Stop for the day / kill switch | Device + unit | Employee | 3 | AC-46..48 | SEC-9, OPS-34 |
| Home states | Words per state | Employee | 3 | AC-49..53 | PRIV-7, 12 |
| Departure note store | One DocType | HR Manager | 3 | AC-54..58 | PRIV-11 |
| Worker sees note, pre-filled sheet | Reuse sheet | Employee | 3 | AC-59..62 | PRIV-11 |
| HR sees note, files time, second approver | Reuse approval card | HR User | 3 | AC-63..67 | PRIV-9 |
| Off switch + records | Settings row | Employee | 2 | AC-68..70 | PRIV-5 |
| Must-not permissions | Manager, colleague, other company | Manager | 3 | AC-71..76 | PRIV-9 |
| Evening list + refusal counts | One query | HR Manager | 2 | AC-77 | SEC-13, OPS-43, 50 |
| CI gates | allow-list, payload, ask-after-consent | Engineer | 3 | AC-78..81 | SEC-10, OPS-44..48 |
| Pilot read-outs | M1, M2, fairness | Surbhi | 2 | AC-82, 83 | OPS-40..42 |

---

## 7. Data model

### 7.1 Company (existing DocType) - four custom fields
Created the way `punch_fix.py:118-130` and `held_day.FIELDS[COMPANY]` do it (after_migrate `create_custom_fields`), placed in one section "Boundary Check". *Why not an existing field:* none holds a per-company yes/no plus evidence.

| fieldname | Label (exact) | Type | Default | Notes |
|---|---|---|---|---|
| `alvoraa_boundary_check_enabled` | Boundary Check (automatic morning check-in) | Check | 0 | description: "Off by default. It will not switch on until the three lines below are filled." |
| `alvoraa_boundary_sheet_ref` | Where the signed sheets are kept | Data | - | A reference such as "HR cabinet 2, NOIDA, folder B". **Never a scan.** `[ASSUMPTION]` pending counsel C6 |
| `alvoraa_boundary_sheet_count` | Number of signed sheets | Int | 0 | |
| `alvoraa_boundary_briefing_on` | Date of the in-person briefing | Date | - | |

**Rule (decision 3) - Company `validate` hook, same wiring as `hooks.py:496-505`:**
- Saving with `enabled = 1` is **refused** unless `sheet_ref` is non-blank after trimming, `sheet_count >= 1`, and `briefing_on` is set and not in the future.
- Message (translatable, exact): **"Boundary Check cannot be switched on yet. Fill in where the signed sheets are kept, how many there are, and the date of the briefing first."**
- A company already switched on cannot be saved with any of the three blank or invalid (same refusal).
- Saving with `enabled = 0` always works.
- Only an HR Manager of **that** company, a System Manager or Administrator may change any of the four (reuse the `_may_change_settings` shape, `held_day.py:144-150`; I read the first 7 lines of it, the HR-Manager-scope tail **not checked**).
- Audit: who and when. **Not checked:** whether Company keeps Version rows (ERPNext is not in this checkout). If it does not, the engineer adds a Property Setter `track_changes = 1` exactly as `org_job_link.py:55-58` does for Job Opening. AC-5 proves the row exists either way.

### 7.2 Alvoraa Notice Acknowledgement (existing) - one field
| fieldname | Label | Type | Options | Mandatory | Why not an existing field |
|---|---|---|---|---|---|
| `boundary_answer` | Boundary Check answer | Select | (blank) Yes / No / Withdrawn | No | no field holds an answer. Insert-only stays: a withdrawal is a **new row** (`alvoraa_notice_acknowledgement.py:29-38` forbids edits) |

The person's current answer = the newest row with a non-blank `boundary_answer`. HR-only read is already set in the DocType (System Manager, HR Manager, HR User read; checked in JSON today). The company-scoped query `field_app_access.py:475-480` already applies.

### 7.3 NEW DocType `Alvoraa Departure Note` (insert-only, server-written, like the acknowledgement)
Needs the **two registrations** (an `en.csv` row and a `subscription.py` class) - memory note "A new DocType needs two registrations". **Not re-verified by me this run.**

| fieldname | Type | Mandatory | Notes |
|---|---|---|---|
| `employee` | Link Employee | yes | |
| `employee_name` | Data | - | fetched |
| `company` | Link Company | yes | for HR scope |
| `shift_day` | Date | yes | via `payroll_rules_apply.shift_day` rule (night shift = the day the shift started) |
| `left_at` | Datetime | yes | the phone's event time |
| `event_uuid` | Data, **unique** | yes | replay key (SEC-3) |
| `is_mock` | Check | - | HR only (SEC-11) |
| `device` | Link Alvoraa Field Device | - | which phone |

Permissions: **read** System Manager, HR Manager, HR User only. No create/write/delete for anyone (server writes with a flag, as `acknowledgement.py:35-37` does). `permission_query_conditions` and `has_permission` copy `field_app_access._scoped_by_employee_company` / `_one_row_by_employee_company` (`:403-429`). **No row for Employee and none for line managers.** Name search (`title_field`) not exposed.
No coordinate field. No dwell, no count of crossings, no trigger source stored (nothing reads them; PRIV-2).

### 7.4 Employee Checkin (existing) - **no new field**
An automatic IN uses existing fields only: `log_type = IN`, `time`, `device_id = "alvoraa-boundary-check"` (new value, not in `PHONE_SOURCES`), `alvoraa_field_device`, and (reuse) `alvoraa_mock_location` (see OQ-4). Latitude, longitude, `alvoraa_gps_accuracy` and `geolocation` stay **empty**.

### 7.5 New code constants
`BOUNDARY_SOURCE = "alvoraa-boundary-check"`; `LATE_EVENT_GRACE_MINUTES = 120` and `SKEW_MINUTES = 5` (`07` OPS-31, **proposals, not measured**). Constants, not settings.

---

## 8. The three server calls (new file `alvoraa_portal/boundary_check.py`)

All three: `@frappe.whitelist(allow_guest=True, methods=["POST"])`, `@_private_request(...)`, `@requires_field_app_plan`, `_never_cache()`, token through `_device_from_token(token, allowed=("Active",))` (`field_checkin.py:309`), `errors.check_app_version()`, leaver refusal, `_refuse_unless_app_phone_is_eligible`, `_refuse_unless_notice_is_current` - the same first lines as `field_checkin` `:645-654`. Rate limits: events 30/hour per phone (OPS-28), the other two 60/hour. **Decision 1 says no new endpoint for the departure answer**: none is added. The three calls here are for config, the event, and the Yes/No/Withdrawn answer.

| Call | In | Out |
|---|---|---|
| `boundary_check_config(token)` | token | `{enabled: false}` or `{enabled: true, geofence_id, workplace: {name, latitude, longitude, radius_m}, window_start, window_end}` - **one workplace, the caller's own branch only**. Also `departure_note: {left_at}` only if the caller's own note applies (odd count). |
| `record_geofence_event(token, event_uuid, event_type, device_timestamp, geofence_id, trigger_source, is_mock)` | exactly six keys, **an extra key is refused with a 400** | `{recorded: true/false, reason}` |
| `boundary_check_answer(token, answer)` | `Yes` / `No` / `Withdrawn` | `{}` |

**Config returns `enabled: false`** when any is true: Company switch off; latest answer is not Yes; person has no branch; Branch has no pin or radius under 100 m (`MIN_RADIUS_M = 100`, `field_checkin.py:139`; **whether Branch enforces 100 on save is not checked**, so the server enforces it here); designation on the field-worker list (`branch_geofence.branch_site` returns None for them, `:53-60`); device is web-joined (`field_checkin.py:1085` unchanged); no shift that day.

**Window** = exactly the punch window the attendance machine already accepts: shift start minus `begin_check_in_before_shift_start_time` to shift end plus `allow_check_out_after_shift_end_time` (`hrms/hrms/hr/doctype/shift_assignment/shift_assignment.py:644-645`, `actual_start` / `actual_end`; fields on Shift Type `shift_type.py:47,50`). **No margin and no cap in our code.** Surbhi, decision 5 (17 Dec): "instead of changing the watching window, we tell them the reason why this big window in their favour." The numbers come from the person's own shift, never hard-coded. Worked example read from DTC's figures in `00-decisions.md` decision 2/5 (240 before, 510 after, shift 10:30-20:30): 6:30 am to 5:00 am. *Why wide:* a narrower watch would leave days where a punch would have counted but the phone was not looking; the wide window keeps phone and machine in step. *What really bounds it:* the watch stops for the rest of the day once Left is sent (decision 2), so on a normal day it ends around 8:35 pm, not 5:00 am (AC-46, AC-85). Counsel C1 now carries the exact screen wording (`00-decisions.md` decision 5; `01e`) and may still narrow it.

**Event checks, in this order, each with a reason code that is counted by `record_outcome`:** auth → company on (`NOT_ENABLED`) → latest answer Yes (`NOT_AGREED`) → six keys exactly (`BAD_PAYLOAD`) → `event_type` in ENTERED/EXITED → `geofence_id` equals the person's branch (`WRONG_PLACE`) → person has a shift that day (`NO_SHIFT`) → no approved Leave Application covers the day (`LEAVE_DAY`, `[ASSUMPTION]`: same stance as `day_state` code "leave", `punch_fix.py:316-321`) → timestamp in window, ≤ window end + 120 min, ≥ receipt - 24 h, ≤ receipt + 5 min (`OUTSIDE_WINDOW`) → no Attendance row for the shift day (`DAY_PROCESSED`, via `punch_fix.day_row` `:291`) → replay.
**ENTERED:** if the person's lock is taken (`for_update` on the Employee row, as `punch_fix`/`held_team` do) and **no Employee Checkin exists for that employee on that shift day**, insert the IN with `frappe.flags.in_boundary_check_write = True` (cleared in `finally`); else return `{recorded: false, reason: "DAY_HAS_PUNCH"}`.
**EXITED:** refused `NO_ARRIVAL` if the day has no counted punch `[ASSUMPTION]`; else insert a note (unique `event_uuid`; a repeat uuid returns success and writes nothing). The **latest** note of the shift day is the one served.
**Nothing else is stored.** No raw event row, no log line with a value.

---

## 9. Permission and visibility matrix

Roles: **E** = Employee (own record). **LM** = line manager (Employee role + direct reports). **HU/HM** = HR User / HR Manager, scoped to their companies (`permitted_companies`). **SM** = System Manager. **Phone** = the enrolled app phone of that person.
C = create, R = read, W = write, D = delete. "-" = none.

| Object / surface | E (own) | LM | HU / HM (own companies) | SM | Phone |
|---|---|---|---|---|---|
| Company: the 4 Boundary fields | - | - (refused on save) | HM of that company: R/W; HU: R | R/W | - |
| `Alvoraa Departure Note` (DocType) | - (no row; sees own note only through the server-built answers) | **-** | R | R | writes via call only |
| Own departure note, in words (field app Home, ESS day sheet) | **R own** | - | R | R | R own |
| Acknowledgement row incl. `boundary_answer` | - | **-** | R | R | writes via call only |
| Automatic IN (Employee Checkin) | R own, labelled "by your phone" | R (reports; same as any punch today) | R | R | - |
| `alvoraa_mock_location` on an IN | R own | **R today, cannot be hidden (OQ-4)** | R | R | - |
| Branch pin to the phone | - | - | R (Branch, as today) | R | **R, own branch only** |
| Held-day manager list (`held_team.held_days`) | - | R, **must carry no note** | - | - | - |
| HR approval card line "Phone note..." | - | - | R | R | - |
| Pilot read-out | - | **-** | aggregate only | R | - |

**Negative cases (stated, and each has an AC):** a line manager must **not** read a note, an answer, who declined, or a mock flag on a note (AC-71, 72, 73). A colleague must not read another worker's note (AC-76). An HR user of company B must not read company A's note or answers (AC-74). A web-joined phone must not receive a pin (AC-21). A phone must never receive another branch's pin (AC-21). Counts of decliners go to HR **aggregate only** (AC-83).
Roles count: 4 roles above; 3 personas from product context; "everyone" is never used as a scope word in this spec.

---

## 10. Acceptance criteria

Every AC says what proves it. "Test" = automated in `alvoraa_portal/tests`; "device" = real phone, cannot run in CI; "doc" = a document someone reads. Navigation is given for every manual step. Desk = the Frappe back-office at `/app`; ESS = the employee portal; App = the Android field app.

### US-1 Company switch
- **AC-1** *Given* a fresh site after migrate, *when* any Company is read, *then* `alvoraa_boundary_check_enabled` is 0 for every Company (count rows where it is not 0: must be 0). Test.
- **AC-2** *Given* Company "X" with `enabled 0` and all three sheet fields empty, *when* an HR Manager of X goes **Desk > Company > X > section "Boundary Check"**, ticks "Boundary Check (automatic morning check-in)" and presses **Save**, *then* the page shows exactly "Boundary Check cannot be switched on yet. Fill in where the signed sheets are kept, how many there are, and the date of the briefing first." and after reload the box is **unticked** (the database value is still 0). Test + manual.
- **AC-3** *Given* reference "HR cabinet 2" and date today but count **0**, *when* saved with the box ticked, *then* the same refusal. Test.
- **AC-4** *Given* reference and count 12 but a briefing date **tomorrow**, *then* the same refusal. Test.
- **AC-5** *Given* reference "HR cabinet 2, NOIDA", count 12, date yesterday, *when* an HR Manager of X saves with the box ticked, *then* the save succeeds, value 1, and a Version row (or the Property-Setter-backed history) names that user and the time. Test.
- **AC-6** *Given* X switched on, *when* HR clears "Where the signed sheets are kept" and saves, *then* the same refusal and the sheet reference is unchanged. Test.
- **AC-7** *Given* X switched on, *when* HR unticks the box and saves, *then* it succeeds with no other condition, even with all three fields blank (through the database). Test.
- **AC-8** *Given* a line manager (Employee role only) or an HR Manager of a **different** company, *when* they try to tick X's box, *then* the save is refused and the value is unchanged. Test.

### US-2 Notice
- **AC-9** *Given* the new release, *then* `field_app_notice.CURRENT_VERSION` is a new version string, the entries `"2026-09-13"` and `"2026-09-22"` are **byte-identical** to before (compare to the saved copy), and `rows_for("2026-09-22")` still returns. Test.
- **AC-10** *Given* the new version, *when* its English rows are read, *then* they equal the prototype's `nc_what, nc_r1b..nc_r6b, nc_agree` exactly (except the "How long" row, AC-13), the phrase "Nothing between punches" is absent, and **none** of "track", "tracking", "ट्रैक" appears in the new version or in any string of this feature. Test (string check on the new version and the feature's strings only; old versions legitimately keep the old words).
- **AC-11** *Given* the new version, *then* every English row has a Hindi row (parity test, feature map G5), **and** a native-Hindi reviewer's name and date are recorded in the pilot checklist before switch-on. Test + doc. **Reviewed by Surbhi Goyal (native Hindi) on 18 Dec 2026 and passed unchanged, recorded in `08-pilot-checklist.md` row 1.6 with the name and the date. The doc half of this AC is satisfied; the EN/HI parity test still has to be written.**
- **AC-12** *Given* an app phone whose latest acknowledgement is `"2026-09-22"`, *when* it calls the status or punch call, *then* the answer is the refusal `NOTICE_CHANGED` carrying the new rows; *when* it calls `acknowledge_notice` with the new version, *then* one new acknowledgement row is written and the next call works. Test.
- **AC-13** *Given* the new version, *when* "How long" is read, *then* it says "Check-in times are kept for 5 years." followed by the tenant's own live photo-retention sentence from `retention_line()` (`field_app_notice.py:124-134`). **Deviation from the prototype's fixed "Photos are kept for the time your company has set." (D-1).** Test.

### US-3 Offer and answer
- **AC-14** *Given* a phone of a worker whose Company switch is **off**, *or* who already has an answer row, *when* the app opens, *then* the Offer screen is not shown and Settings has **no** "Boundary Check" row. *Given* switch on and no answer, *then* the Offer is shown once. Test (config answer) + device.
- **AC-15** *Given* the Offer, "Before the phone asks" and "Partly allowed" screens, *when* measured in a browser at 360 px, *then* the Yes/No (and Continue/Not now, Open settings/Keep) pairs have identical width, height, font size, font weight, background and text colour, are rendered by one component, and **neither has focus or a selected state on arrival**. A DOM test checks one component and one class; a browser measurement (as the designer did) checks the numbers. Test + browser.
- **AC-16** *Given* the Offer, *when* the worker taps "Yes, turn on Boundary Check", *then* one acknowledgement row exists with `boundary_answer = Yes`; *when* they tap "No, I will press Check In", press Back, or close the app, *then* one row with `No` exists, and after two more app launches the Offer is not shown. Test (answer call) + device.
- **AC-17** *Given* the answer call, *when* called with no token, a blocked device, or a leaver's phone, *then* it is refused and no row is written; the 61st call in an hour from one phone is refused with the existing "too many" answer. Test.
- **AC-18** *Given* a worker whose answer is No, *when* the config and status answers are read, *then* they contain no Boundary Check key, and the Home HTML has no text "Boundary Check" (see AC-49). Test.
- **AC-84** *Given* the Offer screen for a worker whose shift today is 10:30-20:30 with 240 before / 510 after, *then* it shows the heading "What your phone does" with "It checks one thing: are you inside the workplace boundary?" and "Today it can check from 6:30 am to 5:00 am." (hours from the Shift Type), and the heading **"It stops as soon as you leave"** with "Once your phone says you left, it stops checking for the rest of the day." *And given* the Shift Type is changed to 60/60, *then* the hours read "9:30 am to 9:30 pm" (not hard-coded). **Per decision 14 the block "Why the hours are so wide - this is for you" and "If anything goes wrong" are NOT on the screen: they are in the briefing script `01f-briefing-script.md`** (counsel has been asked, `01e` 1b, whether the explanation must be on the screen). The two lines counsel added (decision 13) appear in the notice or offer copy: "We do not see or save where you go outside work" and "You can say no and use the normal punch or attendance machine instead - saying no will not cut your pay." Test + browser. Deviation D-4.

### US-4 Permission step
- **AC-19** *Given* any phone, *when* the app runs, *then* the OS background-location request is **never** made before "Yes, turn on Boundary Check" was pressed, and never on a phone whose company switch is off. Test (app-level test, OPS-47) - must be seen failing once with the request moved earlier.
- **AC-20** *Given* the three outcomes, *then* each shows its exact prototype words and a way to Home: "Boundary Check is on" + "Go to Home" (granted); "Boundary Check cannot work yet" + "Open phone settings" / "Keep using Check In" + "Check In works exactly as before." (partly allowed); "Boundary Check is off" + one button, and the permission is requested **once** (refused: no retry nag). Device.

### US-5 Config and event calls
- **AC-21** *Given* an app phone of a worker with Yes, a branch pin, radius 150, a shift today, *when* config is called, *then* the answer keys are exactly `enabled, geofence_id, workplace{name, latitude, longitude, radius_m}, window_start, window_end` (+ `departure_note` only when it applies), only the **caller's own branch**, and the response header is `Cache-Control: no-store`. *And* a web-joined device's `field_status` answer is **byte-identical** to before this slice. Test.
- **AC-22** *Given* each of: no branch; Branch with no pin; radius 80; designation on the field-worker list; Company switch off; no shift today, *when* config is called, *then* `enabled: false` and no coordinates. Test, six cases.
- **AC-23** *Given* the worker's `Employee.branch` is changed to Branch B, *when* config is next called, *then* it carries B's pin and a new `geofence_id`, and an event carrying the old `geofence_id` is refused `WRONG_PLACE`. Test.
- **AC-24** *Given* an event with exactly the six keys, *then* it is accepted; *given* the same plus `latitude`, or any seventh key, *or* with one key missing, *then* a 400, `BAD_PAYLOAD`, and the row counts of Employee Checkin and Departure Note are unchanged. Test - the "plus latitude" case must be seen refused.
- **AC-25** *Given* no token, a wrong token, a blocked device, or a leaver, *then* refused; *given* a forced exception inside the handler, *then* the Error Log row holds none of the six payload values; *then* the response has `Cache-Control: no-store`. Test.
- **AC-26** *Given* 30 events in an hour from one phone, *when* the 31st arrives, *then* it is refused with the existing "too many" answer and counted. Test.
- **AC-27** *Given* a shift 10:30-20:30 whose Shift Type has 240 minutes before and 510 after (window 06:30 to 05:00 next day, read from the Shift Type, not typed into the test), *then* an event stamped 06:29 is refused `OUTSIDE_WINDOW`, 06:31 is accepted; 05:00 next day accepted, and 06:59 next day (window end + 119) accepted, 07:01 refused; stamped 25 h before receipt refused; stamped 6 minutes after receipt refused, 4 minutes accepted. *And given* the same test with the Shift Type changed to 60 before and 60 after, the boundaries move to 09:30 and 21:30 with no code change (proves nothing is hard-coded). Test, one case each side of each boundary.
- **AC-28** *Given* the same `event_uuid` posted twice (ENTERED) and twice (EXITED), *then* both calls return success and there is exactly one IN and exactly one note. Test.
- **AC-29** *(merged into AC-23.)*
- **AC-30** *Given* Company switch off, *or* worker's latest answer No/Withdrawn, *when* an event arrives, *then* refused `NOT_ENABLED` / `NOT_AGREED`, nothing written. Test.
- **AC-31** *Given* a holiday or weekly-off day with no shift, *then* refused `NO_SHIFT`. Test.
- **AC-32** *Given* an approved Leave Application (full or half day) covering the day, *then* refused `LEAVE_DAY`, nothing written. Test. **`[ASSUMPTION]` for half-day** - OQ-10.

### US-6 Automatic IN
- **AC-33** *Given* HR Settings "Allow Geolocation Tracking" **on**, a shift day with **no** Employee Checkin for the worker, *when* an ENTERED for 10:21 is accepted, *then* exactly one Employee Checkin exists: `log_type = IN`, `time = 10:21`, `device_id = "alvoraa-boundary-check"`, `alvoraa_field_device` set, and `latitude`, `longitude`, `alvoraa_gps_accuracy`, `geolocation` all **empty**; and **no other row** was created in any table (new-row count = 1). Test. *The test site must have tracking on, or the test passes for the wrong reason (01c §12).*
- **AC-34** *Given* a day that already has a machine punch (or a manual one), *when* ENTERED is sent, *then* no Employee Checkin is added and the answer says `DAY_HAS_PUNCH`. Test.
- **AC-35** *Given* the bypass is narrow: *when* a doc identical to the automatic IN is inserted **without** the flag, *then* it is still refused with "Latitude and longitude values are required for checking in."; *and* a pressed phone punch with no coordinates is still refused as today. Test.
- **AC-36** *Given* the release, *then* `frappe.get_hooks("override_doctype_class")["Employee Checkin"]` is still exactly `["alvoraa_portal.overrides.employee_checkin.AlvoraEmployeeCheckin"]` (existing test `test_punch_fix_location_alv475.py:81-83` passes unchanged), and `frappe.flags.in_boundary_check_write` is False after a call, **also when the insert throws**. Test.
- **AC-37** *Given* the automatic IN document, *then* `branch_geofence._measured(doc)` is False and `check_phone_punch` does not throw. Test.
- **AC-38** *Given* a day that already has an Attendance row, *when* ENTERED arrives, *then* `DAY_PROCESSED`, no Employee Checkin added, the Attendance row's status, `in_time` and `working_hours` unchanged, and on a **rehearsal copy of a processed month** the count of Held days before and after is equal (`REHEARSAL.md`). Test + rehearsal.
- **AC-39** *Given* `is_mock = true`, *then* the IN is written exactly as for `false` plus `alvoraa_mock_location = 1`; no refusal, no hold, no pay change. Test (SEC-11).
- **AC-40** *Given* two ENTERED calls with different uuids at the same moment for the same worker, *then* exactly one IN exists. Test (concurrency: employee row lock).
- **AC-41** *Given* a 22:00-06:00 shift and ENTERED at 21:40, *then* the IN's shift day is the date the shift **starts**; an EXITED at 02:00 attaches its note to that same shift day. Test.
- **AC-42** *(pinning test, not blocked, not expected to change; decision 16)* *Given* a reader-site sequence: automatic IN 10:21, a machine scan 10:25, a machine scan 20:35, *when* the day is processed, *then* the engine returns **three** distinct punches (the fold is 2 minutes, `payroll_rules.py:136`) and the day is **Held**. **That is correct and deliberate.** It is why the pilot excludes sites with a reader; the fold is not widened because it exists for double-reads. If this test is ever changed to make the day not Held, treat it as a decision to reopen 4a, not a bug fix. Test.

### US-7 Arm only in the window (device)
- **AC-43** *Given* a phone with Yes and "Allow all the time" and the 10:30-20:30 shift above (window 06:30 to 05:00), *when* the OS's registered-fence list is read (adb, as 01c §12 SEC-9b) at 06:00 and at 05:30 next day, *then* it is **empty**; at 07:00 it holds one fence. Device, recorded in the pilot sheet.
- **AC-44** *Given* a phone rebooted at 10:00 inside its window, *then* the fence is registered again within the window (RECEIVE_BOOT_COMPLETED). Device.
- **AC-45** *Given* a phone that stopped for the day yesterday, *then* the fence is armed again at the next day's window start. Device.

### US-8 Stop
- **AC-46** *Given* the phone sent EXITED and the server accepted it, *when* the worker walks back in, *then* no ENTERED is sent that day (events for that person-day in the pilot data: at most 1 ENTERED + 1 EXITED). Device. Server side, `[ASSUMPTION]`: an event arriving after an accepted EXITED for the same shift day is refused `ALREADY_LEFT`. Test.
- **AC-47** *Given* the Company switch is unticked, *or* the device is blocked, *or* the employee is no longer Active (`block_devices_for_leaver`, `field_checkin.py:1228`), *when* config is called, *then* `enabled: false`; and an event from that phone is refused. Test.
- **AC-48** *Given* that answer, *when* the app next contacts the server, *then* it unregisters its fence and stops the receiver; the delay from the untick to unregistration is recorded. **The NFR target is 15 minutes with no deploy (`nfr-budget.md`, via OPS-34). The phone refreshes config at app open and at each window start `[ASSUMPTION]`, so a phone that stays closed is a known gap longer than 15 minutes. It is stated, not hidden.** Device.
- **AC-85** *("stops as soon as you leave", testable on its own)* *Given* the 10:30-20:30 shift above and a phone that sent EXITED at 20:35, *then* (device) the OS fence list is **empty** from 20:36 to the next day's window start 06:30, not until 05:00; (server) a later ENTERED or EXITED for that person and shift day is refused `ALREADY_LEFT` and writes nothing; (device) the day's events for that person are at most one ENTERED and one EXITED; (device) the next day's fence is armed again at 06:30. Device + test. Accepted cost (decision 2): a worker who steps out and returns is not re-detected that day.

### US-9 Home (words are the prototype's)
- **AC-49** *Given* a worker whose answer is No, *then* Home renders with **no** element containing "Boundary Check", "by your phone" or "Auto check-in" (DOM text search = 0 matches), same as today's Home. Test + device.
- **AC-50** *Given* On and waiting, *then* Home shows "Not checked in yet today", "Your phone will check you in when you reach work." and "Boundary Check is on today, {start} to {end}." with start and end equal to the config window in 12-hour form. Test.
- **AC-51** *Given* an accepted automatic IN at 10:21, *then* Home shows "Checked in · by your phone", "10:21 am", "Your phone noticed you reach work. Not right? Tell HR." (text, not a button), the list row "10:21 am · Check In · by your phone", and the Check Out button. Test.
- **AC-52** *Given* the window has passed with no event, *then* Home says "Your phone has not marked you in yet." / "Boundary Check did not notice you arrive. Press Check In." *Given* answer Yes but permission "only while using", *then* the amber card "Auto check-in is off. Your phone allows location only while the app is open." + "Fix in phone settings" + "Press Check In as usual." is shown; it is **never** shown to a worker whose answer is No. Test + device.
- **AC-53** *Given* every state above, *when* the worker presses Check In, *then* a normal pressed punch is saved exactly as before (latitude/longitude present, `device_id = "alvoraa-field-app"`) and the branch radius rule still applies. Test. (Counsel: the fallback is a legal requirement.)

### US-10 Departure note
- **AC-54** *Given* a day with one counted punch (the automatic IN) and an EXITED at 16:20 accepted, *then* one note exists, **no** Employee Checkin was added, and the Attendance status, `in_time`, `working_hours` and the held flag are **identical** to the same day without any note (compare the two rows field by field). *Given* the day then runs through the held-day job with the worker doing nothing, *then* it is still Held and unchanged. Test. **This is the heart of the slice; changing it is a Blocker (01c PRIV-11).**
- **AC-55** *Given* the worker (or HR) later adds an OUT so the day has an even number of counted punches, *then* config/day sheet/HR card no longer serve the note. Test.
- **AC-56** *Given* two notes for one shift day, *then* only the one with the latest `left_at` is served. Test.
- **AC-57** *Given* a day with no counted punch, *when* EXITED arrives, *then* `NO_ARRIVAL`, nothing stored. Test.
- **AC-58** *Given* the note card, *then* it never contains "left early", has no red/warning style class, and no rupee sign; words exactly "Your phone noticed you left at about 4:20 pm" + "This is only a note. It does not change your pay. If you finished work then and did not scan out, HR will check the time with you." + "Still working? Ignore this. Check Out when you finish." and **no button** (Option A). Test.
- **AC-86** *(retention, decision 12)* *Given* a daily job `alvoraa_portal.boundary_check.purge_unconfirmed_notes` (wired beside `purge_old_checkin_photos`, `hooks.py:743`), seeded notes: (a) shift day 400 days ago, no approved Attendance Request for that employee and day; (b) shift day 400 days ago **with** an approved request that day (confirmed); (c) shift day 300 days ago, unconfirmed; (d) like (a) but one Employee Checkin of that day has `alvoraa_legal_hold`, *when* the job runs, *then* only (a) is deleted; (b), (c), (d) remain; the job returns a count (1) and writes it to the log; the Employee Checkin and Attendance rows are untouched. A second run deletes nothing. **"Confirmed" means an approved punch-fix request on that day (the worker's or HR's) — Surbhi, 18 Dec 2026, decision 18. No longer an assumption.** Test.
- **AC-87** *(counsel's condition, decision 13: "log who edits what and why" - **NOT CURRENTLY MET**)* *Given* a day fixed from a note, *when* HR user B approves it, *then* one record answers, a year later: who raised the time, who approved or declined, when, the reason the worker gave, and **the approver's own reason**, plus the old and new time. What exists today: `owner`, `reason`, `explanation` on the request (`attendance_correction.py:1225`) and Frappe Version rows; **not verified: that the approver's reason survives.** The test reads those fields for one approved and one declined request and **is expected to fail** on any missing item until the gap is closed; the missing items become build work. Test (currently red by design).

### US-11 Worker fixes from the note
- **AC-59** *Given* a worker **without** a portal login, *then* the field-app Home card is words only; no server call is made by tapping it (network capture: zero requests). Device/Test.
- **AC-60** *Given* a worker with a login, *when* they go **ESS > My attendance > the held day (amber row) > "Add missing time"**, *then* the card "Your phone noticed you left at about 4:20 pm. This is only a note. It does not cut your pay. It is not a scan." appears on the existing panel, the sheet opens showing **4:20 PM** (the note's time, to the nearest minute the sheet offers `[UNVERIFIED: the sheet's minute step]`), the chip **"Forgot to scan"** selected, and the line "Filled in from your phone's note. Change it if it is wrong." plus the existing "You left at 4:20 PM. It will be your OUT.". Test + browser.
- **AC-61** *Given* that sheet, *when* the worker closes it without pressing "Send to HR", *then* no Attendance Request exists; *when* they press "Send to HR", *then* one request exists in state Waiting with `alvoraa_missing_time = 16:20` and reason `Forgot to Punch Out` (`punch_fix.py:806-810`), and the day shows "Waiting for HR". Test.
- **AC-62** *Given* a day with a real OUT, *then* the card is absent. Test.

### US-12 HR
- **AC-63** *Given* an open request for a day that has a note, *when* an HR user opens the approval card in ESS (the page that calls `acPfDecide`, `portal.js:7567`; **exact menu path `[UNVERIFIED - engineer to confirm]`**), *then* the card shows one extra line: "Phone note: left at about 4:20 pm. It is a note, not a scan." (**Deviation from `hr_src`, D-2.**) *When* a non-HR user opens the same request, *then* the line is absent from the response. Test.
- **AC-64** *Given* a Held day with a note and no open request, *when* HR opens the existing held-day surface `[UNVERIFIED which one; see 15]`, *then* the row reads "Phone note, no reply from the worker" / "The phone noted a leaving at about 4:20 pm on 17 Dec. The day has one scan and stays on hold. Nothing was cut." and, if `is_mock`, "Check: the phone said it used a test location." plus "HR only. Managers do not see this note." Test.
- **AC-65** *Given* HR user A files the time for a worker with no login (**Desk > Attendance Request > New**, fields Employee, From Date, To Date, Missing Time, Reason "Forgot to Punch Out"), *when* A presses Approve, *then* it is refused with "You raised this request, so someone else decides it."; *when* HR user B approves, *then* the Attendance row shows the corrected `in_time`/`out_time`/status and the day is not Held. Test (`attendance_correction.py:1946-1948`).
- **AC-66** *Given* a note nobody answers for 10 days, *then* no Employee Checkin, Attendance Request or Salary-related row was created by the system. Test (time-travel).
- **AC-67** *Given* HR user of company B, *then* A's note is not listed (see AC-74). *(Merged.)*

### US-13 Off switch and records
- **AC-68** *Given* Boundary Check is On, *when* the worker goes **App > Settings > Boundary Check (row with a switch)** and taps it once, *then* there is **no confirmation**, the snackbar says "Boundary Check is off. Check In works as before." with "Turn on", one acknowledgement row `Withdrawn` exists, config returns `enabled: false`, and an event now returns `NOT_AGREED`. Test + device.
- **AC-69** *Given* the worker opens **App > Settings > Privacy > What this app records**, *then* the Boundary Check row reads "On. Your phone has sent: Entered 10:21 am." and the day list shows "10:21 am · Check In · by your phone"; a decliner's list shows no Boundary Check row. Test.
- **AC-70** *Given* the worker answered No earlier, *when* they turn the Settings switch on, *then* the Offer screen is shown (not a silent on). Device.

### US-14 Must-not
- **AC-71** *Given* a line manager with a seeded note on **one of their own direct reports** (so empty can only mean denied), *when* they list `Alvoraa Departure Note` through the API and open it by name, *then* the list is empty and the open is `PermissionError`; HR user of the same company gets the row. Test.
- **AC-72** *Given* the same note, *when* the manager calls `held_team.held_days`, *then* no key or text from the note appears in any row. Test (assert the exact key set of `_shaped`).
- **AC-73** *Given* an acknowledgement row with `boundary_answer`, *then* a line manager (and an Employee) get zero rows / `PermissionError`. Test.
- **AC-74** *Given* HR user of company B, *then* company A's notes and answers are not listed and not openable. Test.
- **AC-75** *Given* the surfaces enumerated in 01c PRIV-9, *then* none returns the note to a manager: Desk list, Report view, direct URL, `get_list`, `held_team.held_days`, team attendance screens (they read Attendance, which has no note field), Data Export of the DocType. Test per surface, and a code review that the diff adds no read of the DocType outside the four named files.
- **AC-76** *Given* worker A and worker B, *when* A calls the day sheet or config, *then* only A's own note is returned. Test.

### US-15 Evening list
- **AC-77** *Given* seeded days of three shapes (IN today no OUT at shift end + 45 min; an event refused `OUTSIDE_WINDOW`; an event refused `DAY_PROCESSED`), *then* the saved query returns the first shape as rows and the daily count of the other two by reason (counted by `housekeeping.record_outcome`). Where HR looks: the existing report list `[UNVERIFIED]`. Test.

### US-16 CI gates
- **AC-78** *Given* `check_app.mjs`, *then* `ALLOWED_PERMISSIONS` equals exactly the seven in `01c` §6 each with a comment naming slice 184; *given* a throwaway manifest with `ACCESS_MEDIA_LOCATION`, *then* the build fails (**seen failing once**). CI.
- **AC-79** *Given* a throwaway change adding `latitude` to the event call, *then* CI fails (seen failing). *Given* the real code, the captured payload keys are exactly `event_uuid, event_type, device_timestamp, geofence_id, trigger_source, is_mock`. CI.
- **AC-80** *Given* the built release APK, *then* its **merged** manifest holds only the allowed permissions (OPS-45), and exactly one new location library is on the dependency allow-list, versions pinned (OPS-48). CI.
- **AC-81** *(is AC-19's test, placed in CI.)*

### US-17 Pilot read-outs
- **AC-82** *Given* seeded person-days, *then* the read-only query returns M1 (share of Boundary-Check-on person-days with no automatic and no manual IN), M2 per phone brand with "not enough data" for groups under 10 phones, never a pass. Test on seeded data.
- **AC-83** *Given* decliners at the pilot site and a held-day baseline measured **before** switch-on, *then* the fairness read-out shows decliners' held-day rate before and after, **aggregate, no names**, and the stop rule is written beside it: stop if decliners' rate is higher after than before (brief §16 item 5). Test + pilot report.

**Total: 87 acceptance criteria** (AC-29, AC-67, AC-81 are merged pointers kept so numbering matches the table above; **84 are standalone**; AC-84, 85 added after decision 5; AC-86, 87 after decisions 12-13).

---

## 11. Edge cases that bite (each tied to an AC or an open item)

| Case | Rule | Where |
|---|---|---|
| Mid-day joiner / re-hired | Needs an Active employee, an app phone, a current answer and a shift. A re-hire's old answer row is still the latest: **the worker is asked again?** Not decided - OQ-11 (recommend: treat as new, ask again) | OQ-11 |
| Leaver | config empty, events refused | AC-47 |
| Branch transfer mid-month | config reads the current branch each time | AC-23 |
| Back-dated / offline phone | queued up to 120 min, then dropped on the phone; server refuses older | AC-27 |
| Processed day | refused | AC-38 |
| Holiday / weekly off / no shift | refused | AC-31 |
| Leave day (full or half) | refused | AC-32, OQ-10 |
| Night shift | shift day = day the shift starts | AC-41 |
| Two phones, one person | memory: "one phone, one person". The same person's two phones: the second ENTERED finds a punch and is ignored | AC-34 |
| Duplicate / replayed event | uuid and day rule | AC-28 |
| Concurrent ENTERED and machine scan | employee row lock; the later finds a punch | AC-40 |
| Cancelled / amended Attendance Request | existing 087 behaviour; the note stays served until the day has an even count | AC-55 |
| Employee with no manager | not relevant: no manager sees anything | - |
| Circular reporting lines | not relevant | - |
| Holiday lists by region | the existing shift lookup decides "no shift" | AC-31 |
| DST | India has none; times stored as site time; **not checked** for a client abroad | - |
| Bulk import | no import path: the DocType has no create permission | AC-71 |
| Confirm switch on (counsel's 087 condition) | a request filed for a worker without a login waits for a confirm they cannot give, and stalls silently. **Checked in code 18 Dec 2026:** `punch_fix.confirms_are_on()` (`punch_fix.py:134`) is the only reader; `_own_the_confirm_fields` (`punch_fix.py:675`) is the only writer, and it exempts a **manager's add-only** request but **not an HR-filed one**. An unknown or empty company answers no (`punch_fix.py:155`); a missing column answers yes, deliberately. So the risk is **real but dormant** — dormant only because of ALV-661 (`confirm-switch-stays-off`: never on anywhere, her decision). Mitigation: checklist row 4.6 asserts the switch is off at the pilot company | OQ-7 (closed) |
| Phone clock wrong | event time outside window or skew refused; a modified build can lie (R1) | AC-27, OQ-5 |

---

## 12. Non-functional (numbers from `nfr-budget.md` via `07` §3; **I did not re-read nfr-budget.md in full**)

| Item | Number |
|---|---|
| Volume | pilot 10-15 phones; at scale 2,000-8,000 events/day per 1,000 people, ~1 request/s at a gate burst (OPS-29, estimate) |
| Response time | p95 under 500 ms for all three calls (OPS-29). Event call: 1 read for the person lock, 1 for day punches, 1 insert. Worst case: a day with many punches - bounded by the employee's own rows on one day (indexed by `employee`). |
| Rate limit | 30 events/hour/phone (`field_checkin.py:627` pattern), 60/hour for config and answer |
| Queue | **none**. No background job, no new worker (OPS-29) |
| List page size | no new list view; the DocType list is HR-only, default 20 |
| Retention | automatic IN: 5 years (counsel 24 Nov, `01d` §4). Note: lives and dies with its day, 5 years, **counsel C4 open**. Acknowledgement rows: insert-only, kept (existing rule) |
| Personal / sensitive | IN and note: personal. Answer: personal and politically sensitive. Sheet: **sensitive on paper, held by the employer, not by Alvoraa** (`[ASSUMPTION]`, OQ-3) |
| Phone | battery under 5% a day extra (brief §16 kill criterion, `[ASSUMPTION]`, measured OPS-42) |
| Rollback | untick the box; config goes empty; phones unregister at next contact (AC-48). 15-minute target is a known gap for closed phones |
| Backups | ordinary rows in the existing backup (OPS-38); restore must be proven once during the pilot |

## 13. Migration and backfill

- **Existing tenants:** four new Company fields (all default off/blank), one new DocType, one new Select field on the acknowledgement, a new notice version. **Nothing is switched on anywhere. No data is created, defaulted or recomputed.**
- **Visible on day one at every tenant:** the new notice version makes every app phone re-read the notice once (warning 4). If Surbhi picks the per-company version (OQ-2) this goes away at higher cost.
- **Rehearse `bench migrate` on a copy** of DTC (CLAUDE.md §2; the new custom-field creation and DocType). Not run by me.
- **Rollback:** untick the box (nothing else needed for behaviour). The fields, DocType and rows can stay; the code path is inert while the box is off. Removing the new notice version is **not** a rollback: old versions are kept, and workers who agreed to the new one stay agreed.
- **Coordinates already stored from pressed phone punches:** **no migration, no purge, no assumption** (decision 4, OQ-12). Nothing in this slice touches them.

## 14. Messages and notifications

No email, no push, no SMS (email is muted bench-wide; DTC logins have no mailbox; the repo has no push service). Everything is on-screen words, all taken from the prototype (`prototype-v1/index.html`, dictionary `T.en`). Server refusal words (translatable, nothing in them can leak a value):

| When | Words |
|---|---|
| Company switch refused | "Boundary Check cannot be switched on yet. Fill in where the signed sheets are kept, how many there are, and the date of the briefing first." |
| Non-HR changes the Company fields | "Only an HR Manager of this company or a System Manager can change the Boundary Check settings." (new, in the style of `held_day.py:122`) |
| Raiser approves own request | existing: "You raised this request, so someone else decides it." |
| Event refused | no words on screen: the phone shows nothing for a background event. A code is counted (`NOT_ENABLED`, `NOT_AGREED`, `BAD_PAYLOAD`, `WRONG_PLACE`, `NO_SHIFT`, `LEAVE_DAY`, `OUTSIDE_WINDOW`, `DAY_PROCESSED`, `NO_ARRIVAL`, `ALREADY_LEFT`) |
| Snackbar on off | "Boundary Check is off. Check In works as before." + "Turn on" |

**Never leaked:** no message, code or error carries a coordinate, an accuracy, or a name. The word "tracking" appears in no string of this feature (AC-10).

## 15. Localisation and accessibility

- Every string is `_()` (server) or goes through the app's translation. `alvoraa_portal/translations/en.csv` and `hi.csv` exist; **how the field app loads its Hindi is not checked** `[UNVERIFIED]`. EN/HI parity test (AC-11). The prototype's Hindi was **native-reviewed on 18 Dec 2026 and passed unchanged**, and is **read aloud at the briefing** (`01f-briefing-script.md`).
- Times in the worker's 12-hour style as the prototype ("10:21 am"); dates "Wednesday, 17 December". Currency: none shown (never a rupee figure on the note).
- Tap targets 48 px or more, 16 px body, words beside every icon, colour never the only signal (designer measured at 360 px, both languages, light and dark; **200% text not checked**, `01b` §7). Frontline worker on a low-end Android: the app is the field app, not the portal; a worker with no login sees words only.
- **HR held-day surface:** the existing HR surface that lists held days is **not identified** by me. Manager's list is `held_team.py` (`portal.js:17930`) and must stay note-free. HR's equivalent `[UNVERIFIED - engineer to confirm]`.

## 16. Audit and traceability of data

| Question a year later | Answer comes from |
|---|---|
| Who switched this company on, when, against which sheets? | Company Version row + the three sheet fields (AC-5) |
| Which words did the worker read, which answer did they give, when? | acknowledgement rows (insert-only, existing) |
| Where did this IN come from? | `device_id = "alvoraa-boundary-check"`, `alvoraa_field_device`, row `creation` |
| What did the phone say, and who acted on it? | note row; the Attendance Request's owner, approver and times (existing) |
| Who read a note? | **Not logged.** Decided against in `01c` §14 (a log nobody reads is not a control). Surbhi may overrule |

---

## 17. Compliance-impact sub-analysis (I am not a lawyer; I flag, I do not rule)

### 17.1 Data touched
| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Automatic IN (time, source, device) | internal-personal (`sensitive` in the class list: pay-bearing) | Attendance and wages | employer's notice + consent, **never the sole basis** (counsel 17 Dec); fallback mandatory | **Yes** - an IN the person did not press. Needed because the outcome (no held day without remembering) is impossible without it |
| Departure note | personal | a prompt for a person to review | as above | Yes. Without it HR cannot see why a day is short |
| Boundary answer (Yes / No / Withdrawn) | personal, politically sensitive | lawfulness of the processing | consent record | Yes. Required by counsel |
| Company sheet reference, count, date | internal | proof the briefing happened | - | Yes. Required by decision 3. **Not a scan, not a thumbprint** |
| Branch pin to the phone | internal (a business address) | arms the fence | - | No new collection; **new disclosure to the phone** (PRIV-6 amended) |
| Latitude, longitude, accuracy, `geolocation` for this feature | - | **none collected** | - | **No** |

### 17.2 Obligations engaged
| Obligation | Source | What the slice does | Feature that does it |
|---|---|---|---|
| Notice, local language | DPDP s.5 (baseline); counsel §1 | new version, EN + HI, briefing in person | US-2; AC-9..13 |
| Consent free, withdrawable | DPDP s.6; counsel §2 | fallback always works; one-tap off; No costs nothing | US-3, US-13; AC-16, 53, 68 |
| Purpose limitation, minimisation | DPDP s.6(1) | zero coordinates; no use for duration/punctuality | AC-24, 33; PRIV-2 (code review, not a test) |
| Processor/fiduciary | counsel §3 | employer issues notice, holds sheets, reports breach | PRIV-14 - a **document** check before the pilot |
| Wages not cut by a machine | Code on Wages s.18 (baseline); counsel §5 | note is never a punch | AC-54 |
| Breach clocks 6 h / 72 h | baseline §3; counsel 17 Dec | drill before pilot day 1 | SEC-12 (not an AC; a drill, listed in 18) |
| Retention | counsel 24 Nov: 5 years | IN kept 5 years; unconfirmed note 1 year (decision 12) | 13, AC-86 |
Checked `compliance-feature-map.md` rows A5, A6, A7, G5 by grep: the consent/notice registry (A7), purge engine (A6) and breach drill (A5) are **named there; not re-specified here**. I did not read the whole map.

### 17.3 Visibility delta
Before: no one saw a "phone noticed you left" note; managers saw punches. After: **HR and the worker** see the note; **no manager does** (AC-71..75). A manager still sees an automatic IN as any punch (AC row in 9). **Cannot be hidden from a manager: the mock flag on an automatic IN (OQ-4).** Negative cases are in section 9.

### 17.4 Decision automation
The system writes an **IN** with no human decision. It never writes an OUT, never holds or releases pay differently, never ranks. A person (HR, second HR user) acts on every note. The worker is told in words, sees what was recorded, and contests through "Not right? Tell HR" (words) or the existing "Add missing time". **If the system decided, the spec would be wrong.** The one place a machine's word becomes a pay-bearing record is the IN, and it is unreviewed by a person. That is why the trust trade (01e §3, R1) needs Surbhi's and counsel's acceptance **before the pilot** (OQ-5).

### 17.5 Retention and deletion
IN: 5 years (existing engine). Note: unconfirmed 1 year, confirmed 5 years (decision 12). Answers: kept (insert-only). Sheets: the employer's. On an erasure request, decision-bearing records (the IN, anything that fed a paid day) survive. **One daily purge for unconfirmed notes after 1 year** (G19, AC-86).

### 17.6 ⚠ Open compliance questions
| Question | Who decides | Blocks |
|---|---|---|
| C1 full punch window (decision 5 keeps it wide; carries the exact screen wording) | counsel via Surbhi | nothing in the build; may narrow later |
| C2 existing staff vs new joiners; may we ask again after a No | counsel | switch-on rule; OQ-11 |
| C3 is the trust trade sound | counsel + Surbhi (R1) | pilot switch-on |
| C4 retention of a note | answered by decision 12 | - |
| C5 / decision 4 coordinates already stored (option B) | counsel, Surbhi, the client | nothing in this slice |
| C6 who holds the sheets; may Alvoraa hold a scan | counsel + client | sheet fields' meaning (OQ-3) |
| PRIV-6 amendment heard by counsel (OPS-22) | Surbhi | pilot switch-on, not build |

### 17.7 AI features
None. Nothing in this slice uses AI. The prohibitions list (AI-set ratings, face/voice inference, passive behavioural monitoring, surveillance dressed as transparency) is **not triggered**: the phone answers one yes/no per direction, in shift hours, with the worker's agreement, and no manager can see it.

---

## 18. Open questions (owner, and what each blocks) and assumptions

| # | Question | My recommendation | Owner | Blocks |
|---|---|---|---|---|
| ~~OQ-1~~ | **CLOSED by Surbhi, decision 5, 17 Dec 2026:** the window stays wide, exactly the punch window; the screens explain why. Counsel C1 now carries the exact offer wording and may still narrow it. Not a build blocker. | - | Surbhi (done); counsel C1 | nothing |
| **OQ-2** | Notice: one global new version (recommended) vs per-company (touches 8 call sites, 8 test files). If global, `what_changed` should not say "We added Boundary Check" at companies without it | Global; soften one sentence (deviation D-3) | Surbhi | AC-10 |
| **OQ-3** | "Recorded" at Company level (ref + count + date) vs per person. Company level cannot stop one sheet unlocking 500 people | Company level for the pilot; add "Yes answers may not exceed sheets recorded" only if Surbhi asks (one comparison) | Surbhi | US-1 |
| **OQ-4** | Mock flag on an automatic IN is visible to a manager (existing field) | Accept for the pilot, record as accepted risk | Surbhi, security | PRIV-9 mock clause |
| **OQ-5** | Trust trade R1 | Needs counsel C3 | Surbhi, counsel | pilot switch-on |
| ~~OQ-6~~ | **CLOSED for the pilot by Surbhi, decision 16, 18 Dec 2026** (also row 4.2 of `08-pilot-checklist.md`): cohort = staff with no reader where they start; fold unchanged. **Re-opens automatically when a site with a reader joins: see section 4a.** | - | Surbhi (done) | nothing for the pilot |
| ~~**OQ-7**~~ **CLOSED 18 Dec 2026** | A second HR user must approve; and the "confirm" switch for a no-login worker | **Surbhi: "two HR users confirmed at the pilot site."** Confirm switch checked in code — dormant under ALV-661; checklist row 4.6 asserts it is off at the pilot company | Surbhi, 18 Dec 2026 | AC-65, checklist 4.3 + 4.6 |
| ~~OQ-8~~ | **Answered by Surbhi, decision 12:** unconfirmed note 1 year; confirmed becomes an attendance record, 5 years. Purge job in scope. Counsel C4 is answered by this. | - | - | - |
| **OQ-9** | `trigger_source` values are undefined anywhere I read. I validate it as a short text and **do not store it** | engineer proposes 2-3 values | engineer | AC-24 |
| **OQ-10** | Half-day leave: refuse the event (as `day_state` blocks "leave") | refuse | Surbhi | AC-32 |
| **OQ-11** | Re-hire / new joiner: ask again? | ask again; counsel C2 | counsel | switch-on rule |
| **OQ-12** | Decision 4 (coordinates already stored) is **not decided**; no AC assumes an answer | goes to counsel as option B | counsel, Surbhi, client | nothing here |
| OQ-13 | OPS-1, 2, 22, 25, 35, 36: release route, signing key, `mobile-pilot` environment (404 on 17 Dec per `07` §3), manifest entries | signed APK for pilot | Surbhi | the phone build and pilot, not server work |

**Deviations from the approved prototype that need her yes (parity rule):**
- **D-1** "How long" row: fixed 5-year sentence + the live photo-retention sentence, not "Photos are kept for the time your company has set." (AC-13).
- **D-2** HR card line: "Phone note: left at about 4:20 pm. It is a note, not a scan." instead of "The time came from the worker's phone note..." (AC-63). Saves a new field.
- **D-3** one sentence in the notice change box, only if OQ-2 is answered "global".
- **D-4** the offer screen's "What your phone does" block is replaced by Surbhi's approved three-heading wording (AC-84).
- The prototype's Option B button is **not built**, per decision 1.

**Assumptions:** `[ASSUMPTION]` (a) sheets are held by the employer; (b) the IN's time is the phone's event time, not server now (the pressed-punch rule, `field_checkin.py:652`, uses server time; an offline phone would otherwise write a wrong morning time); (c) no arrival means no note; (d) config refreshes at app open and each window start; (e) the minute step of the existing fix sheet is 5 `[UNVERIFIED]`.

## 19. Traceability

**Source key:** B = brief; P = prototype screen; S = `01c` SEC; V = `01c` PRIV; O = `07` OPS; D = `00-decisions.md`; Sc = brief §6 persona scenario.
Status: **covered** (an AC proves it) · **open** (an OQ holds it, no AC assumes an answer) · **doc** (a document or drill proves it, not code) · **not adopted** (with the decision recorded).

### 19.1 Decisions and brief lines
| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| D-1 | Words only, HR adds time, no new endpoint | US-11, 12 | AC-59, 61, 65 | covered |
| D-2 | Phone stops for the day | US-8 | AC-46 | covered (device + server `[ASSUMPTION]`) |
| D-3 | Setting refuses until sheets recorded | US-1 | AC-2..8 | covered |
| D-4 | Stored coordinates to counsel (option B) | - | none (by design) | open OQ-12 |
| D "Settled by code" | fix reason chip "Forgot to scan", record "Forgot to Punch Out" | US-11 | AC-60, 61 | covered |
| D "Settled by code" | coordinate-free punch via the existing override | US-6 | AC-33, 35, 36 | covered |
| D-5 | Window stays wide; reason on the offer screen; stops once Left sent | US-3, 5, 7, 8 | AC-27, 43, 84, 85 | covered |
| D open | who holds sheets; OPS-22, 25, 1, 2, 35, 36; C1-C6 | - | - | open OQ-3, OQ-13, 17.6 |
| B §3 IN 1 | per-Company switch, off by default | US-1 | AC-1 | covered |
| B §3 IN 2 | window with overtime | US-5, 7 | AC-21, 27, 43, 84 | covered (wide window, decision 5) |
| B §3 IN 3 | only Entered/Exited + time | US-5 | AC-24, 79 | covered |
| B §3 IN 4 | IN only if day empty | US-6 | AC-34 | covered |
| B §3 IN 5 | Exited never a punch; latest kept; dropped if real OUT | US-10 | AC-54, 55, 56 | covered |
| B §3 IN 6 | review via existing screen, pre-filled | US-11 | AC-60, 61 | covered |
| B §3 IN 7 | Check In never goes away | US-9 | AC-53 | covered |
| B §3 IN 8 | notice, briefing, sheet, way back | US-1, 2, 13 | AC-2, 9..13, 68 | covered / **doc** (briefing is human) |
| B §3 IN 9 | pilot, signed APK | US-17 | AC-82, 83 | covered; route open OQ-13 |
| B §3 OUT list (9 lines) | auto OUT, manager view, break detection, photo proof, iOS, periodic checks, overtime prompts, who-is-ready, Play Store | - | none built | not adopted (brief's own list, approved "build this") |
| B §5 | Kano proxy, kit | - | - | not a build item |
| B §10 | success measures (4) | US-17 | AC-82, 83 (M1, M2, fairness); acceptance of notes rate: **gap - no AC** | **gap G-1** |
| B §13 | flowchart open questions 1-4 | | OQ-3; no-reply = AC-66; reminder = none (recommend none) | covered / open |
| B §14, §16 kill criteria 1-6 | | US-17 | 1: OQ-5; 2,3: AC-82; 4: OPS-42 (device); 5: AC-83; 6: no AC (a decision) | covered / **gap G-2: criterion 4 battery has no AC, only a device sheet** |
| B §8 WOW | "Your morning scan happened by itself - 10:21 am. Yesterday was not held." | US-9 | AC-51 covers the first line; **the second sentence "Yesterday was not held" is not in the prototype's Home and has no AC** | **gap G-3 (decision: drop or build?)** |
| B open Q 1..8 | | | 1 OQ-11; 2 OQ-3; 3 DocType (done); 4 AC-47, 48; 5 AC-22; 6 OQ-13; 7 not built (client); 8 OQ-8 | covered / open |
| B "Decisions 1-6" | | | 1 AC-54; 2 AC-56; 3 OQ-5; 4 OQ-12; 5 F4 (late/green mark) **not decided: an automatic IN is a plain IN; no code treats it differently, no AC** | **gap G-4** |

### 19.2 Prototype screens (21)
| Screen | Story | AC | Status |
|---|---|---|---|
| notice | US-2 | AC-9..13 | covered |
| offer | US-3 | AC-14, 15, 16 | covered |
| perm | US-4 | AC-19 | covered |
| sys (phone's own screen) | US-4 | AC-20 | device |
| granted / partial / refused | US-4 | AC-20 | covered (device) |
| h_off | US-9 | AC-49 | covered |
| h_wait | US-9 | AC-50 | covered |
| h_auto | US-9 | AC-51 | covered |
| h_silent | US-9 | AC-52 | covered |
| h_part | US-9 | AC-52 | covered |
| h_left | US-10, 11 | AC-58, 59 | covered (Option A: no button) |
| settings | US-13 | AC-68, 70 | covered |
| records | US-13 | AC-69 | covered |
| e_list | US-11 | AC-60 | covered |
| e_day | US-11 | AC-60 | covered |
| e_fix | US-11 | AC-60, 61 | covered |
| e_sent | US-11 | AC-61 ("Waiting for HR", "Take it back" is existing) | covered |
| hr_a | US-12 | AC-63 | covered with **D-2** |
| hr_b | US-12 | AC-64 | covered; button "Add the time myself" opens the existing flow `[UNVERIFIED]` |
| Review bar: language, theme | US-2 | AC-11 | covered (Hindi parity) |
| Review bar: Option B | - | none | **not adopted - Surbhi's decision 1** |

### 19.3 SEC (14)
| ID | AC | Status |
|---|---|---|
| SEC-1 | AC-24 | covered |
| SEC-2 | AC-25, 26, 17 | covered |
| SEC-3 | AC-28 | covered |
| SEC-4 | AC-27 | covered |
| SEC-5 | AC-38 | covered |
| SEC-6 | AC-33, 37 | covered |
| SEC-7 | AC-33, 35, 36 | covered |
| SEC-8 | AC-21, 22 | covered |
| SEC-9 | AC-47 (unit), AC-48 (device) | **partial until seen on a phone** |
| SEC-10 | AC-78, 79, 80 | covered |
| SEC-11 | AC-39 + mock line AC-64 | covered; manager-hidden clause **open OQ-4** |
| SEC-12 | the drill (one hour, 20 simulated people, against 6 h) | **doc** - not an AC; listed |
| SEC-13 | AC-77 | covered |
| SEC-14 | AC-1, 5 | covered |

### 19.4 PRIV (14)
| ID | AC | Status |
|---|---|---|
| PRIV-1 | AC-24, 33, 79 | covered |
| PRIV-2 | code review (no reader aggregates events into duration or count) | **review, not a test** (01c says so) |
| PRIV-3 | AC-33 (new-row count 1); note retention | covered; note retention AC-86 (decision 12) |
| PRIV-4 | AC-9..13 | covered |
| PRIV-5 | AC-16, 68 | covered; thumbprint scan question open C6 |
| PRIV-6 (amended) | AC-21, 22 | covered; counsel hearing OQ-13 |
| PRIV-7 | AC-18, 49, 83 | covered |
| PRIV-8 (amended) | AC-27, 43 | covered (wide window, decision 5; counsel C1 may narrow) |
| PRIV-9 | AC-71..76 | covered; mock flag OQ-4 |
| PRIV-10 | AC-25 | covered |
| PRIV-11 | AC-54, 66 | covered |
| PRIV-12 | AC-51, 69 + labels in "My Attendance" ESS row (`e_in`) = AC-60 | covered; **HR's own view label: AC-63 shows the note only, the "by your phone" label on HR's day view has no AC** | **gap G-5** |
| PRIV-13 | review: no new coordinate field, no new route beyond the three | **review** |
| PRIV-14 | DPA clause, notice version, `check_app.mjs` all name slice 184 and the same date | **doc** |

### 19.5 OPS (27)
| ID | AC | Status |
|---|---|---|
| OPS-1, 2 | none | open OQ-13 (Surbhi) |
| OPS-22 | AC-21, 22 | covered; amendment waits for her word |
| OPS-25 | AC-43..45 | **open**: mechanism and manifest entries undecided |
| OPS-28 | AC-26 | covered |
| OPS-29 | AC-26 + p95 in 12; timed burst on dev is a command for Surbhi to approve | covered / not run |
| OPS-30 | AC-28 | covered |
| OPS-31 | AC-27 | covered (numbers are proposals) |
| OPS-32 | AC-38 | covered |
| OPS-33 | AC-21, 25 (`proxy_cache` grep in CI nginx gate: **no AC, gap G-6**) | partial |
| OPS-34 | AC-47, 48 | covered; device part partial |
| OPS-35, 36 | none | open OQ-13 |
| OPS-37 | AC-25, 79 | covered |
| OPS-38 | restore proof in pilot | **doc** |
| OPS-39 | none | open OQ-12 |
| OPS-40, 41 | AC-82 | covered |
| OPS-42 | device sheet | **doc** (gap G-2) |
| OPS-43 | AC-77 | covered |
| OPS-44 | AC-78 | covered |
| OPS-45 | AC-80 | covered |
| OPS-46 | AC-79 | covered |
| OPS-47 | AC-19 | covered |
| OPS-48 | AC-80 | covered |
| OPS-49 | rollout + `MIN_APP_VERSION` cannot force a pilot build: **a fact to tell Surbhi, no AC** | doc |
| OPS-50 | AC-77 | covered |

### 19.6 Persona scenarios (brief §6)
**Cross-functional impact**
| Scenario | AC | Status |
|---|---|---|
| Phone IN and machine IN 4 min apart: three punches | AC-34 (machine first), AC-42 (phone first) | **closed by decision 16 for the pilot cohort; live at reader sites (4a)** |
| Held-day count falls at the pilot | AC-82 | covered |
| Offline phone sends an event for a processed day | AC-27, 38 | covered |
| `Exited` shown as "early exit" in reports / late-green marks | AC-54 (no punch, no attendance change). **Decision F4 (which clock decides late/early for an automatic time) is not made; no code treats it specially: gap G-4** | open |
| Branch transfer | AC-23 | covered |
| Leaver, phone must stop watching | AC-47, 48 | covered (device) |
| Half-day leave with an Entered | AC-32 | covered; OQ-10 |
| ESS day shows automatic vs pressed | AC-51, 60 | covered |
| Retention of Exited notes | AC-86 (1 year unconfirmed, decision 12) | covered |
**Persona usage bias**
| Scenario | AC | Status |
|---|---|---|
| Cheap shared phone kills the app | AC-52, 53, 82 | covered |
| Never opens the app; HR must see the note | AC-63, 64 | covered |
| Android 11 "Allow all the time" is hard | AC-20; supervisor-assisted setup is a **rollout step, not code** | doc |
| Hindi-first, low literacy: spoken notice | AC-11 (native review + read aloud) | doc |
| Manager tries to use exits | AC-71, 72, 75 | covered |
| HR switches everything on at once | AC-2..8 | covered |
| CXO sees the held-day number fall | AC-82 | covered |
| Overtime tea break after real OUT | AC-55 | covered |
**Persona psychology**
| Scenario | AC | Status |
|---|---|---|
| "Is the company watching me?" - word "tracking" | AC-10 | covered |
| "A yes in front of the supervisor" - HR/neutral person runs it; nobody below HR sees who said no | AC-73, 83 (aggregate only); **who runs the briefing** is OQ-3/doc | covered / doc |
| Decliners' fairness check | AC-83 | covered |
| Who pays for battery and data | none | open (client; brief OQ 7) |
| "What did the thumbprint sign?" short sheet, read aloud | none (paper) | doc |
| Note makes worker feel accused: "Please check", no red, no rupee | AC-58 | covered |
| Friend carries phone to sign someone in; `is_mock` only a flag | AC-39 | covered; photo proof **not adopted** (brief OUT list) |
| Avoiders stay fine | AC-49, 53 | covered |
| Honest yes/no: undo, plain words, nothing visible changes for a decliner | AC-68, 49 | covered |

### 19.7 Gaps (stated, not hidden)
- **G-1** brief §10 "suggestion acceptance rate" (accepted / edited / ignored) has no AC. Recommend drop: it needs a field to remember what happened to each note. Surbhi to confirm.
- **G-2** battery kill criterion (OPS-42): a device sheet, no AC.
- **G-3** WOW line "Yesterday was not held" is not in the prototype Home. Surbhi to decide: drop the sentence or add it to Home.
- **G-4** F4: how an automatic IN is treated by late/green marks. **Not decided anywhere**. Today an automatic IN is a normal IN and would earn marks like any. Needs her answer before the pilot reads marks.
- **G-5** "by your phone" label on HR's own day view (PRIV-12) has no AC yet.
- **G-6** CI nginx `proxy_cache` check (OPS-33) has no AC.

## 20. Definition of Ready - check

| Box | Result |
|---|---|
| Brief approved, design agreed | **Yes** (`00-decisions.md`, 17 Dec) |
| 01c and 07 §1-3 written | Yes |
| Gap analysis done against the source | Yes (section 3). **ERPNext Company not in this checkout, so its own tracking of changes is not checked** |
| Epic and stories, INVEST, sized, must-not stories | Yes: 17 stories, 52 points |
| Every story has Given/When/Then with an oracle | Yes: 87 numbered (84 standalone) |
| **Traceability complete** | **No: 6 gaps (G-1..G-6) and open items held by open questions (OQ-11, 12, 13, OPS-1/2/25/35/36/39).** Each is named; none is silent |
| Permission matrix with negatives | Yes |
| State diagram | Yes (section 5), each state maps to an AC |
| Edge cases | Yes |
| NFR numbers | Yes, mostly `07`'s **estimates**; `nfr-budget.md` not re-read in full |
| Migration | Yes ("nothing switched on"; rehearse migrate) |
| Compliance sub-analysis | Yes (section 17) |
| Nothing prohibited | Yes (17.7) |
| Open questions have owners; none blocks day one of **server** work | **Yes for server and ESS work.** OQ-13 and counsel C3 block the **pilot and the phone build**, not the first day of work |

**Verdict: Definition of Ready passes for the server and ESS side. It does NOT pass for the phone build and the pilot** until OPS-25 (arming mechanism and manifest entries), OPS-1/35/36 (release route and key) are answered (OQ-6 is closed by decision 16 for the reader-free pilot cohort only), and AC-87 (audit log) is built. Say so plainly rather than hand the phone team a soft spec.

## 21. Subtract pass
I deleted from my own draft: a per-person sheet table; a "channel" value on the acknowledgement; a `event_uuid` column on Employee Checkin; a raw event table and its purge job; a note purge job; a per-company notice version; an origin field on Attendance Request; a note-read log; a new HR screen; a "yes answers may not exceed sheets" rule (left as an offer in OQ-3); a stored `trigger_source`. I kept nothing that does not trace to a decision, SEC, PRIV or OPS line. **The three calls, one DocType, four Company fields and one Select field are the minimum I could find that meet decisions 1-3, counsel's rules and PRIV-9.**
