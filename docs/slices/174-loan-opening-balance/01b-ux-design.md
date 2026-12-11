# 174 · Old loans and advances: UX design (v1)

**Mode:** design · **Date:** 11 Dec 2026 · **Slice:** 174-loan-opening-balance · **Risk tier:** 1 (money)
**Prototype:** `docs/slices/174-loan-opening-balance/prototype-v1/index.html` (one file, opens by double-click). **Not published as an artifact: this run had no artifact tool.** The lead session publishes it.
**What I read (proven):** this worktree at origin/dev d479d2c91: `01-product-brief.md` incl. "Decisions (11 Dec 2026)", `01a`, `07-devops-inputs.md` §1, the playbook; `advance_loans.py` (`_loan_row`, `open_loans`, `_owes_sentence`); `portal.js` `advHistory` and the repaying card (lines ~15200-15410); the agreed 095 prototype v8 (read only, shared checkout) for look and words.
**What I did not do (not checked):** I did not open the running portal or any Desk form; I did not read `validate_advance` or the Employee Advance Desk form. The prototype draws a design; no code behaves this way yet. Hindi: the portal is English-only today (brief §11); not made worse, not designed.
**Boot reads:** `ux-learnings.md` applied: P9 (space, sleek, time, exact facts), 099 inline-actions, 089 ("do not name a role a setting decides"), 012 ("Not shared" wording, merge small groups so subtraction cannot reveal them), 103 (a required step never becomes a greyed button), one-component.

## 1 · Frame
**Who and when:** an HR Manager at DTC, once, on a laptop at cut-over, bringing about 495 people's running loans and advances in from the old books. Then a second person confirms the total. After that every employee, on a phone, sees their old loan on the page they already use; HR, the Loan Approver and finance see who owes what; the CXO sees totals.
**Personas in scope:** HR Manager (doer), finance (second person), Employee (incl. phone-only), Loan Approver (reads the list), CXO (totals). **Left out on purpose:** line manager (sees nothing, one-way rule).
Three-persona check: **CXO** gets totals per company, no names. **HR Manager** gets one import, one batch total, one list. **Employee** gets a read-only card, marked "Started before Alvora", never an editable figure.

## 2 · The three biggest design decisions
1. **The whole file goes in together, and nothing is live until a second person confirms.** The import creates a draft. HR sees every refused row with its reason and cannot send the batch while any row is refused (the Send button stays pressable and says why). The second person types the total from the old books, not just clicks Confirm; Alvora compares. Why: it is money for 495 people, and a typed number cannot be rubber-stamped. Plain deductions are removed at the same moment the batch goes live, so deleting a draft changes nothing else, and going live and removing happen together or not at all.
2. **An old loan is the same card as a new loan, with one chip.** No new page for employees. Same "N of M paid", same "Still to pay back", same table of salary months (only the months left are listed). The chip "Started before Alvora" and one line with the start date are the only difference. The one-loan rule's refusal reuses the 095 sentence, so the employee gets the real answer ("you still owe ₹27,500, last EMI May 2027").
3. **One list, three audiences, decided by the server, not by the screen.** "Loans and advances owed today" shows names to HR Manager, Loan Approver and finance. The CXO sees the same page as totals per company only, and a company with too few people is joined to the next smallest, so subtraction cannot reveal a person. The list is sorted by name only, never by amount, no red for debt, no export in this slice.

## 3 · First deduction month, said plainly (ALV-644)
On dev today a new advance comes out of this month's salary and a new loan's EMI out of next month's. Old items are not new requests, so neither rule fits. The HR screen has one month picker for the batch and says: *"These are old items, not new requests, so the usual rule does not apply (a new advance comes out of this month's salary, a new loan's EMI out of next month's). The first deduction is the month you pick here, for loans and advances alike."* The month appears again in the check screen, the finance screen and each row's "last month". The employee's table starts at that month.

## 4 · Screens and exact words
Cost-ladder rung: **customisation** (a few fields on Employee Advance, one Desk page, one report). New DocType: none. Why one Desk page and not Data Import: **inferred** that Data Import cannot show per-row checks, the plain deductions to remove, a batch total, or a second confirmer. The engineer must confirm.

