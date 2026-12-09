# 095 Employee loans - product brief

# REVISION 4 - her further decisions, 7 Dec 2026

Author: product manager agent. Recorded from the coordinator's relay (proven as relayed). Read: `hooks.py` 424-433 and 919-1037, `announcements.py` 569-576, `joiner_invite.py` 270-300 and 307-350, `auth.py` 519-534, memory `people-trends-hr-leaders`. **Not checked:** Frappe's own source (it is not in this checkout and I had no shell), and any tenant site.

| # | Her decision | What it does |
|---|---|---|
| 1 | "For DTC, approver will be the Management role profile only, and would have the backoffice access. So see how it can be configurable." | See D6 |
| 2 | Declined tick + Decision note on Employee Advance | **Approved.** Revision 3 D2 stands |
| 3 | Q-F: the 30% uses the monthly base from the Salary Structure Assignment | **Approved.** A read-only count of DTC staff without a salary is approved in principle and will run later, by someone else. The 25-versus-89 question stays open until then |
| 4 | "Rest go with your recommendation" | **Q-A yes:** a slip that disagrees with the report is refused at submit, with "Save this slip again" (precedent `check_grooming_before_submit`, `payroll_slip.py` lines 387-440). It runs only for companies with a rule set, so DTC. **Q-B yes:** Grace gets the slip first, the report when Grace has a rule set. The other recommendations stand (reducing-balance default is not one: she made it a setting) |
| 5 | Not given | DTC's values for advance-while-loan-open, interest method, loan maximum months |

## D6. The approver is configured through the Role Profile

**Design (no new setting field).** The role **Loan Approver** exists once per site. A tenant chooses its approvers by **adding Loan Approver to the Role Profile that approves.** For DTC that is the **"Management" profile only.** Another tenant adds it to a different profile, or gives it to named users. Nothing is typed into a setting, and there is nothing to keep in step.
- **It must go into the profile, not onto the user.** A profile re-applies its roles on every save, so a role added by hand to a Management user is silently undone (proven, memory `people-trends-hr-leaders`, 26 Nov: `add_roles` was undone and the fix was adding the role to the profile; the profile then pushed it to its users by a background job on the long queue, under a minute).
- **Everyone in that profile becomes an approver,** which is her intent for DTC. If anyone else is ever given "Management" they approve too. Grace's profile name is **not checked.**
- **The repo has one guard that must not catch this role:** `joiner_invite.keep_the_joiner_role_out_of_profiles` runs on every Role Profile save (`hooks.py` line 431) and refuses only the joiner role (proven by its docstring, line 334). Loan Approver is not that role, so it passes. A test saves the profile with the role in it.
- **After a profile edit, the first save can lag:** the profile's push to users is a background job. The step list says to check one user after.

**Desk (back office) access: how it is set, verified as far as I could.**
- Proven in this repo: a **Role** has a `desk_access` flag (`announcements.py` lines 574-576, `joiner_invite.py` lines 290-298). Frappe creates a role **with** Desk access the first time it meets the name in a permission file (`announcements.py` lines 569-570; `joiner_invite.py` line 275). The repo's other roles go the other way and force it **off** (hooks lines 919 and 1036). Loan Approver needs the opposite: **on.**
- **Inferred, not read in Frappe's source:** a Role Profile has no Desk-access setting of its own. A user gets Desk when one of their roles has `desk_access` and the account is a **System User** (the repo filters on `user_type: "System User"`, `leave_rules.py` line 358; it sets it in `ai_leads/setup.py` line 111). So "the Management profile has Desk access" is true when the profile carries a Desk-access role **and** the people in it are System Users.
- **To verify, read-only, at DTC (not done):** (1) is Loan Approver's `desk_access` 1; (2) do the Management-profile users have user type System User; (3) does anything in this app block those users from Desk. I found no such block in a grep of `alvoraa_portal` for Desk gates (`auth.py` line 403 mentions the back office only as a thing not to lock out; I read that line only, not the function).
- **Trap to design against:** a function that makes the role must not copy the repo's `desk_access = 0` habit, and any later "last in the list" role fix-up must not turn it off. The engineer names the Loan Approver as the one role that keeps Desk on.

**Per-company approvers on a multi-company site:** no new field is needed. A Role Profile is site-wide, so give each approver a **Company User Permission** for the company they approve; Employee Advance has a `company` field (`fetch_from: employee.company`, proven), so the standard permission cuts their list to that company. Same pattern as the Leadership grants at Grace (memory). The one risk is that a Company permission applied to "all doctypes" also narrows the approver's other screens; set it to apply to Employee Advance only if that matters (*inferred, standard Frappe; not checked*). **I found no case the permission cannot handle, so no setting is added.**

## D7. Open after Revision 4

- DTC's three values (advance-while-loan-open, interest method, loan maximum months).
- Her approval of the revised brief, and the counsel list C-1 to C-8.
- The read-only count of DTC staff without a salary, and the three Desk checks above, both for whoever has site access.
- Revision 1 questions: Q-1 (flat or reducing, now a setting), Q-4 notifications, Q-8 the "Create deduction" button, Q-9 clause 3, Q-11 cut-off day.

**Subtract pass:** nothing added. The approver "setting" is the Role Profile that already exists.

---

# REVISION 3 - her decisions, 7 Dec 2026

Author: product manager agent. Risk tier 1. Her answers are recorded in meaning, from the coordinator's relay of 7 Dec 2026 (proven as relayed; I did not hear her). Where I add something she did not say, it is marked **Recommendation**. **Read:** `employee_advance.json` lines 243-320, `people_trends.py` lines 55-64, memory `people-trends-hr-leaders`, `new-doctype-needs-two-registrations`. Not checked: any tenant site, and the ERPNext Company record (ERPNext is not in this checkout).

## D0. What she decided

| # | Question | Her answer (as relayed) | What it does to the brief |
|---|---|---|---|
| 1 | Flat or reducing interest | "Make it a setting." | Interest method is a setting again (Flat / Reducing balance). Revision 1 had cut it. **DTC's value: not given** |
| 2 | Advance while a loan is open | "Make it a configuration." | A yes/no setting. **DTC's value: not given** (Recommendation: Yes, because an advance is a different product) |
| 3 | Management and "written" approval | "Is it role of Loan Approver" | Read as: a dedicated role **Loan Approver** approves advances and loans (D2) |
| 4 | Loan duration | The employee types the months; the approver may edit at approval; the maximum is a setting per company | Months are on the application; the maximum is a per-company setting (D1) |
| 5 | Which salary the 30% uses | **Not answered** | Stays open as Q-F (D4) |
| 6 | Cheques | Ticks only, received and returned. No cheque numbers | Settled. Revision 1 Q-6 closed |
| 7 | Exit recovery | Manual: HR types the balance into the final settlement | Settled. Revision 2 Q-E closed (option 1). One thing to prove: the final settlement must let HR add or edit a line by hand (not checked; if it cannot, this comes back to her as a real fork) |

**Not answered, still open:** Q-A (refuse to submit a slip that disagrees with the report), Q-B (Grace on the slip first, the report later), her approval of the revised brief, and the counsel list.

## D1. Where the per-company settings live (this turns Q-C to "per company")

Her answer 4 makes the maximum months per company. HR Settings is one record per site (proven, 01c from `hr_settings.json`), so **Revision 2's choice of HR Settings is withdrawn.** The Rule Set is per company but does not exist for Grace (Revision 2, Q3). **Recommendation: Custom Fields on the Company record,** in one section "Advances and loans".
- Company is the standard per-company record. It exists on every tenant and does not need the payroll engine, so it works for DTC and Grace. No new record, no new page.
- **All loan settings follow the same scope: per company.** No setting is split between site and company.
- *Not checked:* who may write Company on DTC and Grace (ERPNext is not in this checkout), and how our app carries Custom Fields on a standard record. Both are for the engineer's strategy step. There is **no real fork here, so I am not asking her.**
- **The approver role is the one thing that stays per site** (a Role belongs to the site). On a site with two companies, limit a Loan Approver to a company with a Company User Permission. The Employee Advance carries a `company` field (`fetch_from: employee.company`, proven). This is the same pattern used for the Leadership role at Grace (memory `people-trends-hr-leaders`).

## D2. The Loan Approver role (reconciles Revision 2's "Submit right")

Revision 2 recommended giving a role the Submit right on Employee Advance. Her answer names the role. **They are the same thing:** the role Loan Approver holds the Submit right, and "approved" still means submitted.

**What Frappe HR ships today (proven, `employee_advance.json` lines 253-279):** only two permission rows. *Employee* may create, write and read. *Expense Approver* may also submit, cancel, amend and delete. HR Manager has no row on this record. (*Not checked:* any Custom DocPerm on DTC or Grace.) So **today the people who can approve an advance are whoever holds "Expense Approver".** At a tenant that gives that role to store managers for expense claims, they could approve loans.
- **Recommendation:** do not reuse Expense Approver. Make the dedicated role **Loan Approver**, and on Employee Advance take Submit, Cancel and Delete away from Expense Approver (Role Permission Manager, configuration). Not checked who holds Expense Approver at DTC or Grace.

