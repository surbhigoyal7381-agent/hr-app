---
slice: 186-slip-notes-hidden
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-18
status: draft
inputs: [01-product-brief.md (approved 18 Dec), 01a-ux-opportunities.md, 01b-ux-design.md (design agreed 18 Dec), 07-devops-inputs.md §1-2, facts given by the main session]
---
# 186 HR notes on a Salary Slip stay HR-only: security and privacy requirements (ALV-708)

**Tier:** 1 (who can see what, pay, personal data).
**What I read:** worktree `186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden` at `67bad8c3d`, which contains `origin/dev` `192c14f01` (checked with `git merge-base --is-ancestor` today). Frappe source read-only in container `a176-bench`: Frappe **16.35.0**, commit `012667b9`. I ran no test, migrate or write. I touched no site, no dev tenant and no server. I committed nothing.
**Labels:** **proven** = I read the file and line today · **given** = the main session proved it; I did not re-run it · **inferred** = drawn from what I read, basis named · **not checked** = I could not check it; the access needed is named.

## The answer first

**Bad news first: the brief lists four doors. Frappe 16.35 has at least seven.** Three more carry the full note text to the employee, and the brief did not name them:

1. **A second timeline reader.** `frappe.desk.form.activity.get_activity_timeline` is whitelisted. It checks only `read` on the slip, then calls the same `add_comments` and `get_versions` as the form loader (`activity.py` 11-17, 25-61, 240-262, 507-512). Frappe's new UI calls it (`frappe/ui/src/components/ActivityTimeline/useActivityTimeline.ts`). **Proven in code.** Guarding `getdoc` alone leaves this door open.
2. **The live push.** When anyone adds a Comment, Frappe pushes the **whole Comment** (`self.as_dict()`, text included) to the slip's "document room" (`comment.py` 84-104). Anyone who passes `read` on the slip may join that room (`realtime.py` 119-121, `realtime/handlers.js` 58-62). The employee can read their own slip. So an employee with their slip open in Desk receives HR's note the moment it is written. **Proven in code. Not run.** The brief put this out of scope as "not checked". It is now checked, and it is a leak.
3. **The follow e-mail.** A Desk user can "follow" a document they can read (`document_follow.py` 62). The hourly, daily or weekly digest then e-mails the text of new Comments and Version changes (`document_follow.py` 207-246; scheduled in `frappe/hooks.py` 266, 277, 290). Salary Slip qualifies because ALV-487 switched on change tracking. **Proven in code.** It needs the employee to switch on following (default off). E-mail is muted on production (memory note, **not checked today**).

**Also found:**

- **An existing exposure, today, on every site with the role.** Stock Comment read is held by **System Manager and Website Manager** (`comment.json`). Our Comment hook narrows only Employee Advance. So a Website Manager, or a System Manager with no HR role, can list **every** slip note of every employee via `/api/resource/Comment` today. **Proven in code.** Who holds Website Manager on production is **not checked**. There are 0 notes today (given), so nothing has leaked.
- **The guard cannot sit in the slip's `onload` hook.** `getdoc` runs `onload` (line 46) **before** it builds the timeline (line 51), and `getdoc` calls `get_docinfo` directly in Python. So the guard must wrap `getdoc` itself, not only `get_docinfo`. **Proven** (`load.py` 46, 51).
- **Two definitions of "HR" already exist.** `recovery_limit.HR_ROLES` includes System Manager (`recovery_limit.py` 22). `access.HR_ROLES` does not (`access.py` 26). The hint and the guard must use **one** rule (SEC-1), or the screen and the server will disagree.
- **Employee Advance does not have the same gap.** Its rule shows a request's Comments to the people who can read the request, the employee included (`advance_access.py` 143-155, 182-200). `getdoc` already refuses everybody else. So the form path gives nobody anything the rule forbids. **Inferred** from the code. Not run. Details in §9. No second ticket is needed for a leak, but the hook is weaker than its docstring sounds.

