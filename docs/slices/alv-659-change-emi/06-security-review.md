# ALV-659 · Security and privacy review: HR changes the monthly amount

**Reviewed:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, HEAD `f34b6d515`, against base `c7458e300` (origin/dev; `git log HEAD..origin/dev` was empty on 12 Dec 2026). ALV-657 read at `417843bdc` (`slice/alv-657-old-balances-workbook`).
**Tier:** 1 (money, who may change what). **Reviewer:** `hrms-security-privacy-engineer`, 12 Dec 2026.
**Ran:** only on the `alv659-*` stack (it mounts this worktree; checked by md5 of `advance_change.py`). Frappe 16.35.0. I started the stack and stopped it again afterwards. No code was changed, nothing was pushed.

> **Who wrote the requirements.** This slice has no `01c`. I derived the requirement list below from slice 095's `01c` myself, in this review. So the same person wrote the list and judged it (lesson 6). **Please have a second person check the derivation in §2**, mainly which 095 items I counted as "applies".

Labels: **proven-code** (I read the line) · **proven-run** (I ran it and read the output) · **proven-test** (a test exists, the tester watched it fail when the code was broken, and I read the test) · **inferred** · **not checked**.

---

## 1 · Verdict: SHIP WITH CONDITIONS. No Blocker. Four P2 items, each to be fixed or accepted in writing before release.

1. **P2: the "1 to 120 months" cap only works when HR types a number of months. Typing an amount skips it.** HR can type ₹1 a month. A ₹20,704 balance then becomes 20,704 monthly deductions, with the last one in the year 3752. That is a write-off that looks like a normal schedule. One HR Manager can do it alone. (F1)
2. **P2: the change overwrites the old schedule on the request with no history row.** For an old loan brought in by slice 174, this erases the "months paid before Alvora" figure that the second person confirmed. (F2)
3. **P2: after ALV-657 is merged, the button will fail on a confirmed (Live) imported loss recovery.** It fails safe: nothing changes. But it means piece A will not work for the rows the assessment says it covers. Rows still waiting for confirmation are already safe. (F3)
4. **P2 (needs the user, and counsel later): HR can now raise an amount up to the whole balance in one month, and nothing checks the Code on Wages 50% cap.** This is the open counsel question C-1 from slice 095, made a little wider. (F4)

The core controls hold:
- Only an HR Manager of the company can change an amount. This is checked on the server, on both doors, for both preview and change.
- An HR Manager cannot change their own loan.
- The bell notice goes only to the borrower.
- No name, amount or note is written to any log line.
- The two new fields cannot be set from outside.

---

## 2 · Requirements derived from 095, and their status

