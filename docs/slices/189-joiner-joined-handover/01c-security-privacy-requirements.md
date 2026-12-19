---
slice: 189-joiner-joined-handover
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-19
status: draft, for Surbhi
inputs: [01-product-brief.md (to the end), 01a-ux-opportunities.md, 01b-ux-design.md (to the end, design agreed at v3), prototype-v3/index.html, 07-devops-inputs.md §1-2]
---

# Slice 189: security and privacy requirements

**Risk tier: 1.** A manager's tap creates a person's record, hands out a sign-in, and moves an offer letter that shows pay. I did not go down a tier anywhere.

**Everything here is a recommendation. Every decision is Surbhi's. I am not a lawyer.** The questions for counsel are in §9.

**Her binding decisions, which I design for and do not reopen:** D1 (b) the Joined press makes the Employee record. D3 the manager gets the starting password and sends it on WhatsApp. D12 the first day is today only. D5 the CV and offer letter are HR only, kept on the joiner document clock. D4 Leadership means users with the role "Leadership", own company only.

## What I read and ran

| What | Where |
|---|---|
| Worktree | `.claude/worktrees/189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `c53fbe3a` (8 ahead of and 11 behind `origin/dev`; I did not fetch) |
| Our code | `joiner_to_employee.py` (all), `joiner_login.py` (all), `joiner_public.py` (95-101, 198-300, 660-800), `alvoraa_joiner_submission.json` and `.py` (all), `public/js/alvoraa_joiner_submission.js` (grep), `home_api.py` (1-140, 700-834), `auth.py` (315-430, 940-990), `joiner_invite.py` (74-170, 879-920), `employee_documents_read.py` (1-375), `hrms/.../employee_documents.py` (40-176), `hr_api.py` (4262-4375), `joiner_housekeeping.py` (1-100), `employee_field_rights.py` (403-433), `field_app_pwa.py` (405-427), `hrms/.../access.py` (29-45), `hooks.py` (grep), `tests/test_portal_security_010.py` (731, 1021, 1071) |
| Earlier decisions | `docs/slices/182-joiner-to-employee-handover/00-counsel-answers-2026-12-16.md` (lines 8-50) |
| Installed source, read only | container `hrlocal-bench`: ERPNext `4048fb7` `employee.json`; Frappe `988e54f` `core/doctype/file/file.py:989-1026`, `auth.py:81-97`. **This bench mounts a stale `main`** (memory note), so our app code there was not used; only Frappe and ERPNext |
| Law | DPDP Rule 7 on dpdpa.com (a mirror, not the gazette) and a Taxmann summary, both read 19 Dec 2026 |

**Which site and role I tested as: none.** I ran no permission test as any role on any site. Every "proven" below means "I read the line". Nothing was run against a database.

## Bad news first

1. **As things stand the press can never make an Employee.** ERPNext requires `gender` and `date_of_birth` on Employee (proven: `employee.json` `reqd` list is first_name, company, status, gender, date_of_birth, date_of_joining). The joiner form collects neither (proven: `JOINER_FIELDS` and `COLUMN_FOR_TICK` in the controller, lines 44-85). So every press records arrival only until someone decides where those two values come from (Q1). Not checked: whether a tenant has a Property Setter that makes them optional.
2. **D3 gives the manager more than a message: it gives them the joiner's account.** With the starting password the manager can sign in as the joiner, choose a new password, and keep the account. The first-sign-in reset does not stop this, because the manager can do the reset. They would then read what the joiner typed (phone, home address, emergency contacts) and, under today's rules, the joiner's own documents. Today's rule lets a person open their own files (`hr_api.py:4285-4286`, decided 9 Dec 2026). That includes the offer letter. This is the price of D3. SEC-10 closes the offer-letter part. The rest needs Surbhi to accept it by name (§10, R1). HR would see it as "a password was chosen on ..." (`joiner_login.py:684-711`). That is detection, not prevention.
3. **Slice 100's tick list can expose the CV and offer letter today** (OPS-17). Proven: `open_employee_document` lets a non-HR reader open any type in `alvoraa_positions_document_types` (`employee_documents_read.py:250`). If a tenant ticks "Offer letter", a manager in scope reads it. SEC-10 makes this structurally impossible.
4. **The "Send on WhatsApp" button as drawn would put the password in a URL.** `wa.me/...?text=` carries the whole message in the address, which then sits in the phone's browser history. Today's HR path is copy and paste only (proven: `alvoraa_joiner_submission.js:327-350`). SEC-7.
5. **"Every press is logged" is false if it means `frappe.logger("alvoraa")`.** On a real tenant that logger sits at ERROR and throws away `.info` lines (stated in `auth.py:976-977`; measured on dev 19 Nov 2026 per `access.py:29-45`). `link_the_employee` audits that way today (`joiner_to_employee.py:269`). The audit must be a database row (SEC-15).

## 1. Threat model in four lines

1. **Who wants it, cheapest way:** the reporting manager (or someone holding their phone). They want the offer letter, which shows pay, and they get it through the slice 100 tick or the joiner's own account. A second manager may want to "mark" someone not theirs. Someone in payroll or HR at a sister company may want another company's joiners.
2. **Blast radius of one mistake:** one person for a wrong press or a leaked password. **Every joiner of every tenant that ticks the type** for the slice 100 tick. A whole other company if the company check is missed. A duplicate Employee cannot be undone.
3. **What becomes possible that was not:** a non-HR login creates an Employee and receives a live credential. HR stores CVs, offer letters and interview notes before day one. A manager writes free text about a person.
4. **How we would find out:** audit rows (SEC-15), HR's login states ("chose", "signed in"), and refusals in `security_logger` (writes, unlike `frappe.logger("alvoraa")`). **Gap:** a manager who takes over an account is found only when the joiner says he cannot sign in.

## 2. Data inventory

| Item | Sensitivity | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| CV (HR upload) | Personal, HR-only | Hiring record | Joiner row: document clock, `alvoraa_joiner_document_days`, 45. Employee copy: as other employee documents (no automatic deletion today, count only, `joiner_housekeeping.py:93-100`) | HR roles in scope. **Not** the manager, Leadership, Positions readers, or the joiner's own view (Q3) |
| Offer letter (HR upload) | **Personal, holds pay**, HR-only | Contract | Same as CV | Same as CV |
| Other interview documents (optional) | Personal, holds HR's view of the candidate, HR-only | Hiring record | Same as CV | Same as CV |
| Agreed joining date | Personal, low | Show the manager's row | With the joiner row shell | HR; the reporting manager |
| Reporting manager (Link Employee) | Low | Routes the row; becomes `reports_to` | With the row shell | HR; that manager |
| Gender, date of birth (if added, Q1) | Personal | Required by Employee | Erased with the joiner fields | HR only on the joiner row |
| Designation, branch (Q2) | Low | Row text; branch drives branch-scoped visibility | With the row | HR; manager; Leadership |
| Temporary password | **Secret** | First sign-in | **Never stored by us**. Hash in `__Auth` only. Dies after 7 days (`DAYS = 7`) or at first change | The pressing manager, once |
| "Not here yet" reason | **Free text, may hold health or family details** | Tell HR | Erased with the joiner fields (PRIV-1) | HR roles in scope only |
| Joined by and when; not-here by and when | Names an employee (the manager) | Audit, stale-row message | Row shell; audit rows kept indefinitely (Surbhi, 19 Nov 2026) | HR; the reporting manager (stale-row message) |
| Rows on Home (manager, HR, Leadership, welcome card) | Name, job, branch, date | Prompt to act | Drawn live, nothing stored except the welcome Hide flag | Per SEC-13 |

**Notices:** the agreed design adds **no** Notification Log kind, e-mail or ToDo (01b §4.7, §15). The rows are drawn live. PRIV-5 holds that.

## 3. Access intent, including who must NOT see what

| Who | May | Must NOT |
|---|---|---|
| HR roles (HR Manager, HR User, System Manager) within their permitted companies and branches | Fill the block, upload and open the files, see the reason, set a new date, mark did not join, press Joined when the manager is empty or not Active | See another company's joiners, files or reasons |
| The reporting manager (Active, same company) | See the row (name, job, branch, date), press Joined (today), press Not here yet once, send the sign-in once | See the CV, offer letter, interview documents, any document type, phone, e-mail, address, emergency contacts, pay, or the reason after sending it. Re-show or re-issue a password |
| Any other manager or employee | Nothing new | See that a joiner row exists |
| Leadership (own company) | A count and name, job, branch, first day for this week | Files, reasons, phone, pay, other companies |
| The new joiner | Their own welcome card | HR-only documents about them (Q3 default), the reason |
| Guest, the joiner role before the press | Nothing new | Any of the above endpoints |

## 4. Obligations engaged

| Obligation | Source and date checked | What it asks of this slice |
|---|---|---|
| DPDP s.8(5) reasonable security safeguards; Rule 6(1)(b) access control, (c) "visibility on the accessing of such personal data, through appropriate logs", (e) logs for one year | Baseline §2, re-read 6 Dec 2026 on dpdpa.com (mirror). 13 days old | SEC-1, SEC-10, SEC-15 |
| DPDP s.7(i) employment as a legitimate use | Baseline §2, read 23 Nov 2026. 26 days old | The basis I assume for Leadership seeing names without a tick (PRIV-4). **Inference, not legal advice** |
| DPDP s.8(6) and Rule 7 breach intimation | **Re-read today, 19 Dec 2026**, dpdpa.com Rule 7: the Data Principal "without delay"; the Board "(a) without delay" and "(b) within seventy-two hours of becoming aware". Sources say in force 13 May 2027; not checked against the gazette | A password sent to the wrong person is a breach "right away" (counsel, `00-counsel-answers-2026-12-16.md:28-35`). SEC-9 |
| CERT-In six hours | Baseline §3, verified 24 Aug 2026, **stale (117 days)**. Counsel's wording of 17 Dec on HR's screen names six hours (`joiner_login.py:604-622`). Not re-verified against the CERT-In text today | Same as above |
| Counsel, 16 Dec 2026: unique starting password, expiry after 7 days, first sign-in fails closed, reset setting locked, delete-the-message line | `00-counsel-answers-2026-12-16.md:16-25` | SEC-6, SEC-8 |
| Counsel, document clock: an identity document goes in "30 to 60 days" | `joiner_housekeeping.py:10` (counsel's ruling 4, 29 Oct 2026). **45 is Surbhi's choice inside that range.** The code says her defaults are dated 31 Oct (`joiner_housekeeping.py:3`); the brief says 16 Nov. The two notes disagree, and I have not resolved which is right | PRIV-3 |
| Counsel, 18 Sep 2026: no indefinite retention | Cited in `joiner_invite.py:883-885` | R5, R6 |

## 5. Abuse cases

| Actor | Tries | Stopped by |
|---|---|---|
| Over-scoped manager | Presses for a joiner who reports to someone else (forged POST with another row id) | SEC-1: the server compares the caller to the row's reporting manager *now*. Same refusal words as "no such row" |
| Manager of company A | Presses or reads a company B row | SEC-1, SEC-12 |
| Departing manager, status Left, session still alive (lesson 3) | Presses | SEC-1 requires the manager's Employee to be **Active** at the press |
| Manager "marks a stranger" | Adds a person, or marks a no-show as joined to create a ghost employee | Cannot add a person: only rows HR made, with a CV and offer letter, appear. A no-show press is possible. D12 (today only), the audit (SEC-15) and HR's task reduce it. Residual R2 |
| Replay or network retry | Second POST of the same press | SEC-4 lock; SEC-5 answers "already marked" with **no password** |
| HR and manager at once | HR makes an Employee on Desk while the manager presses | SEC-4: same lock, a gated prefill, and a duplicate check |
| Cross-site page | Makes the manager's browser POST the press | SEC-14 (CSRF test). Even if it succeeded, the page cannot read the reply |
| Manager with the password | Signs in as the joiner first | Residual R1; SEC-10(d) keeps the offer letter out of the joiner's own view |
| Someone using the manager's phone | Reads the password later | SEC-6: shown once, hidden until tapped, nothing in storage, no URL |
| Manager | Reads the offer letter after the copy | SEC-10 |
| Manager | Writes "admitted to hospital, wife's surgery" as the reason | PRIV-2 (HR only, 100 letters, hint, erased). Residual R3 |
| Guest or joiner | Calls the press endpoint | SEC-1 (they have no Active Employee that is the row's manager; Guest refused) |

## 6. Requirements: security

Each says what must be true, then **Test:**. The analyst must trace every one to an acceptance criterion.

**SEC-1. Only the reporting manager, now, may press (or HR in their scope).**
The server allows Joined and Not here yet only when one of these holds:
(a) the caller is the `user_id` of the Employee named in the row's reporting manager field. That Employee's `status` is "Active" and its `company` equals the row's `company`. The User is enabled. All of this is read fresh at the press, not from the page.
(b) the caller holds an HR role, has write on the row (`_the_submission(..., "write")`), and the row's company is in their `permitted_companies()`.
Everyone else gets **one** refusal sentence, the same for "no such row", "not yours" and "erased", so the answer cannot be used to find rows (the `_the_row_for_a_login_button` pattern, `joiner_login.py:441-456`).
*Test:* as each of these, press a due row: the reporting manager (passes); another manager in the same company; a manager in another company; the reporting manager after HR sets them to Left, using the same live session; HR User of company A on a company B row; the joiner's own account; Guest; a made-up row id. Every refusal shows the same words and leaves the Employee count unchanged. Then change the reporting manager on the row and press as the old one: refused.

**SEC-2. The caller supplies the row reference and nothing else.**
The press takes one argument, the submission name. (Not here yet adds the optional reason.) Every Employee value comes from the joiner row or the server:
`first_name` from `full_name`; the nine `COLUMN_FOR_TICK` values; `company` and `reports_to` from the row; `date_of_joining` is the server's `today()` (D12); `status` "Active"; gender, date of birth, designation and branch only from HR's entries on the row (Q1, Q2).
Branch is never taken from the manager's record: it decides who can see the person.
If a value the Employee requires is missing, **no Employee is made**. The arrival is recorded and HR gets a row. No placeholder date or gender, ever.
*Test:* POST extra keys (`date_of_joining=2026-01-01`, `company`, `reports_to`, `branch`, `employee_name`, `ctc`). The new Employee carries only the row's and server's values. A row with no gender gives "arrival only" and no Employee.

**SEC-3. The bypass is named, narrow and counted.**
D1 reverses 082-SEC-3 for this one path. `ignore_permissions` (or the flag form) may appear only:
- on the Employee insert;
- on setting `user_id` on that new Employee;
- on saving the joiner row's link and joined fields;
- in the existing File copy, User role removal and audit-row writes.
Each is reached only after SEC-1 has passed, in the same function. No `frappe.set_user`. The new module gets its own entry in `CEILINGS` (`test_portal_security_010.py:731`) with a comment per bypass. HR's existing endpoints keep no bypass on Employee.
*Test:* the ceiling test; a static test that the module has no `set_user`; review reads each bypass line.

**SEC-4. One person, one Employee: the lock.**
- Inside the transaction, re-read the row `for_update`. Refuse unless `employee` is empty, no arrival is recorded, `erased_on` is empty, the status is Invited or Submitted, and the row is not marked did not join. Hold the lock to the commit (the pattern at `joiner_to_employee.py:240-242`).
- HR's `link_the_employee` uses the same refusal.
- `details_for_a_new_employee` (HR's Desk prefill) refuses while the row has a manager row still waiting. That means a reporting manager and agreed date are set and no arrival is recorded. This stops HR making a parallel Desk Employee.
- Before the insert, refuse if an Employee already has `user_id` equal to the row's account, or has the same company and `cell_number` equal to the row's mobile.
*Test:* two real presses in two threads give exactly one Employee. **Break the lock once and watch this test fail** (CLAUDE.md §0, habit 5). HR's prefill on a live row is refused. A Desk-made Employee with the same mobile makes the press refuse.

**SEC-5. A second press shows who and when, and nothing secret.**
A second press, whether a replay, a retry or another person, answers "Already marked by <name> at <time>". It is shown only to a caller who passed SEC-1. It returns no username, no password and no message.
*Test:* press twice and assert the second reply's keys contain no `message` and no `password`. Repeat as HR after the manager's press.

**SEC-6. The password: made by the existing code, shown once, stored nowhere.**
- Made only by `joiner_login`'s own functions (`_a_password`, `_set_the_password`, the same `expires_on` and `last_login`/`last_password_reset_date` stamps). No second password path.
- Returned once, in the press reply, with `Cache-Control: no-store`.
- Never on a document field, a Version, a log line, an Error Log, a Notification Log, an Email Queue, a Comment, a job argument, a URL or query string, or browser storage (localStorage, sessionStorage, IndexedDB, Cache Storage). Today's portal service worker caches nothing (`field_app_pwa.py:408`, the fetch handler returns); it must stay that way for this reply.
- Any unexpected error is re-raised from a frame that holds no password (the `_fresh_error` pattern, `joiner_login.py:377-387`).
- Hidden until tapped on screen (01b §4.5).
*Test:* after a press on the test site, search for the plaintext password in `tabVersion`, `tabError Log`, `tabNotification Log`, `tabEmail Queue`, `tabComment`, `tabActivity Log`, `Alvoraa Photo Access Log.reason`, the joiner row and the Employee row, and in the RQ queues. Expect zero hits. Assert the reply header. Run a browser check that no storage holds it after the sheet closes. Force an error after the password is made, and assert the Error Log holds no password.

**SEC-7. WhatsApp without a URL that carries the password.**
"Send on WhatsApp" copies the message to the clipboard and may open WhatsApp. It never builds a link with the message in it (`wa.me/...?text=`, `whatsapp://send?text=`). The press reply carries no joiner phone number (PRIV), so the link opens WhatsApp with no number. The manager is standing with the joiner (D12) and can ask him.
*Test:* the opened URL has no `text=` and no password. The reply has no phone key.