**What the role needs, and nothing more:**
1. On Employee Advance: **read, write, submit.** Write, because the approver may lower the amount or months at approval. No create, no delete, no cancel.
2. **Read on Employee** (to open the form and see the person's name). *Inferred; the engineer confirms what a form load needs.*
3. **Desk access on.** Approving happens in the Employee Advance form. *Not checked whether DTC's or Grace's approvers work in Desk.* If they are portal-only, an "Approve" button in the portal is a separate build, not in this slice.
4. **Not given:** Salary Structure Assignment, Additional Salary, Payment Entry. The 30% check runs on the server, so the approver never reads pay. **Recommendation:** the approver sees only "within the company limit" or "over it", never a figure, because a limit of 30% reveals the salary (01c SEC-5 worry).

**One more small piece, from Revision 2 Q5 which was wrong:** a draft cannot be "cancelled" in Frappe, so a refusal needs somewhere to live without deleting the record (money records are never deleted, OPS-23). **Recommendation:** two Custom Fields on Employee Advance, "Declined" (tick) and "Decision note", written by the Loan Approver. A declined draft cannot be submitted, and the employee sees "Declined: <note>". Rung 3. Alternative: a Workflow, with the portal-Draft clash from Revision 2 Q0.5. Either way she decides; I recommend the two fields.

**"Written approval" (her word, relayed):** the system's approval record is the submit itself: who and when, plus a **Version row**. Proven: Employee Advance has `track_changes: 1` (json line 320), so a submit leaves a Version row. *Caution:* `modified_by` changes with every later edit to the submitted record, so the Version row is the reliable "who approved". An optional scan of a signed note can be attached (standard Attachments).
- ⚠ COMPLIANCE, new **C-8** (I am not a lawyer): **is an electronic approval inside the system "written approval from Management"?** My recollection is that the IT Act treats electronic records as writing [recall - verify], but it is counsel's call, and DTC may mean a signed paper. Owner: counsel. Blocks: switching loans on at DTC if the answer is no (then the scan becomes required, which is a small change).

**Registration check (new Role, not a DocType).** The two registrations in memory (`new-doctype-needs-two-registrations`) are for a new `Alvoraa *` DocType: an `en.csv` brand row and a `subscription.py` class (memory file lines 3, 14-19, 45). **A Role is not a DocType, so I expect neither is needed.** *Inferred from the memory note; I did not read the CI script.* The engineer runs the integrity check to be sure. What a Role does need, from precedent in this repo:
- It is made by a small safe-to-run-twice function, as `make_role()` does for Leadership (`people_trends.py` lines 55-64, proven). Unlike Leadership, this role needs Desk access **on**.
- **The role-profile trap (proven, memory, 26 Nov):** at DTC the owner's account uses the role profile "Management", which rewrites his roles on every save, so a role added by hand is silently undone. Loan Approver must be added to the "Management" profile (or the profile is not used for that person). **If anyone else is ever given "Management", they get Loan Approver too.** Check this on Grace as well.
- Nobody approves their own request: a Loan Approver who is also the borrower is refused. *Not checked whether Frappe stops this itself; the test proves it.*

## D3. The final settings table (per company, on Company; blank or 0 means the rule does not apply)

| # | Setting | Type | DTC value |
|---|---|---|---|
| 1 | Allowed reasons | one per line; blank = free text | Medical; Accident; Death in family |
| 2 | Advance cap, % of monthly salary | number; 0 = none | 30 |
| 3 | Advances allowed per calendar month | number; 0 = no limit | 1 |
| 4 | Advance allowed while a loan is open | yes / no | **not given** |
| 5 | Loan interest, % a year | number; 0 allowed | 12 |
| 6 | Interest method | Flat / Reducing balance | **not given** |
| 7 | Loan maximum months | number; 0 or 1 = loans not offered | **not given** |
| 8 | Open loans at one time | number; 0 = no limit | 1 |
| 9 | Documents needed before a loan is paid | text; blank = none | "Security cheques and signed bond" (ticks only, no numbers) |
| - | Who approves | **not a field:** the role Loan Approver (D2) | Loan Approver |
| - | Payment mode | **not a field:** turn off the Cash mode of payment | bank only |

Nine fields, two configurations. Employee types **Months** on the application; the approver may edit it, never above row 7. The EMI is worked out by the method in row 6: with 12% on Rs 30,000 for 6 months, reducing balance is about Rs 5,176 a month and flat is Rs 5,300 (my arithmetic). The test covers both methods. **Cut and still cut:** EMI as % of pay, an exit-recovery switch, a salary-figure choice.

## D4. Q-F stays open: which salary the 30% uses

Not answered. **Recommendation: the monthly base on the latest Salary Structure Assignment dated on or before the request** (the figure the report calls "Monthly salary" and the engine calls `basic`; Revision 2 Q7). Someone with none is refused an advance with a plain message. **Open data question: our records disagree on how many DTC staff have no salary set.** One note (4 Dec brief, from memory `dtc-overtime-real-numbers`) says 25; another (26 Oct, memory `dtc-payroll-outside-portal-oct26`) says 89 of 94 have an assignment. Not reconciled. A read-only count on the DTC site settles it.

## D5. Still open

- Q-F (salary figure) and the 25-versus-89 count.
- Q-A, Q-B, her approval of the revised brief, and the counsel list C-1 to C-8.
- DTC's three missing values: interest method, advances while a loan is open, maximum months.
- Revision 1 questions not yet answered: Q-3's "written" now rests on C-8; Q-4 (notifications); Q-8 (the "Create deduction" button); Q-9 (no clause 3); Q-11 (cut-off day).

**Subtract pass:** removed in this revision: HR Settings as the home (withdrawn), the Workflow as the default (withdrawn), a per-document checklist (ticks only), a Salary Slip hook for exit recovery. Added only what she asked: two settings (rows 4 and 6) and, from my own reasoning, the two "Declined" fields. I would cut those two only if she prefers a Workflow.

---

# REVISION 2 - 7 Dec 2026 (later): DTC and Grace will run payroll fully in the system. Pending Surbhi's approval.

**Where Revision 3 above changes this section:** Q4 (HR Settings) is replaced by D1 (Company). Q5 (Submit right) is replaced by D2 (Loan Approver role; refusals recorded by two fields, not by cancelling a draft). Q6 (exit recovery) is settled as option 1, by hand. Q-C and Q-D are answered; Q-E is answered. Q-A, Q-B and Q-F remain open. The rest stands, including R-SYNC.

Author: product manager agent. Risk tier 1 (pay and money). I recommend; she decides. Labels: **proven** = read this session, source named · **inferred** · **not checked**.
**Read:** working checkout `/Users/mac/hr-app`, branch `dev`. I had no shell, so I did not compare it with `origin/dev`. The coordinator's reads of `origin/dev` the same day agree with what I read in the files below. No site (DTC, Grace) was opened.
**New requirement (Surbhi, 7 Dec 2026, in the coordinator's words):** "DTC and Grace (Champions) are planning to use the salary module in full fledged way, so ensure that the report and the components are in synch." (memory `dtc-grace-full-payroll-plan`.)

## Q0. Bad news first

1. **Revision 1's "the EMI reaches the report" was not a small add-on. As written, an advance or EMI would reach the slip and not the report.** Proven: `month_summary` (`payroll_slip.py` lines 108-213) calls `summarise_month` without `other_deductions`, so it stays at the default 0.0 (`payroll_month.py` line 151). The report's net is `gross - red - grooming - other_deductions` (`payroll_month.py` line 337). The Frappe slip's net takes every deduction, including an HR-made Additional Salary. **The two nets would differ by exactly the advance or EMI, in every month it applies.** Where DTC pays from the slip and checks it against the report, that is the "paid wrongly" case she wants prevented.
2. **Grace may get no report at all.** The report and the engine read the `Alvoraa Payroll Rule Set` of the company; a company without one gets an empty report with a message (`salary_components_and_workings.py` lines 75-100 and about 267; `rule_set_for`, `payroll_rules_apply.py` lines 76-86, says None is "the normal answer on every tenant that is not DTC"). **Inferred, not checked on a site: Grace has no rule set.** Its pay rules are Server Scripts on the site (memory `grace-server-scripts-not-in-repo`, 14 days old). So settings kept on the Rule Set would not exist for Grace. Revision 1 chose the Rule Set. **That choice is withdrawn (Q4).**
3. **Grace has a Server Script called "Grace Advance Limit" on Additional Salary** (memory, read 19 Nov; its code was never saved in the notes I have, and it is not in the repo: a grep of `docs` for the name found nothing). **It could refuse or change the Additional Salary this slice creates. Nobody knows what it says.** Read it on the Grace site before the spec. Nothing else in this revision is as cheap to check and as costly to miss.
4. **Grace's daily draft slip job has done nothing since 17 Nov** (memory `grace-draft-slip-job-stalled`, 18 days old, not re-checked). A draft slip only takes up a new Additional Salary when it is saved again (the pickup happens in the slip's validate step, `salary_slip.py` line 1610 area, proven). A frozen Grace slip would miss a new EMI while a live report would show it. Fixing that job is a separate ticket; this slice must not hide it.
5. **Revision 1 recommended a Frappe Workflow on Employee Advance for "Management approves". Grace's own history says that is risky.** A Workflow on Attendance Request made every portal approval fail at Grace until Surbhi switched it off on 22 Nov (memory, same file). The portal's advance request inserts a Draft and Desk submits it (`hr_api.py` line 2967, proven), the same shape. See Q5.

## Q1. What changes from Revision 1

| Revision 1 | Revision 2 |
|---|---|
| "DTC pays outside Frappe, so the 4 Dec kill criterion fired" (R0.1) | **Withdrawn.** Surbhi says both tenants will run payroll in the system. The reason to avoid a custom loan record was that nobody would read it on a slip. That reason is gone. **The route does not change:** the other reasons stand (no new record is needed; Lending is still 84 doctypes and 12 daily jobs, ALV-599 is on hold). I do not recommend Lending; I found no hard reason |
| "Report 'Other deductions' feed" was row 12, a small extra | **A hard requirement (Q2), with a test.** Not optional |
| Settings on the Alvoraa Payroll Rule Set, per company | **Settings on HR Settings** (Q4) |
| Approver = a Frappe Workflow role | **Approver = the role that may submit an Employee Advance** (Q5). Workflow only if she wants a visible Approved/Rejected state |
| Q-5 exit recovery: product shows balance only | Updated: Q6 |
| Q-10 which salary figure the 30% uses | **Largely answered:** Q7 |

## Q2. The hard requirement, and the smallest way to meet it

**Requirement (R-SYNC):** for every person and every pay month, the advance and EMI amount on the Frappe salary slip and in the Salary Components and Workings report must be **the same number, taken from the same records, by the same function.** Test below.

**Smallest way (rung 4, about 15 lines, read only):** in the report's row, fill `other_deductions` with the sum of the deduction rows that **the slip itself would take**, by calling the hrms function the slip calls: `get_additional_salaries(employee, start_date, end_date, "deductions")` (`additional_salary.py` line 292; the slip calls it at `salary_slip.py` line 1611, proven). That function already applies the same rules as the slip: submitted, not disabled, a recurring row inside its From/To, a one-off row dated inside the month (lines 313-338, proven). **One source, no copy of the rules, so the two cannot drift.** It leaves out the rows the engine owns (below). It changes no slip and no pay; the engine's `month_summary` stays as it is.
Rejected cheaper rungs: *configuration* (no setting makes the report read Additional Salary); *reading the slip's rows instead* (the report is meant to work before any slip exists, "so somebody can check the rules before committing", `salary_components_and_workings.py` lines 78-91); *a stored copy of the amount on the loan* (a second number that can disagree).

**Double counting: the real risk.** The engine already writes its own deductions as Additional Salary rows (red, grooming) and one earning pair (green, overtime), through `_set_additional_salary` (`payroll_slip.py` line 216, proven). Their amounts are already in `red_deduction`, `grooming_deduction` and so on. If the feed counted them again, every red mark would be deducted twice in the report. So the feed must count **only rows that are not the engine's:** `ref_doctype` is not `"Alvoraa Payroll Rule Set"` (the engine's own marker, `ENGINE_REF`, line 87) **and** the component is not one of the four `ENGINE_LINES` (lines 68-74). Both tests, not one: a row HR typed for "Red Value" by hand would otherwise be dropped from the report but still taken by the slip. Only type "Deduction" is summed. Earnings (a bonus, say) are not in this slice.

