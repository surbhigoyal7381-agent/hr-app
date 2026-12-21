# 191 Acting for a report: impact analysis and strategy

**Date:** 21 Dec 2026. **Author:** hrms-fullstack-engineer. **Ticket:** ALV-745. **Risk tier:** 1 (a stored claim on a record that decides pay). **Status:** for Surbhi's strategy gate. **No code written.**

**Labels used:** *proven* = I read it in code or ran a command this session. *inferred* = I reasoned from what I read. *not checked* = I did not look.

## 0. Where I worked

- Worktree `/Users/mac/hr-app/.claude/worktrees/191-acting-for-a-report`, branch `slice/191-acting-for-a-report`, HEAD `5cd0a5e7` (proven: `git log`). Rebased onto `origin/dev` `45d413dc`.
- Frappe in `hrlocal-bench` is `988e54f` (proven). Code read only. No site opened, no test run, nothing timed.

### What came in on the rebase (proven: `git log HEAD..origin/dev`, `git diff --name-only`)

99 commits, nearly all slice 189 (joiner hand-over, ALV-733) plus ALV-743 and slice 188 test work. 77 files. Not mine, I read the file list only, not every diff body.

| Of the files this slice will touch | Did it change on `origin/dev` since my base `fec82d63`? |
|---|---|
| `hooks.py` | **Yes**, +15 lines (slice 189 clocks and hooks). Not in the Attendance Request block. I will re-read the block before editing |
| `public/js/ess/portal.js` | **Yes**, +343 lines (slice 189 and ALV-743). Line numbers in the spec have moved (for example `trSubmit` is now near 20757, not 20451). I re-found every function by name |
| `public/css/ess/panels.css` | **Yes**, +15 lines |
| `attendance_correction.py`, `held_team.py`, `grooming.py`, `attendance_proof.py` | **No** (proven: `git diff --stat fec82d63 origin/dev` on those paths shows none) |

- One conflict on the rebase: `.claude/context/ux-learnings.md`. Both sides had appended table rows. I kept both and added a one-line commit `dd442bd8` to remove a blank line the merge left in the table. That commit is a docs fix, mine.
- Her message of 21 Dec ("keep today's wording for the several-days message") is already on this branch as `5cd0a5e7`. **I do not plan any change to that toast.**

### Parallel-work check (`.claude/context/parallel-work.md`)

| Check | Result |
|---|---|
| Work board `/Users/mac/hr-app/.claude/work-in-progress.md` | Exists. No row names `attendance_correction.py`, `held_team.py` or the Whole team forms (proven: I read the 188 rows and grepped for 189-199). **The board is old and said to be incomplete** (its own header), so absence is weak evidence |
| Other live worktrees | 162 listed. 188, 189, 190, 192 exist. Diffs against `origin/dev` for 188, 190, 192 touch none of our files (proven for those three; `alvoraa_goals/hooks.py` is a different app). **189's worktree was not diffed** (its work is already on `origin/dev`, above) |
| Hot files | `hooks.py` (two lines added in one block), `portal.js` (shared and large). Edit by function name, stage by path, rebase before each commit |
| Plan | Sequence, not split. I rebase on `origin/dev` before each commit and name anything that arrives |

## 1. Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes** | `attendance_correction.py`, `held_team.py`, `hooks.py`, `portal.js`, `panels.css`, one new test file, one new DOM test |
| `hrms` | Reads only | Attendance Request DocType is not edited. Two Custom Fields from `alvoraa_portal` (proven pattern: `install_review_fields`, attendance_correction.py 181) |
| `erpnext` | Reads only | `Employee.user_id`, `reports_to`, `status` |
| `frappe` | Reads only | `User.enabled`; insert order and Link-field rules (below) |
| `alvoraa_goals`, `alvox_compensation` | No | Not read, not written |

**HRMS domains:** attendance (the request), payroll (an approved request changes the day that pay reads; **no pay logic added**), org structure (`reports_to` decides who may act). Leave, appraisal, goals, compensation, loans: untouched.

### Every caller of `raise_for_report` (proven by `grep -rn`, non-test and test)

**Production callers: 6 call sites in 4 files.**

| # | Where | How it calls |
|---|---|---|
| 1 | `held_team.py:307` (`_file_one`, inside `send_held`) | Python call, no `bulk_row()` wrapper |
| 2 | `held_team.py:504` (`_file_bulk_row`, inside `send_bulk`) | Python call inside `ac.bulk_row()` |
| 3 | `portal.js:8173` (`acSubmit`, the `acForm` day form) | HTTP POST |
| 4 | `portal.js:7258` (`acPfSend`, the missing-scan form `acHeldForm`/`pfx`) | HTTP POST |
| 5 | `portal.js:20757` (`trSubmit`, the Whole team row form `trAskForm`) | HTTP POST |
| 6 | the function itself is whitelisted, so any other POST client reaches it | proven: `@frappe.whitelist(methods=["POST"])` line 2866 |

