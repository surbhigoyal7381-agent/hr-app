# ALV-636 and ALV-641: proof-file guards. Impact analysis and strategy

Status: **strategy approved 10 Dec 2026, as relayed by the coordinating agent (see section 12). Built locally, not pushed.**
Built on: worktree `/Users/mac/hr-app/.claude/worktrees/alv-636-641`, branch `slice/alv-636-641`, from `origin/dev` at `c5c3eb8ba`.
Demo stack: `e2e603` (site `e2e603.localhost`, port 8603). Its apps are bind-mounted from the slice-103 worktree, not from this one. The three files this analysis reads (`expense_evidence.py`, `attendance_correction.py`, `employee_documents.py`) were read in this worktree. I did not diff them against the slice-103 copy, so the demo shows the slice-103 behaviour (label: **inferred** that it is the same as dev for these paths).
Frappe: v16.35.0 (checked in the container).

## 1. What was proven, over real HTTP (made-up data only)

Fixture: company A ("ALV085 Company") with an HR Manager login; company B ("ALV085 Other Company") with an employee, one submitted Attendance Request with a private proof file, one Expense Claim with a private bill. The HR login holds **no User Permissions** (counted: 0), like every real HR login. The claim was forced into the submitted + Approved state in the database because the demo company has no cost centre (the submit stopped half way); label that fixture, not the behaviour.

### ALV-636, HR of company A reading company B (all **PROVEN**)

| Door | Result |
|---|---|
| `GET /api/resource/Attendance Request/<B's>` | 200, the whole record |
| `GET /api/method/frappe.client.get` on it | 200 |
| `GET /api/resource/File/<id>` of B's proof | 200 |
| `GET /private/files/<proof>` | 200, a JPEG of 7816 bytes |
| `GET frappe.utils.file_manager.download_file?file_url=` | 200, same bytes |
| `GET /api/resource/Attendance Request` list, filtered to company B | 200, B's rows with names |
| `GET /api/resource/Expense Claim/<B's>` and the list | 200 |
| `POST open_evidence kind=dayfix` | **403 "You cannot open that file."** (slice 103 works, as intended) |
| `POST open_evidence kind=bill` on B's claim | **200, a JPEG of 12239 bytes**. This is the bill gap, proven. |

### ALV-641, the employee removing own proof (all **PROVEN**)

| Act (employee B, own login, over HTTP) | Result |
|---|---|
| `DELETE /api/resource/File/<proof of own SUBMITTED request>` | **202, file gone** (read after = 404) |
| `DELETE /api/resource/File/<bill of own submitted claim>` | **202, file gone** |
| **New, not in the ticket:** `PUT /api/resource/File/<proof>` with `attached_to_name: "detached"` on a submitted request | **200. The proof is re-pointed away from the request.** Proof gone from the request without a delete. |

So ALV-641's suggested fix (refuse `delete`) is not enough on its own. The same person can write the File row. The rule has to cover `write` as well.

### One thing I tested that changes the plan

The reviewer's suggested fix puts the scope check in the File hook. I first believed `/private/files/...` would not ask that hook, because `File.is_downloadable()` calls a module-level function. **That was wrong.** I added a refusing File hook in-process and checked: `frappe.has_permission("File","read")`, `File.is_downloadable()` and `find_file_by_url()` all answered False. So a File hook does close `/private/files` and the File doc. **PROVEN** (script: `scratchpad/alv636/hookdemo.py`, in-process only, nothing changed on disk).

What a File hook still does not close: the Attendance Request and Expense Claim records themselves (their reason, explanation and amounts), the two lists, and `open_evidence` for bills (it reads the file with `get_doc`, which asks nothing). Those are the same leak one level up. This is why I recommend the check on the **parent** (section 4).

## 2. Every route to a proof or bill file, and what asks what

Read in source this session (file:line in this worktree) or proven above.

| # | Route to read | What it asks today | Closed for HR-of-A reading B? |
|---|---|---|---|
| 1 | Portal `open_evidence` (`expense_evidence.py:635`), `dayfix` | parent read + `_scope_conditions` (lines 681-689) | Yes (slice 103) |
| 2 | Portal `open_evidence`, `bill` | parent read only | **No** (proven) |
| 3 | Desk form of the request or claim, `frappe.client.get`, `/api/resource/<parent>/<name>` | parent read only, no row filter in either app's hooks | **No** (proven) |
| 4 | Lists: `/api/resource/<parent>`, Desk list, report view | no `permission_query_conditions` for either doctype | **No** (proven) |
| 5 | `/api/resource/File/<id>` | Frappe's `File.has_permission`, then parent read via the file's `attached_to` | No (proven); would close via the parent |
| 6 | `/private/files/<f>` (`download_private_file`, `find_file_by_url`, `is_downloadable`) | same as 5 | No (proven); would close via the parent |
| 7 | `frappe.utils.file_manager.download_file` | same as 5 | No (proven); would close via the parent |
| 8 | Desk attachment sidebar | same as 3 and 5 | No; closes via the parent (**inferred**, not run) |
| 9 | `File` list (`GET /api/resource/File`) | `File.get_permission_query_conditions`: any doctype the user can read | Returns the file's name and url only; bytes stay behind 6 and 7 (**proven** for the list returning the row) |