**SEC-8. The first-sign-in lock and the 7 days hold for a press-made login.**
*Test:* on a test site with `allow_login_using_user_name` on, sign in with the press password. Every `/api/` call other than the change-password page is refused (`lock_until_password_chosen`, `auth.py:366-426`). Age `expires_on` by 7 days and the sign-in is refused with `PASS-EXPIRED` (`auth.py:947-985`). Switching on `force_user_to_reset_password` is still refused (`joiner_login.py:724-740`).
*Observable only where the username switch is on.* It is off on every tenant per the slice 182 notes. I did not re-check that.

**SEC-9. Only HR can re-issue. The manager is told what to do if it goes wrong.**
The manager has no way to see the message again, issue a new one, or press Sent to wrong number. Those stay HR-only (`HR_ROLES_WIDE`, `joiner_login.py:449`). The manager's sheet says, in plain words: "Sent it to the wrong person, or someone else saw it? Tell HR now." This matters because counsel says a wrong send is a breach at once (§4).
*Test:* the manager calling `issue_a_new_password` and `sent_to_wrong_number` is refused. The sheet text is present.

**SEC-10. CV, offer letter and interview documents are an HR-only class, in structure (OPS-17).**
One mechanism decides every reader. My recommendation is a Check field on `Employee Document Type`, "HR only", set on the types this slice copies into. A fixed list of names would break the day a tenant's type is called "Offer Letter". The engineer may propose a cheaper equal mechanism. With it:
(a) The people settings setter refuses to tick an HR-only type for managers or Positions (`people_settings.py`, `DOCS_KEY`).
(b) `ticked_types()` drops HR-only types even if the stored setting holds one (a raw `set_default` must not undo it).
(c) `open_employee_document` and `open_earlier_copy` open them for HR roles only.
(d) `get_my_documents` and `open_my_document` leave them out for the person themselves until Q3 is answered.
(e) Copies are stored through `store_a_copy`: private, attached to nothing, owner Administrator. Frappe then serves them only to Administrator or a DocShare (`file.py:989-1026`, proven in the installed source).
**Lesson 2: the readers I found, every one of which must be checked:** `employee_documents_read.get_employee_documents`, `open_employee_document`, `open_earlier_copy`, `open_my_document`, `hr_api.get_my_documents` (4264), `zip_files` (System Manager only), `inbox_api.py:1146`, `people_settings.py:274`, and the Desk Employee form's child table (shows the type and status, not the file). The engineer must grep again before building.
*Test:* as the reporting manager, a Positions reader in scope, the new employee themselves, and HR of another company, list and open each HR-only type through each reader: all refused. Write the tick directly with "Offer letter" and it is still refused. Every File the press makes has `is_private=1`, an empty `attached_to_doctype` and owner Administrator. A direct GET of its `/private/files/` address as the manager is refused.

