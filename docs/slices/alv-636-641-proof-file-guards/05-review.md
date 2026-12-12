# ALV-636 and ALV-641: senior architect review

**Verdict: SHIP WITH FIXES.** The two holes are closed by a small, correct rule, but one approver case (F1) needs a two-line fix, and the "HR login with no company" count (F2) must be taken on dev and production before a push.

`SHIP WITH FIXES` is advice. It is not permission to push. Surbhi decides.

**What I read, and what I could not run.**
- Worktree `/Users/mac/hr-app/.claude/worktrees/alv-636-641`, branch `slice/alv-636-641`, HEAD `5e16067f0`. Diff reviewed: `c5c3eb8ba..HEAD` (4 commits, 7 files). Changed source read in full around every hunk; callers grepped.
- Frappe source read inside the running `hrlocal-bench` container (frappe `988e54f`): `permissions.py` (`has_permission`, `has_controller_permissions`), `model/db_query.py` (`build_match_conditions`, `get_permission_query_conditions`), and hrms `expense_claim.py` / `hr/utils.py` (`share_doc_with_approver`).
- **I ran no tests.** No stack was started (brief: read-only). Every suite count in `03-implementation-notes.md` is the engineer's figure; **unverified by me**.
- I re-checked one claim myself: CI on `c5c3eb8ba` (the merge-base) passed (`gh run list --branch dev`: "CI success", 10 Dec 14:58 UTC).
- Artifacts: this bug fix has `00-impact-analysis.md` and `03-implementation-notes.md` only. There is no brief, spec, SEC/PRIV list or test report. So the AC and compliance tables below are built from the tickets' intent as the impact analysis states it. **The formal compliance axis is unreviewable**: no spec compliance sub-analysis exists.
- The approval quoted in both docs was relayed by an agent. I did not see Surbhi's own words either. She should confirm it before any push.

---

## Findings, worst first

### F1. Major, P2: an HR-role expense approver outside their own scope loses the claim they must decide

**Proven by reading. Not run.**

The trace:
1. `scope_has_permission` (`expense_evidence.py:709`) refuses any HR Manager / HR User whose `_scope_conditions` does not cover the claim's employee. It gives no exemption to `expense_approver`.
2. `decide_expense` (`hr_api.py:2640`) checks that `doc.expense_approver == user`, then calls `doc.submit()`. Submit asks the permission check, so the new hook runs.
3. Frappe re-grants a refused document only if it is **shared** with the user (`permissions.py`, `has_permission`: `if not perm ... perm = false_if_not_shared()`).
4. hrms shares a claim with its approver only when the approver **lacks** submit right (`hr/utils.py:805`). Before this change an HR Manager always had that right. So **claims saved before the deploy carry no share** for HR-role approvers.

The failure:
- **Setup:** an HR Manager whose scope is company A (a Company User Permission, or the fallback to their own Employee record). They are the named `expense_approver` on a Draft claim of an employee in company B, saved before the deploy.
- **After the deploy:** the Inbox (`inbox_api.py:666`, which uses `get_list`) no longer lists the claim. `decide_expense` reaches `submit()` and raises a bare PermissionError. Nobody is told why.
- **Why it is wrong:** the approver the claimant chose can no longer decide. The claim sits until company B's HR notices it in Desk.

Claims saved **after** the deploy fare differently:
- On save, `share_doc_with_approver` now finds no submit right and adds a share. Deciding by name then works.
- The employee also sees a new alert: "Shared document with the user … with 'Submit' permission".
- For an approver with **no** Company User Permission, the list still hides the claim. Frappe ORs shared rows into a list only when the user has User Permissions or an owner rule (`db_query.py` `_fetch_shared_documents`). So the Inbox stays empty for that approver.

For **Attendance Request there is no new lockout** (proven by reading):
- `decide` and `approve_verified` both go through `decide_gates` (`attendance_correction.py:2187`). That function already called `_refuse_outside_scope` at the merge-base, so out-of-scope HR was already refused there.
- A line manager with no HR role gets `_scope_conditions(...) is None`, so the hook passes them.
- So nobody who could decide a request before can no longer decide it.

**Smallest fix:** let the claim's own approver through. This mirrors the filter the Inbox already uses (`expense_approver = user`).
- In `scope_has_permission`, before the scope test:
  `if doc.doctype == CLAIM and doc.get("expense_approver") == user: return True`
