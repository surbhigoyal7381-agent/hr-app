# Implementation notes: ALV-625, ALV-626, ALV-627

Worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, built on `82465a0a`, code commit `5dbb6eb5`. Local only. Nothing pushed, migrated, built or deployed.

**What was NOT done: no test was run.** There is no bench for this worktree, and the shared bench mounts other code. Syntax checked only (`python ast.parse`, `node --check`). The test engineer follows. Everything below marked "proven" was proven by reading source, not by running it.

## 1. The wording, as a list she can change in one pass

All of these are mine, not final. Each is one translatable string; Hindi rows are in `translations/hi.csv` (written by me, **need a Hindi reader**).

**ALV-625 box** (title, then body from the server, then buttons)
- W1 title: "This month's salary slip is already submitted"
- W2 body, advance: "A salary slip for {Month Year} was already submitted ({slip}). A deduction for {Month Year} will not be on that slip, so nothing will be taken from pay for that month. This advance will not be taken back unless that slip is cancelled and made again. To include it, cancel that slip and make it again first, then create the deduction. Or go back and choose next month."
- W3 body, loan: same first two sentences, then "The loan will be one EMI short, and the loan page will still show that month as paid." then the same last two sentences.
- W4 buttons: "Go back" (main button) and "Create anyway".
- W5 timeline note on the request after a confirmed create: "Deduction made for {Month Year} after HR confirmed that salary slip {slip} was already submitted."

**ALV-626 refusals**
- W6 stock button (advance): "An advance is deducted from salary only with Create deduction on the request (HR menu). Use that."
- W7 second row: "A deduction already exists for this request: {row}. A second one would take the money twice. Leave it, or cancel it first."
- The loan refusal is unchanged.

**ALV-627 manager card** (three sentences, the first line of the card)
- W8 something is on Positions: "Your organisation lets managers see these. {Date of birth, Personal email} can also be opened by people who can use the Positions page, in their own company or branch. Staff can see that you can."
- W9 none is: "Your organisation lets managers see these. The Positions page does not show them. Staff can see that you can."
- W10 browser newer than server (only during a deploy): "Your organisation lets managers see these. Staff can see that you can."

## 2. "Only you and HR can see them": I could not prove it, so it is gone

What I read (`employee_field_rights.py`, stock `employee.json` in the container):
- Seven of the eight fields (phone, home address, emergency contact three, personal email, permanent address) are in `SELF_EDITABLE`, so they sit at permlevel 0, which the file's own comment says is "everyone who can read the record". Date of birth is permlevel 2, "every role that reads Employee".
- Stock Employee grants read to Employee, HR User and HR Manager (and other roles with other rights).
- **Not checked:** whether a colleague can open another person's Employee record on this site, what System Manager and DTC's own custom rows add, and any other route (reports, API). So "only you and HR" is **not established, and may be false**.

W9 therefore claims only what the allow-list proves (`POSITIONS_PROFILE_FIELDS` does not contain the other five). The old sentence had no Hindi row either.

## 3. What I built

| File | Change | Rung |
|---|---|---|
| `alvoraa_portal/advance_loans.py` | `create_deduction(..., confirmed=0)`: one slip lookup for any month; past month refused as before (flag never overrides); this/future month without the flag returns `{needs_confirm, slip, message}` and writes nothing; with the flag, creates and adds a timeline note. New refusal for a live Additional Salary pointing at the request. Override: refuses any request with a kind. | new code in existing functions |
| `alvoraa_portal/hr_api.py` | `create_advance_deduction` takes `confirmed`; `get_employee_scorecard` returns `also_on_positions` | same |
| `public/js/employee_advance_loans.js` | stock button removed for any request with a kind; Create reads the reply and shows a dialog with "Go back" as the primary button | same |
| `public/js/ess/portal.js` (`lvPersonal`) | the three sentences, labels from `LV_GROUPS` | same |
| `translations/hi.csv` | 10 rows | same |

No new endpoint, setting, DocType or patch. No back-fill of old rows.

## 4. Acceptance, and where I differ from the analysis

