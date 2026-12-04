---
slice: 096-manager-bulk-attendance-fixes
artifact: 01a-ux-opportunities
author: hrms-ux-designer
date: 2026-12-04
status: draft
inputs: [086 brief, 01a, 01b; 060 brief; portal.js and attendance_correction.py and held_team.py at origin/dev 4fa61064; memory notes on DTC]
---

# 096 A manager fixes more kinds of attendance in bulk: opportunities scan

**Risk tier I suggest: 1.** It files requests that can move pay and it touches who may act. Recommendation only.

## Bottom line

1. **Today only held days can be fixed in bulk.** Every other kind of fix is one person, one day, one form. (proven, code read)
2. **Bad news first, in bold: the server already accepts a date range, but no screen sends one.** `raise_for_report` takes `to_date`. The month page (`acSubmit`) and the Whole team form (`trSubmit`) both send only `from_date`. So "one person wrong-Absent for a week" costs five forms for no reason a user can see. (proven)
3. **The cheapest first step is not a new bulk screen.** It is a "to" date on the form that already exists. That alone fixes the week-for-one-person case.
4. **For "many people, same reason" the 086 pattern carries over, with one change.** 086 refused one shared TIME because no two people leave at the same minute. A shared REASON ("reader down at Pitampura", "outdoor duty, site visit") is true for all of them. HR still decides each request.
5. **We do not know how common each kind is.** DTC numbers exist for held days and for one reader outage. None exist for On Duty, wrong Absent or wrong status filed by managers. **Count before building.** See section 6.

## What I read, and what I did not

- **Read (proven):** `git fetch origin dev` → `4fa61064`. `portal.js` (`trChips`, `trDay`, `trAskForm`, `trSubmit` ~17483-17735; `acForm` and `acSubmit` ~7685-7815; `hdl*` from 17775), `attendance_correction.py` (`REASONS` line 91, `raise_for_report` 2443, `_refuse_outside_filing_window` 1664, `manager_filing_window_days` 1530), `held_team.py` (header, `MAX_ROWS = 50`). Docs: 086 brief, 086 `01a`, 060 brief (§1, §7). Memory notes on DTC.
- **Not run:** no sign-in, no screenshots, no measuring. Everything under "today" is **code reading, not a running page**. No login or tenant looked at. 086's `01b` and `prototype-v2.html` I did not open again: the 086 brief and scan already say what they decided, and this scan needs only that. [not checked]
- **Not checked:** whether HR's approval turns an Absent day into Present for each reason (`REASONS` carries a "becomes" value per reason; I did not trace the controller). The tenant's filing-window value at DTC. How many manager-filed requests DTC has by reason.
- **Correction to an older note:** the 060 brief talks of a two-working-day window. The code now says **blank means no limit** (Surbhi, 18 Oct 2026, `attendance_correction.py` 1533). What DTC has set is not checked.

## 1. What a manager does today (code reading)

Surfaces I searched: Whole team page (`tr*`), month page "Ask HR to fix this day" (`acForm`), held-day form (`acHeldForm`), `held_team.py`. Desk: no bulk manager path (confirmed by the brief; I did not search Desk myself).

| Case | Route today | Taps (my count, an estimate, not timed) |
|---|---|---|
| **Held days, many** | Whole team → Held chip → type a time and a reason per row → Send N (086) | one pass; this is the part that is done |
| **Reader dead for a store, one day, 15 people** | Whole team → pick the day → chip "Absent" → on each row "Ask HR to fix" → choose a reason → type a written reason (required) → Send. Repeat 15 times. People who punched once before the reader died are Held, a different route | about 4 taps and one typed sentence per person: **60 taps and 15 sentences** |
| **A team on outdoor duty, 1 day** | Same as above with the reason "On Duty" or "Field Work". The reason list has both (`REASONS`) | same: 4 taps and a sentence per person |
| **One person, wrong Absent for 5 days** | Month page → tap a day → reason → written reason → Send, five times. The server would take one request for the range, the form does not offer it | about 5 taps and a sentence per day: **25 taps, 5 sentences** |
| **Wrong status or a late mark** | One day, one form, as above | per day |

What stays true in all of these (proven): only direct reports; a written reason on every request filed for someone else (ALV-418); HR decides each request; your name goes on it; a day the manager raised cannot be approved by the manager.

What the manager is told about the result: a toast "Sent to HR. They will confirm or reject it." (proven, `trSubmit`). No count, no per-person result, since each press is one call.

## 2. How competitors handle it

Source: web searches on **4 Dec 2026**. I read the help-page titles and the search summaries. I did not open each page or see any product running. Menu names differ between articles.

