# ALV-676 — security and privacy review

**Verdict: PASS with one condition. No Blocker. No P0.**

The condition is one check before release (F1 below): on each tenant, does anybody who
holds **HR Manager** also carry a **User Permission** that narrows which employees they
may see? If yes, the new "left out" list shows them names the report's own table would
have hidden. If no, this change leaks nothing new to anybody.

| | |
|---|---|
| Reviewed | `git diff origin/dev...HEAD`, 5 files |
| Worktree | `/Users/mac/hr-app/.claude/worktrees/slice-104` |
| Branch / SHA | `slice/104-held-days-month-end` at `5fd8ce43e` (rebased on `origin/dev`) |
| Framework source read | `apps/frappe` inside container `a104t-bench` (read-only) |
| Date | 15 December 2026 |
| Risk tier | 1 — it touches pay and personal data |
| Production | Not touched. Nothing read from, run on, or written to any live site. |

---

## 0 · The requirements step was skipped, and what that cost

There is no `01c-security-privacy-requirements.md` for ALV-676. It was handled as a fix,
not through `/slice-start`, so there are no numbered `SEC`/`PRIV` items to mark met or
not met. This review is written on my own lens instead.

**It cost exactly one finding, and it is F1.** The impact analysis says, in §4:

> *"The message names only people already inside the report's own result set, which that
> role may already read."*

That sentence is wrong in one specific way, and it is the way that matters: the people
in the omission list are precisely the ones **not** in the result set. Frappe applies its
one row-level filter (`get_filtered_data`) to the result rows only, never to the message.
A requirements pass would have asked "who may see the new list, and is that the same set
who sees the table?" before the code was written, and that question leads straight to F1.

Everything else a `01c` would have demanded, the engineer did without being asked: no
account number in the message, HTML escaping with a test that proves it, nothing written
to a log, nothing stored, no new query, no `ignore_permissions`. So the skip cost one
P2 finding, not a P0. It is not an argument for skipping it next time on a payroll file.

---

## 1 · Threat model, four lines

1. **Who wants this, and what is the cheapest way?** Not an outsider. The cheapest route
   to employee bank account numbers in this product is already open and unchanged: anyone
   with **HR Manager** opens this report and exports it. The new surface is smaller than
   that — a list of names with no account numbers attached.
2. **Blast radius of one mistake.** One company's payroll run. The underlying query is
   filtered by `filters.company` (`bank_remittance.py:259`), so the message cannot mix
   companies. It is not cross-tenant: tenants are separate sites and separate databases.
3. **What is newly possible?** Reading, on one screen, the names of people in this
   company who have **no bank account on file** or whose **slip is still a draft**.
   That is a fact about a named person that this report did not previously carry.
4. **How would we find out if it went wrong?** We would not. There is no audit entry for
   running this report, and no log line. That is pre-existing (feature-map item A2 is not
   built) and this change does not make it worse — but it is the honest answer.

---

## 2 · Data inventory for the new surface

| What appears | Where | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| Employee ID + employee name | report message, omission block | internal | paying wages (DPDP s.7 employment) | not stored | HR Manager (see §3) |
| The fact "no bank details on the employee record" | report message | sensitive — a financial fact about a named person | same | not stored | same |
| The fact "salary slip not submitted" | report message | internal | same | not stored | same |
| Employee ID + name of people with no IFSC | report message, second block | internal | same | not stored | same — and these names are **already in the table below** |
| Bank account number, IFSC, net pay | report table and export | sensitive / financial identifier | same | not stored by this report | **unchanged by this diff** |

**No new collection. No new storage. No new outbound flow.** The message is built in
memory and returned as the third value of `execute`; nothing persists it (checked: the
diff adds no `frappe.log`, `logger`, `log_error`, `msgprint`, `throw`, `print` or
`sendmail` — grep over the whole diff).

---

## 3 · The five questions you asked

### 3.1 Does anything widen who can see account numbers, or put them anywhere new?

**No.** Verified in code.

- The message carries **only** `employee` and `employee_name`. `named()` in
  `bank_remittance.py` formats `"{employee} {employee_name}"` and nothing else. No
  `bank_account_no`, no `ifsc_code`, no `net_pay`, no `debit_acc_no`.
- The table row, the export and the columns are byte-for-byte the row that was built
  before; the diff moves it out of an `if` and changes nothing inside it.
- Nothing is logged. Nothing reaches an error message, a `message_log` or a traceback:
  the new code raises nothing and catches nothing.