Routes to **delete or change** a proof file:

| # | Route | What it asks today |
|---|---|---|
| D1 | `DELETE /api/resource/File/<id>`, `frappe.client.delete`, Desk "remove attachment", `reportview.delete_items` | all end in `delete_doc` and `check_permission("delete")`, so all reach the `File` hook (D1 via REST **proven**; the others **inferred**, same function) |
| D2 | `PUT /api/resource/File/<id>` (write) | `File.has_permission`: `owner == user` answers True. **Proven open.** |
| D3 | Our own deleters, run as Administrator with `force=True`: `expense_evidence._delete_files_of` (`:990-1012`, called at `:895` and `:932`), the orphan sweep (`:977`) | skip the permission check, and the File hook returns True for Administrator first |
| D4 | Other `delete_doc("File"...)` callers (count: 8 lines in non-test code: `joiner_public.py:782`, `employee_photo.py:181`, `field_app_photos.py:169`, `employee_documents_read.py:330`, `alvoraa_joiner_submission.py:275`, `hrms/api/__init__.py:782`, plus `expense_evidence.py:977` and `:1012`) | none attach to Attendance Request or Expense Claim except the two in `expense_evidence.py`. `hrms/api/__init__.py:782` takes a file name from the caller; **not read in full, label: not checked** whether an employee can reach it with a proof file's name. |

The existing File hook is `file_has_permission` in `hrms/hrms/alvoraa_employee_documents/employee_documents.py:114`, registered from `alvoraa_portal/hooks.py:775`. It returns True for everything except `delete` by a non-HR user on a document copy or an Employee Document attachment. Roles it treats as HR: `HR_ROLES` (not re-read this session; read before use). The File hook runs for **every** File on the site.

## 3. The scope helper to reuse

`alvoraa_portal.attendance_correction._scope_conditions()` (`attendance_correction.py:340`). `decide`, `_subject`, the picker and `open_evidence` already ask it. Callers, counted by grep: **4 call sites in code** (`expense_evidence.py:685`, `punch_fix.py:1412`, `attendance_correction.py:396` and `:474`), plus 2 test files.

What it answers:
- System Manager (CXO): every company, so no narrowing.
- HR Manager / HR User: their Company User Permissions, else the company of their own active Employee, narrowed by Branch User Permissions. With neither: matches nothing (fails closed, slice 085).
- Anyone else (employee, manager, accounts): `None`, so no narrowing.

