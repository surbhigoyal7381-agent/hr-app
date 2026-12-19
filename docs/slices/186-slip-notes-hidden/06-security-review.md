---
slice: 186-slip-notes-hidden
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-18
risk tier: 1
reviewed: branch slice/186-slip-notes-hidden at 2211d35ab (code commits e5d6f5d45, 440f9d3ae; tests cf6ff3ba8, ce1a0d838). Merge base with origin/dev b11d421a5. origin/dev fetched today at b073729d: none of the 8 newer dev commits touches a file of this slice.
verdict: NOT READY. One Blocker (P1), fix is small
---

# Slice 186 (ALV-708): security review

## The answer first

**Bad news first: the notes still reach the employee through a second name for the same Frappe function.**
Frappe CRM's file `crm/api/activities.py` imports Frappe's `get_docinfo` at the top (line 6). So the URL
`/api/method/crm.api.activities.get_docinfo` runs Frappe's original, unguarded function. Our guard only
catches the name `frappe.desk.form.load.get_docinfo`. India Compliance has the same import in two files.

- **Who:** anyone who can open a slip and is not HR in scope. That is the employee on their own slip
  (a Website User is enough), a tenant payroll role, an HR person on their own slip.
- **Where:** only on a site where `crm` or `india_compliance` is installed. `crm` is installed on `test_site`
  (CI's site) and on Sargam (dev). **Whether any production site has either app: not checked.**
- **Shown by running it** (details in B-1): the employee got their own slip's note back in full through this URL,
  through API v1 and API v2. The guarded URL returned nothing, in the same run.
- **The fix is small:** three more lines in `override_whitelisted_methods`, plus one test that fails when any
  module holds another name for a wrapped function.

**Everything else holds.** Every other door the requirements named is guarded, the guard fails closed,
and I could not find another way for a non-HR person to read note text. SEC-1 to SEC-8 and PRIV-1 are met,
apart from SEC-2 (partly met, because of B-1). PRIV-2 is partly met (the PDF and the ESS Pay screen were not run).

**I wrote the requirements (01c) that I am now checking. Lesson 6 applies.** I did not write any code here.
The rule in SEC-1 (who counts as "HR in scope") and my choice to hide *every* timeline row are my own design.
The technofunctional reviewer should check those two choices without relying on me.

**The FollowRefused catch does not hide a real error today.** Details in m-3. There is one narrow future risk (P4).

## What I read and ran

- **Code, in this worktree:** `slip_notes.py` (all 285 lines), the diffs of `advance_access.py`, `hooks.py`,
  `overrides/salary_slip.py` and `salary_slip_recovery.js`, and the structure of `tests/test_slip_notes_186.py`
  (53 tests). The test file calls our app through Frappe's real web stack (the `werkzeug` `Client` on
  `frappe.app.application`) with API tokens. It does not need a running server.
- **The container `a176-bench` runs this exact code:** the md5 sums of the four Python files match the worktree.
- **Frappe 16.35.0 (commit 012667b) and the other 11 apps in a176, read only:** `handler.py`, `api/v2.py`,
  `__init__.py` (`get_attr`, `is_whitelisted`, `override_whitelisted_method`), `desk/form/load.py`, `save.py`,
  `activity.py`, `utils.py`, `document_follow.py`, `assign_to.py`, `share.py`, `like.py`, `model/document.py`
  (`insert`), `model/delete_doc.py`, `core/doctype/comment/comment.py`, `communication.py`, `realtime.py`,
  `realtime/handlers.js`, `permissions.py`, `model/db_query.py`, `utils/global_search.py`.
- **Probes on `test_site`, a176 only.** Each probe ran inside one database transaction. I disabled
  `frappe.db.commit` for the run and rolled back at the end. Nothing was committed. One Comment was
  inserted inside the transaction and rolled back with it. I touched no other container, did not push or deploy, and printed no credentials.
- **Production:** I did not touch it. The production numbers below come from `08-production-checks.md`
  (the main session, 18 Dec, read only).

## 1. Each requirement