**Other ways the two can still disagree (each gets a test or a rule):**
1. *Payment-days scaling.* The slip shrinks an Additional Salary by paid days over working days when the salary component has "Depends on Payment Days" on (`salary_slip.py` lines 2126-2154, proven). The feed reads the stored amount. **Rule: the "Advance Recovery" and "Loan EMI" components have it off.** The test uses a person with absences.
2. *A slip saved before the Additional Salary existed.* The draft does not have the row until it is saved again. Report says Rs 5,176; the slip says 0. This is Grace's frozen-slip case (Q0.4). **Recommended guard (precedent: `check_grooming_before_submit`, `payroll_slip.py` lines 387-440, proven):** a before-submit check that refuses a slip whose non-engine deductions differ from what the feed gives, with the words "Save this slip again". It would apply only to companies with a rule set. Optional; **Q-A.**
3. *Structure deductions (PF, tax).* The report does not show them. So "net on the slip = net in the report" is true only when there are none. **Not checked whether DTC's or Grace's structures carry any.** R-SYNC is scoped to the advance and EMI amounts, not to the whole net.
4. *A loan component also placed in the salary structure* would count on the slip twice. Rule: never.
5. *Disabled or cancelled rows:* both sides skip them (same function). Tested. Note the old trap: disabling a row does not clear a draft slip that already holds it (memory `frappe-additional-salary-disabled-trap`). The slip then says Rs X, the report says 0. **The stop-a-loan step must be: set the To date or cancel, then save the slip again.** Tested.

**The test that proves slip = report (Tier 1, so it must be able to fail):**
- Build a company with a rule set switched on, three employees, and one salary component each for advance and EMI (payment days off). Make real slips by saving, then read the report for the same month.
- For every person, assert `sum(slip deduction rows that are not engine rows) == report other_deductions`, to the paisa. Cases: no row (0 = 0); a one-off advance in its month and in the next (Rs X, then 0); a recurring EMI in the first, a middle and the last month, and the month after (0); February (28 days) against a 31-day month, same EMI; two rows in one month (sum); a person with absences; a person with a red mark **and** an EMI (report must show only the EMI, red once); a disabled row; a cancelled row.
- **Break it on purpose:** remove the engine filter and watch the red-plus-EMI case fail; set "Depends on Payment Days" on and watch the absences case fail. Both must fail before the test counts. (Memory `feedback-test-must-be-able-to-fail`.)
- Run on an empty site (memory `tests-must-run-on-empty-site`, ALV-470): the test makes its own rule set and slips.
- A second small test for a company with **no** rule set: the report says so in words (today's behaviour) and the slip still carries the row. This documents Grace, it does not pretend to sync a report that does not exist.

## Q3. The Grace finding

| Question | Answer | Label |
|---|---|---|
| Does Grace have a rule set? | I think not. The code says only DTC has one (`payroll_rules_apply.py` line 79); Grace's rules are Server Scripts | **inferred; not checked on the site** |
| Then what does the report do for Grace? | Empty, with a message that no rule set is switched on | proven (code) |
| Can the loan checks and the Additional Salary work for Grace without a rule set? | Yes: they read Employee Advance, Salary Structure Assignment and HR Settings, none of which needs the engine | inferred |
| Can R-SYNC hold for Grace? | **Not for the report, until Grace has a rule set.** A rule set for Grace with blank rules would make the report calculate Grace's pay from empty rules, which would show wrong figures. That is a separate, larger job (write Grace's real rules into a rule set), not part of 095. I recommend we do not create a blank one | inferred |
| What must we check first? | Read-only on the Grace site: the list of Alvoraa Payroll Rule Sets; the code of "Grace Advance Limit"; whether the draft-slip job is still frozen | not checked, needs a person with site access |

**Decision for Surbhi (Q-B):** for Grace, 095 delivers the advance and EMI **on the slip** only. Grace's report joins when Grace's rule set exists. Is that acceptable, or must Grace's rule set come first?

## Q4. Where the per-tenant settings live (withdraws Revision 1 R4's location)

**Recommendation: Custom Fields on HR Settings, in one section "Advances and loans".** Same seven settings as Revision 1 (S1 to S7). Why:
- It exists on every tenant. It does not depend on the payroll engine or on a rule set, so it works for DTC and for Grace. **The Rule Set fails that test for Grace.**
- The repo's own rule says organisation-level settings belong in Global Defaults or HR Settings (`CLAUDE.md` section 4).
- No new record, no new page.
- **Cost, stated plainly:** HR Settings is one record per site (proven: 01c, from `hr_settings.json`, `issingle: 1`), so the policy is **per site, not per company.** Each tenant is its own site (inferred, memory), so DTC and Grace each get their own numbers. A tenant with two companies on one site shares one policy. **Not checked whether DTC or Grace has two companies.** HR Manager can write HR Settings (proven, 01c), so HR Manager can change the policy numbers. If Surbhi wants System Manager only, that needs field permission levels, which have known traps (memory `frappe-read-only-not-enforced-on-save`, `frappe-permlevel-order-and-setters`). Cheaper: accept HR Manager and rely on the change history. **Not checked whether HR Settings records changes.**
- **Alternative if a tenant needs a policy per company:** Custom Fields on the Company record. It is per company and also exists everywhere. I did not read its permissions (ERPNext is not in this checkout). I would take it only if Q-C says one site runs two policies.

**Q-C for Surbhi:** does DTC or Grace run more than one company on its site with different loan rules? If no, HR Settings.

## Q5. Approver: simpler than a Workflow

Frappe already has "who may submit this". Give the role "Management" the Submit right on Employee Advance (Role Permission Manager, configuration) and take it from others. **"Approved" = submitted**, stamped by Frappe with the user and time. Portal requests stay Draft, exactly as today, so the Grace-style Workflow clash cannot happen. The cost: no visible "Rejected" state (a refusal is a cancelled draft with a comment) and no built-in refusal of a self-approval. **Not checked: whether Frappe stops the person who created a draft from submitting it; I would test it. If it does not, "nobody approves their own" is a rule we write down, not one the software enforces.** If Surbhi prefers a visible Approved/Rejected state, a Workflow is the alternative, and then it must be tested against the portal's Draft insert before release. **Decision Q-D.**

## Q6. Exit recovery without Lending (updates Q-5)

What the hrms Full and Final Statement does today, without Lending (proven, `full_and_final_statement.py` lines 192-196 and 348-357):
- It lists an unpaid **Employee Advance** as money the leaver owes. The amount is `paid_amount - (claimed_amount + return_amount)`.
- `paid_amount` is set only when a Payment Entry is posted. That needs the advance account and bank set up on the tenant. **Not checked whether DTC or Grace have them.** If they pay the advance from their bank outside Frappe, `paid_amount` is 0 and the statement shows nothing owed.
- `return_amount` is described by Frappe as "Amount scheduled for deduction via salary" (proven, `employee_advance.json` line 167). A one-month advance with an Additional Salary linked to it fills it correctly. **A multi-month loan does not:** a recurring Additional Salary linked to the advance adds one EMI once, not once a month (R0.3), and interest makes EMIs add up to more than the paid amount.
- So the statement works for a one-month advance (if paid through Frappe) and **not for a loan.**

**Smallest options, Surbhi decides (Q-E):**
1. **HR types the loan balance** from the loan's "Balance today" field into the exit sheet (as Revision 1). Cost: none. *Not checked: whether the statement lets HR add or edit a line by hand.* The engineer must show it can.
2. **Keep the advance's `return_amount` true** by updating it when a slip carrying the EMI is submitted. This is a hook on the shared Salary Slip: new code on a doctype every tenant uses, plus the interest problem. **I recommend against it now.** No client has asked for automatic recovery, and counsel has not said it is lawful (C-6).
Cheques stay outside the product.

## Q7. Q-10: which salary the 30% uses (now largely answered)

