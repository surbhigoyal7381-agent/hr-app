---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635 (SEC-9 also ALV-636)
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-09
tier: 1 (who may approve a day that moves pay; personal files collected; a bulk decision path)
status: STOPS HERE for Surbhi's approval. No code written. No commit, push, deploy, docker cp, migrate, build or clear-cache.
read_from: worktree /Users/mac/hr-app/.claude/worktrees/103-proof-setting, branch slice/103-proof-setting, HEAD e17a8dd0 (on top of origin/dev 4f6e4b67; `git merge-base --is-ancestor origin/dev HEAD` = yes, fetched today). Frappe source read read-only in container hrlocal-bench (frappe v16.33.1). Nothing run against any site.
labels: proven = I read the line named. inferred = drawn from what I read, basis given. not checked = I did not look.
---

# 103 · Impact analysis and strategy

## Bad news first

1. **Seven things the spec does not say, found by reading the code.** Each needs your word or a one-line decision (section 9). The two that can hurt a real person:
   - **A held-day "replacement" request would become impossible to approve.** When an employee says "the time my manager filed is wrong" (`punch_fix.confirm` → `_replacement`, `punch_fix.py:1635`), the employee's own request is created with no file and no screen to attach one. With the held switch ON by default, the stamp rule would mark it "needs proof", and HR could then only decline it. I recommend exempting it (the code already sets `frappe.flags.punch_fix_replaces` around that insert).
   - **The file block on the form speaks about bills.** `evPaint` prints "Photo of the bill · required", "Take a photo of the bill", "Bill attached", "No bill? Ask HR to file this claim..." whenever `required` is true (`portal.js:13568-13640`). The day-fix form cannot just flip `required: true`; the block needs its own "Proof" words.
2. **Default ON is the release.** Every company on every tenant (DTC about 495 staff included) starts asking for proof the day this lands, and the six-month clean-up is OFF (`expense_evidence.py:206`). Already your decision (D-1, D-3); the retention question (OQ-1) blocks the push to `main`, not the build.
3. **The spec asks for "one query" for the proof state on the Approvals page. I can only do three, constant.** One for the file list, one for "has this caller opened it", one for verifier names (only when any row is verified). Same count for 5 rows or 100. Section 6.
4. **Nothing measured.** I did not time `decide()`. The 20-row, 10-second figure for bulk approve is still DevOps' assumption (OPS-16, AC-74). It is a build-time gate, with a lower cap as the fallback (not a queue).

## 0 · Parallel-work check (read `.claude/context/parallel-work.md` steps)

