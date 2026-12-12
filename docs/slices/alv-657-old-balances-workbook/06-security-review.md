# ALV-657 · Security and privacy review: the old-balances workbook

**Reviewer:** hrms-security-privacy-engineer. **Date:** 12 Dec 2026. **Risk tier:** 1 (money, who may change what).
**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-657`, branch `slice/alv-657-old-balances-workbook`, HEAD `08c0fc9b9`,
diff `origin/dev...HEAD` (merge base `28ccf62e1`; `origin/dev` is now `29a808166`, one commit ahead, not in this diff).
Stock hrms read from the same worktree (`hrms/hrms/payroll/doctype/additional_salary/`).
**How:** code reading only. I did not run tests or touch any bench, as the brief asked. Nothing here was run against a site.

**Two things to say up front.**
1. **This slice has no `01c`.** It is Tier 1, but nobody wrote security and privacy requirements for it. I reviewed it against slice 174's
   SEC/PRIV list and my own lens. Slice 174's `01c` was written by this same role, so per lesson 6 a second reader should check
   my reading of SEC-4 (F1) in particular.
2. **The verdict is SHIP WITH FIXES.** I found no P0 (no cross-tenant leak, no bypass of the pending-row door, nothing sensitive in a log or a
   model). One P1: for some confirmers the "type the total yourself" check can be read off the screen. The fix is small, or she can accept it in writing.

## 1 · Threat model in four lines

1. **Who wants this, and the cheapest way in:** an HR Manager who wants money paid to a friend (an incentive row), or a debt written off.
   The cheapest route is **not this page**. It is the stock Additional Salary form (F3).
2. **Blast radius of one mistake:** one batch, which can hold up to 3,000 rows across the HR Manager's companies. Cross-tenant: none. Each site is its own database.
3. **What is new:** an earning (incentive) now goes through a second-person door. Pending Draft Additional Salary rows now exist for days. A second file format (`.xlsx`, three sheets).
4. **How we would find out:** Access Log rows for every step (DB, verified in code). But a refused hand edit of a pending row goes only to
   `security.log` (`access.refuse` → `log_refusal`, `hrms/hrms/alvoraa_hr_core/access.py:71-98`), and ALV-391 says that file was 0 bytes on
   every site. I have not checked the fix. **So a tampering attempt may leave no trace** (F6).

## 2 · Slice 174's SEC and PRIV items: do they still hold?

| Item | Status now | Mechanism (file:line, this HEAD) | Test |
|---|---|---|---|
| SEC-1 HR Manager only, never own row | **Met** | `_hr_scope` (`advance_opening.py:170-176`) on `template`, `check_file`, `send_batch`, `delete_draft`. Own row refused for every kind: `_assess(..., caller=user)` → `e.user_id == caller` (`:627-629`), with separate wording for loss and incentive rows | 174 `test_ac_2` and `test_only_an_hr_manager_may_download_it`. **No 657 test for own loss or incentive row** (F5) |
| SEC-2 batch fields written only by the import | **Met** | `guard_batch_row` (`:1171-1184`) on Additional Salary `validate` and `on_trash` (`hooks.py:203-210`). It reads the row before the save too (`:1176`). Flags are in-process only. REST, Desk, `frappe.client.set_value/submit`, Data Import and bulk submit all run `validate` (Frappe behaviour, inferred, not run over HTTP). Custom Fields are `no_copy` (`advance_loans.py:160-166`), so an amended copy is a plain row | `test_nobody_can_submit_change_or_delete…`, `test_clearing_the_batch_id…`, `test_a_new_row_that_carries_a_batch_id…` (break tests recorded in `03`) |
| SEC-3 a draft batch is inert | **Partial** | Not payable: payroll reads `docstatus == 1` only (`hrms/.../additional_salary.py:315`). Not submittable or editable by hand (guard). **Not invisible:** a Draft Additional Salary can be read by HR User, HR Manager and System Manager (stock perms in `additional_salary.json`; no `permission_query_conditions` or `has_permission` for Additional Salary in `hooks.py:708-793`). Version rows too (`track_changes: 1`). 174's Employee Advance drafts were hidden from everyone but the maker | as above |
| SEC-4 second person, hidden total | **Partial (F1)** | Importer refused (`:1131-1132`), person in batch refused, including incentive and loss rows, because `_batch_rows` returns both tables (`:1133-1134`, `:958-963`). Every company covered (`:1129-1130`). Three-wrong lock (`:1136-1138`). `confirm_view` rows carry ID, name and kind only (`:1101`). **But see F1** | `test_the_second_person_types_one_grand_total…`, `test_the_loan_approver_sees_no_amounts…`. **No test of a confirmer named only in an incentive row** (F5) |
| SEC-5 re-check, one transaction | **Met** | Locked re-read (`:1142`), `_assess(..., lock=True)` covers loss and incentive rows (status, scope, slip, overlap), no `commit()` in the module (grep: 0), rollback on any failure (`:1150-1164`) | `test_a_row_that_stops_passing_at_confirm…` |
| SEC-6 nobody deducted twice | **Met** | Loans as before. Loss and incentive overlaps refused, nothing removed (`_overlaps`, `:662-688`), and inside one file (`:829-833`) | `test_a_live_loss_recovery_over_the_same_months…`, `test_a_pending_draft_of_another_batch…` |
| SEC-7 no payout against an opening row | **Met** | Unchanged. An Additional Salary has no payment path | 174 `test_ac_35` |
| SEC-8 file checked, not kept | **Met, with notes (F7)** | Read in the request, no File (`_read_file`, `:270-319`). 2 MB, declared unzipped size ≤ 50 MB, exact headers, extra columns refused, `data_only=True`, `read_only=True`, formula start refused in text cells. Now 1,000 rows **per sheet** (3,000 in all). Extra sheets are not refused. A refused row shows the name **from the file**, to the importer only, as text (`:807`, JS uses `textContent`) | `test_a_formula_in_a_person_cell…`, `test_the_real_template_filled_in_by_hand…` |
| SEC-9 scan | Not adopted (unchanged) | n/a | n/a |
| SEC-10 owed list | **Met** | Unchanged. Loss and incentive rows are not in it (`_owed_rows` joins Employee Advance only) | 174 tests |
| SEC-11 every step can be rebuilt | **Met, thin for the new rows (F8)** | Access Log row per step with per-sheet counts. A live Additional Salary row keeps batch, state, first month, sent on, note. **No confirmer field on it.** The confirmer can only be found by joining the batch to the Access Log `Old loans: confirm` row | `test_the_access_log_holds_counts_only…` |
| SEC-12 a live balance cannot be changed by one person | **Partial for the new rows (F9)** | `amount` and dates are fixed after submit. `disabled` is `allow_on_submit` (stock), and the guard runs on `validate` only, not on update after submit. Cancel is allowed to one person | none |
| PRIV-1 blank template, no copies | **Met** | `_template_bytes` writes headers only (`:708-769`). No new DocType, no cache | `test_the_template_has_the_read_me…` |
| PRIV-2 CXO totals | **Met** | Unchanged | 174 |
| PRIV-3 employee told nothing about the batch | **Met** (inferred: no Notification Log or Email in the diff) | | 174 `test_ac_31` covers loans only |
| PRIV-4 notice and retention before switch-on | **Not met, by design** | The switch-on checklist must now also cover **loss recovery and incentives** brought in from old records | none possible |
| PRIV-5 employee can see the source and challenge it | **Not met for loss recovery (F4)** | Loans show the "where this came from" card. A loss-recovery deduction shows only a payslip line "Loss Recovery". The "What for" note is on the Additional Salary, which the employee cannot read | none |

## 3 · Findings

### F1 · Major · P1 (blocks the release unless fixed or accepted in writing) · SEC-4 partly undone for confirmers who hold an HR role

**Who, what state, what path, what they see.** Take a Loan Approver of company A who also holds HR Manager, HR User or System Manager. A batch
holds only loss-recovery or incentive rows and has been sent. He calls
`frappe.client.get_list("Additional Salary", filters={"alvoraa_open_batch": "<batch>"}, fields=["amount","from_date","to_date","payroll_date"])`.
He gets every pending row's amount and months. Then he adds them up and types the total. The check becomes a rubber stamp. For a mixed
batch he learns the loss and incentive part, and only the loans part stays hidden.
**Evidence:** verified in code. Stock read perms are at `hrms/.../additional_salary.json`. No row filter for Additional Salary exists in `hooks.py`.
`03` note 7 says the same. I did not run it. **Unknown:** whether any real Loan Approver holds one of those roles. To find out, I would need
a read-only role query on each tenant.
**Why it matters:** in 174 round 3 the user decided that "a Loan Approver cannot read a Draft or Sent row by any door". This slice
breaks that rule for the new rows.
**Options (my recommendation first):**
(a) First run the role query. If no confirmer holds HR User, HR Manager or System Manager, add one refusal in `confirm_batch`:
a confirmer who can read Additional Salary is refused. It fails closed and is one line plus one test.
(b) Hide pending rows with a row filter on Additional Salary and on its Version rows. This touches every payroll read, so it is too big for this slice.
(c) She accepts F1 in writing, with her name and the date.
**Owner:** the user decides. `hrms-fullstack-engineer` builds (a).

### F2 · Major · P2 (fix before release or accept in writing) · the confirm screen says no money is paid out, but incentives pay money

`old_loans_and_advances.js:301` says "No money is paid out. The old books already paid it." `:323` says "No money was paid out." Both are shown to
the second person at the moment they approve a batch that can hold **earnings**. `:261-262` tells the importer "Nobody can see these yet".
That is false for the pending Additional Salary rows (SEC-3 row). A money control that tells its approver the wrong thing is weaker than it looks.
**Fix:** change the wording. It changes text on the agreed prototype, so it needs her yes.

### F3 · Major · P2 (accept in writing) · the second person on incentives can be skipped with a stock form

**Who, what state, what path, what they see.** An HR Manager or an **HR User** opens Additional Salary → New and picks component
`Incentive`. He enters an amount and presses Submit. The next slip pays it, and no second person is ever involved. Stock hrms grants HR User and HR
Manager create and submit (`additional_salary.json` permissions, verified). Nothing in this app narrows that (no hook for Additional Salary
in `hooks.py`). The 657 test `test_an_ordinary_loss_recovery_row_is_not_touched_by_the_door` shows the plain door is open.
**This slice does not widen it.** But nobody may tell a customer that "incentives need two people". Today they do not.
**Recommendation:** she accepts it in writing, and a ticket asks whether only a second person should submit Additional Salary earnings.
For incentives there are also no "old books" the confirmer could check against, so in practice the total is whatever HR tells them (Worry 1).

### F4 · Major · P2 · loss recovery: the employee cannot see where the deduction came from, and counsel has not been asked

An employee's slip shows a "Loss Recovery" deduction from the first month, with no notice (PRIV-3 says the employee is told nothing). Unlike a
loan, there is no card that says where the figure came from or how to challenge it (174 PRIV-5). The "What for" note is on the Additional Salary,
and the employee cannot read that. **Obligation:** DPDP s.8(3) says data used for a decision about the person must be complete and accurate
(baseline §2, re-read 6 Dec 2026). **Question for counsel (I am not a lawyer, and I have not checked the wage statute):** does a deduction
for loss or damage brought in from old records need any step with the employee (a notice, or a chance to explain) before the first deduction? The
answer blocks **DTC switch-on of the Loss recovery sheet, not this merge**. Meanwhile (fail closed): the tenant notice must name
loss recovery before the sheet is used. The PRIV-4 checklist gets this line.

### F5 · Minor · P3 · two controls work in code but have no test

The importer's own **loss or incentive** row is refused (`:627-629`). A confirmer named **only in an incentive row** is refused (`:1133`). Both are
verified in code, but neither has a test. These guard the self-dealing case on an earning, so add both tests.

### F6 · Minor · P3 · a refused hand edit of a pending row may leave no record

`guard_batch_row` refuses through `access.refuse`, which writes only to `security.log` (ALV-391: 0 bytes on every site as of its ticket; fix not
checked by me). Confirm-side refusals write an Access Log row, but this door does not. If someone tries to submit a pending incentive by hand,
we may never know. Smallest fix: one `_audit(A_REFUSED, batch, why="hand_edit")` before the throw is not enough, because the throw rolls it back.
The real fix is ALV-391. Track it there.

### F7 · Minor · P3 · file parsing: as safe as 174, with two small drifts

Size and zip caps are the same as 174: `MAX_BYTES` 2 MB, `MAX_UNZIPPED` 50 MB (declared sizes), `data_only=True` (formulas are never run), `read_only=True`,
`keep_vba` off by default (macros are not loaded), and external links are not fetched (openpyxl does not fetch). **Inference, not run:**
Python's `zipfile` stops at the declared size, so a lying header does not let a zip bomb grow past 50 MB. The XML parser blocks entity-expansion
bombs, if the bench's expat is 2.4.1 or newer. To verify I would need `python -c "import pyexpat; print(pyexpat.EXPAT_VERSION)"` on the bench.
Drifts: (i) MAX_ROWS is now per sheet (3,000 rows in all). (ii) Extra sheets are tolerated. (iii) A refused row echoes the file's name.
None is exploitable by the only person who can upload (an HR Manager), and the screen uses `textContent`.
**Worry:** a 2 MB file that unpacks to a 50 MB `sharedStrings.xml` is held in memory whole, even in read-only mode. That could take a few hundred MB on one worker.

### F8 · Minor · P3 · thin audit on a live loss recovery or incentive

A year later, "who approved this incentive?" means joining `alvoraa_open_batch` to the Access Log `Old loans: confirm` row. The Access Log is
readable by System Manager only (Frappe core `access_log.json`, read in another checkout; version not matched). It works, but it is hard
to evidence in a grievance. **Temporary debt:** an `O_CONF_BY` field on the Additional Salary removes it.

### F9 · Minor · P3 · one person can switch off a live loss recovery

`disabled` is `allow_on_submit` on Additional Salary (stock). The guard does not run on update after submit, and cancel needs no second person.
So one HR User can write off a confirmed loss recovery. One person cannot **raise** a payment this way (re-enabling only resumes the approved
months). F3 already allows that through a new row. Pre-existing for every Additional Salary. **Acceptable simplification**, if she agrees.

### F10 · P4 · notes

- `ignore_permissions` in `advance_opening.py` went from 7 to 8 (`:1225`, submit of a pending row at confirm, after every role check). It is justified,
  because a Loan Approver has no right on Additional Salary. I found no `ignore_permissions` counter gate in `scripts/` or `.github/`. That gate is mine to build.
- The Access Log holds the **batch total** (`total=` at `:883` and `:1166`), not only counts. `00` and `03` say "counts only". It is the same as 174,
  and the reader is System Manager only. Correct the wording in `00`/`03`.
- **Before `bench migrate` the five Custom Fields do not exist.** Frappe then drops unknown keys on insert (inferred, not read this session), so
  `check_file` would save Draft Additional Salary rows **without a batch id**. Those would be plain, unguarded drafts that one HR User could submit (same as F3).
  Smallest fix: `check_file` refuses when `frappe.get_meta("Additional Salary").has_field(al.O_BATCH)` is false. Or the release plan states migrate
  runs before workers reload.
- `frappe.log_error` at `:1155` stores `str(exc)[:300]`, which can hold a name or an amount. It is System Manager only, the same as 174.

## 4 · Other questions in the brief

- **Who can upload, send, confirm, delete:** upload, send and delete need an HR Manager who covers every person's company. Send and delete also need the
  importer's own batch (`_own_waiting`, `:1008-1018`). Confirm needs a Loan Approver who covers every company, is not the importer and is not in
  the batch. The importer and the employee lookups use `_own_employees`, which has no status filter, so a leaver's record still counts as "in the batch". That is the safe direction.
- **Can an HR Manager get an incentive paid without a second person?** **Through this page: no** (verified in code). **Through the stock
  Additional Salary form: yes, today, and so can an HR User** (F3).
- **Can a Loan Approver confirm their own incentive, or one in their batch?** No for their own row (`:1133`). No for a batch they uploaded (`:1131`).
  This rests on `Employee.user_id` being set: an HR Manager whose own Employee has no `user_id` is not caught (Worry 2).
- **Error messages and Access Log:** names appear only to the importer, and only for people in their own companies (`_resolve_people` filters on scope,
  `:508-536`). A device ID from another company gives "not found" and never the real name (tested). Confirm refusals name the person and the
  reason to a Loan Approver of that company, who can already read that person's owed figure (SEC-10). The Access Log has no names. It does have the batch total (F10).
- **Multi-company:** verified in code. People are resolved only in scope, and scope is re-checked in `_assess` and at confirm. A batch with a company the
  confirmer does not cover is refused, with one sentence for "missing" and "other company".
- **REST, Data Import and bench:** REST and Data Import run `validate` and `on_trash`, so they are refused (inferred from Frappe, not run over HTTP).
  `frappe.db.set_value`, `bench console` and a direct SQL write bypass every hook. That needs shell access, which no tenant user has. Administrator may delete a pending row (`:1179`); that harms nobody.
- **CERT-In** (re-checked 12 Dec 2026 against secondary sources, Mondaq, Linklaters and ManageEngine summaries: the 6-hour report and the
  180-day log retention still stand, with no amendment found; I did **not** read CERT-In's own site. The baseline's 24 Aug date is now stale): this slice adds no new
  log pipeline and needs none. Tampering detection depends on ALV-391 (F6). **DPDP** s.8(3) accuracy (F4), and s.8(5) with Rule 6(1)(b),(c):
  access is controlled by role and company, and visibility is through the Access Log (the baseline re-read these on 6 Dec 2026). The phase-in is about 13 May 2027 (baseline).

## 5 · What must exist for these controls to be observable

Salary components `Loss Recovery` (Deduction) and `Incentive` (Earning, payment days off) on the tenant. Without them every file is refused
(fail closed). Also needed: a Loan Approver who is a different person from every HR Manager, and two companies to see the scope checks. **Unknown:** whether DTC has the two
components or a Loan Approver who also holds an HR role. Each answer needs a read-only query on the tenant.

## 6 · Worries (not findings yet)

1. For incentives there are no "old books", so the confirmer has nothing independent to check the total against. Dual control on an earning may be
   ceremony even after F1 is fixed.
2. An HR Manager with no `user_id` on their own Employee record, or with two Employee records, can bring in an incentive for themselves (174 has the same limit for loans).
3. DTC has custom DocPerm rows on other DocTypes (memory). If it has any on Additional Salary, F1 and F3 change. I could not check production.

## 7 · Residual risk

| Risk | Label | Who accepts, when |
|---|---|---|
| F1 hidden total readable by HR-role confirmers | dangerous debt until (a) or written acceptance | **the user, open** |
| F3 stock door pays incentives with one person | intentional trade-off (pre-existing) | **the user, open** |
| F4 loss recovery: no source card, counsel question | temporary debt (blocks DTC use of that sheet) | **the user + counsel, open** |
| F2 wording | temporary debt | fix before release |
| F5-F9 | temporary debt / acceptable simplification | engineer, next round |

No risk here has been accepted by anyone yet. Each needs a name and a date before release.

**Subtract pass.** Removed from my draft: a finding about the 2 MB check reading after werkzeug has already parsed the body (the same as 174,
already accepted). A finding about DTD and XXE (Python's parser does not fetch external entities, and no new surface). A separate item for
`_not_in_file` listing 20 IDs (unchanged from 174). I also merged the pre-migrate gap into F10 instead of making it its own finding.

---

## Round 2 · re-check after fix round 1 (12 Dec 2026)

**What I read:** commit `43e83f49a`, diff `08c0fc9b9..43e83f49a`, code only. I ran nothing. That range also carries ALV-649 changes (`portal.js`, `alv-649-*` docs). They came in with a rebase onto `dev` and are not part of this review.
For Frappe behaviour I read a **Frappe 16.22 copy outside this repo** (`/Users/mac/Recruitment-ai-app/recruitment-AI-automation/frappe`). The bench is on v16; `advance_access.py:144-145` says so. The exact bench version is **not checked**.
So every Frappe-side line below is **inferred**, unless a 657 test proves it.

**Verdict: SHIP WITH FIXES.** The P1 is closed for the case that matters at DTC: the only Loan Approver, Vaneet Garg, holds HR User and HR Manager.
One door is still open, but only to a **System Manager** confirmer (R2-1). It is a one-line fix, or a one-line fact check.

### What changed, and does it hold?

| Round 1 item | Now | Evidence |
|---|---|---|
| F1 (P1) hidden total readable by HR-role confirmers | **Closed for HR User and HR Manager. Open for System Manager (R2-1)** | `pending_row_conditions` (`advance_opening.py:1201-1207`) and `pending_row_has_permission` (`:1210-1219`), wired at `hooks.py:749` and `:794`. Only `Administrator` is exempt. The module's own reads use `_select` (query builder, no permission filter), so the pages still work. Tests use an HR Manager + Loan Approver user (`hrla_user`): list, open by name, REST get, count and report view all hide the row; the ordinary row still shows; once Live the row shows again (`test_old_balances_657.py:550-592`) |
| F2 wrong screen texts | **Closed** | `old_loans_and_advances.js` now says incentives ARE paid out through the slips, and "nobody can read these rows" is now true (except Administrator) |
| F3 stock-form incentive by one person | **Accepted by Surbhi in writing, ALV-657** (per the coordinator; I did not read the ticket) | unchanged |
| F4 no loss card + counsel question | **Accepted by Surbhi, ALV-657**. The counsel question stays open and blocks DTC use of the Loss recovery sheet | unchanged |
| F5 missing tests | **Closed** | `test_an_hr_managers_own_loss_or_incentive_row_is_refused` (`:514`), `test_a_confirmer_named_only_in_an_incentive_row_cannot_confirm` (`:520`) |
| F9 disable write-off | **Accepted by Surbhi, ALV-657** | unchanged |
| F10 pre-migrate gap | **Closed** | `check_file` refuses loss and incentive rows until the fields exist (`:817`, `_fields_ready` `:1196`); test at `:505`. The row filter returns "" before migrate (`:1205`), so there is nothing to hide yet |
| Two totals | **Fine** | `_totals` keeps money owed and incentives paid out apart. Confirm needs both to match (`:1170`); a wrong pair counts once toward the three-strike lock |

### Every read door, one by one (the coordinator's list)

| Door | Covered? | How |
|---|---|---|
| List, report view, `get_count` | **Yes, tested** | Permission query condition |
| Open by name, REST `frappe.client.get`, `getdoc` | **Yes, tested** | `has_permission` hook |
| `frappe.client.get_value`, group-by sidebar, link search, calendar, Number Card | Yes (inferred) | All go through `get_list` / `qb.get_query(ignore_permissions=False)` (`desk/listview.py:30-48` in the copy) |
| Export (report export, Data Import "export with data") | Yes (inferred) | Report export is System Manager only (stock perms) and goes through `get_list`. Data Import's exporter uses `frappe.db.get_list` (`data_import/exporter.py:173`) |
| Print and PDF | Yes (inferred) | `printview.py:394` checks `has_permission(doc, ptype)`. Our hook ignores `ptype` and refuses every right on a pending row |
| Email from the form | Yes (inferred) | The `email` right goes through the same hook |
| Version, Comment, timeline | **Yes for this flow**, partly tested | `get_docinfo` opens the doc with a permission check (`desk/form/load.py:97`). A Version is made on insert only when `updater_reference` is set (`version.py:59-63`). Send uses `frappe.db.set_value`, which makes no Version. The submit's Version holds no amount (test `:594`). There is no Version or Comment filter for Additional Salary, so a System Manager could list Versions, but none of them carries a pending amount |
| Linked documents (Employee → Connections / Links) | Yes; it leaks a **count only** | `linked_with.get_linked_docs` fetches the rows with `get_list` and returns `hidden_count` (`linked_with.py:490-530`). An HR user learns that "1 hidden Additional Salary" exists for a person, but not the amount. P4 |
| Global search | Not a door | Additional Salary is not in `global_search_doctypes` (`hrms/hrms/hooks.py:427-439`) |
| Query reports | No report reads Additional Salary drafts (grep: only `accrued_earnings_report.py:174` mentions it, in a button label) | |
| **Access Log** | **NO (R2-1)** | See below |
| System Manager tools (Query Report with raw SQL, System Console, Server Script) | **No, and cannot be** | Raw SQL skips every filter. A System Manager can also give themselves any role (174 PRIV-2 note) |

### Can an HR Manager get round it by editing the batch-id field?

**No.** He cannot load the row: read is refused. If he posts a whole document with the batch id blanked (`frappe.client.save`, `set_value`, Data Import update, `submit`),
the write check runs on the edited copy and passes. Then `validate` runs `guard_batch_row`, which reads the **stored** row (`get_doc_before_save`) and refuses
(test `test_clearing_the_batch_id_does_not_turn_it_into_an_ordinary_draft`). Delete is refused by `on_trash`. A new row that carries a batch id is refused on insert (test `:439`).

### New finding

**R2-1 · Major · P1 if any confirmer holds System Manager, otherwise P3 · the Access Log hands both totals to a System Manager before confirm.**
*Who, what state, what path, what they see:* take a Loan Approver who also holds System Manager. A batch has been checked but not yet confirmed. He opens the Access Log list
(read is System Manager only, `access_log.json`), filters `reference_document = <batch>`, and reads the `Old loans: check` row. Its `filters` JSON holds
`total` and `incentive_total` (`advance_opening.py:902`). He types them in, and the second-person check proves nothing.
Verified in code; not run. **Unknown:** whether Vaneet Garg or any other confirmer holds System Manager. The coordinator listed only HR User and HR Manager.
**Fix (smallest):** drop `total` and `incentive_total` from the **check** audit row (`:902`). Keep them on the **confirm** row (`:1191`), where they are history, not a hint.
This also makes the "counts only" wording in `00`/`03` true for the check step. A System Manager can still use raw SQL, so **the confirmer must not be a System Manager.**
Either refuse that in `confirm_batch`, or have Surbhi record it as an accepted limit.

### Residual risk after round 2

| Risk | Label | Who accepts, when |
|---|---|---|
| R2-1 System Manager confirmer reads the totals | dangerous debt until `:902` is trimmed, or it is confirmed that no confirmer holds System Manager | **the user, open** |
| A System Manager can always bypass (raw SQL, role self-grant) | intentional trade-off (platform limit) | **the user, open** |
| F3, F4, F9 | accepted | Surbhi, in writing in ALV-657, 12 Dec 2026 (per the coordinator; I did not read the ticket) |
| "Hidden count" in Links | acceptable simplification | engineer note |
| F6 (refusals only in `security.log`, ALV-391), F7, F8 | temporary debt | unchanged from round 1 |

**Subtract pass (round 2).** Dropped: a worry that the hook breaks hrms validations (they read through `frappe.db`, not through permission checks).
Dropped: a note on the `has_permission` hook being called without a document (Frappe calls controller hooks only with a document). I left round 1 as written.