| Product | What I found | Label |
|---|---|---|
| **Keka** | "Bulk Regularisation": pick date range and status, tick people or select all, Regularise. Manager and HR. The confirm says it **skips the normal approval**. Record shows "R". Also "regularise on behalf of employees". One search summary said the help pages cover the biometric-outage case; I did not confirm that from the page | read (summary) [Bulk Attendance Regularisation](https://help.keka.com/hc/en-us/articles/39946611032721-Bulk-Attendance-Regularisation) |
| **greytHR** | Manager "Bulk Override" tab in Attendance Muster, **if the admin turns it on**. "Date wise": pick one date, tick people, set status or times, "Override Now". "Employee wise": one date range for several people. Admin has the same under Manual Override. No review step was described | read (summary) [Override in bulk](https://www.greythr.com/help-ess-web/attendance-activities/override-attendance-bulk) |
| **Zoho People** | Employee raises a regularisation, manager or admin approves it, from Approvals. On Duty is its own request type with its own approval. I found **no bulk raise by a manager**. A bulk import API for punches exists. Zoho Payroll lets an admin regularise one person at a time | read (summary) [Managing regularization](https://help.zoho.com/portal/en/kb/people/administrator-guide/attendance-management/operations/articles/managing-regularization-requests), [On Duty](https://help.zoho.com/portal/en/kb/people/administrator-guide/attendance-management/operations/articles/managing-on-duty-requests) |
| **Frappe HR standard** | "Employee Attendance Tool": mark many people for **one date** (Present, Absent, Half Day, Work From Home), HR Manager only. "Attendance Request": **one person, a date range**, HR roles submit. I found no manager bulk | read (summary) [Employee Attendance Tool](https://docs.frappe.io/hr/employee-attendance-tool), [Attendance Request](https://docs.frappe.io/hr/attendance-request) |
| **Darwinbox** | Search returned no Darwinbox page. **Not found is not the same as "they do not have it"** | not found |

What this says (inferred): two shapes exist in the market. "One date, many people" (greytHR date wise, Frappe tool) and "one person, many dates" (greytHR employee wise, Frappe Attendance Request). Both match our two gaps. Keka and greytHR let the manager write the result straight in. Zoho and Frappe keep a review step but do not offer a manager bulk.

## 3. What not to copy

- **Keka's skip-HR bulk and greytHR's "Override Now".** Pay can move. HR decides each request, as 086's brief §3a settled. I describe the alternative below, I do not recommend it.
- **One status or one time stamped on many people.** A shared reason is fine. A shared time is not (086 decision 2).
- **A manager "who forgets most" view.** A watch view (product-context §6).
- **Reminders and nag loops** to managers.

**The alternative, and its cost (for Surbhi to decide, not recommended).** Skip HR for a small set of reasons, for example "reader down" on a day HR has marked. Cost: a wrong tick sets 15 people Present and goes straight to pay. 060 assumed pay is by attendance with unmarked days as Absent at DTC [060 assumption, not checked today]. The cost of keeping HR in the loop is 15 approvals for HR. That cost is real. See idea H2.

## 4. Ideas by persona

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **Line manager** | **M1. A "to" date on the form that exists** (month page and Whole team). One request for a week. The server already takes it | Fix a run of wrong Absents in one go | `acSubmit` and `trSubmit` send `from_date` only; `raise_for_report` takes `to_date` | S |
| Line manager | **M2. "Same reason for these".** On the Whole team page, tick rows (Absent, short hours, any flagged day), one reason from the list, one written sentence, one bar "Send 15 to HR". One request per person-day through `raise_for_report`. Result per row | Reader dead; team on duty | 086's `hdl*` bar and `send_held` do exactly this for times. Same cap of 50 | M |
| Line manager | **M3. A day-level start: "Select everyone Absent on 12 Nov"** (a button inside M2, no new page) | The outage case starts from a date, not a person | greytHR "Date wise" | S |
| Line manager | **M4. Result per row after sending**: "13 sent. 2 not sent: Ravi already has a request" | No silent partial success | 086 AC and OPS-40/41 | S (reuse) |
| Line manager | Held rows and other rows in one send | One pass for a mixed day | Reader outage leaves both Absent and Held people | M. **Leave out**; keep held times in their own bar |
| **HR Manager** | **H1. Each request says "Filed by Sakshi Verma, 1 of 15 in one go, same reason"** | Context to decide | 086 did the same with a one-line stamp | S |
| HR Manager | **H2. Decide the 15 together when they are the same.** Today HR approves each | Cost of keeping HR in the loop | 085 rejected bulk approve for **held** days, because each time is different. A same-reason batch is a different case | M. ⚠ DECISION for Surbhi, owner PM. I do not recommend it before M2 shows how big the queue gets |
| HR Manager | **H3. For a store-wide outage, HR does it, not the manager.** A reader outage is the store's event, not a manager's. HR already repairs these (Pitampura, Nov) | Right owner for a big event | `dtc-feed-outage-vs-leavers` | none new, or a link from the manager's page: "More than 15 people? Tell HR" [inferred] |
| **Employee** | **E1. Day sheet says "Sakshi Verma asked HR to fix this day. HR will decide"** and what it was (reason only) | Knows a fix was sent in their name; one-way rule | Spec G13: nothing tells an employee today, no email or push | S. Check the wording already built in 087 |
| Employee | **E2. A fix filed in bulk must not make an employee's day worse unseen.** Bulk only asks to move a day UP (Absent to Present, On Duty). Anything that lowers a day stays out of bulk | One-way rule | product-context §2 | none (a rule, not a screen) |
| Frontline employee, phone | Nothing in this slice. The manager's phone is the bulk screen (060 assumes branch heads use phones) | | 060 assumption | none |
| **CXO** | Nothing. No names, no count of "who needed fixing" per manager. Nothing new | Keep out of watch views | product-context §6 | none, leave out |

Phone for M2: one person-day per card, a tick the size of the card, reason and sentence once in a fixed bottom bar, tap targets 44 px, field text 16 px (nfr-budget §7). Not designed yet.

## 5. Questions the brief must answer

| # | Question | My recommendation | Why it changes the design |
|---|---|---|---|
| Q1 | **Direct reports only?** | Yes, same as 086 and 17 Oct | A permission rule (Tier 1) |
| Q2 | **A shared reason sentence for the whole batch, or one per person?** | One shared sentence, shown on every request. Each request still carries the manager's name. A per-person sentence would make a 15-row form tall (086 `01b` v2 learning: price a field by the number of rows) | ALV-418 wants "a reason on every request". A shared sentence satisfies it only if counsel agrees. ⚠ DECISION, owner Surbhi |
| Q3 | **Which reasons may go in bulk?** | Start with the ones that move a day up: Missed Punch Both Ways, Marked Absent by Mistake, On Duty, Field Work, Training, Work From Home. Not "Other" | E2, and "Other" needs its own words per person |
| Q4 | **Does a range count against the employee's monthly limit?** | 086 said held-day requests never count. Ordinary ones do. A five-day request may count as one or five. **Not checked.** Engineer to say | The employee's allowance |
| Q5 | **Cap per send** | 50 rows, as 086 | Time of one request (086 OPS-39..41) |
| Q6 | **Filing window** | Whatever the tenant set. Blank means no limit. M2 must show the oldest day allowed and hide rows outside it, as 086 does for time boxes | A button that fails on click is worse than none |

## 6. What is genuinely common at DTC (evidence I have)

| Kind of fix | What I found | Label |
|---|---|---|
| Held days (odd punch) | 355 in 1-16 Nov (182 one-punch, 173 three- or five-punch), about 76 double scans (086 brief, Surbhi's count) | proven by the 086 brief, not re-counted by me |
| A reader outage | Pitampura: 15 people share a last punch of 10 Nov, 12 share 12 Nov; feed dead from 13 Nov; **about 480 false absences** (memory, read-only measure 23 Nov) | proven in the note; I did not re-measure |
| Worked days stored Absent by a system fault | ALV-573: 429 days, every branch, found 4 Dec | proven in the note. This is an engineering repair, **not** a manager's bulk request |
| On Duty, Training, Field Work by team | **No count found.** 060 listed "bulk apply for a branch-closed day" as later, **if** data shows one manager filing the same date for three or more people | not checked |
| Wrong status, late mark | No count found | not checked |

**Read:** the two big DTC cases (held days and the outage) are already handled or are HR's. The cases this slice would cover (On Duty, wrong Absent, wrong status by a manager) have **no number**. Before the PM writes the brief, one read-only count would settle it: Attendance Requests filed by a manager at DTC since go-live, by reason, and how many people-days share one manager, one date, one reason. That is the 060 trigger. **Kill criterion I suggest:** if fewer than 3 same-date, same-reason filings per month exist, build M1 only.

## 7. The smallest thing that could work (rungs)

| Rung | What | Verdict |
|---|---|---|
| Already there | Month and team forms; server range | Covers one-by-one |
| Configuration | None changes a form | n/a |
| **Customisation (UI only)** | **M1: a "to" date** on both forms | **Recommend first.** No new server code if the range already passes the server checks. [engineer to confirm: window check uses `from_date` only] |
| New code, small | M2 + M3 + M4: tick rows, one reason, one bar, per-row result, a wrapper beside `send_held` that loops `raise_for_report` | Recommend only if the count in section 6 shows the need |
| New DocType, new app | None | Rejected |

## 8. Subtract pass

Removed from my first list: a mixed held-plus-other send; a home card "days to fix"; a per-manager count; a suggested reason ("looks like an outage") from the data (it would be an AI-style guess on pay, and the evidence is the punches); a bulk Desk screen. Kept: M1 to M4, H1 to H3, E1 and E2.

## Next step

Hand to `hrms-product-manager`. Ask Surbhi Q2 first (a shared reason sentence and ALV-418). One read-only count at DTC (section 6) before the brief decides whether M2 is worth building. No prototype in this mode.
