# 175 Loan one-click payout: security and privacy requirements

Date 11 Dec 2026. Author: security and privacy agent. Risk tier **1** (pay deductions, money records, who may change what).
Read in worktree `175-loan-one-click-payout` at HEAD `9c16620f1`: `01-product-brief.md` (all decision blocks), `01b-ux-design.md` (incl. "Design agreed" and §15), `01a`, `07` §1, `advance_loans.py` (whole HR-step, policy, payment and page code), `hr_api.py` L3085-3132, `advance_access.py` L101-130, `hrms/alvoraa_hr_core/access.py` L29-100, `hooks.py` (Employee Advance, Payment Entry, Company entries), `employee_advance_loans.js` (calls only). Slice 174 read in its own worktree at `6a87c65c2` (**not on dev**).
**I did not open prototype-v2/index.html.** The words and states come from `01b` §6 and §15, which describe it. **Not checked:** `home_api` (where Needs-you rows come from), any running site, and Custom DocPerm rows on DTC or Grace.

Labels: **proven** = read in code this session (file:line) · **run** = I ran something and read the output · **inferred** · **not checked** · `[ASSUMPTION]`.

---

## 1. Threat model in four lines

1. **Who wants it, cheapest way:** an HR user who wants a loan to *look* paid (or unpaid) can write Paid on through REST, Data Import or `frappe.client.set_value` instead of the dialog. An employee can make a Payment Entry appear by tapping Accept, if the system makes one under their session. A user with HR rights in company A can try a request or account from company B.
2. **Blast radius of one mistake:** one person's pay in the normal case. **It becomes every loan of a company** if the setting is wrong (a wrong paying account), or if adding the setting to `POLICY_FIELDS` switches the loan rules on for every company's plain advances (SEC-9).
3. **What this makes possible that was impossible before:** (a) an **employee's own tap** creates a salary deduction and maybe a Payment Entry, which today needs HR's rights (`create_deduction` runs "with HR's OWN rights", `advance_loans.py` L1105-1106, proven); (b) a click by HR, who **has no Payment Entry rights**, creates one (SEC-5); (c) a new, hand-typed money fact (Paid on and Paid by) that the employee is shown as the truth.
4. **How would we find out:** refusals go to the security log through `access.refuse` (`access.py` L96-98, proven). The ALV-391 fix makes that logger write (`access.py` L29-66, proven in code; **a written log line on any site: not checked**). Changes to the request are kept as Version rows through `_write` (L1053-1058, proven). A wrong Paid on is found only if the employee complains. The card line "If they are wrong, tell HR" (`01b` §6.5) is the only way we would hear about it. That is the detection gap, and I accept it for one record at a time.

## 2. Data inventory

| Item | Where | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| Paid on (date) | new field on Employee Advance | Confidential, pay | Tell the employee and HR when the money went out | Same as the request. **No purge job for Employee Advance exists that I found** (not searched beyond this module) | The borrower. HR Managers of the company. **Loan Approvers of the company too**: `readable_by` gives approvers the whole request (`advance_access.py` L108-110, proven). `01b` §9 says "no manager sees them". That is true for line managers but not for Loan Approvers. They already see the amount, so I accept it, and the spec must say so |
| Paid by (Cash / Bank transfer) | new field on Employee Advance | Confidential, pay | Same | Same | Same |
| Draft Payment Entry (draft-payment companies only) | stock Payment Entry | Confidential, pay | Accounts check and submit | Accounting record, kept as the books keep it | Accounts User and Accounts Manager (stock perms, see SEC-5). Party = employee, amount, account |
| Payout setting, paying account, mode of payment | new fields on Company | Company config, not personal | Choose how payout is recorded | While the company exists | HR Manager and System Manager read it. Only System Manager changes it (SEC-8) |
| Needs-you reminder rows | computed when the page is read (`[ASSUMPTION]`, `home_api` not read) | Confidential, pay (name and amount) | Prompt HR to return documents or to make a missed deduction | Not stored | HR Managers of that company only, never the borrower (PRIV-3) |

**No new personal data is collected.** Paid on and Paid by are new *facts* about an existing record. The loan purpose (the reason, which can be medical) must not travel into any new place (PRIV-2).

## 3. Access intent, including who must NOT see or do what