Other hits are comments or docstrings (`punch_fix.py:698`, `attendance_correction.py` comments, `held_team.py` docstring, `portal.js` comments). **That is five real doors, as the security review said.**

**Callers in tests: 12 files, 49 calls** (proven: `grep -c`): `test_attendance_correction.py` 14, `test_held_team_086.py` 7, `test_bulk_fix_096.py` 5, `test_bulk_fix_096_edges.py` 5, `test_held_team_086_proof.py` 4, `test_punch_fix_087.py` 3, `test_attendance_proof_103_c.py` 2, `test_bulk_fix_096_qa.py` 2, `test_held_day_085.py` 2, `test_levels_177_qa.py` 2, `test_punch_fix_release2_qa.py` 2, `test_security_alv411_412.py` 1.

**Which of the twelve file for a report with no login.** I read how each builds its people. This is **inferred from fixtures, not run.** The real answer comes from running all twelve once the rule exists.

| File | How its report is built | Files for a no-login report? |
|---|---|---|
| `test_held_day_085.py` | `_employee("Worker")`: `user` defaults to None, no `user_id` (line 112-120) | **Yes (proven by reading)** |
| `test_held_team_086.py` | `h._employee(first)` with no user (line 72). Some classes then set a login (lines 445-449, 511-515, 562) | **Yes for the base cases** (proven for line 72; per-test not traced) |
| `test_held_team_086_proof.py` | Person `a` has no login (line 155 asserts it). `b` gets a login that may be disabled (line 154) | **Yes** (proven by reading) |
| `test_bulk_fix_096.py`, `_edges.py`, `_qa.py` | Build on `HeldTeamCase` from 086 | **Yes, inferred** (inherit the 086 people) |
| `test_security_alv411_412.py` | Uses `test_held_day_085` as `hd` | **Probably, inferred** |
| `test_punch_fix_087.py` | `setUp` links a login to the worker (line 83) | Worker: no. Other people it builds: **not checked** |
| `test_attendance_proof_103_c.py` | Builds on 087's base | **Not checked** |
| `test_punch_fix_release2_qa.py` | Sets a login (line 88) | Probably no, **not checked** |
| `test_levels_177_qa.py` | `LevelCase` from `test_levels_177.py`, which I did not open | **Not checked** |
| `test_attendance_correction.py` | `person()` always creates an enabled User and sets `user_id` (line 257) | **No (proven)** |

**Plan for these:** run all twelve **before** I change anything and write the pass count down. After the rule exists, run them again. For each failure that is only "has no login and sent no tick", I change the **fixture** (give that person a login, or pass `told_in_person=1`), never an assertion. I list every file changed for her. That is what the spec expected (OQ-6).

## 2. Personas

| Persona | What changes |
|---|---|
| **Line manager** (acts) | A new line on three forms, and for a report with no login a never-pre-ticked box. A new refusal if they do not tick. The several-people sends refuse a no-login row and send the rest. Buttons right-aligned on those three forms only |
| **HR Manager** | Two labelled facts on a request they already decide ("Raised by", "Told in person"), and a Desk list filter on the manager. Old requests show nothing new |
| **Employee with a login** | No new screen. Their request now carries "Not needed". Their own lists drop the two columns |
| **Employee with no login** | Sees nothing. The only message to them is the one the manager says aloud |
| **CXO** | No change |

## 3. The proposed approach

### Rung on the ladder

**Customisation** (rung 4 of 6): two Custom Fields, two small hooks, small edits to three existing forms and one HR row. **Rejected cheaper rungs:**

- *Already there*: the `explanation` sentence "Raised by X ..." exists but is text. HR cannot filter it and a year later it reads as whatever the sentence said (G2 in the spec).
- *Configuration*: no setting can store a per-request fact.
- *Derive from `owner` at read time*: answers differently next year if the person's role changes. Same reason `alvoraa_decided_as` is stored (attendance_correction.py 214-221, proven).

**Not built:** new page, new DocType, new job, new setting, new notice, rate limit, cache, backfill.

### 3.1 The two fields: type and place (Attendance Request real fields read first)

Real standard fields (proven from `attendance_request.json`): `employee`, `employee_name`, `department`, `company`, `from_date`, `to_date`, `half_day`, `half_day_date`, `reason`, `explanation`, `amended_from`, `shift`, `include_holidays`. `track_changes` = 1, submittable. Our Custom Fields already sit after `explanation` (Review section) in a chain ending at `alvoraa_decided_as`, then the eight approval-level fields (`attendance_levels.field_defs`, first one also `insert_after: alvoraa_decided_as`).

