# ALV-752 - Security and privacy review (step 5)

Written 22 Dec 2026 by the security and privacy agent. Review only; no source file changed.
Risk tier 1 (pay and money).

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`, branch
`slice/alv-752-double-deduction-column`, HEAD `4f65c4ba`. Diff `81186b6c..HEAD` (14 files). HRMS source from the
same worktree (`hrms/hrms/payroll/...`). Installed Frappe read inside container `a188-bench` (v16.35.0) for the
Error Log permissions and `get_traceback`. I ran `git fetch origin dev` once (it moved only the remote-tracking ref,
now `1eb3735d`; no branch or file changed).

**What I did not run.** No test. The container had about 740 MB free and two test runs of the tester going, and the
brief warns it has run out of memory before. Every "tested" below is the engineer's or tester's run, read from
`03-implementation-notes.md` and `04-test-report.md`, not mine.

Labels: **proven** = I read the line (or the command output). **inferred** = follows from lines I read; what it rests
on is named. **not checked** = I did not look, and what I would need.

---

## Verdict: Blocker (one, small), then fixes needed

**Blocker: an employee's pay figure goes into the Error Log, which a System Manager can read without any right to
see salary slips.** The fix is to take the rupee figures out of three error messages. Everything else is a fix
or a question for a named person. Pay itself is well guarded: I found no way, through this change, for anyone to
raise their own or a friend's Net pay.

**No `01c` was written for this slice.** It went straight from the owner's requirement to the impact study. So
below I first write the requirements it should have had, then mark each one against the code.

---

## Threat model in four lines

1. **Who wants this, cheapest way.** An HR User or HR Manager who wants a friend's pay higher: cancel, disable or
   edit an engine deduction line, or change one of the eight Salary Components, then submit. (Location Managers
   change pay only through attendance, which is older than this slice.)
2. **Blast radius.** One slip per mistake. Per company: only a company with an enabled pay rule set (DTC today).
3. **What is new.** Every DTC draft now holds a Basic row at the full month, with "Depends on Payment Days" off.
   Before, a full Basic never existed on a draft. Now a draft is only correct while the deduction lines sit beside
   it. The employee also sees "Double Deduction" and "Held Days (Not Paid Yet)" as rupee lines for the first time.
4. **How would we find out.** The submit check refuses a slip whose lines do not match the month. Notes on the
   slip tell HR. Nobody is alerted when a slip falls back to the old pricing; HR has to read the note.

## Data inventory

| Item | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Eight line amounts per person per month (Additional Salary records) | pay data, personal | pay the month right, explain it | **no answer** (see PRIV-5) | the employee (own slip); HR on the slip, the record and the report |
| Cancelled earlier versions of those records (amend trail) | pay data, personal | show how a figure changed | **no answer** | same as above |
| Report columns (Absence, Short hours, Held, Unpaid leave, Days not on payroll, Leave credit pay, Basic shown, Double deduction) | pay data, personal | HR checks the slip | not stored; worked out when run | HR Manager, HR User, System Manager, within their Employee scope |
| Eight Salary Components | not personal | configuration | as long as used | HR (write), Employee (read, stock) |

## Who must NOT see what

- An employee must not see another employee's lines (portal, PDF, "Why?").
- A store HR person must not see people outside their store in the report.
- A person with no salary-slip right (for example an IT System Manager) must not see anyone's pay figure in a log.

---

## The requirements this slice should have had, and where they stand

| # | Requirement (what must be true) | How it is tested | Status | Mechanism and evidence |
|---|---|---|---|---|
| **SEC-1** | A company with no enabled rule set is untouched: same slip, no Additional Salary, no new check | QA test on a plain company, broken once | **Met** (one small note) | `rule_set_for` needs `company` and `enabled: 1` (`payroll_rules_apply.py:84-86`, proven). The validate hook returns at `payroll_slip.py:630-632`, the new submit check at `:560-561` (proven). Tester's `test_a_plain_company_slip_is_the_same_as_the_base_commit_makes_it` failed when the company was treated as a rule-set company (tester's mutation, not mine). Note: `make_line_components` (`:367`) still creates eight components on **every** tenant at migrate (finding m4). |
| **SEC-2** | No new permission bypass: no added `ignore_permissions`, raw SQL, `frappe.flags` bypass or public endpoint | ceiling test `test_portal_security_010` | **Met** | My count: `payroll_slip.py` has 2 `ignore_permissions` at base `81186b6c` and 2 at HEAD (proven, `grep -c`). App code outside tests adds 0 lines with `ignore_permissions`, `frappe.db.sql`, `frappe.flags`, `whitelist` or `allow_guest` (proven, grep of the diff). The two that exist are the older engine writes at `:275` and `:296`. New savepoint `alvoraa_attendance_lines` with rollback at `:526-532` (proven). The engineer says the ceiling test passes again (not re-run by me). |
| **SEC-3** | The change cannot move anyone's Net: Net after equals Net before to the paisa, otherwise the slip keeps the old pricing and says why | Net-identical tests on 15 shapes; PF-on-Basic test; mutation | **Met** | Net guard at `:543`: if Net differs from the old pricing, `_keep_old_pricing` (`:485`) puts Basic back to prorated and removes all lines (proven by reading). Engineer: guard switched off makes the PF test fail; tester: 11 of 12 shapes equal to the base module, the 12th fixed in round 1 (not re-run by me). Limit: the guard protects Net only, not Gross, tax base or PF base (engineer's own note). |
| **SEC-4** | Submit fails closed: a slip showing whole Basic is submitted only with exactly the live engine lines, and Basic less lines equals what the days earned | four refusal tests, mutation | **Met** | `check_attendance_lines_before_submit` (`:550-594`): refuses wrong components, a carried set different from the live engine set, a re-prorated Basic, a figure out of tolerance (proven by reading). Mutation: removing it fails the component and Payroll Entry tests (tester). The tester's "tamper" test cannot fail (Frappe reprices at submit first); the four specific tests carry the proof. |
| **SEC-5** | Changing, cancelling, disabling or forging an engine line, or editing one of the eight components, cannot raise Net; the worst case is a refused or old-priced slip | per tamper path | **Partial** | Cancelled line: tested (refused). Wrong or disabled component: tested (refused). Hand-typed line on "Absence": tested for Net only, not for submit. Disabled line, "Do Not Include in Total" on a component, forged engine reference: **not tested**; my reading says each ends at old pricing or a refusal (see "Tampering" below). |
| **SEC-6** | The guards cannot be skipped by a user | depends on ALV-753 fix | **Met, conditionally** | Both guards are document hooks (validate and before_submit). ALV-753 let a user skip exactly those. Its fix `844dad0b` is in this branch's base (proven: `git merge-base --is-ancestor`). Live on production since 22 Dec per the team's notes (not checked by me). |
| **PRIV-1** | The new lines are seen only by people who could already see the slip | own-slip tests (older slices) | **Met** (unchanged readers) | Portal "Why?" checks ownership before reading (`pay_api.py:127-152`, `:179-180` returns only `from_attendance`). Employee role has no read on Additional Salary (HRMS JSON, proven). Report: roles HR Manager, HR User, System Manager (report JSON, proven); people read through `frappe.get_list("Employee")` plus the day scope (`salary_components_and_workings.py:229-244`, proven, unchanged by this diff). Portal and PDF paths not re-run. |
| **PRIV-2** | No pay figure or statutory ID in a log or an error sent to someone not entitled | read every new log and message | **Not met** | Finding **B1**. |
| **PRIV-3** | HR messages are plain, name the person and the line, carry no stack trace, and stay in one company | read every new message | **Met** (one wording gap) | Three refusals (`:572`, `:577`, `:591`) name the employee and the component, no figure, no trace (proven). Notes name the component only. One message is misleading (finding m2). |
| **PRIV-4** | Minimum data: lines carry an amount and a component, never a reason, a punch time or a name | read the record built | **Met** | Record fields at `:282-295`: employee, company, component, amount, date, reference to the rule set (proven). |
| **PRIV-5** | Every new kind of personal record has a retention answer | a written answer | **Not met** | No answer for the up to eight records a month per person and their cancelled versions. Counsel question C3. |
| **PRIV-6** | Labelling a loss as a "deduction" on the wage slip is lawful before switch-on (deduction heads, 50% cap, fines) | counsel's written answer | **Open, gates switch-on** | Counsel questions C1, C2. Not something code can meet. |

---

## Findings, ranked

### B1 - Blocker (P1, blocks the release): a person's pay figure reaches the Error Log

- **Where.** `payroll_slip.py:433`, `:437`, `:441` build `ValueError` messages with rupee figures ("The attendance
  lines add up to {0} but Basic lost {1}"). `:533-535` logs them with `frappe.get_traceback()` under the title
  "Attendance lines not applied to {slip name}".
- **Scenario.** A System Manager on the DTC site who has no HR role opens Error Log after one slip's lines miss the
  tolerance. They read the slip name, which contains the employee ID (`Sal Slip/{employee}/.#####`,
  `salary_slip.py:149`, proven), and "Basic lost 2,410.33". Stock Frappe gives Error Log read to System Manager only
  (installed `error_log.json`, proven), and stock HRMS gives System Manager **no** Salary Slip row (HRMS JSON,
  proven). So the log shows pay to a role that cannot open the slip.
