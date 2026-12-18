---
slice: 184-geofence-auto-attendance
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-17
status: requirements for the business analyst
risk_tier: 1
---

# 184 — Security and privacy requirements: Boundary Check

**Recommendation only. Surbhi decides. No code was written, nothing was pushed, nothing
was run on any bench, container, dev site or production.**

The spine of this document is counsel's answer of 17 Dec 2026
(`01d-counsel-answer.md`), including the "boundary check, not tracking" refinement at
the end of that file. Every requirement below points back to a line in it, to the
compliance baseline, or to a named law.

**Label key** — *Verified in code* (file and line read today) · *Inference* ·
`[ASSUMPTION]` · **not checked** · **Worry** (a concern I cannot yet write as
"this actor, in this state, calling this path, sees this data") · **Obligation**.

---

## 0 · Bottom line, bad news first

1. **A coordinate-free punch is refused by Frappe HR today.** *Verified in code:*
   `hrms/hrms/hr/doctype/employee_checkin/employee_checkin.py:122-127` — when HR
   Settings `allow_geolocation_tracking` is on, `validate` throws *"Latitude and
   longitude values are required for checking in."* for any Employee Checkin with no
   latitude and no longitude. Counsel's rule says the automatic mark carries **no
   coordinates**. So on exactly the kind of site that wants this feature — one with
   location tracking on, which is also the switch `branch_geofence.py` needs — the
   automatic IN cannot be saved at all unless the build resolves this. This is
   **SEC-7**, and it is the single thing most likely to turn into a quiet bypass
   (`ignore_permissions`, a `flags.ignore_validate`, or a fake coordinate) if nobody
   names it first.
2. **Three places store a coordinate per phone punch today, not one.**
   `latitude`, `longitude` (standard fields, written at `field_checkin.py:678-679`)
   **and** `geolocation`, a GeoJSON point built from them
   (`hrms/hrms/hr/utils.py:1004-1023`, called from `employee_checkin.py:89`). Any
   answer to the "what about the coordinates we already hold" question must clear all
   three. §11.
3. **Consent that stops the slice being lawful is not a code problem.** Counsel is
   explicit: consent is not free if declining costs pay (`01d` §2). The whole legal
   weight of this feature rests on the manual Check In still working and on nobody
   being visibly worse off for saying no. That is PRIV-7, and it is the requirement I
   would refuse to soften for a release date.

**The three hardest to meet** are SEC-7 (above), PRIV-1 (zero coordinates, proven on
the wire and in the row, not only in the payload definition) and PRIV-7 (fallback with
no pay loss, proven with a real number from the pilot rather than asserted).

---

## 1 · What I read, and what I could not check

Checkout `/Users/mac/hr-app`, branch `dev`. **not checked:** how far this checkout is
behind `origin/dev` — I did not run `git rev-list --left-right --count dev...origin/dev`,
and other sessions share this folder.

*Verified in code / read today:*

| File | Lines | What it told me |
|---|---|---|
| `docs/slices/184-geofence-auto-attendance/01d-counsel-answer.md` | all 164 | binding rules |
| `…/01e-counsel-followup.md` | all | the three questions not yet answered |
| `…/01-product-brief.md`, `…/01b-ux-design.md`, `…/prototype-v1/index.html` | all | approved scope and exact words |
| `…/07-devops-inputs.md` | §1 and §2 (lines 1-396). **§3 does not exist yet** — headings are §1 and §2 only | OPS-19 to OPS-27 |
| `alvoraa_portal/alvoraa_portal/field_app_notice.py` | 43, 56, 79 | `CURRENT_VERSION = "2026-09-22"`; the promise "Nothing between punches. You are not tracked while you work." appears in **both** notice versions |
| `…/field_checkin.py` | 131, 139, 143-165, 191-209, 625-700, 787-810, 1070-1091, 1125-1155 | `DUPLICATE_WINDOW_SECONDS = 60`; `MIN_RADIUS_M = 100`; `_private_request` strips personal fields from logs and never lets an exception leave; `_workplace()` (line 798) returns **name and radius only**; coordinates go out only at lines 1085-1091, inside `if device.join_method not in device_rules.APP_JOIN_METHODS` (web-joined devices); phone punches write `device_id = "alvoraa-field-app"`, `latitude`, `longitude`, `alvoraa_gps_accuracy`, `alvoraa_mock_location`, `alvoraa_field_device` |
| `…/branch_geofence.py` | 31, 34-36, 39, 91-146 | `PHONE_SOURCES = ("alvoraa-field-app", "web-portal")`; master switch `HR Settings.allow_geolocation_tracking`; `_measured()` decides by **who files it**, not the device name; `check_phone_punch` returns early when the punch has no position |
| `…/field_app_access.py` | 416, 475-500 | `Alvoraa Notice Acknowledgement` is scoped by the reader's **company**, not branch; a photo-view access log already exists |
| `…/doctype/alvoraa_notice_acknowledgement/alvoraa_notice_acknowledgement.json` | all fields | a working notice registry: `employee`, `device`, `notice_version`, `acknowledged_at`, `language` (`en`/`hi`/`Not recorded`), `channel` (`App`/`Web check-in page`/`Backfill`), `app_version`. All read-only. Read permission: System Manager, HR Manager, HR User |
| `mobile/field-app/scripts/check_app.mjs` | 26-41, 180-181 | `ALLOWED_PERMISSIONS` holds five entries and no background location; the comment itself demands a reviewed change |
| `hrms/hrms/hr/doctype/employee_checkin/employee_checkin.py` | 54-60, 88-89, 122-127 | the coordinate requirement in §0.1, and `validate_active_employee` runs first |
| `hrms/hrms/hr/doctype/shift_type/shift_type.py` | 50, 118, 127-128 | the punch window fields are `begin_check_in_before_shift_start_time` and `allow_check_out_after_shift_end_time` |
| `.claude/context/security-compliance-baseline.md` | §2, §3 | DPDP and CERT-In obligations, with their verification dates |
| `.claude/context/compliance-feature-map.md` | rows A5, A6, A7, G1, G5 | the shared controls this slice leans on |

