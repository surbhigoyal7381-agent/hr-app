# ALV-676 — senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The change does what it says, the tests are real, and the
exported file is unchanged — but **the one JSON flag that keeps the warning alive will
not reach any existing site**, and one of the four instructions the warning prints does
not work when the user follows it.

| | |
|---|---|
| Reviewed | `git diff origin/dev...HEAD`, 5 files, 5 commits |
| Worktree | `/Users/mac/hr-app/.claude/worktrees/slice-104` |
| Branch / SHA | `slice/104-held-days-month-end` at `5fd8ce43ed9fd83aeaab28b844b6971d3592d6fa` |
| Framework source read | `apps/frappe` v16.33.1 inside container `hrlocal-bench` (read-only) |
| Code run | container `a104t-bench`, site `test_site` (this worktree is bind-mounted into it) |
| Production | Not touched. Nothing read from, run on or written to any live site. |
| Date | 15 December 2026 |

**One correction to the brief, in the first lines, because the source wins.** The brief
says the branch "is freshly rebased onto `origin/dev`". It is not:
`git rev-list --left-right --count origin/dev...HEAD` returns **36 5** — 36 commits
behind. The three-dot diff is still exactly the ALV-676 change (merge-base diff), so what
I reviewed is right. But the 7,411-test evidence was produced on a tree 36 commits behind
`dev`, and a rebase is still owed before any push. Proven, ran this session.

---

## 1 · Blockers (P1 — blocks the release)

### B1 · The anti-timer flag never lands on an existing site, so the warning can still switch itself off

**P1 · BLOCK · file:** `hrms/hrms/payroll/report/bank_remittance/bank_remittance.json:5`

*Inputs / state* → a site that already has the Report record "Bank Remittance" (that is
every site: dev, DTC, Grace, production, and the local bench). The deploy ships the new
JSON and runs `bench migrate`.
*What actually happens* → the flag is **not** written. `bench migrate` calls
`frappe.model.sync.sync_all()` with `force=0` (`frappe/migrate.py:142`,
`frappe/model/sync.py:47-50`). `import_file_by_path` then reads a stored hash **only for
DocType** (`frappe/modules/import_file.py:131-136`) and for everything else falls through
to:

```python
# if hash doesn't exist, check if db timestamp is same as json timestamp
if is_db_timestamp_latest and doc["doctype"] != "DocType":
    continue
```
`frappe/modules/import_file.py:140-142`

`is_db_timestamp_latest` is `file.modified <= db.modified`. This diff **does not bump
`"modified"`** — it is still `"2020-05-28 00:08:08.097494"`. I read the database value:

```
site ppj.localhost → Report "Bank Remittance": modified 2020-05-28 00:08:08.097494,
                     prepared_report 0, disable_prepared_report_automation 0
```
(read-only, `env/bin/python`, container `hrlocal-bench`, 15 Dec 2026)

File timestamp == DB timestamp, so `<=` is true, so `continue`, so the file is skipped.
*Why that is wrong* → the 15-second timer stays armed on every existing site
(`frappe/core/doctype/report/report.py:191-199`, read this session — the condition is
exactly `not self.prepared_report and not self.disable_prepared_report_automation`). One
slow 494-person run sets `prepared_report = 1` for ever, and the report page then refuses
to draw the message at all (`query_report.js:841`, read this session). That is the
author's own §6A failure, shipped live. The fix looks present in the code and is absent
on the screen — the worst shape this bug can take.

**Smallest fix:** one line — change `"modified"` in `bank_remittance.json` to a current
timestamp. Then `is_db_timestamp_latest` is false, the Report re-imports, and the flag
lands. `prepared_report` stays in `ignore_values` (`import_file.py:28-30`, read), so the
re-import still will not reset an already-tripped site — 07-devops-inputs OPS-1's manual
read per site is still needed and is still right.

**This also corrects 07-devops-inputs §1.2**, which states as *Fact*: "So the migrate
**does** set `disable_prepared_report_automation = 1` on every site." It does not. That
document labels the hash-triggered re-import as an *inference*; the inference is wrong,
because no hash is stored for a Report.