| Action | Allowed | Must NOT |
|---|---|---|
| Tick Documents received (now also starts the deduction, and maybe the draft) | HR Manager of the request's company who is not the borrower, through `_hr_checked` (L1039-1050, proven) | The borrower; HR of another company; a Loan Approver who is not HR; System Manager without HR Manager (`_hr_companies` checks the role first, `advance_access.py` L101-105, proven) |
| Accept (the trigger for advances and no-documents loans) | The borrower only, through `_locked` (L711-721, proven) | HR for the employee (stays as today) |
| Record payment, Change payment record | The same people as the tick. Only on the "HR records" route | Anyone, when a non-cancelled Payment Entry refers to the request; anyone, on an opening-balance row; the borrower |
| Change the payout setting, account or mode | System Manager or Administrator (the SEC-11 pattern, L1017-1036, proven) | HR Manager. HR reads it but cannot change it |
| Submit the draft Payment Entry | Whoever holds Accounts User or Accounts Manager (stock). Same person as the maker is allowed (A4, 11 Dec) | Our code. It never submits |
| See Paid on and Paid by | Borrower (own record only); HR and Loan Approvers of the company | Line managers, colleagues, CXO without HR Manager, Accounts users through the request (see Worry W2) |

## 4. Obligations engaged

| Obligation | What it means here | Source, date checked |
|---|---|---|
| DPDP Act s.8(5), reasonable security safeguards; Rule 6(1)(b) access control, (c) logs | Server-side refusal on every door; refusals logged | Baseline §2, re-read on a dpdpa.com mirror 6 Dec 2026 (under 90 days). The rest of the §2 table is **stale (24 Aug)**. I did not re-verify it, because nothing here rests on it |
| Wage deduction law (an advance deducted before the money is paid) | **I am not a lawyer and I have not checked this.** See Q1 | not checked |
| Counsel's retention answer of 24 Nov 2026 ("Retain 5 years from the end of the wage month", 5 years made a maximum by Surbhi, 25 Nov) | That answer was about signature photos and late-night pay. **Whether it covers loan payout records: not asked.** I do not apply it here | memory file `counsel-answers-nov24.md`, read 11 Dec |

## 5. Abuse cases

- **Curious colleague:** opens `/app/employee-advance/HR-ADV-…` or calls `get_advance_page`. The page reads only the caller's own Active Employee (`page` → `_employee_of`, L924-930, L880-883, proven). The list is filtered by `advance_query_conditions` (L113, proven). SEC-12 keeps it that way.
- **Over-scoped HR:** HR of company A records payment on a company B request, or picks company B's cash account. Answered by SEC-1 and SEC-6.
- **HR covering a shortfall:** writes Paid on for a loan never paid, so the card says "Paid" while EMIs come off. That cannot be prevented, only made visible: SEC-10 (who and when, old and new values) and the employee's card line.
- **Tamper via another door:** `frappe.client.set_value`, REST PUT or Data Import "update" on Paid on or Paid by. Answered by SEC-3.
- **Employee tap as an escalation:** Accept makes a deduction and maybe a Payment Entry under the employee's session. Answered by SEC-4 and SEC-5: nothing the caller sends reaches the amount, account, months or party.
- **Departing employee:** `check_borrower_active` already refuses the tick and the deduction for a leaver (L603-616, proven). For the accept path, `_employee_of` already requires Active (L882, proven). SEC-11 keeps both.
- **Double click or two HR users at once:** SEC-7.

---

## 6. Requirements

Each one says what must be true and how it is tested. "Desk" means the Employee Advance form; "the endpoint" means the whitelisted wrapper in `hr_api.py`.

### Security

**SEC-1. Every HR action in this slice goes through `_hr_checked`.** That covers the tick, the new Record payment and Change payment record, and any "make another draft". `_hr_checked` means: an HR Manager of the request's company, not the borrower, under the row lock. Anything else gets the existing NOT_FOUND or the "own request" refusal, and nothing changes.
*Test:* for each new or changed endpoint, call as (a) an HR Manager of another company, (b) the borrower who is also an HR Manager, (c) a Loan Approver without HR Manager, (d) a System Manager without HR Manager. Expect a refusal, and no change in the request, Additional Salary or Payment Entry counts. Then call as an HR Manager of the company and expect success.

**SEC-2. Opening-balance rows (slice 174, marker `alvoraa_opening`) never get a deduction, a Paid on or Paid by value, or a Payment Entry from this slice. This holds on every door.** Proven in 174's worktree: `_hr_checked` refuses an opening row (174 `advance_loans.py` L1153-1155), and `_refuse_if_closed` refuses money against one (174 L1400-1402). **But** 174's `_guard_opening` lets any save through that carries the `alvoraa_server_write` flag (174 L555, L563). That is the flag `_write` sets. So a new write path that skips `_hr_checked` would pass the opening guard. Any new write must go through `_hr_checked` (HR) or `_locked` plus `_open_for_answer` (the employee).
*Test, on the code after 174 is merged:* for an opening row, call the tick, Record payment and accept. Also insert a Payment Entry referencing it. Each is refused, and the security log line carries rule SEC-7 or SEC-4. Assert there is no Additional Salary or Payment Entry referencing the row. **This can only be tested after 174 lands on the branch.** Until then the analyst marks this AC blocked, not passed.

