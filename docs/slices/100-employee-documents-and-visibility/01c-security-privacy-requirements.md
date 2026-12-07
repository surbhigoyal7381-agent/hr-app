---
slice: 100-employee-documents-and-visibility
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-07
ticket: ALV-585
risk_tier: 1 (usage-discipline §1 — personal data, who sees what, retention and deletion)
status: draft, for the product owner
binding_inputs: 00-decisions.md (D1–D13), docs/legal/2026-12-07-counsel-answer-joiner-documents.md
---

# 100 · Security and privacy requirements

All people named here are invented: **Priya** (new joiner), **Arjun** (her store
manager), **Neha** (DTC's System Manager, an IT person), **Meera** (HR).

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`,
branch `alv585-employee-documents` at `a744d2a1`. Frappe and ERPNext source read inside
the local container `hrlocal-bench`, **Frappe v16.33.1**. Production pins **v16.35.0**
(`deploy/Dockerfile:50`, per `07-devops-inputs` §1); I did not read that version.
Nothing was run against dev or production. No production data was queried.

**Labels.** **Proven** = I read that file and line, or ran that command and read the
output. **Inferred** = follows from what I read. **Not checked** = I could not or did
not. `⚠ DECISION` = the product owner must decide. `⚠ COMPLIANCE` = counsel must answer.

**I do not approve anything, and I do not decide points of law.** I am not a lawyer.

**Two departures from counsel are already decided and I do not re-argue them** (D5, D10).
My job is to make them provable. Where I think a control is missing I say so and name
who must decide.

---

## 0 · Read this first — four things, in order

### 0.1 Both manager-side readers ignore field permission levels. **Now proven, not inferred.**

The counsel letter §7 said this was "inferred, not proven" and "the more dangerous of the
two outcomes". It is the dangerous one, and it is true.

The chain, every link read today:

| Step | Where | What it does |
|---|---|---|
| 1 | `alvoraa_portal/leaver_report.py:88` | manager reader: `frappe.db.get_value("Employee", employee_id, list(ticked), as_dict=True)` |
| 2 | `alvoraa_portal/positions_profile.py:115` | Positions reader: `frappe.db.get_value(EMPLOYEE, employee, list(fields), as_dict=True)` |
| 3 | `frappe/database/database.py:517-593` | `get_value` → `get_values`, no permission argument |
| 4 | `frappe/database/database.py:595`, the `frappe.qb.get_query(...)` calls at 649 and 667 | `get_values` builds the query and does **not** pass `ignore_permissions` |
| 5 | `frappe/database/query.py:233` | `get_query(..., ignore_permissions: bool = True)` — the default is **ignore** |
| 6 | `frappe/database/query.py:260` | `self.apply_permissions = not ignore_permissions` → False, so no field filtering runs |

I also grepped `frappe/database/database.py` for `permlevel`, `has_permission` and
`apply_permissions`: one hit in the whole file, `get_descendants_of(..., ignore_permissions=True)`
at line 1416. **Proven: `frappe.db.get_value` applies no permission of any kind.**

**And the lock it bypasses is ours, on every site — not only DTC's 18 hand-made rows.**
`alvoraa_portal/employee_field_rights.py:66-70` puts thirteen fields at permission level 1:
`bank_ac_no, bank_name, iban, ifsc_code, micr_code, ctc, salary_mode, salary_currency,
pan_number, esi_number, provident_fund_account, payroll_cost_center,
employee_advance_account`. Level 1 is HR Manager alone (`LEVEL_1_ROLE`, line 123), the row
is added on every migrate and install (`apply()`, lines 164-171), and **a level-1 row for
any other role is deleted** (lines 181-186). Proven by reading the file.

**So the exposure is sharper than the brief assumed.** If Neha ticks "salary" or "bank
account number":

- Desk, the REST document API and the report view keep hiding it, because they honour
  permission levels.
- **Our own two screens show it**, because they do not.
- DTC's HR will see a field hidden everywhere else appear on a store manager's page, and
  will reasonably conclude the lock held. It did not.

This is **SEC-2**, and until it is fixed the fail-closed default in **SEC-3** applies.

**Date of birth is different and it matters for D7.** `date_of_birth` is at level **2**
(`employee_field_rights.py:57`), and level 2 is read by every role that reads Employee
(lines 146-152). So Arjun can already read Priya's date of birth in Desk today if he holds
Employee read. Ticking it does not create the exposure; it moves it onto a screen he uses.
Salary and bank are the opposite: level 1, genuinely closed everywhere else, and the tick
is a real widening. **Proven.** If the product owner wants to stage D7, this is the honest
line to stage it on — not the product manager's grouping.

### 0.2 A nightly job can unlock a filed document, start a daily email, and nobody decides it

D13 made this a dependency. **The job exists and it runs on a schedule. Proven.**

- `hrms/hrms/hooks.py:353` — `"0 3 * * *": ["hrms.alvoraa_employee_documents.employee_documents.expire_documents"]`
- `employee_documents.py:230-236` — it selects rows whose `expiry_date < today` and whose
  status is `Received` or `Verified`, and sets each to `Expired` with
  `frappe.db.set_value(..., update_modified=False)`. No person is involved. No audit row.

Under D12 plus D13 that one line now does three things on its own, years after the fact:

1. moves a locked document back into a replaceable state (D12 allows replace at `Expired`);
2. starts a daily chase to the employee (D13);
3. puts a standing task on their portal (D13).

**The replace is the dangerous one**, because the copy that turns `Expired` is the copy
that was filed for the statutory register. That is **PRIV-8**, and it is `⚠ DECISION`.

`update_modified=False` also means the row's `modified` stamp does not move, so "when did
this unlock?" cannot be answered from the row. **PRIV-9** fixes that.

### 0.3 The existing document notification already emails every HR Manager on the site, with no company scope

D13 turns this daily. **Proven**, `employee_documents.py:261-300` (`_notify`):

- `hr_users = frappe.get_all("Has Role", filters={"role": "HR Manager", "parenttype": "User"}, pluck="parent")`
  — **no company filter, no branch filter, every enabled holder of HR Manager on the site**.
- recipients = the employee's own `user_id` **plus** that list.
- the subject carries the person's name: `f"{subject}: {emp.employee_name or employee}"`.
- the body lists each `document_type` and its expiry date.
- it writes a `Notification Log` row per recipient **and** calls `frappe.sendmail`.

So today, on a multi-company tenant, an HR Manager of company A is emailed that Priya in
company B has an expired Aadhaar. One email a year is a fault. D13 makes it **one a day**.

Our own rule elsewhere is the opposite: `alvoraa_portal/joiner_housekeeping.py:231-275`
(`_tell_hr_the_documents_went` and `_tell`) names "the REFERENCE and the count, never the
person, never the type and never the file", and uses a `Notification Log` row **and not an
email**, because "an email is a copy we cannot erase". **That rule should bind here too**,
with one exception I argue for in **PRIV-10**: the employee's own reminder about their own
document may name the document type, because it is their own document going to their own
address and a nudge that names nothing is not a nudge.

### 0.4 A leaver cannot see their own documents, so the retention screen can never show the sentence it promises

`hr_api._get_employee` filters `{"user_id": user, "status": "Active"}`
(`hr_api.py:305-313`). **Proven.** So Priya, the day she leaves, loses `get_my_documents`
and `attach_my_document`. The design's line "Due to be deleted on 30 June 2036"
(`01b-ux-design.md` §7.1) can never be shown to the person it is about. Not a leak — the
right direction — but the design says something the code cannot do. **PRIV-13.**

---

## 1 · Does this slice clear the two 082 blockers?

### 082-PRIV-1 — *"The document move does not ship until somebody has counted who can read an `Employee`"*

**Partly, and not by counting.** The count is still not done (OQ-2, open since 4 November).
What this slice can do instead is **make the count stop mattering**, by taking counsel's
option 1: keep the `File` row attached to a parent non-HR logins cannot read, and serve the
bytes only through a logged endpoint. If **SEC-1** passes its door test, the requirement is
cleared on the merits — the answer to "who can read an Employee?" no longer decides who can
open an Aadhaar.

It is **not** cleared if the slice attaches the copy to `Employee` and relies on permissions,
because there is nothing to rely on:

- `Employee Document` is `istable: 1`, its `permissions` array is **empty**, and all
  fourteen field entries sit at permlevel 0 — three are layout breaks, and `attachment`
  and `document_number` are among the eleven that hold data. Proven,
  `hrms/hrms/alvoraa_employee_documents/doctype/employee_document/employee_document.json`.
- A private file's gate ends at the parent's read permission: `File.is_downloadable` →
  `has_permission` → `ref_doc.has_permission("read")`, `frappe/core/doctype/file/file.py:896-897,
  1009-1025`. Proven.
- Our `Employee` `has_permission` hook cannot help: `employee_has_permission` returns
  `True` for every ptype that is not `write`, first two lines of the body
  (`employee_field_rights.py:413-414`). Proven.
- `Employee` has **no** `permission_query_conditions` entry. Proven by enumeration: 11
  entries in `hrms/hrms/hooks.py:155-170`, 13 in `alvoraa_portal/alvoraa_portal/hooks.py:664-701`,
  and `Employee` is in neither.

**So: cleared by SEC-1 if the safe home is built and the door test passes. Not cleared by
anything else in this slice.** The count (OQ-2) is still worth having, because it sizes what
is exposed *today*, before this slice ships.

### 082-PRIV-2 — *"The moved document needs a retention answer"*

**Cleared.** Counsel gave a number and an event on 7 December 2026: **5 years after exit**,
with 5 to 8 typical, and the 45-day clock left on the joining-form copy only
(`docs/legal/2026-12-07-counsel-answer-joiner-documents.md` §1 rows 2 and 3, §2). This slice
builds it as **PRIV-5**: one setting, default 5 years from `relieving_date`, no "keep for
ever" value, a sixth key on the existing daily job, and deleting switched off in release 1.

**One thing 082-PRIV-2 asked for that is still missing and must ship with the clock:** a
hold. There is no hold on `Employee`. Proven: `grep -rln legal_hold hrms` returns nothing;
in `alvoraa_portal` the holders are `Alvoraa Joiner Submission.legal_hold`
(`joiner_housekeeping.py:90`), `Employee Checkin.alvoraa_legal_hold`
(`field_checkin.py:1185`) and expense evidence (`expense_evidence.py:193`). **PRIV-6.**

---
## 2 · Threat model, in four lines

**1 · Who wants this data, and what is the cheapest way to get it?**
Not an outsider. It is the colleague with a valid session. An Aadhaar or PAN image is a
loan application, a SIM swap and an identity. The cheapest route today is not an attack at
all: hold Employee read, open the Desk attachment list on a colleague's record, or paste a
`/private/files/...` URL you saw once. Second cheapest: report view on `Employee`, which
role `Employee` holds (`read: 1, report: 1`, proven in `erpnext/setup/doctype/employee/employee.json`).

**2 · Blast radius of one mistake.**
One tick in one settings card reaches **everybody in a company and branch** on the Positions
side, and every direct report of every manager on the manager side. That is why D9 split the
two keys. One mis-linked invite at hire puts Priya's Aadhaar on a stranger's record — one
person, permanently. The 5-year purge's first run is the only all-tenants-at-once risk, and
it ships with deleting off.

**3 · What does this make possible that was impossible before?**
Identity images held for years instead of 45 days. A manager or a Positions reader seeing
pay, bank, date of birth and document images for the first time. A delete job on employee
records. An employee writing a file onto their own Employee record. A daily email about a
named identity document.

**4 · How would we find out?**
Partly. A document opened through our portal endpoint writes an `Alvoraa Photo Access Log`
row (`employee_documents_read.py:213-264`, proven). A document opened in Desk or by URL
writes **nothing**. A settings change writes a `Version` row and a security-log line
(`settings.py:628-639`, proven). A report-view export writes Frappe's own `Access Log`
(`make_access_log` at `frappe/desk/reportview.py:485`, proven). **The detection gap is the
Desk and direct-URL read**, and SEC-1 closes it by removing the route rather than by
watching it.

---

## 3 · Data inventory

Sensitivity classes used here are the ones the product already has:
`Employee Document Type.category` is a Select of seven
(`Identity, Address, Education, Employment, Statutory, Verification, Company Issued`) and
`people_settings.SENSITIVE_CATEGORIES` (line 73) names five of them as sensitive. **Proven.**
No new classification mechanism is needed, and none should be built.

| Item | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Copied document image — Aadhaar | Identity, **sensitive**, unmasked (D6) | employment + statutory compliance (DPDP s.7(i), per counsel) | 5 years after exit (PRIV-5) | HR roles named in SEC-7; Positions readers only if ticked (D11) |
| Copied document image — PAN, bank proof, passport, others | Identity / Statutory / Verification, **sensitive** | same | same | same |
| `Employee Document.document_number` | Statutory identifier | filing | same | HR only; never in a log, email, notification or model prompt |
| `Employee Document.status`, `received_on/by`, `verified_on/by` | Employment record | proves who filed what, when | same, and never deleted before the image | HR; the employee sees status for their own |
| `ctc` (what the screen calls salary) | Pay, permlevel 1 | payroll | existing Employee retention | HR Manager today; a manager or Positions reader **only if ticked** (D7) |
| `bank_ac_no`, `bank_name`, `iban`, `ifsc_code`, `micr_code` | Bank, permlevel 1 | payment | existing | same |
| `date_of_birth` | Personal, permlevel 2 — **already readable by any role with Employee read** | statutory, birthdays | existing | same, but the tick only changes the screen |
| The choice record (who ticked what) | Personal data **about an HR or IT user** | proving the controller chose (D5) | kept indefinitely, as joiner export rows are | System Manager, HR Manager (same as `Alvoraa Photo Access Log`) |
| `Alvoraa Photo Access Log` rows for document views | Access record naming two people | answering "who opened my Aadhaar" | kept indefinitely (`_write_joiner_row` docstring, 19 Nov 2026 decision) | System Manager, HR Manager, company-scoped (proven: `alvoraa_portal/hooks.py:688` → `register_notice.photo_log_query_conditions`) |
| The D13 reminder | Personal data in a mailbox | nudging the person | an email cannot be recalled | the employee; HR only per PRIV-10 |

**A note on "salary".** There is no `salary` field on `Employee`. The currency field is
`ctc`, labelled "Cost to Company (CTC)" (proven, `employee.json`). Actual pay lives on
Salary Structure Assignment and Salary Slip, which this slice does not touch. The screen
must not say "salary" if it shows `ctc` — it is a different number and HR will be asked to
explain the difference. Wording is the analyst's; the fact is mine.

---

## 4 · Access intent — including who must NOT see what

The analyst builds the permission matrix from this table. "Must not" rows are the ones that
need a test.

| Actor | May | Must NOT |
|---|---|---|
| HR roles named in SEC-7 | open a copied document, one at a time, logged | bulk download or export a set of them (counsel §1 row 6) |
| Payroll / Finance | counsel says PAN and UAN only | everything else — **and we do not meet this; see A3 and SEC-8** |
| The employee (Priya) | see her own list and status; open her own; replace only per D12 | delete anything, in any state; see anyone else's |
| A leaver | nothing (proven: `_get_employee` filters Active) | — |
| Direct manager (Arjun) | nothing by default (D2); only what the manager key grants | the document images (D11: images are on the Positions card only) |
| Positions reader | the ticked fields and ticked document types, inside their own companies and branches | anything outside their scope, and any field not ticked |
| System Manager (Neha) | change both settings | — (she is the controller's agent; D3′) |
| HR Manager | nothing in these two settings — refused on purpose (`people_settings._require_system_manager`, line 76-85; `settings._set_access_setting`, lines 473-481) | change what managers see |
| Guest | nothing | every route in this slice |

**Q6, which roles may open a copied document — not answered, and it is mine to escalate.**

Today there is **no role list** on the document reader. The gate is
`register.may_view()` → `frappe.has_permission("Alvoraa Position", "read")`
(`hrms/hrms/alvoraa_org_structure/register.py:68-72`), plus scope, plus the ticked-type
list. Proven. The nearest existing HR gate is `hr_api._require_hr`, which is
`{"HR Manager", "System Manager"}` and **does not include HR User**
(`hr_api.py:3640-3645`, proven). The design's placeholder says "HR Manager or HR User"
(`01b-ux-design.md` §7.2, flagged there as not read in source).

**⚠ DECISION (Q6).** The enumerated options, and my recommendation:

| Option | Who opens a copied document | My view |
|---|---|---|
| A | `HR Manager` + `System Manager` (reuse `_require_hr`) | **Recommended for release 1.** Nothing new is built, and it is the narrowest set that can do the job. |
| B | A + `HR User` (the 098 role) | Likely what DTC needs day to day. Needs the product owner to say so, because HR User is a wider population. |
| C | A tenant-chosen role list | No. A new setting, and the cheapest rung is already enough. |

**Fail-closed default I will apply until she answers: option A.** A document nobody can
open is a support ticket. A document the wrong person can open is a breach notification.

---

## 5 · Obligations engaged

I verified each against the source named, on the date given. I did not re-verify the
statutes themselves against a primary source in this run — **not checked**, and for anything
going to a customer the baseline owner (me) must re-check before it is quoted.

| Obligation | Source | Date checked | What it binds here |
|---|---|---|---|
| Keep identity and tax documents 5 years after exit | counsel's answer, `docs/legal/2026-12-07-counsel-answer-joiner-documents.md` §1 row 2 | 7 Dec 2026 | PRIV-5, PRIV-6, PRIV-8 |
| The 45-day clock applies to the joining-form copy only | same, §1 row 3 | 7 Dec 2026 | PRIV-5, PRIV-7 |
| No erasure while the statutory purpose stands; only an unnecessary extra document | same, §1 row 4 | 7 Dec 2026 | PRIV-12 |
| Zero access for line managers, store managers, supervisors, peers | same, §1 row 5 | 7 Dec 2026 | **Departed from under D5.** SEC-2, SEC-3, PRIV-3 make the departure provable |
| Payroll / Compliance / Finance see only the IDs they file with (PAN, UAN) | same, §1 row 5 | 7 Dec 2026 | **Not met.** SEC-8, A3 |
| Bulk download and export blocked | same, §1 row 6 | 7 Dec 2026 | SEC-9 |
| Every HR and Payroll view logged | same, §1 row 6 | 7 Dec 2026 | SEC-10 |
| Aadhaar stored and displayed masked unless strictly required for EPFO/UAN | same, §1 row 6 | 7 Dec 2026 | **Not met by design (D6).** PRIV-2 |
| Employee read-only on their own | same, §1 row 5 | 7 Dec 2026 | **Departed from under D10, narrowed by D12.** SEC-11, PRIV-8 |
| Notice at collection must state how long it is kept (DPDP) | `01-product-brief.md` §5 A4, which names `joining.html:279` | 7 Dec 2026 | PRIV-7 |
| 5 years from the end of the wage month (register notice) | memory note `counsel-answers-nov24` | **not re-read in the source this session** | A tenant may need to raise the 5 years; PRIV-5 allows it |

**I did not re-verify the compliance baseline file in this run.** `.claude/context/security-compliance-baseline.md` is mine and its verification dates should be checked before the review round. **Not checked.** Flagging it because I own it.

---

## 6 · Abuse cases

Each is written as *this actor, in this state, calling this path, sees this data.*

| # | Case | What happens today | Requirement |
|---|---|---|---|
| **A1** | **Arjun**, store manager with Employee read, signed in, opens Priya's Employee record in Desk and clicks the attachment | He gets her Aadhaar image. `File.has_permission` ends at `ref_doc.has_permission("read")` (`file.py:1024`), our hook returns True for read (`employee_field_rights.py:413`), and `Employee Document` has no permission rows | **SEC-1** |
| **A2** | Arjun pastes a `/private/files/joiner-...jpg` URL he saw once | Same answer, and **no log row** — `log_document_view` only runs inside our endpoint (`employee_documents_read.py:200`) | **SEC-1**, **SEC-10** |
| **A3** | A plain staff login opens report view on `Employee` and adds the child-table column `Employee Document.attachment` | Role `Employee` holds `read` and `report` on Employee and there is no permission query. Whether the child column is selectable is **inferred, not proven** — it is 082's abuse case A4 and the door test must settle it | **SEC-1**, **SEC-9** |
| **A4** | **Neha** ticks "salary" to help one manager; the Positions card is a different key | With D9 it no longer publishes branch-wide by accident. Without SEC-5's second intersection, a value written straight into `DefaultValue` by any other route still would | **SEC-4**, **SEC-5** |
| **A5** | Neha ticks "bank account number"; DTC's HR believes its own pay lock holds | **It does not.** §0.1: our readers bypass permission levels | **SEC-2**, **SEC-3** |
| **A6** | **Meera** links Priya's invite to the wrong Employee at hire | Priya's Aadhaar lands on a stranger's record. 082 risk 5, now worse because the file is kept 5 years | **SEC-6** |
| **A7** | **Priya** replaces a document that HR already filed | D12 refuses it at `Received`/`Verified` — but **only in the browser**. The server `attach_document` has no status check at all (`employee_documents.py:160-178`) | **SEC-11** |
| **A8** | Priya posts `/api/method/upload_file` with `docname` set to Arjun's employee id | Unknown. `check_write_permission` → `check_permission("write")` on Employee, and role `Employee` has no write (proven, `employee.json`). The `has_upload_permission` hook that erpnext and hrms both register (`erpnext/hooks.py:309`, `hrms/hooks.py:147`) **does not exist in Frappe v16.33.1** — I grepped the whole frappe app for the string and got nothing. So it is dead code and decides nothing | **SEC-12** |
| **A9** | The nightly expiry job unlocks a filed document years later | Proven, §0.2 | **PRIV-8**, **PRIV-9** |
| **A10** | An HR Manager of company A is emailed daily that Priya in company B has an expired Aadhaar | Proven, §0.3 | **PRIV-10** |
| **A11** | A System Manager exports the `File` list or a report view of `Employee` | `File` ships `export: 1` to System Manager only; `Employee` ships `export: 1` to HR User and HR Manager (proven, both JSONs). Frappe writes an `Access Log` row but no masked flag | **SEC-9** |
| **A12** | Guest opens any new route | No new guest route is allowed by this slice | **SEC-13** |

**Worries — not findings.** I cannot yet write the actor-state-path-data sentence for these:

1. Whether a copied document's bytes can be recovered after the invite purge if the content
   hash is missing. DevOps proved the mechanism (OPS-1 / S1-S7); I have not run it.
2. Whether any production joiner `File` row has an empty `content_hash`. I do not probe
   production.
3. Whether a `/private/files/...` URL for a document ever reaches a browser, a log, an email
   or an error page today. The portal hands out the row id, not the URL
   (`employee_documents_read.py:122-126`, proven) — but `get_my_documents` returns the raw
   `attachment` URL to the employee for their own row (`hr_api.py:4184`, proven), and
   `loadMyDocuments` puts it in an `<a href>` (`portal.js:5188`). Own data, so not a leak;
   it is a URL in a DOM and in browser history, and I have not traced where else that
   response goes.

---
## 7 · Security requirements

Every one is traceable to an acceptance criterion by the analyst. Where a requirement
removes something, I say so.

### SEC-1 · A copied document has one door, and it is a logged endpoint

**What must be true.** The `File` row holding a copied document is **not** readable through
the parent record's read permission. Three routes refuse a non-HR login: the portal, Desk,
and a direct `/private/files/...` URL. Counsel's option 1.

**Why it cannot be done with permissions.** Enumerated in §1: no permission rows on the
child table, no read-narrowing hook on the file path, no permission query on `Employee`.
There is nothing to tighten.

**Example.** Arjun, signed in, holding Employee read on Priya, tries all three routes and is
refused all three. Meera opens it through the portal and a log row appears.

**How it is tested.** A door test over **real HTTP on a fresh site**, with four sessions —
store manager, line manager, a peer with no relationship, and an employee — against each of
the three routes. Twelve refusals, enumerated, each asserted on the status code and on the
absence of file bytes in the body. 082 owed this test and never ran it (gap G2). It also
asserts one access-log row for the HR read and zero for the refusals.

**Rung on the cost ladder.** New code. Rejected cheaper rungs: configuration (nothing copies
a file between records); narrowing DTC's own Employee read (breaks the phone directory they
asked for, and is not ours to decide). If the engineer finds the safe home needs a **new
DocType**, they must name why `Alvoraa Joiner Submission` or an existing private parent will
not do, and ask the product owner before building it.

### SEC-2 · A tick must not show a field the rest of the system hides

**What must be true.** Before either settings card offers a permission-level-1 field, the
reader behind it honours permission levels. The thirteen level-1 fields are enumerated in
§0.1. Either the reader stops using `frappe.db.get_value` for them, or it asks
`frappe.has_permission` with the level, or the tick is refused (SEC-3).

**Example.** Neha ticks "bank account number". Arjun opens his team card. Either he sees
nothing, or — if DTC genuinely intends it — he sees it *and* DTC's HR has been told in the
warning that their own level-1 lock does not stop this screen.

**How it is tested.** One test per reader, as a login that holds Employee read but **not**
HR Manager, with the field ticked: assert the response does not carry the value. Plus one
that proves the test can fail — tick it, bypass the fix, watch the value appear. **And it
must run on the pinned production version v16.35.0, not only on v16.33.1**, because my proof
is from the local bench.

### SEC-3 · Fail closed: a tick on a level-1 field is refused until SEC-2 passes

**What must be true.** Until SEC-2's test is green on the pinned version, the picker does not
offer `ctc`, the five bank fields or the three statutory IDs, and the setter refuses them by
name with the reason. D7 says every field is tickable; this is a sequencing control, not a
veto — the fields arrive when the reader is proven.

**Example.** Neha ticks salary before SEC-2 ships. The setter answers: *"This cannot be
shown yet. The page that would show it does not yet respect your own pay locks. Nothing was
saved."* Nothing is saved, and the refusal is logged with its rule id.

**How it is tested.** The existing shape: `off_list` refuses an off-list name and the reader
intersects again (`people_fields.py:211-215` and `allowed`, lines 196-208, proven). One test
asserts the refusal, one asserts nothing was written to `DefaultValue`.

**⚠ DECISION.** If the product owner wants all of D7 in release 1 regardless, she is
accepting that a tick shows a field DTC's own locks hide. That needs her name and a date
(see residual risk R3).

### SEC-4 · Two keys, two refusals, two records — and a tick cannot save without its record

**What must be true.** `alvoraa_manager_sees_team_details` and
`alvoraa_positions_profile_fields` stay separate (D9). Both are System-Manager-only. A save
writes its record **in the same transaction**, and a failed record write means nothing is
saved.

**What already exists, proven.** `settings._set_access_setting` refuses a non-System-Manager
and logs it (lines 473-481), and on a real change inserts a `Version` row holding
`[[key, old, new]]` **before** `frappe.db.set_default` in the same transaction
(lines 628-639). Both keys are already in `ACCESS_GRANTING` (lines 290-303) and both have a
rule id (`RULE_FOR_KEY`, lines 310-329). So the "no change without a record" half is already
built and must not be rebuilt — see PRIV-3 for the three things the record is missing.

**Example.** Neha changes the manager key. One `Version` row names
`alvoraa_manager_sees_team_details`. Nothing in it can be read as a statement about the
Positions key.

**How it is tested.** Save each key, assert exactly one row naming that key and none naming
the other; make the record insert raise and assert `frappe.db.get_default(key)` is unchanged.

### SEC-5 · The reader intersects again, after the allow-list is widened

**What must be true.** Widening `MANAGER_SEES_FIELDS` and `POSITIONS_PROFILE_FIELDS` must not
remove the second intersection at the reader. `people_fields.allowed()` is called by both
the setter and every reader today (`leaver_report.py:85`, `positions_profile.py:68`, proven).
That is the half that survives a future UI and a value written straight into `DefaultValue`.

**Also: two sentences become false in the same release.** The refusal text at
`settings.py:493-497` ("Pay, bank details, identity numbers, date of birth and personal
contact details are never shown or opened here") and the `LABELS` entries at
`settings.py:363-371`. Proven. They must change with the code, not after it.

**How it is tested.** Write an off-list and an on-but-unticked name straight into
`DefaultValue` and assert each reader returns nothing for it. Plus a string test that the
false sentences are gone — the 078 pattern, which already bans "hidden", "protected" and
"secure" about unticked types.

### SEC-6 · The hire confirm names the person **and** the documents

**What must be true.** Before the copy runs, the confirm names the Employee and lists the
documents by type. The payload carries the employee it named.

**Example.** *"Priya Nair's 3 documents are copied to her record: Aadhaar, PAN, Bank proof."*
Meera sees "Nair", not "Nayar", and stops.

**How it is tested.** A test presses the real confirm path and asserts the payload carries
the named employee (the 28 Oct rule: test what it sends). One test that a refusal copies
nothing. A3 of 082 is the worst outcome in this slice and the confirm is one line.

**Recovery is not specified anywhere.** If a document lands on the wrong person, who
un-copies it, and does the audit row say it was a misfile? **⚠ DECISION**, and it is small:
HR deletes the row, and the deletion writes an access-log row with a reason.

### SEC-7 · One named role set opens a copied document, and it is enumerated in code

**What must be true.** The role set is a named constant, not a comment, and one function
decides it for every surface — the list, the open, and anything added later. Q6's option A
until the product owner says otherwise: `{"HR Manager", "System Manager"}`.

**How it is tested.** A table test over every endpoint that can reach a copied document,
one row per role in and out of the set. A test that fails if the doctype or the reader is
named anywhere outside its own module — the `plans.py` SEC-7 pattern (proven,
`plans.py:14-16`).

### SEC-8 · We do not meet counsel's payroll rule, and the product says so rather than claiming otherwise

**What must be true.** Counsel's §1 row 5 gives Payroll, Compliance and Finance only the IDs
they file with. We have no payroll-scoped document role and are not building one (the brief
cut it). So **no screen, release note, questionnaire answer or customer sentence may claim we
restrict payroll to PAN and UAN.** The gap is recorded here and in `questionnaire-answers.md`.

**A3 — I could not verify it, and I will not assert it.** The claim "DTC's payroll people
hold HR Manager" comes from a memory note. Verifying it needs a read-only query on DTC's
site, which is production. **I do not probe production.** What I would need: someone running
`frappe.get_all("Has Role", filters={"role": "HR Manager", "parenttype": "User"}, pluck="parent")`
on a restored backup and pasting the output, or the product owner's go-ahead for a read-only
count. Until then A3 is **unverified**.

**How it is tested.** A string test that no shipped text claims a payroll restriction. The
A3 question is evidence, not a test.

### SEC-9 · Bulk download and export: the routes, enumerated, and what happens to each

Counsel §1 row 6 says bulk download and export are blocked. The brief said the routes were
not listed. Here they are. All five read in the source today.

| Route | State today | Requirement |
|---|---|---|
| Our portal endpoint `open_employee_document` | One file per request, rate limited to 60/hour/user, logged (`employee_documents_read.py:131-212`, proven) | Keep. **No "all documents" endpoint may be added** — the docstring already says why |
| `frappe.desk.reportview.export_query` on `Employee` with child columns | `Employee` ships `export: 1` to HR User and HR Manager (proven). Writes an `Access Log` row (`reportview.py:485`) but no masked flag | **Remove `export` from the child-table column path, or accept in writing.** My recommendation: the attachment URL column must not be exportable. ⚠ DECISION if that cannot be done cheaply |
| `File` list view / report view | `export: 1` and `report: 1` to **System Manager only**; role `All` has read with no export (proven, `file.json`) | Acceptable. Record it as "System Manager can, and it is logged" — not as "blocked" |
| `frappe.client.get_list` on `Employee Document` | Child table, no permission rows. 082 named this door (A4) and it predates us | The door test settles it. If it serves rows, that is a finding for the product owner before the copy ships, not a test to soften |
| `/api/method/upload_file` and `download_file` | Generic Frappe endpoints | SEC-1's door test covers `download_file` with a document URL |

**Already closed, and must stay closed:** `Employee Self Service` loses `share` and `export`
on `Employee` on every migrate (`employee_field_rights.py:173-178`, proven). A test must pin
that, because it is the one place a manager's CSV of their reports was stopped.

**How it is tested.** One test per route in the table, as an HR login and as a non-HR login.
The honest claim we may make afterwards is **"no bulk export through the product, and a Desk
export by a System Manager leaves an `Access Log` row"** — nothing stronger.

### SEC-10 · Every document read through the product writes a row, and the Desk gap is closed by removing the route

**What must be true.** The access-log row keeps its existing shape: who, when, whose
document, which **type** — never the file, the URL, the document number or any value from
the document (the field description says exactly this, proven in
`alvoraa_photo_access_log.json`). One row per viewer per document per day. Never a person's
own view. `source` gains no new option unless a genuinely new kind of looking appears; the
existing `Employee document` option fits.

**The Desk and URL gap is not closed by logging. It is closed by SEC-1.** A route we cannot
log is a route we remove.

**One thing to fix while here.** `log_document_view` swallows every exception
(`employee_documents_read.py:260-264`, proven) so that bookkeeping never stops somebody
working. That is right for a read. It is **wrong for an export**, where
`joiner_invite.log_an_export` refuses the export if it cannot record it
(lines 829-877, proven). Keep the two opposite on purpose, and say so in the code, because
somebody will try to align them.

**How it is tested.** Open a document as HR and assert one row with the five fields set and
the type named; open it twice and assert still one row; open your own and assert none.

### SEC-11 · D12 is enforced on the server, not in the browser

**This is a real hole today, proven.** `get_my_documents` computes
`can_upload = (collect_from == "Employee") and status != "Verified"` (`hr_api.py:4192`), and
that flag only draws the button. The server `attach_document` checks **ownership and
`collect_from`, and nothing about status** (`employee_documents.py:160-178`). So a crafted
POST to `attach_my_document` replaces a `Verified` document today.

**What must be true.** `attach_document` refuses unless the status is one of `Pending`,
`Rejected`, `Expired` — which is exactly the existing constant `OPEN_STATUSES`
(`employee_documents.py:18`, proven). The refusal is explicit and logged. The employee can
never delete a row or a file, in any state, by any route. And the rule is written once, as
"can the employee act on it?", so D12 and D13 cannot drift apart.

**Also note `collect_from` defaults to `"Employee"`** (proven, `employee_document_type.json`),
so a document type created without thought is employee-replaceable. The default is not ours
to change in this slice, but the spec must say that a copied joiner type's `collect_from`
decides whether Priya ever sees a Replace button.

**Example.** Priya's passport is `Received`. She posts `attach_my_document` by hand. The
server answers *"HR already has this document. Ask HR if it needs changing."* and nothing
changes.

**How it is tested.** Five tests, one per status, calling the **server endpoint** and
asserting the stored `attachment` value — not the button. Plus one that a delete attempt is
refused in all five states.

### SEC-12 · An employee may only attach to their own record

**What must be true.** A file posted to `/api/method/upload_file` cannot land on another
person's Employee record.

**What is known.** `check_write_permission` → `frappe.get_lazy_doc(..., check_permission="write")`
(`frappe/handler.py:174-175, 221-235`, proven), and role `Employee` has no `write` on
`Employee` (proven, `employee.json`). The `has_upload_permission` hook that both erpnext and
hrms register does **not exist in Frappe v16.33.1** — the string appears nowhere in the
frappe app (grepped the whole tree). So it decides nothing, in either direction, and the
comment that implies otherwise should go.

**Inferred, not proven:** how the existing employee upload passes the write check at all.
The engineer must establish that before D10 ships, because the answer decides whether the
check also stops a *different* docname.

**How it is tested.** As Priya: post `upload_file` with `docname` = Arjun's employee id, and
assert no `File` row exists with `attached_to_name` = Arjun. Then the same with her own id
and assert it works.

### SEC-13 · No new surface

**What must be true.** This slice adds no guest route, no page a person without a login can
reach, no self sign-up, no new role, and no new whitelisted endpoint that returns a file URL.
The only public page in the product stays `joining.html`, and the joiner-form switch
(`alvoraa_joiner_form_on`) is untouched.

**This is the `new-frappe-app-checklist` row** and the answer is: **no app is installed by
this slice**, so public pages, guest access, self sign-up and new roles are all "none".
Written down because the step is never skipped.

**How it is tested.** The repository check that counts whitelisted endpoints and guest
routes, run before and after; the diff must show no new `allow_guest=True`.

### SEC-14 · The document images tick on the Positions card keeps all five existing checks

**What must be true.** D11 puts document images on the Positions card only. The existing
endpoint's five checks stay in their existing order: page permission, **scope before the
ticked-type check** (so a refusal does not reveal whether a type was ticked), parent match,
ticked type, plan. All five are in `open_employee_document` today
(`employee_documents_read.py:163-192`, proven) and the order is load-bearing.

**How it is tested.** The 078 tests already cover this. One new test: a copied document of an
unticked type is refused with the same wording as a scoped-out one.

---
## 8 · Privacy requirements

### PRIV-1 · Every newly visible field and every copied document has a class, a purpose and a retention answer before it ships

**What must be true.** The data inventory in §3 is complete at spec time. A field offered in
either picker with no row in it is not offered. A document type with no `category` inherits
the loosest treatment, so a blank category counts as sensitive.

**Example.** DTC adds a document type "Police verification" with no category. It is treated
as sensitive: not offered on the Positions card by default, and listed as sensitive in the
warning.

**How it is tested.** A test that every name in both allow-lists appears in a single table in
the spec, and a test that a blank `category` is treated as sensitive by
`people_settings.SENSITIVE_CATEGORIES`.

### PRIV-2 · Aadhaar is copied unmasked, and we say what that costs

**The decision is D6 and I do not re-open it.** What it costs us, plainly:

1. **We fail counsel's §1 row 6** unless the EPFO/UAN exception covers DTC. That is
   `⚠ COMPLIANCE`, it blocks lifting the legal hold on any invite holding an Aadhaar, and
   it is already recorded in `00-decisions.md`.
2. **An unmasked Aadhaar image is the highest-value single item in this product.** One leaked
   file is a reportable personal-data breach and a CERT-In clock measured in hours.
3. **It cannot be undone.** An image already sent unmasked stays unmasked. There is no
   retro-fix and no masker (proven: the only Aadhaar control is the sentence at
   `www/joining.html:226` asking the joiner to fetch UIDAI's own masked copy).

**What must be true for it to be defensible.**

- Nothing on any screen implies we mask anything. The hire screen says *"Aadhaar — copied as
  sent. Not masked."*
- The joiner's own notice says it before collection, not after (PRIV-7).
- SEC-1 holds, so the file has one logged door.
- Counsel's written confirmation that the exception covers DTC is on file **before** the hold
  comes off those invites.
- The privacy notice says we hold an unmasked identity image and why.

**How it is tested.** A string test that "masked", "hidden", "protected" and "secure" do not
appear about an Aadhaar copy — extending the test that already bans three of those words for
unticked types. The counsel confirmation is evidence, dated, in `docs/legal/`.

### PRIV-3 · The record of the choice — exactly what it must hold

**D5 holds only if we can prove the controller was told and chose anyway. D8 says a record
that the warning was *shown* is enough.** I accept that and specify the record.

Already there, and not to be rebuilt (`settings.py:628-639`, proven): a `Version` row with
`ref_doctype = "DefaultValue"`, `docname` = the key, `data = [[key, old, new]]`, `owner`,
`creation`, written in the same transaction, plus a security-log line
(`_log_access_change`, lines 684-700).

**Three things it does not hold, and they are what makes it trustworthy:**

| # | What to add | Why |
|---|---|---|
| 1 | **The audience count at that moment** | "41 managers" or "7 people, for all 312 in their company and branch". A count worked out later is a different number. The Positions count already exists: `people_settings.position_readers()` returns people and roles (lines 255-270, proven). **The manager count does not exist** — R2 is open and the analyst must define what counts as a manager |
| 2 | **The warning wording version** | The designer raised it and D8 does not list it. **My recommendation: yes, and it is one short string.** Without it, "she was told" is a claim about a sentence nobody can reproduce. A year from now the wording will have changed and the row will no longer say what she read. ⚠ DECISION |
| 3 | **That the warning was shown** | A `Version` row proves a change, not that a warning preceded it. One flag, written by the same request that rendered the panel |

**Where it lives.** A `Version` row cannot carry extra fields. The cheapest honest home is
the table that already holds "who looked at a face" and "who looked at a document" —
`Alvoraa Photo Access Log` — whose `source` field is a Select and already carries nine
options including three about joiner exports and purges (proven). A tenth option, for
example "Visibility choice", is **one option on an existing field**, not a new DocType. The
row would carry `viewed_by` (who chose), `viewed_at`, `reference_name` (the settings key),
and the fields, count and version in a text field.

**⚠ DECISION.** That table's `document_type` is a Link to `Employee Document Type` and the
row names no field list today, so one text field has to be added to it. If the product owner
prefers a small table of its own, say so — but the brief already accepted that as the one
new-table reason, and I think the existing table is cheaper and keeps one place to look.

**Example row.** *Neha Rao · 12 Jan 2027 11:04 · `alvoraa_manager_sees_team_details` ·
added: bank account number · 41 managers, about 5 people each · warning v1 · shown: yes.*

**How it is tested.** Save a sensitive tick and assert one row with all six parts set. Make
the row insert raise and assert the setting did not change. Save a non-sensitive tick and
assert no warning flag is claimed.

**What the record does not prove, and we must never say it does.** It proves she was
**shown** a sentence. It does not prove she understood it, and it is not consent from the
employee. If anyone writes "informed consent" about this row, that is wrong.

### PRIV-4 · The warning names its own audience, its own number, and what it does not change

**What must be true.** Two panels, two audiences, two numbers (D9, `01b` §12.2). Each one
names the field in plain words, who will see it, how many people that is, and what the tick
does **not** change. Each number is read from the server at the moment the panel is drawn —
a figure worked out in a browser is a figure a browser can be wrong about
(`position_readers` docstring, proven).

**The sentence about what it does not change must be true after SEC-1.** Today's honest
sentence is *"It does not change who can open it in Desk or from a file link."* If SEC-1
closes those routes for documents, that sentence is wrong for documents and right for
fields. Two sentences, then — not one reused.

**How it is tested.** Assert the rendered panel contains the server's own count; change the
audience and assert the panel changes; a string test for the forbidden words.

### PRIV-5 · One retention setting, 5 years from exit, and the first release counts only

**What must be true.**

- One new settings key, default **5 years from exit**, a tenant may raise it to 8 and may
  not go below 5. It follows the existing pattern: range-checked in `_set_access_setting`,
  **no blank and no "for ever" value** (the `_DAYS` block, `settings.py:549-568`, proven).
- "Exit" is `Employee.relieving_date`. **An Employee with no `relieving_date` is never
  touched.** Whether DTC fills it is **not checked** (Q8).
- A sixth step on the existing daily job `joiner_housekeeping.run_daily`. No new scheduler
  entry.
- **Release 1 counts and does not delete.** Deleting is a second switch.
- Deletes use `delete_permanently=True`, so Frappe keeps no `Deleted Document` copy
  (inferred from the existing `delete_the_documents` call; DevOps marked it not checked).

**Example.** Priya leaves on 30 June 2031. Her documents become eligible on 30 June 2036.
On the first night after release the job logs "0 eligible" at DTC, because DTC went live in
October 2026.

**How it is tested.** A test with a leaver 5 years and 1 day past exit and one 4 years past:
the first is counted, the second is not. A test that a blank `relieving_date` is never
counted. A test that the delete switch off means nothing is deleted.

### PRIV-6 · A hold on the Employee, and the purge respects it

**What must be true.** One checkbox on `Employee`, filtered in the job exactly as
`_todo()` filters the invite (`joiner_housekeeping.py:88-91`, proven). Nothing is deleted
for a held Employee, and the job says how many it skipped.

**The name and the pattern already exist.** `alvoraa_legal_hold`, a Custom Field created by
`create_custom_fields` in an `after_migrate`, default 0, additive — the same field name and
read pattern used on `Employee Checkin` (`field_checkin.py:1185`) and by
`expense_evidence.py:193`, which says in a comment that the name is shared "so one grep
finds every holder". Proven. Use that name. **Rung: customisation, not a new DocType.**

**Example.** Priya raises a grievance about her rating in 2036. HR ticks legal hold on her
Employee record. The job skips her for as long as it is ticked.

**How it is tested.** Tick it on an eligible leaver, run the job, assert nothing was deleted
and the skip is counted.

### PRIV-7 · The joiner's own notice changes in the same release

**What must be true.** `www/joining.html:279` tells Priya that a photo of an identity card
"is deleted sooner". After this slice the copy on her Employee record is not. **A person must
be told at collection how long it is kept.** The sentence changes in the same release as the
copy — not in the next one.

**How it is tested.** A string test on the rendered joining page asserting the new sentence
and the absence of the old one. The analyst writes the words; counsel should see them
(`⚠ COMPLIANCE`, low — it is a factual statement, not a legal opinion).

### PRIV-8 · A document that was ever filed is added alongside, never replaced ⚠ DECISION

**This is the D12 gap, and §0.2 proves it is a job that opens it, not a person.**

**What must be true.** If `received_on` **or** `verified_on` has ever been set on a row, a
later upload by the employee is **added as a new row or a new file alongside**, and the
earlier file is kept until its own 5-year clock runs out. The employee sees the current one.
HR sees both. Nothing the employee does ever destroys a filed copy.

**Why it matters.** Counsel's 5-year rule is about keeping **what was filed**. Today
`attach_document` overwrites `row.attachment` and **clears `verified_on` and `verified_by`**
(`employee_documents.py:169-175`, proven). So a replace does two kinds of damage: the
checklist stops pointing at the filed file, and the record of who verified it is erased. The
old `File` row itself is not deleted by that function — I read the whole module and there is
no `delete_doc` in it — so the bytes survive, orphaned, with nothing pointing at them. **That
is worse than deleting it**, because HR cannot tell which of two files was the one filed.

**Example.** Priya's passport was `Verified` in 2027 and filed. In 2030 it expires, the 03:00
job marks it `Expired`, and she uploads her new passport. The 2027 scan stays on her record,
marked as the one filed, until 2036. Nobody has to remember.

**How it is tested.** Set `verified_on`, move the row to `Expired`, upload as the employee,
then assert: the old `file_url` is still reachable by HR, the new one is current, and
`verified_by` for the old copy is still readable.

**Status: not decided.** The product owner has not ruled. **Fail-closed default until she
does: the employee cannot replace a row that has ever been `Received` or `Verified`, even at
`Expired`.** That is one extra condition on SEC-11's check, it costs nothing, and it never
destroys evidence. It is less useful than the recommendation above, which is why I recommend
the recommendation.

### PRIV-9 · The status change that unlocks a document is recorded

**What must be true.** When the nightly job moves a row from `Received`/`Verified` to
`Expired`, there is a record of when it happened and that a job did it — not a person.
Today there is none: `frappe.db.set_value(..., update_modified=False)`
(`employee_documents.py:236`, proven) means even the `modified` stamp does not move, and a
child-table `db.set_value` writes no `Version` row.

**Smallest fix.** Drop `update_modified=False` for this one write, so the row's `modified`
and `modified_by` change and the job's user is visible. **Not** a new audit table.

**Example.** In 2031 Meera asks why Priya can suddenly replace a passport HR filed. The row
says: changed at 03:00 on 14 March 2031, by Administrator. That is a complete answer.

**How it is tested.** Run the job over an expired row and assert `modified` moved.

### PRIV-10 · The daily chase is a nudge, not a disclosure

**What must be true**, under D13:

1. **To the employee, about their own document:** it may name the document type and what to
   do. It may **not** carry the file, a file URL, a `document_number`, an expiry number, a
   remark HR typed, or anything else that would be a leak if the mailbox were not hers.
2. **To HR:** not daily, and **company- and branch-scoped**. §0.3 proves today's code mails
   every enabled HR Manager on the site with no scope at all, with the person's name in the
   subject. That must be fixed in this slice because D13 multiplies it by 365. The scope
   helper to use is the one the register notice uses — `register_notice`'s company-and-branch
   conditions, which exist because "a row filter on the list is not the only thing in the
   way" (`alvoraa_portal/hooks.py:682-688`, proven).
3. **The portal task, not the email, is the standing surface.** The joiner rule says an email
   is a copy we cannot erase (`joiner_housekeeping._tell`, proven). **My recommendation: the
   daily nudge is a portal item and a `Notification Log` row; the email goes at most weekly,
   and names the count and the type, never a number or a remark.** A daily email for three
   years about one passport is a mailbox full of identity data we cannot recall.
   **⚠ DECISION** — D13 says "reminded every day" and does not say by which channel.
4. **Never a person who is not entitled.** No manager copy, no CXO copy.

**Example.** Priya gets one portal item: *"Send your passport — HR asked for this."* and one
email a week saying the same. Meera gets one weekly list for her own branch. The HR Manager
of another company gets nothing.

**How it is tested.** A test that the email body and subject contain no `document_number` and
no remark; a test with two companies asserting an HR Manager of company A receives nothing
about company B; a test that a second run on the same day sends nothing new.

### PRIV-11 · No second copy, no new cache, no new export

**What must be true.** The copy shares bytes with the joiner's file through `content_hash`
(DevOps S1-S7, proven by them, not re-derived by me). Nothing in this slice writes a second
set of bytes, keeps a document in a cache, puts a document or a document number in a log
line, an error message, a notification, a report, a PDF or a model prompt. **There is no AI
in this slice and none may be added to it.**

**At review I will check the opposite failure too:** whether the slice grew a new copy of
personal data, a new list view, a new API field or a new route it did not need. Unneeded
surface is a finding.

**How it is tested.** The PII-in-logs scanner over the diff. A test that
`frappe.logger("alvoraa")` lines about documents carry the row id and the employee id only,
which is what the existing line does (`employee_documents_read.py:207-212`, proven).

### PRIV-12 · What we answer when Priya asks us to delete her Aadhaar

**What must be true.** The employee can never delete a document (D12). The answer on screen
says why, in her words, and says what she can do: *"Not yourself. The law asks employers to
keep identity and tax papers for 5 years after you leave. If a document is here that is not
needed, ask HR to remove it."* That matches counsel's §1 row 4 — only an unnecessary extra
document may be erased on request — without quoting a section number.

**And HR must be able to do it.** An unnecessary extra document has to be removable by HR,
and that removal writes an access-log row with a reason. Otherwise the sentence sends her to
somebody who cannot act.

**How it is tested.** A string test on the sheet's words. A test that HR's removal writes a
row and that the employee's own attempt is refused.

### PRIV-13 · Do not promise a leaver a screen they cannot open

**What must be true.** The design's line "Due to be deleted on 30 June 2036" is shown only
to somebody who can see it. A leaver cannot: `_get_employee` filters `status = "Active"`
(proven, `hr_api.py:308`). So either the card drops that state, or the slice decides
deliberately that a leaver may sign in and see their own documents — which is a bigger
decision than this slice, because it affects every portal surface.

**My recommendation:** drop the leaver state from the card in release 1, and say in the
"Who can open these?" sheet that after she leaves she should ask HR. **⚠ DECISION**, small.

**How it is tested.** A test that a leaver's session gets nothing from `get_my_documents`,
and a string test that no screen promises a leaver anything.

---
## 8a · What must exist before any of these controls can be observed

A rule can pass its unit tests and never fire on real data. Slice 028 cost us that lesson:
the HR conflict flag read 0 on all 806 appraisals because no review had reached the stage
the rule guarded. So for each control here, what the data must contain for a green test or
a zero reading to mean anything:

| Control | What must exist, or "0 findings" means nothing |
|---|---|
| SEC-1 door test | A **real copied file** with a real `/private/files/...` URL on a real Employee, and four live sessions: store manager, line manager, peer, plain employee. A refusal against a file that does not exist proves nothing |
| SEC-2 / SEC-3 | A **ticked** level-1 field, **and** a real `reports_to` chain, **and** both people `Active`. `is_direct_active_report` requires all three (`leaver_report.py:68-74`, proven), so a test with a dangling `reports_to` returns `{}` and looks safe when it is not |
| SEC-7 role set | A document type that is **ticked** and a row that actually carries an `attachment`. `get_employee_documents` returns `row: None` when the row has no file (`employee_documents_read.py:122-126`, proven) |
| SEC-9 export routes | At least one Employee with a child row carrying an attachment, and a login holding `export`. On a site with no documents every export route looks closed |
| SEC-11 / PRIV-8 | A document type whose `collect_from` is `"Employee"` — otherwise `attach_document` refuses for a different reason and the status check is never reached (`employee_documents.py:166-168`, proven) |
| PRIV-5 / PRIV-6 | An Employee with a `relieving_date` more than five years past. **DTC cannot have one before 2031**, so the only way to see this job work is seeded data |
| PRIV-8 / PRIV-9 / D13 | A document type with `has_expiry` set, a row with an `expiry_date` in the past, and a status of `Received` or `Verified`. Without all three the 03:00 job selects nothing (`employee_documents.py:230-233`, proven) |
| PRIV-10 scope test | **Two companies**, each with its own HR Manager. On a single-company site the missing scope is invisible |

**Scoped readers and their siblings.** I grepped for every reader of the two settings keys
rather than trusting the ones named in the brief. `alvoraa_manager_sees_team_details` is read
in exactly two places outside tests — `leaver_report.py:31,85` and `people_settings.py:66,165`
— plus the browser constant at `portal.js:15279`. `people_fields.LIST_KEYS` (lines 174-193)
is the one place both allow-lists are mapped to their keys. I found no third, unscoped reader.
**And I enumerated the row-scope hooks rather than assuming:** 11 entries in
`hrms/hrms/hooks.py:155-170` and 13 in `alvoraa_portal/alvoraa_portal/hooks.py:664-701`, and
`Employee` is in neither, so Employee list scope is whatever User Permissions a tenant holds.

---

## 9 · Open questions, sorted

### Must know — these block the spec or the verdict

| # | Question | My reading | Why it changes the control | Fail-closed default meanwhile | Owner |
|---|---|---|---|---|---|
| **Q6** | Which roles may open a copied document? | `{HR Manager, System Manager}` — reusing `_require_hr`, which does **not** include HR User | It is SEC-7's whole content, and it decides whether DTC's HR Users can do their job | Option A, the narrow set | Product owner |
| **PRIV-8** | Does a filed document get **added alongside** or replaced when it later expires? | Added alongside; the old copy kept to its own clock | A replace destroys what was filed and breaks counsel's 5-year rule by a slower route | The employee cannot replace a row that was ever `Received` or `Verified`, even at `Expired` | Product owner |
| **SEC-3** | May a level-1 field (salary, bank, the statutory IDs) be ticked before the reader is proven to honour permission levels? | No — stage it | §0.1: our screens would show a field the rest of the system hides, while DTC believes its lock holds | Those fields are not offered | Product owner |
| **PRIV-10** | Is the daily D13 chase an email, or a portal item plus a weekly email? | Portal item daily, email weekly | A daily email for years about one identity document is a mailbox we cannot recall | Portal item + `Notification Log`, no daily email | Product owner |
| **⚠ COMPLIANCE — Aadhaar** | Does counsel's EPFO/UAN exception cover DTC, in writing? | Unknown | Blocks lifting the legal hold on the three held invites (D1) | The holds stay on | Counsel, via the product owner |
| **⚠ COMPLIANCE — D5** | Does counsel accept that a record the warning was shown discharges us as processor? | Unknown. **I am not a lawyer and will not guess.** The sharp question: *"Where the customer is the controller and we are the processor, does a dated record that their administrator was shown a specific written warning and proceeded discharge our obligation under DPDP for the resulting disclosure to a line manager — given your advice of 7 December 2026 that line managers must have zero access?"* | It decides whether Part B may ship to any tenant at all | Part B is built but offered to no tenant | Counsel |
| **Compliance owner** | **Who accepts the residual risk under D7, by name?** `product-context.md:177` says `Named compliance owner: TODO — founder to name a person, not a function.` **Proven, I read the line.** | Nobody | R3 and R4 below have no owner. An accepted risk with no name is not governance | The slice does not ship Part B | Founder |

### Should know

| # | Question | Owner |
|---|---|---|
| **R2** | What counts as a "manager" for the warning's audience count? No code exists for it (`01b` §12.5) | Business analyst |
| **A3** | Do DTC's payroll people hold HR Manager? **Unverified — from a memory note, and I do not probe production.** | Product owner, with a read-only count |
| **OQ-2** | How many DTC logins hold read on `Employee`? Open since 4 Nov 2026 | Product owner's go-ahead needed |
| **Q8** | Does DTC fill `relieving_date` for leavers? Without it the 5-year clock never starts | DTC HR |
| **SEC-6 recovery** | Who un-copies a document that landed on the wrong person, and what does the audit row say? | Business analyst |
| **PRIV-3 home** | Tenth `source` option on `Alvoraa Photo Access Log`, or a small table of its own? | Product owner (I recommend the existing table) |

### Nice to know

- Whether the `export` right on the report-view child-column path can be removed cheaply
  (SEC-9 row 2).
- Whether any production joiner `File` row has an empty `content_hash` (DevOps OPS-1).

---

## 10 · What I could not check, and the access I would need

Stated plainly, because each is a finding in its own right.

1. **Anything on DTC's live site.** Who holds Employee read, who holds HR Manager, whether
   `relieving_date` is filled, whether the 18 hand-made permission rows are still there,
   what the stored joiner document clock is. I do not probe production. **What I need:** a
   read-only console on a restored backup, or someone running a named query and pasting the
   output.
2. **Frappe v16.35.0**, which production pins. Everything I proved about `get_value`,
   `File.has_permission`, `upload_file`, the report-view export and `Access Log` clearing was
   read in **v16.33.1** in the local container. **What I need:** the pinned version in a
   container, or the test run there.
3. **Whether the door test actually refuses.** I ran no HTTP request. SEC-1 is a Blocker-class
   claim and it needs a demonstration, not a read.
4. **The compliance baseline's own verification dates.** I own
   `.claude/context/security-compliance-baseline.md` and did not re-read it this run.
   Anything older than 90 days in it is stale and must not be quoted in a questionnaire
   until I have re-verified it.
5. **Whether a DPIA is required.** My view, and I am not a lawyer: this processing —
   unmasked identity images, held five years, with a setting that can widen who sees pay and
   bank details — is the strongest DPIA candidate the product has had. `docs/security/`
   holds one file today (`whitelisted-endpoint-review.md`); there is no DPIA. **My
   recommendation: a DPIA for "employee identity documents and visibility settings" is
   written before Part B ships to any tenant, not after.** ⚠ COMPLIANCE, and it needs the
   named compliance owner to exist first.

---

## 11 · Residual risk

| # | Risk | Priority | Who must accept it | Date |
|---|---|---|---|---|
| **R1** | **Counsel says line managers get zero access; this slice ships a setting that grants it.** Both are on file and neither may be quoted without the other | **P1 — blocks Part B** until counsel answers the D5 question or the product owner accepts it knowingly | Product owner, after counsel | open, 7 Dec 2026 |
| **R2** | **Aadhaar is held unmasked, against counsel's §1 row 6**, unless the EPFO/UAN exception is confirmed for DTC in writing | **P1 — blocks lifting the three legal holds** | Counsel, then the product owner | open, 7 Dec 2026 |
| **R3** | **A tick on salary or bank shows a field our own permission level 1 hides everywhere else**, and DTC's HR will believe their lock held | **P1 until SEC-2 is proven on v16.35.0**, then P2 | **Nobody. The named compliance owner is `TODO`.** | open, 7 Dec 2026 |
| **R4** | **We do not meet counsel's payroll rule** (PAN and UAN only). A3 is unverified | **P2 — accept in writing, with a named owner and date** | Product owner; the claim must never appear in a questionnaire | open, 7 Dec 2026 |
| **R5** | **A nightly job unlocks a filed document and starts a daily chase, years later, with nobody deciding it** | **P1 until PRIV-8 is decided**; PRIV-9 is P2 | Product owner | open, 7 Dec 2026 |
| **R6** | **The employee-document notification mails every HR Manager on the site with no company scope.** Pre-existing; D13 makes it daily | **P1 — it ships with D13 or D13 does not ship** | Product owner | open, 7 Dec 2026 |
| **R7** | **The server does not enforce D12** — a crafted POST replaces a `Verified` document today | **P1 — fix in this slice** | Engineer, in SEC-11 | open, 7 Dec 2026 |
| **R8** | **A Desk export by a System Manager leaves an `Access Log` row and no masked flag.** Ticketed for joiner exports already; the same gap applies here | **P3 — after release, tracked** | Me | open, 7 Dec 2026 |
| **R9** | **No DPIA exists** for processing that warrants one | **P2 — before Part B ships** | Named compliance owner, who does not exist yet | open, 7 Dec 2026 |

**Debt I am leaving behind, labelled.**

- **Intentional trade-off:** unmasked Aadhaar (D6); managers and Positions readers may be
  shown pay and bank (D7); the employee may upload (D10).
- **Temporary debt:** SEC-3's staging of the level-1 fields. What removes it: SEC-2's test
  green on v16.35.0.
- **Acceptable simplification:** the record proves the warning was **shown**, not understood
  (D8); the 5-year job counts before it deletes.
- **Dangerous debt — escalate now:** R3 and R6. Both are live, both are provable today, and
  neither has an owner. R3 has no named accepter at all.

---

## 12 · Subtract pass

I read this document again asking only what I could delete.

**Removed before handing over:**

- A proposed `SEC` requirement for a new "sensitivity class" field on `Employee Document
  Type`. The `category` Select and `SENSITIVE_CATEGORIES` already do it (PRIV-1 now reuses
  them).
- A proposed new audit DocType for the visibility choice. The `Version` row plus one option
  on `Alvoraa Photo Access Log` is enough (PRIV-3).
- A proposed `SEC` requirement for a new CI gate on document access. The four gates I already
  own cover it; a fifth would be a gate nobody operates.
- A proposed requirement that the warning carry a typed confirmation. D8 settled it and I am
  not re-arguing it.
- A proposed break-glass flow for HR to open a document outside the role set. Nothing in this
  slice needs one, and an unused break-glass path is a second door.
- A proposed per-field audience setting. D9's two keys are the answer.

**Kept after challenge:** PRIV-6's hold (a 5-year clock carries the same duty to preserve
evidence for a claim, and there is no hold on `Employee` today); PRIV-9's one-argument change
(without it nobody can say when a document unlocked); SEC-12 (the dead
`has_upload_permission` hook means nobody should assume an upload is gated).

**Removed nothing from:** SEC-1. It is the whole slice.

---

## 13 · Handoff

- **Business analyst:** every `SEC` and `PRIV` above needs an acceptance criterion. The
  "must know" table blocks you. R2 (what is a manager) is yours to define.
- **Engineer:** SEC-1, SEC-2, SEC-11 and SEC-12 each need a demonstration on a copy before
  anything ships. §0.1 and §0.2 are proven; do not re-derive them, but do re-run them on
  v16.35.0.
- **Test engineer:** the door test in SEC-1 is twelve enumerated refusals over real HTTP on a
  fresh site, and every test here must be able to fail — break it once and watch it go red.
- **DevOps:** PRIV-5's job is a sixth key on your existing daily run, not a new scheduler
  entry.
- **Me, at review:** I mark each requirement met / partial / not met, name the mechanism and
  the test, and check the opposite failure — new caches, new copies, new routes nobody asked
  for.
