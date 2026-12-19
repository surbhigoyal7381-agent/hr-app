---
slice: 186-slip-notes-hidden
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-18
status: draft, waiting for approval (no product code written)
inputs: [01-product-brief, 01b-ux-design + prototype-v1, 01c, 02-functional-spec, 07 §1-3, 08-production-checks]
---

# Slice 186 (ALV-708): HR notes on a Salary Slip stay HR-only. Impact analysis and strategy

**Risk tier: 1** (who sees what, pay data, personal data). Build with the strong model; independent strong review; separate security check (`usage-discipline.md` §1).

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, HEAD `36543fabe`, which contains `origin/dev` `201e7e7e3` (`git merge-base --is-ancestor`, proven). Frappe source read-only in container `a176-bench`: **Frappe v16.35.0** (`git describe`, proven). I ran two throwaway read-only probes on `test_site` (below). I wrote nothing, created no test data, changed no mount, ran no migrate. The probe files I put in the container are deleted (checked). `git status` in the container's Frappe shows `frappe/core/doctype/file/file.py` modified; that was there before me and is not mine.

Labels: **proven** = read in source or run, this session. **given** = from the spec, 01c or 08, not re-run by me. **inferred** = reasoned. **not checked**.

## 1. The answer first

**Build it. Cost M. Rung: new code that extends existing hooks** (no new DocType, field, setting, job, migrate, fixture). It is bigger than the spec's 31 points suggest in one way: I found **four more doors** (section 4) than the spec lists. They use the same mechanism. Surbhi decides if they are in (Q-2).

**Three things the gate asked me to settle:**

| Item | Answer |
|---|---|
| **D-6** (`_comments`) | **Recommend (a): stop keeping the copy on Salary Slip.** One small `on_update` on Comment and Communication. Cost: HR's list view loses the comment count on Salary Slip. Needs Surbhi's yes (Q-1). Detail in section 6. |
| **AC-39** (Activity absent for the employee) | **Cheap on 16.35. About 12 lines in the existing `salary_slip_recovery.js`.** Nothing goes back to Surbhi on cost. One honest limit: "no frame, even briefly" cannot be proven from source. Only the throttled capture on the local bench proves it. Detail in section 7. |
| **One "HR in scope" function** (SEC-1) | **One new file, `alvoraa_portal/slip_notes.py`, with `may_read_notes(slip, user)`.** It uses `access.HR_ROLES` and `access.permitted_companies`. The SQL form for lists is built from the same pieces, and one test pins the two together. Detail in section 5. |

**Bad news first:**
- **Nothing here is a Frappe setting.** Frappe's timeline readers use `frappe.get_all`, which skips every permission hook (proven: `load.py` lines 139-173, and `salary_slip_history.py` quotes Frappe's own docstring). So each door needs its own guard.
- **Ten Frappe methods get wrapped through `override_whitelisted_methods`** (6 in the spec, 4 new). That is the main upgrade risk. I add one test that pins each wrapper's signature to the Frappe original, so a Frappe upgrade that changes one fails CI.
- **The guard cannot be in the slip's `onload`.** `getdoc` runs `onload` before it builds the timeline (proven: `load.py` 46 then 51).

## 2. Cross-module reach

| App | Touched? | How | Count |
|---|---|---|---|
| `alvoraa_portal` | **Yes** | NEW `slip_notes.py`; `advance_access.py` (4 existing functions get a Salary Slip branch); `hooks.py` (extend existing dicts only); `public/js/salary_slip_recovery.js`; NEW test file | 2 new files, 3 existing files |
| `hrms` | Read only | `alvoraa_hr_core/access.py`: `HR_ROLES`, `permitted_companies`, `permitted_branches`, `log_refusal`. Not edited | 0 edits |
| `frappe` | Wrapped, not edited | 10 whitelisted methods overridden from our app, 1 doc event on Document Follow | 0 edits |
| `erpnext`, `alvoraa_goals`, `alvox_compensation` | No | Grep below found no caller of any function I change | 0 |
| `alvoraa_goals` (read for precedent only) | No | `approval_lock._in_hr_scope` and `_is_leaver` are the same idea. I do not reuse them (see §5) | |

### Every caller, grepped (proven: `grep -rnE` over `alvoraa_portal alvoraa_goals hrms/hrms scripts mobile`, this worktree)