- **How verified.** Verified in code: the format strings, the log call, the two permission files.
  `get_traceback(with_context=False)` (installed Frappe, proven) prints the exception message, not local variables.
  **Not run**: I did not trigger the path (container memory). DTC's own permission rows: not checked (needs a
  read-only look at DTC's Custom DocPerm for Salary Slip and Error Log).
- **Also.** The notes call this "Error Log entry (slip name only)". That is not true of these three messages.
- **Fix.** Take the figures out of the three messages (for example "the lines do not add up to the Basic lost").
  The other log titles already name the slip only. One-line change each; owner `hrms-fullstack-engineer`.

### M1 - Major (P2): the submit check does not look at Net or at "Do Not Include in Total"

- **Where.** `_line_problems` (`:385-404`) checks a component for missing, disabled, wrong type and payment days.
  It does not check "Do Not Include in Total" or "Statistical Component". The submit check (`:584-594`) compares
  Basic less the line **amounts** with what the days earned; it never compares Net.
- **Scenario (inferred).** An HR User (stock HRMS gives write on Salary Component) ticks "Do Not Include in Total"
  on "Absence". A slip row made after that shows the Absence line but does not take it off. Net would rise by
  that amount.
- **Why it is Major, not Blocker.** In the draft, the Net guard at `:543` catches it: Net would differ from the old
  pricing, so the slip falls back (inferred from `_net_without_lines` and the guard). Frappe copies that flag onto a
  slip row only when it creates the row (`hrms salary_slip.py:1801-1814`, proven), so an existing row keeps its
  old flag. A gap is left only if a new row is made at submit, which I could not build a path for. Not tested by
  anyone.