| Req | Verdict | How it works in the code | The test that proves it |
|---|---|---|---|
| **SEC-1** one rule, fails closed | **Met** | `slip_notes.py` 54-90. It uses `access.HR_ROLES` = {HR Manager, HR User} (`access.py` 26), not the 181 set that includes System Manager. A leaver is refused at 61. It needs both employee and company at 82. The person's own slip is refused at 85. Branch at 87. Any exception: answer is no, and one log line (88-90). The SQL form `_clause` (93-111) reads the same `_scope` | `TestTheRule.test_the_table` (19 rows) and the SQL-equals-Python test. Break-tested by both the engineer and the test engineer (03 §5, 04 §6) |
| **SEC-2** the timeline doors | **Partly met** (B-1) | 10 wrappers (`slip_notes.py` 136-233), registered in `hooks.py` 1207-1218. `getdoc` and `get_docinfo` run Frappe's function first and then replace the reply with an allow-list copy (124-133). Keys Frappe adds in future are dropped. The four activity readers check `read` the same way Frappe does, then return an empty answer (187-233). **Not covered: 3 more names for `get_docinfo`, see B-1** | `TestDoors`, `TestSaveSubmitCancelDiscard`. I re-ran it in a probe: through `frappe.desk.form.load.getdoc` and `get_docinfo` the employee got 0 comments and no marker text |
| **SEC-3** no `_comments` copy | **Met** | `clear_comments_copy` (262-273), on Comment and Communication `on_update` (`hooks.py` 638, 695). This is the right place: Frappe writes the copy in `Comment.on_update` (`comment.py` 75-76) and in `Communication.on_update` (`communication.py` 242-245), and Frappe runs our doc_events after the controller method. Those two are the only writers in Frappe (grep: `update_comment_in_doc` has 2 callers) | `TestCommentsCopy`. In my probe the slip's `_comments` was `null` right after a note was added. Production has 0 slips with a copy today (08 (a)) |
| **SEC-4** Comment and Version lists, one row each | **Met** | `advance_access.py` 158-211. One function per hook key, with the slip clause joined by AND. The Employee Advance part is unchanged. Frappe joins every app's query hooks with AND (`db_query.py` 1081-1083). It refuses a row if any app's `has_permission` hook says no (`permissions.py` 483-500). So the `alvoraa_goals` hooks on the same doctypes do not weaken ours | `TestLists` (`ac23_to_ac25`, `ac28` one-row). `test_advance_access_095` passes 27 of 27 (04) |
| **SEC-5** live push | **Met** | The wrapper on `frappe.realtime.has_permission` (238-247) is what the socket server calls for `doc_subscribe` and `doc_open` (`realtime/handlers.js` 12-16, 58-72) and for `doctype_subscribe`. The Comment push goes only to the document's room (`comment.py` 97-103; `realtime.py` 55-56). Side effect: see m-1 | `TestLiveRoom` `ac30_ac31`, AC-32 (Employee Advance room unchanged, test engineer). A real socket was not run, as the spec allowed |
| **SEC-6** no follow | **Met** | `refuse_follow` (281-285) on Document Follow `validate`. Frappe saves the follow with `ignore_permissions` (`document_follow.py` 72-74). `validate` still runs. Production has 0 follow rows on slips today (08 (b)) | `TestFollow` (button path and a direct `ignore_permissions` save) |
| **SEC-7** real HTTP, real data, able to fail | **Met** | Real web stack and real held-day note (`post_slip_notes`), with a real Version row. Break-test tables in 03 §5 and 04 §6. One weak spot, named in 04: slips are made with `db_insert`, not by a payroll run | as listed |
| **SEC-8** the screen follows the server | **Met** | The flag and the words are sent in `onload` only to someone who passes the rule (`slip_onload` 252-259). The JS hides the area unless the flag is there, and it holds no wording and no role rule (`salary_slip_recovery.js` 12-29) | `TestHint`, Node tests, browser gate 12 of 12 loads (03 §11) |
| **PRIV-1** no new copy, logs by name only | **Met** | No new field, table or cache. The new file adds no `ignore_permissions` and has one `set_value`. Log lines hold only the rule, the endpoint, the doctype, the slip name and the user (`access.py` 71-93). **The log is really written:** in my probe one `log_refusal` call made both `logs/security.log` and `sites/test_site/logs/security.log` grow by 223 bytes, at logger level 20 (INFO). That is the ALV-391 fix working on this code. **Whether production runs that fix: not checked** | AST test `ac51` |
| **PRIV-2** employee loses nothing of theirs | **Partly met** | Gross and net still arrive through `getdoc` (AC-45). `hr_api.py` reads no `_comments` (grep). **The PDF and the ESS Pay screen were not run** (AC-46) | AC-45 only. *Inference:* the payslip path calls no function that changed. This is P3 test debt, not a security risk: hiding notes cannot add data to the PDF |