| What I change | Callers found | Where |
|---|---|---|
| `advance_access.comment_query_conditions` / `comment_has_permission` / `version_query_conditions` / `version_has_permission` (signatures unchanged) | `hooks.py` lines 792, 793, 830, 831 (1 each); tests: `test_advance_access_095.py` (uses `comment_*`), `test_advance_qa_095.py` 887-892 (patches `version_query_conditions`). **0 non-test Python callers** | counts: comment_query 4 hits, comment_has_perm 4, version_query 4, version_has_perm 2 (all hooks or tests) |
| `recovery_limit.slip_onload` (not changed; a second function is added beside it) | `hooks.py` 190; `test_recovery_limit_181.py` 291, 295, 827, 848. Line 827 reads the hook through `flat()`, so a list is fine | 7 hits |
| `doc_events["Salary Slip"]["onload"]` (string becomes a list) | Only `test_recovery_limit_181.py` 827 (uses `flat`, proven by reading it). `scripts/check_app_integrity.py` resolves handlers by name | 1 reader |
| `salary_slip_recovery.js` | `hooks.py` 146 (`doctype_js`); `test_recovery_limit_181.py` 815-819, 873, 940, 967 (Node tests with a stubbed `frm`) | 6 hits |
| `getdoc` | **0 callers in app code.** Only tests: `test_slice_100_proof.py` 211, `test_manager_release_audit.py` 117-120 (real call through `load.getdoc`, unaffected by an override because overrides only apply to the web dispatcher) | 39 text hits, all docstrings or tests |
| `get_docinfo` | 0 in app code (one docstring mention) | 1 |
| `get_activity_timeline`, `get_more_email_activities`, `get_more_milestone_activities`, `load.get_communications`, `realtime.has_permission` | **0** in app code | 0 |
| `savedocs`, `cancel`, `discard` | `day_change.py` 50-51 matches the command name in a list (an override does not change the name, so it keeps working); tests. No Python caller | 19 hits, none a caller |
| Document Follow | none in app code except a plan-erasure list in `alvoraa_org_structure/plans.py` 583 | 1 |
| Salary Slip `_comments` | No reader or writer in app code | 0 (spec G3, grep re-run: `hr_api.py` has none) |

**Overrides apply on both API versions** (proven: `handler.py` 67 and `api/v2.py` 36 call `frappe.override_whitelisted_method`). The override target must itself be `@frappe.whitelist()` (proven: `is_whitelisted(method)` at `handler.py` 83).

**HRMS domains:** payroll (the slip), attendance (the held-day note is written by `held_day.refresh_draft_slip`, which may be a machine account), loans (Employee Advance shares the four Comment/Version hook functions). Leaves, appraisals, org structure: not touched.

## 3. Persona impact

| Persona | After the slice |
|---|---|
| **CXO** | Sees notes **only if** the login also holds HR Manager or HR User. A System Manager with no HR role loses the by-API list of slip notes (D-3, already agreed). 1 such enabled user exists on alvoraa.co, 0 on the other six (08, given). |
| **HR Manager / HR User** | Same notes, same write, plus one grey hint line under the comment box. HR still gets nothing on **their own** slip (D-5) or when their Employee record is Left. Branch-limited HR sees only their branch's notes. |
| **Employee** | Same figures, same ESS Pay screen, same PDF. No Activity area, no notes, no change history, no live push, no digest e-mail, no `_comments`. |
| Line manager | No change (cannot open the slip today, inferred; the test proves it). |
| Website Manager, tenant payroll role (not HR) | Lose by-API sight of slip notes. 9 Website Managers across 7 sites. DTC "Payroll team" has 2 users, both also HR (08, given). |

## 4. Every door (final list)

D1 to D7 are 01c's. D8 to D11 are **new in this analysis, proven in Frappe source, not run**.

| # | Door | Guard | In spec? |
|---|---|---|---|
| D1 | `getdoc` (Desk form) | Wrap: call stock, then scrub `frappe.response["docinfo"]` | Yes |
| D2 | `get_docinfo` | Same scrub | Yes |
| D3 | `get_activity_timeline`, `get_more_email_activities`, `get_more_milestone_activities` | Wrap: check read, then return the empty shape | Yes |
| D4 | `_comments` on every slip read | Do not write it (D-6a) | Yes |
| D5 | `/api/resource/Comment`, `/Version`, `get_list` | Extend the 4 existing hook functions | Yes |
| D6 | Live push (`doc_subscribe`, `doc_open` rooms) | Wrap `frappe.realtime.has_permission` | Yes |
| D7 | Document Follow digest | `validate` on Document Follow | Yes |
| **D8** | **`frappe.desk.form.load.get_communications`** (whitelisted; returns the e-mails sent from the slip; checks read only) | Wrap: empty list | **New** |
| **D9, D10, D11** | **`frappe.desk.form.save.savedocs`, `cancel`, `discard`**. Each ends in `send_updated_docs` which calls `get_docinfo` and puts the full timeline in the save reply (proven: `save.py` 84-86). Reachable by anyone who may write, submit or cancel a slip: an HR person on **their own** slip (D-5), or a tenant-made role with write that is not HR | Wrap: same scrub as D1 | **New** |

