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

## §2 Design (11 Dec 2026) - read: worktree 175 HEAD 9c16620f1; `advance_loans.py` there; hrms `employee_payment_entry.py` from sibling worktree alv-644 (HEAD 20a8afc55, not 175's own hrms: it has none). No bench, dev or server touched. Nothing timed.

**Nothing in the design is public, and nothing needs a CDN, new file or new page.** Prototype v2 is one 27 KB HTML file with no images, scripts or links (Fact: `grep -c` = 0); it is a drawing and is not shipped.

- **Weight on a 3G phone (Estimate, not measured):** the employee card is the existing loans card. The change adds a few text fields to the JSON it already gets (paid on, paid by, "waiting for payment" state): tens of bytes. No change to the 2.5 s budget (`nfr-budget.md`). Unknown: the card's real load time today; I did not time it. Ask the test engineer for one timing on the local bench if the user wants a number.
- **Caching (Fact):** `_no_store()` (advance_loans.py L280) already sets `Cache-Control: no-store` on the HR calls and `_locked`. Recommend the card's read call does the same, so "Waiting" never shows after HR or accounts has acted. No server-side cache is added: the status is read from the request (and, for the draft-payment option, from the Payment Entry's docstatus) on each call. One extra read per card view, by primary key. Nothing stored, so nothing to invalidate.
- **Never public:** the amount, the paid date and the Payment Entry name go only to the borrower and HR of that company (same rule as SEC-7 in the file). The Payment Entry name must not be sent to the employee card; show only the state and date. Owner: security agent.
- **Setting screen:** it is one more group on the Company form, Desk only. No public route.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-5 | Card read call sends `no-store`; no new cache | A cached "Waiting" after a payment misleads the employee about money | Employee phones HR about a paid loan | P2 / Recommend | |
| OPS-6 | Send state and date only to the card, never the Payment Entry name or account | Least data to a phone | Account detail on an employee screen | P2 / Recommend | |

Subtract pass: removed a card cache and a page-weight test. Nothing else.

## §3 Requirements (11 Dec 2026) - same sources as §2. Every row is **recommended - awaiting the user's decision** unless it says otherwise.

**Read from code, for the engineer (Fact):**
- `create_deduction` (L1104-1190) has **no commit inside**. It does `row.insert()`, `row.submit()`, `doc.reload()`, `_write(doc)`; `_write` is `doc.save()` (L1053). Nothing commits.
- hrms `get_payment_entry_for_employee` (employee_payment_entry.py L77) has **no commit** and does not insert: it only builds the document. The commit risk is `.insert()` of the Payment Entry and anything hooked to it, which I did not trace.
- **Today the two steps are two separate whitelisted calls** (`set_documents` L1061, `create_deduction` L1104), so two requests, two transactions. The one-click merges them. A Frappe request rolls back on an uncaught exception, so one request is one transaction **only if nothing in the chain catches the error or commits**. The engineer must keep it that way and a test must prove it (make the draft fail, assert no deduction and no "received" tick remain).
- `_hr_checked` (L1038) already takes a row lock with `for_update` on the request. `lapse_unanswered` (L803) commits per row inside its own loop; that is the daily job's own transaction, unrelated.

