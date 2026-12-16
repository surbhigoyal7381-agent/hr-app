---
slice: 176-goal-check-ins
artifact: 00-impact-analysis (step 1 of /slice-build: impact analysis and strategy, no code)
author: hrms-fullstack-engineer
date: 2026-12-13
status: for Surbhi's approval. Nothing is built. Nothing is committed or pushed.
risk tier: Tier 1 (set in the brief)
---

# 176 Goal check-ins: impact analysis and strategy

**Labels:** *proven* = I read the line or ran a read-only check, and name it. *inferred* = follows from what I read. *not checked* = I did not look.

**Built on:** worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, created from a fresh `origin/dev`, **HEAD `bba61277f8d5216ed608f97c62046a64d6d9e501`** ("ALV-663: the check-in tests accept a refused list..."). Nothing incoming to read: I branched from the tip I had just fetched.
**The slice documents** are untracked in the shared checkout (`/Users/mac/hr-app/docs/slices/176-goal-check-ins/`), so they are not in this worktree. I read them there. This file is saved there too. I did **not** commit it, because committing one file of an untracked folder would split the slice.
**What I ran:** six read-only statements on the `alv659-bench` container, site `test_site` (a row count, a table listing, an index listing, two group counts, an employee count). No write, no migrate, no server. I did not touch the `alv659` worktree and did not use the `a176-bench` stack (see section 9, it belongs to another session).
**Frappe on that bench:** `v16.35.0` (proven: `git describe --tags` in `apps/frappe`).

---

## 0. The short version

1. **What changes.** The old one-goal note (modal, `create_checkin`, `get_checkins`) is removed. One new module, `alvoraa_portal/goal_checkins.py`, holds the new endpoints, the "who may read" rule, the due rule, the daily bell job and the rhythm guard. The `Goal Check-In` row gets 11 new fields and `note` stops being required. One Custom Field on Company. One option on `Alvoraa Photo Access Log`. One new part in the Inbox. One new marker class in the bell feed (`notices.py`). Screens go into `portal.js` and its templates.
2. **A check-in writes nothing to the goal.** Proven below: today it does, and the appraisal score reads it. That path is deleted, not guarded.
3. **Rung on the ladder: 4 (new code), plus DocType fields (rung 3).** Rung 5 (a new DocType) and rung 6 are rejected. Details in section 5.
4. **Dimensions marked "degrades": two, both small and bounded.** Performance (+1 query on every page load, same count at 20 and at 1,000 people) and Scalability (new row volume where today there is none). Section 7.
5. **Four things I want her word on before I build** (section 10): where the daily job lives, what "the manager's bell waits 3 days" means, whether "open goal" keeps the status "Active", and the clash of the number 176 with another session.

---

## 1. Cross-module reach

| Touched | How | Proven where |
|---|---|---|
| `alvoraa_goals` | `Goal Check-In` DocType JSON (new fields, `note` not required, index on `employee`); controller `goal_check_in.py` (today an empty class) gets the save rules; sidebar link removed. `permissions.py` and the two ALV-663 hook lines **stay as they are** | JSON read (31-60 lines), `permissions.py` 164-179, `hooks.py` 61 and 76 |
| `alvoraa_portal` | NEW `goal_checkins.py`. `goals_api.py`: `create_checkin` (1102) and `get_checkins` (1145) deleted. `inbox_api.py`: one part. `notices.py`: one marker class. `hooks.py`: five one-line entries. `portal.js`, `growth-modals.html`, `panels.css`, `frame.html`, `parts/org-settings.html`: screens. `Alvoraa Photo Access Log` JSON: one option | greps in section 2 |
| `hrms` | **No edit.** Read only: `alvoraa_hr_core/access.py` (`permitted_companies` 238, `permitted_employee_filters` 297, `permitted_employee_filters_many` 334, `employee_in_scope` 382, `refuse` 96) | read |
| `erpnext` / `frappe` | No edit. Company gets one Custom Field. `Notification Log` is written. Frappe's own bell clean-up deletes Notification Log rows after 180 days (`clear_old_logs(days=180)`, proven in `notification_log.py`) | read on the bench |
| `alvox_compensation` | Not in this tree (*not checked*) | |
| Control plane vs tenant (`alvoraa_portal` tenant split) | Nothing here is a control-plane capability. The goals feature is an **Enterprise-plan** feature (`_ENTERPRISE = [*_BUSINESS, "performance", "goals", ...]`, `subscription.py` 285), so every new endpoint must check `has_feature("goals")` (`subscription.py` 755) and refuse or return empty on a tenant without it (AC-83) | read |

---

## 2. Every caller, grepped (worktree at `bba61277f`)

I searched with `grep -rIn` over the whole worktree, leaving out `docs/`, `.claude/`, `node_modules`, `.git`.

### 2.1 `create_checkin` (to be deleted). **6 hits outside docs**

| File:line | What it is | What happens to it |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/goals_api.py:1102` | the function | deleted |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js:28703` | the one JS caller (`gpSubmitCheckin`, inside the old modal block 28673-28710) | block deleted, replaced by the new form |
| `alvoraa_portal/alvoraa_portal/tests/test_goal_checkin_rows_663.py:5, 53, 109, 118` | the ALV-663 test uses it as "the door that still works" and to prove a forged call is refused | **rewritten** to call `send_checkin` instead; the seven ALV-663 refusal tests stay |
| `hrms/.../test_overtime_slip.py:111,151,182` | `create_checkin_records_for_overtime`: **a different thing** (Employee Checkin punches). A name match only | not touched |
| `REBRAND_GRACE_TO_ALVORAA_PLAN.md:79` | prose | not touched |

### 2.2 `get_checkins` (to be deleted). **3 hits outside docs**

| File:line | What it is | What happens |
|---|---|---|
| `goals_api.py:1145` | the function. It lets **any HR Manager, HR User or System Manager read any goal's notes in any company** (roles set at 1148-1160) and selects two columns the table does not have | deleted, replaced by `get_history` |
| `tests/test_goal_checkin_rows_663.py:5, 110` | a comment saying it is broken by ALV-662 | the comment goes with the rewrite |
| **No JS caller.** *Proven:* no `get_checkins` in `portal.js`, any template, or `scripts/` | it is dead on the wire; only the tests and the comment name it | nothing in the UI breaks when it goes |