**Which timeline does the Desk form really call?** (01c W4 left this open.) **Proven by grep in `a176-bench`:** the Desk form code calls `getdoc` (`model.js` 278) and `get_docinfo` (`form_sidebar.js` 265). `get_activity_timeline` appears only in `frappe/ui/src/components/ActivityTimeline/useActivityTimeline.ts`, not in `public/js`. So D1 is the live path and D3 is an API-only door in this Desk. Both stay guarded.

**Probe 1 (ran on `test_site`, read only): AC-13 is not a leak today.** `get_docinfo(doc=<dict>)` raises `AttributeError: 'dict' object has no attribute 'doctype'`. A string raises the same. A `frappe._dict` raises `AttributeError ... 'track_changes'` (proven, output seen). So sending `doc` as an object returns an error and no timeline. My wrapper decides from `doctype` and `name` only and passes `doc` through to the stock function, which errors. The test (AC-13) still pins it.

**Not covered, said plainly (inferred, not checked):** the sidebar readers `frappe.desk.form.assign_to.get` and `frappe.share.get_users` return who is assigned to or shares a slip, not note text. The doctype lists of Communication, Milestone and View Log are read-gated by their own rules, which I did not read. These are the "R1" family (a future door). D-4 says "all row types" for the timeline; these are not the timeline. Listed for Surbhi, not built.

## 5. SEC-1: the one "HR in scope" function

### The three `HR_ROLES` (and the real count)

| # | Definition | Roles | Used by |
|---|---|---|---|
| 1 | `recovery_limit.HR_ROLES` (`recovery_limit.py` 22) | HR User, HR Manager, **System Manager** | the slice-181 banner. **Not reused** |
| 2 | `access.HR_ROLES` (`access.py` 26, frozenset) | HR Manager, HR User | **The one I use** |
| 3 | `advance_access._hr_companies` (`advance_access.py` 103-107, inline test) | **HR Manager only** | Employee Advance. **Not reused**: it would refuse HR User (AC-2) |

**Count (proven, grep `^\s*_?HR_ROLES(_WIDE)?\s*=` over the three Python packages, tests excluded): 23 definitions, 14 of them include System Manager.** The spec's "two or three" is an under-count. I do not tidy the others (out of slice). Written down for Surbhi in section 13.

### The function

`alvoraa_portal/slip_notes.py`, plain Python, no abstraction:

```
may_read_notes(slip, user=None) -> bool        # slip = a name or a row with employee, company, branch
```
Order, cheapest first, **fails closed** (any missing value or any exception returns `False`, and the fault is logged with `access.log_refusal`):
1. `Administrator` returns True.
2. No role in `access.HR_ROLES` returns False. **This is the line an employee hits: no extra query.**
3. The slip has no `employee` or no `company` returns False.
4. One query: the user's own Employee records (name, status). The slip's employee is one of them returns False (D-5). They have records and none is Active returns False (leaver).
5. `company in access.permitted_companies(user)`.
6. `permitted_branches(user)` is not None and the slip's branch is not in it returns False. (A slip with an empty branch is outside a branch-limited person's scope. Stricter than Frappe's own list rule, deliberate, fail closed.)

**Why not reuse `alvoraa_goals.approval_lock._in_hr_scope` / `_is_leaver`?** Same idea, but `_in_hr_scope` holds a System Manager to their own Company permissions, while spec 02 §10 and 01c say System Manager gets `permitted_companies` (every company). Different rule, so reusing it would silently change the agreed rule. **Flag for Surbhi:** the two rules differ for a System Manager who also holds an HR role. Mine follows what she approved. If she prefers the goals rule, it is a one-line change (Q-3, low stakes: 0 such users are listed in 08).

### Doors take the SQL form from the same pieces

`slip_notes.comment_clause(user)` and `version_clause(user)` return a SQL fragment. They read the same four inputs (role result, companies, own employees, branches) and build `reference_name in (select name from tabSalary Slip where company in (...) and employee not in (...) [and branch in (...)])`. When step 2 or 4 fails the fragment is just `reference_doctype != 'Salary Slip'`: no subselect, no cost. All values go through `frappe.db.escape` (the pattern already in `advance_access.py`). **One test runs both forms over the same user and slip table and demands equal answers.** I accept two shapes of one rule because SQL cannot call Python per row.

## 6. D-6: `_comments`. Recommendation: (a) stop keeping it

