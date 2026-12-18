# 179 KPI self-approval block (ALV-692): impact analysis and strategy

**Status: analysis only. No code written. Waiting for Surbhi's approval and the answers in section 12.**
**Risk tier: 1** (who can change what; scores that feed pay-related reviews; personal data).

**What I read.** `origin/dev` at `0476d26a1` (fetched 14 Dec 2026), read with `git show`. `origin/main` is `c9c4c3c2d`. No worktree built yet (analysis only; one will be made from `origin/dev` for the build). I did not use the shared checkout. Frappe source read in the container `hrlocal-bench` (read only): it reports **v16.33.1** today, but memory says 16.35.0 on 6 Dec. I do not know which version production runs. Every Frappe fact below is from v16.33.1 `[proven on that version]`. I touched no `a176-*`, `alv659-*` or `gci-*` container.

Labels: **[proven]** I read the line or ran it. **[inferred]** follows from code I read, not run. **[not checked]** said so.

---

## 1. Bad news first

1. **The guard cannot be a permlevel.** Frappe skips permlevel checks when the code sets `ignore_permissions`, and for Administrator, and otherwise it silently resets the value instead of refusing (`document.py` `validate_higher_perm_levels`, lines 1020-1030) **[proven]**. Our own portal writers save with `ignore_permissions=True`. So a permlevel would protect nothing on the paths that matter, and would hide the refusal on the one path it does cover. Section 5.
2. **A guard on the document cannot police two portal endpoints.** `submit_goal_update` and `set_goal_progress` set `flags.ignore_validate = True` and `flags.ignore_validate_update_after_submit = True`. For a **submitted** goal, Frappe then skips `before_update_after_submit` entirely (`document.py` 1407-1408) **[proven]**. So for those two endpoints the fix has to be inside the endpoint, not in a hook. Section 4, items W3 and W4.
3. **`submit_goal_update` is a live hole through the portal, not only through REST.** The employee types a value. The server writes `actual_progress` and `progress_pct` from it straight away, before anyone approves (`goals_api.py` 1184-1186) **[proven]**. Typing 999 on a goal makes it 100%. The old-model score reads `progress_pct` (`performance_api.py` ~1505-1512) **[inferred: I saw the grep line, I did not read the function]**. This needs Surbhi's decision (Q1). It is the same field family as ALV-692, so I recommend closing it here.
4. **`set_goal_progress` lets a goal's owner type their own progress.** `goal.owner == frappe.session.user` is enough (`goals_api.py` 916-917) **[proven]**. For a goal the employee created, the owner is the employee. 178 SEC-6 says "works as today" on a goal with no measures. Decision needed (Q2).
5. **The "approved" fields of Goal Evidence are not even `read_only`** (`goal_evidence.json`) **[proven]**. An employee who can write the goal can set an evidence row to Approved, and the hourly `recalculate_all_progress` job then turns it into progress. 178's SEC-3 lists it; Surbhi's brief did not. I include it. It is the same hook.
6. **The "one security line" in 178 SEC-3 exists only on dev.** The fix for the silent `security.log` (ALV-391, `15c716f6`) is on dev, not production **[from memory, not re-checked today]**. And the log holds about 2 MB, then rotates. The refusal itself works either way. The line is only a trail.
7. **`goal_checkins.py` (176) is NOT on `origin/main`** **[proven: `git cat-file` fails on main]**. I must not import `_leavers` or `_in_hr_scope` from it, or 179 breaks on main. Section 7 and Q3.
8. **Test and demo blast radius is large.** About 13 test files and 3 demo scripts insert KPIs or goals with `actual_value`, `actual_progress`, `progress_pct` or approved rows (section 6). A guard with no exemption fails every one of them until each sets the new flag. That is deliberate and mechanical. It is also most of the diff.

---

## 2. What the slice must do (Surbhi's wording, plus two additions)

The server refuses any save, through Desk, REST, `frappe.client` or a whitelisted method, that lets a person approve their own reading, or set an approved value on their own KPI or Individual Goal. Approval stays possible only through the approve path, for the real, Active manager line or HR in scope, never the subject.

Fields covered:

| Doctype (row) | Fields frozen unless the server's own flagged code writes them |
|---|---|
| KPI Progress Log (child of KPI) | `approval_status`, `approval_comment`, `approved_by`, `approved_on` |
| Goal Progress Update (child of Individual Goal) | same four |
| Goal Evidence (child of Individual Goal) | `validation_status`, `approved_by`, `approved_on` (added; same hole, same hook) |
| KPI | `actual_value`. `attainment_pct` is not independently writable: `validate_kpi` overwrites it from `actual_value` on every save (`kpi.py` line 90) **[proven]**, so guarding `actual_value` covers it. |
| Individual Goal | `actual_progress`, `progress_pct` |
| **Approved rows (the 2a addition, section 3)** | `value` and `log_date` of an Approved reading (`extracted_date` and `value` for evidence); the row cannot be removed |

Reading of "actual_value once approved" in the brief: I take it to cover both the **KPI's** `actual_value` and the **reading's** `value`. If Surbhi meant only one, say so.

---

## 3. The 2a finding (edit an approved reading's value or date): same guard?

**Yes, same hook, same comparison, one more rule.** Not a second mechanism. **[proven]** the holes exist: in `kpi_progress_log.json` and `goal_progress_update.json`, `value` and `log_date` have no `read_only`, and the review counts approved rows by `log_date` and sums `value` (`review_items.py` 557-580, from 178's own read). **[inferred]** an approved 8 can be saved as 10 with the row still Approved, through the same REST update that is open today.

The rule: *in an existing row whose stored status is Approved, `value` and `log_date` must equal the stored ones, and the row must still be there.* Same before-versus-after compare of child rows that the guard already does for the approval fields.

"Except through a fresh approval" means: to correct an approved reading, the manager **Rejects** it (flagged path, the live number moves back) and the person logs a **new** reading, which is Pending and gets its own approval. I read no endpoint that edits `value` or `log_date` of an existing row: the only writers are `append` (log) and the approve loop **[proven by grep of `progress_log` and `progress_updates` in `*.py`/`*.js`, excluding tests, demo and hrms]**. So the rule breaks no legitimate flow.

Not covered by this rule, and I will not widen it silently: deleting the **whole KPI** (`delete_kpi`, `performance_api.py` 2610) removes its approved readings. That is 178's question Q-A and a different lever. Left for Surbhi.

Editing a **Pending** row's `value` stays allowed. A manager could approve a different number than the one first logged. Not in scope. **[not checked]** whether the approval card shows the value at the moment of approval; I note it for the reviewer.

---

## 4. Every writer of these fields (grep on `origin/dev` `0476d26a1`)

Command: `git grep` for `approval_status|approved_by|approved_on|actual_value|actual_progress|progress_pct|validation_status` in `*.py`, excluding `hrms/hrms/*` (upstream) and, in the second pass, tests. Test and demo counts are by file.

**Production writers (these decide what gets a flag):**

| # | Writer | What it writes | Who calls it | Needs |
|---|---|---|---|---|
| W1 | `performance_api.approve_kpi_update` (579-604) | row approval fields, `actual_value` through `_move_live_number` | manager or HR, `save(ignore_permissions=True)` | **flag** |
| W2 | `goals_api.approve_goal_update` (1229-1264) | row approval fields | manager or HR, `ignore_validate`, `ignore_permissions` | **flag** (the guard is skipped for a submitted goal anyway because of `ignore_validate`; the flag still matters for a draft goal) |
| W3 | `goals_api.submit_goal_update` (1155-1201) | new Pending row **and** `actual_progress`, `progress_pct` from the typed value | the employee (or HR in scope) | **decision Q1** |
| W4 | `goals_api.set_goal_progress` (912-942) | `actual_progress`, `progress_pct` typed | owner, or HR in scope | **decision Q2**, then flag |
| W5 | `controllers/goal.recalculate_progress` (73-101) | `actual_progress`, `progress_pct`, `status`, `trajectory` | `approve_evidence`, whitelisted `goal_api.recalculate_progress`, hourly job | **flag** |
| W6 | `controllers/evidence.approve_evidence` / `reject_evidence` (118-140) | `frappe.db.set_value` on the row (no save, so no hook runs) | manager or HR | none (bypasses hooks by design) |
| W7 | `performance_api.log_kpi_progress` (484-526) | new Pending row only; `actual_value` untouched | the owner | none (passes G1) |
| W8 | `goal_api.upload_evidence` (alvoraa_goals `api/goal_api.py` ~60-100) | new Pending evidence row; `goal.save()` | the owner | none (passes G1) |
| W9 | 178's new code (recalculate on approve, reject, add, cancel; the hourly job) | the same live fields | server | **flag**; 178 AC-19 and AC-32 run with 179 present |
| W10 | `review_items` write-back / `refresh_copies_of` | reads approved rows; writes the review's own copy, not these fields | server | none **[inferred; I did not read every write in the 1,900-line file]** |
| W11 | `review_backfill.py` | reads `actual_value`; writes review rows | one-off script | none **[inferred]** |

**Readers only** (no change): `cumulative_kpi_readings_check`, `growth_api`, `inbox_api`, `home_api`, `hr_api`, `scheduled_jobs`, `goal_checkins.py` (its header says it writes nothing to the goal).

**Demo seeds (run by hand, not in a request):** `demo/pp_jewellers/seed_performance.py` (inserts KPIs with `actual_value`, Approved readings, evidence with `approved_by`), `demo/seed_goals.py` (inserts goals with `actual_progress` and `progress_pct`, KPIs with `actual_value`), `demo/setup_performance.py` (`progress_pct`). Each insert needs the flag.

**Tests that write these values** (13 files, by name): `test_goal.py`, `test_alv589_independent_audit.py`, `test_growth_screen_045.py`, `test_send_self_review_045.py`, `test_goal_cycle_035.py`, `test_numbers_match_035.py`, `test_portal_security_010.py`, `test_review_copies_010d.py`, `test_review_fixround_010d.py`, `test_review_outside_010d.py`, `test_review_page_010d.py`, `test_review_screens_010d.py`, `fixtures/performance_tree.json` (loaded by several). Plus `make_browser_probe.py`. Some of these may not insert through `doc.insert`; the exact set that breaks is **[not checked]** until the build runs them. The test engineer owns the fix.

**Doors with no hook, so not covered by a document guard:** `frappe.db.set_value`, raw SQL, `db_set`. Server code may use them (W6). A request cannot reach them for these doctypes: I read `frappe/client.py` (`set_value`, `save`, `insert`, `bulk_update`, child-row insert) and `frappe/api/v1.py` (`create_doc`, `update_doc`): all go through `get_doc(...).save()/insert()` **[proven]**. Other whitelisted Frappe methods (Data Import, bulk update desk tool, workflow): **[not checked one by one]**; the HTTP tests will try `frappe.client.set_value`, `save`, `insert` and `bulk_update`.

**A request cannot set the flag [proven]:** `"flags"` is in `RESERVED_KEYWORDS` (`base_document.py` 1598-1607), and `update()` skips reserved keys. So `frappe.get_doc(dict)`, `doc.update(...)`, `client.insert`, `client.save`, `set_value` and `v1.create_doc` cannot carry it. `bulk_update` and `v1.update_doc` also pop it by hand.

---

## 5. Validate-hook guard versus permlevel (which is safer)

| | Permlevel on the fields | `before_validate` / `before_update_after_submit` guard (like `kpi.refuse_rating_changes`) |
|---|---|---|
| When code sets `ignore_permissions` | **Skipped.** `validate_higher_perm_levels` returns at once **[proven]**. Every one of our portal writers does this | Still runs. `before_validate` runs even with `ignore_validate` for save and submit **[proven, `document.py` 1403-1408]** |
| Administrator | Skipped **[proven]** | Runs (no exemption, same as SEC-2) |
| What the caller sees | **Nothing.** The value is quietly put back and the save looks successful (memory `frappe-read-only-not-enforced-on-save`) | A clear refusal, HTTP 403, one security line |
| Legitimate server writers | A writer without the level has its write **silently dropped**. The approve path would stop approving with no error | A flag on the document says "this is the server's own code" |
| Child rows | Uses the parent's permission rows. Needs new rows on KPI and Individual Goal | Compares child rows against the stored copy |
| Tenant-made permission rows | A tenant's own Custom DocPerm changes who holds the level. DTC's 18 hand-made rows are on **Employee** only (memory `dtc-handmade-permlevel-rows`; not on KPI or Goal that I know of: **[not checked in any tenant's database]**; DTC has 0 KPIs) | Not affected by permission rows |
| Migration | Needs a doctype sync and a migrate | Code only |
| Reader order trap | Level numbers are not a scale (memory `frappe-permlevel-order-and-setters`). KPI already has level 1 = HR read | n/a |

**Verdict: the hook guard is safer, and a permlevel adds nothing on top of it.** I recommend no permlevel at all. Not both: a permlevel would add the silent-reset trap with no extra protection.

Gaps the hook guard still has, said plainly:
- It does not run for a **submitted** goal saved with `ignore_validate` (bad news item 2). Those paths are our endpoints, fixed in the endpoint.
- Frappe already refuses a request's change to a non-`allow_on_submit` field on a submitted goal; none of the fields above has `allow_on_submit` **[proven in the JSON]**. So a REST edit of a *submitted* goal's `progress_pct` is probably already refused by Frappe **[inferred, not run]**; the draft-goal case is the open one. The HTTP test covers both states.
- `read_only: 1` stays as a display flag. It is not a control.

---

## 6. Impact analysis

### 6.1 Functional: cross-module reach (grep counts above)

| Module | Reach |
|---|---|
| `alvoraa_goals` | Two hooks added in `hooks.py` (KPI `before_validate`; Individual Goal `before_validate` and `before_update_after_submit`, both already carry `enforce_definition_lock`). One new small function. `controllers/goal.recalculate_progress` sets the flag. |
| `alvoraa_portal` | `approve_kpi_update`, `approve_goal_update`, `set_goal_progress`, `submit_goal_update` (W1-W4); the caller checks in section 7. Portal screens: the approval card and Goals page read, do not write these fields, so no screen changes **[inferred]**. |
| `hrms` (upstream) | No change. `PMS KPI`, `PMS Goal Progress Update` are HRMS's own doctypes; ours are `KPI` and `Goal Progress Update` **[proven: separate JSON files]**. I read nothing that writes ours from HRMS. |
| `hrms/alvoraa_hr_core/access.py` | Used (`refuse`, `refuse_own_decision`, `employee_in_scope`, `permitted_companies`). Not edited (hot, shared). |
| `erpnext` | No reach. |
| DTC and Grace | 0 KPIs and 0 goals (from slice 178 DevOps section 1, read-only count 14 Dec). Nothing to break. Demo site has 19 KPIs. aahr, teemac, tft **[not checked]**. |
| DTC's hand-made permlevel rows | Not touched. No permlevel is added, so they cannot clash. |

### 6.2 Personas

| Persona | Today | After |
|---|---|---|
| Employee | Can approve own readings and type own score through REST/Desk. In the portal can push a number onto own goal before approval | Cannot. Logs Pending readings and sees "waiting for manager". Portal screens look the same |
| Manager | Approves reports' readings. A Suspended or relieved manager still can (no Active filter) | Only while Active and the person's current `reports_to`. Cannot approve own reading |
| HR | Any HR-role or System Manager login can approve for **every** company (`permitted_companies` returns all for System Manager) | HR Manager or HR User only, in company and branch scope, not a leaver. System Manager alone cannot approve. System Manager with an HR role is held to their Company permissions (176 rule) |
| CXO (System Manager) | Approves anything, anywhere | Same as HR above: no approving by role alone |

HRMS domain: appraisals (the live number feeds old-model scores; 178 moves to approved readings only). Leaves, attendance and payroll: no reach **[inferred]**.

### 6.3 The seven non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Neutral** | One compare per save of a KPI or goal: loads the stored copy (`get_doc_before_save` is already loaded by Frappe; fall back to one `get_doc` as `refuse_rating_changes` does). No new list query. Rows per KPI are tens. Approver check adds 2-3 single-row reads per approval |
| Security | **Improves** | Closes the live P0 and the row-edit hole; no `ignore_permissions` added; approver rules tightened (Active, scope, leaver) |
| Reliability | **Neutral, with one risk** | Risk: a legitimate server writer I missed gets refused and an approval or recalculation stops. Fails loudly (403 plus log), not silently. Controlled by the writer table in section 4 and the build-time test that runs every writer |
| Scalability | **Neutral** | Per-document, no loop over headcount. The hourly job calls `recalculate_progress` once per active goal already; it gains one flag line |
| Maintainability | **Improves** | One function, one flag name, one table of field names. Debt: tests and seeds must set the flag |
| Data integrity | **Improves** | Approved readings become immutable except by Reject and re-log; the live number cannot drift from approved rows. No migration. Existing data is not changed. Forged rows already in a tenant database are **not** found by the guard; section 9 gives the read-only check |
| Compliance / privacy | **Improves** | DPDP s.8(3) accuracy of data used for decisions; makes the DPA line 658 sentence ("no self-rating or self-approval") true. No new personal data stored or logged. The refusal line carries document name, user id, rule: no names, values or comments |

Other duties:
- **Observability:** each refusal = one `log_refusal` line (rule `SEC-3`, endpoint, doctype, name). Appears on dev only until ALV-391 is on main **[from memory]**. The approver refusals reuse existing rule ids.
- **Accessibility, i18n:** no screen change. The refusal sentence is wrapped in `_()` and says what to do next: *"This reading can only be approved by the person's manager or HR, from the approvals list. You cannot approve or change your own."* Frappe `frappe.throw` strings elsewhere in these files are not wrapped; I follow the wrapped form in new text only.
- **Upgrade-safety:** hooks and our own app code only. Nothing in `apps/frappe`, `apps/hrms` upstream.

---

## 7. Strategy: the smallest approach

**Ladder rung: customisation of an existing hook** (a new function on `before_validate` and `before_update_after_submit`, the same shape as `kpi.refuse_rating_changes`). **Rejected cheaper rungs:** *already there* — `read_only` protects nothing (proven); *configuration* — a permlevel is configuration, but it is skipped for `ignore_permissions` and Administrator, and resets silently (section 5); a role-permission change (take `write` from Employee) would stop employees editing their own KPI definitions, which they may legitimately do, and does nothing for HR or manager saves. **Rejected dearer rungs:** new DocType, new app, background job, cache, new field. None is needed.

### 7.1 The guard (one function, two hooks)

One small new module `alvoraa_goals/controllers/approval_lock.py` (about 60 lines), with `refuse_self_approval(doc, method=None)`:

- Return at once if `doc.flags.alvoraa_approval_write` is set. (Document flag; a request cannot set one.) The name is mine to choose and 178 reuses it.
- **G1, new rows** (not in the stored copy; and for a new document, all rows): `approval_status` must be Pending or blank; `approval_comment`, `approved_by`, `approved_on` blank. Evidence: `validation_status` Pending or blank; `approved_by`, `approved_on` blank.
- **G2, existing rows**, matched by row `name`: the approval fields equal the stored ones. If the stored status is Approved: `value` and `log_date` equal the stored ones (evidence: `value`, `extracted_date`), and the row still exists.
- **G3, parent fields:** KPI `actual_value`; Individual Goal `actual_progress` and `progress_pct`: equal to stored (a new document: zero or blank).
- On a breach: `access.refuse(_("..."), "SEC-3", "approval lock", doctype, name)`. 403, one line, nothing saved. No role is exempt, Administrator included. A repair script sets the flag on purpose.

Hooks in `alvoraa_goals/hooks.py`: KPI `before_validate` (list, add one). Individual Goal `before_validate` and `before_update_after_submit` (both exist; each becomes a list). Goal Evidence and the two progress tables are children, so the Individual Goal and KPI hooks see them. **[inferred]** row names for brand-new rows may be unset in `before_validate`; the guard treats "not in the stored copy" as new. The test covers a new row and an existing row.

### 7.2 The flag, set only by server code

Add the one line `doc.flags.alvoraa_approval_write = True` to: W1, W2, W5, W9, W4 (after Q2), W3 only if Q1 = (a). Seeds and tests set it per insert. **No new flag for `log_kpi_progress` or `upload_evidence`** (Pending-only rows pass G1).

### 7.3 Approver rules (SEC-4, which is in Surbhi's goal)

In `approve_kpi_update`, `approve_goal_update` and `can_validate_evidence` (used by approve and reject evidence), replace the caller test with one rule, in one place, used by all three. Three real uses, so a shared function is justified:

1. The caller's Employee record is looked up with `status = "Active"` (today no status filter: `performance_api.py` 577, `goals_api.py` 1240 **[proven]**).
2. **Manager:** subject's current `reports_to` equals the caller's Active Employee, and the subject is not the caller.
3. **HR:** the caller holds HR Manager or HR User (not System Manager alone), the caller is not a leaver (Employee record present and not Active), and the subject is in scope by company and branch. System Manager or Administrator **with** an HR role is held to their own Company permissions, not "every company".
4. `refuse_own_decision` stays first.

`goal_checkins.who_may_read` and `_in_hr_scope` already hold rules 2-3, but that file is dev-only (bad news item 7). **Recommendation:** write the 15-line rule locally in the new module, using `access.employee_in_scope`, `access.permitted_branches` and `Company` User Permissions, with a comment pointing at `goal_checkins._in_hr_scope`. Label: **temporary debt**, a copy of a rule that 176 owns; remove when 176 is on main. The alternative is to wait for 176 to reach main and import it (Q3).

### 7.4 What I will not do

No permlevel. No new field, DocType, patch or migration. No change to `access.py`. No change to `Goal Check-In` rules. No change to `review_items` or the score maths. No change to evidence approval's `db.set_value` (it bypasses hooks and is already gated by `_assert_can_validate`). No fix for `hr_generate_appraisals` company scope (178 SEC-7).

### 7.5 Files I expect to change (parallel-work check)

| File | Change | Who else |
|---|---|---|
| NEW `alvoraa_goals/controllers/approval_lock.py` | guard function, approver rule | nobody |
| `alvoraa_goals/hooks.py` | 3 hook lines (hot file; the two Individual Goal and KPI keys) | **178** will add its own hook lines here; slice 179 lands first. Rebase before commit |
| `alvoraa_goals/controllers/goal.py` | one flag line in `recalculate_progress` | **178** edits this function (R6). Land 179 first, or ask |
| `alvoraa_portal/performance_api.py` | flag in `approve_kpi_update`; approver rule | 178 edits the same file (many lines) |
| `alvoraa_portal/goals_api.py` | flag or fix in W2-W4; approver rule | 176/178 touch it |
| `alvoraa_goals/controllers/evidence.py` | `can_validate_evidence` uses the shared rule | nobody known |
| tests (about 13 files, plus a new HTTP test file) and 3 demo scripts | one flag line per insert | test engineer; `demo/` has a `merge=ours` driver |
| `docs/product/legal/data-processing-agreement-template.md` line 658 | correct only after this ships; wording to be agreed | Surbhi |

**Plan:** fetch before building; the `.claude/work-in-progress.md` board shows no row for 179 or 178's code **[proven: read the file's listed rows; none mention goals]**; the other sessions (176, 178 designs) hold docs, not code on these lines, as far as the board and git status show. Slice 179 ships first, then 178 rebases on it. I will confirm with Surbhi before editing `hooks.py`.

**Order (thin vertical slice):** (1) the guard and its hook, with the Employee-saves-own-KPI refusal proven in HTTP; (2) flags on W1, W2, W5; (3) the Q1/Q2 decisions; (4) approver rule; (5) tests and seeds.

---

## 8. Architecture diagram: where each server guard sits

```mermaid
flowchart TD
    subgraph Doors["Every door a save can come through"]
        D1["Desk form / list edit"]
        D2["REST: PUT /api/resource/KPI, Individual Goal"]
        D3["frappe.client set_value / save / insert / bulk_update"]
        D4["Portal endpoints: log_kpi_progress, submit_goal_update, upload_evidence"]
        D5["Portal approve: approve_kpi_update, approve_goal_update, approve/reject_evidence"]
        D6["Portal typed value: set_goal_progress"]
        D7["Hourly job and 178 recalculation"]
        D8["Demo seeds and repair scripts"]
    end

    A5{"G0 approver rule (new, section 7.3)<br/>Active manager line, or HR role in company+branch scope,<br/>not a leaver, never the subject, SM alone refused"}
    D5 --> A5
    A5 -->|"refused: 403 + log line"| X1["Nothing saved"]
    A5 -->|"allowed"| F["server sets doc.flags.alvoraa_approval_write"]
    D6 -->|"Q2: refuse the subject, then"| F
    D7 --> F
    D8 -->|"sets the flag by hand"| F
    D4 -->|"Pending rows only, no flag"| S
    D1 --> S
    D2 --> S
    D3 --> S
    F --> S

    S["Document.save / insert"]
    S --> H1["before_validate: refuse_self_approval (NEW)<br/>runs even with ignore_validate and ignore_permissions<br/>KPI, Individual Goal (draft)"]
    S --> H2["before_update_after_submit: refuse_self_approval (NEW)<br/>Individual Goal (submitted)<br/>NOT run when ignore_validate is set, so D4/D6 fixed inside the endpoint"]
    H1 --> G{"flag set?"}
    H2 --> G
    G -->|"yes: skip"| OK["save continues: validate_kpi recomputes attainment"]
    G -->|"no: G1 new rows Pending only<br/>G2 approval fields and Approved rows frozen<br/>G3 actual_value, actual_progress, progress_pct unchanged"| C{"any breach?"}
    C -->|"yes"| X2["refuse: 403, rule SEC-3, one security line, nothing saved"]
    C -->|"no"| OK
    OK --> DB[("DB: KPI, Individual Goal, child rows, Version history")]

    DB -.->|"hooks do NOT run"| W6["approve_evidence db.set_value (server only, gated by _assert_can_validate)"]
    PERM["No permlevel added: skipped for ignore_permissions and Administrator, silently resets"] -.-> S
```

---

## 9. How each requirement is met and tested

All tests: synthetic people only; empty-site safe (no reliance on existing data); break-tested before I call them evidence (commit first, remove the hook, watch exactly that test fail, restore). Over HTTP means the pattern in `test_goal_checkins_qa_176.py` (`TestOverHttp`: werkzeug `Client(application)`, real login, CSRF token), because an in-process call skips the method check, CSRF and the hooks.

| # | Requirement | How it is met | Test |
|---|---|---|---|
| R1 | Employee cannot approve own reading | G2 on `approval_status`, `approved_by`, `approved_on`, `approval_comment` | **HTTP**, plain Employee who created the KPI: `PUT /api/resource/KPI/<n>` setting a Pending row Approved with self as approver: 403, row still Pending, one security line. Also `frappe.client.set_value` on the child row, and `frappe.client.save` |
| R2 | Employee cannot set own value | G3 on `actual_value` | HTTP: `PUT` `actual_value`: refused; KPI attainment unchanged. Insert a new KPI that arrives with `actual_value` or an Approved row: refused |
| R3 | Goal progress | G3 on goal | HTTP, **draft and submitted** goal: `PUT` `progress_pct`, `actual_progress`: refused. Goal Progress Update row set Approved: refused. Evidence row set Approved: refused |
| R4 | 2a: approved row edit | G2 (value, date, removal) | HTTP: approved 8 edited to 10: refused; date moved: refused; row removed: refused; a Pending row's value edited: allowed (proves the guard is not over-wide) |
| R5 | Approval still works | flag in W1, W2 | Manager approves: row Approved, live number moves, score moves. **Break-test the dangerous silence:** with the hook in place and the flag line removed from W1, the approval must fail loudly (not appear to succeed) |
| R6 | Other writers still work | flags in W5, W9, hourly job; Pending-only paths | `log_kpi_progress`, `upload_evidence`, `approve_evidence`, whitelisted `recalculate_progress`, `recalculate_all_progress` each run once and the stored result is checked (a silent reset passes tests that only check the refusal) |
| R7 | Approver: subject, manager, HR | section 7.3 | Subject with HR and System Manager roles approving own reading: refused. Suspended manager: refused. HR leaver: refused (break-test this one). System Manager alone: refused. System Manager with HR role and Company permission for B only, subject in A: refused. HR of company A, subject in B: refused. Direct manager and in-scope HR: approved. Branch limit on HR: respected |
| R8 | Q1/Q2 outcomes | endpoint | per decision |
| R9 | No personal data in logs | `log_refusal` carries user id, doctype, name, rule | grep the captured log line for the person's name and the typed value: absent |
| R10 | Pin test | one test named for ALV-692 that fails if the hook is dropped from `hooks.py` (reads the hook dict) | so a bad merge fails CI |

Existing-data check (breach readiness, not shipped code): a read-only query to find readings already approved by their own subject: child rows with `approval_status = 'Approved'` whose `approved_by` equals the `user_id` of the parent's `employee`, for KPI Progress Log and Goal Progress Update, plus evidence. Run on the demo site (19 KPIs) and, with Surbhi's word, on aahr, teemac and tft. I have not run it. DTC and Grace have no KPIs.

I will run: the new module's tests, then each of the 13 test files above one at a time (the shared bench, one run at a time), plus `test_portal_security_010.py`, `test_goal_checkins*.py` and the ALV-580 file as neighbours. I will state what I ran and what it said.

---

## 10. Item 0.4 (HR in one company reads every company's goals and KPIs in Desk): in this slice or not?

**The finding is real in the code [proven]:** `employee_query_conditions` returns no condition for anyone holding System Manager, HR Manager or HR User (`FULL_ACCESS_ROLES`), and `has_employee_permission` returns True for **every** permission type, including write and delete, for the same roles (`permissions.py` 122-162). Nothing narrows by company. Whether this matches your "0.4" text word for word: I did not find a "0.4" heading in the 178 documents, so I worked from your description.

**My recommendation: not in 179. Make it its own small slice straight after.** Reasons:
- Different mechanism: it changes **who sees which rows** (`permission_query_conditions` and `has_permission`, shared by two doctypes). 179 changes **which fields can change**. Mixing them makes the review and the rollback harder, and 179 is meant to be the quick P0 fix.
- Different risk: narrowing reads changes what multi-company HR sees today, on every tenant with more than one company. That needs its own look at who relies on it (portal reports, exports). **[not checked]**
- 179 does not make it worse. After 179, an HR user in company A can still *read* company B's goals in Desk, and can still *write* B's KPI **definition** fields (target, weight) through REST, because the guard covers approval and value fields only. That is the part to tell Surbhi: **179 closes self-approval, not cross-company editing.** 178 SEC-5 (definition lock after approval) and the 0.4 slice cover that.
- The approver scope in 7.3 is in 179 because it is part of "who may approve" and uses the same rule.

If Surbhi wants it in 179 anyway: it is about 15 more lines (apply `access.permitted_employee_filters` for HR roles in both functions, keeping the System Manager Company-permission rule) plus tests for two companies. I would then add one more NFR line: Performance unchanged if done as one grouped filter, not per row.

---

## 11. Risks and consequences nobody asked about yet

1. **A missed writer breaks approval or recalculation.** Loud failure, not silent. Controlled by the writer table and R6.
2. **No exemption for Administrator.** A repair script must set the flag. That is the same rule as `RATING_REPAIR_FLAG`. A repair done by hand in Desk is refused. Deliberate; a labelled trade-off.
3. **HR can no longer correct a typo in `actual_value` or `progress_pct` from Desk.** They Reject the reading and the employee re-logs. (HR's typed-progress path `set_goal_progress` stays, per Q2.)
4. **The guard is the last line for REST only; the portal endpoints need their own line (W3, W4).**
5. **Production.** The same code is on `origin/main` (178 diffed it). The fix reaches production only through dev, then main, each on Surbhi's word. Until then the hole is live on production **[inferred]**. No client data at risk found today.
6. **DPA line 658** stays false until this is on main. I will not edit the legal text without Surbhi's wording.
7. **Version drift:** bench Frappe is v16.33.1, memory says 16.35.0. If production runs a different version, I will re-check `validate_higher_perm_levels` and `run_before_save_methods` on it. **[not checked]**

---

## 12. Questions for Surbhi (recommendations, not decisions)

| # | Question | My recommendation | If you say nothing |
|---|---|---|---|
| Q1 | `submit_goal_update` writes the goal's progress from a **Pending** update. Keep that (and flag it), or stop it and move the number only when a manager approves (like KPIs do)? | **Stop it.** Move the live number on approval (latest approved value). Dashboards lag until approval. Aligns with 178 R5 | I will not flag it (that would legalise the hole) and I will wait for your answer before building W3 |
| Q2 | `set_goal_progress`: may the goal's own person type their own progress on a goal with no measures? | **No.** Refuse the subject; manager and HR in scope still can. One line | Leave as today and record it as open debt |
| Q3 | The approver rule: copy 15 lines from 176 now, or wait until 176 is on main and import it? | **Copy now**, remove later. 179 must not wait | Copy |
| Q4 | Include Goal Evidence's approval fields (not in your list)? | **Yes**, same hook, 3 more field names | Include |
| Q5 | "actual_value once approved": the KPI number, the reading's value, or both? | **Both** | Both |
| Q6 | Item 0.4 in this slice? | **No**, next slice | Not in this slice |
| Q7 | Run the read-only forged-approval check on aahr, teemac and tft? | **Yes**, after you approve | Only on demo |

---

## 13. Subtract pass

Read once more asking what can go. Removed from the plan: a permlevel (adds the silent-reset trap, no protection); a new DocType or field for "approval audit" (the `Version` rows and the existing audit log already record who changed what; KPI and Goal have `track_changes: 1` **[proven in 178]**); a separate hook for the 2a rule (same function); an exemption for Administrator; any change to `access.py`; any screen change; any migration. Kept because they carry weight: the flag (three real writers plus seeds), one shared approver rule (three real callers). Nothing removed that the requirement needs.

**Waiting for approval before I open a file for editing.**