- **Went beyond / differ, please look:**
  1. The second-row refusal counts a **draft** row too (`docstatus < 2`, not disabled), not only submitted ones as the analysis said. Reason: a stock row saved but not yet submitted would otherwise slip through and double later. Cost: HR must delete a stray draft first. One-word change if she disagrees.
  2. **Both** ALV-626 refusals go to the security log (rule `ALV-626`), not only one. D3 was ambiguous: its reason ("whether HR runs into this and loses part-payment") matches the stock-button refusal; its wording ("beside the loan refusal") could mean either. Logging both costs one line each and drops nothing. Fields logged: user, endpoint, doctype, request name, rule. No names or amounts.
  3. The timeline note on a confirmed create is in (my analysis recommended it; it was beyond her words). One insert. Delete the `if slip:` block to remove it.
- **Missing `name` check (your question): proven from Frappe source in the container.** `frappe.db.get_value(doctype, None, ...)` on a non-single doctype returns `None` (the final `else: return None` in `get_values`). It does **not** return another request's kind, so there is no hole. A missing or unknown name reads as "no kind" and is not blocked, as before. I did not add a not-found refusal: the stock path then only builds an unsaved row, as today.
- **`frappe.warn` exists, but it makes the proceed button the red primary.** So I built a plain `frappe.ui.Dialog` with "Go back" primary and "Create anyway" secondary. The message is drawn with `.text()`, so nothing in it is read as HTML.
- A direct API call with `confirmed=1`, or HR typing an Additional Salary on Desk, still skips the warning. By design (analysis section 4).

## 5. Seven dimensions, against the code as written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | +1 `exists` on Salary Slip (was only last month), +1 `get_value` on Additional Salary, both indexed lookups. Scorecard: no query when `personal` is empty; otherwise one cached default read. Not measured. |
| Security | improves | A second route into a pay row is closed and logged. `confirmed` cannot override a past month. Server re-checks on the confirmed call (it re-runs every check). Remaining: HR can still type a row by hand. |
| Reliability | neutral | needs_confirm writes nothing, so a failed or abandoned confirm leaves no half state. An old browser with the new server shows nothing happening, creates nothing. |
| Scalability | neutral | no loops, no new job. |
| Maintainability | neutral | one copy of the words, on the server. `create_deduction` now has one slip lookup instead of a nested one. |
| Data integrity | improves, with a caveat | Stops a double deduction. **Caveat unchanged: a confirmed create on a submitted-slip month still takes no money, and a loan still counts that EMI paid.** The box says so. Existing double rows are not fixed (no patch, by decision). |
| Compliance / privacy | improves | The manager card no longer makes an unproved claim. `also_on_positions` is field names only, at most three, empty for anyone but the Active direct manager (it can only hold names already present in `personal`). Security log carries no personal data. |

## 6. For the test engineer (testability)

- needs_confirm over HTTP: POST `alvoraa_portal.hr_api.create_advance_deduction` with a month that has a submitted slip; reply `message` = `{needs_confirm: 1, slip, message}`, nothing in Additional Salary. Same call with `confirmed=1` creates one row and one timeline note. Past month with `confirmed=1` must still throw.
- ALV-626 refusal fires: make an Additional Salary with `ref_doctype="Employee Advance"`, `ref_docname=<request>`, then call create_deduction. Expect PermissionError and one `ALV-626` line in `security.log`. Stock override: POST `hrms.hr.doctype.employee_advance.employee_advance.create_return_through_additional_salary` with the doc of an advance that has a kind; advance with no kind must still pass.
- Scorecard: `also_on_positions` for the Active direct manager with `date_of_birth` ticked on both keys; `[]` for HR, a skip-level manager, and when nothing overlaps. Assert same query count for 1 and 20 reports.
- Break-test each: remove the `slip and not confirmed` branch, the `stock_row` block, and the `kind:` refusal, and watch each test fail.
- Existing tests: no existing test passes a slip for the current month, so none should break (analysis, proven by reading). Not run.

## 7. Known gaps

- Not run: see top. **Temporary debt** until the test engineer runs it.
- Hindi rows are mine. **Acceptable simplification.**
- Part-payment of an advance and the Expense Claim offset are gone (her decision D2).
- Not touched: `get_employee_detail_for_manager` (returns `personal`, nothing draws it).
- Draft-slip months and weekly pay periods are not covered by the warning (analysis section 4).

## 8. What else moved

Nothing came in; no fetch was needed beyond the starting head `82465a0a`. Subtract pass: I removed the proposed "check" endpoint, a not-found refusal, and a separate JS escape helper (`.text()` does it). Removed nothing that was already built.