| | (a) Do not keep the copy on Salary Slip | (b) Blank it on every read path |
|---|---|---|
| Code | One function on Comment `on_update` and Communication `on_update` (about 6 lines + 2 hook lines) | Wrap `getdoc`, `frappe.client.get`, `get_value`, `get_list`, reportview `get`, export, API v1 read and API v2 read. **No hook point exists for list reads** (proven: `DatabaseQuery` has none; `_comments` is a built-in column, not a DocField, so no permlevel can hide it) |
| Write path | **One** | n/a |
| Read paths to keep guarded | **0** | 7+, and every future Frappe route |
| Deleted Document copy (W3) | Empty from now on | Still holds the note |
| Old values | Stay unless cleared. **Production count is 0 on 7 of 7 sites** (08, given). Dev/local count: not checked | Covered |
| Extra cost per Salary Slip comment | 1 `UPDATE` (only for Salary Slip rows; other doctypes pay one string compare) | per read, per row |
| What HR loses | **The comment count in the slip list view** | Nothing |
| Fail mode | If the clear fails, the whole save rolls back (same transaction, same kind of write Frappe just did). Fails closed | A missed path leaks |

**Order proven (spec O-3 settled).** `Document.run_method` runs the controller method first and the `doc_events` hooks after it (`document.py` 1651-1661: `compose(f, *hooks)`; `runner` calls `fn` then each hook). Frappe writes `_comments` in the controller `on_update` (`comment.py` 76; `communication.py` 245). So our hook runs **after** it and the final value is empty. `update_comment_in_doc` skips non-`Comment` types and empty content, so the hook is needed only for those two writers (grep `update_comment_in_doc|update_comments_in_parent` in Frappe: 4 call sites, proven).

**The clear:** `frappe.db.set_value("Salary Slip", name, "_comments", None, update_modified=False)`. This is a user-reachable `db.set_value`, which `data-doors.md` says must be listed and justified: there is no ORM path (Frappe itself writes this column with raw SQL, `comment.py` 185-200), and it writes a column the user never edits. Listed in the bypass inventory (section 10).

**Also:** `on_trash` of a Comment rewrites `_comments` as `"[]"`. That holds no text. Fine.

**Decision needed (Q-1):** HR's slip list loses the comment-count badge. No HR screen of ours reads it (grep, `_comments` in app code: 0). AC-20 says Surbhi must have accepted this. If she says no, (b) is a much larger slice (about 8 wrappers and a list-read hole I cannot close). I would not do (b).

## 7. AC-39: "Activity area absent for the employee"

**Verdict: cheap. Stays "absent". Nothing returns to Surbhi on cost.** All from Frappe 16.35 source in `a176-bench` (proven reading, **not run in a browser**):

- The Activity block, comment box and timeline all live inside `frm.footer.parent` (`footer.js` 9-18, 77; `form.js` 127-130).
- `Footer.refresh()` runs on the form's `render_complete` event and calls `removeClass("hide")` (`footer.js` 69-76). `render_complete` fires at `form.js` 648, after the doctype script's `refresh` event at 630.
- The footer is built **after** the doctype script's `setup` event (`form.js` 118 then 127), so a `render_complete` handler added in `setup` would run **before** the footer's own and be undone. So the hook goes in `refresh`, as a namespaced handler: `$(frm.wrapper).off("render_complete.alvoraa186").on("render_complete.alvoraa186", ...)`. It is registered later than the footer's own, so it runs after it (jQuery runs handlers in order).
- The handler: if `frm.doc.__onload.alvoraa_slip_notes` is absent, `frm.footer.parent.addClass("hide")`. If present, show the hint once under `.comment-box` with `.text()`. Missing flag means hidden (AC-40). Guard `if (!frm.footer) return` (also keeps the existing Node tests with a stubbed `frm` passing unchanged; AC-41).
- Size: about 12 lines in the existing file. **No new file, no Frappe edit, no `bench build`.**

**The one limit.** The footer element exists, visible, with an empty comment box from the moment the form is built. I cannot show from source that no frame draws before our handler hides it. So I also hide it at the start of `refresh` (before `render_complete`) and rely on both running in the same task. **AC-39's throttled screen capture is the only proof.** If the capture shows a frame, I stop and come back to Surbhi with the fallback (heading plus "Nothing to show here."). I will not take the fallback silently.

**The server decides, the browser draws** (SEC-8). The hint wording is sent in `__onload` only to people who pass `may_read_notes`. The JS file holds no wording and no role rule. A test reads the file text for "visible to HR only" (AC-38, OPS-25).

## 8. Proposed approach, file by file (cost ladder)

**Rung: new code (extends existing hooks).** Rejected, cheaper rungs:
- **Already there:** no. Nothing in Frappe hides one Comment from a person who can read the slip (proven: `get_all` skips hooks).
- **Configuration (DocPerm, Role Permission, User Permission, Property Setter, Custom Field):** no. DocPerm is per doctype, not per row. A Property Setter cannot hide a column or a timeline. `hide_toolbar` would also hide it from HR.
- **Customisation (hook alone):** the Comment and Version hooks cover only `/api/resource` lists. Every timeline reader skips them. So wrappers are required.
- A new DocType, new app, new field, new setting, queue, cache, patch: **not needed**.

