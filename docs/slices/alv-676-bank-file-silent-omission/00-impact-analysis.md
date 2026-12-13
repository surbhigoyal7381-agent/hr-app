# ALV-676 — the bank file drops people without saying so

**Impact analysis and proposed strategy. No code written yet.**
Date: 13 December 2026. Priority raised to Critical on Surbhi's instruction, same day.

Everything below was read this session. What was read is named. What was not
checked is labelled.

---

## 1. The problem, in one worked example

DTC runs payroll for December. 494 active people. The payroll person opens
**Payroll → Payroll Reports → Bank Remittance**, picks the company and the dates,
and exports the file for the bank.

The file has 348 rows. 146 people are not in it.

Nothing on the screen says so. There is no count, no warning, no list. The report
looks like it finished. The payroll person has no way to know the file is short
unless they already know how many people they expected and happen to count the rows.

Those 146 do not get paid, and the first anyone hears of it is when they say so.

### The 146 are real, not hypothetical

Read on the production site `dtc.alvoraa.co` (container `compose-backend-1`) on
13 Dec 2026, read-only:

| | |
|---|---|
| Active employees | 494 |
| With no account number | **146** |
| With no bank name | 146 |
| With no IFSC | 146 |

The three counts are identical, so it is the same 146 people missing all three.

Spread across every branch, so it is not one branch that forgot:

| Branch | Missing |
|---|---|
| DTC Chandigarh Sector 22 | 33 |
| DTC Chandigarh Sector 34 | 28 |
| DTC Delhi | 24 |
| DTC Noida | 23 |
| DTC Pitampura | 22 |
| DTC Ambala | 16 |

Mostly Back Office (59) and Sales (53).

---

## 2. Where the fault is

`hrms/hrms/payroll/report/bank_remittance/bank_remittance.py`, lines 69-87
(read this session, our fork, branch `slice/104-held-days-month-end`):

```python
for salary in salary_slips:
    if (
        salary.bank_name
        and salary.bank_account_no
        and salary.debit_acc_no
        and salary.status in ["Submitted", "Paid"]
    ):
        ...
        data.append(row)
```

Four conditions, checked **per salary slip**. A slip that fails any one of them is
skipped and the loop moves on. There is no `else`.

**The whole file contains no `frappe.throw` and no `frappe.msgprint`** — checked by
grep over the file. So the report has no way to tell anyone anything, by design.

Three different problems all come out as the same silence:

| What is wrong | Who it affects | Where the fix is |
|---|---|---|
| Employee has no bank details | that one person | the Employee record |
| Payroll Entry has no company bank account | **everyone in that run** | ALV-675 |
| Slip is still Draft or was Cancelled | that one person | submit the slip |

They need different fixes, and today they look identical: a missing row.

---

## 3. Functional impact

**Apps reached:** `hrms` only. `alvoraa_portal`, `alvoraa_goals`, `erpnext` are not
touched.

**Callers:** the report is reached from the Payroll workspace
(`hrms/hrms/payroll/workspace/payroll/payroll.json:128`) and is referenced in
`alvoraa_portal/alvoraa_portal/payroll_menu.py` only as a landmark in a comment —
that file places *other* links next to it and does not call it. Grep over
`alvoraa_portal`, `hrms/hrms` and `scripts` found no other reference.

**Personas:**

- **HR Manager** — the only role on the report (`bank_remittance.json`, `roles` has
  one row: HR Manager). This is the persona the change is for.
- **Employee** — cannot open the report and never sees the message. Affected only
  in that they get paid.
- **CXO** — no change. The report is per company and stays per company.

**HRMS domain:** payroll only. Leaves, attendance, appraisals and org structure are
untouched.

**Not exposed on the portal.** This is a Desk query report. ESS does not reach it.

---

## 4. Non-functional assessment