**SEC-3. Paid on and Paid by are server-owned, on every door.** Add both to `SERVER_FIELDS` (L79-81), so `guard_server_fields` (L572-580) and `_born_clean` (L518-521) refuse them. Give them `allow_on_submit=1` and `read_only=1`, like the other server-owned fields. If the Payment Entry link is stored on the request, it goes in `SERVER_FIELDS` too.
*Test:* on a submitted, in-scope request, as an HR Manager **and** as a System Manager: `frappe.client.set_value` on each field; a REST PUT; a Data Import "update existing" row; a REST insert of a new request with Paid on filled. Each is refused, and the stored value is unchanged. The test must first fail with the fields taken out of `SERVER_FIELDS` (break it, watch it fail, restore it).

**SEC-4. The employee's accept starts the deduction (and, in draft-payment companies, the draft) with no input from the caller.** `accept_my_advance(name)` keeps its one argument. The amount, EMI, months, component, first month, party and account come only from the stored request and the stored Company setting, re-read under the locks `_locked` and `_open_for_answer` already take (L711-748, proven). The elevated write is limited to creating these two documents for this request.
*Test:* call `accept_my_advance` with extra arguments (`amount`, `salary_month`, `paid_from`). Assert they are ignored and the rows match the stored request. As the borrower, call the Additional Salary and Payment Entry REST endpoints directly and expect a permission refusal. The test must show the employee user has no create right on either, so the only route is the accept.

**SEC-5. HR gets no accounts rights.** In draft-payment companies, the draft Payment Entry is inserted by our code as one document, docstatus 0, with `ignore_permissions` for that one insert only. It runs after SEC-1 or SEC-4 and gets one entry in the slice's `ignore_permissions` register. Our code never calls submit on a Payment Entry. No Custom DocPerm or role change gives HR Manager or Employee any right on Payment Entry, Account or GL Entry.
**Run:** in container `hrlocal-bench`, ERPNext at commit `4048fb7`, the stock `payment_entry.json` gives rights to **Accounts User and Accounts Manager only**. So HR Manager has none in stock. **Custom DocPerm on DTC and Grace: not checked.**
*Test:* after migrate, `frappe.has_permission("Payment Entry", "create", user=<HR Manager without Accounts roles>)` is False. The same is False for an Employee. The draft made by the tick has docstatus 0. Without the elevation, the HR user's insert is refused (so the test can fail).

**SEC-6. The paying account and mode of payment are checked twice: on the Company save and again at the click.** The account must belong to that company, must not be a group or disabled, and must be of type Cash or Bank. The mode of payment must be enabled. If either is empty or wrong, the click refuses in the words of `01b` §15, and nothing is saved. There is no fallback account: not the company's default cash account, and not the mode's default account.
*Test:* (a) a Company save with company B's account is refused. (b) Set a valid account, then change the account's company or disable it with `db_set`, then tick: refused, with no Documents received, no Additional Salary and no Payment Entry. (c) The draft's company and `paid_from` equal the request's company and the setting.

**SEC-7. One click or accept is all or nothing, and only one live deduction and one live Payment Entry can exist per request.**
- (a) HR tick: Documents received, the deduction and the draft (if any) are saved together, or none of them is.
- (b) Accept: the accept is always kept (D1). The deduction and draft are saved together or not at all, using one savepoint around both, and a failure leaves the Needs-you row.
- (c) The slip warning (ALV-625) is answered before anything is written.
- (d) Under the request row lock, refuse when a non-cancelled Payment Entry already refers to the request.
- (e) Nothing in the path commits part-way. `create_deduction` has no commit inside it (proven, L1104-1190). Any new code must not add one.

Inferred: two HR users at once are already stopped by Frappe's modified-timestamp check when `_write` saves. A loan deduction row carries no `ref_docname` (only the advance branch sets it, L1180, proven). So the ALV-626 duplicate check does not cover loans, and the row lock plus the timestamp check are the only guard.
*Test:*
- Force the Payment Entry insert to throw after the deduction is made. Assert no Additional Salary, `alvoraa_docs_received` = 0, no Payment Entry.
- Force the deduction to fail on the accept path. Assert the accept is kept, with no Additional Salary and no Payment Entry.
- Run two real DB connections ticking the same loan. Assert exactly one Additional Salary and at most one Payment Entry.
- Run the tick twice in a row. The second gets "already marked as received".