**Recommendation:** build it, with all seven doors (SEC-2 to SEC-5). It stays small: no new DocType, no new field, no migrate, no new setting.

---

## 1. Threat model, four questions

1. **Who wants this data, and how do they get it most cheaply?** The employee the slip is about: curious, or worried about held days. The cheapest route is not a screen. It is one API call (`getdoc`, `get_activity_timeline`, `/api/resource/Salary Slip/<name>`), or just leaving the slip open in Desk while HR runs payroll (the live push). Second: a Website Manager or a System Manager with no HR role, who can list every note by API today.
2. **Blast radius of one mistake.** For the employee: one person, their own notes. For the Comment and Version list path: **every slip note in one tenant** for one role holder. Nothing in this slice crosses tenants; each site is its own database.
3. **What does this make possible that was impossible before?** Nothing new is collected. The slice **removes** sight. The one new item is a hint line sent to HR. The one real risk is a regression: HR loses sight of notes, or the Employee Advance guard is dropped while joining the hooks.
4. **How would we find out?** Today we would not. Frappe logs no reads of a timeline. That is why each door gets a test that fails first (SEC-7). Production stays observable because 0 notes exist now (given): the first held-day note is the first thing that could leak.

## 2. Data inventory

No new field, no new copy, no new store. This is what already exists and what each item is.