| Dimension | Verdict | Why |
|---|---|---|
| **Performance** | **Neutral** | No new query. The skipped slips are already in memory — the loop already visits every one. Building the message is one pass over a list that is at most as long as the payroll run. |
| **Security** | **Neutral** | Same role gate (HR Manager), same company filter, same rows. The message names only people already inside the report's own result set, which that role may already read. No `ignore_permissions` anywhere in the change. |
| **Reliability** | **Improves** | A payroll run that silently drops people becomes one that says who it dropped. This is the whole point. |
| **Scalability** | **Neutral to watch** | With 146 names the message is long. Capped height with scroll, so a 500-person run does not push the report off the screen. No extra queries as employee count grows. |
| **Maintainability** | **Improves slightly** | The four-way `if` becomes one named function that returns a reason. Easier to read than the condition it replaces. It also adds a diff to our hrms fork that upstream does not have — see risk 6.1. |
| **Data integrity** | **Neutral** | Read-only report. Writes nothing, caches nothing, so there is nothing to invalidate. |
| **Compliance / privacy** | **Neutral** | Employee name and ID appear in a message shown to HR Manager, who already sees both in the report rows. No bank account number, no statutory identifier goes into the message. Nothing is logged. |

Nothing degrades.

---

## 5. Proposed approach

### 5.1 Say who was left out, in the report itself

Frappe query reports may return a **message** that the report page renders above the
table. Proven this session:

- `frappe/frappe/desk/query_report.py:120` unpacks six return values, the third
  being `message`, and passes it out at line 161.
- `frappe/public/js/frappe/views/reports/query_report.js:841` calls
  `show_report_message(data.message)`.

So this needs no new doctype, no new field, no setting and no client-side code. One
extra return value.

The loop becomes:

```python
data, skipped = [], []
for salary in salary_slips:
    reason = omission_reason(salary)
    if reason:
        skipped.append((salary, reason))
        continue
    data.append(row)
return columns, data, omission_message(skipped)
```

`omission_reason` returns one of three plain-English reasons, or `None`.

### 5.2 What the message says

Grouped by reason, because the three have different fixes. Each line names the
person and what to do, following the house rule on error messages:

> **146 people are not in this file.**
>
> **No bank details on the employee record (146).** They will not be paid by this
> file. Add the account number, bank name and IFSC on the Employee record, then run
> this report again.
> HR-0231 Ramesh Kumar · HR-0244 Sunita Devi · … *(all of them, in a scrolling box)*

and, where they apply:

> **This payroll run has no company bank account (all 494).** Set the Payment Account
> on the Payroll Entry, or set the company's default payroll account. *(ALV-675)*

> **Salary slip not submitted yet (3).** Submit the slip, then run this report again.
> HR-0101 … 

Every omitted person is named. The list is **not** truncated — hiding people is the
bug being fixed. It sits in a box with a capped height and a scrollbar so the table
below stays reachable.

When nothing was left out, there is no message and the report looks exactly as it
does today.

### 5.3 Where the test goes — and a trap worth naming

**The obvious place would never run.** The `payroll` CI part
(`.github/workflows/ci.yml:714-739`) builds a second site and runs
`bench run-tests --doctype` for exactly six doctypes: Expense Claim, Employee
Advance, Leave Encashment, Gratuity, Full and Final Statement, Salary Withholding.
**It runs no reports at all.** A test put in
`hrms/.../report/bank_remittance/test_bank_remittance.py` would sit there green and
unexecuted for ever.

So the test goes in **`alvoraa_portal/alvoraa_portal/tests/test_bank_remittance_676.py`**
and imports `execute` from the hrms report. That path runs in CI parts 1-6, and
`test_site` installs hrms (`ci.yml:640`), so the import resolves.

What it proves:

1. A slip whose employee has no bank details is **absent from the data** and
   **named in the message** with the bank-details reason.
2. A slip with full details and status Submitted **is** in the data and **not** in
   the message.