**I could not check, and would need the stated access:**

- **The DTC coordinate counts (91 and 55 distinct positions).** They are counsel's
  figures, read on `dtc.alvoraa.co`, which is production. I will not probe production
  (CLAUDE.md §3). To verify them I would need the same query run by whoever holds dev
  or a restored copy. **not checked.**
- Whether `allow_geolocation_tracking` is on for any live tenant, and which branches
  have a pin and a radius. Needs a dev-site read. **not checked.**
- Any device behaviour: no phone, no running portal, no app build. Everything about
  Android here comes from DevOps §2 and counsel, not from a device. **not checked.**
- Whether `mobile-pilot` has protection rules, and the gzip/brotli question in
  DevOps §2. **not checked** (DevOps owns both).

---

## 2 · Threat model in four lines

1. **Who would want this, and what is the cheapest way to get it?** Not an outsider. A
   line supervisor who wants to know when his guard stepped out, and an over-scoped HR
   user with report rights. The cheapest route is not an attack at all — it is a report
   column or a list view that quietly carries the departure note or the consent answer
   to a manager. Second cheapest: the worker's own phone, rooted or a modified build,
   sending a false `Entered` for a friend.
2. **Blast radius of one mistake.** One person for a false `Entered`. **One branch** for
   a leaked departure-note list. **Everyone at a company** for a widened config answer
   or a notice that does not reach the people it binds. Not cross-tenant: the data is
   per-site. The worst realistic outcome is not a leak at all — it is a worker's day
   going unpaid because a control failed closed in the wrong place.
3. **What does this make possible that was impossible before?** A phone watches a
   boundary while the app is closed. That is new collection on a personal device, and
   it reverses a promise already accepted by every enrolled employee
   (`field_app_notice.py:56,79`). It also creates a new record type — "your phone
   thinks you left" — that has never existed.
4. **How would we find out?** Today: we would not. There is no evening "IN with no OUT"
   list (DevOps §1 OPS-13, not built), and the phone's own misses are silent by
   design. **Detection is the gap, not prevention.** SEC-13 and §12 address it.

---

## 3 · Data inventory

New or changed data only. Sensitivity classes follow slice 013's: Public · Internal ·
Personal · Sensitive.

| Field / object | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| `event_type` (`ENTERED`/`EXITED`) + `device_timestamp` + `event_uuid` + `geofence_id` + `trigger_source` + `is_mock` — the whole payload (`01d` refinement) | **Personal** | Boundary check for attendance only | the event itself: dropped once it has become a punch or a note, or once its window + 2 h has passed (DevOps OPS-24) | nobody as a raw event; only its result |
| An **automatic IN** on Employee Checkin (time, `log_type`, source marker, `is_mock`) | **Personal** | Attendance and wages | **5 years** — counsel 24 Nov 2026, restated `01d` §4 | Employee (own), HR Manager, HR User, System Manager. Manager sees it as a punch, as today |
| A **departure note** ("your phone noticed you left at about 16:20") | **Personal** | A prompt for a person to review. **Never a punch, never a pay input** (`01d` §5) | ⚠ **open — counsel.** Fail-closed default: 5 years with the day it belongs to, purged with it | Employee (own) and HR only. **Never the manager** (`01b` §7) |
| **Consent answer** to the Boundary Check offer (Yes / No / no answer), version, language, channel, timestamp | **Personal**, and politically sensitive | Lawfulness of the processing | 5 years after it stops applying `[ASSUMPTION]`, ⚠ counsel | HR only, and the employee's own. **Never the line manager or supervisor** |
| **Signed / thumb-printed acknowledgment sheet** (paper) | **Sensitive** (a thumbprint is biometric material) | Proof of the briefing | ⚠ **open — who holds it is not settled** (`01d` "still open") | the employer. Alvoraa should hold **a reference, not the sheet** — PRIV-5 |
| Branch pin + radius + window, sent to the phone | **Internal** (a business address, not a person) | Arming the fence | on the phone only while enrolled; cleared on block, sign-out or empty config | the enrolled phone of a person assigned to that branch |
| Raw GPS coordinates | — | **NONE. Never collected, never sent, never stored** (`01d` refinement rule 1) | n/a | nobody |
| Pilot measurements (phone brand, Android version, Play services yes/no, battery delta, fence error codes) | **Internal** | Deciding whether the feature works | pilot + 1 year `[ASSUMPTION]` | Engineering |

**What this slice must never collect:** latitude, longitude, accuracy, altitude, speed,
bearing, a dwell time, a count of crossings, Wi-Fi SSID or BSSID, cell id, a geofence
list for any branch other than the person's own, or any position for anybody who did
not opt in. Added to slice 013's existing never-collect list
(`013/01c:130-132`).

---

## 4 · Access intent — including who must NOT see what

The analyst builds the permission matrix from this table. Where the answer is "the
existing control", I name it so no new layer is built.

| Surface | Employee (self) | Line manager | HR User / HR Manager | System Manager | Mechanism |
|---|---|---|---|---|---|
| Automatic IN punch | **Yes**, labelled "by your phone" | Yes, as any punch (unchanged) | Yes | Yes | existing Employee Checkin permissions |
| Departure note | **Yes** | **NO — must not** | Yes | Yes | new; needs its own permission query, not a comment |
| Consent answer (Yes/No) | **Yes**, own | **NO — must not** | Yes | Yes | reuse `Alvoraa Notice Acknowledgement` + its existing company-scoped query (`field_app_access.py:475-480`) |
| Who declined, by name | — | **NO** | Yes | Yes | same |
| Decliner counts / held-day split by consent | — | **NO** | **Aggregate only** | Yes | report-level; never a name list to a supervisor |
| Branch pin and radius | only inside the phone's own fence registration | — | Yes (Branch record, as today) | Yes | `field_checkin.py:798` keeps it out of the app answer; PRIV-6 amendment adds the narrow new path |
| `is_mock` flag | — | **NO** | Yes | Yes | new field on the mark |
| Any coordinate for this feature | nobody | nobody | nobody | nobody | PRIV-1 |

