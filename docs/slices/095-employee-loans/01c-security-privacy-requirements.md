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