**SEC-11. HR's uploads are private from the first save and checked like the joiner's.**
The CV, offer letter and interview documents go in through a server path that checks:
- an HR role with write on the row;
- the same caps as `joiner_public`: 5 MB a file, 12 files and 20 MB per joiner, counted in the same bucket (`joiner_public.py:95-101`);
- magic bytes, PDF, JPG or PNG;
- the image re-encode that strips location data.
Files are stored `is_private=1`. The Desk sidebar "Attach" must not be a way to store one public.
*Test:* upload with `is_private=0` by Desk or REST: refused or stored private. Oversize: refused. A renamed `.exe`: refused. A manager upload: refused.

**SEC-12. One company, everywhere.**
- The joining block needs a company. A blank company is allowed on invites today (D41, controller lines 96-118), but here it refuses Make the sign-in.
- The reporting manager must be an Active Employee of that company. The server checks this on save; the Link field's search filter is only a convenience.
- Every reader is bound to the row's or Employee's company:
  - manager rows: SEC-1;
  - HR and payroll rows: HR whose `permitted_companies()` holds it, and `employee_in_scope` once the Employee exists, so a branch-narrowed HR person sees only their branch (lesson 2, slice 030);
  - Leadership: the company of the leader's **own Active Employee** only. No Active Employee means no line (lesson 4);
  - the payroll warning: a yes or no about Salary Slips for that company and month.
