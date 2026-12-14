---
slice: 176-goal-check-ins
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-13
status: draft, for Surbhi to decide the questions in section 9
risk tier: Tier 1 (set in the brief)
---

# 176 Goal check-ins: security and privacy requirements

**Recommend only. Surbhi decides.** I am not a lawyer. Where an answer depends on the law, I write a question for counsel.

## 0. Bad news first

1. **ALV-663 is live on production today, not only on dev.** `origin/main` at `c9c4c3c2d` gives the Employee role read, write and create on Goal Check-In. Neither `origin/main` nor `origin/dev` has a row rule for it in `alvoraa_goals/hooks.py`. The DocType has been like this since at least 18 Aug 2026 (the rename commit `61ba67697`; I did not follow the history further back). **Verified in code.** Not run: I tried a read-only permission check on the local bench and the tool refused it. So "any employee can read and edit others' notes over REST" is still an inference from the config. One exception lowers the exposure: a user with an Employee User Permission that applies to all doctypes would be limited by Frappe's Link filter. How many such users exist on each tenant is **not checked**.
2. **This may be a reportable breach, and that is a question for counsel, not for me.** Counsel's view of 1 Nov 2026 on ALV-249 (pasted by Surbhi; as far as I know it is not in writing from counsel) says: *"Exposure to all staff logins counts as a personal data breach under DPDP even if no read is logged."* Whether that applies here depends on two facts I could not check without touching production: (a) does any live tenant have Goal Check-In rows, and (b) could those employees reach them. **Today no one can tell whether anyone read them, because nothing logs reads of this DocType.** See Q2.
3. **The existing history call already lets HR read across companies.** `goals_api.get_checkins` (lines 1145-1170) lets anyone holding HR Manager, HR User or System Manager read any goal's notes, in any company. It also skips the Active check on the caller. **Verified in code.** It is the unscoped sibling of the new readers, and SEC-2 brings it under the same rule.
4. **No performance record is purged today.** A grep of `alvoraa_goals` for purge or erase found only one patch. This slice adds more performance data under a rule that is not enforced yet (PRIV-6, Q4). Inference from the grep. I did not read every job.

## 1. What I read

- Code: worktree `.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi` at `669ec2296`. This is the same SHA as `origin/dev` (fetched 13 Dec 2026). Also `origin/main` at `c9c4c3c2d` for the two Goal Check-In files.
- Files: `goal_check_in.json` and `.py`; `alvoraa_goals/hooks.py` lines 57-92; `alvoraa_goals/permissions.py` lines 1-330; `goals_api.py` lines 21-43 and 1100-1200; `hrms/alvoraa_hr_core/access.py` (the security logger, `permitted_companies`, `permitted_employee_filters`, `employee_in_scope`); `positions_profile.log_private_read` (lines 93-120); `register_notice.photo_log_query_conditions`; the `Alvoraa Photo Access Log` DocType JSON; `leaver_report.is_direct_active_report`; `attendance_correction._manager_user_for`; `test_decided_as_045` lines 228-256; `individual_goal.json`; `scripts/check_scope_traps.py` header; `portal.js` line 303 (`esc`).
- Frappe source: read-only greps in container `alv659-bench`, Frappe `16.35.0` at `012667b`. Files: `permissions.py` 483-500 (hooks can only deny), `notification_log.py` 61-66 and 200-225 (a bell also sends email), `utils/error.py` 68 and `app.py` 448-449 (an unexpected error logs local variables).
- Slice: the brief and her decisions, `01a`, `01b` (the v2 section and her design decisions), `prototype-v2/index.html` (its draft key, lines 182, 471, 530), `07-devops-inputs.md` §1-2.
- Memory: `legal-retention-rules-2026-09`, `counsel-087-hr-punches-nov21`, `alv249-counsel-advice-nov1`, `dtc-user-permission-pattern`. I did not read counsel's own letters, only these notes.
- **Not run:** no test, no permission call, no production access. Every claim marked "verified in code" means I read the line. It does not mean I ran it.