**Why no test caught it:** `TestTheMessageCannotBeTimedOut` opens the JSON **file** and
asserts on the file. It can never observe what a site's Report row holds. It is a real
guard against an upstream re-sync, as its docstring claims, but it cannot show this fault.
This is lesson 2 of the September list — ask what must be true in the data for the claim
to be observable. A fresh CI site imports the file for the first time and gets the flag,
which is why every run is green.

---

## 2 · Majors (P2 — needs a written acceptance or a fix before release)

### M1 · "then run this report again" does not work for the people this slice is about

**P2 · file:** `bank_remittance.py:202-205`

*Inputs / state* → 146 DTC staff have no bank details. HR reads the warning, adds the
account number and bank name on the Employee records, re-runs the report.
*What actually happens* → the same 146 are still missing, with the same message.
`Salary Slip.bank_name` / `bank_account_no` are a **snapshot**, copied once:

```python
def pull_emp_details(self):
    account_details = frappe.get_cached_value(
        "Employee", self.employee, ["bank_name", "bank_ac_no", "salary_mode"], as_dict=1)
    ...
    self.bank_account_no = account_details.bank_ac_no
```
`hrms/hrms/payroll/doctype/salary_slip/salary_slip.py:2297-2304`

It is reached only through `process_salary_structure` → `get_emp_and_working_day_details`,
whose docstring says *"First time, load all the components from salary structure"*
(`salary_slip.py:425-426`), and `validate()` calls it **only when the slip has no earnings
and no deductions** (`salary_slip.py:230-232`). Every created slip has components, so a
re-save never re-pulls. The fields are not `allow_on_submit`, and an amended slip copies
its child rows, so amending does not re-pull either. Grep over `hrms` confirms line 2304
is the only place either field is ever assigned.
*Why that is wrong* → the report now hands the payroll person an instruction that cannot
succeed, on the exact reason that accounts for all 146 real people. They do the work, run
it again, see no change, and have no way to understand why. A warning that misdirects is
worse than a count, because it burns the trust the rest of the fix is buying.

Note the contrast, which makes this sharper: the **IFSC** advice *does* work, because
`get_emp_bank_ifsc_code` reads the Employee live (`bank_remittance.py:305-314`). Two
adjacent sentences, only one of them true.

**Smallest fix:** change the sentence, not the code. For example — "No bank details on
the salary slip. Add the account number and the bank name on the Employee record, then
create the salary slips again: an existing slip keeps the details it was made with."
I have **not** verified by running which re-creation route actually re-pulls (deleting the
draft slips and re-creating them from the Payroll Entry is the only one the code supports
— *inferred* from the read above, **not checked** by running it). Worth settling before
the wording is written.

### M2 · The headline counts salary slips, not people, and the report defaults to all time

**P2 · file:** `bank_remittance.py:216-223`, `bank_remittance.js:16-24`

*Inputs / state* → the payroll person opens the report, picks Company, leaves From Date
and To Date empty — they have **no default** in `bank_remittance.js`, so every Payroll
Entry for that company, ever, is in scope.
*What actually happens* → `get_salary_slips` returns one row per slip
(`bank_remittance.py:274-289`), `omissions` holds one tuple per slip
(`bank_remittance.py:77`), and the headline is `len(omissions)`. After twelve monthly runs
DTC's 146 people read as **"1752 people are not in this file."**, each named twelve times
in the scrolling box.
*Why that is wrong* → the single number this fix exists to produce is wrong by a factor of
the number of payroll runs in scope, in the default case rather than an edge case. A
number nobody can reconcile against the headcount is the same as no number.

**Smallest fix:** count distinct `employee` per reason for the headline and the per-reason
count, and name each person once. Four lines. (Or set the two date filters to the current
month by default — cheaper, but it does not fix the double count inside one range that
spans two runs.)

### M3 · A cancelled slip is named as "not in this file" and told to submit itself

**P2 · file:** `bank_remittance.py:149, 199-201`