| File | Change | Mechanism | Hot file? |
|---|---|---|---|
| NEW `alvoraa_portal/alvoraa_portal/slip_notes.py` (about 180 lines) | `may_read_notes`; `comment_clause`, `version_clause`; scrub helper; 10 thin wrappers; `slip_onload` (the flag + hint); `clear_comments_copy` (D-6a); `refuse_follow` | extend | no |
| `alvoraa_portal/advance_access.py` | The four existing functions add a Salary Slip branch. Names, signatures and the Advance branch unchanged | extend | no |
| `alvoraa_portal/hooks.py` | `override_whitelisted_methods`: +10 entries. `doc_events["Salary Slip"]["onload"]`: string becomes a 2-item list. `doc_events["Comment"]`: +`on_update`. `doc_events["Communication"]`: +`on_update`. `doc_events["Document Follow"]`: NEW key `validate`. `permission_query_conditions` and `has_permission`: **no change** | extend, existing dicts only, one entry per line, at the end, with a comment | **yes** (rules of `parallel-work.md` §6) |
| `public/js/salary_slip_recovery.js` | The 12 lines of section 7 | extend | no |
| NEW `tests/test_slip_notes_186.py` | See section 11 | | no |

**The wrappers (shape).** Each is `@frappe.whitelist()` with the **same signature and type hints as the Frappe original** (Frappe 16 validates argument types from hints). Doors that return a document: call stock, then if `doctype == "Salary Slip"` and not `may_read_notes(name)`, replace `frappe.response["docinfo"]` with an **allow-list** copy: keep `doctype`, `name`, `attachments`, `permissions`, `tags`, `is_document_followed` (false); every timeline key becomes an empty list; `user_info` becomes `{}`. Unknown future keys are dropped (fail closed). Doors that return a list or a timeline return the empty shape from the stock source (`activity.py` 98-123). `realtime.has_permission` calls stock first (so a bad read still errors the same way), then raises `PermissionError` for a Salary Slip the rule refuses. It keeps `allow_guest=True` like the original.

**Employee Advance:** `comment_has_permission` and the three others keep every existing branch. I add one `if reference_doctype == "Salary Slip"` branch before the Advance one. The Advance behaviour is proven unchanged by `test_advance_access_095` and `test_advance_qa_095` passing with no edit.

**Changes to the spec I propose** (the analyst edits 02 after approval; I change no spec file):
1. **AC-50:** log with the existing `access.log_refusal` (structured security log, user id and slip name only) instead of an Error Log row. It avoids a second copy of the `ignore_permissions` Error Log insert (`recovery_limit.py` 69, the only one in the repo, proven by grep) and keeps the slip's request form out of any store. Same observability: one greppable line per fault.
2. D8 to D11 added to US-2 (4 wrappers, 4 ACs) if Q-2 is yes.

## 9. Seven non-functional dimensions (against the plan; re-assessed against real code at step 5)

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Neutral** (cost on HR, none for the employee) | The employee path adds **0 queries** (role check fails first). HR path: about 3 small queries per wrapped call (own Employee records, companies, one slip row). `getdoc` as HR calls the rule twice (the onload flag and the wrapper): about 6 queries. Constant, no loop. List hooks: one `IN` subselect only for System Manager or Website Manager who pass the rule; otherwise a plain string. +1 `UPDATE` per slip comment. **No cache added.** Measure `getdoc` before and after (AC-56). Not measured by me. |
| Security | **Improves** | Closes the 7 spec doors, 4 more, the by-API list for System Manager and Website Manager. All server side. Fails closed. Guard added to five dicts, no `ignore_permissions` literal in the new file. |
| Reliability | **Neutral to slightly degrades** | New code sits on every Desk form load of every doctype (wrapper compares `doctype` first, one string test). A bug here breaks Desk for all. Mitigations: wrappers touch other doctypes by one comparison; a test per wrapper for a non-slip doctype (AC-16); fault returns "no" and logs; the held-day note still posts (AC-43). |
| Scalability | **Neutral** | Cost per request, not per headcount. AC-21: same query count at 20 and 200 slips. No job, no queue. |
| Maintainability | **Mixed** | Improves: one rule, one file, one test file, pinned. Degrades: 10 wrappers of Frappe signatures. **Mitigation: a signature-pin test** (`inspect.signature` of each wrapper equals the original). A Frappe upgrade that changes one fails CI before deploy. |
| Data integrity | **Improves** | No stored change except stopping the `_comments` copy (D-6a). Notes and Version rows are untouched and stay the record. One possible stale case: old `_comments` values on dev or local (production 0, given). |
| Compliance / privacy | **Improves** | Removes the exposure that counsel (1 Nov, relayed, not in writing) would call a breach. No new copy of any note. No new log content: user id and slip name only. Ship before DTC's first payroll or Grace's held days (OPS-22). |

## 10. How each SEC, PRIV and OPS item is met

