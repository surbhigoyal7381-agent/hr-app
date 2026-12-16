---
slice: 176-goal-check-ins
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-13
status: draft, for Surbhi (flags in section 0 need her word)
risk tier: Tier 1 (set in the brief; unchanged)
inputs: [01-product-brief.md + her brief decisions, 01a, 01b (v2 + D1-D11), prototype-v2/index.html, 01c + her 7 decisions, 07-devops-inputs.md sections 1-3]
---

# 176 Goal check-ins: functional spec

**Labels used:** *proven* = I read the line in the named file, I did not run it. *inferred* = follows from what I read. *not checked* = I did not look. `[ASSUMPTION]`, `⚠ DECISION` and `[to confirm]` are marked inline. I am not a lawyer.

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, HEAD `76cdc5289` (ALV-663, on dev). Files: `goal_check_in.json` and `.py`, `alvoraa_goals/hooks.py` (57-95), `alvoraa_goals/permissions.py` (164-179), `alvoraa_goals/scheduled_jobs.py`, `alvoraa_goals/controllers/goal.py` (73-101), `individual_goal.json`, `alvoraa_portal/goals_api.py` (14-43, 132-143, 269-342, 1095-1175), `performance_api.py` (1500-1515), `held_day.py` (20-60, 113-220), `inbox_api.py` (86-200, 1289-1340), `joiner_housekeeping.py` (294-320), `leave_rules.py` (301-312), `hrms/alvoraa_hr_core/access.py`, `positions_profile.py` (93-120), `alvoraa_photo_access_log.json`, `www/hrms_employee_next.py`, `frame.html`, `home.html`, `growth.html`, `growth-modals.html` (362-400), `team.html`, `org-settings.html` (185-200), `portal.js` (9585-9670, 24380-24396, 28560-28600, 28728-28800), `next-home.js`, `next-frame.js`; `hrms/hrms/hr/doctype` (listing). **Not run:** nothing on any bench or server.

---

## 0. Bad news and flags first

1. **⚠ DECISION D-A. A check-in's percent already feeds the appraisal score, and that breaks the rule ALV-669 relies on.** *Proven:* `create_checkin` copies `completion_pct` onto the goal's `progress_pct` (`goals_api.py` 1127-1133). `progress_pct` is what the appraisal's goal score reads: `rating_from_attainment(g["progress_pct"])` (`performance_api.py` 1512) and `goal_average` (`goals_api.py` 132-143). The brief (section 10) said the check-in "sets no rating and no pay". That sentence is wrong for today's code. *Also proven:* the hourly job `recalculate_progress` overwrites `progress_pct` from approved evidence on every Active goal (`controllers/goal.py` 86-87, hooks.py 86-88), so a typed percent is wiped within the hour anyway. **My default in this spec:** the new send writes **nothing** to Individual Goal (no `progress_pct`, no `trajectory`), the percent lives only on the check-in row, and the AC-84 to AC-86 rule holds. That follows Surbhi's ALV-663 decision 6 and the ALV-669 assumption. **If she wants the percent to move the goal tree, that is a score feed and ALV-669 must be told first.** I did not resolve it; I only chose the safe default for the build to start on.
2. **⚠ DECISION D-B. The prototype is drawn in the words of the preview frame, not the live portal.** *Proven:* `/hrms-employee-next` exists only behind the `portal_preview` flag, is System Manager only, and "does not exist on production" (`hrms_employee_next.py` docstring); `portal.js` 8771 calls it "the discarded /hrms-employee-next page". The prototype's "Home", "Needs you", "Goals", "Team", "Check-ins" and "Org settings" are words from that frame (`next-home.js` 49, `next-frame.js` 120-155). The live portal says **"Performance"**, **"Team View"**, **"Org Settings"**, Home card **"Pending for you"** and a page that says **"{n} waiting on you"** (`frame.html` 81-118, `home.html` 44-49, `portal.js` 9607). Section 2.1 maps each. **The build must go in the live portal. Each changed place needs her yes (prototype-parity rule).**
3. **The DocType blocks the design.** *Proven:* `note` is `reqd: 1` (`goal_check_in.json` line 26). The design saves an "On track" line with no note, so `reqd` must go and the server enforces "note needed only for Needs help" (AC-4).
4. **The existing history call is wider than SEC-2 and stays unsafe until replaced.** *Proven:* `get_checkins` lets any HR Manager, HR User or System Manager read any goal's notes in any company, and never checks the caller is Active (`goals_api.py` 1154). It also asks for `completion_pct` and `trajectory`, which the DocType does not have (ALV-662; whether it throws or returns blanks is *not run*). It is replaced by `get_history` (AC-2, AC-71).
5. **ALV-663 closed Desk and REST on dev, but the Desk sidebar still links to "Goal Check-In".** *Proven:* `workspace_sidebar/goals_&_performance.json` line 46-47. It opens an empty list. Remove it (AC-74).
6. **The "manager changed on 1 Dec" line in the prototype cannot show an exact change date from what we store.** *Inferred:* no table here holds the date a manager changed, and DevOps asked us not to read `Version` rows per line (07 section 3). The marker shows the two dates that are on record (AC-59). **That differs from the drawn sentence, so it needs her yes.**
7. **Another brief claim to correct.** The brief said a person "writes only on the goals that moved". Her v2 decision replaced that: every open goal must be covered (design D8, v2 change 1). The spec follows v2. The brief scenario "employee with 8 goals writes on 1" is therefore superseded (traceability, B7).

---

## 1. Cross-module reach

| Touched | How |
|---|---|
| `alvoraa_goals` | `Goal Check-In` DocType (new fields, `note` no longer required); `scheduler_events["daily"]` gets one job (OPS-16); `permissions.py` unchanged (ALV-663 stays) |
| `alvoraa_portal` | new whitelisted endpoints, the form, history, manager list, HR page, Company card, Inbox count; `goals_api.create_checkin` and `get_checkins` replaced; `Alvoraa Photo Access Log` gets one new option |
| `hrms` | none edited. Read only: `access.py` helpers (`permitted_companies`, `employee_in_scope`, `permitted_employee_filters`, `refuse`) |
| `erpnext`, `frappe` | none. Company gets one Custom Field. Notification Log used for bells |
| `alvox_compensation` | none (not in this tree; *not checked*) |
| HRMS domains | **goals / appraisals** (the score rule, D-A); **org structure** (`Employee.reports_to`); **payroll, leave, attendance: none** (AC-81 proves no file under those areas changes) |
| Personas | Employee (frontline, phone), Manager (store manager), new manager after a change, HR Manager, CXO (nothing), System Manager without HR role (nothing) |

### 1.1 Question the ask

The brief's problem is real and traced to a cause: a one-way note nobody answers and no rhythm. Two notes. (a) The "waiting" list drives a decision (reply) and the system does not act for the manager, which is right. (b) The HR "Check-ins" list drives only chasing. A chasing list can turn into pressure (D10). It is kept as decided, with names only, and has no reminder button.

---

## 2. Gap analysis (done first)

**Rung used: 3 (customisation) plus 4 (endpoints, one job).** Rung 5 (a new DocType) rejected: the existing row holds everything and the extra columns are cheaper than a parent record. Rung 1 and 2 rejected: no standard feature does it (below).

| Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|
| A recurring check-in with a reply | Frappe HR ships `goal`, `employee_performance_feedback`, `appraisal`, `appraisal_cycle` (listing of `hrms/hrms/hr/doctype`); `employee_checkin` is an attendance punch, unrelated. HR Settings has `send_*_reminders` but no goal check-in rhythm. **No recurring check-in. Proven for the listing; I did not read each DocType's fields.** | Build new on the existing row | M |
| Row privacy (ALV-663) | **Already on dev** at `76cdc5289`: `goal_checkin_query` returns `1=0` and `has_goal_checkin_permission` returns True only for Administrator (`permissions.py` 164-179, `hooks.py` 61 and 76); JSON permissions are System Manager only (`goal_check_in.json` 33-35); 7 tests in `test_goal_checkin_rows_663.py`. | **Already there.** Not respecified. Only the sidebar link is left | S |
| Fix `completion_pct`, `trajectory` (ALV-662) | Not in the JSON (lines 6-26). `create_checkin` sets them anyway (`goals_api.py` 1121). Inferred: Frappe drops unknown attributes on insert | Extend: add two fields | S |
| Reply (text, who, when, "Seen") | None | Extend: four fields on the same row | S |
| "Reply owed", `nudged_on`, `manager_at_write`, `client_key`, `reply_read_on` | None | Extend: five fields on the same row | S |
| Rhythm per Company | `held_day.py` 20-60 and 113-132 is the pattern: Custom Field on Company, `create_custom_fields` in `after_migrate`, a `Company` validate guard, `get_cached_value`. HR Settings is site-wide, and her ask is per company | Configure/Extend: copy the pattern. One Select field | S |
| Who may change the rhythm | `held_day.guard_company_settings` and `_may_change_settings` (147-190) | Extend: reuse the helper, do not copy it | S |
| Daily bell once per due date | `scheduler_events["daily"]` exists (hooks.py 89-94). `told_for` in `leave_rules.py` 301 shows "the bell is the record". `_tell` in `joiner_housekeeping.py` 294 is the Notification Log bypass already argued once | Extend: one function in the daily list | M |
| HR read log | `Alvoraa Photo Access Log` (JSON read: `employee`, `employee_name`, `company`, `source` Select, `viewed_by`, `viewed_at`, `viewed_on_date`) with company scoping via `photo_log_query_conditions` (`hooks.py` 734). `log_private_read` is the pattern, fails closed | Extend: one new Select option "Check-in history" | S |
| Manager's waiting count in the Inbox | `inbox_api.py` builds the Inbox from "parts" with a fixed row-key list (`ROW_KEYS`, 86-200); `loan_reminders` (slice 175) is a worked example of adding a part | Extend: one part | S |
| Manager's waiting list screen, HR Check-ins page, form, history | None | **Build new** (screens). One sentence: nothing existing holds a reply box or an exception list | L |
| Goal row button "Check in" | An icon-only button titled "Log a check-in" (`portal.js` 24388-24390) | Extend: word button (D3) | S |
| Old one-goal modal and `create_checkin` | `growth-modals.html` 364-400, `portal.js` 28564-28600 | **Drop** (replace by the form). No second door | S |
| Manager's access to history | `get_checkins` uses `reports_to` for the manager, plus all HR | Replace with one function (SEC-2) | M |
| HR counts per branch, CXO figure, appraisal list, 1:1 agenda, threads, email, edit/delete, "Seen for all" | Not requested in this slice | **Drop** (already out in the brief) | - |

**Recommend dropping or shrinking (for Surbhi):**
1. **Drop** the old modal, `create_checkin`, `get_checkins`, the Desk sidebar link, and the unused `progress_value` field stays untouched (not ours to remove now).
2. **Shrink option, not adopted:** the Home "New replies" card could show "replies in the last 14 days" with no `reply_read_on` field. The design (5.1) says the reply leaves once the goal panel is opened, and she accepted the design, so this spec keeps `reply_read_on`. If she prefers fewer fields, say so.
3. **Single source of truth:** the check-in row is the only home of percent, outlook, note and reply. `Individual Goal.progress_pct` and `.trajectory` are untouched by a check-in (D-A).

### 2.1 Prototype words mapped to the live portal (D-B)

