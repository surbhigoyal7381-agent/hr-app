# 176 · Loan counsel gates: impact analysis and strategy

Risk tier **1** (pay is deducted; a signed paper with a thumbprint is stored). YouTrack ALV-664. **No code has been written. This document waits for the user's approval (change-process step 3).**

**What I read (proven, this session).** Worktree `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`, HEAD `56e75904d`. `git fetch origin dev` brought in **nothing new**: `origin/dev` is `669ec2296`, and it is the merge-base of HEAD (checked with `git merge-base` and `git log HEAD..origin/dev`, empty). `origin/main` is `c9c4c3c2d` (Release 12 Dec: slices 174, 175, ALV-657 and others). **`669ec2296` is not in main** (ALV-659 is dev only), so production has slice 175's behaviour (a deduction at accept) and not ALV-659. Code read: `advance_loans.py`, `advance_opening.py`, `advance_access.py`, `advance_change.py`, `hr_api.py` L3095-3150, `inbox_api.py` `_part_loan_reminders`, `home_api.py` L590-660, `portal.js` card block, `employee_advance_loans.js`, `hooks.py`, hrms `employee_documents.py` and `full_and_final_statement.py`, `deploy/Dockerfile`. Frappe source read inside container `a175-bench` (Frappe `v16.35.0`, commit `012667b`; read only).
**Not checked:** any real data (no site queried, nothing run, no test run), production, DTC, Grace; whether any session still uses the `a175-*` stack; the import page JS (`old_loans_and_advances.js`) upload shape.
Labels: **proven** = read or run this session · **per 01c** = read by the security engineer, not re-read · **inferred** · **not checked**.

## 0 · Bad news and things the spec did not say (read these first)