- In `scope_query_conditions`, for `doctype == CLAIM`:
  `(<employee subselect>) or `tabExpense Claim`.`expense_approver` = <escaped user>`
- Add one test: HR of B named as approver on A's draft claim can list it, read it and submit it, while still being refused a claim of A that names somebody else.

**How many people this hits is not checked.** The count needs a read on dev and production: Draft claims whose `expense_approver` holds HR Manager or HR User and whose employee is outside that user's companies. Ranked P2 until that count is known. If any live tenant has such a claim, it becomes P1.

### F2. Major, P2, must know: HR logins with no Company permission and no active Employee lose both doctypes entirely

**Proven by reading** (`_scope_conditions` returns `[["name","in",[]]]`, and the query hook turns that into `1=0`). **Pinned by a test.** **Not answered by Surbhi.**

- **Setup:** a login with HR Manager or HR User, no Company User Permission and no active Employee record. A central HR or payroll login fits this.
- **What happens:**
  - Today, through the hole, that login reads every Attendance Request and Expense Claim.
  - After this change it reads none: the Desk list is empty, `/api/resource` returns 403, and so do the mobile lists (`hrms/api/__init__.py:230`, `:533`).
  - An Expense Claim it must pay or check is also refused.
- **Why it matters:** this is the same fail-closed rule that `decide` has used since slice 085, so the rule itself is right. But on Desk it removes access people may use today.
- **Related memory note, not checked:** "DTC payroll keeps HR Manager". Whether that login has an Employee record or a Company permission is unknown.
- **What to do:** run the read-only `logins_losing_rows.py` from the scratchpad on dev and production, with Surbhi, before the push. On e2e603 it found 6 such logins, but that is a test site full of fixtures, so it predicts nothing for a tenant.

### F3. Minor, P3: an explicit share now beats the scope rule, and the notes say the opposite

**Proven by reading** `permissions.py`.

- A controller refusal is overridden by any share of the parent document. So an out-of-scope HR login with a manually shared Attendance Request can now open its proof through `open_evidence`.
- The inline block that this change deleted refused that case.
- `03-implementation-notes.md` says "A file explicitly shared with an out-of-scope HR login is also refused". That is true for a share of the **File**. It is not true for a share of the **parent**.
- Impact: small. Sharing is a deliberate act by someone with the share right, and this same mechanism is what rescues new approvers in F1.
- Fix: correct the sentence in the notes. No code change.

### F4. Minor, P3: an HR person whose own record is outside their own scope cannot file or see their own request or claim

**Inferred from reading. Not run.**

- **Setup:** a store HR login with a Branch User Permission for stores X and Y, whose own Employee row is at head office.
- **What happens:**
  - `raise_correction` uses `doc.insert()` with permission (`attendance_correction.py:1330`), and the hook refuses `create` for an employee outside scope.
  - Their own mobile lists come back empty.
- Company-only scoping does not hit this, because the fallback is their own company.
- **How rare:** the number of such logins is unknown. Track it. Do not block on it.

### F5. Minor, P3: two hrms test modules have not run anywhere for this change, and CI never runs them

**Proven by reading `.github/workflows/ci.yml`.** CI runs `--app alvoraa_portal`, `--app alvoraa_goals`, and six hrms **doctypes** on a site with no `alvoraa_portal`. It does not run `alvoraa_employee_documents/tests` or `alvoraa_hr_core/tests`. So "same failure at the merge-base" does not mean CI covers them. Nothing covers them.

**Is the old File-delete rule safe without them?** Yes, by reading, for these reasons:
- The new branch in `file_has_permission` (`employee_documents.py:131-138`) can only return `False`. It does so only when the **stored** parent is an Attendance Request or Expense Claim with `docstatus == 1`.
- For every other file, a `delete` falls through to the unchanged copy-prefix and Employee Document checks.
- A `write` returns True exactly as before.
- The only added cost is one indexed `get_value` per non-HR File write or delete.

Recommended: track a ticket to make those two modules runnable (the "Alvoraa Joiner" role refusal in setUp) and add them to CI.

### F6. Minor, P3: the `test_expense_evidence_081` error is most likely site state on e2e603, not this change