| Item | What it holds | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| Comment rows on a slip, type `Comment` | HR's typed note; the system's held-day and red/green notes (`payroll_slip.py` 448-465); author's user id | Personal data, pay-related, HR working note | HR's record of why pay looks as it does | Deleted with the slip (`delete_doc.py` 503-509, **proven**). No separate retention | HR in scope (SEC-1). Never the employee, line manager or colleague |
| Comment rows of other types (Info, Edit, Label, Like, Attachment, Attachment Removed, Assigned, Assignment Completed, Shared, Unshared, Workflow) | Who did what on the slip, by user id | Personal data (HR staff identities, workflow facts) | Desk activity log | As above | Same as notes. Decision in §3 |
| Version rows on a slip (ALV-487) | Old and new values of edited fields, who and when | Personal data, pay | Audit of after-submit edits | Deleted with the slip (**proven**, same lines) | Same as notes (Surbhi's D1, 17 Dec) |
| `_comments` column on the slip row | First 97 characters of each Comment and each e-mail on the slip, plus the author (`comment.py` 118-150) | Copy of the above | A list-view comment count. Nothing else | Lives on the slip row. **Also copied into Deleted Document** when a draft slip is deleted (`delete_doc.py` 237-246, `doc.as_json()`) | Same as notes |
| Communication rows (e-mails sent from the slip) | E-mail body, sender, recipients | Personal data | Correspondence | Unlinked, not deleted, when the slip is deleted | HR in scope. Hidden from the employee in the timeline (§3) |
| The HR hint wording | "Notes here are visible to HR only. The employee cannot see them." | Not personal data | Tell HR who reads the note | Not stored | HR in scope only (OPS-7) |

**Retention answer for new personal data:** none is added. Notes and history live and die with the slip, which Frappe already does. Slips themselves have no purge today (**not checked**); that is a wider gap and not this slice's to fix.

## 3. Who may and must NOT see a slip's notes and history

### The rule (SEC-1): "HR access in scope"

A user may read a slip's notes and history **only if all of these hold**:

1. They can read the slip itself (Frappe's own check).
2. They are **Administrator**, **or** they hold **HR Manager or HR User** and the slip's company is in `access.permitted_companies(user)` (`access.py` 238-256).
3. The slip is **not their own**: its `employee` is not any Employee record whose `user_id` is theirs.
4. If they have an Employee record, at least one is **Active** (lesson 3: ERPNext keeps a leaver's login).

Anything missing (no employee or company on the slip, no roles, an error) means **no**.

| Person | Notes and history? | Why |
|---|---|---|
| HR Manager / HR User, slip in their companies, not their own | **Yes** | The writer and the user of the record |
| Same, but a branch-limited HR person on another branch's slip | **No** | Fails point 1: Frappe already refuses the slip (**inferred** from the Branch User Permission; test in SEC-7) |
| System Manager **with** an HR role | Yes | `permitted_companies` gives a System Manager every company |
| System Manager **without** an HR role | **No** | Stock Salary Slip gives System Manager no read (`salary_slip.json`, **proven**), so they reach only their own slip, and the Advance guard sets the same precedent. Today they can list every note by API; this closes it |
| Administrator | Yes | Support and setup |
| The employee the slip is about | **No** | The whole slice |
| HR person's **own** slip | **No** (default, see Q1) | Notes about them are written by colleagues; same principle as `refuse_own_decision` |
| Line manager (no HR role) | **No** | No slip read today (`manager_scope.py` docstring; **inferred**, test in SEC-7). Rule denies them anyway |
| Website Manager, Salary Approver, any tenant-made role with slip or Comment read | **No** | Not HR. Fail closed. A tenant that wants a payroll officer to read notes must give them an HR role |
| HR person who has left (Employee not Active) | **No** | Point 4 |

### Which timeline rows count as HR-only

**All of them, for this one DocType.** For a person who fails SEC-1, a slip's timeline is empty: Comments of **every** type (including `Deleted`, which is never shown in a timeline anyway), Version rows, Communications and automated messages, assignments, view logs, shares, milestones. Attachments (the file list) stay as Frappe has them, because the File rules govern files.

Why all, not just `Comment`: the design says the Activity area is **absent** for the employee, so nothing they could use is lost. One rule ("no timeline for non-HR") is simpler to build and to test than a list of allowed types. Info and Edit rows name HR staff and say who edited what, which is HR's business. **Decided here** (reversible, one doctype, no tension): I did not escalate it.

## 4. Every door, and what each one does today

| # | Door | Today, for the employee on their own slip | Label | Requirement |
|---|---|---|---|---|
| D1 | `frappe.desk.form.load.getdoc` (Desk form) | Full notes in `docinfo.comments`; Versions in `docinfo.versions`; `_comments` in the doc | given (HTTP), proven in code (`load.py` 22-57, 139-173, 241-251) | SEC-2, SEC-3 |
| D2 | `frappe.desk.form.load.get_docinfo` | Same timeline | given, proven | SEC-2 |
| D3 | `frappe.desk.form.activity.get_activity_timeline` (+ `get_more_email_activities`, `get_more_milestone_activities`) | Same notes and Versions, reshaped | **proven in code, not run** (`activity.py` 25-130, 240-262, 507-512) | SEC-2 |
| D4 | `_comments` column via `/api/resource/Salary Slip`, `frappe.client.get` (`client.py` 94-117), `get_value`, `get_list`, reportview, export, API v2 | First 97 characters of each note | given (97 characters over HTTP) | SEC-3 |
| D5 | `/api/resource/Comment`, `/api/resource/Version`, `frappe.client.get_list` on them | **Employee: refused** (no DocPerm, **proven** `comment.json`, `version.json`). **System Manager without HR, Website Manager: every slip note** | proven in code | SEC-4 |
| D6 | Live push `docinfo_update` to the slip's document room | Full Comment text | **proven in code, not run** (`comment.py` 84-104; `realtime.py` 119-121; `handlers.js` 58-83) | SEC-5 |
| D7 | Document Follow digest e-mail | Note text and Version changes, if the employee follows the slip and has following switched on | **proven in code, not run** (`document_follow.py` 27-79, 207-246). Needs the `Desk User` role (`document_follow.json`) | SEC-6 |
| — | Print and PDF | No repo print format mentions comments (3 Salary Slip formats in `hrms/payroll/print_format`, **proven**). Tenant-made formats **not checked** | proven / not checked | none; worry W2 |
| — | ESS Pay screen (`hr_api._payslip_payload`) | Builds its own field list; no `_comments` anywhere in `hr_api.py` (grep, **proven**) | proven | none; regression test only |
| — | `doc_update` and `list_update` pushes | Doctype, name, modified, user only. No text (`document.py` 1493-1513) | proven | none |
| — | Mention notification | Full note text to a mentioned **System User** (`notifications.py` 388-427). HR's deliberate act | proven | residual risk R2 |

## 5. Abuse cases

| Actor | State | Path | What they get today | After this slice |
|---|---|---|---|---|
| Curious employee | Logged in, any user type | `getdoc` / `get_activity_timeline` / `/api/resource/Salary Slip/<own>` | HR's note and history on own slip | Empty timeline, empty `_comments` |
| Employee with Desk access | Own slip open while HR runs payroll | Live push | Full note text in the browser | Not in the room; nothing pushed (SEC-5) |
| Employee with Desk access | Follows own slip, digest on | E-mail | Note text by e-mail | Follow refused (SEC-6) |
| Over-scoped colleague with Website Manager | Valid session | `/api/resource/Comment?filters=[["reference_doctype","=","Salary Slip"]]` | Every slip note in the tenant | Nothing on Salary Slip (SEC-4) |
| CXO with System Manager only | Valid session | Same, and `/api/resource/Version` | Every slip note and edit | Nothing on Salary Slip (SEC-4) |
| Departing HR person | Employee record Left, login still on | Any door | Notes on slips they can still open | No notes (SEC-1 point 4). **The slip figures stay readable to them**: worry W1 |
| Line manager | Valid session | Any door, report's slip | Refused already (inferred) | Still refused (test) |
| Guest | No session | Any door | Refused (`is_whitelisted` refuses Guest, per `salary_slip_history.py` docstring, **inferred**) | Unchanged |

## 6. Obligations engaged

| Obligation | Source and date checked | What it asks of this slice |
|---|---|---|
| DPDP Act 2023 s.8(5), reasonable security safeguards; DPDP Rules 2025 Rule 6(1)(b), "appropriate measures to control access" | Baseline §2: re-read on dpdpa.com (a mirror, not the gazette) **6 Dec 2026**, within 90 days. In force **13 May 2027** in most sources (baseline, re-checked 23 Nov 2026) | Access to HR's notes limited to those who need them. This slice is that measure. **Duty is the employer's** (our customer); we are the processor. I am not a lawyer |
| DPDP s.11, right to a summary of personal data processed | Read on dpdpa.com **18 Dec 2026** (mirror). Its text applies to a Data Fiduciary "to whom she has previously given consent, including consent as referred to in clause (a) of section 7". Employment processing may rest on s.7(i) instead | Hiding notes in the product is not refusing an access request. Whether a formal request must include HR's notes is a **point of law**: counsel question C1. It blocks nothing in this slice |
| Counsel, 1 Nov 2026 (ALV-249): exposure to staff logins is a breach even with no logged read | Memory note of Surbhi's relay; **not in writing from counsel** | Shipping before the first note is written avoids creating a breach. After that date, an open door is a reportable event for the employer |

## 7. Requirements

Each one says what must be true and how it is tested. The analyst traces each to an acceptance criterion. **"HR in scope"** below means SEC-1.

**SEC-1. One rule decides who reads a slip's notes and history.** One server function implements §3. Every door (SEC-2 to SEC-6) and the hint flag (SEC-8) call it. It fails closed: missing employee, missing company, an exception, or no matching role means "no". It does not reuse `recovery_limit.HR_ROLES`, which includes System Manager.
*Test:* unit table over the rows of §3: HR Manager in scope; HR User in scope; HR out of company; System Manager with and without HR role; Administrator; the employee; HR on own slip; HR whose Employee is Left; a slip with no employee; Website Manager. Each asserts yes or no. Break the function to return "yes" and see the employee rows fail.

**SEC-2. The timeline doors return no timeline to a person who fails SEC-1.** For a Salary Slip only: `getdoc`, `get_docinfo`, `get_activity_timeline`, `get_more_email_activities`, `get_more_milestone_activities`. The response carries no Comment row of any type, no Version row, no Communication, no assignment, no view log, no share, no milestone. The slip itself still loads. Every other DocType passes through unchanged. The wrapper must cover `getdoc` itself, because `getdoc` calls `get_docinfo` in Python and runs `onload` first (`load.py` 46, 51).
*Test:* real HTTP as the employee on a slip that carries a real held-day note **and** a Version row. Assert the note text and the Version `data` appear nowhere in each response body. Also call `get_docinfo` with `doc` sent as a JSON object instead of `doctype` and `name`, and assert no timeline comes back. Same calls as HR in scope: the note is there. Each test is shown to fail before the guard exists.

**SEC-3. The `_comments` copy never reaches a person who fails SEC-1.** On every read of the slip row: the form doc, `/api/resource`, `frappe.client.get`, `get_value`, list, reportview, export, API v2. Comment count shows 0 to them.
*My recommended mechanism (engineer decides at the strategy gate):* do not keep the copy for Salary Slip at all. A small `on_update` on Comment (and Communication) clears the slip's `_comments` when the reference is a Salary Slip. One write path instead of seven read paths, and the Deleted Document copy (§2) stops holding notes too. **Cost:** HR's list view loses its comment count on Salary Slip; notes stay in HR's Activity. No clearing patch is needed for production if the pre-release count (§8) is 0.
*Test:* as the employee, `/api/resource/Salary Slip/<own>`, `frappe.client.get`, `frappe.client.get_list` with `fields=["_comments"]`, and reportview export. Assert the note's first words are absent. Must fail before the fix.

**SEC-4. Comment and Version rows on a slip are listed only for HR in scope.** Extend the **existing** `comment_query_conditions`, `comment_has_permission`, `version_query_conditions`, `version_has_permission` in `advance_access.py`. One function per hook key, joined: never a second entry in `hooks.py`. The list condition must not open anything the user cannot already list.
*Test:* as a Website Manager and as a System Manager without HR role, `/api/resource/Comment` and `/api/resource/Version` filtered to Salary Slip return no rows; as System Manager **with** HR role they return the note. **And** `test_advance_access_095` passes unchanged, with one new case that a slip note does not appear in an advance listing and vice versa.

**SEC-5. The live push carries no note to a person who fails SEC-1.** The cheapest way I see: such a person cannot join a Salary Slip's document room or open-document room (the check Frappe's socket server calls is `frappe.realtime.has_permission`). Every other DocType unchanged. The employee loses live refresh of their own slip in Desk, which they do not need.
*Test:* as the employee, call `frappe.realtime.has_permission` for their own slip over HTTP: refused or false. As HR in scope: true. For an Employee Advance the employee owns: still true. A full socket test is not required; the room check is the control.

**SEC-6. A person who fails SEC-1 cannot follow a Salary Slip.** Refuse at the Document Follow record (Frappe saves it with `ignore_permissions`, so a `validate` rule still runs, **inferred**). Pre-release: count existing Document Follow rows on Salary Slip per site (§8).
*Test:* as an employee with the Desk User role and following switched on, `follow_document` on own slip creates no row. As HR it does.

**SEC-7. Proof runs over real HTTP, against real data, and can fail.** Each test in SEC-2 to SEC-6 makes the real request, reads the raw response, and is shown to fail before its guard exists (OPS-10). The note is made the real way: a slip saved with a held day so `post_slip_notes` writes it, not a hand-inserted Comment. Also tested: a branch-limited HR User is refused another branch's slip; a line manager is refused their report's slip; HR in scope can still **write** a note; the system's held-day note is still posted when the slip is re-saved by a non-HR session (`held_day.refresh_draft_slip`, `held_day.py` 681-701: the caller "may be the machine account").

**SEC-8. The screen follows the server; the screen is not the control.** The hint wording and the "show Activity" flag are sent by the server in the slip's `onload`, **only** to HR in scope (SEC-1), on every status including cancelled (OPS-7, OPS-8). The JS hides the Activity area **unless** the flag is present: a missing flag means hidden. The hint text is not in `salary_slip_recovery.js`.
*Test:* as the employee, the `getdoc` response contains neither the hint wording nor the flag; grep the shipped JS for the wording: not found. As HR, on draft, submitted and cancelled slips: both present.

**PRIV-1. No new copy of a note anywhere.** No new field, table, cache or log line holds note text, Version data or the employee's name. If a refusal is logged, it holds user id, slip name and rule only (the `access.log_refusal` shape). Read paths that return an empty timeline are not refusals and need no log.
*Test:* review checks the diff for new stores; a grep test on any new log call asserts no `content`, `data` or `employee_name` argument.

**PRIV-2. The employee loses nothing that is theirs to see.** Their slip's figures load in Desk; the ESS Pay screen and the payslip PDF are byte-for-byte the same as before for a slip with a note.
*Test:* as the employee, `hr_api.get_payslip` and the PDF download for a slip with a note return the same body before and after the change (note text absent in both, figures equal).

## 8. What must exist for these controls to be seen working

- **A slip that really has a note and a Version row.** On production there are 0 notes (given). So a green run on production proves nothing, and "0 leaks" there means "0 notes". The local test must create the held-day note through `post_slip_notes`, and a Version row through an after-submit edit (ALV-487).
- **Track changes must be on for Salary Slip** on the test site, or Version rows and following do not exist to hide (`load.py` 241-243; `document_follow.py` 54). Whether ALV-487's setter is applied on each production site is **not checked**.
- **Before release, read-only, per production site** (needs Surbhi's go-ahead and the main session's access): (a) count slips with a non-empty `_comments`; (b) count Document Follow rows on Salary Slip; (c) list holders of Website Manager, and of System Manager without an HR role; (d) list every role with read on Salary Slip, Comment or Version in Custom DocPerm. If (a) or (b) is not 0, come back before deploy: no data step without approval.
- **After the dev deploy:** as an employee, read the raw `getdoc` and `get_activity_timeline` responses for a slip with a note (OPS-11).

## 9. Separate finding: Employee Advance (answer to OPS-6 and brief Q4)

**No leak found. Inferred from code, not run.**

- The Advance rule lets a request's Comments and Versions be read by **the people who can read the request**: the employee, a Loan Approver for the company, an HR Manager in scope (`advance_access.py` 110-155, 158-200).
- `getdoc`, `get_activity_timeline` and the document room all check `read` on the advance first. So the form path's use of `frappe.get_all` gives only those same people the timeline. It gives nobody anything the rule forbids.
- **What this does mean:** the Comment and Version hooks for Employee Advance protect only the `/api/resource/Comment` and `/Version` lists. They add nothing on the form path. If anyone ever expects a Loan Approver's comment to be hidden from the employee, it is **not**. That is a different rule, and nobody has asked for it.
- **No ticket needed for a leak.** One should-know question for Surbhi (Q3).

## 10. Questions

**Must know (blocks requirements or verdict):** none. Each open point has a safe default below.

**Should know:**

| # | My reading | Why it changes the control | The one question | Default meanwhile |
|---|---|---|---|---|
| Q1 | An HR person's own slip should show them no notes, like an employee | SEC-1 point 3 | "Should an HR person see HR's notes on their own payslip?" | **Hidden** |
| Q2 | SEC-5 and SEC-6 are new doors, not new scope: the agreed outcome is "anyone without HR access cannot read the notes" | Adds two small guards the brief listed as out or did not name | PM and Surbhi: confirm both are in, or accept the gap in writing with a name and date | **In** |
| Q3 | Loan Approver comments on an advance are visible to the employee, by the Advance rule | None in this slice | "Should approver comments on an advance be hidden from the employee?" | Unchanged |
| Q4 | A tenant role other than HR that reads slips (a payroll officer) gets no notes | Support tickets if such a role exists | Answered by the §8 (d) list | **No notes** |

**Nice to know:** whether production Website Users can open a socket connection at all (narrows SEC-5's reach; does not remove it, because 12 DTC logins are System Users per the 29 Nov count in `salary_slip_history.py`).

**Answer to UX-5 (can the employee add a comment on their own slip?): yes, today.** `frappe.desk.form.utils.add_comment` needs only `read` on the slip (`utils.py` 26-49, **proven in code**). With the Activity area absent they have no box, but the API works. What they gain: a line in HR's timeline under their real user id (`add_comments` reads `owner`, not the caller-supplied `comment_by`, **proven** `load.py` 149-153). No one sees more than before. **I am not making this a requirement.** Refusing it would also need care: the system's own held-day note is written by `doc.add_comment` from non-HR sessions (`held_day.py` 681-701), so a blunt "non-HR cannot comment on a slip" rule would break the slip refresh. Residual risk R3.

**For counsel (via Surbhi):**

- **C1.** "If an employee makes a formal request for their personal data, must the employer include HR's internal payroll notes and the slip's edit history? Does s.11 apply where the processing rests on s.7(i) rather than consent?" Blocks: nothing in this slice. It shapes the future rights console.

## 11. Worries (not findings: I cannot yet write "this actor, this path, sees this data")

- **W1.** An HR person whose Employee record is Left keeps reading slip **figures** if their login stays on (lesson 3). SEC-1 hides the notes only. Not tested. Wider than this slice.
- **W2.** A tenant-made Jinja print format for Salary Slip could print `_comments`. Needs a read-only list of Print Formats per site. SEC-3's recommended mechanism would empty it anyway.
- **W3.** Old Deleted Document rows for deleted draft slips hold `_comments` copies, readable by System Manager (`deleted_document.json`). Only if notes existed when the draft was deleted; production had 0 notes (given). Dev and demo sites may hold some. Not checked.
- **W4.** I read the 16.35 source only. I did not see which timeline the running Desk form calls (old `get_docinfo` or new `get_activity_timeline`). SEC-2 covers both, so this does not change the requirement.

## 12. Residual risk

| # | What remains | Label | Owner to accept | Date |
|---|---|---|---|---|
| R1 | If a door appears in a future Frappe upgrade, it is open until a test catches it. SEC-7's tests catch only the doors they call | intentional trade-off | Surbhi | open |
| R2 | HR can @mention a System User (for example a line manager) in a note. Frappe then sends that person the note text (`notifications.py` 403-427). It is HR's deliberate act, so I set no rule. The hint "visible to HR only" is then not true for that note | acceptable simplification | Surbhi | open |
| R3 | An employee can add a comment to their own slip by API (UX-5). No exposure; a nuisance line in HR's timeline | acceptable simplification | Surbhi | open |
| R4 | Until this ships, the first held-day note on any site is readable by its employee and by Website Manager / plain System Manager holders. That would be a reportable breach for the employer (counsel 1 Nov, relayed) | **dangerous debt if a note is written first: escalate** | Surbhi | ship before DTC's first payroll or Grace's held days |

## Subtract pass

Removed from my draft:
- A rule refusing employee comments on their own slip (it would break the system's held-day note; no exposure). Now R3.
- A rule refusing @mentions of non-HR users (HR's deliberate act). Now R2.
- A separate requirement for "Deleted" comments (they carry no note and are never shown; covered by SEC-2's "every type").
- A rights-console requirement (counsel first; C1).
- A ticket for the Employee Advance form path (no leak under its own rule).

Kept: SEC-5 and SEC-6, because each carries the full note text to the employee and each guard is one check.

## Sources

- dpdpa.com, DPDP Act 2023 s.11, read 18 Dec 2026: https://www.dpdpa.com/dpdpa2023/chapter-3/section11.html
- Baseline `.claude/context/security-compliance-baseline.md` §2 for s.8(5) and Rule 6 (verified 6 Dec 2026).