| Field | Type | Detail |
|---|---|---|
| `alvoraa_raised_by_manager` | **Link to Employee** | `read_only`, `no_copy`, `in_standard_filter` (OQ-3, her yes), **`ignore_user_permissions` 1** (see 3.1a). `insert_after: alvoraa_decided_as` |
| `alvoraa_told_in_person` | **Select**: empty, "Told in person", "Not needed" | `read_only`, `no_copy`, `depends_on: eval:doc.alvoraa_raised_by_manager`, no default. `insert_after: alvoraa_raised_by_manager`. **Select, not Check**, because an unticked Check reads on the Desk form as "not told", the state the design removed |

Added to the existing `create_custom_fields` call in `install_review_fields` (which `after_migrate` and `after_install` both run; proven hooks.py 962-967). Names are the spec's proposals. I grepped: neither exists anywhere in code yet.

**Desk layout:** both fields sit with the Review section. The levels fields also say `insert_after: alvoraa_decided_as`, so the order between the two groups is not fixed by the code. Cosmetic. I will look at it on the bench before handing off. *not checked.*

#### 3.1a A catch the spec did not name: Link fields obey User Permissions

**Proven:** `frappe/permissions.py` lines 418-428 loop over the document's Link fields and skip only those with `ignore_user_permissions`. **Inferred:** the manager holds User Permissions for Employee (one per report, `manager_scope`), and her own Employee id is not among them, so a Link to Employee holding her own id could make the insert refuse. And a report who holds a User Permission on themselves could stop seeing their own request, because it links to Meena. **Fix:** set `ignore_user_permissions: 1` on the field. Safe because the field is server-written and read-only, and the request's own visibility is still decided by the existing row rules. **Not proven on a running site.** Test: manager inserts as herself, and the report reads and lists their own request.

### 3.2 "Has a login": one meaning

Her rule (20 Dec): no `user_id`, or the User is disabled. I also treat a `user_id` that points at no User as no login (fail closed).

- `grooming._subject_user(employee)` (grooming.py 865-870, proven) is the same rule for one person: returns the login only if Employee is Active, has `user_id`, and the User is enabled. A missing User gives None. **So its answer is already right for one person.** Importing it from `attendance_correction` is clean: `attendance_correction` already imports `from alvoraa_portal.grooming import month_lines` (line 52, proven).
- **Problem:** `team_days` must flag a whole page, and the spec asks for at most 2 reads for the page (AC-21). Calling a one-person function in a loop is N+1.
- **Proposal:** one small function in `attendance_correction.py`, `without_login(names)`: one Employee read (`user_id`) and one User read (`enabled`) for the whole list. Used by all three callers (`raise_for_report` with one name, `month`, `team_days`). It does not check Active, because every caller has already limited itself to Active direct reports. **One test pins it against `grooming._subject_user` for the same people**, so the two cannot drift. This is one function with three real callers, not a speculative helper. It is not a second rule, it is the batch form of the one rule.

### 3.3 The server write at creation

Inside `raise_for_report`, the one function that inserts a manager's request (proven: the other two inserts of this DocType are the employee's own, `attendance_correction.py` 1394, `punch_fix.py` 809 and 1649 per the spec; I did not re-open them).

