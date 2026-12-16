# ALV-659 senior architect review (step 5): change the monthly amount

**Verdict: SHIP WITH FIXES.** There is one money defect, R1: early in a month, if last month's slip is not made yet, one EMI is never collected and the loan page still counts it as paid. That needs a fix or a written decision from Surbhi before this goes to dev. Everything else is P2 or lower.

**Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, HEAD `f34b6d515`, base origin/dev `c7458e300`. For the clash check: worktree `.claude/worktrees/alv-657`, HEAD `417843bdc`. I read the Frappe source in the `alv649-bench` container, read-only. **[ASSUMPTION]** it is the same Frappe version as the alv659 stack. I read hrms from the copy kept in the repo (`hrms/hrms/payroll/...`).
**What I ran:** no tests. The brief said to run tests only to settle a doubt, and I settled my doubts by reading the code. I worked out the example by hand: ₹5,176.45 rounds to ₹5,176; ₹20,704 over 8 months gives (2,588, 8, 0); over 7 months it gives (2,958, 6, 2,956), which adds up to ₹20,704. I also ran `git merge-tree` of 659 against 657: **no text conflicts**. Every test count below comes from 03 and 04. **I have not seen those counts myself.**
**Missing documents:** this slice has only `00-assessment.md`. There is no 01 brief, no 01b design or prototype, no 01c security requirements, no 02 spec and no 07. So two things cannot be reviewed: (a) whether the screens match an approved prototype (there is none — the Desk dialog and the new card callout were designed by the engineer); (b) compliance traced to SEC/PRIV/OPS items (there are none). The impact analysis exists and I checked it against the code below.

---

## Major

### R1 — P1 (Major, money). A change made early in a month loses last month's EMI when last month's slip is not made yet

**What happens:** today is 2 Jan. December's slip is not made yet, because payroll is run in the first days of the next month. HR changes a loan.
- `_loan_row` counts December as paid, because its last day (31 Dec) is before today (`advance_loans.py:474-475`).
- `_plan` looks only at **this** month's slips: submitted ones at `advance_change.py:176-177`, drafts at `:183-184` (`end_date >= this_month`). December is never checked.
- So `owed` leaves December out, and `_write` switches off the old row (`:269-270`).
- On 3 Jan, HR runs December payroll. hrms only picks up rows with `disabled == 0` (`hrms/.../additional_salary.py:317`). December's ₹5,176 is never deducted.
- The loan page says "3 of 10 paid".

**Why it is wrong:** the company loses one EMI without any warning, and the employee's page says it was paid. This is the mirror image of D1, which was fixed for a draft slip this month.

**How sure:** proven by reading the code path end to end. Not run. No test covers it: I checked the 66 test names in both modules. A draft December slip is safe only while nobody rebuilds it. Memory note: "only a rebuilt slip loses the money". Grace's draft slips have been frozen since 18 Nov.

**Smallest fix — this is a business rule, so Surbhi decides:**
- (a) Refuse when last month is inside the old schedule and has no submitted slip for the person: "Submit December's slip first." The catch: DTC runs no payroll in Alvora and never has slips, so this would block DTC.
- (b) Apply (a) only when the person has ever had a submitted slip.
- (c) Count last month as unpaid when no submitted slip covers it, and spread its amount into the new months, the same way choice (2) does. This never blocks anyone. But on a no-payroll tenant, the page's "paid" count would drop by one.

My recommendation is (b). Owner: `hrms-business-analyst` for the rule, `hrms-fullstack-engineer` for the code. Add a test that runs the change on the 2nd of the month with no slip for last month.

### R2 — P2 (Major). A portal advance spread over months is missing from "owed today", the leaver balance and the CXO totals

`_owed_rows` keeps only `OPENING == 1 or KIND == "Loan"` (`advance_opening.py:817-818`).

**What happens:** HR spreads a ₹5,000 portal advance over 3 months with piece B (that path is tested at `test_advance_change_659.py:451`). The ₹3,334 still owed after the first month does not appear in the owed list, the leaver list or `_totals_view`.

**Why it is wrong:** before this slice, a portal advance was always taken in one go, so this gap did not exist. This slice creates a receivable that runs for several months, and the reports that HR and F&F use cannot see it. The assessment said the owed list and the leaver balance would "read the new figures".

**Proof:** read only. The test checks the card and `open_loans`, but not the owed list.

**Fix:** add `| (ea[al.CHANGED_ON].isnotnull())` to that filter, plus one test. Or, if Surbhi prefers, refuse piece B on an Advance. Ask her which.