| ID | Requirement | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-7 | Tick, deduction and (option 2 only) draft payment run in **one request, one transaction**. No `frappe.db.commit()` and no `try/except` that swallows an error in the chain. Test: force the draft to fail, assert nothing was saved. | A tick with no deduction, or a deduction with no payment, is money out of step | Half-done loan, hand repair | P1 / Recommend | |
| OPS-8 | **Idempotent on double click:** take the existing `_hr_checked` row lock first, then re-read "received", "deduction" and the paid fields; a second click gets the existing "already received" message and writes nothing. For option 2 also refuse if a live (docstatus < 2) Payment Entry already references the request. Test with two calls in a row. | Two draft payments for one loan | Duplicate payment accounts might submit | P1 / Recommend | |
| OPS-9 | Option 2 refuses, before writing anything, when the paying account or mode is empty, or the account's company differs from the request's company. No fallback account (lesson 11). Option 1 is the default and needs no account. | Wrong-company payment | Wrong ledger entry | P1 / Recommend | |
| OPS-10 | **No Payment Entry for a tenant that has not chosen option 2.** Default is option 1 (decided by the user, brief). DTC and Grace have 0 GL entries (Q4, user ran it on production) so must stay on option 1; check the stored value is empty or option 1 after migrate. | A first accounting entry on a client who keeps no books here | Wrong books | P1 / Recommend | |
| OPS-11 | **Reminder: reuse the existing `daily` scheduler event** (hooks.py L803, beside `lapse_unanswered`); no new event, queue or worker. One query per company per day: loans with Received and not Returned whose last EMI month is over. It reminds HR; it never ticks, deletes or submits. One bad row is logged and does not stop the rest (copy `lapse_unanswered`). Measure the row count on dev first. Option 2 only: same job also lists drafts older than N days. | Cheapest rung; a Salary Slip hook would fire for every slip in a payroll run | Documents never returned | P2 / Recommend | |
| OPS-12 | **Logging:** who ticked and who recorded the payment are already in the document's Version row (`_write` saves through `doc.save()`, L1053). Add nothing else. Refusals go through the existing `access.refuse(...)`. **Security logs hold counts only, no names, amounts or account numbers.** | Logs without personal data (baseline) | PII in logs | P2 / Recommend | |
| OPS-13 | **Migration:** the new Company setting and the Employee Advance fields (paid on, paid by) are Custom Fields added in the existing `after_migrate` via `create_custom_fields(FIELDS)` (advance_loans.py L243-247), so `bench migrate` adds them on every tenant. No patch. Dry-run migrate on a copy (`REHEARSAL.md`) on dev first. Read the fields back on one dev and one production tenant after deploy. Existing rows get empty paid fields: show "not recorded", do not backfill. | Rung "configuration"; same path loan policy already uses | Missing field breaks the card | P1 / Recommend | |
| OPS-14 | **Rollback:** redeploy the previous image tag with migrations off (lesson 20), after confirming that tag exists in the package pulled from. Custom Fields stay, harmless. Option 2 drafts already made stay and are deleted by hand. Measure the real rollback time; do not quote 7 minutes (lesson 22). | Reversibility | No way back | P1 / Recommend | |
| OPS-15 | **Monitoring:** after deploy, one check per tenant that the daily job ran (Scheduled Job Log) and Error Log has no "Advance" entries. No new alert, no new dashboard. | Smallest thing that shows it works | Silent reminder failure | P3 / Recommend | |
| OPS-16 | Option 2 and slice 174 opening balances: a Payment Entry must never be made for an opening balance. Engineer and slice 174 agree one marker field; test both. 174 is not on dev, so this cannot be tested yet. | Money for a loan paid years ago | False payment | P1 / Recommend | |

**Unknown (could not check):** whether Payment Entry insert hooks commit anywhere (not traced); the real card load time; the row count the daily reminder query returns. **Left behind:** nothing but this file edited; no commit.

Subtract pass: removed a lock table, a job queue and an alert rule. Nothing else.

## Decision (11 Dec 2026, the user: "go with your recommendations")
OPS-5 to OPS-16 adopted as recommended.

## §4 Strategy (11 Dec 2026) - read: worktree 175 (branch slice/175-loan-one-click-payout, HEAD 86b040418), `00-impact-analysis.md`, `02-functional-spec.md` "Decisions taken", this file §1-3, `advance_loans.py` after_migrate (L243-247). No bench, dev or server touched; nothing run. Not read: 174's code again (the engineer's account of it is quoted, not re-checked). Fact: `docker ps` shows `a174-*` containers only; no `a175-*` stack exists yet.

**Bad news first (P1): slice 174 is on no remote branch (`git branch -r --contains 07d170ac8` printed nothing) and is still being fixed, so 175's SEC-2 / OPS-16 guard cannot be tested until it lands.**

