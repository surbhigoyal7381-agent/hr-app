---
slice: 181-deduction-limit
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-16
status: draft
tier: 1 (pay)
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 01b-ux-design.md, prototype-v1/index.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md]
---
# 181 Deduction limit: functional spec (ALV-704)

**Read:** worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, files only. No bench, container or site touched. Frappe source for two checks came from another checkout (16.22.0). The bench runs 16.33.1 (memory note), so those two items carry "engineer confirms". Labels: **proven** (read in source today, file and line given) · **inferred** · **not checked**.

## 0. Bad news first

1. **The agreed "empty means 50, 0 means off" will not survive if the field is a Float.** In Frappe 16.22.0, saving a Float field whose value is empty writes 0.0 (`frappe/model/base_document.py` 521-553, `get_valid_dict` runs `flt(value)` on float-like fields; **proven in 16.22.0, other checkout**). So the first time anyone saves a Company (any field, any reason), an empty limit would become 0, which means OFF. The warning would switch itself off in every existing company, silently. The settled decision is not reopened. The field type must keep "empty" distinct from 0 (section 3). This is AC-10.
2. **The slip note will probably not be built.** An Employee has `read` on Salary Slip in stock hrms (`salary_slip.json` DocPerm, **proven**), and `getdoc` returns Comments to anyone who can read the slip (01c section 4, **proven in 16.22.0**). Surbhi's rule (16 Dec) says: if an employee can read the note, drop it. 01c PRIV-2 makes the default stricter: if the stock read shows the note, no note. My expectation (inferred) is that the gate fails and the note is dropped. The spec covers both outcomes. The engineer runs the gate first, before writing any note code.
3. **"No warning" is not "within the law".** 01c section 6: s.18(3) as read counts all s.18(2) deductions, and this check counts three. No string, help text or sales answer may say "compliant" or "lawful" (AC-60). I am not a lawyer.
4. **OPS-30 is wrong by one key.** It says the `doctype_js` dict changes only by `Salary Slip`. The Company live line (a prototype item) needs a `Company` entry too (`hooks.py` lines 126-160 have no `Company` key, **proven**). Ask DevOps to read OPS-30 as "Salary Slip and Company".

## 1. Cross-module reach

| Area | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, all code** | One Company custom field (the list in `advance_loans.py` 266 on), one Salary Slip validate hook, one Payroll Entry line, two small Desk scripts (Salary Slip new, Company new), one Company guard |
| `hrms` | Reads only | `Salary Slip` (`gross_pay`, `deductions`, `payroll_entry`, `company`), `Salary Detail` (`salary_component`, `amount`), `Payroll Entry` (`onload` exists, `payroll_entry.py` 71). No hrms file edited |
| `erpnext` | Reads only | `Company` doctype (field added by Custom Field) |
| `frappe` | Reads only | Comment, Version, Error Log behave as stock |
| `alvoraa_goals`, `alvox_compensation` | No | |
| HRMS domains | Payroll (slip), Loans and advances (Loan EMI, Advance Recovery), Loss recovery (`advance_opening.py` 56), Org structure (company scope only) | Leaves, attendance, appraisals, goals, learning: not touched. Attendance reaches in only through held days, which already lower the slip's gross (see EC-2) |

## 2. Gap analysis

| Requirement | Standard behaviour today (what I read) | Verdict | Cost |
|---|---|---|---|
| A per-company limit setting | No such field. Closest is `alvoraa_adv_cap_pct`, "Advance limit (% of monthly pay)", which caps ONE advance request (`advance_loans.py` 130, 274, 606). Not reusable: different meaning, and in `POLICY_FIELDS` (148) | **Configure**: one Custom Field added to the existing Company list; not in `POLICY_FIELDS` | S |
| Add Loan EMI + Advance Recovery + Loss Recovery and compare with gross | hrms Salary Slip has no deduction cap (grep of `salary_slip.py` for limit, cap, fifty found nothing). `check_slip_matches_report` sums two components against the report, not against pay (`advance_loans.py` 1896). `COMPONENTS` (1830) has no Loss Recovery and is used in five places (`advance_opening.py` 541, 1255; `advance_loans.py` 1812, 1850, 1896) | **Extend**: one new validate hook, after the existing two. A new tuple of three names. **Do not edit `COMPONENTS`**: adding Loss Recovery there would make `check_slip_matches_report` refuse slips for a mismatch it cannot explain | S |
| Banner on the slip | No Salary Slip entry in `doctype_js` today (`hooks.py` 126-160). Frappe's form headline alert exists | **Extend**: one small Desk script; one new key in the one `doctype_js` dict | S |
| A note kept on the slip | `post_slip_notes` (`payroll_slip.py` 448-456) posts Comments from `doc.flags`, but is **not wrapped** in a try, so a Comment failure there would fail the save | **Extend, conditional on PRIV-2**: own wrapped on_update function; probably dropped | S |
| Count and names on the Payroll Entry | `payroll_entry.py` has `onload` (71). Slips are found by `Salary Slip.payroll_entry` (`salary_slip.json` 187; `payroll_entry.py` 238, 316). `payroll_entry_reprocess.js` already holds the entry's script | **Extend**: add to the existing `onload` data and the existing script. No new whitelisted method needed | S |
| Only the right HR changes the limit; bad values refused; changes recorded | `held_day._may_change_settings` (`held_day.py` 250-258) is the pattern. Company already has four guards (`hooks.py` 548-562). `advance_loans.guard_company_settings` is System Manager only and covers `POLICY_FIELDS` only | **Extend**: one more guard on the Company validate list | S |
| Refuse a slip over the limit | Decision: never | **Drop** (Surbhi, 16 Dec) | |
| New DocType, report, dashboard, job, app | Not needed | **Not built** | |

**Ladder:** configuration (field) plus extension (one hook, two small scripts, one guard). A new DocType, app, queue, job or cache was rejected: the figures are already on the slip.
**Single source of truth:** the rule "total of the three over gross, strictly more than the limit" lives in one Python function. The banner and the Payroll Entry line read its result. Do not write the rule a second time in JavaScript (see section 11).

## 3. Data model

**One new field. No new DocType, no child table.**

| DocType | Fieldname (proposed) | Label | Type | Mandatory | Default | Notes |
|---|---|---|---|---|---|---|
| Company | `alvoraa_recovery_limit_pct` [engineer to confirm name is free: grep before use] | Recovery limit (% of gross pay) | See below | No | None | Placeholder `50`. In section "Advances and loans" (`alvoraa_loans_section`), beside Advance limit. Added to the existing Company Custom Field list, **not** to `POLICY_FIELDS`. Must differ from `alvoraa_adv_cap_pct` |