| Item | How | Test (fail first) |
|---|---|---|
| SEC-1 | `slip_notes.may_read_notes` (section 5) | table over all rows of 02 §9; break it to return True and see the employee rows fail |
| SEC-2 | Wrappers D1 to D3 (+D8 to D11 if Q-2) | real HTTP as the employee on a slip with a real held-day note and a real Version row; raw body search; AC-11 to AC-18 |
| SEC-3 | D-6(a) hook (section 6) | AC-19 to AC-22, including "empty after the whole save" |
| SEC-4 | The four existing functions, one function per key, no second hook entry | AC-23 to AC-29, plus the AST single-key test |
| SEC-5 | Wrapper on `realtime.has_permission` | AC-30 to AC-32 (HTTP call to the method). A real socket test is **not run** (spec) |
| SEC-6 | `validate` on Document Follow. **Proven in source:** `ignore_permissions` does not skip `validate` (`document.py` 1407 skips only on `flags.ignore_validate`) | AC-33 to AC-35 (spec O-2 settled by reading; the test still has to show it) |
| SEC-7 | Fixture: held-day note written by `post_slip_notes`, one typed note, one Version row from an after-submit edit with `track_changes` on, one assignment, one share | every AC is shown red on the unguarded code before the guard exists. **Commit the tests first, run red, then build** |
| SEC-8 | `slip_onload` flag + JS (section 7) | AC-36 to AC-41 |
| PRIV-1 | No new store. New log calls carry user id, slip name, rule only | grep test (AC-51) |
| PRIV-2 | Figures, ESS Pay, PDF untouched | AC-45, AC-46 |
| OPS-1, 10, 12, 13 | Same as SEC-2 and SEC-7: raw reply, fail first, positive control | |
| OPS-2, 15 | D-6(a); query-count test at 20 and 200 slips | AC-21 |
| OPS-3, 14 | Existing hook keys reused. AST test: one value per key in the four dicts, `doc_events["Comment"]["validate"]` still `grooming.refuse_side_record`. **Note:** `check_app_integrity.py` has no duplicate-key check (proven by 07) | AC-27 |
| OPS-4 | No clearing patch | |
| OPS-7, 8, 25 | Hint from the server for HR only, on every status, never in the JS file | AC-36, AC-38 |
| OPS-9 | JS hiding is cosmetic; the server scrub is the control | |
| OPS-11, 16 to 22 | Release steps for Surbhi: read-back on dev as an employee, timing, image tag, restart then `clear-cache`, rollback tag, ship before first payroll | not run by me |
| OPS-24 | Wrappers and rule never raise for HR; fail closed; other doctypes unaffected | AC-49, AC-50 |

**Bypass inventory (`data-doors.md`: "list it, count it, say why no ORM path works"):** `slip_notes.py` will have **0** literal `ignore_permissions`. It will call `frappe.get_all("Employee", ...)` once (the user's own records, to produce a yes or no, never returned to the caller) and `frappe.get_all("Company")` through `access.permitted_companies` (existing). It will call `frappe.db.set_value(..., "_comments", ...)` once (section 6). The CI ceiling in `test_portal_security_010` counts only the literal `ignore_permissions` in listed files, so it is unaffected. `get_all` is used because the rule must read records the asker may not be allowed to read (an employee's own Employee row is the point). I will record the final counts in 03.

**The DevOps view on this strategy (§4 of 07) is the DevOps engineer's to add.** I disagree with nothing in §1 to §3 except: 07 OPS-4 says "hide on read, no patch". With D-6(a) there is no read hiding for `_comments`; old values are covered only by the 0-count. If dev or local holds old values, a one-time clear is a data step that needs Surbhi's word.

## 11. Test plan

One new file, `tests/test_slip_notes_186.py`. Real HTTP for doors, a table for the rule, an AST test for hooks.
1. **Fixture** built the real way (see SEC-7). **Commit the tests, run them red, record which fail and why, then build.**
2. Rule table (AC-1 to AC-10). Equality test between the Python and SQL forms.
3. Doors D1 to D11 as the employee: raw body does not contain the note, the Version `data`, the e-mail, the assignment or the share. Same calls as HR: all present (positive control, AC-15, AC-17).
4. Other doctypes unchanged: a Leave Application comment still returned (AC-16); a ToDo comment still listed by a Website Manager (AC-29).
5. Hooks: single value per key; `grooming.refuse_side_record` still first on `validate`; `onload` list contains both functions; wrapper signatures equal the originals.
6. Machine account re-save posts the held-day note (AC-43). HR types a note (AC-42). Branch-limited HR reads an in-branch note (AC-44).
7. Query count at 20 and 200 slips (AC-21). Log content grep (AC-51).
8. JS in Node: flag present draws the hint once on status 0, 1 and 2; flag absent hides; the 181 Node tests pass unchanged.
9. **Break-test each test** after committing: undo that guard, see that exact test fail for the right reason, restore.
10. Existing suites run unchanged: `test_advance_access_095`, `test_advance_qa_095`, `test_recovery_limit_181`, `test_salary_slip_history_487`, `test_portal_security_010`, the held-day tests. One at a time, own test site. I have **not** run them in this step.

