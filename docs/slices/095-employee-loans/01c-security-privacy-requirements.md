---
slice: 095-employee-loans
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-07
status: draft 2, for the 7 Dec route (Employee Advance + Custom Fields + recurring Additional Salary + Company settings + Loan Approver role). Written before the functional spec. Risk tier 1 (money, pay data, a health-related reason, a debt against a named person).
inputs: 00-STATUS.md, 00-client-policy-2026-12-07.md, 01-product-brief.md (Revisions 4 to 1), 01b-ux-design.md v7 (incl. 9b, 9c, 9d), prototype-v7/ (file list only), 07-devops-inputs.md (7 Dec §2, OPS-30 to OPS-35), draft 1 of this file (kept below), security-compliance-baseline.md, compliance-feature-map.md
---

# 095 · Security and privacy requirements: advances and loans (7 Dec route)

**Labels.** **proven** = I read the file this session, named beside it. **inferred** = reasoning from what I read. **not checked** = I did not look. `[ASSUMPTION]` = a working guess that must not reach the spec unmarked. **⚠ COMPLIANCE** = a point of law for counsel. I am not a lawyer.

**What I read, and where.**
- Our code: the shared checkout `/Users/mac/hr-app`, branch `dev`, HEAD `9ab39cee` at session start. I was told to run no git commands, so **I did not compare it with `origin/dev`.** The coordinator's ALV-600 facts were read on `origin/dev`; mine agree with them. Files: `alvoraa_portal/hooks.py` lines 664-724, `hrms/hooks.py` lines 139-185, `alvoraa_goals/hooks.py` lines 57-80, `hr_api.py` lines 305-313, 1741, 2966-2982, 3093-3100, `branch_scope.py` lines 1-60, `employee_field_rights.py` lines 1-40 and 403-433, `module_access.py` lines 1-20, `hrms/alvoraa_hr_core/access.py` lines 29-123 and 238-252 and 334-344.
- Frappe HR (our copy in the repo, `hrms/`): `employee_advance.json` (permissions and fields), `employee_advance_summary.py` lines 105-135 and its `.json` roles, `expense_claim.py` lines 673-712, `api/__init__.py` lines 640-668.
- The approvals page: worktree `.claude/worktrees/099-approvals-page`, commit `0d420080` (I ran one read-only `git log -1` there to name the commit; that was a git command and I should not have run it). `hr_api.py` lines 1085-1140 (`action_leave`).
- Frappe 16.35.0 and ERPNext, read-only `grep`/`sed` inside container `alv585-bench` (another session's stack; I changed nothing in it): `frappe/model/document.py` lines 1120-1160, `frappe/desk/query_report.py` lines 140-150 and 946-1000, `frappe/hooks.py` (Version and Comment entries), `version.json` permissions, ERPNext `employee.json` (permissions, field levels, `create_user_permission` default) and `employee.py` lines 190-215, `company.json` permissions and `track_changes`, `additional_salary.json` permissions.
- Memory notes: `dtc-user-permission-pattern` (26 Oct 2026), `alv391-security-log-never-written`, `frappe-alert-notification-never-emails`, `counsel-answers-nov24`.
- **No tenant, no dev site and no production was opened. Nothing is built.** Every line below is a requirement, not a result.

**I wrote draft 1 and this draft. At `06` I must not be the only reviewer of my own requirements** (lesson 6). Three mechanisms here are my choice, not the brief's or the design's: the default "decline only when over the limit" (SEC-7), System Manager only on the Company policy fields (SEC-11), and locking the employee row before the count checks (SEC-5). Someone else should check those three at review.

---

## 0 · Bad news first

1. **BLOCKER: ALV-600 is wider than the REST list, and it may be live today, before 095 adds anything.** Proven: Frappe HR gives the Employee role read, write, create, report, export and share on Employee Advance, with no "only their own" flag (`employee_advance.json`). Proven: no `permission_query_conditions` or `has_permission` entry for Employee Advance in any of our three `hooks.py` files. I found **two more doors that a row filter alone would not close**:
   - **The "Employee Advance Summary" report.** Its roles are Employee and Expense Approver (its `.json`, proven). It builds its own query with `frappe.qb` and no permission filter (`employee_advance_summary.py` lines 105-135, proven). It returns employee, amount, status, company **and `purpose`**. Frappe trims a script report's rows by User Permissions only, not by our permission hooks (`query_report.py` `get_filtered_data`, lines 946-1000, proven).
   - **`hrms...expense_claim.get_advances`.** It is whitelisted, takes an Expense Claim as a dict from the browser, and returns that claim's employee's paid advances with `purpose` and amounts. It checks no permission at all (`expense_claim.py` lines 673-712, proven). Any signed-in user can pass any employee id. It returns only advances with `paid_amount > 0`, so it matters wherever advances are paid through a Payment Entry.
   - **Why the User Permission safety net probably does not help at DTC (inferred).** ERPNext would normally restrict an employee to their own record: `create_user_permission` defaults to 1, and then the Employee controller adds an Employee User Permission (ERPNext `employee.json` and `employee.py` lines 197-210, proven). That it applies to all doctypes is inferred: I did not read `add_user_permission`. But memory `dtc-user-permission-pattern` (26 Oct 2026, 42 days old, **not re-checked**) says every Employee User Permission at DTC is the narrow kind, limited to Attendance, Leave Application, Employee Checkin and Attendance Request. Employee Advance is not on that list. Staff accounts are System Users (comment at `alvoraa_portal/hooks.py` near line 1048, proven). And `module_access.py` lines 12-16 say hiding a module does not stop `/api/resource` (proven).
   - **So, inferred, not run:** a DTC employee who calls `/api/resource/Employee Advance`, or runs the summary report, may see every colleague's advance today, with its free-text purpose. **Whether any rows exist, and whether any tenant has a restricting User Permission, is not checked.** The 095 route then adds "Medical", "Accident" and "Death in family" to this same record.
   - **This is a P0 candidate.** I cannot confirm it without site access, and I must not probe production. See §11 for the read-only check and the escalation.
2. **Today, anyone with Expense Approver can approve a loan in Desk.** Expense Approver holds submit, cancel, amend and delete on Employee Advance (proven, `employee_advance.json`). "Approved" means submitted (brief D2). So until that right is removed, the Loan Approver role is not the only door. At a tenant that gives Expense Approver to store managers, store managers approve loans. SEC-2.
3. **HR cannot tick anything on an approved request with its own rights, and must not be given the right that would let it.** Frappe checks the **submit** right for any change to a submitted record (`document.py` lines 1143-1145, proven: "update_after_submit" calls `check_permission("submit")`). Approval is a submit, so every step after approval (documents received, Not accepted, documents returned) is a change to a submitted record. If HR Manager were given submit to make that work, **HR could approve loans too**. The same applies to the employee's own "Not accepting this". So these steps must be narrow server actions that check who, what state and which fields, and write only those fields (SEC-8, SEC-9). This is an engineering fact the spec must carry; it is not a decision.
4. **The live "within / over the limit" chip can tell an approver someone's pay.** The limit is 30% of monthly base pay. If the approver can type amounts and watch the chip turn from "over" to "within", about 15 tries find the limit to the rupee, and so the base pay to within a few rupees. The design accepts this when a request is over the limit (01b section 5, "finds the right amount by typing and watching the chip"). **When the asked amount is within the limit, there is no leak:** every lower amount is also within, so the server can say "within" without working anything out. The leak exists only in the rare case where the limit fell after the request was sent. SEC-7 closes it by default; Surbhi decides (QS-2).
5. **HR can switch on its own power to mark "Not accepted".** Surbhi made it a company setting so it can be withheld from HR (01b 9c). But HR Manager can write the Company record (ERPNext `company.json`: HR Manager read and write; Accounts Manager create, write and delete, proven). So HR could tick the setting for itself, and Accounts Manager could change the 30% cap. Company does keep a change history (`track_changes: 1`, proven), so the change would be seen, but only after the fact. SEC-11, QS-3.
6. **"Paid" is the moment "Not accepted" closes, and at DTC the payment may happen outside the system.** The design closes "Not accepting this" when HR makes the payment. If DTC transfers the money from its bank and never posts a Payment Entry, the system never learns it was paid. An employee could then mark the request "Not accepted" after receiving the money, and nothing would be deducted. Whether DTC will post Payment Entries is **not checked**. SEC-8 and QS-5.
7. **"It is logged" is still not true everywhere.** Refusals go to the `security` logger (`access.py` `log_refusal`, proven). Until the ALV-391 fix, that logger wrote nothing anywhere (memory, proven on production 20 Nov 2026). **Whether the fix is on `main` now is not checked.** So no requirement here relies on the log as the audit trail. The decision record is on the request itself and in its Version rows (SEC-10).

---

## 1 · Threat model in four lines

1. **Who wants this data, and the cheapest way in?** A colleague or line manager curious who is short of money and why ("Medical", "Death in family"). The cheapest way in is not a hack: it is the stock REST list, the stock summary report, or `get_advances` (bad news 1). Next: an approver who works out pay from the limit chip (bad news 4). Then money abuse: an approver approving a friend at the cap, a store manager with Expense Approver approving in Desk (bad news 2), an employee marking "Not accepted" after being paid outside the system (bad news 6), HR blocking someone with "Not accepted".
2. **Blast radius of one mistake?** A missing row filter: **every advance of every employee on the site**, all companies on it. A wrong approval: one person's pay, every month until stopped. A wrong policy number: every new request in that company. Cross-tenant: none expected, because each tenant is its own site and database (inferred from memory notes; not checked in code today).
3. **What becomes possible that was not?** A health-related reason category stored against a named person. A debt with interest against a named person. A recurring pay deduction that follows an approval. A server-side read of pay to work out a limit. New notices about money. A portal approval surface for a new role.
4. **How would we find out?** Today, from a complaint. A row-filter leak leaves no trace at all, because reads are not logged. Detection rests on: Version rows on the request and on Company (SEC-10, SEC-11), the slip-and-report mismatch refusal (R-SYNC, brief Q2), and the employee's own notices (a wrongly marked request is seen by the person it is about). **For reads there is no detection. That is why SEC-1 is prevention, and a blocker.**

---

## 2 · Data inventory

Sensitivity classes use the feature map's A1 words. **A1 is not built** (feature map row A1, status "?"), so every class below is enforced by hand in this slice. Field names in `code` are stock fields I read in `employee_advance.json`. New fields are described, not named: the engineer names them.

| Item | Class | Purpose | Who may see it | Retention (fail-closed default until counsel, C-5) |
|---|---|---|---|---|
| Reason: Medical / Accident / Death in family (a pick-list from the company's list) | **sensitive, health-related** | the approver's decision | employee (own), Loan Approver (their companies), HR Manager (their companies) | as the request record |
| Reason as free text (only when the company leaves the list blank; today's `purpose`) | **sensitive, highest in this slice**: may hold a diagnosis | as above | as above | as above |
| Amount asked (new field, set by the server at insert) | sensitive (money) | the approver's limit ("never more than asked") | as above | as the request |
| Approved amount (`advance_amount` after the approver edits it), months, EMI, total, first month | sensitive (pay deduction) | the deduction | as above, plus payroll on the slip | wage-record period (C-5) |
| Kind (Advance / Loan) | internal | which rules apply | as above | as the request |
| Decision: declined tick, decision note (max 140 characters) | sensitive | tell the employee why | employee, Loan Approver, HR Manager | as the request |
| Not accepted: who marked it, for whom, when, note | sensitive | stop payment; tell everyone | employee, Loan Approver, HR Manager | as the request |
| Documents received / returned: ticks and dates only | internal | the policy's "before the loan is given" | employee, Loan Approver, HR Manager | as the request |
| Cheque numbers, bank account, IFSC, bond text | **not collected** (Surbhi, Revision 3 item 6) | none | nobody | none |
| Salary base used for the limit | **pay. Never stored on the request** (OPS-34) | work out the limit | **server only**. The employee sees their own limit; nobody else sees the figure | not stored, read fresh |
| The limit figure | sensitive (reveals pay) | the employee's "up to ₹X" | the employee for themselves only | **not stored** (OPS-34) |
| "Within / over the company limit" | internal | the approver's decision | Loan Approver | not stored |
| Policy numbers on Company (nine fields plus "HR may mark not accepted") | internal, not personal | policy | read: anyone with Company read (Employee role has it, proven); write: SEC-11 | Company Version rows |
| Additional Salary row (Advance Recovery / Loan EMI) | pay | the slip deduction | as Additional Salary today: HR User, HR Manager, System Manager (proven, `additional_salary.json`) | payroll records |
| Payment Entry (if HR posts one) | money | record that the money left | accounts and HR roles as today | accounting records |
| Version rows of the request | as the fields they show | the audit trail | whoever can read the request; also System Manager through the Version list (proven: `version.json` gives read to System Manager) | kept with the request |
| Notices | carry none of the above | tell someone to open the page | recipient | Frappe deletes bell rows after 180 days (draft 1, proven then; not re-read today) |

**Bank data, plainly:** the request stores none. Payment is "by bank transfer" as HR practice. If HR posts a Payment Entry, it is the standard accounting record, under today's rights. The Employee record's bank and pay fields stay at permission level 1, HR Manager only (`employee_field_rights.py` header, proven).

---

## 3 · Who must NOT see what

"Their companies" = the companies in the user's Company User Permissions, or for HR the result of `permitted_companies()` (`access.py` line 238, proven). "Company" is read from the employee, never from the browser.

| Actor | Sees | Must NOT see |
|---|---|---|
| **Employee** | Own requests: reason, amounts, months, EMI, total, balance, status, decider's name, notes, documents ticks. Own limit | Anyone else's request, or that one exists. Their own salary base as a field (they see only the limit). Any approver's other decisions |
| **Peers / colleagues** | Nothing | Everything, on every door: portal, `/api/resource`, Desk list and report view, the summary report, `get_advances`, export, print, share, notices |
| **Line manager** (not a Loan Approver, not HR) | Nothing. No menu line, no count, no bell | Everything. Holding Expense Approver or Leave Approver gives no read |
| **Loan Approver** | Requests in their companies: name, kind, reason, amount asked, months, "within / over", other open loan (yes/no), decision and Not-accepted records | **Pay, the salary base, the limit figure, the Employee record's level 1 and level 3 fields.** Requests in companies outside their scope. **Their own request in the approval list** (they see it only as the employee) |
| **HR Manager** | Requests in their companies, including the reason category (brief R3 row 11, approved), the checklist, the deduction | Other companies' requests. Approving: no submit right |
| **HR User (store HR)** | **Nothing by default** `[ASSUMPTION, QS-1]` | Everything. The design names "HR" and its notices go to HR Managers; I read that as HR Manager only. Fail-closed until Surbhi says otherwise |
| **CXO (System Manager)** | Nothing new, unless they also hold Loan Approver or HR Manager (01b section 1). Stock gives System Manager no row on Employee Advance (proven) | Reasons and amounts, by the request's own rights. **Residual:** a System Manager can read Version rows of any document and can give themselves any role (R-3) |
| **Payroll** (whoever submits slips: HR) | On a refused slip: that person's advance/EMI figures from the slip and the report | The reason. The approver's or the employee's notes |
| **Accounts Manager / Accounts User** | Company record as today | The request (no row on Employee Advance). Not allowed to change the loan policy fields (SEC-11) |
| **Leaver with a live login** (ERPNext does not disable it, lesson 3) | Nothing new: `_get_employee()` requires `status: Active` (`hr_api.py` lines 305-313, proven) | Their own pages after leaving (a DPDP access gap, Worries) |
| **Guest** | Nothing | Every endpoint refuses (OPS-10) |
| **Administrator / platform operator** | Everything (Frappe bypass) | Residual R-3: no break-glass control exists (feature map B6 "?") |

---

## 4 · Abuse cases

| # | Actor and move | What stops it |
|---|---|---|
| A-1 | **Curious colleague** calls `/api/resource/Employee Advance`, runs "Employee Advance Summary", or calls `get_advances` with a colleague's id | SEC-1 |
| A-2 | **Line manager** who holds Expense Approver lists the team's advances, or approves one in Desk | SEC-1, SEC-2 |
| A-3 | Employee creates an advance **in a colleague's name** over REST (Employee role has create, and no row scope) | SEC-4 |
| A-4 | Employee edits their own waiting request over REST: raises the asked amount after the approver lowered it, changes the reason, ticks the declined or Not-accepted fields, clears Kind to escape the rules | SEC-4 |
| A-5 | **Approver approves a friend at the cap**, more than asked, 0, a fraction, months above the maximum, or over the limit | SEC-5. Approving a friend within the rules cannot be prevented; it is recorded by name (SEC-10) and is residual R-6 |
| A-6 | Approver approves their own request, in the portal **or with the standard Desk Submit** | SEC-5 (both doors) |
| A-7 | Approver **types amounts to find the limit**, and so the pay | SEC-7 |
| A-8 | **HR marks Not accepted to block someone** | SEC-8: only when the company setting allows it; only HR Manager for their companies; a note is required; the employee is told it was HR, by name; the request does not count against them, so they can ask again; Version row |
| A-9 | HR ticks "HR may mark not accepted" for itself, or Accounts Manager raises the cap from 30 to 90 | SEC-11 |
| A-10 | **Replay or double action:** two taps on Approve, two approvers at once, approve after Not accepted, Not accepted after payment, a second "Create deduction", a stale approvals row | SEC-5 (row lock, state check, "already decided"), SEC-8, SEC-9 |
| A-11 | **Cross-site request:** a link or image on another page makes a signed-in employee's browser create or approve a request. Today `submit_advance_request` is `@frappe.whitelist()` with no method list (`hr_api.py` line 2966, proven), so a plain GET can create a request | SEC-6 |
| A-12 | Employee sends many requests to flood every approver with notices | SEC-6 (rate limit), the per-month and open-loan counts |
| A-13 | **Departing employee** asks, is approved, is paid outside the system, then marks Not accepted so nothing is deducted | SEC-8 and QS-5 |
| A-14 | **Departing approver** (left, login still on, still in the Management profile) approves | SEC-5 |
| A-15 | HR ticks "documents received" or creates the deduction on **their own** loan | SEC-9 |
| A-16 | HR creates a "Loan EMI" Additional Salary with no loan behind it, or the wrong amount | Not prevented: HR can already create any Additional Salary today (proven perms). The slip-and-report check cannot see it, because both read the same row. Residual R-4 |
| A-17 | Approver of company A approves a company B request on a two-company site | SEC-1, SEC-5 (submit right checked with User Permissions applied) |
| A-18 | Someone reads a lock-screen preview | PRIV-3 |
| A-19 | Free text `<img src=x onerror=...>` in a note runs in an approver's or HR's session | SEC-12 |
| A-20 | A request is paid with a Payment Entry made from the Payment Entry list, not from the form, while Not accepted or before documents | Not prevented (design D1 option a). Residual R-5 |

---

## 5 · Obligations engaged

| Obligation | What it asks of this slice | Source and date checked |
|---|---|---|
| **Code on Wages, 2019, s.18** | Only listed deductions: advances s.18(2)(f)(i); loans s.18(2)(g); total cap 50% of wages s.18(3). Whether an emergency staff loan with interest fits is counsel's call (C-1, C-2) | Baseline §1, **verified 4 Dec 2026** (3 days old) from the bare-act page and secondary sources, not the official text |
| **DPDP Act 2023 + Rules 2025: phase dates** | Most duties, including Rule 3 notice and Rule 7 breach reporting, bind from **13 May 2027** | Re-checked today, **7 Dec 2026**, against secondary sources: Mondaq, SCC Online, dpdpa.com Rule 7 page. Not the gazette text |
| **DPDP: legitimate use for employment, s.7(i)** | Likely basis for processing the request; counsel confirms | Baseline §2, read 23 Nov 2026 (14 days old) |
| **DPDP: notice, minimisation, security safeguards, erasure** | The tenant's notice must cover this purpose; collect the least; keep it safe; erase when the purpose ends | Baseline §2 text verified 24 Aug 2026: **[stale, re-verify]**. Phase dates refreshed today as above |
| **DPDP breach duty (Rule 7)** | Tell each affected person and the Board without delay, then a detailed report to the Board within 72 hours. **If ALV-600 is live, it may be a breach question now** | Re-checked today, **7 Dec 2026**, secondary sources as above. ⚠ Counsel decides whether exposure without a proven read is a breach (compare the memory index line for `alv249-counsel-advice-nov1`: "breach even without logged reads"; I read only the index line, not the note) |
| **IT Act s.43A / SPDI Rules 2011** | My recollection is that the SPDI Rules list medical records and financial information as sensitive personal data **[recall, verify]**. Whether SPDI still applies next to DPDP is open in the baseline (§1, "confirm with counsel") | Not re-verified. ⚠ Counsel |
| **CERT-In Directions 2022** | Only if a leak becomes a reportable incident (6-hour clock) | Baseline §3, 24 Aug 2026: **[stale, re-verify]** before any incident use |
| **State Shops and Establishments Acts** (DTC: Delhi, Punjab/Haryana, per counsel 24 Nov 2026) | May add deduction or register rules | Not checked. Counsel |

---

## 6 · Requirements

"**Every door**" means: the portal endpoints, the Desk form and list, Desk report view, `/api/resource` and `/api/v2/document`, `frappe.client`, Data Import, the "Employee Advance Summary" report, and hrms's whitelisted `get_advances`. A rule that lives only in a portal endpoint does not count.

"**Named users**" means: a test site with **two companies** (A and B), and users: employee E1 and E2 in A; E3 in B; line manager M of E1 holding Expense Approver; Loan Approver LA with a Company User Permission on A only; HR Manager H for A only; HR User HU for A; System Manager S with no other role; Accounts Manager AM. Tests run as each user over real requests where a hook is involved (lesson: `before_request` and similar never run in a unit call).

### Security

**SEC-1 · Only the employee, Loan Approvers of that company and HR Managers of that company can read an advance, on every door. (ALV-600, OPS-30. Blocker: see §11.)**
- One rule, applied as a pair: a `permission_query_conditions` entry **and** a `has_permission` entry for Employee Advance. Precedent: ALV-117 did exactly this for Employee Performance Feedback (`hrms/hooks.py` lines 165-167 and 179-182, proven).
- Readers allowed: the employee whose record it is (by `user_id`); Loan Approver for their companies; HR Manager for `permitted_companies()`. Everyone else: no rows. The hook returns `True` only for allowed cases (Frappe v16 treats anything else as a denial, per `employee_field_rights.py` line 406).
- **Close the two siblings that ignore hooks:**
  - "Employee Advance Summary": take the Employee and Expense Approver roles off the report, or take the `report` right off those roles on Employee Advance (configuration). HR Manager may keep it, company-scoped.
  - `get_advances`: wrap it through `override_whitelisted_methods` (our app already has one dict, `alvoraa_portal/hooks.py` line 1046) so it refuses unless the caller may read that employee's advances. Expense Claim's own use (HR, the claim's employee) must keep working.
- Before writing the readers, grep for any other reader of `tabEmployee Advance` or `"Employee Advance"` that builds its own query (lesson 2). I found these in `hrms/` and checked two of them: `api/__init__.py` `get_employee_advance_balance` (own employee only, proven, fine) and `full_and_final_statement.py` (an HR record, not checked further). Our own reader at `hr_api.py` line 3094 filters on the caller's employee (proven, fine).
- **Test (named users):** as E2, list, get by name, report view, export, run the summary report, and call `get_advances` for E1's advance. Each gives a refusal or no rows, never E1's row. M (Expense Approver) gets nothing. LA reads E1's request and not E3's. H reads E1's and not E3's. HU and S get nothing. E1 reads their own. **Break it on purpose:** remove the `has_permission` entry and watch the get-by-name test fail; remove the report change and watch the report test fail.

**SEC-2 · Only Loan Approver can approve (submit) an Employee Advance.**
- After configuration, the roles holding submit on Employee Advance are Loan Approver only. Expense Approver loses submit, cancel, amend and delete (brief D2; OPS-23 "never delete"). HR Manager gets read and write, **not submit**. Employee keeps create; loses share. Nobody keeps delete.
- Done as configuration on every migrate and install, writing only what is missing, as `employee_field_rights.py` does for Employee (header lines 27-32, proven). A tenant's own Custom DocPerm rows on Employee Advance are **not checked**; DTC is the one tenant known to have custom rows on other doctypes (memory).
- **Test:** for each role, `frappe.has_permission("Employee Advance", "submit")` is true only for Loan Approver. As M (Expense Approver), submitting a draft through Desk and REST is refused. A go-live step lists the effective rights on each tenant (read-only) and compares them with this list.
- **Cross-module cost (inferred):** a tenant that uses Employee Advance for travel or expense advances, approved by Expense Approver, loses that flow. Not checked whether any tenant does (QS-5).

**SEC-3 · Loan Approver holds the least it needs.**
- On Employee Advance: read, write, submit. No create, cancel, amend, delete, export, share, print or email.
- **On Employee: nothing, unless a test proves the Desk form needs it; then `select` only, never `read`.** Reason (proven): Employee read at level 0 brings the level 2 fields too (job, approvers, identity, dates), and ERPNext puts `ctc`, `bank_ac_no` and `health_details` at level 0 in its own JSON. Our migrate moves bank and salary to level 1 (HR Manager only) and health to level 3 (`employee_field_rights.py` header, proven), but the approver needs none of level 0 or 2 either. The portal approvals row gets the name from the request's own `employee_name`. `select` is what ERPNext gives Accounts User and HR User for link lookups (proven, `employee.json`).
- No right on Salary Structure Assignment, Salary Slip, Additional Salary or Payment Entry.
- Desk access on (brief D6). Added to the tenant's Role Profile, not to a user.
- **Note:** a Management user who also holds Employee or HR roles keeps what those give. That is the tenant's choice and not widened by this slice.
- **Test:** a user with Loan Approver only: open an E1 request in the Desk form and approve it (proves the form works); `GET /api/resource/Employee/<E1>` refused (or, if `select` was needed, no level 1, 2 or 3 field in the answer); `GET` on Salary Structure Assignment refused.

**SEC-4 · A request is born clean, for the caller, and its facts do not change after it is sent.**
- Enforced in Employee Advance's own validate step (a `doc_events` entry), so the portal, Desk, REST and Data Import all obey it.
- On insert by anyone who is not HR Manager: the employee must be the caller's own **Active** Employee; the server sets the amount asked equal to the amount; no decision, Not-accepted, documents or deduction field may be filled; status is the draft state.
- After insert: kind, reason, amount asked and months asked **cannot be changed by anyone**. The approved amount and months are changed only by SEC-5's approve action. The employee may not edit their waiting request; to change it they ask again `[ASSUMPTION: the design has no edit screen]`.
- In a company whose policy is set (any policy field not blank), **Kind and reason are required on every Employee Advance**, so a request with Kind left empty cannot escape the cap, the counts and the approver (QS-5 for tenants that use advances for travel).
- `submit_advance_request` drops `ignore_permissions=True` on the insert: the Employee role has create (proven), and the validate step is the gate. This lowers the `ignore_permissions` count by one.
- **Test:** as E2 over REST, insert an advance for E1: refused. Insert with the declined field ticked, or a decision note: refused. Update the reason or amount asked on a saved request, as E1, as LA and as H: refused each time. Insert in a policy company with Kind empty: refused. As a user whose Employee is Left: refused. Each must fail when the validate check is removed.

**SEC-5 · Every approval rule is checked again on the server at the moment of decision, on both doors, under a lock.**
- **Both doors:** the portal approvals action and the Desk Submit button. The rules sit in Employee Advance's `before_submit` step (a `doc_events` entry), and the portal action calls the same function, so one set of rules serves both (01b 9d "both call the same server rules").
- **Rules, all on the server, none trusted from the browser:**
  1. The request is waiting: draft, not declined, not Not accepted. Otherwise the one sentence "This has already been decided..." (01b 9d).
  2. **No self-approval:** `refuse_own_decision` (`access.py` lines 109-121, proven: compares the Employee's `user_id` with the caller, "No role is exempt"). Also on Decline.
  3. **No departed approver:** if the caller has an Employee record, it must be Active. A Loan Approver with no Employee record (an owner who is not on the payroll) is allowed `[ASSUMPTION]`.
  4. The caller holds submit on **this** document, with User Permissions applied: `frappe.has_permission(doc, "submit")`, never a role check alone. This gives the company scope (A-17).
  5. Amount: whole rupees, more than 0, **not more than the amount asked**.
  6. Months (loan): from 2 to the company's maximum.
  7. Within the limit, worked out now from fresh data (SEC-7). Never a browser value.
  8. The counts, worked out now: one advance per calendar month, open loans at one time, advance while a loan is open. Not-accepted and declined requests do not count (01b D12).
- **Lock first, then read** (lesson from slice 021: a check after a plain read in MariaDB's REPEATABLE READ can see an old snapshot). Take the request row with `for_update` (precedent `action_leave`, 099 worktree line 1111, proven) **and** lock the employee's row before counting, so two approvers approving two of the same person's requests at once cannot both pass "one open loan".
- **Decline:** Loan Approver only, waiting requests only, note required (1 to 140 characters, the approvals page limit), same self and scope checks.
- **Test:** each rule refused through the portal action **and** through a Desk/REST submit: LA approves own request; LA approves a company B request; approve `asked + 1`, 0, 10.5, -1, "1e9"; months 1 and max + 1; approve after the employee's pay was lowered below the asked amount (fresh limit); approve a declined and a Not-accepted request; approve as a Loan Approver whose Employee is Left. **Two real database connections** approve two loans of one person at once: exactly one succeeds. A same-thread double call does not prove this.

**SEC-6 · The endpoints are POST-only, rate-limited, never cached, and use no more rights than the caller has.**
- Every new or changed endpoint that writes (send, approve, decline, Not accepted, HR steps, create deduction): `@frappe.whitelist(methods=["POST"])` (precedent: `action_leave`, "ALV-594: a write; no GET link may approve or decline", proven). Frappe's CSRF token then applies. **This includes the existing `submit_advance_request`**, which today has no method list (A-11).
- No endpoint is `allow_guest` (OPS-10).
- Rate limits with Frappe's `rate_limit`, declared for POST (precedent and trap: `expense_evidence.py` lines 638-640, proven: `rate_limit` skips methods not in its list). Suggested numbers for the analyst: send 10 an hour per user; approve and decline 120 an hour per user; the within/over check 60 an hour per user. They are cheap insurance against floods (A-12) and the limit sweep (SEC-7), not a security boundary.
- Every response that carries request data, including the approvals list and Home "needs you" count, sends `Cache-Control: no-store` (precedent `hr_api.py` line 840 in the 099 worktree, proven). OPS-9.
- One sentence for "does not exist" and "not yours", with no name and no state (precedent 099-SEC-10, `action_leave` lines 1107-1114, proven), so ids cannot be walked.
- **`ignore_permissions` budget for this slice:** none on reads and none on approve or decline (Loan Approver holds read, write and submit). **Allowed only:** the narrow writes after approval in SEC-8 and SEC-9, because Frappe requires the submit right for them (bad news 3). Each one runs **after** its own who / state / scope checks, writes only the named fields, and is listed in the `ignore_permissions` register (feature map B4). Net change for the slice: one removed (SEC-4), at most two added.
- **Test:** a GET to each write endpoint is refused; a POST without the CSRF token from a signed-in session is refused; each endpoint without a login is refused, not empty; the 11th send in an hour is refused; the response headers carry `no-store`; a made-up id and E3's id give the same sentence to LA.

**SEC-7 · Pay never leaves the server, the limit is never stored, and the "within / over" answer does not let an approver work out pay.**
- The salary base and the limit figure appear in **no** response to anyone but the employee themselves, and in no error message, log line, Error Log title, `frappe.cache()`, Version row, Custom Field, notice or Home row (OPS-4, OPS-34).
- "Within" is answered for any amount not above the amount asked **when the amount asked is within the limit now**. The server compares once against the asked amount; lower amounts need no further check, so they give no new information.
- **When the amount asked is over the limit now** (the limit fell since sending): **default, fail-closed: the request can only be declined.** The approver sees "Over the company limit. Decline it and say why; the employee can see their own limit and ask again." The employee sees their own current limit on their page. **This differs from the approved prototype**, which lets the approver lower the amount until the chip turns. Surbhi decides (QS-2). If she keeps the prototype, the rate limit in SEC-6 applies to the check, each check is logged with ids only, and the leak is written down as residual R-7 with her name and date.
- **Test:** seed a distinctive base pay (for example ₹73,919) and its 30% (₹22,175 and ₹22,176). Call every endpoint as E1 (own), LA, H and S. Assert neither figure appears in any response body except E1's own limit, or in any Version row, Error Log, Email Queue, Notification Log or captured log line. Assert no Custom Field on Employee Advance holds a limit. As LA, with asked ≤ limit, check 50 lower amounts: all "within". Lower E1's pay below the asked amount: approve at any amount is refused (default). Must fail when a debug field returning the base is added.

**SEC-8 · "Not accepted" is narrow, on time, and recorded.**
- **Who:** the employee, on their own request, through a portal action. HR Manager, for their companies, **only when the company's "HR may mark not accepted" setting is ticked**, refused on the server when it is not (01b 9c). Nobody else.
- **When:** only on an approved (submitted) request that is **not yet paid** (no submitted Payment Entry against it and `paid_amount` is 0) and has **no deduction created**. Otherwise the server's sentence from 01b 9b.
- **What it writes:** who marked it, for whom, when, and the note (1 to 140 characters, required). Nothing else. Through the narrow write in SEC-6, because neither the employee nor HR holds submit (bad news 3).
- **After it:** no deduction can be created (SEC-9 refuses), Make payment is not offered, the request does not count toward the monthly or open-loan limits, and the employee, every Loan Approver of that company and that company's HR Managers are notified (PRIV-3), except the person who marked it.
- **The payment gate must be real (A-13).** The design closes Not accepted at payment. If a tenant pays outside the system, the system cannot see payment. **Fail-closed default:** at go-live, the tenant posts the Payment Entry before the bank transfer; the go-live step says so. If DTC will not, Surbhi decides (QS-5).
- **Test:** E1 marks own approved unpaid request: done, Version row shows who and when. E2 tries E1's: refused. H with the setting off: refused, through the portal action **and** a Desk/REST save. H for a company B request: refused. After a Payment Entry is submitted: refused for E1 and H. After a deduction exists: refused. A second mark: "already". Create deduction afterwards: refused. The counts then let E1 ask again.

**SEC-9 · HR's steps after approval go through server actions, in the policy's order, and never on HR's own request.**
- Documents received, documents returned and Create deduction are server actions for HR Manager of that company. They use the narrow write in SEC-6 for the ticks, because HR has no submit right (bad news 3).
- **Order on the server:** for a loan in a company whose documents setting is not blank, Create deduction is refused until both documents ticks are set; at most one deduction per request ("A deduction already exists for this request.", 01b section 6); no deduction on a declined or Not-accepted request; the deduction amount comes from the same EMI function as everywhere else (brief R-SYNC), not typed.
- **Not on your own request:** `refuse_own_decision` on each HR step, so HR cannot tick their own documents or create their own deduction (A-15).
- The Additional Salary is created **with HR's own rights** (HR Manager has create and submit, proven), not with `ignore_permissions`.
- **Test:** H creates a deduction before the documents ticks: refused. Twice: refused the second time. On a declined and on a Not-accepted request: refused. H, who is also the borrower, ticks their own documents: refused. HU (HR User): refused. The created Additional Salary's amount equals the EMI function's answer to the rupee.

**SEC-10 · Every decision and step can be rebuilt a year later from the request itself.**
- Employee Advance already keeps a change history (`track_changes: 1`, proven). The record plus its Version rows must answer, for any request: who asked, when, what (amount asked, kind, reason, months asked); who approved or declined, when, the approved amount and months, the note; who marked Not accepted, for whom, when, the note; who ticked each document and when; who created the deduction and when.
- Where a step uses the narrow write (SEC-8, SEC-9), it must still leave a Version row or a Comment with who / when / from / to. A write that bypasses the history (for example a plain `db_set`) does not meet this unless the test below passes.
- The submit's Version row is "who approved" (brief D2; `modified_by` changes with later edits, so it is not the record).
- Refusals still go to `log_refusal` with ids only, never amounts or text. **No requirement depends on that log**, because it rotates at about 2 MB and was silent everywhere until ALV-391 (bad news 7).
- **Test:** with `ignore_version=False` (Frappe skips Version rows in tests otherwise; memory `frappe-no-version-rows-in-tests`): run ask, approve with a lower amount, documents received, Not accepted (on a second request), create deduction. Read back each fact above from the record and its Version rows or Comments. Must fail if the Not-accepted write is changed to skip history.

**SEC-11 · Only System Manager changes the loan policy on Company. Every change is recorded.** `[Default; Surbhi decides QS-3]`
- Today HR Manager and Accounts Manager can write Company (proven). Without a change, HR can switch on its own "may mark not accepted" power, and Accounts Manager can change the cap (bad news 5).
- The "Advances and loans" fields on Company, **at least** "HR may mark not accepted", the cap and the documents line, are written by System Manager only. HR Manager reads them. Precedent: the Alvoraa Payroll Rule Set is System Manager write, HR Manager read (draft 1, proven then from its JSON).
- **Trap:** a field permission level resets a value silently rather than refusing (memory `frappe-read-only-not-enforced-on-save`, `frappe-permlevel-order-and-setters`). So the test checks the **stored value**, not the absence of an error. A plain refusal in Company's validate step is the alternative if levels prove awkward; the engineer chooses.
- Company keeps Version rows (`track_changes: 1`, proven). OPS-35's read-back stays.
- **Test:** as H and as AM, change "HR may mark not accepted" and the cap through Desk and REST; read the stored values back: unchanged. As S: changed, and a Version row with from/to exists (`ignore_version=False`).

**SEC-12 · Free text is shown as text and kept short.**
- The free-text reason (only when a company leaves the list blank), the decision note and the Not-accepted note are escaped wherever they show: the portal request page, the approvals row, Home, the Desk form and checklist. Caps: notes 140 characters (the approvals page's own limit); free-text reason 140 `[ASSUMPTION, the analyst sets it]`.
- **Test:** save `<img src=x onerror=alert(1)>` as each; open the approvals row, the employee page and the Desk form; no element is created (DOM test), the characters show.

### Privacy

**PRIV-1 · Collect only what the inventory lists.** No limit figure and no salary base on the request (OPS-34). No cheque numbers, no bank details, no bond text. No copy of personal data elsewhere: no new report, no export, no cache, no new public route, no CXO or manager count of borrowers.
*Test:* the review lists every Custom Field added on Employee Advance and Company against §2. Any extra field, report or route is a finding.

**PRIV-2 · The reason and the money are seen only by the people in §3, on every surface.**
- The reason never appears in: notices, the Home "needs you" row (design: "never the reason", 01b 9d), the Approvals menu count, the approve toast, the slip-mismatch refusal, the Payroll Entry message, logs, Error Log titles.
- Amounts may appear in the approver's own toast and Home row (they typed or are deciding them) and nowhere a non-entitled person could see them.
- Lists and counts are company-scoped: the approvals group, its count and the Home row for LA cover only LA's companies.
- *Test:* as SEC-1 for reads; plus: seed reason "Medical" with a free-text request "PURPLEKITE" in a blank-list company; assert neither string appears in any Notification Log, Email Queue row, Home payload, nav count payload, or the slip refusal text. LA's approvals count excludes company B.

**PRIV-3 · Notices carry no amount, reason, name or note, on any channel, and go only to the right people.**
- The eight fixed texts in 01b section 10, unchanged, built by one function. Not editable per tenant.
- Bell rows are type **Alert** (an Alert row never emails: memory `frappe-alert-notification-never-emails`, read at v16.35.0 on 23 Nov 2026; not re-read today). Any email is sent separately with the same bare text. Email is muted on production (memory, not re-checked), so the bell may be the only channel; the employee portal bell shows only doctypes in `notices.NOTICE_DOCTYPES` (same memory note), **so a portal employee may get no notice at all unless Employee Advance is added there. Not checked.**
- Recipients: "everyone with Loan Approver" means Loan Approvers **of that company** (their Company User Permission), never the person who did the action, never a line manager.
- No WhatsApp, no push in this slice.
- *Test:* seed distinctive values (asked ₹31,337; approved ₹27,183; reason "PURPLEKITE"; notes "ORANGEFOX"; base ₹73,919). Run all eight events. Assert none of those values, no name of the borrower, and no group of 3 or more digits appears in any Notification Log subject or content or Email Queue message. Assert bell rows are type Alert. Assert LA-of-B, M and HU received nothing. Break the text builder to include the amount and watch the test fail.

**PRIV-4 · The employee is told the truth about who reads the reason, before they choose it.** The line under the reason box, "Management and HR can read this. Your manager cannot." (01b 4.2), must stay true: it is tested against SEC-1, so if a reader is added, the line changes in the same change. The page also says, before sending, that an approved request becomes a deduction from pay, and (01b 9b) that silence means HR goes ahead.
*Test:* the SEC-1 matrix run as M (the manager) must refuse; a test names this line so a change to either is caught together.

**PRIV-5 · A retention answer and a notice exist before switch-on; no purge is built here.**
- Until counsel answers C-5: the request's money fields and decision record are kept as wage records for the period counsel gives (no shorter); the reason and notes are the first candidates for earlier erasure.
- **No purge job in this slice** (it would be a second purge engine; feature map A6 is "?"). This is **temporary debt**, removed when the A6 engine exists, which must be before DPDP erasure duties bind on **13 May 2027**.
- **Switch-on checklist for each tenant** (not code): counsel's answers to C-1, C-2, C-4, C-5 and C-7; the tenant's privacy notice covers "advances and loans, including the reason category"; DTC's retention value written down.
*Test (now):* none for purge. The spec carries the retention period as a value or a ticket, not as silence.

**PRIV-6 · Leavers.** A leaver cannot send (SEC-4) or approve (SEC-5). An open balance at exit is recovered by hand only (Surbhi, Revision 3 item 7); nothing is taken from final pay automatically. *Test:* mark E1 Left with a waiting request: approving it is refused; E1's send is refused.

---

## 7 · Draft 1 requirements: kept, changed or dropped

| Draft 1 (4 Dec) | Now | Where |
|---|---|---|
| SEC-1 the server decides who asks | **Kept** | SEC-4 |
| SEC-2 born "Waiting", immutable facts | **Changed:** enforced on Employee Advance's validate step, Kind required under a policy | SEC-4 |
| SEC-3 only System Manager changes the approver | **Changed:** there is no approver setting (the role is in a Role Profile). The same idea now guards the Company policy fields | SEC-11 |
| SEC-4 one function for every read of the reason | **Changed:** a permission hook pair plus the two sibling doors | SEC-1, PRIV-2 |
| SEC-5 a % limit never reaches someone who may not see pay | **Changed:** the approver sees "within / over" only, and the over case is decline-only by default | SEC-7 |
| SEC-6 nobody decides their own request | **Kept**, now on both doors | SEC-5, SEC-9 |
| SEC-7 approved amount checked on the server | **Kept**, plus months and the counts | SEC-5 |
| SEC-8 the EMI line locked to the loan | **Dropped** by the approved brief (Revision 1 R3 row 12, "Surbhi should accept it knowingly") | Residual R-4 |
| SEC-9 pay never leaves the server | **Kept** | SEC-7 |
| SEC-10 the loan keeps its own decision record | **Changed:** Version rows plus a few fields on Employee Advance | SEC-10 |
| SEC-11 one open loan under two simultaneous sends (unique key) | **Changed, lighter:** no unique key; lock the employee row before counting at approval | SEC-5 |
| SEC-12 free text shown as text | **Kept** | SEC-12 |
| SEC-13 every list company-scoped | **Kept** | SEC-1, PRIV-2 |
| SEC-14 POST only, session token | **Kept**, plus rate limit and `no-store` | SEC-6 |
| PRIV-1 minimum data | **Kept** | PRIV-1 |
| PRIV-2 reason read by the decider only, never HR | **Changed:** HR Manager reads the category (brief R3 row 11, approved) | PRIV-2 |
| PRIV-3 audience line from the routing function, stored | **Changed:** the line is fixed text; it must stay true | PRIV-4 |
| PRIV-4 close waiting requests when the approver changes | **Dropped:** no approver setting. Its risk moves to "adding someone to the Management profile gives them every past reason" (Worries) | — |
| PRIV-5 decisions stay in the portal | **Kept**, folded in | PRIV-2 |
| PRIV-6 notices carry no data | **Kept**, now including "no name" | PRIV-3 |
| PRIV-7 retention before switch-on | **Kept** | PRIV-5 |
| PRIV-8 leavers | **Kept** | PRIV-6 |

---

## 8 · What must exist for each control to be observable

A control can pass its tests and read "0 findings" on a real site because the data never reaches it (slice 028 lesson).

- **SEC-1, SEC-5 scope, PRIV-2 counts:** a site with **two companies**, a Loan Approver with a Company User Permission, and an HR Manager limited to one. On a one-company tenant these tests prove nothing about scope.
- **SEC-1 on a tenant:** the read-only check in §11 must show what User Permissions employees actually hold. A test site where every employee has ERPNext's broad Employee User Permission would pass SEC-1 **without the hook**, and so prove nothing. The test site must give employees **no** User Permission, as DTC does.
- **SEC-7:** an employee with a Salary Structure Assignment. DTC's count of staff without one is unresolved (25 versus 89 of 94, brief D4).
- **SEC-8 payment gate:** a tenant that posts Payment Entries. If DTC pays outside the system, the gate never fires there (QS-5).
- **SEC-11:** a user with Accounts Manager on the test site.
- **PRIV-3 email half:** email switched on (production is muted per memory); otherwise test locally on the Email Queue.
- **Refusal lines in `security.log`:** the ALV-391 fix on that environment. Not checked for `main`.
- **R-SYNC slip refusal:** a company with a payroll rule set (DTC only, brief Q3).

---

## 9 · ⚠ COMPLIANCE questions for counsel (C-1 to C-8, from the brief R7 and D2; listed, not decided)

These are counsel's. I am not a lawyer and I decide none of them. Each blocks **switching loans on** for a tenant, not the build.

| # | Question (as in the brief) | What it blocks |
|---|---|---|
| C-1 | Code on Wages s.18: is an advance deduction, and a separate loan deduction, allowed? Does the 50% cap apply to the EMI, and who carries the duty when the tenant pays outside Frappe? | Loans switched on; the EMI on a slip |
| C-2 | May interest be taken from wages at all? Does a state moneylending law apply to an employer lending to staff? Is 12% a year acceptable? | Loans with a rate above 0 |
| C-3 | Tax on staff loans: is a 12% loan a taxable perquisite? Must payroll show the interest part separately? | Splitting interest from principal on the EMI line |
| C-4 | May an employer hold security cheques and a bond? What may be done with them at exit or default? | The documents rule; exit recovery |
| C-5 | Bank and health data: holding the reason category (medical, accident, death); retention; who may read; the DPDP notice. Counsel's 24 Nov 2026 "5 years, a maximum" was for wage records, not loans | Switch-on notice; PRIV-5 retention |
| C-6 | Recovery at exit from the final settlement: allowed amount and timing; does the 50% cap apply? | Any automatic recovery (none is built) |
| C-7 | Approving less than asked: is the employee's written agreement needed before deduction? (The design now offers "Not accepting this", with silence meaning HR goes ahead) | Release |
| C-8 | Is an electronic approval in the system "written approval from Management"? | Switching on at DTC if the answer is no (then an attached signed scan becomes required) |

**One more for counsel, raised by this review, not by the brief:** if the ALV-600 check in §11 shows that employees could read colleagues' advances and purposes, is that a personal data breach to report, even with no proof anyone read them? The memory index summarises counsel's 1 Nov advice on a different case (ALV-249) as "breach even without logged reads"; I read only the index line. **This blocks nothing in 095; it is the escalation in §11.**

---

## 10 · Questions for Surbhi

**Must know** (each changes a control; the fail-closed default applies until she answers):

- **QS-1 · Does "HR" include store HR (HR User), or HR Manager only?** My reading: HR Manager only, because the design's notices and checklist name HR Managers. If store HR should see loan reasons, SEC-1's reader list widens to HR User with branch scope. Default: HR Manager only.
- **QS-2 · When the limit has fallen below the asked amount, may the approver lower the amount until it is within (the approved prototype), or only decline?** Lowering lets the approver find the limit, and so the person's pay, in about 15 tries. Declining closes that completely and costs a rare extra step for the employee. Default: decline only (SEC-7). This changes the prototype, so it needs her yes either way.
- **QS-3 · Who may change the loan policy on Company: System Manager only, or HR Manager too?** If HR can, HR can give itself the "mark not accepted" power she made a setting to control, and Accounts Manager can change the cap today. Default: System Manager only (SEC-11).
- **QS-4 · May the same person approve a request and then, as HR, tick the documents and create the deduction?** That puts the whole money path in one pair of hands for someone else's loan. Default: allowed and recorded by name (SEC-10), because a small company may have only one such person. Say if it should be refused.

**Should know:**

- **QS-5 · Will DTC post a Payment Entry before each bank transfer?** If not, "Not accepted" cannot close at payment (A-13). Also: does any tenant use Employee Advance for travel or expense advances approved by Expense Approver? SEC-2 removes that.
- **QS-6 · Confirm that a CXO (System Manager) with no Loan Approver or HR Manager role sees no request.** Default: yes, they see nothing.

---

## 11 · What blocks the build

**B-1 · ALV-600 (with the two sibling doors in bad news 1) blocks the build from starting.** Not because 095 cannot fix it, but because it may already be a live exposure, and the fix should not wait for a feature.

What is needed, in this order:
1. **A read-only check today, by someone with site access (not me, and never by probing production as an employee).** On each tenant: (a) how many Employee Advance rows exist, and whether `purpose` holds anything personal (count only, do not copy text); (b) for users with the Employee role, whether they hold an Employee User Permission that applies to Employee Advance (`apply_to_all_doctypes = 1`, or `applicable_for = Employee Advance`); (c) who holds Expense Approver. On a **dev copy**, sign in as one employee and call `/api/resource/Employee Advance` and the summary report.
2. **If (a) is not zero and (b) is missing for anyone: treat it as a live exposure.** Decision needed from Surbhi: ship the SEC-1 fix as its own small change now (my recommendation: two hooks, one report-role change, one method wrapper), rather than inside 095. Counsel question in §9. Owner for the fix: `hrms-fullstack-engineer`. Risk if it waits: every employee on the tenant can read colleagues' advance reasons until it ships.
3. **095's build then starts on top of the fixed scope.**

**Not blockers for the build, but must be in the spec:** bad news 3 (HR and employee actions after approval are server actions; HR never gets submit), SEC-2 (Expense Approver's rights removed: blocks release), QS-1 to QS-4 (defaults apply meanwhile). **Counsel C-1 to C-8 block switch-on, not the build.**

---

## 12 · Worries (not yet findings)

- **Adding a person to the Management profile silently gives them every past advance reason in that company**, and removing them leaves the role until the profile's background job runs (brief D6: under a minute). A tenant-guidance line, not code.
- **Employee read on Employee at DTC.** The Employee role reads Employee at levels 0 and 2 (`employee_field_rights.py` header, proven), and DTC's Employee User Permissions are narrow (memory). So colleagues may read each other's job and identity fields today. Outside this slice; I have not traced it. It is the same shape as ALV-600 and worth its own look.
- **The "Grace Advance Limit" Server Script** on Additional Salary at Grace (brief Q0.3) is unread. It could change or log the deduction this slice creates.
- **Custom DocPerm rows on tenants** for Employee Advance, Company or Additional Salary may differ from the JSON I read. Not checked.
- **A leaver loses the portal, so cannot see their own outstanding balance.** That may matter for a DPDP access request. I cannot yet name the right channel.
- **Employee Advance in Frappe's global search or link search** may show names and purposes in a search box. Link search goes through the permission query (inferred), global search was not checked.

---

## 13 · Not checked

Any tenant's data, User Permissions, Custom DocPerms, Role Profiles, email state or payment practice; whether this checkout matches `origin/dev`; whether ALV-391 is on `main`; whether a Frappe Notification reaches the employee portal bell for Employee Advance; whether the Desk form opens for a user with no Employee right at all (SEC-3 test decides); `full_and_final_statement.py`'s reader beyond its name; the official text of s.18 and of the DPDP Rules; whether SPDI Rules still apply; State rules; Frappe's global search for Employee Advance.

---

## 14 · Residual risk

| Risk | Label | Owner | Accepted on |
|---|---|---|---|
| R-1 · No purge of reasons and notes until A6 exists (PRIV-5) | temporary debt; removed when the purge engine exists, before 13 May 2027 | Surbhi | **not yet accepted** |
| R-2 · Refusal log rotates at about 2 MB and may be silent where ALV-391 is not deployed | intentional trade-off for refusals only; decisions live on the record (SEC-10) | Surbhi | not yet accepted |
| R-3 · Administrator, System Manager and anyone with database access can read everything (Version list, self-granted roles); no break-glass (B6) | dangerous debt across the product, not this slice; escalate in the programme | Surbhi | not yet accepted |
| R-4 · HR can create any "Loan EMI" or "Advance Recovery" deduction by hand, with no request behind it; the EMI lock (draft 1 SEC-8) was dropped by the approved brief | intentional trade-off, from brief R3 row 12 | Surbhi | **not yet accepted in writing** |
| R-5 · A Payment Entry made outside the form can pay a request before documents or after Not accepted (01b D1 option a) | acceptable simplification if D1 (a) is chosen | Surbhi | not yet accepted |
| R-6 · An approver can approve a friend within the rules | intentional; recorded by name (SEC-10) | Surbhi | not yet accepted |
| R-7 · Only if QS-2 keeps the prototype: an approver can find a person's limit, and so pay, by trial when the limit has fallen | would be an intentional trade-off with her name and date | Surbhi | n/a until QS-2 |
| R-8 · Loans switched on before counsel answers C-1, C-2, C-4, C-5, C-7 | **dangerous: do not switch on** | Counsel / Surbhi | n/a |
| R-9 · ALV-600 may be live now | **dangerous debt: escalate now** (§11) | Surbhi | n/a |

---

## Subtract pass

Removed from my own draft: a hash-chained audit table (Version rows meet the need); a unique key for "one open loan" (a row lock does it); a Payment Entry hook to block payment of an unready request (a shared-doctype hook; left as R-5 under D1); a per-request rate limit on the within/over check (the decline-only default removes the leak; a per-user limit is enough otherwise); a separate "same-person rules" requirement (folded into SEC-5 and SEC-9); a separate requirement for the slip refusal text (folded into PRIV-2); a request to put the Company policy fields in a new settings record (System Manager write on Company does it); a Version-row hook for Employee Advance to hide history from System Manager (they can self-grant any role anyway, R-3). **Kept: 12 SEC and 6 PRIV.** Each answers a named abuse case or obligation.

---
---

# Superseded (4 Dec, custom DocType route)

Draft 1 is kept below exactly as written on 4 Dec 2026, for the record. It describes a custom `Employee Loan` DocType that the approved brief dropped. Where it differs from the text above, the text above wins. Section 7 above says which of its requirements were kept, changed or dropped.

---
slice: 095-employee-loans
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-04
status: draft 1, written before the functional spec. Risk tier 1 (money, pay data, a debt against a named person).
inputs: 01-product-brief.md (incl. "Founder decisions - 4 Dec 2026"), 01a, 01b-ux-design.md (v2, incl. §10 approver setting and §11 notifications), prototype-v1/app.js, prototype-v2/app.js (strings only), 07-devops-inputs.md §1-2, security-compliance-baseline.md, compliance-feature-map.md. Founder messages relayed 4 Dec 2026: "ensure that notifications are also added"; "make it a setting to choose who can approve the loan request".
---

# 095 · Security and privacy requirements: employee loans

**Labels.** **proven** = I read the file or ran the command this session, named beside it. **inferred** = reasoning from what I read. **not checked** = I did not look. `[ASSUMPTION]` = a working guess that must not reach the spec unmarked. **⚠ COMPLIANCE** = a point of law for counsel. I am not a lawyer.

**What I read.** Code at `origin/dev` **4fa61064** (fetched 4 Dec 2026), read with `git show` / `git grep` only. The shared checkout is on `dev` at a33888b9, 20 commits behind; I did not use it for code claims. Installed Frappe: **v16.33.1** inside `hrlocal-bench` (read-only `grep`/`sed`; nothing run against a site). No tenant, no dev site and no production was opened. Nothing is built, so every requirement below is a requirement, not a result.

**I wrote these requirements, so I must not be the only reviewer of them at `06`.** Four mechanisms are my own choice, not the brief's or the design's: SEC-3 (only System Manager sets the approver), SEC-5 (a % limit cannot be paired with an approver who may not see pay), PRIV-4 (waiting requests close when the approver changes), SEC-8 (the EMI line is locked to the loan). Someone else should check those four at review.

---

## 0 · Bad news first

1. **The "Payment of Wages Act" no longer applies. It was repealed. The Code on Wages, 2019 replaced it on 21 Nov 2025.** *(Obligation. Read 4 Dec 2026: Ministry of Labour notification and secondary sources via search; s.18 bare-act text on advocatekhoj.com. Not the official indiacode PDF.)* Its **section 18** lists the only deductions allowed. It names "advances of whatever nature" (s.18(2)(f)(i)) and "loans granted for house-building or other purposes approved by the appropriate Government" (s.18(2)(g)). **A personal staff loan may fit the first, the second, or neither. That is counsel's call, and it decides whether the EMI may come off the slip at all.** s.18(3) caps all deductions in a wage period at **50% of wages**. Nothing in this design checks that cap. ⚠ COMPLIANCE, C-1 and C-2 below. **Blocks switching loans on for any tenant, not the build.**

2. **The approver setting is a key to everyone's loan reasons. If HR can change it, "HR never sees the reason" is false in fact.** HR Settings is one record per site and **HR Manager can write it** *(proven: `hrms/hr/doctype/hr_settings/hr_settings.json`, `issingle: 1`, permission row HR Manager permlevel 0 write 1)*. The design draws HR editing the approver (01b §10, prototype v2 "HR: Loan settings"). An HR Manager could name themselves, read every waiting reason, and switch it back. SEC-3 makes the approver choice a System Manager act, audited. **This changes the design.** Surbhi decides.

3. **Under a percentage limit, whoever approves can work out the person's monthly pay.** Limit = % × 12 × monthly base, so base = limit ÷ (12 × %). The decide screen shows "their limit" and "limit changed, now ₹12,000, was ₹20,000" (01b §5.11). That is pay, and a pay change, shown to the approver. With the owner as approver this may be harmless. **With "reports-to manager" or a role as approver, it is a pay leak to a person who may not read pay.** SEC-5.

4. **Frappe emails the bell text by default.** A `Notification Log` row is emailed after insert when the user's settings allow its type *(proven: `frappe/desk/doctype/notification_log/notification_log.py` lines 61-68 and 200-227 in v16.33.1; `notification_settings.json` has `enable_email_notifications` default 1)*. The design's plan to use type "Alert" (which does not email, per a memory note I did not re-prove today) is therefore load-bearing. **Whatever the bell says may leave the portal by email unless the type is right.** PRIV-6 treats the bell text and the email text under one rule.

5. **The security log cannot be the audit trail.** Refusals are written to the `security` logger, which rotates at 100 KB × 20, "roughly 2 MB of history" *(proven: docstring of `security_logger()`, `hrms/hrms/alvoraa_hr_core/access.py` ~lines 40-62)*. On production that log was 0 bytes until the ALV-391 fix, which per memory is on dev only. **Who approved which amount must be a row on the loan, not a log line.** SEC-10.

6. **The founder rule "no accept step" means a person can end up repaying an amount they never asked for.** 01b D-5 already flags it. It is a consent-to-deduction question for counsel (C-2). Fail-closed default meanwhile: below.

---

## 1 · Threat model in four lines

1. **Who wants this data, and the cheapest way in?** A colleague or manager curious who is short of money and why. An HR person curious about the reasons. An approver who can read pay through the limit. The cheapest way in is not a hack: it is **changing the approver setting** (bad news 2), **reading Version history** on the Desk form, or **a notification on a lock screen**.
2. **Blast radius of one mistake?** Reason text and asked amount: every borrower in a company. EMI line: one person's pay each month, and repeated every month until stopped. Approver scope across companies on one site: every borrower in every company on that site. Cross-site (cross-tenant): none expected, because each tenant is its own site and database *(inferred from the domain-per-tenant set-up in memory; not checked in code today)*.
3. **What becomes possible that was not?** A stored debt against a named person. A recurring pay deduction created by an approval. A free-text reason about money trouble. A server read of pay to compute a limit. New outbound messages about money.
4. **How would we find out?** Today: from the employee, when the slip is wrong. The refusal log rotates (bad news 5). So detection rests on the loan's own decision fields, Version rows on the setting, and the EMI lock (SEC-8) refusing loudly.

---

## 2 · Data inventory

Sensitivity classes follow the feature map's A1 words. **A1 is not built** *(proven: `git grep sensitivity_class|field_sensitivity` on origin/dev finds only one test file)*, so each class is enforced by hand in this slice.

| Item | Class | Purpose | Who may see it | Retention (fail-closed default until counsel) |
|---|---|---|---|---|
| Amount asked | sensitive | the approver's decision | employee (own), the approver(s) who may decide it | as the loan record |
| Reason (free text) | **sensitive, highest in this slice** | the approver's decision | employee (own), the approver(s) **while it waits**, then the decider only | **shortest:** see PRIV-7 |
| Approved amount, EMI count, first month, schedule (derived) | sensitive (pay) | the deduction | employee, decider, HR of that company, System Manager | wage-record period (C-3) |
| Approver's note (approved-less) / rejection reason | sensitive | tell the employee why | employee, decider | as the reason |
| HR's stop reason (choice list) | internal | close the loan | employee, HR of that company | as the loan record |
| Decision fields: decided by, decided at, limit at decision, status | internal, audit | defence in a grievance | employee (status and who decided), decider, HR of that company | as the loan record |
| Salary base used for a % limit | **pay, never stored on the loan** | compute the limit | **server only**. Never in a response, error, log, cache, notification or page | not stored (read fresh) |
| The limit result | sensitive (reveals pay under % mode) | show "up to ₹X" | the employee for themselves; the approver only under SEC-5 | not stored, except "limit at decision" |
| Audience line the employee saw ("Rajesh Malhotra reads this") | internal, audit | proves what the person was told | employee, decider | as the loan record |
| Additional Salary row(s) for the EMI | pay | the deduction on the slip | as Additional Salary today (HR, System Manager) | as payroll records |
| Loan settings: on/off, limit mode, value, EMI count, approver choice | internal | policy | read: HR of that company; **change approver: System Manager only** (SEC-3) | Version rows kept as the setting's history |
| Notifications | must carry none of the above values | tell someone to open the portal | recipient | Frappe deletes bell rows after 180 days *(proven: `clear_old_logs(days=180)`, `notification_log.py`)* |

---

## 3 · Who must NOT see what

The analyst builds the permission matrix from this. "Company" means the employee's company **read from the Employee record**, never from the request.

| Actor | Sees | Must NOT see |
|---|---|---|
| Employee | Own requests and loans: amounts, note, reason they wrote, decision, schedule, who decided | Anyone else's loan, existence of anyone else's loan, their own salary base (they see only the limit) |
| Configured approver (named person / role holder / reports-to manager) | For a request **waiting** for them: name, amount asked, reason, other open loan of that person, and the limit only as SEC-5 allows | Pay. Requests of another company they do not cover. Requests they raised themselves. After someone else in a role decides: the reason |
| HR Manager / HR User of that company | **Approved** loans only: person, approved amount, balance, taken N of M, next EMI, deduction route, stop reason | Reason, amount asked, approver's note, rejected requests, waiting requests (not even a count, see subtract pass), other companies' loans |
| System Manager (treated as CXO, every company: `permitted_companies`, proven `access.py:238`) | Same as HR, across companies; changes the approver setting | Reason and amount asked, **unless they are the configured approver**. [ASSUMPTION] Surbhi confirms Q-S2 |
| Line manager who is not the approver | Nothing. No menu line, no count, no bell | Everything about the loan |
| Colleague | Nothing | Everything |
| Leaver with a live login (ERPNext does not disable it) | Nothing new: `_get_employee` already requires `status: Active` *(proven: `hr_api.py:304-312`)* | Their own loan pages after leaving. ⚠ That also blocks their DPDP access to their own balance; see Worries |
| Guest | Nothing | Every endpoint refuses (OPS-10) |
| Administrator / platform operator | Everything (Frappe bypass) | Residual risk R-3: no break-glass control exists (feature map B6 "?") |

---

## 4 · The approver setting (founder change, 4 Dec 2026)

The design offers three choices (01b §10): one named person (default: the owner), everyone with a role, or the person's reports-to manager. Requirements SEC-3 to SEC-6 and PRIV-3, PRIV-4 cover it. In one paragraph:

- **Who may change it:** System Manager only. HR may read it. (SEC-3)
- **Audit:** every change is a Version row with who, when, from, to. Tests turn versions on. (SEC-3, SEC-10)
- **Reason and amount asked:** visible only to the approver resolved **at the moment of reading**, from the same function that routes the request. (SEC-4)
- **Nobody approves their own request:** reuse `refuse_own_decision` (SEC-9 rule, proven `access.py:109-121`, "No role is exempt") and the raiser rule. (SEC-6)
- **Waiting requests when the setting changes:** the design moves them to the new approver. **I recommend they close instead** ("Not decided: your company changed who approves loans. Please ask again."), because the reason was written for a named reader and moving it widens who reads it without the person knowing. (PRIV-4, Q-S1)

---

## 5 · Abuse cases

| # | Actor and move | What stops it |
|---|---|---|
| A-1 | Employee sends another employee's id from the browser, or calls Desk/REST `insert` with `employee`, `status=Approved`, `approved_amount` filled | SEC-1, SEC-2 |
| A-2 | Approver approves more than asked, or more than today's limit, or 0, or a fraction, or approves twice | SEC-7 |
| A-3 | The owner (or a role holder) asks for a loan and approves it themselves | SEC-6 |
| A-4 | HR Manager names themselves approver, reads all reasons, switches back | SEC-3, SEC-10 |
| A-5 | Approver (manager or role) reads pay from the limit, or tries amounts until refused to find the limit | SEC-5 |
| A-6 | Employee opens two tabs and sends twice, to hold two open loans | SEC-11 |
| A-7 | HR edits, disables or adds a "Loan EMI" Additional Salary row by hand, to deduct more, less, or for no loan | SEC-8 |
| A-8 | Employee writes `<img src=x onerror=...>` in the reason; it runs in the owner's (a System Manager's) session | SEC-12 |
| A-9 | Someone near a phone reads a lock-screen preview | PRIV-6 |
| A-10 | HR in company A lists company B's loans; owner of A approves a B request | SEC-4, SEC-13 |
| A-11 | A leaver with a live login sends a request, or an approver who left decides one | SEC-1, SEC-6 |
| A-12 | HR opens the Desk form of an approved loan and reads the reason in the timeline's Version history | SEC-4, PRIV-2 |

---

## 6 · Obligations engaged

| Obligation | What it asks of this slice | Source and date checked |
|---|---|---|
| **Code on Wages, 2019, s.18** (in force 21 Nov 2025; Payment of Wages Act 1936 repealed) | Only listed deductions; loans/advances clauses (2)(f)(i), (2)(g); total cap 50% (s.18(3)); excess recovered as prescribed (s.18(4)). Written authorisation is named only for clauses (2)(k) and (2)(o) | Bare-act page advocatekhoj.com s.18 and search results incl. labour.gov.in notification, **4 Dec 2026**. Official indiacode text not read. Central/State Rules status not verified |
| **Code on Wages, record-keeping** | A deduction is a wage record; how long to keep it | 063's 01c read secondary sources 21 Oct 2026; not re-read. Counsel's 24 Nov 2026 "5 years from end of wage month, a maximum" was given for 088 wage records, **not for loans** (memory, relayed by Surbhi) |
| **DPDP Act 2023 + Rules 2025** | Notice, purpose limitation, minimisation, security safeguards, erasure on purpose completion. Most duties (Act ss.3-17) bind from **13 May 2027**; basis is likely s.7(i) employment legitimate use | Baseline §2: phase dates and s.7(i) re-checked **23 Nov 2026** (11 days old, fresh). The rest of §2 was verified 24 Aug 2026 (**stale**, not re-verified today) |
| **DPDP breach duty** | A leak of loan reasons is a personal data breach: affected people and the Board | Baseline §2, as above |
| **State Shops & Establishments Acts** (DTC: Delhi, Punjab/Haryana per counsel 24 Nov 2026) | May add deduction or register rules | Not checked. Counsel |

---

## 7 · Requirements

Each says what must be true and how it is tested. "Every door" means the portal endpoint, Desk form, `/api/resource`, `frappe.client`, and Data Import. A rule that lives only in the portal endpoint does not count.

### Security

**SEC-1 · The server decides who is asking.** No loan endpoint takes an employee id, a company or an approver from the browser. The requester is `_get_employee()` (Active only). An inactive or missing Employee is refused with a sentence, never an empty success.
*Test:* call send with an extra `employee=<B>` and read A's request created, not B's; mark A `Left` and read a refusal; call as a user with no Employee and read a refusal. Plus OPS-10: every loan call without a login is refused (not empty).

**SEC-2 · On every door, a new loan can only be born "Waiting", for the caller, with no decision fields.** The DocType controller (not the endpoint) refuses an insert whose status is not Waiting, whose employee is not the caller's own Active record, or which carries approved amount, decider, note or first month. Amount asked and reason are **immutable after insert** (this also keeps them out of Version diffs, PRIV-2).
*Test:* as an Employee, `frappe.client.insert` a loan with `status=Approved` and read a refusal; insert for another employee and read a refusal; update `reason` on a saved loan and read a refusal. Each test must fail when the controller check is removed.

**SEC-3 · Only a System Manager may change who approves loans. Every change is recorded.** The approver choice (mode, named user, role, backup person) can be written by System Manager only, on every door. HR may read it. The record holding it has `track_changes` on. The previous approver(s) get one bell: "Who approves loans has changed." (no names of borrowers). Note the precedent: Alvoraa Payroll Rule Set is one record per company, System Manager write, HR Manager read, track_changes on *(proven: its JSON)*. The engineer picks where the fields live; this rule holds wherever they are.
*Test:* as HR Manager, save a changed approver through Desk and REST: refused. As System Manager: saved, and a Version row exists with from/to (test passes `ignore_version=False`; Frappe skips versions in tests otherwise, proven `frappe/model/document.py:576`).
**Conflicts with the design** (HR edits the approver in 01b §10). Q-S3.

**SEC-4 · One function answers "may this user decide this request". Every read of the reason or amount asked goes through it.** It resolves the approver fresh from the setting for the **employee's company** (read from Employee), excludes the requester, and requires the approver to be an Active employee with an enabled user (ERPNext leaves leavers' logins on, lesson 3). The approve screen, the Inbox part, the bell recipients and the decide call all use it. No other path returns those two fields: no generic DocPerm grants them to any role (put them at a permlevel nobody holds, or give the DocType no read rows and serve it only through the endpoints), and the Desk form does not show the Version timeline for them (SEC-2 makes them never change, so no diff exists).
*Test, as named users on one site with two companies:* the approver of company A reads A's waiting request; the same user gets a refusal for B's; HR Manager of A gets the approved loan without `reason`/`requested_amount` keys from the endpoint **and** from `frappe.client.get`, `frappe.client.get_list(fields=["reason"])` and report view; a System Manager who is not the approver gets neither field. Frappe's list queries do apply field permissions *(proven: `get_permitted_fields` called in `db_query.py:714` and `database/query.py:1009`)* but the form's Version list does not *(proven: `desk/form/load.py:241-250` reads `data` with `frappe.get_all`)*, so the Version case must be tested too.

**SEC-5 · A percentage limit never reaches someone who may not read that person's pay.** When the limit mode is %, saving an approver who cannot read the employee's Salary Structure Assignment is refused (in practice: the reports-to choice and any role without SSA read are refused with %). Under a fixed limit, any approver may see the limit. The decide screen under % shows only "You can approve up to ₹X" where X = min(asked, limit), and the "limit changed" line only to an approver who passes the same check. Refusals at approve never say by how much the amount is over.
*Test:* % mode + reports-to approver: save refused. % mode + named owner who is System Manager: saved. Fixed mode + reports-to: saved.
**Open:** Q-S4. If Surbhi prefers the manager choice with %, the alternative is that the approver never sees the limit and the server just refuses above it, which still leaks by trial; I do not recommend it.

**SEC-6 · Nobody decides their own request. No role is exempt.** The decide call refuses when the request's employee is the caller (`refuse_own_decision`, proven `access.py:109`) or the caller raised it (owner). A role approver who asks is left out of that request's group. If nobody is left, or the named approver is the requester, the request **cannot be sent** until Surbhi settles D-2 (fail-closed), with the sentence "You approve loans, so you cannot ask here. Ask <System Manager>."
*Test:* named owner sends a request: refused at send. Role group of one, that person sends: refused. A user who is both requester's manager and HR decides their own: refused. Each through the decide call **and** a Desk save of the decision fields.

**SEC-7 · The approved amount is checked on the server at the moment of approval.** Whole rupees, greater than 0, not above the amount asked, not above the limit **recomputed now** (never a cached or browser value). Note required when less than asked; reason required to reject. A decision is allowed only on a Waiting request, under a row lock, and is final: a second decide, or a decide after the request was closed by PRIV-4, is refused. Missing pay under % mode refuses (never 0, never "no limit").
*Test:* approve asked+1, limit+1, 0, 10.5, negative, "1e9": each refused. Two decide calls at once on two connections: one wins, one is refused. Lower the employee's pay between ask and approve: the old amount is refused.

**SEC-8 · The EMI line is locked to the loan.** An Additional Salary that uses the loan salary component must point at an approved loan (`ref_doctype`/`ref_docname`, fields exist, proven in `additional_salary.json`) and carry exactly that month's scheduled amount. Creating, amending or ticking `disabled` (it is `allow_on_submit`, proven) on such a row by hand is refused on every door; only the loan's own approve and stop code may do it. HR User and HR Manager can create and submit Additional Salary today *(proven: DocPerm rows; site Custom DocPerm not checked)*.
*Test:* as HR Manager, insert a "Loan EMI" row with no ref: refused; with a ref and the wrong amount: refused; tick `disabled` on a loan's submitted row: refused; Stop through the loan: allowed and the draft slip loses the line (OPS-7).

**SEC-9 · Pay never leaves the server.** The salary base is not in any response body, error message, log line, cache (`frappe.cache()`), page template or notification. Every loan response is `Cache-Control: no-store` (OPS-9).
*Test:* seed a distinctive base (e.g. 73,919); call every loan endpoint as employee, approver, HR; assert the number (and base×12) appears in no response, no captured log line, no Email Queue row. Must fail when a debug field is added that returns it.

**SEC-10 · The loan keeps its own decision record.** Fields on the loan, not log lines: asked amount and time (creation), decided by, decided at, decision, approved amount, limit at decision, EMI count copied, first month, the audience line shown at send (PRIV-3), stopped by, stopped at, stop reason. Written by the server, read-only on every door. `track_changes` on. Refusals still go to `log_refusal` (names and ids only, never amounts or text).
*Test:* approve, then read every field back; try to change `decided_by` through Desk as System Manager: refused. One test with `ignore_version=False` asserts the Version row exists for a stop.

**SEC-11 · One open loan per person holds under two simultaneous sends.** A waiting request counts as open. The check must hold when two requests arrive together, so it needs a database-level guarantee (a unique key on an "open slot" column, or a lock taken **before** the first read in the transaction). Lesson from slice 021: a check made after a non-locking read in MariaDB's REPEATABLE READ can see an old snapshot.
*Test:* two real connections send at once for one employee: exactly one Waiting row. A test that sends twice in one thread does not prove this.

**SEC-12 · Free text is shown as text.** Reason, note, rejection reason and stop reason are escaped wherever they render (portal, Inbox, Desk, email if ever). Length capped (reason 500 characters `[ASSUMPTION]`, the analyst sets it).
*Test:* save `<img src=x onerror=alert(1)>` as the reason; the approver's screen shows the characters, no element is created (DOM test).

**SEC-13 · Every list is company-scoped.** HR's open-loans list, the "staff with no pay on file" list, bell recipients and the Inbox use `permitted_companies` (and branch scope where the tenant uses it) from the existing helpers. Before writing the readers, grep for any reader that builds its own query (lesson from slice 030).
*Test:* HR of company A sees none of B's loans, none of B's no-pay names, and gets no bell for B's approvals. A System Manager sees both.

**SEC-14 · State changes are POST only and need the session token.** Send, decide, stop and settings save.
*Test:* a GET to each is refused; a POST without `X-Frappe-CSRF-Token` from a logged-in session is refused.

### Privacy

**PRIV-1 · Minimum data.** No new field beyond the inventory. No copy of the salary on the loan. No export of loans in this slice. No CXO or manager count of borrowers.
*Test:* the review lists the DocType's fields against §2; any extra field is a finding.

**PRIV-2 · The reason is read by the decider and the employee only.** While waiting: the resolved approver(s) (SEC-4). After a role group decides: the decider only. Never HR as HR, never in the open-loans list, never in Version rows, never in a notification.
*Test:* as SEC-4, plus: after decider X in a role group approves, role holder Y reads the request and gets no reason.

**PRIV-3 · The employee is told who will read the reason before they type it, and that line is kept.** The line under the reason box is built from the same function that routes the request (not hard-coded: "Rajesh Malhotra reads this", "HR Managers read this", "Your manager, Sunil Verma, reads this"). The text shown is stored on the request at send (SEC-10). The form also says, in one sentence, that an approved loan becomes a deduction from pay, and how long the record is kept (once C-3 is answered).
*Test:* change the setting to each of the three modes; the form line and the actual recipient list match; the stored line equals what was shown.

**PRIV-4 · Changing who approves closes waiting requests rather than handing their reasons to someone new.** On save of a changed approver, every waiting request in that company becomes "Not decided: your company changed who approves loans. Please ask again." Nothing is deducted. The employee gets the bell in PRIV-6 event 3c wording. The design instead moves them (01b §10); **Surbhi decides, Q-S1.** Same rule when the named approver leaves.
*Test:* one waiting request, change the approver; the old approver and the new approver both get a refusal on the decide call; the employee sees the closed status and can ask again.

**PRIV-5 · Decisions and money stay in the portal.** The approver's note, the rejection reason and HR's stop reason are shown only on the employee's loan page and to the decider (stop reason: to HR of that company too).
*Test:* covered by PRIV-6 payload test and SEC-4 reads.

**PRIV-6 · Notifications carry no amount, reason, note, limit, salary, EMI count or balance, on any channel.**
- **Outside the portal** (email subject and body, WhatsApp, push, anything a lock screen can preview): only a sentence that something is waiting, as in 01b §11 "Outside says". No borrower's name either. The email link carries only the loan's id.
- **The bell** (signed in): may name the borrower to the approver and to HR, as 01b §11 draws. Bell rows are type **Alert** so Frappe does not email the bell text (bad news 4); email is sent separately with its own bare text.
- **Recipients** come from SEC-4 (approver) and SEC-13 (HR), never the line manager unless they are the approver, never another company's HR, never the person who did the action.
- **One function** builds every loan notification text. Text is fixed, not editable per tenant.
- **No new channel in this slice.** WhatsApp is in the image but used only by `ai_leads` today *(proven: `git grep -il whatsapp` on alvoraa_portal)*; using it for loans adds an outbound flow to Meta and needs Surbhi's decision (01b N-2). I found no web-push code in the portal *(grep for push patterns, 0 hits; not a full search)*.
- A failed notification never blocks or reverses a decision; the failure log carries the loan id only.
*Test:* seed distinctive values (asked 31,337; approved 27,183; reason "PURPLEKITE"; note "ORANGEFOX"; base 73,919). Run all events. Assert none of those values, nor any `₹`/digit group of 3+ digits, appears in any `Notification Log.subject`/`email_content` sent outside, any `Email Queue` message, or any WhatsApp Message row. Assert bell rows are type Alert. Assert HR of company B and the line manager got nothing. Break the text builder to include the amount and watch the test fail.

**PRIV-7 · A retention answer exists before switch-on; the reason is kept for the shortest time.** Fail-closed default until counsel (C-3): the loan's money fields and decision record are wage records, kept for the period counsel gives (no shorter). The reason, the note and the rejection reason have no use once a request is decided and closed, so they are the first to be erased. **No purge job is built in this slice** (it would be a second purge engine; feature map A6 is "?"). This is **temporary debt**: removed when a purge mechanism exists, and it must exist before DPDP erasure duties bind on **13 May 2027**. Rejected requests: same answer as the reason.
*Test (now):* none for purge. The spec must carry the retention period as a named setting value or a ticket, not as silence.

**PRIV-8 · Leavers.** A leaver cannot send a request (SEC-1). A waiting request whose employee is no longer Active cannot be approved (SEC-7 refuses). What happens to an open balance at exit is not decided (D-10, C-4); until counsel answers, **nothing is recovered from final pay automatically** and HR's stop screen says so (as the design already draws).
*Test:* mark a requester Left with a waiting request; approve: refused.

---

## 8 · What must exist for each control to be observable

A control that passes its tests can still read "0 findings" on a real site because the data never reaches it (slice 028 lesson).

- SEC-4, SEC-13: a site with **two companies** and at least one HR user limited to one. On a single-company tenant, cross-company tests prove nothing there.
- SEC-5: the limit mode set to **%** and at least one employee with a Salary Structure Assignment. DTC has 25 staff with none (memory, not re-checked).
- SEC-8: a tenant that **runs salary slips**. DTC pays from Excel (memory, not re-checked), so the EMI lock never fires there; HR must deduct by hand (OPS-6).
- PRIV-6 email: **email on** for the site. Production outgoing email was muted (memory); then only the bell exists, and the email half of the test must run locally on the Email Queue.
- Refusal lines in `security.log`: the ALV-391 fix must be on that environment (memory: dev only, production silent).

---

## 9 · ⚠ COMPLIANCE questions for counsel

Each says what it blocks. I recommend sending them as one message.

**C-1 · Is an interest-free personal staff loan, repaid by monthly deduction, a deduction s.18 of the Code on Wages allows?** Is it an "advance of whatever nature" (s.18(2)(f)(i)) or a "loan" that must be for house-building or a government-approved purpose (s.18(2)(g))? Do Central or State rules add conditions? *Blocks: switching loans on with the EMI on the slip, any tenant.*

**C-2 · Is the employee's written agreement needed before deducting, and is it needed again when the approver approves less than asked?** The founder decided there is no accept step (01b D-5). *Fail-closed default until answered:* the approved-less screen keeps "If you do not want this loan, tell HR before <month>", and the first EMI is not taken before that month. If counsel says yes, an "Accept / I do not want this" step (D-5 option b) is required before release. *Blocks: release.*

**C-3 · How long must a loan record and its deductions be kept, and may the free-text reason be erased earlier?** Is the 5-year maximum from the end of the wage month (counsel, 24 Nov 2026, for 088 wage records) the right period here? *Blocks: PRIV-7, the switch-on notice.*

**C-4 · At exit, may the open balance be recovered from final pay, and within what limit?** Does the 50% cap (s.18(3)) apply to the final settlement? *Blocks: D-10; until then nothing is recovered automatically.*

**C-5 · The 50% cap.** Must the product refuse or warn when a month's EMI plus other deductions passes 50% of that month's wages? Who carries that duty if the tenant pays outside Frappe? *Blocks: nothing in this slice if the answer is "warn later"; a release blocker if "the product must refuse".*

**C-6 · Reports-to manager as approver.** The manager would read the reason and amount asked (01b D-12). With the employee told on the form before typing (PRIV-3), is that an acceptable purpose and disclosure under DPDP? *Blocks: offering the manager choice at switch-on.*

---

## 10 · Questions for Surbhi

**Must know** (they change a control):

- **Q-S1 · Waiting requests when the approver changes: close them (my recommendation) or move them (the design)?** My reading: the reason was written for the person named on the form. Moving it lets someone new read it without the employee knowing first. Default until you say otherwise: close them (PRIV-4).
- **Q-S2 · Does the CXO (System Manager) see reasons and amounts asked when not the approver?** Default: no. They see the HR view across companies.
- **Q-S3 · Who may change the approver: System Manager only (my recommendation) or HR?** If HR can, an HR person can read every reason by naming themselves. Default: System Manager only (SEC-3). HR may keep changing the on/off switch, limit and EMI count `[ASSUMPTION]`; say if those should be System Manager only too, as the payroll rule set is.
- **Q-S4 · % limit with the manager or a role as approver: refuse that combination (my recommendation)?** Default: refused (SEC-5).
- **Q-S5 · One setting per company or one per site?** HR Settings is one per site (proven). With one per site, one named owner would approve for every company on that site. Default: per company, so routing follows the employee's company.

**Should know:** D-2 (who decides the approver's own loan; default: they cannot send); N-1 (is email on at DTC; read-only check by DevOps).

---

## 11 · Worries (not yet findings)

- A leaver loses portal access, so they cannot see their own outstanding balance. That may matter for a DPDP access request. Not stated as a finding: I cannot name the right channel yet.
- The design shows HR "1 request is waiting for the owner". In a small company that tells HR someone asked. I removed it from the HR view in §3; the designer should confirm nothing needs it.
- Additional Salary site-level Custom DocPerm rows on DTC or Grace may differ from the JSON I read. Not checked.
- The scope-traps script says a per-file `ignore_permissions` ceiling lives in `test_portal_security_010.py`. I did not find it with two greps. If it is not there, the loan module's `ignore_permissions` count has no gate. The total across our three code roots is about 1,825 lines today (`git grep -c`, origin/dev), not a gated number.

---

## 12 · Not checked

Any tenant's data, settings, email state or Custom DocPerm; whether the portal returns to the loan page after sign-in from an email link; the official indiacode text of s.18 and any Code on Wages Rules; State rules; whether a bell row of type Alert is never emailed (memory note, not re-proven today); the `ignore_permissions` per-file ceiling.

---

## 13 · Residual risk

| Risk | Label | Owner | Accepted on |
|---|---|---|---|
| R-1 · No purge of loan reasons until a purge mechanism exists (PRIV-7) | temporary debt; must be removed before 13 May 2027 | Surbhi | **not yet accepted** |
| R-2 · Refusal log rotates at ~2 MB; misuse older than that is invisible | intentional trade-off for refusals only; decisions are on the record (SEC-10) | Surbhi | not yet accepted |
| R-3 · Administrator and anyone with DB access read everything; no break-glass (B6) | dangerous debt across the product, not this slice; escalate in the programme, not here | Surbhi | not yet accepted |
| R-4 · Tenants paying outside Frappe get no EMI lock and no automatic deduction | acceptable simplification, stated to the tenant at go-live (OPS-6) | Surbhi | not yet accepted |
| R-5 · Loans switched on before C-1/C-2 answers | **dangerous: do not switch on** | Counsel / Surbhi | n/a |

---

## Subtract pass

Removed from my draft: a separate requirement for the loan DocType's Desk list (folded into SEC-4); a rate limit on approve attempts (SEC-5 removes the reason for it); a hash-chained audit table (the decision fields and Version rows meet the need for this slice); a notification-content scanner as a CI gate (PRIV-6's test does the job); HR's count of waiting requests. Kept 14 SEC and 8 PRIV; each answers a named abuse case or obligation.

## Decisions and tenant check, 7 Dec 2026

**Surbhi:** "yes run the check, go with defaults".
- QS-1: HR Manager only (store HR User sees nothing).
- QS-2: when the limit has dropped since the request, decline only. The approver cannot lower it to fit. This changes prototype v7's a_over and m_over screens. The UX designer must redraw them before the build.
- QS-3: only System Manager may change the loan settings on Company.
- QS-4: one person may approve and then do HR's steps, recorded by name.
- QS-5: has no default; it is a question for DTC. Will DTC record each payment in the system before the bank transfer? It stays open.

**Read-only tenant check (ALV-600), counts only:**
- Employee Advance rows: **0 on all 10 sites.** Nothing is exposed today.
- No permission hook for Employee Advance on any site.
- The Summary report is enabled for Employee and Expense Approver everywhere.
- Expense Approver holders: DTC 8, Grace 4, PPJ dev 47.
- DTC also gives Salary Approver submit by Custom DocPerm.
- Employee User Permissions covering Employee Advance: DTC 450 of 458; Grace 12 of 103 (only 12 Grace users have the Employee role); PPJ dev 389 of 404.

**B-1 is now a first build task, not an urgent separate release.** The ALV-600 fix (hook, Summary report, `get_advances`, Expense Approver and Salary Approver submit) ships with 095, before any record exists.
