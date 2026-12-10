# ALV-636 and ALV-641: security review

Reviewer: `hrms-security-privacy-engineer`. Date: 10 Dec 2026. Risk tier 1 (who can see and remove proof of a pay decision).

**Independence.** I raised M1 and M2 in slice 103's `06-security-review.md`, and I suggested a fix for each there. I did not write this code or its tests. The engineer chose a different fix for M1 than the one I suggested (a hook on the parent, not on File). I am now judging a fix to my own finding, so a second reader should check my verdicts on M1 and M2 below.

## What I read

| Item | Value |
|---|---|
| Worktree | `/Users/mac/hr-app/.claude/worktrees/alv-636-641` |
| Branch, HEAD | `slice/alv-636-641`, `5e16067f0` |
| Diff reviewed | `git diff c5c3eb8ba..HEAD` (7 files) |
| Frappe source | Frappe **16.33.1**, commit `988e54f3c`, read (not run) from `apps/frappe` inside the running `hrlocal-bench` container. That is the local bench build. It is not proven to be the build on dev or production. |
| hrms source | this worktree (`hrms/hrms/...`) |
| What I ran | Nothing against any site. No tests, no HTTP. Read-only. |

The engineer's HTTP results on e2e603 (03, "Proof") are **reported by the engineer, not re-run by me**. Where I say "inferred" below, it rests on the Frappe 16.33.1 source lines named.

## Verdict

| Finding from slice 103 | Verdict |
|---|---|
| **M1** · HR of company A reads company B's proof through Desk / REST | **Partial.** The file's contents and the request or claim are closed on every door I traced. The `File` list still hands HR of A the file row of B's proof: owner login, file name, request id, date and size (finding **N1**). |
| **M2** · employee deletes their own proof after approval | **Met** for delete and move. A related door is still open: the employee can **add** a new file to the approved request or claim, and the portal's open button then shows the new file, not the approved one (finding **N2**). |

No Blocker. No P0. Nothing here stops the line, but N1 needs a fix or a written acceptance before release (P2).

## Every door, and what answers it now

"Closed" means the out-of-scope caller is refused. HR of A means an HR Manager or HR User whose Company User Permissions (or own Active Employee) are company A only, asking for a record of an employee in company B.

### Reading the record or the file (M1)