**It slightly reduces where account numbers are stored.** `disable_prepared_report_automation: 1`
stops Frappe flipping this report into background ("prepared") mode. A prepared run writes
the **entire result**, account numbers included, into a private gzipped File attached to a
Prepared Report record (`frappe/core/doctype/prepared_report/prepared_report.py:285-302`,
`is_private: 1`, cleared after 30 days by `clear_old_logs(days=30)`, line 57). Fewer
prepared runs means fewer stored copies of DTC's bank details. That was not the reason the
flag was added, but it is a real privacy gain and worth saying in a questionnaire.

### 3.2 Who can run this report, and is that the same set who should see the list?

**The role gate is tight. The row-level filter has a hole, and that is F1.**

Verified in code, `frappe/desk/query_report.py:23-58` (`get_report_doc`) — two gates, both
must pass:

1. `doc.is_permitted()` — the Report's own roles. `bank_remittance.json` has exactly one
   row: **HR Manager**.
2. `frappe.has_permission("Payroll Entry", "report")` — `payroll_entry.json` grants
   `report: 1` to exactly one role: **HR Manager**.

So on a stock site: HR Manager, plus Administrator. **Not** HR User, **not** Employee,
**not** System Manager. ESS never reaches it — it is a Desk query report.

Two caveats, both named rather than assumed:

- `is_permitted()` reads `Has Role` rows **from the database**, and
  `get_custom_allowed_roles("report", name)` **replaces** that list when a tenant has
  created a Custom Role row for this report (`report.py:140-155`). We already know one
  tenant adds its own role rows (ALV-597, DTC). **Not checked** on any live tenant — I
  have no production access and will not probe it. One read settles it per site:
  a Custom Role record named `Bank Remittance`.
- Custom DocPerm rows can add `report` on Payroll Entry to another role. Same check, same
  "not checked".

### F1 · The message is not filtered the way the table is — **Major, P2**

**Verified in code. Not demonstrated by running.**

`frappe/desk/query_report.py:148`:

```python
if result:
    result = get_filtered_data(report.ref_doctype, columns, result, user)
```

`get_filtered_data` (same file, 946-990) drops rows that fail `has_match` against the
user's **User Permissions** on the doctypes linked from the columns — here Employee and
Payroll Entry. It is applied to `result` only. `message` is passed out untouched at line
160 and rendered as-is.

**The scenario, concretely:** a user with **HR Manager** on, say, the DTC site, who also
carries a **User Permission on Employee** narrowing them to one branch, opens
Payroll → Bank Remittance and picks their company. The table shows only the rows
`has_match` allows. The message above it names **every** omitted person in that company's
payroll run, branch or no branch — their employee ID, their name, and the fact that they
have no bank account on file.

Whether that is live depends on one unverified fact: does any HR Manager user carry such a
User Permission? Memory says DTC does use Employee User Permissions, and that an Employee
permission **restricts** — so it is plausible, not proven. **I could not check it**; it
needs a read on each tenant (`User Permission` rows for `allow` in `Employee`,
`Payroll Entry`, cross-referenced with holders of HR Manager), and that is a production
read I will not make.

**Fail-closed fix, if the check comes back non-empty:** pass the omission slips through
the same match test before naming them, and say in the headline how many were withheld
("146 people are not in this file; 23 of them are outside what you may see"). Do **not**
shrink the message to a bare count — that is the bug being fixed.

**If the check comes back empty on every tenant:** accept in writing, with a named owner
and date, and note that the day somebody adds a branch-scoped HR Manager, this becomes
live with no warning. That is temporary debt, and the test for it would be one case in
`test_bank_remittance_676.py`.

### 3.3 Multi-company and multi-tenant

**Multi-tenant: no exposure.** Tenants are separate sites with separate databases. Nothing
in this diff crosses a site.

**Multi-company: unchanged by this diff, and weaker than it looks already.** Two facts,
both verified in code:

- The report's own queries use `frappe.get_all`, which — per its own docstring,
  `frappe/__init__.py:1383-1384` — *"will **not** check for permissions"*. So no user
  permission and no permission-query condition is applied to the Payroll Entry, Salary
  Slip or Employee reads. The only company boundary is the literal
  `("Company", "=", filters.company)` filter at `bank_remittance.py:259`.