3. A payroll entry with no company account puts every slip in the message under the
   debit-account reason.
4. A draft slip is named under the not-submitted reason, not the bank-details one.
5. With nothing wrong, the third return value is empty.

Each one will be made to fail for the right reason before it is trusted — break it,
watch that test fail, restore it, as §0 habit 5 requires.

---

## 6. Risks and the consequences nobody asked about

**6.1 This edits our hrms fork.** The file is upstream Frappe HR code. Our fork
already carries one commit touching this directory (`416f46978`). A future upstream
merge will have to carry this diff. That is the cost. The alternative — a second
report in `alvoraa_portal` duplicating all of upstream's query logic — is far more
code for the same outcome and would drift. **Recommend editing the fork**, keeping
the diff small and the new logic in two named functions so a merge conflict is
obvious rather than subtle.

**6.2 Migrate does not undo this.** Unlike the workspace link in `payroll_menu.py`,
a report's `.py` file is code in the repository, not a database record, so
`bench migrate` does not replace it. No re-apply hook is needed.

**6.3 The message is not in the export.** A `msgprint`-style message appears on
screen, not in the exported CSV or Excel. Someone who exports without reading the
screen still gets a short file. This fix makes the omission visible to a person who
looks; it does not make the file itself self-describing. **Honest limit, stated
rather than hidden.** Making the export carry it would mean adding rows to the file
a bank will read, which is worse.

**6.4 A blank IFSC — NOW INCLUDED, on Surbhi's instruction (14 Dec 2026).** A slip
with an account number but no IFSC is **included** in the file, with an empty IFSC
column. Most Indian bank uploads need it, so the bank may refuse that row: the money
does not move and the file still looked complete. That is the same fault wearing a
different hat, so the report now warns about it too, as a **separate** block —
these people are in the file, and being in the file is not the same as being paid.

The warning only appears where the site has the `ifsc_code` field at all. It is a
Custom Field created by Frappe HR's India setup, not a standard one. On a site
without it there is no IFSC column in the file to be empty, which is ALV-678's
problem and not this one. A test holds that distinction in place.

**6.5 146 names is a lot of message.** Judged better than a count alone: a count
tells you something is wrong, a list tells you who. The scrolling box keeps it from
swamping the page.

**6.6 This fix does not pay anyone.** DTC still has to collect 146 bank accounts.
The fix makes the gap impossible to miss; it does not close it. The branch
breakdown in §1 is there so that work can be handed out.

---

## 6A. Found during the build: a timer would have switched the message off

**This was not in the approved strategy. It was found while reviewing the code that
was written, and it would have made the whole fix useless.**

Frappe starts a 15-second timer on every script report run. If one run crosses it,
Frappe sets `prepared_report = 1` on the Report record **for ever**:

```python
threshold = 15
if not self.prepared_report and not self.disable_prepared_report_automation:
    prepared_report_watcher = threading.Timer(
        interval=threshold, function=enable_prepared_report, ...
    )
```
`frappe/core/doctype/report/report.py:186-197`, read this session.

And a prepared report never draws a message:

```javascript
if (data.message && !data.prepared_report) this.show_report_message(data.message);
```
`frappe/public/js/frappe/views/reports/query_report.js:841`, read this session.

So on DTC's 494-person payroll, **one slow afternoon would have put this report back
to saying nothing** — the same silence, switched back on by a timer, weeks after
anyone could connect the two. The next person to look would have found a fix that
was present in the code and absent on the screen.

**Fix:** `bank_remittance.json` now carries `disable_prepared_report_automation: 1`.
That field is real — it is on the Report doctype
(`frappe/core/doctype/report/report.json:214`) and it is the exact condition the
timer checks.

**Cost, stated plainly:** a run that genuinely takes more than 15 seconds now makes
the user wait, instead of going away to a background job. Judged worth it — a wait
is better than a warning that disappears. The report makes a handful of `get_all`
calls and no per-employee query, so crossing 15 seconds is unlikely rather than
impossible.