## 12. Parallel-work check

- **Work board** (`/Users/mac/hr-app/.claude/work-in-progress.md`, read): newest rows are 8 Dec or older. **No row claims** `advance_access.py`, `recovery_limit.py`, `salary_slip_recovery.js`, `payroll_slip.py` or `hooks.py` today. The board is stale, so this is not proof.
- **Incoming:** `git fetch origin dev`, then `git log HEAD..origin/dev`: **0 commits** (proven). HEAD already contains `origin/dev` `201e7e7e3`.
- **Other branches** (proven: `git diff --name-only origin/dev...<branch>` on the 25 most recently committed local branches, for the 5 files): **none changes any of them**, apart from `backup/176-before-footer` (13 Dec, a backup, touches `advance_access.py`). Branches older than that were not all checked. `slice/181-deduction-limit` (which `a176-bench` mounts) shows no diff against `origin/dev`: it is already in.
- **Hot files:** only `hooks.py`. Plan: add my entries at the end of each existing dict, one per line, each with a one-line comment. Never rewrite a block. Rebase on `origin/dev` before each commit and before any push. If a conflict appears, keep both sides' entries and rerun the hooks test.
- **Benches:** I need my own test stack (the shared bench mounts stale main). `a176-bench` is someone else's (mounts the 181 worktree) and I must not use it for the build. I will ask before starting a stack; I have not started one.
- **Merge order if another slice lands on the Salary Slip `onload` string first:** then it is already a list; I append.
- **Ask the user** whether any other developer is in `hooks.py` or `advance_access.py` (Q-4).

## 13. Questions for Surbhi (smallest set)

| # | Question | My default |
|---|---|---|
| **Q-1** | **D-6.** HR's slip list loses its comment count (notes stay in Activity). OK? | Yes, recommend (a). If no, tell me: the alternative is far bigger and leaves holes |
| **Q-2** | **Four new doors** (e-mails list on the slip; the Save, Submit and Cancel replies that carry the timeline to anyone who can write a slip, an HR person on their own slip included). In or out? | **In.** Same mechanism and rule, about +1 point |
| Q-3 | System Manager who also holds an HR role: every company (what you approved) or only their own Company permissions (what the goals app does)? | Every company, as approved. 0 such users listed in 08 |
| Q-4 | Is anyone else working in `hooks.py` or `advance_access.py` today? | I assume no |
| Q-5 | If the dev site holds old `_comments` values, may I clear them there? (A data step on dev; production count is 0.) | Ask only if the count is not 0. Not before |

**Nothing returns to her on AC-39.** D-8 is answered (08). The build still waits for: approval of this strategy, the answers to Q-1 and Q-2, and the DevOps view in 07 §4.

## 14. Architecture (what is new, what changed, where each guard sits)

```mermaid
flowchart TD
  subgraph CLIENTS[Who asks]
    EMP[Employee, own slip]
    HR[HR in scope]
    SMWM[System Manager or Website Manager, no HR role]
    SOCK[Socket server for live rooms]
    MAIL[Document Follow digest job]
  end

  subgraph WRAP[NEW: override_whitelisted_methods, 10 thin wrappers in slip_notes.py]
    G1[getdoc, get_docinfo, savedocs, cancel, discard<br/>call stock, then scrub frappe.response docinfo]
    G2[get_activity_timeline, get_more_email_activities,<br/>get_more_milestone_activities, get_communications<br/>check read, then empty shape]
    G3[frappe.realtime.has_permission<br/>call stock, then refuse Salary Slip room]
  end

  RULE{{NEW: slip_notes.may_read_notes<br/>uses access.HR_ROLES, permitted_companies, permitted_branches<br/>fails closed, logs with access.log_refusal}}

  subgraph STOCK[Frappe 16.35, not edited]
    LOAD[load.py getdoc / get_docinfo<br/>frappe.get_all skips all hooks]
    ACT[activity.py timeline readers]
    RT[realtime.py has_permission]
    CMT[Comment and Communication on_update<br/>writes _comments column]
    FOL[Document Follow save]
    LIST[/api/resource Comment, Version/]
  end

  subgraph HOOKS[hooks.py, existing dicts only]
    H1[CHANGED: advance_access comment_* and version_*<br/>query condition and has_permission<br/>one function per key, Salary Slip branch added]
    H2[NEW doc_events Comment and Communication on_update<br/>clear _comments for Salary Slip]
    H3[NEW doc_events Document Follow validate<br/>refuse follow]
    H4[CHANGED doc_events Salary Slip onload<br/>string becomes list, adds alvoraa_slip_notes flag + hint]
  end

  JS[CHANGED salary_slip_recovery.js<br/>cosmetic only: hide Activity unless flag; draw hint]

  EMP --> G1 --> LOAD
  EMP --> G2 --> ACT
  HR --> G1
  SOCK --> G3 --> RT
  G1 --> RULE
  G2 --> RULE
  G3 --> RULE
  SMWM --> LIST --> H1 --> RULE
  EMP --> LIST
  CMT --> H2 --> COL[(_comments column<br/>stays empty for Salary Slip)]
  MAIL --> FOL --> H3 --> RULE
  LOAD --> H4 --> RULE
  H4 -->|flag only for HR in scope| JS
```