- The company **filter value** is validated by `validate_filters_permissions`
  (`query_report.py:1184-1213` (called at line 286)), but it only inspects `report.filters + js_filters`.
  This report's filters live in `bank_remittance.js`, not in the Report doctype, so
  `report.filters` is empty and the only source is **`js_filters`, which the client
  supplies** (`run()` signature, line 259; `_run` line 283). The Desk UI sends it and is correctly blocked;
  a hand-made call to `/api/method/frappe.desk.query_report.run` that omits `js_filters`
  is not.

So: an HR Manager restricted to Company A, calling the API directly, can read Company B's
remittance rows — **and now also Company B's omitted names**. This is upstream Frappe
behaviour affecting every script report, it predates this change, and this change neither
creates nor widens it. **It is not a reason to hold ALV-676.** It is its own ticket. See F2.

### 3.4 DPDP

- **Lawful basis.** Same as the report has always relied on: processing employees' bank
  details to pay them, under DPDP s.7 "legitimate uses … for the purposes of employment".
  The s.7(i) text was last read on 23 Nov 2026 (baseline §2) — inside 90 days, so I am
  relying on it. **I am not a lawyer**; nothing here needs a new opinion, because there is
  no new purpose and no new data.
- **Minimisation.** The change is on the right side of it: it discloses names, not account
  numbers, to a role that already reads both.
- **Storage limitation / retention.** Nothing new is stored, so nothing new is retained.
  The only at-rest path is the Prepared Report file, which this change makes **less**
  likely and which the framework clears after 30 days.
- **Notice / consent.** No new processing, so no notice change and no consent question.
- **Logging obligation.** None is triggered. CERT-In's logging direction is about ICT
  system logs, not report views. Our own feature-map items A2 (audit ledger) and C1
  (mask bank details, reveal-on-reason with an audit entry) would both cover "who ran the
  bank file and when" — both are marked P0 and **not built**. That gap is pre-existing and
  unchanged. I am not proposing a new log pipeline for this fix; it would be a control
  nobody operates.

### 3.5 PII reaching a log or an exception path

**None.** Verified by grep over the whole diff and by reading the new functions: no
logging call, no exception raised, no exception caught, no string interpolation into a
message that an exception could carry. The pre-existing `KeyError` risk at
`bank_remittance.py:312` (`ifsc_codes_map[slip.employee]`, which raises if an Employee row
has gone) is untouched and would print an employee ID in a traceback — pre-existing, and
tracebacks on this bench write nowhere useful anyway (see the `log_level` point in our own
standing notes). Not a finding against this diff.

---

## 4 · Findings

| # | Level | Urgency | What |
|---|---|---|---|
| F1 | **Major** | **P2** — check before release, or accept in writing | The report message bypasses `get_filtered_data`, the only row filter Frappe applies to report output. A branch-scoped HR Manager would read names the table hides. `frappe/desk/query_report.py:147-161`. Scenario and fix in §3.2. |
| F2 | Minor | P3 — separate ticket, not this slice | Company scope on every script report rests on client-supplied `js_filters`, and the report's reads use permission-ignoring `frappe.get_all`. Pre-existing upstream behaviour; this diff rides it without widening it. `query_report.py:1184-1213` (called at line 286), `frappe/__init__.py:1384`, `bank_remittance.py:251-307`. |
| F3 | Minor | P4 — note it | The message is injected with `$report_message.html(message)` (`query_report.js:2286`). Names are escaped with `frappe.utils.escape_html` and a test proves it. The **headings** are not escaped and pass through `_()`, so a tenant Translation row could carry markup. Only a System Manager can write those, and a System Manager has far shorter paths. Acceptable simplification. |
| F4 | Minor | P4 — note it | With prepared-report automation off, a slow run now occupies a web worker instead of a background job. On a 494-slip run that is a handful of `get_all` calls, so crossing 15 seconds is unlikely. Named as an intentional trade-off in the impact analysis §6A; I agree with the trade. |

**Pre-existing, unchanged, stated for the record (not a finding against this slice):** this
report displays and exports **full employee bank account numbers, unmasked, with no audit
entry**. Feature-map items C1 (mask + reveal-on-reason + audit) and C2 (encryption vault,
100% access audit) are both P0 with an empty status column. If a customer asks "are bank
details masked by default?", today's honest answer is **no**. Owner: the compliance
programme, not this slice.

### Worries (not findings — I cannot yet write actor/state/path/data for them)

- A tenant Custom Role row, or a Custom DocPerm granting `report` on Payroll Entry, could
  put this report — and the new list — in front of a role we did not intend. The mechanism
  is proven (`report.py:146`); whether any tenant has done it is **not checked**.