**Inferred.**
- CI at the merge-base `c5c3eb8ba` passed, and it runs every `alvoraa_portal` module in 6 parts. So on a fresh site this module passed before the change.
- The three tests that call `raise_correction` in that module all pass a `file_id`, so proof is supplied.
- The engineer reports the same error with the four source files put back to the merge-base on e2e603.
- I did not identify which test errors.

The real check is CI on this branch after the rebase. If CI shows the error, it is a slice-103 gap and becomes a P2.

### Nits (P4)
- System Manager gets `[["name","!=",""]]` from the helper. So every CXO list carries a no-op Employee sub-select, and every CXO document check runs one `exists`. A `"System Manager" in roles → True / ""` short-cut would remove both. Not needed for correctness.
- `scope_query_conditions`: `_SQL_OPS` maps each operator to itself, and the `else REQUEST` table fallback can never be reached from the hooks. Harmless.

### Incoming work
- `origin/dev` has moved 9 commits past the base (`fd46041c4`…`7f50b43f2`, ALV-625/626/627 and loans 095 docs).
- They touch `advance_loans.py`, `hr_api.py`, `portal.js`, `hi.csv` and tests. None of those overlap this slice's files.
- A rebase is needed before any push. I expect no conflict (inferred from the file lists; I did not run a rebase).
- No merge commits came into this branch.

---

## AC verification (from the tickets' intent; no spec exists)