| Item | Finding |
|---|---|
| Base | HEAD e17a8dd0 on origin/dev 4f6e4b67. Incoming since the spec: only commit e17a8dd0 (Surbhi's two answers, in `02-functional-spec.md`: row wording "No proof attached (not required for this request)." and the monthly limit code is not changed). I did not touch that file. |
| Already on origin/dev | 099 Approvals page (`0eb733d5`, `4b29ba7a`) and the attendance export (`slice/attendance-export` is an ancestor of origin/dev). Proven with `git merge-base --is-ancestor`. Part B builds on 099 as the brief said. |
| Live worktrees in my files | `slice/102-held-filter` (80d89abb, not merged): 54 lines in `attendance_correction.py`, 38 in `portal.js`, 1 in `hi.csv`. Overlaps me in two hot files. It changes the team-days and export area, which I do not touch; but the same files are open. Plan: I rebase on origin/dev before every commit; I edit `attendance_correction.py` in 4 small places only (section 7) and put all new logic in a new file. If 102 lands first I rebase and re-run both test files. |
| Work board | `/Users/mac/hr-app/.claude/work-in-progress.md` has no row for 103 or 102. Listed rows touching my files: `095-loans` (hooks.py list ends, hr_api.py). `[ASK]` I will add a 103 row before building. |
| Hot files I will edit | `hooks.py` (3 list entries on the Attendance Request block), `portal.js`, `attendance_correction.py`, `punch_fix.py`, `held_day.py`, `expense_evidence.py`. |
| Bench | Local bench `hrlocal-bench` is up. Not touched. The build uses its own stack as the memory note requires (the shared bench mounts a stale main). |

## 1 · Rung of the ladder

**Rung 4 (new code) plus rung 3 (Custom Fields), no rung 5.** Rejected cheaper rungs:
- *Already there / configuration:* Frappe HR Attendance Request has 16 fields, none for proof (read in the spec's gap analysis; `attendance_request.json`). No HR Settings key makes a file mandatory.
- *Customisation only (Client Script, Server Script):* a Client Script is a screen, not a rule (the bill rule's own docstring, `expense_evidence.py:576-630`); a Server Script cannot be pinned by a test in git.
- *New DocType:* nothing here is a new business thing. Six Custom Fields (2 Company, 4 Attendance Request).
- One new Python file, `attendance_proof.py`, **not** a new Frappe module or app: it keeps about 250 new lines out of the 2,781-line hot file `attendance_correction.py` that 102 is editing. `held_team.py` and `attendance_doors.py` are the precedents for one-concern files.

## 2 · Cross-module reach

| App | Touched | How |
|---|---|---|
| `alvoraa_portal` | Yes, all of it | Files in section 7 |
| `hrms` (vendored, `hrms/hrms/...`) | **No edit.** Attendance Request stays stock; fields are Custom Fields. `access.py` (`refuse`, `permitted_companies`, `refuse_own_decision`) is called, not changed | proven: `hrms/hrms/alvoraa_hr_core/access.py:96,109,238` read |
| `erpnext` | Company gets 2 Custom Fields. Not edited | |
| `alvoraa_goals` | **Not touched.** Greps for every changed name over `alvoraa_goals` returned no hit (the grep ran over `alvoraa_portal`, `hrms/hrms/alvoraa_hr_core` and `alvoraa_goals`) | proven |
| `alvox_compensation` | Not in this checkout (no such folder at the repo root: `ls` of the worktree). Not checked further | not checked |
| `frappe` | Not edited. Read: `Document.insert` order (`document.py:438-513`), `set_user_and_timestamp` (797-818), `db_set` (1515-1575), column definition for Check (`database/schema.py:211-256`) | proven |

HRMS domains: attendance (the request and the corrected day); payroll (a held day's pay is released on approval; refusing approval never cuts pay: Held is not a pay cut). Not touched: leave, appraisals, goals, compensation, org structure data.

## 3 · Every caller, grepped (counts from this worktree, today)

Grep scope: `alvoraa_portal`, `hrms/hrms/alvoraa_hr_core`, `alvoraa_goals`; `.py .js .html`; node_modules excluded.

| Function / name | Non-test callers (file:line) | Test files that name it | What I change in it |
|---|---|---|---|
| `attendance_correction.raise_correction` | **3**: `portal.js:7774` (day-fix form); `next-time.js:685` (via `RAISE`, line 36; the discarded `/hrms-employee-next` page); `attendance_correction.py:2673` (`raise_for_report`, own-name path) | 11 | Refuse before `reserve` when proof needed and no `file_id`. No signature change. |
| `punch_fix.send` | **1**: `portal.js:6920` (`pfApi("send")`) | 9 (the regex also catches other `.send` names; approximate) | Add `file_id=None` (last, optional): `reserve` before insert, `attach` after. A new optional argument is not a breaking change for the one caller. |
| `attendance_correction.decide` | Python: **0** (only its own sentinel strings and comments). JS: **2**: `portal.js:8268` (Approvals row), `next-inbox.js:65` (discarded page) | 33 | Part B only: move its gate block into one helper (section 5.3). Signature and behaviour unchanged. |
| `expense_evidence.open_evidence` | Python: **0**. JS: **1**: `portal.js:13860` (`evOpen`, reached from `data-evopen`) | 1 | Add the company/branch scope test for Attendance Request. |
| `held_day.guard_company_settings` | **1**: `hooks.py:533` (Company validate). (`payslip_sharing` and `advance_loans` have their own functions of the same name; I do not touch them) | 1 | New-company baseline fix. |
| `held_day.COMPANY_SETTINGS` | **2 lines**, both in `held_day.py` (28, 119) | via the guard test | Add two names. |
| Attendance Request `doc_events` (`hooks.py:259-300`) | the block itself; the stock class override `overrides/attendance_request.py` (does not touch these events) | `test_punch_fix_087.py` pins the override | Add to `before_insert`, `validate`, `before_submit` lists (one line each). |
| `attendance_correction.to_review` (Approvals row builder) | Python: **0** (`inbox_api.py:96` is a comment). JS: **2**: `portal.js:7926` (old attendance page), `portal.js:8042` (`apLoad`) | 16 | Add a `proof` object per row. Existing keys unchanged. |
| `attendance_correction._shape` | **10**: `attendance_correction.py` 1230, 1243, 1315, 1374 (`withdraw`, employee), 2097, 2264, 2277, 2781; `punch_fix.py` 813, 1588, 1614 | many | Drop the proof fields from what it returns (PRIV-3: `withdraw` returns `_shape(...)` to the employee). |
| `attendance_correction.request_fields` | **4** (1225, 1238, 2090, and its own def) | many | **Not changed.** Adding verifier fields here would put them in `my_requests` (employee). They are read only inside `to_review`. |
| Code that inserts an Attendance Request | **5**: `attendance_correction.py:1298` (own), `:2755` (for someone), `punch_fix.py:801` (own held), `:1635` (own replacement), `hr_api.py:3060` (`submit_attendance_request`, own, `ignore_permissions=True`) | | The stamp hook covers all five (it sits on the document). Two of them need a decision (section 9). |
| `hr_api.submit_attendance_request` | **0** non-test callers (only tests). Old endpoint, still whitelisted | 4 | None. The stamp rule applies to it like any own insert. |

## 4 · Personas

| Persona | What changes |
|---|---|
| **Employee** | Where the company box is ticked (every company on release), must attach proof to a fix they raise for themselves: day-fix form and (new) held-day panel. Told what to attach, what not to, who sees it, and "ask your manager to raise it". Does not see who verified (PRIV-3). |
| **Line manager** | Sees "Proof attached · View", may mark an ordinary fix of a direct report verified. Never a held day (HR only, `not_yours_yet`). Raising for a report: no proof asked. |
| **HR Manager / HR User** | Owns the two boxes on the Company form in Desk (HR Manager of that company, System Manager). Verifies, approves one at a time or "Approve N verified" (max 20). Cannot open another company's day-fix file any more (SEC-9). |
| **CXO** | No change. `[UNVERIFIED]` which role a CXO holds per tenant; treated as the HR-in-scope rule applies, no extra right. |
| **Frontline on a phone** | Never stuck: the refusal names the manager route. Real cost: a photo upload on 3G (OPS-9, AC-75, to measure). |

## 5 · Proposed approach

### 5.1 The rule lives on the document, in one new file

`alvoraa_portal/alvoraa_portal/attendance_proof.py` (new). Functions, each with the callers shown:

| Function | Called by |
|---|---|
| `proof_needed(employee_or_company, held)` : fresh `frappe.db.get_value` of the Company switch; any error returns True (fail closed) | stamp hook, `raise_correction`, `punch_fix.send`, `month()` and `day_sheet()` payloads (5) |
| `stamp_proof_required(doc)` : `before_insert`. Sets `alvoraa_proof_required` = 1 when the session user is the employee's own login and `proof_needed(company read from the Employee record, is_punch_fix(doc))`; else 0. Always overwrites what the caller sent. Clears the three verified fields. Skips when `frappe.flags.punch_fix_replaces` is set (if you agree to section 9, item 1). Any exception: stamp 1. | hooks.py |
| `guard_proof_fields(doc)` : `validate`. On an existing doc, refuses a changed stamp or changed verified fields (they are `read_only`, and read_only protects nothing on save; proven by memory note and the 01c). Refuse, not revert, so the REST caller is told (AC-67). | hooks.py |
| `require_proof_before_approval(doc)` : `before_submit`. If stamp = 1 and no private File is attached to this request, throw the D-4 sentence. Decline never reaches it (decline is `db_set`, `attendance_correction.py:2275`). Placed right after `refuse_outside_company` and **before** `punch_fix.before_submit`, so a Desk submit of a held day gets the proof sentence (AC-28) and not "approve from the card". | hooks.py |
| `proof_rows(rows)` : the Approvals batch read, section 6 | `to_review` |
| `verify_proof(name)` : POST, Part B | `portal.js` |
| `approve_verified(rows)` : POST, Part B | `portal.js` |

Why before_insert and not `validate`: `Document.insert` runs `before_insert` (line 480) before `run_before_save_methods` (486), and `set_user_and_timestamp` (475) has already set `owner` = session user (lines 804-808) unless running in install/patch/migrate. Proven from source. `is_punch_fix(doc)` reads only supplied fields (`punch_fix.py:224`), so it is valid at `before_insert`.

### 5.2 Part A, in order of build

1. **Fields + guard fix** (`held_day.py`): two Company Custom Fields (default "1") and four Attendance Request Custom Fields in the existing `FIELDS` dict; the amber HTML line with `depends_on`; add the two names to `COMPANY_SETTINGS`; the baseline fix (section 8).
2. **Hooks** (`hooks.py`): three list entries. `attendance_proof.py` with `proof_needed`, stamp, guard, approval check.
3. **Filing**: `raise_correction` and `punch_fix.send` refuse with the AC-11 sentences before `reserve`; `send` gets `file_id`. `month()` (own month only) and `day_sheet()` get one boolean each so the form is drawn right.
4. **SEC-9** (`expense_evidence.open_evidence`): for Attendance Request, ask `ac._scope_conditions()` and refuse with the existing "You cannot open that file." (AC-42's exact words). **Note a conflict in the spec**: SEC-9 says call `_refuse_outside_scope`, whose sentence is "That employee is outside the companies and branches you look after."; AC-42 says "You cannot open that file." I follow AC-42 and use the shared `_scope_conditions()` (the one definition). First test is run on today's code to show the hole, then the fix (01c).
5. **Row line** (`to_review` + `apRowHtml`): the five Part A states (AC-34/35). The "optional" line reads "No proof attached (not required for this request)." (your answer, spec OQ-3, commit e17a8dd0).
6. **Forms** (`portal.js`): day-fix block and held-day block with the "Proof" words; Send never greyed for a missing file; refusal in the existing `#ac-refusal` / `#pfx-refusal` boxes.
7. `_shape` drops the four proof keys (PRIV-3).

### 5.3 Part B, after A is green and rebased on 099

- **`verify_proof(name)`** (POST). Gates, in `decide()`'s own order: `_may_review`, lock the row, then one shared helper that holds decide's existing gate block (has submit permission, `_refuse_outside_scope`, `refuse_own_decision`, still Waiting, `not_yours_yet` which includes the raiser rule and "only HR decides a punch fix"). **I propose moving that block out of `decide()` into one helper that both call.** It is a move of about 35 lines with no change of behaviour, and it makes "same gates as decide" true by construction. Cost: the hot function `decide()` (33 test files) is edited. Alternative: leave `decide()` alone, repeat the five calls in `verify_proof`, and pin parity with a test that runs the same 8 people through both. **Your choice (section 9, item 4); I recommend the move.** Then: all Files on the request (one query) must be exactly one and private; the caller must have an `Alvoraa Photo Access Log` row for this request, `source` "Day-fix evidence", `viewed_at` at or after that file's `creation`. Then write the three fields with `doc.db_set({...}, update_modified=False)`. `db_set` passes the loaded `modified` through (`document.py:1558-1567`), so **`modified` does not move and the held-day `seen` token (a hash of `modified` and the day's punch ids, `punch_fix.py:426-433`) stays valid** (AC-48, AC-51). Returns the request name and the new state, never a file.
- **`approve_verified(rows)`** (POST): `rows` = list of `{name, seen}`. Refuses the whole call at 0 or more than 20 rows before anything is read (server-side; AC-55). Names de-duplicated; sorted by name so two callers take locks in the same order (as `held_team.send_held` does, `held_team.py:177`). The proof state of all rows is read in two batched queries up front. For each row:
  1. `frappe.db.commit()` then `frappe.db.savepoint("proof_row")` (the `held_team` pattern, `held_team.py:202`; a savepoint alone is not enough because `log_view` and other code commit).
  2. Lock the row, run the shared gate helper. `PermissionError` (scope, own, raiser, not-yours-yet, no permission, name not found) gives ONE sentence for all of them, so a name from another company reads like your own row (099's lesson). Only after the gates pass is any other reason revealed.
  3. Already decided, not verified, proof changed, file gone, held-day token mismatch each give their AC-56 sentence, decided from data already read, no string-matching on translated messages.
  4. Otherwise call the existing `decide(name, 1, seen=seen)` unchanged. `ValidationError` from it: the server's own plain sentence (stripped of tags, as `held_team._refusal_of` does). Any other exception: the AC-56 "could not be approved" sentence.
  5. Success: `frappe.db.commit()`. Failure: roll back to the savepoint, falling back to a plain rollback (`held_team._undo_row`, lines 238-244), `frappe.clear_messages()`.
- One log line per call: role, rows asked, approved, left out, count per reason (OPS-19). Via `frappe.logger("alvoraa")`, as `open_evidence` does. No names, request ids, file ids or note text.
- Runs in the web request (OPS-15). **Budget conflict, flagged:** `nfr-budget.md` says anything over 2 s of work is a background job; the spec asks the exception (OQ-4). I measure `decide()` first (AC-74); if 20 rows miss 10 s I lower the cap, I do not add a queue.
- The page: tick column on verified rows, header link and button, result block (`role="status"`), "Mark proof verified" after View. The "has opened it" state for the button comes from the server's `proof.viewed`; after the person presses View on this page the button shows without a reload, but the server still checks the log on press.

## 6 · Queries, payload and volume

| Path | Queries added | Same for 5 and 100 rows? |
|---|---|---|
| `to_review` (Approvals page) | Proof columns come in the existing `get_list` (columns only, guarded by `has_column` as `request_fields` does) = 0. One File query for all rows (name, parent, is_private, creation). One log query for the caller's views. One `User` query for verifier names, only if any row is verified. **Max 3.** | yes (AC-36, AC-63 asserted as count equality) |
| `proof_needed` | 1 primary-key read per call, at insert and when the form opens | n/a |
| `verify_proof` | about 6 (lock, gates, files, log, write) | n/a |
| `approve_verified` | 2 up-front batched reads + per row what `decide()` already costs | per row, bounded by 20 |
| Stamp at insert | 1 Employee read (user and company in one `get_value`) + 1 Company read | per insert |

Designed for: DevOps estimate about 495 staff x 4 fixes a month at DTC (not measured), a few hundred stamped requests a month per tenant, 100 rows on the Approvals page (existing cap), 20 per bulk press. No new index: `Alvoraa Photo Access Log.reference_name` and `viewed_by` are already indexed (`search_index` 1, read in the doctype JSON); `File` is read by `attached_to_name` as `has_evidence` already does. Measured response times: **none yet**. They are acceptance items AC-74/AC-75.

## 7 · Files I will change

| File | Change | Rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/attendance_proof.py` | **new**, section 5.1 and 5.3 | new code |
| `held_day.py` | 2 + 4 Custom Fields in `FIELDS`, `COMPANY_SETTINGS`, baseline fix in `guard_company_settings` | customisation |
| `hooks.py` | 3 list entries (Attendance Request: `before_insert`, `validate`, `before_submit`). **Hot file**: rebase first | |
| `attendance_correction.py` | `raise_correction` (refuse), `month()` (1 key), `_shape` (drop 4 keys), `to_review` (call `proof_rows`); Part B: decide's gate block moved to one helper | new code |
| `punch_fix.py` | `send` (file_id, refuse), `day_sheet` (1 key) | |
| `expense_evidence.py` | `open_evidence` (scope, about 4 lines) | |
| `public/js/ess/portal.js` | `evPaint` dayfix words, `acSubmit` check, held panel block + `pfxPayload` + `acPfSend` check, `apRowHtml` proof line, group header, result block. **Hot file, 29,720 lines** | |
| `public/css/ess/panels.css` | the few `.ap-*` rules for tick and proof line | |
| `tests/test_attendance_proof_103.py`, `tests/portal_proof_103_test.js` | new, one name per AC | |
| `docs/slices/103-.../03-implementation-notes.md` | after build | |

Not touched: `hrms/`, `erpnext`, `frappe`, `nginx`, `patches.txt`, `en.csv`, `hi.csv` (English only, D-8; strings go through `drT`/`_()`), `subscription.py`. No new DocType, so the "two registrations" rule does not apply.

## 8 · Default-ON migration, and the guard fix

**Does a Check default 1 fill existing Company rows? Inferred yes, not proven on a copy.** Basis: for a Check field Frappe builds the column as `NOT NULL DEFAULT <cint(default)>` (`frappe/database/schema.py:229-256`, proven), and a MariaDB `ALTER TABLE ... ADD COLUMN ... NOT NULL DEFAULT 1` gives every existing row 1 (standard MariaDB behaviour, from my knowledge, not run here). It must be shown by AC-5 on a copy of a real tenant (OPS-20). Count, not spot-check: `count(both = 1) = count(Company)`.

**Why no patch, and what to do if the copy says otherwise.**
- A patch in `patches.txt` cannot do it: `held_day.after_migrate` creates the fields (hooks lines 922 and 1048, wired to `after_migrate` and `after_install`), and `after_migrate` runs after patches. At patch time the column does not exist yet.
- Second migrate: `create_custom_fields` only updates field properties; the column definition does not change, so no `ALTER`, no rewrite. A company where HR unticked stays 0 (AC-6).
- Fallback only if AC-5 fails: add the one-off UPDATE inside `held_day.after_migrate`, guarded to run only when the column was created in this run (the column was absent before `create_custom_fields`), so it can never overwrite an untick. I would not write it until the copy shows it is needed.

**Attendance Request:** new columns default 0 / empty. No backfill. Existing requests stay stamp 0, so the waiting queue is not frozen (AC-7, AC-8, AC-30).

**`guard_company_settings` and a new company.** Today it compares each setting with the value before save; on insert "before" is `None`, `_norm(None)` is empty and `_norm("1")` is "1", so a default-ON field looks like a change and a non-System-Manager who may create a Company is refused (`held_day.py:119, 133`, proven; 01c finding 3). Fix: when there is no "before", compare against the field's default, kept as a two-entry dict next to `COMPANY_SETTINGS`. So inserting with both ticked is not a change; inserting with either at 0 is, and is refused with the SEC-1 sentence. About 4 lines. A System Manager is unaffected. Edge: on a site where the column is missing (deploy without migrate) a non-System-Manager insert would read as a change and be refused; accepted, migrate is part of every deploy.

## 9 · Decisions I need from Surbhi (each has my default)

| # | Question | Default if you say nothing |
|---|---|---|
| 1 | The employee's "replacement" request (`punch_fix._replacement`): exempt from proof? | **Exempt** (stamp 0). Else it can never be approved: no screen can attach a file to it. |
| 2 | The old `hr_api.submit_attendance_request` (no screen calls it; still whitelisted): leave it stamped like any own request? | Leave it. HR attaches a file in Desk or declines. |
| 3 | The discarded `/hrms-employee-next` Time page still calls `raise_correction` with no file. On release it gets the plain refusal "Your company needs proof... Attach proof above..." with nothing above. | Leave the discarded page alone; accept. |
| 4 | Part B: move `decide()`'s gate block into one shared helper (my recommendation), or leave `decide()` untouched and repeat five calls with a parity test? | Move it. |
| 5 | The spec's AC-36/AC-63 say "one query"; I need up to three, constant. | Three. |
| 6 | SEC-9 sentence: "You cannot open that file." (AC-42) not the scope sentence (SEC-9 text). | AC-42. |
| 7 | An existing gap, not mine: `open_evidence` for **bills** has the same missing company check. | Not touched. Written down for a separate ticket. |

Settled by you today and carried in: row wording "No proof attached (not required for this request)."; the monthly request limit code is **not** touched (a declined-then-raised fix counts again, as today).

## 10 · Non-functional verdicts (re-checked against the code I will write, not the spec)

| Dimension | Verdict | Reason |
|---|---|---|
| Performance | **neutral** (slightly degrades one path) | Bounded: max 3 batched queries on the Approvals page; +1 or 2 reads per insert and per form open. Bulk is 20 `decide()` calls in one request, unmeasured: the one place that could degrade. Budget item "over 2 s is a background job" is knowingly argued (OQ-4), gate is AC-74. |
| Security | **improves** | Server-side rule on the document for every door (Desk, REST, import, portal); SEC-9 closes a cross-company read; verified fields guarded on save; bulk refuses over 20 server-side. The new surface is two POST endpoints. `ignore_permissions`: none added. |
| Reliability | **neutral** | Per-row savepoint with commit-before; plain-rollback fallback after a deadlock; stamp fails closed; one door (replacement) would have been a stuck request, fixed by decision 1. Hook side-effects: three hooks on a shared DocType, each tested by name. |
| Scalability | **neutral** | Counts do not grow with rows; cap 20; no job. Many tenants share the code: a fresh column default for every company at once (section 8). |
| Maintainability | **neutral** | One new file holds the whole feature; gates shared with `decide()` by construction (if decision 4 = move). Cost: one more hook trio on a hot DocType, and a 29,720-line `portal.js` gets another block. |
| Data integrity | **improves** | The stamp records what the rule was at raise time (a later switch change cannot change it). "Verified" is derived (exactly one private file whose id equals the stored id), so a swapped file voids it without anyone remembering to clear it. `modified` unchanged on verify, so the held-day token stays valid. No cache added, so no invalidation. |
| Compliance / privacy | **degrades, knowingly** | A mandatory personal file is collected from release day with no deletion clock (clean-up OFF), at every tenant. Mitigations built: private files only (OPS-11), view-logged, no file name/URL in any log or response (PRIV-2), employee never sees HR as verifier (PRIV-3), notice above the buttons (PRIV-1). The retention answer is yours with counsel (OQ-1). |

## 11 · How each SEC, PRIV and OPS item is met

| ID | Mechanism | Test that proves it |
|---|---|---|
| SEC-1 | Names added to `COMPANY_SETTINGS`; baseline fix for insert | HR Manager of B refused by REST PUT; of A saves; non-SM may insert a Company with defaults, refused with a 0 |
| SEC-2 | `stamp_proof_required` (before_insert); `guard_proof_fields` (validate); fail closed | REST insert with 0 stores 1; PUT to 0 refused; `raise_for_report` stores 0; read-failure stores 1 |
| SEC-3 | `require_proof_before_approval` (before_submit) via `File` private check | Desk/REST/import/`decide` refused; public-only file refused; decline works; stamp 0 approves |
| SEC-4 | `send(file_id)`: `reserve` before insert, `attach` after; same in `raise_correction` | foreign, public, already-bound file ids refused; File row `is_private` = 1 and bound to the request |
| SEC-5 | `verify_proof`: shared gate helper, exactly one private file, server-side view-log check, no client file id | no view row; own; raiser; other company; manager on held day; two files: each refused |
| SEC-6 | `guard_proof_fields`; only `verify_proof` writes via `db_set` | employee PUT of verified-by refused; HR Desk save of verified-on refused |
| SEC-7 | Derived "verified": exactly one private file and id equal to stored id; fields kept | second file after verify: no tick, bulk leaves it out, three fields unchanged |
| SEC-8 | `approve_verified` = per-row `decide()` in a savepoint; 20 cap server-side | 21 refused with zero decided; mixed batch approves only clean rows; response has no `/private/files` |
| SEC-9 | `open_evidence` scope test | run first on today's code to show the hole; then refused; own company still opens |
| PRIV-1 | Hint above the buttons, both modes | DOM order and exact words |
| PRIV-2 | Names and sentences only in logs and responses; no thumbnail on the Approvals list | capture logs and bodies; assert no `/private/files` or uploaded file name |
| PRIV-3 | `_shape` drops the verified keys; `request_fields` untouched | employee `my_requests`, `withdraw` and `day_sheet` payloads have no verifier key |
| PRIV-4 | Held-day proof is `kind="dayfix"`, so `erase_due_dayfix_files` and legal hold already cover it | pass switched on in test: leaver's old proof deleted, legal hold survives |
| OPS-15/16 | In-request; timing run on the local bench before sign-off | AC-55, AC-74 |
| OPS-17 | Held-day file goes through `upload_evidence`, 60 per hour unchanged | 61st refused |
| OPS-18/11 | Private files only; no URL in any response | File row `is_private` = 1; unrelated employee refused on the URL |
| OPS-19 | One counts-only log line per bulk call | grep for a known name and request id: none |
| OPS-20/21 | Section 8, rehearsal on a tenant copy (`REHEARSAL.md`) | AC-5..AC-8 with counts and the tenant copy named |
| OPS-22 | Stamp written only in `before_insert` | tick off then on: stamps unchanged |
| OPS-23 | Fields created from `held_day.after_migrate` AND `after_install` (existing wiring) | fresh-site build as CI does; `check_app_integrity.py` |
| OPS-24 | Rollback: untick per company for new requests; stamped ones still need proof or a decline; code rollback with migrations off, fields stay | release note names the previous tag (to be filled by DevOps) |
| OPS-25 | Three-way proof after deploy, `assets.json` compare, count of companies with both = 1 | release step, not built here |
| OPS-26/OPS-2/OPS-9 | Disk and File-count baseline; one real 4 MB photo on a throttled link | AC-75, written in the test notes |

Every refusal test is to be **seen failing first**: undo the guard, watch that test fail, put it back. Commit before each break test.

## 12 · Technical architecture diagram

New = N, changed = C, unchanged = U. Red-bordered "GUARD" nodes are server-side checks; a button's visibility is drawn as a screen item, never as a guard.

```mermaid
flowchart TD
  subgraph Screens["Employee portal screens (portal.js) - nothing here is a guard"]
    F1["Day-fix form #ac-file (C): Proof words, hint above buttons, pre-check message"]
    F2["Held-day panel (C): NEW proof block + file_id in payload; Send never greyed"]
    AP["Approvals page rows (C): proof line, tick column, Approve N verified, result block"]
    DESK["Desk: Company form (C: 2 boxes + amber line); Attendance Request form / REST / Data Import (U)"]
  end

  subgraph Up["Upload (U)"]
    UE["expense_evidence.upload_evidence (U): private, 60 per hour"]
    RS["expense_evidence.reserve / attach (U)"]
  end

  subgraph Raise["Raising (own request)"]
    RC["attendance_correction.raise_correction (C)"]
    SD["punch_fix.send (C): +file_id"]
    G1{{"GUARD 1: proof_needed + no file_id: refuse before reserve, sentence AC-11"}}
    MON["month() own (C) / day_sheet() (C): +1 boolean each, so the form is drawn right (display only)"]
  end

  subgraph Doc["Attendance Request document hooks (every door: portal, Desk, REST, import)"]
    BI{{"GUARD 2 before_insert: stamp_proof_required (N). Stamp=1 if session user is the employee's own login AND company switch on; caller value ignored; error = 1"}}
    VA{{"GUARD 3 validate: guard_proof_fields (N). Stamp and verified-by/on/file cannot change on save"}}
    BS{{"GUARD 4 before_submit: require_proof_before_approval (N). Stamp=1 and no private File: refuse. Runs before punch_fix.before_submit"}}
    EXIST["refuse_own_submit, refuse_raiser_submit, refuse_outside_company, punch_fix.before_submit (U)"]
  end

  subgraph Decide["Deciding"]
    GATE{{"GUARD 5 shared gate helper (C: moved out of decide): submit permission, company/branch scope, own request, still Waiting, not_yours_yet incl. raiser and HR-only held day"}}
    DEC["attendance_correction.decide (C: calls helper; same signature)"]
    VP["attendance_proof.verify_proof (N, POST)"]
    G6{{"GUARD 6 in verify_proof: exactly one private file, caller has view-log row at or after file creation, db_set update_modified=False"}}
    AV["attendance_proof.approve_verified (N, POST): max 20, per-row commit + savepoint, calls decide()"]
    G7{{"GUARD 7 in approve_verified: more than 20 or 0 rows refused; mark verified and valid; held-day seen token; then decide() again runs GUARD 5 and 4"}}
    TR["attendance_correction.to_review (C) + attendance_proof.proof_rows (N): max 3 batched queries; no file URL or name"]
  end

  subgraph Read["Opening the file"]
    OE["expense_evidence.open_evidence (C)"]
    G8{{"GUARD 8 SEC-9: HR company/branch scope for Attendance Request, then Frappe read permission; one view row per viewer per day"}}
    LOG["Alvoraa Photo Access Log (U)"]
  end

  subgraph Data["Data"]
    CO[("Company (C): +alvoraa_require_proof_fix, +alvoraa_require_proof_held, default 1; COMPANY_SETTINGS +2")]
    GC{{"GUARD 9 Company validate: held_day.guard_company_settings (C): HR Manager of that company or System Manager; new-company baseline = default"}}
    AR[("Attendance Request (C, 4 Custom Fields): alvoraa_proof_required, _verified_by, _verified_on, _proof_file")]
    FI[("File (U): is_private=1, attached_to Attendance Request")]
  end

  subgraph Other["Unchanged by design"]
    RFR["raise_for_report / held_team.send_held / send_bulk (U): stamp 0, no file asked"]
    ER["erase_due_dayfix_files (U, scheduled, switch OFF) + legal hold"]
    ACT["Attendance row written on submit: punch_fix.apply, hrms (U)"]
  end

  F1 -- "upload, then file_id" --> UE --> RS
  F1 -- "from_date, reason, file_id" --> RC
  F2 -- "date, time, note, file_id" --> SD
  MON --> F1
  MON --> F2
  RC --> G1 --> RS
  SD --> G1
  RS -- "insert" --> BI
  DESK -- "insert / save / submit" --> BI
  DESK --> VA
  DESK --> BS
  RFR -- "insert as manager or HR" --> BI
  BI --> AR
  VA --> AR
  BS --> EXIST
  AP -- "decide(name, approve, note, seen)" --> DEC
  DEC --> GATE
  DEC -- "submit" --> BS
  BS -- "ok" --> ACT
  AP -- "verify_proof(name)" --> VP --> GATE
  VP --> G6 --> AR
  AP -- "approve_verified(rows: name + seen)" --> AV --> G7 --> DEC
  AP -- "open_evidence(kind, parent)" --> OE --> G8 --> LOG
  G8 --> FI
  G6 -. "reads" .-> LOG
  AP -- "to_review" --> TR --> AR
  TR --> FI
  TR -. "reads viewed" .-> LOG
  DESK -- "save Company" --> GC --> CO
  RC -. "reads switch" .-> CO
  BI -. "reads switch (fresh read)" .-> CO
  ER -. "deletes after 6 months post leaving, if switched on" .-> FI
```

What the diagram claims, in one line each (the reviewer checks these against the code): stamp is set only in `before_insert`; approval is refused at `before_submit` from every door; the form pre-check (Guard 1) is a courtesy, Guard 2-4 are the rule; `approve_verified` has no separate approval logic, it calls `decide()`; Guard 8 is new; the screen draws nothing as a guard.

## 13 · Risks and trade-offs

| Risk | Handling |
|---|---|
| Release asks every employee for proof the same day | Your decision D-1; fast brake per company: untick (new requests only; already-stamped ones still need proof or a decline, AC-71). Fallback offered by DevOps: set DTC's two boxes to 0 by hand straight after migrate. Your call. |
| Photo of nothing passes | Accepted by you (9 Dec); no image check |
| Employee deletes their own proof File after approval (01c worry) | Not checked, not built. Review item (OQ-5). |
| Same-day replaced file cannot be re-verified until tomorrow | Safe false denial, accepted (OQ-7) |
| `decide()` moved gate block | Behaviour-preserving move, full `decide` test files re-run; alternative offered |
| `portal.js` is 29,720 lines and three people edit it | Rebase before each commit; additions are separate blocks next to `ev*`, `acPf*`, `ap*` |
| Held-day edit in Desk changing a Waiting request's kind after the stamp (OQ-8) | Stamp stays as inserted. `[UNVERIFIED]` whether an employee can edit a draft in Desk; I will test it in the build and report |
| Hook order `punch_fix.validate` first (it restores review status) | My `validate` guard appended last; independent of it |

## 14 · Consequences nobody asked about yet

1. Every company's HR sees two new ticked boxes in Desk on release and nothing on the portal (the Org Settings "Held days" card, `held_day.held_settings`, exists and could carry them; spec OQ-6 left it in Desk). HR who never opens the Company form will not know the switch exists. Your call; not built.
2. Approvers see more: a proof line on every row; managers will meet "Mark proof verified" on ordinary fixes.
3. Employees raised in Desk by themselves are now stamped too.
4. Support: the first ticket will be "I have no photo". The sentence already names the manager route; the manager's way is path 4-8, no proof asked.
5. After release the controls are only observable once real own-raised requests exist; "0 refusals" on day one means nothing (01c).

## 15 · Subtract pass

Removed or refused while writing this:
- A data patch for the default (cannot run at the right time; migrate probably does it; fallback described only).
- A cache for the Company switch (one primary-key read is cheap; a cache needs invalidation).
- A rate limit, a background queue, an audit table, a feature flag, a new DocType, a new settings page.
- `proof_file` as a stored id was considered for removal (compare File creation with verified-on instead). **Kept**: the approved brief says "records which file", and the old file may be deleted later.
- A separate "viewed" table: the existing view log answers it.
- Putting verifier names into `request_fields()` (leaks to the employee list).
Not removable: the new file `attendance_proof.py`, the 4 Attendance Request fields, the 3 hooks, the two endpoints, the Company fields. Each maps to an AC.

## 16 · Not checked

- Anything running: no test, no timing, no migrate, no browser.
- Real DTC volumes and current Company/Attendance Request counts.
- Whether an employee can edit a Waiting request in Desk (OQ-8) and whether they can delete their own File (OQ-5).
- That an HTML Custom Field with `depends_on` draws the amber line in Desk.
- `alvox_compensation` (not in this checkout).
- Frappe `Company` `track_changes` (OQ-9: who changed the switch).
- Real nginx and app-server timeouts (needed for OPS-16's 10 s).

## Gate

**Stop for Surbhi's approval of this strategy and of the seven decisions in section 9** (items 1, 4 and 5 change code). DevOps adds section 4 to `07-devops-inputs.md` on this strategy; where it disagrees, it writes so and you decide. Nothing is built, committed, pushed or deployed.

## Strategy approved (Surbhi, 9 Dec 2026: "approve with all three recommendations, continue to build")
1. The employee's dispute-of-manager-time replacement request (`punch_fix._replacement`) is exempt from proof.
2. The discarded `/hrms-employee-next` page is left alone.
3. `decide()`'s gate block moves into one shared helper used by `decide()` and `verify_proof`.
Approval covers implementation on the local instance only. No push, no deploy.