### 4.1 HR Manager: "Old loans and advances" (Desk)
- Title: **Bring in old loans and advances.** Lead: "Use this once, at the start. It puts every loan and advance that is still running in your old books into Alvora, so people see them and the rules know about them. **Nothing is paid out and nothing is taken from salary when you upload.** A second person confirms the total before anything goes live."
- Step 1 "Download the template and fill one row for each running loan or advance". Button **Download template**. Fold-out "What each column means". Columns (9): Employee ID · Kind (Loan/Advance) · Started on · Original amount · Monthly amount · Months paid · Months left · Balance now · Signed sheet held (Yes/No). Words: "Take the figures from your old books exactly as they are. Do not work out interest. One running loan for each person."
- Step 2 "Pick the first month taken from salary" (the §3 sentence).
- Step 3 "Choose the filled file". Buttons **Choose file**, **Check the file** (right). No file chosen: "Choose a file first."
- Only roles: "Only an HR Manager or System Manager can do this." Anyone else does not see the menu entry.
- **Check the file** page: four numbers (rows ready · rows refused · plain deductions to remove · signed sheet held "363 of 408"), one strip (Total still owed · Monthly deduction · First deduction), the refused banner ("4 rows are refused. The whole file goes in together, so fix these and upload it again."; **Download the refused rows**, **Choose a fixed file**), a fold-out of what is checked, filter chips (All · Refused · Plain deduction to remove), then the rows, 20 to a page.
- Row = two lines. Line 1: "#7 Imran Sheikh E1021". Line 2: kind, monthly amount, paid, left, owed, last month. Chip on the right of the same row (P9): **Ready**, or **Refused: <short reason>**, plus a grey "No signed sheet" chip when No. Only failing rows get a reason line.
- Refusal words (exact): "Left on 30 Nov 2026. People who have left are not brought in. Remove the row." · "File says ₹24,000, but ₹2,000 × 2 months left = ₹4,000. Fix the balance or the months." · "This person is already in this file at row 24. One running loan each. Remove one of the two rows." · "The Loan EMI deduction AS-00488 was already taken in the Dec 2026 slip, so it cannot be removed here. End it by hand on its own page, then upload the file again." Other refusals the spec must word the same way: ID not in Alvora; no salary on file; different company; already has a running loan on Alvora (name its record).
- Plain deduction line (amber, on the row): "Also found: a plain Loan EMI deduction of ₹5,500 a month, Jan 2027 to May 2027 (AS-0403). **Removed when the second person confirms**, so Ravi is not deducted twice." (The word "finance" is not on screen: 089 rule.)
- Footer card: "Plain deductions with no row in your file: 3. … If they are real loans, add rows. They are left alone." (catches a loan left off the file.)
- Buttons, right-aligned: **Delete this draft** (red outline) · **Send for confirmation**. Send with refused rows: "4 rows are refused. Fix the file and upload it again before you send it."
- Delete sheet: "Delete this draft? The 412 rows in this draft are removed. **Nothing else changes**: no one was deducted and the plain deductions stay as they are. You can upload the file again." **Keep it** / **Delete the draft**.
- After sending: "Waiting for a second person." "Nothing is live. Nobody can see these yet and nobody is deducted." Draft can still be deleted.
- After confirm: "Batch is live. **412 old loans and advances are now in Alvora.** … 18 plain deductions were removed in the same step. Nobody is deducted twice. … No money was paid out. A wrong row now is fixed on its own page, not by deleting the batch." Buttons: **See who owes what today** · **Start another batch**.

### 4.2 Second person: "Confirm a batch" (Desk)
Facts only: count, total still owed, taken each month, first deduction month, who sent it and when. "What happens when you confirm": all go live and the one-loan rule counts them; **18 plain deductions** are removed; **no money is paid out**; the batch cannot be deleted after this. Field: **Type the total still owed from the old books.** Help: "Typing it yourself is the check. Alvora compares it with the batch." Wrong figure: "Your total is ₹61,22,999 less than the batch. Nothing was confirmed. Check the old books, or ask the HR Manager to check the file." Buttons: **See the rows** · **Confirm and make live**. The person who imported cannot confirm: "You sent this batch, so you cannot confirm it. A second person must confirm." Empty: "Nothing is waiting for you. When an HR Manager sends a batch of old loans and advances, it appears here."

