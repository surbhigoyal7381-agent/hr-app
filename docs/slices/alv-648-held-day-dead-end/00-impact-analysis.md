# ALV-648 — a Held day whose scans already pair is a dead end on the phone

Reported by the team with a screenshot, 11 Dec 2026. Screen fix only; approved by Surbhi
the same day. The second fault below is **not** in this change.

## What went wrong

The employee opens a Held day on the phone. The panel says **"One scan is missing"**,
offers **Add missing time**, takes a time, a reason and the proof photo — and the send is
refused:

> That would leave a scan missing on this day. A day with one scan missing takes one time.
> A short day takes two: when you came back and when you left.

There is no second thing to try. The day cannot be fixed from the phone at all.

## The case, proven

`ppj.dev.alvoraa.co`, **AK Jewellers Pvt Ltd**, **Deepak Dhillon (PPJ-0331)**, **28 Nov 2026**.

| Read | Value |
|---|---|
| `tabAttendance` HR-ATT-2026-50705 | status `Held`, `working_hours` 0.00, `out_time` empty |
| counted scans (`punch_fix.counted`) | 2 — IN 10:21, OUT 20:00 |
| `punch_fix.day_sheet` | `held=True`, `short_day=False` |
| proof file `f9724467a2` | uploaded 12:17:22, attached to nothing — the send was refused |

His 12:12 send for 2 Dec (one scan) went through as HR-ARQ-26-12-00115, so the account and
the proof upload both work.

## Cause — two places disagree about how many times a day needs

**The screen**, `public/js/ess/portal.js`:

```js
var canAdd = !locked && !waiting && (d.held || d.short_day || odd) && ...
html += (d.held || odd) ? "One scan is missing." : "Your day is short: ..."
```

`d.held` alone opened the button, and `pfxNeeds()` then asked for exactly one time.

**The server**, `punch_fix.py:580`, `_keep_to_what_can_be_added()`:

```python
if (len(logs) + len(types)) % 2:
    frappe.throw(_("That would leave a scan missing on this day. ..."))
```

A day must end with an even number of scans. 2 + 1 = 3, so it refuses.

Two times would not help either: `can_be_short()` returns False when the status is Held, so
the two-time path refuses as well. Such a day had **no** route through the phone.

A Held day with **no** counted scans (HR set the only one aside) was the same dead end: 0 + 1 = 1.

## Why a Held day can hold an even number of scans

`held_day.hold_odd_punch_day` runs only on insert (`doc.is_new()`), so a day is never re-judged.
Two routes seen in live data:

- **ppj.dev, 28 Nov** — HR (Kamal Gupta) typed the OUT 20:00 straight into the Desk on 1 Dec
  (`EMP-CKIN-12-2026-000001`, `alvoraa_fix_added_request` empty, no approved request behind it).
  `held_day.release_on_machine_punch` only acts for a **machine** account
  (`field_app_access.files_as_machine`), so a punch HR types never releases the day.
- **DTC live, 6 and 8 Dec** — a real machine punch just after midnight, which belongs to this
  shift day by ALV-402's rule (HR-EMP-00352: 06 Dec 10:27:29 and 07 Dec 00:57:05).
  `release_on_machine_punch` reads `get_datetime(doc.time).date()` — the punch's **calendar**
  date — so it tests the 7th, which is not held, and never looks at the 6th, which is.

In every case read, the scans pair. The hold itself is stale, and the day is unpaid.

## Scope — all seven production sites scanned 11 Dec 2026 with `punch_fix.counted`

| Site | Held days | Would be refused |
|---|---|---|
| dtc.alvoraa.co | 456 | **8** (7 people, 6 and 8 Dec 2026) |
| alvoraa.co, demo, aahr, grace, teemac, tft | 0 | 0 |
| ppj.dev.alvoraa.co (dev demo) | 29 | 2 |

Raw SQL suggests 56 on DTC; folding repeat scans (`fold_repeat_scans`) gives the true 8.
The number grows on its own — every late or after-midnight punch on a held day adds one.

## The change

Screen only. No server file, no DocType, no migration, no data touched.

