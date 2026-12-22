---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-22
status: ready for the engineer's impact analysis (no open question blocks day one; section 17 has notes for her)
inputs: [01-product-brief.md (her decisions at its end), 01b-ux-design.md + prototype-v1, 01c-security-privacy-requirements.md (section 9, her 22 Dec answers), 07-devops-inputs.md (OPS-1 to 9 and its two corrections), 09-counsel-answers.md, slice 194 02-functional-spec.md incl. Amendment 1]
risk tier: 1 (ends an employment record; stops login, phone check-in and pay; personal data)
read at: worktree /Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions, HEAD a44a843a (on top of origin/dev, which holds slice 194's code)
---

# 02 · Functional spec: "Left?" and "Mark left" on the absent tile

**Bad news first.**

1. **Two of the brief's, design's and DevOps notes' claims were wrong and are corrected here.** (a) Marking Left **does** switch off the login (01c bad news 2; ERPNext `employee.py:300-309`, read by the security engineer in the pinned source, **not re-read by me, ERPNext is not in this worktree**). (b) The note on the record is written **before** the save, not after (SEC-6 replaces OPS-6).
2. **Nothing here was run.** I read code in this worktree only. Every "live" claim (timings, phone layout, what ERPNext refuses) is **not checked**. OPS-1 and OPS-2 make the engineer measure and read.
3. **Desk stays a second door** with no tick and no note. She accepted this on 22 Dec (01c section 9, Q3). It is a known gap, not a defect to fix here.
4. **The existing 089 form's date picker blocks the true date.** It sets `min` to 31 days back (`portal.js:17838`, via `lvAdd(today, -31)`). On a phone a manager cannot pick the real date, so her "ask HR" sentence (decision 2) may never appear. Section 4, US-2 removes `min`. She did not say this in words; it follows from decision 2. Note N1.
5. I am not a lawyer. Counsel's words are quoted, not re-ruled.

Labels: **proven** = read in this worktree, file and line named. **per 01c** = read by the security engineer, not re-read by me. **not checked** = I did not look. `[ASSUMPTION]` = my working guess.

---

## 0. Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, the only app with code changes** | One new whitelisted call and the tile's JS in `alvoraa_portal/public/js/ess/portal.js` (`awRowHtml` at `:12901`, `awClick` at `:13058`, the 089 form `lvOpen`/`lvPaint` at `:17809`/`:17822`). The tile function `absent_without_leave.py:385` gains a few answer keys. `leaver_report.py:142-145` gets its refusal split. |
| `hrms` | Read only | `settings.py:889-922` (`confirm_role`, `eligible_confirmers`); `access.py:96` (`refuse`) |
| `erpnext` | Read only, **not in this worktree** | Employee `validate` and `on_update` for status Left (login off, "still reporting to" refusal): per 01c only. OPS-2 |
| `frappe` | Read only | `Comment` (note), `Version` (change history, per 01c) |
| `alvoraa_goals`, `alvox_compensation` | No | |

HRMS domains: **org structure** (status, reporting line), **attendance** (read only, nothing recalculated), **payroll** (not written; the slip is dated at the relieving date if earlier, `payroll_slip.py:278-284`, proven read of `:282`). Leaves, appraisals, goals, compensation, learning: not touched.

Personas: **line manager** (reports only, never sets Left), **HR who confirm leavers** (the only ones who set Left), **HR User without that role** (sees the list, no button), **CXO / System Manager / Administrator** (no tile at all; `_who` refuses, `absent_without_leave.py:100`), **the absent employee** (nothing new on screen).

---

## 1. The ask, and whether it is the real need

- **Her words (21 Dec):** "give an option to the HR and the manager to mark left on this section itself." Decided (21 and 22 Dec): the manager's press **asks HR** (reuses the 089 report), HR marks left **directly**, behind counsel's conditions (`09-counsel-answers.md` B): HR confirms every case, ticks that notices were sent, who and when is logged, last working day is the last day actually worked.
- **Symptom or cause?** The need is "a name on this list needs a proper close, not a note on paper". The brief traced it. Whether the 26 listed DTC people are leavers is a stakeholder statement, not a measurement (brief assumption). Not mine to re-open.
- **What decision does it drive, and could the system act instead?** HR decides after notices and a wait. The system must **not** act: no auto-Left, no bulk, no reason box (brief section 3). Accepted.
- **Automating a good process or chaos?** The process (call, letters, wait, close) is the employer's. The product asks "did you do it" and keeps the claim. It cannot check the letters (01c section 8, residual risk, accepted by Surbhi for the "ticks without sending" case: **not yet accepted**, see section 17, N6).

---

## 2. Gap analysis

Rung chosen: **4, new code** (one POST call; JS on the existing tile). Rungs 1 to 3 and 5 to 6 below.

| Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|
| Manager asks HR to confirm a leaver | `send_leaver_report` (`leaver_report.py:108-187`): direct reports only (`:128`), one open report per person (`:155-162`), one ToDo per confirmer (`:175-180`), nothing written to Employee (`:1-5`), 10 per user per hour (`:109`; `WINDOW_SECONDS = 60*60`, `field_app_limits.py:48`). Form `lvOpen`/`lvPaint` (`portal.js:17809-17870`) | **Configure/Extend**: reuse call and form. Three small edits: empty required date, no `min`, split the refusal sentence | S |
| "Waiting for HR" on the manager's row | `open_reports_by` (`leaver_report.py:208-221`): one query for many people, the caller's own open reports | **Reuse** | S |
| HR sees "Reported left by Ritu on 18 Dec" | `open_report_about` (`:224-232`) returns one person's report for the person's own line, no scope | **Extend**: a one-query read for the rows being returned. New function in `leaver_report.py`; no new table | S |
| Who may set Left | `LEVEL_2_WRITERS = ("HR User","HR Manager","System Manager")` (`employee_field_rights.py:122`); a manager's save of another record is refused (`:403-432`, ALV-266). `eligible_confirmers(confirm_role())` (`settings.py:889-922`): enabled holders of the setting's role, minus broad roles, who also hold a writer role; its screen says "Only they set a person to Left" (`portal.js:17932`) | **Reuse as is** (her Q1). No new setting | S |
| Who is on the list, per company switch, per branch | `_who` (`absent_without_leave.py:97-122`), `lists_for` (`:326-341`) | **Reuse** | S |
| HR sets Left with last day | Stock Employee `status` + `relieving_date`. HR does it in Desk today (brief section 1). Any save runs every Left hook: phones blocked (`field_checkin.py:1239`, hooked `hooks.py:417`), open reports closed and reporter told (`leaver_report.py:308-329`, hooked `hooks.py:430`) | **Build new (one call)**: a portal endpoint that does a normal `save()` after checks. One sentence against cheaper rungs: Configure cannot add a tick, a note and an on-list check; a Desk link (brief option 3) loses the tick and note and sends HR out of the portal | M |
| "Who ticked, and when" log | Frappe `Comment` on the Employee (type "Info"), `add_comment` per 01c SEC-6/PRIV-1; `Version` rows for status and date (`track_changes`, per 01c, **not checked** on the tenants) | **Reuse** (her decision 5: no new log) | S |
| Setting | One tick box "Absence Follow-up" on Company (`absent_without_leave.py:37, 45-56`), changed only by `guard_company_settings` (`:74-86`) | **Reuse**. One sentence added to the help text `HELP` (`:38-42`) | S |
| Hold salary, bulk, auto-left, reason box, Undo button, second setting, second log | — | **Drop** (counsel A; her decisions; design D4) | — |

**Single source of truth.** Employee `status` and `relieving_date` hold the fact. The 089 ToDo holds the manager's request (not a fact). The note holds the tick. Nothing is copied: the manager's date is **not** copied into HR's field (brief section 1, `leaver_report.py:178, 327`).

---

## 3. Process flow

```mermaid
flowchart TD
  A[Name is on the Absent without leave list] --> B{Who is looking?}
  B -- Line manager --> C[Left? on the row]
  C --> D[Existing form: Anil Kumar left? Date empty, required]
  D --> E{Date older than 31 days?}
  E -- Yes --> F[Refused: ask HR to mark Anil as left]
  E -- Before joining --> F2[Refused: date before joining]
  E -- No --> G[One ToDo to each confirmer. Nothing changes for Anil]
  G --> H[Row stays. Chip: Waiting for HR]
  B -- HR who confirms leavers --> I[Mark left on the row. Reporter line if a manager asked]
  H --> I
  I --> J[Sheet: last day Anil actually worked + tick that notices were sent]
  J --> K{Server checks, in this order}
  K -- Not allowed or not on list or date wrong or request waiting --> L[Refused with one plain sentence. Nothing changed]
  K -- Passed --> M[Write the note, then save Status Left + relieving date]
  M --> N[Anil can no longer sign in. Phone check-in stops. Open reports close. Reporter told]
  N --> O[Sheet says done and how to change back in Desk. Row leaves both lists on next load]
  M -- Crash or lost connection --> P[Screen says: it may already have been saved. Check the list]
  H --> Q{HR decides not to}
  Q --> R[HR closes the ToDo in Desk. Existing 089: reporter told. Person stays]
```

Unhappy paths covered: no answer or crash (P), declined report (R, existing 089 behaviour), double press (AC-48), HR who made the report (AC-33), lone HR (AC-34), person came back this morning (AC-38), box switched off between load and press (AC-30), person already Left (AC-47).

---

## 4. Epic and user stories

**Epic: close a name on the Absent list properly, from the list.** Eight stories, 25 points. Prototype screens are S1 to S9 in `01b` section 2.

| ID | Story | Pts | Screens | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|---|
| **US-1** | *As a line manager (Ritu) I want a compact "Left?" button on each row of my tile and a chip "Waiting for HR" once I have reported, so that I can tell the company someone left and see it is not final.* The row becomes a name part plus a button part | 3 | S1, S3, S8 | PRIV-2 | AC-1 to 7 |
| **US-2** | *As a line manager I want "Left?" to open the report form I already know, with the date empty and required and a refusal that says "Ask HR" when the day is over 31 days ago, so that I pick the real date and know where to go if I cannot.* | 3 | S2, S4 | SEC-1 (reports only) | AC-8 to 14 |
| **US-3** | *As HR who confirms leavers (Neha) I want a "Mark left" button on each row, a line "Reported left by Ritu on 18 Dec · last day Wed 9 Dec" where a manager asked, and no store name on phone rows, so that I decide with the report in front of me and the row stays short.* | 3 | S1, S6, S8 | SEC-1, PRIV-2 | AC-15 to 21 |
| **US-4** | *As HR who confirms leavers I want one small sheet (last day worked, a tick that notices were sent, a plain sentence that Anil can no longer sign in and phone check-in stops) and a clear success or failure message, so that I know what I am about to do and what happened.* | 3 | S5, S7 | PRIV-3, PRIV-4, OPS-8 | AC-22 to 29 |
| **US-5** | *As HR who confirms leavers I want the server to mark Anil left only when it is right (my company, my branch, still on the list, a real date, nothing waiting), so that a wrong press cannot end someone's record.* | 5 | S5 | SEC-2, 3, 4, 5, 7; OPS-3, 7 | AC-30 to 47 |
| **US-6** | *As HR, the auditor and the employee's future dispute, I want the note "Marked as left from the Absent without leave list…" written first and the normal save done second, so that a Left never exists without its note and nothing leaks.* | 5 | S5, S7 | SEC-6, SEC-8, PRIV-1, PRIV-3, OPS-5 | AC-48 to 58 |
| **US-7** | *As a manager, an HR User without the confirmer role, a System Manager, an employee or a leaver, I must not be able to set anyone Left from this list, so that only the people the company named can end a record.* (must-not) | 2 | — | SEC-1, SEC-3 | AC-59 to 63 |
| **US-8** | *As the on-call engineer I want the slice to add no field, hook, job or DocType, to keep the whole-site cache clear to one per press, and the setting's help text to mention the buttons, so that it ships without a migrate rehearsal and without slowing the next page for everyone.* | 1 | S9 | OPS-1, 2, 4, 9 | AC-64 to 68 |

INVEST: every story can be built and tested alone after US-5 and US-6 exist for US-4 (US-4 needs the call; build order US-5, US-6, US-4, then 1 to 3). US-5 at 5 and US-6 at 5 are the largest; each is one function with a list of refusals, so I did not split further. Nothing is an 8.

### YouTrack import table (do not create issues; her call)

| Summary | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|
| Absent tile: split the row, add "Left?" and the "Waiting for HR" chip | Line manager | 3 | AC-1 to 7 | PRIV-2 |
| Manager form: empty required date, no picker minimum, "Ask HR" refusals | Line manager | 3 | AC-8 to 14 | SEC-1 |
| HR row: "Mark left", reporter line, no store on phone rows | HR confirmer | 3 | AC-15 to 21 | SEC-1, PRIV-2 |
| HR "Mark left" sheet, success and failure messages | HR confirmer | 3 | AC-22 to 29 | PRIV-3, 4; OPS-8 |
| Server: mark left only when scope, state, date and requests are right | HR confirmer | 5 | AC-30 to 47 | SEC-2 to 5, 7; OPS-3, 7 |
| Server: note first, normal save second, read back, no leaks | HR / auditor | 5 | AC-48 to 58 | SEC-6, 8; PRIV-1, 3; OPS-5 |
| Must not: only confirmer HR can set Left | All other roles | 2 | AC-59 to 63 | SEC-1, 3 |
| Footprint, timing and help text | Engineer | 1 | AC-64 to 68 | OPS-1, 2, 4, 9 |

---

## 5. Data model

**No new DocType, no new field, no new setting, no new table, no new hook.** Rung 1 and 2 where a rung exists; the one new thing is a function.

| Item | Detail |
|---|---|
| Employee `status`, `relieving_date` | Written by a normal `save()`. Both are level-2 locked fields (`employee_field_rights.py:56`) that HR roles may write (`:122`); read back after the save (SEC-8) because Frappe quietly restores a locked field a role may not write |
| Comment (stock) | One per press: type "Info", reference Employee, text exactly PRIV-1 (section 12). HR user and time are the Comment's own `owner` and `creation`. Why not an existing field: a field holds one value; the note must say who ticked and when and survive a later edit |
| ToDo (089, existing) | Read only here. Closed by the existing Employee hook (`leaver_report.py:308-329`) |
| Company field `alvoraa_absence_follow_up_on` (194) | Read through `_who` (`:97-122`); not changed except its help text |

### The tile's answer: new keys (the allow-list from 194 PRIV-1 is extended, and its test updated)

| Key | Who gets it | Value |
|---|---|---|
| `can_mark_left` (top level) | HR only (`who == "hr"`) | true when the caller is in `eligible_confirmers(confirm_role())` |
| `reported` on a row | Manager rows | `true` when the caller has an open report on that person (from `open_reports_by`). **No name, no date** (PRIV-2) |
| `reported_by`, `reported_on`, `reported_day` on a row | HR rows, **only when `can_mark_left` is true** | the reporter's full name, report date, the day the manager gave. `[ASSUMPTION]` confirmers only (see N2): the smaller visibility change |

Both come from one query over the ids on the page being returned, never from a lookup by an id the browser sends (PRIV-2). `can_mark_left` costs at most three reads (`eligible_confirmers`, `settings.py:903-926`), HR path only.

### The new call (name `mark_left_from_absent_list`, in `absent_without_leave.py`; engineer may rename)

`@frappe.whitelist(methods=["POST"])`. Arguments: `employee`, `last_working_day`, `confirmed`. Nothing else. Returns `{"ok": True, "last_working_day": ..., "marked_on": ...}`.

---

## 6. States and transitions

No workflow. Employee `status` goes **Active → Left**, one way, by one actor.

| From | To | Who | Server guard | After | Refused when | Reversible |
|---|---|---|---|---|---|---|
| Active | Left | HR who confirms leavers, in scope, with the box on | the whole of AC-30 to 47 | login off (per 01c), phones blocked, open 089 reports closed, reporter told, person off both lists on next load | anything in section 9 | **Only by hand in Desk** (Status Active, clear Relieving Date). Phones and codes do not come back by themselves (per 01c and brief, inferred). No Undo button (her decision 4) |
| Left | — | — | — | — | "Anil is already marked as left." | — |

The manager's report is **not** a state: it is an open ToDo (existing).

---

## 7. Permission and visibility matrix

Roles named by what they hold. "Confirmer" = in `eligible_confirmers(confirm_role())` (default role **HR Manager**; count per tenant **not checked**: 089's screen shows it as `leaver_confirm_holders`, `portal.js:17932`).

| Who | Sees tile | "Left?" | "Mark left" button and call | Reporter line | Sets Left via REST |
|---|---|---|---|---|---|
| Line manager, ≥1 Active report, company on | own reports only | yes (reports only, `leaver_report.py:128`) | **no**, refused | no (chip only) | refused (ALV-266, `employee_field_rights.py:403`) |
| Confirmer, company on, in company (store HR: in branch) | yes | no (HR view wins, `absent_without_leave.py:113`) | **yes** | yes | n/a |
| HR User or HR Manager **not** a confirmer | list yes | no | no button; call refused | no | per Desk |
| HR for company Y, company box off | refused with the 194 sentence | no | refused | no | per Desk |
| System Manager, Administrator | **refused** (`:100`) | — | refused | — | Desk as today |
| CXO, plain employee, Guest | refused | — | refused | no | refused |
| A leaver, or someone with no Active employee record | refused (`:104`) | — | refused | no | — |
| The person themself | not named on own tile (`lists_for` of caller excluded, `:117`); own line unchanged | no | refused | no | refused |

**Negative cases, stated.** A manager must not mark left, and must not see who reported. A non-confirmer HR must not see a reporter's name or a button. HR of company X must not mark left, or learn of, anyone in company Y or in a branch outside theirs, or in a company with the box off (all four answers the same sentence). Nobody may mark themselves.

Row level: company and branch come from `_who` and are a **database condition**, never an id list from the browser (194 N8).

---

## 8. Acceptance criteria

Each has an observable oracle. "Seen to fail" = the test goes red when the rule is removed (CLAUDE.md §0, point 5). Test names are proposed, in `test_absent_197_*.py` (existing 194 tests are `test_absent_194_*.py`).

### US-1 · The row and the manager's chip

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-1** | **Given** the tile with one name. **Then** the rendered row holds a name control and a separate button control; no `button` contains another `button`; the name control opens the same place as today (manager: fix-the-day via `awOpenPerson`, `portal.js:13053`; HR: attendance month) and is at least 44 px high | `test_absent_197_js.test_row_has_two_controls` (DOM) |
| **AC-2** | **Given** a manager. **Then** the button reads **Left?** and its accessible name is "Left? Report that Anil Kumar left". **Given** a confirmer: **Mark left**, name "Mark left: Anil Kumar". The words start with the visible text | same |
| **AC-3** | **Given** the See all sheet (`awSheetHtml`, `portal.js:13001`). **Then** each row has the same two controls and words, 25 rows a page as today | same |
| **AC-4** | **Given** a manager with an open report of their own on Anil (`open_reports_by`, `leaver_report.py:208`). **When** the tile loads. **Then** Anil's row is still there, shows the grey chip **Waiting for HR**, and has no button. The answer's row has `reported: true` and **no** key holding a name or a date | `test_absent_197_access.test_manager_row_reported_flag_only` |
| **AC-5** | **Given** Ritu presses Done after sending. **Then** Anil's row turns to the chip without a page reload; Ritu's other rows are unchanged | `test_absent_197_js.test_row_chip_after_send` |
| **AC-6** | **Given** the company box off. **Then** no tile, no button (194 AC-62 holds); **given** it was on at load and is off at press: AC-30 | covered by AC-30 |
| **AC-7** | **When** built, on the live Home at 360, 390 and 1440 px, as manager and as HR. **Then** the tile height is written down next to 01b section 5 (HR phone with store off: 643, 580, 560; manager: +20 at 360, 0 wider). No button under 44 px, no text under 12 px, no sideways scroll | manual record in `04-test-report.md` |

### US-2 · The manager's form

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-8** | **Given** a manager presses Left? on Anil. **Then** the existing form opens titled "Anil Kumar left?" with **Last working day empty**. Its words are unchanged (01b section 3): hint, "You are reporting…", "This is sent for confirmation…", buttons "Not now" and "Report that Anil left" | `test_absent_197_js.test_form_opens_empty` |
| **AC-9** | **Given** the date is empty. **When** the manager presses the send button. **Then** nothing is sent and the form says the existing sentence "Give the last working day as a date." (`leaver_report.py:141`), focus on the date | same |
| **AC-10** | **Given** the date input. **Then** it has **no `min`** (today it has `lvAdd(today, -31)`, `portal.js:17838`), so an older date can be chosen; `max` stays 60 days ahead. **Applies to the Scorecard entry too**: one form (note N5) | same |
| **AC-11** | **Given** a last day 40 days back. **When** sent. **Then** refused with exactly: "That day is more than 31 days ago, so it cannot be reported here. Ask HR to mark Anil as left." (first name; the caller is already proven to be the manager at `leaver_report.py:128`). Nothing is written (no ToDo) | `test_leaver_report_089` updated + `test_absent_197_report.test_over_31_days_says_ask_hr` |
| **AC-12** | **Given** a last day before the person's joining date but within 31 days. **Then** refused with a **different** sentence: "The last working day cannot be before {first} joined. Check the date." (wording is mine, **Recommendation**; not in the design). The two refusals are no longer one `if` (today `leaver_report.py:142-145`) | same, `test_before_joining_is_its_own_sentence` |
| **AC-13** | **Given** a last day more than 60 days ahead. **Then** the existing sentence (`leaver_report.py:146-148`) is unchanged | existing 089 test passes unchanged |
| **AC-14** | **Given** 089's own rules. **Then** all still hold from this entry point: one open report per person (`:155-162`), 10 per user per hour (`:109`), only direct Active reports (`:128-133`), a report writes no Employee field (`:1-5`) | existing `test_leaver_report_089*.py` pass, none edited except AC-11 and AC-12 |

### US-3 · HR's row

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-15** | **Given** a confirmer in a company that is on. **Then** the tile answer has `can_mark_left: true` and each row shows **Mark left**. **Given** an HR User who is not a confirmer: `can_mark_left: false`, no button, same rows | `test_absent_197_access.test_button_only_for_confirmers` (seen to fail with the `eligible_confirmers` check removed) |
| **AC-16** | **Given** a manager Ritu reported Anil for 9 Dec on 18 Dec. **When** a confirmer loads the tile. **Then** Anil's row has a third line "Reported left by Ritu on 18 Dec · last day Wed 9 Dec" and no other row has one. The answer has `reported_by`, `reported_on`, `reported_day` only on that row | `test_absent_197_access.test_hr_row_reporter_line` |
| **AC-17** | **Given** an HR User who is not a confirmer, or any manager. **Then** no reporter key and no name appear in their answer (PRIV-2). **Given** HR of company Y: never company X's reporter | same, `test_reporter_never_leaves_scope` (seen to fail if the read is by employee id instead of the page's ids) |
| **AC-18** | **Given** 3 and then 300 people on the list. **Then** the number of statements the tile call runs is the same (the reporter read is one query for the ids on the page; `can_mark_left` at most three). The number is written into 194's `test_absent_194_own_line_and_budget` / budget test and **raised by that fixed amount only**; `test_inbox_parts_042` (`BUDGET = 25`) and `test_approvals_099` (`PAGE_BUDGET = 65`) pass with no number raised | `test_absent_197_budget.test_flat` |
| **AC-19** | **Given** a phone width (the portal's existing phone breakpoint; which one is **not checked**). **Then** HR rows show no store (`branch`) and no company text; at laptop width (`min-width:1024px`, `panels.css:3944`) and in the See all sheet at any width they do. Measured heights per AC-7 | `test_absent_197_js.test_store_only_on_laptop_and_see_all`; manual check |
| **AC-20** | **Given** a person who is both HR and someone's manager. **Then** they see the HR view (`absent_without_leave.py:113`): **Mark left**, never **Left?** | `test_absent_197_access.test_hr_view_wins` |
| **AC-21** | **Given** a reporter line. **Then** it is plain text, not red, with no age, no "waiting N days" and no count of pending reports anywhere on the tile (persona psychology, HR blamed) | DOM test: no such text |

### US-4 · HR's sheet

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-22** | **Given** a confirmer presses Mark left on Anil. **Then** a dialog opens titled "Mark Anil Kumar as left?" with: **Last working day** (empty, `max` today, no `min`), hint "The last day Anil actually worked."; an **unticked** tick with the whole line as its target: "I confirm the written notices were sent and the waiting time is over."; the sentences "After you press Mark left, final settlement is due within 2 working days. Anil's phone check-in stops." **and** "Anil can no longer sign in, and phone check-in stops." (her 22 Dec Q2: see N3, the two sentences overlap on the phone line; one sentence is built: "After you press Mark left, final settlement is due within 2 working days. Anil can no longer sign in, and phone check-in stops."); buttons Cancel and **Mark left**; focus on the date; Escape closes | `test_absent_197_js.test_sheet_words`; browser trace |
| **AC-23** | **Given** a reported row. **Then** the sheet also says "Reported left by Ritu on 18 Dec. The last working day Ritu gave: Wed 9 Dec. It is a guide only." and the date field is **still empty** (the manager's date is not copied) | same |
| **AC-24** | **When** Mark left is pressed with the date empty. **Then** nothing is sent; the sheet says "Choose the last day Anil actually worked." and moves focus there. With a date after today: "The last working day cannot be in the future." With the tick off: "Tick the box to confirm the written notices were sent and the waiting time is over." The button is never greyed for these | same |
| **AC-25** | **When** the call is in flight. **Then** the button reads "Marking left…" and is disabled; the call is abandoned by the browser after 10 seconds (OPS-8) and the sheet shows the AC-28 sentence | `test_absent_197_js.test_in_flight_and_timeout` |
| **AC-26** | **Given** success. **Then** the sheet says: "**Anil Kumar is marked as left.** Last working day Wed 9 Dec. Final settlement is due within 2 working days. Marked by you on 22 Dec 2026. Wrong person? In Desk, open Anil Kumar's employee record, set Status to Active and clear the Relieving Date. Phone check-in may need to be set up again." with one button **Done**; **no Undo button**. Done reloads the tile and Anil is on neither list | `test_absent_197_js.test_success_words_no_undo`; browser trace |
| **AC-27** | **Given** a refusal from the server. **Then** the sheet shows its sentence **as text** (a person named `<img onerror=…>` renders as characters, no element) | `test_absent_197_js.test_refusal_is_text` |
| **AC-28** | **Given** a crash (HTTP 500), a lost connection or the 10-second limit. **Then** the sheet shows "It may already have been saved. Check the list before trying again." and **not** "Nothing was changed". **Given** one of our own refusals (section 9): its own sentence, which ends "Nothing was changed." where that is true | `test_absent_197_js.test_failure_words` (PRIV-4) |
| **AC-29** | **Given** a keyboard or screen reader. **Then** the dialog has a title, focus is trapped, errors are announced (`role="alert"`), the tick is reachable; at 360 px no sideways scroll | DOM test + browser trace |

### US-5 · The call: who, whose, which state

All run as a real request as the named user, with a person that has a login (so the sign-out in SEC-6 happens).

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-30** | **Given** company A on. **When** a confirmer of A calls with a person on A's list, a real date, tick true. **Then** the person's `status` is Left and `relieving_date` is the date given; their phones are blocked; their open 089 reports are Closed and the reporter has the "Confirmed: … left on {date}" bell (`leaver_report.py:326`); the answer is `ok: true`. **Given** the box off for A at press time: refused with the same sentence as AC-31, nothing written. Seen to fail with the switch condition removed | `test_absent_197_call.test_happy_path`, `test_box_off_refused` |
| **AC-31** | **Given** confirmer of X (on) and persons in X, in Y (not theirs), in Z (theirs, box off), in another branch (store HR), and a made-up id. **Then** only X's works. The other four answers are word-for-word the same sentence: "This person cannot be marked as left from this list. Nothing was changed." (names nobody) | `test_absent_197_call.test_scope_matrix` |
| **AC-32** | **Given** a confirmer calls for their own employee id. **Then** refused with the AC-31 sentence (`_who` drops the caller, `absent_without_leave.py:117`); status still Active | same |
| **AC-33** | **Given** HR person H reported Anil (open ToDo by H). **When** H marks Anil left. **Then** refused: "You reported that Anil left, so another HR person must confirm it. Nothing was changed." **When** a second confirmer does it: works | `test_absent_197_call.test_raiser_cannot_confirm` |
| **AC-34** | **Given** a company with one confirmer. **Then** that person's own report is refused at sending (`leaver_report.py:164-166, 201`), so they hold no open report, and they can mark left directly: works (approved, 01c SEC-3) | `test_absent_197_call.test_lone_hr_marks_directly` |
| **AC-35** | **Given** the sheet was opened, then leave was approved for the absent days. **When** pressed. **Then** refused: "Anil is no longer on this list. Nothing was changed. Refresh to see why." (re-checked on the server with `lists_for` for that one person, SEC-4). **Given** `lists_for` returns `None` for list A or B (forced): refused "The list could not be checked. Nothing was changed. Try again.", never treated as "fine". Seen to fail with the re-check removed | `test_absent_197_call.test_on_list_recheck`, `test_failed_list_refuses` |
| **AC-36** | **Given** tick missing, `"0"`, or not true. **Then** refused: "Tick the box to confirm the written notices were sent and the waiting time is over. Nothing was changed." Date empty or not a date: "Choose the last day Anil actually worked. Nothing was changed." | `test_absent_197_call.test_tick_and_date_required` |
| **AC-37** | **Given** a date after today: "The last working day cannot be in the future. Nothing was changed." A date before the person's joining date: "The last working day cannot be before Anil joined on {date}. Nothing was changed." A date 40 days back **works** (no 31-day limit for HR) | `test_absent_197_call.test_date_rules` |
| **AC-38** | **Given** Anil was punched in this morning, date 9 Dec. **Then** refused: "Anil has a check-in after 9 Dec. Choose the last day Anil actually worked. Nothing was changed." The punch's day is its shift day, as `_read` does (`absent_without_leave.py:230-235`, `date(coalesce(shift_start, time))`); a punch **on** the last day is allowed; HR's set-aside punches count. Seen to fail with this check removed | `test_absent_197_call.test_punch_after_date` |
| **AC-39** | **Given** a submitted Attendance of Present, Half Day or Work From Home on a day after the date up to and including today. **Then** refused: "Anil has a day marked as worked after 9 Dec. Choose the last day Anil actually worked. Nothing was changed." A **draft** or cancelled row does not count | `test_absent_197_call.test_worked_day_after_date` |
| **AC-40** | **Given** an open Leave Application (status Open or Approved, `docstatus < 2`) **or** an open attendance fix request (`docstatus 0`, review status not in `DONE_STATES`) with `to_date` after the date, as the 194 read does (`absent_without_leave.py:236-243`). **Then** refused, and approved leave has its own sentence (review R2, 22 Dec). A leave or fix request still open: "Anil has a leave or attendance request waiting for a day after 9 Dec. Answer it first, then try again. Nothing was changed." Approved leave: "Anil has leave approved for a day after 9 Dec, so Anil is not absent without leave for those days. Cancel that leave first, or check the last day Anil worked. Nothing was changed." If both an approved and an open leave exist, the open one is named (it still needs an answer). One case each for open leave, approved leave and fix request. `[ASSUMPTION]` Approved leave is included: 01c says "open", but an approved leave after the date also means the date is wrong; same filter as 194 so one definition | `test_absent_197_call.test_open_request_after_date`, `test_approved_leave_after_date_has_its_own_words` |
| **AC-41** | **Given** others still report to the person (Active). **Then** refused before the save with a count, no names: "2 people still report to Meena. Move them to another manager first, then try again. Nothing was changed." (1: "1 person still reports to Meena."). The check mirrors ERPNext's own refusal (per 01c PRIV-3; whether ERPNext refuses is **not checked**, OPS-2) | `test_absent_197_call.test_still_reporting_count` |
| **AC-42** | **Given** an ERPNext refusal not covered by AC-41. **Then** nothing is saved and the user sees the server's sentence as text plus the AC-28 second sentence; no HTML | same, forced |
| **AC-43** | **Given** the call is a GET. **Then** refused (POST only) | `test_absent_197_call.test_post_only` |
| **AC-44** | **Given** the person's row. **Then** the call locks it first (`for_update=True`, as `leaver_report.py:152`) | covered by AC-47 |
| **AC-45** | **Given** a past date (20 days back). **Then** no Attendance row and no Salary Slip for the person changes: count both before and after, equal (OPS-3). Nothing recalculates | `test_absent_197_call.test_past_date_recalculates_nothing` |
| **AC-46** | **Given** the person has no login at all. **Then** the call works and the answer is the same (the sheet sentence is general) | `test_absent_197_call.test_person_without_login` |
| **AC-47** | **Given** two calls for one person on two connections at once. **Then** exactly one Left and one note exist; the other gets "Anil is already marked as left." The scope lookup does **not** filter on status, so the second request reaches this sentence rather than the AC-31 one (`_only_active_staff`, `absent_without_leave.py:125-130`, is not used in the lookup) | `test_absent_197_call.test_double_press` (two real connections) |

### US-6 · The note, the save, the leaks

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-48** | **Given** a success. **Then** exactly one Comment of type Info exists on that Employee with this exact text: `Marked as left from the Absent without leave list. Last working day: 09 Dec 2026. Confirmed by HR: "I confirm the written notices were sent and the waiting time is over."` Its owner is the HR user and `creation` is set. No reason, no day count, no reporter's name, no word "absconded" | `test_absent_197_note.test_exact_text` |
| **AC-49** | **Given** a person with a live session. **When** the note cannot be written (forced). **Then** status is still Active and no relieving date. (SEC-6a) | `test_absent_197_note.test_note_fails_nothing_saved` |
| **AC-50** | **Given** the save is refused in `validate` (someone reports to them). **Then** still Active **and no note**. (SEC-6b) | `test_absent_197_note.test_refused_save_leaves_no_note` |
| **AC-51** | **Given** a hook fails **after** the sign-out. **When** run as a real web request (the sign-out is skipped without a login manager). **Then** the person is Left **and** the note exists. (SEC-6c) | `test_absent_197_note.test_late_failure_keeps_both` |
| **AC-52** | **Given** the code. **Then** the note is written first and `doc.save()` second, no `try` around either that hides a failure, no savepoint, no `commit()` of our own. Seen to fail with the note moved after the save: AC-51 goes red | AC-49 to 51 + `test_absent_197_footprint` |
| **AC-53** | **Given** the call. **Then** it uses the document's own `save()`: no `ignore_permissions`, no `db.set_value` on Employee. The only bypass is inside Frappe's `add_comment` (per 01c) | `test_absent_197_footprint.test_no_bypass` (source scan) |
| **AC-54** | **Given** a role whose level-2 write was removed (DTC has hand-made rows, memory, not re-read). **Then** the call fails because the read-back after the save shows the old status or date; no note remains; status Active | `test_absent_197_call.test_silent_revert_is_caught` |
| **AC-55** | **Given** a normal success on a person with a phone and a login. **Then** the phone is blocked, the open report closed, the login disabled, the sessions gone (what ERPNext does is per 01c, confirmed by the engineer per OPS-2 and written in `00-impact-analysis.md`) | `test_absent_197_call.test_left_effects` |
| **AC-56** | **Given** each refusal in section 9 and one forced crash. **Then** the security log and our Error Log titles contain no name, date or tick (grep the made-up name: none). Refusals go through `access.refuse` (ids and rule only, `access.py:96`). The failure log line names the case id and company only (OPS-5) | `test_absent_197_note.test_nothing_personal_in_logs` |
| **AC-57** | **Given** a reporter's bell line fails. **Then** the Left still stands and the log has the employee id, not the name (`leaver_report.py:329`) | existing 089 test passes |
| **AC-58** | **Given** a success. **Then** no new email, no new bell, no push is sent by this slice; the only message is the existing "Confirmed: {name} left on {date}" to the reporter (`leaver_report.py:326`) | `test_absent_197_footprint.test_no_new_message` |

### US-7 · Must not

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-59** | **Given** each of: a line manager, an HR User without the confirmer role, a System Manager, the Administrator, a leaver who was HR, a plain employee, a Guest. **When** they call the new endpoint. **Then** refused every time, status still Active, no note. Seen to fail with the `"hr"` check removed and again with the confirmer check removed | `test_absent_197_call.test_who_may_not` |
| **AC-60** | **Given** a manager. **When** they save `status = Left` on a report over REST. **Then** refused with "Only HR can change another person's employee record…" (`employee_field_rights.py:426`, ALV-266) | existing test passes; one added case |
| **AC-61** | **Given** the manager's call `send_leaver_report`. **Then** no `status` or `relieving_date` is written by it, ever (`leaver_report.py:1-5`) | existing test passes |
| **AC-62** | **Given** HR whose confirmer role is removed after the tile loaded. **When** pressed. **Then** refused (the call re-reads the setting each time) | `test_absent_197_call.test_role_removed_after_load` |
| **AC-63** | **Given** `confirm_role()` set to a broad role such as Employee. **Then** `eligible_confirmers` gives nobody (`settings.py:906`), so no button appears and the call refuses | `test_absent_197_call.test_broad_role_gives_nobody` |

### US-8 · Footprint, timing, help text

| AC | Given / When / Then | Test |
|---|---|---|
| **AC-64** | **Given** the diff. **Then** it adds no DocType, Custom Field, Property Setter, patch, hook line, scheduled job, queue job or setting; the one new whitelisted function is the call. (194 AC-71 pattern; OPS-4) | `test_absent_197_footprint.test_adds_only_the_call` |
| **AC-65** | **Given** a login-holding person, local bench. **When** one Mark left is timed, then a second right after, then the next Home load timed. **Then** the press is **≤ 2.5 s** and the next Home load is **≤ 2.5 s**; the milliseconds are written in `04-test-report.md`. **Fail the slice** if either is over (OPS-1). Reason: the whole-site cache still clears once per press (`overrides/employee.py:41-48, 66-72`) | measurement record |
| **AC-66** | **Given** the Company form in Desk. **Then** the field's help text is 194's text plus: "It also adds a "Left?" button for managers and a "Mark left" button for HR on each name. HR must confirm every case and tick that the written notices were sent." (01b section 3). The text lives in `HELP` (`absent_without_leave.py:38-42`) and reaches existing tenants through the normal migrate's `after_migrate` (`:45-56`). Whether `create_custom_fields` rewrites a changed description on an existing field is **not checked**: engineer confirms on the bench (assumption A3) | `test_absent_197_setting.test_help_text_words` |
| **AC-67** | **Given** dev after release. **Then** (read-only counts, no names) Left count per company moves by exactly one after one test press, the test person's phones show blocked, the open report closed; dev's Deploy log lists one image tag on every app container (OPS-9) | release record |
| **AC-68** | **Given** the engineer's impact analysis. **Then** it records, from ERPNext Employee `validate` and `on_update` on the bench: is a relieving date required, is the login disabled, anything queued (OPS-2) | `00-impact-analysis.md` |

---

## 9. Every refusal, in one place (exact English, translatable, nameless unless stated)

Order the server applies them: POST → signed in → `_who` is HR (194) → caller is a confirmer → input present (tick, date) → in scope (no status filter) → row locked → already Left → own report → date not future, not before joining → still on the list → punch / worked day after date → request waiting → people still report to → save. The sentences are in AC-30 to AC-42. "Nothing was changed." appears only where it is true: before the save, or when `validate` refuses.

---

## 10. Edge cases (only ones that can happen here)

| Case | Rule |
|---|---|
| Person came back this morning | AC-38: the list stops at yesterday (`absent_without_leave.py:78-81` per 01c), so the call checks today's punches |
| Date older than any absent run | Allowed (40 days back works). Past date recalculates nothing (AC-45) |
| Mid-month joiner or earlier relieving date | Date before joining refused (AC-37) |
| Leaver was a manager | AC-41 (count, no names) |
| Re-hired person | The call works on an Active record only; Left plus later Active is Desk |
| Two HR at once | AC-47 |
| Manager and HR both press for one person | Manager's report is a ToDo; HR's Left closes it (existing) and tells Ritu. If HR marks first, Ritu's later press is refused: the person is not Active (`leaver_report.py:131`) |
| HR declines | Existing: HR closes the ToDo in Desk; reporter told "closed without being confirmed" (`leaver_report.py:287-305`). **No decline button on the tile** (not asked) |
| Person with no login | AC-46 |
| Holiday list, half days, time zones | The call reads days and punches, not holiday lists; dates are server dates (`today()`); a night-shift punch is read by shift day (AC-38) |
| Bulk | None. One person per call |

---

## 11. Non-functional requirements for this slice

| Item | Figure | Source |
|---|---|---|
| Volume | One call per press; HR presses a few a day. Tile list: 3 rows per list, 25 per page (194) | 194 §11 |
| Timing | Press ≤ 2.5 s and next Home load ≤ 2.5 s on the local bench (AC-65). Tile call p95 within 500 ms at 600 people stays (194 AC-56); the added reads are fixed in number | OPS-1; `nfr-budget.md` |
| Statements | Flat in people; raised by the fixed extra amount only (AC-18) | AC-18 |
| Background jobs | **None.** No queue, no scheduler line | OPS-4 |
| Client limit | 10 s then "may already have been saved" (AC-25, AC-28) | OPS-8 |
| Rate limit | Manager path: 10 per user per hour, existing. HR call: none added (HR can do the same in Desk; 01c subtract pass) | `leaver_report.py:109`; 01c |
| Retention | Note and Version rows live with the Employee record (per 01c, inferred). Nothing else new | section 12 |
| Sensitive data | Status, last day, note are Confidential; never logged by us (AC-56) | 01c section 3 |
| Accessibility | 44 px targets, no text under 12 px, dialog semantics, status not by colour alone (AC-7, 29) | 01b section 7 |
| Frontline phone | 360 px; manager sees "Left?" on one line; no Hindi in this slice (English only, her design). Hindi after a native check is **out** | 01b section 9 |
| Translatable | Every user-facing sentence in this spec is wrapped for translation (`_()` server, `drT()` JS) | AC-22 to 29, section 9 |

---

## 12. Notifications and messages

| Message | Trigger | To | Exact words | Must never leak |
|---|---|---|---|---|
| Report sent | manager's Done | the manager | existing form wording (01b section 3) | the confirmers' names |
| Reporter confirmed (existing) | Employee saved as Left | each reporter, bell only | "Confirmed: {name} left on {date}." (`leaver_report.py:326`) | — |
| Reporter declined (existing) | HR closes the ToDo | reporter | "The report about {name} was closed without being confirmed on {date}. {name} stays on your team. Ask HR why." (`:300-303`) | — |
| Note on the record (PRIV-1) | every success | none (a record entry) | `Marked as left from the Absent without leave list. Last working day: 09 Dec 2026. Confirmed by HR: "I confirm the written notices were sent and the waiting time is over."` | no reason, no day count, no reporter's name, no "absconded" |
| Employee line (existing 089) | open report exists | the person, on My profile | "Your manager {by} reported that your last working day is {date}. It has not been confirmed yet. Nothing about your pay or sign-in has changed. Not right? Speak to HR." (`portal.js:17798-17805`) | confirmers' names |

No new email, bell or push (AC-58). The note can be read by anyone who can open the Employee record: HR, System Managers, probably the person's manager, and the person if their login is ever switched back on. The wording is fair to all of them (PRIV-1).

---

## 13. Audit and traceability of the act

Who set Left, when, and what they ticked, a year later: (1) the Comment (owner = HR user, `creation` = time, exact text); (2) the change history for `status` and `relieving_date` with user and time (`track_changes` on Employee per 01c, **not checked** on tenants: engineer reads `frappe.get_meta("Employee").track_changes`; if 0 it is a defect to tell her, not to fix here); (3) the manager's request as the closed ToDo. The exit record's date is when HR pressed (Comment `creation`); `relieving_date` is the last day worked (counsel items 6 and her decision).

---

## 14. Data migration and backfill

**Nothing.** No field, no patch, no data created or recomputed. The one text change (help text) rides the normal `after_migrate` already registered for slice 194 (`hooks.py:1037, 1177`). **Rollback is code only and does not bring anyone back** (07 rollback): a person marked Left stays Left, phones and codes stay blocked, reports stay closed. To switch the buttons off fast, untick the company box. A wrong person is changed back in Desk (Status Active, clear Relieving Date); the phone must be set up again. A backup restore is not a rollback (ALV-720, memory, not re-read).

---

## 15. Compliance-impact sub-analysis (not a lawyer; counsel's words quoted)

### 15.1 Data touched

| Field / object | Class | Purpose it was collected for | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Employee `status`, `relieving_date` | sensitive (employment record) | end employment, final pay | employment contract; existing | No. Written, not new |
| The note (HR user, time, last day, tick sentence) | sensitive | proof the notice steps were confirmed (counsel B) | legal obligation / employer's duty | **Yes, one Comment per press.** Without it counsel's "log the HR user, the tick and the time" cannot be met |
| "Reported by Ritu, last day" shown to HR | sensitive | help HR decide | existing 089 ToDo | No copy |

### 15.2 Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| HR confirms every case; prompt that notice steps were done; log user, tick, time | counsel B (`09-counsel-answers.md`) | tick required, note written | AC-36, AC-48 |
| Last working day = last day actually worked | counsel item 6 | no future date, no punch or worked day after it | AC-37 to 39 |
| Final settlement within 2 working days | counsel item 7 | say it on the sheet and in the success message | AC-22, AC-26 (the product states it; it does not run settlement) |
| Employee can see and dispute a wrong day **before any exit step** | counsel item 10 | 194's own-line link and the day card exist. This slice's check that no leave or fix request is waiting after the date and that the person is still on the list | AC-35, AC-40. **Partly**: nothing makes HR wait for a dispute that has not been filed. Flagged in 15.6 |
| Notice of use to staff | counsel items 8, 9 | the one box and its help text | AC-66 |
| Change history of who switched it on | counsel | 194 AC-69 | not respecified |

### 15.3 Visibility delta

| Who sees what they could not before | |
|---|---|
| Confirmer HR | The reporter's name, report date and day given, **on the tile** (before: only as a ToDo in Desk). Only for people in their scope |
| The note | Anyone who can open that Employee record; no portal screen shows it |
| Manager | Only "Waiting for HR". **Must not** see who reported or the date |
| HR User without the role | No new sight. **Must not** see a reporter line or a button |
| **Negative cases** | HR of company X sees nothing of Y; HR of a switched-off company sees nothing; a manager never sees a reporter name |

### 15.4 Decision automation

**The system decides nothing.** A named HR person decides, types the date and ticks. The employee is told only by the existing 089 line while a report is open; once Left their login is off (per 01c), so they cannot sign in to dispute. **They contest through HR and the employer's own process, which this product cannot enforce.** The checks that come before the press (AC-35, 38 to 40) are the safeguard 01c SEC-5 asked for.

### 15.5 Retention and deletion

Nothing new has its own clock. The note goes with the Employee record when it is deleted (inferred). **`relieving_date` starts the retention clock for the person's documents** (`employee_document_retention.py:95, 117, 217`, proven read of those lines): marking Left sets it to the last day worked, which can be earlier than the day HR pressed. Counsel's answer on how long to keep those documents is not respecified. A Left person with no date would be counted but never expire (`:15`): the call always sets the date.

### 15.6 ⚠ Open compliance questions

| Question | Who decides | What it blocks |
|---|---|---|
| Does counsel accept that the product records the claim "notices were sent" but cannot check the letters? (01c residual risk, "not yet" accepted) | Surbhi with counsel | switch-on at a tenant, not the build |
| Desk can set Left with no tick or note (accepted by her 22 Dec) and counsel asked the prompt on every case | Surbhi (accepted) | nothing |
| Item 10 "before any pay deduction or exit step": the product checks for waiting requests but does not hold HR until a dispute window passes | Surbhi with counsel | switch-on only |
| Retention clock now starts at the last day worked | Surbhi with counsel | nothing now |

### 15.7 AI features

None. Nothing probabilistic, no scoring. Prohibited items (AI-set ratings, passive monitoring, surveillance dressed as transparency): **none required**.

---

## 16. Traceability

### 16.1 Her decisions (brief end, 01b end, 01c section 9)

| Source | Line | Story | ACs | Status |
|---|---|---|---|---|
| Brief / decision | Manager's press sends a report to HR, reusing 089; HR marks left directly | US-2, US-5 | AC-8 to 14, AC-30 | covered |
| Decision | Only the leaver-confirmer setting gets the button (Q1) | US-3, US-7 | AC-15, 59, 62, 63 | covered |
| Decision | Store name off HR's phone rows | US-3 | AC-19, AC-7 | covered |
| Decision | 31-day refusal says ask HR; split from "before joining" | US-2 | AC-11, 12 | covered |
| Decision | Manager's date starts empty and required | US-2 | AC-8, 9 | covered |
| Decision | No Undo button; success message explains Desk | US-4 | AC-26 | covered |
| Decision | Note of who ticked and when, before the save (SEC-6 over OPS-6) | US-6 | AC-48 to 52 | covered |
| Decision (Q2) | Sheet says "Anil can no longer sign in, and phone check-in stops." | US-4 | AC-22 | covered |
| Decision (Q3) | Desk left as is | — | none (accepted gap, 15.6) | **decision recorded, no AC by design** |
| Decision | Last working day = last day worked | US-5 | AC-37 to 39 | covered |
| Decision | PRIV-4 wording | US-4 | AC-28 | covered |
| Decision | One "Absence Follow-up" tick covers 194 and 197 | US-8 | AC-30 (off), AC-66 | covered |
| Brief | Hold salary | — | — | **dropped** (counsel A; her 21 Dec decision) |
| Brief | No bulk, no auto-left, no reason box | US-5 | AC-64 (no new bulk call), section 10 | covered by footprint |
| Counsel B | HR confirms every case, tick, log user and time | US-5, US-6 | AC-36, AC-48 | covered |

### 16.2 Prototype screens (`prototype-v1/index.html`; screens per `01b` section 2)

| Screen | Story | ACs | Status |
|---|---|---|---|
| S1 rows with compact button | US-1, 3 | AC-1 to 3, 15, 19 | covered |
| S2 existing form | US-2 | AC-8 to 10 | covered |
| S3 "Waiting for HR" | US-1 | AC-4, 5 | covered |
| S4 refusal over 31 days | US-2 | AC-11 | covered |
| S5 "Mark Anil Kumar as left?" sheet | US-4 | AC-22 to 25 | covered |
| S6 reported row and sheet | US-3, 4 | AC-16, 23 | covered |
| S7 saving, refused, success | US-4 | AC-25 to 28 | covered |
| S8 both lists, See all, person leaves | US-1, 3, 4 | AC-3, 26 | covered |
| S9 setting help text | US-8 | AC-66 | covered |

I did not open the prototype in a browser; screens are read from `01b` text. **Not checked.** Screen-reader order and 200% text: **gap, not checked** (01b says so).

### 16.3 Security (01c)

| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 | US-5, 7 | AC-30, 59, 60, 61 | covered |
| SEC-2 | US-5 | AC-31 | covered |
| SEC-3 | US-5 | AC-32 to 34 | covered |
| SEC-4 | US-5 | AC-35 | covered |
| SEC-5 | US-5 | AC-36 to 40 | covered |
| SEC-6 | US-6 | AC-49 to 52 | covered |
| SEC-7 | US-5 | AC-47 | covered |
| SEC-8 | US-6 | AC-53 to 55 | covered |
| PRIV-1 | US-6 | AC-48 | covered |
| PRIV-2 | US-1, 3 | AC-4, 16, 17 | covered |
| PRIV-3 | US-4, 5, 6 | AC-27, 41, 56 | covered |
| PRIV-4 | US-4 | AC-28 | covered |

### 16.4 DevOps (07)

| ID | Story | ACs | Status |
|---|---|---|---|
| OPS-1 | US-8 | AC-65 | covered |
| OPS-2 | US-8 | AC-68 | covered (engineer reads ERPNext) |
| OPS-3 | US-5 | AC-45 | covered |
| OPS-4 | US-8 | AC-64 | covered |
| OPS-5 | US-6 | AC-56, 57 | covered |
| OPS-6 | US-6 | **replaced by SEC-6** (07's own correction; AC-48 to 52) | covered |
| OPS-7 | US-5 | AC-47 | covered |
| OPS-8 | US-4 | AC-25 | covered |
| OPS-9 | US-8 | AC-67 | covered |

### 16.5 Persona scenarios (brief section 4; hold-salary rows dropped with the hold)

| # | Scenario (brief wording) | Heading | Where | AC | Status |
|---|---|---|---|---|---|
| PS-1 | Marked Left, salary slip open for the month; wrong date moves pay | Cross-functional | brief: "HR types the date; sheet shows it back before saving" | AC-45, AC-26 (date echoed after), field shows the typed date. A separate echo line **before** saving is not in the approved sheet: N3 | covered in part, **her call on the echo** |
| PS-2 | Leaver was someone's manager | Cross-functional | engineer to check | AC-41 | covered; ERPNext half **not checked** (OPS-2) |
| PS-3 | Marked Left, then they turn up | Cross-functional | warn + Desk route | AC-22, AC-26 | covered; "ticket for restore" is outside this slice |
| PS-4 | Relieving date in the past | Cross-functional | retention, data review | AC-37, 45; 15.5 | covered |
| PS-5 | Unknown device id after Left looks like absence | Cross-functional | brief: out, not checked | none | **left out by the brief's own verdict; her decision on record** |
| PS-6 | Manager presses Left? for ten people | Usage bias | one per person, limit 10 an hour | AC-14 | covered by the existing test |
| PS-7 | HR with 26 names, one sheet each | Usage bias | accept, bulk is out | AC-64, section 10 | covered |
| PS-8 | Phone only, Hindi-first, shared handset | Usage bias | sheet fits 360 px; Hindi after native check | AC-7, AC-29 | covered; **Hindi out** (her design: English only) |
| PS-9 | Manager date older than 31 days | Usage bias | the refusal is the product | AC-10, 11 | covered |
| PS-10 | Manager "marks left" to clear their list | Psychology | row stays | AC-4 | covered |
| PS-11 | Employee fears "left" is a verdict | Psychology | existing 089 line | AC-61, section 12 | covered (existing, unchanged) |
| PS-12 | HR feels blamed for a long pile | Psychology | no ageing, no red | AC-21 | covered |
| PS-13 | Wrongly treating absence as quitting | Psychology | counsel B | AC-36, 48; 15.6 | covered; legal Q open for switch-on |
| PS-14 (mine) | HR reported it and now confirms it | Cross-functional | raiser cannot approve | AC-33, 34 | covered |
| PS-15 (mine) | Person came back this morning | Cross-functional | list stops at yesterday | AC-38 | covered |
| PS-16 (mine) | Leave or fix request pending after the date | Cross-functional | counsel item 10 | AC-40 | covered |
| PS-17 (mine) | Box turned off or role removed between load and press | Cross-functional | server decides | AC-30, 62 | covered |
| PS-18 (mine) | HR who is also a manager | Persona bias | HR view wins | AC-20 | covered |
| PS-19 (mine) | HR User sees the list but cannot act | Usage bias | her Q1 | AC-15, 17 | covered |

**Untraced items: none.** Items with no AC by design: Q3 (Desk left as is) and PS-5, both with her decision on record. Partly covered, needing her word: PS-1 echo (N3).

---

## 17. Open questions and notes for her

**Open questions that block day one of the build: none.** The notes below do not stop the engineer's impact analysis; each has a default.

| # | Note | Owner | My recommendation | Blocks |
|---|---|---|---|---|
| N1 | AC-10 removes `min` on the manager's date. Her decision 2 (ask HR) can only show if the picker allows an older date | Surbhi | Remove `min` | nothing; the AC-10 and AC-11 pair |
| N2 | The reporter line goes to confirmers only, not to every HR | Surbhi | Confirmers only: the smaller visibility change, and Q1's spirit | AC-16, 17 |
| N3 | The sheet has two sentences about the phone (01b: "Anil's phone check-in stops."; Q2 adds "Anil can no longer sign in, and phone check-in stops."). AC-22 merges them into one. Also, brief PS-1 says "sheet shows the date back before saving"; the approved sheet only has the field and the success echo | Surbhi | Keep the merged sentence; no extra echo line | wording only |
| N4 | The manager form's hint says "The last day Anil worked, **or will work**". For an absent person and counsel's "last day actually worked" the "or will work" is misleading. Not in her decisions | Surbhi | Leave as is (shared with the Scorecard entry) | nothing |
| N5 | D3 (empty date) is for both entry points: one shared form | Surbhi | Accept | nothing |
| N6 | 01c residual risk "HR ticks without sending the notices" is **not yet accepted** | Surbhi with counsel | Accept the claim is recorded, not checked | switch-on |

---

## 18. Assumptions

- `[ASSUMPTION]` A1. ERPNext disables the login, and refuses Left while people report to the person, as 01c reads it from the pinned source; I did not re-read it.
- `[ASSUMPTION]` A2. The `Comment` method `add_comment("Info", text)` writes the owner and `creation` as PRIV-1 says (per 01c, not read by me).
- `[ASSUMPTION]` A3. `create_custom_fields` updates an existing field's description on migrate. If not, the help text (AC-66) needs one extra line in `after_migrate`, still no new field.
- `[ASSUMPTION]` A4. Approved leave after the date counts as a blocker (AC-40).
- `[ASSUMPTION]` A5. Slice 194 is on `origin/dev` with its tile, switch and tests as read here (HEAD a44a843a). I did not check `main`.
- `[ASSUMPTION]` A6. The prototype matches 01b's text (not opened in a browser).

---

## 19. Subtract pass

Read once more asking only "what can I delete and still meet the requirement?". **Deleted from my first draft:** a "decline" button on the tile (HR already closes the ToDo in Desk); a rate limit on the HR call; a second reporter field (name only, no email); a stored "marked from tile" flag; a change-history reader; a separate AC per refusal sentence beyond the ones that need their own test; a Hindi AC; a per-phone-width table. **Kept though tempting to cut:** the AC-41 count check (the server's own refusal may name people); the AC-45 "nothing recalculates" test (a past date is the point of the slice). **Not removed:** nothing needed removing from the approved stories. **Merged:** AC-22's two phone sentences into one (N3).

---

## 20. Definition of Ready check

| Box | Result |
|---|---|
| Brief: one user, one outcome, job in her words, approved | Pass (21 Dec) |
| Competitive analysis, Kano, persona enhancements, WOW moment | **Not in the brief addendum I read** (`01d` is an addendum to 194's brief). Parent brief is 194's. Not re-opened here |
| Flowchart in the brief | Pass (brief section 6); mine in section 3 |
| Prototype reviewed, feedback logged | Pass (her decision at end of 01b, 21 Dec). Logging in `ux-learnings.md`: **not checked** |
| States designed | Pass for the tile, form, sheet, saving, refused, success (01b section 6). 200% text **not checked** |
| 01c with SEC and PRIV | Pass (8 SEC, 4 PRIV) |
| 07 with OPS | Pass (9 OPS and 2 corrections) |
| Gap analysis from source | Pass, with ERPNext **not read** (said plainly) |
| Epic, stories, INVEST, sized, must-not | Pass (8 stories, 25 points) |
| Every story has ACs with an oracle | Pass (68 ACs) |
| Traceability complete | Pass; Q3 and PS-5 are decisions, PS-1 partial (N3) |
| Permission matrix with negatives | Pass (section 7) |
| State diagram | Pass (section 3 and 6; every guard maps to AC-30 to 47) |
| Edge cases | Pass (section 10) |
| NFRs specific | Pass (section 11) |
| Migration stated | Pass: nothing (section 14) |
| Compliance sub-analysis | Pass (section 15) |
| Compliance questions have an owner | Pass (15.6) |
| No prohibited capability | Pass |
| Open questions do not block day one | Pass (section 17) |

**Verdict: PASS.** Two things to watch that are not checklist items: the engineer must read ERPNext's Employee code before the strategy gate (OPS-2, AC-68), and AC-65 (timing) is a fail-the-slice number.

## Her decisions on the notes, 22 Dec 2026

Her words: "yes to all three, go with your recommendations".
- **N1:** remove `min` from the 089 date picker (AC-10). The server still refuses dates over 31 days old, with the "ask HR" sentence. The change also shows wherever else that form opens.
- **N2:** HR's reporter line ("Reported by …") shows only to leaver confirmers.
- **N3:** the two phone sentences merge into one: "Anil can no longer sign in, and phone check-in stops." No separate date echo.