| # | What must be true (from 095) | Status | Mechanism and proof |
|---|---|---|---|
| R1 (095 SEC-9, SEC-1) | Only an HR Manager of that company can change, on **every** whitelisted method (preview and change) and both doors (request, plain row) | **Met** | `advance_change._locked` → `al._is_hr_for(doc.company)` → `aa._hr_companies` (needs the HR Manager role, then `permitted_companies`) (proven-code, `advance_change.py:63-73`). Tester's `test_every_wrong_caller_is_refused_on_both_doors_and_nothing_in_the_database_moves` refuses HR User, Loan Approver alone, the borrower, a colleague, another company's employee, the HR Manager of another company, a System Manager without HR Manager and the borrower's manager, on 2 doors × 2 methods, and compares the database before and after. Break test B1 (proven-test). **In-process only, not over HTTP.** Note: a user with **both** HR Manager and System Manager gets every company (by design, CXO) |
| R2 (095 SEC-9, A-15) | Nobody acts on their own loan | **Met for the button, open by hand** | `access.is_own_record(doc.employee)` → refusal with a security-log line (proven-code `:70-72`). Test `test_your_own_loan_is_for_another_hr_manager`, break test B17. **The by-hand route stays open:** an HR Manager can tick Disabled on their own loan's Additional Salary in Desk (see §4, R-12) |
| R3 (095 SEC-5) | Server-side rules, lock first, then read fresh | **Partial** | Rules are all on the server (proven-code `_plan`). The row lock is taken (`:66`), but the read after it is a plain `get_doc`, which MariaDB REPEATABLE READ can serve from an older snapshot (lesson 5, slice 021). A double press is still stopped, by the stale-copy check on save and by hrms's overlap check. The tester proved this for one interleaving with two real connections (B12 needed both guards broken). F6 |
| R4 (095 SEC-6) | POST only, CSRF, rate limited, `no-store`, not guest | **Met in code; HTTP not checked** | `@frappe.whitelist(methods=["POST"])` on both, no `allow_guest` (proven-code `hr_api.py:3145-3160`). `_limited` → Frappe `rate_limit(methods=["POST"])`, 600 previews and 60 changes an hour per user (proven-code `field_app_limits.py:59-99`). `_door` calls `_no_store()` (proven-code `:233`). Method list asserted by the tester (B21). **CSRF and the rate limit were never exercised over real HTTP.** In-process calls skip both |
| R5 (095 SEC-6) | One sentence for "does not exist" and "not yours" | **Not met (minor)** | A name that does not exist gets `NOT_FOUND`. A real name gets "Only an HR Manager of this company…" (proven-code `:64-69`). Any signed-in user can test whether a deduction or request name exists. F5 |
| R6 (095 SEC-6) | No new `ignore_permissions` | **Met** | 0 added in non-test code (proven-run grep on the diff). The new Additional Salary rows are made with HR's own rights. The request link goes through the existing narrow write `al._write` (allowed by SEC-6) |
| R7 (095 SEC-4, B1) | The two new fields are server-only (no mass assignment) | **Met** | `FINAL`, `CHANGED_ON` added to `SERVER_FIELDS` (proven-code diff). `guard_server_fields` refuses a save that changes them. `test_the_fields_are_the_systems_alone` saves `FINAL` as a Loan Approver and is refused; break test B11 (proven-test). `CHANGED_ON` is checked only for list membership; the same loop guards it (inferred). Gap carried over from 095: the guard runs only when `in_scope` (a Kind is set or the company has a policy) |
| R8 (095 SEC-10) | The change can be rebuilt a year later: who, when, from, to, why | **Partial** | Who and when: Version rows on the old Additional Salary (`track_changes: 1`, proven-code JSON) for Disabled 0→1, the new rows' `owner`, and a Version on the request for the deduction link. Why: the note, in a Comment on the old row, the new rows and the request. **Missing:** the old EMI, months, paid-before and months-left are written with `frappe.db.set_value` (`:303-307`), so they leave no Version row, and the Comment holds only the new figures. Also, the Comment can be rewritten later by its author. F2 |
| R9 (095 PRIV-3, changed by the user) | The notice holds only the amount and end month, and goes only to the borrower | **Met** | `_notice(doc, text, to_employee=True)`: the recipient set is empty, then only the borrower is added (proven-code `advance_loans.py:1014-1037`). Type Alert. The subject is "Your monthly amount is now ₹X, ending in Mon YYYY." No name, reason or note. `TestTheBell` asserts the exact list `[(borrower, text)]`; break test B10 (bell sent to HR) failed (proven-test). No bell for a plain deduction (B23). The amount is an exception to 095 PRIV-3. The user decided it through the brief (engineer's notes); **I have not seen her own words**, see R-10 |
| R10 (095 SEC-7, PRIV-2) | No personal data in logs or Error Log | **Met for the slice's own code** | `frappe.logger("advance_change")` logs the doctype and name only (`:260`). The refusal log holds ids only (`access.log_refusal`). The notice-failure Error Log holds ids only (proven-code). ValidationError and PermissionError messages (with name and amounts) go back to the HR caller only. Frappe writes an Error Log snapshot only for status 500 or when developer mode is on (proven-code, Frappe `app.py:446`). Worry W3 covers a 500 |
| R11 (095 SEC-12) | Free text shown as text, kept short | **Met** | The note is required and capped at 140 characters (`_need_note`, test + B6). Comment content is cleaned by Frappe (`sanitize_html(always_sanitize=True)`, proven-code `comment.py:71`). The portal card uses `textContent` (`advEl`). One minor point: the Desk preview puts the server's own message into HTML without escaping (`change_monthly_amount.js` preview `error`). The fields it carries (`employee_name`, row names) are not self-editable (`SELF_EDITABLE`, proven-code), so this is P4 |
| R12 (095 PRIV-1) | No new copy, report, export, route or cache of personal data | **Met** | Diff: no DocType, report, page, route or cache. Two hidden fields on the existing request, and two whitelisted methods for signed-in users (proven-code diff stat) |
| R13 (095 PRIV-5) | Purpose and retention answered | **Met as far as 095 is** | Purpose: recover the agreed balance on the agreed schedule. Retention: the two fields and the Comments live and die with the request and its deduction rows, under 095 PRIV-5 / R-1 (no purge yet, counsel C-5 open). Nothing new to purge. The note asks "who agreed and when", but HR could type a reason there instead (W2) |
| R14 (095 PRIV-6) | Leavers | **Met** | A non-Active employee is refused. A schedule running past the relieving date is refused (`_plan:170-208`). Test + break test B15 |
| R15 (ALV-657) | A change never touches a row still waiting for confirmation | **Met for waiting rows; Live rows fail closed after merge** | Waiting rows are drafts (`docstatus 0`). `_live_row` needs `docstatus 1` (proven-code `:85`). The last-month search needs `docstatus 1, disabled 0` (`:96-98`). A waiting old loan is refused at `:124-126`. Live rows: F3 |

---

## 3 · Findings

**F1 · P2 (Major) · the month cap is skipped when HR types an amount, so a quiet write-off is possible.** `advance_change.py:166` checks `1 <= months <= 120` only on the months door. On the amount door, `_split` returns `k = owed // amount` with no limit (`:55-58`), and `_plan` (`:200-209`) never checks the total.
*Scenario:* an HR Manager of company A, on a running loan with ₹20,704 owed, calls `change_monthly_amount(…, amount=1, note="agreed")`. The request then reads 20,704 months, ₹1 a month. **Proven-run:** `_split(20704, 0, 1)` returned `(1, 20704)` on the alv659 stack. hrms's `validate_dates` has no upper limit (proven-code `additional_salary.py:136-158`), so I infer the save would go through. **Not run end to end.**
*Who would see it:* the borrower (the bell says "ending in Aug 3752"), the Comment, and the Version rows. Nobody is told by the system. Not tested: the tester checked 0, negatives and amounts over the balance, never a tiny amount.
*Smallest fix:* after `_split`, refuse when the total months is over the cap (one line, and a test).
*Context:* HR Manager **and HR User** can already stop a loan deduction by ticking Disabled by hand (R-12). So the button does not create the power to write off. It makes a write-off look orderly on every screen. Label: **dangerous if left; one line to remove.**

**F2 · P2 · the audit trail is thin, and the confirmed 174 figure is overwritten.** `_point_request` (`:298-311`) writes EMI, months, `alvoraa_open_paid`, `alvoraa_open_left`, `FINAL`, `CHANGED_ON` with `frappe.db.set_value`. That writes no Version row. `request.reload()` then runs before the save, so the Version row shows only the deduction link. The Comment (`_comment`, `:221-225`) gives only the new figures.
*Scenario:* a year later, in a grievance about an old loan brought in by slice 174, nobody can read from the request how many months the file said were paid before Alvora, which the second person confirmed. That value has been replaced by `paid_total`.
Two more gaps:
- The Comment is the only place the note lives, and its author can rewrite it through `frappe.desk.form.utils.update_comment` (whitelisted, owner-only, proven-code Frappe 16.35.0 `desk/form/utils.py:52-67`).
- I did not check whether that edit leaves any history.

*Smallest fix:* put the old EMI, months, paid-before and months-left into the same Comment text (one format string). Accept, in writing, that the note can be edited by its author (R-11). For a figure that cannot be edited, the old Additional Salary row (amount and dates) stays and is never changed.

**F3 · P2 · with ALV-657 merged, piece A refuses confirmed imported loss recovery.** ALV-657's `guard_batch_row` (Additional Salary validate) refuses **any** save of a row that carries `alvoraa_open_batch`, including Live rows, unless an import flag is set (proven-code, alv-657 `advance_opening.py:1226-1237`). `_write` does `old.disabled = 1; old.save()` (`advance_change.py:267-271`).
*Scenario:* after both slices land, an HR Manager presses Change monthly amount on a confirmed loss recovery from an ALV-657 batch. The save is refused ("brought in from earlier records…"), everything rolls back, and a SEC-2 line goes to the security log. Inferred from reading both branches. **Not run.**
**Do not fix this by setting `alvoraa_opening_confirm` in ALV-659.** That would let one person through the gate built for two. Decide at the rebase: either `guard_batch_row` allows the Disabled change on a Live row only, or piece A says plainly that imported rows are excluded. The implementation notes' "temporary debt" (add a pending check to `_schedule`) is **not needed**: waiting rows are already refused by `docstatus`.

**F4 · P2 · obligation · raising an amount has no wage-cap check.** D3 lets the amount go up, to the whole balance in one month (`_split` months=1 → `owed`). The Loan Approver's limit was checked once, at approval. Nothing checks it again here. Code on Wages 2019 s.18(3) caps all deductions in a wage period at 50% of wages (baseline §1, **verified 4 Dec 2026**, 8 days old, from the bare-act page and secondary sources, not the official text). Nothing in 095 checks it either (095 C-1, which already blocks switching loans on for any tenant).
*Scenario:* HR raises a ₹2,588 EMI to ₹20,704 in one month for a person earning ₹18,000. The slip then deducts more than half the wage.
**I am not a lawyer.** Whether the cap applies to this EMI is counsel's call (C-1).
*Fail-closed default I suggest:* refuse a new EMI above the EMI the Loan Approver approved, until counsel answers. This goes against D3, so **the user decides.**

**F5 · P3 · the not-found and not-yours messages differ, and the lock comes before the check.** `_locked:64-66` answers a missing name with `NOT_FOUND`, takes the row lock, and only then checks the role.
*Scenario:* any signed-in employee can POST `preview_monthly_amount` up to 600 times an hour, learn which Additional Salary or Employee Advance names exist, and lock those rows for the length of one request. Names are a numbered series and hold no personal content.
*Fix:* check existence and role together, with one sentence; lock after the role check.

**F6 · P3 · stale read after the lock (O3).** Covered in R3. A double press is safe today only because two later guards catch it. Re-read the row after the lock (`for_update` on `get_doc`), as 095 SEC-5 asked.

**F7 · P4 · the preview error shows the server message as HTML** (`change_monthly_amount.js`, preview `error` handler). The same as every `frappe.msgprint` in Desk. The values in it are HR-entered. Escape it when someone next touches the file.

**F8 · P4 · after the ALV-657 merge, a hidden row's state can be seen.** An HR Manager who calls preview on a waiting ALV-657 row by name gets "…still a draft…". That tells them a hidden row exists, which `pending_row_has_permission` hides from everyone but Administrator. Inferred from reading.

---

## 4 · Threat model in four lines

1. **Who wants it, cheapest way:** the HR Manager (for themselves, a friend or a relative), or a departing HR Manager on their way out. Their own loan is refused (R2). A friend's or relative's loan cannot be refused: we hold no relationship data.
2. **Blast radius:** one loan per press, up to 60 an hour per HR Manager, inside their companies. Cross-company access is refused (R1).
3. **What is new:** one person can rewrite a debt schedule so that every reader (the loan page, the one-loan rule, the owed list, the leaver balance) agrees with it. Before this, a change by hand left those screens wrong, which was itself a visible sign.
4. **How we would find out:** the borrower's bell (only when the amount goes up do they have a reason to complain), plus Comments and Version rows that nobody reviews. **Detection is the gap.** Cheapest option, for the user to choose: a second bell with no amount to the company's other HR Managers (`_notice(..., to_hr=True, not_user=<the person who changed it>)`, existing helper). A second-person confirm is the heavier option (assessment D1).

---

## 5 · Compliance

| Obligation | Effect | Checked |
|---|---|---|
| Code on Wages 2019 s.18(3), 50% cap | F4: an increase is not checked against it | Baseline §1, verified 4 Dec 2026 (not stale). Counsel C-1 open |
| DPDP Act 2023 / Rules 2025, purpose limitation and erasure | No new purpose or copy. Retention inherits 095 PRIV-5 (no purge until A6, before **13 May 2027**) | Baseline §2, phases re-checked 23 Nov 2026 (not stale) |
| CERT-In 180-day logs | Not engaged by this slice. Note: the baseline's CERT-In entry is dated 24 Aug 2026 and is **stale (110 days)**. Not re-verified here because this slice does not rely on it | — |

---

## 6 · Worries (not yet findings)

- **W1 · branch scope.** `_is_hr_for` checks the company only. If a tenant has an HR Manager limited to a branch (`permitted_branches`), they can change loans outside their branch. 095 behaves the same way. **Not checked** whether any such user exists.
- **W2 · a reason typed into the note.** The note's Comment is also written on the Additional Salary rows, which HR User can read (stock hrms permissions, proven-code JSON). HR User cannot read the request (095 SEC-1). If HR writes "medical bills" in the note, HR User sees it. The control is a label, not structure.
- **W3 · a 500 inside the change.** Frappe's error snapshot uses `get_traceback(with_context=True)` (proven-code `utils/error.py:68`), which can include local variables (note, amounts) in an Error Log that System Manager can read. Platform-wide. Not tested for this path.

---

## 7 · What I could not check

- Real HTTP: CSRF refusal, the rate limits, the GET refusal. Every test is in-process. Needs a running bench and a session cookie.
- The full ₹1 change end to end (F1), and F3 after merge. Needs both branches on one test site.
- Whether a Comment edit through `update_comment` leaves any history.
- Tenant Custom DocPerm rows on Additional Salary, especially DTC's (memory: DTC has hand-made rows on other doctypes). Needs read access to tenant data, which I did not use.
- The Desk dialog in a browser (nobody has opened it).
- The user's own words for "the bell carries the amount" and for "one person, no second confirm".

---

## 8 · Residual risk

| # | Risk | Label | Owner | Accepted on |
|---|---|---|---|---|
| R-10 | The bell carries the amount (exception to 095 PRIV-3) | intentional trade-off | Surbhi | brief, 12 Dec 2026 per engineer; **her own words not seen** |
| R-11 | One HR Manager changes a debt alone. The note can be edited by its author | intentional trade-off (D1) | Surbhi | **not yet in writing** |
| R-12 | HR Manager, HR User and System Manager can tick Disabled or cancel any Additional Salary by hand, including their own loan's, with no own-record check (stock hrms rights plus `hooks.py:205-208`; inferred, not run). Older than this slice; sits next to 095 R-4 | dangerous debt: escalate in the programme | Surbhi | **not accepted** |
| R-13 | A friend's or relative's loan cannot be refused; only recorded | intentional | Surbhi | not yet |
| R-14 | F1 to F4 until fixed | temporary debt; each is removed by its fix or by a written acceptance | Surbhi / engineer | open |

**Must not go in a questionnaire:** "only an HR Manager can change a loan deduction". That is true of the button. It is not true of the Additional Salary form (R-12).

---

## Subtract pass

Removed:
- A planned finding on the 120-month company maximum. It is the tester's O1 and the user's decision.
- A finding on the last-month row being matched by position (O2). It re-spreads money and does not lose it.
- A CERT-In row I had drafted as engaged.

Nothing else could go without dropping a requirement.
