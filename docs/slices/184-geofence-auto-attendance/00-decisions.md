# Slice 184 — Surbhi's decisions

Every line here is her word, with the date. Nothing in this file was decided by an agent.
Agents may read it; none may add to it.

## 17 December 2026

### Gates
- **Brief approved** — "build this".
- **Design approved** — "go with the design", against `01b-ux-design.md` and `prototype-v1`.
  Prototype as shown to her: https://claude.ai/artifact/5pHoJ5c4urETon824YZg65

### The four build decisions

| # | Decision | Her answer |
|---|---|---|
| 1 | A worker with no portal login answering a departure note | **Option A — words only. HR adds the time** on the worker's behalf, through the screen HR already uses. No new server endpoint for the pilot. |
| 2 | Does the phone stop watching once "Left" is sent | **Yes, stop for the day.** Reason: with DTC's real numbers the window reads 6:30 am to 5:00 am, which reads to a worker as being watched all night. Accepted cost: someone who steps out and returns is not re-detected that day. |
| 3 | Can the per-Company setting switch on before the signed consent sheets are recorded | **No. The setting refuses to switch on until the sheets are recorded.** |
| 4 | Do counsel's zero-coordinate rules reach back to coordinates already stored from pressed phone punches (DTC: 91 from the app, 55 from the portal) | **Put option B to counsel** — blank latitude, longitude and the GeoJSON copy on accepted punches after a short window, keeping them only while a day can still be disputed. Counsel decides whether retention is owed; she decides whether to spend a purge job; the client decides for their own tenant. **Not decided here.** |

### 5. The watching window stays wide

