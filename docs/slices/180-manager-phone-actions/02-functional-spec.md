---
slice: 180-manager-phone-actions
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-15
status: draft (revised 15 Dec 2026 after the v3 prototype, the I12 cut, the OPS-R1 measurement and Surbhi's decisions on OQ-1, 2, 3, 9, 16)
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 01b-ux-design.md, prototype-v2/index.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md]
---

# 180 - Functional spec: Whole team becomes the work page; grooming moves into the person's card

Risk tier: **2 for the build, with a separate security review (06)**. Surbhi accepted this on 15 Dec (OQ-2, closed). If any grooming rule changes, it becomes Tier 1 and goes to counsel.

## 0. Bad news first

1. **CLOSED 15 Dec.** The ⚠7 contradiction was the orchestrator's mis-report of the designer's recommendation. Surbhi re-decided on the corrected question: filters are **not** folded in this slice (a later slice). US-15 is dropped. The 200%-text first-day target is not claimed.
2. **The "counts first" order is a real template change, not a given.** On the real page the filter bar `#tr-bar` sits **above** the chips `#tr-chips` (`policies.html` lines 36-37 at `origin/dev`; the prototype's "TODAY" screen draws it that way too). The new design needs chips above filters. That is a template move, in US-2.
3. **Two sources disagree on what to do with an old reply.** OPS-R14 says the new JS should fall back to a *name* match if `not_in` has no id. 01c SEC-3 says never match by name. I follow SEC-3: no id means no card (OQ-8).
4. **CLOSED 15 Dec (⚠11).** An HR Manager who is also the direct manager gets the card with the manager wording, including the manager sentence "HR will talk to Rohit about it. You do not need to do anything.". No money, no HR buttons, no extra pointer. (`month_lines` still calls her viewer "hr" and returns rupee figures: the card must not draw them. AC-66.)
5. **Timing is now measured (07 §3a), with one honest catch.** Warm p95: `grooming.today` 71 ms, `month` 113 ms. **The first `grooming.today` call on a fresh worker took 551-599 ms in 5 of 5 cold runs, over 500 ms.** It is once per worker after a deploy or cache clear, not per card (the 07 author inferred this; not proven). Option A stands, no server change. Not measured: 20 vs 100 reports, month-end data, HR in scope, concurrent managers, the real server.
6. **Not checked by me:** no bench, no dev site, no production, no prototype click-through (I read the prototype's text with grep). All code facts below are from `origin/dev` at **`11035b63e`** (fetched 15 Dec 2026, same commit the other documents read), by `git show` and `git grep`.

Label key: **Confirmed** = I read it in the source (file and line given). **Stakeholder** = said by Surbhi or in a slice document. `[ASSUMPTION]` = my guess. **Recommendation** = my proposal.

## 1. Cross-module reach

| Area | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, all of it** | `grooming.py` (one line), `portal.js`, `panels.css`, `frame.css`, `policies.html`, tests |
| `hrms`, `erpnext`, `frappe` | No code change. Standard Frappe HR has no grooming. Not searched in `hrms` for a grooming feature: the DocType `Grooming Mark` lives in `alvoraa_portal` (`doctype/grooming_mark/`) | Confirmed for where it lives; "nothing standard to reuse" is **not checked** in `hrms` |
| `alvoraa_goals` | Read only | `get_effective_manager` (`alvoraa_goals/permissions.py:64`) decides who may open a scorecard |
| `alvox_compensation` | No | - |
| New app / DocType / endpoint | **None** | - |

HRMS domains touched: **attendance** (Whole team page), **org structure** (who reports to whom decides the card), **payroll** (a mark takes money off pay; rules unchanged). Not touched: leaves, appraisals, goals (the Team View tile's "Check-in history" button gets a CSS fix only), learning.

Personas (CXO, HR Manager, Employee, plus the branch head). See §7 for the matrix.

## 2. Question the ask

- **Symptom or cause?** The brief traces the clutter to a measured cause: one card, one button per clocked-in person (9,676 px before the first day to fix at 80 reports, 01a §2). It is not a guess. Good.
- **What decision does the screen drive?** The branch head fixes held and absent days. The system cannot act for them (a fix goes to HR to approve). The grooming mark is a deliberate human act and stays so (§ Compliance 4).
- **One real doubt.** All action frequencies and DTC report counts are assumed (brief Q6, not answered). The structure does not depend on them: the first screen no longer grows with team size.

## 3. Gap analysis

| # | Requirement | What exists today at `11035b63e` | Verdict | Cost |
|---|---|---|---|---|
| G1 | Whole team opens on work, no grooming | `trOpen` calls `gmToday()` (`portal.js:19481`); `#gm-today` sits first in `ac-team` (`policies.html:36`) | **Extend** (customise): delete the call and the host `div`; delete card code only used by it | S |
| G2 | Chips above filters | `#tr-bar` then `#tr-chips` (`policies.html:37-38`) | **Extend**: move one line of template | S |
| G3 | Grooming for one person inside their card | Server: `grooming.today` (`grooming.py:1213`), `mark` (`:1134`), `undo` (`:1147`), `raise_with_hr` (`:821`). Month call returns `grooming` key via `month_lines` (`attendance_correction.py:845`, `grooming.py:1324`). Browser: sheet `gmOpen`/`gmPaintSheet`/`gmConfirm`, words `GM_WORDS`, review wording `gmReview` | **Extend**: one new card renderer in `portal.js` that reuses the sheet and words. **No new endpoint** (01b ⚠3) | M |
| G4 | Card matched by id, not name | `not_in.append(t.employee_name)` (`grooming.py:1254`) - names only | **Extend**: server, one line. This is the **only server change** | S |
| G5 | Find a person on Team View | Team View draws tiles with no search (`renderTeamData`, `portal.js:17581`; `team.html`). The Attendance picker has a search (`acPickBuild`) but is a different page | **Extend**: browser-only box and filter; no call, nothing stored | S |
| G6 | Counts not red | `.nav-badge{background:var(--red)}` (`frame.css:208`). `.nav-badge.nf-count` already primary (`panels.css:1490`) | **Configure-level CSS**: change one rule; keep `.nf-count` | S |
| G7 | 44 px day-name and Back buttons on a phone | `.tr-open` has no min-height (`panels.css:2618`); `.sc-back-btn` padding only (`panels.css:1785`) | **Extend**: CSS | S |
| G8 | Buttons wrap, no overflow | `.btn` is `white-space:nowrap` (`panels.css:226`; 07 says line 226, design says 230 - I read 226 as the rule start); `.sc-stat` flex wins over the phone rule (`panels.css:393` vs `1795`) | **Extend**: shared CSS, reaches ~323 `btn` uses (07 OPS-R7). Surbhi: in scope | M (risk) |
| G9 | Words wrapped for Hindi | `drT` exists (`portal.js:17838`); grooming block has 0 `drT(` (01a) | **Extend**: wrap new and touched strings. No Hindi text | S |
| G10 | Manager told who hit 3 marks | Only HR is told (`notify_flag`, `grooming.py:1075`) | **Drop** (⚠5, Surbhi: HR bell stays the only alert) | - |
| G11 | Searchable grooming sheet, tile badge, "Marked today" list, Whole team count line | Brief Q2(b) design | **Drop**: replaced by her 15 Dec change | - |
| G12 | Fold five filter boxes into one row | Not drawn | **Drop** from this slice (Surbhi, ⚠7 corrected). A later slice | - |
| G13 | Timings and queries at 100 reports | Measured 15 Dec on a throwaway stack (07 §3a). The 20-vs-100 flat-query test (OPS-R3) is still to be written | **Build new (tests only)**: OPS-R3; OPS-R1 met | S |

Single source of truth: `Grooming Mark` records (via `grooming.today` and `month_lines`). The card holds nothing of its own.

**Subtract pass (first look):** no new DocType, field, status, endpoint, cache, setting, flag or state was needed. See §16.

## 4. Process flow

### 4a. The branch head's day (plain words, with unhappy paths)

```mermaid
flowchart TD
  A[Sanjay opens Attendance, then Whole team on his phone] --> B[First screen: count chips, filters, first day to fix]
  B --> C{Anything to fix?}
  C -- No --> Z[Done. No grooming on this page]
  C -- Yes --> D[Tap the day, Ask HR to fix, pick reason, send]
  D --> E{Does the report have a login?}
  E -- Yes --> F[Report sees the request in their own month. HR decides]
  E -- No --> G[Manager tells the person; HR still decides]
  D --> H{No answer / offline?}
  H -- Yes --> I[Existing message. Nothing was sent. Try again]
  A --> J[Rare: mark someone. Open navigation, then Team View]
  J --> K[Type a name in Find a person. Tap the tile]
  K --> L[Person's card opens. Three calls start together]
  L --> M{Is this person in today's list for me?}
  M -- No, or call fails --> N[No grooming card. Nothing greyed]
  M -- Yes --> O{State of the person today}
  O -- Not clocked in --> P[Words only, no button]
  O -- Contract / any other refusal --> P
  O -- Can mark --> Q[Mark grooming red. Pick reason. Mark]
  Q --> R{Server accepts?}
  R -- No: moved team, leaver, limit, closed slip --> S[Server's own sentence in the sheet. Nothing saved]
  R -- Yes --> T[Person told at once, with manager's name and reason. Undo shows until midnight]
  T --> U{Marked by mistake?}
  U -- Yes, before midnight --> V[Undo. Record kept as cancelled. Person told]
  U -- After midnight --> W[Server refuses. Only HR can remove]
  O -- At the limit --> X[Raise it with HR. HR bell. No fine, no mark]
```

Who acts: the **direct manager** (reports_to the person, Active) only. Everyone else waits: HR marks from the person's month (unchanged); the person can ask HR to look at a mark (unchanged).
Cancelled and leaver branches: card closed before reply (reply thrown away, AC-41); report leaves (not in the list, no card, AC-38); manager leaves (login has no active employee, no card, AC-67).

### 4b. State diagram of the grooming card on a person's card

Actor and the server guard are on each arrow. "Card" = the section headed **Grooming red**. Every state maps to an AC (table after the diagram).

```mermaid
stateDiagram-v2
  [*] --> Hidden: open person's card
  Hidden --> Loading: viewer is a manager (always tries; today() decides)
  Loading --> Hidden: today() show false OR person in neither rows nor not_in OR stale reply
  Loading --> LoadFailed: no answer / 15 s timeout (gpFetch)
  LoadFailed --> Loading: manager taps Try again
  Loading --> NotClockedIn: person in not_in
  Loading --> Refused: row can_mark false, no limit (contract, leave all day, grade unset, slip closed)
  Loading --> CanMark: row can_mark true
  Loading --> MarkedByMe: row.mark.mine
  Loading --> MarkedByHR: row.mark and not mine
  Loading --> AtLimit: row why_code R12 and raise.can
  Loading --> Raised: row R12 and raise.raised_on
  CanMark --> MarkSheet: manager taps Mark grooming red
  MarkSheet --> CanMark: Cancel / Escape (focus back on button)
  MarkSheet --> MarkSheet: server refuses (error shown, nothing saved)
  MarkSheet --> MarkedByMe: mark() ok, server guard may_mark
  MarkedByMe --> CanMark: undo() ok (marker, Manager capacity, same day, no slip)
  MarkedByMe --> MarkedByMe: undo() refused after midnight (locked line)
  AtLimit --> RaiseSheet: manager taps Raise it with HR
  RaiseSheet --> Raised: raise_with_hr() ok, guard may_raise
  RaiseSheet --> AtLimit: Cancel / server refuses
  Raised --> [*]
  MarkedByHR --> [*]
  NotClockedIn --> [*]
  Refused --> [*]
  Hidden --> [*]
```

Review blocks (**pending**, **recorded**) come from the month call's `review` list and need no manager action. This month's review replaces only the limit sentence; Mark, Undo and Raise it with HR always stay (decision 16 Dec 2026, after the code review). A review carried from last month shows as one short note under the buttons: "A grooming review from {month} is still open with HR." and never hides the card. They are not a state of the mark.

| State | What is refused in it (server unless said) | AC |
|---|---|---|
| Hidden | Everything. No card, no button, no greyed box (browser fails closed; server refuses a direct `mark` anyway: R6, `grooming.py:409-414`) | AC-26, AC-38, AC-47 |
| Loading | Mark and Undo not offered | AC-27 |
| LoadFailed | Nothing changed, nothing offered but Try again | AC-28 |
| NotClockedIn | No button. Server: R8 refuses a mark with no punch (`grooming.py:457`) | AC-18 |
| Refused (contract, leave, grade, slip) | No button. Server sentences R4, R5, R9, R11 | AC-19, AC-22 |
| CanMark | Second mark same day (R10), more than 3 a month (R12), another day (R7) | AC-15 to AC-17, AC-30 |
| MarkSheet | Mark with no reason; "Other" with no words; no-login report without the tick (R13) | AC-30 to AC-32 |
| MarkedByMe | Undo only for the marker, same day (`undo`, `grooming_mark.py` cancel rules per 01c A4) | AC-20, AC-33, AC-34 |
| MarkedByHR | Manager cannot undo: "Only HR can remove it." | AC-21 |
| AtLimit | Another mark (R12) | AC-22 |
| Raised | A second raise (`may_raise`) | AC-23 |

## 5. Epic and stories

**Epic E180:** *The branch head's phone shows the work first; grooming is one deliberate act inside the person's card.* One persona gets one outcome: **Sanjay, a branch head with 50-100 reports on a phone.** The other personas must see no loss.

Points use 1, 2, 3, 5, 8. No story is 8. INVEST was checked for each; US-6 is the largest (5) and is split from US-7/US-8 for that reason.

| ID | Story | Pts | Prototype screen | SEC / PRIV / OPS carried |
|---|---|---|---|---|
| US-1 | *As Sanjay* I want Whole team to show no grooming so that my first screen is attendance work and 70 names are not beside a pay button. | 3 | Whole team (new order, no grooming) | PRIV-2, OPS-R6 |
| US-2 | *As Sanjay* I want the count chips above the filter boxes so that I see what needs me before I see boxes. | 2 | Whole team | - |
| US-3 | *As Sanjay* I want day-name and Back buttons at least 44 px tall on my phone so that I hit the right one with a thumb. | 1 | Whole team; person's card | - |
| US-4 | *As any portal user* I want a plain count to look neutral, not red, so that red means a real problem. | 1 | Whole team; bottom bar | - |
| US-5 | *As Sanjay* (or an HR Manager with a capped list) I want "Find a person" on Team View, and a no-match message that is true for my list, so that I reach one person in about 4 taps, not after 5,500 px of scrolling. | 3 | Team View (manager and HR capped) | PRIV-2, PRIV-4 |
| US-6 | *As Sanjay* I want the person's card to show the right grooming state for that person today so that I know what I may do. | 5 | A person's card (16 states) | SEC-1, SEC-3, SEC-4, SEC-5, OPS-R10 |
| US-7 | *As Sanjay* I want to mark one person from their card so that the act is deliberate and the person is told at once. | 3 | Card; reason sheet | SEC-2, PRIV-3 |
| US-8 | *As Sanjay* I want to undo my own mark, or raise it with HR at the limit, from the card so that mistakes are fixable and HR is told. | 3 | Card | SEC-2, PRIV-3 |
| US-9 | *As the card* I need each "not clocked in" entry to carry the employee id so that two people with one name never get each other's sentence. | 2 | - | SEC-3, PRIV-1, OPS-D5, OPS-R4 |
| US-10 | **Must not.** *As Rohit (a report)* I must not be marked, or shown to the wrong manager, because of a slow reply or a same-name colleague. | 3 | - | SEC-4, SEC-5 |
| US-11 | **Must not.** *As HR, a skip-level manager, an effective manager, a leaver or an employee* I must not get a grooming card for people who are not my direct Active reports. | 3 | - | SEC-1, SEC-2, OPS-R2, OPS-D6 |
| US-12 | *As Sanjay on a 360 px phone* I want no button or box to run out of its tile or card so that nothing is cut off. | 3 | Team View; card | OPS-R7 |
| US-13 | *As a Hindi-first manager* I want the touched strings wrapped for translation so that a native-reviewed Hindi can be added later. | 2 | All | OPS (brief I8), SEC-5 |
| US-14 | *As Surbhi* I want proof the change is not slower and not bigger so that it is safe on 3G. | 3 | - | OPS-R1, R3, R5, R8, R9, R11, R12 |

**Cut / merged:** a story for "taps to mark" was cut (Surbhi accepted 7 taps, ⚠2). A story for the Check-in history spill is merged into US-12.

### YouTrack-ready table (the user imports; I create nothing)

| Summary | Description | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| Whole team: remove grooming | Delete the Today card, its call and host; keep shared helpers | Branch head | 3 | AC-1, AC-2, AC-52 | PRIV-2, OPS-R6 |
| Whole team: chips above filters, first day within 800 px | Move `#tr-chips` before `#tr-bar` | Branch head | 2 | AC-3, AC-4 | brief §9 |
| Phone tap targets 44 px | `.tr-open`, `.sc-back-btn` | Branch head | 1 | AC-5, AC-6 | design WT2, SC1 |
| Neutral count badges | `.nav-badge` | All portal users | 1 | AC-7 | design WT4 |
| Team View: Find a person | Browser-only filter; HR capped line and no-match; no-match spans the row | Branch head, HR Manager | 3 | AC-8 to AC-13, AC-69 to AC-71 | PRIV-2, PRIV-4 |
| Person's card: grooming states | 16 states + three grey "other refusal" lines | Branch head | 5 | AC-14 to AC-29, AC-72 | SEC-1, 3, 4, 5 |
| Person's card: mark | Existing sheet; focus rules | Branch head | 3 | AC-30 to AC-32 | SEC-2, PRIV-3 |
| Person's card: undo and raise | Existing calls | Branch head | 3 | AC-33 to AC-37 | SEC-2, PRIV-3 |
| Server: employee id in not_in | One line + test shape | Engineer | 2 | AC-43 | SEC-3, PRIV-1 |
| Must-not: wrong person | Late reply, same name, escaping | Report | 3 | AC-39 to AC-41 | SEC-4, SEC-5 |
| Must-not: wrong viewer | HR, skip-level, effective manager, leaver | HR / any | 3 | AC-38, AC-42, AC-46, AC-66, AC-67 | SEC-1, SEC-2, OPS-R2 |
| Phone overflow fixes | Shared `.btn` wrap etc. | Branch head | 3 | AC-57, AC-60 | OPS-R7 |
| Wrap strings for translation | `drT`, no Hindi | Hindi-first manager | 2 | AC-58 | - |
| Proof: speed, size, headers | Timings, queries, bytes, headers | Surbhi | 3 | AC-48 to AC-56 | OPS-R1..R12 |

## 6. Data model and field map

**No new DocType, field, child table, setting or status.** (Confirmed: the card reads `Grooming Mark` through existing calls; `grooming_mark.json` fields are `employee, employee_name, mark_date, reason, other_reason, marked_as, told_in_person, asked_on, kept_by, kept_on, removal_reason, raised_on, raised_by, raised_reason`.) "Why can't an existing field carry it?" does not arise: nothing is added.

### 6a. The one server change: `grooming.today()` reply, `not_in`

| Key | Before | After |
|---|---|---|
| `not_in` | list of strings: `employee_name` (`grooming.py:1254`) | list of objects `{"employee": <Employee.name>, "employee_name": <name>}`. The two key names match the keys already used in `rows` (`grooming.py:1256`) |
| every other key (`show, day, rows[], count, reasons, other_max, other_hint, raise_reasons`) | as read at `grooming.py:1282-1284` | **unchanged**, same keys, same shapes (PRIV-1). `count` is still sent but no screen draws it any more; I kept it so the tested reply shape does not change |

Order and filter of `not_in` unchanged (team is read `order_by employee_name asc`; entry only when the person's company has the rule set and no punch today).

Every reader of `not_in` (Confirmed by `git grep -n not_in` over `alvoraa_portal`, grooming-related only): `portal.js:18829-18831` (the Whole team card, which this slice deletes), `test_grooming_066.py:819` (`assertIn("Asha G066", d["not_in"])`, must change to read ids and names), `portal_grooming_066_test.js:56` (sets `not_in: []`, harmless). Other `not_in*` hits in the grep are unrelated names (`not_in_review_count`, `_not_in_file`).

### 6b. Files touched (engineer's checklist; line numbers at `11035b63e`)

| File | Change |
|---|---|
| `alvoraa_portal/alvoraa_portal/grooming.py` | line 1254 only (plus the one `not_in` shape). `git diff` must show no other line. `ignore_permissions` ceiling for `grooming.py` is **0** (`test_portal_security_010.py:897`; the counter blanks docstrings first, lines 1123-1131, so the docstring mention does not count) |
| `public/js/ess/portal.js` | `trOpen` (19481): remove `gmToday();`. Remove or rework `gmToday` (18793), `gmPaintToday` (18818), `gmRow` (18841), `gmOpenRaise` (18894), `gmOpenToday` (18900), `gmUndo(i)` (18906) as needed. **Other callers of `gmToday` that must be reworked**: `gmUndo` (18912) and `gmConfirm` (19394, branch `s.from === "today"`). `gmUndoDay` (19118, the month page's Undo) is a separate path and stays. Add: card renderer, Find a person, three-call load, late-reply guard. Wrap new/touched strings in `drT(` |
| `templates/includes/ess/parts/policies.html` | delete `<div id="gm-today">` (line 36); put `#tr-chips` before `#tr-bar` |
| `templates/includes/ess/parts/team.html` | add the Find a person box above the summary tiles (`stat-chips`) |
| `public/css/ess/panels.css`, `frame.css` | the CSS list in 01b §9 and "v2 changes" |
| Existing tests to update | `test_grooming_066.py:819`; `portal_grooming_066_test.js:93-100` (calls `window.gmToday()` and reads `#gm-today`); `portal_punchfix_release2_test.js:264` (calls `window.gmRow`) |

Not changed, by decision: `grooming_mark.py`, `_decide`, `may_mark`, `may_read`, `mark_has_permission` (`grooming.py:525`, hooked at `hooks.py:785`), `get_employee_scorecard` (no grooming key added; design ⚠3 = option A), `attendance_correction.month`.

### 6c. What the card reads (no new call)

| Source | Gives the card |
|---|---|
| `hr_api.get_employee_scorecard(employee_id)` (existing, opens the card; gate at `hr_api.py:1197-1216`) | the person's panel only |
| `alvoraa_portal.grooming.today` (`GM + "today"`, `portal.js:18799`) | the person's row or `not_in` entry: `can_mark, why_not, why_code, needs_told_tick, has_login, mark{name,reason,at,mine,by,marked_as,has_login}, raise{can,raised_on,reviewed_on}, half_day, in_at, first`; plus `reasons`, `raise_reasons`, `day` |
| `attendance_correction.month(employee=…)` key `grooming` | only: "You marked … on …" lines (entries where `by_me` is true) and `review[]` |

## 7. Permission and visibility matrix

### 7a. Who gets what (the card decides by one rule, fail closed)

**The rule (Confirmed in `today()`, `grooming.py:1213-1284`):** `today()` lists only `Employee` rows where `reports_to` = the caller's employee and status Active, in a company with the grooming rule set on. It reads no role. **The card is drawn only if the opened person's employee id is in `rows[].employee` or `not_in[].employee`.** Nothing else (scorecard access, tile, name) counts.

| Who | Sees tile on Team View | Opens scorecard | Grooming card | `today()` holds them | Can mark / undo / raise (server) |
|---|---|---|---|---|---|
| **Direct manager** (person's `reports_to`, Active) | Yes, no grooming word | Yes | **Yes** (clocked in or not) | Yes | Mark: R6 passes. Undo: own mark, same day. Raise: at limit |
| **Effective manager who is not `reports_to`** (the HR Manager employee, for people with no manager: `get_effective_manager`, `alvoraa_goals/permissions.py:64-71`) | Per HR scope | Yes (`hr_api.py:1210`) | **No** | **No** (no `reports_to`) | HR may mark from the person's month, as today |
| **Skip-level manager** | Not on tiles (tiles draw `d.team`, direct reports) | Refused for non-HR (`hr_api.py:1211-1216`) | **No** | No | Mark refused (R6) |
| **HR (Manager / User) in scope, not the person's manager** | Yes, capped at 50 (`TEAM_LIST_CAP = 50`, `hr_api.py:32`) | Yes in scope | **No** (HR marks from the month) | No | HR marks from the person's month; unchanged |
| **HR who is also the direct manager** | Yes | Yes | **Yes, manager wording only, no money, no HR buttons** (EC-9) | Yes | As direct manager |
| **CXO** | By roles on Team View | By role | Only for their own direct reports (the gate is `today()`, which reads no role) | Only their direct reports | As any direct manager |
| **Manager who has left** (login still on) | `get_manager_dashboard` has no employee | Refused, SEC-16 (`hr_api.py:1201-1206`) | **No** | `today()` returns `{"show": False}` (`_active_employee` needs Active) | None |
| **Report who has left** | Not on tiles (Active only) | - | **No** | No | None |
| **The person themself** | Not their own manager | Own page only | **Never** (marking yourself refused, R2) | No | None |
| **Report of another company** | No | HR scope check | **No** | No | None |
| **Report whose company has grooming off** | Yes | Yes | **No card, nothing greyed** | Not in rows or `not_in` (`grooming.py:1250`) | R1 refused |
| **Not a manager (no reports)** | "No direct reports." | - | No | `{"show": False}` | None |
| **Guest** | - | Refused | - | `today` is a plain `@frappe.whitelist()` and refuses Guest | None |

### 7b. DocType permission (unchanged, listed for the record)

`Grooming Mark` (`grooming_mark.json`, `is_submittable 1`, `track_changes 1`): Employee: create, read, write, submit, cancel; HR User: create, read, write, submit, cancel, report; HR Manager: the same plus export. No role has delete. Row-level rule: `mark_has_permission` (`hooks.py:785`). **This slice changes none of it.**

### 7c. Negative cases (who must NOT see what)

1. A manager must not see another manager's report's grooming (card, key, or `today()` row).
2. No grooming word, colour, count or button on any Team View tile, search result or the Whole team page.
3. A manager must never see a rupee figure (`month_lines` adds `rate_words` only for self or HR, `grooming.py:1370-1374`; the 066 test asserts no "₹" in `today()`, `test_grooming_066.py:827`).
4. The typed "search" words and card replies must not reach `localStorage`, `sessionStorage`, the URL, history, page title, console or a log.
5. A colleague must not see the card over the manager's shoulder for more than the one person the manager chose.

## 8. Acceptance criteria

**Standing set-up for the tests (01c §9; without it an AC cannot fail).** One test tenant, made-up names only:
`Sanjay Verma` (branch head, login). **80 Active direct reports, 70 clocked in today**, including: two people both named **Rohit Khan** (one clocked in 9:12 am, one not); `Imran` (clocked in, **no login**); `Geeta` (Contract staff); `Meena` (clocked in, half-day leave this afternoon); `Kiran` (marked today by HR `Neha Rao`); `Dev` (3 marks this month, at the limit); `Pooja` (3 marks, already raised); `Asha` (not clocked in); `Tara` (marked by Sanjay earlier this month on Thu 3 Dec "No name badge" and Wed 9 Dec "Not in uniform"). Also: a deep report `Vikas` (Sanjay's report's report); `Lata` with no `reports_to`; a leaver report; a second company with grooming off and one report there; a manager `Mohan` with 5 reports; HR Manager `Neha Rao`; an HR Manager who is also a direct manager. Phone = 360 x 800 unless said; "200%" = 195 px of room. Navigation words are the real ones: **bottom bar "Attendance"**, **picker "Whole team"** (page `Attendance`, `acPickBuild`), top-left button **"Open navigation"**, sidebar item **"Team View"**.

Oracles: DOM facts via `getBoundingClientRect`, `document.activeElement`, recorded network calls, record fields (`docstatus`, `removal_reason`), and the notice row.

### Whole team (US-1 to US-4)

**AC-1** *(US-1)* Given Sanjay is signed in on a phone with grooming on. When he taps **Attendance** (bottom bar), then the picker and **Whole team**. Then the page has no element with id `gm-today`, no text "Grooming red", "Mark someone", "You have marked" or "have not clocked in today, so they cannot be marked yet", and the network log shows **0** requests to `alvoraa_portal.grooming.today`.

**AC-2** *(US-1)* Given the page in AC-1. When he changes a chip, filter, or taps **Next**. Then still 0 requests to `grooming.today`. And `git grep "gmToday(" ` finds no call from `trOpen` and no element id `gm-today` in `policies.html`.

**AC-3** *(US-2)* Given Whole team open. Then in the DOM `#tr-chips` comes before `#tr-bar`; at 360 x 800 with 50, 80 and 100 reports, the top of `#tr-chips` is **at most 400 px** and the top of the first `.tr-day` that holds a `.tr-need.bad`, `.tr-need.warn`, `.tr-dot.bad` or `.tr-dot.warn` is **at most 800 px**, and the three distances are equal within 10 px (it must not grow with team size). Measured on the real page on the throwaway site (OPS-6/R1), not only on the prototype. [Prototype reading: chips 185-279 px, first day 588 px at all three sizes (01b §5).] At 200% text the first day is 925 px in the prototype; **that target is not claimed** (filters fold in a later slice, ⚠7).

**AC-4** *(US-2)* Given a tenant with the Held rule **on** and then **off**. Then with it on, chips read "Everything", "Held n", then the flag chips that have a count; with it off, "No clock-out n" is present and "Held" is absent (Confirmed `trChips`, `portal.js:19609-19650`). "No clock-out" and "Absent…" chips keep their red class (`bad`); "Held" keeps amber (`warn`). "Fix for several people" is still beside the chips when the manager has someone to raise for. Each flagged day still has an **Ask HR to fix** button (the no-phone report's existing route).

**AC-5** *(US-3)* Given Whole team at 360 px with 50 flagged days. Then every `.tr-open` button is **at least 44 px** tall (prototype v1 had 20 px). At 1280 px each is **at least 24 px**.

**AC-6** *(US-3)* Given a person's card open at 360 px (Team View, tap a tile). Then the **← Back** button (`.sc-back-btn`) is at least 44 px tall.

**AC-7** *(US-4)* Given Sanjay has pending approvals. When any page is open on a phone. Then `#bnav-approvals-badge` and, in the sidebar, `#sb-approvals-badge` and `#sb-team-badge` do not use the red colour, their text has contrast **at least 4.5:1** in light and dark themes, and `#sb-notif-badge` (class `nf-count`) is unchanged (primary colour).

### Team View: Find a person (US-5)

**AC-8** Given Sanjay with 80 reports on a phone. When he taps **Open navigation** (top-left), then **Team View**. Then under the title "Team View" and the tabs "Team Attendance | Manager Notes" there is a visible label **Find a person** and a box with placeholder **Type a name**; box text is 16 px and the box is at least 44 px tall.

**AC-9** Given AC-8. When he types `rohit` (any case). Then only tiles whose name contains it remain; the four summary tiles (Direct Reports, Present Today, On Leave, Pending Approvals) are hidden while the box has text and come back when it is empty; the first matching tile's top is at most 420 px (measured 416 px in real Chrome; the prototype's 375 px had no real top bar); the network log shows **0** requests while he types.

**AC-10** Given AC-8. When he types `zzzz`. Then the page says exactly: **Nobody in your team has that name. Check the spelling, or clear the box.** and shows no tile.

**AC-11** Given AC-9. Then no call to `localStorage.setItem`, `sessionStorage.setItem`, `history.pushState` or `history.replaceState` carries the typed text, and `location.href` and `document.title` do not contain it. Leaving Team View and returning shows an empty box.

**AC-12** Given Mohan has no reports. When he opens Team View. Then the page says "No direct reports." and there is no Find a person box.

**AC-13** Given any manager and a team with marks today. When Team View opens (and while typing). Then no tile or result contains the word "grooming", a grooming class, or a count, and the network log shows **0** requests to `grooming.today`.

### The person's card (US-6, US-7, US-8)

For every state below the path is: **Open navigation → Team View → type the name → tap the tile**. The card is a section named by its heading **Grooming red**, with the small text **Today · Tue 15 Dec** (the server's `day`). It sits after the stats row (Present, Absent, On Leave, Avg Hours/Day) and after Pending Requests when there is one, and **before** "Role and KRAs", full width. At 360 px its top is at most 800 px in every state (prototype: 373 px; Mark button 458 px).

**AC-14** *(calls)* Given Sanjay taps the tile for a direct report. Then three calls start before the first one is answered: `get_employee_scorecard`, `grooming.today`, `attendance_correction.month` with `employee=` that person. The stats row paints without waiting for the grooming calls.

**AC-15** *(Can mark, no earlier mark)* Given Rohit Khan (clocked in 9:12 am, no marks by Sanjay this month). Then the card shows **Clocked in 9:12 am**, **You have not marked Rohit this month.**, the existing help paragraph (*Off unless you mark it. Mark someone only if they are not groomed well today. They are told at once, with your name and the reason.*) and one full-width button **Mark grooming red** (44 px, outline style) with spoken name "Mark a grooming red for Rohit Khan".

**AC-16** *(Earlier marks by you)* Given Tara. Then the card shows **You marked Tara on Thu 3 Dec (No name badge) and Wed 9 Dec (Not in uniform).** and the button. The line is built only from month entries where `by_me` is true. It contains no total, no "of 3", no "left", no bar or ring.

**AC-17** *(Half-day)* Given Meena. Then the clock-in line reads **Clocked in 9:12 am · Half-day leave this afternoon** and the button is offered.

**AC-18** *(Not clocked in; also "no clock-ins yet this morning")* Given the second Rohit Khan (not clocked in) or Asha. Then the card says **Rohit has not clocked in today, so cannot be marked yet.** (first name from the server, `first`) and shows no button. A present report who never punches is in the same state (Q9, unchanged, Surbhi's recommendation stands). The card is drawn, not hidden, because the person is in `not_in`.

**AC-19** *(Contract staff)* Given Geeta. Then the card says **Contract staff are not given grooming reds.** and shows no button.

**AC-20** *(Marked today by you)* Given Sanjay marked Rohit today at 10:02 am. Then the card shows an amber tag **Grooming red** and the reason, the line **Marked by you at 10:02 am. Rohit has been told. You can undo this until midnight.**, the month line **You marked Rohit today.** and a button **Undo** (spoken "Undo the grooming red for Rohit Khan"). For `Imran` (no login) the line reads **Marked by you at 10:02 am. Imran has no login and will not get a notice. You confirmed you told them in person today. You can undo this until midnight.** The tag is amber, never red.

**AC-21** *(Marked today by HR)* Given Kiran marked by Neha Rao (HR) at 10:05 am. Then the card shows **Marked by Neha Rao (HR) at 10:05 am. Only HR can remove it.** and **no** Undo button.

**AC-22** *(At the limit)* Given Dev with 3 marks. Then the card shows the server's sentence **Dev has had 3 grooming reds this month, the most allowed.** and the button **Raise it with HR** (spoken "Raise Dev's grooming with HR"). No Mark button. Where the limit is the legal 3% instead, the server's `stop` sentence is shown (`grooming.py:1269-1285`). Other refusals: AC-72.

**AC-23** *(Already raised)* Given Pooja, raised on Tue 15 Dec. Then the card shows the limit sentence and **Raised with HR on Tue 15 Dec. HR will talk to Pooja.** with no button.

**AC-24** *(Review pending)* Given a review is pending for Dev. Then a block headed **Grooming review pending** replaces the limit sentence (the buttons stay, including Raise it with HR where it applies) reading **Dev has had 3 grooming reds in December, the most allowed, so HR will talk to Dev about it. You do not need to do anything.** (the existing manager wording of `gmReview`). No "Record the review" button.

**AC-25** *(Review recorded)* Given HR recorded a review. Then a block **Grooming review recorded** replaces the limit sentence (the buttons stay) and shows "Recorded by Neha Rao (HR) on Mon 14 Dec.", HR's note, and "Only HR and you, as Dev's manager, can read this. Dev sees only 'Action agreed on Mon 14 Dec'."

**AC-26** *(No card)* Given a report in the second company with grooming off, or Sanjay viewing a person who is in neither `rows` nor `not_in`. Then the page has **no** element with the card's id, no "Grooming red" heading and no greyed box.

**AC-27** *(Loading)* Given the `today` reply is held for 2 s. Then within 300 ms the card shows two grey blocks and **Loading Rohit's grooming…** as a status line, with no button.

**AC-28** *(Load failed)* Given the `today` call is blocked. Then after the portal's own limit (15 s timeout, `gpFetch`; or at once if offline) the card shows **Could not load grooming for Rohit** / **Nothing was changed. Check your connection and try again.** and a button **Try again**; tapping it makes one new `today` call. The rest of the scorecard is unaffected.

**AC-29** *(Card works on `today` alone; OPS-R10)* Given the month call is blocked or fails. Then the card still shows its state and **Mark grooming red**; only the "You marked …" line and the review blocks are missing; no error is shown for the month call.

**AC-30** *(Mark flow, full click path)* Given AC-15. When Sanjay taps **Mark grooming red**. Then a bottom sheet opens with focus on its title **Grooming red for Rohit Khan today?**, help **Choose the one reason that fits. Choose Other only if none fits.**, five reason rows (Not in uniform, Uniform incomplete, No name badge, Wrong footwear, Other), and the line **Rohit will be told now, with your name and this reason. You can undo this until midnight.** When he taps **Mark grooming red** with no reason, then the sheet says **Choose a reason first.** and focus goes to the first reason. When he picks **No name badge** and taps **Mark grooming red**, then: the sheet closes; the card shows the tag, the reason and the AC-20 line; **focus is on Undo**; the `mark` call carried `employee` = Rohit's id, `reason` "No name badge", `told_in_person` 0, `date` null; the `Grooming Mark` row exists with `docstatus` 1 and `marked_as` "Manager"; **a notice for Rohit names Sanjay and the reason** (same check as the 066 notice test). Pressing **Escape** in the sheet closes it and returns focus to the **Mark grooming red** button.

**AC-31** *(Other)* Given the sheet. When he picks **Other** and taps Mark with no words. Then **Write what was wrong first.** and focus on the words box; a counter reads "n of 100 characters"; the saved words are not in the notice (existing text: "Your words stay on the day, not in the notice.").

**AC-32** *(No login)* Given Imran. When he picks a reason and taps Mark without the tick. Then **Tick the box to confirm you told Imran in person.** and focus on the box; nothing is saved. With the tick **I have told Imran in person today** the mark saves and the AC-20 no-login line shows.

**AC-33** *(Undo; focus fixed by v3)* Given AC-20. When he taps **Undo**. Then the card returns to the Can-mark state; the status line reads **Grooming red removed. Rohit has been told.** (no login: **…Rohit has no login, so tell them it was removed.**, and the card returns to the no-login state, so the told-in-person tick still applies); the record has `docstatus` 2 and `removal_reason` "Marked by mistake" and still exists; Rohit gets a removal notice (only if he has a login); **`document.activeElement` is the Mark grooming red button that reappears**, in both cases. The status line is rendered once and its text changed, not created at the moment of redraw (so a screen reader announces it; not checked with a screen reader).

**AC-34** *(Undo after midnight)* Given the card was left open past midnight. When he taps **Undo**. Then the server refuses and the card shows **…The undo closed at midnight. To remove it now, ask HR.**; the record is unchanged.

**AC-35** *(Raise it with HR)* Given AC-22. When he taps **Raise it with HR**. Then a sheet **Raise Dev's grooming with HR?** with help **Choose the one reason that fits. You cannot add your own words.**; he picks a reason and taps **Raise it with HR**; the card shows **Raised with HR on Tue 15 Dec. HR will talk to Dev.** and focus moves to that line; no new mark exists and no fine line is added; HR users get the existing bell.

**AC-36** *(Offline during a write)* Given the network drops after he taps Mark. Then the sheet keeps his choice, shows **Could not save the grooming red. Nothing was saved. Check your connection and try again.** and its button reads **Try again**. For Undo offline: the existing alert "Could not undo the grooming red. Nothing changed. Check your connection and try again." (existing words in `gmUndo`).

**AC-37** *(Server refusal passes through)* Given Rohit moved to another manager after the card opened. When Sanjay marks. Then the sheet shows the server's sentence (R6: "Only Rohit's current manager or HR can mark Rohit.") in an alert line; nothing is saved; a direct `mark` call by Sanjay for Rohit is refused by the server.

### Must-not and safety (US-9, US-10, US-11)

**AC-38** *(SEC-1, fail closed)* Python, as Sanjay: `today()` has **no** `rows` entry and no `not_in` entry for (a) another manager's report, (b) a deep report (`Vikas`), (c) a person with no `reports_to` (`Lata`), (d) a report who left, (e) a report in a grooming-off company. As a manager who left: `{"show": False}`. JS, as the HR Manager employee: open the scorecard for (b) and (c): **no** card element and no Mark button; open a direct report: the card is there. **Break-to-fail:** make the card draw "if the scorecard opened"; this AC must go red.

**AC-39** *(SEC-3, same name)* Given two Active direct reports both named "Rohit Khan", one with a punch and one without. Then `today()` returns one in `rows` and one in `not_in`, each with its own `employee` id; the card for each shows its own state (Mark button vs "has not clocked in today"); the `mark` call carries the id of the card that is open.

**AC-40** *(SEC-4, late reply)* JS: open person A, hold A's `today` reply, tap **Back**, open person B, then release A's reply. Then B's card shows B's state or Loading, never A's; tapping Mark on B sends B's id. Same when the `gpFetch` 15-second `late` answer lands after the card closed. **Break-to-fail:** remove the guard; the test goes red.

**AC-41** *(SEC-5, escaping)* JS: a report named `<img src=x onerror=window.__x=1>` and a mark whose "Other" words are `<b>x</b>`. Render every state that shows them. Then no `img` or `b` element exists inside the card, and `window.__x` is not set. Values passed as arguments to `drT` are escaped first (`drT` inserts arguments raw, `portal.js:17838-17842`). **Break-to-fail:** remove one `gpEsc`.

**AC-42** *(SEC-2, server untouched)* The 066 suites pass unchanged except the `not_in` shape: `test_grooming_066.py`, `test_grooming_cap_066.py`, `grooming_race_066.py`, `portal_grooming_066_test.js` (after its own update). The review names the tests for R6 (outside the team), R7 (not today), R8 (no punch), R10 (second mark), R12 (limit). `git diff` of `grooming.py` touches only the `not_in` line; no new `@frappe.whitelist`; the `ignore_permissions` ceiling for `grooming.py` stays **0** (`test_portal_security_010.py:897`; docstrings are blanked before counting, lines 1123-1131), and that test passes unchanged.

**AC-43** *(PRIV-1, reply shape)* Python: pin the exact key set of a `rows` entry in both shapes (marked, not marked), of a `not_in` entry (`employee`, `employee_name`) and of the top level; keep `assertNotIn("₹", json.dumps(d))`.

**AC-44** *(PRIV-3 / brief: employee still told)* Python, using `grooming.mark` and `grooming.undo` as the card calls them: a mark sends a notice to the person with the marker's name and the reason; an undo sets `docstatus` 2 with `removal_reason` "Marked by mistake", keeps the record and sends a removal notice; for a person with no login `mark` without the tick is refused (R13).

**AC-45** *(PRIV-4/5)* JS: open a card, mark, undo, type in the search box. Then no storage, URL, history or title call carries a name, reason or typed text; no `console.*` call contains the test person's name. Review: `git diff` shows no new `console.log`, `frappe.log_error` or `logger(` with reply data.

**AC-46** *(Guest, OPS-R9)* As Guest: `grooming.today`, `attendance_correction.month` and `get_employee_scorecard` each refuse. No `allow_guest` added anywhere in the diff.

**AC-47** *(Old reply, OPS-R14, recommended)* JS: feed a `today` reply whose `not_in` is a list of strings (old server). Then no card is drawn for those people, nothing throws, and no name match is attempted.

### Speed, size, release proof (US-14)

**AC-48** Opening a card makes exactly **one** `grooming.today`, one month call and one scorecard call; opening Team View, typing, or opening Whole team makes **zero** `grooming.today` calls.

**AC-49** *(OPS-R3)* Query count of `today()` and of `month(employee=…)` is **equal** at 20 and at 100 reports, and does not grow when the number of clocked-in people grows; the measured number is written into the test.

**AC-50** *(OPS-R1: **met**, 07 §3a, 15 Dec 2026)* Recorded as met for warm calls: throwaway stack `a180-bench`, site `a180.local`, code at `11035b63e`, one manager with 100 Active reports (70 clocked in), 30 warm runs each after a 30-call warm-up. `grooming.today` p95 **71.1 ms** (slowest 71.2); `attendance_correction.month(employee=)` p95 **112.8 ms** (slowest 113.4); both under 500 ms. Replies 1,780 and 1,378 bytes gzipped. **Cold first call: `grooming.today` 551-599 ms in 5 of 5 runs (over 500 ms; once per worker after a deploy or cache clear, accepted by recommendation OPS-R1b); `month` 378-417 ms.** Design decision 3 stands: option A, no server change, no `employee` argument. **Still to do (not part of this closed AC):** re-time on dev after the build with the real card calling both at once (OPS-R1c), and the 20-vs-100 query-count test (AC-49).

**AC-51** *(OPS-R5)* Before and after: raw and `gzip -5` bytes of `portal.js`. Baseline 1,662,278 raw / 455,235 gzipped (07 §2). Net growth at most about **10 KB gzipped**; expected near zero after the deletion. Numbers go in the review.

**AC-52** *(OPS-R6)* After the change, `git grep` shows no live caller of a deleted helper; `scripts/check_undefined_js.js` and `scripts/check_portal_handlers.js` (both exist) pass; the three existing tests listed in §6b are updated and pass.

**AC-53** *(OPS-R11)* After release, on the stack Surbhi names, the served `portal.js` contains both strings that only the new code has, "Nobody in your team has that name" and "Could not load grooming for", and holds **0** hits of `gmPaintToday` (it holds 4 today, so 0 proves the old block is gone). Never use "Find a person" as proof: it is already in `portal.js` today, so it would pass on the old bundle. Also `assets.json` in the sites volume matches the image (read-only `curl` + `grep`). No `bench build` on a server.

**AC-54** *(OPS-R8)* The response headers of `grooming.today` and `attendance_correction.month` on the local bench show `Cache-Control` that is not `public`. After opening and closing a card, `localStorage`, `sessionStorage` and any service-worker cache hold no grooming data.

**AC-55** *(OPS-R9)* `git diff` shows `deploy/nginx.conf` untouched, and no new route. (If it is touched, `scripts/check_nginx_parses.sh` first.)

**AC-56** *(OPS-R12/R13)* After release, one refused scope call writes one log line holding the login only, no employee name. The previous image tag is named in `07` §5 and checked to exist before release. Rollback is that tag; nothing to undo in data.

### Phone layout and words (US-12, US-13)

**AC-57** *(OPS-R7)* At 360, 390 and 195 px, and at 1280 px, on Home, Leave apply, Approvals, Expenses, Payslips, Team View, a person's card and Whole team (same made-up data, before and after): no element is wider than its tile, card or screen; no element has `scrollWidth` > `clientWidth` (clipped text). The **Check-in history** button stays inside its tile. The card's stat strip is two per row on a phone. Pager and tab row wrap. Every button whose text moved from one line to two is listed in the PR and accepted by the designer, or the rule is narrowed to `.gm-btn` and `.bk-open`. `scripts/check_design_system.py` passes; `scripts/check_contrast_rendered.py` is run on the touched pages (needs a browser; not in CI).

**AC-58** *(translation)* Every new or touched string in the card, Find a person and the Whole team changes is inside `drT(` with `{0}` placeholders (no sentence built from pieces). JS test: set `window.__` to a stub that upper-cases; "FIND A PERSON" and the card words appear transformed. **No Hindi row is added to `hi.csv` in this slice** unless a native reader's name is in the PR (⚠8; OQ-7).

**AC-59** *(Held send cap, unchanged)* Given 60 held days ready and a cap of 50. When the held send bar shows. Then it reads **50 ready** and **50 at most in one send. The first 50 go now; 10 stay here for the next send.** (existing `drT` string, `portal.js:20320`). Regression only.

**AC-60** *(200% text)* At 195 px: the person's card and Team View (manager, and HR capped with and without a no-match) have `scrollWidth` equal to `clientWidth` (0 px overflow) and every tappable element is at least 44 px tall. Prototype v3 scan: 0 of 112 views spill at 360, 390, 195 and 1280.

**AC-61** *(prototype parity)* The designer checks the built Whole team, Team View, card and sheet against prototype v2 at 360, 195 and 1280 and lists any difference for Surbhi. No change from the drawing without her yes.

### Edge cases (as ACs)

**AC-62** *(manager changed mid-month, brief scenario)* Python: after a report moves from Manager A to Manager B, B's `month_lines` shows only marks where `owner` is B, plus today's marks; A's older marks are not shown. Today's `today()` for A no longer lists the person. No behaviour change.

**AC-63** *(5 reports)* Given Mohan with 5 reports. Then Find a person is drawn (one rule for everyone) and his cards work as above.

**AC-64** *(measure)* Before release, the engineer records, read-only on the stack Surbhi names, the count of `Grooming Mark` records created per month for the last 6 months; the same count 30 days after release goes in `05p`. Not pass or fail: a watch line (brief §9).

**AC-65** *(words)* A scan of every string added or changed in this slice finds no "of 3", "left", "remaining", "target", no team-total sentence ("You have marked N…" is gone), no bar or ring, and none of the words uneducated, illiterate, "cannot read" or similar. The only "3" is in the server's own sentences (counsel-checked, kept).

**AC-66** *(HR who is also the direct manager, ⚠11)* Given an HR Manager who is Dev's direct manager. When she opens Dev's card (can mark, at the limit, or review pending). Then it is the same card as a branch head sees. The card contains no rupee figure ("₹" or "Rs."), no "Record the review", no "Remove this mark", no "Keep it", no HR lines of `gmReview`; the only button at the limit is **Raise it with HR**; at review it reads **Dev has had 3 grooming reds in December, the most allowed, so HR will talk to Dev about it. You do not need to do anything.** (kept for her by decision, no extra pointer). When she opens a tile that is **not** her own direct report, no card and no greyed box (AC-38).

**AC-67** *(leaver manager)* Given a manager's employee is no longer Active but the login works. When the login opens Team View and then a person's card. Then the scorecard refuses (SEC-16) and no card appears.

**AC-68** *(grooming off for the whole company)* Given a company with the rule set off. Then Team View still works, Find a person still works, and no card shows for any person.

**AC-69** *(HR capped list, always-visible line; OQ-12 closed by v3)* Given an HR Manager whose Team View reads "Showing the first 50 of 480 people". When she opens Team View (path: **Open navigation → Team View**). Then, under the Find a person box and before she types, the line **This box searches the 50 people shown, not all 480.** is visible and the box has `aria-describedby` pointing at it. The numbers come from the server's `team_total` and the shown count; no number is typed into the string. For a manager whose list is not capped, this line is absent.

**AC-70** *(No match, two wordings)* Given the box in AC-69 and she types `zzzz`. Then the page says exactly **No one among the 50 people shown has that name. This box searches only those 50, not all 480.** For a manager (list not capped) typing `zzzz` still says **Nobody in your team has that name. Check the spelling, or clear the box.** (AC-10).

**AC-71** *(No-match message spans the whole row)* Given either no-match message at 360 px and at 195 px. Then the message element is a full-width row of the tile grid (the build uses `.team-grid > .empty-state{grid-column:1/-1}` or places it outside the grid): its width equals the grid's width, and it does not wrap to one word per line (oracle: element width equals the grid's width within 1 px, and `scrollWidth` equals `clientWidth`; the grid is 286 px at 360 px, so no fixed pixel number). v1 and v2 had this fault for the manager message too.

**AC-72** *(Other refusals, quiet grey line, no button; OQ-14 closed by v3)* Given a clocked-in direct report whose `today()` row has `can_mark` false for a reason other than the limit or contract. Then the card shows the server's own sentence in the same quiet grey style as Contract staff (not amber), with **no button**, and the card prints what the server sends, not a retyped copy:
- on leave all day: **Rohit was on leave all day, so there is nothing to mark.**
- grade not set: **Rohit's grade is not set, so a grooming red cannot be priced. Ask HR to set it.**
- pay slip closed: **Rohit's pay slip for December is submitted, so grooming reds for December are closed. They cannot be added or removed now.**
These are the manager variants in `grooming.py` (no leave type; no "set the grade on the employee record"). Oracle: the card text equals `why_not` from the reply for that row; no `button` inside the card.

## 9. Edge cases and boundaries

Only cases that can happen in this slice. Listed with the AC that proves each.

| # | Case | Behaviour | AC |
|---|---|---|---|
| EC-1 | Two people with one name | Match by id; card per id | AC-39 |
| EC-2 | A late reply for a card already closed | Thrown away | AC-40 |
| EC-3 | 5 / 80 / 100 reports | Whole team first day at the same distance; search always drawn | AC-3, AC-63 |
| EC-4 | 200% text | No sideways overflow on card and Team View; Whole team 45 px overflow is **existing** (A2); first day at 925 px is **not claimed** (⚠7: filters fold in a later slice) | AC-60 |
| EC-5 | Grooming off for company / for Contract staff | No card / a quiet line | AC-26, AC-19, AC-68 |
| EC-6 | No login (report cannot get a notice) | Tick required; card says so | AC-20, AC-32 |
| EC-7 | Not clocked in (all morning, or never punches) | Words, no button; Q9 unchanged | AC-18 |
| EC-8 | Report moves or leaves while the sheet is open | Server sentence, nothing saved | AC-37 |
| EC-9 | HR who is also the direct manager | **Decided (⚠11).** Manager card and manager wording, including "HR will talk to Rohit about it. You do not need to do anything." No pointer, no money, no HR buttons. `month_lines` calls her viewer "hr" (`grooming.py:1366`) and returns rupee figures and HR buttons; the card draws none. She records the review from the person's month as usual | AC-66 |
| EC-10 | Month call fails or is slow | Card works on `today` alone | AC-29 |
| EC-11 | Card left open past midnight | Undo refused, server's sentence | AC-34 |
| EC-12 | Mid-month manager change | No change; new manager sees only own marks and today's | AC-62 |
| EC-13 | Held day count above the send cap | Existing line stays | AC-59 |
| EC-14 | HR's Team View capped at 50 | **Closed by prototype v3.** An always-visible line, and a no-match text that says it searched only the people shown | AC-69, AC-70 |
| EC-15 | Old browser tab with new server (string `not_in`) | The old tab's card would print "[object Object]" for the first name until reload (inferred: `gpEsc` of an object; not run). New tab with old server: no card | AC-47 |
| EC-16 | Back-dated entries, half-day hourly leave, holidays, DST | Not touched: the rules stay in the server and are unchanged. Not applicable to this slice | - |
| EC-17 | Concurrent: two taps on Mark | The server takes a row lock (`grooming_mark.py:43-59`, 01c A1) and R10 refuses the second; existing test `grooming_race_066.py` | AC-42 |

## 10. States and transitions

The only "workflow" is the card's state diagram in §4b. No new workflow, no new status field. Terminal states: **MarkedByHR, NotClockedIn, Refused, Raised, Hidden** (card is read-only). **Reversible:** a mark by the manager until midnight (Undo is a cancel, never a delete). Not reversible by a manager: a mark by HR; a raise.

## 11. Non-functional requirements

| Item | Number | Source |
|---|---|---|
| Volume | 50-100 direct reports per branch head; HR's Team View capped at 50 (`TEAM_LIST_CAP`) | brief; `hr_api.py:32` |
| Manager view response | p95 at most 1.5 s | `nfr-budget.md` §2 line 54 |
| Each whitelisted call | p95 at most 500 ms (`today`, `month`) | line 57; OPS-R1 |
| 3G phone surface | p95 at most 2.5 s, skeleton within 300 ms | line 56; AC-27 |
| Queries | same count at 20 and at 100 reports | line 64; AC-49 |
| `portal.js` growth | at most about 10 KB gzipped | OPS-3, OPS-R5 |
| List page size | Team View draws all tiles (as today); Whole team keeps 50 rows per page; no new list | existing |
| Background jobs | None. No queue, no scheduler | - |
| Retention | Nothing new; `Grooming Mark` as today (erased 6 months after leaving, per 01c row) | 01c §2 |
| Personal data | Names and a disciplinary mark on screen only after the manager picks the person; nothing stored in the browser | AC-11, AC-45, AC-54 |

## 12. Data migration / backfill

**Nothing.** No schema, no patch, no field, no setting, no default to set on existing tenants. Rollback is the previous image tag (OPS-R13), with no data to undo. Release timing is OQ-9 (OPS-R15).

## 13. Notifications and messages

No new notification and no change to an existing one. The words below are existing (`gmRow`, `gmUndo`, `GM_WORDS`, `grooming.py`) and move into the card as they are.

| What | Trigger | To | Must never contain |
|---|---|---|---|
| Notice "marked" (`notify_marked`, `grooming.py:891`) | Mark | The person (if they have a login) | Money; the manager's typed "Other" words (they stay on the day) |
| Notice "removed" (`notify_removed`, `:924`) | Undo or HR remove | The person (if login) | Money |
| Bell "limit reached" (`notify_flag`, `:1075`) | Third mark or legal limit | **HR users only** | Names beyond what exists today |
| New toasts | **None** | - | - |
| The bell | Stays numbers only; no names, reasons, amounts (07 §2 item 6; PRIV-4 of the bell) | - | Any name, reason or amount |

New card words: see 01b §8.8 (Card title, Card day, Clock-in line, Button, None this month, Some this month, Marked today by you, Not clocked in, Load failed, Loading, Find a person label and placeholder, No match). They are copied word for word into the ACs above.

## 14. Localisation and accessibility

- **Strings:** every new or changed string is inside `drT(` (AC-58). English only ships. **The Hindi text needs a native reader before it ships** (brief Q7, design ⚠8). `hi.csv` has 253 lines and, per 01a, about 250 Hindi lines against 2,109 `drT(` calls, so an unwrapped or untranslated string shows English: no harm, no gain. Hindi runs about 30% longer; the card wraps (`overflow-wrap:anywhere`).
- **Formats:** dates come from the server as "Tue 15 Dec" (`_day`); times are 12-hour "9:12 am" as the existing `ptStr`. No numbers in rupees on this slice.
- **Frontline phone:** everything is designed at 360 px; targets 44 px; text 16 px in the box; at 200% text no overflow (AC-60). Colour is never the only signal (the tag says "Grooming red").
- **Screen reader:** the card is a section named by its heading; load and result lines are `role="status"`; the sheet takes focus on its title; Escape returns focus to the opening button; after a mark, focus is on Undo (AC-30). Whether Tab stays inside the sheet is **not checked** (01b §10).
- **Existing failures not fixed here (listed so nobody thinks they were):** grey-on-grey 4.38:1 in the group header (A1), 11 px text on a laptop, the bottom bar at 195 px, Whole team's 45 px overflow at 200% text (A2).

## 15. Audit and traceability of the data

Unchanged and sufficient: `Grooming Mark` has `track_changes 1`, owner and creation time; a mark is a submitted document, an undo is a cancel that keeps the record with `removal_reason`; HR can see who marked what. Refusals go through `access.refuse` to the security log (the production log was never confirmed working, memory ALV-391; OPS-R12 asks for one check). Reconstructable a year later: who marked whom, when, why, and whether it was undone.

## 16. Compliance-impact sub-analysis (not a lawyer; I flag, I do not rule)

### 16.1 Data touched

| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Grooming mark (person, day, reason, "Other" words, marker) | sensitive | Month's grooming deduction; person's right to know | Existing, slice 066 (counsel-checked) | No |
| Today's state per report (can mark, why not, at limit) | sensitive, not stored | Show the right button | Existing | No |
| Clock-in time, half-day leave yes/no | internal | "Clocked in 9:12 am" | Existing | No |
| Review lines and HR's note | sensitive | Manager knows HR will talk to the person | Existing | No |
| **Employee id in each `not_in` entry** | internal | Match card by id, never by name | Existing | **Yes, one field, same audience.** Impossible to be certain which of two same-name people without it |
| Typed "Find a person" text | internal | Filter tiles already on the page | None stored | Memory only |
| Money | sensitive | - | - | **Never to a manager** |

### 16.2 Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| Reasonable security safeguards (access control) | DPDP s.8(5), Rule 6; baseline §2; 01c §5 | Card shows only what the server allows | AC-38, AC-42 |
| Accuracy where data drives a decision about a person | DPDP s.8(3) (01c cites secondary sources only; not in the baseline file) | Mark goes to the right person | AC-39, AC-40 |
| Deductions and fines | Code on Wages s.18 (baseline row verified 4 Dec 2026) | **No change**: 3 a month, 3% limit, told at once, one reason, undo until midnight | AC-42, AC-44 |
| Checked `compliance-feature-map.md`: grooming-specific rows | - | No new feature; the audit trail (A2-style) is the existing `track_changes` | §15 |

### 16.3 Visibility delta

Nobody gains a view. **Fewer** people's names sit beside a pay button on screen. Negative cases: §7c. The Find a person text and card replies stay in memory only.

### 16.4 Decision automation

**None.** The system never marks. The accountable human is the direct manager, who chooses the person, the reason and taps Mark; the person is told at once with the manager's name and the reason; they contest through HR ("Ask HR to look at this", existing). HR decides keeps and removals. No score, ranking or AI.

### 16.5 Retention and deletion

Nothing changes. Marks and reviews follow the 066 rules (erased 6 months after the person leaves, per 01c; the erase job was not re-read by me). A cancelled mark stays on record.

### 16.6 Open compliance questions

| Question | Who decides | What it blocks |
|---|---|---|
| Is it acceptable that the whole team's grooming state reaches the browser to draw one card (same audience as today)? | **Decided 15 Dec: accepted** (Surbhi), with SEC-1..5 guards | Closed |
| Does any grooming rule change in the build? If yes, back to counsel | Engineer to say; Surbhi, counsel | Tier 1 |
| DPDP commencement date (13 or 12 May 2027, secondary sources) | Counsel | Nothing in this slice |

### 16.7 AI features

None. No prohibited capability is required (no AI-set rating, no inference, no passive monitoring, no ranking). The design **removes** a daily list of staff beside a pay action.

## 17. Traceability

Status: **covered** = has an AC that names an oracle. **gap** = no AC (listed in §18). **not adopted** = Surbhi's decision shown.

### 17a. Brief lines

| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Brief | Job: first screen shows what needs me | US-1, US-2 | AC-1, AC-3 | covered |
| Brief §2 | Already built, not rebuilt (Approvals page, chips, held bar, Fix for several, reason sheet, tick) | - | AC-4, AC-30, AC-32 (regression) | covered |
| Brief §4 | Customisation of two blocks (rung) | US-1, US-6 | AC-1, AC-14 | covered |
| Brief §6 | Counts first, day list, grooming last (I1, I2) | US-1, US-2 | AC-1, AC-3 | **changed by Surbhi 15 Dec** (grooming not on this page) |
| Brief §6 | No red on counts (I10) | US-4 | AC-7 | covered |
| Brief §6 | Wrapped words for Hindi (I8) | US-13 | AC-58 | covered |
| Brief §6 | Report with no phone: today's path still works | US-7 | AC-4, AC-32 | covered |
| Brief §6 | "Acting for Ravi" page (I5), apply leave (Q4), loans (Q5), bell digest, bulk-with-check, voice, WhatsApp, area manager | - | - | **not adopted: Surbhi 15 Dec, "later slices stay as listed"** |
| Brief §6 | HR check that numbers agree (I12) | - | - | **cut by the PM (brief clarification 15 Dec)**; replacement rule covered by AC-4 (the counts line uses the same source as today's chips) |
| Brief §7 | WOW line "Held 9 · Absent 5 · No clock-out 6" | US-2 | AC-3, AC-4 | covered (design §0.4: never all three together) |
| Brief §7 | One-line "Grooming red: 3 marked. Mark someone" + sheet | - | - | **not adopted: Surbhi 15 Dec change; replaced by the person's card** |
| Brief §8 | Day-name buttons 44 px | US-3 | AC-5 | covered |
| Brief §8 | Test at 50, 80, 100 reports | US-2 | AC-3, AC-49, AC-50 | covered |
| Brief §9 | At most 800 px, counts in 400 px | US-2 | AC-3 | covered |
| Brief §9 | Taps to mark at most 4 | - | - | **not adopted: Surbhi accepted 7 (⚠2)** |
| Brief §9 | Find who has not scanned out in 30 s (E1/E2) | - | - | **gap**: a usability test (01b §14), not an AC; owner PM |
| Brief §9 | Grooming marks per month watch line | US-14 | AC-64 | covered (measure) |
| Brief §14 | Kill (c): employee notice unchanged | US-7 | AC-44 | covered |
| Brief §14 | Kill (d): at most about 10 KB | US-14 | AC-51 | covered |
| Brief §15 | Q1 yes; Q2 → card; Q9 unchanged | - | AC-18 | covered / Surbhi decided |
| Brief Q3, Q4, Q5, Q8 | Later | - | - | **not adopted: later** (Surbhi) |
| Brief Q6 | Real report counts at DTC | - | - | open (OQ-11) |
| Brief Q7 | Who reads the Hindi | - | AC-58 | open (OQ-7) |

### 17b. Prototype v2

| Screen / state | Story | AC | Status |
|---|---|---|---|
| Whole team (new order, no grooming) | US-1..4 | AC-1, AC-3, AC-4 | covered |
| Whole team TODAY (comparison) | - | - | **not built** (prototype only, for the before measurement) |
| Team View (Find a person) | US-5 | AC-8..13 | covered |
| A person's card: 16 states: can, can2, mine, mineLogin, hr, limit, raised, pending, recorded, notin, nologin, contract, half, loading, failed, off | US-6..8 | can AC-15; can2 AC-16; mine AC-20; mineLogin AC-20; hr AC-21; limit AC-22; raised AC-23; pending AC-24; recorded AC-25; notin AC-18; nologin AC-32; contract AC-19; half AC-17; loading AC-27; failed AC-28; off AC-26 | covered |
| Reason sheet (reused) | US-7 | AC-30..32, AC-35 | covered |
| Phone 360, 200% (195), desktop 1280; Held on/off | US-12 | AC-3, AC-4, AC-57, AC-60 | covered |
| Folded filter row | - | - | **not adopted: Surbhi, ⚠7 corrected 15 Dec (later slice)**; not in prototype v3 |
| Other refusals: leave all day, grade not set, pay slip closed (v3, three grey lines) | US-6 | AC-72 | covered |

### 17c. 01b §15 designer list and decisions

| Item | AC | Status |
|---|---|---|
| 15.1 no grooming on Whole team; `gmToday` not called | AC-1, AC-2 | covered |
| 15.2 order and first day within 800 px | AC-3 | covered |
| 15.3 44 px day-name and Back | AC-5, AC-6 | covered |
| 15.4 neutral badges | AC-7 | covered |
| 15.5 Find a person | AC-8..11 | covered |
| 15.6 tiles show nothing about grooming | AC-13 | covered |
| 15.7 card only if `show:true` and person in rows/`not_in` | AC-26, AC-38 | covered |
| 15.8 states; reuse sheet and server calls; employee told | AC-14..37, AC-44 | covered |
| 15.9 month line "by you", no total | AC-16, AC-65 | covered |
| 15.10 focus rules; tick blocks | AC-30, AC-32 | covered |
| 15.11 strings in `drT(` | AC-58 | covered |
| 15.12 no new endpoint; refusal; notice test | AC-42, AC-44 | covered |
| 15.13 queries flat; 10 KB | AC-49, AC-51 | covered |
| 15.14 non-manager / grooming off: no card | AC-26, AC-68 | covered |
| 15.15 reuse `gmOpen`, `gmReview` words, `GM_WORDS`; do not copy `gmRow` markup | AC-52 (review) | covered by review, not by a failing test: **weak**; engineer to say how `gmReview` and `gmBox` read the card's own data |
| ⚠1 Find a person | AC-8 | covered |
| ⚠2 seven taps | - | accepted (Surbhi) |
| ⚠3 two calls | AC-14, AC-50 | covered |
| ⚠4 id in `not_in` | AC-39, AC-43 | covered |
| ⚠5 no tile badge; HR bell only | AC-13 | covered |
| ⚠6 neutral counts; red kept | AC-4, AC-7 | covered |
| ⚠7 (corrected): no folding in this slice | - | - | **not adopted: Surbhi 15 Dec**; US-15 dropped |
| ⚠8 Hindi reviewed; strings wrapped | AC-58 | covered |
| ⚠9 manager loses "marked today" list | - | accepted (Surbhi) |
| ⚠10 replaces the 24 Oct card; rules untouched | AC-42 | covered |
| Shared `.btn` and overflow fixes in scope | AC-57 | covered |

### 17d. Security, privacy, DevOps

| Item | AC | Status |
|---|---|---|
| SEC-1 | AC-38, AC-26 | covered |
| SEC-2 | AC-42, AC-37 | covered |
| SEC-3 | AC-39, AC-43 | covered |
| SEC-4 | AC-40 | covered |
| SEC-5 | AC-41 | covered |
| PRIV-1 | AC-43 | covered |
| PRIV-2 | AC-1, AC-13, AC-48 | covered |
| PRIV-3 | AC-44, AC-30, AC-33 | covered |
| PRIV-4 | AC-11, AC-45, AC-54 | covered |
| PRIV-5 | AC-45 | covered |
| 01c Q1 (HR no card), Q2 (effective manager no card) | AC-38 | covered; default stands (OQ-4) |
| 01c Q3 (no mass-mark alert), Q4 (mark-undo-mark left) | - | **not adopted as build; default "no build"**: awaiting Surbhi (OQ-5) |
| 01c Q5 tier | - | - | **decided 15 Dec: Tier 2 build + separate security review** |
| 01c Q9 | AC-18 | covered; unchanged |
| OPS-D1, R1 | AC-50 | **met** (07 §3a); re-time after build is OPS-R1c |
| OPS-D2 (option A) | AC-14 | covered |
| OPS-D3, R10 | AC-14, AC-29 | covered |
| OPS-D4, R8 | AC-54, AC-11 | covered |
| OPS-D5, R4 | AC-39, AC-43 | covered |
| OPS-D6, R2 | AC-38 | covered |
| OPS-D7, R5 | AC-51 | covered |
| OPS-D8 (`today(employee=)`) | - | - | **not adopted**: OPS-R1 met (AC-50); recommendation "do not build" |
| OPS-R3 | AC-49 | covered |
| OPS-R6 | AC-52 | covered |
| OPS-R7 | AC-57 | covered (decision: Surbhi said shared rule in scope; check can narrow it) |
| OPS-R9 | AC-46, AC-55 | covered |
| OPS-R11 | AC-53 | covered |
| OPS-R12 | AC-56 | covered |
| OPS-R13 | AC-56 | covered |
| OPS-R14 | AC-47 | covered as "no card", **not** name fallback (OQ-8) |
| OPS-R15 | - | - | **decided 15 Dec: no release 30 Dec to 2 Jan** (a release-plan rule for 07 §5, not a code AC) |
| OPS-R16 | AC-44, AC-45, AC-46 | covered |
| OPS-1..6 (§1) | OPS-1, 2 not applicable (no new count); OPS-3 AC-51; OPS-4 AC-49; OPS-5 not applicable (no bulk write); OPS-6 AC-3 | covered / n.a. |

### 17e. Persona scenarios (brief §11 and added)

| Heading | Scenario | AC / decision | Status |
|---|---|---|---|
| Cross-functional | Report transfers or leaves while the sheet is open | AC-37 | covered |
| Cross-functional | Manager changes mid-month | AC-62; Surbhi still to confirm "no change" (OQ-6) | covered, confirm open |
| Cross-functional | Held send cap vs a branch of 100 | AC-59 | covered (existing words) |
| Cross-functional | Employee still told | AC-44 | covered |
| Cross-functional | HR's Approvals count differs from manager's chip (I12) | AC-4 | **cut by the PM**; replacement rule covered (no second count) |
| Cross-functional | Hindi strings on touched block | AC-58 | covered |
| Cross-functional (added) | HR who is also the direct manager | AC-66 | covered |
| Cross-functional (added) | Old browser tab vs new server | AC-47 | covered |
| Usage bias | Never scrolls | AC-3 | covered |
| Usage bias | No clock-ins yet | AC-18 | covered |
| Usage bias | Present but never punches (Q9) | AC-18 | covered; unchanged |
| Usage bias | Used the list as a checklist | AC-64; accepted ⚠9 | covered (watch) |
| Usage bias | Manager of 5 | AC-63 | covered |
| Usage bias | 200% text | AC-60 | covered for the card and Team View; the Whole team first-day target at 200% is **not claimed** (⚠7: later slice) |
| Usage bias | Hindi-first | AC-58 | covered (wrap only) |
| Usage bias | Report with no phone | AC-4, AC-32 | covered |
| Psychology | Pay mark beside every name | AC-1 | covered |
| Psychology | "N marked" read as a quota | AC-16, AC-65 | covered |
| Psychology | Manager acting for a report who cannot read (I5) | - | **not adopted: later, Surbhi** |
| Psychology | Hiding the list, HR blamed | AC-64; accepted ⚠9 | covered (watch) |
| Psychology | Red only for No clock-out and Absent | AC-4, AC-7 | covered |
| Psychology | No "uneducated" label | AC-65 | covered |

## 18. Gaps (listed, not hidden) - revised 15 Dec 2026

Closed since the first draft: I12 (cut by the PM); ⚠7 (not in this slice, US-15 dropped); capped-HR no-match words (AC-69, AC-70); "other refusal" state (AC-72); focus after Undo (AC-33); OPS-R1 (met, AC-50).

Still open, none blocks the build:
1. **E1/E2 timed test with two branch heads** and the 01b §14 usability test: not ACs; owner PM; to run on a real phone after the build.
2. **15.15 "do not copy `gmRow` markup"**: checked by review only; it cannot fail by itself.
3. **OPS-R3** (same query count at 20 and 100 reports): AC-49 is written, the test is not. 07 §3a measured only 100.
4. **Not measured** (07 §3a): the real server, month-end data volume, HR in scope, concurrent managers, the cold first call of about 0.55 s after a deploy (accepted by recommendation; Surbhi has not said so in terms).
5. **Not checked with a screen reader**: the status line after Undo, Tab inside the sheet.
6. **OQ-8** (SEC-3 vs OPS-R14 name fallback): my default stands; the security engineer has not answered.

## 19. Subtract pass

Removed or not written, so that nothing exceeds the approved requirement:
- A story and ACs for "at most 4 taps" (Surbhi accepted 7).
- Any Hindi text, any `hi.csv` row.
- Any new endpoint, field, status, cache, setting, badge, bell or "marked today" list.
- Any rule on mass marking (01c Q3) or on mark-undo-mark (Q4): both "no build".
- Folded filters (US-15): dropped by Surbhi. The capped-HR copy and the other-refusal lines now come from prototype v3, not from me.
- A separate test for every one of the 16 prototype states: states with no behaviour of their own (Loading, Hidden) share ACs.
- Kept deliberately: the one extra server line (`not_in` id) and Find a person, both because the route is unsafe or unusable without them.
What I removed from a first draft: a separate "no Whole team count line" AC (folded into AC-1) and a dedicated AC for each reason row (the existing sheet is reused and unchanged).

## 20. Open questions

| # | Question | Owner | Recommendation | Blocks |
|---|---|---|---|---|
| OQ-1 | **CLOSED 15 Dec (Surbhi):** filters are not folded in this slice; later slice; US-15 dropped | Surbhi | - | - |
| OQ-2 | **CLOSED 15 Dec (Surbhi):** Tier 2 build with a separate security review (06) | Surbhi | - | - |
| OQ-3 | **CLOSED 15 Dec (Surbhi):** accepted; the whole team's grooming state reaches the browser to draw one card, with SEC-1..5 guards | Surbhi | - | - |
| OQ-4 | HR in scope and the effective manager get no card; HR marks from the month (01c Q1, Q2) | Surbhi | Yes, keep | Nothing (default applies) |
| OQ-5 | Any alert for one manager marking many people (Q3) or mark-undo-mark (Q4)? | Surbhi | No build; watch the monthly count (AC-64) | Nothing |
| OQ-6 | Manager changes mid-month: confirm "no change" (brief scenario) | Surbhi | No change | Nothing |
| OQ-7 | Who reads the Hindi (brief Q7)? Is anyone set to Hindi? | Surbhi | A native reader; ship English wrapping now | Any Hindi text shipping (not the build) |
| OQ-8 | OPS-R14 says the new JS falls back to a name match for an old reply. SEC-3 says never. | `hrms-security-privacy-engineer`, Surbhi | No id means no card (AC-47) | Nothing if accepted |
| OQ-9 | **CLOSED 15 Dec (Surbhi):** no release from 30 Dec to 2 Jan | Surbhi | - | - |
| OQ-10 | **CLOSED 15 Dec (brief clarification):** I12 is cut. The chips count days; HR's Approvals count is requests; they are not meant to match. Replacement rule: the counts line uses the same source as today's chips and adds no second count (AC-4) | PM | - | - |
| OQ-11 | Real reports per branch head at DTC (Q6) | Surbhi | Ask two branch heads, or a read-only count | Nothing |
| OQ-12 | **CLOSED by prototype v3:** capped HR list copy drawn (AC-69, AC-70) | designer | - | - |
| OQ-13 | **CLOSED by prototype v3:** focus goes to the Mark grooming red button that reappears (AC-33) | designer | - | - |
| OQ-14 | **CLOSED by prototype v3:** other refusals drawn as a grey line, no button (AC-72) | designer | - | - |
| OQ-15 | **MET (07 §3a):** timing run 15 Dec; see AC-50. Re-time on dev after the build (OPS-R1c) | engineer | - | - |
| OQ-16 | **CLOSED 15 Dec (Surbhi):** keep the shared `.btn` wrap rule; narrow it only if the before/after screenshots show other buttons changing (AC-57) | Surbhi | - | - |

## 21. Assumptions

- `[ASSUMPTION]` The Whole team first-day distance on the real page matches the prototype (588 px); only a real measurement (AC-3) can show it.
- `[ASSUMPTION]` Find a person matches on the person's name only, case-insensitive, after trimming (that is what the prototype does; I did not read every line of its filter).
- EC-9 is no longer an assumption: decided by Surbhi (⚠11).
- `[ASSUMPTION]` `today()`'s `day` string is "Tue 15 Dec" (the prototype's text; `_day` format not re-read).
- `[ASSUMPTION]` CXO has no separate path; the card is decided by `today()` which reads no role (Confirmed for `today()`; the CXO tile path on Team View is not checked).
- `[ASSUMPTION]` DTC facts from memory notes are unchanged.
- Not checked: whether CI already runs `check_undefined_js.js` and `check_portal_handlers.js`; the 066 tests' query counts; the response headers; the effective manager's tile route; the controller's cancel rules (I rely on 01c for A4).

## 22. Definition of Ready check (re-run 15 Dec 2026, after v3, I12 cut, OPS-R1 and Surbhi's decisions)

| Box | Result |
|---|---|
| One named user, one complete outcome | Pass |
| Job in the user's words | Pass |
| Competitive analysis labelled, "will NOT copy" | Pass (brief §3) |
| Kano class marked proxy | Pass |
| Persona enhancements decided | Pass |
| WOW named | Pass. The brief's grooming-line WOW was replaced by her 15 Dec change; the design's WOW (first screen is work) stands |
| Flowchart in the brief, all branches | **Pass after one edit.** I replaced the brief's flowchart with my §4a version (timeout, cancelled, leaver, no-login branches), noted in the brief as written by the BA. This edits a file I do not own, on the coordinator's instruction; the PM should read it |
| Out of scope written | Pass |
| User approved brief | Pass (15 Dec) |
| Clickable prototype reviewed | Pass (v3 agreed 15 Dec) |
| Feedback in `ux-learnings.md` | Pass (lines 162-169 read; whether v3's lessons are added: not checked) |
| Every state designed | **Pass.** v3 draws capped HR, no-match (manager and HR), other refusals, HR-as-manager. Not drawn and not needed: none I know of. Not checked with a screen reader |
| `01c` with numbered SEC and PRIV | Pass |
| `07` §1-3 with OPS (and §3a) | Pass |
| Gap analysis | Pass (§3) |
| Epic and stories, INVEST, sized, must-not | Pass: 14 stories, 37 points |
| Every story has a Given/When/Then | Pass (US-15 dropped) |
| Traceability complete | **Pass with listed residue.** Every brief line, screen, SEC, PRIV and OPS item has an AC or a recorded "not adopted" decision. §18 lists six open items; none is an unmapped requirement. Item 3 (OPS-R3 test) is an AC without a written test yet |
| Permission matrix with negative cases | Pass |
| State diagram with actor, guard, refused, AC | Pass (§4b) |
| Edge cases | Pass |
| NFR numbers | Pass (now with the measured warm and cold figures) |
| Migration stated | Pass ("nothing") |
| Compliance sub-analysis | Pass |
| Compliance questions have owners | Pass |
| Nothing prohibited | Pass |
| New Frappe app checklist | n/a |
| Open questions have owners; none blocks the first day of work | **Pass.** Open: OQ-4, 5, 6 (defaults stand), OQ-7 (Hindi reader: blocks Hindi text, not the build), OQ-8 (security engineer), OQ-11 (DTC counts), OQ-15 re-time after build |

**Verdict, plainly: PASS, with the residue above.** No box fails by my reading. Two cautions: the brief edit in the flowchart row, and the cold first call over 500 ms (accepted by the recommendation, not by Surbhi's words). It is her call whether to go to the strategy gate.

## 23. Handoff note

To `hrms-fullstack-engineer`: (1) the card must work off `grooming.today` alone and fail closed; the three places that call `gmToday` today are `trOpen`, `gmUndo` and `gmConfirm` (`s.from === "today"`): the last two also drive the new card, so rework them rather than delete. (2) `gmReview` and `gmBox` read the page-global `acState.data.grooming` (`gmData()`); the card needs its own data and the manager wording only (EC-9). (3) `drT` inserts arguments raw: escape before calling it. (4) `mark`, `undo` and `raise_with_hr` wait for the real answer (write-named, `WRITE_CALL`), but `today` does not: it has the 15-second `late` answer that the stale-reply guard must also cover. (5) Run OPS-R1 first; if timing misses, design decision 3 reopens before you build the card. (6) Do not touch `deploy/nginx.conf`, `get_employee_scorecard` or any rule in `grooming.py` other than the `not_in` line.

To `hrms-test-automation-engineer`: build the standing set-up in §8 first (two same-name people, a person with a punch and one without, a deep report, a leaver, no `reports_to`, a grooming-off company, a no-login report, one mark by HR, one person at 3 marks). Without it AC-38, AC-39, AC-40 cannot fail. Break each guard once on purpose and watch the test go red. Existing tests to update: `test_grooming_066.py:819`, `portal_grooming_066_test.js:93-100`, `portal_punchfix_release2_test.js:264`.

I disagree with one thing above me: 01c's OPS-R14 (name fallback). I followed SEC-3 instead and said so (OQ-8). New for the engineer from v3: the no-match message must span the whole grid row (AC-71); focus after Undo goes to the reappearing Mark button (AC-33); the card prints `why_not` from the server for other refusals and never retypes it (AC-72); the HR capped line and no-match numbers come from the server's `team_total` and the shown count (AC-69). Spec count after revision: 14 stories, 37 points, 72 ACs (AC-1 to AC-72; AC-68 is the last of the first set and AC-69 to AC-72 are new).

## Surbhi's decisions on the spec — 15 Dec 2026 ("yes to all recommendations")

- OQ-1 (⚠7): filters are NOT folded in this slice; a separate later slice. US-15 is dropped from 180. (The earlier "fold now" record came from the orchestrator misreporting the designer's recommendation; corrected in 01b.)
- OQ-2: Tier 2 build, with a separate security review (06) at review.
- OQ-3: accepted — the whole team's grooming state reaches the browser to draw one card (same managers as today), with SEC-1..5 guards.
- OQ-9: no release from 30 Dec to 2 Jan.
- OQ-16: keep the shared .btn wrap rule; narrow it only if the before/after screenshots show other buttons changing.
- Still to close before the strategy gate: OQ-10 (PM, I12 which two counts agree), OQ-12/13/14 (designer, undrawn states), OPS-R1 timing at 100 reports.
- 15 Dec 2026: Surbhi accepts the one-time cold-start wait (~0.6 s for the first grooming.today call on a fresh worker; warm p95 71 ms). Build approved to start with /slice-build step 1 (impact analysis and strategy, no code).


## Changes 16 Dec 2026 (D3)

Surbhi approved D3 on 16 Dec 2026. Changed: §6b and AC-42 now say the `ignore_permissions` ceiling for `grooming.py` is 0, not 1. AC-53 proves the new code landed with "Nobody in your team has that name", "Could not load grooming for" and 0 hits of `gmPaintToday`, not "Find a person". Traceability rows for SEC-2 (AC-42) and OPS-R11 (AC-53) keep the same AC numbers. Nothing else changed.


## Changes 16 Dec 2026 (build findings)

Surbhi decided on 16 Dec 2026 (end of `03-implementation-notes.md`). Changed: AC-9 (first matching tile top at most 420 px, measured 416 in real Chrome); AC-71 (oracle is width equals the grid's width within 1 px and `scrollWidth` equals `clientWidth`; fixed 300 px dropped); AC-24, AC-25 and the review-blocks paragraph under the state diagram (review block replaces the card body, as in prototype v3, not under the card; message wording unchanged). AC-22, AC-23 and AC-29 were checked and carry no placement wording, so they are unchanged.
