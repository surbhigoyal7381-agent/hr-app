# ALV-659: change the monthly amount, impact analysis and strategy (pieces A and B)

**Built on:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, origin/dev `29a808166` (fetched 12 Dec 2026: nothing new came in).
**Spec:** `00-assessment.md` in this folder. Decisions D1 to D5 are the user's (given through the assessment's recommendations).
**Tier:** 1 (money, who may change what). **Stage:** local only. Nothing pushed.

## What the user sees, in one worked example

Ravi: loan of Rs 30,000, 6 months, reducing balance, EMI Rs 5,176, Feb to Jul. Two months are over. HR (Kavita) opens his request, presses **Change monthly amount**, types 8 months and the note "Agreed by Mr Rao on 5 Dec". The dialog says: *Still owed Rs 20,704. New: Rs 2,588 a month for 8 months.* She saves. His loan page now says "2 of 10 paid, Rs 2,588 a month, still to pay back Rs 20,704, last EMI Nov 2027". He gets one bell notice: "Your monthly amount is now Rs 2,588, ending in Nov 2027."

## Workflow flowchart (plain words)

```mermaid
flowchart TD
  A[Employee asks HR for a smaller or bigger amount] --> B[Management agrees: who and when]
  B --> C{HR Manager of the company?}
  C -->|No| X[Refused. A line goes in the security log]
  C -->|Yes| D{What is it?}
  D -->|A loan or advance with a request| E[Open the request, press Change monthly amount]
  D -->|Loss recovery or a plain deduction| F[Open the deduction, press Change monthly amount]
  E --> G[Type months or amount, choose this month or next, write the note]
  F --> G
  G --> H{Anything still owed?}
  H -->|No, finished or switched off| Y[Refused: nothing is left to collect]
  H -->|Yes| I{This month chosen and a slip already made?}
  I -->|Yes| Z[Refused: choose next month]
  I -->|No| J{Does it end after the person leaves?}
  J -->|Yes| W[Refused: choose fewer months or a bigger amount]
  J -->|No| K[Dialog shows what is owed and the new schedule]
  K --> L{HR saves?}
  L -->|No or closes it| M[Nothing was written]
  L -->|Yes| N[One step: old row off, new row on, closing row if uneven. Money rows change here]
  N --> O{Request?}
  O -->|Yes| P[Request now reads the new schedule. Employee gets ONE bell notice]
  O -->|No| Q[Comment on both rows says who and why]
  N -->|Any step fails| R[Everything undone: the old row keeps running]
```

One line per step. **HR Manager acts; nobody else waits on anyone.** The employee does not act: they only read the new card and the bell. If the employee leaves later, the leaver balance already reads the new schedule. If HR presses twice, the second press is refused (the old row is switched off). If the employee does not read the notice, nothing is blocked: the amount on the slip is what counts.

## State diagram (the money rows)

```mermaid
stateDiagram-v2
  [*] --> Running: deduction submitted
  Running --> Switched_off: HR Manager changes the amount (server checks role, note, slip, leaver)
  Switched_off --> [*]
  Running --> Cancelled: cancelled by hand (request let go, 095)
  [*] --> NewRunning: made by the change, from the start month
  NewRunning --> Finished: last month is over
  NewRunning --> Switched_off: changed again
  Finished --> [*]
```

Refused, and by which check: change on a finished or switched-off row (`_live_row`, `loan["closed"]`); change by a non-HR-Manager or another company (`_locked`, security-log line); no note (`_need_note`); this month with a slip made (`_plan`); a schedule past the relieving date (`_plan`); Create deduction after the new row was cancelled (`_start_deduction`, `alvoraa_emi_changed_on`); amend of the new row (`refuse_amend_of_loan_deduction`, unchanged).

## Architecture diagram (new = N, changed = C, unchanged = U)