1. **Production already does the unlawful thing.** `origin/main` has slice 175 (deduct at accept) and slice 174 (a "No" old loan is deducted). The release-day count (§12) is the first step, not a formality. If count (d) is above 0 the release stops (brief kill criterion).
2. **SEC-7 as written would not work.** In `file_has_permission` (`hrms/hrms/alvoraa_employee_documents/employee_documents.py` L116-153) the line `if user == "Administrator" or set(frappe.get_roles(user)) & set(HR_ROLES): return True` (L129-130) comes **before** any parent check, and HR Manager is in `HR_ROLES`. The new refusal ("no create for a File attached to an opening Employee Advance") must go **before** that line, or it never fires for the very people it is meant to stop. (proven, read)
3. **"Owned by Administrator" does not happen by itself.** Frappe's `set_user_and_timestamp` sets `owner = session user` on every new document (`model/document.py` L797-809, proven). So the scan's owner must be set by a second write (`frappe.db.set_value("File", name, "owner", "Administrator")`). Frappe's read rule for a private, unattached File is: Administrator, the owner, or a user it was shared with, nobody else (`file.py` `has_permission` L1010-1048, proven). If I skip the second write, the uploading HR user can open the direct URL for ever, even after leaving the role.
4. **"CEILINGS 4 down to 3" holds only if the File insert uses no `ignore_permissions`.** Today the file has 4 textual hits (L282, L313, L1286, L1471, proven by grep). Removing the accept insert (L1471) gives 3. A File insert with `ignore_permissions=True` would put it back to 4. Precedent: `expense_evidence.py` inserts a private, unattached File with **no** `ignore_permissions`, because role All has create on File (that file's own docstring; per its text, not re-read in `file.json`). I will do the same and prove it in a test.
5. **`_start_deduction` cannot take an old loan as it stands.** It calls `_needs_acceptance` (needs `alvoraa_accepted`, an old loan has none) and, for a Loan in a company that names documents, demands the Documents tick. Both would wrongly refuse a release. I will branch inside `_start_deduction` on `is_opening(doc)` (three small lines), not write a second deduction function (that would be a second place that makes deductions, the opposite of SEC-1).
6. **`_fresh()` must learn the new proof fields.** It re-reads named fields under the row lock so a second HR click sees the first click's work (W-3, L1297-1304). The new proof and slip fields must be in its list, or a double click could pass the gate on stale data.
7. **Home Row 2 ("12 old loans on hold") does not fit the client today.** `portal.js` L9102 opens a row only if its route matches `/app/employee-advance/<name>`; `next-home.js` L164 handles only the two kinds `advance_no_deduction` and `loan_repaid`; `inbox_api._part_loan_reminders` reads `r["detail"]["name"]` as a request name. A batch row has a batch id and a list route. So this is **three more files** (`portal.js`, `next-home.js`, `inbox_api.py`), not just `hr_home_rows`. (proven, read)
8. **Two functions are both called `_first_month`.** `advance_loans._first_month(doc)` (to be deleted) and `advance_opening._first_month(v)` (parses the month HR picks on the import page; stays). Do not touch the second one.
9. **A held row of Kind "Advance" exists too.** `_make_live` treats both Kinds (`LOAN_KINDS = ("Loan","Advance")`) the same. The spec says "old loan". I will hold **both** Kinds (counsel's reason, no fresh signature, applies equally). `[ASSUMPTION]`, needs one line from the user.
10. **Possible double deduction at release.** `_start_deduction`'s "stock row" guard looks for an Additional Salary with `ref_docname` = this request, which a plain "Loan EMI" row HR made by hand does not carry. `_make_live` removes such rows at confirm and re-checks them (`_assess`). Between confirm and the later release, HR could make one again. See Q-G in §10.
11. **Count (c) in the spec lacks a state test.** It would also count Draft and Sent rows. I add `alvoraa_open_state = 'Live'` (§12).

## 1 · Rung of the ladder (and why each cheaper rung failed)

| Rung | Verdict |
|---|---|
| Already there | **No.** Stock Employee Advance has `paid_amount` set by Payment Entry, which also drives Full and Final; the counsel proof (UTR, signed receipt, signed slip) is nowhere in stock. |
| Configuration | **Partly.** Eight Custom Fields through the existing `FIELDS` list; one Print Format; `print` on HR Manager's row in `ROWS`; one font package line. |
| Customisation / new code in existing functions | **Yes, the bulk.** Edits to `_start_deduction`, `record_payment`, `accept_request`, `set_documents`, `_make_live`, `_owed_rows`, `_payout`, `page`, `hr_home_rows`, `check_file`. |
| New code, new function | **Two small ones**: `release_hold` (the one action with no stock equivalent, because it needs a file) and `open_slip_scan` (the reader). Why not a File hook or a setting: Frappe's download route does not ask our hook, and its read rule cannot be narrowed below "readers of the parent" (per 01c, and `file.py` L1030-1048 read this session). |
| New DocType, page, setting, job, queue, app | **None.** No new setting (the user dropped "allow before payment"). No job. |

## 2 · Architecture diagram (worked example first)

Meena's advance (₹10,000, accepted 10 Dec 2026) and Harpal's old loan (₹18,000 left, ₹3,000 a month, "Signed sheet held: No"). Orange = new or changed. Guards are marked **G1 to G9**; each guard is server code.

```mermaid
flowchart TD
  subgraph EX["Worked example"]
    M1["Meena accepts on her phone, 10 Dec<br/>Nothing is deducted"]
    M2["Anita (HR) pays Meena in cash, 14 Dec<br/>Record payment: Cash, receipt ticked, receipt dated 14 Dec"]
    M3["Same save: proof stored + deduction made<br/>Card: Paid on 14 Dec. 10,000 comes off January 2027"]
    H1["Harpal's batch is confirmed: loan goes Live, ON HOLD<br/>No deduction"]
    H2["Anita prints the Hindi + English slip, Harpal signs<br/>She attaches a scan, date, how, witness"]
    H3["Confirm signed slip, one save: hold lifted + deduction<br/>3,000 a month from the first open month"]
    M1 --> M2 --> M3
    H1 --> H2 --> H3
  end

  subgraph DESK["Desk: employee_advance_loans.js (changed)"]
    D1["Record payment dialog<br/>(+UTR / receipt tick / receipt date)"]
    D2["Confirm signed slip dialog (NEW)<br/>multipart: file + 3 fields"]
    D3["Print acknowledgment slip (NEW button)"]
  end

  subgraph API["hr_api.py wrappers: POST only, _limited (SEC-10)"]
    W1["record_advance_payment (changed)"]
    W2["release_advance_hold (NEW)"]
    W3["open_advance_slip (NEW)"]
    W0["accept_my_advance / set_advance_documents / create_advance_deduction<br/>(no longer deduct, or lose month and confirmed)"]
  end

  subgraph CORE["advance_loans.py"]
    G1{{"G1 _hr_checked: HR of the request's company,<br/>not the borrower (access.refuse, rule id)"}}
    G2{{"G2 borrower Active (check_borrower_active)"}}
    G3{{"G3 proof checks: UTR 6-30 chars / receipt tick + date,<br/>dates not future, not before accept (frappe.throw)"}}
    G4{{"G4 duplicate UTR in this company (US-15)"}}
    G5{{"G5 slip already took the deduction? refuse change (SEC-8)"}}
    SD["_start_deduction (changed): THE gate<br/>G6: payment recorded, or signed slip confirmed (opening rows)<br/>G7: first_open_month(): skips months a submitted slip covers"]
    FM["first_open_month (NEW, replaces _first_month)"]
    RH["release_hold (NEW): checks run BEFORE any write,<br/>then File + slip fields + Additional Salary in one save"]
    RD["open_slip_scan (NEW): G8 HR of company, not borrower<br/>no-store + Access Log"]
  end

  subgraph OPEN["advance_opening.py"]
    ML["_make_live (changed): row with signed=No<br/>goes Live, makes NO Additional Salary"]
    OR["_owed_rows (changed): left join, held rows counted"]
    CF["check_file (changed): 'After confirming: On hold / Deducted'"]
  end

  subgraph DB["Database and files"]
    EA[("Employee Advance<br/>+8 server-only fields (SERVER_FIELDS, G9)")]
    AS[("Additional Salary (submitted)")]
    FILE[("File: private, NOT attached,<br/>owner Administrator, random name")]
    LOG[("Version rows, Comment, Access Log")]
  end

  subgraph READ["Readers (no proof ever leaves)"]
    PG["page() / _payout: payout_state, paid_on, mode, month,<br/>on_hold, slip_confirmed_on only"]
    HM["hr_home_rows: Row 1 'payment not recorded',<br/>Row 2 'N old loans on hold' (count + batch)"]
    FP["file_has_permission (hrms): refuse create on opening EA,<br/>BEFORE the HR-role early return"]
    PF["Print Format 'Loan acknowledgment slip' (HR Manager print right)<br/>Hindi font in the image"]
  end

  D1 --> W1 --> G1 --> G2 --> G3 --> G4 --> G5 --> SD
  D2 --> W2 --> RH
  D3 --> PF
  RH --> G1
  RH --> G2
  RH --> SD
  SD --> FM
  SD --> AS
  SD --> EA
  RH --> FILE
  W3 --> RD --> FILE
  RD --> LOG
  SD --> LOG
  ML --> EA
  OR --> EA
  CF --> EA
  EA --> PG
  EA --> HM
  FILE -.->|"direct URL refused to everyone but Administrator"| FP
  M3 -. "is" .-> SD
  H3 -. "is" .-> RH
  H1 -. "is" .-> ML
  classDef new fill:#fde7c8,stroke:#c2680a,color:#000;
  class D2,D3,W2,W3,FM,RH,RD,PF,FP,ML,OR,CF,SD,W1,D1,PG,HM new;
```

Reading the picture: **no path reaches Additional Salary except through `_start_deduction`** (G6). Accept and the Documents tick no longer call it. The Create-deduction repair door calls it and gets the same gate.

## 3 · Cross-module reach

| Area | Touched? | How (proven by reading) |
|---|---|---|
| `alvoraa_portal/advance_loans.py` | Yes, the core | functions in §4 |
| `advance_opening.py` | Yes | `_make_live` (L1249), `_owed_rows` (L1323), `check_file` preview (L887 area) |
| `advance_access.py` | Yes, one line | `ROWS["HR Manager"]` L66 gains `print`. `PTYPES` already lists `print` (L55). |
| `advance_change.py` (ALV-659) | **No code change.** It refuses a row with no deduction link (`advance_change.py` L135-142), so a held row is already refused. A test pins it (AC in spec). |
| `hr_api.py` | Yes, hot file | three existing wrappers change signature (L3125, L3133, L3142), two new ones. Callers of those three names across the whole repo: `create_advance_deduction` 9 lines in 5 files, `set_advance_documents` 11 lines in 5 files, `record_advance_payment` 14 lines in 5 files (grep -w; includes `docs/slices/175.../http-doors-175.py`, a shot script, not shipped code). Hot-file rule says add rather than change a signature. I change them because the old parameters (`salary_month`, `confirmed`) are what must not exist (SEC-4, R-1) and a leftover would be a back door. All callers are listed in §4. |
| `inbox_api.py` | Yes | `_part_loan_reminders` (L1132) reads `detail.name` |
| `home_api.py` | Reads only | calls `hr_home_rows` (L658) |
| `public/js/employee_advance_loans.js` | Yes | record dialog, slip dialog, buttons, old-loan line (L15) |
| `public/js/ess/portal.js` | Yes | card words (L15331-15340, L15488-15520, L15595), Home route regex L9102, `loan_reminders` L8785 |
| `public/js/ess/next-home.js` | Yes | kind list L164 |
| Print Format | New | §8 |
| `hrms/hrms/alvoraa_employee_documents/employee_documents.py` | Yes, one clause | `hrms/` is a vendored fork tracked in this repo (`git ls-files hrms` returns files) and this module is Alvora's own, not upstream Frappe HR. **Escalation note:** the rule says never edit upstream hrms; this is not upstream code, but the user should say yes once. |
| `hrms` Full and Final (`full_and_final_statement.py` L348-357) | **Read only** | receivable = `paid_amount - (claimed_amount + return_amount)`. Neither new path sets `paid_amount` (inferred; a test proves it). |
| `deploy/Dockerfile` | Yes, one apt line | §7 |
| `alvoraa_goals`, `alvox_compensation`, `erpnext` | No | |
| `tests/` | Yes | §4 |

## 4 · Callers of every function I will change, and the tests that pin today's behaviour

Counts are from `grep -rnw` over `alvoraa_portal/` and `hrms/hrms/alvoraa_employee_documents/` (node_modules excluded), **mentions, not all assertions** (the number on a test file is how many lines name the function, so it is an upper bound on the work).

| Function (file) | Production callers (count) | What changes | Tests that name it (lines per file) |
|---|---|---|---|
| `_start_deduction` (advance_loans) | 3 call sites: `_deduct_at_accept` L928, `set_documents` L1329, `create_deduction` L1499 (+ new: `record_payment`, `release_hold`) | signature `(doc, month, confirmed, how, also)` becomes `(doc, also=None)`; payment/slip gate first; month from `first_open_month`; opening branch | `test_advance_payout_175.py` 1 |
| `_deduct_at_accept` | 1 (`accept_request` L913) | **deleted** | `test_advance_payout_175_qa.py` 1, `test_advance_rules_095.py` 1 |
| `accept_request` | 1 wrapper (`hr_api.accept_my_advance` L3109) | no longer deducts | `test_advance_na_095.py` 16, `test_advance_payout_175.py` 3, `_qa.py` 1, `test_advance_rules_095.py` 2, `test_advance_opening_174.py` 1; JS `portal_advance_payout_175_test.js`, `portal_advance_095_test.js` name the wrapper |
| `set_documents` | 1 wrapper (`hr_api.set_advance_documents` L3125) + JS | no `_start_deduction`, no `confirmed`, no `needs_confirm` | `test_advance_payout_175.py` 20, `_qa.py` 6, `test_advance_hr_payroll_095.py` 8, `test_advance_na_095.py` 5, `test_advance_qa_095.py` 3, `test_loan_reminders_inbox_175.py` 2 |
| `create_deduction` | 1 wrapper (L3142) + JS (`employee_advance_loans.js`) | drops `salary_month`, `confirmed`; needs a payment record | `test_alv625_626_deduction.py` 18, `test_advance_hr_payroll_095.py` 20, `test_advance_change_659.py` 5, `test_advance_na_095.py` 3, plus 1 each in `test_advance_opening_174.py`, `test_advance_payout_175.py`, `_qa.py`; `test_alv625_627_js.py`, `test_advance_qa_095.py` name the wrapper |
| `record_payment` | 1 wrapper (L3133) + JS | new proof arguments; creates the deduction; flips the "make the deduction first" refusal | `test_advance_payout_175.py` 24, `_qa.py` 10 |
| `_first_month` (advance_loans) | 3: L928, L1329 (both deleted), L1600 (`hr_home_rows`, rewritten) | **deleted**, replaced by `first_open_month` | none by name. (The same name in `advance_opening.py` L238 is a different function with 2 callers; untouched.) |
| `_make_live` (advance_opening) | 1 (`confirm_batch` L1181) | no Additional Salary when `alvoraa_open_signed` = 0 | no test names it. `test_advance_opening_174(_qa).py` and `test_old_balances_657(_qa).py` go through `confirm_batch`; they use signed "Yes" by default (`row()` helper, `loan_cells()` helper), the one "No" case is `test_advance_opening_174_qa.py` L305 `test_ac_51...` (checks only that confirm succeeds; still passes, but needs new asserts) |
| `_owed_rows` | 2 callers in `advance_opening` (`owed_today` L1359, `_totals_view` L1383) | left join, held rows included | `test_advance_change_659.py` 6, `_659_qa.py` 2 |
| `_payout` / `payout_state` | 1 caller (`page` L1164) + 34 mentions | meaning changes: worked out from payment record, not the deduction | `test_advance_payout_175.py` 3 + 8, `_qa.py` 1 + 2, `test_advance_na_095.py` 1; JS `portal_advance_payout_175_test.js` 8, `portal_advance_change_659_test.js` 1; also `portal_advance_opening_174_test.js` |
| `hr_home_rows` | 2 production callers (`inbox_api` L1142, `home_api` L658) | Row 1 condition and words; new Row 2 | `test_advance_payout_175.py` 5, `_qa.py` 1, `test_loan_reminders_inbox_175.py` 4, `test_advance_change_659.py` 1; JS `portal_loan_reminders_175_test.js` |
| `check_borrower_active` | 3 in advance_loans (L788, L1324, L1408) | one new `step` for the payment/slip; **one more caller** | `test_advance_hr_payroll_095.py` 2 |
| `file_has_permission` (hrms) | 1 hook (`hooks.py` L790) | one clause before the HR early return | `test_employee_documents_078.py` 2, `test_slice_100_documents.py` 5 (they must stay green: plain advances and Employee Documents keep today's behaviour) |
| `ROWS` (advance_access) | read by `apply_rows` (called from `after_migrate`) | `HR Manager` gains `print` | `test_advance_access_095.py` (names the rights table; not counted) |
| `_status_word`, `page` | `page` 1 wrapper (`get_advance_page`); `_status_word` 2 in `page` | held row says "On hold", new keys | JS: `portal_advance_095_test.js`, `_174_`, `_175_`, `_659_` all mock `get_advance_page` |
| `_fresh`, `_hr_checked` | `_hr_checked` 3 callers (L1315, L1498, L1509) | `_fresh` list grows; `_hr_checked` gains an `opening` switch for the release | indirect |
| `test_portal_security_010.CEILINGS` | 1 entry (`advance_loans.py`: 4) | 4 down to 3 | the test itself |

**Tests that will fail on purpose** (they assert today's unlawful behaviour; I rewrite them to the new rule, never delete): `test_advance_payout_175.py`, `_qa.py`, `test_advance_hr_payroll_095.py`, `test_alv625_626_deduction.py`, `test_advance_na_095.py`, `test_advance_rules_095.py`, `test_advance_qa_095.py`, `test_loan_reminders_inbox_175.py`, `test_advance_change_659.py` (its helper calls `create_deduction`), and JS `portal_advance_payout_175_test.js`, `portal_loan_reminders_175_test.js`, `desk_advance_095_test.js`. **Must stay green:** `test_employee_documents_078.py`, `test_slice_100_documents.py`, `test_advance_opening_174(_qa).py`, `test_old_balances_657(_qa).py`, `test_advance_change_659_657.py`.

## 5 · Personas and HRMS domains

| Who | What changes |
|---|---|
| **HR Manager** (of the request's company, not the borrower) | Gains: proof fields in Record payment, Confirm signed slip, Print slip, two Home rows. Loses: Create deduction's month box and "go on anyway". Cannot deduct anything without proof. |
| **Employee** | Accept deducts nothing. Card says "Waiting for payment" until HR records it, then says date, way and month. A held old loan says "On hold", then the confirm date. Sees no UTR, witness or scan (PRIV-1). No login needed for the paper slip. |
| **Loan Approver** | Gains nothing. Must **not** open the scan (it is not attached, so Frappe's parent rule cannot reach it). Still reads the request doc and so sees the proof fields (accepted by 01c §10). |
| **CXO** | No change, except the owed total now counts held loans. |
| **HR Manager of another company; System Manager only** | No access to the actions or the scan. **System Manager who is also HR Manager sees every company's scan** (existing scope rule `aa._hr_companies`; the user has not yet said yes, spec §18 last row). |

HRMS domains: **payroll** (Additional Salary: timing moves from accept or tick to payment record or slip confirm; first month is the first month not covered by a submitted slip, so the deduction is never put into a closed month); **expenses/advances** (Employee Advance); **org structure** (company scope). **Leavers:** a borrower who is not Active cannot be recorded or released (Q-B), nothing is deducted, Full and Final is by hand. **Full and Final / ALV-654:** unchanged and still wrong for loans; neither new path sets `paid_amount`, so the receivable stays 0 for these rows (inferred; the SEC-9 test checks it). A submitted Payment Entry does set `paid_amount` and ALV-654 stays as 175 recorded it.

## 6 · Verdict on the seven non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Neutral** | Card: the new fields join the existing `get_all` in `page()`; no new query (inferred, measured before and after under AC-84). Home: the slip window query in `hr_home_rows` goes; one grouped query for held rows is added. Record payment adds one slip query (moved, not new) and one duplicate-UTR query on an indexed-by-company set of a few hundred rows (`[estimate]`). Print: one A4 page, 1 to 3 s `[estimate, to be timed]`. Budget 2.5 s p95 on 3G unchanged. |
| Security | **Improves, with one named residual** | One gate where deductions are made (G6), server-side proof checks, new fields closed on every door (`SERVER_FIELDS`), a scan only HR of the company can open, accept insert with `ignore_permissions` removed (4 down to 3). New surface: one upload and one reader, both POST/role-checked. Residual: the gate trusts HR's typed UTR or ticked receipt (decision (b)), and "Yes" typed in the import file skips the hold (decision (c)). |
| Reliability | **Improves** | One transaction for proof + deduction; no savepoint that swallows a failed deduction after accept (that path, `_deduct_at_accept`, is deleted); every check runs before a write; a refused release leaves no File. Risk: a File written to disk cannot roll back with the database, so the file is written **last**, after every check, and a failure after it deletes it (see §9). |
| Scalability | **Neutral** | A few hundred rows once, a few advances a month. No job, no queue, no per-person query in a loop (`hr_home_rows` stays at a bounded number of queries). Month-end: the first-open-month search is a loop of at most a few months, one slip query each (bounded; I will do it as one query with a Python test). |
| Maintainability | **Improves** | Deletes the `how`, `confirmed`, `needs_confirm` and savepoint code, one month rule instead of two, one gate. One cost: a small `if is_opening(doc)` branch in `_start_deduction`. |
| Data integrity | **Improves, one new risk** | The ledger can no longer show a deduction with no payment. New risk: rows already in the unlawful state stay as they are (no patch: OPS-4), and their card keeps today's words (spec §7.5) so the card does not promise "nothing is taken" where something is. `_fresh` must carry the new fields (§0.6). |
| Compliance / privacy | **Improves, more sensitive data** | Counsel answers 1 and 2 become code. New personal data: UTR, receipt facts, a witness's name, a signature or thumbprint image. Controls: PRIV-1 to 4 (§9). Retention (counsel 5 years) and the 50% cap are **out of scope** (the user); the `alvoraa_slip_file` pointer lets a later purge find the scan. |

## 7 · Font: apt line or a shipped file

**Recommendation: one apt line, package `fonts-lohit-deva`, in the existing `USER root` block of `deploy/Dockerfile` (L123-124).**

| | apt `fonts-lohit-deva` | Ship a `.ttf` in `public/` and `@font-face` it |
|---|---|---|
| Proven this session | In a throwaway container from `alvoraa-app:dev-52f54cf` as root: `apt-get update`, install, `fc-list` shows `Lohit Devanagari`, `wkhtmltopdf` made a PDF of a Hindi sentence and the PDF names `Lohit-Devanagari` as an embedded font. Size 78 KB download, 187 KB installed (`apt-cache show`). The alternative `fonts-noto-core` is 12 MB / 42 MB for no gain. | Not tried |
| Risk | Image build needs the Debian mirror in CI (inferred; images are built in GitHub Actions on every push anyway). Image is Debian 13 (proven, `/etc/os-release`). `apt-get update` lists are absent in the image today (proven), so the line must run `update` and clean its lists. | wkhtmltopdf must fetch the font over HTTP from the site's own host name inside the container; fragile (inferred, not tried). A binary font file in git, with its licence to track. |
| Also fixes | Any future Hindi in any PDF | Only this print format |

**Not proven by what I ran:** that conjuncts shape correctly on the printed page. A byte check shows the font is embedded, not that the letters look right. AC-68 (a rendered slip looked at by a person who reads Hindi) stays mandatory. The same Hindi text is machine-drafted and needs a native reader and counsel before a real print (D3, AC-114).
Local proof: install the same package in my local bench container as root for the test print; the Dockerfile line is for dev and production.

## 8 · How the Print Format is shipped in this app (verified)

- No `print_format` folder exists in `alvoraa_portal` today (find returned none). hrms ships its formats as module files: `hrms/hrms/hr/print_format/job_offer/job_offer.json` + `__init__.py` (proven).
- Frappe's migrate syncs `("printing","print_format")` from every installed app's module folders (`frappe/model/sync.py` L28, read in `a175-bench`). The module here is "Alvoraa Portal" (`modules.txt`) and its folder is `alvoraa_portal/alvoraa_portal/alvoraa_portal/` (contains `doctype`, `page`, `report`, `workspace`).
- **Plan:** add `alvoraa_portal/alvoraa_portal/alvoraa_portal/print_format/loan_acknowledgment_slip/` with `__init__.py` and a JSON file (`doc_type: "Employee Advance"`, `standard: "Yes"`, `custom_format: 1`, `print_format_type: "Jinja"`, HTML in the JSON's `html` field). Migrate then installs it everywhere; no `after_migrate` code. **Inferred, not tried:** whether a `standard: Yes` Print Format in this module syncs for a non-developer-mode site. I check this on the local stack first; fallback is `frappe.get_doc(...).insert()` inside `advance_loans.after_migrate` (one more `after_migrate` line, safe to run twice).
- The slip prints from `frm` > Print. Nothing is saved as a File (SEC-12); a test counts Files before and after.
- The `Print` right is not given to HR Manager today (`ROWS` L66). One entry is added; `aa.apply_rows` writes it on migrate.

## 9 · The scan: how it is stored, who reads it, what is logged

1. **Upload.** Desk dialog posts multipart (same pattern as the import page: `frappe.request.files.get("file")`, `advance_opening._read_file` L275) to `release_advance_hold`. Fields: request name, signed date, how, witness. File arrives in the same request.
2. **Checks first, write last (SEC-5).** Order: role and company, not borrower, row on hold, borrower Active; then date, how, witness; then file: size at most 5 MB (read at most 5 MB + 1), type by content (PDF `%PDF-`, JPEG `FF D8 FF`, PNG `89 50 4E 47`). Frappe's `max_file_size` default is 10 MB when a site sets none (`utils/file_manager.py` L212, proven); the `a175` `test_site` has no `max_file_size` (proven). **Production and DTC site configs: not checked.** If one is below 5 MB I use that value and say so in `03`.
3. **One save.** Insert the File: `is_private = 1`, no `attached_to_*`, random name (`frappe.generate_hash`), **no `ignore_permissions`**. Then `frappe.db.set_value("File","<name>","owner","Administrator")`. Then `_start_deduction(doc, also={slip fields, alvoraa_slip_file})`, which makes the Additional Salary and writes the request through `_write` (Version row). Any exception rolls the database back. The file on disk is written by the File insert before the later steps; on a later failure the handler deletes that File (`frappe.delete_doc`) in an `except` and re-raises. A test forces a failure after the insert and counts Files and files under `private/files`.
4. **Reader.** `open_advance_slip(name)` (POST, `_limited`): `_hr_checked`-style checks (HR of the request's company, not the borrower, or Administrator), then `frappe.get_doc("File", <pointer>)`, `get_content()`, `frappe.response["type"]="download"` with `filename` and `filecontent` (the response type exists: `utils/response.py` L98 maps `download` to `as_raw`), `Cache-Control: no-store` through the existing `_no_store()`, and `make_access_log(doctype="File", document=<file name>, file_type=...)` (signature read, `access_log.py` L49). The Access Log row names the File, not the person.
5. **Direct URL.** Frappe's `find_file_by_url` returns only Files the user can read (`file/utils.py` L452-465). With owner = Administrator and no parent, only Administrator can (`file.py` L1010-1048, proven). So the stored URL is refused to the borrower, Loan Approvers, other HR and Guest without any code of ours. A test requests the real URL as each of them.
6. **Sidebar.** `file_has_permission` refuses `create` of a File attached to an opening Employee Advance, placed before the HR early return (§0.2). A File attached by HR out of habit to a plain, non-opening request is unchanged.
7. **PRIV-1.** `page()` and `_payout` add `payout_state`, `paid_on`, `paid_by` (mode), `on_hold`, `slip_confirmed_on` only. The proof fields are not in any `get_all` field list that returns to the employee. Planted-string test per 01c.
8. **PRIV-3.** No UTR, witness, file name or reason goes into any log call or error text. Refusals use `access.refuse` with a rule id and the request name only. Note: memory says every `security.log` was 0 bytes (ALV-391); AC-23 reads the real handler to see whether it works. The audit that does not depend on it is the Version row and the Comment.

## 10 · How each SEC, PRIV and OPS item will be met

| Item | How, in one line |
|---|---|
| **SEC-1** gate | `_start_deduction` first refusal after the kind check: payment recorded (proof fields complete, or a **submitted** Payment Entry via `_payments_of`), or, for an opening row, a confirmed slip. Break test: remove it, the Create-deduction test fails. |
| **SEC-2** hold has no deduction | `_make_live`: for `O_SIGNED == 0` skip the Additional Salary; row still goes Live; plain Loan EMI rows still removed (Q-E). |
| **SEC-3** proof server-side | 8 fields via `_ro`, in `SERVER_FIELDS`; UTR trimmed, upper-cased, 6 to 30 letters and digits; receipt date rules; witness at most 140. One break test per door. |
| **SEC-4** one save, server picks month | `record_payment` calls `_start_deduction` in the same request, no commit, no `confirmed`, no client month. |
| **SEC-5** release | `release_hold` as in §9; checks before writes; row lock via `_hr_checked(opening=True)` then `_fresh`. |
| **SEC-6** scan private, HR only | §9 steps 3 to 5. |
| **SEC-7** sidebar | §9 step 6, before the early return. |
| **SEC-8** change before slip | `record_payment` refuses once a submitted Salary Slip has a Salary Detail whose `additional_salary` is the request's deduction (`salary_detail.json` L204, proven). Deduction month does not move (R-2). |
| **SEC-9** leaver | New `check_borrower_active` step; no deduction; no F&F amount added. |
| **SEC-10** endpoints | POST + `_limited` wrappers; `access.refuse` for permission, `frappe.throw` for validation; CEILINGS 4 to 3 if no `ignore_permissions` (§0.4). |
| **SEC-11** audit | `_write` makes Version rows; release adds a fixed-words Comment; Access Log for scan opens. Tests use `ignore_version=False`. |
| **SEC-12** print | `print` on HR Manager only; no File saved. |
| **PRIV-1** to **PRIV-4** | §9 steps 7, 8; the slip prints least data (01b §5.4); one File per release, pointer kept; counts per company only in the release note. |
| **OPS-1** | The call moves into `record_payment`; no hook or job. |
| **OPS-2** | Print Format, one at a time. |
| **OPS-3, 4, 16** | §12. No patch. |
| **OPS-5, 11** | §9 step 2 and 3. |
| **OPS-6, 12** | §7 and AC-68. |
| **OPS-7** | Not adopted (the user). |
| **OPS-8** | Network-tab reading of `get_advance_page` before and after, on the local stack. |
| **OPS-9** | Row lock + `_fresh` + "already exists" check; no new rate limit. |
| **OPS-10** | No nginx change. |
| **OPS-13** | Version/Comment; nothing sensitive in logs. |
| **OPS-14, 15, 17, 18** | Release steps, §13. |

**Open for the user (new, from reading the code):**
- **Q-G (double deduction at release).** Should `release_hold` refuse when the employee already has a live "Loan EMI" Additional Salary that overlaps the first month? Recommended **yes**, one query, same words style. Costs one query and one refusal. Not in the spec, so it needs the user's yes.
- **Q-H.** Hold both Kinds (Loan and Advance) of old rows? Recommended **yes** (§0.9).
- **Q-I.** One yes for the one-clause edit in `hrms/.../employee_documents.py` (§3).
- Everything else the user already decided is built as decided (D1 to D4, (a) yes, (b) accepted, (c) accepted until counsel Q4, R-1, R-2, Q-F).

## 11 · Proposed approach, step by step (small commits, in this order)

0. **Stack** (§14), baseline run of the 11 test files that touch these functions, to know what fails before I change anything.
1. **Fields.** Eight `_ro` entries in `FIELDS` (`allow_on_submit=1`), add to `SERVER_FIELDS`, fix the `alvoraa_open_signed` label (L222). Test: each door refuses each field.
2. **One month rule and the gate.** `first_open_month`; rewrite `_start_deduction` (gate first, opening branch, no `how`/`confirmed`/`needs_confirm`); update `_fresh`; delete `_first_month`, `_deduct_at_accept`; `accept_request` and `set_documents` stop deducting; `create_deduction` and its wrapper drop month and `confirmed`. Break test the gate.
3. **Record payment.** New proof arguments and checks, duplicate-UTR refusal, leaver step, same-request deduction, change rules, wrapper.
4. **Hold.** `_make_live`, `is_on_hold`, `_owed_rows`, `check_file` preview.
5. **Release and scan.** `_hr_checked(opening=True)`, `release_hold`, `open_slip_scan`, wrappers, `file_has_permission`. Break tests: slip-signed gate, reader permission, File count after a refused release.
6. **Card.** `_payout`, `_status_word`, `page`, `portal.js` words (01b verbatim), the legacy-row exception (§7.5 of the spec).
7. **Desk.** `employee_advance_loans.js`: dialogs, buttons, remove old-loan line L15.
8. **Home.** `hr_home_rows` Row 1, 1b, 2; `inbox_api`, `portal.js` L9102, `next-home.js` L164.
9. **Slip and image.** Print Format, `ROWS` print, Dockerfile line.
10. **Tests and notes.** Rewrite the failing tests, pin test per AC, `CEILINGS` 4 to 3, `03-implementation-notes.md`. Subtract pass at the end.

Every function I change keeps one logical commit. I rebase on `origin/dev` before each commit and read what came in.

## 12 · Release-day counts (read-only; the user runs them; I have run none)

Fieldnames read in code this session: `alvoraa_accepted`, `alvoraa_declined`, `alvoraa_not_accepted`, `alvoraa_opening`, `alvoraa_deduction`, `alvoraa_paid_on`, `alvoraa_open_signed`, `alvoraa_open_state` (values `Draft`, `Sent`, `Live`), stock `paid_amount`, `docstatus`, `company`; `tabPayment Entry Reference` (`reference_doctype`, `reference_name`, `parent`) and `tabPayment Entry.docstatus` as `_payments_of` reads them; `tabSalary Detail.additional_salary` and `tabSalary Slip.docstatus`. I add the Payment Entry test the spec's (a) left out (a submitted Payment Entry is a payment).

```sql
-- (a) accepted, deduction made, no payment recorded
SELECT ea.company, COUNT(*) FROM `tabEmployee Advance` ea
WHERE ea.docstatus = 1 AND ea.alvoraa_accepted = 1 AND ea.alvoraa_declined = 0 AND ea.alvoraa_not_accepted = 0
  AND IFNULL(ea.alvoraa_opening,0) = 0 AND IFNULL(ea.alvoraa_deduction,'') <> ''
  AND ea.alvoraa_paid_on IS NULL
  AND NOT EXISTS (SELECT 1 FROM `tabPayment Entry Reference` r JOIN `tabPayment Entry` p ON p.name = r.parent
                  WHERE r.reference_doctype = 'Employee Advance' AND r.reference_name = ea.name AND p.docstatus = 1)
GROUP BY ea.company;
-- (b) old rows with "No" that already have a live deduction
SELECT company, COUNT(*) FROM `tabEmployee Advance`
WHERE docstatus = 1 AND alvoraa_opening = 1 AND alvoraa_open_state = 'Live' AND alvoraa_open_signed = 0
  AND IFNULL(alvoraa_deduction,'') <> '' GROUP BY company;
-- (c) all old rows with "No" that become On hold (Live only; Draft/Sent are not live yet)
SELECT company, COUNT(*) FROM `tabEmployee Advance`
WHERE docstatus = 1 AND alvoraa_opening = 1 AND alvoraa_open_state = 'Live' AND alvoraa_open_signed = 0 GROUP BY company;
-- (d) of the deductions in (a) and (b), how many a submitted Salary Slip has already taken
--     run once with the (a) filter and once with the (b) filter in place of <FILTER>
SELECT ea.company, COUNT(DISTINCT ea.name) FROM `tabEmployee Advance` ea
JOIN `tabSalary Detail` sd ON sd.additional_salary = ea.alvoraa_deduction
JOIN `tabSalary Slip` ss ON ss.name = sd.parent AND ss.docstatus = 1
WHERE <FILTER> GROUP BY ea.company;
```
**(d) above 0 stops the release** (an employee was already paid less than the law lets; repay is a decision for the user and counsel). Counts go in the release note per company only. Row lists go to that company's HR Manager directly (PRIV-4). Timing: before the next payroll, not on a month-end run (OPS-18).

## 13 · Rollback

- **Before any new row exists** (nobody recorded a payment or released a hold): redeploy the previous image tag with migrations off (confirm the tag exists in the package first, DevOps lesson 20). The eight new fields stay and are ignored. About 7 minutes (last measured 22 Sep, per 07).
- **After rows exist:** the old code would again deduct at accept. Before rolling back: HR told to stop accepting; list every held row and every "accepted, payment not recorded" row (counts and the per-row list to HR). Held old loans stay **un-deducted** under the old code (safe side: the old code deducts only inside `_make_live`, and those rows are already Live). Rows released or paid under the new code keep their valid deduction. It is a hand decision with the user.
- **Data:** a backup with files immediately before the deploy (`bench --site all backup --with-files`, runbook L41 and L176 per 07; command is the user's to approve). No patch writes data (OPS-4), so nothing needs undoing in the database.
- **The font line** is harmless to roll back (the slip would print boxes again; HR must not print real slips then).

## 14 · Local stack

I propose **a new stack `a176-*`**, not re-pointing `a175`.
- Why not re-point: `a175-bench`'s three bind mounts point at `/Users/mac/hr-app/.claude/worktrees/175-loan-one-click-payout/{alvoraa_goals,alvoraa_portal,hrms}` (proven, `docker inspect`). Re-pointing means removing and recreating a container whose worktree is the 175 session's; whether anyone still uses it: **not checked**. It also leaves the 175 worktree un-cleanable.
- Shape (same as `a175`, which is plain `docker run`, no compose file in the slice notes): network `a176net`; `a176-db` (mariadb:10.8), `a176-redis` (redis:alpine), `a176-bench` (image `alvoraa-app:dev-52f54cf`, binds to **this** worktree's three folders, port `127.0.0.1:8176`, which is free: nothing listens, proven by `lsof`), volume `a176-sites`. Seed the site from a read-only dump of `a175`'s `test_site` (cheaper than a fresh install), then `bench --site test_site migrate` (**needs the user's yes**) so ALV-659's fields and mine exist.
- I will not touch `hrlocal-*`, `alv642-*`, `vid100-*`, `e2e603-*`, `a174-*`. `a175-*` I only read. I will also leave `alv659-*`, `a104t-*`, `alv649-*` alone.
- One test run at a time on `a176` `test_site`. Stop the three containers when done.
- Hindi proof: install `fonts-lohit-deva` as root in `a176-bench` for the test print only.

## 15 · Parallel-work check

- **Files I will change and who else is in them.** `advance_loans.py`, `advance_opening.py`, `advance_access.py`, `employee_advance_loans.js`, `hr_api.py`, `inbox_api.py`, `portal.js`, `next-home.js`, `deploy/Dockerfile`, hrms `employee_documents.py`, tests. The work board (`/Users/mac/hr-app/.claude/work-in-progress.md`) has no live row for any of these (its loan row, `095-loans`, is from 7 Dec). I also scanned every worktree for commits ahead of `origin/dev` that touch the four advance files: only `095-loans` (4), `alv585-employee-documents` (2: ALV-625/626 text edits, **not checked whether their content is already in dev**; it looks so, since those sentences are in the file I read), `release-12dec` (1) and `release-2026-12-09b` (1). All old branches. Nothing live.
- **Hot files:** `hr_api.py` (signatures change; every caller is listed in §3 and §4), `portal.js` and `hooks.py` (hooks untouched). `deploy/` is "not part of a feature slice" in `parallel-work.md` §6, so the Dockerfile line needs the user's yes as a one-line change.
- **Plan:** sequence, not split. One person (me) in these files; fetch and read incoming diffs before each commit; the first thing I do at build is fetch.

## 16 · Subtract pass

Removed from the design while writing: a stored "on hold" field (worked out by `is_on_hold`), a second deduction function for old loans (branch inside `_start_deduction`), a Payment Entry cancel hook, a File-permission hook for the reader (Frappe's own rule does it), a custom download route, a font file in git, a new setting, any job. Kept: eight fields, two functions, one Print Format, one apt line.

**Waiting for the user:** approve the strategy, and answer Q-G, Q-H, Q-I and the stack choice. Nothing else is blocked.

## 17 · The user's decision on the strategy, 13 Dec 2026

The user said "yes, go with your recommendations" to the approach and to choices 1–6:

1. **Q-G:** release of an opening-row hold is refused if a manual Loan EMI deduction already overlaps that month. **Yes.**
2. **Q-H:** opening rows of type Advance are held too, not only Loan. **Yes.**
3. **Q-I:** one-clause edit in hrms `alvoraa_employee_documents` `file_has_permission`, refusing create on an opening Employee Advance before the HR-role early return. **Yes.**
4. **Font:** `fonts-lohit-deva` goes in `deploy/Dockerfile` **late**, after the app layers, in its own `USER root` / `USER frappe` pair (DevOps's placement, not the engineer's). **Yes.**
5. **Local stack:** a new `a176-*` stack on port 8176, seeded from a `--single-transaction` dump of a175 `test_site`. **Yes.**
6. **OPS-19 to OPS-25:** accepted as written. **Yes.**

7. **Old-loan months on screen (decided after the round-2 review):** the Desk bar and the employee's card show the months *left*, matching the signed slip and the deduction, not the whole plan that slice 174's prototype showed. **Yes, keep months left.**

8. **Hold until 176 is live (13 Dec 2026):** DTC and Grace accept no new advances AND no new loans, and import no old rows with Signed sheet = No, until slice 176 is on main. No code enforces this; it goes in the release note and to each tenant's HR in writing. **Yes.**

This approves building on the local a176 copy only. It does not approve any push, dev change or deploy.