*Inputs / state* → any correction run. HR cancels a slip and amends it. `check_existing`
ignores cancelled slips (`docstatus != 2`, `salary_slip.py:394`), so the cancelled slip
and the new submitted slip both sit under the same Payroll Entry, and `get_salary_slips`
has no docstatus filter.
*What actually happens* → the person appears **in the file** (new slip) and **in the "not
in this file" list** (cancelled slip), the headline count is inflated by one, and the
advice reads "Salary slip not submitted yet. Submit the slip, then run this report again."
*Why that is wrong* → a cancelled slip cannot be submitted. The same applies to the
**Withheld** status: `Salary Slip.status` options are `Draft / Submitted / Cancelled /
Withheld` (read in `salary_slip.json`), and a Withheld slip is withheld on purpose by the
Salary Withholding feature — telling HR to submit it invites them to undo a deliberate
decision. `test_a_cancelled_slip_is_the_not_submitted_reason` pins this behaviour in
place, so the test agrees with the code and neither agrees with the domain.

**Smallest fix:** put the status in the heading — "This salary slip is not submitted
(status: {0})." — and skip `docstatus = 2` slips, or give them their own reason. Two to
four lines.

### M4 · "Nothing matched" is still silence, and that is DTC's first experience today

**P2 · file:** `bank_remittance.py:190-191`

*Inputs / state* → no Payroll Entry matches: the dates miss, or `number_of_employees` is 0,
or — the one that matters — the entry's **Payment Account is not an Account of type Bank**,
so `get_bank_accounts()` never returns it and `get_payroll_entries` drops the whole run
(`bank_remittance.py:250-260`).
*What actually happens* → `salary_slips` is empty, `omissions` and `no_ifsc` are empty,
`report_message` returns `None`, and the screen shows Frappe's generic "Nothing to show".
Everybody is missing and nothing says so.
*Why that is wrong* → this is ALV-676's own fault at the level above the loop: a whole
payroll run silently absent. And it is what DTC sees **today**: the tenant has zero Salary
Slips (memory, 11 Dec 2026), so until their first run the report this slice just fixed
still says nothing at all.

I verified that the all-omitted case (rows 0, omissions many) **does** render:
`toggle_nothing_to_show` only touches `$message`, never `$report_message`
(`query_report.js:2368-2392`), and `toggle_report(false)` is called only before a refresh
(`:401, :706`). So the empty-table-with-a-warning case is safe. It is only the
nothing-matched case that is silent.

**Smallest fix:** four lines — when `salary_slips` is empty, return a message saying no
payroll run matched, and to check the dates and the Payroll Entry's Payment Account. If
you would rather keep this diff at its approved shape, a ticket is the honest alternative;
say which, because "phase 2 will fix it" is not a plan and this is the same bug.

### M5 · The new list is not row-filtered, the impact analysis says it is

**P2 · corroborates 06-security-review F1 — I verified it independently and agree.**

`generate_report_result` applies `get_filtered_data` to `result` only
(`frappe/desk/query_report.py:118-130`, `:920-964`): User Permission match filters are
applied to the **rows**, never to `message`. So an HR Manager who carries a User
Permission narrowing which employees they may see (DTC uses that pattern) now reads names
the report's own table would have removed. The impact analysis §4 Security says *Neutral*
and justifies it with "The message names only people already inside the report's own
result set" — that sentence is wrong in the way that matters, since the omission list is
by definition the people **not** in the result set.

Scope of the exposure, to keep it proportionate: employee ID and name only, no account
number, no pay figure, one company (the query is company-filtered,
`bank_remittance.py:259`), one role (`roles` has one row, HR Manager), nothing logged,
nothing stored. Not cross-tenant — separate sites, separate databases.
**Ranked P2: accept in writing after the per-tenant check in 06 F1, or filter.** Not a
Blocker, and not a P0.

---

## 3 · Minors and nits