**Recommendation: the monthly base on the employee's latest Salary Structure Assignment dated on or before the request.** It is the same figure the report calls "Monthly salary" (`salary_components_and_workings.py` lines 186-205) and the engine calls `basic` (`payroll_slip.py` lines 163-166), both proven. So the cap, the slip and the report share one definition, and it does not depend on the month's attendance (which is unknown on request day). Open: **the 4 Dec brief says DTC has 25 people with no salary on file; a 26 Oct note says 89 of 94 have an assignment. Not reconciled.** Someone with no assignment is refused an advance with a plain message (no fallback). Surbhi's confirmation of "base" is still needed: **Q-F.**

## Q8. Scenario add-ons for Revision 2 (the Revision 1 scenario list stands)

| Group | Scenario | Effect, size | Verdict |
|---|---|---|---|
| Cross-functional | HR enters the advance after the slip was saved | Slip and report differ until the slip is saved again. **Medium.** Q2 guard, if she wants it | In (test); guard Q-A |
| Cross-functional | Grace Server Script blocks the Additional Salary | The loan cannot be deducted at Grace at all. **Large for Grace** | In: read the script first |
| Cross-functional | EMI month with a red mark | Report must show EMI once and red once. **Large (money)** | In (the break test) |
| Usage bias | HR in a hurry disables a loan row instead of ending it | A draft slip keeps the deduction | In (rule and test) |
| Usage bias | Payroll user reads only the report, not the slip | The report is now the figure they trust. R-SYNC is for them | In |
| Psychology | An employee sees an EMI on the slip that the report or HR did not mention | Distrust of payroll | In: the notice text names the loan when it is approved |

## Q9. Success, kill, decisions

- **Measures:** keep Revision 1's; add: months in which slip and report differ on an advance or EMI: **target 0**, from the test and from HR's monthly check on the first run (baseline unknown, measure first).
- **Kill or rethink if:** the "Grace Advance Limit" script cannot be made to agree with the policy and Grace will not change it; or counsel says an interest-bearing recovery cannot come off wages (C-1, C-2); or the report feed cannot be written without changing `month_summary` (then stop and tell Surbhi: it would touch the shared engine).
- **Subtract pass:** removed from Revision 1: the Rule Set as the home for settings, the Workflow as the default, the exit-recovery hook, a blank rule set for Grace. Kept and could still be cut: the before-submit guard (Q-A).
- **Subtract, what stays:** the report feed (it is the requirement).
- **New decisions for her:** Q-A the before-submit guard (recommend yes); Q-B Grace gets the slip first, the report later (recommend yes); Q-C one policy per site or per company (recommend per site); Q-D approver by Submit right or by Workflow (recommend Submit right); Q-E exit recovery by hand, not by a Salary Slip hook (recommend by hand); Q-F "salary" = SSA base (recommend yes). Revision 1's Q-1, Q-2, Q-3, Q-7 and the counsel list C-1 to C-7 still stand. Q-4 (notifications) and Q-8 (the "Create deduction" button) still stand; the button now also helps R-SYNC, because it fills the row from the loan, so the amount cannot be mistyped differently from the loan's EMI.
- **Assumptions:** `[ASSUMPTION]` Grace has no rule set. `[ASSUMPTION]` DTC and Grace each run one policy for all their companies. `[ASSUMPTION]` `get_additional_salaries` returns what the slip takes, including a recurring row's monthly amount; the test proves it. `[ASSUMPTION]` DTC will switch its rule set on, since the report only reads it saved-but-off. Not checked on the DTC site.

---

# REVISION 1 - 7 Dec 2026 (restart on DTC's real policy). Pending Surbhi's approval.

**Where Revision 2 above changes this section:** R0.1 (kill criterion) withdrawn; R2 row 7 (Workflow) and R4 (Rule Set location) replaced by Q5 and Q4; R2 row 12 (report feed) is now the hard requirement R-SYNC; R5 Q-5 and Q-10 updated by Q6 and Q7. Everything else stands.