### R3 — P2. The Desk dialog has never been opened in a browser, and there is no prototype for it

03 and 04 both say so. This is the one screen HR uses. `change_monthly_amount.js` only passed `node --check`. Before dev, a person signed in as HR Manager should open it on both doors (the request and the Additional Salary row), with both choices ("Number of months" and "Monthly amount") and both start months, and read every message.

## Minor

### R4 — P3. The history does not record the old amount

`_comment` (`advance_change.py:221-225`) records the new EMI and months, but not the old ones. The request's EMI and months are written with `frappe.db.set_value` (`:307`), and that makes no Version row. So the "before" value lives only on the old, switched-off row.

`plan["old_emi"]` and `plan["old_last_month"]` are already worked out. **Fix:** add "was ₹X a month to <month>" to the comment. A grievance is the only time anyone reads this, and both figures need to be in one place.

### R5 — P3. A closing row found by its position is not shown to HR (engineer's choice 6, the tester's O2)

For piece A, `_tail_row` always runs (`:138`). Any live one-time row with the same person and component in the month after the schedule ends gets switched off, and its amount is added into the new schedule.

**What happens:** a separate one-time Loss Recovery that HR made by hand for a new incident gets merged in without anyone seeing it. The total stays right but the timing changes.

03 says "the dialog and the comment show it". **They do not:** `_public` removes `_s`, the dialog shows only "Still owed", and the comment does not name the row. Proven by reading.

**Fix:** return the closing row's name, amount and month in the preview and the comment, for example "Includes the one-time row X, ₹Y in Mar 2027". With that, finding the row by position is acceptable.

### R6 — P3. A double press is safe only because of later checks (O3)

`_locked` reads with `frappe.db.exists` before it takes the lock, and `frappe.get_doc` after the lock still reads the old snapshot (REPEATABLE-READ). What saves the second press today is the timestamp check when the old row is saved, and then hrms's overlap check. The tester proved this for one ordering of events.

**Fix:** one line, at `:66-67`: `doc = frappe.get_doc(doctype, name, for_update=True)` (Frappe supports it — proven in `frappe/__init__.py:81`). Then call `_live_row` with the same locked read. This is a plain safety improvement, not a defect.

### R7 — P3. More months than the company maximum (O1): needs a business decision

A single HR Manager, with only a typed note, can stretch any loan to 120 months with no interest. The company's "Loan maximum months" is ignored. The code follows D3 ("any number of months from 1 up"), so this is not a defect. But it is a lever with no second person, and the 120 cap is an invented typing guard.

**My recommendation:** cap it at the company maximum, unless Surbhi confirms 13-120 is meant. Ranked P3 until she answers.

## Nits (P4)

- `change_monthly_amount.js:61` puts the server's message into the page as HTML without escaping it. Some messages contain `employee_name`, and a joiner can type their own name. Frappe cleans Data fields when they are saved, so the risk is low. Use `frappe.utils.escape_html(m)`.
- `_locked` gives different messages for "not found" and "not your company", so any signed-in user can learn whether a name exists. It also says "This request was not found." on an Additional Salary door, and takes a row lock before the role check. Check the HR role first, then return one message for both cases.
- `page()` now works out a loan for any request with `MONTHS > 0` (`advance_loans.py:1144`). Gating on `CHANGED_ON` is narrower: an advance sent with a hand-crafted `months` value would then not change.
- The card callout reads "The 0 EMIs already paid are not listed below" when nothing was paid. It also says "EMIs" for an advance.
- `owed_today`'s "monthly" and each row's "emi" show the recurring EMI even during the odd last month.
- On an ALV-657 loss recovery that has gone live, the new rows do not carry `alvoraa_open_note` ("What it is for"). The trail is only in the comment.

---

## The engineer's choices — my view

| # | Choice | View |
|---|---|---|
| 1 | A submitted slip for the start month is a hard refusal | **Agree.** The ALV-625 "carry on anyway" warning would collect that month twice. Correct as built. |
| 2 | Next month chosen and this month's slip not made: this month folds into the new months | **Agree, as a consequence of switching the old row off.** The dialog says so. The other way would be to shorten the old row's To date, but hrms allows only `disabled` to change after submit (proven from the JSON), so folding is the cheapest route. Watch R1: last month is the hole, not this month. |
| 4 | Two server-only fields | `alvoraa_final_emi` is needed. `alvoraa_emi_changed_on` can be defended for the card's "changed on" line. The Create-deduction guard could use `O_PAID or FINAL` instead, but one hidden field costs little. Acceptable. Both are in `SERVER_FIELDS` (proven, `advance_loans.py:104`). |
| 6 | Closing row found by position | Acceptable only with R5's fix (show it). Otherwise it merges rows without HR seeing. |
| O1 | 13-120 months | See R7. Surbhi's call. |
| O3 | Read the snapshot after the lock | See R6. Make the one-line fix. |