**The one that will be got wrong:** the departure note. It lives on a day, and every
existing day surface a manager can already open is a candidate leak. The analyst must
enumerate those surfaces, not assume.

---

## 5 · Obligations engaged

| Obligation | Source, and the date I last verified it | What it forces here |
|---|---|---|
| **Notice** — clear, itemised, in a language the person reads | DPDP Act 2023 s.5 / Rules 2025; baseline §2, verified 23 Nov 2026 | PRIV-4: a new notice version, in Hindi as well as English, re-acknowledged |
| **Consent must be free, specific, informed, withdrawable as easily as given** | DPDP s.6; baseline §2; counsel `01d` §2, 17 Dec 2026 | PRIV-5, PRIV-7 |
| **Purpose limitation** | DPDP s.6(1); baseline §2 | PRIV-2 |
| **Data minimisation** | DPDP s.6(1); baseline §2 | PRIV-1 — the strongest form: not collected at all |
| **Storage limitation / erasure** | DPDP s.8(7); baseline §2 | PRIV-3 |
| **Alvoraa is the processor; the employer is the fiduciary and reports a breach** | counsel `01d` §3, 17 Dec 2026; and counsel 17 Dec on wrong numbers (memory note `counsel-wrong-number-breach-dec17`) | PRIV-14 |
| **Breach clocks: CERT-In 6 hours from awareness; DPDP 72 hours to the Board** | baseline §3 (CERT-In verified 24 Aug 2026 — **115 days old, stale**). I re-checked the 6-hour rule on 17 Dec 2026 against secondary legal summaries (Linklaters, Hunton Andrews Kurth, Nishith Desai): the 28 Apr 2022 directions, effective 27 June 2022, still carry the 6-hour reporting duty. **I could not confirm whether they have since been amended** — that needs CERT-In's own site or counsel. ⚠ | SEC-12; the drill in §12 |
| **Reasonable security safeguards** | DPDP s.8(5); baseline §5 (OWASP ASVS adopted) | SEC-2, SEC-3, SEC-8 |
| **Code on Wages 2019** — only listed deductions, and a worker's wages are not cut by a machine's guess | baseline §1, verified 4 Dec 2026; counsel `01d` §5 | PRIV-11 |
| Play Store background-location policy | **not a legal question** (`01d` "still open"); DevOps owns it | out of scope here |

**Not engaged:** GDPR (no EU workers in scope — *Inference* from product-context; say so
on a questionnaire rather than leaving it blank). EU AI Act: no automated decision about
a person is made here, because the departure note is always reviewed by a human
(PRIV-11). Children's data: not applicable.

---

## 6 · The collision with slice 013 — exactly what happens to each

Counsel required a recorded amendment, not a quiet edit (`01d` lines 64-76). These are
the three, written so the analyst can copy them into the spec.

### PRIV-6 (013) — "Stop sending workplace coordinates to the phone"

*Verified in code:* it is true today. `_workplace()` returns `{name, radius_m}` only
(`field_checkin.py:798-801`); coordinates leave only for a **web-joined** device at
`field_checkin.py:1085-1091`.

**Amendment, for Surbhi's signature:** PRIV-6 becomes —

> *The app phone receives the coordinates of **one** workplace: the branch assigned to
> that phone's own employee. Never a list, never another person's branch, never a
> coordinate about a person. Sent only on a device-authenticated call over HTTPS, with
> `Cache-Control: no-store`, never on a guest or public page and never in a log line.
> Held in the app's private storage and handed straight to the fence; cleared on
> block, sign-out, or an empty config answer. The existing web-join behaviour at
> `field_checkin.py:1085` is unchanged.*

⚠ **DECISION 3 (Surbhi): and must counsel hear it?** My recommendation: **yes, tell
counsel, in one paragraph, and do not wait for a reply to start building.** The pin is a
business address, not a person's position, so the amendment is defensible on its own
(*Inference*, agreeing with DevOps §3) — but counsel asked for each 013 change to be
recorded, and a one-line mention in Surbhi's existing open thread (`01e`) costs nothing.
It does **not** block the build; it blocks the pilot switch-on.

### PRIV-8 (013) — "Location only at the moment of a punch"

**Amendment:**

> *Location is read only inside the person's own shift punch window — the shift's
> `begin_check_in_before_shift_start_time` before the start and
> `allow_check_out_after_shift_end_time` after the end
> (`hrms/.../shift_type.py:118,128`) — and only as an Inside/Outside test on the phone
> that emits `Entered` or `Exited`. Outside that window the fence is not registered.
> No position, at any time, reaches Alvoraa.*

⚠ **Not yet approved by counsel.** `01e` §1 asks whether the full punch window is
acceptable; DTC's night shift gives a ~23-hour window, which no honest reading of
"shift window only" (`01d` §4) covers. **Fail-closed default until counsel answers:
rostered shift plus 60 minutes either side.** That is narrower than the product needs
and will miss some overtime; I would rather miss an `Exited` than watch a guard at
3 a.m. on a basis counsel has not given.

### SEC-20 (013) — the CI permission allow-list

*Verified in code:* `check_app.mjs:28-34` holds exactly five permissions; line 180-181
fails the build on anything else, naming SEC-20.

**The new list must be, and must be no longer than:**