## 2. Findings

### Blocker

**B-1. Frappe's original `get_docinfo` can still be called under three other names. It returns the full timeline.**
*Blocker. P1: blocks the release. Not P0, because it adds no exposure beyond what production has today (today every door is open). Production holds 0 slip notes (08 (a)).*

- **Where:** `crm/crm/api/activities.py:6` imports Frappe's `get_docinfo` into its own module, by name.
  So do `india_compliance/gst_india/utils/__init__.py:17` and `india_compliance/gst_india/utils/e_waybill.py:7`.
  Frappe looks up a URL in `override_whitelisted_methods` by its exact text (`__init__.py` 1577-1580). It then
  checks only that the *function* is whitelisted (`is_whitelisted`, `__init__.py` 479-487). So
  `crm.api.activities.get_docinfo` has no override, and Frappe still serves it because the function is the whitelisted original.
  API v2 does the same (`api/v2.py` 36-50).
- **What happens:** the employee is signed in. Their slip carries an HR note. They call
  `GET /api/method/crm.api.activities.get_docinfo?doctype=Salary Slip&name=<own slip>`, or the same URL under
  `/api/v2/method/...`. They get `docinfo.comments` with the full note, and the slip's Version rows.
  A Website User can do this. `is_whitelisted` refuses only Guest.
- **Shown by running it:** on a176 `test_site` I used the employee login of an Active employee whose only matching role is `Employee`,
  on their own slip, with a marker note inserted and then rolled back. The calls went through
  `frappe.handler.execute_cmd` and `frappe.api.v2.handle_rpc_call`:

  | Command | Marker text in reply | Comments returned |
  |---|---|---|
  | `frappe.desk.form.load.get_docinfo` | no | 0 |
  | `frappe.desk.form.load.getdoc` | no | 0 |
  | `crm.api.activities.get_docinfo` (API v1) | **yes** | **1** |
  | `crm.api.activities.get_docinfo` (API v2) | **yes** | — |

- **Who can reach it:** only sites where `crm` or `india_compliance` is installed (`frappe.get_attr` refuses
  apps that are not installed, `__init__.py` 1131-1133). That includes CI's `test_site` and Sargam on dev.
  `provision_tenant.sh` installs both when a tenant buys them (lines 99-117). **Production sites: not checked.** One read-only
  `bench --site <s> list-apps` per site would settle it. But the fix is needed either way, because any tenant that buys CRM opens this door.
- **Grep of all 12 apps in a176:** those three are the only module-level names bound to a function we wrap.
  `save.py:84` imports `get_docinfo` inside a function, so it creates no URL. None of `getdoc`, `get_communications`,
  `savedocs`, `cancel`, `discard`, the three activity readers or `frappe.realtime.has_permission` is imported by name anywhere else.