- **Fix.** Add the two flags to `_line_problems`, and make the submit check also compare Net with Gross less total
  deductions for the line rows. Plus one test that ticks the flag.

### m1 - Minor (P3): engine queries ignore the "disabled" tick on Additional Salary

- **Where.** `_set_additional_salary` (`:260-266`) and `_write_lines` (`:450-457`) find engine records by
  `docstatus` and reference, not `disabled = 0`. Frappe's own fetch skips disabled records
  (`additional_salary.py:317`, proven). `disabled` can be changed after submit (`allow_on_submit: 1`, proven).
- **Scenario (inferred).** An HR User ticks "disabled" on a friend's engine "Absence" record. On a fresh slip,
  Frappe leaves the row out, the engine keeps the record as "live", and Net would rise. The Net guard catches it
  and the slip falls back to the old pricing, so pay stays right. On an existing draft, the old row stays and still
  deducts. No money moves either way, but the engine and Frappe disagree about which records are live.
- **Fix.** Add `disabled: 0` to both queries, or cancel a disabled engine record. Not tested.

### m2 - Minor (P3): a hand-typed line on one of the eight components blocks the slip, with a misleading message

- **Where.** `_drop_stale_rows` (`:311-318`) and `carried` (`:568`) treat **any** Additional Salary on the eight
  names as a line. "Leave Encashment" is a stock HRMS name, and HRMS's own Leave Encashment document writes an
  Additional Salary on the leave type's earning component (`leave_encashment.py:188-199`, proven).