| Prototype says | Live portal place (read) | Label status |
|---|---|---|
| Home, "Needs you" strip with a **Check in** button | Home card "Pending for you" (`home.html` 44-49), fed by Inbox parts. **No "Needs you" strip in the live portal** (only `next-home.js`) | Place: **to confirm with her.** Button word "Check in": new |
| Bell | sidebar "Notifications" (`frame.html` 72-75) | existing |
| Inbox "Waiting on me" | Notifications page group "{0} waiting on you" (`portal.js` 9607) | existing wording; "Waiting on me" is not in code |
| "Goals" page with "Past check-ins (n)" and "All my check-ins" | Sidebar "Performance" > page "Goals & Performance" > tab "Objectives & KPIs" (`growth.html` 5-10) | placement: to confirm; new labels |
| "Team" and "Check-in history" per person | Sidebar "Team View" (`frame.html` 96), page "Team View" (`team.html` 5) | button "Check-in history": new |
| "Waiting for your reply" screen | none | new screen. Door from the Home card and the Notifications group |
| HR nav "Check-ins" | none | new sidebar item "Check-ins" |
| "Org settings" card "Goal check-ins" | sidebar "Org Settings" (`frame.html` 118), cards like `org-held-card` (`org-settings.html` 187) | card title: new |

---

## 3. Compliance-impact sub-analysis (built on 01c; I do not re-derive it)

### 3.1 Data touched

| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| `note` | sensitive (free text) | tell the manager how a goal is going | employment, per 01c section 3 (not a ruling) | No, already collected (form changes) |
| `completion_pct`, `trajectory` | internal | the figure and outlook behind the note | same | **Re-collected**: ALV-662 lost them. Needed: the form promises "Last time: 40%" |
| `reply_text`, `reply_seen`, `replied_by`, `replied_on` | sensitive (a manager's words about a person) | answer the note | same | **Yes.** Impossible without it: the reply is the slice |
| `reply_owed`, `nudged_on`, `reply_read_on` | internal | stop the release-day flood, the one nudge, the Home card | same | Yes, workflow only |
| `manager_at_write` | internal | label a reply "your manager until 30 Nov" without reading `Version` | same | Yes |
| `client_key` | internal | a retried send never duplicates | none (random id) | Yes |
| Phone draft in `localStorage` | sensitive | words are not lost with no signal | the person's own | Yes (guards in PRIV-5) |
| HR read row (`Alvoraa Photo Access Log`) | internal | prove who read whose notes | accountability | Yes, no content |
| Company rhythm | not personal | when people are due | n/a | Yes |

### 3.2 Obligations engaged

| Obligation | Source | What this slice does | Feature |
|---|---|---|---|
| Reasonable security safeguards | DPDP (01c section 5, ss.3-17 from 13 May 2027 in most sources; *not re-checked by me*) | one read rule, HR reads logged | SEC-1..6, PRIV-1 |
| Purpose limitation | DPDP | notes read only by self, current manager, HR in scope | AC-71 |
| Performance records: employment + 6 months, then erased | counsel 18 Sep and 21 Nov 2026 (read via memory notes, not letters) | **not built here**; written down (AC-88) | none. See 3.6 |
| Breach exposure from ALV-663 | counsel 1 Nov | already closed, 0 rows on every live tenant (commit message of 76cdc5289, her read-only count 13 Dec) | ALV-663 |
| `compliance-feature-map.md` | checked | I did not find a row for check-ins. *Not checked in depth.* No feature there discharges these | n/a |

### 3.3 Visibility delta (who can see what they could not before)

| Who | Newly sees | Must NOT see |
|---|---|---|
| Employee | the manager's reply on own notes; own full history | anyone else's note or reply |
| Current manager | direct reports' notes, **including notes written before they became the manager** (D9) | skip-level, peers, a leaver's notes, anyone not their report today |
| Previous manager | **nothing** after `reports_to` changes | everything of that person |
| HR (in scope) | names, dates, days waiting list; words only inside a logged history | HR of another company or branch; note text in the list; any Desk view |
| CXO and a System Manager with no HR role | nothing | everything, including the list |

### 3.4 Decision automation

The system **decides nothing about a person**. No score, rating, pay or rank changes (rule AC-84 to AC-86). "Needs help" is the person's own word and changes nothing but the note. The 7-day nudge asks the manager to reply; it records no mark. Accountable human: the current manager (replies) and HR (reads). Employee contest route: the reply cannot be edited, so a wrong reply goes to HR (Administrator-only correction, 01c Q5, **open for counsel**).

### 3.5 AI

None. No AI, no emotion or mood inference, no ranking, no streak. Nothing in this slice needs a prohibition refusal.

### 3.6 Retention and deletion

Employment + 6 months, then erased (counsel, quoted in 01c section 5). **Nothing purges performance records today** (01c section 0 item 4) and this slice does **not** build it (her decision 5). The gap is accepted in writing until the one retention slice. What this slice must do: key every row by `employee` (required), keep the reply on the same row, make no copies (AC-76), no soft-delete flag. HR read-audit rows are kept for ever (joiner decision 19 Nov; they hold no content).

### 3.7 ⚠ Open compliance questions

| Question | Who decides | Blocks |
|---|---|---|
| May HR read notes and replies (logged) under the employment use, and must the privacy notice name it? Is an Administrator-only correction enough for a wrong reply? (01c Q5) | counsel, via Surbhi | nothing in the build; kill criterion (d) |
| Is a one-tap "Seen" acceptable as a reply to counsel? (brief assumption) | counsel | nothing |
| Purge of performance records after exit + 6 months | Surbhi (one later slice) | release note wording only |

---

## 4. Definitions the whole spec uses (one meaning each)

| Term | Meaning (so two people read it the same way) |
|---|---|
| **Open goal** | An `Individual Goal` of the person with `status = "Active"` and `docstatus != 2` (both fields proven in `individual_goal.json`; `get_my_goals` filters `docstatus != 2`, `goals_api.py` 291). Development goals count (the prototype draws a Development chip). **`[to confirm]`: whether drafts (`docstatus 0`) count and whether the list is cut to the current appraisal cycle as `get_my_goals` does (`in_cycle`).** Default here: Active and not cancelled, no cycle cut |
| **Period** | A calendar period from the Company rhythm. Weekly: Monday to Sunday. Monthly: the 1st to month end. Quarterly: 1 Jan, 1 Apr, 1 Jul, 1 Oct (D1). Worked examples (13 Dec 2026 is a Sunday): see AC-25 |
| **Due (a person)** | Active Employee with a user, in a Company whose goals feature is on (`has_feature("goals")`, `subscription.py` 755), with at least one open goal, and **no check-in row dated on or after the current period's first day** |
| **Covered** | The row has a whole-number percent 0 to 100 and an outlook (and a note when the outlook is Needs help) |
| **Waiting (a note)** | `reply_owed = 1` and `replied_on` empty |
| **Usable manager** | `Employee.reports_to` is set, that employee is Active, has a user, and is not the subject `[ASSUMPTION: a manager who is inactive or has no login counts as no manager on record]` |
| **Answered** | `replied_on` is set, by a reply or by "Seen" |
| **Check-in / note** | Check-in = what a person sends in one go (many rows share a `client_key`). Note = one row on one goal. Counts are in notes (D5) |

---

## 5. Process flow

```mermaid
flowchart TD
  A[HR picks Weekly, Monthly or Quarterly per Company. Blank = Monthly] --> B[Due day arrives: a period starts]
  B --> C{Active person, user, goals feature on, at least 1 open goal?}
  C -- No --> C1[Nothing sent. Nobody marked late]
  C -- Yes --> D{Already a check-in this period?}
  D -- Yes --> D1[Nothing sent. Home card says checked in]
  D -- No --> E{Day 0 to 2 of the period?}
  E -- No --> E1[No bell. Home card still shows Check in. Never red]
  E -- Yes --> F[One bell per person per due date. Safe to run twice]
  E1 --> G
  F --> G[Person opens the form: every open goal listed, nothing pre-filled]
  G --> H{Every goal covered?}
  H -- No --> H1[Send still tappable. Each gap gets its sentence. Cursor on the first gap]
  H1 --> G
  H -- Yes --> I{Signal and answer from the office?}
  I -- No signal --> I1[Not sent. Words kept on the phone. Try again]
  I1 --> G
  I -- No answer --> I2[Check if it went through. Saved: shown as sent. Not saved: try again]
  I2 --> G
  I -- Saved --> J[One row per open goal, one transaction]
  J --> K{Usable manager?}
  K -- No --> K1[HR gets one bell with a count. Notes wait, readable by the person and HR]
  K -- Yes --> L[Manager gets one bell: name sent a check-in. No words]
  J --> M{Note with words?}
  M -- No, On track --> M1[Row saved. Nothing to reply to. Not in any waiting count]
  M -- Yes --> N[Row waiting for a reply]
  N --> O{Manager changed since written?}
  O -- Yes --> O1[Current manager answers. Old manager sees nothing]
  O -- No --> P
  O1 --> P{Reply within 7 days?}
  P -- Reply or Seen --> Q[Employee sees it under the note, with writer and date. Final]
  P -- No --> R[Manager gets ONE bell with a count. Marked nudged. Nothing more. No escalation]
  R --> P2{Reply later?}
  P2 -- Yes --> Q
  P2 -- No --> R2[Note stays waiting. No mark on anyone]
  N --> S{Employee or manager leaves?}
  S -- Employee leaves --> S1[Notes unreadable by manager. HR only. Purge is a later slice]
  S -- Manager leaves --> S2[Reports have no usable manager. HR bell with count. Notes wait]
  Q --> T{HR opens a history?}
  T -- Yes --> T1[Audit row written first. If it fails, no words are shown]
```

### 5.1 State diagram: one note (a row of Goal Check-In)

```mermaid
stateDiagram-v2
  [*] --> NothingOwed: employee sends On track with no note
  [*] --> Waiting: employee sends a note with words or Needs help
  Waiting --> Nudged: daily job, 7 days old, manager is usable
  Waiting --> Answered: current manager Reply or Seen
  Nudged --> Answered: current manager Reply or Seen
  NothingOwed --> [*]
  Answered --> [*]
  note right of Answered: final, cannot be edited or deleted by anyone below Administrator
```

| State | Stored as | Who moves it out | Server guard (refusal) | What is refused in this state | AC |
|---|---|---|---|---|---|
| NothingOwed | `reply_owed = 0` | nobody; final | n/a | any reply ("nothing to reply to"); listing in any waiting count | AC-11, AC-40, AC-50 |
| Waiting | `reply_owed = 1`, `replied_on` empty, `nudged_on` empty | current manager (Reply, Seen) | caller is the subject's current `reports_to`, both Active, caller is not subject; text 1 to 500 characters or Seen; re-read under lock | reply by HR, subject, old manager, skip-level, peer; a second reply; edit; delete | AC-44 to AC-51 |
| Nudged | as Waiting plus `nudged_on` set | current manager | same | a second nudge (never sent twice) | AC-68 |
| Answered | `replied_on` set, `reply_seen` or `reply_text` | nobody; final, **not reversible** | re-read under lock; first writer wins | everything | AC-47, AC-51 |

### 5.2 State diagram: one person in one period

```mermaid
stateDiagram-v2
  [*] --> NotDue: no open goal, or leaver, or goals feature off
  [*] --> Due: open goal and no row this period
  Due --> CheckedIn: send saved
  Due --> Due: send fails or has gaps (nothing saved)
  CheckedIn --> Due: a new period starts
  NotDue --> Due: an open goal appears
  Due --> NotDue: last open goal ends, or person leaves
```

| State | Actor | Guard | Refused | AC |
|---|---|---|---|---|
| NotDue | system | recomputed on every read | bell, Home card, form | AC-21, AC-29, AC-83, AC-89 |
| Due | employee | the shared "who is due" function | bell outside day 0 to 2, a second bell for one due date | AC-27, AC-30 to AC-32 |
| CheckedIn | employee, system | a row dated on or after the period start | a bell; "late" wording anywhere | AC-22, AC-31 |

---

## 6. Data model

### 6.1 `Goal Check-In` (existing; `alvoraa_goals/.../goal_check_in.json`). All new fields are on this row. Why not elsewhere: the reply belongs to one note, and a second DocType was rejected (gap analysis).

| Fieldname | Label | Type | Reqd | Default | Notes / why an existing field cannot carry it |
|---|---|---|---|---|---|
| `note` | Check-In Note | Long Text | **no (was yes)** | | Server rule: needed only when `trajectory = Needs Help`; max 500 chars counted on the server |
| `completion_pct` | % Done | **Int** | no | | Whole number 0 to 100 (SEC-3). ALV-662. Old rows stay blank and cannot be recovered |
| `trajectory` | Outlook | Select | no | | Options `On Track` and `Needs Help`. Screen words "On track" and "Needs help". `[ASSUMPTION]` stored values; not the goal's "At Risk" so the daily email job can never match |
| `reply_owed` | Reply Owed | Check | | 0 | Set on save: 1 if the trimmed note is non-empty, else 0. One flag read by the list, badge, nudge, HR count (OPS-14). Old rows default 0 |
| `reply_text` | Reply | Small Text | | | Plain text only. Never Text Editor or HTML. Max 500 |
| `reply_seen` | Reply Is Seen | Check | | 0 | The one word "Seen" (D2) |
| `replied_by` | Replied By | Link User | | | Set from the session |
| `replied_on` | Replied On | Datetime | | | Server time. "Answered" = this is set |
| `nudged_on` | Nudged On | Date | | | OPS-17. No new table |
| `manager_at_write` | Manager When Written | Link Employee | | | `reports_to` at save. For "your manager until 30 Nov" and for AC-59 |
| `client_key` | Send Key | Data | | | One random id per form open, shared by the rows of one send (OPS-22c). Search index only if timing fails `[not checked]` |
| `reply_read_on` | Reply Read On | Datetime | | | Set when the employee opens that goal's history, so the Home "New replies" card clears (design 5.1). See gap analysis shrink option |
| `employee`, `goal`, `checkin_date`, `employee_name` | existing | | yes | | `employee`, `checkin_date`, `owner` come from the session and server clock, never the request (SEC-3) |
| `progress_value` | existing, unused | Float | | | Left alone |

Also: `track_changes` stays 0 (proven in JSON line 38; a static test keeps it so, PRIV-3). Permissions block stays System Manager only; **the Employee row and any HR write rows stay absent** (01c SEC-1; the JSON already says so, lines 33-35).
*Index:* `Individual Goal.employee` **is** indexed (`search_index: 1`, proven in `individual_goal.json`; DevOps had it as not checked). `Goal Check-In.employee` and `goal` are not (Link fields are not indexed by default, *inferred*). Add only if the 1,000-person timing misses 500 ms.

### 6.2 `Company` (existing). One Custom Field, created in `after_migrate` the way `held_day.py` 113-132 does.

| Fieldname | Label | Type | Default | Options |
|---|---|---|---|---|
| `alvoraa_checkin_rhythm` `[proposed name]` | Goal Check-In Rhythm | Select | Monthly | Weekly / Monthly / Quarterly |

A Company that existed before the migrate has the field blank; **blank is read as Monthly in code** (the Custom Field default fills new rows only, *inferred from the `COMPANY_DEFAULTS` comment in `held_day.py` 25-26*). AC-26 reads the value from an untouched Company.

### 6.3 `Alvoraa Photo Access Log` (existing). One new option in `source`: **"Check-in history"**. Reuses `employee`, `employee_name`, `company`, `viewed_by`, `viewed_at`, `viewed_on_date`. No note text ever goes in it.

### 6.4 Endpoints (whitelisted; none `allow_guest`). `[names proposed; engineer may rename]`

| Endpoint | Reads/writes | Who | Story |
|---|---|---|---|
| `get_checkin_form()` | read: open goals + KRA name, last row and reply per goal, due state, manager name, next due | Employee | US-3, US-4 |
| `send_checkin(rows, client_key)` POST | write rows, one transaction | Employee (subject only) | US-2 |
| `checkin_sent(client_key)` | read: saved yes/no for this caller's own key | Employee | US-3 |
| `get_history(employee, goal=None, page)` | read | self, current manager, HR in scope (logged) | US-9, US-10, US-11 |
| `get_waiting(page)` | read: list + count | Manager | US-7 |
| `send_reply(checkin, text, seen)` POST | write once | current manager | US-8 |
| `mark_replies_read(goal)` POST | writes `reply_read_on` | Employee (own goal) | US-9 |
| `hr_checkins(filter, page)` | read counts and names | HR in scope | US-11 |
| `checkin_settings()` / `save_checkin_settings(company, rhythm)` POST | read/write Company | HR Manager of the company (and System Manager, see D-C) | US-6 |
| Inbox part `checkin_replies` | count | Manager | US-7 |
| daily job (not an endpoint) | bells | system | US-5, US-12 |

---

## 7. Permission and visibility matrix

**Desk and REST for Goal Check-In: closed to everyone below Administrator (ALV-663, on dev, proven).** Every row below is a **portal endpoint**.

| Actor (how counted) | Own form and send | Read own history | Read a report's history | Reply | HR Check-ins page | Open one person's history (logged) | Set rhythm |
|---|---|---|---|---|---|---|---|
| Employee (Active, own record) | yes, own goals only | yes | no | no (not their own: refused) | no | no | no |
| Manager = subject's **current** `reports_to`, both Active | as employee | yes | **yes**, all history, incl. notes written before they were manager (D9) | **yes**, once per note | no | no | no |
| Previous manager (after a change) | as employee | yes | **no, nothing** | **no** | no | no | no |
| New manager | as manager | yes | yes | yes, incl. older unanswered notes | no | no | no |
| Skip-level manager | as employee | yes | **no** | no | no | no | no |
| HR Manager / HR User, in scope (`employee_in_scope`) | as employee if they have goals | yes | via the HR route only | **no** | **yes**, names, dates, days only | **yes, logged first** (fails closed) | HR Manager of that company: yes. HR User: no |
| HR of another company or branch | as employee | yes | **no** | no | sees own scope only | no | only own company |
| CXO / System Manager with **no** HR role | as employee if they have goals | yes | **no** | no | **no** | **no** | yes (same helper as held days, see D-C) |
| Administrator | n/a | all | all | n/a | all | all | all |
| Inactive Employee (leaver) | **no**, refused | **no** | n/a | n/a | n/a | n/a | n/a |
| User with no Employee; Guest | no | no | no | no | no | no | no |

**Negative cases, stated as tests (AC-71):** a plain employee, the old manager, a skip-level manager, a peer, HR of another company, a branch HR outside their branch, a System Manager alone, a leaver, a manager of a leaver, a user with no Employee, Guest. Each is run against **every reader**: history, "Last time", waiting list, Inbox count, Home counts, HR page and counts, and the replaced `get_checkins`.
**Scope words:** "HR in scope" = `access.employee_in_scope(subject, user)` (company and branch, fails closed). "Own team" = direct reports only via a database join on `reports_to`, never `get_effective_manager`, `manager_chain` or `descendants`.
**Count of roles that can write a reply: 1** (the subject's current manager). **Count that can edit or delete a sent row: 0** below Administrator.

---

## 8. Epic and user stories

**Epic E-176: Goal check-ins, a recurring conversation.** Job: *"Every week I tell my manager how my goals are going, and I see that someone read it and answered."* Total 57 points. The first four stories ship the safety and the bug fix; nothing else is shown to a user until they pass.

| ID | Story | Pts | Screens | SEC/PRIV/OPS | ACs |
|---|---|---|---|---|---|
| US-1 | *As Asha (employee)* I want my percent and outlook kept when I save a check-in *so that* "Last time: 40%" is true. | 2 | form | SEC-3, OPS-2, OPS-24 | AC-1, AC-2 |
| US-2 | *As Asha* I want to send one check-in that covers all my open goals, safely, even on a bad signal *so that* I never lose or double-send it. | 5 | form | SEC-3, OPS-22 | AC-3 to AC-13, AC-91 |
| US-3 | *As Asha on a shared store phone* I want the form to list my goals, keep my words, and say clearly what failed *so that* I can finish in a minute. | 5 | j1, j2, j3, j7, j8, j9 | PRIV-5, OPS-12 | AC-14 to AC-24, AC-94 |
| US-4 | *As Asha* I want to know when a check-in is due, without nagging *so that* I can do it when I choose. | 3 | j0, j8, j9 | OPS-18, OPS-19 | AC-25 to AC-29, AC-93 |
| US-5 | *As Asha* I want one bell on the due date *so that* I am asked once. | 3 | j0 | OPS-16 to OPS-19, OPS-21 | AC-30 to AC-34 |
| US-6 | *As Mona (HR Manager)* I want to set the rhythm for my company and see who it affects *so that* nobody is surprised. | 3 | j19 | SEC-6, OPS-24 | AC-35 to AC-38, AC-92 |
| US-7 | *As Ravi (store manager, 18 reports)* I want one list of notes waiting for my reply, oldest first *so that* I answer the ones that need it. | 3 | j10, j13, j14 | OPS-11, OPS-14, D4 | AC-39 to AC-43 |
| US-8 | *As Ravi* I want to reply with a line or one tap "Seen", with a Send confirm for lines *so that* Asha gets an answer I meant. | 5 | j10, j13 | SEC-4, SEC-5, OPS-22 | AC-44 to AC-51, AC-95, AC-96 |
| US-9 | *As Asha* I want to see my past notes and every reply, with who wrote them *so that* I know what was said. | 5 | j4, j5, j6 | SEC-2, SEC-5, PRIV-3 | AC-52 to AC-56 |
| US-10 | *As Sunil (new manager)* I want Asha's whole history and her unanswered notes, and *Ravi (old manager)* must lose access *so that* nothing is orphaned and nothing leaks. | 3 | j11, j12, j14, j15 | SEC-2, D9 | AC-57 to AC-59 |
| US-11 | *As Mona* I want a names-only list of who has not checked in or is waiting, and a logged way to open one history *so that* I can help without reading everyone's words. | 5 | j16, j17, j18 | PRIV-1, PRIV-2, D10 | AC-60 to AC-67 |
| US-12 | *As Ravi, and as Mona* I want one nudge bell with a count when notes wait 7 days, and HR one bell when people have no manager *so that* notes do not sit unseen. | 3 | j16 | PRIV-4, OPS-20 | AC-68 to AC-70, AC-89, AC-90 |
| US-13 | **Must not.** *As Imran (employee)* I must not read or change a colleague's notes by any route *so that* my own stay private. | 3 | none | SEC-1, SEC-2, SEC-6 | AC-71 to AC-75 |
| US-14 | **Must not.** *As Asha* my words must not appear in any bell, email, log or error *so that* they never leave the row. | 3 | none | PRIV-3, OPS-21 | AC-76 to AC-78 |
| US-15 | *As Surbhi (release owner)* I want no old note to appear as waiting, a safe migrate, and the old one-goal door gone *so that* release day is quiet. | 3 | none | OPS-14, OPS-23, OPS-24, OPS-25 | AC-79 to AC-83 |
| US-16 | **Rule.** *As the appraisal owner (ALV-669)* check-ins must hold notes only and add nothing to any score *so that* scoring stays on KRAs. | 2 | none | D-A | AC-84 to AC-86 |
| US-17 | *As Surbhi* I want the retention gap written down *so that* nobody thinks this slice purges anything. | 1 | none | PRIV-6, OPS-25, OPS-7 | AC-87, AC-88 |

INVEST: every story is small enough for one engineer in a few days, none is 8, each has an oracle. US-2 and US-3 are separable (server and screen). US-16 is a rule, kept as a story because it removes code, not only adds it.
**Order:** US-13 and US-1 first (safety and bug), then US-2, US-16, US-15, then screens.

### YouTrack-ready table (not created; the user decides)

| Summary | Persona | Pts | Linked ACs | Linked requirements |
|---|---|---|---|---|
| Goal Check-In keeps percent and outlook (ALV-662) | Employee | 2 | AC-1, 2 | SEC-3, OPS-2 |
| Send one check-in covering every open goal | Employee | 5 | AC-3..13, 91 | SEC-3, OPS-22 |
| Check-in form, draft, failure states | Employee | 5 | AC-14..24, 94 | PRIV-5, OPS-12 |
| Due rule, Home card, goal-row button | Employee | 3 | AC-25..29, 93 | OPS-18, 19 |
| Daily bell once per due date | Employee | 3 | AC-30..34 | OPS-16..19, 21 |
| Company rhythm card | HR Manager | 3 | AC-35..38, 92 | SEC-6, OPS-24 |
| Manager waiting list and Inbox count | Manager | 3 | AC-39..43 | OPS-11, 14 |
| Reply and Seen | Manager | 5 | AC-44..51, 95, 96 | SEC-4, 5, OPS-22 |
| History for the employee, Home replies card | Employee | 5 | AC-52..56 | SEC-2, 5, PRIV-3 |
| History for manager and new manager | Manager | 3 | AC-57..59 | SEC-2 |
| HR Check-ins page and logged history | HR Manager | 5 | AC-60..67 | PRIV-1, 2 |
| 7-day nudge and HR no-manager bell | Manager, HR | 3 | AC-68..70, 89, 90 | PRIV-4, OPS-20 |
| Must-not: nobody reads colleagues' notes | Employee | 3 | AC-71..75 | SEC-1, 2, 6 |
| Must-not: words never leave the row | Employee | 3 | AC-76..78 | PRIV-3, OPS-21 |
| Release safety, retire old modal | Release owner | 3 | AC-79..83 | OPS-14, 23..25 |
| Rule: check-ins add nothing to a score | Appraisal owner | 2 | AC-84..86 | D-A |
| Retention gap written down | Release owner | 1 | AC-87, 88 | PRIV-6, OPS-25 |

---

## 9. Acceptance criteria

Oracle = something a test can read: a database value, a response payload, a document count, a log line, a text on a prototype-matched screen. "Fails first" means the test is committed and shown red before the fix.

### US-1
| AC | Given / When / Then |
|---|---|
| AC-1 | Given a migrated site and an Employee with an open goal, when they send a row with 40 and On Track, then `frappe.db.get_value("Goal Check-In", name, ["completion_pct","trajectory"])` returns `40` and `On Track`. Fails first on current dev (columns absent). |
| AC-2 | Given rows that predate the columns, when `get_history` loads them, then it returns 200 with `completion_pct` null and `trajectory` empty and no error. And given HR of company A, when they call the history for a company B employee, then it is refused (the unscoped `get_checkins` no longer exists as a door). |

### US-2
| AC | Given / When / Then |
|---|---|
| AC-3 | Given 5 open goals, when a send carries fewer than 5 rows, or a row with no whole-number percent or no outlook, then nothing is saved and the response names each missing row with the sentences "Type how far along it is, a whole number from 0 to 100." or "Pick On track or Needs help." |
| AC-4 | Given outlook Needs help and an empty or whitespace-only note, then refused with "Tell Ravi what help you need." (name of the usable manager; "your manager" if none). Given On track with no note, or with the note `ok`, then saved. |
| AC-5 | Given 5 valid rows where row 4 is invalid, then 0 rows are saved (count of rows with that `client_key` is 0). Given all valid, then exactly 5 rows exist, one per open goal. |
| AC-6 | Given a request carrying `employee`, `checkin_date`, `owner`, `replied_by` or `reply_owed`, then the saved values equal the session employee, the server date, the session user, empty, and the computed flag. |
| AC-7 | Percent `101`, `-1`, `40.5`, `"abc"` refused. Outlook `At Risk` or `x` refused. A 501-character note refused and a 500-character note saved (Hindi test string of 500 characters too). |
| AC-8 | A row for a colleague's goal, a Completed goal, from a leaver (Employee not Active), from a user with no Employee, and with no session: each refused; zero rows written; each refusal writes a `security.log` line (read from the file). A row for a goal that was **cancelled** while the form was open is skipped, the other rows save, and the employee sees "1 goal was closed, so it was not sent" (count pluralised). *(Changed 13 Dec 2026, Surbhi's decision S-1; agrees with AC-91.)* |
| AC-9 | Given a send saved with key K, when the same payload and K arrive again, then the row count for K is unchanged and the response says it was already saved. |
| AC-10 | `checkin_sent(K)` returns saved yes after a save and no before. Called by another user with K, it returns no (no leak of another person's send). |
| AC-11 | `reply_owed` is 1 for a note with at least one non-space character and 0 for On track with an empty note. |
| AC-12 | `manager_at_write` equals the subject's `reports_to` at save; empty if none. |
| AC-13 | Given a new open goal was added after the form loaded, when Send arrives without it, then nothing is saved and the response says "1 goal changed since you opened this form. Open it again. What you wrote is kept." `[new copy]`. Given a goal became cancelled after the form loaded, its row is ignored and the rest save. |

### US-3
| AC | Given / When / Then |
|---|---|
| AC-14 | Given Asha has 5 open goals and one Completed one, then the form shows 5 rows each with "KRA: <name>" and no prefilled percent, outlook or note, and the footer says "0 of 5 goals covered". |
| AC-15 | Given 3 of 5 covered, when she taps Send (it is not disabled), then the top says "2 goals still need an answer. The first one is open for you.", each missing row shows its own sentence, and focus is in the first missing field. |
| AC-16 | Each row shows "Last time" from the latest row for that goal: date, percent, outlook, note, and the reply with writer and date, or "Not answered yet." For a goal with no earlier row, no "Last time" block. |
| AC-17 | The form carries the line "Ravi Sharma and HR can read this. When HR opens your notes, it is recorded." With no usable manager it carries "We have no manager on record for you. HR will be told, and only you and HR can read this until one is set." |
| AC-18 | The draft key contains Asha's Employee id; sending clears it; Cancel-and-discard clears it; a draft 8 days old is deleted unread; on portal load every draft key not belonging to the signed-in person is deleted; a failed send keeps it. (DOM test; "A session switch from A to B shows B an empty form and A's key is gone".) The prototype's fixed key `ci176v2-draft` is absent from the shipped code. |
| AC-19 | With no network, Send shows in the footer "Not sent. There is no signal. What you wrote is still here and saved on this phone. Try again when you have signal." and the button reads "Try again". With a timeout it shows "We did not get an answer from the office. Your check-in may have gone through. We check before sending again, so please do not send twice." and "Check if it went through"; the check shows sent, or "It did not go through. What you wrote is still here. Try again." |
| AC-20 | Given no usable manager, after Send the screen says "We have no manager on record for you, so HR has been told." and the row exists. |
| AC-21 | Given no open goals, the form shows "You have no open goals to write on" and "Goals appear here once you or your manager create them. Nothing is due from you." with "Go to Goals"; no form, no bell. |
| AC-22 | Given a check-in this period, the screen says "You have checked in for December" and "Your next check-in is due 1 Jan 2027."; "Add another note" opens the full form and a second send saves a second full set of rows. |
| AC-23 | After a send with a manager: "Sent to Ravi Sharma", with "His reply will show under each goal." and "Your next check-in is due 1 Jan 2027." (words from the prototype; "his/her" follows the sentence as drawn, `[to confirm]` for a manager whose pronoun is unknown: use the name). |
| AC-24 | At 360 and 390 px wide: no horizontal scroll; buttons are at least 44 px high; text fields are 16 px; both outlook buttons have the same colour when pressed (neutral, not amber or red); the bell has the spoken name "Notifications, 2 unread". |

### US-4
| AC | Given / When / Then |
|---|---|
| AC-25 | Period start examples, today = given date: Weekly 17 Dec 2026 (Thursday) = Mon 14 Dec; Monthly 17 Dec = 1 Dec; Quarterly 17 Dec = 1 Oct; Weekly Sun 13 Dec = Mon 7 Dec; "Next due" from Sun 13 Dec: Weekly Mon 14 Dec, Monthly 1 Jan 2027, Quarterly 1 Jan 2027. The date source is `frappe.utils.nowdate()`. |
| AC-26 | Reading `alvoraa_checkin_rhythm` from a Company nobody has touched gives blank in the database and the code treats it as Monthly. A Company created after migrate shows Monthly. The release note states the value read. |
| AC-27 | Given Asha is due, then the live Home shows a card with "Your December check-in is due" and the button **Check in** `[card place to confirm, D-B]`; given not due, "Nothing needs you right now. Your next check-in is due 1 Jan 2027."; no red, no "overdue" or "late" anywhere (DOM and string test). |
| AC-28 | On her own goal row in "Objectives & KPIs" the icon button is replaced by a button with the word "Check in" that opens the same form with that goal's row open. It is absent on other people's goals. |
| AC-29 | With the scheduler off, the Home card and "Next due" still show correctly (same function) and no error appears. |

### US-5
| AC | Given / When / Then |
|---|---|
| AC-30 | Given 3 due people and 1 with no open goal, 1 already checked in, 1 leaver, 1 with no user, one in a company with goals off, when the job runs on a due date, then exactly 3 bells exist for that due date, each saying "Your December check-in is due" with "Write on the goals that moved." |
| AC-31 | Run the job twice the same day: the bell count is unchanged after the second run. |
| AC-32 | Bells go on due day 0, 1 and 2 only. Run on 20 Dec (Monthly) after a release: 0 bells. |
| AC-33 | Given company A's loop raises an error, company B's bells are still sent and the Error Log title carries the company name and a count, no note text. |
| AC-34 | The job issues the same number of queries for 20 and for 1,000 seeded people (2 per company plus one insert per bell); the count is recorded in the test. |

### US-6
| AC | Given / When / Then |
|---|---|
| AC-35 | The card "Goal check-ins" offers Weekly "every Monday", Monthly "on the 1st of the month", Quarterly "on 1 Jan, 1 Apr, 1 Jul and 1 Oct"; the line "Next due 1 Jan 2027, 214 people" equals the number of people the job would bell (same function, test compares the two); the button reads "Save: Weekly, 214 people". Company picker only when HR looks after more than one company. |
| AC-36 | Save by the HR Manager of company A for A: the field changes. For company B: refused with a `security.log` line. By an Employee over REST or Desk: refused. By an HR User: refused. |
| AC-37 | After a save no bell is created and no row changes for anyone; the card says "Changing this never marks anyone as late. It only changes when the next bell goes out." |
| AC-38 | A person who may not change it reads "Only an HR Manager of this company can change this." with controls disabled. |

### US-7
| AC | Given / When / Then |
|---|---|
| AC-39 | Given Ravi has 18 reports with 5 waiting notes from 4 people, the list shows 4 person cards oldest person first, 20 people a page, each note showing goal, KRA, date sent, outlook, "50% to 60% done" (this note's percent against the previous row's), the words, and Reply and Seen buttons. Home or Notifications shows "5 notes are waiting for your reply" and "From 4 people. The oldest has waited 15 days." |
| AC-40 | Given old-style rows (no reply, `reply_owed` 0) seeded for 400 people, then they appear in no list, no Inbox count, no nudge, no HR count. Fails first if "waiting" is computed from "reply is empty". |
| AC-41 | The waiting list issues the same number of queries for 18 and 400 reports (3 plus the session lookups), recorded in the test. Never one call per report. |
| AC-42 | The Notifications group shows a part "check-in replies" with a count in notes, using one COUNT query with a join; after Ravi replies, the count falls by one on the next load; there is no dismiss control. |
| AC-43 | A person with 3 notes, 2 of them On track with no note, shows "Also covered in this check-in: 2 goals, on track, no note. Nothing to reply to." and only 1 waiting note. A note written before Sunil became manager carries the chip "Written before you were her manager". With nothing waiting: "Nothing is waiting for your reply. When someone in your team sends a check-in, it appears here, oldest first." |

### US-8
| AC | Given / When / Then |
|---|---|
| AC-44 | Ravi taps Reply, types, taps "Review reply", sees "Send this to Asha now? Asha sees it straight away. You cannot change it after it is sent." with her words and the buttons "Go back and edit" and "Send to Asha". After send, `replied_on` is set, `replied_by` is Ravi's user, and Asha's goal history shows the reply at once. The confirm is in place, not a second pop-up. |
| AC-45 | An empty reply: the box is marked invalid, focus moves to it, text "Write a reply, or use Seen." 500 characters accepted, 501 refused; the counter shows "412 of 500". |
| AC-46 | Tapping Seen sends with no confirm: `reply_seen = 1`, `reply_text` empty, status line "Sent to Asha: Seen." and the row leaves the list. Asha sees the word "Seen" with his name and date. |
| AC-47 | Two replies in a row from the current manager: the second is refused "already answered" and the stored text equals the first. Two simultaneous calls leave exactly one reply. (Two database connections if the harness allows it; otherwise a recorded code read of the lock. The re-read happens under the lock.) |
| AC-48 | Reply attempts by HR, the subject (even if their `reports_to` is themselves), the previous manager, a skip-level manager, a peer, a manager of a leaver: each refused, no write, a `security.log` line read from the file. |
| AC-49 | A request parameter `replied_by` or `replied_on` is ignored. |
| AC-50 | A reply to a row with `reply_owed = 0`, or to a subject who is no longer Active, is refused. |
| AC-51 | There is no endpoint named like edit or delete a check-in or reply (source check of whitelisted names). A reply or note containing `<img src=x onerror=alert(1)>` renders as that literal text and no `img` element exists in history, "Last time", the waiting list or the HR history (DOM test). |
| AC-95 | Usability (manual, five people: three DTC store managers and two employees, design section 14): 4 of 5 answer the oldest note with Seen in under 30 seconds without help, 4 of 5 complete a typed reply with the confirm, 4 of 5 employees find the reply. Changes the design if two managers say they would never type on a phone. |
| AC-96 | Given Ravi opens the reply box and Asha's `reports_to` changes to Sunil before he sends, then Ravi's send is refused and Sunil can reply. |

### US-9
| AC | Given / When / Then |
|---|---|
| AC-52 | On Asha's goal panel, "Past check-ins (2)" lists newest first: date, outlook, "40% done", the words, and each reply as "Ravi Sharma (your manager until 30 Nov) · 29 Nov 2026" or "Sunil Kumar (your manager since 1 Dec) · 3 Dec 2026". A line the viewer wrote is labelled "You"; any other writer is shown by name and role at the time (design v2 change 2). |
| AC-53 | "All my check-ins" lists all goals grouped by check-in, newest first, paged 50, with one query plus the audit-free read (self reads are not logged). |
| AC-54 | An unanswered note shows "Not answered yet. Sent 15 days ago to Ravi Sharma." and the same wording on day 2 and day 20; no element has a red or amber class and the words overdue, late, penalty do not appear. A note with `reply_owed = 0` shows "No note." |
| AC-55 | After Ravi replies, Asha's Home shows "New replies from your manager" with "Ravi Sharma replied on Stock count accuracy." and "Open goal"; after she opens that goal's history (`mark_replies_read`), the reply leaves the card. |
| AC-56 | With no usable manager, an unanswered note shows "No manager on record. HR can read this note." |

### US-10
| AC | Given / When / Then |
|---|---|
| AC-57 | Ravi, on Team View, taps "Check-in history" on Imran's row and sees all Imran's goals grouped by check-in, newest first; his own replies read "You". |
| AC-58 | After Asha's `reports_to` changes from Ravi to Sunil: Sunil reads her whole history and may reply to unanswered older notes; Ravi's history call returns refusal and his waiting list drops her notes at once (no wait for a job). |
| AC-59 | A dashed marker line shows where the manager changes: "Your manager changed. Ravi Sharma until 29 Nov 2026, Sunil Kumar from 3 Dec 2026." built from `manager_at_write` and `replied_by` dates; no `Version` row is read (a query-log test). `⚠ differs from the drawn "1 Dec" (section 0 item 6)`. |

### US-11
| AC | Given / When / Then |
|---|---|
| AC-60 | Mona opens the HR "Check-ins" page and sees one card per company in her scope: "December check-in. Everyone with at least one open goal: 214 people. Due 1 Dec 2026, Monthly." and four count buttons: Not checked in yet, Notes waiting for a reply, No manager on record, Checked in. No red, no percentage, no rank. The list under a button is longest-waiting first, 20 per page, footer "Showing 5 of 46, longest-due first." |
| AC-61 | The response keys are exactly an allow-list: employee id, name, dates, days waiting, count, manager name. No note, percent, outlook or reply key (assert the payload). |
| AC-62 | A company B person is absent for HR of A; a store HR person sees only their branch; an employee with no branch is absent for a branch-scoped HR; counts equal list totals (the "notes waiting" count equals the sum of notes of the listed people). |
| AC-63 | No export button; no Reply, edit or "remind" control (DOM and source check). |
| AC-64 | Mona taps "Open history" on Asha: one `Alvoraa Photo Access Log` row with `source = "Check-in history"`, `employee`, `employee_name`, `company`, `viewed_by`, `viewed_at`, `viewed_on_date`; the first line reads "Your opening of this history is recorded. HR can read it but cannot reply or change anything." A second open the same day leaves one row. |
| AC-65 | Force the audit insert to fail: the response carries no notes. |
| AC-66 | The audit row holds no note text; HR of A cannot list B's rows; a manager or self read writes no row. |
| AC-67 | A System Manager with no HR role and a CXO user get a refusal (with a `security.log` line) on the page, counts and history, and the sidebar item is absent for them. |

### US-12
| AC | Given / When / Then |
|---|---|
| AC-68 | Given Ravi has 4 notes aged 7 or more days, the job sends him **one** bell "4 notes have waited 7 days for your reply" `[copy new; count-only per her decision 7]`, sets `nudged_on` on those 4, and a rerun sends nothing. A manager change before day 7 sends the nudge to the new manager. Never to a leaver. |
| AC-69 | Given 3 people in company B have no usable manager and waiting notes, B's HR Manager gets one bell "3 people have no manager on record. Their check-ins wait for HR until a manager is set." per due date; company A's HR (the one `get_hr_manager_employee` would return) gets none. |
| AC-70 | HR Home carries a row with the same sentence as the bell. |
| AC-89 | Given an employee leaves (status not Active), then no bell goes to them, their manager's history call is refused, their notes drop out of the manager's waiting list and Inbox count, and HR in scope can still open the history (logged). |
| AC-90 | Given a manager leaves, their reports have no usable manager; replies are refused for everyone; HR gets the AC-69 bell; the notes remain readable by the person and HR. |

### US-13 (must-not)
| AC | Given / When / Then |
|---|---|
| AC-71 | The 15-actor matrix of 01c SEC-2 (self, current manager, previous manager, skip-level, peer, HR same company, HR other company, HR of A and B, branch HR, HR User, System Manager only, leaver, leaver's manager, no Employee, Guest) against each reader, asserting the **payload**. The test site holds two Companies, a company-scoped HR, a branch-scoped HR, a `reports_to` change, a leaver and rows; zero refusals on a site without these proves nothing. |
| AC-72 | The existing seven tests in `test_goal_checkin_rows_663.py` (REST list, read, write, create, HR and System Manager, custom DocPerm, portal door) still pass, and they are the trace for SEC-1. (Proven: they exist; they passed per the commit message; I did not run them.) |
| AC-73 | Source check, comments stripped: the new readers never call `get_effective_manager` or `get_hr_manager_employee`; `scripts/check_scope_traps.py` passes; HR scope is `permitted_employee_filters`, never `{}`. |
| AC-74 | The Desk sidebar entry "Goal Check-In" is gone from `goals_&_performance.json`; the JSON permissions still list System Manager only. |
| AC-75 | Every new endpoint called without a session returns 403 (HTTP); none is `allow_guest` (static check); every read response carries `Cache-Control: no-store` (HTTP); every refusal is a line in the log file. |

### US-14 (must-not)
| AC | Given / When / Then |
|---|---|
| AC-76 | Save a note and a reply holding the sentinel `ZZ-176-SENTINEL`; run the bell job and the nudge. The sentinel is absent from Notification Log (`subject` and `email_content`), Email Queue, Error Log, Version, Comment, `security.log` and the captured `enqueue` kwargs. |
| AC-77 | `Email Queue` row count is unchanged after a check-in, the job and a reply. This also settles whether a bell insert queues mail (not checked until run). |
| AC-78 | `track_changes` is 0 (static); a bell opens a portal screen, not `/app/goal-check-in/...` `[how the portal routes a bell: not checked]`. |

### US-15
| AC | Given / When / Then |
|---|---|
| AC-79 | Dry run per `REHEARSAL.md` sections 3-4 (**for her approval; not run**): row count before equals after; the new columns exist; the Company field exists and the value read from an untouched Company is stated; migrate time recorded; `scripts/check_app_integrity.py` passes; the job run with `today` set to a due date, stdout and stderr both captured; an Employee login cannot read another's row. Old rows keep blank percent and outlook, and the release note says so. |
| AC-80 | `gp-checkin-modal`, `gpOpenCheckin`, `gpSubmitCheckin` and `goals_api.create_checkin` and `get_checkins` are gone (static); `scripts/check_api_paths.py` passes; the `ignore_permissions` ceiling in `test_portal_security_010` rises only by the named new inserts. |
| AC-81 | `git diff` for the slice touches no file under payroll, leave or attendance and not `deploy/nginx.conf` (path check). |
| AC-82 | ALV-663's rule is intact after the slice (AC-72) and rollback wording is in the release note: "a rollback to the old image re-opens ALV-663". |
| AC-83 | Given a tenant with the goals feature off, no bell, no Home card, no HR page entry, and the new endpoints refuse or return empty. |

### US-16 (rule)
| AC | Given / When / Then |
|---|---|
| AC-84 | **Rule: a check-in holds notes only and adds nothing to any score.** Given Asha's goal with `progress_pct` 30 and `trajectory` On Track, when she sends 40 and Needs help, then the goal's `progress_pct`, `trajectory`, `actual_progress` and `modified` are unchanged. ⚠ DECISION D-A. |
| AC-85 | Source check: nothing in the appraisal or goal-score code (`performance_api.py`, `goals_api.goal_average`, `controllers/kpi.py`) reads the `Goal Check-In` DocType. |
| AC-86 | After a Needs help check-in, `send_progress_reminders` (unchanged) selects no goal because of it and the `Email Queue` count is unchanged (her decision 6, OPS-15 option b). |

### US-17
| AC | Given / When / Then |
|---|---|
| AC-87 | Given a seeded leaver, deleting all Goal Check-In rows by `employee` removes every note and reply of that person and leaves no copy anywhere searched in AC-76. (Shows the keying is purge-ready. The purge itself is not built.) |
| AC-88 | The release note contains the sentence "Check-ins and replies are not yet erased 6 months after an employee leaves. That is the retention slice." and names Surbhi as the accepter. |

### Edge and persona ACs
| AC | Story | Given / When / Then |
|---|---|---|
| AC-91 | US-2 | Given a goal is cancelled or completed **after** a note was written, the note and its reply stay in history and the manager can still reply; the form no longer lists the goal. |
| AC-92 | US-6 | Given a Company is Monthly and Asha checked in on 2 Dec, when HR switches it to Weekly on Wed 16 Dec, then no bell is sent because of the save, Asha shows as Due live (no row on or after Mon 14 Dec), and no screen says "late". The bell job would send her one only on day 0 to 2 of a period (Mon 14 to Wed 16 Dec), so a switch on Thu 17 Dec sends none until Mon 21 Dec. Switching Weekly to Monthly makes anyone with a row on or after the 1st not due. |
| AC-93 | US-4 | Given a joiner whose first goal appears on day 10 of the period, the Home card shows Check in at once and no bell is sent for that period (outside day 0 to 2). |
| AC-94 | US-3 | Every new user-facing string passes through the portal's translation function (`drT`/`__`) or Python `_()`; a static check lists any literal that does not. Hindi is wording only and reaches nobody until ALV-462 is decided. |

**Total: 96 acceptance criteria** (AC-1 to AC-96). Persona scenarios with an AC: see section 18. Prototype v2 has 20 jump screens (j0 to j19); all 20 are traced.

---

## 10. Test steps with full navigation

People are made up: Asha Verma (employee), Ravi Sharma (her manager), Sunil Kumar (her new manager), Imran Khan (colleague), Mona Iyer (HR Manager). Labels marked **(code)** were read in the live portal; **(new)** come from prototype v2 and are not in code yet; **(confirm)** need her yes (D-B).

| T | Persona, door | Click path in order | Exact words you must see | ACs |
|---|---|---|---|---|
| T-1 | Asha, ESS `/hrms-employee`, phone width 390 | Sidebar **Performance** (code) > page **Goals & Performance** (code) > tab **Objectives & KPIs** (code) > on her own goal tap **Check in** (new; today an icon titled "Log a check-in") | Form title "December check-in" (new). Each row "KRA: <name>". Footer "0 of 5 goals covered" | AC-14, AC-28 |
| T-2 | Asha, same form | Leave 2 rows empty > tap **Send to Ravi Sharma** (new) | "2 goals still need an answer. The first one is open for you." then row sentences "Type how far along it is, a whole number from 0 to 100." and "Pick On track or Needs help." | AC-3, AC-15 |
| T-3 | Asha | Row 1: type `50`, tap **Needs help**, leave note empty > Send | "Tell Ravi what help you need." (new) | AC-4 |
| T-4 | Asha | Fill all 5 (one note `Scanner blocked, counted by hand.`) > Send | "Sent to Ravi Sharma" and "Your next check-in is due 1 Jan 2027." | AC-5, AC-23 |
| T-5 | Asha | Switch phone to airplane mode > Send | "Not sent. There is no signal. What you wrote is still here and saved on this phone. Try again when you have signal." and button "Try again" | AC-19 |
| T-6 | Ravi, ESS | Sidebar **Notifications** (code) > group "5 waiting on you" (code wording "{0} waiting on you") > row "Check-in replies" (new) > **Open** | "5 notes are waiting for your reply" (new), "Oldest first" | AC-39, AC-42 |
| T-7 | Ravi | On Asha's note tap **Reply** > type `Scanner arrives Wed.` > **Review reply** > read > **Send to Asha** | "Send this to Asha now? Asha sees it straight away. You cannot change it after it is sent." Then "Sent to Asha." | AC-44 |
| T-8 | Ravi | On another note tap **Seen** (no confirm) | "Sent to Asha: Seen." and the note leaves | AC-46 |
| T-9 | Asha | Home, card "New replies from your manager" (new, place to confirm) > **Open goal** | "Ravi Sharma replied on Stock count accuracy." then under the note "Ravi Sharma (your manager until 30 Nov)" | AC-52, AC-55 |
| T-10 | Sunil (set Asha's manager to Sunil first) | Sidebar **Team View** (code) > Asha's row > **Check-in history** (new) | Whole history, dashed line "Your manager changed." and an older note chip "Written before you were her manager" | AC-43, AC-58, AC-59 |
| T-11 | Ravi after the change | Sidebar **Team View** > Asha | Not listed; calling her history shows a refusal | AC-58 |
| T-12 | Mona, ESS | New sidebar item **Check-ins** (new) > card "December check-in" > button **Notes waiting for a reply** > **Open history** on Asha | Names, days and no words in the list; then "Your opening of this history is recorded. HR can read it but cannot reply or change anything." | AC-60, AC-64 |
| T-13 | Mona | Sidebar **Org Settings** (code) > card "Goal check-ins" (new) > choose **Weekly** > button "Save: Weekly, 214 people" (new) | "Saved for <company>." style toast as the held-days card (code: "Saved for {company}.") | AC-35, AC-36 |
| T-14 | Imran, Desk | Type `/app/goal-check-in` in the address bar | An empty list or a permission error, never Asha's note | AC-72 |
| T-15 | Imran, HTTP | `GET /api/resource/Goal Check-In` with his session | 403 or an empty list | AC-72 |
| T-16 | Admin (test) | Run the daily job twice with `today` = 1 Dec 2026 | bells equal "n people"; second run adds 0 | AC-30, AC-31 |

---

## 11. Edge cases and boundaries (only ones that can happen here)

| Case | What the spec says |
|---|---|
| **Manager changes mid-cycle** | Current `reports_to`, read live, decides access. Old replies stay with the writer's name and a "manager until" label. Unanswered older notes go to the new manager, chip "Written before you were her manager" (D9). Old manager loses everything at once. AC-52, 57-59, 96 |
| **No manager** | Nobody may reply. HR in scope is told with one bell and a count. Note readable by the person and HR. AC-20, 56, 69 |
| **Manager is inactive or has no login** | Treated as no usable manager `[ASSUMPTION]`. AC-90 |
| **Employee leaves** | No bells; manager refused; HR only; rows kept until the later retention slice. AC-89, 87 |
| **Manager leaves** | As "manager inactive". AC-90 |
| **Frequency changed mid-period** | Calendar periods are recomputed; the period you are in just changes length. A person with no row since the new period start becomes Due live and may get a bell only inside day 0 to 2. Nobody is marked late. AC-92, AC-37 |
| **Missed periods** | Nothing carries over, no catch-up bell, no mark. The next period starts clean. AC-32, AC-54 |
| **First run after release** | Outside day 0 to 2: no bells. AC-32 |
| **Joiner mid-period** | Due live from the day a goal exists; no bell until the next period's day 0. AC-93 |
| **Multiple companies** | Rhythm per Company; HR sees only companies in `permitted_companies` / `employee_in_scope`; "no manager" bell never crosses companies. AC-62, AC-69 |
| **More than 20 open goals** | The form lists all; the send accepts at most as many rows as open goals. `[ASSUMPTION: 20 is the NFR ceiling in nfr-budget.md section 1; I did not re-read it for this spec]` |
| **Goal added or cancelled while the form is open** | AC-13 |
| **Double tap / retry / two devices** | `client_key` makes a repeat harmless. AC-9, AC-47 |
| **Concurrent reply by old and new manager** | One reply, first writer wins. AC-47, AC-96 |
| **Back-dating** | `checkin_date` is the server date; the request cannot set it. AC-6 |
| **Cancelled / amended** | Goal Check-In is not submittable (no `is_submittable` in the JSON, proven); a cancelled goal keeps its notes. AC-91 |
| **Re-hired employee** | Same Employee record or a new one: a new record starts empty; an old record that is Active again sees its old notes. Not tested; rare. `[not checked]` |
| **Mutual reporting lines (A reports to B, B to A)** | Each is the other's manager and may reply to the other's notes. Not blocked. Rare and harmless to the rule. No AC (user may choose to refuse) |
| **Time zone / DST** | `nowdate()` on the site clock; India has no DST. Not tested beyond AC-25 |
| **Bulk import** | No import path exists (Desk and REST closed). None |
| **Hindi text** | 3 bytes per character; 500-character cap counted in characters, row about 3.5 KB (07 OPS-25). AC-7 |

---

## 12. Non-functional requirements (numbers from `nfr-budget.md` as DevOps quoted them in 07 section 3; I did not re-open the budget file)

| Item | Requirement | AC |
|---|---|---|
| Volume | About 1,000 rows a week at 500 people if Weekly with about 2 lines each `[ASSUMPTION]`. With every goal now mandatory this estimate is **too low**: rows = people x open goals per check-in. 500 people x 5 goals Weekly = 2,500 rows a week, about 130,000 a year, about 450 MB a year at 3.5 KB. **Needs DevOps to restate OPS-25 for D8-v2.** Monthly is a quarter of that | flagged, section 15 |
| Response | whitelisted call p95 at most 500 ms; manager view at most 1.5 s; employee surface p95 at most 2.5 s on 3G | AC-41 |
| Queries (same count at 20 and at 1,000) | waiting list 3; Inbox count 1 COUNT; HR counts 1 per company; HR list 1 per page of 20; history 1 per page of 50 plus 1 audit insert for HR; form 2; job 2 per company | AC-34, AC-41, AC-42, AC-53 |
| Background | One function in `scheduler_events["daily"]`, no new queue or container. Time it at 1,000 people; over 60 s moves it to `daily_long` | AC-34 |
| Commit | every 100 bells | AC-33 |
| Rate | existing nginx `/api/` limit (120 a minute per IP, burst 30, refusal is 503 not 429). One 503 reads to the user as "no answer" (S11). No new limiter | AC-19 |
| Page weight | no new page or file; code rides in `portal.js` | OPS-8 (see traceability) |
| Sensitive data | note and reply are sensitive; PRIV-3 and PRIV-5 apply | AC-76, AC-18 |

---

## 13. Migration and backfill

| Item | Action |
|---|---|
| New columns on Goal Check-In | added by `bench migrate`; **nothing backfilled** |
| Old rows | live tenants hold **0** rows (her read-only count, 13 Dec, in commit `76cdc5289`); dev and local may hold some. Old rows keep blank percent and outlook and `reply_owed` 0. They appear nowhere (AC-40) |
| Company field | created in `after_migrate` (and `after_install` as held days does); blank = Monthly |
| Photo Access Log option | one new Select option |
| Rollback | redeploy the previous image with migrations off; new columns stay unused. **The rollback re-opens ALV-663** (AC-82) |
| Dry run | `REHEARSAL.md` sections 3-4, for her approval, not run (AC-79) |

---

## 14. Notifications and messages (exact copy; no note or reply text anywhere)

| When | To | Copy | Source |
|---|---|---|---|
| Due day 0 to 2, once per due date | Employee, bell only | "Your December check-in is due" with "Write on the goals that moved." | design 5.1 |
| Employee sends | current manager, bell | "Asha Verma sent a check-in" (name only) | design 7 |
| 7 days, once per note, one bell per manager per run | manager | "4 notes have waited 7 days for your reply" | new, count-only per her decision 7 |
| No usable manager, once per due date | each HR user in scope of those people | "3 people have no manager on record. Their check-ins wait for HR until a manager is set." | design v2 change 3 |
| Reply sent | **no bell** (Home card "New replies from your manager" is the door). `⚠ nice to know`: ask whether a bell is wanted | | |
| Email | **none** from this slice (AC-77) | | |

Never in any of these: a note, a reply, a percent, an outlook, the word "late" or "overdue".

---

## 15. Localisation and accessibility

Every new string goes through `drT`/`__` (JS) or `_()` (Python) (AC-94). Dates as "1 Jan 2027" like the prototype. Phone first at 360 to 390 px, 16 px text, 44 px buttons, a word beside every icon, state shown by word plus colour (AC-24). A screen reader hears "Mark as seen, for Asha" for Seen and "Notifications, 2 unread" for the bell. Hindi: machine-drafted strings exist in the design section 10; **nobody has Hindi set today (ALV-462)** so this reaches nobody yet. A shift worker with no laptop does everything on the phone; there is no Desk step.

## 16. Audit and traceability of change

| What | Where it is recorded | Reconstructable a year later |
|---|---|---|
| Who wrote a note and when | the row: `employee`, `owner`, `creation`, `checkin_date` | yes |
| Who replied and when | `replied_by`, `replied_on` on the row | yes |
| Who was the manager then | `manager_at_write` | yes |
| HR read of a history | `Alvoraa Photo Access Log`, one row per viewer, person and day, kept for ever, no content | yes (who, whom, when) |
| Refusals | `security.log` (rotates about 2 MB; not a long record, per `access.py` docstring) | **no, only recent** |
| Rhythm changes | Company's own version history | `[not checked]` whether Company tracks changes |
| Manager reads | **not logged** (they are the intended reader) | n/a |
| Row edits | none possible | n/a |

---

## 17. ⚠ Decisions, open questions, assumptions

### ⚠ Decisions for Surbhi (flags)

| # | Decision | Default in this spec | Blocks |
|---|---|---|---|
| **D-A** | The check-in's percent must not feed the goal's `progress_pct` (it feeds the appraisal score today) | Not copied; AC-84 to 86 | US-16, ALV-669 |
| **D-B** | Build in the live portal and map the prototype's words (section 2.1); confirm the Home place for the card and that "Goals" means the "Objectives & KPIs" tab | live names | all screens |
| **D-C** | May a System Manager with no HR role (the CXO) change the company rhythm, as `held_day._may_change_settings` allows? She decided CXO reads no notes; this is a setting, not a read | allow, same helper | AC-36 |
| **D-D** | Marker line shows the dates on record, not the drawn "1 Dec" | as written | AC-59 |
| **D-E** | "Open goal" definition (drafts, current cycle only) | Active, not cancelled, no cycle cut | AC-14 |
| **D-F** | OPS-18 window: due day plus 2 days (3 days in all) | 3 days | AC-32 |

### Open questions

| Question | Owner | Blocks |
|---|---|---|
| Restate row volume and storage for the mandatory-cover rule (about 2.5x the brief's estimate) | `hrms-devops-engineer` | OPS-25 numbers only |
| Does an Employee delete their own bell (OPS-17)? If yes the person may be belled again inside the window | engineer, local bench | OPS-17 wording |
| Does a Notification Log insert queue mail on this Frappe version (OPS-21)? | engineer; AC-77 settles it | nothing; the AC decides |
| How does the portal route a bell (AC-78)? | engineer | nothing |
| Does `get_my_goals`' cycle cut apply to the form? (D-E) | Surbhi | AC-14 |
| Should the employee get a bell when a reply arrives? | Surbhi | nothing (nice to know) |
| Counsel questions in 3.7 | Surbhi | nothing in the build |

### Her recorded decisions used as decided (not reopened)

Brief gate (5 items), design gate (D1 to D11, note-optional on On track, draft guards by security), security (7 decisions: ALV-663 first, row count approved, no HR Desk view, CXO reads no notes, purge later, "Needs help" does not change trajectory, one nudge bell with a count each), Q4 `reports_to` live. OPS-12 decided by PRIV-5. OPS-15 decided as option (b). OPS-20 decided as count-only.

### OPS items still waiting for her word

OPS-18 (3-day window, still an `[ASSUMPTION]`, D-F), OPS-24 (dry run: needs her approval to run), OPS-27 (each monitoring read needs her approval on the stack it names), OPS-20 (the exact count wording is hers; mine is in section 14, new). OPS-16/17/19 are engineer measurements, not her decisions.

### Assumptions

`[ASSUMPTION]` Monthly default. `[ASSUMPTION]` stored outlook values "On Track" and "Needs Help". `[ASSUMPTION]` a manager who is inactive or without a login is "no usable manager". `[ASSUMPTION]` 500 characters for both (D7, accepted). `[ASSUMPTION]` the 20-goal ceiling.

---

## 18. Traceability

**Brief lines** (section and line paraphrase), prototype screens (jump list index j0-j18 in `prototype-v2/index.html` line 533-552), SEC, PRIV, OPS, design decisions and persona scenarios. "Test" = an AC that names the test; **no row is claimed as tested before the test exists. All tests are to be written; none exists yet except AC-72's seven.**

| Source | ID / line | Story | AC | Status |
|---|---|---|---|---|
| Brief | Job: write, see it read and answered | US-3, US-8, US-9 | 44, 52 | covered |
| Brief | Pain: percent and outlook lost (ALV-662) | US-1 | 1, 2 | covered |
| Brief | No screen shows history | US-9, US-10 | 52-59 | covered |
| Brief | Rhythm per Company, default Monthly | US-6 | 26, 35, 36 | covered |
| Brief | Reply: one per note, "Seen" counts | US-8 | 46, 47 | covered |
| Brief | Reminder: bell only, once per due date | US-5 | 30-32 | covered |
| Brief | KRA name on the form | US-3 | 14 | covered |
| Brief | "Waiting for your reply" list, oldest first | US-7 | 39 | covered |
| Brief | Reminder to manager at 7 days, once | US-12 | 68 | covered |
| Brief | HR read of one history logged | US-11 | 64-66 | covered |
| Brief | Retention traced | US-17 | 87, 88 | covered (gap accepted) |
| Brief | Test on a fresh site, migrate dry run | US-15 | 79 | covered |
| Brief | "Not doing": email, edit/delete, skip-level, threads, templates, attachments, AI, streaks, per-person frequency, private notes | US-8, US-13 | 51, 63, 71, 77 | covered by the "must not" ACs |
| Brief | Success: notes lost 0; reads of another's check-in 0 | US-1, US-13 | 1, 71 | covered |
| Brief | Kill criteria a to d | n/a | none | **gap: management decision, no AC** (they are post-release measures; Surbhi owns) |
| Brief decision | Reply visible at once, with Send confirm | US-8 | 44 | covered |
| Brief decision | Rows per goal; due once per person | US-2 | 5, 22 | covered |
| Brief decision | Appraisal list is a later slice | n/a | none | not adopted, her decision |
| Brief decision | "Needs help / On track" | US-3 | 24 | covered |
| Brief decision | Ask 2 managers and 2 employees | US-8 | 95 | covered (manual) |
| Brief Q4 | which manager | US-10 | 58 | covered (settled: `reports_to` live) |
| Design D1 | calendar periods | US-4 | 25 | covered |
| Design D2 | Seen no confirm | US-8 | 46 | covered |
| Design D3 | word button "Check in" | US-4 | 28 | covered |
| Design D4 | Inbox badge counts waiting | US-7 | 42 | covered |
| Design D5 | count in notes; no "Seen for all" | US-7 | 39, 42 | covered |
| Design D6 | history on goal panel / person view; HR reads logged | US-9, US-10, US-11 | 52, 57, 64 | covered |
| Design D7 | 500 characters | US-2, US-8 | 7, 45 | covered |
| Design D8 | On track with no note needs no reply | US-2, US-7 | 11, 40, 43 | covered |
| Design D9 | new manager answers; old loses access | US-10 | 58 | covered |
| Design D10 | HR list names only, no export, opening logged | US-11 | 61, 63, 64 | covered |
| Design D11 | Send tappable then shows gaps | US-3 | 15 | covered |
| Design v2 AC 11 to 16 | cover, last time, labels, new manager, no waiting for On track, HR page | US-2, 3, 9, 10, 11 | 3, 16, 52, 58, 40, 60 | covered |
| Design 15.1 to 15.10 | form, send, door, history, reply, list, nudge, setting, failure words, no text in bells | US-2..12, 14 | 3-70, 76 | covered |
| Design S7 to S23 states | no manager, no goals, already checked in, no signal, no answer, history, not answered, Seen, list, reply box, confirm, nothing waiting, setting, empty reply, 500 limit | US-3, 7, 8, 9 | 17-22, 19, 43, 44-46, 54 | covered |
| Prototype j0 Employee Home due | US-4 | 27 | covered |
| Prototype j1 form open row | US-3 | 14, 16 | covered |
| Prototype j2 form 3 of 5 then Send | US-3 | 15 | covered |
| Prototype j3 no manager | US-3 | 17, 20 | covered |
| Prototype j4 Goals with Past check-ins | US-9 | 52 | covered |
| Prototype j5 one goal's history, two managers | US-9 | 52 | covered |
| Prototype j6 all my check-ins | US-9 | 53 | covered |
| Prototype j7 no open goals | US-3 | 21 | covered |
| Prototype j8 already checked in | US-3 | 22 | covered |
| Prototype j9 not sent, no signal | US-3 | 19 | covered |
| Prototype j10 Ravi waiting list | US-7 | 39 | covered |
| Prototype j11 Ravi Team | US-10 | 57 | covered |
| Prototype j12 one person's history | US-10 | 57 | covered |
| Prototype j13 nothing waiting | US-7 | 43 | covered |
| Prototype j14 Sunil waiting list, older note | US-10 | 43, 58 | covered |
| Prototype j15 Sunil full history | US-10 | 58, 59 | covered |
| Prototype j16 HR Check-ins | US-11 | 60 | covered |
| Prototype j17 HR waiting for a reply | US-11 | 60, 62 | covered |
| Prototype j18 HR opening a history (recorded) | US-11 | 64 | covered |
| Prototype j19 HR company setting | US-6 | 35 | covered |
| Prototype demo bar "Seen confirm" switch | US-8 | none | not adopted: a demo control, not product (D2 decided no confirm) |
| Security | SEC-1 Desk and REST closed | US-13 | 72, 74 | covered (tests exist for the rule; sidebar AC new) |
| Security | SEC-2 one read rule, 15-actor matrix | US-13 | 71, 73 | covered |
| Security | SEC-3 write path and ALV-662 | US-1, US-2 | 1, 6-8 | covered |
| Security | SEC-4 reply right manager, once, plain | US-8 | 47-50 | covered |
| Security | SEC-5 render as text | US-8 | 51 | covered |
| Security | SEC-6 signed in, no-store, refusals logged, setting scoped | US-6, US-13 | 36, 75 | covered |
| Privacy | PRIV-1 HR reads logged, fail closed | US-11 | 64-66 | covered |
| Privacy | PRIV-2 HR list minimum | US-11 | 61-63 | covered |
| Privacy | PRIV-3 words never leave the row | US-14 | 76, 78 | covered |
| Privacy | PRIV-4 bells to entitled people only | US-12 | 68, 69, 89 | covered |
| Privacy | PRIV-5 phone draft guards | US-3 | 18 | covered |
| Privacy | PRIV-6 retention | US-17 | 87, 88 | covered (purge not built, her decision 5) |
| DevOps | OPS-1 row rule | US-13 | 72 | covered (already on dev) |
| DevOps | OPS-2 ALV-662 first | US-1 | 1 | covered |
| DevOps | OPS-3 one daily job, bell first | US-5 | 30, 31 | covered |
| DevOps | OPS-4 rhythm on HR Settings | n/a | none | superseded by the brief: per Company (07 section 3 says so) |
| DevOps | OPS-5 one joined query, paged | US-9 | 41, 53 | covered |
| DevOps | OPS-6 per goal or per person | n/a | 5 | settled by her brief decision 2 |
| DevOps | OPS-7 retention story | US-17 | 87, 88 | covered |
| DevOps | OPS-8 nothing on the page-load path | US-15 | none | **gap: add a check that `assets.json` and the request list are unchanged. Not given an AC; I recommend AC: "no new request on first load" (engineer)** |
| DevOps | OPS-9 no-store | US-13 | 75 | covered |
| DevOps | OPS-10 endpoints signed-in, no text in logs | US-13, US-14 | 75, 76 | covered |
| DevOps | OPS-11 waiting list 3 queries | US-7 | 41 | covered |
| DevOps | OPS-12 phone draft | US-3 | 18 | covered |
| DevOps | OPS-13 no extra cache | US-15 | none | **gap: an FYI; no AC (nothing to test but absence). Mark not testable by decision** |
| DevOps | OPS-14 reply owed only on new rows | US-7, US-15 | 11, 40 | covered |
| DevOps | OPS-15 Needs help and the daily email | US-16 | 84, 86 | covered (her decision 6) |
| DevOps | OPS-16 one daily function, timed | US-5 | 34 | covered |
| DevOps | OPS-17 once per due date, safe twice | US-5 | 31 | covered |
| DevOps | OPS-18 window, no catch-up, scheduler off | US-4, US-5 | 29, 32 | covered; window length awaits D-F |
| DevOps | OPS-19 loop per company, one set query, commit every 100 | US-5 | 33, 34 | covered |
| DevOps | OPS-20 one bell per manager, count | US-12 | 68, 69 | covered |
| DevOps | OPS-21 no text, no email | US-14 | 76, 77 | covered |
| DevOps | OPS-22 caps, all or none, same key, one reply, signed in | US-2, US-8 | 3-9, 47 | covered |
| DevOps | OPS-23 no route, no nginx change | US-15 | 80, 81 | covered |
| DevOps | OPS-24 migration | US-15 | 79 | covered (dry run awaits her) |
| DevOps | OPS-25 backups and retention | US-17 | 88 | covered, with the volume correction in section 12 |
| DevOps | OPS-26 query budgets | US-7, US-9 | 34, 41, 42, 53 | covered |
| DevOps | OPS-27 monitoring list | US-15 | none | **gap: seven post-deploy reads, each for her approval; no automated AC. Recommend they are copied into the release plan (§5)** |
| DevOps | OPS-28 secrets none | n/a | none | no AC: nothing to test; FYI |

### Persona scenarios (brief section 10, plus mine marked "added")

| Source | Scenario | Story | AC | Status |
|---|---|---|---|---|
| Scenario, cross-functional | X1 transfer mid-cycle; old replies stay, new manager sees history | US-10 | 52, 57-59 | covered |
| Scenario, cross-functional | X2 manager leaves; nudge goes to HR | US-12 | 90, 69 | covered |
| Scenario, cross-functional | X3 employee leaves | US-12 | 89, 87 | covered |
| Scenario, cross-functional | X4 goal cancelled or completed after a check-in | US-2 | 8, 91 | covered |
| Scenario, cross-functional | X5 company changes rhythm | US-6 | 37, 92 | covered |
| Scenario, cross-functional | X6 check-in changes percent and outlook; sets no rating | US-16 | 84-86 | covered, **⚠ contradicts the brief (D-A)** |
| Scenario, cross-functional | X7 payroll, leave, attendance none | US-15 | 81 | covered |
| Scenario, cross-functional | X8 reports, exports, Desk lists | US-13 | 72, 63 | covered |
| Scenario, cross-functional (added) | A1 tenant with goals off | US-15 | 83 | covered |
| Scenario, cross-functional (added) | A2 two companies, "no manager" bell to the wrong HR | US-12 | 69 | covered |
| Scenario, usage bias | B1 manager taps Seen on all 18 | US-8 | 46 and "Seen is never counted as a real reply": the endpoints return no reply-rate key (AC-61 allow-list; AC-46) | covered |
| Scenario, usage bias | B2 employee writes "ok" weekly | US-2 | 4 | covered (accepted, not policed) |
| Scenario, usage bias | B3 phone only | US-3 | 24 | covered |
| Scenario, usage bias | B4 Hindi first | US-3 | 94 | covered as wording; reach depends on ALV-462 (open) |
| Scenario, usage bias | B5 HR bulk work | US-11 | 63 | covered (no bulk action) |
| Scenario, usage bias | B6 CXO looks monthly | US-11 | 67 | covered (nothing to see) |
| Scenario, usage bias | B7 employee with 8 goals writes on 1 | US-2 | 3 | **superseded by v2 (every goal covered)**; her decision |
| Scenario, usage bias (added) | A3 shared store phone shows the next person a draft | US-3 | 18 | covered |
| Scenario, usage bias (added) | A4 a manager and report who report to each other | n/a | none | **left out: allowed, rare; needs her decision if she wants it refused** |
| Scenario, psychology | P1 overdue in red feels like blame | US-4, US-9 | 27, 54 | covered |
| Scenario, psychology | P2 "Unlikely to Succeed" reads as a confession | US-3 | 24 | covered |
| Scenario, psychology | P3 manager reads the note as a record; employee told on the form | US-3 | 17 | covered |
| Scenario, psychology | P4 a rebuke cannot be taken back | US-8 | 44 | covered |
| Scenario, psychology | P5 HR reading notes; employee told, reads logged | US-11, US-3 | 17, 64 | covered |
| Scenario, psychology | P6 gaming: all On track | n/a | none | **left out by her brief decision ("Accept")** |
| Scenario, psychology (added) | A5 the HR "Not checked in yet" list becomes a blacklist | US-11 | 61, 63 | covered (names only, no remind button, no export) |
| Scenario, psychology (added) | A6 employee gets no sign a reply is waiting | US-9 | 55 | covered (Home card; bell not built, nice to know) |

**Counts:** 27 persona scenarios (21 from the brief + 6 added). **25 have an AC. 2 are left out** (A4 awaits her decision; P6 by her brief decision). B7 has an AC but is superseded by v2.

**Gaps in this table (list, not hidden):** brief kill criteria (post-release, owner Surbhi); OPS-8, OPS-13, OPS-27, OPS-28 (no automated AC). **No SEC, PRIV item is untraced.** OPS-8 and OPS-27 I recommend adding as release-plan checks.

---

## 19. Subtract pass

**Removed from my own spec on the last read:** a per-goal "Seen for all"; a reply bell; a separate reminder log table; an email path; a cap-by-nginx rule; an index list; a `period_start` column (the date is computed); a rule engine for who is due (one function); a separate `reply_kind` field (two flags do it); a warning banner for HR; per-person frequency. **Kept despite a smaller option:** `reply_read_on` (the design accepted it; a shrink option is in section 2). **Removed from the code:** the old modal, `create_checkin`, `get_checkins`, the Desk sidebar link.

---

## 20. Quality test and the three closing questions

Clear, complete, consistent, testable, feasible, atomic: each AC has one oracle. **Consistency issues found and raised, not hidden:** the brief says check-ins set no rating but the code copies the percent into the score path (D-A); the prototype's words differ from the live portal (D-B); the marker date (D-D); volume (section 12); the brief's "one line is enough" is superseded by v2 (B7). **Human test:** a store manager gets one list, one tap. **AI test:** no AI. **Automation test:** we are automating a thin, reasonable process (a note and an answer); we do not automate chasing, ranking or scoring.

---

## 21. Definition of Ready

| Box | Result |
|---|---|
| Brief: one user, one outcome; JTBD; competitors; Kano (proxy); persona enhancements; WOW; flowchart; out of scope; approved | pass (brief read; flowchart is in the brief section 15 and mine is in section 5) |
| Design: prototype reviewed; learnings logged; every state designed | pass (prototype v2 agreed). One thing not drawn: the reply-failure screens reuse S10 and S11 (design section 4) |
| 01c written with SEC and PRIV, her 7 decisions | pass |
| 07 sections 1 to 3 written with OPS items | pass. OPS-25 volume needs restating (section 12) |
| Gap analysis done against real source | pass (section 2; not every Frappe HR DocType's fields read, said so) |
| Epic and stories: named personas, INVEST, sized, with must-not stories | pass (17 stories, 57 points, no 8) |
| Every story has a Given/When/Then with an oracle | pass (96 ACs) |
| Traceability complete | **pass with named gaps:** kill criteria, OPS-8, OPS-13, OPS-27, OPS-28; no SEC/PRIV gap |
| Permission matrix with negatives | pass (section 7) |
| State diagram with actor, guard, refusals, AC | pass (5.1 and 5.2) |
| Edge cases | pass (section 11) |
| NFR numbers | pass, with the volume correction |
| Migration stated | pass (section 13) |
| Compliance sub-analysis | pass |
| ⚠ COMPLIANCE questions each name a human and what they block | pass (3.7) |
| No prohibited capability | pass |
| Open questions have owners; none blocks day one | pass for the first safe stories (US-13, US-1, US-2, US-15). **D-A and D-B must be answered before the screens and US-16 are built** |

**Ready: passes for the safety, data and server stories now. For the screens it needs her word on D-B (names and places in the live portal) and D-A (the percent), because both change what the build does.**

---

## Surbhi's decisions on the spec — 13 Dec 2026

"Yes to all recommendations." These close the ⚠ flags above.

1. **D-A:** a check-in writes nothing to the goal. It never changes `Individual Goal.progress_pct` or the appraisal score. Progress moves only through approved readings or evidence. AC-84 to AC-86 stand. This also matches ALV-669.
2. **D-B:** use the live portal's names, not the prototype's preview-frame words: Performance, Team View, Org Settings, the Home card "Pending for you", "{n} waiting on you". No new "Needs you" strip. Section 2.1's mapping is approved.
3. **D-C:** HR Manager or System Manager may change the company check-in rhythm, the same as the held-day setting.
4. **D-E:** an "ongoing" goal is a submitted goal in the current cycle. Drafts are not included.
5. **D-D:** the manager-change marker shows the date on record.
6. **D-F / OPS-18:** the employee's "check-in due" bell may be sent on the due day and up to 2 days after (3 days in all), never later. *Correction, 13 Dec 2026: this line first said "the manager's bell waits 3 days". That was Claude's wrong description when asking her; the number she approved, 3 days, is the window as the spec defines it.*
7. **OPS-20:** the 7-day nudge reads "{n} notes have waited 7 days for your reply."

Still open, not blocking: A4 (mutual reporting line) and P6 ("all On track" gaming) stay out. OPS-24 (migrate dry run) and OPS-27 (monitoring reads) are asked at release. DevOps must restate OPS-25 for about 2.5 times the row volume.

Definition of Ready: passes for all stories after these decisions.

**OPS gaps closed by the same "yes to all recommendations" (13 Dec 2026):** OPS-8 gets AC-97, "the portal makes no new request on first load, and `assets.json` is unchanged". OPS-13 (no extra cache) and OPS-28 (no secrets) are not testable: they are FYI by decision. OPS-27's seven monitoring reads go into the release plan, each read asked at release. The brief's kill criteria are post-release measures owned by Surbhi.

**Test-round decisions, 13 Dec 2026 (Surbhi, "yes" to the three recommendations):**
- **S-1, cancelled goal:** skipped, the rest save, the employee is told. AC-8 is changed above.
- **S-2, AC-97 is reworded:** "On first load the portal makes at most one new request, `get_checkin_home`, for the Home card. Its server time and payload size are measured against `nfr-budget.md`, and `assets.json` is unchanged." This replaces the AC-97 wording in the paragraph above.
- **S-3, HR with no Employee record:** the HR check-ins menu link shows for any user with the HR role and a company scope, Employee record or not. What HR can see does not widen. A user with neither role nor scope gets no link.

**Review decision, 14 Dec 2026 (Surbhi, "a"):**
- **M-1, System Manager + HR role:** for check-ins, such an account follows its Company User Permissions like any other HR user. With no Company User Permission it sees no company for check-ins. The shared access functions in `access.py` are not changed.
- **m2, the HR "no manager" number:** it counts every Active employee in the HR user's check-in scope with no manager on record, whatever their goals or notes. The bell, the Home row and the HR page show the same number. (Surbhi, 14 Dec 2026, "1".)
- **Rhythm card scope:** a System Manager sees and saves the rhythm only for the companies in their Company User Permissions, the same rule as M-1. (Surbhi, 14 Dec 2026, "yes".)
- **No-manager bell timing (n1):** the bell goes out only when at least one person with no manager on record has a note waiting; it still shows the full number. Home and the HR page show the number at all times. (Surbhi, 14 Dec 2026, "yes".)
- **Leavers and the rhythm card (N-1 / n2):** an HR user whose Employee records are all not Active cannot open or save the rhythm card. (Surbhi, 14 Dec 2026, "yes".)