## 2. Threat model in four lines

1. **Who wants it, and how would they get it most cheaply?** The cheapest attacker is a curious colleague. Today they call `/api/resource/Goal Check-In` with their own login. Next come an old manager after a transfer, a departing employee or manager whose login still works (ERPNext does not disable leavers), HR from another company or store, and the next person on a shared store phone.
2. **Blast radius of one mistake:** every check-in in the tenant. The hole is role-wide, not limited to one row. Cross-tenant is not reachable, because each tenant is its own database (`permissions.py` docstring, and how sites are built).
3. **What becomes possible that was not before:** a second person's words (the manager's reply) on a record about an employee; a list for HR of people who have not checked in; daily bells; a draft of a private note saved on a shared phone.
4. **How would we find out?** Today we would not. Reads are not logged, and refusals were not logged until ALV-391. After this slice: HR reads leave an audit row (PRIV-1), and refusals go to `security.log` (SEC-6). A colleague reading over REST is not detected. It is prevented (SEC-1).

## 3. Data inventory

| Field or object | Class `[ASSUMPTION: the A1 sensitivity classes are not built; I use their names]` | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| `note` (Long Text, 500 chars) | sensitive (free text; may hold a health reason, design §7) | tell the manager how a goal is going | employment + 6 months (PRIV-6) | self, current manager, HR in scope (logged) |
| `completion_pct`, `trajectory` (ALV-662, new) | internal (performance) | the figure behind the goal's progress | same | same |
| reply text, or "Seen" (new) | sensitive (a manager's words about a person) | answer the note | same, keyed to the **employee's** exit | same |
| `replied_by`, `replied_on` (new) | internal | who answered and when, for a grievance | same | same |
| goal, employee, employee_name, date | internal | link and order | same | same |
| HR "who has not checked in" list | internal (names, dates, days waiting) | help HR chase | not stored; worked out on each request | HR in scope only |
| HR read audit row (`Alvoraa Photo Access Log`, new source) | internal | prove who read whose notes | kept for ever under the joiner audit decision of 19 Nov (Q6) | HR Manager and System Manager, company-scoped by `photo_log_query_conditions` |
| Bells (`Notification Log`) | internal: the employee's name only, never the words | doors into the flow | Frappe default (not checked) | the one recipient |
| Phone draft (`localStorage`) | sensitive | stop typed words being lost with no signal | 7 days at most (PRIV-5) | the person who typed it, on that phone |
| Company rhythm field | not personal | when people are due | life of the Company | HR of that company |

## 4. Who must NOT see what

| Must not | See | Through any route |
|---|---|---|
| A plain employee | anyone else's notes or replies | portal, Desk, REST, report, export, search |
| The **previous** manager, after `reports_to` changes | any of that person's notes, old or new (D9) | same |
| A skip-level manager | a grand-report's notes. This differs from Individual Goal, where the whole subtree can read (`permissions.py` `descendants`) | same |
| A manager | notes of a report who has **left** (HR only) | same |
| HR of company A, or a store HR person | notes of people outside their companies or branches | same |
| A multi-company HR Manager | companies outside their User Permissions on Company | same |
| A System Manager with no HR role (treated as CXO) | any note. The design gives CXO nothing in this slice (Q3) | same |
| HR (any) | reply, edit or delete anything (D10) | same |
| Anyone whose Employee record is not Active | anything, including their own notes through these screens | same |
| Guest | anything | same |
| Every bell, email, error, log line and job | the words of a note or reply | (PRIV-3) |

## 5. Obligations engaged

| Obligation | What it asks here | Source and date checked |
|---|---|---|
| DPDP Act 2023: reasonable security safeguards, purpose limitation | row rule, HR reads logged, no copies | baseline §2, phase dates re-checked 23 Nov 2026 (fresh). The Act's ss.3-17 apply from 13 May 2027 in most sources. ⚠ counsel |
| Counsel on performance records | *"Records kept for the duration of employment, then a strict 6-month buffer after exit… then automatic permanent erasure. Indefinite soft deletion is prohibited."* (18 Sep 2026). *"Performance records may be purged 6 months after exit (DPDP OK)."* (21 Nov 2026) | memory notes `legal-retention-rules-2026-09` and `counsel-087-hr-punches-nov21`. I read the notes, not counsel's letters |
| Counsel on breach (ALV-249) | exposure to all staff logins = breach even with no logged read | memory `alv249-counsel-advice-nov1`, 1 Nov 2026, pasted summary |
| CERT-In Directions 2022: 6-hour incident report | applies only if ALV-663 is judged an incident | baseline §3, verified 24 Aug 2026: **[stale, re-verify]**. On 13 Dec 2026 I searched again and found only 2022-23 sources, with no amendment or repeal. Not confirmed current |
| Counsel on manager comments | **none found.** I searched the memory notes and `docs/legal/`. The 18 Sep proposal had a row for "internal manager notes", but counsel's answer replaced it with employment + 6 months | (Q5) |

## 6. Abuse cases

1. **Curious colleague, today:** `GET /api/resource/Goal Check-In?fields=["employee_name","note"]` returns everyone's notes. *After the fix:* empty list or 403 (SEC-1).
2. **Colleague forging:** `POST` a Goal Check-In with `employee` set to someone else, or `PUT` a note on someone else's row. Once replies exist on the same row, the employee could also `PUT` the reply fields on their **own** row and fake the manager's answer. Today the Employee role has write and create (verified in the JSON). *After:* refused (SEC-1, SEC-3, SEC-4).
3. **Rewriting history:** the employee edits a note after the manager has replied. *After:* nobody below Administrator edits a sent note or reply (SEC-1, SEC-3).
4. **Over-scoped manager:** the old manager after a transfer, or a skip-level manager, passes a check-in id to the history or reply call. *After:* refused (SEC-2, SEC-4).
5. **HR across the wall:** HR of company A calls `get_checkins` on a company B goal. Possible today (verified in code). *After:* refused (SEC-2).
6. **Departing employee or manager:** they have left, their Employee is not Active, but the login still works. They read their old team's notes. *After:* refused (SEC-2).
7. **HR avoiding the log:** HR reads notes in bulk through Desk or REST instead of the logged screen. *After:* closed (SEC-1, option A).
8. **Shared store phone:** Imran opens the form after Asha and sees her unsent words. Today's prototype uses one fixed key, `ci176v2-draft`. *After:* PRIV-5.
9. **A bell that becomes an email:** Frappe emails a bell's subject and `email_content` whenever that user has email notifications on (`notification_log.py` 61-66, 200-225). A note in either one leaves our control (PRIV-3).
10. **"No manager" bell to the wrong company:** `get_hr_manager_employee` returns the first active HR Manager on the whole site, in any company (`permissions.py` 46-61). If the "no manager" notice or the stand-in uses it, a company B employee's name goes to company A's HR (PRIV-4).
11. **Guest:** no new public page or guest endpoint (SEC-6).

## 7. Brief Q4: which manager may reply. Recommendation: `reports_to`, read live

| | `reports_to` (current) | `get_effective_manager` |
|---|---|---|
| What it is | `Employee.reports_to` at the moment of the call | `reports_to`, or else **the first active HR Manager on the site** (`permissions.py` 64-71). The fallback has no company check |
| D9: new manager answers, old one loses access | yes, by reading it live | yes for people with a manager |
| No manager on record | nobody may reply. HR is told (S7) | an HR Manager, possibly **from another company**, becomes the "manager" and reads notes without a log |
| Precedent here | 045 SEC-7 / AC-83: *"a helper written to answer 'who do we notify' must not decide 'who may read'"*. There is a test for it (`test_decided_as_045.py` 232). Also `leaver_report.is_direct_active_report` | used for notifications and stand-ins |

**Recommend `reports_to`, read at the time of each call, with both people Active and different from each other.** No snapshot of past managers is used to decide access.

## 8. Requirements

**Where these sit on the cost ladder:** rung 3 (customisation) and rung 4 (hooks and endpoints). Rung 1 was rejected because Frappe's role permissions cannot limit rows to "own, current manager, HR in scope". Rung 2 was rejected because User Permissions restrict rather than grant, and they vary by tenant (`dtc-user-permission-pattern`). No new DocType, gate, log pipeline or tool is needed. The HR read audit reuses an existing DocType.

### SEC-1 · ALV-663: Desk and REST closed. Fix first, and it can ship on its own

**Must be true:** below Administrator, no user can read, list, count, create, write, delete, export, report, print or share a Goal Check-In through Desk, `/api/resource`, `frappe.client.*` or `frappe.desk.reportview.*`. This holds for every role, including Employee, HR Manager, HR User and System Manager, and even if a tenant adds a Custom DocPerm. Every read and write goes through the slice's whitelisted endpoints, which apply SEC-2 to SEC-4 themselves.
**Mechanism:**
- `permission_query_conditions["Goal Check-In"]` returns `"1=0"` for everyone except Administrator.
- `has_permission["Goal Check-In"]` returns `False` for every ptype except for Administrator. Frappe hooks can only deny (`frappe/permissions.py` 486, verified). The hook must return a real `False`, because returning `None` also denies (line 497).
- Remove the Employee row from the DocType's DocPerms, and remove write and create from HR Manager, so the JSON says what is true.
- Drop the "Goal Check-In" link from the Desk sidebar (`goals_&_performance.json` line 46), or it will open an empty list.
**Why this breaks no screen:** no JS or HTML calls the DocType over REST. The only two callers, `create_checkin` and `get_checkins`, use `insert(ignore_permissions=True)` and `get_all` (verified by grep and by reading).
**This is Option A (recommended). Option B** keeps a Desk and REST row rule (SEC-2's rule, written as SQL in the hook) so HR can use Desk. Its cost: HR reads in Desk are **not logged**, and there are two copies of the rule to keep in step (lesson 2). See Q1.
**Test (must fail before the fix, on current `dev`; commit the test first and show it red):** two Active employees, E1 and E2, each a user with only the Employee role and **no Employee User Permission**, and one Goal Check-In for E2.
- As E1: `frappe.get_list("Goal Check-In")` includes E2's row (red today).
- As E1: `frappe.has_permission(doc=E2_row, ptype="read")` and `"write"` return True (red today).
- As E1: `frappe.client.insert` of a Goal Check-In with `employee=E2` succeeds (red today).
- Over real HTTP, with E1's session cookie, `GET /api/resource/Goal Check-In` returns E2's row (red today).
- After the fix: all four are refused or empty, also with a Custom DocPerm re-granting Employee read, and also as an HR Manager and a System Manager.
- A second user who **has** an Employee User Permission is tested too, so the fix is proven not to depend on it.
- The `ignore_permissions` ceiling in `test_portal_security_010` may rise only by the named new insert calls.

### SEC-2 · One read rule, used by every reader

**Must be true:** one function decides who may read a person's check-ins: `self`, `manager`, `hr`, or nobody.
- **self:** the caller's Employee (`user_id` = caller, `status = "Active"`) is the subject.
- **manager:** the subject's **current** `reports_to` is the caller's Active Employee, the subject is Active, and the subject is not the caller. This covers all the subject's history, including notes written before this manager (D9). It does **not** use `get_effective_manager`, `manager_chain` or `descendants`, so there is no skip-level access and no HR stand-in.
- **hr:** the caller holds HR Manager or HR User, **and** `access.employee_in_scope(subject, user)` is true (company and branch, fails closed). System Manager alone gives nothing (Q3). Administrator is allowed.

Every reader uses this function, or builds its SQL from the same fields. The manager twin is a join on `Employee.reports_to = me` with `status = "Active"`. The HR twin is `permitted_employee_filters`, never `{}` (`check_scope_traps.py` applies). Scope stays in the database. The readers, counted: the history (goal panel and person view), "Last time" on the form, the manager's waiting list, the Inbox "Waiting on me" count (D4), the Home and bell counts, the HR Check-ins list and its counts, and **the existing `get_checkins`**.
**Test:** one matrix, each actor against each reader, asserting the **payload**. The actors:
1. self
2. current manager
3. previous manager after a `reports_to` change
4. skip-level manager
5. peer
6. HR Manager of the same company
7. HR Manager of another company
8. HR Manager of A and B (sees A and B, not C)
9. branch-scoped HR (sees their store, not an employee with no branch)
10. HR User
11. System Manager only
12. a leaver reading their own notes
13. a leaver manager
14. a user with no Employee
15. Guest

Plus a source check, with comments stripped, that the readers do not call `get_effective_manager` (copy `test_decided_as_045.py` 232). **What must exist for this to be observable:** a test site with two Companies, an HR user scoped by User Permission on Company, one scoped by Branch, a `reports_to` change, a leaver, and check-in rows. Zero refusals on a site without these proves nothing (lesson 1).

### SEC-3 · The check-in write path (and ALV-662)

**Must be true:**
- Only the subject writes their own check-in: Active Employee, a goal that exists, belongs to them and is not cancelled. `employee`, `checkin_date` and `owner` come from the session, never from the request.
- `completion_pct` is a whole number from 0 to 100, refused otherwise. `trajectory` is accepted only from the allow-list, and anything else is refused.
- `note` is at most 500 characters, counted on the server.
- ALV-662: both columns exist on the DocType.
- Nobody below Administrator can edit or delete a sent note (SEC-1 closes Desk and REST, and there is no edit endpoint).

**Test:** a request carrying `employee=E2` is refused or ignored. Another person's goal, a cancelled goal and a leaver are each refused. `101`, `-1` and `40.5` are refused. A trajectory outside the allow-list is refused. A 501-character note is refused and a 500-character note saved. `completion_pct` and `trajectory` read back from the database exactly as sent (ALV-662).

### SEC-4 · The manager reply: the right manager, once, plain text

**Must be true:**
- Only a caller who passes SEC-2's **manager** branch for the check-in's employee may reply. HR is refused, the subject is refused (even if `reports_to` is themselves), the old manager is refused, and a skip-level manager is refused.
- **Exactly one reply per check-in.** The endpoint re-reads the row under a lock in the same transaction and writes only if no reply exists. A second attempt is refused with a plain "already answered" and leaves the first reply unchanged.
- Text is required unless the reply is "Seen". It is trimmed and at most 500 characters, counted on the server.
- It is stored in a plain-text field (Small Text or Long Text, never Text Editor or HTML).
- `replied_by` (session user) and `replied_on` (server time) are set on the server, never from the request.
- There is no edit endpoint.

**Test:**
- Two replies in a row from the current manager: the second is refused and the stored text equals the first.
- Old manager and new manager in turn: only the first write stands.
- 500 characters accepted, 501 refused.
- A `replied_by` parameter in the request is ignored.
- HR, self and old manager are each refused, with a `security.log` line (SEC-6).
- Concurrency: two simultaneous calls leave one reply. Write it as a test with two connections if the test harness allows it, otherwise as a reviewed code read. Lesson 5 (REPEATABLE READ against `FOR UPDATE`) is why the re-read must happen under the lock.

### SEC-5 · Notes and replies render as text

**Must be true:** every place the portal shows a note, a reply or a writer's name uses `esc()` (`portal.js` 303) or `textContent`. Nothing is inserted as raw HTML.
**Test:** a DOM test saves the note and the reply `<img src=x onerror=alert(1)>` and asserts that the history, "Last time", the waiting list and the HR history create no `img` element and show the literal text.

### SEC-6 · Endpoints: signed-in only, no caching, refusals recorded

**Must be true:**
- No `allow_guest`, no public page, no new nginx route.
- Each read answers with `Cache-Control: no-store` (DevOps OPS-9).
- Every refusal goes through `access.refuse` or `log_refusal` (document names and user ids only).

**Test:**
- Each new endpoint called without a session returns 403.
- The header is checked on a real HTTP response.
- The refusal test reads the line **in the log file**, not the call. ALV-391 shows that a patched `log_refusal` proved nothing.
- The company rhythm setting is written only by an HR Manager of that company (`permitted_companies`). An HR Manager of A setting B is refused.

### PRIV-1 · HR reads are logged, and the log fails closed

**Must be true:** when a caller reads a person's history by the **hr** branch of SEC-2, the same request first writes one `Alvoraa Photo Access Log` row: `employee`, `employee_name`, `company`, `source` = a new option "Check-in history", `viewed_by`, `viewed_at`, `viewed_on_date`. There is one row per viewer, person and day, and no note text. If the row cannot be written, the notes are **withheld**, so the sentence "your opening is recorded" is never untrue. This copies `positions_profile.log_private_read` (93-120). Reads by self and manager are not logged. HR sees these rows through the existing company-scoped list (`photo_log_query_conditions`).
**Why this rung:** `security.log` rotates at about 2 MB and "is not a record you can answer a question about six months later" (`access.py` docstring). Frappe's core `Access Log` has no company field, so HR could not be scoped. The existing DocType needs one new Select option.
**Test:**
- HR opens a history: one row with those fields.
- A second open the same day: still one row.
- Force the insert to fail: the response carries no notes.
- A manager or self open: no row.
- The row holds no note text.
- HR of company A cannot list company B's rows.

### PRIV-2 · The HR list carries the minimum (D10)

**Must be true:**
- The HR Check-ins list and counts return names, dates, days waiting and counts only. They carry no note, no %, no outlook and no reply.
- There is no export (no button; and with SEC-1, no Desk export).
- HR has no reply, edit or "remind" control.
- The query is scoped by `permitted_employee_filters` in the database and paged.

**Test:** an allow-list assertion on the response keys (assert what it sends, not what it draws). A company B person is absent for HR of A. A store HR person sees only their branch. The counts equal the list totals.

### PRIV-3 · The words never leave the row

**Must be true:** no note or reply text in any of these:
- the `Notification Log` `subject` **or** `email_content` (Frappe emails both)
- email
- `frappe.throw` or `msgprint` text
- logger lines
- `frappe.log_error` titles and messages
- `enqueue` or job arguments
- realtime payloads
- `Version` rows (`track_changes` stays 0)
- `Comment` rows

Bells link to a portal route, not to `/app/goal-check-in/...`.
**Test:** write a check-in and a reply containing a unique sentinel string. Run the bell job and the 7-day nudge. Assert the sentinel is absent from `Notification Log` (subject, email_content), `Email Queue`, `Error Log`, `Version`, `Comment`, `security.log`, and from the captured `enqueue` kwargs. Add a static check that `track_changes` is 0.
**Residual (named in section 10):** an **unexpected** server error makes Frappe write an `Error Log` with the local variables (`frappe/utils/error.py` 68 uses `get_traceback(with_context=True)`; `app.py` 448 does this for every 500). Its blocklist covers only names like password, secret, token and key. So a note can land in `Error Log`, which System Manager can read. This applies to every endpoint in the product, not only this slice.

### PRIV-4 · Bells go only to entitled people

**Must be true:**
- The "new check-in" bell and the 7-day nudge go to the subject's **current** `reports_to` at send time, only if that person is Active and has a user.
- The "no manager on record" notice goes only to HR users for whom `employee_in_scope(subject, user)` is true.
- None of these uses `get_effective_manager` or `get_hr_manager_employee`.
- No bell goes to a leaver.

**Test:** a two-company site where company A's HR Manager is the one `get_hr_manager_employee` returns. A company B employee with no manager sends a check-in. Assert that no Notification Log reaches A's HR and that B's HR gets one. A manager change before day 7 sends the nudge to the new manager.

### PRIV-5 · The phone draft: keep it, with guards (Surbhi delegated this choice to security)

**Decision recommended: keep the draft with guards.** Dropping it breaks the "your words are never lost" promise of S10, and the guards cost a few lines.
**Must be true** for the check-in draft **and** any saved reply draft:
1. The `localStorage` key carries the signed-in person's Employee id.
2. It is deleted after a successful send and on discard.
3. A draft older than 7 days is deleted unread.
4. **When the portal loads, every check-in or reply draft key that is not the signed-in person's is deleted.** This covers sign-out and an expired session on a shared phone.
5. The form says the words are kept on this phone until sent.

The prototype's fixed key `ci176v2-draft` must not ship.
**Test (DOM):**
- User A types, then the session switches to B: B's form is empty and A's key is gone.
- An 8-day-old draft is discarded.
- A send clears the key.
- A failed send keeps it.

**Residual:** a person who leaves their own session open on a shared phone; and someone with developer tools on that phone within 7 days.

### PRIV-6 · Retention: employment + 6 months

**Must be true:**
- Check-ins and replies are performance records, kept for the subject's employment plus 6 months after exit and then permanently erased (counsel, quoted in section 5).
- In this slice, every row is keyed by `employee` (required). The reply lives on the same row. There are no copies (PRIV-3) and no soft-delete flag, so one purge by employee removes everything.
- The reply is erased on the **subject's** clock, not the manager's.

**Open:** nothing purges performance records today (see section 0, item 4). Q4 asks whether this slice builds the check-in purge or the gap is accepted for all performance records together.
**Test, if built:** seed a leaver who exited more than 6 months ago and one who exited 5 months ago, run the job, and assert the first person's rows are gone and the second person's remain. A deletion receipt holds ids and a count only.

## 9. Questions

| # | Kind | Question | My reading | Fail-closed default meanwhile | Blocks |
|---|---|---|---|---|---|
| Q1 | must know | **Desk and REST: Option A (closed to all; HR reads only through the logged screen) or B (row rule in Desk too; HR Desk reads not logged)?** | A. Smaller, one copy of the rule, and keeps D10's "every read logged" true | A | SEC-1 |
| Q2 | must know | **ALV-663 is on production now.** (a) Ship SEC-1 alone, ahead of the slice? (b) Will you run, or allow, a read-only count of Goal Check-In rows per live tenant, plus how many employees have no all-doctypes Employee User Permission? (c) Send counsel the breach question in the light of the 1 Nov view? | (a) yes. (b) needed before (c). I did not touch production | treat it as a possible breach until (b) says otherwise | release; possibly the DPDP and CERT-In clocks |
| Q3 | should know | A System Manager with no HR role (treated as CXO): no read of notes? | no read. The design gives CXO nothing | no read | SEC-2 |
| Q4 | should know | Build a check-in purge in this slice, or accept in writing that no performance record is purged yet (Individual Goal, KPI, reviews, check-ins) and do it as one slice? | one slice for all performance records. A check-in-only purge would erase the note but keep the goal | accept the gap with your name and date | PRIV-6, release |
| Q5 | should know (counsel) | May HR read check-in notes and manager replies (logged) under the employment legitimate use, and must the privacy notice name it? A reply with a mistaken sensitive detail cannot be edited or deleted in the product. Is an Administrator-only correction, with a record, enough for the right to correction? | likely yes to both, but not mine to say | as designed: HR reads logged, employee told on the form | nothing in the build; the kill criterion (d) |
| Q6 | nice to know | HR read audit rows are kept for ever (joiner audit decision, 19 Nov). Keep them for ever here too? | they hold no content, only who, whom and when | keep | nothing |

## 10. Residual risk (needs a name and a date; none is accepted yet)

| Risk | Kind | Owner to accept | Date |
|---|---|---|---|
| ALV-663 exposure on production since at least 18 Aug 2026, with no read log to show whether anyone used it | **dangerous debt, escalate now** (Q2) | Surbhi, then counsel | open |
| No purge of performance records; this slice adds more | temporary debt, removed by the retention slice (Q4) | Surbhi | open |
| Unexpected 500s write local variables, possibly a note, to `Error Log` (System Manager can read it) | acceptable simplification; product-wide, not slice-specific | Surbhi | open |
| Same-user session left open on a shared phone; developer tools within 7 days | intentional trade-off (PRIV-5) | Surbhi | open |
| A manager's reply cannot be corrected in the product | intentional trade-off (design: no edit), pending Q5 | Surbhi | open |
| `Alvoraa Photo Access Log` is named "Photo" but now logs other reads | P4 naming debt | none needed | |

## 11. Seen nearby, not in this slice (write down, leave alone)

- `permissions.employee_query_conditions` and `has_employee_permission` give HR Manager and HR User **every company's** Individual Goals and KPIs (`FULL_ACCESS_ROLES`, no company check). Verified in code. A multi-company HR Manager reads goals outside their companies in Desk and REST. Separate ticket recommended.
- `goals_api._employee_id` has no `status = "Active"` filter (line 25), so every goals endpoint serves a leaver whose login still works (lesson 3). This slice fixes it only for its own endpoints (SEC-2). The rest is a separate ticket.
- `submit_upward_feedback` uses `get_effective_manager` to decide who may rate whom (`goals_api.py` 1187). Not this slice.

## 12. Subtract pass

Removed on my last read:
- a separate SEC for the company setting (folded into SEC-6)
- a requirement to log manager reads (they are the intended reader)
- a sign-out sweep for drafts (the load-time sweep in PRIV-5 covers it)
- a hashed draft key (the Employee id is enough)
- a server-side ban on `<` in notes (escaping on output, SEC-5, is the control; a ban would refuse "<5 units")
- a rate-limit requirement (the existing nginx `/api/` zone, per DevOps)
- a separate ALV-662 requirement (folded into SEC-3)

Kept: six SEC and six PRIV, one per threat I could write as "this actor, this path, sees this".

## Worries (not findings; I could not write them as actor, path, data)

- Website-user employees and `/api/resource`: I inferred that role permissions alone govern REST for portal users. SEC-1's HTTP test settles it.
- How the "manager until 30 Nov" label is built. If it reads `Employee` Version rows, the endpoint must return names and dates only, never the Version rows.
- The Frappe `Error Log` retention on our tenants (Log Settings) is not checked.

## Her decisions (13 Dec 2026): "yes to all recommendations"
1. ALV-663 is fixed on its own now, ahead of the slice. Desk and REST are closed to everyone below Administrator. Push to dev and main each need her word.
2. A read-only count of check-in rows on each live tenant is approved. If any exist, the question goes to counsel.
3. HR gets no Desk view of check-ins. Every HR read goes through the portal and is logged.
4. A System Manager without an HR role (the CXO) reads no notes.
5. Deletion of performance records after exit + 6 months is one later slice for all performance data. The gap is accepted in writing until then.
6. (DevOps OPS-15) "Needs help" does not change the goal's trajectory, so the daily at-risk email cannot fire.
7. (DevOps OPS-20) The 7-day manager nudge and the HR "no manager" notice are one bell with a count each.
Brief Q4 is settled: `reports_to`, checked live at each call, with both people Active.