```
android.permission.INTERNET
android.permission.ACCESS_NETWORK_STATE
android.permission.CAMERA
android.permission.ACCESS_FINE_LOCATION
android.permission.ACCESS_COARSE_LOCATION
android.permission.ACCESS_BACKGROUND_LOCATION   ← new, slice 184
android.permission.RECEIVE_BOOT_COMPLETED        ← new, slice 184 (fences do not survive a reboot)
```

`FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_LOCATION`, `SCHEDULE_EXACT_ALARM`,
`USE_EXACT_ALARM`, `POST_NOTIFICATIONS`, `WAKE_LOCK` and any storage, media, phone-state
or contacts permission stay **out** until an engineer names which one the armed/disarmed
timer actually needs and Surbhi approves it (⚠ DECISION 4). The gate's value is that
each entry was argued for once.

**And the gate must gain a job, because the old one is being weakened.** SEC-10: CI must
also fail if the app's boundary-check code can send a coordinate at all — a check that
no call to the new event endpoint carries `latitude`, `longitude`, `accuracy`, `coords`,
`altitude`, `speed` or `heading`. That replaces the protection SEC-20 is giving up.

---

## 7 · Abuse cases

Each is written as *this actor, in this state, calling this path, sees or causes this*.

| # | Actor and path | What goes wrong | Requirement |
|---|---|---|---|
| A1 | **A supervisor** opens an employee's attendance day in Desk or a report that lists the departure note | He learns his guard stepped out at 16:20 — surveillance by report column | PRIV-9 |
| A2 | **A supervisor** asks HR who said no, or reads it off a list view | A "no" becomes visible, so no consent at that site was free | PRIV-7, PRIV-9 |
| A3 | **A worker's friend** carries the worker's phone past the gate | A false `Entered`; the day is marked present | SEC-6, SEC-11 — flagged, never penalised automatically; the real OUT still has to exist |
| A4 | **A worker with a rooted phone or a modified build** sends `ENTERED` from home | Same, and `is_mock` does not catch a modified build (`01d` §B) | SEC-11 + accepted residual risk R1 |
| A5 | **A departing employee** keeps an enrolled phone after their last day | A fence keeps watching, and a punch keeps arriving | SEC-9 — `validate_active_employee` (`employee_checkin.py:55`) and `block_devices_for_leaver` both apply; the phone must also clear its fence on the next contact |
| A6 | **Anyone on the internet** calls the event endpoint with a guessed device id | A punch for someone else | SEC-2 — device secret via `_device_from_token`, Active only; rate limited |
| A7 | **The same phone** resends a queued event after a signal returns, twice | Two punches, odd count, the day is held — the feature causes the harm it was built to remove | SEC-3, SEC-4, SEC-5 |
| A8 | **HR** switches the company on before any sheet is signed | Processing with no lawful basis, at scale | PRIV-5 + ⚠ decision 6 below |
| A9 | **An engineer** debugging a failed event reads an Error Log row | A coordinate or a device secret in a log. *Verified in code:* `_private_request` (`field_checkin.py:191-209`) already strips named fields and swallows the exception — the new endpoint must use it | SEC-2, PRIV-10 |
| A10 | **A worker who declined** opens the app | A nag, a banner, or an amber card that marks him out | PRIV-7; `01b` §5.4 already designs this correctly |
| A11 | **Payroll** runs a month where a departure note exists and nobody answered | A silent 4.5% pay drop, the exact failure counsel forbade | PRIV-11 |

**Worries** — real, but I cannot yet name the actor, state and path:

- *W1.* An automatic IN at 10:21 and a machine IN at 10:25 could make three punches on a
  day and so hold it. The brief's "only if the day has no punch" closes the common case;
  I do not know what the 60-second duplicate guard (`DUPLICATE_WINDOW_SECONDS = 60`)
  does across the two doors. Needs the analyst and the engineer, not me.
- *W2.* A phone that holds a branch pin is a small map of a client's sites. One phone,
  one pin, so the exposure is tiny — but a lost phone keeps it until it next calls home,
  and DevOps marked that delay **not checked**.
- *W3.* Pilot battery measurement reads whole-phone drain (DevOps OPS-20). I have not
  checked whether `adb dumpsys batterystats` output could carry location. It should be
  treated as if it can.

---

## 8 · SEC requirements

Every one is testable. "Test" says who runs it and what must fail.