One catch: it reads the **session user**. A permission hook gets a `user` argument that can be someone else (a notification or share check). Plan: add an optional `user=None` argument (default = today's behaviour, so the 4 callers do not change) and pass it through to the two helpers that already accept it (`permitted_companies(user)`, `permitted_branches(user)`; the HR role test at `:366` needs `frappe.get_roles(user)`).

## 4. Proposed approach

Cost ladder: **already there** (no: proven open) → configuration (no: no setting makes HR scoped without User Permissions) → **customisation: two hook entries and two small functions, rung 3**. No new DocType, no new app, no patch, no migration. Fixtures untouched.

### ALV-636: put the company and branch check on the two parents

1. One function `request_or_claim_has_permission(doc, ptype=None, user=None, debug=False)` in `expense_evidence.py`, next to `open_evidence`. Registered in `alvoraa_portal/hooks.py` `has_permission` for **Attendance Request** and **Expense Claim**. It returns True unless `_scope_conditions(user)` narrows and the document's employee is outside it, the same `frappe.db.exists("Employee", conditions + [name = employee])` that `open_evidence` runs today. Administrator returns True first.
2. Because File access asks the parent (route 5, 6, 7, 8), the file doors close with it. `open_evidence`'s own inline block (`:681-689`) becomes a duplicate and is **deleted** (subtract), and the bill gap closes without a second copy of the rule.
3. **Where it lives:** `alvoraa_portal`, not `hrms`. The reviewer's File-hook idea sits in `hrms` and would make `hrms` import `alvoraa_portal`, a dependency the other way round from the rest of the code (label: inferred; I did not count other `hrms` to `alvoraa_portal` imports).
4. **The lists (route 4) need a second small function**, `permission_query_conditions` for the same two doctypes, built from the same `_scope_conditions` triples. It is the only way the list stops showing B's names and reasons. **This is decision 1 below.**

Why not the File hook (reviewer's suggestion): it closes routes 5-7, but leaves 2, 3, 4 and 8 open, and the request text is the more personal data (the explanation can name a health reason). It also costs the same code. Why not both: a duplicate rule that can drift.

### ALV-641: widen the existing File hook, do not use `protect_attached_files`

In `file_has_permission`, before the `ptype != "delete"` return: for `ptype in ("delete", "write")`, a non-HR, non-Administrator user, and a file attached to an **Attendance Request or Expense Claim whose `docstatus == 1`**, return False. One `frappe.db.get_value` that only runs for those two doctypes. Everything else on the site, including every other File, takes the same path as today.

- Frappe's `protect_attached_files` is rejected as instructed: it would block `_delete_files_of`. Not needed anyway: those jobs run as Administrator and the hook already lets Administrator through (**inferred from reading; the test must prove the job still deletes**).
- **Adds `write`, which the ticket did not ask for**, because the PUT above detaches the proof. Needed to make the ticket's own promise true.
- HR keeps today's rights: HR may still delete or replace a proof on a submitted request (their correction path).

### Deliberately left out

- Draft/Waiting requests and claims: the employee may still replace their proof before approval (their own request, undecided).
- A declined claim is also `docstatus 1`, so its proof is also locked. Harmless, and the retention job still erases it.
- No audit row for refused attempts beyond what `access.refuse` already logs. The File hook only returns False; Frappe raises the standard "no permission" error. (A new log line is possible but not asked; say if wanted.)
- Employee Document files, Employee photo files, joiner files: unchanged.
- Other doctypes with the same "no row filter" shape (Leave Application, Expense Claim lines, etc.): **not checked**; the same hole may exist there. Separate ticket.
- No change to the six-month clean-up job, `sweep_orphans` or `delete_old_*`.

## 5. Personas and cross-module reach

| Persona | Effect |
|---|---|
| **CXO** (System Manager) | No change: sees every company. |
| **HR Manager, one company** | Opens only their company's requests, claims and proofs, in portal and Desk. This is the point. |
| **HR Manager, several companies** | Sees the companies in their Company User Permissions (else own employee's company). **A group HR login that today relies on the hole (no permissions, no employee record) will be refused everything.** See decision 2. |
| **HR with a Branch permission** | Narrowed to those branches, no-branch employees excluded, as for the portal queue. |
| **Employee** | Own requests and proofs unchanged. After approval can no longer delete or replace the proof. |
| **Manager (not HR)** | `_scope_conditions` is `None` for them: unchanged. |
| **Accounts users / Expense Approver** | Not HR roles: unchanged (**inferred** from the helper; the test must prove it for an Accounts User on Expense Claim). |

Cross-module reach:
- `alvoraa_goals`: grep for Attendance Request / Expense Claim file reads there **not run**; I expect none. To do before build.
- `hrms`: the File hook edit is in `hrms` (`employee_documents.py`). Its tests live in `hrms/hrms/alvoraa_employee_documents/tests/test_employee_documents.py`. No other `hrms` code changes.
- `erpnext`: Expense Claim is an hrms/erpnext doctype. A `has_permission` hook can only refuse, and it runs for every user of those two doctypes, but returns True at once for anyone who is not HR/System Manager. No upstream source is touched.
- **What the File rule touches:** only files whose `attached_to_doctype` is Attendance Request or Expense Claim and whose parent is submitted, for a non-HR, non-Administrator user. **What it leaves alone:** every other File (employee photos, joiner scans, Employee Document attachments, website images, letter heads, imports, backups), every unattached file, every File for HR and Administrator.
- **What the parent rule touches:** reads, writes and submits on Attendance Request and Expense Claim by HR and System-Manager-role users. Nothing else.

## 6. Architecture

```mermaid
flowchart LR
  subgraph Doors["Doors a person can use"]
    P["Portal: open_evidence"]
    D["Desk form / list"]
    R["REST /api/resource, frappe.client"]
    F["/private/files, download_file"]
    DEL["DELETE / PUT File"]
  end
  subgraph Parent["Parent doctypes (alvoraa_portal hook, NEW)"]
    AR["Attendance Request"]
    EC["Expense Claim"]
    H1["request_or_claim_has_permission<br/>+ query conditions"]
    S["attendance_correction._scope_conditions(user)<br/>(existing helper)"]
  end
  subgraph FileLayer["File"]
    FP["Frappe File.has_permission<br/>(asks the parent)"]
    H2["file_has_permission (hrms, existing hook)<br/>+ NEW: write/delete refused for non-HR<br/>on a submitted request or claim"]
  end
  JOBS["Retention jobs: _delete_files_of, sweep<br/>(Administrator, force=True)"]
  P --> H1
  D --> H1
  R --> H1
  F --> FP --> H1
  DEL --> H2
  H1 --> AR
  H1 --> EC
  H1 --> S
  JOBS -. "skip the hook (Administrator)" .-> FileLayer
```

## 7. Non-functional verdicts

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral to slightly worse | HR/System-Manager reads of the two doctypes gain about 2-3 small queries (User Permissions are cached by Frappe; one `exists` on Employee). Lists gain one sub-select on `employee`. **Not measured**; to be measured before handoff. |
| Security | **improves** | Closes the cross-company read on 8 doors and the post-approval delete and detach. |
| Reliability | neutral | Hooks only refuse. Risk: an HR login with no company becomes unable to read (decision 2). Retention jobs unchanged (Administrator). |
| Scalability | neutral | Bounded: no loops, no per-row calls. |
| Maintainability | improves | One rule on the parent replaces the inline copy in `open_evidence`; one helper still. Cost: two hook entries to keep registered; a pin test names both. |
| Data integrity | improves | A proof cannot leave a submitted request. No stored data changes, no migration. |
| Compliance / privacy | improves | Proof of identity/health may be in photos and explanations; DPDP purpose and need-to-know. No new personal data in logs: refusals log the document name only. |

## 8. Parallel-work check

- Files I would change: `alvoraa_portal/alvoraa_portal/expense_evidence.py`, `alvoraa_portal/alvoraa_portal/attendance_correction.py` (the optional `user` argument), `alvoraa_portal/alvoraa_portal/hooks.py` (hot file: 2 hook lines), `hrms/hrms/alvoraa_employee_documents/employee_documents.py`, plus tests.
- Who else is in them: `git log origin/dev --since="7 days ago"` on those paths **not run yet**; work board `.claude/work-in-progress.md` **not read**. To do before the first edit, and I will ask the user whether anyone else is in `expense_evidence.py` or `attendance_correction.py`.
- This fresh worktree starts from `origin/dev` at `c5c3eb8ba`; nothing from other sessions' working-tree changes is in it.

## 9. Tests that will name the bugs (to write after approval)

Each fails on today's code, then passes. Broken once on purpose before handoff.
1. HR of A is refused B's request, claim, File row, and `open_evidence(kind="bill")`; HR of A still reads A's; System Manager reads both; a branch-limited HR is narrowed.
2. Employee deletes or re-points own proof on a submitted request and a submitted claim: refused. Same on a draft: allowed. HR: allowed. Administrator job: still deletes.
3. A non-HR role with no scope (Accounts User, line manager) still reads claims as before.
4. Pin test that both hook registrations exist.

## 10. Decisions needed from the user

1. **Lists.** Include the list filter (`permission_query_conditions`) for both doctypes, so HR of A also stops seeing B's names and reasons in Desk lists? Recommended yes: the list leak is proven and is the same personal data. It adds about 15 lines.
2. **HR logins with no company.** Today they see everything through the hole. After the fix, an HR login with no Company User Permission and no active Employee record reads nothing. Do we first check on dev/production which logins that is? I have **not** checked (I may not touch those stacks).
3. **`write` on submitted files.** OK to refuse the File `write` as well as `delete` for non-HR (needed because of the proven PUT detach)?

## 11. Subtract pass

Removed from the plan: a separate audit log, a File-level scope rule (duplicate of the parent rule), `protect_attached_files`, any change to the jobs, any change to the portal JavaScript, any new setting. Removed from the code once built: the inline scope block in `open_evidence`.

## 12. Strategy approved

As relayed to me by the coordinating agent (I did not see Surbhi's own message; an agent message is not itself approval, so Surbhi should confirm this line before anything is pushed): "Surbhi approved your strategy on 10 Dec 2026: approve with list filter and move-block, continue to build".

- Decision 1 (list filter): **yes.** `permission_query_conditions` on both doctypes.
- Decision 3 (block `write`, so a file cannot be moved off a submitted request): **yes.**
- Decision 2 (HR logins with no company): not answered in that sentence. The build keeps the fail-closed behaviour and pins it with a test. A read-only script that lists the logins affected is in the scratchpad (`logins_losing_rows.py`); the coordinator runs it on dev and production with Surbhi.
- Correction found while building: the move-block must read the **stored** parent of the file, not the one on the incoming document, because a move arrives with the new parent already set.