### 2.3 The old modal, `gpOpenCheckin`, `gpSubmitCheckin`, `gpSetCheckinTraj`, `gp-checkin-*`

| File:line | What | Plan |
|---|---|---|
| `portal.js:24497-24498` | the icon-only "Log a check-in" button on a goal row (calls `gpOpenCheckin`). `TV_ICON.checkin` is at 24000 | replaced by the word button "Check in" (AC-28); the icon string is deleted if nothing else uses it (to check at build) |
| `portal.js:28673-28710` | `gpSetCheckinTraj`, `gpOpenCheckin`, `gpSubmitCheckin` | deleted |
| `templates/includes/ess/growth-modals.html:364-400` | the modal markup, `gp-checkin-*` ids | deleted |
| `public/css/ess/panels.css:242-243` | `.checkin-traj-btn` (two lines, used only by that modal; *inferred*, the grep found no other user) | deleted |
| `scripts/` (DOM tests) | no `gp-checkin` match anywhere in `scripts/` or `alvoraa_portal/tests/*.js` | nothing to update |

### 2.4 Other places that name the DocType

| File:line | Use | Plan |
|---|---|---|
| `alvoraa_goals/.../workspace_sidebar/goals_&_performance.json:46-47` | Desk sidebar link "Goal Check-In" (opens an empty list after ALV-663) | remove (AC-74). Whether `bench migrate` drops a removed sidebar link is **not checked**; the plan proves it on the local site after the first migrate |
| `alvoraa_goals/hooks.py:61, 76` | the two ALV-663 hooks | unchanged |
| `alvoraa_goals/permissions.py:164-179` | `goal_checkin_query` returns `1=0`; `has_goal_checkin_permission` is True only for Administrator | unchanged. **Build on it** |
| `demo/pp_jewellers/reset_performance.py:18`, `seed_onboarding.py:74` | the demo scripts write "Goal Check In" (no hyphen, a name that does not exist) | demo only; not touched |
| `subscription.py` | **no entry for `Goal Check-In`** (proven: grep found none) | not needed: the DocType already exists, no new DocType is created. The feature gate is `has_feature("goals")` in code |

### 2.5 Who reads `progress_pct` (the score path)

| File:line | Reads | Effect of this slice |
|---|---|---|
| `performance_api.py:1512` | `rating_from_attainment(g["progress_pct"])` for the appraisal's goal rows | no change to the code; **nothing now writes `progress_pct` from a check-in**, so the score cannot move because of one |
| `goals_api.py:132-143` `goal_average` | weighted `progress_pct` | same |
| `alvoraa_goals/controllers/goal.py` (hourly `recalculate_progress`, `scheduled_jobs.recalculate_all_progress`) | rewrites `progress_pct` from approved evidence on Active, submitted goals | same. It already wiped a typed percent within the hour (spec 0.1) |
| `alvoraa_goals/scheduled_jobs.send_progress_reminders` (daily email) | goals with `trajectory` At Risk or Off Track | the new outlook is stored on the **check-in row only** ("On Track" / "Needs Help"), never on the goal, so a "Needs help" cannot fire this email (her decision 6, OPS-15 b) |

**Proven (read):** today `create_checkin` sets `goal.progress_pct` and `goal.trajectory` and saves the goal with `ignore_validate` flags (goals_api.py, the block after `entry.insert`). That write is what AC-84 forbids. Deleting the function removes it; no guard is needed.

---

## 3. Who is affected

### 3.1 Personas

| Persona | What changes | Server guard that protects them |
|---|---|---|
| **Employee** (Asha, phone, shared store phone) | New form listing every open goal; a due bell; sees replies under each note; draft kept on the phone for 7 days with her Employee id in the key | Own record only: `employee`, `checkin_date`, `owner` come from the session. A leaver is refused |
| **Manager** (Ravi, up to 18-20 reports) | One waiting list, a one-tap Seen or a typed reply, an Inbox count, a bell per send, one nudge bell with a count after 7 days | Reads and replies only for the subject's **current** `reports_to`, both Active. Skip-level, peers and HR refused |
| **New manager after a change** (Sunil) | Sees the person's whole history and every unanswered note at once | Live `reports_to` join, so nothing to migrate when the manager changes |
| **Old manager** (Ravi after the change) | Loses all access the moment `reports_to` changes | Same live join. Nothing is cached |
| **HR Manager** (Mona) | Names-only "Check-ins" page; one logged way to open a history; rhythm card for her companies | Role gate (HR Manager or HR User) **and** `employee_in_scope`; the history read writes an access-log row first and withholds the words if it cannot |
| **HR User** | The names-only page and the logged history for their scope; no rhythm change | `_may_change_settings` is HR Manager of that company, or System Manager |
| **CXO** | Nothing to read. May change the rhythm (D-C) | See the trap below |
| **System Manager with no HR role** | Nothing to read. May change the rhythm | Role gate first |

**A trap I found, which the spec does not state.** `access.employee_in_scope` and `permitted_employee_filters` return **everyone** for a System Manager (proven: `access.py` 297-332, `ALL_EMPLOYEES`). So if the HR branch of the read rule is written as "in scope" alone, a CXO with only System Manager would read every note. The read rule must test the **role** (HR Manager or HR User held) **before** it asks about scope. The HR list endpoint has the same trap: without the role test it would list the whole tenant for a CXO. The test matrix actor 11 ("System Manager only") exists to catch exactly this, and I will write it red first.
*Consequence to accept:* a person who holds both System Manager and HR Manager gets every company, as the rest of the product already treats them. No new rule.

### 3.2 HRMS domain impact

| Domain | Impact |
|---|---|
| **Appraisals / goals** | No score changes (AC-84 to 86). The only visible effect: a goal's own progress number (from approved evidence) and the person's self-reported check-in percent will now differ on screen. The UX has to label them apart. Risk, section 11 |
| **Org structure / manager change** | `Employee.reports_to` is read live at each call. No hook on a manager change, nothing to re-point. `manager_at_write` is only a label. Edge: a note nudged to the old manager is marked `nudged_on`, so the new manager is not nudged again for it, though it is on their waiting list (accepted, section 11) |
| **Leavers** | Employee not Active: cannot send, cannot be read by a manager, gets no bell. HR may read through the logged route (spec). Nothing is purged here (her decision 5; the gap is written down, AC-88) |
| **Multi-company** | Rhythm is per Company. The job loops per company. HR scope uses `permitted_employee_filters` (company and branch), never `get_hr_manager_employee` |
| **Payroll, leave, attendance** | None. AC-81 proves no file under those areas changes |