## Clash with ALV-657, and the planned guard

- **Text conflicts: none.** `git merge-tree f34b6d515 417843bdc` produced a clean tree (proven). The rebase is mechanical.
- **The planned guard "no pending import batch owns the row" is NOT needed before either branch ships.** Delete that "temporary debt" line from 03. Why (all proven by reading):
  1. An ALV-657 pending row is a **Draft** Additional Salary (657 `advance_opening.py:952`, `docstatus 0`). ALV-659 refuses any row that is not submitted (`advance_change.py:85`).
  2. 174/657 Confirm compares, under lock, the names of the plain rows it listed. If 659 changed one of them in the meantime, Confirm refuses ("added, changed or removed since the file was checked", `advance_opening.py:755-761`).
  3. 657 Confirm runs its overlap check again with `lock=True`. It sees a row made by 659 and refuses that person (657 `:685-697`).
- **Behaviour once both have landed:**
  - 657's `guard_batch_row` is a `validate` hook. Frappe does not run `validate` on an update after submit: it runs `before_update_after_submit` instead (Frappe `document.py:1410-1419`, proven). So 659 switching off a live 657 Loss row is **not** refused.
  - `pending_row_has_permission` lets live rows through.
  - 659's new rows carry no batch id.
  - So piece A works on confirmed imported loss recoveries (inferred from the code; not run with both branches together).
- **Small leak (P4):** 659's door uses `get_doc`, which skips permission checks. An HR Manager who types a pending row's name gets "…still a draft". That shows only that the row exists, which 657 otherwise hides. No amount is shown.
- **Whichever ships second** should run `test_advance_change_659*` and `test_old_balances_657*` on one site.

## Acceptance check (assessment, and the user's decisions)

| Item | Result | Evidence |
|---|---|---|
| Worked example: ₹2,588, "2 of 10", ending Nov | Met | Arithmetic proven by hand. Tests per 03/04 (not re-run by me). |
| A: loss recovery and plain rows; a row owned by a request is refused | Met | `:113-116`, TestPieceA |
| B: portal loan, 174 old loan, advance | Partial | Advance missing from the owed and leaver lists (R2) |
| Bell notice carries the amount, employee only | Met | `:256-259`; `_notice` goes `to_employee` only |
| Pending rows hidden | Met | 659 never touches a draft |
| D1: HR Manager plus a note | Met | `_locked`, `_need_note`; refusals logged |
| D2: no new interest | Met | `_split` spreads what is owed as it is |
| D3: up or down, 1 to 120 months | Met (R7 open) | |
| D4: next month, or this month without a slip | Met for this month; **last month not handled (R1)** | |
| All or nothing | Met | savepoint at `:250-255`, tester's failure-point tests |
| Every reader uses one schedule | Partial | `_loan_row`, `open_loans`, `_assess`, `_owed_rows`, `hr_home_rows` and the card are updated (proven). Owed list misses the advance (R2). hrms `return_amount` is not touched (existing behaviour). |

## NFR and the seven dimensions

| Dimension | Impact analysis said | What I found |
|---|---|---|
| Performance | Neutral | Agree. 2 to 4 saves per change. Owed query covers one more month. Preview is debounced and rate limited. Nothing was measured. |
| Security | Improves | Agree. Role and company check on the server, own-record refusal, POST only. Minor gaps: R6 and the existence leak. |
| Reliability | Improves | Mostly agree. **R1 is a reliability-of-money gap the analysis did not see.** |
| Scalability | Neutral | Agree. |
| Maintainability | Neutral | Agree. Separate module, small edits elsewhere. |
| Data integrity | Improves | Partial: R2, R5. |
| Compliance / privacy | Neutral | Mostly. The audit has no "before" value (R4). No personal data in the log line (`:260`, proven). |

Compliance verification table: **unreviewable**. There are no SEC/PRIV/OPS items, because 01c and 02 do not exist.

## What to delete

