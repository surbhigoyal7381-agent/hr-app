---
slice: 186-slip-notes-hidden
artifact: 05-review
author: hrms-technofunctional-reviewer
date: 2026-12-18
tier: 1 (who can see what; personal pay data)
---

# Slice 186 (ALV-708): senior architect review

**Verdict: SHIP WITH FIXES.** No note leaks by any door I traced, and nothing blocks. But three small server-side faults hurt HR (P3), and each needs one to three lines. I recommend fixing them in the same change before the push to dev. If they ship as they are, write them down with an owner. **SHIP is never permission to deploy. That is Surbhi's call.**

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden` at `2211d35ab`, base `b11d421a5`. Frappe source read from container `a176-bench` (Frappe 16.35.0; this container mounts this worktree's `alvoraa_portal`). Site `test_site`. All reads, plus one test run.

**What I ran myself:**
- `bench --site test_site run-tests --module alvoraa_portal.tests.test_slip_notes_186`: **Ran 42 tests in 35.5 s, OK** (proven). The output I kept was cut off, so I did **not** see the separate 11-test Node batch the engineer reports. That count is not checked by me.
- Three read-only Python checks on test_site (room permission as a real HR login, `get_value` with an empty name, indexes and auto-follow settings).
- I did **not** run a browser. For AC-37 and AC-39 I relied on the engineer's capture and looked at the two `fixed-*.png` screenshots.

**Incoming work.** `origin/dev` is 8 commits ahead of this branch's base (`b073729d`, `7ee584db`, `45cb539e`, `a2c55401`, `abe4b954`, `daec4684`, `206331fb`, `77cec255`). All are by the shared agent login. They touch tenant_api, nginx, joiner tests and slice 178/179/180/182 docs. **None touches a file of this slice** (proven, `git diff HEAD...origin/dev` on the four code files is empty). The branch has no merge commits. Rebase before the push.

---

## 1. Blockers

None.

## 2. Majors

None.

## 3. Minors (all P3: ship, tracked; I recommend fixing the first three now)

### m-1 · HR's Salary Slip list stops updating by itself (P3, rung 3: what the business asked)

`slip_notes.py:239-247`. The socket server checks the list room with the same endpoint and an **empty name** (`realtime/handlers.js:34`, `doctype_subscribe`, `name: name || ""`). The wrapper then asks `may_read_notes("")`. The slip lookup finds nothing, so the answer is no, and it throws.

- **State:** an HR Manager in scope opens the Salary Slip list (`list_view.js:1755`) or report view (`report_view.js:71`).
- **What happens:** the list-room join is refused. **Proven** on test_site as `a095.hrnone@example.com`: stock `True`, wrapped `PermissionError` for `name=""`; the same login's form room passes.
- **Why it is wrong:** the list room carries only `list_update` (doctype, name, modified; `document.py:1513`), never note text. So the refusal protects nothing. HR's slip list no longer refreshes by itself when another HR user saves or submits slips. Nobody specified this change, and no test covers it. AC-31 tests the form room only.
- **Smallest fix:** refuse only when a name is given: `if doctype == DOCTYPE and name and not may_read_notes(name):`. Add one test: HR, `name=""`, gets True.

### m-2 · After HR cancels a slip, the notes area and hint disappear until a reload (P3, rung 3)

`slip_notes.py:164-174` with `salary_slip_recovery.js:12-25`. Frappe's `cancel` replies without running onload (`save.py:53-69`, `send_updated_docs` only). The client then merges the reply and **deletes every key the reply does not carry** (`sync.js` `update_in_locals` → `clear_keys`), and that includes `__onload`. `after_cancel` calls `me.refresh()` with no reload (`form.js:1052-1061`). So the footer wrapper finds no flag and hides the Activity area.

- **State:** HR in scope cancels a submitted slip in Desk.
- **What happens:** the notes, the history and the hint vanish from HR's screen until they reload the page. (**Inferred** from the code. Not run in a browser.) Discard reloads the document afterwards (`form.js:1094`), so it only flickers.
- **Why it is wrong:** HR loses their own notes at the moment they most need the history (a cancellation). It fails closed, so nothing leaks. The same thing already happens to the slice 181 banner.
- **Smallest fix:** in the `cancel` and `discard` wrappers, for a Salary Slip, run onload on the document in `frappe.response.docs` (`frappe.desk.form.load.run_onload`) so the flag rides back. Or accept it in writing.

### m-3 · The follow refusal is swallowed wherever it fires, not only at the last step (P3, rung 5: no half-write)

`overrides/salary_slip.py:17-24`. The docstring says the follow is the last step of `insert`. That is true for the **creator's** auto-follow (`document.py:524-527`). But `FollowRefused` can also fire **inside** `run_post_save_methods`. Frappe's wildcard `on_update` runs `assignment_rule.apply` (`frappe/hooks.py:177`) → `assign_to.add` → `_follow_document(assignee)` (`assign_to.py:121-122`). `share.add` does the same (`share.py:85-88`).

- **State:** a tenant has an Assignment Rule on Salary Slip. Its assignee fails the rule (a payroll-only role, or the HR person whose own slip it is) and has "follow assigned documents" on.
- **What happens:** the refusal fires during `on_update`. `insert` catches it and returns the slip as saved. The rest is **skipped silently**: the remaining `on_update` hooks (including our `post_slip_notes`, the held-day note), `notify_update`, `save_version` and `on_change`. The transaction then commits.
- **Why it is wrong:** a half-finished slip, with no error. Likelihood is low: test_site has 0 Assignment Rules on Salary Slip and 0 users with follow-assigned on (proven). **Production not checked.**
- **Smallest fix:** swallow only after the insert has finished, when Frappe has already removed `__islocal`. In the `except` branch: `if hasattr(self, "__islocal"): raise`.

### m-4 · The follow digest does not re-check the rule (P3, rung 2: privacy)

`refuse_follow` checks the rule only when the follow row is saved. The daily or weekly digest (`document_follow.py:158-186`) re-checks plain **read** access only, then mails the slip's Version and Comment rows.

- **State:** HR person X follows a slip while in scope. Later X loses the HR role but keeps slip read through another role (DTC "Payroll team", tft's custom System Manager read).
- **What happens:** X keeps getting the slip's notes by e-mail.
- **Why it is wrong:** that is a door the rule is meant to close. Today the exposure is 0: there are 0 follow rows on Salary Slip on 7 of 7 sites (`08`, check b), and production e-mail is muted. Track it; no fix needed for this release. A later fix could filter the digest, or delete slip follows when a role is removed.

### m-5 · A fault in the rule hides HR's notes silently, and the log line is unproven (P3, rung 5)

AC-50 asked for an Error Log row. The build writes `access.log_refusal` instead (approved at strategy). The engineer's tests patch that call, so **whether a line is really written is not checked**. Memory ALV-391 records that security log lines were once thrown away. If `_scope` starts to fail for everyone (for example after an hrms change to `access`), every HR user sees empty Activity and nobody is told. Fix: check once on dev that a forced fault writes a line, and name who reads it (OPS-23).

## 4. Nits (P4, backlog)

- **Prototype parity.** The approved prototype draws a small "ⓘ" before the hint (`prototype-v1/index.html:74`). The build draws text only (screenshot `fixed-hr-first-load-hint.png`). Position, colour, size and wording match. By the prototype-parity rule, Surbhi says yes to the missing mark, or it is added.
- `getdoc` wrapper (`slip_notes.py:137-141`) drops Frappe's return value. For a missing document the reply changes from `{"message": []}` to `{}`, on **every** doctype. Desk ignores it (`model.js:278-285`, proven). An outside API client might not. Fix: `return stock(...)`, after the scrub.
- `test_ac56_getdoc_timing...` runs 85 `getdoc` calls on every CI run. Its 1.5 s limit cannot fail in-process. OPS-16 asked for a one-time measurement. See "What to delete".

---

## 5. Door-by-door: is every read path closed for a non-HR person?

| Door | Guard | Verdict |
|---|---|---|
| `getdoc`, `get_docinfo` (name or `doc` object), `savedocs`, `cancel`, `discard` | reply `docinfo` replaced by an allow-list copy | **closed** (proven by test, real HTTP, raw text search) |
| Other code that writes `docinfo` | grep of all apps: india_compliance only for GST doctypes, crm only for CRM doctypes | **no other door** (proven by grep) |
| `get_activity_timeline`, `get_more_email_activities`, `get_more_milestone_activities`, `get_communications` | empty reply after Frappe's own read check | **closed** (test) |
| `frappe.utils.diff.version_query`, `get_version_diff` (whitelisted) | both use `get_list` on Version, so `version_query_conditions` applies | **closed** (read; no test) |
| `/api/resource/Comment`, `/Version`, `frappe.client.get_list`, reportview, export | `comment_clause` and `version_clause` inside the existing hook functions | **closed** (test). Today only System Manager and Website Manager have Comment read (`08` d) |
| One Comment or Version by name | `comment_has_permission`, `version_has_permission` | **closed** (test, red-tested) |
| `_comments` column | cleared after each Comment or Communication save. `as_dict` never carries it (`base_document.py` as_dict, proven), so only list reads matter. The list comment count is computed from it (`qb_query.py:239-259`), so it now shows 0 | **closed going forward**; 0 old values on 7 of 7 sites |
| Live push (`docinfo_update` to the doc room, `comment.py:97`) | room join refused (`realtime.has_permission`; the socket server calls this exact endpoint, `handlers.js:15`) | **closed** (test); too broad for the list room, m-1 |
| Follow digest | follow row refused at save | **closed at save**, not at send (m-4) |
| Print | the 3 stock Salary Slip print formats (hrms `payroll/print_format/*`) hold no `_comments` or comment field (grep, 0 matches each); 0 tenant print formats (`08` e) | **closed** (proven for stock formats) |
| `/api/v2/method/...` | `handle_rpc_call` resolves overrides (`api/v2.py:36`) | **same wrappers apply** (read) |
| `assign_to.get`, `share.get_users`, `get_follow_users` | not wrapped | **open, ids only, no note text**: a stated gap in the approved strategy (`00` §4) |
| @mention e-mail (R2), employee comment by API (R3) | none | accepted residual risks (D-9) |

**Conflicts with other `override_whitelisted_methods`:** none. I parsed every `hooks.py` in the 12 bench apps (frappe, erpnext, india_compliance, crm, frappe_whatsapp, payments, lms, telephony, helpdesk, hrms, alvoraa_goals, alvoraa_portal). Only alvoraa_portal overrides these 10 methods. **Proven for this bench.** That production runs the same app set is **inferred** from `deploy/Dockerfile`. No other app overrides the Salary Slip class (grep, this bench).

**Footer wrapper on other doctypes:** it passes straight to Frappe's own `refresh` with the same `this` and arguments (`salary_slip_recovery.js:15-16`), and it is wrapped once (guard flag). It reads only `frm.doctype`, which every footer has (`footer.js:4-14`). I see no way for it to break another doctype. The one risk is upgrades: a Frappe release that renames `FormFooter.refresh` would silently undo the hide. The server still sends nothing, so it would be a cosmetic failure, not a leak.

**Performance of `getdoc`:** on other doctypes the cost is one string compare. For a slip, the engineer measured 16 queries for the employee and 21 for HR, flat at 21 and 201 slips (AC-21). I re-ran the test: it passed. Their timing was +3 ms median as HR, in-process. `Employee.user_id` has no index (proven); with about 500 employees per tenant this does not matter.

## 6. AC verification

| AC | Status | Evidence |
|---|---|---|
| 1-10 rule | met | `TestTheRule` (19 rows, red-tested); passed in my run |
| 11-13, 15, 17 | met | `TestDoors`, real HTTP, raw text search, positive control |
| 14 | met | `test_ac14_the_activity_readers` |
| 16 | partial (labelled) | uses an Employee record instead of a Leave Application |
| 18 | met for every reply in the spec | `docinfo` assignments and shared are empty. The sidebar readers stay open (ids only, accepted gap) |
| 19, 20, 22 | met | `TestCommentsCopy`. HR losing the count was accepted at Q-1 |
| 21 | met | query count equal at 21 and 201 |
| 23-29 | met | `TestLists`, `TestHooksAndWrappers` |
| 30, 31, 32 | met | `TestLiveRoom`, `TestQa186` (32 added in round 2). The list room is wrongly refused (m-1) |
| 33, 34 | met | `TestFollow`, including the `ignore_permissions` path |
| 35 | met | `08`: 0 on 7 of 7 sites |
| 36, 38, 40, 41 | met | `TestHint`, Node tests (Node batch not seen in my run) |
| 37, 39 | met by the engineer's browser capture | 12 of 12 loads, frame by frame (`03` §11). Screenshots match screens A and B, except the "ⓘ" (Nit). Not re-run by me. After a Cancel, HR loses the area (m-2) |
| 42-44 | met | `TestHrUnchanged`, `TestCommentsCopy` |
| 45, 46 | met | 46 checks the payload function, not the PDF |
| 47, 48 | met | `TestDoors` |
| 49, 50 | partial | fails closed (test). The log line is not proven to be written (m-5) |
| 51 | met | AST test |
| 52 | met | `08` |
| 53-55, 57 | not yet | release steps on dev, after her word |
| 56 | met (in-process) | `03` §3 |

## 7. NFR: the seven dimensions, before and after

| Dimension | Impact analysis said | What I found in the code | Match? |
|---|---|---|---|
| Performance | Neutral; 0 queries for the employee; about 6 for HR | +5 queries for HR on `getdoc`, 0 extra for other doctypes, flat with volume. One extra UPDATE per comment on a slip | yes |
| Security | Improves | Improves. Every note-carrying door I traced is closed, server side, failing closed. The list room is refused more widely than needed (m-1) | yes |
| Reliability | Neutral to slightly worse | Slightly worse: m-2 (HR view after Cancel) and m-3 (a refusal mid-insert is swallowed) are new failure modes. Neither loses data on the path that is configured today | **partly not**: m-3 was not foreseen |
| Scalability | Neutral | Neutral. Per request, no loops, no jobs | yes |
| Maintainability | Mixed | Mixed. 10 wrappers pinned by a signature test, a 4th class override on a core payroll doctype, and a prototype wrap on a Frappe client class. Each needs re-reading on every Frappe upgrade | yes |
| Data integrity | Improves | Neutral to improves: the `_comments` clear is in the same transaction. m-3 is the one half-write path | **partly not** (m-3) |
| Compliance / privacy | Improves | Improves. The employee, the line manager, plain System Manager and Website Manager no longer read notes. Logs carry ids only | yes |

## 8. Compliance verification

| Obligation | Mechanism in the diff | Test | Status |
|---|---|---|---|
| Limit HR notes to those who need them (DPDP s.8(5), Rule 6(1)(b)) | `may_read_notes`, 10 wrappers, 2 SQL clauses, `_comments` clear, follow refusal | `TestTheRule`, `TestDoors`, `TestLists`, `TestLiveRoom`, `TestFollow`, `TestCommentsCopy` | **discharged** for every reply the spec lists; **partial** for the digest at send time (m-4) |
| No new copy of a note (PRIV-1) | logs carry user id and slip name only; no new field or store | AC-51 AST test | **discharged** |
| Figures unchanged for the employee (PRIV-2) | no payslip code touched | AC-45, AC-46 | **discharged** (the PDF itself was not run) |
| Ship before the first note (counsel, relayed) | release timing | `08`: 0 notes today | open until the release; Surbhi's call |
| Right to a summary (s.11, C1) | none | none | open question for counsel; blocks nothing here |

## 9. What to delete

- `test_ac56_getdoc_timing_as_hr_stock_against_wrapped` (`tests/test_slip_notes_186.py:708-730`). It was a one-time measurement (OPS-16), its number is already recorded in `03`, and its 1.5 s limit cannot fail in-process. Deleting it loses nothing.
- Nothing else. Each wrapper guards a door that carries note text. The class override is the cheapest working fix for the auto-follow fault I could find, given that a `validate` cannot cancel an insert quietly. It needs m-3's one-line guard, not deletion.

## 10. What was done well

- **One rule, two shapes, one source.** `_scope` feeds both the Python check and the SQL clause, and a test proves they agree.
- **An allow-list, not a block-list, for `docinfo`.** Any key Frappe adds in a later version is dropped for a non-HR reader.
- **Break-tests that found hollow tests.** Two guards first failed no test (the one-row Comment check; the leaver check). The engineer fixed the fixtures until each guard had a test that goes red. That is lesson 1 applied.
- **The server decides, the browser only draws.** The hint wording and the flag come from the server, to HR only. The JS holds no rule and no wording.
- **The frame-by-frame browser capture**, after round 1 showed the Node stubs could not see the real event order.

## 11. Confidence

- **Proven by me:** the 42-test run; m-1 (run as a real HR login); every Frappe code path quoted above (read in 16.35); no conflicting overrides in this bench; `origin/dev` drift touches no slice file.
- **Inferred:** m-2 and m-3 (read, not run); that production runs the same app set as this bench.
- **Not checked:** a real socket session; the browser view after Cancel; whether `log_refusal` writes a line (m-5); Assignment Rules on Salary Slip on production (m-3); the 11-test Node batch in my run; a real payroll run creating slips under the class override.

**Subtract pass.** I removed a finding on the AC-49/50 test's non-200 branch: a 500 would carry the fault text, so the test can still fail. I also removed a finding on the missing `Employee.user_id` index (the measured cost is 3 ms).