---

## 4. Parallel-work check

| Check | Result |
|---|---|
| Worktree and branch | `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, `slice/176-goal-check-ins`, from `origin/dev` at `bba61277f` |
| Incoming diffs | none: branched from the tip fetched at the start |
| Work board `/Users/mac/hr-app/.claude/work-in-progress.md` | The board is mostly stale (rows from Nov). **No row names a check-in file.** It is out of date, so I also read the live worktrees |
| **Live worktree that overlaps: `176-loan-counsel-gates`** | Uncommitted edits right now to `advance_loans.py`, `portal.js`, `old_loans_and_advances.js`, `portal_advance_095_test.js`. **It is a loans slice that also calls itself "slice 176".** Overlap with me: `portal.js` (hot file) and probably `hooks.py` |
| Live worktree: `alv-659` | Loans (monthly amount). Last touched `hooks.py` and `portal.js` (commits in the 3-day log) |
| Live worktrees near my screens | `097a-role-card`, `097b1-frame`: the role card and appraisal page (KRAs). They touch the goals area of `portal.js`, adjacent to the "Check in" button |
| Hot files I will touch | `portal.js`, `alvoraa_portal/hooks.py`, `Alvoraa Photo Access Log` JSON, `Goal Check-In` JSON, `inbox_api.py`, `notices.py` |
| Plan | (1) `portal.js`: one contiguous block where the old modal code sits, plus two one-line edits (button at 24497, Inbox label and render at 8877 and 9109). No reformatting. (2) `hooks.py`: one line per list, at the end, with a comment. (3) Rebase on `origin/dev` before every commit; read every incoming `portal.js` diff. (4) DocType JSON: I claim `Goal Check-In` and `Alvoraa Photo Access Log` on the board when she approves. (5) **Tests and screens are named for the feature, not "176"** (section 10, Q4) |
| Bench | The test stack `alv659-bench` mounts the `alv-659` worktree, not mine; I will not use it to test. The `a176-bench` stack mounts `176-loan-counsel-gates`: **another session's, not mine.** I need my own stack at build time (three containers, own name such as `gci-*`, own site). That is a build-time ask, not done now |

---

## 5. Strategy (the recommended path)

### 5.1 The ladder, stated

| Rung | Verdict |
|---|---|
| 1 Already there | **Rejected.** Frappe HR has no recurring check-in with a reply. I rely on the spec's gap analysis (it lists the `hrms/hrms/hr/doctype` folder and says it did not read each DocType's fields). I did not re-open that listing |
| 2 Configuration | **Rejected for the rhythm.** HR Settings is site-wide and she wants it per company. Used where it fits: the existing Company switch pattern |
| 3 Customisation | **Used.** Eleven fields on the existing `Goal Check-In` row; one Custom Field on Company; one Select option on `Alvoraa Photo Access Log` |
| 4 New code | **Used.** One module, a handful of whitelisted endpoints, one job, one Inbox part, one bell class |
| 5 New DocType | **Rejected.** The reply belongs to one note; a parent "check-in" record would add a second table and a join on every read. The spec rejected it and I agree |
| 6 New app | Not considered |

### 5.2 The decisions

1. **One new file `alvoraa_portal/goal_checkins.py`** (not `goals_api.py`). Reason: the held-day, loans and payslip slices each keep their slice in one module (`held_day.py`, `advance_loans.py`, `payslip_sharing.py`), and `goals_api.py` already carries an `ignore_permissions` ceiling of 13 that this slice should lower, not raise. Controller rules (note needed only for "Needs Help", `reply_owed`, 500-character caps) go in `goal_check_in.py` so every insert path obeys them.
2. **One read rule, written once, used by every reader.** `who_may_read(subject, user)` returns `self`, `manager`, `hr` or nothing. Manager: a join on `Employee.reports_to` (not `get_effective_manager`, not the chain). HR: role first, then `employee_in_scope`. A source test strips comments and checks no reader calls the chain helpers (the pattern of `test_decided_as_045.py`).
3. **Send is one transaction, all rows or none**, with a lock on the person's Employee row (the pattern at `field_checkin.py` 474, `for_update=True`) so two taps with the same `client_key` cannot both insert. A repeat with the same key writes nothing and says it was already saved.
4. **Reply is one write under a lock.** Re-read the row with `for_update=True`, write only if `replied_on` is empty. First writer wins. `frappe.db.get_value(..., for_update=True)` exists in v16.35 (proven: `database.py` 527).
5. **The HR read writes the access-log row first** and withholds the words if that fails (the pattern of `positions_profile.log_private_read`, 94-120). Reads by self or manager are not logged.
6. **"Who is due" is one function**, used by the job, the Home card, the form and the HR "Next due" line: one set-based query per company. "Open goal" = `docstatus = 1`, in the current cycle (her D-E), using the existing `current_cycle_name(company)` once per company and the existing rule that a goal with no cycle is kept (`goals_api.in_cycle`, 161). Done in SQL so the count of queries does not grow with people.
7. **The daily job follows the held-reminder shape, not a bare `daily` entry.** A cron entry only queues one job per company on the `long` queue, with `deduplicate=True` and a `job_id` per company (`held_reminders.enqueue_daily`, lines 40-45, proven). One failing company cannot stop another (AC-33). **This differs from the spec's OPS-16** ("one function in `alvoraa_goals/hooks.py` `daily`"). See Q1.
8. **Bells use the bell feed's own rule.** `notices.py` only lists Notification Log rows whose `document_type` is in a fixed list (`NOTICE_DOCTYPES`) and, for any type not marked "own copy", asks whether the reader may read the document. A bell about a `Goal Check-In` would be **filtered out by that gate**, because ALV-663 makes `has_permission` False for everyone but Administrator. So the bells need a marker class in `notices.py`: `OWN_COPY` plus a "type Alert and a fixed marker" test, exactly as slice 104 did for held-day reminders (`HELD`, `_is_held_notice`). This answers the spec's open question AC-78 ("how does the portal route a bell"): by a constant link built in code, never from stored text. **`notices.py` is shared by every user's bell; adding to it is the most delicate edit in the slice** (its tests hold a statement-count ceiling of 14, *read in the docstring, not run*).
9. **"Alert" never emails.** Frappe sends a Notification Log email only when the type is not in `notification_skip_email_types`, and `frappe/hooks.py:82` sets that to `["Alert"]` (proven, v16.35.0). This settles the spec's open question OPS-21. AC-77 still asserts the `Email Queue` count, because a test is cheap and the proof was a read.
10. **The rhythm guard is its own small `Company` validate hook** that imports `held_day._may_change_settings` (HR Manager of that company, System Manager or Administrator; proven 250-259). Not added to `held_day.COMPANY_SETTINGS`: that would put "held-day settings" in the refusal sentence. This is the third `guard_company_settings` in the codebase (the others are in `held_day.py` and `advance_loans.py`/`payslip_sharing.py`; `payslip_sharing.py` copied the helper, I import it). Company has `track_changes = 1` (proven, `company.json` line 1125), so a rhythm change is on record. That answers the spec's "not checked" at section 16.
11. **No cache.** The rhythm and the manager are read from the database at call time (`bulk_cap` in `held_day.py` does the same and says why). Nothing to invalidate. The one cache-like thing is the browser draft, whose guards are PRIV-5.
12. **One index, now:** `search_index` on `Goal Check-In.employee`. Proven today: the table has only `PRIMARY` and `creation` (read on `test_site`), and `Individual Goal.employee` already has an index. Reason, with numbers: the manager's waiting count runs on **every page load** (the Inbox part), and a table of 130,000 to 400,000 rows a year (section 7) with no index on `employee` makes a bad plan expensive. This breaks the "index only when a measure says so" rule on purpose. **The build still measures:** EXPLAIN and timing on 400,000 seeded rows with and without the index, recorded in the notes. If it makes no difference I remove it. No other index (`reply_owed`, `client_key`) without a number.

### 5.3 What I am removing (the subtract pass on the plan)

| Cut from my own plan | Why |
|---|---|
| A new Python package or base class | one module, plain functions |
| A cache of rhythm, manager or counts | none needed; reads are single-row or indexed |
| A second guard helper for "who may set rhythm" | import the one that exists |
| A new queue, worker, container, Redis key | held-reminders' shape already runs on `long` |
| A per-endpoint rate limiter | the nginx `/api/` limit stays (spec section 12). `_limited` exists (`field_app_limits.py`) if the review wants it, not added speculatively |
| A patch (`patches.txt`) | no data to fix: the live count is 0 and old rows default safely (section 8) |
| `reply_read_on` and `mark_replies_read` | **Offered, not applied.** The spec itself offers this shrink (section 2). It is her accepted design. I leave it in and mark it the first thing to cut if the build runs long |
| The HR "Check-ins" page as a new sidebar panel | **Offered, not applied.** A new panel needs a nav item, a panel id the frame must register (`mayOpenPanel`) and a tests-registry row. A tab inside Performance or Team View would be cheaper. She approved the drawn design, so this stays as designed. Say if you want the cheaper tab |

---

## 6. Architecture diagram: what is new, what is changed, where each guard sits

```mermaid
flowchart TB
  subgraph BROWSER["Browser: portal.js, templates (the live portal, not the preview frame)"]
    F1["Check-in form (every open goal, draft on phone, key has Employee id)"]
    F2["Goal row button: Check in"]
    F3["Home card, Pending for you, Notifications"]
    F4["Waiting on you list, reply or Seen"]
    F5["History: own, report, HR"]
    F6["HR page: Check-ins, names only"]
    F7["Org Settings card: rhythm"]
  end

  subgraph API["alvoraa_portal/goal_checkins.py  (NEW, whitelisted, POST for writes, none allow_guest)"]
    G0["G0 signed in, has_feature goals, Active Employee"]
    E1["get_checkin_form"]
    E2["send_checkin + checkin_sent"]
    E3["get_history"]
    E4["get_waiting + send_reply"]
    E5["hr_checkins"]
    E6["checkin_settings + save_checkin_settings"]
    RULE["G1 who_may_read: self | manager | hr | nobody. HR = role held AND employee_in_scope. Manager = live reports_to join, both Active"]
    DUE["G2 who_is_due: one set-based query per company, shared by job, Home, form, HR"]
    LOCK["G3 send: lock Employee row, all rows or none, repeat client_key writes nothing"]
    REPLY["G4 reply: re-read FOR UPDATE, one reply only, current manager only"]
    AUDIT["G5 HR history: write access-log row FIRST, withhold words if it fails"]
    ROLE["G6 rhythm: HR Manager of that company or System Manager"]
  end

  subgraph DATA["Data"]
    GCI[("Goal Check-In  CHANGED: +11 fields, note not required, index on employee. Desk and REST closed (ALV-663, unchanged)")]
    CO[("Company  NEW Custom Field: rhythm, blank = Monthly. Version history on")]
    LOG[("Alvoraa Photo Access Log  +1 option: Check-in history. No words, kept for ever")]
    NL[("Notification Log  type Alert, never emailed, constant link, no note text")]
    IG[("Individual Goal  progress_pct, trajectory: NOT WRITTEN by a check-in")]
  end

  subgraph JOB["Scheduler (cron entry on default queue, like held_reminders)"]
    J1["enqueue_daily: one job per Company on the long queue, job_id and deduplicate"]
    J2["run_company: due bells (day 0 to 2), 7-day nudge, HR no-manager bell, commit every 100"]
  end

  subgraph SHARED["Shared code that gets a small edit"]
    INB["inbox_api.py: one part, one COUNT per page load"]
    NOT["notices.py: marker class so the bell feed shows these rows"]
    HK["hooks.py: Company validate guard, cron entry, after_migrate and after_install lines"]
  end

  subgraph GONE["REMOVED"]
    X1["goals_api.create_checkin"]
    X2["goals_api.get_checkins (HR read any company)"]
    X3["old modal, gpOpenCheckin, gpSubmitCheckin, .checkin-traj-btn, Desk sidebar link"]
  end

  subgraph UNTOUCHED["Read only, not edited"]
    ACC["hrms access.py: permitted_companies, employee_in_scope, refuse"]
    PERF["performance_api, goal_average, recalculate_progress"]
  end

  F1 --> E1
  F1 --> E2
  F2 --> E1
  F3 --> INB
  F3 --> NOT
  F4 --> E4
  F5 --> E3
  F6 --> E5
  F7 --> E6
  E1 --> G0
  E2 --> G0
  E3 --> G0
  E4 --> G0
  E5 --> G0
  E6 --> G0
  G0 --> RULE
  E1 --> DUE
  E2 --> LOCK
  E3 --> RULE
  E3 --> AUDIT
  E4 --> RULE
  E4 --> REPLY
  E5 --> RULE
  E6 --> ROLE
  LOCK --> GCI
  REPLY --> GCI
  RULE --> GCI
  AUDIT --> LOG
  ROLE --> CO
  DUE --> GCI
  DUE --> CO
  J1 --> J2
  J2 --> DUE
  J2 --> NL
  J2 --> GCI
  INB --> GCI
  NOT --> NL
  RULE --> ACC
  ROLE --> ACC
  LOCK -. no write .-> IG
  PERF -. reads, unchanged .-> IG
  HK --> ROLE
  HK --> J1

  classDef new fill:#e6f4ea,stroke:#1e7a3c,color:#111
  classDef changed fill:#fff4d6,stroke:#9a6b00,color:#111
  classDef gone fill:#fde7e7,stroke:#b3261e,color:#111
  classDef guard fill:#e8eefc,stroke:#2b4db3,color:#111
  class E1,E2,E3,E4,E5,E6,J1,J2,CO new
  class GCI,LOG,INB,NOT,HK,NL changed
  class X1,X2,X3 gone
  class G0,RULE,DUE,LOCK,REPLY,AUDIT,ROLE guard
