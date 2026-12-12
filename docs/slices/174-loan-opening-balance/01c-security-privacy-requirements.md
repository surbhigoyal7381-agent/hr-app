# 174 · Security and privacy requirements: old loans and advances

**Mode:** requirements · **Date:** 11 Dec 2026 · **Risk tier: 1** (money, personal data about debt, writes for about 495 people, a two-person control).
**Author:** hrms-security-privacy-engineer. **I wrote these requirements, so at `06` I must not be the only reviewer of three choices that are mine, not the brief's or the design's:** the confirmer is a Loan Approver (SEC-4), a System Manager alone cannot import (SEC-1), and the batch total is hidden on the confirm screen until the typed total matches (SEC-4). Someone else should check those three at review (lesson 6).

**What I read (proven, this session):** worktree `174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `d479d2c91`. `01-product-brief.md` incl. Decisions; `01b-ux-design.md` incl. "Design agreed"; `prototype-v2/index.html` (the confirm screen, lines 217-223); `07-devops-inputs.md` §1-2; `advance_loans.py` (lines 1-120, 286-660, 830-1355); `advance_access.py` (lines 1-202); `hrms/.../access.py` (`log_refusal`, `refuse`, `permitted_companies`); `hooks.py` (doc_events for Employee Advance and Additional Salary; `has_permission` map); `salary_components_and_workings.json` and `.py`; `hrms/.../additional_salary.json` permissions; `employee_documents.py` `file_has_permission`; `expense_evidence.py` `file_query_conditions`; `alvoraa_leader_view_settings.py` `min_group_size`; slice 095's `01c` §2-3; memory notes on counsel (31 Oct, 24 Nov) and retention (18 Sep, 21 Nov update).
**Not checked:** DTC's live data, roles and User Permissions (no bench or server commands in this run); the installed Frappe source (not in this worktree), so every claim about Frappe's own File and report-export checks below is **inferred** and carries a test; whether ALV-391 (security log writes nothing) is fixed on dev.

---

## 0 · Bad news first

1. **The agreed confirm screen shows the batch total right above the box where the second person must type it** (`prototype-v2/index.html` line 219, proven). The second person can copy it. Then the "typed total" check is a rubber stamp, and it is the one guard on money for 495 people. **Needs your decision (D-A):** hide the total until the typed figure matches.
2. **Decision Q2 lets a System Manager run the import. In this code a System Manager is the CXO** (`access.py` line 241: "System Manager (treated as CXO for now)", proven). The import shows every name and balance, so "the CXO sees totals only" would be false the first time the CXO imports. **Needs your decision (D-B).**
3. **"Finance" has no read on Employee Advance today.** `advance_access.ROWS` gives rows to Employee, Employee Self Service, Loan Approver, HR Manager only (proven, lines 63-70). Making an accounts role the confirmer would hand that role 412 people's balances, a new reader. **Needs your decision (D-C);** my default is the Loan Approver, who already reads these.
4. **Draft rows are not inert today.** `open_loans` counts a waiting (docstatus 0) loan as open (line 391-405, proven), `page()` lists every row of the employee including drafts (line 945, proven), and a Loan Approver holds `submit` on Employee Advance (`ROWS`, proven). Without SEC-3, the import would block employees' new loans, show balances before confirm, and let one Loan Approver submit a row from Desk without the second person.
5. **"CXO sees totals only" is a default, not a barrier.** Stock Additional Salary gives System Manager, HR Manager **and HR User** read and report on every row (`additional_salary.json`, proven in code; live Custom DocPerm rows not checked). The Loan EMI rows this slice creates are readable there, per person. This is the same exposure family as **ALV-647**. This slice does not widen it in kind, but it adds about 412 rows to it. See §9.

---

## 1 · Threat model in four lines

1. **Who wants it, cheapest way:** an HR Manager or payroll clerk who can type one balance low (their own, or a friend's) or leave a loan off the file; a single Loan Approver who submits a draft from Desk; a colleague or line manager who wants to know who is in debt; an HR User reading pay surfaces they already have.
2. **Blast radius:** one wrong file reaches every running loan in a company (about 495 people at DTC) and goes straight into salary deductions. Cross-company if a row's company is not checked. Top of scale for money in this product.
3. **What becomes possible:** a person's debt is stored and shown with the system's authority; a bulk write bypasses the 095 "ask" rules; a new list of who owes what; scans of signed sheets on the server.
4. **How we would find out:** payroll's slip check (`check_slip_matches_report`, line 1248, proven) catches slip-versus-deduction gaps but **not a wrong balance**. A wrong balance is found when the employee complains. So the prevention (two people, typed total) and the record (who imported, who confirmed) carry the weight.

---

## 2 · Data inventory

Sensitivity classes use the feature map's A1 words. A1 is not built, so each class is enforced by hand here, as in 095.

| Item | Class | Purpose | Who may see it | Retention (default until counsel) |
|---|---|---|---|---|
| Opening balance, monthly amount, months paid, months left, original amount, kind, start date | **sensitive (debt, pay deduction)** | show the debt; drive the deduction and the one-loan rule | employee (own), Loan Approver and HR Manager (their companies) | as the 095 request: wage-record period, counsel C-5 (095). Not purged in this slice |
| Opening marker, batch id, imported by/on, confirmed by/on, plain deductions removed | internal (audit) | prove who did what | Loan Approver, HR Manager (their companies) | as the row |
| Signed sheet held (Yes/No) | sensitive (about the debt's proof) | a record for a dispute; Q5 | Loan Approver, HR Manager. **Not on the employee's page** (D2) | as the row |
| Scan of the signed sheet | **sensitive; carries a signature** | proof in a dispute | Loan Approver, HR Manager (their companies) | as the row. Counsel question C-2 below. Paper original kept by HR (counsel 24 Nov, answer 3, for signed register pages; applies here by analogy only, **inference**) |
| Uploaded file (all rows, IDs and amounts) | sensitive | one check run | the importer, in the request | **not kept**: parsed in the request, never saved as a File (SEC-8) |
| Refused-rows download | sensitive | fix the file | the importer | **not kept** on the server; each download logged (SEC-8, SEC-11) |
| Template download | **no personal data** (blank) | fill the file | HR Manager | n/a |
| New Additional Salary rows (Loan EMI / Advance Recovery) | pay | the slip deduction | as Additional Salary today: HR User, HR Manager, System Manager (stock, proven in code) | payroll records (5 years, counsel 21 Nov) |
| CXO totals per company and kind | aggregate | "visible to management" | System Manager without HR Manager / Loan Approver | not stored |
| Bank data, interest, repayment history, reasons for the old loan | **not collected** | none | nobody | none |

---

## 3 · Who must NOT see what

"Their companies" = `aa._hr_companies` for HR Manager and `aa._approver_companies` for Loan Approver (proven, `advance_access.py` lines 75-106). Company is read from the Employee, never from the file or the browser.

| Actor | Sees | Must NOT see |
|---|---|---|
| **Employee** | Own old loan or advance on "Request an advance or a loan": figures, start date, "brought in from earlier records on <date>" | Anyone else's row or that it exists; whether HR holds their signed sheet (D2); who imported or confirmed; the batch; draft rows before confirm |
| **Colleague / peer** | Nothing | Everything, on every door: portal, `/api/resource/Employee Advance`, Desk list, report, **File list of scans**, notices |
| **Line manager** (no Loan Approver, no HR Manager) | Nothing. No menu entry | The owed list, any row, any scan, any count |
| **HR User** (store HR) | Nothing new from this slice | The import page, the confirm page, the owed list, the scans. (Today's Additional Salary read is stock and pre-existing: §9, ALV-647) |
| **HR Manager** | Import page; owed list with names for their companies | Other companies' rows; confirming a batch they sent or one holding their own row |
| **Loan Approver** | Owed list with names for their companies; confirm page | Other companies; draft rows as submittable (SEC-3); confirming a batch they sent or one holding their own row |
| **CXO (System Manager without HR Manager / Loan Approver)** | Totals per company and kind, each figure covering at least `min_group_size()` people | Names, per-person amounts, a figure derivable by subtraction, ranking. **Residual:** stock Additional Salary read (§0 item 5) |
| **Accounts Manager / Accounts User** | Nothing new (no row on Employee Advance, proven) | Rows, list, scans. Changes only if you choose D-C option 2 |
| **Leaver with a live login** (lesson 3) | Nothing new; `_employee_of` filters `status: Active` (line 880, proven) | The import refuses them as a row (design) |
| **Guest** | Nothing | Every new endpoint refuses |

---

## 4 · Abuse cases

| # | Case | Stopped by |
|---|---|---|
| A-1 | **Import by the wrong role:** HR User, Loan Approver, line manager or employee calls the check or import method directly | SEC-1 |
| A-2 | **Back-door import:** an HR Manager uses stock Data Import or REST to create rows with the opening marker set, skipping the page's checks; or an employee sets the marker in a portal or REST insert to create a "half-paid" loan | SEC-2 |
| A-3 | **Self-confirm:** the importer confirms their own batch; or an HR Manager imports a low balance for themselves or a friend and a colleague who trusts them confirms by copying the total on screen | SEC-1 (own row), SEC-4 (different person, typed total, total hidden) |
| A-4 | **One-person shortcut:** a Loan Approver opens a draft opening row in Desk and presses Submit; or an HR Manager edits a draft amount after the checks passed | SEC-3 |
| A-5 | **Tampered file:** names in the file that differ from the ID; formula cells (`=HYPERLINK(...)`); negative or fractional amounts; a 50 MB or 100,000-row file; extra columns; a file that is not the template | SEC-8 |
| A-6 | **Total mismatch:** the batch total is right but rows are wrong in ways that cancel out (one too high, one too low) | **Not prevented.** Row checks (balance = monthly × months left) catch most; the rest is residual R-2 and the employee's challenge route |
| A-7 | **Cross-company rows:** an HR Manager of company A imports company B's people; a Loan Approver of A confirms a batch with B's rows | SEC-1, SEC-4, SEC-5 (company re-read at confirm) |
| A-8 | **Double deduction:** the plain deduction stays and the opening EMI starts; the same file confirmed twice; a person imported in two batches | SEC-6, SEC-5 |
| A-9 | **Money paid out against an opening row** through the Payment button, a Payment Entry or a Journal Entry | SEC-7 |
| A-10 | **Scan exposure:** a scan saved public; an employee lists File rows and sees "signed-balance-Ravi.pdf" attached to an Employee Advance; a big or disguised file | SEC-9 |
| A-11 | **CXO re-identification:** a company with 2 advances shown as its own cell; grand total minus visible cells reveals a hidden one | PRIV-2 |
| A-12 | **Line manager reach:** a manager types the owed list's address or calls its method | SEC-10 |
| A-13 | **Download leakage:** the refused-rows file saved as a File (guessable URL); the owed list exported or printed from the report toolbar; the template pre-filled with every employee | SEC-8, SEC-10, PRIV-1 |
| A-14 | **Quiet correction:** after go-live one HR Manager edits a live balance down | SEC-12 |
| A-15 | **HR User via pay surfaces** (ALV-647): reading the new EMIs in the Salary Components and Workings report or the Additional Salary list | Not widened by this slice (SEC-10 test); pre-existing exposure is §9 |

---

## 5 · Obligations engaged

| Obligation | What it asks here | Source, date checked |
|---|---|---|
| **DPDP Act 2023 s.8(3)**: "the Data Fiduciary processing such personal data shall ensure its completeness, accuracy and consistency" when the data is used to make a decision affecting the person | The opening balance decides a deduction. Accuracy controls: SEC-4, SEC-5, PRIV-5 | dpdpa.com (a mirror, not the gazette), read **11 Dec 2026** |
| **DPDP s.8(5) and Rule 6(1)(b),(c),(e)**: access control, "visibility on the accessing of such personal data, through appropriate logs", logs kept one year | SEC-10, SEC-11 | baseline §2, re-read **6 Dec 2026** (within 90 days). Phase-in of ss.3-17 about **13 May 2027** (baseline, re-checked 23 Nov 2026) |
| **Code on Wages 2019, in force 21 Nov 2025** (all four labour codes; some provisions phased) | s.18(2) permits deductions for recovery of advances and loans; **s.18(3) caps total deductions at 50% of wages in a wage period**; ss.23-24 leave advance and loan conditions to rules. **I am not a lawyer:** whether pre-Alvora advances may be recovered monthly without fresh written consent, and whether the 50% cap must be checked by us, are counsel questions C-1, C-3 | PIB/LiveLaw and bare-act text via web search, **11 Dec 2026**. Rules under ss.23-24 not read |
| **Counsel, 31 Oct 2026**: "log every export in an audit trail"; mask sensitive IDs by default | Refused-rows download logged (SEC-8, SEC-11). No statutory ID is in the template | memory note, read 11 Dec 2026. Given for the joiner form; applied here by analogy (**inference**) |
| **Counsel, 21 Nov 2026**: wage records kept at least 5 years from the last entry; Surbhi 25 Nov: 5 years is a maximum for signature photos | Retention of the new deduction rows and, by analogy, the scan (C-2) | memory notes, read 11 Dec 2026 |
| **CERT-In Directions 2022** | No new duty. A leak of the owed list is a reportable incident under the existing runbook | baseline §3, not re-read today |

---

## 6 · Requirements

Every requirement names its test. "Two companies" means the test site has companies A and B, as in 095 §8.

### Security

**SEC-1 · Only an HR Manager of every company in the file can check or import it, never for their own row.**
The server decides, in the method, not the menu. The caller must hold HR Manager and every row's employee company must be in `aa._hr_companies(caller)`. A row whose employee is the caller is refused: "Another HR Manager must bring in your own loan." System Manager without HR Manager is refused `[default until you decide D-B]`. Refusals go through `access.refuse` (logged).
*Test:* call the check and import methods as HR User, Loan Approver, line manager, employee, Guest and System Manager-only → each refused, no row written. HR Manager of A with a file holding a B employee → that row refused. HR Manager with a row for themselves → that row refused.

**SEC-2 · The opening marker and batch fields are written by the import method only; no field value opens a bypass.**
The marker, batch id, importer, confirmer and the removed-deduction list join the server-only fields (the `SERVER_FIELDS` pattern, line 78, and `_born_clean`'s "Leave them empty" refusal, line 521). The bypass of 095's ask rules (`check_ask`, `check_reason`, limit, posting-date reset) is keyed off an in-request flag that only the import method sets, after SEC-1. **The engineer lists, by function name, every 095 rule the import skips and why** (DevOps red flag, brief §8).
*Test:* as an employee, `send_request` and REST insert with the marker set → refused. As HR Manager, stock Data Import and REST insert of an Employee Advance with the marker set → refused. A normal 095 request after this change still runs every rule (run `test_advance_*_095`).

**SEC-3 · A draft batch is inert.**
Until confirm, an opening row: is not on the employee's page; is not counted by `open_loans` or `counted_advances`; is not in the owed list; cannot be submitted by any door except the confirm method (a Desk or REST submit by a Loan Approver is refused and logged); cannot be edited by any door (to fix, delete the draft and upload again). "Delete this draft" is the HR Manager's, for drafts only, through one method that passes `refuse_delete` for opening drafts only.
*Test:* with a draft batch for E1: E1's `page()` has no opening row; E1 can still ask for a loan; the owed list does not show it; a Loan Approver's `doc.submit()` → refused; HR Manager changes `advance_amount` → refused; delete draft as HR Manager → rows gone and E1's plain deduction untouched; delete as Loan Approver → refused; delete of a confirmed row → refused.

**SEC-4 · A second, different person confirms by typing the total, and the screen does not give it away.**
The confirmer must hold Loan Approver for every company in the batch `[default until you decide D-C]`, must not be the importer, and must not be the employee of any row in it. The server re-sums the stored rows under a lock and compares to the typed figure; a mismatch confirms nothing, and the reply says the difference only (as designed). **The confirm screen shows count, monthly total and first month, but not the batch total, until a typed figure matches** `[needs D-A; it changes the agreed prototype]`.
*Test:* importer confirms → refused. Loan Approver of A only, batch with a B row → refused. Confirmer whose own row is in the batch → refused. Wrong total → zero rows live, zero deductions removed. The confirm screen's server payload before a match contains no batch total (assert the keys).

**SEC-5 · Confirm re-checks every row, then does everything in one transaction or nothing.**
At confirm, under row locks: employee still Active; company unchanged and in scope; no live 095 loan or other opening row for that employee; each listed plain deduction still exists and is in no submitted slip. Then rows go live, deductions are created from the chosen month, listed plain deductions are removed, with **no commit inside the loop** (OPS-10). Any failure rolls back all of it.
*Test:* make row 300 fail on purpose (mark that employee Left after import) → zero rows live, zero deductions created, zero plain deductions removed. Confirm the same batch twice → the second is refused.

**SEC-6 · Nobody is deducted twice.**
After confirm, each employee has at most one live recurring Loan EMI row covering any month. A plain deduction already taken in a submitted slip refuses its row (D5, as designed). A live plain Loan EMI or Advance Recovery row for an employee in the batch that is **not** on the removal list refuses confirm. The removed row's name is stored on the opening row.
*Test:* employee with a plain Loan EMI row and an opening row → after confirm, `loan_amount(employee, month)` equals the opening EMI once. Same employee with a plain row left off the list → confirm refused. Plain row used in a submitted slip → that file row refused at check.

**SEC-7 · No money moves against an opening row.**
The Payment button wrapper, Payment Entry `validate` and Journal Entry `validate` (`refuse_payment_before_accept`, line 1316, and `get_payment_entry_for_employee`, line 1306, proven) refuse an opening row, logged through `access.refuse`.
*Test:* as HR Manager and as System Manager, make a Payment Entry and a Journal Entry referencing an opening row → refused; the Payment button → refused.

**SEC-8 · The file is checked on the server, not kept, and the download is not stored.**
The upload is parsed in the request and never saved as a File. At most 2 MB and 1,000 rows (OPS-9, OPS-11); only the template's nine columns; every value re-checked on the server (whole rupees, above 0, whole months); the Employee is found by ID only, and names shown come from Alvora, never from the file. A file that is not the template is refused whole. The refused-rows download is built in the response, never saved; it is HR Manager only (SEC-1 rule); cells starting with `=`, `+`, `-` or `@` are written as text; the response is `no-store`; each download is logged (SEC-11).
*Test:* upload 2.1 MB and 1,001 rows → refused. A row with `-500`, `500.5` or `=1+1` → refused with a reason. A file whose name column says "Ravi" against Sunita's ID → the screen shows Sunita. After check and after download, `File` count unchanged. The download's cell `=HYPERLINK(...)` arrives as text. One Access Log row (or the chosen record) per download.

**SEC-9 · The scan is private, checked by content, and scoped like its request.**
The server sets `is_private = 1` whatever the client sends; allows PDF, JPG, PNG by content, not by name; refuses over 2 MB (OPS-7); names the stored file itself (no person's name in the file name). File rows attached to Employee Advance are listed only for people who may read that request: add Employee Advance to `file_query_conditions` (today it covers only Attendance Request and Expense Claim, `expense_evidence.py` lines 796-816, proven), using `advance_query_conditions`.
*Test:* upload with `is_private=0` → stored private. A `.pdf` that is really HTML → refused. 3 MB → refused. Employee B lists `File` filtered on Employee Advance → zero rows. B fetches the scan URL → refused (**inferred** from Frappe's private-file check, which I could not read; the test proves it). Loan Approver of A and HR Manager of A → can open it; of B → cannot.

**SEC-10 · One server-side reader for the owed list, with names only for Loan Approver and HR Manager of their companies.**
One whitelisted method, scoped by `advance_query_conditions` (proven: it returns `1=0` for anyone not entitled). No `ignore_permissions` that widens past that. Paged on the server (15-20 a page), sorted by name only, no cache (OPS-6). Not added to the Salary Components and Workings report or any surface HR User can open (ALV-647). No export, print or Prepared Report: if it is a Desk report, its export endpoint is refused for every role.
*Test:* as HR User, line manager, employee, Accounts Manager, System Manager-only → no names (System Manager-only gets the PRIV-2 view, nothing else). HR Manager of A → only A's people. Loan Approver of B → only B's. The report's export call → refused for HR Manager and Loan Approver. HR User's Salary Components and Workings output for a month is identical before and after a confirm, apart from the existing deduction lines (assert no new column or field).

**SEC-11 · Every step can be rebuilt a year later, from a record that is actually written.**
Each live opening row stores importer, imported on, confirmer, confirmed on, batch, first deduction month and the removed plain deduction names; confirm makes a Version row. A wrong-total attempt and each refused-rows download leave a database record (Frappe's Access Log or a Comment, the engineer's choice). **Not `security.log` alone:** ALV-391 says it was 0 bytes on every site, and I have not checked the fix.
*Test:* after confirm, read these fields and the Version row for one employee. After a wrong-total attempt and a download, read the records back (by query, not by log file).

**SEC-12 · A live opening balance cannot be changed by one person.**
After confirm, balance, monthly amount, months and kind are fixed on every door (the `FACT_FIELDS` guard, line 82). A wrong row is fixed by cancelling it and its deduction, then a one-row batch, which needs a second person again.
*Test:* HR Manager and Loan Approver change the monthly amount of a live opening row in Desk and over REST → refused.

### Privacy

**PRIV-1 · Collect only what the inventory lists; keep no copies.**
The template is blank: no employee IDs or names pre-filled. Nine columns, as designed. No reason, bank data, interest or history. No new table, cache or export copy of the rows.
*Test:* download the template → it holds no Employee ID or name present in the site. After a full import and confirm, no new DocType and no File row besides scans.

**PRIV-2 · The CXO sees totals that cannot be turned back into a person.**
Only for System Manager without HR Manager or Loan Approver. Every figure shown (amount and count, per company, per kind, and the grand total) covers at least `min_group_size()` people (the Leader View setting, fails closed to 10, proven). A smaller cell is joined to the next smallest; and no hidden cell may equal the grand total minus the visible cells. No names, no per-person amount, no ordering by amount. **Plainly: this is a default, not a barrier.** A System Manager can read Additional Salary per person and can give themselves any role (§9).
*Test:* company A with 30 loans and 2 advances → the 2 advances are not shown on their own, and A's total minus A's loans is not a shown number below the minimum. Set the minimum to 0 in the database → behaves as 10.

**PRIV-3 · The employee sees their own figures and nothing about the batch or the paperwork.**
The page payload for an opening row carries the figures, the start date and the date it was brought in, and **not** the signed-sheet answer, the scan, the importer, the confirmer or the batch (D2). No bell notice or email is sent at go-live (design §10 "Not in this slice"). **Known gap:** over REST an employee can read every field of their own Employee Advance, including the signed-sheet answer. It is their own data, so I accept it rather than add a permission level (memory: permlevels reset silently). Say so if you disagree.
*Test:* `page()` for E1 after confirm → the opening row's keys contain no signed-sheet, scan, importer, confirmer or batch key. Notification Log and Email Queue have no new row for E1 after confirm.

**PRIV-4 · Notice and retention are answered before switch-on; no purge is built.**
Switch-on checklist for each tenant (not code): the tenant's privacy notice covers "loans and advances brought in from earlier records, and a scan of any signed balance sheet"; counsel's answers C-1 to C-3; retention for the scan written down. Rows and scans follow the 095 request's retention (C-5 of 095, still open).
*Test (now):* none. The spec carries each answer as a value or a ticket, not as silence.

**PRIV-5 · Accuracy: the employee can see the source and challenge it; the signed sheet is recorded, never blocking, until counsel answers Q5.**
The employee's card says where the figure came from and how to challenge it (design 4.3, "tell an HR Manager. You cannot change them yourself."). "Signed sheet held" Yes/No and the optional scan are stored and **block nothing** (Decision Q5). If counsel says signing must block, Send and Confirm change then; nothing is built ahead for it.
*Test:* a row with "No" passes check and confirm. The card text is present on the employee's page.

---

## 7 · ⚠ COMPLIANCE Q5 stays open (for counsel, through you)

**Q5 · Must the employee sign the opening balance before any deduction starts?** Blocks: switch-on at DTC, not the build. Until answered: record Yes/No and the scan, block nothing (your decision, 11 Dec 2026). **I am not a lawyer.**

Questions for counsel, each with what it blocks:

| # | Question | Blocks |
|---|---|---|
| C-1 | Under the Code on Wages 2019 ss.18, 23, 24 and their rules: may an advance or loan given **before** Alvora be recovered in monthly parts from salary on the strength of the old books, or does each need a fresh written consent from the employee? (This is Q5 in sharper form.) | Whether "signed sheet held: No" may go live |
| C-2 | How long may we keep the scan of a signed balance sheet, and must HR keep the paper original (as for register pages, 24 Nov answer 3)? | PRIV-4 retention value |
| C-3 | Does s.18(3)'s 50% cap on total deductions oblige the employer's payroll system to check it, or is it the employer's duty outside the system? The opening EMI adds to other deductions. | Whether a cap check is a requirement (I add none now) |

---

## 8 · What must exist for each control to be observable

Lesson 1: a rule can pass its tests and never fire on real data. On a one-company site most of these prove nothing.

- **SEC-1, SEC-4, SEC-5, SEC-10:** two companies; an HR Manager limited to A by Company User Permission; a Loan Approver for A only and one for B only; an HR User; a line manager (Employee + Leave Approver only); a System Manager with no other role; an Accounts Manager.
- **SEC-6:** employees with a plain Loan EMI row in each state: draft, submitted not yet on a slip, already on a submitted slip.
- **SEC-5 leaver case:** an employee marked Left between import and confirm.
- **SEC-2 regression and SEC-3:** an employee with a running 095 loan, and one with none.
- **PRIV-2:** a company with fewer than `min_group_size()` advances.
- **DTC rehearsal (OPS-3):** I could not check DTC's roles, User Permissions, how many Loan Approvers it has, or whether any HR Manager there also has an employee loan. The rehearsal must print those counts first.

---

## 9 · Worries (not findings: I cannot yet write the full "this actor sees this data" sentence from what I read)

1. **HR User and System Manager read Loan EMI rows per person through stock Additional Salary** (`additional_salary.json`: read and report for both, proven in code). Live Custom DocPerm rows on DTC not checked. Same family as ALV-647. Not widened in kind here, but about 412 more rows. Recommend it stays with ALV-647, not this slice.
2. **Branch-scoped HR.** Advance scope is by company only (`_hr_companies`). If DTC gives a store's HR person the HR Manager role with a Branch User Permission, they would read every store's balances. Not checked on DTC (lesson 2).
3. **Deleted drafts.** Frappe keeps deleted documents in Deleted Document, readable by System Manager (inference; I did not read that DocType here). A deleted draft batch leaves its rows there.
4. **Frappe's private-file and report-export checks** are inferred, not read. SEC-9 and SEC-10 tests settle them.
5. **ALV-391:** if the security log still writes nothing, `access.refuse` refusals in this slice leave no trace. SEC-11 does not depend on it.

---

## 10 · Residual risk

| # | Risk | Label | Owner, date |
|---|---|---|---|
| R-1 | A System Manager (CXO) can read per-person EMIs and grant themselves roles; totals-only is a default | intentional trade-off | **you, to accept in writing** |
| R-2 | Row errors that cancel out pass the typed total (A-6) | acceptable simplification; removed by the employee's challenge and, if counsel requires it, signed sheets | **you, to accept** |
| R-3 | F&F ignores the balance (G6 out of scope); HR types it by hand | temporary debt; removed by the G6 slice | you, decided 11 Dec 2026 (brief §6) |
| R-4 | Q5 / C-1 open: deduction may start with no signed sheet | temporary debt until counsel | **counsel via you; blocks DTC switch-on** |

---

## 11 · Decisions for you

| # | Decision | My recommendation | Fail-closed default meanwhile |
|---|---|---|---|
| **D-A** (must know) | The agreed confirm screen shows the batch total above the box where it must be typed. Hide it until the typed figure matches? This changes the approved prototype. | **Hide it.** Otherwise the second-person check can be copied, and it is the one guard on the money | Spec written with it hidden |
| **D-B** (must know) | Q2 lets a System Manager import. System Manager is the CXO here. Allow a System Manager to import only if they also hold HR Manager? | **Yes.** Keeps "the CXO sees totals only" true | System Manager alone refused |
| **D-C** (should know) | Who confirms: (1) a Loan Approver of every company in the batch, or (2) an accounts role, which would become a new reader of 412 people's balances | **(1).** No new reader. If DTC's finance person should confirm, give them Loan Approver | Loan Approver |

**Subtract pass.** Removed from my first draft: a separate PRIV for line managers (folded into SEC-10 and §3); a permission level to hide the signed-sheet answer from the employee's own REST read (accepted as their own data, PRIV-3); a "require signature" switch built ahead of counsel (PRIV-5); a 50% deduction-cap check (C-3 decides); an audit row for deleted drafts (they affected nobody; Worry 3 notes where they go). Kept the hidden total (SEC-4) and the File scope line (SEC-9): each is one small change that closes a real path.
