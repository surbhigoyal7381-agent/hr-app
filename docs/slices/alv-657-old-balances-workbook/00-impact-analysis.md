# ALV-657: the old-balances workbook (impact analysis)

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-657`, branch `slice/alv-657-old-balances-workbook`, built on `origin/dev` at `28ccf62e1`.
Risk tier: 1 (pay, money, who may change what). The strategy was approved by Surbhi in the brief; this file records what was built against it.

## What changes, in plain words

Slice 174 brings old loans and advances in from a 9-column file. This slice makes the file a workbook with three sheets
(Loans and advances, Loss recovery, Incentives). It adds one way to find a person (device ID first, name must agree).
It adds two kinds of rows that become Additional Salary. Check, Send and Confirm stay one batch. The second person types one total.

## Cost ladder (no-over-engineering)

| Rung | Verdict |
|---|---|
| Already there | Slice 174's importer, screen, guards and tests. Reused, not copied. |
| Configuration | Not enough: the file shape and the matching are code. |
| Customisation | Used. Five Custom Fields on Additional Salary (batch, state, first month, sent on, note), the same names 174 uses on Employee Advance. One doc hook (the door). |
| New code | Used, inside `advance_opening.py`. No new file. |
| New DocType | **Rejected.** A Draft Additional Salary is already the final record; Confirm only submits it. A batch header DocType would duplicate state that 174 keeps on the rows. |
| New app | No. |

Why not keep the pending rows in JSON on the Employee Advance rows? A batch with no loan row (loss recovery only) would have nowhere to live.

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    P["Desk page old_loans_and_advances.js (changed: help text, per-sheet counts, grand total rule)"]
  end
  subgraph Server["alvoraa_portal.advance_opening (changed)"]
    T["template() - builds blank workbook (changed)"]
    C["check_file() - reads 3 sheets, resolves people, checks, saves Drafts (changed)"]
    S["send_batch() (changed: also Additional Salary Drafts)"]
    K["confirm_batch() - total = loans + loss + incentives (changed)"]
    G["guard_batch_row() - door on Additional Salary (new)"]
  end
  subgraph Data
    EA["Employee Advance rows with alvoraa_opening (unchanged shape)"]
    AS["Additional Salary Draft rows + 5 Custom Fields (new fields)"]
    AL["Access Log: counts only (changed: per-sheet counts)"]
  end
  P -->|"POST file + first month"| C
  P -->|"POST"| T
  P -->|"POST batch"| S
  P -->|"POST batch + one total"| K
  C -->|"role HR Manager checked first"| EA
  C --> AS
  K -->|"role Loan Approver checked first; second person; ONE transaction"| EA
  K --> AS
  AS -->|"validate / on_trash hook"| G
  C --> AL
  K --> AL
```

Where the checks sit: HR Manager role at `template`, `check_file`, `send_batch`, `delete_draft` (`_hr_scope`); Loan Approver at `confirm_batch`
(`_approver_scope`) plus not-the-importer, not-in-the-batch, three-wrong-totals lock; `guard_batch_row` on every Additional Salary save or delete that
carries a batch id (also reads the row before the save, so clearing the id does not release it).

## Flowchart (plain words)

```mermaid
flowchart TD
  A["HR Manager downloads the blank workbook"] --> B["Fills the sheets he needs and picks the first deduction month"]
  B --> C{"Does every row of every sheet pass?"}
  C -->|"no"| D["Nothing is saved. Every refused row is listed with sheet, row, name, device, what to fix"] --> B
  C -->|"yes"| E["Saved as a draft batch. Nobody is deducted yet"]
  E --> F{"HR Manager sends it, deletes it, or does nothing"}
  F -->|"deletes"| G["All draft rows are removed. Nothing else changed"]
  F -->|"does nothing"| F2["The draft waits. Nobody is deducted"]
  F -->|"sends"| H["A different Loan Approver of every company in it sees the batch"]
  H --> I{"Types the one total from the old books"}
  I -->|"wrong"| J["Nothing changes. Three wrong totals lock confirming for an hour"] --> H
  I -->|"right, but a row no longer passes"| K["Nothing goes live. HR deletes the draft and uploads again"]
  I -->|"right"| L["In one step: plain Loan EMI / Advance Recovery removed, loan deductions, loss recoveries and incentives go live"]
  L --> M["Salary slips pick them up from the first deduction month"]
```