**SEC-8. Only a System Manager or Administrator changes the payout setting, the account or the mode, on every door.** This is the same check as `guard_company_settings` (L1017-1036), with the same `access.refuse` and rule SEC-11.
*Test:* as an HR Manager, change each of the three through the Desk save, REST and Data Import. Each is refused and logged. As a System Manager, the change is accepted.

**SEC-9. Adding the setting must not switch the loan rules on for every company.** `policy_set` (L298-299) counts every field in `POLICY_FIELDS`, and `in_scope` (L310-314) then applies the loan rules to all of that company's advances. A default value such as "HR records the paid date" would quietly bring every plain travel advance under the rules. The new fields must be guarded by SEC-8, but must not count in `policy_set` (the way `P_ACCEPT_DAYS` is left out today).
*Test:* a company with no policy and the new setting at its default. A plain Employee Advance with no Kind is still out of scope: `in_scope` is False, `validate_advance` returns early, and a stock Payment Entry against it is not refused.

**SEC-10. Who recorded payment, and when, can be rebuilt a year later.**
- Record payment and Change payment record save through `_write`, so a Version row holds the user, the time and the old and new Paid on and Paid by.
- The accept-triggered deduction and draft carry a comment on the request: "made when <employee> accepted". The owner of those rows will be the employee's login, and without the comment it would look like the employee made them.
- In draft mode, Paid on is read only from a **submitted** Payment Entry that references the request. A cancelled one puts the card back to Waiting.

*Test:*
- Record, then change. Assert two Version rows with the HR user and both values. Use `ignore_version=False`: no Version rows are written in tests otherwise (memory: `frappe-no-version-rows-in-tests`).
- After an accept-triggered deduction, assert the comment exists.
- Cancel the submitted Payment Entry, then assert the employee page shows Waiting.

**SEC-11. A setting change mid-loan changes nothing already started.**
- A request's route is decided by its own facts, not by today's setting.
- No draft is ever made except in the same click or accept that starts the deduction.
- Record payment is refused while a non-cancelled Payment Entry refers to the request.
- If the draft was deleted, HR may record payment by hand (the default until the user decides `01b` §15 "make another").
- The leaver checks stay.

`01b` §15 marks "applies from now on" as `[ASSUMPTION]`. This is the fail-closed reading of it.
*Test:*
- Tick in HR-record mode, switch the company to draft mode. Record payment still works, and no Payment Entry appears.
- Tick in draft mode, switch to HR-record mode. Record payment is refused while the draft lives.
- Delete the draft. Record payment is now allowed.

**SEC-12. The new endpoint follows the existing pattern.** Record payment is POST-only, with the same `_limited` rate limit as `set_advance_documents` (`hr_api.py` L3119-3123, proven), and a whitelisted wrapper that calls one function in `advance_loans.py`. Every refusal that is about permission or integrity goes through `access.refuse` with a rule id. Plain validation messages (a date in the future, Paid by missing) use `frappe.throw`.
*Test:* a GET is refused. One refusal test asserts a real line reaches the `security` logger, not a patched `log_refusal`. ALV-391 says patched tests never caught a silent logger.

### Privacy

**PRIV-1. The employee sees only their own status, and only the words they need.** `page()` stays tied to the caller's own Active Employee. It adds Paid on, Paid by and a "waiting for accounts" flag. It does not add the Payment Entry name, the paying account or the mode-of-payment account.
*Test:* as the borrower, the page JSON holds Paid on and Paid by and none of the Payment Entry name, account or mode keys. As a colleague with the request name, Desk and REST reads are refused (existing `advance_has_permission`, hooks L786).

**PRIV-2. The loan purpose never leaves the request.** The draft Payment Entry remark, the Additional Salary, any comment, the Needs-you row and any notice carry the request number, the employee's name or ID and the amount at most. They never carry `purpose`, the decision note or the not-accepted note.
*Test:* make a request with a purpose of "SAMPLE-PURPOSE-XYZ", run the tick in draft mode, and assert the string appears on no Payment Entry, Additional Salary, Comment or Home payload.

**PRIV-3. Reminders name a person and an amount only to HR Managers of that company.**
- Needs-you rows are built for the viewer's `_hr_companies` at read time, excluding the viewer's own requests and opening rows.
- Any bell or email added for them uses fixed text with no amount, name or reason, the rule `_notice` already follows (L853-859, proven).
- A multi-company HR person sees only rows of companies they hold HR Manager for.