| Place | Before | After |
|---|---|---|
| `acPfPaint` `canAdd` | `d.held \|\| d.short_day \|\| odd` | `odd \|\| d.short_day` — the Held label alone never opens it |
| `acPfPaint` message | `(d.held \|\| odd)` chose "One scan is missing" | `odd` chooses it |
| `acPfPaint`, new arm | nothing was said | "… scans on this day already go in and out … Ask HR to look at it." Third person when a manager is looking (`acPf.who`) |
| `acHeldBox` (HR's card) | always "One punch is missing" when the count is not 1 | says "no punch is missing" when the punches pair |
| `hdlRow` / `hdlPhoneRow` (manager's held list) | "1 missing" and the button | "Scans already pair · needs HR", no button |

`pfxNeeds()` is unchanged on purpose: a short day still takes two times, everything else one,
and a manager's row (`hdlD`) carries no `short_day`, so it stays a one-time add.

## Impact

**Functional.** The only behaviour that changes is a Held day whose counted scans are even
(or zero). An odd day, a short day, a locked day, a waiting or approved request: all unchanged,
and each has a test that passes on both the old and the new code. No other module reads these
functions — `pfxNeeds`, `canAdd`, `hdlPairs` are local to `portal.js`.

**Personas.** Employee: no longer walks into a refusal, and is told to ask HR. Manager: the
same, on the held list and on the third-person panel. HR/CXO: the held card stops claiming a
punch is missing when none is — that claim was sending HR to look for a punch that does not exist.

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | One modulo on a list already in memory. No new query or payload. |
| Security | neutral | No permission, endpoint or payload changed. The server's rule is untouched and still the only gate. |
| Reliability | **improves** | A guaranteed refusal is replaced by a sentence. One class of dead end removed. |
| Scalability | neutral | Per-row arithmetic, no new fetch. |
| Maintainability | **improves** | The screen now derives the ask from the scans, the same fact the server judges, instead of a status label that nothing re-judges. |
| Data integrity | neutral | Nothing is written. **The stale Held status is not repaired by this change.** |
| Compliance / privacy | neutral | No new field is shown or sent. |

## Tests

16 new checks across three suites. **11 fail on the code at `HEAD` and pass on the new code**;
the other 5 are deliberate guards against over-correcting (an odd held day keeps its button, the
panel and card are actually drawn) and pass both ways by design.

| Suite | Result |
|---|---|
| `portal_punchfix_simplify_test.js` | 67 passed, 0 failed |
| `portal_held_team_086_test.js` | 61 passed, 0 failed |
| `portal_correction_test.js` | 86 passed, 0 failed |
| 8 other portal suites re-run | 0 failed |
| `scripts/check_app_integrity.py` | 1197 checks, OK |
| `scripts/check_portal_handlers.js` | all reachable and callable |

Not checked: `scripts/check_portal_trays.js` browser half — `playwright` is not installed on
this machine. Its static half passed (35 fixed elements, 0 problems) and no fixed element was
touched. No browser pass on a real phone yet.

## Not in this change

1. **The day should not be Held at all.** It is unpaid, with 0 hours, though the scans pair.
   Two faults behind it: `release_on_machine_punch` ignores punches that are not from a machine,
   and it reads the punch's calendar date instead of its shift day (ALV-402). That touches pay,
   so it needs its own change and its own decision.
2. **The 8 DTC days and 2 ppj.dev days are not repaired.** They still read Held and unpaid.

---

# Part 2 — the pay fix (approved 11 Dec 2026)

Surbhi: "go ahead with the pay fix too", then chose a Release button for HR, and a dry run
before any repair.

## Fault A — the release read the wrong day

`held_day.release_on_machine_punch` read `get_datetime(doc.time).date()`, the punch's
**calendar** date. A punch belongs to the day its **shift started** (ALV-402) - the rule
`_day_logs`, the pay engine, the reports and every screen already follow. So leaving at 00:57
after a 10:27 start was tested against the next morning, which is not held: the held day was
never looked at.

```python
date = getdate(shift_day(doc))          # was: get_datetime(doc.time).date()
```

`fetch_shift` stamps `shift_start` in `validate` (hrms `employee_checkin.py:58`), so it is set
by the time this `after_insert` hook runs - read in source, not assumed. A punch that matched
no shift keeps its calendar date, exactly as before. Machine-only is unchanged: SEC-5 still holds.

## Fault B — nobody could release a day whose punches already pair

Slice 085's **SEC-5** says on purpose that a phone punch and an HR-typed punch never release a
day by themselves (abuse case A1: a one-punch held day, phone-punched from home at 23:00). That
is right, and was not widened. But it left those days with no door at all:

- HR cannot edit the status: `status`, `working_hours`, `in_time` and `out_time` are all
  `allow_on_submit: 0` on Attendance (read from `attendance.json`).
- HR cannot approve a request either: `note_held_day` refuses a held-day request without a
  missing time, and on a paired day there is no missing time to give.

So a new, explicit human door: **`held_day.release_paired_day(employee, date)`**.

| | |
|---|---|
| Who | A reviewer - `frappe.has_permission("Attendance Request", "submit")`, the same right that lets somebody approve a punch fix, which is the other way a day is released |
| Scope | `attendance_correction._refuse_outside_scope` - the employee must be inside what the caller looks after |
| Never your own | `access.refuse_own_decision` (SEC-9). No role is exempt |
| Only the stuck shape | Refuses a day still missing a scan, a day that is not held, and a day with no shift. It is not a way to pay an odd day without a proper fix |
| The hours | `worked_out(row)` from the day's own punches - the same function HR's approval and the machine release run. No figure is taken from the client |
| Recorded | `alvoraa_release_how = "HR decision"`, `alvoraa_release_by` = the user, `alvoraa_release_on` = now, plus a security-log line. The slip is re-priced after commit |

On screen: on the held card, when the punches pair, a **Release this day** button on the right
with "The hours are worked out from the punches above." It confirms first, because it changes
pay. Never shown on your own day, never to a non-reviewer, never while a request is waiting.

## Impact — part 2

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Fault A: same queries, one different date. The endpoint is one day, on demand. |
| Security | **improves, with a new surface** | SEC-5 is unchanged and still machine-only for automatic release. The new endpoint is POST-only (ALV-411), and carries the three gates `decide` uses. It is a new door that changes pay, so it is the part most worth a second pair of eyes. |
| Reliability | **improves** | A day stuck for ever now has a route out. Fault A stops new ones appearing. |
| Scalability | neutral | One row, one day. |
| Maintainability | **improves** | One fewer place that disagreed with ALV-402's day rule. |
| Data integrity | **improves** | A stale Held label that contradicted the day's own punches can now be corrected, and every correction is attributable. |
| Compliance / privacy | neutral | No new personal data. Each release names who did it and when. |

## Tests — part 2

| | |
|---|---|
| `test_held_day_085.py` | **52 passed, 0 failed** (was 45 before this change) |
| New: machine punch after midnight releases the right day | **fails on the old code** - the day stays Held and unpaid |
| New: it does not release the next day | guard |
| New: HR releases a paired day, hours 9.5 from 09:00-18:30, recorded as "HR decision" by that user | new behaviour |
| New: a day still missing a scan is refused | **fails with the guard removed** |
| New: a day that is not held is refused | new behaviour |
| New: a non-reviewer is refused, with a control proving a reviewer may | **fails with the guard removed** |
| New: nobody releases their own day, with a control | **fails with the guard removed** |
| `portal_correction_test.js` | 90 passed, 0 failed; 2 of the new button checks **fail when the button is removed** |
| 9 other portal suites | 0 failed |
| `check_app_integrity.py` | 1199 checks, OK |
| `check_api_paths.py` | every front-end API path resolves |

The three guard removals were done one run at a time, the failures read, and the file restored
from a snapshot taken immediately before - after an earlier restore from a **stale** snapshot
silently undid two edits, which the tests then caught.

## The repair — dry run only, nothing changed

`scripts/alv648_release_paired_held_days.py`. Dry run is the default; `--apply` is refused
unless a dry run with the same undo file found the **same day names**. The undo list is flushed
to disk before any change. Each row gets a Comment naming the run and what it was before.

Run 11 Dec 2026 against the live sites, read-only:

**dtc.alvoraa.co — 8 days, none in a final slip**

| Employee | Name | Day | Punches | Becomes | Hours |
|---|---|---|---|---|---|
| HR-EMP-00352 | Lucky Soni | 2026-12-06 | 10:27, 00:57 | Present | 14.49 |
| HR-EMP-00354 | Mintoo Kumar | 2026-12-06 | 10:24, 00:59 | Present | 14.57 |
| HR-EMP-00490 | Ashutosh | 2026-12-06 | 11:20, 00:58 | Present | 13.63 |
| HR-EMP-00616 | Vineet Singh | 2026-12-06 | 10:31, 00:57 | Present | 14.43 |
| HR-EMP-00464 | Bhupendra | 2026-12-08 | 09:43, 00:47 | Present | 15.06 |
| HR-EMP-00481 | Aryan | 2026-12-08 | 10:24, 00:47 | Present | 14.38 |
| HR-EMP-00488 | Ashutosh Verma | 2026-12-08 | 09:37, 00:47 | Present | 15.16 |
| HR-EMP-00490 | Ashutosh | 2026-12-08 | 10:00, 00:47 | Present | 14.78 |

**ppj.dev.alvoraa.co — 2 days** (Deepak Dhillon, 19 Nov 09:40-23:00 → 13.33 h, and
28 Nov 10:21-20:00 → 9.64 h, the day in the screenshot).
**dev.alvoraa.co, amata.dev — 0 each.**

Every one is a night finish just after midnight: fault A, exactly as diagnosed.

## Not done, and waiting on a decision

1. **Nothing is applied.** The 10 days are still Held and unpaid.
2. **Nothing is pushed.** Local only.
3. **No browser pass on a real phone**, and the `check_portal_trays.js` browser half could not
   run (`playwright` not installed here). Its static half passed, 35 fixed elements, 0 problems.
4. **No feature video** for the new Release button yet.
