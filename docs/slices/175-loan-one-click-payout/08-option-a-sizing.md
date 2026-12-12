# Slice 175 — Option A sizing: put HR's two loan reminders on a screen HR really uses

Read-only sizing. No code written, nothing committed, no Docker stack touched.
Worktree `/Users/mac/hr-app/.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `668da4e92`.
I ran `git fetch origin dev` (no merge). Tier: 2 by the usage rules, but it touches the shared inbox part list that has query-budget tests, so I would treat the build as Tier 1 for review.
Labels: **proven** = I read the line this session. **inferred** = follows from what I read. **not checked** = I did not look.

## Answer in four lines

1. **Recommended: add one part to the live Home "Pending for you" list** (`inbox_api.py` plus a small branch in `portal.js`), reusing `advance_loans.hr_home_rows` as it is. **Size M**: about 45 production lines in 2 files, about 130 test lines in 4 to 6 test files.
2. Cheaper choices exist but each covers only one of the two reminders, or lands on a screen HR does not open (section 4).
3. The "fully repaid" reminder **cannot be a Desk filter** (the last-EMI date is on a different record).
4. The user must decide four small things (section 7).

## 1. What HR really lands on (proven)

| Screen | What I read | Does HR use it | Fit |
|---|---|---|---|
| Live ESS portal Home (`/hrms-employee`) | `auth.py` `home_page_for`: anyone with an Employee record lands here, "HR and managers included"; `_portal_home_for` returns `/hrms-employee`. | **Yes, first screen after login.** | Best |
| Home card "Pending for you" | `portal.js` `homePending()` calls `inbox_api.get_inbox`; `hmPendingRows(d)` draws every row of every part, oldest first; `hmPendRowHtml` draws it. | Yes | **This is the list we can add to.** |
| The bell | `portal.js` ~9303: `get_nav_counts` for the number (`ntWorkOwed` sums the count of every part except `my_requests`); `notices_feed` for the notice rows. | Yes | Number comes free; see decision 1 |
| Bell notices (event based) | `advance_loans._notice(doc, N_ACCEPTED, to_hr=True)` already sends HR "An approved advance or loan was accepted. Please collect the documents and pay it." (`advance_loans.py` line 873). `notices._advance_link` gives HR's notices **no link** ("they decide in Desk"). | Yes | Covers "accepted", not "no deduction", not "repaid" |
| Approvals page | `AP_GROUPS` is a fixed list of 6 kinds (leave, expense, goals, shifts, policies, attendance). Not the place for loan work. | Yes, for approvals | Wrong place |
| Attendance review queue | `acReviewQueue` / `attendance_correction.to_review`. Attendance only. | Yes | Wrong place |
| Desk workspace | The only workspace in the app is "Alvoraa Portal" (shortcuts: Vendor Order, Delivery Order, Item). No Number Card JSON anywhere in `alvoraa_portal` (grep). | **No**: login sends HR to the portal, not Desk. | Reject |
| Where HR works a loan | The Desk form `/app/employee-advance/NAME` (`employee_advance_loans.js`). The portal's advance page shows only the caller's own request (`advance_loans.page`). | Yes, but only after being told | The rows must open this form |
| Preview page `/hrms-employee-next` | `next-home.js`; 404 without `portal_preview`. | No | This is why slice 175 is invisible today |

Not checked: whether an HR Manager's Desk access is on for every tenant (the Desk link needs it). Not checked: how many real HR Managers also hold System Manager (see section 5, CXO).

## 2. Is there a list we can reuse with no new UI pattern? Yes.

The Home card is built from `inbox_api.parts()`. A part is a small object (`Part`) with a key, a route, a scope sentence, filters, a count function and a rows function. `_part_documents` (inbox_api.py ~1087) is the exact shape we need: it computes its rows once in Python, holds them as a tuple in `filters`, and returns `count = len(f)` and `rows = f[:limit]`. So:

- New `_part_loan_reminders(who)` that calls `advance_loans.hr_home_rows(who.user)` once and maps each row to `{name, title, action, route, waiting_since}`. About 22 lines.
- `PARTS` +1 tuple, `ROW_KEYS` +1 entry, the `built` tuple in `parts()` +1 line. About 6 lines. (`parts()` raises if the three disagree, so a mistake fails loudly.)
- Not added to `APPROVAL_PARTS` or to `total`, so the Approvals badge and the Inbox total do not change.

No new screen, no new component, no new endpoint, no stored data, no job.

## 3. The front-end change (portal.js, a hot file)

Without it the rows would draw wrongly. What the code does today with an unknown part key (proven):

- `hmRowView` falls to its last `else`, which draws the row as "Your request". Wrong words.
- `hmPendOpen` finds no `HM_SCREEN[...]` for the action, so a tap does nothing.
- For a System Manager, `hmIsCxo()` is true and `hmPendingRows` only draws parts listed in `HM_KIND`. An unknown key is skipped, so an HR admin who also holds System Manager would see nothing.

So about 15 lines: one `hmRowView` branch (title = `r.title`, go = "Open"); one `hmPendOpen` branch that follows the row's route, only when it starts with `/app/employee-advance/` (so a server value can never send the browser elsewhere); one `HM_KIND` entry for the CXO count row. portal.js is edited by other sessions today (`git diff HEAD origin/dev` shows 25 changed lines in it; the work board lists slice 104 in `notices.py` and `portal.js`). Plan: rebase onto `origin/dev` right before editing; keep the change in the three named functions.

## 4. The options, on the cost ladder (no-over-engineering.md)

| Rung | What it would be | Reminder 1 (no deduction) | Reminder 2 (fully repaid) | Verdict |
|---|---|---|---|---|
| 1. Already there | The existing bell notice to HR on accept | Does not fire when the deduction fails (the accept notice is sent before the deduction is tried, and says "collect documents and pay it") | No event exists | Rejected: does not say "no deduction was made", and has no link |
| 2. Configuration: Desk Number Card or saved list filter on Employee Advance | Filter `docstatus=1, alvoraa_accepted=1, alvoraa_not_accepted=0, alvoraa_declined=0, alvoraa_opening=0, alvoraa_deduction is not set` | Partly. It also lists loans that wait for HR's tick (the code skips those: needs the company policy, and OR, which filters cannot say). It cannot say "employee Active" or "not HR's own request". | **Not expressible.** The last-EMI date is `Additional Salary.to_date`, on another doctype. A filter on Employee Advance cannot reach it. | Rejected. Also lands on Desk, which HR does not open on login, and no Number Card is shipped today. |
| 3. Customisation: a new bell notice at the failure point | One more `_notice(doc, ..., to_hr=True)` in `_deduct_at_accept` (about 6 lines, plus a link for HR in `notices._advance_link`, about 3 lines) | Yes, one time (a bell row stays until read) | Needs a daily job plus a "sent already" marker. That is a new field or a new job. | Rejected as the main route: a bell row is a push, not a standing reminder, and cannot cover reminder 2. It is the fallback if the user wants reminder 1 only and S size. |
| 4. New code: **new inbox part (recommended)** | Section 2 and 3 | Yes, standing | Yes, standing | **M** |
| 5/6. New DocType, new app | Not needed | | | Not considered |

## 5. Scope and permissions (all already inside `hr_home_rows`; proven by reading it)

- Only a user with the **HR Manager** role: `aa._hr_companies` returns `[]` first if the role is missing, even for System Manager.
- Only that user's own companies: `access.permitted_companies`, then `filters company in [...]`.
- Never the user's own request: `own = Employee where user_id = user`, removed from `people`. (Look at this line again in review: `people` is only used to build `active`, and `own` is subtracted there, so an own request is dropped because the owner is not in `active`. The existing test `test_advance_payout_175.py` line 565 area covers it. Not re-run by me.)
- Never slice-174 opening rows: `OPENING: 0` in `base`.
- Only Active employees; only submitted, accepted, not declined, not "not accepted".
- Opening the row: `advance_query_conditions` and `advance_has_permission` (hooks 740 and 786) still decide on the Desk form. A row in the list is not a permission.
- Row text carries the borrower's name and the amount. That is the same data HR already reads on the form and the Desk list. It reaches only an HR Manager of that company. New `ROW_KEYS` entry must list exactly `name, title, action, route, waiting_since`, nothing else.
- Fail closed: a failure inside the new part must cost that part only. Inbox parts have no per-part guard today (proven: `parts()` builds all eight in one tuple). So the new builder needs its own try/except that returns an empty, unavailable part and writes one Error Log line with the document-free title. About 6 more lines, included in the 45.

## 6. Cost, risk and tests

**Queries.** `hr_home_rows` runs 2 list queries, 1 Employee query, 1 Additional Salary query, plus one `Salary Slip exists` per accepted-no-deduction row and one policy read per company. All are bounded by open work, which is a handful of rows. The new part would run on **every** `get_nav_counts` (the bell, every page load) and `get_inbox` (Home) for an HR Manager. For anyone else it stops at the role check (`frappe.get_roles` is already cached in the request). Not measured: I did not run anything. Measured number needed before the build is done: the HR Manager's `get_nav_counts` query count before and after. No cache is proposed (nothing to invalidate, and the list must be live).

**Existing tests that will change or must still pass (named from grep, not run):**
- `test_home_076.py` line 85: pins the exact part list. Needs one line added.
- `test_inbox_parts_042.py` lines 181 and 877: compare against `len(PARTS)`; should follow by themselves.
- `test_inbox_counts_034.py` line 174: compares to the `PARTS` keys; should follow.
- `test_scale_flatness_044.py` and `test_no_repeat_queries_044.py`: the query budget on `get_nav_counts`. **The main regression risk.** Whether their test user holds HR Manager is not checked.
- `test_count_matches_list_045.py`, `test_frame_endpoint_registry_034.py`: touch `inbox_api`; not read.
- `tests/next_frame_test.js`, `next_panels_test.js`, `portal_approvals_099_test.js`: JS tests that read parts; not read.

**New tests (about 130 lines):**
1. Python: HR Manager of company A gets both rows through `get_inbox`; the same user in company B's rows: none; an HR Manager's own request: none; an opening row: none; a user without the HR Manager role (System Manager only): none; a Guest or employee: none.
2. Python: the part returning rows for an HR Manager and the count in `get_nav_counts` agree.
3. Python: if `hr_home_rows` raises, the rest of `get_inbox` still answers.
4. JS DOM: the row draws its own sentence (not "Your request"); a tap follows a `/app/employee-advance/` route and refuses any other route; a System Manager sees the count row.
5. Each test is break-tested (fix removed, that test fails) before it counts, with the commit made first.

**Risk to other screens:** the Home card, the bell number and the Next preview frame (`next-inbox.js` reads the same parts). The preview page has no row branch for the new key; it is gated off in production, so I propose to leave it. Nothing else reads the part list.

**Slice 175's existing `home_api._needs` call** (preview page only) would still return the same two rows to the preview. Not harmful; the user may want it removed to avoid two copies (decision 4).

## 7. What the user must decide

1. **Do the loan reminders count in the bell number?** With a new part they will, because `ntWorkOwed` sums every part but `my_requests`. A count that HR clears by doing the work is the right kind, so I recommend yes. The alternative is to add the key to `NT_SKIP`, one word.
2. **Is it fine that tapping a row leaves the portal for the Desk request form** (same tab or new tab)? It is where HR already works a loan today. The alternative is a portal page for HR's loan steps, which is a new screen and out of scope.
3. **Both reminders (M), or only "no deduction made" as a bell notice (S, about 10 lines, one time only)?**
4. **Leave or remove the `home_api._needs` call** that feeds the preview page? Recommend leave: smaller diff, it is gated off, and removing it also removes a passing test's reason.

## 8. Subtract pass

Removed from my own plan: a cache (nothing to invalidate), a new endpoint, a Number Card, a workspace shortcut, a feature switch, a stored reminder row, a daily job, a "sent already" field. What stays is one part, one JS branch and their tests.

## 9. Parallel-work check

- `inbox_api.py`: no other session listed on the work board in it (grep of `.claude/work-in-progress.md` returned no inbox_api entry). Not checked: other branches.
- `portal.js`: hot. `origin/dev` already differs by 25 lines. Slice 104 lists it. Rebase on `origin/dev` immediately before the edit, touch only `hmRowView`, `hmPendOpen` and `HM_KIND`.
- `notices.py`: only if the user picks the S fallback; slice 104 also lists it.
- Another agent is running tests on the a175 stack. The build would need its own stack or to wait.