```mermaid
flowchart LR
  subgraph Desk
    J1[change_monthly_amount.js N: dialog on Additional Salary and Employee Advance]
    J2[employee_advance_loans.js C: two button lines]
  end
  subgraph Portal
    P1[portal.js C: loan card for a changed schedule]
    P2[notices.py U: bell finds the notice by is_notice_text]
  end
  H[hr_api.py C: preview_monthly_amount, change_monthly_amount. POST, rate limited]
  AC[advance_change.py N: role check, note, slip, leaver, working-out, one transaction]
  AL[advance_loans.py C: _loan_row, _opening_row, open_loans, page, two fields, notice prefix, Create deduction guard]
  AO[advance_opening.py C: owed list reads the new field and a wider date]
  AS[(Additional Salary U: hrms rows)]
  EA[(Employee Advance C: 2 hidden fields)]
  SL[Salary slip and pay report U: loan_amounts skips disabled rows]
  J1 -->|doctype, name, months or amount, start| H
  J2 --> J1
  H -->|CHECK: HR Manager of the company, not own record, note| AC
  AC -->|disable old, insert and submit new rows| AS
  AC -->|set_value + save link| EA
  AC -->|notice after commit| P2
  EA --> AL
  AL --> P1
  AL --> AO
  AS --> SL
```

Where the guards sit: `_locked` (role and company, server side), `_need_note`, `_plan`, `_live_row` (all in `advance_change.py`); `guard_server_fields` (the two new fields are in `SERVER_FIELDS`, so no REST write can set them). The Desk button is only a convenience.

## Cost ladder

Rung: **new code** in a new module, plus **two hidden Custom Fields** on Employee Advance. Cheaper rungs rejected: configuration cannot change a submitted schedule; the by-hand workaround (disable, make a new row) leaves the loan page, the one-loan rule, the owed list and the leaver balance on the old figures (the whole reason for this ticket). No new DocType: hrms' Additional Salary and the existing request carry everything. The new module is separate from `advance_loans.py` (1,700 lines, and ALV-657 is editing it) so the rebase is small.

Why two fields and not only `alvoraa_open_paid` (slice 174's "months paid before"): `open_paid` is reused for the months paid before the change. But a split that does not divide evenly needs a last-month amount (`alvoraa_final_emi`), and a loan changed before any month was paid has `open_paid` 0 and no last-month amount, so it looks the same as an unchanged loan. `alvoraa_emi_changed_on` is the marker the page, the card and the Create-deduction guard need. Both are hidden and in `SERVER_FIELDS`.

## Impact

**Callers of `_loan_row`:** `advance_loans.open_loans`, `advance_loans.page`, `advance_opening._assess`, `advance_opening._owed_rows` (grep on this tree: 4 calls outside the function). `_opening_row` has 1 caller (`_loan_row`). All four feed the new field names. For a never-changed request every new term is 0, so the old answer is unchanged (proven by the 23 existing 095 payroll tests and the 174 and 175 modules).

| Persona | Effect |
|---|---|
| HR Manager | One button and one dialog. Only they can use it, with a note. |
| Employee | Loan card shows the new figures; one bell notice with the amount. |
| CXO | Owed-today totals and the leaver balance become right. |

| Dimension | Verdict |
|---|---|
| Performance | Neutral. 2 to 4 writes per change; no new query on any page. The owed list reads one more column. |
| Security | Improves on the workaround. Role, company, note, own-record rule, security-log refusals. Two new server-owned fields. |
| Reliability | Improves. One savepoint: the old row stays on if any step fails. |
| Scalability | Neutral. |
| Maintainability | Neutral. One new module; 4 small edits in `advance_loans.py`, 2 in `advance_opening.py`. |
| Data integrity | Improves. Page, one-loan rule, owed list and leaver balance read one schedule. Risk: a hand-made one-time row in the month after a plain deduction ends is counted as its closing row (shown in the dialog). |
| Compliance and privacy | Neutral. The bell notice carries the amount on purpose (the user's wording). The other 095 notices never carry one. It goes only to the employee. No personal data in logs. |

## Parallel-work check

Files changed that others touch: `advance_loans.py` and `advance_opening.py` (the ALV-657 branch adds fields and edits `advance_opening.py`), `hooks.py` (hot file, one line). Plan: edits kept to a few lines each; rebase later; the ALV-657 "pending import batch owns the row" check is NOT built here because its field does not exist on this tree.

## Decisions I made that the user should know

1. **Slip rule.** A slip already made for the start month is a hard refusal, not the ALV-625 "go on anyway" warning. Going on would take the old EMI this month and then count the month as unpaid.
2. **This month's slip not made yet, and next month chosen.** Allowed. This month's old EMI is not taken (old row off), so it is spread into the new months. The dialog says so.
3. **Closing row.** An amount typed gives whole months plus the rest in one more last month (smaller). Months typed gives the EMI rounded up, the last month smaller. The closing row is one-time, in the month after the recurring row ends.
