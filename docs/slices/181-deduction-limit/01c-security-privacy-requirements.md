---
slice: 181-deduction-limit
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-16
status: draft
inputs: [01-product-brief.md, 01b-ux-design.md, prototype-v1/index.html, 07-devops-inputs.md]
---
# 181 Deduction limit: security and privacy requirements (ALV-704)

**Tier:** 1 (pay). **Read:** worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, from `origin/dev` 9df083e16. Files only. I touched no container, bench, site or server, and I committed nothing.
**Labels:** **proven** = I read the file and line today · **inferred** = drawn from what I read, basis given · **not checked** = I could not check it, and I say what access is needed.

**Bottom line.** This is a warning built from figures HR can already see. It adds no new person who sees pay. The risks are small and specific: (1) HR in one company changing another company's limit, (2) a stored note being readable through the API by the employee, (3) pay figures in an error log, and (4) a "no warning" being read as "lawful". **The law covers more than this check does.** As I read it, s.18(3) caps the total of *all* s.18(2) deductions, not only these three (see Obligations). That limits what we may claim. It does not stop the build.

---

## 1. Threat model, four questions

1. **Who wants this data, and how do they get it most cheaply?** A curious colleague or line manager who wants to know who is deep in debt. The cheapest route is the API, not a screen: `frappe.desk.form.load.getdoc` sends a slip's Comments to anyone who can read the slip (see §4). A second actor is an HR user who wants the warning to go away. The cheapest route is to set the limit to 0 or 100.
2. **Blast radius of one mistake.** One employee's pay figures, if a note is readable by the wrong person. One company's warning switched off, if a stranger can change the setting. Nothing in this slice reaches across tenants. Every read is on one site.
3. **What does it make possible that was impossible before?** A stored sentence on the slip saying "over limit, 55%". Today no record says this. It also adds a list of up to 10 names of people over the limit on the Payroll Entry. Both are derived from data that already exists. Nothing new is collected.
4. **How would we find out?** If a check fails, it must leave an Error Log row (PRIV-3). If someone changes the limit, a Version row records it (SEC-3). If the limit is off, the Payroll Entry says so in words (01b). If a stranger reads a note, **nothing would tell us**. That is why the note's readers are proven before it is written (PRIV-2).

## 2. Data inventory