**Guarded by a test** that reads the shipped JSON and fails if the flag is missing.
Not a tautology: the day somebody re-syncs this report from upstream Frappe HR,
which has no such flag, that test fails and says why.

`report_summary` would have survived prepared mode (it is rendered with no such
guard, same file, line 838). Not used — one JSON key is a smaller fix than a second
rendering path, and with the timer off the message is enough.

---

## 6B. Release step: the flag needs a migrate, and one site value may need a look

Two things follow from how Frappe syncs a standard Report, read this session in
`frappe/modules/import_file.py:28-30`:

```python
ignore_values = {
    "Report": ["disabled", "prepared_report", "add_total_row"],
    ...
```

1. **The new flag does reach existing sites, but only on `bench migrate`.**
   `disable_prepared_report_automation` is not in that ignore list, so a migrate
   applies it. A code deploy without a migrate leaves the timer running. **Put the
   migrate in the release steps** — this is not a code-only change.

2. **`prepared_report` is in the ignore list, so a migrate will NOT reset it.** If
   any site already had the timer fire — before this change, at any point in the
   past — that site still has `prepared_report = 1`, and the message stays hidden
   there even after the flag lands. The flag stops it happening again; it does not
   undo it.

**So one read is needed per site before this is called done:**

```
Report "Bank Remittance" → prepared_report
```

If it is `1` anywhere, set it back to `0` on that site. One field, and it is the
difference between a working warning and a warning nobody will ever see.

**Not checked.** I tried to read this on `dtc.alvoraa.co`, `grace.alvoraa.co` and
`alvoraa.co` and the session refused the SSH command as unauthorised access. So the
value on all three production tenants, and on dev, is **unknown**. DTC has never run
payroll from Alvora (zero Salary Slips), so the report has probably never run long
enough to trip the timer — but "probably" is not a reading, and this is a one-field
check.

---

## 7. What is deliberately not in this change

- No change to who may run the report.
- No change to which slips qualify for the file. The four conditions stay exactly
  as they are; only the silence goes.
- No new setting, no per-company switch, no feature flag.
- No fix for the missing company bank account itself — that is ALV-675.
- No fix for the hidden debit-account column — that is ALV-677.
- No attempt to create a missing `ifsc_code` field, or to say it is missing — the
  report has no IFSC column at all on such a site, which is ALV-678.
- No export-side change — see 6.3.

---

## 8. Verification status

| Claim | Status |
|---|---|
| The four-way filter is per slip | **proven** — read lines 69-87 this session |
| No throw or msgprint in the file | **proven** — grep over the file |
| Frappe renders a report message | **proven** — query_report.py:120/161, query_report.js:841 |
| 146 of 494 DTC staff have no bank details | **proven** — read on dtc.alvoraa.co, 13 Dec 2026 |
| The payroll CI part runs no reports | **proven** — read ci.yml:714-739 |
| Frappe auto-enables prepared report after 15 s | **proven** — read report.py:186-197 |
| A prepared report never shows a message | **proven** — read query_report.js:841 |
| `disable_prepared_report_automation` is a real field | **proven** — report.json:214 |
| 30 tests pass, and each fails when its behaviour is broken | **proven** — ran on the slice-104 stack; broke the message, the reason order, the escaping, the truncation (both lists), the IFSC column guard, the IFSC detection and the flag, and watched exactly the guarding test fail each time |
| test_site has hrms installed | **proven** — ci.yml:640 |
| The report has one role, HR Manager | **proven** — read bank_remittance.json |
| Nothing else calls the report | **inferred** — grep over alvoraa_portal, hrms/hrms, scripts found none. Not a proof of absence across the whole bench |
| DTC would actually export this file today | **not checked** — DTC runs no payroll from Alvora yet (zero Salary Slips). This is preparation, not a live outage |