1. New last parameter `told_in_person=0` on the whitelisted function. The two several-people sends never pass it, so they are refused for a no-login row without any change to their call.
2. After the ALV-418 written-reason check (today's order of sentences stays; the new check is last), compute `login = not without_login([subject.name])`.
3. No login and `cint(told_in_person) != 1`: `frappe.throw(S3)` (or S4, below). Nothing stored. Has a login: store "Not needed" whatever was sent. No login and ticked: "Told in person".
4. Set both fields on the `doc` before `doc.insert()`. The manager id comes from `me_now.name` (the session's Employee, `_employee_for`), never from a parameter.
5. The existing `with portal_filing(): doc.insert()` stays. No `ignore_permissions` added.

**Protection against forging (SEC-4):** one `before_insert` hook, `stamp_acting_fields`. It clears both fields **unless `frappe.flags.alvoraa_portal_filing` is set**, which only `raise_for_report` sets, and only around its own insert (proven: the sole `portal_filing()` use is line 3021; `punch_fix.py:700` only reads the flag). So REST, Desk, Data Import, amend and duplicate all arrive empty, and the manager path keeps what it set. Insert order **proven**: `before_insert` (document.py 480) runs before `run_before_save_methods` (486). I reuse the existing flag instead of adding a new one.

**One difference from the proof-stamp pattern, on purpose:** `stamp_proof_required` computes its value inside the hook. Here the value depends on the manager's session and the tick, which only `raise_for_report` knows, so the function sets it and the hook only clears when the door is not the portal's.

### 3.4 Refusing later edits (SEC-5)

`guard_acting_fields` on `validate`, **added last** in the existing list (after `guard_proof_fields`, hooks.py ~330). Copy of `guard_proof_fields` (proven shape): return on a new doc; compare against `get_doc_before_save()`; any change to either field calls `access.refuse(sentence, "SEC-2", "Attendance Request save", REQUEST, doc.name)` and writes one log line with doctype and name only. It refuses a **change**, not a save, so a stale form that carries the same values still saves (AC-35). System Manager is not exempt. HR's approve, decline and cancel do not change the fields (AC-36). `track_changes` is 1, so a legitimate-looking later edit would also leave a Version row; the guard stops it first.

A submitted document: Frappe itself refuses changes to non-`allow_on_submit` fields. **Inferred, not read this session.** A test (PUT on an approved request) proves it. No `db_set` of these fields anywhere; a static test (AC-34) pins that.

### 3.5 The inline refusal on `trAskForm`

Proven today: `trSubmit` catches and shows only `toast(trErr(e), "err")` (portal.js ~20780). `acForm` writes the refusal into `#ac-refusal` and keeps the typed text.

Plan: add one `<p id="tr-refusal" role="alert" hidden>` to `trAskForm` above its buttons. In `trSubmit`'s catch, write the server message into it and also toast, as `acForm` does. Only the S3 refusal is shown inside the form (design v2). The two client checks "choose a reason" and "write a reason" stay toast-only, as today. Typed text stays because nothing re-renders the form on failure (proven: `trState.open` is only cleared on success).

**The words:** the server's S3 already ends "Nothing was sent." `acForm`'s catch adds the prefix "Nothing was sent." before every server message (portal.js ~8190), which would say it twice. Plan: build S3 exactly as the spec wrote it and have `acForm` skip its prefix when the message already says so. One small condition, no change to the other refusals. This keeps her agreed words.

### 3.6 The bulk-send sentence (S4)

Both sends turn any thrown sentence into "Not sent. " + the sentence (proven: `held_team.py` ~222 and ~455 use `_refusal_of(e)`), and carry on with the other rows. So the rule needs no change in them. They only need a different sentence (S4: "open {First}'s own day, tick that you told them, and send it from there").

- `send_bulk` already wraps each row in `ac.bulk_row()`, which sets `frappe.flags.alvoraa_bulk_row`. `send_held` does not.
- **Plan:** wrap `send_held`'s call to `raise_for_report` in the same `with ac.bulk_row():`, and in `raise_for_report` pick S4 when that flag is on, else S3.
- **Proven safe:** `alvoraa_bulk_row` is read in one place only (attendance_correction.py 2981), inside `if not held and (...)`. A held-day row has `held` set, so it skips that block. **Inferred**, from the spec's assumption: every `send_held` row carries a missing time, so it is always `held`. I confirm this when I build, and a test asserts a held row through `send_held` behaves as before.
- The flag's name says "bulk"; a held several-people send is one. Accepted; not renamed.

### 3.7 What the server tells the browser (needs_tick, asker_name)

- `month()`: where `can_request` is true and the subject is not the caller, add `needs_tick = bool(without_login([me.name]))` and the caller's `employee_name`. Absent otherwise (own month, skip-level, not a report). **2 reads** only for a direct manager viewing a report.
- `team_days()`: after the page slice (`page = out[begin:begin+size]`, attendance_correction.py ~2838), one `without_login(...)` call for the distinct `can_raise` employees **on the page**: 2 reads for the page whatever its size. `needs_tick` is set only on rows with `can_raise`.
- Never cached: not in `frappe.cache`, not in a template, no new header (OPS-11). `@frappe.whitelist` endpoints here are not cached by Frappe or nginx (nginx has no `proxy_cache`, per DevOps §2, not re-read).
- The `asker_name` key: the page may already hold the manager's name. I check `acState` and `trState` before adding a key (the spec marked this UNVERIFIED). If it is there, no new key.

### 3.8 HR reads it, and who else

- Plan: **do not add the two columns to `request_fields()`** (which every list uses, including the employee's own). Add a small `acting_columns()` read behind `has_column`, like `attendance_proof.proof_columns()` (proven), used by `to_review` only. `to_review` builds `acting = {by: <manager name>, told: ...}` from the raw rows **before** `_shape`, with one `get_all` on Employee for the page's manager ids (AC-28), and `_shape` pops the two columns as a second lock.
- **This departs from the letter of SEC-7** ("add them to `request_fields()` behind `has_column`"), and it meets its purpose (a deploy that skips migrate shows "not recorded", not a blank queue) with less reach: no screen except HR's queue ever reads the columns. **Needs her yes (Decision 2).**
- The spec also contradicts itself on whether the raising manager sees the fields: section 5 says yes, "in the month they already see"; section 4 and AC-26 to AC-28 give them to HR's queue only. **I plan HR queue and Desk form only** (Decision 1).
- `apRowHtml` (portal.js 8565): one line in the `k === "att"` branch, next to `acHeldHrLines`, using the neutral words S7a-c (no "she/her").
- Desk: the fields show on the form for free; the manager field is a standard filter (OQ-3, yes).

### 3.9 The forms

| Form | Change |
|---|---|
| `acForm` | Replace the existing help sentence with line S1; add the box when `needs_tick`; send `told_in_person`; skip the "Nothing was sent." prefix when the server already said it. Success toast S5 or S6 |
| `acHeldForm`/`pfx` | Same line and box above "Send to HR for {first}"; `told_in_person` in `body` of `acPfSend`; refusal into the existing `pfx-refusal` box (proven present) |
| `trAskForm`/`trSubmit` | Line and box, new `tr-refusal` element (3.5); one-day toasts S5/S6; **several-days toast stays "Sent to HR. {n} days, one request. HR will decide once." (her 21 Dec)** |
| Buttons | A new modifier on `.ac-acts` for the three manager forms only. `.ac-acts` is also used by the employee's "Raise again" and "Withdraw" (portal.js 8235, 8238, proven), so the shared class is not changed |
| Box | Native `<input type=checkbox>` with a visible `<label>`; never pre-ticked (every open builds fresh HTML); "Required" in words; 44 px row, 24 px box, 16 px text on a phone (prototype v2 numbers) |
| Several-days line S1m | Shown when the "Last day" box makes a run. How `bkLastBox` signals a change: **not read yet**, I read it when I build |

All new strings go through `drT()` in the browser and `_()` on the server. No new file, image, icon or stylesheet. New JS target under 1 KB gzipped (OPS-8), measured before and after.

## 4. Impact on the seven non-functional dimensions

| Dimension | Verdict | Why (label) |
|---|---|---|
| **Performance** | **Neutral, slightly worse by a bounded amount** | `raise_for_report`: +2 reads. `month`: +2 for a direct manager only. `team_days`: +2 for the whole page (not per row). `to_review`: +1 for the page. No new job or cache. **Estimates, not measured.** Test engineer times `team_days` and `to_review` at 250 employees (budget p95 manager view 1.5 s, whitelisted call 500 ms). A query-count test pins "same reads for 5 rows and 50 rows" |
| **Security** | **Improves** | Server-written stamp, nobody edits it, reach unchanged. Two sharp edges closed: forging on REST (SEC-4) and a Link field that would otherwise be refused or hidden by User Permissions (3.1a). One new risk accepted: a false tick (software cannot check it) |
| **Reliability** | **Neutral** | Same single insert, savepoints and person lock as today. A deploy that skips migrate still reads (guarded by `has_column`). Edge: login disabled between page load and Send gives the S3 refusal with the box hidden; reload fixes it (accepted by her, OQ-5) |
| **Scalability** | **Neutral** | Reads are per page, not per row. No loop over employees. Mass filing is bounded by the existing one-open-request-per-person-per-day rule and the several-people cap of 50 and 20 |
| **Maintainability** | **Neutral to slightly better** | One batch function for "has a login", pinned to the grooming rule by a test. Two hooks copy an existing pattern. Cost: `portal.js` and `hooks.py` are hot files, and S3/S4/S5/S6 wording lives in two places (server builds S3 and S4, browser builds the rest) |
| **Data integrity** | **Improves** | Who raised it and what they claimed become fields, set once, frozen. No backfill (old rows empty). Rollback leaves two unused empty columns |
| **Compliance / privacy** | **Improves, with two named gaps** | Nothing new reaches a log, notice, export or prompt. The claim is worded as a claim, never consent. **Gaps:** retention of the request row has no end date and counsel has not ruled (her interim acceptance, Q3); the tick wording was not shown to counsel (her choice) |

## 5. How each SEC, PRIV and OPS item is met (or not adopted)

| Item | How | Test (names the AC) |
|---|---|---|
| **SEC-1** reach = Active direct reports | Keep `_reports_to(me_now.name, deep=False)` as is (proven line ~2945). **`access.employee_in_scope` is not used** (OPS-4/OPS-17 said to; 01c and the spec supersede them; it answers "nobody" for a plain manager, per 01c, access.py ~314, which I did not re-read) | AC-37 to AC-42, break-and-restore |
| **SEC-2** field set from the session only | `me_now.name`; no parameter | AC-1, AC-4, AC-5 |
| **SEC-3** server judges no-login and tick | 3.3 | AC-6 to AC-9, six cases plus a dangling `user_id` |
| **SEC-4** stamped at insert | `stamp_acting_fields` (before_insert) | AC-31, AC-33 |
| **SEC-5** no edits after insert | `guard_acting_fields` (validate, last) | AC-32, AC-34, AC-35, AC-36 |
| **SEC-6** existing refusals and order | New check placed last | AC-10, AC-41, the 12 files above |
| **SEC-7** columns read behind `has_column` | `acting_columns()` for `to_review` only (**departure, Decision 2**) | AC-44, AC-45 |
| **SEC-8** no new door, no `ignore_permissions`, no rate limit | None added. `NoQuietBypass` test stays green | AC-53 |
| **PRIV-1** one boolean | `needs_tick` is a plain boolean, only for direct reports, one shape for "no `user_id`" and "disabled" | AC-17, AC-49 |
| **PRIV-2** words | S1-S7 as in the spec, banned-word test | AC-12, AC-15, AC-30 |
| **PRIV-3** no backfill | Nothing writes old rows | AC-43 |
| **PRIV-4** nothing personal leaves the record | No new log line carries either value or the reason; the one new log is the SEC-2 refusal (doctype and name only) | AC-50, AC-51 |
| **PRIV-5** visibility = the request's | No new list or column. `scope_has_permission` unchanged | AC-52 |
| **OPS-1** no new container, DocType | Confirmed | none |
| **OPS-2** audit as a stored field | The two fields. **Second half (a bell to the report) not adopted: her 21 Dec OQ-8** | AC-1, AC-2 |
| **OPS-3** a claim, not consent | S2, S7b | AC-30 |
| **OPS-4 / OPS-17** reach via `employee_in_scope` | **Superseded by SEC-1** (above). The tick enforcement half of OPS-17 is met by 3.3 on all five doors | AC-7, AC-14, AC-23, AC-24 |
| **OPS-5, OPS-15, OPS-16** rate limit and its message | **Not adopted: her 21 Dec Q2** | AC-53 |
| **OPS-6 / OPS-8** page weight | Under 1 KB gzipped added, measured | named manual check |
| **OPS-7 / OPS-13 / OPS-20** retention list, no new store, rollback | No retention engine exists (A6), so there is no list to add to. **Her interim acceptance, Q3.** Rollback: redeploy previous image tag with migrations off; two empty columns stay | AC-46 untested control |
| **OPS-9** no media | None added | grep |
| **OPS-10** caching, version | **Proven:** `hrms-employee.html` line 85 loads `portal.js?v={{ asset_version }}`, so managers get the new JS on the next load. I still check `assets.json` in the image before saying it landed | named manual check |
| **OPS-11** login answer fresh | 3.7 | AC-49 |
| **OPS-12** nothing public, no personal text in logs or jobs | As PRIV-4 | AC-50 |
| **OPS-14** right-align | Scoped CSS (3.9) | AC-47, AC-48 |
| **OPS-18** old rows unchanged, rehearse | See section 6 | AC-43 |
| **OPS-19** no nginx change | `deploy/nginx.conf` not touched | diff check |
| **OPS-21** monitoring | No new alert; the existing refusal line is the count | release step |
| **OPS-22, 23** secrets, volume | None / FYI | none |
| **W1** report may edit the written reason by REST | **Not this slice.** One try on a local site, ticket separately (her list, OQ-7) | not built |
| **W2** `tell_employee` for a disabled login | Unchanged (her 21 Dec) | AC-51 |

## 6. Migrate risk

- **What runs:** `after_migrate` and `after_install` both call `install_review_fields` (proven, hooks.py 962-967 and the function), which calls `create_custom_fields`. Two more entries add two columns to `tabAttendance Request` and rebuild that DocType's meta. Safe to run twice (`create_custom_fields` skips existing).
- **Backfill:** none, so existing rows get NULL. The code reads empty as "no claim recorded".
- **Size:** how many Attendance Request rows each tenant holds: **not checked.** Adding a nullable column to a MariaDB table of tens of thousands of rows is quick in my experience; that is an estimate. I want a number from the rehearsal.
- **Rehearsal (OPS-18):** needs a copy of real data. `REHEARSAL.md` §5 restores a normal `bench backup` dump with `bench restore`. **Per memory note ALV-720 (18 Dec) that restore fails** (MariaDB 11.8 client dump, 10.8 server) **unless the dump is piped through `grep -v NOTE_VERBOSITY`** (proven on dev by that note, which I read; I did not re-test). So the copy must use the workaround or a live clone. A recent commit `fec82d63` says "the deploy proves its own backup"; **I did not check whether `REHEARSAL.md` was updated by it.** The rehearsal itself is a release step; it runs only after she approves it and I do not run it as part of this build.
- **Local proof I can do without her:** on my own test site, migrate twice, assert both columns exist, `has_column` true, old rows empty. Then mock `has_column` false and show `to_review` still returns rows.
- **Rollback:** previous image tag, migrations off. Whether that tag exists in the package: **not checked.** Do not write "restore from backup" in the release plan.
- `bench migrate` is not run by me without her word (CLAUDE.md §2). On my own stack, that is a local stack action I will say before I do it.

## 7. Technical architecture: where each server-side guard sits

```mermaid
flowchart TB
  subgraph Browser["Browser (manager's phone or laptop)"]
    F1["acForm: day form"]
    F2["acHeldForm / pfx: missing-scan form"]
    F3["trAskForm: Whole team row form"]
    F4["Several-people pages: send_held, send_bulk"]
    HRQ["HR Approvals row: apRowHtml"]
  end

  subgraph Reads["Reads that decide what the form draws (never cached)"]
    M["month(): needs_tick, asker_name<br/>only for a direct manager viewing a report"]
    TD["team_days(): needs_tick on can_raise rows<br/>2 reads for the whole page"]
    WL["without_login(names)<br/>1 Employee read + 1 User read<br/>pinned to grooming._subject_user by a test"]
  end

  subgraph Door["raise_for_report  (POST only, no ignore_permissions)"]
    G0["0 incomplete call, person lock"]
    G1["1 _subject: may open this record"]
    G2["2 own record? goes down raise_correction, fields stay empty"]
    G3["3 GUARD: _reports_to(me, deep=False)<br/>Active direct reports only (SEC-1)"]
    G4["4 dates, reason, org switch, filing window, range rules"]
    G5["5 GUARD: written reason (ALV-418)"]
    G6["6 NEW GUARD: no login and told_in_person != 1<br/>refuse S3 (or S4 in a several-people send) (SEC-3)"]
    G7["7 set both fields on the doc from the session (SEC-2)<br/>login: 'Not needed'. no login + ticked: 'Told in person'"]
    G8["with portal_filing(): doc.insert()"]
  end

  subgraph Doc["Attendance Request document hooks"]
    H1["before_insert NEW stamp_acting_fields<br/>clears both fields unless the portal_filing flag is on (SEC-4)<br/>covers REST, Desk, import, amend, duplicate"]
    H2["validate NEW guard_acting_fields, last<br/>refuses a change, one SEC-2 log line (SEC-5)"]
    H3["before_submit: refuse_raiser_submit, existing<br/>raiser cannot approve"]
    H4["scope_has_permission and row filters, existing (PRIV-5)"]
  end

  subgraph Store["Database"]
    T[("tabAttendance Request<br/>+ alvoraa_raised_by_manager<br/>+ alvoraa_told_in_person")]
  end

  F1 -- POST --> G0
  F2 -- POST --> G0
  F3 -- POST --> G0
  F4 -- "Python call per row, savepoint,<br/>never passes told_in_person" --> G0
  G0 --> G1 --> G2 --> G3 --> G4 --> G5 --> G6 --> G7 --> G8 --> H1 --> H2 --> T
  M --> WL
  TD --> WL
  G6 --> WL
  M -. "flag only shows or hides the box;<br/>server re-judges at send" .-> F1
  TD -.-> F3
  T -- "to_review reads two columns<br/>behind has_column; one name read per page" --> HRQ
  H4 --- T
  H3 --- T
  REST["REST / Desk / Data Import by anyone"] -- "insert with fields set" --> H1
  REST2["Any edit later, any role"] --> H2
```

## 8. Test plan (so the test engineer and I agree on what proves it)

- New file `alvoraa_portal/alvoraa_portal/tests/test_acting_for_report_191.py`, on an empty site, with its own people: one manager, reports with no `user_id`, a disabled User, an enabled User, a dangling `user_id` (if Frappe allows it), a stranger, a leaver, a skip-level, an HR user in the company and one outside it. Covers AC-1 to AC-11, AC-17, AC-21 to AC-24, AC-28, AC-31 to AC-45, AC-49 to AC-55.
- New DOM test `alvoraa_portal/tests/portal_acting_191_test.js` (pattern of `portal_correction_test.js`): line and box on three forms, box unticked every open, refusal inside the form with text kept, buttons right-aligned, employee's own buttons unchanged.
- **Break-test every one before I call it done**, after committing, per the rule. The ones that matter most: remove the tick check (AC-7 must fail), swap `_reports_to` for a wider check (AC-37 and AC-38 must fail), remove `stamp_acting_fields` (AC-31 must fail), remove `guard_acting_fields` (AC-32 must fail), remove `ignore_user_permissions` (the report-reads-own-request test must fail, **if my inference in 3.1a is right; if it does not fail, the inference was wrong and I say so**).
- One "pin test that names this slice" so a bad merge that drops the hooks fails CI: asserts both hooks are in `hooks.py` for Attendance Request and both fields exist.
- Before and after for the 12 old files, as in section 1.
- Not automatable, named: five-manager phone usability test, keyboard and screen-reader pass, gzip size of `portal.js`, a device measure at 390 px.

## 9. What I propose to leave out (subtract pass, on the plan)

Removed from my first draft: a separate module for the new hooks (they go in `attendance_correction.py` beside `on_submit`); a new `frappe.flags` name (reuse `alvoraa_portal_filing`); adding the columns to `request_fields()` (read in `to_review` only); a new HR filter report (the Desk standard filter does it); a per-row login read in `team_days`. **Not added:** page, DocType, job, cache, rate limit, notice, backfill, setting. Removed nothing from the spec's story list; added nothing to it except the `ignore_user_permissions` flag the spec had not seen.

## 10. Disagreements and cautions, in writing

- **With OPS-4 and OPS-17 (DevOps):** they say reuse `access.employee_in_scope`. I do not, and I agree with 01c and the spec. The DevOps view on this plan will be added as §4 of `07-devops-inputs.md`; I am not editing their file.
- **With the spec's wording of SEC-7:** see Decision 2.
- **With the spec's section 5** on the manager seeing the fields: see Decision 1.
- **Two numbers in the docs do not agree:** "about 78 people see the box" (01b/OPS-23, an estimate that says the 8 and the 70 may overlap) against "DTC 7, Grace 71" in 01c Q1. Neither was re-run by me. Not blocking.

## 11. Points that need her decision

| # | Decision | My recommendation | If she says no |
|---|---|---|---|
| **1** | Does the **raising manager** see "Raised by / Told in person" on their own requests (spec section 5 says yes, section 4 and AC-26 to AC-28 say HR only)? | **HR queue and Desk only.** The manager knows they raised it and the employee's own lists drop the columns | I add the columns to the manager's month list and `_shape`, about one more read per page |
| **2** | Read the two columns only in `to_review` (HR), not in the shared `request_fields()` (departs from the letter of SEC-7, meets its purpose) | **Yes** | I follow SEC-7 as written and `_shape` pops the columns for every list |
| **3** | `ignore_user_permissions` on the manager Link field (3.1a). Not in the spec. Without it a manager's insert or a report's own read may be refused | **Yes.** Not a bypass: the field is server-written and read-only | Do not ship; the feature may fail for real people |
| **4** | Rehearsal copy for the migrate: a dump restored with the `NOTE_VERBOSITY` workaround, or a live clone (OPS-18) | Live clone if one exists; else the workaround. Release step, not the build | I cannot rehearse; do not push to dev |
| **5** | I may change the **fixtures** (never assertions) of up to 12 old test files so people with no login get a login or a tick | **Yes**; I list every file changed | I leave the failures and you decide each one |

No other point blocks the build. Already settled and **not re-asked:** the several-days toast keeps today's wording; rate limit dropped; retention interim; no new bell; `tell_employee` unchanged; the wording S1-S7.

## 12. What I will do after she approves

Build in a thin vertical order: the two fields, `without_login`, `raise_for_report` rule and stamp hooks with tests (server first); then `month` and `team_days` flags; then the three forms and the HR row; then the several-people sentence; then CSS. Run all twelve old files before and after. Break-test, subtract pass, `03-implementation-notes.md`, and stop for review. **No push, no `bench migrate`, `bench build`, `clear-cache` or `docker cp` without her word.**

---

## What Surbhi decided, 21 Dec 2026

Her words: "yes to all recommendations for 191".

1. Only HR sees "Raised by / Told in person": in the HR queue and in Desk. The raising manager does not see them on their own requests.
2. The two columns are read only in HR's `to_review`, not in the shared `request_fields()`.
3. Put `ignore_user_permissions` on the manager Link field. A break-test confirms it is needed. If that test does not fail, the inference was wrong; drop the flag and say so.
4. Which copy to use for the migrate rehearsal: still open. It is a release step, decided with DevOps §4/§5.
5. Fixtures only, never assertions, may change in up to 12 old test files, so that people with no login get a login or a tick.

These answer the five questions in section 11. The strategy itself goes to her for approval together with DevOps §4.

**Approach approved by Surbhi on 21 Dec 2026** ("yes to all recommendations for 191 and 192"). Rehearsal copy: a dump restored with the NOTE_VERBOSITY workaround (DevOps OPS-27). This approves the local build only, not a push or deploy.

**Exception to answer 5, accepted by Surbhi on 21 Dec 2026** ("yes, accept the two changed test checks for 191"). Two old assertions change, not just fixtures:
- AC-56 in `test_held_team_086_proof.py`: a bulk send for a report with no login or a disabled login now expects 0 sent and 2 not sent (it used to file them). This follows her decision that bulk sends refuse no-login rows.
- AC-39 in `test_held_team_086.py`: the count leaves out the existing "Your supervisor added..." notice, which now reaches reports because the fixture gives them logins.

**Surbhi's decisions after the reviews, 21 Dec 2026** ("yes to all recommendations for 191 and 192"):
1. Page weight: about 2.3 KB gzipped (portal.js and panels.css) is accepted against the 1 KB budget (OPS-8).
2. The HR line is shortened to "Not needed · {first} has a login" (security F2).
3. The employee's own day form also shows its refusal in the red style, so both forms match.
4. The migrate rehearsal runs on the server (OPS-36/37).
None of these approves a push or a deploy.