**SEC-1 · The event payload has six fields and no more.** `record_geofence_event`
accepts exactly `event_uuid`, `event_type` (`ENTERED`/`EXITED`), `device_timestamp`,
`geofence_id`, `trigger_source`, `is_mock` (`01d` refinement, "What this changes in the
build"). Any other field, above all a coordinate, is **refused**, not ignored — a
refusal makes a mistaken client visible. *Test (unit):* post the payload plus
`latitude` → 400 and nothing written; post the six → accepted.

**SEC-2 · The endpoint is device-authenticated, rate-limited, and leaks nothing to a
log.** It sits behind `_device_from_token(token, allowed=("Active",))`
(`field_checkin.py:309`), carries `@_private_request(...)` and `_never_cache()` as the
existing doors do (`field_checkin.py:191-209`), and is rate-limited per phone as
`field_checkin` is (`@_limited(PHONE_KEY, "token", limit=60)`, line 1027). *Test
(unit):* no token → refused; a blocked or inactive device → refused; force an exception
inside the handler and assert the Error Log row holds **no** request values; assert the
response carries `Cache-Control: no-store`.

**SEC-3 · A resent event writes nothing.** `event_uuid` is a unique key on whatever
record the event produces. A replay returns success and creates no second row. *Test
(unit):* post the same `event_uuid` twice → one row, two 200s.

**SEC-4 · An event outside that day's punch window is refused.** The server checks the
claimed `device_timestamp` against the person's own shift window for that day
(`begin_check_in_before_shift_start_time` … `allow_check_out_after_shift_end_time`), and
refuses outside it. This is the server-side half of PRIV-8: the phone promises not to
watch, the server proves it did not act on anything it should not have. *Test (unit):*
an event stamped two hours before the window opens → refused, nothing written.

**SEC-5 · An event for an already-processed day never becomes a punch.** It is refused
and routed to the existing punch-fix path (DevOps OPS-14/OPS-24). *Test (integration):*
process a day on a copy, then post an event for it → no new Employee Checkin, no change
to the day's marks. **Rehearse on a copy of a processed month** (`REHEARSAL.md`); memory
note `reprocessing-a-month-now-holds-odd-days` is why.

**SEC-6 · An automatic IN is written only when the day has no punch, and it is
distinguishable.** It carries its own source marker — **not** `"alvoraa-field-app"`,
because `branch_geofence.PHONE_SOURCES` measures that value against the branch radius
(`branch_geofence.py:31,116`) and a coordinate-free mark must not be dragged into that
rule. *Test (unit):* with one machine punch already on the day, an `ENTERED` writes
nothing; on an empty day it writes one IN whose source marker is the new one; and
`_measured()` returns the intended answer for it.

**SEC-7 · The coordinate-free mark must be saved without bypassing validation, or the
switch must refuse to turn on.** *Verified in code:* `employee_checkin.py:122-127`
throws for an empty latitude and longitude whenever `allow_geolocation_tracking` is on.
The engineer must state, in the impact analysis, how an automatic mark is saved under
that rule. **Fail-closed default, which the analyst should write as the acceptance
criterion until the engineer gives a better answer:** the Boundary Check setting cannot
be switched on for a company while this is unresolved, and the automatic mark is never
saved by disabling validation wholesale (`flags.ignore_validate`), never by writing a
placeholder or branch coordinate, and never by turning the tracking switch off (which
would also switch off `branch_geofence`'s refusal for manual punches — a security
downgrade bought with a privacy win). *Test (integration):* with the switch on, save the
automatic mark → it either succeeds with empty latitude, longitude **and** `geolocation`,
or the feature setting cannot be enabled. One of the two must be demonstrated.

**SEC-8 · The config answer carries one workplace and nothing else.** Exactly the
assigned branch's name, pin, radius and window; no other branch; no coordinate about a
person; `no-store`; never to a web-joined device (keep `field_checkin.py:1085`
unchanged) and never on a guest page without a device secret. *Test (unit):* an app
device gets one workplace with a pin; a web-joined device's answer is byte-identical to
today's; a device of a person with no branch gets `None`.

**SEC-9 · A stop from the server stops the phone.** An empty config, a 401, a blocked
device or a leaver (`block_devices_for_leaver`, `field_checkin.py:1228`;
`validate_active_employee`, `employee_checkin.py:55`) all make the app unregister the
fence on its next contact. Turning the per-company setting off has the same effect.
*Test (two parts):* (a) unit — after `block_devices_for_leaver`, the config answer is
empty and an event from that device is refused; (b) **device, in the pilot** — the app
actually unregisters. Part (b) cannot be faked in CI, and until it has been seen on a
phone this requirement is **partial**, not met. NFR rollback target is 15 minutes with
no deploy (`nfr-budget.md` §3, via DevOps OPS-8).

**SEC-10 · The CI permission gate is changed deliberately, and gains a replacement
job.** `ALLOWED_PERMISSIONS` becomes exactly the seven in §6, each with a one-line
reason in the file's comment naming slice 184. CI additionally fails if any bundled app
file sends a coordinate field to the event endpoint. *Test (CI):* add
`ACCESS_MEDIA_LOCATION` on a throwaway branch → build fails; add `latitude` to the
event call → build fails. **Both must be seen failing before the gate is trusted**
(CLAUDE.md §0 habit 5).

**SEC-11 · `is_mock` is a prompt to look, never a penalty.** The flag is stored and
shown to HR only. No code branches on it to refuse a punch, hold a day, or change pay.
*Test (unit):* a mock-flagged `ENTERED` produces the same mark as an unflagged one, plus
the flag; HR's card shows the line; a manager's view does not.

**SEC-12 · A boundary-check incident has an owner and two clocks.** If an event path
leaks a coordinate, exposes a note to a manager, or marks the wrong person, the employer
is the reporting party (PRIV-14) and Alvoraa notifies them **without delay**, naming the
affected people, so their CERT-In 6-hour and DPDP 72-hour clocks can run (baseline §3,
§2). *Test:* the drill in §12. A runbook nobody has exercised is a document.

**SEC-13 · Silent failure is detected, not discovered by a worker.** Before pay depends
on any automatic mark, the evening list exists: *IN today, no OUT, 45 minutes past shift
end* (DevOps OPS-13), plus a count of events refused by SEC-4/SEC-5 per day. *Test
(unit + pilot):* seed the three shapes, assert each appears in the list.

**SEC-14 · The per-company switch is off by default and is auditable.** Who switched it
on, when, and against which acknowledgment sheet reference, is recorded. *Test (unit):*
a fresh site has it off; switching it on writes a version row naming the user and time.

---

## 9 · PRIV requirements

**PRIV-1 · Zero coordinates. Proven in three places, not one.** For this feature no
latitude, longitude, accuracy or `geolocation` value is sent, written or derived — not
on the mark, not on the note, not in a log, not in a pilot measurement file (`01d`
refinement rule 1). Note the third: `set_geolocation_from_coordinates`
(`hrms/hrms/hr/utils.py:1004-1023`) builds a GeoJSON point whenever latitude and
longitude are both set, so "we did not store coordinates" is only true if that field is
empty too. *Test (unit):* after an automatic IN, assert `latitude`, `longitude`,
`alvoraa_gps_accuracy` and `geolocation` are all empty; assert the request body the app
builds contains none of those keys; CI grep per SEC-10.

**PRIV-2 · One purpose, and it cannot be reused.** The purpose is *"to answer whether
this person is at the workplace now, so attendance and overtime are recorded
correctly"*. The data may not be used for route, presence duration, break detection,
punctuality scoring, productivity, or a performance input. *Test (review + unit):* no
reader aggregates events into a duration or a count per person; no report exposes them.
**Observability:** this one is checked by reading the code, not by a passing test — say
so rather than claiming a test proves it.

**PRIV-3 · Two clocks, written down.** The automatic IN, being a punch, is kept
**5 years** (counsel 24 Nov 2026, restated `01d` §4). The raw event is discarded as soon
as it has become a punch or a note, and in any case when its window + 2 hours passes
(DevOps OPS-24). The departure note's own retention is ⚠ **open with counsel**;
fail-closed default is that it lives and dies with the attendance day it sits on.
*Test (unit):* run the purge with seeded expired data → the event record is gone, the
punch survives, a legally held record survives (feature map A6).

**PRIV-4 · A new notice, in the language the person reads, re-acknowledged.** The line
"Nothing between punches. You are not tracked while you work."
(`field_app_notice.py:56` and `:79` — it is in **both** versions) is replaced by a new
`CURRENT_VERSION` using counsel's own framing. The word **"tracking" appears nowhere**
in this feature, in any screen, export, notification, error message or server string —
and the designer went further and avoided even the negated use (`01b` §6.1). Hindi is
reviewed by a native speaker and read aloud at the briefing, never machine text alone.
*Test (unit + CI):* a new version forces re-acknowledgement and the old version stays
retrievable (feature map A7); a CI string check fails on "track"/"tracking"/"ट्रैक" in
the feature's own strings; parity test for EN/HI (feature map G5).

**PRIV-5 · Consent is recorded per purpose, withdrawable in one tap, and the paper stays
with the employer.** Reuse `Alvoraa Notice Acknowledgement` — it already carries
`employee`, `device`, `notice_version`, `acknowledged_at`, `language`, `channel`,
`app_version`, is read-only, and has a company-scoped permission query
(`field_app_access.py:475-480`). Add a channel option for the in-person sheet and a way
to record the **answer** (Yes/No) and its withdrawal. **Do not build a new consent
DocType.** Alvoraa stores a reference to the signed sheet, never a scan of a thumbprint:
a thumbprint is biometric material and we have no basis to hold it (*Inference*; ⚠ worth
one line to counsel). Withdrawal is one tap in Settings, writes a row, and stops the
phone watching (`01b` §5.6). *Test (unit):* a withdrawal row exists, the config answer
goes empty, an event after withdrawal is refused.

**PRIV-6 (amended) · Own branch pin only.** Full text in §6. *Test (unit):* the app
answer holds exactly one workplace; a second branch never appears; the web-join answer
is unchanged; `no-store` is set.

**PRIV-7 · Declining costs nothing, and nobody can tell who declined.** The manual
Check In keeps working for everyone, always (`01d` §2 — this is a legal requirement, not
UX). A decliner sees no Boundary Check line anywhere (`01b` §5.4). No report, list view,
notification or export names decliners to anyone below HR. And the **fairness check is a
measured number, not a promise**: the held-day rate of decliners at the pilot site must
not be higher after switch-on than before (brief §10, kill criterion 5). *Test:* (a)
unit — a decliner's Home payload carries no Boundary Check fields; (b) permission test as
a manager → the consent answer and the note are both refused; (c) **pilot report** — the
two held-day rates, side by side. (c) is the one that actually defends the consent.

**PRIV-8 (amended) · Only inside the shift punch window, events only.** Full text and the
fail-closed narrowing in §6. *Test (unit):* the config's window equals the shift's
before/after allowance for that person's own shift; an event outside is refused (SEC-4);
*(device, pilot)* the phone's settings show the fence is not registered outside the
window.

**PRIV-9 · A manager never sees a departure note, a consent answer, or a mock flag.**
Enforced by a permission query and `has_permission`, not by leaving it off one screen.
The analyst must enumerate every day-level surface a manager can already open — Desk
list, report view, the team attendance screens, any export — and the test must cover
each. *Test (permission, naming the site and the role):* as a user holding only the
manager's roles on the test site, query the note → zero rows; open the record directly →
refused. An empty result here must be shown to mean "denied", not "no data" — seed one
note for one of that manager's own reports first, or the test cannot fail.

**PRIV-10 · No personal data in any log, error or measurement.** The new endpoint uses
`_private_request`, so no field value reaches an Error Log row or a traceback
(`field_checkin.py:143-209`). Pilot battery and brand data carries no location. And
`frappe.logger(...)` is **not** evidence of logging: 16 such calls in this app write
nowhere because `log_level` is unset, so any claim that "every event is logged" must be
backed by a log line someone has read. *Test (unit):* force a 500 inside the handler and
assert the Error Log row's metadata holds no payload values.

**PRIV-11 · An automatic mark never cuts pay by itself.** `Exited` is never a punch,
never an OUT, never a pay input. The day follows the ordinary held-day rule; nobody's
wages change without a person acting (`01d` §5; Code on Wages 2019 s.18, baseline §1).
The words never say "left early", never show red, never show a rupee figure (`01b`
§5.5). *Test (integration):* a day with an unanswered note produces the identical
attendance and pay outcome as the same day without one. That test is the heart of this
slice; if it is ever changed to accommodate a feature, treat it as a Blocker.

**PRIV-12 · The person can see and contest everything recorded about them.** The
automatic IN is labelled "by your phone" on Home, in "What this app records", in My
Attendance and in HR's view; the note is visible to the worker with a route to fix it
(`01b` §9). *Test (unit):* each of the four surfaces carries the label.

**PRIV-13 · No new coordinate store anywhere.** This slice creates no cache, no copy, no
export and no public route holding a position. *Test (review):* the diff adds no field
named for a coordinate and no new whitelisted route beyond the two named here.

**PRIV-14 · The processor relationship is written down before switch-on.** The DPA and
the notice say the employer is the fiduciary, issues the notice, holds the sheets, and
reports any breach; Alvoraa processes on instruction and notifies the employer without
delay (`01d` §3). The DPA's "no background location" promise is amended in the same
breath as the notice — the UX scan found it in three places and all must move together.
*Test (document review, before the pilot):* the amended DPA clause, the new notice
version and `check_app.mjs` all name slice 184 and the same date.

---

## 10 · The decisions Surbhi has not yet answered

She said "go with the design" without answering these. **None is settled.**

| # | Decision | My recommendation | What it blocks | If it waits |
|---|---|---|---|---|
| 1 | Stop the boundary watch for the day once `Exited` has been sent | **Yes.** Designer and DevOps both recommend it, and it is the cheapest way to make the window honest: a guard's phone stops watching when he leaves instead of watching until 5 a.m. It also costs battery nothing. It loses a re-entry after a mid-shift exit — acceptable, since `Entered` only ever writes the first punch anyway | the Home wording ("6:30 am to 5:00 am") and PRIV-8's narrowing | the app watches a window counsel has not approved |
| 2 | A worker with no portal login: Option A (words only) or Option B (a button + a new server call) | **Option A for the pilot.** Every new write path is new attack surface and new code; 10-15 phones can reach HR. Revisit only if the pilot shows they cannot | the field-app departure card | nothing — A is the smaller build and the default |
| 3 | Amend PRIV-6 to own-branch-only, never cached, device-proved — and must counsel hear it? | **Amend, and tell counsel in one paragraph in the existing thread.** The pin is a business address; the amendment stands on its own. Counsel's note does not have to come back before building, but it must come back before switch-on | the pilot switch-on, not the build | an amendment counsel asked to see goes unrecorded |
| 4 | Accept the phone-side shift-window timer and the extra manifest entries | **Accept `ACCESS_BACKGROUND_LOCATION` and `RECEIVE_BOOT_COMPLETED` only**, and make the engineer name any further permission the timer needs before it is added. Each entry on that list was argued for once; that is the whole value of the gate | SEC-10 and the first signed build | the engineer adds whatever Capacitor pulls in, and the gate stops meaning anything |
| 5 (brief) | Can the setting refuse to switch on until the signed sheets are recorded? | **Yes, and it is cheap:** the setting requires a sheet reference and a count, and refuses otherwise. It is the one control that stops abuse case A8, which is the highest-consequence mistake in this slice — processing with no lawful basis for a whole company | PRIV-5, SEC-14 | one HR click creates an unlawful basis for hundreds of people |
| 6 (brief) | Who holds the signed sheets? | **The employer, not Alvoraa.** Alvoraa holds a reference and a count, never a thumbprint image. Counsel left this open (`01d` "still open") and it needs the client in the room | PRIV-5 | we end up holding biometric material with no basis for it |

**Questions for counsel, each with what it blocks** (Surbhi's `01e` already carries 1-3):

| # | Question | Blocks |
|---|---|---|
| C1 | Is the **full punch window** acceptable, or rostered shift plus a fixed margin? (`01e` §1) | PRIV-8's final text and the Home wording. Fail-closed meanwhile: shift + 60 min |
| C2 | Existing staff vs new joiners; may we ask again after a refusal? (`01e` §2) | the switch-on rule |
| C3 | Is the trust trade sound — more private, less verifiable? (`01e` §3) | Surbhi's acceptance of residual risk R1 |
| C4 | **How long may a departure note be kept**, given it is a provisional record that was never acted on? | PRIV-3's purge job |
| C5 | **Does the zero-coordinate principle reach backwards** to the coordinates already stored for manual phone punches? (§11) | whether a purge is owed, and to whom |
| C6 | May Alvoraa hold a **scan of a signed or thumb-printed sheet**, or only a reference? | PRIV-5 |

---

## 11 · The coordinates we already store — my answer

**The question, plainly:** counsel's "zero raw coordinates" rule was written about this
slice. DTC already holds real personal GPS from phone punches — counsel's note says 91
distinct positions from the field app and 55 from the web portal (`01d` §A, read on
`dtc.alvoraa.co` on 17 Dec 2026). Does the new rule reach backwards?

**What I verified, and what I did not.** *Verified in code:* a phone punch stores
`latitude` and `longitude` (`field_checkin.py:678-679`) and, with the tracking switch
on, a third copy as GeoJSON in `geolocation` (`hrms/hrms/hr/utils.py:1004-1023`). So the
product does store personal positions today, and any purge must clear all three
columns. **not checked:** the counts themselves. They were read on production, and I do
not probe production. Before acting on them, have someone re-run that query on dev or a
restored copy.

**My answer: no, the rule does not reach backwards on its own — but that is not the end
of it, and the decision is not mine.**

- The two cases are genuinely different. A manual punch's coordinate was **disclosed**
  in the notice the person accepted — "A photo of you, where you are, and the time —
  only when you press Check In or Check Out" (`field_app_notice.py:52-56`) — and it has
  a live purpose: `branch_geofence.check_phone_punch` measures it against the branch
  radius, and the result card tells the worker how far away they were. It is
  single-point, at a moment the person chose, with no trail. Counsel's objection in the
  refinement is to **continuous** collection, and that is what this slice removes.
- So the honest statement is: *"Alvoraa stores no location between punches, and from
  slice 184 stores none at all for automatic marks. A punch the person presses still
  records where they pressed it, as the notice says."* Nothing in that sentence is
  false, and it is what should go on a questionnaire.
- **But** DPDP storage limitation (s.8(7), baseline §2) still asks how long that
  coordinate is needed. Its purpose is spent the moment the punch is accepted: after
  that the distance has been judged and nobody reads it again (*Inference* — I did not
  find a reader; §1's grep found no report or export that shows it, which is weaker
  than a proof). That points to a short retention for the coordinate on an accepted
  punch, not deletion of the punch.

**The options, for Surbhi and counsel, cheapest first:**

| Option | What it is | Cost | My note |
|---|---|---|---|
| **A** | Change nothing. Record the distinction above in `questionnaire-answers.md` | none | Defensible today. Leaves an unanswered storage-limitation question |
| **B** (my recommendation to put to counsel) | Keep the coordinate on a phone punch for a short window — long enough to defend a disputed distance, 90 days `[ASSUMPTION]`, counsel to set it — then blank `latitude`, `longitude` and `geolocation` on accepted punches, leaving the punch and the audit of the purge | one purge job on the existing retention engine (feature map A6); no schema change | Minimises without destroying any evidence anyone uses. The rounding is: never delete a punch, only the position on it |
| **C** | Blank every stored coordinate on phone punches now | a one-off script on a live tenant | Destroys the only evidence that would defend a geofence refusal in a dispute. I do not recommend it |

**Who must decide:** counsel on whether a retention period is owed at all and what it is
(C5 above); **Surbhi** on whether to spend a purge job on it, and when; the client, as
fiduciary, on anything that changes a record already in their tenant. **It is explicitly
not mine, and not the engineer's to do quietly as part of this slice.** If nothing is
decided, Option A is what we are living with — and it should be written down as an
accepted risk with a date, not left as an oversight.

---

## 12 · What must exist for these controls to be observable

Slice 028's lesson: a rule can pass every unit test and never fire, because the data
never reaches the stage the rule guards.

| Control | What must exist, or the test proves nothing |
|---|---|
| SEC-4 / PRIV-8, window checks | A pilot employee with a **real shift** and a shift type whose before/after allowances are set. A shiftless person produces no window and the check never runs |
| SEC-6, "only if the day has no punch" | Days of **both** shapes at the pilot site: one with a prior machine punch and one empty. DTC's one-evening-scan population gives the second naturally |
| SEC-7, coordinate-free save | A site with `allow_geolocation_tracking` **on**. With it off the validation never fires and the test passes for the wrong reason |
| SEC-8 / PRIV-6, the pin | A pilot branch with a pin and a radius of at least 100 m (`MIN_RADIUS_M = 100`, `field_checkin.py:139`). DevOps marked "does every pilot site have one" **not checked** |
| PRIV-9, manager cannot see | A note seeded on one of **that manager's own reports**. Otherwise an empty result means the wrong role, not a closed door |
| PRIV-7, fairness | Decliners at the pilot site, and a held-day baseline measured **before** switch-on. After switch-on it is too late |
| SEC-9(b), the stop | A real phone. CI cannot show that a fence was unregistered |
| SEC-12, the clocks | **A drill, before the pilot's first day.** One hour: a simulated wrong mark for 20 people, timed from "we know" to "the employer has been told", against the 6-hour clock. Feature map A5 says the same |

---

## 13 · Residual risk

| # | Risk | Severity | Who must accept it | Date |
|---|---|---|---|---|
| **R1** | **A modified build of our own app can send a false `Entered`, and the server cannot tell.** The privacy gain is paid for with verifiability (`01d` §B). Mitigated only by: the mark never affecting pay alone (PRIV-11), `is_mock` as a prompt (SEC-11), and the real OUT still having to exist | **High likelihood of being asked about, low impact per event** — one person, one day, reviewable | **Surbhi, with counsel's C3 answer** | open as of 17 Dec 2026 |
| **R2** | **A phone that misses an arrival is silent.** The worker's day is held exactly as today — no worse, but the feature then does nothing and nobody is told | Medium | Surbhi; mitigated by SEC-13 | open |
| **R3** | **Consent given with a supervisor standing there is not free**, whatever the sheet says. Partly structural (HR runs the briefing, "No" on the same sheet), partly unmeasurable | Medium, and it is the risk that would decide a DPDP complaint | Surbhi, with the client | open |
| **R4** | **Coordinates already stored on manual phone punches** remain under Option A until §11 is decided | Low per record; a questionnaire answer, not a breach | Surbhi + counsel (C5) | open |
| **R5** | **CERT-In directions last verified against a primary source 24 Aug 2026.** I re-checked the 6-hour duty on 17 Dec 2026 against reputable secondary sources only; whether the directions have been amended is unconfirmed | Low for this slice, higher for the questionnaire | me, to close by re-verifying against CERT-In's own publication | flagged 17 Dec 2026 |
| **R6** | A lost enrolled phone keeps its branch pin until it next contacts the server; that delay is **not checked** | Low — one business address | Engineer to measure in the pilot | open |

---

## 14 · Subtract pass

Removed from my own draft, to keep the list to what the risk needs:

- A dedicated "Boundary Check Consent" DocType — the existing
  `Alvoraa Notice Acknowledgement` carries it with a new channel option and already has
  a scoped permission query. One rung cheaper.
- A separate access log for "who looked at a departure note". The photo-view log exists
  for a face, which is far more sensitive; a note that says "your phone saw you leave"
  does not earn its own log, and a log nobody reads is not a control.
- A signed-attestation requirement on the event payload (HMAC over the six fields). It
  does not solve R1 — a modified build holds the same secret — so it would be a control
  that reads as safe and is not.
- A `SEC` item asking for encryption of the branch pin on the phone.
  `android:allowBackup="false"` is already set (DevOps §3) and the pin is a business
  address; this would have been security theatre.
- Two SEC items on rate limiting and on guest access, merged into SEC-2.
- A per-event audit ledger row. The punch is already versioned and the event is
  discarded by design; a ledger row would be the only lasting copy of something counsel
  wants gone.

**Kept, under pressure:** PRIV-7(c) and SEC-9(b), both of which can only be proven in
the pilot and will be tempting to mark "met" from a unit test. They are **partial**
until a phone and a real number say otherwise.

---

*Prepared by `hrms-security-privacy-engineer`, 17 Dec 2026. Every claim above is
labelled. Where a line says **not checked**, it means exactly that.*