| # | Door | What decides | HR of A → B | Label |
|---|---|---|---|---|
| 1 | `frappe.client.get`, `/api/resource/<parent>/<name>`, `frappe.desk.form.load.getdoc` | `doc.check_permission("read")` → `has_controller_permissions` → `scope_has_permission` (`expense_evidence.py:709-736`; Frappe `permissions.py:240-242`, `load.py:39`) | Closed | client.get proven by engineer; getdoc inferred |
| 2 | Attachment sidebar, timeline (docinfo) | only sent with `getdoc` / `get_docinfo`, which check parent read (`load.py:100`) | Closed | Inferred |
| 3 | `frappe.client.get_list`, `get_value`, `get_count`, report view, Report Builder export, group-by sidebar, Data Export | all go through `frappe.get_list` → `qb_query` → `get_permission_query_conditions` → `scope_query_conditions` (`client.py:156`, `database/query.py:1568, 1619-1635`) | Closed | List proven by engineer; `get_value` and export inferred |
| 4 | Child rows (`Expense Claim Detail`) via list with `parent` | query joins the parent and applies the parent's conditions (`query.py:1557-1568`) | Closed | Inferred |
| 5 | `/private/files/...`, `frappe.utils.file_manager.download_file` | `find_file_by_url` → `File.is_downloadable` → Frappe's `file.has_permission` → parent read → our hook (`file.py:896-897, 1015-1024`; `file/utils.py:452-465`) | Closed | Proven by engineer |
| 6 | `/api/resource/File/<id>` | same as 5 | Closed | Proven by engineer |
| 7 | Portal `open_evidence`, `dayfix` and `bill` | `frappe.has_permission(parent, "read", doc=name)` (`expense_evidence.py:676`) → our hook. The old inline check is gone, so the bill gap closes too. | Closed | Proven by engineer |
| 8 | Print, PDF, multi-PDF | `validate_print_permission` asks `read` then `print` (`printview.py:392-403`); our hook refuses every ptype out of scope | Closed | Inferred |
| 9 | Email the record (`communication.email.make`) | `has_permission(..., ptype="email")` (`email.py:93`) | Closed | Inferred |
| 10 | Email **someone else's file** as an attachment (`make(attachments=[file id])`, with no doctype) | `add_attachments` checks nothing (`email.py:279-309`), but the new File's `before_insert` → `validate_private_file_access` asks Frappe's `file.has_permission` on the original → parent read → refused (`file.py:118, 212-237`) | Closed | Inferred |
| 11 | Re-attach someone else's file (`file_manager.add_attachments`, `upload_file` with `library_file_name`) | File read is asked (`file_manager.py:417`, `handler.py:163`) | Closed | Inferred |
| 12 | Assign to me (auto-share) | `assign_to._add` asks the caller's read on the doc first (`assign_to.py:72-73`) | Closed | Inferred |
| 13 | Comment and Version lists | stock DocPerm: only System Manager / Website Manager (Comment), System Manager / Administrator (Version) (`comment.json`, `version.json`). System Manager is "every company" anyway. Our Comment/Version hooks (`advance_access.py:145-189`) cover Employee Advance only. | Not reachable by HR | Inferred. Tenant Custom DocPerm rows **not checked** |
| 14 | `frappe.client.validate_link_and_fetch` | fetched fields go through `client.get_value` (row 3) | Closed for values | Inferred |
| 15 | **`File` list** (`/api/resource/File`, Desk File list, report view on File) and **`hrms.api.get_attachments(dt, dn)`** (`hrms/api/__init__.py:727-733`) | Frappe's File row filter only: public, or own unattached, or `attached_to_doctype` is any doctype the user can read at all (`file.py:1029-1042`). It never asks the parent's row. | **Open: metadata** | Inferred for after the change. Engineer proved it before the change (00, route 9). See **N1** |
| 16 | A proof stored with `is_private = 0` | public files skip every check (`file.py:997-998`) and nginx serves `/files/...` with no Frappe check at all | **Open to anyone with the URL** | Inferred. Portal uploads are always private (`expense_evidence.py:423`). A Desk or `upload_file` upload may be public, unless the site's "only System Managers upload public files" setting is on, **not checked** per tenant. Row 15 gives out the URL. Carried as 103-m2 / worry W2 |
| 17 | Query reports | `Unpaid Expense Claim` (`hrms/hr/report/unpaid_expense_claim/unpaid_expense_claim.py:28-50`) reads every company's submitted unpaid claims: employee, name, claim id, amounts. Roles: HR Manager, HR User, Expense Approver. No row filter. `Punch Fixes This Month` is scoped (`punch_fixes_this_month.py:25-33`). | **Open: claim data, no file** | Inferred. See **N3** |

### Removing or changing a proof (M2)

The employee is the owner of the file and of a submitted request or claim.

| # | Door | What decides | Employee on a submitted parent | Label |
|---|---|---|---|---|
| D1 | `DELETE /api/resource/File/<id>`, `frappe.client.delete`, Desk "remove attachment" (`desk/form/utils.py:20-23`), `hrms.api.delete_attachment` (`hrms/api/__init__.py:781-782`) | `delete_doc` → `check_permission("delete")` → `file_has_permission` refuses (`employee_documents.py:131-138`) | Refused | REST and `delete_attachment` proven by engineer; Desk remove inferred |
| D2 | `PUT /api/resource/File/<id>` (move to another parent, flip `is_private`, change `file_url`) | `write` → same hook, reading the **stored** parent | Refused | Proven by engineer |
| D3 | Rename the File | needs `write` (refused) and File has no `allow_rename` (`rename_doc.py:370-383`, `file.json`) | Refused | Inferred |
| D4 | `file_manager.remove_file` — the one Frappe path that passes `ignore_permissions` on behalf of a caller (`ignore_permissions = doc.has_permission("write")`, `file_manager.py:280-287`) | Reached only from a Web Form (`web_form.py:844, 869`) and ERPNext's Italy e-invoice code. No Web Form for either doctype in this repo or in the bench's apps (grep). | Not reachable in code | Inferred. Site-made Web Forms **not checked** |
| D5 | Delete the parent (files go with `ignore_permissions`, `file_manager.py:248-250`) | a submitted parent cannot be deleted; Employee has no `cancel` on either doctype (`attendance_request.json`, `expense_claim.json`) | Not reachable | Inferred |
| D6 | Our own deleters (`expense_evidence.py:1030, 1065`) | scheduler, as Administrator; not whitelisted | Not on behalf of a caller | Read |
| D7 | **Add** a new file to the submitted parent: `upload_file` (`handler.py:174-175, 209-221`), `hrms.api.upload_base64_file` (`hrms/api/__init__.py:765`), `file_manager.add_attachments` (`file_manager.py:409`), `POST /api/resource/File` | each asks the parent's `write`. Frappe's `write` does not look at `docstatus` (no docstatus test in `permissions.py`), and Employee holds `write` on both doctypes. The File hook does not look at `create`. | **Allowed** | Inferred. See **N2** |