### 4.3 Employee: "Request an advance or a loan" (portal; same page as 095)
Old loan sits in "Your requests": "Loan ₹55,000 [Repaying] · Started before Alvora · 1 Aug 2026 · ₹5,500 a month for 10 months · Still to pay back: ₹27,500" with **Open** on the right. Loan option reads: "**Not available:** you already have an open loan. You still owe ₹27,500. The last EMI is in May 2027."
Open: "**5 of 10 paid.** Still to pay back: **₹27,500**. As on 1 Jan 2027. The last EMI is in May 2027." Note: "This loan started on 1 Aug 2026, before Alvora. HR brought it in from the company's earlier records on 11 Dec 2026. The 5 EMIs already paid are not listed below. **Your EMI line on your salary slip is called "Loan EMI".**" Table of months left. "Why ₹5,500?": "This is the monthly amount from the company's earlier records. It was not worked out again here." Closing line: "If these figures do not match your slip or your own record, tell an HR Manager. You cannot change them yourself." (No button: "something looks wrong" stays Later, per brief.)
Old advance: "**1 of 4 paid.** Still to pay back: **₹6,000** … The last deduction is in Mar 2027." Slip line "Advance Recovery". An old advance is a monthly recovery, unlike a 095 advance (one go); the card says "a month" and the table lists months.
Employee does **not** see "signed sheet held" (see ⚠ DECISION 2).

### 4.4 Owed today (Desk report, same page for all)
Names view (HR Manager, Loan Approver, finance): strip "Owed today ₹… · 198 people · Taken each month …"; filters "Find a person" and "Company"; rows of two lines: "Ravi Kumar E1009 / Loan · ₹5,500 a month · 5 of 10 paid · **owes ₹27,500** · last May 2027", with chip "Started before Alvora" and **Open** on the right; 15 a page; "A to Z by name". Foot line: "Names are shown to an HR Manager, a Loan Approver and finance. Line managers and the CXO do not see names. The list is sorted by name, never by amount." Empty: "Nobody owes anything yet. This list shows every loan and advance that is still being paid back: who, how much is left and when the last deduction is. It is empty because no loan or advance is running. …" with **Bring in old loans and advances**.
CXO totals view: "Owed today ₹… Totals only: no names." By company: Loans: N people · owed ₹…; Advances: N people · owed ₹…. Small company: shown joined, "Plant Unit and Head Office, together", with "One of them has too few people to show on its own without pointing at someone. Alvora joins it with the next smallest, so nobody can work out a person's figure by subtracting." Line manager: not in the menu; typed address gives "This page is not available to you."
Desk record (Open): original figures read-only; "Started on", "First deduction", "Batch", "Confirmed by"; **Signed balance sheet held** Yes/No, **Scan of the signed sheet (optional)**, "This is a record only. Nothing is blocked if the answer is No."

## 5 · States covered in the prototype
Empty (finance, owed list) · first time (HR start) · refused rows · clean · waiting · wrong total · same person cannot confirm · live · small-group merge · no access · 412-row batch with 20 a page (looked at full page on desktop and 390 px: no sideways scroll, measured `scrollWidth` 388 of 388, no console errors). **Not drawn, the spec must cover:** upload fails or the file is the wrong shape ("This file is not the template. Download the template and copy your rows into it."); the connection drops while sending (keep the file, say it may have gone through, check the batch before sending again, as 095 does); two HR people open the same draft.