Asked whether to narrow the boundary watch to one hour either side of the shift (which for
DTC's 10:30-20:30 would read 9:30 am to 9:30 pm instead of 6:30 am to 5:00 am), her answer
was: **"instead of changing the watching window, we tell them the reason why this big window
in their favour."**

So the window stays as it is — 240 minutes before the shift and 510 after, the same stretch
that already accepts a punch. The screens must explain why that is in the worker's favour.

The reason this is right: if the phone watched a **narrower** window than the one that accepts
punches, there would be days where a punch would have counted but the phone was not looking.
The wide window keeps the phone and the attendance machine in step.

She approved this wording for the offer screen:

> **What your phone does**
> It checks one thing: are you inside the workplace boundary?
>
> **Why the hours are so wide - this is for you**
> Today it can check from 6:30 am to 5:00 am. That is on purpose, so you never lose a day.
> Reach work early and your phone still marks you in. Work late and it still counts. It is
> the same stretch of hours the attendance machine already accepts.
>
> **It stops as soon as you leave**
> Once your phone says you left, it stops checking for the rest of the day.

Flagged to her and accepted: counsel's words were "only inside the shift window, including
overtime time", and a 22.5-hour ceiling is a stretch of that phrase even with a good reason.
The exact screen wording above has been added to counsel question C1 in
`01e-counsel-followup.md`, so counsel rules on what the worker actually reads. This does not
block the build.

**This supersedes `01c`'s fail-closed default of shift plus or minus 60 minutes, and the
business analyst's OQ-1.**

### 6. The edge cases are answered by regularisation, not by softer words

The designer flagged that "so you never lose a day" is a promise that does not hold when the
phone is dead, and that someone who steps out for tea is not re-detected and may end up with a
short or held day. Asked whether to soften that sentence, her answer was:

**"these are the edge cases for which they can always regularize their day."**

So the sentence stays. A line naming the safety net is **added** to the offer screen and to the
"phone said nothing" Home screen, in her own framing: if anything goes wrong, ask HR to fix the
day, exactly as always.

Verified in source before acting:

- A dead phone with no scan at all leaves the day **Held**, which has the existing held-day fix route.
- A worker who stepped out and came back has a **short** day, and `can_be_short`
  (`alvoraa_portal/alvoraa_portal/punch_fix.py:270`) allows a fix for any day that has a shift, is
  not Held and is not a leave day.

This matches what she said earlier on the same slice: the employee always has the chance to
regularise, and short days must be able to raise a request too.

### 7. The build WAITS. Nothing is built yet. (17 Dec 2026)

Asked whether to build the ready server and ESS half now or hold the whole slice, she chose
**wait until the phone side is unblocked.**

So slice 184 is **parked after the spec**. No code is written. `/slice-build` stopped at step 0
and did not reach the strategy gate.

It unparks when these are answered: the release route and who holds the signing key
(OPS-1, OPS-2, OPS-35), the `mobile-pilot` environment that returned 404 on 17 Dec (OPS-36),
the Android manifest entries and the arming mechanism (OPS-25), and counsel questions C1 and C3.

### 8. The notice changes PER COMPANY (17 Dec 2026)

Only workers at a company that has switched Boundary Check on see the new notice version.

She chose this **against** the business analyst's recommendation, which was one global version
because per-company touches 8 call sites and 8 test files and it called per-company
over-engineering for a pilot. Her call, recorded: a worker at a company that never switched this
on should not be re-prompted about a feature they will never be offered.

**Consequence:** per-company notice versioning is now **in scope**, not dropped. The spec must
carry it as built work.

### 9. "Sheets recorded" is at COMPANY level (17 Dec 2026)

HR records a reference, a count and a date for the batch of signed or thumb-printed sheets. Not
one record per person.

Known weakness, flagged to her and accepted: one recorded sheet technically unlocks the switch
for the whole company - the product cannot tell whether 15 sheets or 500 were signed. She did
not take the optional cap ("Yes answers may not exceed sheets recorded").

### 10. The three prototype deviations (17 Dec 2026)

She accepted all three. **But her decision 8 cancels one of them:**

| | Status |
|---|---|
| **D-1** the "How long" row states the 5-year retention plus the real photo-retention sentence, instead of "the time your company has set" | **Accepted, stands** |
| **D-2** HR's card reads "Phone note: left at about 4:20 pm. It is a note, not a scan." - shorter, and saves building a new field | **Accepted, stands** |
| **D-3** soften one sentence in the notice change box | **Falls away.** It only existed to make "We added Boundary Check" true for workers at companies WITHOUT the feature. With decision 8 (per company) only people who get the feature see it, so it is already true. |
| **D-4** the offer screen carries her approved three-heading wording | Already hers, decision 5 |

### 11. The phone release route, the key and the gate (17 Dec 2026)

Three of the four phone-side blockers are now closed by her decision and her own hands.

| Item | Her decision | State |
|---|---|---|
| `OPS-1` / `OPS-2` release route | **A signed APK, handed out.** Not Google Play - Play would also need a developer account and Google's own background-location review. | Decided |
| `OPS-35` who holds the signing key | **She creates and holds it.** Claude does not create or hold it, and must never be sent the values. | Done. Key created 17 Dec, `~/hrlocal-data/android-keys/alvoraa-pilot.keystore`, RSA 4096, 10,000 days, owner-only (600), outside the repo. `.gitignore` covers `*.keystore`, `*.jks`, `keystore.properties` at the repo root and in `android/.gitignore`; no keystore exists inside the repo. |
| `OPS-36` the `mobile-pilot` environment | **Approved.** | Created 17 Dec and read back: 2 protection rules (required reviewer, branch policy limited to protected branches). Four secrets now in it: `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`. Nothing leaked to repository scope - the only repo secrets are the three pre-existing deploy ones. |

Carried caveats, both told to her:

- The required reviewer is `surbhigoyal7381-agent`, the same account that pushes, with
  `prevent_self_review: false`. That gate is **a pause for the owner, not a second pair of eyes** -
  the same shape as the `production` environment.
- `hr-app` is a **public** repository, so a workflow artifact can be downloaded by anyone. The
  signing key is **not** recoverable from a signed APK, so this is not a key leak, but the pilot
  app is effectively public and still needs a real tenant login. **She accepted this.**
- The comment at `mobile/field-app/android/app/build.gradle:40` says the key should have **two
  holders**. Whether to follow that for a 15-phone pilot is her call and is not decided.
- If the keystore file or either password is lost, every pilot phone must uninstall and reinstall
  to take an update. The key cannot be regenerated. She was told to back it up off this Mac.

**Still blocking the phone build after this:** `OPS-25` (the arming mechanism and the Android
manifest entries), counsel **C1** and **C3**, and **OQ-6** (the pilot cohort - likely already
answered by her 12 Dec decision that the pilot is staff with no reader where they start, but she
has not said so against this slice).

### 12. An unconfirmed departure note is kept for ONE year, not five (18 Dec 2026)

Counsel's question 4 asked how long a departure note may be kept when **nobody ever acted
on it** - the phone noticed a departure, nobody confirmed it, and the day was settled some
other way.

The drafted default was five years, matching the attendance record beside it. Her decision:
**one year.**

A note that the employee or HR **confirms** becomes an ordinary attendance record and keeps
the 5-year rule. This one-year limit is only for the unconfirmed ones.

**Consequence:** `PRIV-3` now needs a real purge job, which the business analyst had
recommended dropping. It is back in scope. Pattern to follow: `purge_old_checkin_photos`
(`hooks.py` line 743).

### 13. Counsel's second answer, 18 Dec 2026

Three of the six questions came back. Full text in `01d-counsel-answer.md`.

- **The ~23-hour window is approved** - but only **because** the check is local with no
  coordinates stored, **and because** it stops as soon as Exited fires. Those two are now
  load-bearing for the legal position. If either is weakened the window must narrow.
- **Two lines must be added to the employee copy:** "We do not see or save where you go
  outside work", and "You can say no and use the normal punch or attendance machine
  instead - saying no will not cut your pay."
- **Joiners:** a separate, clearly labelled **bilingual** sheet in the joining packet. Never
  inside the contract.
- **A refusal is final.** No re-prompting, except a neutral notice at a major policy update
  or annual refresh.
- **The trust trade is sound**, on three conditions: human review before any pay impact
  (already ours), employees can see and dispute the times (already ours), and **log who
  edits what and why - which is only partly met and has to be proven.**

**Still unanswered by counsel: question 5** (do the zero-coordinate rules reach back to
coordinates already stored) **and question 6** (may we hold a scan of a signed or
thumb-printed sheet, or only a reference).

### 14. Two blocks move off the consent screen and into the briefing (18 Dec 2026)

The designer was asked plainly whether the offer screen had become too long for the person it
is for, and said **yes**: 1,014 px of content in a 493 px window, about two screenfuls, eight
blocks. Every block had been added for a good reason - her wording, her safety net, counsel's
two lines - and the total was still too long.

Her instruction: **"move them into the briefing script."**

- **Off the screen:** "Why the hours are so wide - this is for you", and "If anything goes
  wrong".
- **Staying on the screen:** "It stops as soon as you leave" - it is load-bearing for
  counsel's approval of the wide window and must be in front of the worker.
- **New deliverable:** `01f-briefing-script.md`, the bilingual script the HR or neutral person
  says out loud before anyone is asked to choose. Counsel requires this briefing anyway.

Reasoning on the record: a consent screen a worker will not read to the end is not consent,
however complete it is. Counsel's own answer points the same way - they require a briefing and
a signed sheet precisely because the screen is not where understanding happens.

**Flagged to counsel** in `01e` section 1b: they approved the wide window having seen a screen
that *included* the "why so wide" block. We have told them it moved, and asked them to say if
the explanation must appear on the screen itself.

### 15. The Hindi is native-reviewed and passed unchanged (18 Dec 2026)

Surbhi had the Hindi reviewed by a native speaker. **No changes; it passed as is.**

This closes what was the weakest link in the slice - every Hindi string in the prototypes and
in the briefing script was a machine draft, and people are asked to sign against the script.

The "machine draft" caveats are cleared from `01b-ux-design.md`, `01f-briefing-script.md` and
`02-functional-spec.md`. The prototypes v1-v5 keep the words they already had, because nothing
changed.

**Reviewer of record:** **Surbhi Goyal**, 18 December 2026. Passed with no changes.

`AC-11` asks for that name and date in the **pilot checklist**. That checklist now exists -
`08-pilot-checklist.md`, created 18 Dec 2026 on her instruction - and row 1.6 holds the name and
the date. The documentation half of AC-11 is satisfied; the EN/HI parity test is still to write.

**Worth noting, not as an objection:** the reviewer is also the person who commissioned the
feature. For a small team with a native Hindi speaker in it that is ordinary and it is her call.
It is recorded plainly because this is the consent script people sign against, and if the
wording is ever challenged, who checked it will be asked. An independent second reader before
switch-on would answer that question better than the record does today.

### 16. The pilot cohort is staff with no reader where they start (18 Dec 2026)

Her words, against this slice: **"pilot cohort is staff with no reader where they start"**.

This closes **OQ-6**, the most serious thing the functional spec found. The problem was: the
phone marks somebody in at 10:21, they scan the attendance machine at 10:25, punches less than
**2 minutes** apart are folded into one (`alvoraa_portal/alvoraa_portal/payroll_rules.py:136`,
`DUPLICATE_PUNCH_MINUTES = 2`), four minutes apart are not - so the day has **three** punches, an
odd count, and is **Held** (ALV-351). A worker who did the right thing twice would be punished
for it, by the very feature meant to stop held days.

**The cohort avoids it rather than the code working around it.** Staff with no reader where they
start have no machine to scan in the morning, so a second morning punch cannot arise. The
**2-minute fold is not changed**, which is right - it exists because readers double-read, and
widening it would hide real days.

This matches her 12 Dec 2026 answer, recorded in [[dtc-no-reader-where-they-start]]: there is no
reader where these people start, one evening scan IS the record, and 40% of November's held days
at DTC are housekeeping and security on the 10:30-20:30 shift.

**The condition this puts on widening the pilot, which must not be lost:** the moment a site
*with* a reader joins, OQ-6 is live again and has to be decided then. The pilot passing says
nothing about a reader site.

### 17. Two HR users confirmed at the pilot site (18 Dec 2026)

Her words: **"two HR users confirmed at the pilot site"**. This closes the first half of OQ-7 and
row 4.3 of the checklist.

Why it mattered: under decision 1, HR files the departure time for a worker with no portal
login - and `alvoraa_portal/alvoraa_portal/attendance_correction.py:1946` refuses approval by
whoever raised the request ("You raised this request, so someone else decides it."). One HR user
could file a note and never finish it.

**The second half of OQ-7, checked in code on 18 Dec 2026 rather than left open.** The question
was whether the Confirm switch would strand an HR-filed request for a worker who cannot confirm.
What the code actually does:

- The switch is a Company field, `alvoraa_needs_confirm` is the request flag, and
  `punch_fix.confirms_are_on()` reads the switch in exactly one place (`punch_fix.py:134`).
- `_own_the_confirm_fields` (`punch_fix.py:675`) decides at creation. Counsel's 21 Nov carve-out
  lets a **manager's add-only** request go straight to HR - but **HR-filed requests still wait**
  for the employee's Confirm.
- **An unknown or empty company answers no** (`punch_fix.py:155`), which is the default
  everywhere. A **missing column answers yes**, deliberately, so a deploy-before-migrate window
  behaves exactly like the day before.

**So the risk is real but dormant.** If Confirm were ever switched on at the pilot company, an
HR-filed departure time would wait for a confirm a no-login worker cannot give, and stall
silently. It is dormant only because of her standing decision in [[confirm-switch-stays-off]]
(ALV-661): the switch is never on anywhere, and that is not to be re-proposed.

**Therefore a new checklist row, as a check and not a proposal:** confirm that the switch is
**off** at the pilot company before switch-on, and say plainly that turning it on later strands
departure notes for anyone without a login.

### 18. "Confirmed" means an approved punch-fix request on that day (18 Dec 2026)

Her words: **"yes, an approved punch-fix request on that day"**, answering the business
analyst's last open assumption under decision 12.

So the 1-year purge works like this:

| The note | Kept for |
|---|---|
| A day with an **approved** punch-fix request (the worker's or HR's) | **5 years** - it became an ordinary attendance record |
| Anything else - nobody ever acted on it | **1 year**, then the daily job deletes the note |

What this settles in the spec: **AC-86** no longer carries an `[ASSUMPTION]` tag. The test
seeds a 400-day-old day with an approved request (kept), a 400-day-old day without one
(deleted), a 300-day-old unconfirmed day (kept, too young) and a legal-hold day (kept).

Note what "confirmed" does **not** mean: a *pending* request does not save a note, and
neither does an Attendance row on its own. Only an approved request does.

### Still open, and NOT decided by anyone

- Who holds the signed consent sheets (recommendation on the record: the employer, and never a
  thumbprint scan). Goes to counsel as C6.
- `OPS-22` amend PRIV-6 to own-branch-only, never cached, phone must prove itself — counsel to hear it.
- `OPS-25` accept the phone-side shift-window timer and the extra Android manifest entries
  (`ACCESS_BACKGROUND_LOCATION` + `RECEIVE_BOOT_COMPLETED` only).
- `OPS-1`, `OPS-2`, `OPS-35`, `OPS-36` — the release route (a signed APK is recommended for the
  pilot), who creates and holds the signing key, and creating the `mobile-pilot` environment.
  The `mobile-pilot` environment **does not exist today** and `hr-app` is a **public** repository,
  so a key stored now would be readable by any workflow run.
- Counsel questions C1–C6. Fail-closed defaults are written in `01c` meanwhile.

### Settled by reading the code, not a decision she had to make

- The fix-sheet reason: the worker taps **"Forgot to scan"**
  (`alvoraa_portal/alvoraa_portal/public/js/ess/portal.js:6799, 18099`); the record stores
  **"Forgot to Punch Out"** (`punch_fix.py:810`, `attendance_correction.py:95-96`). Both are live,
  at different layers. The prototype pre-fills the right one.
- A coordinate-free punch is refused by `hrms` at
  `hrms/hrms/hr/doctype/employee_checkin/employee_checkin.py:122-127` while HR Settings
  "Allow Geolocation Tracking" is on — which DTC has on, and which `branch_geofence.py:40` needs.
  The way round it already exists and is wired in: `alvoraa_portal/alvoraa_portal/overrides/employee_checkin.py`
  at `hooks.py:1069`, which skips that one check behind a flag (ALV-475). A Boundary Check punch is
  not under that flag yet. The engineer extends the existing pattern; a second override of this
  DocType is pinned against by `tests/test_punch_fix_location_alv475.py`.