**Does any door still run `ignore_permissions` for a caller?** In this diff: no. The diff adds none. The two remaining ones in Frappe that matter are D4 (not reachable for these doctypes, as far as the code shows) and `communication.email.add_attachments` (row 10, which still fails on the original file's read check). `open_evidence` reads the File with `get_doc`, which checks nothing, but only after the parent read check at `expense_evidence.py:676`.

## Findings

### N1 · Major · P2 — HR of company A can list company B's proof file rows (cross-company, metadata only)

- **Who and how:** an HR Manager of company A, signed in to Desk. They call `GET /api/resource/File?filters=[["attached_to_doctype","=","Attendance Request"]]&fields=["name","file_name","owner","attached_to_name","creation","file_size","file_url"]`, or `hrms.api.get_attachments("Attendance Request", "<B's request id>")`.
- **What they see:** one row per proof and per bill in every company: the employee's login (`owner`), the request or claim id, when it was uploaded, the size, and the file name. Portal uploads are named `dayfix-<day>-<hash>.jpg` (`expense_evidence.py:332-350`), which says nothing. A Desk or mobile upload keeps the name the phone gave it, which can say anything.
- **What they cannot do:** open the bytes. Every download door asks the parent (rows 5-7, 10, 11).
- **Why:** Frappe's File row filter lets any Desk user list files attached to any doctype they can read *at all* (`file.py:1029-1042`, Frappe 16.33.1). It never asks whether the parent row is in scope. The new parent hooks do not change that. The engineer saw this before the change (00, route 9) but 03 does not list it as left open.
- **Blast radius:** every company on the site. The data is who has a proof, on which request, and when.
- **Smallest fix (rung 3, about 10 lines, no new mechanism):** register `permission_query_conditions` for `"File"` in `alvoraa_portal/hooks.py`. For a caller that `_scope_conditions` narrows, return `` `tabFile`.`attached_to_doctype` not in ('Attendance Request','Expense Claim') or `tabFile`.`attached_to_name` in (select name from `tabAttendance Request` where <scope>) or ... `tabExpense Claim` ... ``, built from `scope_query_conditions`. Frappe ANDs every app's condition for a doctype (`query.py:1627-1634`), so Frappe's own File filter stays. This closes row 15 and `get_attachments` together. Test: HR of A lists File filtered on B's request id and gets 0 rows; HR of B gets 1.
- **Evidence bar:** I did not run it after the change. To raise this to proven I need the e2e603 stack: sign in as HR of A, call the list above, read the rows.

### N2 · Minor · P2 — the employee can add a file to an approved request or claim, and the portal then shows that file

- **Who and how:** an employee whose claim was approved on bill X. They call `POST /api/method/upload_file` with `doctype=Expense Claim`, `docname=<their claim>`, `is_private=1` and a new picture Y. Or `hrms.api.upload_base64_file` with the same parent.
- **What happens:** `upload_file` asks the parent's `write` (`handler.py:174-175, 230`). Employee holds `write` on both doctypes and Frappe does not refuse `write` on a submitted document in the permission check. The File hook only looks at `delete` and `write`, not `create`. So Y is stored on the approved claim.
- **Why it matters:** `open_evidence` picks one file with `frappe.db.get_value("File", {parent}, ...)` and no order (`expense_evidence.py:680-683`, unchanged by this diff). Frappe 16.33.1 orders that by `creation` descending by default (`database.py:666`, `query.py:1355-1358`), so an auditor or a grievance panel pressing "open" on the portal sees Y, the newest file, not X.
- **What limits it:** X is not deleted (M2 holds). Frappe writes an "Attachment" comment on the parent with the time (`file.py` `create_attachment_record`). For Attendance Request, `verify_proof` pins the verified file id in `alvoraa_proof_file` (`attendance_proof.py:237-239`), so the record still says which file was approved. Bills have no such pin.
- **Existed before this change.** Not made worse by it.
- **Smallest fix:** in `file_has_permission`, treat `create` like `write` for the incoming parent: refuse a non-HR caller when `doc.attached_to_doctype` is one of the two and that parent's `docstatus == 1`. One more ptype in an existing branch. Test: as the employee, `upload_file` to a submitted claim is refused; to a draft it works.
- **Not run.** To prove it I need the e2e603 stack and an employee login.

### N3 · Major · P2 — the `Unpaid Expense Claim` report shows every company's unpaid claims to HR of any company (sibling reader; pre-existing; no file)

- **Who and how:** an HR Manager of company A opens Query Report `Unpaid Expense Claim`. It lists, for every company, employee id, employee name, claim id, sanctioned, paid and outstanding amounts.
- **Why:** the report builds its own query with `frappe.qb` and checks no row (`unpaid_expense_claim.py:28-50`). It ignores the row filter this change adds. This is lesson 2 (slice 030): a scoped reader with an unscoped sibling.
- **Not part of ALV-636's ask** (the proof file), so it does not change the M1 verdict. It does mean "HR of A sees 0 of B's claims" is true for the list and false for this report. Follow-up ticket recommended. Fix: add `company in permitted_companies()` and the branch narrowing to the query, the same way `punch_fixes_this_month.py:25-33` does.
- Not run. Whether a tenant has HR logins limited to one of several companies on one site is **not checked** (I cannot read dev or production).

### N4 · Minor · P3 — HR Managers can still delete a proof under legal hold

`file_has_permission` returns True for HR roles before any check (`employee_documents.py:129-130`). The legal-hold flag `alvoraa_legal_hold` (`expense_evidence.py:193`) is asked only by the erase pass. So an in-scope HR Manager can delete the proof of a request that is on legal hold. That is a deliberate act with an "Attachment Removed" comment as its trace. Approved behaviour in 00 ("HR keeps today's rights"), but legal hold should outrank it. Fix if wanted: refuse delete for everyone except Administrator when the stored parent has `alvoraa_legal_hold = 1`. Inferred from code.

### N5 · P4 — a note in 03 is wrong about sharing

03 says "a file explicitly shared with an out-of-scope HR login is also refused (a hook can only refuse)". In Frappe 16.33.1 that is not so. When a hook refuses, `has_permission` then checks DocShare and grants on a share (`permissions.py:208-210`); list queries do the same (`query.py:1600-1605`). So if the parent request is shared with HR of A, HR of A reads the request and its file. Only a person who can already read it, with `share` rights, can create that share (`share.py:69-70`, `assign_to.py:72-73`). That is a deliberate, recorded act, so I accept it as intended. Please correct the sentence in 03 so it is not quoted later.

## The two points the brief asked about

- **Fail closed for an HR login with no Company permission and no Active Employee.** Verified in code: `permitted_companies` returns `[]` (`access.py:251-260`), `permitted_branches` returns None, and `_scope_conditions` returns `[["name","in",[]]]` (`attendance_correction.py:369-370`). Both the hook and the row filter then refuse (`expense_evidence.py:734`; `:760-761` returns `1=0`). The engineer's test `test_an_hr_login_with_no_company_reads_nothing` pins it. This is the right default. Who loses access on dev and production is **not checked**. The engineer's read-only script `logins_losing_rows.py` must run on both before release, with Surbhi (Decision 2 in 00 is still unanswered).
  - Side effect to know: an HR login *with* Branch permissions but no Company permission is narrowed by branch only, across companies (`attendance_correction.py:362-364`). This existed before (slice 085).
- **HR User is not in the File hook's `HR_ROLES`** (`employee_documents.py:23`). Effect: an HR User is treated like an employee for delete and write. They cannot delete or move a proof on a submitted request or claim, even in their own company. This fails closed: it costs HR Users a correction path, and HR Managers keep it. Reading is unaffected (the hook only looks at delete and write). No security finding. Whether HR Users need that correction path is a product question for Surbhi.

## Tests

The 11 tests in `test_proof_file_guards_alv636.py` cover the record, the list and the file for both doctypes, multi-company HR, System Manager, the no-company login, non-HR callers, delete and write after submit, draft still open, HR and the retention job, and other files untouched. 03 reports a break test for each that failed for the right reason. I read the test names and assertions. I did not run them.

Not covered by any test: N1 (File list), N2 (add after approval), the Desk remove-attachment path (D1, inferred same function), print and email doors (rows 8-10). The two hrms modules that test the File hook's older rules (`test_employee_documents`, `test_attendance_request_access_048`) **did not run** on e2e603 (03). The File hook was changed, so these must run on a clean site before release.

## Compliance

| Obligation | Effect of this change | Source, date |
|---|---|---|
| DPDP Act 2023 s.8(5), reasonable security safeguards; DPDP Rules 2025 Rule 6(1)(b), access control | M1 cross-company read of the proof and the record is closed. N1 (metadata) and N3 (report) are remaining access-control gaps. | Carried from slice 103's 06 (re-read 6 Dec 2026, from a mirror, not the gazette). Not re-verified today. |
| Keeping decision evidence (counsel: performance records employment + 6 months; 5-year retention advice 24 Nov) | M2 closed for delete and move. N2 can hide the approved bill behind a newer one on the portal. | Memory notes, not re-checked today |

The baseline file's DPDP and CERT-In sections are marked verified 24 Aug 2026, more than 90 days ago. Nothing in this review depends on a new reading of them. They need re-checking before anyone relies on them for a customer answer.

## Detection

A refused Desk or REST read raises Frappe's standard permission error and writes no log line of ours. Only `open_evidence` logs its refusals (`access.refuse`). The security log is empty on every site (ALV-391, memory note, not re-checked). So an HR login probing other companies would not be noticed. This is the existing gap, not new.

## Worries (cannot yet write as a concrete finding)

- **W1.** Custom roles. The hook passes everyone who is not HR Manager or HR User (`_scope_conditions` returns None). If a tenant gave a custom role read on either doctype (DTC has custom role rows, memory note), that role is not narrowed. Need: read access to each tenant's Custom DocPerm for the two doctypes.
- **W2.** A public proof (row 16). Need: each tenant's System Settings `only_allow_system_managers_to_upload_public_files`, and a count of `is_private = 0` files attached to the two doctypes.
- **W3.** Shared bytes. Frappe stores identical bytes once, and `find_file_by_url` serves the file if *any* row with that URL is readable (`file/utils.py:452-465`). A proof that is byte-for-byte the same as a file attached somewhere HR of A can read would be served. Need: a query for File URLs shared between a proof and another parent.
- **W4.** `run_doc_method` asks only `read` (`handler.py:287`), so an employee could call `File.optimize_file` on their own submitted proof image. It writes to disk before `save()` is refused. Frappe's `on_rollback` appears to restore the content. Not run.
- **W5.** An HR Manager of company A who approves claims for someone in company B (Expense Approver) now loses those claims in Desk and the Inbox (03 notes this). A functional loss, not a leak. Surbhi should know before release.

## What I could not verify

- Any HTTP result. I ran nothing. I would need the e2e603 stack (or my own) with two companies and an employee login.
- The Frappe build on dev and production. I read 16.33.1 on the local bench.
- Tenant data: Custom DocPerm, Web Forms, sharing settings, public-file setting, and which HR logins lose access under the fail-closed rule.

## Residual risk

| Item | Kind | Owner | Accepted? |
|---|---|---|---|
| N1 File list metadata across companies | temporary debt, removed by a File row filter | Surbhi | **Open.** Fix before release or accept in writing |
| N2 add a file after approval | temporary debt, removed by one more ptype in the File hook | Surbhi | **Open** |
| N3 Unpaid Expense Claim report unscoped | dangerous debt if any tenant has single-company HR on a multi-company site; otherwise temporary | Surbhi | **Open.** New ticket |
| N4 HR deletes under legal hold | intentional trade-off (approved in 00) | Surbhi | Approved 10 Dec 2026 as relayed in 00; legal-hold aspect not put to her |
| Fail-closed HR logins read nothing | intentional | Surbhi | **Decision 2 still open** |
| No logging of Desk/REST refusals | existing gap (ALV-391) | Surbhi | Open |

## Subtract pass

Removed from this review: a proposed `Version`/`Comment` row filter for the two doctypes (HR has no role access to those lists, so it would guard nothing), a request to add `protect_attached_files` (it would block the erase pass, as 00 says), and a rate-limit note on `upload_file`. Kept N3 although it is outside the ticket, because it is the same people's claim data across companies and lesson 2 requires naming unscoped siblings.