The importer, a person in the batch, and anyone without the right role cannot confirm. The employee is told nothing (PRIV-3).

## State diagram (the batch, one state for all three kinds of row)

```mermaid
stateDiagram-v2
  [*] --> Draft: HR Manager Check passes (every row of every sheet)
  Draft --> Sent: importer sends (rows re-checked)
  Draft --> [*]: importer deletes
  Sent --> [*]: importer deletes
  Sent --> Live: other Loan Approver types the right total (one transaction)
  Live --> [*]
```
Refused in every state: a hand edit, submit or delete of a Draft or Sent Additional Salary row (guard_batch_row); confirming by the importer or a person in the batch; confirming a batch already Live.

## Impact

**Callers.** `grep -rn "advance_opening"` on this worktree: 9 files (`hooks.py` not among them before this change; `advance_loans.py` 1 reference in a docstring; the Desk page JS; tests `test_advance_opening_174.py`, `test_advance_opening_174_qa.py`, `test_advance_payout_175_qa.py`; `scripts/run_dom_tests.js`; `portal_advance_opening_174_test.js`). `ao.COLUMNS`, `ao._parse` and `xl()` were used by the two 174 test files only; both updated. Nothing outside the slice calls `_assess`/`_batch_rows`/`_items`.

**Cross-module.** hrms Additional Salary gets 5 Custom Fields and 2 hooks (validate, on_trash). Payroll reads only submitted Additional Salary, so a Draft is never paid. No change to hrms or erpnext source. alvoraa_goals, compensation: none.

**Personas.** HR Manager: new workbook and clearer refusals. Loan Approver: confirms one grand total; sees counts per sheet, never amounts. CXO: owed totals unchanged (loss recovery and incentives are not in the owed-loans list). Employee: told nothing; sees the loan card as before.

**HRMS domain.** Payroll (Additional Salary recurring and one-time), loans and advances (095/174). Not leave, attendance or appraisal.

| Dimension | Verdict | One line |
|---|---|---|
| Performance | neutral | One extra person query, one overlap query and one Additional Salary read per request; set-based, no loop of queries. Up to 1000 rows a sheet. |
| Security | improves | Matching can no longer be fooled by a name; the Draft rows are behind the same second-person door as 174's. |
| Reliability | neutral | One transaction at Confirm; a failed row rolls back everything. |
| Scalability | neutral | Bounded by 1000 rows a sheet and 2 MB. |
| Maintainability | neutral | One matching helper for three sheets; one `_assess` with a group per kind. |
| Data integrity | improves | Name and device must agree; loss and incentive overlaps are refused, never auto-removed. |
| Compliance / privacy | neutral | Access Log holds counts only. **Corrected 12 Dec 2026 (fix round 1):** pending rows are hidden from everyone except the Administrator by permission hooks (`hooks.py`), so HR User, HR Manager and System Manager cannot read them before Confirm; a System Manager is refused at Confirm. The earlier text here said HR roles could read draft rows; that is no longer true. |

**Parallel-work check.** Files changed: `advance_opening.py`, `advance_loans.py` (FIELDS only), `hooks.py` (one `doc_events` entry), the Desk page JS, two 174 test files, one new test file. Other sessions: the 174 worktree (`174-loan-opening-balance`, branch `fix/alv-647-exc-id-false-alarm`) is the same code on an older commit; I built on `origin/dev`. `hooks.py` is a hot file: the edit is one dictionary entry.

## Decisions to confirm

1. The two salary components `Loss Recovery` and `Incentive` are **not created by the app**. If missing or the wrong kind the file is refused with a plain reason. Creating them on migrate is a one-line addition if wanted.
2. Incentive must be an Earning with "Depends on Payment Days" off (same rule as 095 for the loan components), so a part-month does not shrink it.
3. A person with no device ID and a name written in another script: the name is compared as lowercase words when it has no a-z or digits.
4. Only `.xlsx` is accepted now. A CSV cannot hold three sheets.