*Test:*
- HR of A and HR of B, each with one fully repaid loan: each sees only their own company's row.
- The borrower who is HR does not see their own row.
- A Loan Approver and the employee get no row.
- Assert no Notification Log subject contains a rupee figure or a name.

**PRIV-4. Paid on and Paid by add no new visibility.** They show only where the request already shows: the borrower, HR of the company, and Loan Approvers of the company (see §2). They do not go into any report, list column, export or notification.
*Test:* the fields have `in_list_view=0` and `in_standard_filter=0`. A grep of the diff shows no report or query that adds them.

---

## 7. Questions

**Must know (the analyst may write the spec; these block release, not the spec):**

**Q1. For counsel, owner Surbhi: may an advance be deducted from salary before the money is paid, and before HR has recorded paying it?**
- *Context:* A1 (11 Dec) says the deduction does not wait for payment. The brief itself said this needs counsel "only if A1 is keep as today" (`01-product-brief.md` §10), and that is what was chosen.
- *Why it is sharper for an advance:* an advance comes off **this** month's salary (ALV-644). If HR pays late, a whole month's advance can leave the slip before the money reaches the person. D3 (no "payment not recorded" reminder) leaves nothing to catch it.
- *What it blocks:* release to DTC.
- *Fail-closed default until counsel answers:* keep D3's own trigger. Track how many cards stay Waiting for 3 or more days, starting on day one. I would not build more without the answer.

**Should know:**

**Q2. Accounts-only users and the request.** Can a user with Accounts User but no HR Manager open the linked Employee Advance from the draft, and so read the purpose? `advance_query_conditions` filters lists. The doc-level hook `advance_has_permission` (hooks L786) **was not read**. My default: they must not, and PRIV-2 keeps the purpose off the Payment Entry either way. Owner: engineer, as an impact-analysis check.

**Q3. "Make another draft" after accounts delete one.** This is a proposal in `01b` §15, not agreed. Until the user decides, SEC-11's default applies: no second draft, and HR records payment by hand.

**Nice to know:** whether the security log is kept a year on each site (DPDP Rule 6(1)(e)). **Not checked;** owner DevOps.

## 8. Worries (cannot yet write as actor, state, path, data)

- **W1.** Stock hrms or ERPNext validation may cap a Payment Entry reference at the advance's outstanding amount. If it does not, accounts could raise the draft amount before submitting. Not checked. The engineer reads `employee_advance` and `payment_entry` validation in the impact analysis.
- **W2.** Q2 above.
- **W3.** Lesson 5 (the REPEATABLE READ snapshot): `_hr_checked` reads with `frappe.db.exists` before it takes the `FOR UPDATE` lock (L1043-1045). So `get_doc` may read an old snapshot. I infer the save-time timestamp check still stops a second write. SEC-7's two-connection test settles it.

## 9. Residual risk

| Risk | Kind | Accepted by, date |
|---|---|---|
| HR can write a false Paid on. The record shows who did it, but nothing stops it | Intentional trade-off (the "HR records" route is the user's choice) | Surbhi, 11 Dec 2026 ("yes, go with the lighter version") |
| The same person may make and submit the payment | Intentional trade-off | Surbhi, 11 Dec 2026 (A4) |
| A deduction can run before the money is paid | **Open until Q1 is answered**: not accepted on legal grounds | Unowned. Needs Surbhi with counsel |
| Loan Approvers see Paid on and Paid by | Acceptable simplification (they see the request already) | Mine, 11 Dec 2026. Reversible. The user may overrule |
| SEC-2 cannot be tested until 174 lands | Temporary debt, removed by merging 174 first | Needs the user's sequencing call |

`new-frappe-app-checklist.md` does not apply: no app is installed.

## 10. Subtract pass

Removed from my draft:
- a stored "route at trigger" field (SEC-11 now reads the facts instead);
- a Payment Entry `on_submit` hook to copy Paid on (reading the submitted Payment Entry is enough);
- a separate requirement on the PE remark wording (folded into PRIV-2);
- a rate-limit requirement for accept (it already has one, `hr_api.py` L3105-3107);
- a retention requirement (no new data class; the open point is in §4).

Kept: 12 SEC and 4 PRIV, each tied to a door or a path named above.

## Decisions (11 Dec 2026, the user: "go with your recommendations", given in advance for this file)
- Order: slice 174 lands before slice 175; 175's branch is rebased onto 174 before build/test so SEC-2 can be tested.
- Loan Approvers of the company may see Paid on / Paid by (they already read the whole request); line managers do not.
- Q1 (counsel): may an advance come off this month's salary before the money is paid? Stays OPEN — blocks release to DTC, not the spec or build.
