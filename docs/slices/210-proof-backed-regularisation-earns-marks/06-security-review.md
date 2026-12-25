---
slice: 210-proof-backed-regularisation-earns-marks
artifact: 06-security-review
ticket: ALV-823
author: hrms-security-privacy-engineer
date: 2026-12-25
tier: 1 (changes pay)
reviewed: branch slice/210-proof-backed-regularisation-earns-marks at 1546ef79, four commits on origin/dev 410be5ea
status: no blocker in the code. One thing a named human must accept before the tick is ever switched on.
---

# Security and privacy review — corrected days can earn marks and overtime

## There was no 01c for this slice

The security and privacy requirements step was cut for time. Nobody wrote
`01c-security-privacy-requirements.md`, so the engineer built without a numbered list to
build against. I have written the list I would have asked for below, after the fact, and
marked each line against the code as it stands. Writing it afterwards is weaker than
writing it first: the build was not shaped by it, and I am judging a finished diff.
Two of the items below would probably have come out differently if they had been asked
for up front — SEC-6 (someone notices) and SEC-7 (the tick is announced).

## Verdict

**No blocker in the code. The code does what the brief says, and it fails in the safe
direction when it is unsure.** I ran the repository's own guards and read every line of
the diff and the doors around it.

**But one thing needs Surbhi's name against it before the tick is switched on anywhere.**
It is not a bug and it is not news to her — she decided it with the risk stated. It is
written out as "Residual risk 1" at the end, in the exact words she would be accepting.

Releasing the code tonight is safe, because the tick is off and an untouched company is
genuinely untouched (SEC-1, proven). **Switching the tick on for a company is the
dangerous act, not tonight's push.** Those are two separate decisions and should be made
on two separate days.

## One person, one day

**Meena** forgets to scan out. Her shift ends 18:30. The shift lets a scan come in up to
four hours after the end, so the window closes at 22:30.

Today, at every company:

1. Meena asks for 21:40 and attaches a photo, if her company asks for proof.
2. Anil, her manager, approves. Meena cannot approve her own request.
3. Her day is measured to 21:40. No time is cut.
4. She earns no night green and no overtime. The day's reason says so in words.

After this change, **only if her company has ticked the new box**:

1. Steps 1 to 3 are identical. Same screen, same press, same proof.
2. Step 4 changes: she earns the night green, or the overtime if her company pays
   overtime instead — exactly as if she had scanned out at 21:40.

And the other door, the one with no approval behind it:

1. Priya in HR opens Meena's day in Desk and types 21:40 into **Confirmed Out Time**.
2. Nobody approves that. There is no proof on it.
3. Priya must pick a reason for the change, and that reason is printed on Meena's
   monthly notice (slice 088d, `day_change.py:152`). That is the only thing standing
   behind the typed time.
4. At a ticked company, Meena now earns a green from it.
5. If Priya types a time **outside** the 22:30 window, or midnight on a day shift, the
   day is still measured from it but earns nothing, and the reason says why.
6. **If Priya types 22:00 when Meena really left 17:00, it is inside the window and it
   pays.** Nothing in the product catches that.

Who is affected:

| Person | Today | After, tick off | After, tick on |
|---|---|---|---|
| Meena, the employee | no green from a corrected day | the same | can earn a green or overtime from one |
| Anil, her manager | approves a correction | the same | the same press, now worth money |
| Priya in HR | types a confirmed time, reason required | the same | the same typing, now worth money |
| Everyone at an unticked company | — | nothing changes at all | nothing changes at all |
| Whoever ticks the box | — | — | must be a System Manager; the tick is version-tracked |

## The requirements I would have asked for, marked against the code