| Item | Contents | Class [ASSUMPTION: Frappe has no sensitivity class register; I use the baseline's words] | Purpose | Stored? Retention | Who may see it |
|---|---|---|---|---|---|
| Company field "Recovery limit (% of gross pay)" | One number | Company setting, not personal data | Choose the warning threshold | On Company, for the life of the company. Changes kept in Version | Anyone with Company read. That includes the Employee role (`hrms/hrms/setup.py` 647-649 gives Employee `Company: read`; **proven**). This is harmless: it is a company policy figure |
| Slip banner | Gross pay, Loan EMI, Advance Recovery, Loss Recovery, total, %, limit | Personal data, pay. Loss Recovery also implies "this person caused a loss" | Warn HR before submit | **Not stored.** Worked out on each form load | Only someone who already opens that slip in Desk |
| Slip note (Comment) | Same sentence as the banner, once per change of state | Same as above | Record that HR was warned | Stored as a `Comment` row. Frappe also copies its first 97 characters into the slip's `_comments` column (`frappe/core/doctype/comment/comment.py` `update_comment_in_doc`, lines 112-152, **proven in Frappe 16.22.0**, a different checkout). It lives as long as the slip: 5 years from the end of the wage month at most (counsel 24 Nov, as recorded in memory; **not re-read**) | Anyone who can read the slip (§4) |
| Payroll Entry line | Count, total, up to 10 employee names with slip links | Personal data. A name on this list says "heavy recovery this month" | Let HR find the exceptions | **Not stored.** Worked out on form load | Payroll Entry readers. Stock: HR Manager only (`payroll_entry.json` permissions, **proven**) |
| Error Log row, only if the check fails | The slip name and a traceback | Must hold no pay figure (PRIV-3) | Find silent misses | Frappe Error Log; how long it is kept on our sites is **not checked** | System Manager [inferred from stock Error Log permissions; not read] |

**Purpose and lawful basis.** This is processing for employment (DPDP s.7(i), wording as recorded in the baseline §2, re-read 23 Nov 2026). Nothing is newly collected. This is **inference**, not legal advice.

## 3. Who must NOT see what

| Actor | Must not see | How it is kept from them | Label |
|---|---|---|---|
| **Employee** (own slip) | The banner, the note, the "over limit" label | Banner: Desk form script only. The portal never loads it. Portal payload: an explicit field list with no comments (`hr_api._payslip_payload`, 2236-2266, **proven**). PDF: the repo's three Salary Slip print formats mention no comment or timeline (grep, **proven**). Tenant-made print formats live in site data: **not checked**. API: see §4. **Not settled** | mixed |
| **Line manager** | Any team member's banner, note or name on the Payroll Entry list | Manager User Permissions cover four named doctypes, "never all document types", because the Employee role can read Salary Slip (`manager_scope.py` 24-27, **proven**, comment only). Payroll Entry: HR Manager only (**proven**, stock json) | proven for the design; behaviour **not run** |
| **CXO** | Nothing new | If the CXO holds a role that already reads slips, the banner shows them only figures already on the slip. No widening. **Not checked**: which roles a CXO login holds on Grace | inferred |
| **HR of another company** | That company's banner, notes, Payroll Entry names, and the right to change its limit | Reads: Salary Slip and Payroll Entry have **no** app-level company guard in `hooks.py` (no entry in `permission_query_conditions` or `has_permission`, **proven**). They rely on Company User Permissions. That gap is older than this slice (see Worries). Writes: SEC-1 | partly proven |
| **Guest / website visitor** | Everything | No new route, no `allow_guest` (SEC-4) | requirement |

## 4. Can an employee or the payslip print read a Salary Slip Comment?

**What I can prove from code:**

1. Our Comment hooks guard **only Employee Advance**. For every other doctype, `comment_has_permission` returns `True` and `comment_query_conditions` adds no limit (`alvoraa_portal/advance_access.py` 182-200; wired at `hooks.py` 770 and 808). **Proven.**
2. The form loader does not use Comment permissions. `get_docinfo` and `getdoc` check `read` on the **slip**, then fetch its Comments with `frappe.get_all`, which skips permissions (`frappe/desk/form/load.py` 93-97 and `add_comments` 135-150). **Proven in Frappe 16.22.0** from another checkout. Our own `salary_slip_history.py` docstring (lines 46-60) records the same for Version rows in **16.35.0**, read 29 Nov 2026. It adds that a Website User can call `getdoc` directly. The bench runs 16.33.1 (memory note). **Inferred** to be the same there.
3. So **whoever can read a slip can read every note on it, through the API.** No screen we build shows it. `getdoc` and `get_docinfo` appear in `alvoraa_portal` only in tests and in that docstring (grep, **proven**).
4. Can the Employee role read Salary Slip? The stock DocPerm says **yes**: Employee has read and print (`salary_slip.json`, **proven**). Commit `30e2d137a` (14 Sep 2026) says Employee read is to be removed "as a tenant setting, applied separately". `hr_api.py` 2127 and 2166 say it "no longer" holds it. **I found no code in the repo that removes it.** So whether it is gone depends on each site's Custom DocPerm rows. **Not checked for Grace.** I would need a read-only look at Grace's `Custom DocPerm` rows for Salary Slip, with Surbhi's go-ahead.
5. Print: the PDF path is `hr_api.download_payslip` → `frappe.get_print` with the default print format (`hr_api.py` 2273, 2290-2297, **proven**). `_comments` is not a field in the slip's meta, so a standard print format does not draw it (**inferred**). A Jinja print format made on a tenant could. **Not checked.**

**What this means.** If Employee read is still on a tenant, an employee can read the note about themselves through the API. Where a User Permission is wider than one person, others can read it too. For the employee, the note holds only their own figures. The new things it shows are the label "Over limit" and the percentage. That is not a confidentiality breach, but it is the outcome the design rules out. For anyone else, the note adds little to a slip they can already open in full. The real fault there is the old back door that `30e2d137a` describes, not this slice.
**Surbhi's 16 Dec decision stands:** if an employee can see the note, the note is dropped and the banner stays. PRIV-2 turns that into a test.

## 5. Abuse cases

| Who | What they try | What stops or reveals it | Req |
|---|---|---|---|
| HR of company B | Sets company A's limit to 0 through REST `set_value` | Refused unless HR Manager of A or System Manager | SEC-1 |
| HR User (not HR Manager) of A | Changes A's limit | Refused | SEC-1 |
| HR Manager of A | Sets 999 or -5 through REST, past the browser check | Refused on the server, not clamped | SEC-2 |
| HR Manager of A | Sets 0 or 100 to silence it | Allowed by design (0 = off). Revealed by a Version row with who and when, and by the Payroll Entry line "The recovery limit is off for this company" | SEC-3 |
| HR who saved the slip | Edits or deletes the note afterwards | **Not stopped.** Frappe lets a comment's owner edit it (`frappe/desk/form/utils.py` `update_comment` 53-58, **proven in 16.22.0**). The note is a reminder, not evidence | residual risk |
| Curious colleague or manager | Calls `getdoc` on a colleague's slip | Only if they can already read that slip (the old back door). The note adds nothing beyond the slip | PRIV-2, Worries |
| Departing employee with a live session | Reads their own note through the API | Their own data only. Covered by the same test | PRIV-2 |
| Guest | Any route | No new route, no guest method | SEC-4 |
| Anyone | Makes the check crash so no warning shows | The slip still saves (by design). The Error Log names the slip | PRIV-3 |

## 6. Obligations engaged

| Obligation | What I read, and when | Label |
|---|---|---|
| **Code on Wages 2019, s.18(3)**: "the total amount of deductions which may be made under sub-section (2) in any wage period from the wages of an employee shall not exceed fifty per cent. of such wages." s.18(2) lists 15 heads: fines, absence, damage or loss, advances and loans, income-tax, social security funds, and others. | Read 16 Dec 2026 on advocatekhoj.com's bare-act page, which is a mirror, not the gazette. The India Code PDF was not opened. **I am not a lawyer.** | Obligation, secondary source |
| Counsel, 13 Dec 2026, as recorded in the memory note (I have not seen counsel's own text): the cap is "the employer's duty", and counsel advises Alvora to "sum the period's deductions, cap them at 50% of Code-defined wages, and carry the excess … forward". | Memory note `counsel-loans-answers-dec13.md`, read today | Counsel, paraphrased in our notes |
| Surbhi's choices, 16 Dec 2026: warn only, slip gross as the base, three components only, 50 by default. | Brief, "Decisions" | Her decision |
| DPDP s.8(5) reasonable safeguards; Rule 6(1)(b) access control | Baseline §2, re-read 6 Dec 2026 (within 90 days) | Obligation |

**Gap to say out loud:** on the text above, the statutory cap counts every s.18(2) deduction, including income-tax and social security. This check counts three. So "no warning" does **not** mean "within s.18(3)". That is why no screen, help text or answer to a customer may say "compliant" or "lawful" (01b acceptance criterion 8 already covers screens). It also applies to `docs/security/questionnaire-answers.md` and to sales copy.

## 7. Requirements

Each one is small, and each is tested. "On every door" means Desk form save, REST `frappe.client.set_value`, and `doc.save()` from code.

**SEC-1 · Only an HR Manager of this company, a System Manager or Administrator changes the recovery limit, on every door.** Use the same rule as the held-day settings: `held_day._may_change_settings` (`held_day.py` 250-258, **proven**), which checks `permitted_companies`. Do not use a permlevel, because it resets silently when our own code saves (`advance_loans.py` 1261 notes this). Write a refusal message for this field. Do not reuse the "held-day settings" wording.
*Test:* as an HR Manager whose company is B, `set_value` on company A's field raises `PermissionError`. The same for an HR User of A and an Employee-only user. An HR Manager of A succeeds, and so does a System Manager. Break the guard once and watch the stranger test fail.

**SEC-2 · The server refuses any value that is not empty or between 0 and 100. It never clamps.** The browser's live line is a help, not the control.
*Test:* REST `set_value` with 999, -1 and 100.01 each raises the 01b message, and the stored value does not change. Empty, 0, 50.5 and 100 are accepted.

**SEC-3 · Every change to the limit leaves a Version row on Company with the old value, the new value, the user and the time.** No new audit table.
*Test:* save with `ignore_version=False`, because Frappe skips Version rows in tests otherwise (see `test_company_scope_085.py` 380-408). Then assert one new Version row whose `data` names the field with its old and new values. This requires Company to have change tracking on. That is **inferred** from the 085 test above, which counts Company Version rows. I did not read ERPNext's `company.json`.

**SEC-4 · The slice adds no new door.** That means no `allow_guest`, no new `ignore_permissions`, no portal or website route, and no new report or export. The field is **not** added to `POLICY_FIELDS` and does not reuse `alvoraa_adv_cap_pct` (`advance_loans.py` 130 and 148, **proven**). If a whitelisted method serves the Payroll Entry line, it first checks `frappe.has_permission("Payroll Entry", "read", <name>)`. It then reads the slips with `frappe.get_list`, which applies the caller's permissions, never `get_all`.
*Test:* the `ignore_permissions` counter gate does not go up. Setting the field alone on a company with no loan policy leaves `advance_loans.policy_set` False and lets an HR Manager save. If the method exists, call it as Guest (refused), as an Employee-only user (`PermissionError`) and as an HR Manager limited to company B on A's entry (`PermissionError`).

**PRIV-1 · The banner and the note carry only what is on that slip plus the company limit. The Payroll Entry line carries names and counts only.** That means no loan balance, reason or note text, and no other person's figures. The Payroll Entry line shows no amount and no percentage.
*Test:* assert the note text equals the 01b template filled from the slip's own figures. Assert that the Payroll Entry response, or the drawn line, contains slip names, employee names and two counts, and no money value.

**PRIV-2 · Before any note is written, prove that the employee and the payslip print cannot read it. If that cannot be proven, write no note.** This is Surbhi's 16 Dec rule turned into a test. Run it on the bench over real HTTP, as an Employee-only user with a linked Employee and a submitted over-limit slip, and as that employee's line manager:
(a) `/api/method/frappe.desk.form.load.getdoc` and `.../get_docinfo` for the slip must refuse or return no note;
(b) `/api/resource/Salary Slip/<name>` must refuse or return no note text in `_comments`;
(c) the PDF from `hr_api.download_payslip` must not contain "Over limit", "recovery limit" or "Within the limit now";
(d) `hr_api._payslip_payload` gains no key.
Run (a) and (b) **twice**: once with the Employee role's Salary Slip read removed, and once with the stock read in place, because Grace's setting is unknown (§4, point 4). **Default until Grace's setting is proven: if (a) or (b) shows the note with the stock read in place, the note is not built.** The banner and the Payroll Entry line still ship.
*Test:* as above. Each case must fail when the note is written and the read is open. Show that failure once.

**PRIV-3 · The check never raises, and a failure leaves an Error Log row that names the slip only.** Use `frappe.log_error`, the pattern at `payroll_slip.py` 381-383. Do not use `frappe.logger`: the baseline says its calls write nowhere on our sites. Our code puts no amount, percentage or employee name in the title or the message.
*Test:* force the helper to raise. The slip still saves and submits. One Error Log row exists, and its title and message do not contain the gross figure or the employee's name.

**PRIV-4 · A warning tells nobody new.** That means no email, bell, Notification Log or ToDo. Frappe's own form realtime is the only push.
*Test:* save a slip so it goes over the limit, then within it. The count of `Email Queue`, `Notification Log` and `ToDo` rows does not change.

## 8. What must exist for these controls to be seen working

- One company that runs payroll in Alvora. Grace does; DTC has no Salary Slips (memory note, 11 Dec; **not checked** today).
- Slips with at least one of `Loan EMI`, `Advance Recovery`, `Loss Recovery` as deduction rows, with a total above the limit. If none exists, "0 over" proves nothing, which is the lesson from slice 028. The bench needs fixtures for over, within, exactly 50%, gross 0 and limit off.
- For PRIV-2: an Employee-only user with a linked **Active** Employee and a submitted slip, because the portal shows only `docstatus 1` (`hr_api._own_slips`, **proven**).

## 9. Questions

| Priority | Question | My reading, and why it matters | Default meanwhile | Owner | Blocks |
|---|---|---|---|---|---|
| **Must know** | Does Grace's site still give the Employee role read on Salary Slip? | Commit `30e2d137a` removes it as a tenant setting, and no repo code does it. If the read is still there, an employee can read the note through the API | Treat it as open, so no note (PRIV-2) | Surbhi (production read) or the engineer on a Grace copy | The note only |
| Should know | Should only a System Manager change the limit, as for the Advance limit (SEC-11)? | The warned person can switch off the warning. Version history and the "off" line make that visible | HR Manager of this company or System Manager (SEC-1). Cross-company is the real threat, and this is easy to tighten later | Surbhi | Nothing |
| **Counsel** | (1) Is warn-only an acceptable guardrail? (2) Does "wages" mean slip gross? (3) **new:** s.18(3) counts all s.18(2) deductions, including tax and social security. Is a three-component check acceptable, and must the screen say what it leaves out? | This is brief Q5 plus one more point | Never claim compliance (§6) | Surbhi, to counsel | Any compliance claim to a customer. Not the build |

## 10. Worries (not findings: I cannot yet write "this actor, this path, sees this data")

1. **HR of one company reading another company's slips.** `hooks.py` has no company guard for Salary Slip or Payroll Entry. A comment at `hooks.py` 762-763 (ALV-636) says Frappe's answer for an HR login without User Permissions is "everybody". If that holds for Salary Slip, the banner shows such a user another company's figures. They could already read those figures in full. This is older than this slice. **Not run.**
2. **Component names are matched as text.** If a tenant renames "Loan EMI", the check goes quiet and nothing says so. This is a data-integrity issue more than a security one.
3. **The Frappe source I read is 16.22.0**, from another checkout. The bench runs 16.33.1 (memory note). The test in PRIV-2 settles this.
4. **Refusals may not be logged.** `refuse()` writes to a security log that ALV-391 found always empty. So I do not claim SEC-1 refusals are logged.

## 11. Residual risk

| Risk | Kind | Owner, date |
|---|---|---|
| Warn-only: HR can submit an over-limit slip. Counsel advised enforcing the cap | Intentional trade-off | Surbhi, 16 Dec 2026 (her decision). Counsel's view still open |
| The check covers 3 of the 15 s.18(2) heads, on gross | Intentional trade-off. It becomes dangerous if anyone calls it "compliance" | Surbhi to accept in writing after counsel's answer. **Not yet accepted** |
| The HR user who saved the slip can edit or delete the note | Acceptable simplification. The note is not evidence | Not yet accepted; for Surbhi |
| A failing check shows no warning (it fails open) | Intentional trade-off. A slip that cannot be saved is a person who cannot be paid. PRIV-3 makes it visible | Surbhi, 16 Dec 2026 (brief §13) |

## Subtract pass

I removed: a requirement on retention of the note (it lives and dies with the slip, nothing to build); a wording requirement (01b criterion 8 already has it, and §6 points to it); a separate cross-company read requirement (the reads are older than this slice and go to Worries; this slice adds no new reader); and a requirement to log refusals (the log does not work today, see Worry 4). What is left is 4 SEC and 4 PRIV requirements.

## Sources

- [Code on Wages s.18, bare act (advocatekhoj)](https://www.advocatekhoj.com/library/bareacts/codeonwages/18.php), read 16 Dec 2026
- [India Code PDF of the Act](https://www.indiacode.nic.in/bitstream/123456789/15793/1/aA2019-29.pdf), the primary source, **not opened**