## 6 · Phone, accessibility, privacy (nfr-budget)
Employee screens are the 095 card: tap targets 44 px, text 16 px in fields, progress bar has a text twin ("5 of 10 paid"), status never colour alone. Desk screens are laptop-first; they hold at 390 px without sideways scroll. Colour: red only for refused rows and the wrong-total message, never for debt; amber for the plain-deduction notice. **Privacy:** loan balance is the employee's own, HR, Loan Approver and finance; no line manager; CXO aggregated with merge so small groups cannot be derived. Refusal texts name the row and ID, never the pay. A refused list the HR person downloads holds IDs and amounts: the engineer must give it the export log counsel asked for in the joiner rules (memory: log every export). `[not checked: how DTC's own roles map]`.

## 7 · ⚠ DECISIONS and open points
| # | Decision | Owner | Blocks | My recommendation |
|---|---|---|---|---|
| ⚠ COMPLIANCE 1 | **Signed sheet.** Counsel has not said whether the employee must sign the opening balance. Design records Yes/No plus an optional scan, shows a count ("363 of 408 held") and a grey chip, blocks nothing. If counsel says it must block, the Send/Confirm step must refuse rows with No, and the screens change. | Counsel via the user | Switch-on at DTC, not the build | Build as drawn; ask counsel before go-live. |
| ⚠ DECISION 2 | Should the employee see whether HR holds their signed sheet? Not drawn. | User, counsel | Employee card wording | Leave it off until counsel answers. |
| ⚠ DECISION 3 | **Which role confirms, and where the CXO reads totals.** The brief says "finance". No such role is checked. The screens say "a second person" and never name a role (089). The CXO view is drawn as the same Desk report; on a phone a CXO would rather have a portal card. | User, security engineer (role) | Access rules; CXO phone use | Role = a setting the engineer reads; confirmer must differ from importer. CXO: same page now, portal card later. |
| ⚠ DECISION 4 | **Uneven last EMI.** The balance must equal EMI × months left, to the rupee, so an old loan whose last EMI is smaller is refused. Strict is simplest and matches Q3. DTC payroll may have such loans. | DTC payroll (Q6 family), user | Template and refusal rule | Strict; ask payroll for the count. If many, add one "last amount" column. |
| ⚠ DECISION 5 | A plain deduction already taken in a past slip cannot be removed by the import. Drawn as a refusal telling HR to end it by hand. Whether a "stop after cut-over month" action is allowed is the engineer's and payroll's call. | Engineer, payroll | Rows for people already deducted | Refuse, as drawn. |
| Open Q4, Q6 | Ledger balance; count of loans. Not blocking design. | DTC accountant, payroll | — | — |

## 8 · What the business analyst must turn into acceptance criteria
1. Import is HR Manager or System Manager only; menu entry hidden from others; server refuses everyone else.
2. Whole file or nothing: any refused row stops Send; each refusal uses the words in 4.1.
3. The nine template columns; the balance = monthly × months left check; one old loan per person; also refused if a 095 loan is running.
4. The batch is a draft: no payment, no deduction, nothing visible to the employee or the list until confirmed; delete draft touches nothing else.
5. Confirmer must not be the importer; must type the total; mismatch confirms nothing and shows the difference.
6. On confirm, in one transaction: rows go live, deductions start at the chosen month, listed plain Loan EMI / Advance Recovery deductions are removed. If any step fails, none happens.
7. First deduction month for loans and advances alike is the month HR picked (not the ALV-644 rules).
8. An old loan counts as the one running loan (asking for a loan is refused with the owed sentence); it does not change 095 rows.
9. Employee card: chip, start date, "N of M paid" counting months paid before Alvora, "Still to pay back", old advance shows owed too (today's page shows owed for loans only: `portal.js` ~15225).
10. Owed-today list: roles, names versus totals, small-group merge for the CXO, name sort only, 20-ish a page, empty state, no export; line manager refused.
11. Signed sheet Yes/No and scan stored and never block (until counsel says).
12. Engineer to list the 095 rules the import bypasses and prove the bypass is not reachable by an employee.

## 9 · Usability test plan (High impact: the import)
Five people: two payroll or HR staff, one finance, two HR who have never seen it. Tasks: (a) bring in a file with 4 bad rows and get it clean; (b) as finance, confirm with a wrong total, then the right one; (c) say what happens to a person's old plain deduction. Success: all five finish without help; nobody says the batch is live before confirm. Change the design if anyone expects Confirm to be a plain button or cannot tell the plain deductions go on confirm. Employee card: five frontline staff on a phone find "what do I still owe" in under 10 seconds.

## 10 · Not in this slice (for the user to decide)
"Something looks wrong" button · a message to each employee when their old loan goes live · export of the owed list (needs a log) · Full and Final link (G6) · skipped-month catch-up (G7) · Hindi.

## 11 · Subtract pass
Removed from my first plan: a per-row checks column (only failures show), a batch status screen (the draft state is on the same page), a separate CXO page (same report, different data), a "something looks wrong" button, a column for interest and for the full history. Kept: the typed total, because it is the one cheap guard on money.

## v2 change (11 Dec 2026, the user)
- The user: "don't say 'will be taken from your salary' remove it". On the employee's months table (old loan and old advance), future months now show only the month and the amount, with no status words. The current month keeps the "Due this month" chip. Prototype: prototype-v2/index.html.
- Then: "just add a note towards the bottom for this". One note in the bottom notes line of each card instead: loan — "Note: each month's EMI above is deducted from that month's salary."; advance — "Note: each month's amount above is deducted from that month's salary."

## Design agreed (11 Dec 2026, the user: "go with this design and your recommendations")
Agreed design = prototype-v2. Decisions taken as recommended:
- D2: the employee does NOT see whether HR holds their signed sheet, until counsel answers Q5.
- D3: screens say "a second person"; which role confirms is a setting, default finance (exact role set by the spec with the security engineer).
- D4: strict — balance must equal monthly amount × months left, to the rupee; an uneven last EMI is refused. Add a "last amount" column only if DTC payroll reports many such loans.
- D5: a plain deduction already taken in a past slip is not removed by the import; the row is refused and HR ends it by hand.
- COMPLIANCE 1 (signed sheet) stays open for counsel; it blocks nothing until counsel answers.
- (11 Dec 2026, the user) HR import step 2 heading is "Pick the first deduction month" (was "Pick the first month taken from salary").