**Field type (the trap in section 0).** Why a plain Float is not enough: it turns empty into 0, and 0 means off. The smallest fix: a **Data** field holding the number as text, with the guard checking it is a number. Empty stays empty. The alternative is a Float, but only if the engineer proves on the real bench (16.33.1) that an unrelated Company save leaves the stored value empty (AC-10). I recommend Data. A 50 written into every company by a patch was rejected by OPS-2 and is not needed.

**Reading rule (one function, used everywhere):** value blank or only spaces = 50. Number 0 = off. Number 0 to 100 = that limit. Anything else cannot be stored (AC-8).

**Existing fields changed:** `alvoraa_adv_cap_pct` gets one description sentence (AC-2). Nothing else.

**Deliberately not stored:** no flag, no cached percentage, no "last warned" field. The over/within state is worked out from the slip each time. Why no existing field can carry it: nothing is stored, so there is nothing to carry.

**Extra read per slip:** the Company value via the cached getter (OPS-4). The slip's own `gross_pay` and `deductions` rows are already in memory.

## 4. Process flow

1. HR makes the month's slips (Payroll Entry, or one slip by hand). Each slip is saved. On each save the validate hooks run in order: the pay-rule engine, held-day deduction, then **the new check last**, so it sees the final gross (EC-2).
2. Check, per slip: gross above 0? No: stop, silent. Limit 0? Yes: stop, silent. Add the rows named Loan EMI, Advance Recovery, Loss Recovery. Total more than limit % of gross? Over, or within.
3. Over: the slip form shows an amber banner (HR roles only). If the PRIV-2 gate passed and the state just changed from within to over, one note is written.
4. HR opens the Payroll Entry: one line says how many slips are over, with up to 10 names.
5. HR chooses: submit as is (allowed), lower the monthly amount and save (check runs again; banner goes; one "Within the limit now" note if notes exist), or do nothing (slip stays draft).
6. Unhappy paths: the check fails, so the slip still saves and an Error Log row names the slip (AC-23). Gross 0 or less, silent. Limit off, silent on the slip, one plain line on the Payroll Entry. Cancelled slip: no banner (AC-34).

## 5. Epic and user stories

**Epic: HR is told, on the slip and on the payroll run, when loan, advance and loss recovery takes more than the company limit of gross pay. Warn only.**

| ID | Story | Pts | INVEST note | Prototype | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|---|---|
| US-1 | As an **HR Manager** I want a "Recovery limit (% of gross pay)" setting beside "Advance limit" with clear help, so I know what each caps and what empty and 0 mean | 2 | Independent; testable on the form | Company: all 3 states | OPS-27, 29 | AC-1 to AC-4 |
| US-2 | As an **HR Manager of company A** I must be the only HR who can change A's limit, only to a valid value, and every change must be on record, so no stranger or typo switches the warning off | 3 | Must-not story | Company (bad value line) | SEC-1, 2, 3 | AC-5 to AC-10 |
| US-3 | As an **HR Manager** I want each slip checked against the limit using the slip's own gross and the three named components, so the figure is right and never stops a slip | 5 | Valuable alone (works with no screen, via tests) | none | OPS-4, 5, 15, 21 to 25, 26, 27 | AC-11 to AC-28, AC-69, AC-70 |
| US-4 | As an **HR Manager** I want an amber "Over limit" banner on the slip, so I see the amounts and know I can still submit | 3 | Needs US-3 | Slip: over, within, off, gross 0 | OPS-7, 9, 30 | AC-29 to AC-38 |
| US-5 | As an **HR Manager** I want a note kept on the slip when it goes over and when it comes back within, once per change, **only if employees cannot read it** | 5 | Conditional. Warning: likely not built. Cut if the gate fails | Slip: Activity notes | PRIV-2, 4; OPS-11, 14, 16, 17 | AC-39 to AC-46 |
| US-6 | As an **HR Manager** I want one line on the Payroll Entry with the count and up to 10 names, so I do not open 40 slips | 3 | Needs US-3 | Payroll Entry: 4 states | PRIV-1; OPS-12, 18, 19, 20 | AC-47 to AC-57 |
| US-7 | As an **Employee** I must not see the banner, note or my "over limit" label; as a **line manager** I must not see my team's; as **anyone** I must not find a new door | 3 | Must-not story | none (nothing is drawn) | SEC-4; PRIV-1, 2, 4; OPS-13, 34 | AC-58 to AC-63 |
| US-8 | As an **HR Manager of an existing company** I want the field added without changing any company, and a way to turn it off, so release is safe | 2 | | none | OPS-26, 28, 32, 33 | AC-64 to AC-68, AC-71 |
| | **Total: 8 stories, 26 points.** No story is 8. | | | | | |

Persona check: HR Manager (US-1 to 6, 8). Employee and line manager appear only as "must not" (US-7). CXO: no story. The brief decided CXO gets nothing new. System Manager is treated as CXO in this codebase (`access.py` 238-246) and only sees what slips already show.

**YouTrack-ready table** (not created by me):

| Summary | Persona | Pts | Linked ACs | Requirements |
|---|---|---|---|---|
| Company setting: Recovery limit (% of gross pay) with help and live line | HR Manager | 2 | AC-1 to 4 | OPS-27, 29 |
| Guard the limit: right HR only, valid values only, history kept | HR Manager | 3 | AC-5 to 10 | SEC-1, 2, 3 |
| Check each slip against the limit, never raise | HR Manager | 5 | AC-11 to 28, 69, 70 | OPS-4, 5, 15, 21 to 27 |
| Amber "Over limit" banner on the Salary Slip | HR Manager | 3 | AC-29 to 38 | OPS-7, 9, 30 |
| Over/within note on the slip, only if employees cannot read it | HR Manager | 5 | AC-39 to 46 | PRIV-2, 4; OPS-11, 14 to 17 |
| Payroll Entry line: count plus up to 10 names | HR Manager | 3 | AC-47 to 57 | PRIV-1; OPS-12, 18 to 20 |
| Employee, manager and print must not show it; no new door | Employee, line manager | 3 | AC-58 to 63 | SEC-4; PRIV-1, 2, 4; OPS-13, 34 |
| Migrate adds the field, touches no company; off-switch and rollback | HR Manager | 2 | AC-64 to 68, 75 | OPS-26, 28, 32, 33 |

## 6. States and transitions

There is no new workflow. The slip's own Draft, Submitted, Cancelled stay stock. The only new thing is a **computed** state on the slip, never stored.

```mermaid
stateDiagram-v2
    [*] --> Skipped: gross <= 0 or limit = 0 (AC-17, AC-18)
    [*] --> Within: total <= limit% of gross
    [*] --> Over: total > limit% of gross (AC-13)
    Within --> Over: HR raises an amount, or a recovery row is added, and saves (AC-13, AC-40)
    Over --> Within: HR lowers an amount, or the limit is raised, and saves (AC-31, AC-42)
    Over --> Over: re-save or submit with no change of state, no new note (AC-41)
    Within --> Within: re-save, nothing shown (AC-14)
    Skipped --> Within: gross or limit changes and slip saved
    Skipped --> Over: gross or limit changes and slip saved
    Over --> Skipped: limit set to 0 and slip saved (AC-17)
    Over --> [*]: slip cancelled, banner gone (AC-34)
    Within --> [*]: slip cancelled
```

