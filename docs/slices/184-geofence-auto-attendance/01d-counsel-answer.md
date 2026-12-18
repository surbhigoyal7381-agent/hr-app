# Counsel's answer — 17 Dec 2026

Relayed by Surbhi the same day the question was drafted. **This is binding on the
design.** It overrules large parts of the pasted source request in
`00-source-request.md`.

## 1. Fresh consent is possible — and required

The earlier promise ("Nothing between punches. You are not tracked while you
work.") can be undone, but only by doing all of this:

- a **new notice in plain language**, in the **local languages** the staff read;
- an **in-person briefing on the shop floor** — not an in-app screen alone;
- a **signed or thumb-printed acknowledgment** from each person.

## 2. Consent alone is NOT a sufficient legal basis

Counsel's words: consent is not "free" under the DPDP Act if saying no carries a
pay penalty. If a worker who declines background tracking still ends up with
held, unpaid days, the consent is worthless as a defence.

**Therefore a working non-tracking fallback is mandatory, not optional** —
manual, QR, or a supervisor punch. Nobody loses pay for declining.

This makes the fallback a legal requirement, not a UX nicety.

## 3. Alvoraa is the PROCESSOR

The client company is the data fiduciary. Alvoraa processes on its instructions.
This drives what the DPA must say and who issues the notice.

## 4. The permitted design — not continuous tracking

| Counsel requires | Consequence |
|---|---|
| **Shift-window-only** geofence | location is watched only during the person's own shift hours, never outside |
| Emit **only `Entered` and `Exited` events** | no position stream, no route, no "minutes away" |
| **Discard raw GPS pings immediately** | the raw points are not stored at all once the event is decided |
| Keep **arrival/departure timestamps for 5 years** | matches the 5-year retention counsel gave on 24 Nov |

Note the two different clocks: raw location is discarded at once; the resulting
attendance timestamps are kept for five years.

## 5. An automatic early sign-out may NEVER cut wages

An automatic sign-out is a **flagged provisional mark for HR review**. It is never
an automatic wage cut.

This answers the sharpest risk in the UX scan: a wrong early OUT produced two
punches, so the day was not held and pay silently dropped by 4.5%. Under
counsel's rule that silent path is forbidden — the mark must be flagged and
reviewed before it affects pay.

## What this overrules in the pasted request

| The request asked for | Counsel's answer |
|---|---|
| continuous background monitoring, app closed, screen off | **no** — shift window only |
| `exit_debounce_seconds` then send an `OUT` that stands as the record | **no** — provisional and flagged for HR |
| periodic verification fixes uploaded to the server | **no** — raw pings discarded, events only |
| 30-day GPS retention (from the driver ruling) | superseded: raw discarded at once, timestamps 5 years |
| geofence as the only attendance source | **no** — a non-tracking fallback must keep working |

## What must now change in the slice's own earlier requirements

These were written in slice 013 and are now contradicted. Each needs an explicit,
recorded amendment rather than a quiet edit:

- **PRIV-6** "stop sending workplace coordinates to the phone" — a phone-side fence
  needs the pin, so this must change.
- **PRIV-8** "location only at the moment of a punch" — becomes "only within the
  shift window, events only".
- **SEC-20** the CI build fails on `ACCESS_BACKGROUND_LOCATION` — the allow-list in
  `mobile/field-app/scripts/check_app.mjs` needs a reviewed change, which is
  exactly what its own comment demands.
- The consent notice text in `field_app_notice.py:56,79` must be rewritten.

## Still open after this answer

- Counsel did not say whether existing staff and new joiners are treated the same.
- Counsel did not address the Play Store declaration (not a legal question).
- Who runs the in-person briefing at each client, and who holds the signed
  acknowledgments, is not settled.

---

# Refinement, 17 Dec 2026 — this is a BOUNDARY CHECK, not tracking

Surbhi's clarification of intent, with compliance framing. The purpose is only to
answer one yes/no question — **is this person at the workplace right now** — never
to follow anyone or keep a history of where they go.

The legal distinction, and the one to use in both the client setting and the
employee notice:

| | |
|---|---|
| **Location tracking** | collecting and storing where a person goes over time: routes, coordinates, history |
| **Geofence presence check** | a local Inside/Outside test on the phone, answering only "are they at work now?" |

## The three rules that follow

1. **The check stays on the phone. ZERO raw coordinates reach the server.** The
   phone's own geofence watches the boundary locally and sends Alvoraa one event —
   `Entered` or `Exited`, with a timestamp. No breadcrumb trail, no off-site
   coordinates, ever.
2. **Say "Boundary Check", never "Tracking"**, in English and the local language:
   *"Alvoraa does not track where you go or store your location history. Your phone
   only checks whether you have entered or left the workplace boundary, to help
   record your attendance and overtime correctly."*
3. **Keep the pay-protection guardrail.** An OS geofence still misfires — weak
   indoor signal, dead phone, stepping out briefly during overtime. So `Exited`
   stays a flagged prompt for review, never an automatic wage cut, and the
   manual/QR route stays open for anyone who declines the permission.

## What this changes in the build

**The event payload loses its coordinates.** The pasted request specified
`latitude`, `longitude` and `accuracy` on every `record_geofence_event` call.
Under this framing those three fields **must not exist**. The payload is:
`event_uuid`, `event_type` (`ENTERED` / `EXITED`), `device_timestamp`,
`geofence_id`, `trigger_source`, and `is_mock`.

This is a stronger position than the earlier note in this file, which said raw
pings would be "discarded immediately" on the server. They are now never sent.

## Two things this surfaces that need Surbhi's decision

### A. We already store coordinates today, and far more of them

Read on `dtc.alvoraa.co`, 17 Dec 2026:

| | |
|---|---|
| Employee Checkin rows | 79,340 |
| Rows holding a real coordinate | **74,259** |

But the breakdown matters, and it is reassuring:

- The bulk belong to **fixed biometric readers** (`DTCCHD22F1`, `DTCDEV1`, `DTCAMB1`
  …), each of which has only ever written **one** distinct coordinate. That is the
  reader's own position repeated, not a trace of any person's movements.
- The only genuine personal GPS comes from the two phone doors:
  `alvoraa-field-app` (**91** distinct positions) and `web-portal` (**55**).

So "zero raw coordinates stored" is not true of the product today, and the
question is whether the new principle applies backwards to the manual phone
punch as well. ⚠ DECISION.

### B. Moving the check to the phone means trusting the phone

Today `branch_geofence.py` checks **on the server** that a phone punch was made
near the branch, which is why the server receives coordinates at all. If the
Inside/Outside test moves onto the phone, the server can no longer verify it — it
receives an assertion and must believe it.

That is a genuine security trade made for a genuine privacy gain. The
mock-location flag (`is_mock`) covers deliberate spoofing apps but not a modified
build of our own app.

Worth stating to counsel and to the client plainly rather than discovering later:
**presence checking on the phone is more private and less verifiable.** Both are
true at once. ⚠ DECISION on whether that trade is acceptable, and whether the
manual punch keeps its server-side check while the automatic one does not.

---

# Counsel's second answer, 18 Dec 2026 — questions 1, 2 and 3

Relayed by Surbhi. Three of the six questions in `01e-counsel-followup.md` are answered.
**Questions 5 (coordinates already stored) and 6 (scan of the signed sheet) are still
unanswered.** Question 4 (how long to keep an unconfirmed note) was decided by Surbhi
instead — see `00-decisions.md` decision 12.

## 1. The wide window — APPROVED, with two lines to add

> "Wide punch window (~23 hours) is defensible because it is a local boundary check only
> (no coordinates stored) and stops automatically as soon as Exited fires."

So the approval rests on **two conditions, not on the width itself**:

- the check is **local only and stores no coordinates**, and
- it **stops as soon as Exited fires**.

Both are already decisions of ours (counsel's 17 Dec refinement, and Surbhi's decision 2).
They are now load-bearing for the legal position, not just design preferences. If either
is ever weakened, the window is no longer defensible and must be narrowed.

**Two short lines to add to the employee copy:**

> "We do not see or save where you go outside work"

> "You can say no and use the normal punch or attendance machine instead — saying no will
> not cut your pay."

## 2. New joiners and people who decline — ANSWERED

> "New joiners: A separate, clearly labelled bilingual sheet in the joining packet
> works — never bury it inside a long contract."

> "Existing staff who decline: Treat a refusal as final; do not repeatedly re-prompt them
> (only send a neutral notice during a major policy update or annual refresh)."

- A joiner's acknowledgment **may** travel in the joining packet, but as a **separate,
  clearly labelled, bilingual sheet**. Never a clause inside the contract.
- A refusal is **final**. No re-prompting. The only exception is a **neutral** notice at a
  major policy update or an annual refresh.

This confirms the working assumption we had already recorded, and adds the bilingual and
separate-sheet requirement, which is new.

## 3. The trust trade — SOUND, with three conditions

> "On-device check (less verifiable, more private) is sound because no raw coordinates are
> stored on the server — just keep human review before any pay impact, let employees see
> and dispute times, and log who edits what and why."

Sound, provided all three hold:

1. **Human review before any pay impact.** Already PRIV-11 and Surbhi's decision that a
   departure note never writes a punch.
2. **Employees can see and dispute the times.** Already in the design — the note appears on
   the worker's own day and opens the existing fix sheet.
3. **Log who edits what and why.** **This one is NOT clearly met and needs the engineer and
   the security engineer to rule on it.** What I verified on `origin/dev` on 18 Dec:
   attendance corrections are stored on Attendance Request with `owner` (who raised it),
   `reason` and `explanation` (`attendance_correction.py:1225`), and Frappe's own Version
   rows record changes. There is **no dedicated audit DocType** for corrections, and I did
   not verify that the approver and their reason are recorded in a way that survives.
   **Status: partly met, not proven. Not "met".**

This also means residual risk **R1** can now be closed once condition 3 is satisfied —
counsel has accepted the trade itself.