| # | What must be true | How it is tested | Verdict |
|---|---|---|---|
| **SEC-1** | With the tick off, not one verdict anywhere changes | `test_alv823_with_the_tick_off_the_guard_changes_nothing` compares the whole verdict object; `test_alv823_the_same_time_earns_nothing_with_the_tick_off`; and the 25 pre-existing ALV-492 tests are untouched and still pass | **Met.** Verified in code: `evaluate_day` defaults `typed_times_count=False` (`payroll_rules.py:809`); the whole new block is inside `if typed_times_count and ...` (`payroll_rules.py:1106`); `prepare` reads `rule_set.get("judge_typed_times_like_punches")` through `bool()`, so a site not yet migrated reads False (`payroll_rules_apply.py:308`) |
| **SEC-2** | Only a role that is already trusted with pay rules can tick it | read the DocType permissions | **Met, and the engineer's claim is correct.** Verified in code, `alvoraa_payroll_rule_set.json` permissions: System Manager has create/write/delete; **HR Manager has read only**; no other role appears. See the caveat on the right holder below |
| **SEC-3** | Nobody can create pay for themselves, on either door | existing tests behind `refuse_own_decision` | **Met on both doors.** Verified in code. Door 1, the request: `attendance_doors.refuse_raiser_submit` plus `decide_gates` → `refuse_own_decision` (`attendance_correction.py:2426`), plus "whoever raised it does not decide it" in `not_yours_yet` (`attendance_correction.py:2167`). Door 2, the Desk field: `refuse_own_attendance_change` is on `before_update_after_submit` for Attendance (`hooks.py:264`). Both end in `is_own_record`, which matches `Employee.user_id` to the session user (`hrms/hrms/alvoraa_hr_core/access.py:101`). **The guard rests entirely on that one field — see Finding 2** |
| **SEC-4** | A typed time can only earn inside the same bounds a real scan is held to | window tests from a real Shift Type | **Met.** Verified in code and by the engineer's break tests. Door 2 is bounded by the shift's punch window, read from the standard Shift Type fields (`payroll_rules_apply.py:295-297`, guard at `:925-926`). Door 1 is bounded by the *same* window, and always was: `punch_fix.py:623-627` refuses a requested time outside it. The two doors now agree |
| **SEC-5** | An unsure case pays nothing rather than paying wrongly | `test_alv823_a_refused_confirmed_time_sets_the_day_and_pays_nothing` | **Met.** When refused, the day is still measured (no new time cut, no new hold) and earns nothing. A shift with a zero punch window earns nothing from a confirmed time at all — under-pays, which is the safe side |
| **SEC-6** | Somebody notices a typed time that created pay | nothing | **Not met.** There is no report, no flag and no alert that says "this green came from a time a person typed". The nearest thing is the reason sentence on the person's own day and the 088d change line on their monthly notice — the **employee** can notice, HR cannot see it as a list. See Finding 1 |
| **SEC-7** | Ticking the box is recorded, with who and when | read the DocType | **Met, thinly.** `track_changes: 1` on the Rule Set, so Frappe keeps a Version row naming the user and the time. Nobody is told, and nothing stops it being ticked mid-month. See Finding 3 |
| **SEC-8** | The change adds no new public entry point and no new bypass | grep the diff | **Met. Verified by running it.** No `@frappe.whitelist` added. `ignore_permissions` count: 2438 on dev → 2440 on the branch; both additions are `doc.insert(ignore_permissions=True)` inside the new test setup, not in product code |
| **PRIV-1** | No new personal data is collected or stored | read the diff | **Met.** One company-level Check field. No new field about a person, no new copy of anything, no new export |
| **PRIV-2** | No personal data reaches a log, and no reason sentence shows an employee something they should not see | read every new string | **Met.** No logger call, no `log_error`, no print added anywhere in the diff. The three new sentences name only that person's own day and their own confirmed time, and go to `alvoraa_rules_why`, the field whose stated purpose is "what an employee is shown when they ask" (`payroll_fields.py:111-115`) |
| **PRIV-3** | Retention: nothing new to retain | read the diff | **Met.** No new record and no new clock |

## The question you asked: who can create pay at a ticked company, and what stops them?