- **Scenario (inferred).** HR enters a real Leave Encashment, or types a deduction on "Absence", for a DTC person.
  The slip falls back to the old pricing. At submit the carried set holds a record the engine did not make, so it
  is refused: "the attendance deduction lines on this slip do not match the month's attendance". That is not the
  cause. The tester's hand-typed test checks Net only, not the submit.
- **Risk.** Fails closed (nobody is overpaid), but a person may not get paid that month until somebody works out why.
- **Fix.** Count only `ref_doctype = ENGINE_REF` rows as lines, or say plainly "a hand-made line on {component} is
  on this slip". Whether DTC uses a "Leave Encashment" component: not checked (needs the structure read already
  owed).

### m3 - Minor (P3): a second failure inside the fallback is swallowed

- **Where.** `_keep_old_pricing` (`:485-492`) runs outside the savepoint. If it raises after `:541` set Basic to
  whole, the outer handler (`:659-662`) logs and lets the draft save.
- **Why Minor.** At submit, Frappe's validate and the submit check see the mismatch in the shapes I traced. That is
  inferred, not tested. It needs two failures in one save.

### m4 - Minor (P4): eight pay components appear on every tenant

`make_line_components` runs at every migrate and install (`hooks.py`, two lists) and creates "Absence", "Unpaid
Leave" and the rest on tenants with no rule set (proven by reading; the tester says the same). They are harmless
today. Their HR could start using these generic names by hand, which would then hit m2 if a rule set is switched
on there later. A name clash cannot break migrate, because HRMS adds a number to a duplicate short name
(`salary_component.py:88-99`, proven).

---

## Tampering: the paths I traced (pay up or down)

Stock rights (HRMS JSON, proven). DTC's own Custom DocPerm rows: **not checked** (needs a read-only look at
production).

| Path | Who can, stock | What happens | Label |
|---|---|---|---|
| Edit a line's amount on the draft slip | HR User, HR Manager | Next save rebuilds the row from the record; at submit Frappe reprices first | proven (tester), read |
| Cancel an engine line | System Manager only (no cancel for HR) | Next save writes it again; submit with a stale row is refused | tested (engineer) |
| Amend a line to a lower amount, reference copied | System Manager | Next save sees the wrong amount, cancels it, writes the right one (`:269-277`) | inferred |
| Tick "disabled" on a line | HR User, HR Manager (after submit) | Falls back or keeps deducting; Net unchanged (m1) | inferred |
| Type an extra line by hand | HR User, HR Manager | Adds a deduction; slip refused (m2). Can only lower pay | tested for Net only |
| Edit a component: disable, change type, switch on payment days | HR User, HR Manager | Old pricing, slip refused until fixed | tested |
| Edit a component: "Do Not Include in Total" | HR User, HR Manager | Net guard falls back in the draft (M1) | inferred, not tested |
| Change attendance, a waive-off or the Basic in the Salary Structure Assignment | HR, Location Managers (attendance) | Changes pay through the engine, as before this slice | older than this slice |
| Skip validate and before_submit (ALV-753) | was: any signed-in user | Would pass every check here; fix `844dad0b` is in the base | proven ancestry |

**Can someone raise Net through this change?** I found no path. Each raise I tried ends at the Net guard (`:543`),
which prices the slip the old way and compares. That rests on the guard running, so on validate running (SEC-6).

---

## Multi-tenant safety (item 6), from the code path

- Validate: `rule_set_for(doc.company)` is None, then return, before any new code (`:630-632`). The new code sits
  after that point (`:646-650`). Proven by reading.
- Submit: the new check returns at `:560-561` before `month_summary`. Proven.
- `held_day.deduct_held_days` still handles companies without a rule set; this diff does not touch it.
- Only data, not behaviour, reaches other tenants (m4).
- A second company **with** a rule set (Grace when switched on) gets this at once, with no switch. That matches
  the study's Q7. Not run on a second rule-set company (tester says the same).

## What the new lines show, and to whom (item 3)