| State | Actor and server-side guard that moves it | What is refused in this state | What is shown | AC |
|---|---|---|---|---|
| Skipped | Any save of the slip; the check reads gross and limit. Guard: wrapped, never raises | **Nothing.** The slice never refuses a save or a submit in any state | Nothing | AC-17, 18 |
| Within | Same | Nothing | Nothing. If the previous saved state was Over and notes are on, one note | AC-14, 42 |
| Over | Same | Nothing. Submit stays enabled | Banner (HR roles); note once if gate passed | AC-13, 29, 27 |
| Error inside the check | Any exception | Nothing. Slip saves | Nothing; one Error Log row | AC-23 |

Terminal: a cancelled slip. Nothing is reversible by this slice because nothing is stored; the state is recomputed at each save.

## 7. Permission and visibility matrix

Roles read from `salary_slip.json` and `payroll_entry.json` DocPerm (**proven**). The new field uses a code guard, not a permlevel (SEC-1, `advance_loans.py` 1261 note).

| Role | Company field: read | Company field: change | Slip banner (and `__onload` value) | Slip note (if built) | Payroll Entry line |
|---|---|---|---|---|---|
| HR Manager of company A | Yes | **Yes, company A only** | Yes | Yes | Yes (stock: HR Manager only) |
| HR User of company A | Yes (Company read) | **No** | Yes (slip read/write/submit, stock) | Yes | **No** (no Payroll Entry permission) |
| HR Manager of company B | Yes | **No, on A** | Per existing Company scope | Per existing scope | No for A's entry |
| System Manager / Administrator (CXO per `access.py`) | Yes | Yes, all companies | Only with an HR role too, or Administrator (stock: System Manager alone is refused the slip, proven in 04 finding 1) | Yes if permitted | Only with an HR role too, or Administrator (stock: refused the entry) |
| Employee (own slip) | Yes (`setup.py` 647-649: Company read) | **No** | **No** | **No** (PRIV-2) | **No** |
| Line manager (no HR role) | Yes (Employee role) | **No** | **No** | **No** | **No** |
| Guest / website | No | No | No | No | No (no new route) |

**Negative cases that must be tested:** employee does not see their own banner or note; a manager does not see a team member's; an HR Manager of B cannot change A's limit; an HR User cannot change any limit; guest reaches nothing; a user without Payroll Entry read gets no names.
**Not settled, not made worse:** Salary Slip and Payroll Entry have no company guard in `hooks.py` (01c Worry 1). HR with no Company User Permission may already read other companies' slips. The banner shows them figures they could already read. Not this slice's to fix. **Not checked:** which roles a CXO login holds on Grace.

## 8. Acceptance criteria

