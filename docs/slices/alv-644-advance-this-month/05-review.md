# ALV-644 quick review: an advance comes off this month's salary

**Verdict: SHIP.** This means it is ready to show you for approval. It does not mean it may be pushed. The advance wording and the HR pop-up now say this month, loans still say next month, and the server needed no change. Nothing blocks it. One P3 is below for you to decide on.

Where I looked: worktree `.claude/worktrees/alv-644`, commit 8765ea24e, sitting directly on origin/dev 8d91f621d. No one else's commits came in.

There was no impact analysis, spec or test report for this quick fix. This is a focused review of one commit, not a full slice review.

## Findings
- **P3 – the screen promises "this month", but the slip may already be done** (inferred from advance_loans.py:1147-1164).
  - What happens: an employee asks for an advance late in the month, after HR has already submitted that month's slip. The portal still says "this month's salary (December 2026)".
  - HR's pop-up then opens on December and shows the warning that a slip is already submitted.
  - If HR picks next month, the employee was told the wrong month until a deduction is made. After that, the page shows the real month from `deduct_from`.
  - Why it is only P3: this is what the policy says. The server warns HR, and fixing it properly is the per-company setting in ALV-644.
- **P4 – three comments are out of date.** Comments only, behaviour is not affected:
  - portal.js:15028 still says "Deductions start NEXT month".
  - The header of desk_advance_095_test.js:3 still says the pop-up "opens on NEXT month".
  - The test name in test_advance_na_095.py:353 still says "default_month_is_next_month".

## What you asked me to check
1. **Wording (proven by grep across alvoraa_portal for .py, .js, .html and .csv files).**
   - No advance-facing text still says next month.
   - The loan lines still say next month: portal.js:15183 (cost line) and :15372 (EMI starts).
   - Neither hi.csv nor portal.js has a Hindi version of the old or new advance lines. So there is nothing stale, but these lines show in English in Hindi too. That was already true before this commit.
   - The only bell or server text about months is the slip-submitted warning, "Or go back and choose next month". It is still correct.
2. **Server create_deduction, advance_loans.py:1142-1179 (proven by reading it).**
   - It already accepts this month.
   - It refuses anything before last month.
   - It refuses last month if a slip exists.
   - It warns for this month if a slip is already submitted, and the advance wording of that warning is right.
   - A new joiner's date is pushed to the joining date.
   - Nothing in it assumes next month.
3. **Time zone and year end.**
   - `this_month` comes from the site date and is tested on 31 Dec and 1 Jan (test_advance_na_095.py:597).
   - The pop-up uses `frappe.datetime.get_today()`, which is the user's time zone. Near midnight it could be one month off from the server. That is harmless: the server takes last month, this month and later, and HR can edit the field. This is inferred, not run.
4. **Other tests that might now fail.**
   - test_alv625_626_deduction.py works out its own months and does not rely on the default (read).
   - No other test checks for next month on an advance (grep).
   - I ran `node tests/portal_advance_095_test.js`: 156 passed, 0 failed.
   - I ran `node tests/desk_advance_095_test.js`: 16 passed, 0 failed.
   - **The Python suite was not run.** Its result is not checked.
   - I did not break the code to watch the tests fail. I infer they would catch a wrong month, because they check exact month labels and this month and next month give different labels.

## What to delete
Nothing. It is one new server field, two small helpers and a check for advance or loan in the pop-up. That is the least this needs.

## What was done well
- The month label comes from the server, with the phone's date only as a fallback. This keeps the earlier P4 fix.
- A loan case was added to both JS tests, so a wrong switch of loan text would be caught.

## Subtract pass
I removed a paragraph that repeated the server checks. Nothing else could go.