| ID | Level | Finding |
|---|---|---|
| m1 | P4 | **5 new lint errors and a formatter failure.** Pinned ruff 0.6.9 against `hrms/pyproject.toml`: `ruff check` on this directory was clean on `origin/dev` and now returns 5 (4× UP030, 1× UP032); `ruff format --check` said "already formatted" before and "Would reformat" now. Both CI steps are `continue-on-error: true` (`ci.yml:78-84`) so **CI will not go red** — this only grows the 66-violation backlog that comment describes. Ran both versions this session. |
| m2 | P4 | `frappe.db.has_column("Employee", "ifsc_code")` is now called twice per run (`:47` and `:67`). Hoist the `has_ifsc` variable above the column list and use it in both places. |
| m3 | P4 | `block(count, heading, slips)` — `count` is always `len(slips)` at both call sites (`:232`, `:245`). Drop the parameter. |
| m4 | P4 | `NO_IFSC` is a module constant used once, as a key in a dict defined six lines below it in the same function. Inline the heading and delete the constant. |
| m5 | P3 | **An unrelated artifact rides on this branch.** `docs/slices/alv-664-loans-counsel-fixes/00-impact-analysis.md` (+381) is in the diff from commit `80974db81`. Documentation only, no code, but it is not ALV-676 and nobody approved it as part of this change. |
| m6 | P3 | **Do not let `git add -A` sweep the worktree.** `docs/handouts/dtc-held-days-2026-12/` is untracked here and contains `DTC-held-days-as-at-11-Dec-2026.xlsx` — real DTC person-day data by the look of the name. It must stay untracked. Stage by path, as `parallel-work.md` requires. |
| m7 | P4 | Pre-existing, not introduced, worth a ticket: the date filters are **exclusive at both ends** (`posting_date < to_date`, `> from_date`, `:262-265`), so a run posted on the first or last day of the chosen range is silently dropped — the same class of fault as ALV-676. |
| m8 | P4 | Pre-existing: `get_emp_bank_ifsc_code` does `ifsc_codes_map[slip.employee]` (`:312`) with no `.get`, so a slip whose Employee record was deleted crashes the whole report. |

---

## 4 · The four questions you asked

**1 · Is the new test file a real test?** **Yes, and I proved it rather than read it.**
30 tests, run by me on `test_site` in `a104t-bench` (this worktree is bind-mounted there):
`Ran 30 tests in 0.642s — OK`. Then I falsified them: with
`report_message` monkey-patched to return `None` — the report going back to saying nothing
— `TestExecuteWiring` gave `Ran 5 tests … FAILED (errors=2)`, failing on
`assertIn("1 person is not in this file.", message)` and
`assertIn("the bank may refuse them", message)`. So the behavioural half is not hollow.
The 146 case is covered twice (`test_nobody_is_trimmed_out_of_a_long_list`,
`test_nobody_is_trimmed_out_of_a_long_ifsc_list`) and the no-IFSC case four times,
including through the real loop (`test_a_missing_ifsc_is_warned_about_by_the_real_loop`).
The XSS escaping is tested on both lists.

Three gaps: **(a)** the flag test cannot observe B1 (it reads the file, not the site);
**(b)** nothing touches the database — `get_salary_slips`, `get_payroll_entries` and
`get_emp_bank_ifsc_code` are all mocked, so no test proves that a real Employee with no
bank details yields a slip dict with an empty `bank_account_no`. That chain is unchanged
upstream code, so I rank it P4, but it is why M1 went unnoticed: the fixture sets
`bank_account_no` directly and can never show that the field is a snapshot;
**(c)** no test for Withheld, for two slips for one person, or for a cancelled-plus-amended
pair (M2, M3).

The CI-placement reasoning is **proven**: the payroll part runs `--doctype` for six named
doctypes and no reports (`ci.yml:734-738`), and `--app alvoraa_portal --part/--parts 6`
runs this file (`ci.yml:699`). Putting it next to the report really would have left it
green and unexecuted.

**2 · The edge cases the impact analysis did not consider.** Zero slips → M4. Every
employee missing → **safe**, verified in `query_report.js` (the message renders above an
empty table). Partial company → safe, the query is company-filtered. Resubmitted /
amended run → **M3**, and it also inflates M2's count. Multi-month range → **M2**. Add to
these: a slip whose Employee row was deleted crashes the report (m8), and a run posted on
a boundary date vanishes (m7).

**3 · Does the exported file change shape?** **No. Proven by reading.** The `columns` list
is untouched, the row dict at `:84-94` is character-for-character the row that was there
before, and `omission_reason` is logically identical to the old four-way `if` (same four
conditions, same falsy treatment of `debit_acc_no`, which `set_company_account` sets to
`""` when unmatched, `:326-329`). Nobody is added to or removed from the file. The message
is not in the export — `export_query` goes through the same `generate_report_result` and
only `result` and `columns` reach the CSV/Excel — so a person who exports without reading
the screen still gets a short file. That limit is stated honestly in §6.3 and I agree with
the decision not to put rows a bank reads into the file.