Author: product manager agent. **Risk tier 1** (pay, money, personal data). I recommend; she decides.
Labels: **proven** = read this session, source named · **inferred** = my reasoning · **not checked** = I did not look.
**What I read:** the working checkout `/Users/mac/hr-app`, branch `dev`, HEAD `9ab39cee` at session start. **I had no shell this run, so I did not run `git rev-list dev...origin/dev` and I do not know how far this checkout is behind `origin/dev`.** The coordinator says its facts were checked on `origin/dev` on 7 Dec. Where I quote code, I read the files named. Nobody opened a tenant or a screen.
**What this revision replaces:** everything below the line "ORIGINAL BRIEF" is the 4 Dec text. It is kept. Each item this revision changes is marked **[REPLACED by Revision 1, section R3]** in the table in R3; I did not edit the old text.
Policy text: `00-client-policy-2026-12-07.md`. **Proven (Surbhi's word, 7 Dec 2026, via the coordinator): it is DTC's policy.** The brief builds for any tenant. DTC fills in the first set of numbers.

## R0. Bad news first

1. **The 4 Dec brief's own kill criterion has fired.** It said: stop if "DTC will keep using Excel for the EMI so the only gain is an approval record (then use the existing advance form with a limit check instead)". DTC pays outside Frappe (proven: memory `dtc-payroll-outside-portal-oct26`, Surbhi 26 Oct 2026, 20 days old). So the custom `Employee Loan` record (rung 5) is not justified. Surbhi's option 2 is the route the brief itself named as the fallback.
2. **The Workings report cannot show a loan EMI today, even if one were on a slip.** Its "Other deductions" column is filled from `s.other_deductions` (`salary_components_and_workings.py` line 256), and the only place that value is set is a function default of `0.0` (`payroll_month.py` line 151). A grep of `alvoraa_portal` for `other_deductions=` found no caller that passes a value. So the column reads 0 for everyone (inferred from that grep; not run on a site). The 4 Dec brief's "EMI shows on the report" was never true. **For DTC, who pay from the report in Excel, this is the one piece that makes the feature worth having.** It needs a small build (R2, row 12).
3. **A recurring Additional Salary is a money trap in two ways, both settled by configuration or one check, but both must be tested:**
   - The slip scales a deduction by `payment_days / total_working_days` when the salary component has "Depends on Payment Days" on (`salary_slip.py` `get_amount_based_on_payment_days`, lines 2126-2154, proven). **The loan component must have it off, or the EMI shrinks in a month with absences.**
   - If the Additional Salary points at the Employee Advance (`ref_doctype`), then on submit Frappe adds that Additional Salary's whole amount to the advance's "Returned Amount" (`additional_salary.py` lines 257-266, called at lines 48 and 52, proven). For a one-month advance that is right. For a recurring EMI it is wrong (one EMI is added once, not once a month). **So for loans the Additional Salary must not be linked to the advance, and the loan balance must be worked out another way (R2, row 14).**
4. **Interest and exit recovery are not covered by anything Frappe HR ships without Lending.** Frappe HR's final settlement already lists an unpaid Employee Advance as money owed by the leaver (`full_and_final_statement.py` lines 192-196 and 348-357, proven). But it works out the amount as *paid amount minus claimed minus returned*, and "paid amount" is set only by a Payment Entry, which needs the accounts set up. DTC pays outside (proven, memory), so that figure would be 0 or wrong there. Exit recovery for DTC stays a manual step (Q-5).
5. **The policy is silent on things the first build needs:** flat or reducing interest, the maximum number of months, who "Management" is, whether an advance may be taken while a loan is open. See R5.
6. **Two facts about DTC's salary data disagree.** The 4 Dec brief says 25 DTC staff have no salary on file (memory `dtc-overtime-real-numbers`, not re-checked). The 26 Oct memory says 89 of 94 staff have a Salary Structure Assignment. I cannot reconcile them. It matters only for the 30% advance cap (R2 row 2). **Not checked; ask Surbhi or read the DTC site.**

## R1. Job to be done (changed)

*"When a family emergency hits and I am short, I want to ask for an advance or a loan under my company's rules, see what I can get and what comes off each month, and not borrow from a moneylender."*

- **Employee:** asks, sees the cap and the monthly cost, sees the answer. **HR Manager:** sets the policy numbers once, prepares the deduction, ticks "security received" and "returned". **Management (the approver):** approves in writing. **CXO:** no change in this slice.
- Kano class: unchanged, Performance, proxy (4 Dec reasoning stands). **Demand: seen. The client (DTC) wrote a policy, and Surbhi paused the slice to wait for it.** Not counted: other tenants.

## R2. Gap check: policy rule by rule against option 2

Option 2 = Request Advance (Employee Advance) + HR-set Additional Salary (Is Recurring, From/To) + settings. Rungs: 1 already there · 2 configuration · 3 customisation (Custom Field, Workflow, Notification) · 4 new code · 5 new DocType.

| # | Policy rule | What option 2 already gives (proven unless marked) | Configuration only | Needs a build (rung) |
|---|---|---|---|---|
| 1 | Only for emergencies: medical, accident, death in family | Employee Advance has a free-text `purpose`, required (`employee_advance.json` line 87-91) | none | **Rung 3:** a Custom Field "Reason" (pick-list) on Employee Advance, filled from a per-company list; refuse a reason not on the list. Free text goes away; this also helps privacy (R4) |
| 2 | **Advance: up to 30% of that month's salary** | Nothing. `submit_advance_request` (`hr_api.py` line 2967) takes any amount, `ignore_permissions=True`, no check | none | **Rung 4:** one check on Employee Advance save (so portal, Desk and import all obey it). Cap = % x monthly base from the latest Salary Structure Assignment. Refuse, never default, when there is no assignment. Salary is never sent to the browser; the employee sees only "you can ask up to Rs X" |
| 3 | Advance deducted in full from the same month's salary | **Already there.** A submitted Employee Advance with "Repay unclaimed amount from salary" ticked shows a "Create > Deduction from Salary" button that makes an Additional Salary (`employee_advance.js` lines 61-85). On submit it adds the amount to the advance's Returned Amount, which is correct for a one-off | Tick "repay from salary" by default (Property Setter); a Salary Component "Advance Recovery", Deduction, **Depends on Payment Days off** | none |
| 4 | No interest on an advance; one advance per month | Nothing for "one per month" | Interest: nothing to set, an advance has none | **Rung 4**, same check as row 2: count advances for that employee in that calendar month; refuse over the setting |
| 5 | Loan for more than 1 month, repaid in monthly EMIs | Recurring Additional Salary: the slip takes `additional_salary.amount` per month when `from_date <= period end <= to_date` (`additional_salary.py` lines 319-327; `salary_slip.py` lines 1611-1646; proven). `amount` is the monthly figure, not a total (inferred: `get_amount`, which divides by days, is not called in `salary_slip.py`; **a test must confirm one EMI per month at 28, 30 and 31 days**) | A Salary Component "Loan EMI", Deduction, **Depends on Payment Days off** | **Rung 3:** Custom Fields on Employee Advance: Kind (Advance/Loan), Months, first deduction month, EMI (read-only, worked out). No new record. Months and first month are set by the approver |
| 6 | Interest 12% a year | Nothing | none | **Rung 4:** EMI worked out on save from amount, months and the company's rate (about 10 lines). Rate 0 gives amount / months. Method: reducing balance (see Q-1). Example, my arithmetic, 6 months on Rs 30,000 at 12%: reducing balance about **Rs 5,176 a month** (total about Rs 31,059); flat would be Rs 5,300 a month (total Rs 31,800). The employee sees both amounts before sending |
| 7 | Management approves in writing | Employee Advance has no approver field. Draft, then submit | **Rung 2/3:** a Frappe Workflow on Employee Advance: Draft, then "Approved" by a role named in the Workflow. The role is the "who approves" setting. A role with no one in it does nothing, so "Management" can be a role HR assigns to the owner. *Not checked: whether a Workflow transition can refuse the requester approving their own request (I believe there is an "allow self approval" tick; not read)* | none, if the self-approval option exists. "Written" = the approver's own Workflow action, which Frappe stamps with user and time (standard). If DTC means a signed paper, attach a scan (standard Attachments). Q-3 |
| 8 | Loan: security cheques and signed bond before the loan is given; cheques returned on full repayment | Nothing | none | **Rung 3:** on Employee Advance, Custom Fields "Security documents received" (tick, date) and "Security documents returned" (tick, date). A per-company text line names the documents ("Security cheques and signed bond"). **Approval (submit) of a Loan is refused until received is ticked,** only when the company's text line is non-empty. **No cheque numbers, no bank details are stored** (R4, Q-6) |
| 9 | Payment by bank transfer only, not cash | Employee Advance has a `mode_of_payment` link (proven, json line 160) | **Rung 2:** turn off the Cash mode of payment on the tenant, and make the field mandatory. *Not checked:* a Mode of Payment's "enabled" flag, and that turning off Cash does not stop other things (Expense Claim, Payment Entry) the tenant still needs | none. **At DTC the transfer is made outside Frappe, and Employee bank fields are empty there (proven, memory 26 Oct), so this rule is HR's practice, not something we can enforce.** Say so |
| 10 | Only one loan at a time | Nothing | none | **Rung 4**, same check as row 2: refuse a new Loan while an earlier Loan of that person is open (not closed, not past its last month). Checked on save **and** on approval. Setting is a number (1 = policy; 0 = no limit) |
| 11 | On leaving, balance deducted from final settlement; cheques used if short | Final settlement lists an unpaid advance (see R0 point 4) but cannot work out a loan's balance without a Payment Entry | none | **Rung 4, small:** a read-only "Balance today" on the loan (row 14 below) so HR can type it into the exit sheet. **No automatic recovery**; counsel first (C-4). Using the cheques is a legal act outside the product (Q-5, C-4) |
| 12 | (Not in the policy, but DTC's whole reason) the EMI must reach the monthly Excel | Nothing: report column is 0 (R0 point 2) | none | **Rung 4, small:** fill the Workings report's existing "Other deductions" from the employee's active recurring Additional Salary rows for that month. Read only. No new column, no new report |

Extra rows that follow from the above (not extra scope):

| # | Item | Verdict |
|---|---|---|
| 13 | Create the recurring Additional Salary | HR can key it once per loan (one record, amount = EMI, From/To). Risk: a wrong EMI typed by hand. **Option:** one "Create deduction" button on the approved loan that fills the record from the loan, about 30 lines (rung 4). I recommend the button; I would cut it first if you want smaller. Q-8 |
| 14 | Loan balance and "EMIs taken" for the employee and HR | Derived, not stored: balance = total repayable minus (EMIs whose month has passed). No child table. Wrong if HR stops a deduction early or the person has a pay hold, because nothing records what was really taken. **Accepted for this slice;** early part-payment is not in the policy |
| 15 | Notifications | Frappe Notification records (configuration) on the Workflow state change, fixed text with no amount and no reason (reuse 01c PRIV-6 wording). Not built as code. Memory: type "Alert" never emails, so email is a separate record. Q-4 |

### Re-test of the 4 Dec rejection of this route

The brief rejected "approve in the existing Employee Advance and let HR key the EMIs" for three reasons.

| 4 Dec reason | Still true? |
|---|---|
| "No limit check" | **Fixed by one check on save (rows 2, 4, 10).** The old need for a limit on loans does not exist: the policy caps only advances |
| "No schedule the employee can read" | **Mostly fixed.** A straight-line loan has a schedule that fits in four fields (amount, months, EMI, first month) plus a derived balance. A child table was already refused in the 4 Dec brief. The portal "Previous Advances" list needs a few columns (rung 4, small) |
| "HR re-keys every month" | **Fixed by a recurring Additional Salary** for tenants that run slips. **For DTC it is fixed only by row 12**, because DTC reads the report, not slips |

### Does any rule force a new DocType? **No. I found none.** (This is for Surbhi to confirm.)

The three places I tested hardest, and why I stopped short of a new record:
- *Document checklist:* two tick-boxes and two dates cover "received" and "returned". A per-document list would need a child table (a new DocType). No client has asked for per-document tracking. Not building.
- *Real repayment history* (what was actually taken, early part-payment, skipped months): would need rows per repayment. The policy has none of these. If a tenant later needs them, that is the moment to reconsider; today it is "we will need it later", which the rules refuse.
- *Interest split for tax:* a single EMI line cannot show the interest part. Only needed if the perquisite-tax answer (C-3) says so. Counsel first.

## R3. Conflicts with the approved 4 Dec brief

Format: old decision, then the policy, then my recommendation. Surbhi decides each.

| # | Old decision (4 Dec) | Policy / new fact | Recommendation |
|---|---|---|---|
| 1 | Route: new `Employee Loan` DocType, rung 5 (brief section 6) | Surbhi chose option 2 on 7 Dec; kill criterion 3 fired (R0) | **Replace.** Option 2: Custom Fields + Workflow + small checks. No new DocType |
| 2 | **Interest-free** (founder decision 2) | Loans: 12% a year. Advances: none | **Replace** for loans. Rate is a per-company number, 0 allowed. Interest-free stays the default of a new tenant |
| 3 | "Not doing: interest, guarantors" | Policy needs interest, and security cheques and a bond (which act like a guarantee) | **Replace.** Interest in. Security = two ticks and two dates, no cheque details |
| 4 | **One open loan at a time** (decision 5) | Same rule, in the policy | **Keep**, as a number setting. Plus: one advance a month. New question Q-2: may an advance be taken during an open loan? |
| 5 | Limit: fixed amount **or** % of annual salary (monthly base x 12); one mode; refuse if no salary (decision 4) | 30% of *that month's* salary, for advances only. **No stated cap for loans** | **Replace.** Advance cap = % of *monthly* base (no x 12). Loans: no cap unless the tenant sets one (no client has asked for a loan cap). Refuse an advance, never default, if no salary is found |
| 6 | Approver is a setting: owner by default, or a named person, a role, or the reports-to manager (decision 1 and 4 Dec change); System Manager only may change it (01c SEC-3) | "Written approval from Management" | **Replace the custom setting with a Frappe Workflow role** (row 7). Same outcome for a small cost. This drops 01c SEC-3, SEC-4, SEC-5, SEC-6 (the custom approver machinery) and PRIV-4. Keep one rule: nobody approves their own request, if the Workflow can enforce it (to check) |
| 7 | Approved amount at most what was asked, with a note; no accept step (D-5) | Policy silent | **Keep, the simple way:** the approver edits the amount on the draft before approving. The consent question for counsel (01c C-2) stays |
| 8 | EMI count: one number copied from the setting at approval | Policy says "monthly EMIs", no number | **Change:** the approver sets Months for each loan, never above the company's maximum. The maximum is a setting (Q-7: DTC's number is unknown) |
| 9 | First EMI: the month after approval (decision, 4 Dec) | Advance: same month | **Keep for loans. Add:** advance is deducted in the month it is paid |
| 10 | EMI comes off the slip **and** shows on the Workings report (decision 3) | Report column is 0 today | **Keep, and now correct:** build row 12. Without it, DTC gets nothing |
| 11 | Reason, free text, seen only by the approver, **never by HR** (01c PRIV-2) | Employee Advance is an HR record. HR prepares the deduction and sees the purpose | **Change:** the reason is a pick-list of the company's allowed reasons (policy: medical, accident, death in family). No free text. HR sees the category. Needs Surbhi's yes and counsel's view (C-5) |
| 12 | EMI line locked to the loan (01c SEC-8); unique key for one-open-loan under two clicks (SEC-11); own decision record fields (SEC-10) | Option 2 is HR-set by design | **Drop SEC-8 and SEC-11 for this slice.** One person approves by hand, so two clicks at once is not a real case; check at save and at approval. The Workflow and Frappe's own timeline are the decision record. Add instead: the report flags a month where the Additional Salary amount differs from the loan's EMI. **This lowers the money guard. Surbhi should accept it knowingly** |
| 13 | Custom notifications and an approver card (01b section 10, 11) | Not in the policy | **Replace** with Frappe Notification records, fixed text, no amounts (row 15). 01b needs a redraw (R6) |
| 14 | Employee Loan list for HR with balance and next EMI | HR uses the Employee Advance list | **Replace:** the standard list plus the derived "Balance today" column. No new screen |
| 15 | Settings: 4 fields on an existing settings record, not a new page | Now about 9 (R4) | **Keep the rule** (no new page). Same place, more fields |
| 16 | Counsel C-1 asked about an *interest-free* loan; 50% cap; no mention of cheques | Interest, cheques, bond | **Replace** with R7's list |

## R4. The settings: the smallest set that lets another client write its own policy

**Where:** one section "Advances and loans" on the **Alvoraa Payroll Rule Set**. That record already exists once per company (named by company), only System Manager writes it, HR reads it, and it keeps a change history (proven by 01c from its JSON; I confirmed `autoname: field:company` and `track_changes: 1`; the permission rows I did not re-read). **Per company, not per tenant:** a tenant with two companies can have two policies, and it costs nothing extra. Not a new settings page. *Not checked:* whether the Rule Set has code that ties every field to the payroll engine being on. DTC's is "saved but off" (memory). The engineer must show that these fields work while the engine is off, or the report feed (row 12) and the checks are blocked at DTC.

Each setting is blank or 0 when the rule does not apply. **No master on/off switch** (banned list): "Loans offered" is simply "Maximum months > 1".

| # | Setting | Type | DTC value | Rule it carries | Cut? |
|---|---|---|---|---|---|
| S1 | Allowed reasons | one reason per line (text); blank = free text | Medical; Accident; Death in family | row 1 | keep |
| S2 | Advance cap, % of monthly salary | number; 0 = no cap | 30 | row 2 | keep |
| S3 | Advances allowed per calendar month | number; 0 = no limit | 1 | row 4 | keep |
| S4 | Loan interest, % a year | number; 0 allowed | 12 | row 6 | keep |
| S5 | Loans: maximum months | number; 0 or 1 = loans not offered | **unknown (Q-7)** | row 5 | keep |
| S6 | Open loans allowed at one time | number; 0 = no limit | 1 | row 10 | keep |
| S7 | Documents needed before a loan is paid | text, e.g. "Security cheques and signed bond"; blank = none | as written | row 8 | keep |
| S8 | Approving role | **not a field**: it is the Workflow's role | "Management" role | row 7 | keep, in the Workflow |
| S9 | Payment mode | **not a field**: turn off the Cash mode of payment | bank only | row 9 | keep, as configuration |
| S10 | Interest method (flat or reducing) | select | reducing | Q-1 | **Cut.** Ship the one method DTC names. Add the second only when a client differs |
| S11 | Maximum EMI as % of pay | number | none | none | **Cut.** No client asked. The 50% limit is counsel's question (C-1) |
| S12 | Recover balance at exit: on/off | check | none | row 11 | **Cut.** Nothing automatic exists to switch |
| S13 | Which salary figure the % uses | select | none | row 2 | **Cut.** Fixed at monthly base from the Salary Structure Assignment (Q-10) |

The new Custom Fields on Employee Advance (not settings): Kind, Reason, Months, First deduction month, EMI, Security documents received (tick, date), Security documents returned (tick, date), Balance today (read-only, derived). Two Salary Components ("Advance Recovery", "Loan EMI", both with Depends on Payment Days off). One Workflow. A few Notifications. Both new custom things must also be registered where CI expects them (memory: `new-doctype-needs-two-registrations` covers DocTypes only; **Custom Fields shipped in our app need the fixtures or patch route; the engineer must check how DTC's other Custom Fields are carried**; not checked).

## R5. Open questions for Surbhi

**Must know (block the spec):**
- **Q-1 · Flat or reducing-balance 12%?** The policy does not say. On Rs 30,000 for 6 months: reducing is about Rs 5,176 a month; flat is Rs 5,300. My default: reducing balance (the usual EMI maths). Ask DTC. *Blocks the EMI formula.*
- **Q-2 · May an employee take an advance while a loan is open? May a new loan follow a closed one in the same month?** Policy silent. My default: advance allowed during a loan (it is a different product); refuse a new loan until the old one is closed.
- **Q-3 · Who is "Management" in the system, and what counts as "written"?** My default: a role (named for DTC's owner and any director), approving in the Workflow, with an optional attached scan. If "written" means a signed paper, we only attach a scan. *Blocks the Workflow.*
- **Q-7 · What is DTC's maximum number of months for a loan?** Policy gives none. Without it, loans stay off (S5 = 0).
- **Q-10 · "30% of that month's salary": which figure?** Monthly base from the Salary Structure Assignment (my default), or gross for that month's days worked, or what DTC's Excel shows? DTC pays outside Frappe, so the Excel sheet may be the true "salary". If it is not base, the cap check has no data to read. Related: R0 point 6, staff with no salary on file: refuse an advance (my default), or let HR type a fixed limit for that person?

**Should know:**
- **Q-5 · Exit recovery.** DTC's final settlement is not done in Frappe (inferred from "pays outside"; not checked). So the product can only show "Balance today" to HR. Is that enough? Using the cheques is for DTC and counsel; we do not build it.
- **Q-6 · Do we store cheque numbers?** I recommend no. A cheque carries a bank account number (DPDP exposure for a tick-box's benefit). We store only "received on" and "returned on". The cheques stay in a locked drawer at DTC. Say yes only if DTC must look up which cheque belongs to which loan; then store a free note, not account numbers.
- **Q-8 · The "Create deduction" button (row 13):** keep (my recommendation) or cut to stay smaller?
- **Q-4 · Notifications on DTC:** email is muted on production (memory, not re-checked), so the bell only. WhatsApp: no (4 Dec decision to defer stands). OK?
- **Q-9 · The policy has no clause 3.** A slip or a missing rule?
- **Q-11 · Cut-off day for "same month":** an advance paid on the 28th after DTC's Excel was done cannot come off "the same month". Policy silent. Default: HR sets the deduction month by hand.
- **Q-12 · Who may change the policy numbers:** System Manager only (the Rule Set's current permission). My default. HR can read them.

## R6. Persona scenarios (rule given 6 Dec 2026)

**Cross-functional impact**

| Scenario | Persona | Effect, size | Verdict |
|---|---|---|---|
| Employee on unpaid leave or many absent days in the EMI month | HR, Employee | If the component depends on payment days, the EMI shrinks and the loan never ends on time. **Large (money).** Fixed by configuration, must be tested | In (test) |
| Employee transfers company or branch mid-loan | HR | The policy is read from the employee's company at save. A later transfer leaves the open loan under the old rules; the deduction still runs. Small | Out; ask later |
| Employee leaves mid-loan | HR | Recurring deduction still falls in months that have no slip. The recurring row's To date must be cut at the last pay month (the trap in memory `frappe-additional-salary-disabled-trap`: "disabled" does not clear a draft slip). Medium | In: HR step in the exit checklist; test |
| Manager changes | Manager | Nothing: the approver is a role, not the reports-to manager | In |
| Payroll outside Frappe (DTC) | HR | Row 12 puts the EMI in "Other deductions" in the Excel. Without it HR re-keys monthly | In |
| Loan EMI plus other deductions pass the 50% cap | HR, Employee | Not checked by the product. Counsel (C-1) | Ask |
| Salary raise or cut mid-loan | Employee | An advance cap is read when asked; a loan's EMI is fixed. No effect | In |
| Two companies on one site | HR | Per-company numbers; a Workflow is per site, so one approving role for both. Small | Ask if a tenant needs it |

**Persona usage bias**

| Scenario | Effect | Verdict |
|---|---|---|
| Frontline employee on a phone only asks through the portal | The request screen must be two boxes plus a pick-list; the cap and monthly cost must show before Send. A phone user never sees the Desk form | In |
| HR works in the Desk form, not the portal | The form is the Employee Advance form with extra fields; cap and loan checks must be on save, not in the portal only | In |
| Hindi-first employee | Not wired today (585 users on `en`, memory). The pick-list reasons and the cost line are English only | Out; known gap |
| Manager with 40 reports | No role for them in this flow | Out |
| CXO looks once a month | Nothing new for them | Out |
| HR skips ticking "security received" | The check refuses approval, so it cannot be skipped. If DTC wants to approve first and take cheques later, the order in the policy says no | In |
| HR forgets to tick "returned" and the cheques are not returned | A closed loan with "received" ticked and "returned" empty is listed for HR (the standard list filter, no new report) | In |

**Persona psychology**

| Scenario | Effect | Verdict |
|---|---|---|
| Employee must pick "medical" from a list and HR sees it | Feels exposed; may skip the request or lie to avoid a category | Ask (Q-6 and C-5); free text is worse |
| Interest at 12% charged to someone in an emergency | Feels like the company profits from distress. The "total you pay back" line must be shown plainly before Send | In |
| Security cheques and bond | A strong "we do not trust you" signal, and a fear that the cheques will be used. Wording on the screen: what is held and when it is returned | In (wording is Surbhi's) |
| Approver sees "approved less than asked, with a note" | An employee feels judged if the note is blunt. Note is a pick or short line | In |
| A colleague sees who borrowed | No list is shown to colleagues or line managers; Employee Advance read is HR and the approver only. **Not checked: who holds read on Employee Advance on DTC's site** | Ask: read-only check on DTC |
| Owner or approver asks for their own loan | They cannot approve it themselves if the Workflow enforces it (to check). Else the rule is written down, not enforced | Ask |

## R7. Compliance flags for counsel (I am not a lawyer; none of these is decided here)

Each blocks switching loans on for a tenant. It does not block the build.

| # | Question | What it blocks |
|---|---|---|
| C-1 | **Code on Wages 2019, s.18** (already in 01c): is a deduction for an advance, and a separate deduction for a loan, allowed? The Code lists "advances" and loans "for house-building or purposes approved by the Government"; an emergency staff loan may fit neither (read from secondary sources on 4 Dec, not the official text). Does the 50% limit on total deductions apply to the EMI, and who carries the duty when the tenant pays outside Frappe? | Loans switched on; the EMI on a slip |
| C-2 | **Interest charged through a wage deduction:** may interest be taken from wages at all? Does a state moneylending law apply to an employer who lends to staff? Is 12% a year acceptable? | Loans with a rate above 0 |
| C-3 | **Tax on staff loans:** employer loans at a rate below the lender benchmark can be taxed as a perquisite, with exemptions for small loans and for some medical cases ([recall - verify]). Does a 12% loan fall in or out? Does payroll need to show the interest part separately? | The decision to split interest from principal on the EMI line |
| C-4 | **Security cheques and the bond:** may an employer hold cheques from an employee as security? What may be done with them if the employee leaves or defaults? Is the bond enforceable? | The documents rule (row 8) and exit recovery (row 11) |
| C-5 | **Bank and health data:** reason (medical, accident, death) held as a category; cheque details; bank transfer details. Retention, who may read, and DPDP notice. Counsel's 24 Nov 2026 answer (5 years from the end of the wage month, a maximum) was for wage records, not loans (01c C-3) | Switch-on notice; whether we may store any cheque detail |
| C-6 | **Recovery at exit** from the final settlement: allowed amount and timing, and whether the 50% cap applies (01c C-4) | Any automatic recovery. None is built |
| C-7 | **Approving less than asked:** is the employee's written agreement needed before deduction (01c C-2)? | Release |

**Regulatory read.** Regime: employment and wage law, DPDP. Whose duty: the employer's; we help by showing cap, EMI and total clearly and keeping a time-stamped approval. New with this slice: a stored debt against a named person, a reason about health or a death in the family, a recurring pay deduction, and a mark that security documents are held. Honest downside: a wrong deduction at exit, or cheques used on a person in grief, would be a front-page story.

## R8. Thriving-workplace lens, success measures, kill criteria

- Engagement: clarity and agency at a bad moment (cap and cost shown before Send). Collaboration: no effect. Inclusiveness: the pick-list and the plain "total you pay back" help low-literacy users; Hindi is not wired. Transparency: the employee sees all of their own figures; nobody else sees theirs. The cap's salary is never shown.
- **WOW (HR at DTC):** the Salary Components and Workings report's "Other deductions" column already carries Rs 5,176 for the right person, so the monthly Excel needs no hand entry. **WOW (employee):** the loan screen says "Rs 30,000 over 6 months: about Rs 5,176 a month from January. You pay back about Rs 31,059 in all." Exact words are for the UX designer.
- **Measures (baselines unknown, measure first):** (1) wrong or missing EMI against the loan fields in the first 3 months: target 0, checked by HR against the report each month; (2) requests refused by a rule with a clear message vs support tickets asking "why": tickets near 0; (3) loans open past their last month: 0, from the standard list.
- **Kill or rethink if:** counsel says an interest-bearing staff loan cannot be recovered from wages (C-1, C-2); DTC says "salary" for the cap is an Excel figure we cannot read (Q-10), then the advance cap becomes an HR check, not a product rule; the Rule Set fields cannot work while DTC's engine is off; or DTC does not want the EMI in the Excel report (then only the approval record remains, which the plain advance form already gives).

## R9. What changes in the other 095 documents

- `01b-ux-design.md` and `prototype-v1.html`: **partly superseded.** The request screen now needs a Kind switch (Advance, Loan), a reason pick-list, months, the cap line and the EMI line. The HR screen is the Desk Employee Advance form. The approver card, the approver setting and the open-loans list are no longer needed. The UX designer redraws before the spec.
- `01c-security-privacy-requirements.md`: **partly superseded.** SEC-3, 4, 5, 6, 8, 10, 11 and PRIV-2, 4 describe the custom record. Keep SEC-1, 2 (adapted), 7, 9, 12, 13, 14 and PRIV-1, 3, 5, 6, 7, 8. The security engineer re-issues it.
- `07-devops-inputs.md`: OPS-1 stands (no Lending). OPS-25 to 29 (approver fan-out) fall away. OPS-7, 9, 10, 17, 20, 21 still apply.

## R10. Subtract pass

Removed from this revision: a master on/off switch, a flat/reducing choice, an EMI % cap, an exit-recovery switch, a salary-figure choice, a per-document checklist table, cheque numbers, a repayment history, a loan list screen, an approver card, custom notification code, the EMI lock and the unique key. **Kept and could still be cut:** the "Create deduction" button (Q-8) and the report feed (row 12, I would not cut it for DTC).

## R11. Assumptions

- `[ASSUMPTION]` Reducing-balance interest, unless DTC says flat.
- `[ASSUMPTION]` "Salary" for the advance cap is the monthly base on the latest Salary Structure Assignment.
- `[ASSUMPTION]` A Frappe Workflow can express "Management approves" and can stop self-approval. Not read.
- `[ASSUMPTION]` Turning off the Cash mode of payment is harmless on the tenant. Not checked.
- `[ASSUMPTION]` Recurring Additional Salary `amount` is per month (read from slip code, not run). A test must prove it.
- `[ASSUMPTION]` The Rule Set fields work while the pay engine is off. Not checked.
- Competitor table and Kano class from 4 Dec stand; not re-researched today. Note Keka's interest and EMI start (read 4 Dec 2026) matches this policy's interest, which the 4 Dec brief had set aside.

## R12. Open decisions in one place

Route (R3 row 1) · conflicts R3 rows 6, 11, 12 (approver, reason privacy, dropped money guards) · Q-1, Q-2, Q-3, Q-7, Q-10 (block the spec) · Q-5, Q-6, Q-8 · counsel C-1 to C-7.

---

# ORIGINAL BRIEF (4 Dec 2026): kept for the record. Where Revision 1 differs, Revision 1 wins (see R3).

Author: product manager agent, 4 Dec 2026. **Risk tier 1** (pay and money, personal pay data).
Status: for Surbhi to approve, change or drop. I recommend; she decides.
Labels: **proven** = read this session · **inferred** = my reasoning · **not checked**.
Read: `/Users/mac/hr-app` (checkout as given, SHA `a33888b9` per the UX scan). **Not checked:** how far this checkout is behind `origin/dev` (I had no git access in this run), and no tenant or screen was opened.

## Bad news first

1. **The loan idea was never in the priority review.** `docs/priorities/2026-09-18-priority-order.md` has no match for "loan". It only touches the idea in the earlier ESS audit (`docs/slices/009-ess-portal-redesign/appendix-c-time-pay.md`, row P-10 "Salary advance... limit, repay 1 to 3 months" and open question H-5). That row said instalments "need Loan (lending app, not installed) or HR Additional Salary". So this is an old, unanswered question, not a new one. (proven)
2. **A tenant that pays outside Frappe gets a record, not an automatic deduction.** DTC pays from Excel workings (memory note; not re-checked). The Salary Components and Workings report is built from salary slips (proven: `report/salary_components_and_workings/salary_components_and_workings.py` reads slip fields and has an "Other deductions" column). So an EMI shows there only if it is on the slip (inferred). **Tell Surbhi before go-live: DTC may need the EMI added by hand.**
3. **A percentage limit gives nothing to staff with no salary on file.** 25 DTC staff (memory note; not re-checked). A fixed limit works for them.

## 1. Job to be done

*"When I am short before a big expense, I want to ask my company for a loan and see how much I can get and what I pay each month, so I do not borrow from a moneylender."*

- **Employee** (main user): asks, sees the limit and the monthly cost, sees the answer.
- **HR Manager**: sets the policy once, approves, and has one list of open loans.
- **CXO**: no change in this slice.
- Harm check: the approver must not see more pay data than needed (section 8).

## 2. What exists today (proven)

- Portal "Request Advance": purpose + amount, no limit, no repayment (`alvoraa_portal/templates/includes/ess/parts/requests.html` 92-122; `hr_api.py` `submit_advance_request` writes an Employee Advance with `ignore_permissions=True`, no limit, no policy).
- Frappe HR Employee Advance: one lump sum, no EMI table.
- Frappe Lending (the real loan app): **not in the image** (`deploy/Dockerfile`). hrms salary-slip loan steps do nothing without it.
- No loan screen in `alvoraa_portal` or `alvoraa_goals` (UX scan searched; 7 files mention the word, none is a loan screen).
- The Salary Slip already takes a deduction from an **Additional Salary** record (stable hrms doctype; DevOps names it; I did not re-read it).

## 3. Competitors (from 01a, all "read" on 4 Dec 2026, none "seen")

| Capability | Keka | greytHR | Razorpay X | Zoho Payroll | Us (proposed) |
|---|---|---|---|---|---|
| Employee requests | Yes, can withdraw | Yes | No, employer creates | Not confirmed | Yes |
| Approver changes amount | Yes, plus interest and EMI start | Not checked | n/a | Not confirmed | Yes, down only, with a note |
| EMI count | Admin max per category | Employee picks tenure | Employer sets | Not confirmed | One organisation number |
| Limit | % of annual salary or fixed, whichever is lower | Shown on form, rule not found | None stated | Not found | Fixed **or** %; one mode |
| Interest | Yes | Yes | Yes | Not confirmed | **No (pending Q2)** |

Darwinbox: not checked. Frappe HR standard: advance only, no EMI.
**What we deliberately do not copy:** interest methods, loan categories, guarantors, credit scoring, silent approver edits, HR-only creation. These serve lenders. Our people want a small staff advance, repaid in a few months, with no surprises. That is also why we are cheaper to run.

## 4. Three ways to solve it

- **Conventional:** install Frappe Lending. Rejected (section 6).
- **Better:** one small loan record on our own app, EMI taken through Additional Salary. **Proposed.**
- **Reimagined:** no new record at all, approve in the existing Employee Advance and let HR key the EMIs. Cheaper, but there is no limit check, no schedule the employee can read, and HR re-keys every month. It fails the requirement (limit, approved-amount rule, EMI count). Rejected.
- **Could we not build it?** No. The limit and the cap on the approved amount have to be enforced on the server; a default or a sort order cannot do that.

## 5. Kano class and demand

- **Class: Performance (O), proxy.** Why: Keka and greytHR both ship loan requests (read, 4 Dec 2026); a buyer compares vendors on how well it works. Zoho is unconfirmed, so I do not say "all three". Not Must-be on the evidence I have.
- **Demand: one founder request (seen, 4 Dec 2026). No customer count.** [ASSUMPTION] DTC-type staff want it; **needs validation:** ask each tenant's HR one question, "how many staff asked for money in advance in the last 6 months?"
- Would change if: a lost-deal note names loans (then Must-be), or no tenant asks (then Indifferent).

## 6. Route and cost-ladder rung

**I agree with DevOps: route (b). Rung 5, a new DocType in `alvoraa_portal`. Not the Lending app.**

Why each cheaper rung fails:
- *Already there / configuration:* Frappe HR has no loan without Lending. Employee Advance has no EMI, limit or schedule.
- *Customisation* (Custom Fields on Employee Advance): the approved amount, an EMI schedule and a limit check do not fit one amount field, and the existing advance panel writes with `ignore_permissions`. Tracking balances in custom fields on an advance would be a hidden second system. I cannot name a clean version, so I take rung 5.
- Why not rung 6 (Lending): needs a new image, daily interest jobs, ledger setup, a commit pin on a branch with no releases (DevOps, proven), and **does nothing for tenants paying outside Frappe**. It also brings interest and penalties nobody asked for.

Smallest shape (recommendation): one `Employee Loan` DocType (employee, requested amount, reason, approved amount, approver, note, status, EMI count copied from the setting at approval, first deduction month). EMI schedule is derived, not a child table, unless the engineer shows a reason. Policy settings: 4 fields (on/off, limit mode, limit value, EMI count) on an existing settings record, **not a new settings page**. Two registrations a new DocType needs: en.csv brand row and `subscription.py` class (memory). Reuse **Additional Salary** for the slip deduction.
Run cost: near zero, no job, no queue (DevOps).

## 7. Thin slice

**Needed to validate now:** policy switch; request (amount + reason, limit shown); approve a lower-or-equal amount with a note; employee sees the answer and the EMI; HR list of open loans with balance; EMI reaches the slip.

**Needed before it can ship:** server-side limit check at apply AND approve; approved <= requested enforced on the server; refuse (never default) when salary is missing; cancel/close rebuilds the slip (Additional Salary trap, OPS-7); tests that can fail.

**Worth doing later (not in this slice):** withdraw while pending, early part-payment, skip an EMI, CXO "money lent" number, Hindi copy.
**Not doing:** interest, penalties, guarantors, loan categories, limits by grade or branch, second approver, Lending app, accept/decline by employee on a lower amount.

## 8. Persona enhancements (portal)

| Persona | What helps | In this slice? | Why |
|---|---|---|---|
| Employee | "You can ask for up to Rs X" line, then "You will pay Rs A a month for N months" before Send | **Yes** | The two things they need to decide |
| Frontline on a phone | Same screen, big text, 2 boxes, one button | **Yes** | Frontline wins the trade-off |
| Employee | "You asked X, approved Y" + note + new EMI | **Yes** | No surprise in pay |
| Employee | Withdraw while pending | Later | Not required |
| Line manager | Approver card | **Only if Q1 says manager** | Depends on who approves |
| HR Manager | Open-loans list with balance, next EMI | **Yes** | DTC has no other place to see it |
| HR Manager | Warning when EMI + other deductions drop pay too low | Later; counsel first | Legal limit unknown |
| CXO | Money lent, counted | Later | Not the job here |

## 9. The WOW

On the request screen, before any box: **"You can ask for up to Rs 20,000. Pay back over 6 months."** As the employee types 15,000 the line under the box turns to **"Rs 2,500 a month, from January. Nothing else is charged."** One tap on "How is this worked out?" opens one plain sentence (rule + amount already owed, never the salary). The result later reads: **"You asked Rs 15,000. HR approved Rs 10,000: Rs 1,667 a month for 6 months. Note: 'Balance from next quarter.'"**

## 10. Success measures (baselines unknown, measure first)

| Measure | Baseline | Target | How |
|---|---|---|---|
| Requests that need HR to re-key or correct an amount | unknown (advances: 0 on ppj, proven in P-10) | 0 wrong deductions in first 3 months | Compare each EMI on the slip to the loan record |
| Time from request to answer | unknown, advance panel says "3 to 5 working days" | agree after first month (measure first) | request/decision timestamps |
| Requests refused by the limit rule with a clear message vs support tickets about limits | unknown | tickets about "why this limit" near 0 | ticket count |
| Loans open longer than the EMI count | n/a | 0 | HR list check |

## 11. Thriving-workplace lens

- Engagement: gives agency and clarity at a stressful moment. Collaboration: no effect. 
- Inclusiveness: fixed limit protects staff with no salary on file; phone-first; Hindi not wired today (585 users on `en`, memory) so low-literacy staff are not fully served yet.
- Transparency: limit and monthly cost visible to the employee. **Loan data is sensitive; no manager or colleague sees who borrowed beyond the approver and HR.** Counts only, if ever, small groups suppressed.

## 12. Regulatory read (I am not a lawyer)

1. **Regime:** DPDP (personal pay data), employment and wage law (deductions, recovery at exit). Not AI. Interest, if ever, has a tax angle (not checked).
2. **Whose duty:** the employer's. We help by showing limit, EMI and deductions clearly and keeping an approval record.
3. **New:** reads annual salary on the server; stores a debt against a named person; creates a pay deduction. ⚠ COMPLIANCE
4. **Honest downside:** a wrong deduction or a recovery at exit that is not allowed would be a front-page story. Counsel questions below.

## 13. Questions for Surbhi (short, answerable)

Must know (block the spec):
1. **Who approves?** HR only (DTC has one HR), the line manager, or both?
2. **Interest-free?** My plan assumes yes. (Interest changes fields, tax and maths.)
3. **Does the EMI come off the Frappe slip, show in the Salary Components and Workings report, or both?** Recommend both: slip via Additional Salary, shown in "Other deductions" (inferred; to be confirmed by the engineer). For DTC, is it enough that HR sees the EMI on the report?
4. **What is "annual salary"?** Recommend base x 12 from the latest Salary Structure Assignment, whichever pay (gross/basic) your structures hold. Is that right?
5. **One open loan at a time?** Recommend yes, so the limit never has to shrink by "amount owed" (UX asked about this).

Should know:
6. When someone leaves, what happens to the balance: show it on the exit sheet only, or recover from final pay? (hrms final settlement reads loans only through Lending, so nothing happens by itself, inferred.)
7. DTC's 25 with no salary: refuse a percentage loan, or let HR use a fixed limit for them? Recommend: refuse with a clear message; fixed mode works.
8. Can the employee see the limit when it is a % (it reveals salary)? Recommend show "up to Rs X", never the salary.

For counsel (⚠ COMPLIANCE, owner: counsel):
- Deduction limits under the Payment of Wages Act and state rules: is there a cap on total deductions from a month's wage, and does a loan EMI count?
- Recovery of a balance from final settlement at exit.
- DPDP: retention of loan records, consent notice for storing pay-linked debt.

## 14. Kill criteria

Stop and drop or rethink if: counsel says deductions from wages for loans need a signed agreement per employee that we cannot capture; or no tenant HR reports staff asking for advances; or DTC will keep using Excel for the EMI so the only gain is an approval record (then use the existing advance form with a limit check instead); or Additional Salary cannot be made to rebuild cleanly on cancel.

## Subtract pass

Removed: a CXO number, withdraw, a settings page, a child table for the schedule (derive it), any "accept lower amount" step, a competitor Darwinbox row. Nothing else removed.

## Assumptions

- `[ASSUMPTION]` Interest-free, one open loan, HR-only approver at DTC.
- `[ASSUMPTION]` Kano class Performance on competitor evidence alone.
- `[ASSUMPTION]` DTC will not run slips; EMI visibility via the report is enough.
- `[ASSUMPTION]` Annual salary = Salary Structure Assignment `base` x 12; DevOps flags base may be monthly or yearly (not checked).

---

## Founder decisions — 4 Dec 2026 (Surbhi, in chat)

Brief approved to go to design (her five answers taken as "build it").

1. **Approver: the owner** of the company — not HR, not the reports-to manager.
2. **Interest-free.**
3. **EMI both comes off the salary slip and shows on the Salary Components and Workings report.**
4. **"Annual salary" = monthly base × 12.**
5. **One open loan at a time.**

Still open (should-know): balance at exit; the rule for staff with no salary on file under a percentage limit; whether showing a percentage limit reveals pay. Counsel questions stand (⚠ COMPLIANCE).

**Change, 4 Dec 2026 (Surbhi):** "also make it a setting to choose who can approve the loan request." Decision 1 is now an organisation setting, not fixed to the owner. The owner stays the default choice.

**Design, 4 Dec 2026 (Surbhi):** "design is ok, just ensure that notifications are also added."

**First EMI, 4 Dec 2026 (Surbhi):** "first EMI from the month after approval." Settled — the salary of the month after the approval date.