Sample figures are made-up (Meera Nair, gross ₹40,000). Money is shown as ₹ with Indian grouping (`advance_loans.rupees`, 355: whole rupees); where a figure has paise, show two decimals [ASSUMPTION: that is how the engineer reads the prototype's whole-rupee examples].

**Percentage display rule (my addition, consistent with 01b).** Percentage = total ÷ gross × 100, one decimal, trailing `.0` dropped. When **over**, round **up**. When **within**, round **down**. So 50.04% shows "50.1%" (never "50%" beside a limit of 50%), and 44.96% shows "44.9%". The over/within decision is made on money rounded to 2 decimals: `flt(total, 2) > flt(gross × limit ÷ 100, 2)`. Exactly 50% is within.

### US-1 · Company form (prototype: Company)
| AC | Given / When / Then |
|---|---|
| AC-1 | **Given** an HR Manager opens Company "Grace Retail" **When** the "Advances and loans" section is open **Then** a field labelled "Recovery limit (% of gross pay)" is next to "Advance limit (% of monthly pay)", with placeholder "50" |
| AC-2 | **Given** the same form **Then** under Advance limit the text is: "Caps the size of ONE advance request. It does not look at what is already being recovered." **And** under Recovery limit: "Caps the TOTAL taken back each month on one Salary Slip: Loan EMI + Advance Recovery + Loss Recovery. HR is warned when it goes over; the slip is not stopped. Empty means 50. 0 turns the warning off." |
| AC-3 | **Given** the field **When** HR types: nothing / 60 / 0 / 150 or "abc" **Then** the line below reads: "Empty: the limit is 50%." / "The limit is 60%." / "0: the warning is off for this company." / "Enter a number from 0 to 100, or leave empty for 50." |
| AC-4 | **Given** HR changes the value and saves **Then** the toast reads "Saved. The new limit shows the next time HR opens a slip or a payroll run." [new words, agreed by Surbhi, 16 Dec 2026] It shows only when this field's value changed [difference from prototype, which shows it on every Save; Surbhi to confirm, section 13 Q9] |

### US-2 · Guard (SEC-1, 2, 3)
| AC | Given / When / Then |
|---|---|
| AC-5 | **Given** an HR Manager whose company is B **When** they call `frappe.client.set_value` on company A's field **Then** `PermissionError` and the stored value is unchanged |
| AC-6 | **Given** an HR User of A, and an Employee-only user **When** each tries the same on A **Then** `PermissionError`, value unchanged |
| AC-7 | **Given** an HR Manager of A, a System Manager, or Administrator **When** they save a valid value on A **Then** it saves |
| AC-8 | **Given** an HR Manager of A **When** they save 999, -1, 100.01, or "abc" through REST **Then** it is refused with "Enter a number from 0 to 100, or leave empty for 50." and the stored value is unchanged (nothing clamped). Empty, 0, 50.5 and 100 are accepted |
| AC-9 | **Given** a change from empty to 60 saved with `ignore_version=False` **Then** one new Version row exists for that Company whose data names the field with old and new value, the user and the time. [Company change tracking is inferred from `test_company_scope_085.py` 378-408; engineer confirms it is on] |
| AC-10 | **Given** a company whose limit is empty **When** an unrelated Company field is changed and saved by the Desk form, by `doc.save()`, and by `set_value` **Then** the stored limit is still empty and a slip over 50% still shows the banner. This test **fails** if the field is a Float that stores 0 |

The refusal wording for AC-5/6 is not drawn in 01b. Proposed: "Only an HR Manager of this company or a System Manager can change the recovery limit." Not the held-day wording (01c SEC-1). [Needs UX/Surbhi yes, Q8]

### US-3 · The check (OPS and PRIV-3)
| AC | Given / When / Then |
|---|---|
| AC-11 | **Given** a slip with gross ₹40,000, limit empty **Then** the check reads the limit as 50 (₹20,000) |
| AC-12 | **Given** the new field's fieldname **Then** it is not in `POLICY_FIELDS`, and differs from `alvoraa_adv_cap_pct` (both exist). **And Given** a company with no loan policy, limit set to 60 **Then** `policy_set` is still False (break it by adding the field to the tuple and watch this fail) |
| AC-13 | **Given** Loan EMI ₹12,000, Advance Recovery ₹6,000, Loss Recovery ₹4,000 (total ₹22,000), gross ₹40,000, limit 50 **When** the slip is saved **Then** the check result is Over, 55% |
| AC-14 | **Given** total ₹20,000 on gross ₹40,000 limit 50 **Then** Within (exactly 50%). **And Given** total ₹20,040 **Then** Over, shown as "50.1%" |
| AC-15 | **Given** limit 60 **and** total ₹22,000 on ₹40,000 (55%) **Then** Within |
| AC-16 | **Given** a company migrated from before this slice (field empty) **When** a slip at 55% is saved **Then** it is Over at 50 with no data patch |
| AC-17 | **Given** limit 0 **Then** no banner, no note, and the Payroll Entry says the limit is off (AC-50) |
| AC-18 | **Given** gross 0, negative, or empty **Then** no banner, no note, no exception, slip saves |
| AC-19 | **Given** a slip whose only recovery row is Loss Recovery ₹24,000 on gross ₹40,000 **Then** Over, 60%. **And** `COMPONENTS` (`advance_loans.py` 1830) is unchanged and `check_slip_matches_report` gives the same result as before this slice |
| AC-20 | **Given** a slip with none of the three components (e.g. only Provident Fund) or a company with no loan policy and no pay rule set **Then** nothing is shown, no error, and the check still ran (it is not gated by `rule_set_for`) |
| AC-21 | **Given** Provident Fund ₹25,000 and Loan EMI ₹5,000 on gross ₹40,000 **Then** Within: only the three named components are counted |
| AC-22 | **Given** a slip in a company with no rule set and 2 held days, where gross after held-day deduction is ₹36,000 **Then** the percentage uses ₹36,000 (the slip's own gross), and the banner says "gross pay ₹36,000 on this slip" |
| AC-23 | **Given** the company read raises, or a recovery row amount is `None`, or gross is `None` **When** the slip is saved and submitted **Then** both succeed, no banner or note, and exactly one Error Log row titled "Recovery limit check failed" holds the slip name and none of the test's figures, employee name or company name. Remove the guard and this test fails (OPS-21, 22, PRIV-3) |
| AC-24 | **Given** the Error Log call itself raises **Then** the slip still saves (OPS-23) |
| AC-25 | **Given** the check on vs off **Then** at most 1 extra query for one slip, and the extra query count is the same for 20 slips and for 200 (OPS-15). **And** the check's position is last in the Salary Slip `validate` list, after `payroll_slip.on_salary_slip_validate` and `held_day.deduct_held_days` |
| AC-26 | **Given** 20 over-limit slips made by the Payroll Entry route **Then** `frappe.msgprint`, `frappe.throw`, `publish_realtime` and `show_alert` are called 0 times by this module, and a code search finds none of them in the new files (OPS-24) |
| AC-27 | **Given** an Over slip **When** it is submitted **Then** it submits; submit and print are enabled; Comment count from this check does not change on submit (OPS-25) |
| AC-28 | **Given** a leaver's final slip, gross ₹5,000, Loan EMI ₹5,000 **Then** Over, 100%, and submit works. No special leaver rule |

### US-4 · The banner (prototype: Slip)
| AC | Given / When / Then |
|---|---|
| AC-29 | **Given** an HR Manager opens draft Meera Nair, Over (AC-13), limit 50 **Then** under the title an amber block reads: tag "Over limit"; "Loan and advance recovery is ₹22,000, which is 55% of gross pay ₹40,000 on this slip. The company limit is 50%."; "Loan EMI ₹12,000 · Advance Recovery ₹6,000 · Loss Recovery ₹4,000 · Total ₹22,000"; "You can still submit this slip."; the status chip reads "Draft · Over limit"; the block has `role="status"` |
| AC-30 | **Given** HR lowers Loan EMI to ₹8,000 and saves **Then** the banner is gone; reopening shows none; the saved total is ₹18,000, 45% (verify through the check result) |
| AC-31 | **Given** a slip saved at 55% **When** HR raises the limit to 60 and re-saves the slip **Then** banner gone. **And When** HR changes the limit again **without** saving the slip, an already-open slip still shows the figure from its last load (nothing is stored; recalculated on next load or save) |
| AC-32 | **Given** a Within slip **Then** no banner and no chip change |
| AC-33 | **Given** an Over slip that is Submitted **Then** the banner stays with tag, sentence and parts, **without** "You can still submit this slip." (Surbhi, design check) |
| AC-34 | **Given** an Over slip that is Cancelled **Then** no banner [ASSUMPTION: not designed; a cancelled slip pays nothing. Q10] |
| AC-35 | **Given** limit 0, or gross 0 **Then** no banner and the slip looks as it does today |
| AC-36 | **Given** Over, Within, Skipped **Then** Submit is never disabled, hidden or relabelled by this slice |
| AC-37 | **Given** a user whose roles are only Employee, or a line manager with no HR role **When** they open that slip in Desk **Then** no banner and the form's `__onload` holds no recovery key (the value is not computed for them; server-side, not just hidden). HR User, HR Manager, System Manager see it |
| AC-38 | **Given** the finished `hooks.py` **Then** there is still ONE `doctype_js` dict, every earlier key is present, and the only new keys are `Salary Slip` and `Company` |

### US-5 · The note (conditional on the PRIV-2 gate)
| AC | Given / When / Then |
|---|---|
| AC-39 | **Gate.** **Given** an Employee-only user with a linked active Employee and a submitted over-limit slip, and that employee's line manager, over real HTTP **When** they call `getdoc`, `get_docinfo`, `/api/resource/Salary Slip/<name>`, run twice (Employee read removed; stock read in place) **Then** the result is recorded in the impact analysis. **If any call returns the note text with the stock read in place, no note code is written and AC-40 to AC-44 are not built.** The test must be shown to fail once by writing a note while the read is open |
| AC-40 | *(if built)* **Given** a slip first saved Over **Then** exactly one Comment: "Over limit. Loan and advance recovery is ₹22,000, which is 55% of gross pay ₹40,000. The company limit is 50%. You can still submit this slip." |
| AC-41 | *(if built)* **Given** that slip is saved 3 more times and submitted with no change **Then** 0 new Comments, and the query count equals the count with the check off (OPS-16, 17) |
| AC-42 | *(if built)* **Given** HR lowers Loan EMI to ₹8,000 and saves **Then** exactly one new Comment: "Within the limit now. Loan and advance recovery is ₹18,000, which is 45% of gross pay ₹40,000. The company limit is 50%." The first Comment stays. Raising it again adds one more Over note |
| AC-43 | *(if built)* **Given** a new slip made by Payroll Entry already Over **Then** 1 Comment. **Given** a new slip that is Within **Then** 0 |
| AC-44 | *(if built)* **Given** the Comment write fails **Then** the slip still saves; the failure is logged as in AC-23 |
| AC-45 | **If the gate fails** **Given** any slip, Over or Within **Then** 0 Comments are written by this slice, and AC-29, AC-33 and AC-47 still pass |
| AC-46 | **Given** a slip goes Over then Within **Then** the counts of `Email Queue`, `Notification Log` and `ToDo` do not change (PRIV-4) |

### US-6 · Payroll Entry line (prototype: Payroll Entry)
| AC | Given / When / Then |
|---|---|
| AC-47 | **Given** Payroll Entry HR-PAY-2026-12 with 40 slips, 3 over **When** an HR Manager opens it **Then** an amber block reads "3 of 40 slips are over the recovery limit" and "Meera Nair, Arjun Rao, Kavita Iyer"; each name is a link that opens that person's Salary Slip |
| AC-48 | **Given** 14 over **Then** "14 of 40 slips are over the recovery limit", 10 names, then "and 4 more" |
| AC-49 | **Given** 0 over **Then** a neutral (blue) block "0 of 40 slips are over the recovery limit." Changed from green by her decision, 16 Dec 2026. |
| AC-50 | **Given** limit 0 **Then** a grey block "The recovery limit is off for this company, so slips are not checked." |
| AC-51 | **Given** 2 of the 40 slips have gross 0 **Then** they are not listed, not counted as over, and still count in the 40 [ASSUMPTION: "40" is all non-cancelled slips of the entry, as the prototype's "Slips made" shows; Q11] |
| AC-52 | **Given** an entry with no slips yet, or a cancelled entry, or cancelled slips **Then** no line; cancelled slips are not counted |
| AC-53 | **Given** entries of 40 and of 500 slips **Then** the server makes the same number of queries for the line, 2 or fewer, with the entry's slips chosen by `payroll_entry` in the database (OPS-18, 19) |
| AC-54 | **Given** the data sent for the line **Then** it holds slip names, employee names and two counts, and no money value or percentage (PRIV-1) |
| AC-55 | **Given** a user without Payroll Entry read, an HR Manager of B opening A's entry, or a Guest **Then** no names are returned; Frappe refuses (SEC-4, OPS-12) |
| AC-56 | **Given** more than 10 over **Then** names are shown in A to Z order of employee name [ASSUMPTION; Q12] |
| AC-57 | **Given** a multi-company situation **Then** the limit used is the Payroll Entry's own company (one `company` field, `payroll_entry.json` 72). A slip tied to the entry whose company differs is checked against the entry's company limit [ASSUMPTION: stock never makes one; no extra code] |

### US-7 · Must-nots
| AC | Given / When / Then |
|---|---|
| AC-58 | **Given** the PDF from `hr_api.download_payslip` for an Over slip **Then** it holds none of "Over limit", "recovery limit", "Within the limit now" (PRIV-2c, OPS-13) |
| AC-59 | **Given** `hr_api._payslip_payload` **Then** it gains no key (PRIV-2d) |
| AC-60 | **Given** all new files, translations and screens **Then** none contains "blocked", "refused", "violation", "compliant" or "lawful" (OPS-34, 01b criterion 8). The SEC-1 message above passes |
| AC-61 | **Given** the diff **Then** the `ignore_permissions` counter gate has not gone up; no `allow_guest`, no new route, report or export (SEC-4) |
| AC-62 | **Given** the line manager of Meera Nair, no HR role **Then** AC-37 and AC-55 hold for them |
| AC-63 | **Given** a Payroll Entry line reached by a user with permission **Then** it names people only on that screen; nobody else receives it (PRIV-1) |

### US-8 · Migrate and off-switch
| AC | Given / When / Then |
|---|---|
| AC-64 | **Given** a throwaway copy of the dev database **When** migrate runs twice **Then** one Custom Field row exists for the fieldname, on Company; `tabCompany` rows changed by migrate = 0; the field is empty on every existing company (OPS-28; read the values back) |
| AC-65 | **Given** `patches.txt` **Then** it has no new line for this slice |
| AC-66 | **Given** an existing company on a migrated copy **Then** AC-16 holds there |
| AC-67 | **Given** a dev company set to 0 **When** an Over slip is saved **Then** the banner is gone (rollback step 1, OPS-32) |
| AC-68 | **Given** the local bench with ~500 slips **Then** the Payroll Entry opens in 3 s or less, and the number and the bench name are written in 04 (OPS-20) |
| AC-71 | **Given** the limit is changed **When** an old saved slip is opened but not saved **Then** its Comments are unchanged and nothing re-checks it (OPS-33) |

**Added after the first draft of this list:** the leaver case is AC-28; "Change monthly amount" (slice 174-176) is AC-69 below.

| AC | Given / When / Then |
|---|---|
| AC-69 | **Given** an Employee Advance recovery lowered through "Change monthly amount" **When** the next slip for that month is saved **Then** it uses the new Additional Salary amount and shows the new percentage |
| AC-70 | **Given** a slip checked, then the employee's reporting manager changed **When** the slip is re-saved **Then** the result is the same (the check reads only slip and company) |

## 9. Edge cases (ones that happen)

| # | Case | What the spec says | AC |
|---|---|---|---|
| EC-1 | Slip with **none** of the three components | Nothing shown, no error | AC-20 |
| EC-2 | **Held or part-period slip**: gross is lower, percentage looks high | Use the slip's own gross, as decided; the banner names it. Check runs after held-day and engine hooks. Where a company has a rule set, the engine sets gross; same | AC-22, 25 |
| EC-3 | **Loss Recovery missing from `COMPONENTS`** | New tuple with three names; `COMPONENTS` untouched, because five callers (listed in section 2) depend on it | AC-19 |
| EC-4 | **Multi-company Payroll Entry** | Entry's own company limit; stock has one company per entry | AC-57 |
| EC-5 | **More than 10 over** | 10 names, then "and N more" | AC-48 |
| EC-6 | Gross 0, negative, empty | Silent | AC-18 |
| EC-7 | Limit changed after slips were saved | Not re-checked until saved again; toast says so | AC-4, 75 |
| EC-8 | Limit changed, then a slip re-saved with the same figures | The "was it over before" test uses today's limit, so a "Within the limit now" note may be missing. Accepted: the banner is the live truth, the note is a reminder | AC-31 |
| EC-9 | Amended or re-created slip | Treated as a new slip: first save over, one note (if built) | AC-43 |
| EC-10 | Two HR users save the same slip together | Frappe's own timestamp check refuses the second save; each save recomputes from the slip. Nothing added | none (stock) |
| EC-11 | Component renamed by a tenant | Check goes quiet. **Not detected.** Residual risk, named only (01c Worry 2) | none; Q13 |
| EC-12 | Rate of 0.5 or 100 | 100 accepted (nothing can exceed it except above-gross recovery) | AC-8 |
| EC-13 | Leaver's final slip | Warns correctly; no special rule | AC-28 |
| EC-14 | Back-dated slips, probation, re-hire, time zones, DST | Check reads only the slip and company, so none changes it | none, by design |

## 10. Non-functional (from `nfr-budget.md` and `07` OPS)

| Item | Number for this slice | Test |
|---|---|---|
| Per-slip queries | 0 extra (cached company read); at most 1 per process | AC-25 |
| Payroll Entry line | 2 queries or fewer at 40 and at 500 slips; page load within 3 s | AC-53, 68 |
| Volume | Grace: a few hundred slips per month. Over-limit notes at most one per slip per state change | AC-41 |
| Background | No new job or queue. Payroll Entry already creates slips in the background; the check runs inside that save | AC-26 |
| Sensitive data | Pay figures only on screens that already show them; none in logs | AC-23, 54 |
| Retention | Notes die with the slip; Error Log as stock; nothing else stored | section 14 |
| Load on employee portal | None. The Desk script loads only for Desk users opening the doctype (OPS-8, not measured) | none |

## 11. Notes for the engineer (constraints, not design)

- **One rule, one place.** A single Python function returns the result (state, total, percentage, limit, parts). The slip's `onload` and Payroll Entry's existing `onload` (`payroll_entry.py` 71) carry it to the screen, only for the roles in AC-37 and AC-55. [UNVERIFIED: whether Frappe re-runs `onload` for the document returned after Save. If not, the banner must be refreshed from a re-read after save. Engineer confirms on the bench.]
- **Note posting must sit inside the guard.** Do not append to `doc.flags.alvoraa_notes` and ride on `post_slip_notes` (448-456): it is not wrapped.
- **Run the PRIV-2 gate first.** If the note is dropped, three stories shrink: no state-change logic, no Comment writes, no OPS-14, 16, 17 work.
- **Do not call `rule_set_for`** as a gate (OPS-4, 07 §1).
- **Company live line and toast** need `public/js` for `Company` (new key, AC-38).

## 12. Migration and backfill

- **Create:** one Custom Field row, by the existing Company field list on migrate.
- **Default/recompute:** nothing. Empty reads as 50. No patch. No row in any company is written.
- **Rollback:** (1) set the field to 0 per company, one save, no deploy. (2) redeploy the previous tag with migrations off. (3) The Custom Field and any Comments stay. Measured rollback time not known (OPS-32, about 7 minutes per lesson 22).
- **Dry run:** on a throwaway copy per `REHEARSAL.md` (AC-64). [Not read by me]

## 13. Notifications, localisation, accessibility, audit

- **Notifications:** none. No email, bell, ToDo or push (PRIV-4, AC-46). Frappe's form refresh is the only live update.
- **Strings:** every sentence in section 8 is wrapped for translation (`__()` in JS, `_()` in Python). Hindi: not drafted, English only, HR-only Desk (brief decision). Rupee format: Indian grouping. Dates in notes follow the user's Desk format.
- **Accessibility:** the banner never relies on amber alone: the words "Over limit" and the figures carry the meaning. `role="status"`. Names are real links. Desk on laptop; frontline staff see nothing.
- **Audit:** the limit's changes are in Version history on Company (AC-9). The check's failure is in Error Log (AC-23). The note, if built, can be edited by the HR user who wrote it (01c, residual risk): a reminder, not evidence. Refusals of SEC-1 may not be logged: the security log is known empty (ALV-391). I do not claim they are.

## 14. Compliance-impact sub-analysis

**I am not a lawyer. Nothing here is a legal ruling.** Built on 01c; I do not re-derive it.

### 1 · Data touched
| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Company limit % | internal (company policy) | Choose the warning threshold | Employment processing, 01c section 2 | New field, a setting, not personal data |
| Slip gross, three recovery amounts, total, % (banner) | sensitive (pay) | Warn HR before submit | Employment (DPDP s.7(i) as recorded in baseline) | **No.** Worked out from the slip; not stored |
| Slip note (if built) | sensitive (pay; Loss Recovery implies a loss) | Reminder to HR | Same | Stored Comment; only if PRIV-2 passes |
| Payroll Entry names and counts | sensitive (pay-adjacent) | Find the exceptions | Same | **No.** Not stored |
| Error Log row | internal | Find silent misses | Same | Slip name only |

Minimisation: no new personal data is collected. The outcome needs no new collection.

### 2 · Obligations engaged
| Obligation | Source | What the slice must do | Feature |
|---|---|---|---|
| Total deductions in a wage period not above 50% of wages | Code on Wages s.18(3), per 01c (secondary source; counsel 13 Dec as paraphrased in our notes) | Help the employer notice. **Not** claim compliance | Banner and Payroll Entry line; AC-60 |
| Reasonable safeguards, access control | DPDP s.8(5), Rule 6(1)(b), baseline | Keep pay figures to people who already see slips | AC-37, 55, 58, 59, 62 |
| Retention | counsel 24 Nov, as recorded in memory | Nothing new kept | none |

`compliance-feature-map.md`: I did not find a feature that already covers this check [not checked line by line; engineer to confirm none is duplicated].

### 3 · Visibility delta
New to see: **nothing for anyone who cannot already open the slip.** HR User sees the banner on slips they already read. The Payroll Entry names go only to Payroll Entry readers (HR Manager). **Must not see:** employee (own banner, note or label), line manager (team's), HR of another company (changing the limit), guest (anything). If Employee read on Salary Slip is still on Grace, the employee could read a note through the API: this is why the note is gated (PRIV-2).

### 4 · Decision automation
No. The system warns; the HR person decides. Accountable human: the HR user who submits. The employee is told nothing by this slice. Contest: not applicable, as nothing is decided or changed. Pay is not altered.

### 5 · Retention and deletion
Nothing changes. The note, if built, lives and dies with the slip. Nothing survives an erasure request that did not already.

### 6 · ⚠ Open compliance questions
| Question | Who decides | Blocks |
|---|---|---|
| ⚠ COMPLIANCE Q5(1): is warn-only acceptable to counsel? (2) does "wages" mean slip gross? | Surbhi, to counsel | Any claim to a customer. Not the build |
| ⚠ COMPLIANCE new (01c): s.18(3) as read counts all s.18(2) deductions (tax, social security too); we count three. Must the screen say what it leaves out? | Surbhi, to counsel | Any compliance wording, `docs/security/questionnaire-answers.md`, sales copy. Not the build |
| ⚠ Residual risk acceptance (01c section 11): warn-only, three of 15 heads, editable note | Surbhi, in writing | Switch-on at Grace, not the build |

### 7 · AI features
None. Fully deterministic. No prohibited capability is needed.

## 15. Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| Q1 | Field type: Data (my recommendation) or Float, decided by AC-10 on the bench | Engineer | First day of build. Not Surbhi's call unless the label shows differently |
| Q2 | PRIV-2 gate: does Grace's site still give the Employee role read on Salary Slip? Read-only look at Grace's `Custom DocPerm` for Salary Slip, with Surbhi's go-ahead | Engineer, Surbhi | The note only |
| Q3 | Counsel items in section 14 | Surbhi to counsel | Claims, switch-on |
| Q4 | Grace's first run, who reviews the count (brief Q6) | Surbhi | Switch-on |
| Q5 | OPS-31: who reads the Error Log after the first Grace run, and on what day. Default: the shipping engineer | Surbhi | Release plan |
| Q8 | Wording of the SEC-1 refusal (proposed in section 8) | UX, Surbhi | AC-5/6 text |
| Q9 | Toast only when the value changed (my change) or on every Save (prototype) | Surbhi | AC-4 |
| Q10 | Banner on a **cancelled** slip: none (assumed) | Surbhi | AC-34 |
| Q11 | "40" counts all non-cancelled slips including gross 0 (assumed) | Surbhi | AC-51 |
| Q12 | Name order A to Z (assumed). Alternative: highest percentage first, which would need the percentage sorted but not shown | Surbhi | AC-56 |
| Q13 | A renamed component is not detected. Accept? | Surbhi | none; risk named |
| Q14 | OPS-30 to read "Salary Slip and Company" | DevOps | AC-38 |

None blocks the first day of work. Q1 and Q2 are the first two tasks of the build.

## 16. Traceability

Tests do not exist yet. "Covered" means an AC exists; the named test file is written at stage 4 (test engineer). A row is a claim that the AC is testable, not that a test exists.

**Brief**
| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Brief | Company setting, 50 default, empty = 50, 0 = off | US-1, 3 | AC-1, 3, 11, 16, 17 | covered |
| Brief | Base is slip gross | US-3 | AC-13, 22 | covered |
| Brief | Three components only | US-3 | AC-19, 21 | covered |
| Brief | Warn only, never refuse | US-3, 4 | AC-27, 36 | covered |
| Brief | Gross 0 silent | US-3 | AC-18, 51 | covered |
| Brief | Payroll Entry count plus up to 10 names | US-6 | AC-47, 48 | covered |
| Brief | Submitted slip keeps banner, no "submit" line | US-4 | AC-33 | covered |
| Brief | Check Comment readability before the note | US-5 | AC-39, 45 | covered |
| Brief | §6 WOW (slip banner text; entry line) | US-4, 6 | AC-29, 47 | covered |
| Brief | §7 thin slice items (setting, check, warning, count, never raises, skip gross <= 0, Loss Recovery) | US-1 to 6 | AC-1 to AC-57 | covered |
| Brief | §7 "Not doing" (refusing, auto-lower, other components, net base, report, acknowledge, overrides, data patch) | none | AC-21, 27, 65 prove the ones testable; the rest build nothing | not adopted, by Surbhi 16 Dec |
| Brief | §8 do not put in `POLICY_FIELDS`; no reuse of `alvoraa_adv_cap_pct` | US-3 | AC-12 | covered |
| Brief | §9 success: quality, safety | US-3 | AC-13, 23 | covered; efficiency and adoption are after-release questions to Grace, no AC (nothing to test) |
| Brief | §11 downside; must not say "compliant" | US-7 | AC-60 | covered |
| Brief | §13 other cases (limit change, leaver, gross 0, check fails, no loans) | US-3, 8 | AC-71, 28, 18, 23, 20 | covered |
| Brief | §14 risks: silent miss, two limits, false comfort | US-1, 3, 7 | AC-23, 2, 60 | covered |
| Brief | §15 kill criteria | none | none | process, not behaviour: for Surbhi at first Grace run |
| Brief | Q1 gross | US-3 | AC-22 | covered |
| Brief | Q2 ten names | US-6 | AC-48 | covered |
| Brief | Q3 comment readers | US-5 | AC-39 | covered |
| Brief | Q4 empty and 0 | US-1, 3 | AC-3, 11, 17 | covered |
| Brief | Q5 counsel | none | none | open, section 14; blocks claim only |
| Brief | Q6 Grace review | none | none | open, blocks switch-on |
| Brief | Employee, manager, CXO nothing new | US-7 | AC-37, 62 | covered |

**Prototype**
| Screen / state | Story | AC | Status |
|---|---|---|---|
| Company: blank, set 60, zero, help lines, live line, bad value, toast | US-1 | AC-1 to 4 | covered; toast timing differs (Q9) |
| Slip: over | US-4 | AC-29 | covered |
| Slip: within (after change) banner gone; note | US-4, 5 | AC-30, 42 | covered |
| Slip: limit off | US-3, 4 | AC-17, 35 | covered |
| Slip: gross 0 | US-3 | AC-18, 35 | covered |
| Slip: Draft chip "Draft · Over limit" | US-4 | AC-29 | covered |
| Slip: submitted (not drawn; described in 01b) | US-4 | AC-33 | covered, **not drawn** |
| Payroll Entry: 3 of 40, 14 of 40, none over, limit off | US-6 | AC-47, 48, 49, 50 | covered |
| Prototype toast on Submit "Submitted. The slip was not stopped: the limit is a warning only." | none | none | **Not adopted: it is a prototype illustration of Desk's own submit message; the spec adds no submit message (AC-26, 36). Needs Surbhi to confirm** |
| Prototype Activity empty line "No recovery-limit notes on this slip." | none | none | **Not adopted:** Desk draws no such line; would be new code for no job. Needs Surbhi's yes |

**Security and privacy**
| ID | Story | AC | Status |
|---|---|---|---|
| SEC-1 | US-2 | AC-5, 6, 7 | covered |
| SEC-2 | US-2 | AC-8 | covered |
| SEC-3 | US-2 | AC-9 | covered |
| SEC-4 | US-7 | AC-12, 55, 61 | covered |
| PRIV-1 | US-6, 7 | AC-54, 63 | covered. The note text template check is in AC-40 |
| PRIV-2 | US-5, 7 | AC-39, 45, 58, 59 | covered |
| PRIV-3 | US-3 | AC-23, 24 | covered |
| PRIV-4 | US-5 | AC-46 | covered |

**DevOps**
| ID | AC | Status |
|---|---|---|
| OPS-1 | AC-12 | covered |
| OPS-2 | AC-16, 65 | covered |
| OPS-3 | AC-26 | covered |
| OPS-4 | AC-18, 23, 25 | covered |
| OPS-5 | AC-19 | covered |
| OPS-6 | AC-68 | covered (merged into OPS-20) |
| OPS-7 | AC-38 | covered |
| OPS-8 | none | FYI, P4. Not measured; no behaviour. Left out with reason |
| OPS-9 | AC-30, 31 | covered |
| OPS-10 | AC-53 | covered |
| OPS-11 | AC-39 | covered |
| OPS-12 | AC-55 | covered |
| OPS-13 | AC-58 | covered |
| OPS-14 | AC-41 | covered |
| OPS-15 | AC-25 | covered |
| OPS-16 | AC-41 | covered |
| OPS-17 | AC-40 to 43 | covered |
| OPS-18 | AC-53 | covered |
| OPS-19 | AC-53 | covered. Assumption confirmed: slips selected by `payroll_entry` (`payroll_entry.py` 238, 316) |
| OPS-20 | AC-68 | covered |
| OPS-21 | AC-23 | covered |
| OPS-22 | AC-23 | covered |
| OPS-23 | AC-24 | covered |
| OPS-24 | AC-26 | covered |
| OPS-25 | AC-27 | covered |
| OPS-26 | AC-12 | covered |
| OPS-27 | AC-3, 8, 11, 14, 17 | covered |
| OPS-28 | AC-64 | covered |
| OPS-29 | AC-2, 12 | covered |
| OPS-30 | AC-38 | covered, with the Company key (section 0 item 4) |
| OPS-31 | none | A person reads the Error Log after the first Grace run; release step in 07 §5, no code. Decision pending (Q5) |
| OPS-32 | AC-67 | covered |
| OPS-33 | AC-71 | covered |
| OPS-34 | AC-60 | covered |
| OPS-35 | none | Release step (deploy path, three proofs); in 07 §5, no behaviour |

**Persona scenarios** (brief section 12, all 20 rows, plus mine)
| Heading | Scenario | AC | Status |
|---|---|---|---|
| Cross-functional | Loss Recovery missed by `COMPONENTS` | AC-19 | covered |
| Cross-functional | Slip rebuilt on every save, nothing stored | AC-30, 31 | covered |
| Cross-functional | Held days or part-period gross | AC-22, 25 | covered |
| Cross-functional | Leaver's final slip | AC-28 | covered |
| Cross-functional | Loans 174-176 change monthly amount | AC-69 | covered |
| Cross-functional | Payroll Entry makes slips in the background | AC-26, 47 | covered |
| Cross-functional | Reports, exports, employee payslip print show the note | AC-39, 58, 59 | covered |
| Cross-functional | Company with no loan policy (DTC) | AC-12, 20 | covered |
| Cross-functional | Manager change or transfer | AC-70 | covered |
| Usage bias | HR works in bulk, will not open 40 slips | AC-47 | covered |
| Usage bias | HR opens, saves, opens again: no repeat note | AC-41 | covered (if note built) |
| Usage bias | HR lowers the EMI: needs "within now" | AC-30, 42 | covered; the note half drops if the gate fails (AC-45) |
| Usage bias | Never opens Desk: employee, manager, CXO | AC-37, 62 | covered |
| Usage bias | Hindi-first HR | none | **Out, later**: Surbhi approved the brief with "Out" (16 Dec) |
| Usage bias | Setting empty on existing companies | AC-16, 66 | covered |
| Psychology | Employee sees "over limit" beside their name | AC-37, 58, 59 | covered |
| Psychology | Warning read as an order | AC-29, 60 | covered |
| Psychology | Line manager learns who is in debt | AC-62 | covered |
| Psychology | HR sets 100 or 0 to silence it | AC-9, 50 | covered: Version row, and "limit is off" line. No extra note (Q4 decision) |
| Psychology | Slip note on a shared screen | none | **Out**, Surbhi, brief approval |
| Scenario (mine) | Float turns empty into 0 on any Company save | AC-10 | covered |
| Scenario (mine) | New hook placed before held-day hook sees the wrong gross | AC-22, 25 | covered |
| Scenario (mine) | HR User (not Manager) sees banner; cannot see Payroll Entry line | AC-37, 55 | covered |
| Scenario (mine) | Editing `COMPONENTS` would break the report check | AC-19 | covered |
| Scenario (mine) | Cancelled slip or entry | AC-34, 52 | covered, assumed (Q10) |

**Gaps:** none unmarked. Items without an AC are listed above with a reason: OPS-8, 31, 35, brief §15, Q5, Q6, Hindi, shared screen, two prototype extras.

## 17. Definition of Ready

| Box | Result |
|---|---|
| Brief: one persona, one outcome; job in her words; competitors; Kano; persona enhancements; WOW; out of scope; approved | Pass |
| Brief flowchart shows every decision with cancelled and leaver branches | **Partly.** Leaver and gross-0 are in "Other cases"; cancelled slip is not. Covered here by AC-34, 52. Minor |
| Prototype exists and was reviewed | Pass (design-check decisions recorded) |
| Feedback logged in `ux-learnings.md` | **Not checked.** The file shows as modified in git status; I did not read it |
| Every state designed | Pass for the three screens. Submitted and cancelled slip are described, not drawn (AC-33, 34) |
| `01c` with SEC and PRIV | Pass |
| `07` §1 to 3 with OPS | Pass (one correction, section 0 item 4) |
| Gap analysis from source | Pass |
| Stories, INVEST, sized, with must-nots | Pass: 8 stories, 26 points |
| Every story has Given/When/Then with an oracle | Pass: 71 ACs |
| Traceability complete | Pass, with reasons for left-out items |
| Permission matrix with negatives | Pass |
| State diagram with actor, guard, refused, AC | Pass |
| Edge cases | Pass (14) |
| NFR numbers | Pass |
| Migration stated | Pass: "nothing" written down |
| Compliance sub-analysis | Pass |
| Every ⚠ COMPLIANCE names a decider and what it blocks | Pass |
| No prohibited capability | Pass |
| Open questions have owners; none blocks day one | Pass |

**Verdict: PASS.** Two boxes are partial or unchecked (flowchart branches, ux-learnings). That is not more than two failures. Conditions: the engineer settles Q1 and Q2 before writing the rest, and Surbhi answers Q9 to Q12 at the strategy gate (all have a default).

## 18. Subtract pass and recommendations to drop

Removed from my own draft: a stored "last warned" field, a custom report of skipped slips, a de-duplication of Error Log rows, a name-sorting option, any JavaScript copy of the rule. **Recommend dropping**, for Surbhi's yes:
1. **US-5, the note (5 points).** The gate will probably fail with the stock Employee read. If it does, three stories shrink and the "within now" message goes. Run the gate first; do not build speculatively.
2. The prototype's Submit toast and the empty Activity line (Not adopted above): they are drawings of Desk, not new behaviour.
3. AC-4's "toast on every Save": I changed to "only when the value changed". Revert if she wants exact parity.

**Assumptions:** `[ASSUMPTION]` tags are inline: money display (section 8), AC-34, 51, 56, 57; "Company change tracking is on" (AC-9); the field name is free (section 3); `onload` refresh after save (section 11, UNVERIFIED).