**4 · Over-engineering.** **199 lines is not over-engineered, but it is about 10 lines
bigger than it needs to be.** The real figure is **90 lines of code** — the other 59 are a
comment block and docstrings, which in this repo's house style is normal and here is
genuinely load-bearing (the prepared-report trap would be invisible otherwise). Rung on
the ladder: **4, new code** — correctly, because rungs 1-3 cannot return a report message;
the one JSON key is rung 2 and was used. No new DocType, no setting, no flag, no
abstraction, no dependency, no background job, no cache. Deletions available: m3, m4, m2,
and the four pluralisation branches could collapse to one line if you are willing to lose
"1 person" (I would keep them — plain English for the person reading it is worth four
lines).

---

## 5 · Acceptance criteria

**This slice has no `02-functional-spec.md`, so it is unreviewable against numbered ACs.**
The folder holds `00-impact-analysis.md`, `06-security-review.md` and
`07-devops-inputs.md` only — it was handled as a fix, not through `/slice-start`. I walked
the five proof points the impact analysis sets out in §5.3 instead, and say so rather than
inventing ACs.

| §5.3 proof point | Status | Evidence |
|---|---|---|
| 1 · No bank details → absent from data, named in message | **Met** | `test_the_person_left_out_is_not_in_the_file`, `test_the_report_returns_a_message_as_its_third_value` — both run and both fail when the message is removed (I checked) |
| 2 · Full details + Submitted → in data, not in message | **Met** | `test_a_clean_run_looks_exactly_as_it_did_before` |
| 3 · No company account → everyone under that reason | **Met** | `test_no_company_account_is_the_company_account_reason`, `test_the_company_account_outranks_the_others` |
| 4 · Draft slip under the not-submitted reason | **Partial** | Met for Draft. For **Cancelled** and **Withheld** the reason is reached but the advice is wrong — M3 |
| 5 · Nothing wrong → third value empty | **Met** | `test_a_clean_run_looks_exactly_as_it_did_before`, `test_nothing_left_out_says_nothing` |
| §6A · The message cannot be timed off | **Not met** | B1 — the flag is in the file and will not reach any existing site |
| §6.4 · No-IFSC warned as a separate block | **Met** | 7 tests in `TestTheIfscWarning` plus the real-loop test |
| §5.2 · "Every omitted person is named, never truncated" | **Met for slips, wrong for people** | Nobody is trimmed, proven at 146; but a person with two slips is named twice and counted twice — M2 |

---

## 6 · NFRs and the seven dimensions: claimed vs. found

Budgets in `nfr-budget.md` are per-screen query and render budgets; this change adds no
query and no render path, so most rows are reasoned, not measured, and I say so.

| Dimension | Impact analysis claimed | What I found | Verdict |
|---|---|---|---|
| Performance | Neutral — no new query | **Agreed.** No query added; the loop already visited every slip. One extra `has_column` call (m2, cached). Payload grows by the message: ~4 KB at 146 names, ~50 KB at M2's all-time default. Reasoned, not measured. | Pass |
| Security | Neutral | **Degraded, slightly.** The message bypasses `get_filtered_data` — M5. Same role gate, same company, no `ignore_permissions`, no SQL built from strings (grep: none), no client-supplied value picking a doctype or path. | Pass with M5 accepted |
| Reliability | Improves | **Improves, but less than claimed.** The warning exists; B1 means it can switch itself off on every existing site, and M4 leaves one silence untouched. | Fail until B1 |
| Scalability | Neutral to watch | **Agreed for the loop; worse than claimed for the message.** The capped scrolling box handles 146. At the all-time default (M2) the list is unbounded in the number of payroll runs, not just headcount. | Pass with M2 |
| Maintainability | Improves slightly | **Agreed.** Four-way `if` → one named function reading a reason is clearer. Cost named honestly: a fork diff upstream does not have. Adds 5 lint violations to a non-blocking backlog (m1). | Pass |
| Data integrity | Neutral — read-only | **Agreed, proven.** No write, no cache, nothing to invalidate. The report writes nothing. | Pass |
| Compliance / privacy | Neutral | **Partly disagreed** — see M5. Nothing logged, nothing stored, no account number and no statutory identifier in the message (read, confirmed). | Pass with M5 accepted |

---

## 7 · Compliance verification