- The "pending import batch" guard line in 03. It is not needed (see above).
- Nothing in the code is surplus enough to delete. The savepoint does no extra work inside a web request, where Frappe already rolls back on an error, but it keeps tests honest. Keep it.

## What was done well

- One working-out (`_loan_row`) for every reader, extended rather than copied. The page and the owed list cannot disagree.
- The new module is kept out of `advance_loans.py`, so 657 merges cleanly (proven).
- The D1 fix refuses rather than deletes the draft slip.
- The tester's real hrms slip run and the double-press test with two database connections are the strongest evidence in the slice.

## Confidence

- **Proven by reading:** R1 to R6, the clash analysis, and the arithmetic.
- **Not checked:**
  - whether Grace and DTC make last month's slip after the 1st (this sets how likely R1 is);
  - the Desk dialog in a browser;
  - both branches running together;
  - timings;
  - whether F&F reads `return_amount`.
- I re-ran no test counts. Every count is the engineer's or the tester's.

**Subtract pass:** I removed a draft point about the Employee Advance `return_amount`, because it is existing behaviour and already noted in 03. I also dropped my first guess that 657's guard would block piece A: the Frappe source disproved it.

---

## Round 2 (re-review after fix round 2, 12 Dec 2026)

**Verdict: SHIP WITH FIXES.** All the code fixes hold up, and R1 (the money hole) is closed. One item is still open from round 1: R3, the Desk dialog has still never been opened in a browser. That needs a person to walk it, or Surbhi's written acceptance. Two new P3s and one disagreement with the security review are below. Nothing in round 2 blocks the release.

**Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, HEAD `d9d78bc79`. I read the diff `f34b6d515..HEAD`, mainly `ba94f810e` and `fa36bed0a`, plus "Fix round 2" in 03 and F3/F4 in 06.
**What I ran:** no tests. I read the code. Frappe source: `alv649-bench` runs the same image as `alv659-bench` (`alvoraa-app:dev-52f54cf`, Frappe 16.35.0 — proven with `docker inspect`). **`alv659-bench` was already running when I looked. I did not start it, and I left it running.** I have not seen round 2's test counts myself.

### Round 1 findings, checked again

| Finding | Status | Evidence |
|---|---|---|
| R1 last month's slip (P1) | **Closed** | `_plan` refuses when last month is inside the run (`1 <= idx <= left`), the person has ever had a submitted slip, and no submitted slip covers last month. The index arithmetic is right: last month's index is `idx-1`, which must fall between 0 and `left-1`. Because a draft does not count as submitted, this also closes the "draft rebuilt later" gap I left open in round 1. The engineer narrowed it to loans whose run includes last month. **I agree with that:** a run that starts this month has no last-month EMI to lose. What is left (P4): only last month is checked. If payroll is two months behind, the month before last can still be lost. That is rare. |
| R2 owed list misses a spread advance (P2) | **Closed** | `_owed_rows` now also keeps rows with `CHANGED_ON` set. `_write` always makes a recurring row with a To date, so the date filter works. |
| R3 dialog never opened in a browser (P2) | **Open** | 03 still says "Not checked". The new closing-row line in the dialog has no test either. |
| R4 history has no "before" (P3) | **Closed** | `_comment` now gives before and now: EMI, months, months paid, last month and closing row. |
| R5 closing row hidden (P3) | **Closed** | The preview returns `old_final_row`, `old_final` and `old_final_on`, and the dialog names the row. Now that HR can see it, finding the row by position is acceptable. |
| R6 read after the lock (P3) | **Closed in code**, but see N1 | `get_doc(..., for_update=True)` is used in `_locked` and in `_live_row`. |
| R7 months above the company maximum (P3) | **Closed as decided**, but see N2 | Typed months are capped at `top`, and so is the total after the split. Without a company maximum, `top` is 120. |
| P4: dialog put the server message in unescaped | **Closed** | `escape_html(m)`, and the preview text is escaped too. |
| P4: different not-found / not-yours messages, lock before role | **Closed** | One message (`NOT_YOURS`). The role is checked on the company before any lock. |
| P4: "The 0 EMIs" | **Closed** | The DOM test covers it. |
| P4s left as they were | Backlog | The `page()` gate on `MONTHS`; owed-list "emi" during the odd last month; "EMIs" said for an advance; the 657 note not copied to new rows; the "still a draft" message showing that a pending 657 row exists to an HR Manager. |

### New findings from round 2

