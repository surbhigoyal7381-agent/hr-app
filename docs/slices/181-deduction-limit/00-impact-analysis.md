---
slice: 181-deduction-limit
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-16
status: proposal, waiting for approval. No feature code written.
tier: 1 (pay)
---
# 181 Deduction limit (ALV-704): impact analysis and strategy

**Built on:** worktree `/Users/mac/hr-app/.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `668419987`, which sits on `origin/dev` `de0744676` (fetched today; nothing newer on `origin/dev`).
**Bench used for the two gates:** stack `a176-bench`, `a176-db`, `a176-redis`, site `test_site`. It mounts `/Users/mac/hr-app/.claude/worktrees/alv697-dev-ci` (`origin/dev` f16977dbc). Nothing else touched.
**Labels:** **proven** = I ran it or read the line today. **inferred** = follows from something proven. **not checked** = I did not look.

## 0. Bad news first

1. **The Frappe in the bench is 16.35.0, not 16.33.1.** Proven: `apps/frappe/frappe/__init__.py` line 58 says `__version__ = "16.35.0"` and `git describe` says `v16.35.0`. The brief and the spec both say 16.33.1. I do not know which version dev and production run. **Not checked.**
2. **Gate 1 (PRIV-2) failed. An Employee-only user CAN read a Salary Slip Comment.** The note is dropped. Surbhi's 16 Dec rule applies as written (section 1).
3. **Gate 2 (Float or Data): Float is worse than the spec feared.** A Float column cannot hold empty at all, so just running migrate would turn the warning OFF in every existing company. The field must be Data (section 2).
4. **Because the note is gone, the Salary Slip validate hook has no job left.** I propose deleting it, which removes the main way this slice could hurt a payroll run (section 4). This changes the spec and needs Surbhi's yes.
5. **The spec's Payroll Entry plan edits an hrms file.** `payroll_entry.py` line 71 sits in the vendored `hrms/` tree. A `doc_events` `onload` hook in our own app does the same job with no hrms edit (section 4).

## 1. Gate 1: can an Employee read the note? (PRIV-2)

**Answer: YES.** Proven, on `test_site`, over real HTTP (`bench serve` on port 8099 inside `a176-bench`, stopped afterwards).

**Setup (made-up records, all deleted afterwards):** two Employee records "Zzemp Zzgate" and "Zzother Zzgate", two users holding only the Employee role (Frappe adds All, Desk User, Guest by itself), each with a User Permission on their own Employee. Two submitted slips, one each, `ZZGATE-SLIP-emp` and `ZZGATE-SLIP-other`, each with one Comment of the kind the spec would write ("Over limit. Loan and advance recovery is Rs 22,000, which is 55% of gross pay Rs 40,000...").
**Permissions in place (proven by reading `Custom DocPerm` on this site):** Salary Slip read for HR User, HR Manager, Employee and Employee Self Service. This is the stock set. Employee has read, no write.

| Door, called as the Employee-only user, on their own slip | Result |
|---|---|
| `POST frappe.desk.form.load.getdoc` (the form load) | **Note returned in full** in `docinfo.comments` |
| `POST frappe.desk.form.load.get_docinfo` | **Note returned in full** |
| `GET /api/resource/Salary Slip?fields=["name","_comments"]` | **Note returned, first 97 characters, including "Rs 22,000" and "55%"**. This is the `_comments` column Frappe copies onto the slip row (`core/doctype/comment/comment.py` `update_comment_in_doc`, proven by reading) |
| `GET frappe.client.get` and `GET /api/resource/Salary Slip/<name>` | `_comments` came back empty (`None`) here. I did not find out why, so I do not call these two doors safe. The list call above and `getdoc` are enough to fail the gate |
| `GET /api/resource/Comment` | Refused (Comment read is System Manager and Website Manager only) |
| Same `getdoc` on the OTHER person's slip (control) | `PermissionError`. The test can fail, and does for the wrong person |
| Standard print view (`get_html_and_style`) and `frappe.get_print` with the slip's default print format (it has none) | Note **not** in the HTML (20,117 bytes) |
| `hr_api._payslip_payload` | Mentions no Comment (read the function source in the running bench) |

**Why it matters (proven + inferred):** `frappe.desk.form.load.add_comments` reads Comments with `frappe.get_all`, which does not check Comment permission. Anyone who can open the slip gets its notes. Our Comment hooks (`advance_access.comment_*`) guard Employee Advance only. **Where a User Permission is wider than one person, other people read it too (inferred; hr_api.py 2155-2165 and manager_scope.py 24 describe exactly this).**

**Two things I did not run:**
- The second pass the spec asks for ("Employee read removed"). Without read, the Employee cannot open the slip at all, so the note would be safe. That is only a statement about a site that has removed the read. `hr_api.py` 2128 says Employee read "no longer" exists, but I found no code that removes it, and `test_site` still has it. **What Grace's Custom DocPerm holds: not checked.** It needs Surbhi's go-ahead (spec Q2).
- The line manager. **Not checked.**

**Decision for the strategy:** Surbhi's rule says drop the note if an employee can read it. They can. **US-5 (5 points), AC-40 to AC-44, OPS-14, OPS-16 and OPS-17 are not built.** AC-45 stays and becomes the proof that this slice writes zero Comments. The banner and the Payroll Entry line stay.

**Side finding, outside this slice, for Surbhi:** the existing held-day note (`payroll_slip.post_slip_notes`, `_held_note`, "N day(s) are held...") is also a Comment on the slip, so by the same mechanism an employee can read it. Inferred from the table above, not run on that note. I did not touch it.

## 2. Gate 2: Float or Data for the empty setting? (AC-10)

**Answer: Data.** Proven on `test_site`:

| Check | Result |
|---|---|
| Column definition of the existing Float custom field `alvoraa_adv_cap_pct` | `decimal(21,9)`, **Null=NO, Default=0.000000000** |
| Forcing it to NULL | MariaDB error 1048 "Column cannot be null" |
| Stored values across the 25 companies | 24 hold 0.0, one holds 30 |
| Set to `None` then `doc.save()`; set to `""` then `doc.save()` | Both store **0.0** |
| Same four checks on the existing Data field `alvoraa_loan_docs` (`varchar(140)`, Null=YES) | Stays NULL after an unrelated `doc.save()` and after an unrelated `frappe.client.set_value`. Saved as `""` it stays `""`; saved as two spaces it stays two spaces |

All changes were rolled back; the table was read again afterwards and matches what it held before.

**What this means (inferred from the column definition, which is proven):** adding a Float custom field runs `ALTER TABLE ... ADD COLUMN ... NOT NULL DEFAULT 0`. Every existing company gets 0 straight away, and 0 means OFF. So with a Float the warning would be off everywhere the moment migrate finished, with no Company save needed. That makes AC-10, AC-16 and AC-64 impossible with a Float. The spec feared the "save" path; the real trap is migrate itself. `payslip_sharing.py` (ALV-592) hit the same fact ("blank is 0") and stored the negative. We cannot do that here because 0 has to mean OFF and blank has to mean 50.

**Design for the Data field:**
- Fieldname `alvoraa_recovery_limit_pct`. Proven free: grep over `.py`, `.js`, `.json`, `.csv` outside `docs/` finds nothing. Not in `POLICY_FIELDS`. Differs from `alvoraa_adv_cap_pct`.
- One reader function: `str(value or "").strip()`; blank means 50; otherwise `float()`; 0 means off.
- The Company guard accepts only blank or text matching `^\d+(\.\d+)?$` with a value from 0 to 100. This also refuses "nan", "inf", "1e2" and a comma ("50,5"). The spec's message for refusal stays.
- No value is rewritten on save, so no silent write to any company.

## 3. Proposed spec changes (Surbhi decides)

| # | Change | Why | Effect on the spec |
|---|---|---|---|
| C1 | **Field type is Data, not Float** | Gate 2 | OPS-28's words "type Float" become "type Data". AC-10 is kept and still must fail if someone changes it to Float |
| C2 | **No note** (US-5 dropped) | Gate 1, her own rule | AC-39 is recorded here. AC-40 to 44, OPS-14, 16, 17 not built. AC-45 and AC-46 stay as tests |
| C3 | **No Salary Slip `validate` hook. The check runs when the form loads, not when the slip is saved** | With no note, the hook would only compute a result nobody stores. The banner is drawn from `onload`, and Frappe re-runs `onload` after Save and Submit (`desk/form/save.py` 46, proven), so the banner is current after every save. This resolves the spec's "UNVERIFIED" in section 11 | AC-23 and AC-24 now apply to the load, not the save. AC-25's "last in the validate list" and the validate query budget fall away (nothing runs per slip in a bulk run). AC-13 to 21 and 28 are tested through the same one function. The 40-slip and 500-slip bulk runs cannot be slowed or broken by this slice. **One real cost:** the banner is drawn from what is stored, so a slip whose limit changed shows the new limit on next open (already the spec's AC-31 behaviour) |
| C4 | **Payroll Entry line through `doc_events` `onload` in our app, not an edit to `payroll_entry.py`** | `hrms/` is vendored in this repo; ALV-169 says no new edit inside it | Section 11 of the spec reads "add to the existing `onload`". I add our own. `hooks.py` already does this for Attendance (line 250), so the pattern is proven in this app |
| C5 | **Names on the Payroll Entry line are escaped** | The line is HTML in the form header; an employee name is typed by a person | New AC: a name containing `<img src=x onerror=...>` shows as text. Added to US-6 |

Everything else in the spec stands, including the Q9 to Q12 defaults. I accept them unless Surbhi says otherwise.

## 4. Strategy

**Ladder.** Rung 2 (configuration): one Custom Field. Rung 3 (customisation): two `onload` hooks, one guard hook, two small Desk scripts. Rung 4 (new code): one new module, `alvoraa_portal/alvoraa_portal/recovery_limit.py`, about 100 lines. **Rejected, cheaper rungs:** nothing in hrms or ERPNext caps deductions (spec section 2, grep of `salary_slip.py`; I did not re-grep). **Rejected, dearer rungs:** a DocType, report, background job, cache, stored flag, new app. The figures are on the slip already and nothing needs to be stored.

**The one rule, in one place.** `recovery_limit.py` holds a single function, `result(gross, parts, limit)`, returning state, total, percentage text and parts. Both screens call it. No second copy in JavaScript.

| Piece | What | Where |
|---|---|---|
| Field | `alvoraa_recovery_limit_pct`, Data, label "Recovery limit (% of gross pay)", placed after `alvoraa_adv_cap_pct`; add one help sentence to the Advance limit field (AC-2). Re-anchor `alvoraa_adv_per_month` on the new field so the order is kept | One list `FIELDS["Company"]` in `advance_loans.py`, run by the existing `after_migrate` (line 342). Not in `POLICY_FIELDS` |
| Three names | `("Loan EMI", "Advance Recovery", "Loss Recovery")` as a new tuple in `recovery_limit.py`, using `ADVANCE_COMPONENT` and `LOAN_COMPONENT` for two of them. **`COMPONENTS` is not edited** (section 5) | new module |
| Slip banner data | `doc_events["Salary Slip"]["onload"]`. For HR User, HR Manager or System Manager only (server-side role test), read the company limit with the cached getter, call `result`, put it in `doc.set_onload`. Skip if gross is 0 or less, or the limit is 0. Whole body in `try`; on any error write one Error Log row titled "Recovery limit check failed" with the slip name only, inside a second `try` so a failing log never bubbles | new module, one key in the existing `doc_events["Salary Slip"]` dict |
| Entry line data | `doc_events["Payroll Entry"]["onload"]` (a new key; no Payroll Entry entry exists in `doc_events` today, proven by grep). One grouped query: slips of this entry (`Salary Slip.payroll_entry`, docstatus below 2) left-joined to their `deductions` rows for the three components, sum per slip. Python decides over or within with the same `result`. Returns `{limit_off, total, over, names[<=10]}`. Names and counts only, never money. Guard: the user must already read the Payroll Entry (the form would not have opened otherwise) and `frappe.has_permission("Salary Slip", "read")` | new module |
| Slip script | New `public/js/salary_slip_recovery.js`. In `refresh`, if `frm.doc.__onload.alvoraa_recovery` is Over, call `frm.dashboard.set_headline_alert(html, "orange")`. Never call `clear_headline`: Frappe clears the message area itself at each refresh (`form.js` 617-618) and a clear would also wipe other apps' headlines. Chip text "Draft · Over limit" through `frm.page.set_indicator` | new file; key `"Salary Slip"` in the one `doctype_js` dict |
| Entry script | Add to the existing `public/js/payroll_entry_reprocess.js` `refresh`. **The stock Payroll Entry already writes a headline** (`payroll_entry.js` 116, the "failed" message); `show_message` appends, so both show | existing file |
| Company script | New `public/js/company_recovery_limit.js`: placeholder 50, the live line, the changed-only toast | new file; key `"Company"` in the one `doctype_js` dict |
| Guard | `recovery_limit.guard_company_settings` appended to `doc_events["Company"]["validate"]` (list at `hooks.py` 553-562). Same shape as `goal_checkins.guard_company_settings` (1114): compare before and after; if changed, `held_day._may_change_settings(doc.name)` or refuse through `access.refuse`; then refuse any value that is not blank or a number from 0 to 100 | new module |

**Cache.** Reading the limit uses `frappe.get_cached_value("Company", ...)`, which reads the Company document from Redis (`model/document.py` 2341; cached 3600 s). Invalidation is Frappe's own: `Document.save` (line 1480) and `frappe.db.set_value` (`database.py` 993) both call `clear_document_cache`, and it clears again after commit and rollback. I add no cache. **Tests must change the limit through `doc.save()` or `set_value`, not raw SQL, or they read a stale value.** With C3 the cost is one Redis read per form load, none per slip.

## 5. Callers of what I touch (grep counts)

| Thing | Count and where | Effect |
|---|---|---|
| `advance_loans.COMPONENTS` | **5 production uses:** `advance_opening.py` 541 and 1255; `advance_loans.py` 1812, 1850, 1896. Plus the definition (1830) and **7 test uses** in 6 test files (`test_advance_hr_payroll_095.py` 338, `test_alv625_626_deduction.py` 60 and 189, `test_advance_payout_175.py` 65, `test_loan_hold_176.py` 84, `test_advance_qa_095.py` 535 and 553, `fixtures_095.py` 160) | **Not edited.** Adding Loss Recovery would make `check_slip_matches_report` (1881, before_submit) refuse slips for a gap it cannot explain |
| `check_slip_matches_report` | 1 hook entry (`hooks.py` 184), 1 definition | Untouched. It still runs on submit and is not affected by C3 |
| Salary Slip `doc_events` | one dict at `hooks.py` 165: `validate` (2 entries), `on_update`, `before_submit` (3 entries) | I add one key, `onload`. No existing entry changes |
| `payroll_slip.post_slip_notes` | 1 hook (`hooks.py` 171) | Untouched; I do not use `doc.flags.alvoraa_notes` |
| `payroll_rules.py`, `payroll_rules_apply.py` | ALV-690 (`de0744676`) changed `day_marks.py`, `payroll_rules.py` (+27) and `payroll_rules_apply.py` (-48/+) for the night-shift ladder. I read the commit summary and `rule_set_for` (`payroll_rules_apply.py` 76) and `on_salary_slip_validate` (`payroll_slip.py` 343) | **I import neither file and do not call `rule_set_for`** (OPS-4). The slip engine and held-day hook run before any form load, so gross is final when my code reads it. ALV-690 changes nothing I rely on |
| `doctype_js` in `hooks.py` | 1 dict (line 125), no `Salary Slip` or `Company` key today | Two keys added. Spec section 0 item 4 is right: OPS-30 must read "Salary Slip and Company" |
| `doc_events["Company"]["validate"]` | 1 list, 5 entries today | One more at the end |
| Payroll Entry JS | `payroll_entry_reprocess.js` (one entry, line 139) | One block added |

**Cross-module reach (proven by grep today):** `alvoraa_goals`: 0 files mention Salary Slip or Payroll Entry. `alvox_compensation` and `grace_compensation`: no such folder in this worktree (memory says the compensation app is dropped; **not otherwise checked**). `hrms`: read only, no file edited. `erpnext`: read only (Company gets a Custom Field). `alvoraa_portal`: all the new code.

## 6. Personas and HRMS domains

| Persona | What changes |
|---|---|
| CXO (System Manager here, `access.py` 238-246 per spec) | Sees the banner on any slip and the Payroll Entry line, and may change any company's limit. Nothing new beyond that |
| HR Manager | The only one who changes the limit (own companies); sees the slip banner and the Payroll Entry line. A new thing to watch: **the warning is as strong as HR looking at it** (warn only) |
| HR User | Sees the slip banner (already reads slips). Cannot see the Payroll Entry line (no Payroll Entry permission, proven on `test_site`: only HR Manager has read). Cannot change the limit |
| Employee, line manager | Nothing, by design. **The gate showed they can already read the whole slip and its comments in Desk where stock read stands.** This slice adds nothing to that. The banner is not computed for them (server-side role test) |

HRMS domains: payroll (read), loans and advances (reads the three components), org structure (company scope only). Attendance reaches in only through held days, which already change gross before the form loads. Leaves, appraisals: none.

## 7. The seven non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Neutral** | With C3 nothing runs in a payroll run. Per slip form load: 1 Redis read. Payroll Entry load: 1 grouped query, same for 40 and 500 slips. Payroll Entry timing at 500 slips: **not measured yet**; I measure it at build (OPS-20, budget 3 s) |
| Security | **Improves, slightly** | A new refusal on the limit field (only the right HR, only valid values) on every door. No `ignore_permissions`, no `allow_guest`, no new route. Names escaped |
| Reliability | **Improves against the spec as written** | No code runs during a save or a bulk run, so this slice cannot make a slip fail to save. Failure shows as a missing banner plus one Error Log row |
| Scalability | **Neutral** | Bounded queries; nothing grows per slip in a bulk run |
| Maintainability | **Neutral** | One new module, one rule function, no copy in JS. Cost: two hot files (`hooks.py`, `advance_loans.py`) get small edits |
| Data integrity | **Neutral** | Nothing stored; the result is worked out from the slip each time. Limit changes show on the next open (AC-31, 71) |
| Compliance and privacy | **Neutral, with one gap named** | No new person sees pay. The note (the one new place pay could leak to employees) is not built. **"No banner" does not mean "within the law"** (01c section 6, AC-60). The employee-readable comment path is real and is documented above |

**Nothing degrades.**

## 8. Security, privacy and DevOps items: how each is met

| Item | How |
|---|---|
| SEC-1 | `guard_company_settings`, same rule as held-day (`held_day._may_change_settings`, `held_day.py` 250). Tests: HR Manager of B, HR User, Employee-only, over `set_value`, `doc.save()` and REST |
| SEC-2 | Same guard, regex then range, never clamps |
| SEC-3 | Company `track_changes` is on (proven: `tabDocType` Company has `track_changes = 1`). Test saves with `ignore_version=False` and reads the Version row |
| SEC-4 | No new route, report or export; counter of `ignore_permissions` is checked; field not in `POLICY_FIELDS` (test breaks it on purpose) |
| PRIV-1 | Slip data goes only to HR roles; Payroll Entry data is names and counts only |
| PRIV-2 | **Gate failed, note not built.** AC-45: a test proves this slice writes 0 Comments |
| PRIV-3 | `frappe.log_error` with a fixed title and the slip name only; the log call sits in its own `try` |
| PRIV-4 | No email, bell or ToDo. Test counts `Email Queue`, `Notification Log` and `ToDo` before and after |
| OPS-1, 26, 29 | The field goes in the existing list, not `POLICY_FIELDS`, different from `alvoraa_adv_cap_pct`; help sentences as designed |
| OPS-2, 27, 28, 64 | Data field, blank means 50, no patch, no row written. **Migrate rehearsal on a throwaway copy per `REHEARSAL.md` (not read yet); read back the Custom Field row (once) and that every company's value is still NULL** |
| OPS-3, 4, 15, 24 | Met by C3: no per-slip popup or query because nothing runs per slip. No `msgprint`, `throw`, `publish_realtime` or `show_alert` in the new module |
| OPS-5 | New three-name tuple; `COMPONENTS` untouched |
| OPS-7, 30 | One `doctype_js` dict; two keys added |
| OPS-9 | Nothing stored; recomputed from the slip each load |
| OPS-10, 12, 18, 19, 55 | One grouped query. **OPS-19 confirmed:** the field is `Salary Slip.payroll_entry`, a Link to Payroll Entry, indexed (`search_index` = 1 and an index named `payroll_entry` on `tabSalary Slip`, both proven on `test_site`). The slips' deductions table is `deductions` (`Salary Detail`, fields `salary_component` and `amount`, proven) |
| OPS-11 | Settled by Gate 1 |
| OPS-13 | Banner is Desk JS only; test checks the print HTML and the portal PDF payload have none of the words |
| OPS-14, 16, 17 | Not built (C2) |
| OPS-20 | I time the Payroll Entry load with about 500 slips and one slip load, and write the numbers in `03-implementation-notes.md`. If it misses 3 s I say so and add nothing on suspicion |
| OPS-21, 22, 23 | Whole onload body guarded, log call guarded, test breaks each guard |
| OPS-25 | Nothing runs on submit |
| OPS-31 to 35 | Release steps for DevOps. **Q5 (who reads the Error Log) is still open: default is me, the shipping engineer** |

## 9. Technical architecture

```mermaid
flowchart LR
  subgraph Browser["Desk (HR on a laptop)"]
    CJ["company_recovery_limit.js (NEW)<br/>live line, toast, placeholder 50"]
    SJ["salary_slip_recovery.js (NEW)<br/>draws banner from __onload"]
    PJ["payroll_entry_reprocess.js (CHANGED)<br/>draws one line, names escaped"]
  end
  subgraph Frappe["alvoraa_portal"]
    H["hooks.py (CHANGED, 4 places)<br/>doctype_js x2 keys, doc_events Salary Slip onload,<br/>doc_events Payroll Entry onload, Company validate"]
    G["GUARD recovery_limit.guard_company_settings (NEW)<br/>server-side: right HR only, blank or 0-100 only,<br/>refuses on Desk, REST, set_value, import"]
    R["recovery_limit.py (NEW)<br/>result(gross, parts, limit): the one rule"]
    S["GUARD slip onload (NEW)<br/>server-side role test: HR User, HR Manager,<br/>System Manager; wrapped, never raises, logs slip name only"]
    P["GUARD entry onload (NEW)<br/>server-side: reader of Payroll Entry and Salary Slip;<br/>names and counts only; one grouped query"]
    CF["advance_loans.py FIELDS (CHANGED)<br/>one Custom Field, Data; not in POLICY_FIELDS"]
    X["COMPONENTS, check_slip_matches_report,<br/>validate hooks, post_slip_notes (UNTOUCHED)"]
  end
  subgraph Data["MariaDB and Redis"]
    CO[("tabCompany.alvoraa_recovery_limit_pct<br/>varchar, NULL allowed")]
    SL[("tabSalary Slip, tabSalary Detail (read only)")]
    VE[("tabVersion: limit changes")]
    EL[("tabError Log: slip name only")]
    RC[("Redis: cached Company doc")]
  end
  CJ -- "Save" --> G
  G --> CO
  G --> VE
  SJ -- "getdoc / Save runs onload" --> S
  PJ -- "getdoc runs onload" --> P
  S --> R
  P --> R
  S -- "cached read" --> RC
  RC --> CO
  P --> SL
  S --> SL
  S -. "error only" .-> EL
  P -. "error only" .-> EL
  H --> G
  H --> S
  H --> P
  CF --> CO