*Test:* a two-company fixture. HR, the manager and a leader of company A see nothing of company B in every row, sheet and count. A branch-narrowed HR person sees only their branch. A Leadership user with no Employee sees no line.

**SEC-13. Each reply carries a fixed list of keys.**
As `HOME_KEYS` does (`home_api.py:64-74`), each new reply has a fixed key set, asserted in a test:
- **Manager row:** reference, full name, designation, branch, agreed date, state, and for a stale row "marked by" name and time.
- **HR rows:** the same, plus the reason, the failed document *type* (never a file name), and the payroll yes or no.
- **Leadership:** name, designation, branch, first day.
- **Welcome card:** own first name, manager's name, HR contact.
None of them carries mobile, e-mail, address, emergency contacts, file names, document types (except to HR), amounts or pay.
*Test:* exact key-set assertions per persona, including the empty and error shapes.

**SEC-14. POST only, rate-limited, CSRF checked.**
The press and Not here yet are `methods=["POST"]` with `_limited`. Guest is refused. Frappe skips its CSRF check when the session has no token or when `ignore_csrf` is set (`frappe/auth.py:81-97`, proven).
*Test:* a POST from a signed-in browser session without `X-Frappe-CSRF-Token` is refused. Check that no tenant's site config sets `ignore_csrf` (not checked by me; needs read access to each tenant's site config, which DevOps has).