- **Employee.** Their own slip in the portal and the PDF now names Absence, Double Deduction, Held Days (Not Paid
  Yet) and Unpaid Leave with amounts. This is their own data and is the point of the slice. "Why?" answers only
  `from_attendance` (`pay_api.py:179-180`). Portal and PDF ownership checks are unchanged by this diff and were not
  re-run.
- **Report.** No change to who can run it or which people it lists. New columns only for people already listed.
  The columns are blank unless the dates are one calendar month.
- **Logs and errors.** One problem, B1. No statutory identifier (PAN, Aadhaar, UAN, bank) appears in any new
  message (proven by reading all three refusals, four notes and three error messages).
- **Slip notes.** Name the component only. They are HR-only since slice 186 (older, not re-checked).

---

## Compliance flags for a named human (not mine to decide; I am not a lawyer)

**Obligation, checked 22 Dec 2026.** The Code on Wages, 2019 is in force from **21 November 2025** (notification
S.O. 5322(E), as reported by the India Code consolidated text and Taxmann). Section 18 lists "fines" and "absence
from duty" among the allowed deductions. Section 18(3) caps total deductions in a wage period at **50 per cent** of
wages. Taxmann's summary also says section 20(2) keeps an absence deduction "within the proportion that the absence
bears to the period of required work". It also says section 19 caps fines at 3% of the period's wages, for acts the
government has approved, after notice and a chance to show cause. **I could not read the statute's own text for
sections 19 and 20 (the India Code link redirected). Treat those two as unverified until counsel confirms them.**
The baseline file has no labour-code section; it should get one.

Questions for counsel (owner: Surbhi to send; each gates DTC switch-on, not the local build):

| # | Question | What it blocks |
|---|---|---|
| **C1** | Special-day doubling takes off more than the absence itself. Under s.20(2), as summarised, an absence deduction cannot exceed the proportion of the absence. Is a "Double Deduction" line lawful? If it is a fine under s.19, does DTC have approved acts, a 3% cap and a show-cause step for it? Should it be named a fine, or not shown as a deduction at all? | Showing the "Double Deduction" line; arguably the doubling itself, which is already live inside Basic on DTC (21 Dec) |
| **C2** | Do attendance losses shown as lines count toward the 50% cap of s.18(3)? Which "wages" is the base: Basic shown for the whole month, or wages earned? The same for "Days Not On Payroll": a joiner from the 25th shows about 80% of Basic "deducted" for days they were not employed. Is "Held Days (Not Paid Yet)" a lawful deduction, or wages withheld late? | All the lines; also the slice 181 recovery warning, which reads `gross_pay` (`recovery_limit.py:85`, `:136`, proven). Gross is now bigger, so the warning gets looser, while total deductions also grow |
| **C3** | How long must the line records and their cancelled versions be kept (wage registers), and may they be deleted after? | PRIV-5; any future purge |
| **C4** | PF, ESI, PT and TDS: confirm they stay on wages earned. The Net guard protects Net only; Gross and year-to-date figures now show whole Basic. This is for the payroll adviser, with the DTC Salary Structure read the study already asks for. | Switch-on |

**DPDP purpose limitation.** Showing an employee their own losses by name, from attendance already processed for
pay, stays inside the employment purpose (DPDP s.7(i), baseline §2, checked 23 Nov 2026 - inference, counsel to
confirm with the rest of §2). No new purpose, no new recipient, no new outbound flow.

---

## Worries (not findings: I cannot yet write the full sentence)

- DTC may give Location Managers or other roles rights on Salary Slip, Additional Salary or Salary Component
  through its own permission rows. I could not check that without a read-only look at production.
- No alert fires when slips fall back to the old pricing. If a structure formula reads Basic, every DTC slip falls
  back quietly with a note, and the owner believes the lines are live.

## What must exist for the controls to be seen working

- The Net guard and the fallback are only visible on a slip for one whole calendar month, at a company with an
  enabled rule set, with a Basic row equal to the monthly Basic. DTC production has 0 salary slips, so "no
  problems" on DTC today means nothing has run yet.
- The submit check is only visible when a slip is submitted. Today DTC runs no payroll from the product.

## Subtract pass