- **Image, Compose, nginx, hooks, patches: none.** Agree with the engineer (Fact: plan says no `hooks.py`, no scheduler event, no queue). The daily reminder job of §1/OPS-11 is gone (user decision), so the only "run" change is 3 Custom Fields.
- **Install order:** 174 on dev, then 175 rebased on `origin/dev`, then local tests, then (user's word) dev, then main. On deploy: image, `bench migrate` (adds the fields via `after_migrate` `create_custom_fields(FIELDS)`), restart. No patch, no order inside migrate beyond the field order below.
- **Migration risk, 3 Custom Fields (Employee Advance `alvoraa_paid_on`, `alvoraa_paid_by`; Company `alvoraa_payout_mode`):** low. Adds columns, no backfill, no rewrite of rows; same path the loan policy fields use. Risk is field **order**, not data: both slices use `insert_after=DEDUCTION`. Agree with the engineer: 175's two fields go **after** 174's block in the same `FIELDS["Employee Advance"]` list, so Paid on sits before 174's hidden "Brought in from earlier records" section (Inference: the later field lands directly after `DEDUCTION`; not run). Recommend the test reads the order back from the meta after a **fresh-site migrate** and again after a **second migrate** (does a rerun move it?). Recommend `Company.alvoraa_payout_mode` default empty and the card treats empty as "HR records the paid date" (OPS-10: nothing to do for DTC and Grace).
- **Build order with 174: DISAGREE with the engineer's second option, AGREE with waiting.** Building on 174's branch is cheap now but the engineer's own rebase-onto risk is real (174 "is still being fixed", its SHA moved to `07d170ac8`, rounds are being added), and the `portal.js` card line is a true text conflict. Recommend: do **not** start building on 174's branch. Meanwhile 175 may write only what 174 does not touch (the new tests, `hr_home_rows`, `record_payment`'s pure checks) **only if the user wants to save time**; expect to redo the card block after the rebase. Default: wait for 174 on dev.
- **Version pinning:** the engineer read frappe 16.35.0, erpnext 16.36.0 and hrms `17.0.0-dev` from the `a174-bench` mount (a repo copy, not a tag). That is **not** proof of what dev or production run. Recommend: before dev deploy, read the three versions from the dev container (user's word needed) and compare to the pin file `.image.dev.env`. 175 adds no dependency and no new app.
- **New a175 stack:** one more bench + db + redis is about 975 MB of the Mac's 7.75 GB Docker memory (Measured 19 Nov 2026, lesson 24; not re-measured today). With `a174-*` running, check `docker stats` first; do not stop `a174-*` (not ours). Recommend a175 only when 174 is on dev and the rebase is done; before then there is nothing to test that 174's stack cannot show. Disk: read `docker system df` before the build.
- **CI gates:** existing only: `check_app_integrity.py` (no doctype redefined: 175 adds Custom Fields only), `check_api_paths.py` (new whitelisted `record_advance_payment`), the static checks in `ci.yml`, DOM tests (add the new JS test to `scripts/run_dom_tests.js`; engineer's one-line append, agreed). No new gate. Add one test, not a script: a refused call on an opening row for each new entry point (after rebase).
- **Where I AGREE:** no commit inside the chain (grep: one `frappe.db.commit()`, in `lapse_unanswered` only); second-click re-read with `for_update=True` (a good catch of §0.2); savepoint on the accept path letting DB errors rise; `create_deduction` signature unchanged (it stays the fallback). **Where I DISAGREE:** (1) only the build-order second option, above. (2) The 21 existing `set_documents` test calls: engineer says update one by one; fine, but recommend the user sees the count of tests changed vs deleted in the review (it must be 21 changed, 0 deleted). (3) The setting with one real option in R1 is inert config; I would cut it (rung: already there), but the user decided Q-7, so I leave it **Consider**.

| ID | Recommendation | Level | Decision |
|---|---|---|---|
| OPS-17 | Wait for 174 on dev; build 175 on `origin/dev`, not on 174's branch | P2 / Recommend | |
| OPS-18 | 175's Employee Advance fields go after 174's block in the same list; test reads field order after first and second migrate | P1 / Recommend | |
| OPS-19 | Read frappe, erpnext, hrms versions from the dev container before the dev deploy; compare to the pin file | P2 / Recommend | |
| OPS-20 | a175 stack only after 174 is on dev; check `docker stats` and `docker system df` first; never touch `a174-*` | P3 / Recommend | |
| OPS-21 | No new CI gate; add the opening-row refusal test per new entry point | P2 / Recommend | |

Subtract pass: dropped a patch for the new fields, a new CI script and a staging copy of the stack. Nothing else. Left behind: this section only; no commit.