| Requirement | Result | Evidence |
|---|---|---|
| ALV-636: HR of A cannot read B's request, its proof, or the claim's bill, on any door | **Met** | Hooks registered at `hooks.py:745-746` and `:781-782`. File doors ask the parent (engineer's in-process proof, plus test `test_alv636_hr_of_another_company_is_refused_*`). HTTP results in the notes are the engineer's, unverified by me. |
| Lists and counts carry the same rule (Surbhi's decision 1) | **Met** | `scope_query_conditions`, one SQL sub-select. Test `listed()` goes through `get_list`. |
| HR of A still reads A's; CXO and multi-company HR read both | **Met** | Controls in the same tests, and `test_a_system_manager_and_a_multi_company_hr_still_see_both_companies` |
| A legitimate approver can still decide | **Partial** | Attendance Request: yes (`decide_gates` was already scoped). Expense Claim: **no** for an out-of-scope HR-role approver (F1). |
| ALV-641: employee cannot delete proof after approval | **Met** | `employee_documents.py:131-138`; tests in `Keeping` |
| The proof cannot be moved off a submitted parent (Surbhi's decision 3) | **Met** | Reads the stored row; `test_alv641_the_employee_cannot_delete_or_move_proof_after_approval` sets the new parent on the document first |
| Draft proof can still be replaced; HR may still delete; retention still deletes | **Met** | `test_alv641_on_a_draft_*` and `test_alv641_hr_may_still_delete_and_the_retention_job_still_deletes` (calls the real `_delete_files_of`) |
| HR login with no company: reads nothing | **Met as built; decision open** | F2 |

**Do the tests test what they claim?** By reading, yes:
- Each refusal has a working control beside it, so a hook that answered False for everybody would fail the control.
- The move test puts the new parent on the document, so a hook that read the incoming parent would pass the move. The engineer says they broke the code that way and watched the test fail. I did not repeat that break-test.

**The gap:** no test covers the approver case (F1).

## NFR verification

| Dimension | Impact analysis said | What the code does | Finding |
|---|---|---|---|
| Performance | neutral to slightly worse, not measured | List: **one SQL condition** (a semi-join sub-select on `tabEmployee`), not a per-row lookup. Per document: about 2-5 small queries per hook call (`permitted_companies` and `permitted_branches` are each asked twice; Employee fallback `get_value` is not cached). No loop calls `has_permission` on these doctypes (grep: only `decide_gates`, at most 20 per bulk call). **No N+1.** | Agrees. Not measured (P3). |
| Security | improves | Closes the read on the record, the list, the File doors and `open_evidence` bill. Closes delete and move after submit. Values are escaped; field and operator names are whitelisted; empty `in` gives `1=0`. | Agrees. A parent share overrides the rule (F3). |
| Reliability | neutral; risk is decision 2 | Also creates the approver stall (F1) | **Worse than claimed** for Expense Claim approvers. Not flagged in the analysis. |
| Scalability | neutral | Sub-select is bounded; no loops | Agrees |
| Maintainability | improves | One rule instead of the inline copy; `_scope_conditions` gains an optional `user`. The 4 existing callers pass nothing (grep confirmed). | Agrees |
| Data integrity | improves | Proof stays on a submitted parent | Agrees |
| Compliance / privacy | improves | Need-to-know on proof photos and explanations; refusals log the document name only | Agrees (formal axis unreviewable, see top) |

The impact analysis's persona table says "Accounts users / Expense Approver: unchanged". That is true for a pure Expense Approver. It is **not** true for an Expense Approver who also holds an HR role (F1).

## Compliance verification

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| Need-to-know access to proof and claims (DPDP purpose limitation) | Parent `has_permission` and query hooks | `Reading` tests | Discharged |
| Proof kept as evidence of a decision | File hook, stored-parent check | `Keeping` tests | Discharged |
| Retention erasure still works | Administrator short-circuit, `_delete_files_of` | `test_alv641_hr_may_still_delete_and_the_retention_job_still_deletes` | Discharged |
| Refusals logged without personal data | `refuse()` in `open_evidence`; the File hook relies on Frappe's own error | none new | Partial. The engineer chose no new log line, and Surbhi was offered one. |

## What to delete
Nothing of substance. The change sits on the right rung: customisation, made of 4 hook lines, 2 functions and 1 widened hook, with no DocType and no migration. It also deletes the inline duplicate in `open_evidence`. The `_SQL_OPS` identity map and the unreachable table fallback (Nits) could go.

## What was done well
- **The rule sits on the parent, not on the File.** One check closes the record, the list, four file doors and the bill route, and the duplicate was deleted.
- **The move check reads the stored parent.** The engineer found that a PUT arrives with the new parent already set, and wrote a test that would catch the naive version.
- **Fail-closed by construction** in the query hook: an unknown triple or an empty list gives `1=0`.
- **Honest notes.** The relayed approval, the failed Administrator assertion and the un-run hrms modules are all stated, not hidden.

## Confidence and open questions
- **Must know (holds the push):** (1) the F1 count of affected Draft claims, and whether Surbhi wants the approver exemption; (2) the F2 count of HR logins with no company and no Employee, on dev and production.
- **Should know:** CI result on this branch after the rebase (settles F6).
- **Not checked:** the engineer's suite counts and HTTP results (no stack run); the query cost (not measured); whether `alvoraa_goals` or Server Scripts on live tenants read these doctypes as HR users.

Subtract pass: I removed a planned finding on `get_value("File", None)` for unsaved Files. The hook is only asked `write` or `delete` about a saved row, so I could not build a real failure from it.

---

## Round 2 (10 Dec 2026): review of the fixes

**Verdict: BLOCK, on one small fix.** The approver pass-through I recommended in round 1 (F1) judges the approver value the caller is *sending*, not the one stored. So any HR login can name itself approver of another company's draft claim and read it (R2-1). The fix is about three lines. Everything else in this round is sound.

**What I read.** Branch `slice/alv-636-641` at `2f64fd956`, rebased onto `origin/dev` `7f50b43f2` (fetched; it is an ancestor of HEAD). Fix diff read: `35aee0696..2f64fd956`. Frappe source read in `hrlocal-bench`: `api/v1.py` `update_doc`, `client.py` `save`, `model/document.py` `_save`, `handler.py` `upload_file`, `core/doctype/file/file.py` `get_permission_query_conditions`, `hooks.py`. hrms `expense_claim.json` (field and role settings).

**I ran no tests and started no stack.** The engineer's re-run counts are unverified by me. The one thing I checked: the module now holds 14 tests (`grep -c "def test_"`), which matches the claimed "14 OK" in count only.

### R2-1. Blocker, P1: an HR login can make itself the approver of any company's draft claim, and then read it and its bill

**Proven by reading the whole path. Not run.**

- **Setup:** an HR Manager or HR User who looks after company B only. A Draft Expense Claim of a company-A employee, whose name is known or guessed (names run in sequence).
- **What happens:**
  1. `PUT /api/resource/Expense Claim/<name>` with `{"expense_approver": "<own login>"}`, or the same through `frappe.client.save` or `set_value`.
  2. `update_doc` (`api/v1.py`) runs `get_doc` with no read check, applies the change, then calls `save()`.
  3. `save()` asks `check_permission("write")` on the document **as changed** (`document.py:584`).
  4. `scope_has_permission` (`expense_evidence.py:733`) sees `doc.expense_approver == user` and returns True. Their role has write on Expense Claim (`expense_claim.json`: HR Manager, HR User, Expense Approver and Employee all have write).
  5. The validate hook `keep_claim_approver` (`hr_api.py:2631`) only stops a claimant changing **their own** approver, so it returns early here.
  6. The PUT returns the whole claim. From then on the stored approver is this login, so the record, the list, `open_evidence(kind="bill")` and the File doors all let it in.
- **Why it is wrong:** it reopens exactly the cross-company read that ALV-636 closes, for every Draft claim. It also takes the claim away from its real approver. It leaves a trace (`modified_by`, the changed approver), but a trace does not stop a leak. The round-1 test could not catch this, because it sets the approver with `frappe.db.set_value` as Administrator.
- **Not worse than `dev` today**, where every HR login already reads everything. But it is a known bypass of the guard this slice ships, so it blocks.
- **Smallest fix:** in `scope_has_permission`, pass the approver only when the **stored** approver and the incoming one are both this user:
  ```python
  if (doc.get("doctype") == CLAIM and doc.get("name") and doc.get("expense_approver") == user
          and frappe.db.get_value(CLAIM, doc.name, "expense_approver") == user):
      return True
  ```
  - A new claim has no stored row, so `create` stays scoped.
  - The real approver's `decide_expense` still passes both the write and the submit checks.
  - The list clause needs no change: SQL already reads the stored column.
- **The test:** as `hr_b`, save company A's draft claim with `expense_approver = hr_b`. Expect a PermissionError, and the stored approver unchanged. Then break the fix and watch the test fail.

**The brief's question, "can an employee name an out-of-scope HR person?":** no, by reading. `keep_claim_approver` (registered at `hooks.py:693` as an Expense Claim `validate` hook) refuses a claimant who changes their own approver to anyone other than `expense_approver_for(employee)`, which is the one HR set on the Employee or Department. Only HR Manager and System Manager are exempt. So the claimant cannot choose who sees their claim. Only HR's own Employee or Department setup can, and that is legitimate. The abuse route is R2-1, by HR, not by the employee.

### R2-2. Security N1 File list filter: correct, and it cannot hide unrelated Files

**Proven by reading** `file_query_conditions` and Frappe's `file.py`.

- **Unrelated Files:** the clause starts with `ifnull(attached_to_doctype,'') not in ('Attendance Request','Expense Claim') or ...`. Every File that is unattached or attached elsewhere passes on that first test. A non-HR user gets `""`, so no clause at all. The test's own-file control checks this.
- **It works partly by operator order, and that is worth knowing.** Frappe's own File condition is an unbracketed `(is_private = 0) OR (unattached and own) OR (attached_to_doctype IN readable)`. Frappe joins hook conditions with `" and "` (`db_query.py:1182`). So the real WHERE is `A OR B OR (C AND ours)`. Ours narrows only the "readable doctype" branch, which is the branch HR's access comes through. The result is right today.
  - A **public** proof file (`is_private = 0`) would still be listed through A. Portal uploads are private (inferred from the test fixtures and the 081 upload helper; not traced for every Desk upload). And a public file is readable by URL anyway. Nit, P4.
- **Query shape on a site with many files:** the parent tests sit inside an `OR`, so MariaDB cannot turn them into a semi-join. It runs them as a subquery per row, but only for rows that reach that branch **and** are attached to one of the two doctypes. Each one is a primary-key lookup on the parent, then a primary-key lookup on `tabEmployee`. Other File filters (folder, attached_to) still use their indexes first. The cost is about two key lookups per proof-file row shown. This is inferred from the SQL shape; **not measured, and no EXPLAIN was run**. P3: worth one EXPLAIN on a copy with many proof files before release.
- **CXO:** System Manager still gets `name != ''` from the helper, so a CXO File list carries the subqueries too. That is cost with no effect: the round-1 Nit, now on one more doctype.

### R2-3. Security N2 create block: correct for the doors that matter

**Proven by reading.**

- On `create` the hook reads the parent named on the new File. That is right, because no stored row exists yet.
- A signed-in user's `upload_file` saves with `ignore_permissions = False` (`handler.py`), so its `File.insert` asks `create` and reaches the hook. `POST /api/resource/File` goes the same way.
- Parentless files are untouched, because the `parent[1]` guard needs a parent name.
- HR User is still not in the File hook's `HR_ROLES`, so an HR User adding proof to a submitted request is refused. That is the existing pattern; noted in round 1.

### R2-4. Doc corrections: done

- The share note in 03 now says the right thing (my F3 is closed).
- 00 and 03 now quote Surbhi's approval "as quoted by the coordinator". I still have not seen her own message. That is not a code finding, but she should confirm it before a push.
- The 081 explanation (the proof switched off on the wrong company) is specific and checkable. Round-1 F6 is closed **on the engineer's evidence, not mine**.

### Still open from round 1
- **F2** (HR logins with no company see nothing): still needs the `logins_losing_rows.py` count on dev and production, with Surbhi.
- **F4** (own records outside own scope): tracked, P3.
- **F5** (two hrms modules never run, in CI or here): still not run. The security review asks for them before release too.
- Security N3 and N4 were ticketed by the coordinator. I did not review them.

### What was done well (round 2)
- The File filter adds to Frappe's rule instead of replacing it, and passes every unrelated File on its first test.
- The create block reads the parent from the new file, and the move block still reads the stored row. Each door uses the source that cannot be faked for that door.
- Each new guard has a refusal with a working control beside it, and the engineer reports break-tests for all four.

### Subtract pass (round 2)
Removed a draft finding about `upload_file` skipping the create check. Reading `handler.py` showed it does not skip it for a signed-in user.

## Round 2 follow-up (11 Dec 2026)

**Verdict: SHIP** on the round-2 Blocker. It is closed. This is advice; Surbhi decides. Round-1 items F2, F4 and F5 above are still open and unchanged.

Read: worktree `.claude/worktrees/alv-636-641`, branch `slice/alv-636-641` at `533c85f62`. Commits read: `86dcf0c52` (code + test), `533c85f62` (notes). Nothing was run. No containers were used.

1. **The Blocker is closed in code (proven by reading).** `expense_evidence.py:736-738` now reads the stored `expense_approver` with `frappe.db.get_value`, and only when the document has a name. A PUT that names the HR login as approver no longer passes the write check, so the save is refused. I checked the other three ways in:
   - List: `scope_query_conditions` (line 767) is SQL on the stored column. It never saw the incoming value.
   - File rows: `file_query_conditions` reuses that same SQL. Stored value only.
   - `open_evidence` (line 676) calls `frappe.has_permission` with the parent *name*, so the hook reads the stored row.
2. **The new test fails if the fix is reverted (inferred from reading; not run).** The HR Manager role has write at level 0 on Expense Claim (`hrms/hr/doctype/expense_claim/expense_claim.json`). So the scope hook is the only thing that can refuse `hr_b`. With the old code, `doc.get("expense_approver") == hr_b` returns True. Then the first `assertFalse` fails, and so does the unsaved-claim `assertFalse`. The test can fail for the right reason. I did not run the break-test myself.
3. **The fix opened nothing new (proven by reading, except where marked).**
   - The real approver still gets the pass, because it now comes from the stored value. The F1 test sets that value with `db.set_value` and still expects read, list and decide to work.
   - Nothing else that grants access reads the approver from the incoming document. I grepped `expense_approver` across `alvoraa_portal`. `decide_expense` (`hr_api.py:2671`) reads a document it loaded from the database. `drop_old_approver_share` only ever removes a share. `hr_api.py:2641` is a refusal, not a grant.
   - A new, unsaved claim no longer gets the pass. It falls through to the normal company scope check on `employee`, so nobody who should create a claim loses that right. **Inferred.**
   - **Not checked:** an insert whose request body sets `name` to the name of an existing claim. Frappe checks `create` before it gives the claim its name, so in that case the hook would read the other claim's stored approver. That pass only reaches someone who is already the approver of that other claim, and the insert should then fail as a duplicate. **Inferred low risk. No finding raised.**

Subtract pass: I removed a draft note about hrms having its own Expense Claim permission hook. A hook in that list can only refuse, never grant, so it does not change the verdict.
