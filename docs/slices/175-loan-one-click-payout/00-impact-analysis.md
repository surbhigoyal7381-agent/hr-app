---
slice: 175-loan-one-click-payout
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-11
status: waiting for the user's approval (no code written)
---

# 175 · Loan one-click payout: impact analysis and strategy

Risk tier **1** (it moves a salary deduction and records money).
**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `86b040418`. `origin/dev` has since moved to `76b40563e` (ALV-653, one commit, `portal.js` hunk at L6550, the attendance area, not the loan card; inferred from the hunk header only). Slice 174 read **read-only** at `/Users/mac/hr-app/.claude/worktrees/174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `07d170ac8` (it is still being fixed, so line numbers below for 174 can move). Frappe source read in container `a174-bench`: **frappe v16.35.0, erpnext v16.36.0, hrms `17.0.0-dev` (the repo copy mounted from 174's worktree, not a git tag)**. Nothing was run. No bench, site, test, commit or push.

Labels: **proven** = I read the line this session; **inferred** = follows from what I read; **not checked** = I did not.

## 0 · Bad news first

1. **The spec's "Showing 5 of N" footer on Home does not exist for "Needs you".** AC-54 and 01b §6 say "Home's existing footer". I read `next-home.js` `needs()` (L135-172): it prints every row and has no cap and no footer. "Showing the first N of M" exists only inside the attendance-gap row (L151). **Proposal:** the two new HR rows print in full (they are a handful per company); AC-54 is reworded to "all rows, no cap". No new footer. Needs your yes (small).
2. **A second click may not get the friendly message.** `_hr_checked` takes the row lock with `get_value(..., for_update=True)` (L1039) but only reads `name`. It then reads the request with a plain `get_doc`. MariaDB's default is REPEATABLE READ and `frappe.db.exists` (a plain read, L1037) runs first, so the plain read after the wait can still see the old snapshot, `Documents received = 0`. The second click then goes on, and its save fails with Frappe's "record changed" error. **Inferred, not run.** Money is safe (no second deduction), but the message would be "Something went wrong". **Fix in the plan:** the new helper re-reads Documents received, Deduction, Not accepted and Accepted with `for_update=True` (the way `_refuse_if_closed` already does, L1292), so the second click reads the first click's result. The two-connection test proves it.
3. **The savepoint on the accept path must not swallow a database error.** If MariaDB rolls the whole transaction back (a deadlock), catching the error and carrying on would tell the employee "accepted" while the accept itself is gone. **Plan:** catch only our own refusals and Frappe validation errors (`frappe.ValidationError`, `frappe.PermissionError`); let a database error go up, so the whole accept rolls back and the employee sees "Something went wrong" and taps again (the accept is safe to repeat). Inferred from MariaDB's documented behaviour, not run.
4. **Existing tests change meaning.** After the tick also makes the deduction, **21** calls of `set_documents(..., received=1)` in 4 test files (`test_advance_hr_payroll_095` 12, `test_advance_na_095` 5, `test_advance_qa_095` 3, `test_alv625_626_deduction` 1) are followed by `create_deduction`, which will now say "already exists". Plus the Desk JS test `tests/desk_advance_095_test.js` L60 (the button label). They are updated in this slice, one by one; none is deleted.
5. Full and Final (ALV-654) is **not fixed here**; AC-58 only records what happens (§5).

## 1 · The one-click, with a worked example (before the diagram)

Ravi Kumar (EMP-0007) has an approved, accepted loan of **₹30,000**, EMI **₹5,300 × 6** (6 × 5,300 = 31,800, the extra ₹1,800 is the company's interest), months **Feb to Jul 2027**. The company asks for "2 cancelled cheques". Today is **14 Jan 2027**. Meena is the HR Manager.

| # | Who | Today (before this slice) | After this slice |
|---|---|---|---|
| 1 | Meena | Ticks **Documents received** | Clicks **Documents received, start deduction**. One save: the tick, Received on 14 Jan, an Additional Salary of ₹5,300 from Feb to Jul on component "Loan EMI". Ravi's card: **Waiting for payment** |
| 2 | Meena | Opens a second dialog, types "2027-02", clicks **Create deduction** | Nothing more to do |
| 3 | Meena | Pays Ravi outside Alvora. Nothing records it | Clicks **Record payment**: Paid on 15 Jan, Cash. Card: **Paid on 15 Jan 2027, repaying** |
| 4 | Payroll | Feb to Jul slips take ₹5,300 | Same |
| 5 | Meena | Has to remember the last EMI | Home "Needs you" shows "Ravi Kumar's loan of ₹30,000 is fully repaid" from 1 Aug 2027 |

If the first month's slip is already submitted, step 1 shows a warning and **saves nothing** until Meena chooses "Go on anyway". If the component "Loan EMI" is missing, step 1 refuses in plain words and **Documents received stays unticked** (no half-done loan). If the company names no documents (or it is an advance), **Ravi's own accept** starts the deduction, with no input from him; if that fails, his accept is kept and Meena gets a Home row.

## 2 · Technical architecture (new vs changed; where each guard sits)

```mermaid
flowchart TD
  subgraph UI["Browser (changed = C, new = N)"]
    B1["Desk form buttons: Documents received, start deduction (C)\nRecord payment / Change payment record (N)\nslip warning dialog (C, reuses ALV-625)\nemployee_advance_loans.js"]
    B2["ESS loan card + Request page (C)\nportal.js advDetailBody / advHistory"]
    B3["ESS Home Needs you: 2 HR rows (N rows, C docstring)\nnext-home.js: Open request button (C)"]
    B4["Employee taps Accept (unchanged call)\nportal.js L15489"]
  end
  subgraph API["hr_api.py (whitelist, POST, _limited)"]
    A1["set_advance_documents (C: +confirmed)"]
    A2["record_advance_payment (N, same _limited)"]
    A3["accept_my_advance (unchanged, 1 argument)"]
    A4["get_advance_page (unchanged call)"]
    A5["create_advance_deduction (unchanged: fallback)"]
  end
  subgraph AL["advance_loans.py"]
    G0["GUARD: _hr_checked (HR of company, not borrower, row lock)\n174 adds: refuses an opening row"]
    G1["GUARD: _locked (own record) -- 174 adds: refuses opening row"]
    H["_start_deduction(doc, by_accept) (N)\nchecks 2-4, row-lock re-read, month, Additional Salary insert+submit\nNO commit, NO swallowing try"]
    S1["set_documents (C): tick -> H -> ONE _write"]
    S2["accept_request (C): accept saved + notice, then SAVEPOINT -> H\ncatch only our refusals; Comment + Error Log; accept kept"]
    S3["create_deduction (C): month dialog -> H (same words)"]
    R["record_payment (N): _hr_checked, deduction exists, no live Payment Entry,\ndate rules, ONE _write (Version row)"]
    P["page() (C): history +payout_state, paid_on, paid_by\n_loan_row NOT touched (174 owns it)"]
    HR["hr_home_rows(user) (N): HR companies only, 2 queries"]
    GC["guard_company_settings (C): PAYOUT_FIELDS System Manager only (SEC-8)\nNOT in POLICY_FIELDS (SEC-9)"]
    SF["SERVER_FIELDS (C): + alvoraa_paid_on, alvoraa_paid_by (SEC-3)"]
  end
  subgraph DB["Database (one request = one transaction; rollback on any exception)"]
    D1["Employee Advance: +2 Custom Fields (N)"]
    D2["Company: +1 Custom Field alvoraa_payout_mode (N)"]
    D3["Additional Salary insert+submit (existing doctype, HR's own rights; accept path: ignore_permissions for this one row)"]
    D4["Version row + Comment (audit)"]
  end
  B1 --> A1 --> G0 --> S1 --> H --> D3
  B1 --> A2 --> G0 --> R --> D1
  B1 --> A5 --> G0 --> S3 --> H
  B4 --> A3 --> G1 --> S2 --> H
  S1 --> D4
  S2 --> D4
  R --> D4
  B2 --> A4 --> P
  B3 --> HR
  GC --> D2
  SF -. refuses a plain save of the paid fields on every door .-> D1
