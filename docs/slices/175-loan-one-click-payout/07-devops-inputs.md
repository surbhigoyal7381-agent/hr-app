# 175 loan one-click payout - DevOps inputs

## §1 Brief (11 Dec 2026) - read: worktree 175, origin/dev 9bca6f694, files only. No bench, dev or server touched.

**Red flag first (P1): this moves money, and a wrong or empty account setting makes a wrong draft.** Nothing here was run; all of it is read from code.

**What it adds to run (Fact, advance_loans.py):**
- `set_documents(received=1)` (line 1061) is a whitelisted call, not a doc hook. Recommend the new step goes inside it, in the same request. No new hook on save. The existing Payment Entry `validate` hook (`refuse_payment_before_accept`, line 1316) already runs on the draft and refuses it if the request is not accepted or documents are missing.
- Reminder after the last EMI slip: cheapest rung is the existing daily job list (hooks.py line 803, beside `lapse_unanswered`). One query per day for loans with Received and not Returned whose last EMI month is over. No Salary Slip submit hook (it fires for every slip, a payroll run is 1,000-2,000 of them). Needs a measured count first.
- New: one per-company setting (paying account, mode of payment). No new container, queue, worker or app.

**Run cost (Estimate):** about 3-5 extra writes per tick, a few per month per company. Negligible. One daily query for the reminder.

**Risks, each with what to ask:**
| Risk | Level | Ask |
|---|---|---|
| Account or mode empty, or from another company | P1 | Refuse with a plain message before writing anything. No fallback account (lesson 11). Check the account's company equals the loan's company. |
| Tenant keeps no accounts in Alvora (DTC: **not checked**) | P1 | Tenant with no chart of accounts must see no button, not an error. Needs a read-only check of DTC and Grace on dev, with your word. |
| Payment draft and deduction not together | P1 | One request, one transaction: if the Payment Entry fails, the deduction must not stay. `create_deduction` may commit inside; engineer must read it. Say so in the strategy. |
| Double click or retry | P1 | Existing guards help: "already received" throw (line 1081), "deduction already exists" (line 1127). Add: one live Payment Entry per request, row lock as `_locked` does. |
| Draft left lying around | P2 | Daily list of drafts older than N days to HR; never auto-delete or auto-submit. Accounts submit by hand. |
| Permissions | P1 | HR creating a Payment Entry needs Accounts rights. Do not use `ignore_permissions` for a wider scope than this one document; write refusals to the security log. Owner: security agent. |
| Slice 174 opening balances | P1 | They must never get a Payment Entry. Slice 174 is not on dev, so the guard cannot be tested yet. Engineer to agree one marker field with 174, and a test on both. |
| Unsubmit or cancel of the draft | P3 | If accounts delete the draft, HR can click again: define that on purpose. |

**Rollout:** local, then dev, then main, each on your word. Patch-free if the setting is a new field (migrate adds it). Rollback is redeploying the previous tag; drafts already made stay and need hand deletion.

**Subtract pass:** removed a Salary Slip hook and a retry queue. Nothing else.

| ID | Recommendation | Decision |
|---|---|---|
| OPS-1 | Put the step inside `set_documents`, no new hook | |
| OPS-2 | Reminder in the existing daily job, not a Salary Slip hook | |
| OPS-3 | Read-only check of DTC and Grace accounts setup before design | |
| OPS-4 | Refuse with a message on empty or wrong-company account | |