**Unreviewable on this axis, and that is the gap.** The slice carries no
compliance-impact sub-analysis, because it has no functional spec. I will not improvise
one — that would mean reviewing work nobody wrote. What I can say from reading the diff:
no new personal-data field, no new retention obligation, no export change, nothing written
to a log, no decision record, no AI. `06-security-review.md` carries a data inventory for
the new surface and should be read as the nearest thing to this table.

| Obligation | Mechanism in the diff | Test | Status |
|---|---|---|---|
| Personal data not in a log or an error message | Nothing is logged; the message is returned to the screen only | — (absence; grep over the file: no `frappe.log_error`, no `logger`) | Discharged, by reading |
| No account number in the new surface | The message carries ID and name only (`named()`, `:156-161`) | `test_every_person_is_named_with_their_id` shows the shape | Discharged |
| Untrusted text cannot become markup | `frappe.utils.escape_html` on every name | two `test_a_name_with_markup_in_it_cannot_inject_html` tests, one per list | Discharged |
| Row-level scoping of who may see whom | **None for the message** | none | **Not discharged** — M5 |

---

## 8 · What to delete

- `count` as a parameter of `block()` (m3) — always `len(slips)`.
- The `NO_IFSC` constant (m4) — one use, as a key in a dict six lines away.
- The duplicated `has_column` call (m2).
- `docs/slices/alv-664-loans-counsel-fixes/00-impact-analysis.md` from **this branch**
  (m5) — keep the document, carry it on its own branch, so the ALV-676 diff is only
  ALV-676.
- Nothing else. The comment block earns its 36 lines: without it the next person re-syncs
  this report from upstream and silently loses both the message and the flag.

## 9 · What was done well

- **Finding the prepared-report timer during the build, and writing it up as §6A rather
  than quietly fixing it.** That trap would have made the whole slice useless weeks after
  anyone could connect the two events. It is the single best piece of work in this change,
  and it is why B1 is a one-line fix rather than a re-think.
- **Putting the test where CI actually runs it**, with the reasoning written down and the
  rejected location named. Proven correct against `ci.yml`.
- **Refusing to truncate the list.** "Showing 20 of 146 and hiding the rest is the same
  fault in a smaller size" is exactly right, and the capped scrolling box is the cheap way
  to keep the table reachable.
- **Not touching the four conditions.** The file the bank reads is byte-identical for the
  same input. That is the discipline that makes this safe to ship on a payroll path.
- **Grouping by fix, not by count.** Three reasons with three different owners is the
  distinction that makes the message actionable at all.

## 10 · Confidence

**Proven** (I ran it or read it this session): the full diff; the 30 tests passing in
0.642 s on `test_site`; those tests failing for the right reason when the message is
removed; the two linter runs before and after; the `modified` timestamp on
`ppj.localhost`; `import_file.py`'s skip condition and ignore list; the 15-second timer;
`query_report.js:841` and the zero-row render path; `get_filtered_data`; `pull_emp_details`
and its single call path; `check_existing`'s `docstatus != 2`; the Salary Slip status
options; the CI test placement; the 36-commit gap and what those commits touch (slice 177,
no overlap with any of the 5 files here).

**Inferred:** that deleting and re-creating the draft slips is the only route that
re-pulls bank details (read, not run) — M1's wording depends on it.

**Not checked, and what I would need:** the `prepared_report` and flag values on dev and
on all three production tenants — needs the SSH access 07-devops-inputs was also refused;
whether any HR Manager on any tenant holds a narrowing User Permission (M5's real blast
radius) — needs a read on each live site; whether the 7,411-test figure in the brief is
right — **I did not run the suite and I am not restating that count as mine**; I ran one
module. The brief's single failure is explained, and commit `847ed447f` on `origin/dev`
("the Desk-tile test knows Goal Check-In is closed on Desk on purpose") appears to be its
fix — it is one of the 36 commits this branch does not yet have, so a rebase should turn
it green. *Inferred from the commit message and the file list; I did not run that test.*

**Subtract pass:** I removed a section comparing this to ALV-675/677/678 (out of scope and
already handled in §7 of the impact analysis), a second worked example of the double count,
and three style nits the formatter owns. What is left is 1 blocker, 5 majors and 8 small
things.