```

**Where each guard sits:** door check (`_hr_checked`, `_locked`) first; then row lock plus re-read under the lock; then the business refusals; then one write. The Payment Entry hook `refuse_payment_before_accept` (hooks.py L200) stays as it is. **No new hook, no scheduler event, no queue, no patch, no change to `hooks.py`** (proven: the plan needs none; 174's diff did not touch `hooks.py` or `home_api.py` either).

## 3 · Cross-module reach, every caller grepped (worktree 175 at HEAD, counts from `grep -rE` over `alvoraa_portal/` `*.py` and `*.js`, test files counted apart)

| Function | Non-test callers (file:line) | Test callers | What I change |
|---|---|---|---|
| `set_documents` | `hr_api.py:3123` (wrapper `set_advance_documents` L3121); JS via `act("set_advance_documents")` `employee_advance_loans.js:84,86` | 23 lines in 4 files | `received=1` also makes the deduction; new `confirmed` argument; wrapper gains `confirmed` |
| `create_deduction` | `hr_api.py:3132` (wrapper L3128); JS `employee_advance_loans.js:104` | 44 lines | Body moves into `_start_deduction`. Public signature, messages and month dialog unchanged |
| `accept_request` | `hr_api.py:3109` (wrapper `accept_my_advance` L3107); JS `portal.js:15489` | 17 lines | After the accept is saved: savepoint, `_start_deduction(by_accept=True)` |
| `_loan_row` | `advance_loans.py:403` (`open_loans`), `:957` (`page`); 174 adds a third use inside `_opening_row` flow (174 L414-415) | 0 | **Not changed.** The new payout facts are added in `page()` only, so the function 174 edits stays 174's |
| `page()` | `hr_api.py:3118` (`get_advance_page`); JS `portal.js:15106` | 2 lines | History item +`payout_state` (`none`/`waiting_payment`/`paid`), `paid_on`, `paid_by`. Existing `status` words unchanged. Not set for opening rows |
| `POLICY_FIELDS` (advance_loans, not the Policy Document list in `hr_api.py:4352`, same name, different thing) | `advance_loans.py:294,295,299,1023` | 0 | **Unchanged** (SEC-9). New tuple `PAYOUT_FIELDS` beside it |
| `policy_set` | `advance_loans.py:299 (def), 313, 811, 1025` | 0 | Unchanged |
| `in_scope` | 7 callers, all in `advance_loans.py` (L498, 576, 588, 624, 675, 717, 1292); 174 adds more and edits the function | 7 lines | **Unchanged** |
| `policy(` | 13 non-test lines | 21 | Unchanged |
| `SERVER_FIELDS` | 3 non-test lines | 0 | + two names (`guard_server_fields`, `_born_clean` pick them up) |
| `home_api._needs` | one caller: `home_api.py:797` inside `_card` | not counted | Appends `advance_loans.hr_home_rows(user)`; docstring L590-596 edited (decision Q-2) |
| Home renderer | `next-home.js` `needs()` L135-172 prints `item.title`; buttons only for two kinds | not counted | One small branch for the new "Open request" button |
| Loan card | `portal.js` L15272-15474 (`advHistory`, `advShowDetail`, `advDetailBody`) | `tests/portal_advance_095_test.js` | Card text and chip for the 3 payout states; the positive line at L15465 reworded (Q-4) |

Other modules that import `advance_loans`: `notices.py` (uses `is_notice_text`, `is_employee_notice` only), `advance_access.py` (a doc comment only), `patches/v1_0/advance_accept_existing_095.py`, the hooks. None uses a function I change. **Not checked:** `alvoraa_goals`, `alvox_compensation` (no path to Employee Advance found by the grep above; spec §1 says none).

Payroll side (proven by reading): the stock `Additional Salary` has hooks from only `alvoraa_portal` (`validate` L204, `on_cancel` L205) in the five apps' `hooks.py` files in `a174-bench`. The slip report check `check_slip_matches_report` (hooks L182) sees the same Additional Salary rows as before, so **a loan made through the tick looks the same to payroll as one made through Create deduction.**

## 4 · Overlap with slice 174 (same functions) and how the rebase will go

174 changes (read in its diff against `origin/dev`): `advance_loans.py` (+145, `FIELDS`, `SERVER_FIELDS`, `in_scope`, `_loan_row`+`_opening_row`, `open_loans`, `_status_word`, `page`, `_hr_checked`, `_locked`, `decide_advance`, `refuse_delete`, `_refuse_if_closed`, `lapse_unanswered`), `advance_access.py` (+40), `hr_api.py` (+3 in `get_requests_history`), `employee_advance_loans.js` (+14), `portal.js` (+62 in the same card block), `scripts/run_dom_tests.js` (+4), a new `advance_opening.py` (885 lines) and a new Desk page.

| Spot | 174 does | 175 does | Conflict and answer |
|---|---|---|---|
| `SERVER_FIELDS` (advance_loans) | `... DEDUCTION) + OPENING_FIELDS` | adds two names | **Same statement.** I edit after 174 is in: `... + OPENING_FIELDS + (PAID_ON, PAID_BY)`. No text conflict if I rebase first |
| `FIELDS["Employee Advance"]` | block after `DEDUCTION`, a collapsible section "Brought in from earlier records" with `insert_after=DEDUCTION` | 2 fields, also `insert_after=DEDUCTION` | Both want the slot after `DEDUCTION`. A field after a hidden Section Break is hidden with it, so Paid on **must** sit before 174's section. `create_custom_fields` processes the dict in order, so mine must come **after** 174's block in the list (inferred: the last one processed lands directly after `DEDUCTION`). **Check by reading the field order back from the meta after migrate** (a test) |
| `_hr_checked` | refuses an opening row | relies on it | None. Tick, Record payment inherit the refusal |
| `_locked` | `or is_opening(doc)` | relies on it | None. Accept inherits it |
| `page()` | filters Draft/Sent, adds fields, `history[-1].update(opening=True, ...)` for old rows | adds payout fields for **non-opening** rows | Different lines in one loop. I add after 174's block, guarded `if not old`. AC-33 asserts old rows never get `payout_state` |
| `_loan_row` / `_opening_row` | edits | none | Avoided on purpose (see §3) |
| **SEC-2 caveat** | `_guard_opening` lets any save with `alvoraa_server_write` through (174 L555, 563), and `_write` sets that flag | my new writes use `_write` | **The only thing stopping a write on an opening row is the door check upstream** (`_hr_checked`, `_locked`). So **every** new entry point (`record_payment`, `_start_deduction`) must start from one of the two, and a test calls each with an opening row. Blocked until 174 is in |
| `employee_advance_loans.js` | opening rows return early after removing buttons (L7-19 in its diff) | adds buttons later in `refresh` | Different region. Opening rows never reach my buttons (proven by reading the early `return`) |
| `portal.js` card | edits the table block at L15441-15500 on its side, including `else td.appendChild(... "Will be taken from your salary")` | rewords that very line (Q-4) | **Real text conflict if I build before 174.** I rebase first; then I reword only the non-opening branch (174's opening branch shows no status words) |
| `scripts/run_dom_tests.js` | +4 lines | adds my JS test file to the list | One-line append; keep both |
| `hooks.py`, `home_api.py`, `patches.txt` | not touched | `home_api.py` edited by me | None |

**Rebase plan.** Build order is 174 lands first (your decision). 174 is still being fixed, so I do not start until you say it is on `dev`. Then: `git fetch origin dev`, read every incoming diff and say what came in, `git rebase origin/dev` on `slice/175-loan-one-click-payout`. If you want me to start while 174 is still on its own branch, I rebase onto `slice/174-loan-opening-balance` and redo it with `git rebase --onto origin/dev <old 174 tip>` once 174 lands; that is a risk if 174's history is rewritten, so I would rather wait. The work board `.claude/work-in-progress.md` does not exist in this worktree (not found); **other developers in these files: not checked, ask you**.

## 5 · Personas and HRMS domains

| Persona | Changes |
|---|---|
| **HR Manager** (company scope) | Four steps become two (tick or accept does the deduction; Record payment). New Home rows. New Desk button. This is the whole feature |
| **Employee** | Accepting also starts the deduction (advance, or loan with no documents). Card shows "Waiting for payment" and "Paid on 15 Jan 2027". Reads only own request (PRIV-1) |
| **Loan Approver** | May read the two new fields (they already read the whole request). Gets no new right |
| **CXO** | Nothing; sees none of it |
| **Accounts user** | Nothing in release 1. Release 2: opens a draft Payment Entry with stock rights |
| Line manager | Nothing |

HRMS domains: **payroll** (Additional Salary, slips; same rows as today), **expenses/advances** (Employee Advance only; no Payment Entry in release 1), **org structure** (HR company scope reused through `_hr_companies`). Not leaves, attendance, appraisals.

**Full and Final (ALV-654).** `get_receivable_component` reads stock `paid_amount − claimed − returned` (spec §0.3; I did not re-read it). "Record payment" does **not** set `paid_amount`, so Full and Final behaves as today. A release-2 submitted draft **does** set `paid_amount` to the whole advance and our EMIs do not reduce it, so Full and Final could ask for the whole ₹30,000 back after 6 EMIs. AC-58 builds a leaver with a loan part-way through and records what Full and Final says, in both modes. **No change to Full and Final.** The record goes in the implementation notes and onto ALV-654.

## 6 · Release cut

| | Release 1 (build now) | Release 2 (later, only when a tenant keeps books in Alvora) |
|---|---|---|
| Stories | US-1 tick, US-2 accept, US-3 Record payment, US-6 card, US-7 Home rows, US-8 must-nots, AC-58 test | US-4 setting form checks, US-5 draft Payment Entry |
| Fields | Employee Advance `alvoraa_paid_on`, `alvoraa_paid_by`; Company `alvoraa_payout_mode` | Company `alvoraa_payout_account`, `alvoraa_payout_mop`; second option of `alvoraa_payout_mode` |
| Code | `_start_deduction`, `record_payment`, `hr_home_rows`, `PAYOUT_FIELDS` guard, wrapper, card | `payout_problem`, draft insert, W-1/W-4 |
| Kept in R1 although cheap | "No live Payment Entry" check (a hand-made one can still exist) and "submitted Payment Entry wins" (R-4) | |

**One honest wrinkle you decided and I must say plainly:** in release 1 the setting `alvoraa_payout_mode` exists but has **one real option** ("HR records the paid date"), so it changes nothing yet. I will not show a second option that does nothing. Release 2 adds the option by editing the Custom Field's options in the `FIELDS` dict (no patch). If you would rather not carry an inert field for a release, say so and I drop it (it is the first thing to cut in the subtract pass); your decision Q-7 stands until you say.

## 7 · One request, one transaction (proof and plan)

- **Frappe closes a POST request with a commit, or a rollback on any uncaught exception.** Proven: `frappe/app.py` L180-184 (exception, `db.rollback(chain=True)`) and L460-468 (`sync_database`: commit for POST). So the tick is all-or-nothing **only if nothing inside commits and nothing swallows an error.**
- **`advance_loans.py` has exactly one `frappe.db.commit()`: L819, inside `lapse_unanswered` (the daily job, its own transaction).** Proven by grep. `create_deduction` (L1104-1190) contains none (read in full).
- **`Additional Salary` insert and submit:** `additional_salary.py` has **0** occurrences of "commit" (grep -c, a174 container). `on_submit` calls `update_return_amount_in_employee_advance` (advance path only, `ref_docname` set): `frappe.db.set_value` plus `set_status(update=True)`, no commit. Doc events registered on `"Additional Salary"` anywhere in the installed apps' `hooks.py`: only ours (validate, on_cancel). **Not checked:** hooks registered on `"*"`; the Frappe `Document.insert/submit` internals beyond that (inferred: they do not commit, as every other slice relies on it).
- **Payment Entry (release 2 only):** `payment_entry.py`, `employee_payment_entry.py` and `general_ledger.py` each have 0 "commit" (grep -c). DevOps §3 said this was untraced; this closes the file-level part. **Not checked:** the runtime path of a Payment Entry insert with accounting dimensions.
- **Accept path:** the accept is saved first (existing code), then `frappe.db.savepoint(name)` (proven API: `database.py` L1219; rollback with `frappe.db.rollback(save_point=name)` L1196). Note from Frappe's own docstring: rollback watchers do not run for a savepoint, so nothing that is queued after commit may be created inside it. The notice (`_notice`) is sent **before** the savepoint, and the success Comment is added **after** the deduction. No `enqueue` inside.
- **Order inside the tick:** checks (nothing written) → `_write` of Documents received → `Additional Salary` insert and submit → `doc.reload()` → set `DEDUCTION` → one more `_write`. This is the current `create_deduction` pattern. Release 2 note: the draft Payment Entry must be inserted **after** Documents received is saved, because the existing Payment Entry hook `refuse_payment_before_accept` reads `DOCS` from the database (`_refuse_if_closed` L1292 with `need_documents`).
- **Test for it:** patch `Additional Salary.submit` to raise after the insert; assert no Additional Salary, `alvoraa_docs_received = 0`, no Comment. Patch `frappe.db.commit` to raise during the whole call: the chain must never reach it.

**Double-click lock:** `_hr_checked` already takes `for_update` on the request row for the whole transaction. Plan: the helper re-reads `DOCS`, `DEDUCTION`, `NA`, `ACCEPTED`, `DECLINED` with `for_update=True` (see §0 item 2). The second call gets the existing "The documents are already marked as received." and writes nothing. For Record payment the second click is not an error: the same call changes an existing record (R-3), so it writes the same values and a Version row. Proven by reading the row-lock lines; **the two-connection behaviour is inferred until the test runs.** A loan deduction has no `ref_docname` (read L1180: only the advance branch sets it), so the ALV-626 duplicate check does not cover loans; the lock plus the `DEDUCTION` re-read are the guard.

## 8 · Verdict per non-functional dimension

| Dimension | Verdict | Why (against what I read, to be re-checked against the code I write) |
|---|---|---|
| Performance | **neutral** | Tick: about 3-5 extra writes. Page: Paid on/by come in the existing `get_all` (2 columns). R1 adds **no** Payment Entry query (R-4 matters only when one can exist; see §9 item 6). Home: 2 queries, only for an HR Manager. Budget 2.5 s unchanged. **Not measured** |
| Security | **improves** | Four steps become two: fewer places to forget a guard; the new fields are server-owned on every door; the accept elevation is limited to one Additional Salary for this request with no caller input |
| Reliability | **improves** | No "ticked but no deduction" state; accept never fails because of the deduction; one transaction. Risk named: §0 items 2 and 3 |
| Scalability | **neutral** | A few loans a month per company. Home rows bounded by one query per company, no cap needed (tens). Nothing grows with payroll size |
| Maintainability | **neutral** | One helper replaces a body that would otherwise exist twice. Minus: `advance_loans.py` is already 1,355 lines (174 adds more). I add about 150 |
| Data integrity | **improves** | Single source of truth for "paid": the submitted Payment Entry if one exists, else the request's Paid on. No second copy. Documents received can no longer be ticked without the deduction behind it |
| Compliance and privacy | **neutral** | Paid on/by add no new reader (PRIV-4). Home rows name an employee and an amount, to HR of that company only (PRIV-3). Open: counsel Q1 (advance off pay before the money is paid) and Q6 stay open and block release to DTC, not the build |

## 9 · How each SEC, PRIV and adopted OPS item is met

| Item | Met by | Release |
|---|---|---|
| SEC-1 | Every HR entry point starts with `_hr_checked`. Test: 4 wrong callers each refused, row counts unchanged | 1 |
| SEC-2 | `_hr_checked` and `_locked` refuse an opening row (174). Test on every new call after rebase. **Blocked until 174 is in** | 1 |
| SEC-3 | `alvoraa_paid_on/by` in `SERVER_FIELDS`, `read_only`, `allow_on_submit`, not in list view. Test: break it (take them out), watch it fail, restore | 1 |
| SEC-4 | `accept_my_advance(name)` keeps one argument; helper reads only stored values; one `ignore_permissions` entry for the Additional Salary (the register line goes in the notes). Test: extra arguments ignored; the employee has no create right on Additional Salary | 1 |
| SEC-5, SEC-6 | Draft Payment Entry insert, account and mode checks | **2** |
| SEC-7 | §7. Both forced-failure tests and the two-connection test | 1 |
| SEC-8, SEC-9 | `PAYOUT_FIELDS` guarded as `guard_company_settings` does; not in `POLICY_FIELDS`. Test: a company with no policy keeps `in_scope` False | 1 (setting) |
| SEC-10 | `_write` makes the Version row; accept-made deduction gets the Comment "made when {name} accepted". Test with `ignore_version=False` | 1 |
| SEC-11 | A request's route comes from its own facts; no draft except in the click that starts the deduction. R1 part: setting changes touch nothing | 1 |
| SEC-12 | `record_advance_payment` is `methods=["POST"]` with the same `_limited(SELF_KEY, "user", 60, 3600)`; refusals through `access.refuse` with a rule id. One test that a real line reaches the `security` logger | 1 |
| PRIV-1 to PRIV-4 | Page sends date and state only, never a Payment Entry name or account; no `purpose` in any Comment or row; Home rows scoped by `_hr_companies` and by excluding the viewer's own and opening rows; fixed-text notices only (none new) | 1 |
| OPS-5 | `page()` already calls `_no_store()` first (read L925); no new cache | 1 |
| OPS-6 | Card gets state and date only | 1 |
| OPS-7, OPS-8 | §7 | 1 (PE part 2) |
| OPS-9, OPS-10, OPS-16 | Account/company checks, no Payment Entry unless option 2, never for an opening row | **2** (OPS-10's "stays on option 1" is true in R1 by construction) |
| OPS-11 | **Replaced by your decision:** no daily job; the Home row is the reminder | n/a |
| OPS-12 | Version row and `access.refuse` only. `log_error` title "Advance deduction not made at accept" carries request name and reason, no amount or person | 1 |
| OPS-13 | Custom Fields in `FIELDS`, created by the existing `after_migrate` (hooks L989, L1108; the double registration is not investigated, not mine). **No patch.** Existing rows: empty, shown "not recorded", no backfill | 1 |
| OPS-14, OPS-15 | Rollback = previous image with migrations off; custom fields stay. Post-deploy: one check of the Error Log for "Advance" | 1 |

**Item 6 above, read-cost of R-4:** the spec adds a batched Payment Entry look-up on the page. Rung check: Payment Entry rows are 0 on DTC and Grace today (brief Q4). In R1 I build the "submitted Payment Entry wins" read as one `get_all` over `Payment Entry Reference` for the page's at most 25 requests, one query not one per row, **only when the company has any Payment Entry reference to an Employee Advance** (else skipped). I will **time it on a loaded test site before** I call it fine; `reference_name` index on `Payment Entry Reference`: **not checked**.

## 10 · Approach (the rung) and the main trade-off

**Rung:** configuration plus changes to existing functions. Three Custom Fields in the existing `FIELDS` dict (no new DocType, hook, job, queue, patch or app). Cheaper rungs rejected: "already there" (stock `paid_amount` and `mode_of_payment` rejected in spec §3: setting them changes Full and Final and the stock Payment button); "configuration only" (a Server Script would hide the rule outside the repo, lesson from Grace).

**Steps:**
1. Wait for 174 on `dev`; fetch; rebase; read what came in; run 174's tests once to see the base is green.
2. `_start_deduction(doc, by_accept)`: move the body of `create_deduction` (L1104-1190), add the `for_update` re-read, first-month rule (loan: first day of next month; advance: first day of this month, as `employee_advance_loans.js` already defaults), and the `needs_confirm` return. Three callers justify the helper (create_deduction, set_documents, accept).
3. `set_documents(received=1)` calls it before the one `_write`. `accept_request` calls it inside a savepoint (§7).
4. `record_payment` plus wrapper; the two Custom Fields; `SERVER_FIELDS`; Company field plus `PAYOUT_FIELDS` guard.
5. `page()` payout facts; card text in `portal.js`; Desk buttons and dialog in `employee_advance_loans.js` (button renamed "Documents received, start deduction"; the Create deduction button stays as the fallback).
6. `hr_home_rows` (two kinds) plus the `_needs` hook-in and docstring; `next-home.js` "Open request" button.
7. Tests (§12); update the 21 existing calls and the Desk JS test.

**Main trade-off.** Merging the tick and the deduction removes HR's choice of start month (decision D2). The month is now fixed by rule (loan: next month). If HR needs another month she uses the existing "Create deduction" button, which stays, but then only on a loan where the tick cannot be used (a request with no documents named, or an accept that left no deduction). **A loan with documents named, once ticked, always starts next month**: the one real loss. If the first slip is already submitted she gets the warning and can go back, but cannot pick the month after. Your decision D2 stands; I am saying it so it is not a surprise.

**Other trade-off (accept path):** the employee's accept uses `ignore_permissions` for one Additional Salary (the only way, since an employee has no create right on it), kept to this request, no caller input, with one Comment so it does not look like the employee did it.

## 11 · Subtract pass

Removed from the spec's R1 or kept off it: the draft-payment account and mode fields, `payout_problem`, any daily job, any bell or email, the "Showing 5 of N" footer (it does not exist), a stored Payment Entry link, a stored "route" field, a new `PAYOUT` helper module. **Candidate still on the table:** the inert `alvoraa_payout_mode` field in R1 (§6). **Left in on purpose:** the failure Comment on the request plus the Error Log line: the Comment is what tells HR why a deduction was not made, the Log is for the administrator.

## 12 · How I will test

- **Stack:** a **new `a175` stack** mounting this worktree after the rebase (same recipe as 174's `a174-*`, own site `test_site`). I will **not** use `a174`: it mounts 174's worktree and another agent is using it, and two sessions on one site break each other's runs (usage-discipline §4). Frappe 16.35.0 like the deploy pin. Stop the containers when done.
- **Python** (`tests/test_advance_oneclick_175.py`, one module at a time): tick makes the deduction (Ravi's numbers, first month Feb 2027, To date Jul 2027); component missing leaves nothing; slip warning writes nothing, "go on anyway" writes both; accept makes it with no input, ignores extra arguments; accept with a failing deduction keeps the accept, writes the Comment and Error Log, leaves no Additional Salary; two forced-failure tests (§7); `frappe.db.commit` patched to raise; two real DB connections ticking one loan; Record payment (rules R-3, change keeps two Version rows with `ignore_version=False`); SEC-1 four wrong callers; SEC-2 opening row on every new call; SEC-3 on every door, with the break-and-restore; SEC-8; SEC-9; PRIV-1 payload keys; PRIV-2 `purpose` string absent; PRIV-3 company scoping of Home rows; GET refused; a real `security` log line; AC-58 Full and Final.
- **Existing modules re-run** (touched, plus direct neighbours): `test_advance_hr_payroll_095`, `test_advance_na_095`, `test_advance_qa_095`, `test_alv625_626_deduction`, `test_advance_rules_095`, `test_advance_access_095`, `test_alv625_627_js`, 174's `test_advance_opening_174` (+ `_qa`), then `portal_advance_095_test.js`, `desk_advance_095_test.js`, 174's JS test through `scripts/run_dom_tests.js`.
- **Break-test** every new test: remove the line it guards, watch that test fail for the right reason, restore (commit first).
- **By hand in the browser** on the a175 site, Ravi's example end to end, on a 360 px phone width and at 200% zoom.
- **Not run by me:** the full suite (once, before a release candidate).

## 13 · Questions for you (smallest set)

1. Home "Needs you" has no footer or cap; print all HR rows (§0.1). Yes?
2. Wait for 174 on `dev` before I start (recommended), or start on 174's branch and re-do the rebase?
3. Keep the one-option `alvoraa_payout_mode` field in release 1 (your Q-7), or drop it until release 2?

Unchanged and not mine to decide: counsel Q1 and Q6 block release to DTC, not the build.

## 14 · Parallel-work check

Files I will change: `advance_loans.py`, `hr_api.py`, `home_api.py`, `employee_advance_loans.js`, `ess/portal.js`, `ess/next-home.js`, `scripts/run_dom_tests.js`, 5 existing test files, 2 new test files. Hot-file rule: `portal.js` is hot (ALV-653 touched it today at L6550, nowhere near the loan card); I keep edits to the L15060-15500 block and rebase just before commit. Who else is in them: **slice 174 (advance_loans.py, portal.js, employee_advance_loans.js, run_dom_tests.js)**, answered in §4. Others: not checked beyond `origin/dev`'s one new commit; work board file not found.

## Strategy approved (11 Dec 2026, the user: "yes, go with your recommendations")
Approves implementation and local tests only — no push, no deploy.
- Build order (DevOps view): wait until slice 174 is on dev, then rebase 175 onto origin/dev and build on a new a175 stack.
- HR Home: the two new HR rows print in full, no cap (same as every Needs-you row today); AC-54 reworded.
- The company setting stays in release 1 (her earlier decision Q-7).
- DevOps OPS-17..21 adopted: 175's Employee Advance fields come after 174's block in FIELDS, field order read back after two migrates; versions re-read from the dev container before deploy; one opening-row refusal test per new entry point.
