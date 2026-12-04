# ALV-573 — impact analysis and strategy (no code written)

Written 4 Dec 2026. Built on: main checkout `/Users/mac/hr-app`, branch `dev`, local HEAD
`a33888b9`. I did not use a slice worktree because this is analysis only. `git fetch`
failed (no network), so the local `origin/dev` ref (`4fa61064`) may be stale.

Labels: **proven** = I read the line this session. **inferred** = follows from what I
read, not run. **not checked** = I did not look.

`00-proven-facts.md` is taken as established. Its numbers are not re-derived.

**Relayed correction (from the coordinator, who says the user confirmed it).** Held is a
review state, not a pay cut. Every company clears held days before it pays. So a day
that moves to Held goes into HR's normal held-day queue. It is a workload and
communication question. I rank no approach lower because it would newly hold days, and I
propose nothing that suppresses or defers a Held flip.

---

## 0. Verdict first

**This needs a detector, not a fix.** The recommended rung is rung 4 (new code), and it
is one read-only function. It compares each stored Attendance row against
`punch_fix.outcome(row)` and prints the days that differ, with counts in each direction.
It writes nothing. The existing repair path does any writing, with a named human
deciding.

The cheaper rung (a runbook only) fails one test: it raises no alarm. The dearer rungs
(clearing the flag, changing Frappe's query) each break something real (section 3).

## 1. Functional impact

### 1.1 What I add and what I touch

| Item | Kind |
|---|---|
| New read-only function `preview_flag_drift(company, from_date, to_date)` | **new**, one function |
| Existing functions | **three changed, bodies only, no signature**: `data_review.run_morning_checks` (one new step), `data_review._line` (one new sentence), `data_review.data_review_items` (one new card). Added after approval of the morning rule. Corrected 4 Dec 2026 (review M3). Covered by `test_data_review_012`, `test_data_review_item_012`, `test_data_review_page_012`, `test_punch_feed_alv440`. |

The three functions above have no other caller that depends on their new branches. These are the
functions I would **call**, so a later change to them would reach me. All counts are from
`grep` over `alvoraa_portal/alvoraa_portal`, excluding `tests/`. **Proven.**

| Function called | Defined | Non-test callers today |
|---|---|---|
| `punch_fix.outcome` | `punch_fix.py:404` | 4: `punch_fix.py:1058`, `:1314`, `:1491`, `:1528` |
| `punch_fix.day_state` | `punch_fix.py:297` | read, not grepped for callers (not checked) |
| `held_day._day_logs` | `held_day.py:289` | 5: `punch_fix.py:368`, `:408`; `held_day.py:332`, `:374` (plus its own def) |
| `payroll_rules_apply.shift_day`, `aside_filter` | `payroll_rules_apply.py` | used by `_day_logs` and `_punches` (read) |
| `FRAPPE_SKIP_COMMENT` | `alv291_attendance_fix.py:52` | used at `:372`; I would import the constant |

`outcome` is "THE one function" for the card and the approval (`punch_fix.py:404`
docstring). Calling it is the point: the detector then cannot disagree with what HR sees
on the review card.

### 1.2 More writers of the flag than the facts file lists

The facts file names three. **Proven**, there are more in source:

- `field_app_access.py:108` sets the flag on a machine punch dated outside the window
  (ALV-302). No Comment is written.
- `punch_fix.py:1285` and `:1499` set the flag when HR sets a punch aside (an approved
  fix). These punches carry `alvoraa_fix_aside_request`, and our readers already exclude
  them (`payroll_rules_apply.aside_filter`).
- `alv291_attendance_fix.py:1205` sets it, and `:937` clears it (one-off repair script).
- `punch_dedupe.flag_existing` / `unflag_existing` (`punch_dedupe.py:253`, `:273`), run by hand.

Consequence: "flag set and no Comment" is **not** a single cause. It mixes repeat scans,
out-of-range machine dates, HR set-asides and imports. So I do **not** use the Comment as
the test for "wrong". I compare outcomes instead (section 3, option C). The Comment is
used only as a label saying why Frappe skipped the punch.

Also **inferred**: `add_comment_in_checkins` writes translated text
(`employee_checkin.py:468`). `alv291` already matches the English string. The facts file
says all 585 users are `language=en`, so it holds today. Not checked: the system
language setting.

### 1.3 Cross-module reach

| Module | Reach |
|---|---|
| `alvoraa_portal` | Where the code lives (`punch_fix`, `held_day`, `payroll_rules_apply`, `punch_dedupe`). The detector only reads. |
| `hrms` | `shift_type.py:252-259` `get_employee_checkins` filters `skip_auto_attendance: 0`, `attendance: is not set`, `offshift: 0`. **Proven.** `hrms/` is a tracked copy inside this repo, but it is upstream source. Editing it is an escalate-to-user matter, not an engineer's call. |
| `erpnext` | None. Attendance cancel calls `unlink_attendance_from_checkins` (`attendance.py:247`), which clears `attendance` and leaves the flag. That is the ALV-494 mechanism. **Proven.** |
| `alvoraa_goals`, `alvox_compensation` | Not checked. I found no reference to Attendance or Employee Checkin in what I read. |

### 1.4 Personas

| Persona | Effect of the recommended detector |
|---|---|
| **CXO** | Nothing on screen. Wrong day statuses become findable. |
| **HR Manager** | Gets a list of days where the stored row and the punches disagree, and the count that would land in their held queue. Runs only for their company. |
| **Employee** | Nothing changes until HR acts. A day later corrected shows on their day card as a normal change. See section 4 for who tells them. |

### 1.5 HRMS domain impact

- **Attendance.** The stored row is what Frappe wrote. The portal reads punches, not the
  row (`held_day._day_logs`), so portal day card and stored row can differ. **Proven**
  from the facts file and source.
- **Pay (DTC has a rule set).** `payroll_rules_apply.judge` reads the **stored status**
  (`marked_absent`, `marked_on_leave`) **and** the punches (`_punches`)
  (`payroll_rules_apply.py:~595-640`). So a row stored Absent with real punches still
  feeds `marked_absent=True` into the engine. That is why a wrong stored row is a pay
  question, not only a display one. **Proven** (read); how that nets out for each of the
  600 repaired days: not checked.
- **Leaves.** `punch_fix.day_state` refuses a day with an approved leave on it
  (`"leave"`). The detector reports these days but marks them "cannot be repaired by
  punch fix". **Proven.**
- **Held-day rule.** `punch_fix.outcome` holds an odd count when the company switch is on
  (`punch_fix.py:404-416`). The detector inherits this exactly. **Proven.**
- **Punch-fix flow and overtime marks.** Unchanged. `punch_fix.apply` already links added
  punches in the same transaction as the write (`punch_fix.py:1520-1522`). **Proven.**
- **Salary slips.** `day_state` returns `"slip"` for a day inside a final slip (Held days
  keep the arrear path). The detector reports such days as "needs a person". **Proven.**

## 2. Non-functional verdicts (against `nfr-budget.md`)

| Dimension | Verdict | Why |
|---|---|---|
| **Performance** | Neutral | No request path is touched. The detector is a `bench execute` read. Query count: 1 grouped read of candidate punches, 1 batched Attendance read, then `outcome()` per **candidate day** (1 query for punches plus a cached Shift Type read, **inferred**). It grows with divergent candidate days, not with employees x days. At DTC (~600 people x 29 days = ~17,400 days) I do not run it over every day. The facts file gives 2,611 flagged-unlinked punches, so the day count is at most that, and likely a few hundred. Worst case about 2,611 + 2 queries, in a script, not a request. Measure on a copy before it is run on production: **not checked**. The 2 s budget applies to requests and does not apply here. No index added; whether `Employee Checkin` has a usable index on `skip_auto_attendance`/`time`: **not checked**. |
| **Security** | Neutral | Read-only. Run as Administrator through bench, like `punch_dedupe.preview_existing`. No whitelisted endpoint, so no new client-reachable surface. The output names employees, so it goes to the terminal only, never to a log line or Error Log. |
| **Reliability** | Improves | Turns "wrong and stays wrong" into "found". It writes nothing, so it cannot half-write. |
| **Scalability** | Neutral | Bounded by candidate days. Range is explicit, with a cap I propose at 62 days, so it cannot sweep a year. |
| **Maintainability** | Neutral to slightly degrades | One more function that must follow `outcome`. Reusing `outcome` keeps it from drifting. A test pins it (section 6). |
| **Data integrity** | Improves | The written path is unchanged. Detection prevents the quiet case where a rebuild undoes a repair. Transaction note in 2.1. |
| **Compliance / privacy** | Neutral | Output is employee-level, terminal only, Administrator only. Nothing is stored, mailed or logged with names. If step 2 below (the alarm) is chosen, it carries counts only, like `data_review`. |

### 2.1 Transaction boundaries, if a human later repairs a flagged day

The recommended build writes nothing. But the facts file says today's repair wrote a
submitted Attendance row in place. The existing pieces behave like this (**proven**):

- `_write_day` (`punch_fix.py:1550`) is a plain `frappe.db.set_value` on a **submitted**
  row. No version row, no cancel/amend.
- `day_row(..., for_update=True)` takes a row lock (`punch_fix.py:291`), and
  `punch_fix.apply` calls `outcome()` again after the lock and throws if the day does not
  match the card (`punch_fix.py:1528-1532`).
- `refresh_draft_slip` has its own savepoint, and a slip failure does **not** undo the
  day (`held_day.py:468`). So the day can be fixed while its draft slip is stale.
  This is existing, intended behaviour, and it must be named in any runbook.

A repair script should: one transaction per employee-day; lock; recompute `outcome()`
after the lock; skip if `day_state` is not `None`; refuse if the numbers moved since the
preview. Not building that now (section 5).

## 3. Strategy

**Rung chosen: 4 (new code), one read-only function.** Rungs 1 and 2 (already there,
configuration) do not exist for this: Frappe has no report comparing a day to its punches
(**inferred**, I found none in `hrms` Attendance reports; not exhaustively checked).
Rung 3 (a Server Script) is not used. This repo's own convention for detect-before-write
scripts is a module function run with `bench execute` (`punch_dedupe.preview_existing`,
`alv291`), and it is testable.

### The four options you asked about

**A. Clear the flag when a punch is re-linked. Verdict: do not build.**
Once a punch has an `attendance` link, Frappe's filter `attendance: is not set` already
hides it, so clearing the flag achieves nothing while linked (**proven**, filter at
`shift_type.py:252-259`). It matters only after the day is cancelled: cancel unlinks and
leaves the flag (`attendance.py:247`). A cleared flag on a repeat scan then makes it a
real punch again and brings back the ALV-337 fault (the 984 repeats, 139 wrong Absents,
`punch_dedupe.py` docstring). Breaks: ALV-337. It cannot tell repeat scans from real
punches without the same test as option C.

**B. Make Frappe's marking query stop hiding a flagged-but-unlinked punch. Verdict: do
not build.** It means editing upstream `hrms` (`get_employee_checkins`) or copying that
method into a `Shift Type` subclass. Either way it is an architecture decision, so it
goes to the user. It would also resurrect every ALV-337 repeat scan (2,611 flagged
punches; the facts file puts 1,346 of them at flag-at-insert, mostly by design) and every
HR set-aside punch the moment the job next ran, since the job never reads our
`alvoraa_fix_aside_request`. It also changes behaviour at every tenant, not just DTC.
Breaks: ALV-337 and slice 087 set-asides.

**C. Reconciliation check that compares the stored row to `punch_fix.outcome` and
reports. Verdict: build this.**
- One grouped read of punches with flag = 1, `attendance` not set, not set aside, in the
  named range. Group into (employee, shift day) using the same `shift_day` rule the engine
  uses (ALV-402).
- One batched read of the Attendance rows for those days (`docstatus` 1).
- For each day, `outcome(row)` against the stored status, hours, late and early.
- Print a table: days checked, days that differ, **and counts in each direction**
  (stored worked -> would be Held, Held -> worked, Absent -> worked, hours-only changes),
  plus days it cannot judge (`day_state` not None: left, slip, leave, hand, noshift).
- Why this beats testing for the Frappe Comment: a repeat scan folds to the same count
  either way, so it shows up as "no difference" and drops out by itself. No second
  discriminator is invented.
- It never calls the repair path. Repeat scans stay flagged, so ALV-337 is untouched.

**D. Do nothing in code; a data runbook. Verdict: not enough alone.** It meets the repair
but not "nothing raises an alarm". The fault came back within a day of the last fix, and a
runbook only runs if someone remembers. It stays as the **repair** half: the sanctioned
path in the facts file (`day_state` -> `day_row(for_update=True)` -> `outcome` ->
`_write_day` -> relink -> `refresh_draft_slip`).

### Recommendation

1. **Build C now.** It is the whole of "detect" and meets the requirement.
2. **Alarm (your decision, section 7).** Cheapest honest alarm: a rule inside the existing
   `data_review.run_morning_checks`, which already emails HR about new findings
   (`tell_hr_about`, `data_review.py:950`). That is a second step. It stores counts per
   branch and day only, never employees (module docstring). Rule names are plain strings in
   code (`"D20"`, grep: only `data_review.py` and one test), so I expect no schema change.
   **Not checked**: whether the Data Review Item DocType validates the `rule` value.
   Without this step, the detector is something a person has to remember to run.
3. **Repair stays on the existing `punch_fix` path**, run by a person, per day, after
   reading the C table. No new write code.

## 4. Counting both directions, and who tells the employee

Per the correction, a Present -> Held move is correct. It means a real odd punch count
(ALV-392). The question is volume and communication.

- **Count first.** C prints every transition with counts before anything is written. Also
  printed, because it is the workload number: *held-queue days this adds, per month*,
  so HR knows what lands before pay. The facts file says 63 days would move Present ->
  Held. I do not know which set those 63 were drawn from (not stated). The detector
  gives the live number.
- **Next-day parity.** A punch moves between days under ALV-402, so one fix can change
  the next day's odd/even. C judges each candidate day from its own punches, and also
  lists the next day of any day that differs, so a person re-judges it. **Inferred** from
  `_day_logs` reading the day and the next.
- **Who tells the employee.** I grepped `held_day.py`, `held_team.py`, `punch_fix.py` and
  `punch_change.py` for sendmail, notify and Notification Log: **none**. So today no code
  I read tells an employee that a day became Held. They would see the new status on their
  day card (**inferred**: the card reads the stored row; not run). I propose **no
  notification in this slice**, because a notice is a new feature with its own counsel
  rules (memory: 088 notices, 27 Nov rule on HR-changed times). This is a decision for you
  (section 7). Nothing is flipped silently: the detector flips nothing, and a repair is a
  person's act on one day.
- **Suppression.** None, per the correction.

## 5. What I would deliberately not build

- Any automatic write or "fix all" button. A person reads the table first.
- A new DocType, report page, dashboard, setting or feature flag.
- A change to `hrms` or the marking query (option B).
- Clearing flags in bulk (option A).
- A scheduled auto-repair.
- A new Comment-based "reason" classifier beyond one label.
- A notification to employees (decision 7.3).
- A cache, a queue or an index. No measured number says the simple version is too slow.

Subtract pass (on this plan): I dropped a proposed per-employee employee-facing report
and a stored findings table. Still in, and the first thing to cut if you want it
smaller: the "why Frappe skipped it" Comment label.

## 6. Tests the build would carry (so a bad merge fails CI)

- Drift is found: a day with a flagged, unlinked real punch and a stale row appears in
  the output.
- A repeat scan flagged by `punch_dedupe` produces **no** finding (the ALV-337 guard).
- An HR set-aside punch produces no finding.
- Direction counts: one test per direction, with exact numbers.
- Writes nothing: row counts and `modified` unchanged after a run.
- A day with a leave, a final slip, or a left employee is reported as "cannot judge".
- Each test is break-tested: remove the logic, watch that test fail, restore it.

## 7. Risks

- **`outcome` can change under me.** ALV-502/492 changes are already on `origin/dev`
  (e.g. `payroll_rules_apply.py` +256 lines). **Proven** by diff stat only; I did not read
  that diff and `git fetch` failed. Rebase and read before building. Parallel-work check:
  `punch_fix.py`, `held_day.py`, `payroll_rules_apply.py` are shared files; the new
  function goes in a new small module, so no hot file is edited. The work board
  `.claude/work-in-progress.md` has no ALV-573 row (grep).
- **Stale after repair.** `refresh_draft_slip` can fail without undoing the day
  (section 2.1). A runbook must re-check the slip.
- **Partial truth for the 63.** I did not verify whether DTC's engine already treats those
  days as held at slip time (`held_day.deduct_held_days` says a company with a pay rule set
  prices from the engine, which treats an odd count as held). If true, the stored row is
  the stale side and the fix only makes the display and queue agree. **Inferred, not run.**
- **Cause is upstream data.** Per the facts file, the PPR vs DELHI shift tag split is a
  device/feed issue. The detector will keep finding new days until that is fixed. It
  reports; it does not cure.
- **Frappe comment text** is translated (1.2).
- **Candidate count unknown.** The number of distinct employee-days behind the 2,611
  punches is known only for the Frappe-commented part (9). Cost estimates above assume
  the total is in the hundreds. Not checked.

## 8. For you to decide

1. **Approve C** (one read-only function, no existing code touched) as the whole build,
   with the repair staying on the existing `punch_fix` path? Or do you want the runbook
   (D) only?
2. **Alarm:** add the detector as a rule in the existing morning checks (counts only, HR
   emailed when new), or leave it as a command a person runs? I recommend the alarm as a
   second, separate step, after C has been run once on a copy.
3. **Employees:** should an employee be told when a repaired day becomes Held, or is the
   held queue and their day card enough? I propose none in this slice.
4. **Option B** (changing Frappe's marking query) stays closed unless you say otherwise.
   It needs your explicit word because it edits upstream.
5. **Range cap:** is a 62-day maximum per run acceptable? Reading from `process_attendance_after`
   (2026-10-31) onward only.