**SEC-15. Audit: who, what, when, in a table.**
Each of these writes one row in `Alvoraa Photo Access Log` through `_write_joiner_row(..., commit=False)`, inside the same transaction: press (outcome: Employee id, or arrival only), not here yet, HR's set a new date, did not join, retry of a failed copy, and Done on the payroll task.
- The row names the submission, the company, the acting user and the time.
- The joiner row also keeps `joined_by` and `joined_on` for the stale-row message.
- The reason text is **never** in the audit row.
- `frappe.logger("alvoraa")` lines are not evidence (Bad news 5).
- Refusals go through `refuse()` and `security_logger`.
*Test:* exactly one new row per action. A press that rolls back leaves none. The `reason` column never holds the free text. The Employee's `owner` is the pressing user.

## 7. Requirements: privacy

**PRIV-1. The new joiner-row fields are erased like the rest.**
- The "Not here yet" reason (and gender and DOB if Q1 adds them) join the list `strip_personal_fields` clears (controller line 202).
- HR's uploads are File rows attached to the joiner row, so `delete_the_documents` takes them with their bytes on the document clock and on erase.
- Legal hold wins.
- `_sweep_the_history` already clears the Version rows that HR's edits wrote.
*Test:* erase a row that holds a reason, a CV and an offer letter. The reason is empty, the files and bytes are gone, and no Version row remains. With legal hold on, nothing is erased.