| Route | Who | Approval | Proof | Bounded by | Self-pay blocked | Recorded |
|---|---|---|---|---|---|---|
| Correction request | the employee raises; HR, or an entitled manager, approves | yes | only where the company switched proof on (`attendance_proof.proof_needed`) | the shift's punch window, refused at entry | yes — raiser cannot decide, and nobody decides their own | request document plus the added scan, marked with the request id |
| Desk **Confirmed Out Time** | **HR User, HR Manager, System Manager** — these three roles and no others have write and submit on Attendance (verified in `hrms/hrms/hr/doctype/attendance/attendance.json`); the Employee role has read only | **none** | **none** | the shift's punch window and the midnight rule — the new guard | yes — `refuse_own_attendance_change` | a reason is compulsory and is printed on the employee's monthly notice |

Two things about that second row that deserve to be said plainly:

- **HR User also holds `import` and `export` on Attendance.** That is a bulk door. A Data
  Import can set `alvoraa_held_confirmed` and `alvoraa_confirmed_out_time` on many rows at
  once, because both are `allow_on_submit` fields at permission level 0. The 088d reason
  rule does apply to an import — `day_change._demand` says so in its own refusal text —
  so the rows are not silent. But one person, one file, many days of pay.
- **The engineer's own warning is the real exposure, and I agree with it.** A real 17:00
  finish typed as 22:00 on a day ending 18:30 sits inside the window and will pay. The
  guard cannot tell a wrong time from a right one. Prevention here is one person's
  honesty plus a reason line the employee may read.

## Findings

**Finding 1 — P2 — nobody can see, as a list, which greens came from typed times.**
*Scenario:* at a ticked company, an HR User types Confirmed Out Time on thirty days
across a month, each inside the window, each with a reason. Every day earns a green.
Payroll pays it. No screen anywhere shows "these marks came from typed times, not scans".
The only person who could spot it is each employee, on their own notice, one at a time.
This is the detection gap: the honest answer to "how would we find out?" is "an employee
would tell us". The prevention was accepted on purpose; the detection was never designed.
*Smallest fix:* one column on the existing Daily Attendance Workings report — the report
already calls `judge` and already has the verdict in hand
(`report/daily_attendance_workings/daily_attendance_workings.py:144`) — saying the green
came from a typed time. No new DocType, no new screen, no new job.
*Label:* temporary debt. It is removed by that column.
**This does not need to block tonight's push, because the tick is off. It should be done
before the tick is switched on for any company.**

**Finding 2 — P2 — the self-pay guard depends on one field being filled in.**
*Scenario:* an HR Manager whose own Employee record has a blank `user_id` opens their own
day in Desk, types a Confirmed Out Time inside the window, and earns themselves a green at
a ticked company. `is_own_record` compares `Employee.user_id` against the session user
(`access.py:106`); a blank `user_id`, or a second Employee record for the same person,
means the comparison never matches and the door opens. This is older than this slice, and
until tonight it could not create money — it could only cost somebody a mark. ALV-823 is
what turns it into pay. *Fix:* before the tick is switched on at a company, check that
every login holding HR User, HR Manager or System Manager is linked to exactly one
Employee record with `user_id` set. That is a check, not code.
*Label:* dangerous debt at a ticked company; harmless at an unticked one. Escalating it
here rather than leaving it in a table.

**Finding 3 — P3 — the tick can be flipped mid-month and moves money that is already counted.**
*Scenario:* a System Manager ticks the box on the 20th. Surbhi chose no start date, which
is settled. The consequence is that the live payslip working and the live reports re-judge
past days at once, so last month's figures move the moment the box is ticked, while the
stored chips on the attendance rows only move when the month is re-judged. For a while the
report and the stored record disagree. The engineer named this as a data-integrity cost.
*Fix:* none in code. An operating note: tick it before a month starts, then re-judge the
month, not in the middle of one.
*Label:* intentional trade-off, Surbhi's choice.