I removed a planned section on Gross and tax (C4 and the engineer's notes already cover it) and a STRIDE table. I
added no new requirement beyond the slice's own risks. SEC-6 depends on ALV-753, not on new work.

## Residual risk (needs a named human; none accepted yet)

| Risk | Kind | Who should accept or close it | By when |
|---|---|---|---|
| B1 pay figure in Error Log | dangerous until fixed, then gone | engineer fixes; Surbhi confirms | before push to dev |
| M1 component flags and Net not checked at submit | temporary debt | Surbhi: fix now or accept in writing | before DTC switch-on |
| m1-m3 | acceptable simplification once noted | Surbhi | before DTC switch-on |
| C1-C3 lawfulness of the labels, cap, retention | **dangerous debt if switched on before answered** | counsel, via Surbhi | before DTC switch-on |
| C4 statutory bases | open | payroll adviser plus the DTC structure read | before DTC switch-on |
| DTC custom permission rows unknown | not checked | Surbhi (production read) | before DTC switch-on |

Sources for the law checked today: [India Code, Code on Wages 2019 consolidated text](https://www.indiacode.nic.in/bitstream/123456789/15793/1/aA2019-29.pdf) (search result; the page redirected and I could not open it),
[PRS India bill summary](https://prsindia.org/billtrack/code-wages-2019),
[Taxmann on deductions and the 50% limit](https://www.taxmann.com/post/blog/deductions-from-wages-code-on-wages-50-percent-limit).

---

## Re-review (22 Dec 2026, round 2 and round 3 fixes)

**What I read.** Same worktree. Branch rebased on `origin/dev` `15dffc80`, tip `2099cd00`; diff `git diff
origin/dev..HEAD`. Read-only. No tests run (the tester has the container); every "tested" is the engineer's run
from `03-implementation-notes.md` rounds 2 and 3.

### Verdict: fixes needed (no Blocker)

B1 is closed. No pay figure now reaches a log in the new code. One new small gap (n1) sits on the tick's
switch-off path and has a one-condition fix. The counsel list still gates DTC switch-on.

### Earlier findings

| # | Status | Evidence |
|---|---|---|
| **B1** figures in Error Log | **Closed** (proven by reading) | `payroll_slip.py:452`, `:455`, `:459` carry no figure; `:459` names a component only. I read every added `log_error`, `throw`, `raise`, `_note` and message in the non-test diff. The log titles (`:521`, `:572`) name the slip only, which is the existing pattern; the slip name holds the employee ID, not a figure. The HR refusals (`:523`, `:640`, and the four in the submit check) name the person and the component, no figure. `_held_note` (`:869-879`) gives a day count only, on the slip, for HR. `recovery_limit.py` adds no log. The engineer added a test asserting no digit in the three messages (not run by me). Not checked: Frappe's own messages inside a traceback when an Additional Salary write fails. Those are older than this slice. |
| **M1** component flags | **Closed** (proven) | `_line_problems` (`:405-421`) now also refuses "Do Not Include in Total" and "Statistical Component". The submit check now also recomputes the old-pricing Net on a copy (`:636-643`) and refuses a moved Net. That closes the "never compares Net" half too. |
| **m1** disabled Additional Salary | **Closed** (proven) | `disabled: 0` is in all three look-ups: `:264`, `:474`, `:620`. A disabled engine record left on a draft now gives a carried set that differs from the live set, so submit is refused. That fails closed (inferred). |
| **m2** hand-typed or stock line blocks the slip | **Closed** (proven) | `_engine_line_rows` (`:311-323`) counts only `ref_doctype = ENGINE_REF`. "Leave Credit Pay" is our own component (`:95`), so the stock "Leave Encashment" is never written. |
| **m3** failure in the fallback swallowed | **Closed** (proven) | Savepoint at `:516`, rollback, then `LinesStuck` (`:508`). The outer handler re-raises it (`:714-715`), so the save stops. |
| **m4** components on every tenant | Open, P4, unchanged | Now nine names including "Leave Credit Pay". Harmless. |

### Forging the engine reference (m2 follow-up)

- **Who can.** Stock HRMS lets HR User and HR Manager create and submit Additional Salary. `ref_doctype` is read-only on the form. Whether the API lets them set it on insert: not checked. I assume it can ([ASSUMPTION]).
- **What a forged record does:**
  - **Next save, tick on.** The engine finds it and does not owe that amount, so it cancels it (`_set_additional_salary`, `:268-277`).
  - **Next save, tick off.** The take-back branch (`:701-705`) cancels it.
  - **Made after the last save, then submit with the tick on.** Frappe adds its row at submit. Basic less the lines then misses what the days earned, so the slip is refused (`:629-633`). The Net-on-a-copy check would refuse it as well.
- **Result.** Forging cannot raise Net through this code (inferred from the lines above). With the tick off, a forged record made after the last save is paid as typed. That is no more than a plain hand-made Additional Salary, which HR can already create. No new power.

### Round 3 items

**(a) The tick `show_pay_losses_as_lines`.**
- **Who can tick it.** Stock DocType rights: System Manager has write; HR Manager has read only (`alvoraa_payroll_rule_set.json`, proven). DTC's own permission rows: not checked.
- **Tracked.** `track_changes: 1` (proven), so every change to the tick leaves a Version record with who and when.
- **Default.** Off (`"default": "0"`, proven).
- **The engineer's stated gap.** Lines on a draft, tick turned off, submit with no save in between: the check returns at `:600`, so the slip submits as drafted. Can someone use this to push a tampered slip? **Not through this gap alone** (inferred):
  - Changing a draft's rows needs a save.
  - A save runs validate, which reprices the slip and, with the tick off, takes the lines back.
  - A cancelled or disabled line leaves its old row on the draft, still deducting (Frappe keeps such rows, read in `update_component_row`). That can lower Net, never raise it.
  - Skipping validate was ALV-753, whose fix is in the base.
  - What does get through is a draft whose Net was checked at its last save but not re-checked at submit.
  - A System Manager can already change the rule set's rates, a far bigger power.
- **Grade.** P3.

**n1 - new, Minor (P3): switching the tick off can let an underpaid slip be submitted.**
- **Where.** The take-back branch (`:701-705`) calls `_write_lines` with no savepoint. At that point the slip has already been priced with Basic prorated *and* the old lines on it (`:694-697`), which is a double deduction until the take-back succeeds. If the take-back raises, the outer handler (`:716-719`) logs it and the draft saves underpaid. With the tick off, the submit check returns at `:600`, so nothing stops that slip being submitted.
- **Scenario (inferred).** A System Manager unticks the rule set. HR re-saves a draft that had lines. Cancelling one line fails, for example because a component was disabled in between. The draft keeps the lines on a prorated Basic. HR submits, and the person is paid less by the lines' total.
- **Not tested.**
- **Fix, one condition.** In `check_attendance_lines_before_submit`, when the tick is off, refuse a slip that still carries `_engine_line_rows(doc)` ("save the slip again"). That also closes the engineer's stated gap. It costs nothing on a slip with no such rows (`:319-320` returns early).

**(b) Leave Credit Pay.** Own component, abbreviation `ATLCP`, an Earning checked by `_line_problems` like the others. It is not personal data. Its label is still a counsel question (C5 below).

**(c) Recovery limit (`recovery_limit.py`).**
- **Slip.** `_lines_taken_off` (`:77-85`) reads only the slip's own rows. `slip_onload` is HR-only (older code).
- **Payroll Entry.** The grouped query (`:126-160`) is limited to the slips the user can read: `frappe.qb.get_query(..., ignore_permissions=False)` at `:126-127`. The left join reads `ref_doctype` only, to decide which rows to sum. No Additional Salary field is returned.
- **Query style.** Frappe's query builder (parameterised), no SQL built from strings.
- **Scope.** Employee and company scope is unchanged from slice 181 (proven by reading).

### Bypass count, whole diff (proven)

- Added lines outside tests with `ignore_permissions`, `frappe.db.sql`, `.run(`, `frappe.flags`, `whitelist`, `allow_guest` or `db.set_value`: **0** (grep of the diff). The one `.run()` in the recovery query sits on its own line and was read by hand.
- Per file, base vs head (raw grep):

| File | Base | Head |
|---|---|---|
| `payroll_slip.py` | 2 | 2 |
| `recovery_limit.py` | 3 | 3 |
| `payroll_month.py` | 0 | 0 |
| `payroll_rules.py` | 0 | 0 |
| `payroll_rules_apply.py` | 0 | 0 |
| `hooks.py` | 1 | 1 |
| the report | 0 | 0 |

- Ceilings in `test_portal_security_010.py`: `payroll_slip.py` 2 (`:912`), `recovery_limit.py` 2 (`:755`), `payroll_month.py` 0, report 0. The test blanks docstrings before counting (`:1161-1168`), and the third `recovery_limit.py` hit is inside a docstring (`:67`). So both files sit at their ceiling, unchanged. The engineer reports the module green (45+5); not run by me.

### SEC / PRIV, marked again

| # | Was | Now | What changed |
|---|---|---|---|
| SEC-1 tenant without a rule set untouched | Met | **Met** | Also untouched with the tick off on a rule-set company (engineer's base-file comparison, ad hoc). |
| SEC-2 no new bypass | Met | **Met** | Recount above. |
| SEC-3 Net unchanged or old pricing | Met | **Met** | Plus Net re-checked at submit (`:636-643`). |
| SEC-4 submit fails closed | Met | **Partial** | Tick on: met. Tick off: a draft still carrying lines is not checked (n1). |
| SEC-5 tampering cannot raise Net | Partial | **Met** (inferred, partly tested) | Flags, disabled, hand-typed and forged paths traced above. Flags, disabled and hand-typed are tested; forging is not tested. |
| SEC-6 guards cannot be skipped | Met, conditionally | **Met, conditionally** | Unchanged: depends on the ALV-753 fix in the base. |
| SEC-7 (new) only an authorised, audited person turns the feature on | - | **Met** (stock rights) | System Manager write, change tracking on. DTC's own permission rows not checked. |
| PRIV-1 visibility | Met | **Met** | Recovery query scoped by readable slips. |
| PRIV-2 no pay figure in logs | Not met | **Met** | B1 closed. |
| PRIV-3 HR messages | Met (one gap) | **Met** | The misleading refusal is gone with m2. |
| PRIV-4 minimum data | Met | **Met** | |
| PRIV-5 retention answer | Not met | **Not met** | Counsel C3. |
| PRIV-6 lawful labels | Open | **Open** | Counsel below. |

### Counsel list, updated (each gates DTC switch-on, not the release; owner: Surbhi to send)

1. **C1 Double Deduction.** Unchanged. Is a deduction larger than the absence lawful under s.20(2), as summarised? Or is it a fine under s.19 (approved acts, 3% cap, show cause)? The section text is still not read by me.
2. **C2 the 50% cap.** The recovery warning now judges loans and advances against pay **earned**, and leaves the attendance lines out of both sides. That is a legal reading built into code. Counsel must confirm that attendance lines are not "deductions" for s.18(3), or say they are. "Days Not On Payroll" and "Held Days (Not Paid Yet)" as deduction labels sit in the same question.
3. **C3 retention.** Unchanged: line records and their cancelled versions.
4. **C4 PF, ESI, PT, TDS** (payroll adviser, with the DTC structure read). Unchanged. The tick being off by default means nothing moves until this is answered.
5. **C5 (new, small) the label "Leave Credit Pay"** for an earning paid from leave credits: whether it must be called leave encashment, or treated as such, for wage registers and tax.

### Residual risk, updated (none accepted yet)

| Risk | Kind | Who | When |
|---|---|---|---|
| n1 tick-off underpay | temporary debt; one-condition fix | engineer fixes or Surbhi accepts in writing | before push to dev |
| m4 nine components on every tenant | acceptable simplification | Surbhi | any time |
| Forging `ref_doctype` through the API not proven either way | not checked | security re-check after release, P3 | before DTC switch-on |
| C1-C5 | dangerous if the tick is switched on before they are answered | counsel and payroll adviser, via Surbhi | before ticking the box for DTC |
| DTC's own permission rows on the rule set, Salary Slip, Additional Salary, Salary Component, Error Log | not checked | Surbhi (production read) | before ticking the box for DTC |

**Not checked in this round:** no test run; DTC production permission rows; whether Frappe's REST insert keeps a
read-only `ref_doctype`; the Frappe messages inside an Additional Salary failure traceback.
