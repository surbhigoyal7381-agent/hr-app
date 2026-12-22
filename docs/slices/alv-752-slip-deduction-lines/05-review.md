# ALV-752 - Senior architect review (step 5)

**Verdict: BLOCK.** The pay sum is right, but a slip that carries any Additional Salary on one of the eight line
components that this engine did not write can never be submitted. The stock Frappe HR "Leave Encashment" is one
such line. Saving the slip again does not help. I proved this with a run that I rolled back. The fix is about
three lines. Three P2 items also need someone to accept them in writing, or to decide them, before DTC goes live.

`BLOCK` here is advice. The owner decides. Nothing was pushed and no source file was changed. The only file
written is this one.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/188-attendance-marks-waiver`, branch
`slice/alv-752-double-deduction-column`, HEAD `4f65c4ba`, diff `81186b6c..HEAD` (14 files, 10 commits, all by the
slice's own agents, no merge commits). Frappe HR source: `hrms/hrms/payroll/doctype/salary_slip/salary_slip.py` and
`payroll_entry/payroll_entry.py`, read inside container `a188-bench`. That container bind-mounts this worktree's
`hrms` and `alvoraa_portal`. I checked the mount with `docker inspect`. Site `fresh748.localhost`.
`origin/dev` is now `1eb3735d`. `git diff --stat 81186b6c origin/dev` on the six files this slice changes
printed nothing, so a rebase brings in nothing on these paths. That is proven for these files only. The 72 other
files that came in are slice 192, ALV-761 and the "One app" work. I did not read them, because they touch none
of the code here.

**Ran myself:**
- `bench --site fresh748.localhost run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_slip_attendance_lines_alv752_qa`:
  last batch `Ran 20 tests ... OK`. My `tail` cut off the first batch (3 tests per the notes), so I did not see those 3.
- A probe script, run with `env/bin/python` inside `a188-bench` and fully rolled back. After it ran,
  `select count(*) from tabEmployee where first_name="Probe"` returned 0. Its output is under B1.
- Nothing else. The tester was running `..._qa_round2` on the same site, so I ran one module only. I did not run
  the other modules. Every other count below comes from the engineer or the tester, and I mark it as theirs.

**No brief, spec, UX or prototype, and no `01c`.** The spec is the owner's answers in the brief to me.
- That gap matters on one axis only: **the compliance axis cannot be reviewed as a traced table.** No AC or
  `SEC`/`PRIV`/`OPS` ids exist to trace.
- There is no new screen, so there is no prototype to compare against. The UX gap does not change the verdict.
- I walk the owner's decisions as ACs below. I have not made up the missing compliance analysis. I list the
  obligations I can see as **unreviewable**.

---

## Blockers

### B1 (P1). A line that this engine did not make, on one of the eight components, refuses the submit for ever

**Proven: code read, plus a rolled-back run.**

**What happens, step by step:**
1. The slip is for a rule-set company. In the same month it carries an Additional Salary whose component is one
   of `LINE_NAMES` and whose `ref_doctype` is not the engine's. Two real ways this happens:
   - stock Frappe HR Leave Encashment writes `ref_doctype="Leave Encashment"`, using the leave type's
     `earning_component` (`hrms/hr/doctype/leave_encashment/leave_encashment.py:188-199`);
   - HR types an "Absence" line by hand.
2. Validate: `_net_without_lines` (`payroll_slip.py:471-477`) takes that row out of "old Net", because it
   filters on component name only, not on `ref_doctype`. Then `_drop_stale_rows` (`:311-318`) drops the row.
   Then `calculate_net_pay` adds it back, because `add_additional_salary_components` re-reads every submitted
   record.
3. So Net never equals `old_net`. The slip always falls back to old pricing. Pay is right, but the lines are not
   there.
4. Submit: in `check_attendance_lines_before_submit`, `carried` (`:567-568`) is built on component name only.
   `engine` (`:578-582`) is built on `ref_doctype = ENGINE_REF`. The two sets never match, so the slip is refused
   at `:590-594`. The refusal says "Save the slip again", and saving again changes nothing.
5. For a slip that is not a whole month, `:569-572` refuses in the same way.

**Probe output** (shared QA fixtures; an engine-free Additional Salary of 1,000 on "Leave Encashment"; two
absent days; April):
```
net 29933.33 old basic 28933.33
rows [('L067 Basic', 28933.33, False, 1), ('Leave Encashment', 1000.0, True, 0)]
REFUSED: ValidationError Probe QA752: the attendance deduction lines on this slip do not match the month's attendance, so it was not submitted. Save the slip again so they are worked out afresh, then submit.
REFUSED after re-save: ValidationError ... (same)
```

**Why it is wrong:**
- A person whose leave is encashed, which is common in a leaver's final settlement, cannot be paid through the
  slip.
- The fix the message gives HR is false.
- The tester's `test_a_line_typed_by_hand_...` stops before submit, so it cannot show this
  (`test_slip_attendance_lines_alv752_qa.py:644-657`).

**Smallest fix:**
- In `_net_without_lines`, `check_attendance_lines_before_submit` (`carried`) and `_drop_stale_rows` (as
  called from `_write_lines`), count only rows whose `additional_salary` is in the engine's own set
  (`ref_doctype = ENGINE_REF`). The red/green path already does it this way, through `live`.
- Add one test that submits with a stock-shaped Leave Encashment record in the month.
- Then run the probe again: it should submit at 29,933.33 with the Absence line shown.

---

## Majors

### M1 (P2). Payroll Entry cannot post a month that uses the new components until each has an account

**Proven: hrms code. Not run.**
- `make_line_components` (`payroll_slip.py:367-377`) creates the components with no `accounts` row.
- `submit_salary_slips_for_employees` submits the slips, then calls `make_accrual_jv_entry`
  (`payroll_entry.py:1674-1696`).
- That calls `get_account` on every component of every submitted slip, and `get_salary_component_account`
  stops with "Please set account in Salary Component Absence" (`:388-403`, `:575-590`).
- In production that exception is caught, and `frappe.db.rollback()` **undoes every slip submission in the
  run**. In a test, `frappe.in_test` skips the rollback.
- The QA Payroll Entry test's fixtures have no accounts on any component, Basic included. So the test passes
  either way and could never show this.

**A decision is needed first:** which ledger account do these lines post to? If they post to a liability
account, the books show money owed to someone for every absence. If they post to the salary expense account,
they act as a contra-expense line.
- Owner: the user, with the accountant.
- Until then, write it on the switch-on list. Not checked: whether DTC's existing components (Basic, Red Value)
  have accounts. If they have none either, this is not new to this slice.

### M2 (P2). The Net guard runs only at draft save. Submit checks Basic less the lines, not Net

**Inferred from code read.** The Net guard is in `_show_whole_basic` (`:543-547`). The submit check
(`:584-594`) proves `Basic shown - lines = Basic earned`, but not `Net = old pricing`. There are two ways a
moved Net reaches submit:
- **(a) The fallback itself throws.** In the Net-mismatch branch, `basic_row.depends_on_payment_days = 0` has
  already been set when `_keep_old_pricing` runs `_write_lines({})`, which cancels Additional Salary records.
  There is no savepoint around that. If a cancel raises, the outer `except Exception` in
  `on_salary_slip_validate` (`:658-661`) swallows it. The draft is then saved priced as whole-month, with the
  Net that the guard had just refused. At submit, Basic less the lines still equals Basic earned, so the slip
  passes.
- **(b) The structure changes between draft and submit.** At submit, Frappe works the components out again from
  the Salary Structure Assignment. A Basic-based PF row added after the drafts were saved is priced on the full
  Basic, and nothing compares Net.

Both paths are rare. But "pay is therefore never different from the old pricing" (docstring `:503-504`) is not
true at submit.

**Smallest fix:** at the end of `restore_draft_pay_before_submit`, or in the new check, refuse if
`flt(doc.net_pay, 2) != flt(draft.net_pay, 2)`. The draft's Net is the one the guard approved. That is one line,
with no new state.

### M3 (P2). The guard protects this month's Net, but not later months' tax

**Proven: hrms code. The effect on DTC is not checked.**
- `get_taxable_earnings_for_prev_period` (`salary_slip.py:1956-1969`) adds up earnings rows with
  `is_tax_applicable=1` from **submitted** slips.
- The new deduction lines reduce that sum only if `exempted_from_income_tax` is set and the tax slab allows
  exemption. `make_line_components` sets neither.
- So every submitted whole-month slip records the full Basic as taxable pay.
- Next month, the guard compares old and new pricing **against the same inflated history**. It passes, and the
  tax comes out higher than today's code would charge.

**Who it affects:** only companies where Income Tax is `variable_based_on_taxable_salary`. DTC lists Income
Tax as 0. Whether that is a fixed 0 or a slab that comes to 0 is not checked. The impact analysis named the
tax adviser (§4 item 3), but the owner's decisions say nothing about it.

**Owner:** the tax adviser and the user.

**Interim:** write it down as a precondition for any rule-set company with taxable staff, including Grace
"later".

### M4 (P2). The legal 50% recovery-limit warning gets looser on every slip with a loss

**Proven: code read.**
- `recovery_limit.result(doc.gross_pay, ...)` (`recovery_limit.py:41-59, 85, 136`) compares loan, advance and
  loss recovery against `gross_pay`.
- Gross now includes the full-month Basic, plus "Leave Encashment".

**Example:** Basic 22,000, 11 of 31 days paid, Basic earned 7,806.45, advance deduction 5,000.
- Today: 64% of gross, shown as "over".
- After this change: 22.7% of gross, shown as "within". Not one rupee of real pay has changed.

**What the docs say:** the impact analysis disclosed this ("loosens", §4 item 4). It is not among the owner's
decisions. Counsel's 50% cap guardrail is the reason the warning exists.

**Owner:** the user, after counsel.

**Smallest fix if wanted:** in `slip_onload`, judge against gross less the eight line amounts, signed. That is a
local change in one function. Otherwise, accept it in writing.

### M5 (P2). On DTC's real data, every slip that owes a leave-credit line is refused at submit

**Inferred from the owner's DTC facts and the code. The tester also states the refusal.**
- DTC's existing "Leave Encashment" has `depends_on_payment_days 1`.
- `make_line_components` never changes an existing component.
- So `_line_problems` (`:385-402`) names that component, the slip falls back, and the submit check refuses it
  (`:574-576`).
- `leave_credit_earning > 0` whenever the credits earned are more than the leave days taken. That is common
  under a days-present credit table (inferred).
- Every QA fixture forces this component to `depends_on_payment_days 0` (`..._qa.py:47-49`). So the shape DTC
  actually has is never tested. This is lesson 3 again: a fixture that writes a state the tenant does not have.

**The decision this needs** (it is the owner's, because she named the component):
- **(a)** Switch "Depends on Payment Days" off on DTC's "Leave Encashment" before go-live. That also changes how
  any stock Leave Encashment record on that component is prorated.
- **(b)** Use a new component, for example "Leave Credit Pay", which is already the report's own column
  heading. That also removes the stock-component clash behind B1.

**My recommendation: (b).** There is also a question for counsel: whether paying out a credit under the label
"Leave Encashment" carries a tax or statutory meaning.

---

## Minors (P3)

- **m1. The report and the slip can disagree on a fallback slip.** When a slip falls back (a formula on Basic,
  a wrong component, B1), the report for the same whole month still shows the "Basic shown" and line columns.
  The slip shows neither. The slip note explains it, but "the report must agree with the slip" holds only for
  Net. *Inferred.*
- **m2. "Days Not On Payroll" covers any day with no Attendance record**
  (`payroll_month.py:358`, `len(verdicts)`), not only days before joining or after leaving. If an active
  employee's attendance is simply missing, their slip says they were "not on payroll". The money is the same as
  today. Ask the owner whether the wording fits. *Proven, code read.*
- **m3. `make_line_components` runs on every tenant** (`after_migrate` and `after_install`), so seven or eight
  components appear on tenants with no rule set. It is harmless, but it is list noise. Doing it only where a
  rule set exists would be smaller. *Proven, `hooks.py` diff.*
- **m4. Basic is found by amount, not by component** (`_whole_month_basic_row`, `:405-416`). It finds Basic
  only where its full amount equals `base` exactly. A structure whose Basic is `base * 0.5` never gets lines.
  That is safe, because pay stays as before. But "the same code path for Grace later" may show Grace nothing.
  Not checked against Grace's structure.
- **m5. The slip now judges the whole month twice on every submit.** `check_attendance_lines_before_submit`
  calls `month_summary` again, and `check_grooming_before_submit` already does the same. On a 534-slip Payroll
  Entry, that is a second full judgement per slip. Not measured. Handing one summary to both hooks (for example
  on `doc.flags`) would halve it.
- **m6. Pay figures in the Error Log.** `_split_shortfall`'s messages carry rupee figures into `frappe.log_error`
  (`:432-443`, logged at `:534-536`). The security review (`06`) already raises this as its blocker, so I do not
  repeat the analysis.
- **m7. Scope.** The impact analysis said "the 188 waiver slice owns `payroll_rules_apply.py`; I would not edit
  it". The diff adds one line there (`:980-981`). The line is right and needed, but it is a file outside the
  approved scope, in another slice's ownership. Tell that slice's owner.

## Nits (P4)

- `payroll_month.py` group lists use the positions `G_*`, with indices 0-3 still bare (`group[3]`, `group[1]`).
  A mix of named and bare indices is easy to misread.
- `assertAlmostEqual(..., 0)` in the edited 067 test (see Q6) accepts up to 0.49 rupees on Net. That is looser
  than the owner's "to the paisa".

---

## AC verification (the owner's decisions)

| # | Decision | Status | Evidence |
|---|---|---|---|
| 1 | Basic shown for the whole month on rule-set companies | **Partial** | Whole-month slips with a Basic row equal to `base` only (`:405-416`). It falls back where Net would move. Tests: tester's 12 shapes, which I re-ran (20 of 20 in the last batch). |
| 2 | Each loss its own line after waive-offs, seven named deductions | **Met** | `ATTENDANCE_LINES` `:98-107`. Waive-off: `_apply_waiver` `:980-981`. Engineer's `test_a_waive_off_takes_its_quarters_out_of_the_lines`. |
| 3 | Extra leave credit as earning "Leave Encashment" | **Partial** | Works on a fixture where the component's flag is off. It clashes with stock Leave Encashment (B1), and DTC's real component is refused (M5). |
| 4 | Net identical to the paisa | **Partial** | At draft save: met (guard `:543-547`, QA every-shape test). At submit: not checked by code (M2). Later months' tax: not guaranteed (M3). |
| 5 | Same code path for any rule-set company | **Met** | Keyed on `rule_set_for(company)` only. No company name in the new code (grep). |
| 6 | No lump line for two-month or part-month slips; priced as today | **Met** | `_is_whole_month` `:480-482`. QA `test_a_slip_over_two_months_...`, `test_a_part_month_slip_...` (both ran green). |
| 7 | Counsel reviews before DTC switch-on | **Unreviewable as code, and a finding.** There is no switch, so **the deploy that reaches DTC is the switch-on**, because DTC has a rule set. Counsel has to answer before the push to `main` carries this. Put that on the release plan. |
| 8 | Approved leave on a special day is never doubled | **Met** | `_credit_for` returns 0 for `on_leave`. `test_an_approved_leave_on_a_special_day_adds_nothing`. |
| 9 | Report gains "Double deduction quarters", "Double deduction" and the line columns, and agrees with the slip | **Partial** | Columns `report.py` `_columns`. They agree on whole months where the slip did not fall back (m1). They are blank for other ranges (D5 fix). |
| 10 | No feature flag, no new DocType | **Met** | Diff. |

## Q3: do the parts add up to the whole? (Inferred: algebra checked against the code)

For one whole month at rate r:
- Each recorded day contributes exactly 1 to `credit_for(0) + held + absent + leave`.
- Unrecorded days go to `not_on_payroll`.
- `short + late + double = quarters_cost_days`, by definition (`payroll_month.py:349`).
- `unpaid - credit_earning = leave days - credits`, because `max(0,x) - max(0,-x) = x`.

So the eight lines add up to `Basic full - Basic earned` exactly, before rounding to the paisa.

**No double counting:**
- `late_days` is measured after the doubled part is removed.
- `doubled_days` is measured on the day's own credit rule.
- Short hours is what is left over. It is never negative, because `_credit_for` never rises as quarters grow,
  and `slab - doubled >= 0` (waiver `min`).
- A held day contributes 0 to every quarter figure.

**Rounding:** the paisa difference goes onto the largest line, within `_tolerance`. In practice that is a few
paise, because paid days move in steps of 0.25. So a slip line can differ from its report column by those few
paise.

## Q2: the mechanism against Frappe HR (Proven: `salary_slip.py`)

- **The row-level flag survives a reprice.**
  - `update_component_row` (`:1768-1856`) copies `depends_on_payment_days` only onto a **new** row.
  - `get_amount_based_on_payment_days` (`:2126-2170`) reads the **row's** flag.
  - So Frappe's second validate at submit keeps Basic whole, and `restore_draft_pay_before_submit` keeps its
    meaning.
- **The D3 re-append works.** Frappe drops a Basic worth 0 (`remove_if_zero_valued`), and the re-appended row is
  then matched by `update_component_row`.
- **Formulas see the full Basic.** `get_data_for_eval` (`:1345-1360`) puts each row's `amount` into the formula
  context. So any formula that reads `BS`, or `gross_pay`, sees the full Basic. The guard catches that for this
  slip. M3 is the case it cannot see.
- **Loan repayment** (`set_loan_repayment`) and the **174/175 advance check** read their own rows only.
  Unaffected (inferred).
- **181:** see M4.
- **Hooks:** `held_day.deduct_held_days` returns for rule-set companies (`held_day.py:741`). Slice 191 has no
  Salary Slip hook in `hooks.py`.
- **Order of `before_submit`:** restore, grooming, the new check, punch_fix, advance. Correct: the new check sees
  the draft's days.
- **Timesheet slips:** not checked. The `_timesheet_component` skip exists, but no test covers it.
- **Payroll Entry:** slips are made through `insert`, then submitted after `get_doc`, so
  `get_doc_before_save` exists. The posting step: M1.

## Q4: things a senior would have expected to see covered

| Item | Status |
|---|---|
| Cancel and amend | Covered. QA `test_cancel_and_amend_...` ran green. |
| Attendance changed after a submit | Same as today: a final slip is never repriced. Nothing new. |
| A component renamed on a tenant | `_line_problems` names the missing component, the slip falls back, and submit refuses. HR is told. Acceptable. |
| Translations / `en.csv` | Not needed: `en.csv` holds only brand renames (59 rows read). |
| Print format and portal | The new rows print by themselves (impact analysis §1.3). The portal's `Why?` returns `from_attendance` for `ENGINE_REF` rows (`pay_api.py:177-178`). Not checked in a browser. |
| "Payment Days" beside a full Basic | Disclosed in the impact analysis. It is cosmetic. It is not in the owner's decisions, so it should go to her as one line. |
| Payroll accounting | **Missed.** See M1. |
| Tax history | **Missed.** See M3. |

## Q6: the older tests the engineer changed

| Test | Change | Honest? |
|---|---|---|
| `test_pay_slip_marks_067` ~`:275` | `net == gross - 300` (2 places) became `net ≈ row["net"]` (**0 places**) | **The intent is honest; the test is now weaker.** The old identity cannot hold under whole-month pricing. But 0 places allows ±0.49 rupees, where "to the paisa" is the rule. It should be `places=2`. |
| `test_pay_slip_marks_067` ~`:335` | Basic and Gross compared to `basic_shown`, and Gross derived from it, delta 0.02 | Honest. Same tightness as before. |
| `test_pay_slip_marks_067` ~`:461` | `month_summary` patched at submit | Honest. The new check reads the month, so the test has to give it the same one. |
| `test_leave_credit_rows_063` `:300` | "No Additional Salary at all" became "no Leave Encashment and no Unpaid Leave" | Honest narrowing. The four unrecorded days now rightly make a "Days Not On Payroll" line, and the guard ("the credit is never paid") is kept. |

None of these edits removes a guard. One loosens a tolerance.

## NFR verification, before vs after

| Dimension | Impact analysis said | What I find in the code |
|---|---|---|
| Performance | Neutral to slightly worse | **Worse, not measured.** Each draft save now runs `calculate_net_pay` twice (three times on a fallback), plus about 10 more reads (`_line_problems`, `_write_lines`, up to 8 `_set_additional_salary` lookups). Each submit adds a second full `month_summary` (m5). No number exists against the 534-slip run. |
| Security | Neutral | **Neutral.** No endpoint. Writes use the existing `_set_additional_salary` and its `ignore_permissions`. The D1 ceiling is back at 2. Error Log figures are left to `06`. |
| Reliability | Better if the guard is built | **Better at draft save. A gap at submit** (M2a: a fallback without a savepoint, under a swallowing `except`). **A dead end** for non-engine lines (B1). **A whole payroll run rolls back** if accounts are missing (M1). |
| Scalability | Neutral to slightly worse | **Slightly worse.** Up to 8 more Additional Salary records per person per month, written only on change. It grows in a straight line with headcount. |
| Maintainability | Better | **Neutral.** One pattern was extended and the parts are well commented. But two meanings of Gross (slip and report) and a guard that checks itself are harder to reason about. The positional group list is fragile. |
| Data integrity | Better | **Better for traceability** (each loss is a named record). **Worse for tax history** (M3) and for the ledger, until accounts are decided (M1). |
| Compliance / privacy | Worse until counsel answers | **Worse, as forecast, plus M4.** M4 was disclosed but not accepted. There is no switch, so counsel's answer has to come before the release, not before a "switch-on". |

## Compliance verification

There are no `SEC`/`PRIV`/`OPS` ids and no compliance sub-analysis in the spec, so this axis is
**unreviewable as a traced table.** That gap is the finding. The obligations I can see, with the mechanism each
has today:

| Obligation | Mechanism in diff | Test | Status |
|---|---|---|---|
| Wages paid exactly as before (Net) | Draft guard `:543-547` | QA every-shape | **Partial** (M2, M3) |
| Legal 50% recovery limit warning | None, and it is loosened | none | **Not discharged** (M4) |
| Taxable income correct on submitted slips | None | none | **Not discharged** (M3) |
| Held days shown as "not paid yet", not as a fine | Component name and `_held_note` text | engineer `test_held_days_are_a_line_named_so...` | Discharged |
| Pay figures kept out of logs | — | — | See `06` |

## What to delete

- Nothing large. Each new function is on the path of a requirement.
- On the subtract pass I removed nothing from the code, though I looked for it. The rounding absorber and
  `_tolerance` are needed for Net to the paisa. `basic_shown` is what makes the report-to-slip agreement
  checkable.
- **Smaller:** limit `make_line_components` to sites with a rule set (m3).
- If M5 goes the way of (b), stop reusing "Leave Encashment" and use a new component. That removes the clash
  behind B1 at its root.

## What was done well

- **The Net guard is checked against Frappe's own result.** It compares old and new pricing of the same slip, so
  the D2 class of formulas (PF on Basic) falls back safely instead of moving pay.
- **`doubled_days`, `late_days` and `quarters_cost_days` all come from one function, `_credit_for`.** That is
  why the parts add up exactly, and why D4 could not happen again.
- **The tester's yardstick is independent:** Frappe's own `base x payment_days / working_days`, not the new code
  checking itself.
- **The report shows blank, not a misleading figure,** on ranges that are not one whole month (D5).

## Confidence

**Proven:**
- B1, by the run.
- M1, M3 and M4 by reading the source lines named.
- The Frappe mechanism in Q2.
- The QA module, by my run (last batch).

**Inferred:**
- M2 (code paths, not run).
- M5 (the owner's DTC facts plus the code).
- The algebra in Q3.

**Not checked:**
- Whether DTC's components have ledger accounts.
- Whether DTC's Income Tax is slab-based.
- Grace's structure.
- Timesheet slips.
- Performance on 534 slips.
- The printed slip and the portal in a browser.
- The other test modules the notes list. Their counts are the engineer's.

**Open questions:**
- **Must know** (these hold the verdict at P2 or above):
  - M1: which account the lines post to.
  - M5: (a) or (b).
  - M4: accept in writing or fix.
- **Should know:** M3, the tax adviser's answer; m2, the wording.

**Who owns each:**

| Owner | Items |
|---|---|
| `hrms-fullstack-engineer` | B1, M2 |
| The user, with the accountant | M1 |
| The user and the tax adviser | M3 |
| The user, after counsel | M4, and AC 7 |
| The user | M5 |

---

## Re-review (22 Dec 2026, round 2 and round 3)

**Verdict: SHIP WITH FIXES.** All earlier P1 and P2 findings are closed in the code, or now sit behind the new
tick, which is off by default. Two small items remain. One is a one-line refusal I recommend before release.
The other can be tracked.

**Where I looked.** Same worktree, branch `slice/alv-752-double-deduction-column`, tip `2099cd00`, rebased on
`origin/dev` `15dffc80`. I read `git diff origin/dev..HEAD`, plus Frappe HR source in `a188-bench`.
**This round I read code only. I ran no tests.** Every pass/fail count in the notes is the engineer's or the
tester's, and I have not checked them.

### Earlier findings

| # | Status | Evidence |
|---|---|---|
| B1 non-engine line refuses submit for ever | **Closed** (proven, code) | `_engine_line_rows` `payroll_slip.py:311-323` keeps only rows whose record has `ref_doctype = ENGINE_REF`. It is used in `_net_without_lines` `:489-494`, in `carried` `:607` and in the submit comparison `:615-630`. A non-engine row stays in Net on both sides of the guard. Stock "Leave Encashment" is no longer in `LINE_NAMES` (`:95`), so the engine never touches it, and Frappe adds it once, keyed by `additional_salary` (`update_component_row`). It is paid once. Tests `test_a_stock_leave_encashment_record_...` and `test_a_foreign_line_is_never_...` (`test_slip_attendance_lines_alv752.py:469-485`) exist. I did not run them. |
| M1 ledger accounts | **Open, but needed only before the tick is switched on.** I agree it is not caused by this slice for DTC, given the coordinator's read: no DTC component has an account. Not checked by me. When accounts are set up, the eight components need one each, and the choice of account (contra-expense or liability) is still a decision for the user and the accountant. |
| M2 Net not checked at submit | **Closed** (proven, code; tests thin) | `:632-641` re-prices a **copy** (`frappe.get_doc(doc.as_dict())`) at the old pricing and refuses if Net differs. I found no way the copy writes anything: `calculate_net_pay` only reads, `set_loan_repayment` does nothing without `lending`, which is not installed, and the copy is never saved. `_keep_old_pricing` now cancels inside a savepoint and raises `LinesStuck` (`:513-531`), and `on_salary_slip_validate` re-raises it (`:714-715`). Thin: `test_a_net_that_moved_since_the_draft_refuses_the_submit` forces the branch by patching `_net_without_lines`. It does not change a structure, so it proves the refusal fires, not that a real structure change is caught (P3). |
| M3 tax history | **Open, but needed only before the tick is switched on.** I agree it is not caused by this slice for DTC (no tax slabs, Income Tax fixed 0, per the coordinator's read). It applies to any tenant with tax slabs that switches the tick on. |
| M4 recovery limit loosened | **Closed** (proven, code). The slip banner: `recovery_limit.py` `_lines_taken_off` subtracts the engine **deduction** lines from gross. Gross less those lines equals pay earned, with Leave Credit Pay counted correctly (the algebra in Q3). The Payroll Entry line: the left join is on `Salary Detail.additional_salary = Additional Salary.name`. That is the primary key, so each row matches at most one record. **It cannot double count.** The scope is unchanged: `row.parent IN (readable)`, the permission-aware subquery, and the joined record is reached only through the row's own link. **It cannot widen across companies or employees.** Still two slip queries. |
| M5 DTC's Leave Encashment flag | **Closed** by option (b): a new component, "Leave Credit Pay" (`:95`, abbreviation `ATLCP`). |
| m1 report vs a fallback slip | Answered by a footer sentence only. Acceptable as P3. |
| m6 figures in the Error Log | **Closed** (proven): the three `_split_shortfall` messages (`:451-461`) and the `LinesStuck` message carry no rupee figure. |
| Security extras | **Done** (proven): `_line_problems` (`:400-420`) checks "Do Not Include in Total" and "Statistical Component". Disabled Additional Salary records are left out in `_write_lines` (`:474`) and in the submit `engine` set (`:620`). |
| Q6 067 test at 0 places | Not re-checked. |

### The tick `show_pay_losses_as_lines` (owner decision (a))

**Off behaves like the base code in the three places that matter** (proven, code):
- **Validate** prices as before. `lines_on` is false, so `_show_whole_basic` is skipped. The Basic row's flag is
  set to 1, which is the structure's own value at DTC.
- **Submit** returns at `:600`.
- **Report:** the line columns are blank, because `whole_month` needs the tick. The 11 AM and Double deduction
  columns are not gated, so they stay filled.
- **The held note** is the base wording (`_held_note(..., False)`).

**The gap you asked about.** A draft saved with lines, then the tick switched off, then submitted with no save
in between, submits as drafted: whole Basic plus lines.
- **Can it be used to submit a tampered slip?** Not in a way that is new. The figures submitted are the
  draft's own figures. A client that edits rows in the submit request (for example the Basic row's "Depends on
  Payment Days") can already do that with the tick off on any slip, today. That is the ALV-753 class of hole,
  not this slice. Inferred, not run.
- **It does break "off = exactly as before", and it skips the Net check.** **N1 (P3, recommend fixing before
  release):** in `check_attendance_lines_before_submit`, when the tick is off and `_engine_line_rows(doc)` is
  not empty, refuse with "Save the slip again, then submit". That is one condition, and it costs nothing on a
  slip with no lines.

### New findings

- **N1 (P3):** above.
- **N2 (P3, inferred):** on a slip with the tick on where no Basic row is found (a part month, or two months),
  `_write_lines` → `_drop_stale_rows` (`:326-333`) still drops a **non-engine** row on a line component, because it
  filters by name. When no engine line existed before, nothing re-prices afterwards (`:552`). The saved draft
  then shows a Net that includes a row it no longer displays. Frappe adds the row back at submit, so the pay is
  right. Only a line HR types by hand on one of the eight components can trigger this. Fix: in
  `_drop_stale_rows`, test `_engine_line_rows` membership instead of the component name.
- **N3 (P4, not checked):** the report reads `rule_set.show_pay_losses_as_lines` as an attribute (report `:54`).
  Between the code deploy and `bench migrate`, the field does not exist yet. `lines_on` uses `.get()` for this
  reason, and the report should too.
- **Hooks after the rebase:** the order is unchanged and right (proven): validate is the engine, then held days.
  `before_submit` is restore → grooming → ALV-752 check → punch_fix → advance check. Both after-migrate and
  after-install lists carry `make_line_components`.

**What to delete:** nothing new. The tick is the owner's own decision, not over-engineering.