```

How to read it: green is new, amber is changed, red is removed, blue is a server-side guard. Every guard is in the server column. The browser column has none that counts: hiding a button is not a permission.

---

## 7. The seven non-functional dimensions (against the plan; I re-assess against the real code after the build)

| Dimension | Verdict | Numbers and reasons |
|---|---|---|
| **Performance** | **degrades (small, bounded)** | **+1 `COUNT` on every frame load** for every user (the Inbox part is built on each `get_nav_counts`; proven in `inbox_api.py` 1285-1340). It is one query, the same count for 20 or 1,000 people, and it needs the `employee` index (5.2 item 12). Waiting list 3 queries, history 1 per page of 50 (+1 existence check and +1 insert for HR), form 2, HR list 1 per page of 20 plus 1 count per company, job 2 per company plus one insert per bell. Budgets (`nfr-budget.md` section 2): API p95 ≤ 500 ms, manager view ≤ 1.5 s, phone ≤ 2.5 s, "queries bounded, same count at 20 and at 1,000", "scope stays in the database". Frame statement ceiling in `test_notices_076` is 14 (*read, not run*): the notices change must not raise it. Nothing measured yet |
| **Security** | **improves** | Closes `get_checkins` (any HR, any company, no Active check). One read rule for every reader; role before scope (the System Manager trap). New write surface uses `ignore_permissions` on 1 insert (the row) plus bell and log inserts; the count goes into the `CEILINGS` table in `test_portal_security_010` (a new module likely needs its own row, *not checked*) and `goals_api.py`'s row (13) goes down |
| **Reliability** | **improves** | All-or-none send; repeat key writes nothing; one reply under a lock; job isolated per company; "no signal" and "no answer" paths keep the words. New risk: a silent job (the scheduler can show "Up" without firing, `check_workers.sh` header). Mitigation: OPS-27 reads at release; the job writes one log line per company |
| **Scalability** | **degrades (accepted)** | New rows where there are 0 today. With every open goal mandatory, rows per send = open goals. 500 people x 5 goals, weekly = **2,500 rows a week, about 130,000 a year**; at the 1,000-person design size with 8 goals (the median in `nfr-budget.md` section 1) weekly = **8,000 a week, about 416,000 a year**. At the worst-case row size (500 Hindi characters at 3 bytes, note plus reply, about 3.5 KB per the DevOps estimate) that is **up to about 450 MB and 1.4 GB a year**; real rows are much smaller. Monthly (the default) is a quarter of weekly. All derived figures are **inferred, not measured**. Job cost is by **people**, not rows: 1,000 bells on a due day. Frappe's Notification Log insert also publishes a realtime event and marks the user's notifications unseen (read in `after_insert`), so I expect tens of milliseconds a bell, **estimate, not measured**: the build times it at 1,000 seeded people and the long queue is the fallback already chosen |
| **Maintainability** | **neutral** | Adds one module and one JS block; deletes two endpoints, one modal and dead CSS. Every pattern is copied from one that exists (held-day Company field, held-reminder job, positions access log, notices marker). No new abstraction, no base class. `portal.js` grows (a 29,000-line hot file): that is the real cost |
| **Data integrity** | **improves** | ALV-662 fixed (`completion_pct` and `trajectory` columns are missing today, proven by `SHOW COLUMNS` on `test_site`); the typed-percent write to the goal is gone; no row can be edited or deleted below Administrator; one reply per note. Risk: `reports_to` is live, so "who may reply" changes the moment HR edits an employee (intended) |
| **Compliance / privacy** | **improves** | HR reads logged and fail closed; CXO reads nothing; words never in a bell, log or error (PRIV-3). New collected data is sensitive (reply text, a manager's words about a person). **Not discharged here, written down:** nothing purges check-ins 6 months after exit (her decision 5). That is the same position as today's performance records, now with a named accepter. Counsel questions are in spec 3.7 and do not block the build. I am not a lawyer |

---

## 8. Migration and patch plan

| Item | Plan |
|---|---|
| **Existing Goal Check-In rows, local `test_site` (proven)** | **0 rows**, 0 employees with a row, no latest date. 301 Active employees, **285 of them with no `reports_to`**, 8 submitted Active goals. So local data has almost no managers and almost no goals: **every test must seed** its managers, goals, a `reports_to` change, a leaver and two companies. A "zero refusals" run on this data proves nothing (01c, lesson 1) |
| Live tenants | 0 rows (her read-only count of 13 Dec, quoted in the spec, section 13; **not re-run by me**) |
| New columns | Added by `bench migrate` from the DocType JSON. No backfill. Old rows would get `reply_owed` 0, so none could ever appear as "waiting" (OPS-14, AC-40) |
| `completion_pct` type | Currently absent. New column is `Int`. Nothing to convert |
| Company field | `create_custom_fields` from `after_migrate` **and** `after_install`/app-install, as `held_day.after_migrate` is listed twice in `hooks.py` (lines 953 and 1079, proven by grep). Blank on existing companies; code treats blank as Monthly (AC-26) |
| `Alvoraa Photo Access Log.source` | One more option added to the JSON Select. The attendance-export session also edited this JSON (board row of 8 Dec); I re-read the file at build and keep both option sets |
| `patches.txt` | **No patch.** Nothing to fix in existing data |
| What removing `create_checkin` breaks | Nothing live: one JS caller (the modal, also removed), zero other callers. The ALV-663 test file calls it and is rewritten. `scripts/check_api_paths.py` fails if JS still names a removed path, so the JS and Python removals go in **one commit** |
| Rollback | Redeploy the previous image with migrations off. New columns stay unused. Rolling back to before ALV-663 re-opens it (AC-82); the release note says so |
| Dry run | `REHEARSAL.md` sections 3-4, for her approval at release. **Not run** |

---

## 9. The scheduler job and its cost at scale

| Question | Answer |
|---|---|
| Shape | a cron entry (staggered from held-reminders' 07:00, say 07:15) that only enqueues one job per Company on `long`, `deduplicate=True`, `job_id` per company. *Proven pattern:* `held_reminders.enqueue_daily` and hooks.py 871 |
| Why not the spec's bare `daily` on the default worker | the 1,000-bell day and the HR-scope work are the heavy part; a bare `daily` function runs for every company in one worker with a default time limit (*inferred*) and one bad company would stop the rest. The spec itself says "if over 60 s, move to `daily_long`" (OPS-16). I move it first, since the pattern is already proven |
| Per company | Query 1: due people (set-based, with the "no check-in this period" and "no bell yet" tests). Query 2: waiting notes aged 7 days not yet nudged, grouped by current manager. Then one `Notification Log` insert per bell, a commit every 100 |
| People who can never be belled | no user, leaver, goals feature off, no open goal, already checked in (AC-30) |
| Window | due day 0 to 2 only (AC-32), so the first run after release never sends a catch-up wave |
| Idempotent | dedupe by `for_user` + `document_type` + marker that carries the due date (a date, no personal data). Running twice sends nothing new (AC-31) |
| Weekly cost | one burst of up to N bells every Monday; days 1 and 2 only catch people added late. At 1,000 people about 1,000 inserts: **estimate** 10-30 s, to be measured, same order as one held-reminder run |
| The "2.5 times the row volume" DevOps flag | it is a **storage and history-read** cost, not a job cost. The job works per person. The reads are paged. The table gets the `employee` index. DevOps restates OPS-25 in its section 4 |
| Bell survival | Frappe deletes Notification Log rows after 180 days (proven). A quarterly rhythm is about 92 days, so the "already belled" test still holds. If someone deletes their own bell inside the window, the job may bell them again (open question in the spec; the build tests it on the bench) |
| Failure | one company's error is logged with the company name and a count, no personal text (AC-33); the next company still runs |

---

## 10. Questions that change what I build

| # | Question | My recommendation | What it changes |
|---|---|---|---|
| **Q1** | OPS-16 says "one function in `alvoraa_goals/hooks.py` `daily`". I want the cron-plus-`long`-queue shape in `alvoraa_portal/hooks.py` (section 9), because the held-reminder job already runs that way and the portal module holds the helpers. `alvoraa_goals` already imports `alvoraa_portal` in two files, so the direction is allowed. OK? | Yes | Which `hooks.py` gets the entry; the file the job lives in |
| **Q2** | Her 13 Dec line says "D-F / OPS-18: the manager's bell waits 3 days after the due date." The spec's D-F is the **employee's** reminder window (due day plus 2 days). A manager bell that waits 3 days would be a different thing: a chase bell to the manager. Which did she mean? | The spec's: the employee's due bell on days 0, 1, 2. The manager still gets a bell the moment a check-in is sent, and one nudge at day 7 | the whole job's window; whether a third bell type exists |
| **Q3** | D-E says "ongoing = a submitted goal in the current cycle." The spec's earlier definition also required `status = "Active"`, and AC-8 refuses a Completed goal. Keep "Active" as well as submitted and in cycle? | Yes: submitted (`docstatus = 1`), status Active, in the current cycle. A Completed goal has nothing to report | one filter in the due rule and the form |
| **Q4** | **Another live session is also called "slice 176"** (`176-loan-counsel-gates`, loans, uncommitted edits in `portal.js` and `advance_loans.py` right now). Test files, function names and board rows named `176` would clash. | Name files for the feature (`test_goal_checkins.py`, "goal check-ins") and use the YouTrack ids (ALV-662, ALV-663) in comments. Ask the user to rename one slice folder | test and file names; not behaviour |
| **Q5** | Own test stack at build time: three containers with a `gci-` prefix on a fresh site (the shared bench mounts other branches). OK to create when I start? | Yes | Whether I can run the tests at all |
| **Q6** | The index on `employee` before the measure (5.2 item 12). | Yes, measure both ways in the notes | one line in the JSON |

I am **not** asking about anything her 13 Dec "yes to all" closed (D-A to D-F, OPS-20, the live-portal words).

---

## 11. Anticipated consequences (so none is a surprise)

| # | Consequence | Where it bites | Handling |
|---|---|---|---|
| 1 | **The bell feed filters out an unmarked row.** ALV-663 makes any gate on `Goal Check-In` say no, so a bell about it would silently never show | `notices.py` | marker class and own-copy rule (5.2 item 8); a test that sends a check-in and asserts the manager's bell appears in `notices_feed` |
| 2 | **Every user's frame load gets one more query** | `inbox_api.parts()` | one COUNT; the index; assert the count of statements is the same for 18 and 400 reports (OPS-11) |
| 3 | Inbox contract tests list the parts exactly | `inbox_api.py` ("built vs PARTS" check at 1269-1274), `tests/test_home_076.py`, `test_notices_076.py`, `test_loan_reminders_inbox_175.py`, `scripts/run_dom_tests.js`; label map `portal.js:8877`, render `portal.js:9109` | add the part in all of them in one commit |
| 4 | **`Company` validate hook list gets a fourth guard.** Every Company save runs it | `hooks.py` 548-552 | cheap (no query unless the field changed); test that a Company save by a plain user that does not touch the rhythm is unaffected |
| 5 | **Cache invalidation: none created.** The only stale-risk is `get_cached_value`, which I will not use for rhythm or manager | | stated so nobody adds one later |
| 6 | **A goal's progress and a check-in's percent will disagree on screen** (one from approved evidence, one self-reported) | form, history, goal row | wording and labels in the UX words ("You said"), a DOM test, and the AC-84 data test that the goal never moves |
| 7 | Manager change after a note is nudged: the new manager is not nudged again | job | accepted: the note is on their waiting list and the Inbox count; nothing is lost |
| 8 | Manager with no login or inactive counts as "no manager" | send, bell | HR bell with a count, once per due date; the person sees the sentence on the form (AC-17, AC-20) |
| 9 | Shared doctype `Alvoraa Photo Access Log` gains an option | the attendance-export session also edits its JSON | read at build, keep both sets; confirm after a local migrate that both options exist |
| 10 | `Company` Custom Field on every tenant, including DTC, which has hand-made rows we do not touch | `after_migrate` | one idempotent `create_custom_fields`; no DocPerm change |
| 11 | **Rolling back to a pre-ALV-663 image re-opens Desk read of check-ins** | release | one sentence in the release note (AC-82) |
| 12 | `get_checkins` removal | none live | no JS caller (proven) |
| 13 | A person cannot "undo" a reply or a send (no edit, no delete) | support | by design (SEC-4); Administrator-only correction is the counsel question 01c Q5 |
| 14 | The hourly progress job keeps overwriting goal `progress_pct`; a user who expects their typed percent to appear on the goal tree will not see it | support | the form says the percent is for the note; D-A is her decision |

---

## 12. How each SEC, PRIV and OPS item will be met

| Item | Met by | Test that fails first |
|---|---|---|
| **SEC-1** Desk and REST closed | Already on dev (ALV-663): `permissions.py` 164-179, `hooks.py` 61 and 76. This slice must not undo it. JSON permission rows stay System Manager only. Sidebar link removed | the seven ALV-663 tests stay green (after the `create_checkin` rewrite) |
| **SEC-2** one read rule | `who_may_read` in `goal_checkins.py`; the manager twin and the HR twin are joins in SQL; HR uses `permitted_employee_filters`, never `{}` (`check_scope_traps.py`) | the 15-actor matrix against every reader, asserting payloads |
| **SEC-3** write path | `employee`, `checkin_date`, `owner` from the session; percent whole 0-100; outlook allow-list; 500 characters counted on the server (in the controller, so every path obeys) | forged `employee`, 101, -1, 40.5, "abc", 501 characters, a colleague's goal, a leaver |
| **SEC-4** reply | current-manager branch only, one reply, `FOR UPDATE`, plain Small Text, `replied_by` and `replied_on` from the server | double reply, old-then-new manager, forged `replied_by`, two connections |
| **SEC-5** render as text | `esc()` and `textContent` in the new JS | DOM test with `<img src=x onerror=...>` |
| **SEC-6** endpoints | no `allow_guest`; `Cache-Control: no-store` set in the endpoint if missing; every refusal through `access.refuse` | Guest 403 per endpoint; header on a real HTTP response; read the line from the log **file** (ALV-391 lesson) |
| **PRIV-1** HR read logged | `log` row first; `source` = "Check-in history"; one row per viewer, person and day; withhold on failure | force the insert to fail: no words in the response |
| **PRIV-2** HR list minimum | allow-list of response keys: names, dates, days, counts. No export | key-set assertion; company B absent for HR A |
| **PRIV-3** words never leave the row | no note or reply text in any bell, `frappe.throw`, log line, `log_error` message, enqueue argument, realtime, `Version`, `Comment`. `track_changes` stays 0 | sentinel string run through send, reply, job, nudge; static check on `track_changes` |
| **PRIV-4** bells to the entitled | manager = `reports_to` live, Active, has a user; HR bell by `permitted_employee_filters_many` (proven to exist, `access.py` 334) | two-company site where company A's HR is the one `get_hr_manager_employee` returns |
| **PRIV-5** phone draft | key carries the Employee id; deleted on send, on discard, after 7 days, and every other person's key on portal load | DOM test with a session switch |
| **PRIV-6** retention | every row keyed by `employee`; reply on the same row; no copies; no soft delete. **Not built** (her decision 5). Written in the release note | "delete by employee leaves nothing" (AC-87) |
| **OPS-2** ALV-662 | columns added in the JSON | AC-1 reads them back |
| **OPS-3, 16-19** the job | section 9 | query-count assertion same at 20 and 1,000; run twice |
| **OPS-5, 11, 26** query budgets | section 7 | assert the property (same count), record the number |
| **OPS-8** nothing on the page-load path | code rides in `portal.js`; no new request on first load | AC-97 and `assets.json` unchanged |
| **OPS-9, 10** no-store, signed-in only | section 12, SEC-6 | per-endpoint tests |
| **OPS-12** draft | PRIV-5 | |
| **OPS-13** no extra cache | decided FYI; section 11 item 5 | none |
| **OPS-14** old rows never wait | `reply_owed` set on save, default 0 | seed old-style rows and assert they appear nowhere |
| **OPS-15** at-risk email | outlook stays on the row | AC-86 |
| **OPS-20, 21** counts only; no email | one bell per manager per run; Alert type | `Email Queue` count unchanged |
| **OPS-22** write caps | rows per send never exceed open goals; all or none; same key twice writes once | |
| **OPS-23** no new route | all calls under `/api/method/alvoraa_portal...`; `deploy/nginx.conf` unchanged | `check_api_paths.py`, AC-81 |
| **OPS-24** migration | section 8 | dry run, her approval |
| **OPS-25** storage | section 7 | DevOps restates |
| **OPS-27** monitoring | the seven reads go in the release plan, each asked at release | |
| **OPS-28** secrets | none | |

---

## 13. Build order (thin slices; nothing is shown to a user until the first four pass)

0. Claim the two DocType JSONs on the board. Ask for the own stack (Q5). Rebase.
1. **Red first, committed:** tests for ALV-662 (the columns), the System-Manager-only matrix actor, and the progress-untouched rule (AC-84). Show them failing on `bba61277f`.
2. `goal_check_in.json` (fields, `note` not required, `employee` index) + controller rules. Local migrate on **my** stack only. Read the columns back.
3. `goal_checkins.py`: `who_may_read`, the due function, `get_checkin_form`, `send_checkin`, `checkin_sent`. Rewrite the ALV-663 test off `create_checkin`.
4. **One commit:** the new form in `portal.js`, delete `create_checkin`, `get_checkins`, the modal, the CSS, the sidebar link. `check_api_paths.py` must pass.
5. Home card and the goal-row "Check in" button.
6. The job, the bells, the `notices.py` marker, the Inbox part for the manager's count.
7. Rhythm card and guard (`org-settings` card; `after_migrate` and `after_install`).
8. Waiting list and reply.
9. History (own, report) then the HR page and the logged read.
10. 7-day nudge and the HR no-manager bell.

**Cut line, if time is short:** steps 1-4 and 6 are the safety and the core loop. `reply_read_on` and the HR page can follow in a second push to dev. I would not cut the logged HR read: without it HR has no way to read a note.

---

## 14. Test plan outline

| Layer | What | Notes |
|---|---|---|
| Python, new site data | the 15-actor read matrix against every reader; send validation set; idempotent key; two-connection reply race; progress untouched; bell once per due date; no email; sentinel run; query counts at 20 and 1,000 seeded people; Guest on every endpoint; `has_feature("goals")` off gives nothing | seeded: two companies, branch-scoped HR, `reports_to` change, leaver, 400 reports. Local data has 285 of 301 people with no manager (proven), so nothing may rely on it |
| Static | `track_changes` 0; no chain helper in readers (comments stripped); `ignore_permissions` ceilings; `check_scope_traps.py`; `check_api_paths.py`; `check_app_integrity.py`; `check_tag_balance`, `check_undefined_js` | run before `git commit` |
| DOM (`scripts/run_dom_tests.js`) | form states S1-S11, draft key guards, `<img onerror>` text, 360 and 390 px, spoken names | one module at a time on the own stack |
| Break-tests | each new test: undo the fix, watch that exact test fail for its reason, restore. Commit before breaking | named in the notes |
| Performance | EXPLAIN and timing of the Inbox count on 400,000 seeded rows with and without the index; the job at 1,000 people | numbers into the notes |
| Release | `REHEARSAL.md` dry run (her approval), OPS-27 reads (her approval each) | not run |

---

## 15. Risks

| Risk | Likelihood | What reduces it |
|---|---|---|
| **A System Manager reads everyone's notes** through `employee_in_scope` | real: the helper returns everyone for that role (proven) | role check first; matrix actor 11, written red first |
| The bell silently never appears | real: the feed filters by a fixed list and a read gate | marker class in `notices.py`; a test over `notices_feed` |
| A merge with another session drops the new JS or removes the old block wrongly | medium: `portal.js` is hot and a loans session is editing it now | one contiguous block, a pin test per feature, rebase often, read every incoming `portal.js` diff |
| Slice number 176 used by two sessions | certain (it is) | Q4 |
| The inbox count slows every page for managers | low with the index | measure both ways |
| Mandatory "every goal" makes people write nothing meaningful | product risk, not code (brief kill criteria are hers) | "On track" with no note is allowed (AC-4) |
| ALV-663 re-opened by a rollback | low | release note (AC-82) |
| Scope size: 17 stories, 57 points | high | the cut line in section 13 |
| `Notification Log` insert cost at 1,000 bells | unknown | measure; `long` queue |

---

## 16. Subtract pass (on this document and the plan)

Removed or not built: a new DocType; any cache; a new queue or worker; a rate limiter; a patch; a second guard helper; an email path; a "Seen for all"; a per-person rhythm; the preview-frame words. **Offered but kept because her design asks for them:** `reply_read_on` and the HR sidebar panel (section 5.3). Nothing else removed from the plan: it is already the minimum the spec's 96 criteria allow. I did not add anything the spec does not name, **except** two engineering choices she should know are mine: the `long`-queue job shape (Q1) and the index before the measure (Q6). Both are small and reversible.

---

## 17. Not checked

- Whether `bench migrate` removes a deleted Desk sidebar link (plan: prove on my stack after the first migrate).
- Whether a new module needs its own row in the `CEILINGS` table of `test_portal_security_010` (it does if the test fails closed on unknown files; I read the loop at 1101 but not the rule for unlisted files).
- Whether Desk shows a bell whose `document_type` is `Goal Check-In` as a broken link for a System Manager who opens `/app` (a bell has a portal `link`; I did not run it).
- The exact statement count the `notices_feed` and `get_nav_counts` tests allow today (read in a docstring; not run).
- `hrms/hrms/hr/doctype` contents beyond what the spec says.
- Every number marked "estimate" in sections 7 and 9.
- Nothing was run on any server, and no bench state was changed.

---

## Surbhi's decisions on the strategy — 13 Dec 2026

"Yes to all recommendations." Implementation on the local instance is approved. Pushing is not.

1. The approach in this file is approved, with DevOps §4's additions (the CEILINGS row for goal_checkins.py, OPS-30; the test that both Photo Access Log options exist, OPS-31; the logger fix, timeout=900 and deduplicate on the job).
2. **One considered push to dev with everything, the HR page included.** Every schema change, including `reply_read_on`, goes in the first migrate.
3. Keep the slice number 176. Name files, tests and commits for the feature and the ALV ids, not "176".
4. The engineer may build its own local test stack prefixed `gci-`. Never touch `a176-*` or `alv659-*`. Stop it when finished.
5. Engineer questions: Q1, the cron entry `15 7 * * *` in alvoraa_portal queueing one job per company on long: yes. Q3, keep status "Active" in the open-goal rule: yes. Q6, add the employee index and measure with and without it: yes.