**N1 — P3. The double-press test now passes for the wrong reason, and a second press on the request door goes through.**
- **What happens:** R6 makes the second manager's read fresh. After the first change commits, the request points at the **new** row, which is live. So the second press is no longer refused: it runs as a full second change.
- In `test_the_second_of_two_simultaneous_presses_...` (QA file `:450-488`), the second manager asks for `months=6`. That gives ceil(20,704 / 6) = ₹3,451, which is more than the new ₹2,588, so it is refused **by F4**. The test only checks `assertIn("error", result)`. With the same input as the first manager (`months=8`) it would succeed, and you would get a third row, a second bell to the employee and a second HR bell.
- **Money stays right:** the owed amount is the same and only one schedule is live. The harm is noise in the history and confusion for the employee.
- **Proof level:** inferred from reading the code and the test. Not run.
- The row door is not affected: there the old row is now switched off, and the fresh read refuses it.
- **Smallest fix:** the dialog sends the deduction name it showed (`frm.doc.alvoraa_deduction`). The server refuses if the request now points at another row: "It was changed a moment ago. Reload." Then make the test use `months=8` and check that refusal message.

**N2 — P3, needs Surbhi's decision. What the month cap counts, and where it stops the button working.**
- (a) The code compares the **new** schedule's months (Ravi: 8) with the maximum, not the loan's whole life (Ravi: "2 of 10"). With a maximum of 12 the worked example holds either way. But "2 paid + 11 new = 13" is allowed under the engineer's reading and refused under the other. Which did Surbhi mean?
- (b) The cap is the **loan** setting (`alvoraa_loan_max_months`), and it also applies to Loss Recovery (piece A) and to an Advance.
- (c) Together with F4 (never above the current EMI), some rows can no longer be changed at all:
  - a 174 old loan with more months left than the company maximum;
  - a hand-made Loss Recovery running longer than the maximum;
  - any row in a company that set the maximum to 1 to switch loans off.
- In those cases a lower EMI breaks the cap, and a higher EMI breaks F4. Both directions fail closed, so no money is at risk. But the button simply refuses. Ask Surbhi whether that is what she wants, or whether the cap should apply to loans only.

**N3 — P3, a written claim to correct. F3 in 06, and open point 3 in 03, say that once ALV-657 is merged, piece A will refuse a confirmed imported loss recovery. I think that is wrong.**
- 657's `guard_batch_row` is registered only as `validate` (and `on_trash`).
- ALV-659 switches the old row off with a save on a submitted document. Frappe runs `before_update_after_submit` for that save, not `validate` (`frappe/model/document.py:1410-1419`, proven, Frappe 16.35.0).
- 659's new rows carry no batch id, so the guard returns at once.
- So my reading is that piece A **works** on a confirmed imported row. Not run with both branches together.
- **Settle it at the rebase:** run one test that presses the button on a Live 657 row. Then fix whichever document is wrong. Either way, do not add the 657 confirm flag in 659 (06 is right about that).

### The engineer's open points

1. **F4 compares with the current EMI, not the original.** After a lowering, the lowered EMI counts as "what was agreed", so HR cannot raise it back above that. This fails closed. Management agreed the lower figure, so it is a fair reading of "the agreed EMI". To raise it back, HR can cancel and redo the rows by hand. My recommendation: **leave it, and do not add the extra hidden field** unless Surbhi asks for "never above the first approved EMI". P4.
2. **The HR notice is not in the portal bell's list.** HR Managers use the Desk bell, which shows every Notification Log. Type "Alert" never sends email, so nothing leaks there. The notice names the borrower, but only the company's HR Managers receive it, and they can already open the loan. Acceptable. P4.

### Seven dimensions, round 2

| Dimension | Change since round 1 |
|---|---|
| Performance | Neutral. Adds 2 `exists` queries and 1 policy read per preview. |
| Security | Better: one refusal message, role checked before the lock, escaped output, HR bell. |
| Reliability | Better: R1 is closed and reads happen under the lock. N1 is noise, not damage. |
| Scalability | Neutral. |
| Maintainability | Neutral. |
| Data integrity | Better: R2 and R5 are closed. |
| Compliance / privacy | Better: R4 (before and after in the history); a rise is refused (06 F4, the wage-cap concern). |

### What to delete
Nothing new. The "pending batch" debt line has gone from 03, as I recommended.

### Subtract pass
I dropped a point about the HR notice being written through `_()`, because it changes nothing for English users. I also dropped a worry that the R1 check refuses a one-time advance from last month before "nothing is left" can say so. Refusing until the slip is submitted is the more correct answer.