**Finding 4 — P3 — is System Manager the right holder for a switch that creates pay?**
The permission is right in the sense that it matches every other pay rule on that DocType,
and it keeps HR Manager out. My honest reading: for a switch whose whole effect is "typed
times now pay", the holder should arguably be narrower than "whoever can configure the
system", and the act should be announced to somebody. I am not proposing a new permission
layer for it — that would be over-engineering a field that will be ticked perhaps twice a
year. I am saying it should be a named decision rather than an inherited one.

**Finding 5 — P4 — the refusal sentence says "outside the shift's punch window" for the
midnight case too**, where on some shifts midnight is technically inside it. The engineer
flagged and accepted this to keep one sentence. I agree; it reads fine to HR.

### Worries, not findings

- A shift whose punch window is set to 0 will never pay from a confirmed time at a ticked
  company. That is the safe direction, but someone will report it as missing money. I have
  not checked the window values on any live tenant.
- DTC set some Attendance field permissions by hand (18 rows, not ours). If one of those
  touches the two confirmed fields, the real write list on that tenant is narrower than the
  three roles I named. I could not check that without reading the live site.

## Guards I ran

| Guard | Result |
|---|---|
| `scripts/check_app_integrity.py` | 1375 checks, OK (the doctype-shadowing check skipped — no bench in this worktree) |
| `scripts/check_tracked_keys.py` | OK, none of 4633 tracked files looks like a key |
| `scripts/check_no_demo_passwords.py` | OK, 53 files scanned, nothing found |
| `ignore_permissions` counter | 2438 → 2440, both in the new test file, none in product code |
| new public entry points | none |
| new logging | none |

## What I could not verify, and what I would need

1. **Who actually holds HR User, HR Manager and System Manager on the live tenants.** I
   named the roles from the DocType. I did not list the people, because that means reading
   a live site and a security review is not conducted by probing production. To answer it:
   a read-only query of `Has Role` for those three roles on each tenant, run by whoever
   holds that access, before the tick is switched on anywhere.
2. **Whether any HR login's Employee record has a blank `user_id`** (Finding 2). Same
   access needed, same moment.
3. **`bench migrate` on an existing site.** The new field needs a migration. The engineer
   did not run one on an existing site, and neither did I. The code reads the field through
   `.get()` and `bool()`, so an un-migrated site reads False — the behaviour is safe either
   way, but the migration itself is unproven.
4. **No screen was opened in a browser,** by the engineer or by me. The tick's label and
   description are unproven on a real form.
5. **I did not run the tests myself.** The engineer's run is recorded in
   `03-implementation-notes.md`, with eleven break tests, each naming the test that went red
   and the message it printed. I read those and they are the right shape — each one breaks
   one thing and names one failure. I am relying on his run, not repeating it.

## Residual risk

**Residual risk 1 — needs Surbhi's name and tonight's date.** In her words, this is what
she is accepting:

> At a company where this box is ticked, any person holding HR User, HR Manager or System
> Manager can type a time into Confirmed Out Time on another employee's day and create
> green-mark and overtime pay from it. There is no approval on that field and no proof.
> The only limits are that the time must sit inside the shift's punch window, that they
> cannot do it on their own day, and that they must give a reason which is printed on the
> employee's monthly notice. A wrong time inside the window will be paid, and no report
> will show it.

She has already been told this and chose it. What is missing is the sentence above with her
name and a date against it, so that in a year nobody has to reconstruct whether it was a
decision or an accident.

**Residual risk 2 — accepted by me, today.** The three reason sentences are not translated,
like every other engine reason. No privacy effect.

**Residual risk 3 — open, no owner yet.** Findings 1 and 2 have no owner and no date. Both
should be closed before the tick goes on at any company, not before tonight's push.

## Subtract pass

I read this back asking only what I could delete. I removed a proposed SEC item that would
have required a second approval on the Confirmed Out Time field — Surbhi has already decided
that field earns with no approval, so a requirement contradicting a settled decision is
noise, not a control. I also dropped a suggested new alert for typed-time pay and replaced
it with one column on a report that already computes the verdict. I kept eleven items where
I started with thirteen.