**PRIV-2. The reason is short, HR-only and kept out of everything else.**
Optional. At most 100 letters. Stored as plain text and shown escaped. One field on the joiner row. Readable by HR roles in scope only. The hint under the box says not to write health or family details (01b §4.6). After sending, the manager's own row says "you told HR", not the reason. It never reaches the joiner, Leadership, the payroll row, a notice, a log, an Error Log or an audit row.
*Test:* after Not here yet, search the tables listed in SEC-6 for the reason string: found only in its own field. The manager's next Home reply does not contain it.

**PRIV-3. Retention follows the joiner clock, then the employee rule.** ⚠ COMPLIANCE
- On the joiner row: `alvoraa_joiner_document_days` (45, inside counsel's 30 to 60).
- After the press, the Employee copies follow the employee document rule, which today **deletes nothing automatically** (count only, `joiner_housekeeping.py:93-100`).
That is what "same as other documents" means in fact. For an offer letter and interview notes that is open-ended. Surbhi decides, after counsel (C3).
*Test:* age a not-joined row to day 46: its CV and offer letter are gone. A joined row's Employee copies remain.

**PRIV-4. Leadership sees four facts, this week, own company, with no opt-in.**
Name, designation, branch and first day, for people who joined this week, in the leader's own company. No tick is asked (01b D6). I assume this is a normal employment use (s.7(i)). **Inference, not legal advice.** Slice 190's opt-in is for colleagues, not leaders.
*Test:* covered by SEC-12 and SEC-13. The line is not drawn when the count is zero.

**PRIV-5. No stored notice text about a person.**
The press and the rows write no Notification Log, Email Queue, ToDo or Comment that carries a name, a file name, the reason or the password. The rows are drawn live (01b §4.7). If a later change adds a notice, it carries a reference only (OPS-4).
*Test:* row counts in those four tables are the same before and after a press, on a test site with no tenant Notification rules. Not checked: whether a tenant has its own Notification on Employee insert. DevOps should read each tenant's Notification list.

**PRIV-6. The words on screen must be true.**
The block's line "The manager sees the name, job and date only" (01b §4.1) is false under D3. The manager also gets the joiner's starting sign-in.
Proposed: "The manager sees the name, job and date, and gets the starting sign-in to send. The manager never sees the CV, offer letter or pay."
No screen or document may say the files are "hidden" from a manager unless SEC-10 holds.
*Test:* string test on the block's help line.

## 8. What must exist before each control can be seen working (lesson 1)

- **No row has the new fields yet.** No manager row appears on any tenant until HR fills a joining block. "0 rows" means nothing until then.
- **The username switch is off on every tenant** (slice 182 notes, not re-checked). Until it is on, the press makes no password, and SEC-6, SEC-7 and SEC-8 cannot be observed there. Test them on a test site with it on.
- **Gender and DOB are on no joiner row** (Bad news 1). Until Q1 is answered, every press is arrival only, so the Employee-making half of SEC-2 to SEC-4 can only be seen on test data.
- **Leadership holders:** I did not count users with the role on any tenant.

## 9. Questions

**Must know (blocks the spec):**

| # | My reading | Why it changes the control | Question | Default meanwhile |
|---|---|---|---|---|
| Q1 | The press cannot make an Employee without gender and DOB | SEC-2, and what personal data the block or the joiner form collects | Where do gender and date of birth come from: HR's block, the joiner's form, or "HR completes after the press"? (PM, Surbhi) | No Employee without them: arrival only, HR row. Never a placeholder |
| Q2 | The rows show job and branch, but nothing on the joiner row holds them | Branch decides branch-scoped visibility (SEC-12) | Does HR enter designation and branch in the block? (PM, Surbhi) | They come from HR's entries only, never from the manager's record. Blank means blank |

**Should know:**

| # | Question | Default |
|---|---|---|
| Q3 | Should the person see their own CV, offer letter and interview notes on My documents? Today a person sees all their own files (9 Dec 2026), but interview notes are HR's view of them, and R1 makes the joiner's view reachable by the manager (Surbhi) | Excluded (SEC-10 d) |
| C1 | Counsel: does the manager holding the starting password change your 16 Dec advice? Your four items still hold, but the holder changed (blocks nothing; feeds R1) | Built as D3 says |
| C2 | Counsel: if a **manager** learns the message went to the wrong person, does the employer's "without delay" start then, or when HR is told? (decides whether the manager needs the Sent to wrong number button, not just the SEC-9 line) | SEC-9 line only |
| C3 | Counsel: may an offer letter and interview notes stay on the Employee with no deletion date, given your 18 Sep 2026 position? (PRIV-3, before switch-on) | Built as Surbhi decided ("same as other documents") |

## 10. Residual risk

| # | Risk | Kind | Owner | Accepted |
|---|---|---|---|---|
| R1 | **The manager can take over the joiner's account** with the starting password and read what the joiner typed. SEC-10(d) keeps the offer letter out of reach. Detection is HR's "chose" state | **Dangerous debt, escalate now** (below) | Surbhi | D3 accepted 19 Dec 2026 for "a temporary password". **This specific consequence is not yet accepted** |
| R2 | A manager presses for a no-show, so a ghost Employee exists until HR notices | Intentional trade-off (D1, D12) | Surbhi | Not yet |
| R3 | The reason box may still get health details | Acceptable simplification (hint, cap, HR only, erased) | Surbhi | Not yet |
| R4 | The password sits in a WhatsApp chat and the clipboard on the manager's phone for up to 7 days | Intentional trade-off | Surbhi | 19 Dec 2026 (D3) |
| R5 | The offer letter and interview notes on the Employee have no deletion date | ⚠ COMPLIANCE, temporary debt (removed by C3 plus a retention rule) | Surbhi, after counsel | Her decision "same as other documents", 19 Dec 2026, pending C3 |
| R6 | Audit rows are kept indefinitely | Intentional trade-off, already accepted | Surbhi | 19 Nov 2026 |

**Escalation for R1.**
- **Decision needed:** accept in writing that, under D3, the pressing manager can take over the joiner's new account.
- **Context:** the reset happens at the first sign-in, and the manager can be the one who signs in first.
- **Conflict:** D3's ease of use against priority 3, fail closed on anything about a person.
- **Who is affected:** every press-made login: one joiner per press.
- **Options:**
  (a) Accept, with SEC-10(d) and HR's existing "chose" and "signed in" states. **This is my recommendation.**
  (b) Ask for a fact only the joiner gave (say, the last 4 digits of the mobile on his own form) at the first password change. This is new code on the lock page, and weak, because the manager may know the number.
  (c) HR keeps the message. This is D3 reversed, so I list it only so the choice is complete.
- **Risk if it waits:** none before switch-on. It must be answered before the first live press.
- **Owner:** Surbhi.

## Subtract pass

I removed:
- a "Sent to wrong number" button for the manager (a sentence does it until C2 says otherwise);
- a separate logged view for Leadership's sheet;
- a PRIV item for the welcome card (SEC-13 covers its keys);
- fixed-choice reasons in place of free text (the design is agreed, and PRIV-2 is enough);
- a second duplicate check by e-mail (user id and mobile catch both real paths).

I kept the duplicate check by mobile number. It is one query, and a duplicate Employee is the brief's first kill criterion.

## Note for review (lesson 6)

I wrote these requirements. At `06-security-review.md` someone else should check my own SEC-10 and SEC-4 verdicts, or I will say so at the top of that review.

## Her answers (19 Dec 2026, in chat)

- **Q1:** the joiner gives **gender and date of birth on their own form** (two new fields). If the form is never sent, Joined records the arrival only and HR finishes the record.
- **Q2:** her words: "The design showed the designation as well. That too HR can fill in addition to joining date and manager." **So HR enters the designation.** She did not say anything about **branch**, which is still open.
- **R1: accepted** (option a), with SEC-10(d) and HR's existing "chose" and "signed in" states.
- **Q3: no.** The CV, offer letter and interview notes are HR only and are not shown under the person's own My documents.
- **SEC-7 (info, not a design change she must approve):** "Send on WhatsApp" copies the message and opens WhatsApp with no text in the link, so the password never sits in a URL.

- **Branch (19 Dec 2026, in chat):** "HR enters the branch too, along with designation". So HR enters the designation and the branch.