**Where each guard sits (one line each):**

| Surface | Guard |
|---|---|
| getdoc, get_docinfo, savedocs, cancel, discard | G1 wrapper scrubs `frappe.response["docinfo"]` after the stock call |
| Activity timeline (+ more emails, more milestones), get_communications | G2 wrapper, after the read check, returns the empty shape |
| Activity timeline in the browser | JS hides it unless the server flag is present (cosmetic) |
| Realtime rooms (`doc_subscribe`, `doc_open`) | G3 wrapper refuses the Salary Slip room |
| Follow digest | `validate` on Document Follow refuses the row |
| `/api/resource/Comment`, `/Version` lists and one-row reads | the four existing hook functions |
| `_comments` column | never written for Salary Slip (Comment and Communication `on_update`) |

## 15. Risks and trade-offs

| Risk | Label | Mitigation |
|---|---|---|
| A wrapper bug breaks the Desk form for every doctype | inferred | Compare `doctype` first; tests on other doctypes; signature pin |
| Frappe upgrade changes a wrapped method | inferred | Signature-pin test fails in CI before deploy; wrappers are small |
| A future Frappe door (R1) | accepted trade-off (01c R1) | Fail-first tests only catch the doors they call |
| `override_whitelisted_methods` takes the last app's value if two apps override one name | inferred | `alvoraa_portal` is the only app that sets `override_whitelisted_methods` in this repo (proven: grep of the three `hooks.py`; the `hrms` one is commented out). In `a176-bench`, no app's `hooks.py` names `desk.form.load/save/activity` or `realtime.has_permission` (proven, grep returned nothing) |
| An employee with the slip open before deploy keeps their live room until reconnect | inferred | The restart at deploy drops sockets. Note it for Surbhi |
| An HR person who followed a slip and later loses the role keeps the digest | inferred | Residual, tiny; 0 follow rows today |
| @mention (R2), employee comment by API (R3) | accepted (D-9) | unchanged |
| Hint says "HR only" while Administrator and System Manager with an HR role also read | accepted (01b) | unchanged |

## 16. Subtract pass

Removed from my first draft:
- A **per-request cache** of the rule (not measured, not needed; `getdoc` as HR runs the rule twice).
- A **shared base class or decorator factory** for the wrappers (10 explicit wrappers read plainer and keep each Frappe signature visible; a factory would hide the signatures the pin test checks).
- A **clearing patch** for old `_comments` (production count is 0).
- A **separate Error Log writer**; I reuse `access.log_refusal`.
- **A reuse of `recovery_limit.slip_onload`**: its role set includes System Manager and its early returns would gate the flag.
- **A tidy of the 23 `HR_ROLES`** (out of slice).
- **A scanner** for comment leaks on all doctypes (07 said no).

Kept: all 11 doors, because each carries the note, the change history or the e-mail to someone who must not have it.

## 17. Definition of "done" for this strategy gate

- [ ] Surbhi answers Q-1 and Q-2 (Q-3 to Q-5 have defaults).
- [ ] DevOps adds §4 to `07-devops-inputs.md`.
- [ ] The analyst updates AC-50 and adds D8 to D11 (if Q-2 yes).
- [ ] I ask for a test stack, create it, commit the failing tests first, then build.

**Not done by me:** no product code, no commit, no push, no deploy command, no bench migrate, no change to `a176-bench` mounts.

## Strategy gate (18 Dec 2026)
Her answer: "approve, yes to Q-1, Q-2 and Q-3".
- Approach approved for the **local build only**. Not deploy.
- **Q-1:** yes. D-6(a): `_comments` is not kept on Salary Slip; HR loses the list comment-count badge.
- **Q-2:** yes. The four extra doors (get_communications; savedocs, cancel, discard) are in. 10 wrapped methods.
- **Q-3:** yes. A System Manager who also holds an HR role gets every company, as approved in the spec.
- Q-4 and Q-5 keep their defaults. DevOps OPS-26 to OPS-29 are release rules for the deploy step.