- If a tenant has raised `bank_ac_no` to a permlevel by hand (DTC has 18 hand-made
  permlevel rows), the report's table would print an account number the same user cannot
  see on the Employee record, because `get_all` ignores field-level rights. Pre-existing.
  **Not checked.**

---

## 5 · What I verified, how

| Claim | Label |
|---|---|
| The message carries employee ID and name only | **Verified in code** — `named()`, `report_message()` in the diff |
| Nothing in the diff logs, throws, prints or emails | **Verified by running it** — grep over `git diff origin/dev...HEAD` for `logger\|log_error\|msgprint\|throw\|print(\|frappe.log\|sendmail`: the only hits are the words inside doc prose |
| A 3-tuple return is safe | **Verified in code** — `ljust_list(res, 6)`, `query_report.py:120`; `message` is position 3 |
| Only HR Manager (plus Administrator) can run it | **Verified in code** — `bank_remittance.json` roles; `payroll_entry.json` has one permission row, HR Manager with `report: 1`; both gates at `query_report.py:41-52` |
| The message is not row-filtered | **Verified in code** — `query_report.py:147-148` filters `result`; line 161 returns `message` untouched |
| `frappe.get_all` ignores permissions | **Verified in code** — its own docstring, `frappe/__init__.py:1384` |
| The message is rendered as raw HTML, so escaping is load-bearing | **Verified in code** — `query_report.js:2286` |
| Names with markup cannot inject | **Verified in code + test** — `escape_html` (`frappe/utils/data.py:1720`) and two tests, one per list, assert `<img` absent and `&lt;img` present |
| Prepared mode would persist the result, including the message, to a private File for 30 days | **Verified in code** — `prepared_report.py:125-126` passes the whole `return_dict`; `create_json_gz_file` at 285-302, `is_private: 1`; `clear_old_logs(days=30)` at line 57 |
| The new tests actually run in CI | **Verified in code** — `ci.yml:640` installs hrms on `test_site`; `ci.yml:699` runs `--app alvoraa_portal --parts 6` |
| 7,411 tests, 1 unrelated failure, on this SHA | **Taken on trust** from the brief. I did not re-run the suite. |
| Whether any HR Manager carries a restricting User Permission on any tenant | **Unknown — I could not check that.** It needs a read on each live site, which I will not do. This is F1's whole condition. |
| Whether any tenant has a Custom Role for this report | **Unknown**, same reason |
| Whether `prepared_report` is already stuck at 1 on a live site | **Unknown**, same reason. Already flagged in the impact analysis §6B as a release step. |

**What must exist for the control to be observable.** The message only appears when a
payroll run has omissions. DTC has **never run payroll from Alvora** (zero Salary Slips),
so on that tenant the warning cannot be seen today no matter how correct it is. A real
demonstration needs: one Payroll Entry with a payment account, at least one submitted
slip, and at least one employee with no `bank_ac_no`. Until that exists, "the fix works"
rests on the unit tests and on reading the loop — not on a screen anybody has seen.

---

## 6 · Subtract pass

I removed from this review: a proposed audit entry for every run of the bank report (no
stated obligation needs it, A2 would cover it properly, and a bespoke one here would be a
log nobody reads); a proposed per-company switch for the message (nothing asks for it); and
a proposed truncation of the list for "data minimisation" (truncation **is** the bug). I
also did not write a DPIA: no new purpose, no new data, no new retention — a DPIA here
would be paperwork, not a control.

I am recommending **no new code** in this slice unless the F1 check comes back non-empty.

---

## 7 · Residual risk

| Risk | Level | Owner | Date | State |
|---|---|---|---|---|
| A branch-scoped HR Manager reads omitted names outside their scope (F1) | Major | **Surbhi** — needs her call after the one-tenant check | 15 Dec 2026 | **Open.** Conditional on a fact I could not check. |
| Company scope on script reports rests on a client-supplied argument (F2) | Minor | Surbhi, as a separate ticket | 15 Dec 2026 | Open, pre-existing, framework-wide |
| Bank account numbers shown and exported unmasked, no audit (C1/C2 unbuilt) | Major, programme-level | compliance programme | 15 Dec 2026 | Open, pre-existing, unchanged by this slice |
| No `01c` was written for a Tier 1, pay-touching change | process | Surbhi | 15 Dec 2026 | Accepted after the fact; it cost F1 |
| The warning has never been seen on a real payroll run | evidence gap | Surbhi | 15 Dec 2026 | Open until any tenant runs payroll with an omission |

**Dangerous debt: none.** Nothing here sits quietly.