- **Fix (engineer's call; this is the cheapest I see):** add three entries to `override_whitelisted_methods`,
  each pointing at `alvoraa_portal.slip_notes.get_docinfo`. The keys for `crm.api.activities.get_docinfo`,
  `india_compliance.gst_india.utils.get_docinfo` and `india_compliance.gst_india.utils.e_waybill.get_docinfo`
  do nothing on a site without the app. **Also add one pin test:** walk the installed apps' modules,
  or grep their source, for any module-level name that `is` one of the wrapped stock functions and has no override. It must fail
  on today's code with the three entries removed. Without it, the next app that does `from frappe.desk.form.load import get_docinfo` reopens the door and nothing in CI notices.
  Add one HTTP test like `TestDoors` for the `crm.` path (`crm` is installed on CI's `test_site`).

### Major

None.

### Minor

**m-1. HR's Salary Slip list no longer refreshes by itself.** *Minor, P3.* The list view joins the Salary Slip
"doctype room" with `doctype_subscribe(doctype)` and no name (`list_view.js` 1755; `handlers.js` 33-35 sends
`name: ""`). Our wrapper then calls `may_read_notes("")`. That looks up a slip named `""`, finds nothing and says no
(`slip_notes.py` 80-83, 245-246). So the room is refused for every non-Administrator, HR included. The only
message carried in that room is `list_update` (name, modified, user). It holds no note text, so this is not a security issue.
HR has to press Refresh to see new slips. **Fix:** only apply the rule when `name` is not empty.
**Verified in code; not run in a browser.**

**m-2. A slip note deleted by a System Manager is kept in Deleted Document, which every System Manager can read.**
*Minor, P3.* The Desk timeline offers Delete only to people who can delete Comment (`form_timeline.js` 626).
On stock Frappe that means System Manager and Website Manager. `delete_doc` then copies the whole Comment, text included,
into Deleted Document (`delete_doc.py` 225-226, 237-246). Deleted Document is readable by System Manager.
*Scenario:* on alvoraa.co (1 System Manager without an HR role, per 08 (c)), an HR person who is also System Manager deletes a held-day note.
The System Manager without HR opens Deleted Document and reads it. This does not happen when a slip itself is deleted:
its Comments are removed with `delete_references` and no copy is made (`delete_doc.py` 503-513). **Fix options:** a
`has_permission` hook on Deleted Document for `deleted_doctype = Comment` on a slip, or accept it in writing (R5).
**Verified in code; not run.**

**m-3. The FollowRefused catch: what it could swallow.** *Minor, P4.* Today it swallows nothing real:
- `FollowRefused` is raised in one place only, `refuse_follow` (`slip_notes.py` 285).
- `refuse_follow` calls `may_read_notes`, and that function never raises (88-90). A database fault inside it becomes "no". Then the slip is saved without a follow and the fault is logged. That is fail-closed for the follow. It does not hide a failed slip.
- The follow is refused in `validate`, before the Document Follow row is written. So nothing is left half-written.
- In `Document.insert` the automatic follow is the last line before `return self` (`document.py` 524-527). Everything about the slip is written by then.
- I found no code that follows a Salary Slip earlier inside its own insert. Our apps and hrms payroll have no `share.add` and no `assign_to.add` for it (grep).

**The narrow risk:** suppose a future hook in `after_insert` or `on_update` shares or assigns the slip to someone whose "follow" setting is on, and that person fails the rule. The catch would then return the slip as saved while the later hooks never ran.
**Fix, cheap:** re-raise unless the insert already reached its tail. Frappe removes `__islocal` just before the
follow (`document.py` 516-518). The engineer must check that test before using it.

**m-4. The same follow refusal can also make assigning, sharing, liking and commenting fail.** *Minor, P4.*
It happens when the target person fails the rule and has that action's "follow" switch on. Every one of those switches is off by default.
The places are `assign_to.py` 121-122, `share.py` 84-88, `like.py` 50-51 and `utils.py` 46-47. *Scenario:* HR assigns a slip to a payroll officer who has no HR role and has
"follow assigned documents" on. The assignment fails with "You cannot do this for this salary slip." This fails closed and leaks nothing. HR may file a support ticket.

**m-5. The list rule covers company and branch, but not an HR person's Employee-level User Permission.** *Minor, P4.* The
SQL form (`slip_notes.py` 103-108) and the one-row rule use company and branch only. On DTC an Employee User
Permission *restricts* (memory note `dtc-user-permission-pattern`). An HR person limited that way who also holds
Comment read (System Manager or Website Manager) could list notes on slips they cannot open. Through the form doors they
cannot, because Frappe's own `read` check runs first. Production has 0 such people today: everyone with Comment
read and no HR role is refused outright. The remaining case needs HR plus System Manager plus an Employee restriction. **Not run.**

### What I tried that is closed (this answers the brief's list)

For each door below I tested as an employee, payroll role, line manager, Website Manager, System Manager without HR, and HR on their own slip.

| Door | Result | Evidence |
|---|---|---|
| `/api/resource/Comment`, `/Version`; `frappe.client.get_list` / `get_value` / `get`; report view; export; link search on Comment | Closed | query and one-row hooks (SEC-4). The employee and the line manager have no Comment read at all (`comment.json`) |
| `/api/resource/Salary Slip` with `_comments`; `frappe.client.get`; API v2 `read_doc`; reportview; export; print | Closed | the copy is never kept (SEC-3). Probe: `get_list(fields=["name","_comments"])` returned `null`. 08 (a): 0 on production. 08 (e): 0 tenant print formats |
| Pulling a Comment column into a slip list | Closed | Probe: ``fields=["`tabComment`.content"]`` was silently dropped (the SQL selects only `name`). A sub-query field was refused with `PermissionError` |
| `getdoc`, `get_docinfo`, `savedocs`, `cancel`, `discard`, `get_communications`, activity v1 and v2 readers | Closed, **except B-1** | wrappers. API v2 applies the overrides too (`api/v2.py` 36) |
| Live `docinfo_update` (Comment and Communication) | Closed | room check (SEC-5). `communication.py` 294-301 pushes to the same document room |
| Follow digest e-mail | Closed for new follows. 0 existing (08 (b)) | SEC-6 |
| Global search | Not a door | `global_search.py` has no Comment handling |
| @mention notification | Open on purpose | R2, accepted in 01c and 02 |
| `assign_to.get`, `share.get_users`, `get_follow_users`, View Log | Names only, no note text | R1 family, 03 §8 |

## 3. Worries (I cannot yet write "this actor, this path, sees this data")

- **W1.** Leaver HR keeps reading slip *figures* (not notes). This is outside this slice. It is unchanged from 01c.
- **W2.** Future Frappe upgrades: the wrappers depend on signatures (pinned by tests) and on the footer's `refresh` in the browser (pinned only by the Node test). A new timeline reader in Frappe would be open until a test calls it (R1).
- **W3.** Old `_comments` copies or Deleted Document rows on **dev and demo** sites: not checked. Production is 0.
- **W4.** Is the ALV-391 log fix (`security_logger` raising the level) on production? My memory note from 20 Nov says "dev only". **Not checked today.** If it is not there, the "fault is logged" part of SEC-1 is true on dev and false on production.

## 4. Data shape: what must exist for these controls to be seen working

- Production has **0 slip notes, 0 `_comments` copies and 0 slip follows** (08). So any check on production after release proves nothing until the first note exists. After the dev deploy, run the OPS-11 check against a slip that really carries a note. **Add the B-1 URL to that check** on Sargam, which has `crm`.
- Version rows need track changes on for Salary Slip (ALV-487). The tests switch it on themselves.

## 5. Residual risk

| # | What remains | Label | Owner to accept | Date |
|---|---|---|---|---|
| R1 | A new door from a Frappe or app upgrade stays open until a test calls it. B-1 shows this is real, not theoretical | intentional trade-off, **reduced by the B-1 pin test** | Surbhi | **accepted 19 Dec 2026** |
| R2 | HR @mentions a System User, and Frappe e-mails them the note | acceptable simplification (01c, 02) | Surbhi | **accepted 19 Dec 2026** |
| R3 | The employee can add a comment to their own slip by API | acceptable simplification | Surbhi | **accepted 19 Dec 2026** |
| R4 | Until this ships, the first held-day note on any site is readable by its employee | **dangerous debt if a note is written first: escalate** | Surbhi | **accepted 19 Dec 2026; reduced by the clean-up patch (e4930afb), which empties every old `_comments` copy at release** |
| R5 | m-2: a note deleted by a System Manager is kept in Deleted Document | temporary debt (fix with a Deleted Document hook) or accept in writing | Surbhi | **accepted 19 Dec 2026** |
| R6 | m-1: HR's slip list does not refresh by itself | temporary debt (one-line fix) | n/a | **fixed in the review round** (re-review item 4) |

**19 Dec 2026, Surbhi's decision in chat:** "accept all five risks, keep the 8 keys, soften the hint". R1 to R5 are accepted; R5 is accepted rather than fixed with a Deleted Document hook. The 8 Frappe and ERPNext test-module keys stay. The hint now reads "Notes here are for HR. Others cannot read them from the slip." (R2 is why the old words were too strong). R6 needed no decision: m-1 was fixed in the review round.

## 6. Verdict

**Not ready. One Blocker (B-1, P1).** The fix is three hook lines and one pin test. After it, I re-read only the fix diff and the new test.
The three B-1 calls must be shown to fail before the fix and pass after it.
m-1 is a one-line fix and is worth doing in the same change. m-2 to m-5 can be fixed or accepted in writing.

**Questions (should know, not blocking):**
1. Is `crm` or `india_compliance` installed on any production site? One read-only `list-apps` per site. It changes nothing in the fix. It does tell us whether B-1 is reachable on production today.
2. Is the ALV-391 log fix on production (W4)?

## Subtract pass

I removed a planned finding on the `_scope` query cost in list hooks. It only adds a few queries to Comment and Version lists, and the budget is not at risk.
I removed a worry about Document Follow rows that already exist. 08 (b) counted 0.
I removed a long list of doors that I checked and found closed. It is now one table in §2.

---

## Round 2 (18 Dec 2026): re-review after the fix round

**Reviewed:** branch `slice/186-slip-notes-hidden` at `e260b949`, rebased on `origin/dev` `b073729d`. Fix commits
`c2c1ceb9`, `512b287c`, `e260b949`. I read the fix diff and the new tests only, as the usage rule asks.
**Where I ran things:** container `a176-bench`, site `test_site` only. The md5 sums of `hooks.py`, `slip_notes.py`,
`overrides/salary_slip.py` and the test file in the container match the worktree (the app folder is bind-mounted from it).
`test_site` has 6 apps: frappe, erpnext, hrms, alvoraa_portal, alvoraa_goals, crm. **india_compliance is in the bench but
not installed on `test_site`.** The bench has 12 apps.
**Who I tested as:** the employee login of `HR-EMP-00001` (roles: Employee, Desk User; no HR, payroll or manager role),
on their own slip `Sal Slip/HR-EMP-00001/00001`. HR and payroll logins came from the slice's own test fixture.
**Clean-up:** the probes ran in one transaction with `frappe.db.commit` disabled and were rolled back (0 marker comments left).
My temporary alias file and temporary test file were deleted. My test runs left 13 draft slips on `test_site` (see m-7).
I deleted those 13 for good, together with their follow rows. Nothing else was changed. No push, no deploy, no other container.

### The answer first

**B-1 is closed. The slice is ready from the security side.** Every other name for `get_docinfo` and `getdoc` now gives the
employee an empty timeline, on API v1 and API v2. I proved the probe can fail: with the alias keys ignored, the same calls
returned the note. Two new minors, both P3/P4, neither blocks: the pin test misses some rarer import shapes (m-6), and
one test leaves slips behind on the site (m-7).

### Per item

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | B-1 closed | **Closed** | See table below. **Verified by running it** |
| 2 | Pin test is sound | **Sound for the shape every real alias uses today; misses four rarer shapes** (m-6) | Temporary alias run, below |
| 3 | The 8 test-module keys | **Complete for these 12 apps.** Keep them. Do not switch to an `after_request` scrub | Sweep and recommendation, below |
| 4 | m-1 empty-name room | **Closed; it does not open a named slip room** | Probe and code, below |
| 5 | m-3 re-raise vs D-2 | **D-2 still holds** | Probe and tests, below |

**1 · B-1.** A marker comment was added to the employee's own slip inside the transaction. Each path was called as that
employee through `frappe.handler.execute_cmd` (v1) and `frappe.api.v2.handle_rpc_call` (v2). These are the same functions
the web requests use.

| Path | With the fix (v1 / v2) | With the alias keys ignored (break) |
|---|---|---|
| control: Frappe's `get_docinfo` called directly, no dispatcher | — | **marker returned** (so the probe can see a leak) |
| `frappe.desk.form.load.get_docinfo`, `.getdoc` | clean, 0 comments / clean | — |
| `crm.api.activities.get_docinfo` | clean, 0 / clean, 0 | **marker, 1 comment / marker, 1 comment** |
| `frappe.tests.test_form_load.get_docinfo` | clean / clean | **marker / marker** |
| `frappe.tests.test_form_load.getdoc` | clean / clean | **marker / marker** |
| `frappe.tests.test_permissions.getdoc`, `frappe.core.doctype.doctype.test_doctype.getdoc`, `frappe.desk.doctype.system_health_report.test_system_health_report.getdoc` | clean / clean | not re-run |
| `erpnext.tests.test_zform_loads.getdoc` | clean / clean | refused: the module does not import in this bench, so this URL is dead here anyway. The key is harmless |
| `india_compliance.gst_india.utils.get_docinfo`, `...utils.e_waybill.get_docinfo` | clean / clean | refused: "App india_compliance is not installed" |

*India Compliance:* **I could not call the real IC module**, because IC is not installed on `test_site`. What I did show: Frappe
looks up the override by the URL text **before** it imports anything (`handler.py` 67, `api/v2.py` 36). So the IC URL ran our
wrapper and returned a clean answer. On a site with IC installed, the lookup happens in the same order. *Inference:* the
result there is the same as for crm. To prove it, run the same probe on a throwaway site that has IC installed.

The slice's own HTTP test `test_b1_...` passes (run today, with the other 5 tests named in items 4 and 5).

**2 · The pin test.** I added a temporary file `alvoraa_portal/zz_r2_alias_probe.py` and ran only the pin test:
- `from frappe.desk.form.save import cancel` → **the test failed and named `alvoraa_portal.zz_r2_alias_probe.cancel`.** Correct.
- Four other shapes → **the test passed. It missed all four.** I confirmed each one is a real door: the name resolves to a whitelisted stock function, through `frappe.get_attr` after the override lookup:
  `from crm.api.activities import get_docinfo as x` (an alias of an alias); `import frappe.desk.form.load as L` then `y = L.getdoc`;
  `from frappe.desk.form import save as S` then `z = S.savedocs`; `w = frappe.whitelist()(L.get_communications)`.
- File deleted afterwards; `git status` clean.
None of these four shapes exists in any of the 12 bench apps today (grep and the runtime sweep below). So this is a gap
in the guard for the future, not an open door → **m-6**.

One wording fix for 03 §13: the pin test scans the apps **installed on the site** (6 on `test_site`, and the same 6 in CI per
`ci.yml` 626-645). It does not scan all 12 apps of the bench. india_compliance, helpdesk, lms, payments, telephony and
frappe_whatsapp are never scanned in CI. Its docstring says the IC aliases are part of the positive control, but only crm is asserted.

**3 · Is the list of keys complete? Yes.** I ran two sweeps over all 12 bench apps:
- **Runtime sweep:** I imported every module whose source mentions a wrapped function name (762 imported). Then I checked every module-level name by identity (`is`) against the 10 stock functions. All 10 aliases it found are keys: crm (1), india_compliance (2), frappe test modules (7). 132 imports failed, and all of them were test modules. 0 non-test modules failed.
- **Grep:** the single-line, parenthesised, alias-of-alias and module-alias import forms. It finds the same 11, plus `erpnext.tests.test_zform_loads.getdoc`, whose module does not import. Nothing aliases `cancel`, `discard`, `get_communications`, the three activity readers or `frappe.realtime.has_permission`.

**Recommendation (one paragraph).** Keep the 11 keys and the pin test. Do not replace them with one `after_request` scrub,
because the scrub is not safer. It is less safe, for four reasons. First, Frappe catches any exception from an `after_request` hook,
writes one log line and sends the response anyway (`app.py` 191-197). So a scrub that breaks **fails open**, which is the opposite of what SEC-1 needs.
Second, it runs after the response is already built, so it would have to parse and rewrite the JSON body of every request on the site.
Third, it knows only the `docinfo` shape. The activity readers return rows in `message`, and the live room is a permission call, so the
wrappers would still be needed: two mechanisms instead of one. Fourth, the 8 test-module keys cost nothing. A key for a module
that is missing or fails to import is never reached (shown above for erpnext). The real weakness is the one in m-6: the pin test, not the hook list. Separately, the fact that Frappe's
own test modules answer as whitelisted URLs on every bench is an upstream Frappe issue. Reporting it upstream is *nice to know*, not a slice item.

**4 · m-1.** In Frappe, `realtime.has_permission` with an empty name checks read access to the whole doctype only
(`realtime.py` 119-121). Our wrapper now skips the slip rule only when the name is empty (`slip_notes.py`, `has_permission`).
Probe as the employee: `""` allowed; own slip **refused** (PermissionError); `"undefined"` and `"null"` refused (DoesNotExist);
the own slip with a trailing space **refused** (PermissionError, because MariaDB matched the trailing-space name to the real slip). Why the empty name cannot reach a named room:
the socket server builds the room name from the same `docname` it sends for the check (`realtime/handlers.js` 12-18, 58-60, 144-147).
So an empty name joins `doc:Salary Slip/` or `doctype:Salary Slip`, never `doc:Salary Slip/<slip>`. Notes are pushed only to
`doc:Salary Slip/<slip>` (`realtime.py` 55-56, `get_doc_room` 163-164). The one gap is a JS falsy value (`undefined`, `null`, `0`).
That is checked as `""` but joins a room named `.../undefined` and so on. It only matters if a slip were named like that, and slip names are
`Sal Slip/<employee>/<n>`. Not a finding. Tests `test_m1_...` and `test_ac30_ac31_...` pass.

**5 · m-3 and D-2.** `hasattr(self, "__islocal")` reads the same attribute that Frappe sets at the start of `insert` and removes
just before the automatic follow (`document.py` 472, 516-518, 524-525). I ran a temporary test with a spy on `refuse_follow`:
- payroll login, auto-follow on: the refusal **fired with `__islocal` already gone**, was swallowed, the slip was saved, and no follow row was written. That is D-2 still working.
- HR in scope, auto-follow on: a follow row **was** written (I saw it before clean-up). The override does not touch the no-exception path.
- The slice's tests `test_auto_follow_never_fails_...`, `test_m3_...` and `test_ac33_ac34_...` pass. The engineer's break "always re-raise" turned the auto-follow test red (03 §13). My own first probe counted rows under the wrong slip name (Frappe renames the slip). I corrected that before drawing any conclusion.

### New findings

**m-6. The pin test misses four import shapes that are real doors.** *Minor, P3, temporary debt.* Scenario: a future app version
adds `from crm.api.activities import get_docinfo` to module `X`. The pin test stays green, and `/api/method/X.get_docinfo` returns the note to the
employee on any site with that app. None of these shapes exists today. **Fix (cheap):** in the same test, after the AST pass, import each
module whose text mentions a wrapped name. Then assert that every module-level attribute that `is` a stock wrapped function is a key. That is the runtime sweep
I ran, and it covers 3 of the 4 shapes. Also scan `frappe.get_all_apps()` instead of the site's installed apps, so a dev bench like a176 covers all 12.
CI's bench has only 6 apps, so CI can never see an alias inside india_compliance, helpdesk or lms. That stays a named residual risk (R1).
Owner: `hrms-fullstack-engineer`.

**m-7. `test_auto_follow_never_fails_...` leaves three draft slips on the site after every run.** *Minor, P4, not security.*
The test sets `name` but Frappe gives the slip a `Sal Slip/<employee>/<n>` name. The test checks `doc.name` but never deletes it.
On `test_site` I found 36 leftover drafts from earlier runs today (owners `a095.sm`, `a095.pay`, `a095.hr`), plus the 13 from my runs, which I deleted.
I left the 36 alone, because they are not mine. They make slip counts on a shared site drift. **Fix:** delete `doc.name` in `finally`.
Owner: `hrms-test-automation-engineer`.

### Not checked
- The IC alias on a site that really has IC installed (needs a throwaway site with IC).
- Production: which sites have crm or india_compliance (question 1 from round 1 is still open). The fix does not depend on the answer.
- A real socket client (the room check was run through the permission call it uses, not through socket.io).

### Residual risk, updated

| # | What remains | Label | Owner to accept | Date |
|---|---|---|---|---|
| R1 | A new alias in an app CI does not install (india_compliance, helpdesk, lms...), or in one of the m-6 shapes, stays open until someone runs the sweep | intentional trade-off; m-6 shrinks it | Surbhi | open |
| R2-R5 | as in round 1 | as in round 1 | Surbhi | open |
| R6 | m-1 | **closed** by `c2c1ceb9` | — | 18 Dec 2026 |

### Round 2 verdict

**Ready from the security side. No Blocker, no Major.** B-1 is closed, and I showed the probe can fail. m-1, m-3 and the hint are fine.
m-6 (P3) and m-7 (P4) can be fixed in the same branch before the dev push, or tracked. Neither one is a reason to hold the slice.
R1 to R5 still need Surbhi's name and a date. **The builder rule (lesson 6) still applies to round 1:** I wrote 01c. In this round I only verified fixes. I wrote no code.

### Subtract pass (round 2)
I removed a worry about the employee joining the Salary Slip list room. That room carries slip names and the saving user's
login, not note text. It is stock Frappe behaviour from before this slice, so it does not belong in this slice's review. I also removed my
first D-2 probe result (0 follow rows for HR), because it was my own probe bug, not a finding.