```

## 10. Parallel-work check

| Question | Answer |
|---|---|
| Files I will change | `hooks.py` (4 small edits), `advance_loans.py` (two lines in `FIELDS["Company"]` and one help sentence), `public/js/payroll_entry_reprocess.js` (one block). New: `recovery_limit.py`, `salary_slip_recovery.js`, `company_recovery_limit.js`, tests, and an `en.csv`/translation row only if the checker asks (**not checked**) |
| Incoming from others | `git log HEAD..origin/dev` is empty today. Nothing came in |
| Work board `.claude/work-in-progress.md` | No row names Salary Slip, Payroll Entry, `recovery_limit` or a Company guard. The two December rows (095-loans, 104) are older or do other files. **Not read in full: the file is long and some rows are cut** |
| Other worktrees carrying commits not on `origin/dev` that touch my hot files | `095-loans` (10 commits, `advance_loans.py`, `hooks.py`), `103-proof-setting` (28, `hooks.py`), `alv585-employee-documents` (11, `advance_loans.py`), `release-088-alv436` (46, `hooks.py`, stale since 24 Nov). **Not checked:** whether their content already reached `dev` under other SHAs, which is common here |
| Plan | Small, additive edits at the ends of lists. I fetch `origin/dev` again before each commit, rebase, and if `hooks.py` or `advance_loans.py` moved I read the incoming diff and prove my lines survived. **Question for Surbhi: is anyone else in `hooks.py` or `advance_loans.py` today?** |
| Tests | Each carries the slice name so a bad merge that drops the feature fails CI |

## 11. Risks you might not think to ask about

1. **Float would have switched the warning off everywhere at migrate.** Section 2.
2. **Employees can already read every slip Comment, including the existing held-day note.** Section 1. Outside this slice; for Surbhi's list.
3. **The new check cannot hurt payroll if it never runs in payroll.** That is C3. If Surbhi prefers the original validate hook, the only gain is a Comment that cannot exist.
4. **Stock Payroll Entry headline.** The "failed" headline and our line both use the form's message area. They stack, but clearing would wipe both. Plan: set only, never clear. **Inferred from `layout.js` 106-140; I will confirm on the bench.**
5. **A name is HTML on the entry screen.** Escape it. New AC (C5).
6. **`rupees()` shows whole rupees** (`advance_loans.py` 355, half-up). A total of 20,000.40 on a limit of 20,000 is Over and the text says 50.1% (round up); the amounts show "20,000". Fine in a banner; spec's paise assumption is a question for Surbhi (Q-A below).
7. **The 100% case.** Limit 100 is accepted. Gross 5,000 and EMI 5,000 is exactly 100% = within. Leaver slips above gross are Over. No special rule (AC-28).
8. **A component renamed by a tenant makes the check go quiet** (EC-11). Accepted by the spec; unchanged.
9. **`bench serve` vs production:** the gate ran on a dev server inside `a176-bench`; production runs gunicorn. The permission path is Python in both. **Inferred, not run on production.**
10. **The first banner on a submitted slip uses today's limit**, not the limit at the time of submit. Intended by the spec (AC-31, 33).

## 12. Open questions, small, defaults given

| # | Question | My default |
|---|---|---|
| Q-A | Show paise in the banner when the amounts have paise | Whole rupees through `rupees()`, as every other loans screen does |
| Q-B | Use the slip's own currency on the banner instead of a fixed "₹" | Yes, `format_currency(value, frm.doc.currency)` |
| Q-C | C1 to C5 above | Needs her yes before I write code |
| Q-D | Spec Q2 (read Grace's Salary Slip permissions) | Not needed any more: the note is dropped on every site, so Grace's answer cannot change the build |

## 13. Build order, once approved

1. Field plus reader plus guard, with tests (AC-1 to 12, AC-64 to 66 on a throwaway copy).
2. `result()` and the two `onload` hooks, with tests (AC-13 to 28, 37, 47 to 57, 69, 70).
3. The three Desk scripts, traced by hand on the bench (AC-29 to 36, 38).
4. Break-test each guard and the Data/Float test (commit first).
5. Subtract pass; implementation notes.

**Gates run, stack state:** `a176-bench`, `a176-db`, `a176-redis` still running (I started none of them, so I leave them). My `bench serve` process on port 8099 is stopped. All `Zzgate` users, employees, slips, comments, User Permissions, DocShare rows and Sessions are deleted; counts read back as 0 and the slip total is back to 6, employees to 778. Scratch scripts are left in `/tmp` inside the container (root-owned; I could not remove them) and in `/private/tmp/claude-501/s/491756322270/scratchpad`.

## Strategy gate (16 Dec 2026)
Surbhi: "approve, go with your recommendations". Approved: the approach above and spec changes C1–C5 (Data field; no slip note; no validate hook, work it out at onload; Payroll Entry via our own onload hook; escaped names AC). OPS-31 default: the shipping engineer reads the Error Log after the first Grace run. The spec's "16.33.1" is wrong; the repo pins Frappe 16.35.0. Implementation approved on the local instance only; no deploy.
