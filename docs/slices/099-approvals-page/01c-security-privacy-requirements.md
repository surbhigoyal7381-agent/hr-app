---
slice: 099-approvals-page
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-06
tier: 2 for the screen; Tier 1 rules ride inside it (who may decide, scope). Treated as Tier 1 for security.
read_from: worktree .claude/worktrees/099-approvals-page, branch slice/099-approvals-page at 3a2fb816 (= origin/dev given in the task). Installed Frappe read in container alv098-bench (v16.35.0, the version deploy/Dockerfile pins). Nothing run on a bench, dev or production.
labels: Proven = I read the file and line. Inferred = drawn from what I read. Not checked = I could not check it.
---

# 099 · Approvals page: security and privacy requirements

**Two things to fix in this slice, found while reading the code the page will lean on.**

1. **A leave can be approved or declined by a link.** `hr_api.action_leave` accepts GET
   (`hr_api.py:1076`, no `methods=`), Frappe skips the CSRF check for GET
   (`frappe/auth.py:84`), and the session cookie is `SameSite=Lax` (`frappe/auth.py:403`),
   so it is sent when someone clicks a link from another site or a chat. The page makes
   this function its main leave button. **Proven in code; not run.** SEC-4.
2. **An HR login with no company sees the whole site's attendance queue.** `to_review`
   lists through `review_queue_filters`, which treats "HR role but no company" as "not HR,
   no narrowing" (`attendance_correction.py:1393`). `decide` asks a different helper that
   treats the same login as "nobody" (`:339`). So the list shows people the login can
   never decide. The likeliest such login is **a departed HR person whose account still
   works**: ERPNext does not turn a leaver's login off, and `permitted_companies` falls
   back to the ACTIVE Employee record only (`access.py:238-260`). The page makes `to_review`
   the first thing HR sees. **Traced in code; not run.** SEC-6.

Everything else the page needs is already enforced on the server. The page must reuse it
and add nothing beside it.

## 1 · Threat model in four lines

1. **Who wants it, cheapest way.** A curious colleague or a store manager wanting to see
   other people's attendance notes, expense amounts or leave. The cheapest way is not
   the screen. It is calling `to_review`, `get_inbox`, `action_leave` or `decide`
   directly with a guessed document name (names are sequential), or sending an approver
   a link.
2. **Blast radius of one mistake.** A wrong gate on the page itself: **none**, because the
   page shows only what the server returns. A wrong server scope: **one company's
   attendance queue** (SEC-6), or one approver's leave queue (SEC-4). Cross-tenant: not
   reachable from this page (each tenant is its own site and database; inferred from the
   multi-site set-up, not re-checked for this slice).
3. **What becomes possible that was not.** Leave and expense are decided **on the row**
   instead of in a sheet, so one tap commits. "Balance after" is a **new fact on screen**
   (a leave balance figure). Nothing else is new: same rows, same people.
4. **How we would find out.** Refusals are written to the `security` log by
   `access.log_refusal` (`access.py:71`); the level fix is in this code (`access.py:65`,
   ALV-391). **Not checked:** that the log file on dev or production now receives lines.
   A forged-link approval would leave no refusal at all, because it succeeds. Only the
   leave's own record (who approved, when) would show it.

## 2 · Data inventory

No new data is stored. One new value is computed and shown.

| Shown on the row | Source (proven) | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| Leave: name, type, dates, days, waiting since, "N others away" (a number), DTC lines | `inbox_api.py:117` ROW_KEYS, `:511` | Personal | Decide the leave | Same as Leave Application today | Named leave approver; at a company with a pay rule set, HR in scope for LWP (`:448`) |
| Leave: the employee's own reason (description) | **Not sent today** (not in ROW_KEYS `:117`) | Personal, may be health | — | — | Must stay not sent (PRIV-1) |
| **Leave: balance after (new)** | New field; source for the analyst (Frappe HR `get_leave_balance_on`, `leave_application.py:1049`) | Personal | Decide the leave | Computed each time, never stored | The same named approver who gets the row |
| Expense: name, type, date, amount, note (first line's description), bill yes/no | `inbox_api.py:132`, `:577` | Personal, money | Decide the claim | Same as Expense Claim | Named `expense_approver` only (`:587`) |
| Expense: the bill file | `expense_evidence.open_evidence`, POST, parent read check, rate-limited (`expense_evidence.py:633-680`) | Personal, may hold card or address | Check the claim | As today | Whoever may read the claim; one file per tap |
| Attendance card: employee id and name, dates, category, free-text explanation, held punches, punch-fix Now / If approved, evidence yes/no, "not yet" sentence, "query in your To Do" flag | `to_review`, `attendance_correction.py:2041-2084`, `REQUEST_FIELDS :1053` | Personal | Decide the correction | As today | Holders of Attendance Request submit right, narrowed per SEC-6 |
| Decline reason typed by the approver | `action_leave` stores escaped (`hr_api.py:1141`); `decide_expense` stores escaped (`:2629`); `decide` stores as typed (`attendance_correction.py:2194`) | Personal | Tell the employee why | As the record | The employee and HR |
| Badge number | `get_nav_counts`, counts only (`inbox_api.py:1118`) | Not personal | Say there is work | Not stored | The caller |

## 3 · Who must NOT see what

| Who | Must not | Enforced today by (proven) |
|---|---|---|
| **An employee with nothing to decide** | See the menu item, badge, or any row | `to_review` throws for anyone without the submit right (`attendance_correction.py:2054`). Every `get_inbox` approval part is filtered to the caller as named approver (`inbox_api.py:524`, `:587`, `:902`). The page gate is cosmetic; these are the gate |
| **A store manager named as leave approver** | Count as "an employee". They DO have something to decide | They see only rows naming them (`inbox_api.py:524`) |
| **A manager outside the reporting line** | See or decide leave or expense not naming them | Named-approver filter; `_can_action_leave` (`hr_api.py:1019`); `decide_expense` approver check (`:2613`) |
| **A manager with only the Employee role** | See the attendance queue | No submit right, so `_may_review` is false (`attendance_correction.py:301`) |
| **HR outside their companies and branches** | List or decide those people | List: `review_queue_filters` (`:1358`), but see SEC-6. Decide: `_refuse_outside_scope` (`:343`, called at `:2175`) |
| **The raiser of a request** | Decide it | Attendance: `not_yours_yet` owner rule (`:1946`) and `refuse_own_decision` (`:2179`). Leave: `refuse_own_decision` (`hr_api.py:1097`). Expense: (`:2615`) |
| **A leaver with a working login** | See any row | `get_inbox` parts need an ACTIVE Employee (`inbox_api.py:269`). `to_review` does NOT (SEC-6) |
| **Another tenant** | Anything | Separate site and database per tenant. Not re-checked for this slice |

## 4 · Rules that must carry over unchanged (all proven at file:line)

| Rule | Where |
|---|---|
| Raiser cannot decide; nobody decides their own request | `not_yours_yet` `attendance_correction.py:1946`; `refuse_own_decision` `access.py:109`, called at `attendance_correction.py:2179`, `hr_api.py:1097`, `:2615` |
| HR waits two working days where a manager who can decide exists; a manager-raised request is not waited on; punch fix is HR only, no wait | `HR_WAIT_WORKING_DAYS = 2` `:1425`, `hr_may_act_from` `:1490`, `not_yours_yet` `:1926-2011`; `decide` re-asks it `:2190` |
| `decided_as` derived by the server, never sent | `decided_as` `:1874`, used `:2189`; `decide()` has no such argument `:2129` |
| HR scope on decide | `_refuse_outside_scope` `:343`, called `:2175` |
| Decide only with submit right on THIS document | `doc.has_permission("submit")` `:2171`; then `submit()` checks again |
| Punch fix approved only on what the card showed | `seen` token `:2210` |
| Manager-on-behalf switch (unset means on) | `manager_on_behalf_on` `:1541`. Affects raising, not this page; must not be touched |
| Feature off for a company hides the group | `module_access` locks the doctype, so `_may_read` is false and the part is not run (`inbox_api.py:225`); `subscription.enabled_features` `subscription.py:725` |
| Badge counts only what can be pressed today | `inbox_api.py:849` keeps only `can_decide` rows |
| Write calls are POST | `decide` `:2128`, `decide_expense` `hr_api.py:2590`, `open_evidence` `expense_evidence.py:633`. **Not `action_leave`** (SEC-4) |

## 5 · Abuse cases

| Actor and move | What happens today (proven) | Requirement |
|---|---|---|
| Employee types `#approvals` | Router sends unknown or refused panels to Home (`portal.js:4814`, `mayOpenPanel :4798`) | SEC-1 |
| Employee calls `to_review` directly | PermissionError (`attendance_correction.py:2054`) | SEC-1 test |
| Employee calls `get_inbox` directly | Gets their own policies and "my requests", zero approvals. Not a leak | SEC-2 (page must not draw "my requests") |
| Forged `leave_id` / expense `name` / request `name` | Leave: refused unless caller is the named approver (`hr_api.py:1108`). Expense: refused unless `expense_approver == user` (`:2613`). Attendance: submit-on-doc plus scope (`:2171`, `:2175`) | SEC-3 tests |
| **Approver clicks a crafted link** `.../api/method/alvoraa_portal.hr_api.action_leave?leave_id=...&action=approve` | **Approves.** GET allowed, no CSRF on GET, Lax cookie sent on a top-level link | SEC-4 |
| CSRF on the inline POST buttons | Frappe checks the token on POST (`frappe/auth.py:81-97`); the portal sends it (`portal.js:18980`). Note `auth.py:87`: no check if the session has no token. A browser session after login has one (inferred) | SEC-4 test sends a POST with no token |
| HR with no company, or a departed HR login, calls `to_review` | **Lists every waiting request on the site**, with names, explanations and punch details; Approve is then refused | SEC-6 |
| Shift Supervisor given the submit right | Sees the whole queue, unnarrowed, by design (W1D-14, `:1393-1395`) | Not changed here; residual risk R2 |
| Script in an explanation, expense note, name or decline reason | Card code escapes with `gpEsc` (`portal.js:7971-7973`). Leave and expense rows are **new drawing code** | SEC-5 |
| Inline `onclick="acDecide(&quot;'+gpEsc(r.name)+'..."` | HTML-escaping inside a JS string inside an attribute does not protect the JS string. Safe today only because names come from naming series | SEC-5 (new rows use data attributes) |
| "Not yours yet" group leaks rows | It is fed only by `to_review`'s own rows with `can_decide` false. Those are the same rows the Attendance page shows the same person today: HR's in-scope people still with a manager, requests they raised, and punch fixes a non-HR reviewer cannot decide. No new source | PRIV-2 |
| Hash, history or screenshot leakage | Route is a word | SEC-7 |
| One part throws and kills the page and the badge (ALV-250 shape) | Today parts guard reads with `_may_read` | PRIV-3 (balance must not throw) |

## 6 · Requirements

Each must trace to an acceptance criterion. "Test" says how it is proven.

**SEC-1 · The page gate is cosmetic; the server is the gate.** The menu item, bottom-bar
item and `#approvals` route show only when `approvals_total > 0` (APPROVAL_PARTS only,
never policies or "my requests") **or** the caller holds the Attendance Request submit
right. No new endpoint and no new server refusal: the data calls already return nothing
to decide for anyone else. If the nav needs a "may review" flag, add one boolean to the
existing `get_nav_counts` reply, nothing more.
*Test:* as a plain Employee on a test site, `to_review` raises PermissionError and
`get_inbox` returns 0 in every APPROVAL_PART; a browser test types `#approvals` and lands
on `#home`; an employee with 2 policies to read gets no menu item.

**SEC-2 · The page draws only approval rows.** Groups come from APPROVAL_PARTS plus
policies; never `my_requests`. No new query feeds any group.
*Test:* an HR caller with an open request of their own: it is not on the page.

**SEC-3 · Every decision goes through the existing function, unchanged.** Leave through
`hr_api.action_leave(leave_id, action, reason)` with `action` = `approve` or `reject`;
expense through `hr_api.decide_expense(name, action, reason)` with `approve` or
`decline`; attendance through `attendance_correction.decide` with `seen` for punch fixes.
No new decide endpoint, no `ignore_permissions`, no `decided_as` sent.
*Test:* per kind, as a user who is not the named approver, call with a real name: refused
with the server's sentence. As the raiser: refused (SEC-9 log line). A `decided_as` in the
body leaves the stored value as the server derived it (existing test pattern 045).

**SEC-4 · `action_leave` accepts POST only.** Change the decorator to
`@frappe.whitelist(methods=["POST"])`, as ALV-411 did for attendance. Every caller in the
repo already posts: portal `api()` uses `frappe.call` (POST) and `gpSend` posts with a
body (`portal.js:70`, `:18981`); `next-inbox.js:59`; tests call the function directly.
*Test:* a real HTTP GET to the method as the named approver returns 403 and the leave
stays Open; a POST with no CSRF token from a logged-in browser session is refused; a POST
with the token works. Break-check: remove `methods`, watch the GET test fail.

**SEC-5 · Every value from a person is drawn as text.** Names, leave type, expense note,
explanation, decline reason, the server's refusal sentence: through `gpEsc` or
`textContent`. New leave and expense rows pass ids through `data-` attributes and one
delegated handler, never an id inside an inline `onclick` string.
*Test:* an expense note and an explanation of `<img src=x onerror=alert(1)>` and a name
containing `"` render as plain text, run nothing, and the buttons still decide the right
row.

**SEC-6 · The attendance list is never wider than what the caller may decide.** An HR
User or HR Manager with no permitted company (no Company permission and no ACTIVE
Employee) gets an empty queue from `review_queue_filters`, the same answer
`_scope_conditions` already gives `decide` (`attendance_correction.py:339`). The non-HR
reviewer (Shift Supervisor) path stays as it is. **This is the one rule change in the
moved block, and it narrows only.** Surbhi decides; until she does, fail closed.
*Test:* (a) HR Manager whose Employee is set to Left, no Company permission: `to_review`
returns `[]` and the badge is 0. (b) the same as an active HR person of company A: sees
only A. (c) a Shift Supervisor with submit: unchanged from today. Break-check each.

**SEC-7 · Nothing about a request goes in the address.** Route is `#approvals` only: no
name, id, date or reason in the hash, query string, `history` state or page title. The
inbox "Open" for an attendance fix goes to `#approvals`, not to a request address.
*Test:* browser test reads `location.href` and `history.state` after opening and after
deciding.

**SEC-8 · Refusals still leave a trace.** The decide paths keep calling `access.refuse`
(SEC-9, SEC-17, 076-SEC-12). No new log call is needed.
*Test:* one forged decision per kind writes one line to the `security` logger (assert on
the logger at INFO, and once on the real log file on the test bench, because a mocked
logger passed while production wrote nothing, ALV-391).

**PRIV-1 · The row shows the same facts as today, plus "balance after", nothing more.**
No leave description, no medical note, no bank or account, no employee contact, no
bill file name or URL (bill is a yes/no; the file only via `open_evidence`). Any new key
is added to `ROW_KEYS` (`inbox_api.py:112`), which cuts everything else on the way out.
*Test:* assert the exact key set of each part's rows in `get_inbox`.

**PRIV-2 · "Not yours yet" comes only from `to_review`.** Draw rows where `can_decide`
is false with the server's `not_yet` sentence and no Approve or Decline. Never add leave,
expense or any other kind to it, and never work the date out in the browser. The badge
never counts these.
*Test:* HR caller with one row inside the two-day wait and one they raised: both in the
quiet group with the server sentence, badge 0; a manager with no submit right: no
attendance rows at all.

**PRIV-3 · "Balance after" is minimal and cannot break the page.** One number, for the
row's own leave type, on that leave's start date, minus its days. Worked out inside the
leave part's `rows_fn` (already scoped to the caller), as the caller, with no
`ignore_permissions` and no employee id taken from the browser. Never in
`get_nav_counts`. Never stored, never cached. A leave type with no limit shows nothing.
If the balance call refuses or fails for a row, that row gets no value and every other row
and the badge still load. (`get_leave_balance_on` calls `validate_leave_access`, which
refuses a caller who is not the employee's default approver and cannot read the Employee,
`leave_application.py:1596-1605`. A DTC paid-leave row can name an approver other than the
default, so this refusal is reachable. Inferred, not run.)
*Test:* a named approver who is not the default approver and cannot read the Employee:
`get_inbox` returns, that row has no balance, the badge is right. A test asserts the leave
part makes no balance call when `get_nav_counts` runs.

**PRIV-4 · Leave and expense decline need a reason, 1 to 140 letters, kept as the server
rules today** (`hr_api.py:1088-1092`, `:2622-2627`). The reason box says the employee will
read it.
*Test:* empty and 141-letter reasons refused by the server, not only the box.

## 7 · Obligations engaged

| Obligation | What it asks here | Checked |
|---|---|---|
| DPDP Act 2023 s.8(5), reasonable security safeguards; DPDP Rules 2025 r.6(1)(b) "appropriate measures to control access", r.6(1)(c) "visibility on the accessing of such personal data, through appropriate logs" | Server-side scope (SEC-3, SEC-6), refusal trace (SEC-8) | Re-read on dpdpa.com (a mirror, not the gazette) 6 Dec 2026. In force 13 May 2027 per baseline (re-checked 23 Nov 2026) |
| DPDP data minimisation (baseline §2) | PRIV-1, PRIV-3 | Baseline table verified 24 Aug 2026: **past 90 days**, noted in the baseline today |
| ISO 27001:2022 Annex A, access control (baseline §5) | SEC-1 to SEC-6 | From baseline, not re-read |
| OWASP ASVS 5.0, adopted at Level 2 (baseline §5) | Output encoding (SEC-5); no state change on GET (SEC-4) | I did not re-read the ASVS text, so I cite no requirement numbers |

I am not a lawyer. Nothing here turns on a point of law.

## 8 · Questions

| # | Kind | Question | Blocks | Default meanwhile |
|---|---|---|---|---|
| Q1 | Must know (Surbhi) | SEC-6 narrows the moved block for HR logins with no company. Accept it in this slice? | SEC-6 | Narrow (fail closed). Decide already refuses these people |
| Q2 | Should know (Surbhi) | Does any tenant give the Attendance Request submit right to a non-HR role? They see every company's queue (W1D-14). | Residual R2 | No change; record as accepted risk if she agrees |
| Q3 | Should know (Surbhi) | Leave has no "you raised it" rule: HR who files leave for someone (`apply_leave` with `on_behalf_of`) and is also the decider can approve it. Attendance forbids this. Add it later? | Nothing in 099 | Unchanged; a separate ticket |

## 9 · Worries (not findings yet)

- `action_leave` reads the document without a row lock (`hr_api.py:1086`), unlike
  `decide_expense` (`:2610`). Two fast taps rely on Frappe refusing the second submit. I
  did not test it.
- The leave decline reason is stored escaped (`:1141`) and then escaped again when drawn,
  so `&` may show as `&amp;`. A wording bug, not a security one. Not checked on screen.
- `to_review` builds a punch-fix card for a non-HR reviewer who cannot decide it
  (`attendance_correction.py:2078`). Same as today; noted, not widened.

## 10 · Residual risk

| # | Risk | Owner | Accepted? |
|---|---|---|---|
| R1 | If SEC-6 is not accepted: a departed HR login can list one site's whole attendance queue | Surbhi | **Not accepted. Open** |
| R2 | A non-HR reviewer with submit sees every company's queue (W1D-14, existing) | Surbhi | Not accepted in writing. Open, Q2 |
| R3 | Refusal logging fixed in code; not checked that dev or production files receive lines | hrms-devops-engineer | Open |

## 11 · What I could not check

- The running portal, dev or production. I would need a bench with this branch built.
- Whether the `security` log now receives lines on dev or production (R3).
- Whether `validate_leave_access` really refuses on DTC-shaped data (PRIV-3 rests on
  reading the code).
- Whether any tenant has HR logins with no company today (SEC-6 shape). That needs a
  read-only query on each tenant, which needs production access I will not use.

## Subtract pass

Removed: a new server refusal for the page (the data calls already return nothing to an
employee); a view log for the page (no new data is read, and records already show who
decided); a separate requirement for the badge (covered by the existing rule at
`inbox_api.py:849`); a cross-tenant test (no new route crosses sites); an "employee"
definition requirement (folded into SEC-1). Kept the two code changes, because each one
is a real exposure the page makes easier to reach.

## Surbhi's decisions (6 Dec 2026)

- **Q1 / SEC-6: an HR login with no company sees an EMPTY attendance queue** ("An empty list"), matching `decide`, which already treats that login as nobody. This narrows only.
- **SEC-4 / ALV-594 (`hr_api.action_leave` accepts GET): fixed NOW, on its own,** ahead of slice 099 — not inside it. Slice 099 depends on that fix having landed; the spec should keep an acceptance criterion that the leave Approve/Decline on the row is POST-only.

---

## Addendum A · Shift request decided on the row (6 Dec 2026)

**Why:** Surbhi decided on 6 Dec 2026 that shift requests get Approve and Decline on the row,
the same way as leave ("Surbhi's answers to the spec questions", Q1, in `02-functional-spec.md`).
Today nothing in the portal decides a Shift Request. This needs one new write path.
Read in this worktree (3a2fb816): `hrms/hrms/hr/doctype/shift_request/shift_request.py`
(167 lines), its `.json`, `hrms/hrms/hr/utils.py:800`, `alvoraa_portal/hooks.py:656`,
`hr_api.py:2910`. Nothing run.

### What Frappe HR already does, and does NOT do (proven)

| Fact | Where |
|---|---|
| Submit permission by role: HR Manager and HR User on **every** Shift Request, with no row filter. Employee: read, write and create, no submit | `shift_request.json` permissions |
| The named approver gets submit through a share if their role lacks it | `share_doc_with_approver`, `hr/utils.py:800-808`, called in `on_update` |
| `validate_approver` checks that the **approver field** names a listed approver. **It does not check who is submitting.** So any HR User can approve any Shift Request on the site, and the message "Only Approvers can Approve this Request" is misleading | `shift_request.py:107-117` |
| Only a user with submit may change `status` away from Draft | `validate_status_change` `:156-163` |
| `on_submit`: Approved creates **and submits** a Shift Assignment with `ignore_permissions`; Rejected creates nothing. Any other status is refused | `:63-80` |
| Changes are tracked (Version rows) | `track_changes: 1` in the json. Note: no Version rows are written while tests run (`ignore_version = frappe.in_test`) |
| An employee can choose the request's `company` when filing from the portal | `hr_api.submit_shift_request(..., company="")` uses `company or emp.company`, `hr_api.py:2910-2933` |
| The page's rows already list only requests that name the caller as approver, minus their own | `inbox_api.py:902` |

### Requirements

**SEC-9 · One new endpoint that wraps Frappe's own document methods.** For example
`hr_api.decide_shift_request(name, action, reason=None)`, built the same way as
`decide_expense` (`hr_api.py:2590-2632`): `@frappe.whitelist(methods=["POST"])`, Guest
refused, `get_doc(..., for_update=True)`, set `status` to Approved or Rejected, then
`doc.submit()`. No `ignore_permissions`, no `db_set` of status, no copy of Frappe's rules,
no new DocType or field.
*Test:* GET returns 403 and nothing changes. A POST without the CSRF token from a logged-in
session is refused. Two concurrent approves make one Shift Assignment. Make sure each test
can fail first (remove `methods`, remove the lock).

**SEC-10 · Only the named approver decides. Holding an HR role is not enough.** Refuse unless
`doc.approver == session user` **and** that user has an Active Employee record. This is the
same rule as leave (`_can_action_leave`, `hr_api.py:1019`) and expense (`:2613`), and the
same filter the row comes from (`inbox_api.py:902`). Frappe's submit check still runs inside
`submit()` on top of this. We need our own check because Frappe lets every HR User submit
any Shift Request (see the table above). Scope comes from being named: a manager decides
only requests that name them, and an HR person only requests that name them. An HR login
with no company, or a leaver, is named on nothing that the page offers, and the Active
Employee check refuses a direct call. Refusals go through `access.refuse` (SEC-17 style line).
*Test:* as an HR Manager **not** named as approver, call with a real name: refused, and the
status stays Draft. As a named approver whose Employee record is Left: refused. As the
named approver: approved.

**SEC-11 · The raiser cannot decide.** Call `refuse_own_decision(doc.employee, ...)`
(`access.py:109`), **and** refuse when `doc.owner == session user`. That is the
attendance rule (`attendance_correction.py:1946`), and it covers HR filing a request for
someone in Desk and then approving it.
*Test:* the employee is their own approver: refused. A request created by user X with X as
approver: refused.

**SEC-12 · Answer "not yours" before saying anything about state.** Order the checks as
`decide_expense` does: entitlement first, then "already decided". A caller who is not the
approver gets the same sentence whether or not the name exists. A caller who is
entitled gets "This request has already been decided." with **no decider name and no
outcome**. The row then leaves on refresh. **The same fix applies to `action_leave`.**
Today it tells any signed-in caller "{first name} cancelled this request" **before**
checking that they are the approver (`hr_api.py:1100-1102`). That is a small leak of a
first name, but anyone can trigger it by guessing a leave name. Move that check after
`_can_action_leave`.
*Test:* a non-approver probes an unknown name and a cancelled name: same answer, no
name in it. The same probe against `action_leave`.

**SEC-13 · Decline needs a reason of 1 to 140 characters, stored escaped as a Comment.**
Shift Request has no reason field. Store the reason the way leave does: a Comment with
subject `DECLINE_REASON_SUBJECT`, escaped with `escape_html` (`hr_api.py:1141`). Do not
add a field. The reason is drawn as text everywhere (SEC-5). Approve takes no reason.
*Test:* empty and 141-character reasons are refused by the server. A reason of
`<img src=x onerror=alert(1)>` is stored escaped and shows as text on the employee's row.

**SEC-14 · The audit record says who decided, when, and as what.** Who and when: Frappe's
Version row on submit, plus `modified_by` and `modified`. As what: always "named approver",
which SEC-10 makes the only path, so no `decided_as` field is needed. A decline also leaves
the reason Comment, written by the decider.
*Test:* with `ignore_version=False` (tests write no Version rows otherwise), approve one
request and assert the Version row has `owner` = the approver and a status change
Draft → Approved.

**PRIV-5 · The row shows what it shows today, and the reply returns nothing new.** Row keys
stay `name, employee_name, from_date, to_date, shift_type, action, waiting_since`
(`inbox_api.py:155`). The decide reply is `{name, status}` only. It does not carry the
Shift Assignment name, the employee id or the company. Frappe's own `msgprint` names the
assignment and the employee id (`shift_request.py:75-79`). Draw it as nothing, or
suppress it; do not echo it as the toast.
*Test:* assert the exact reply keys. The toast wording comes from the page, not from
`_server_messages`.

**PRIV-6 · The company comes from the Employee, never from the request.** If any scope or
display uses a company for a shift request, read it from the Employee record. The employee
sets the request's own `company` field (`hr_api.py:2933`). Better still, `submit_shift_request`
should stop accepting `company` from the browser. That is a one-line change and the
safe choice; it needs Surbhi's yes because it touches the filing path (Q4).
*Test:* an employee of A files with `company=B`. HR of B is not shown it as theirs, and
(if Q4 is yes) the request is stored with company A.

### The side effect when a shift request is approved (proven, with the risk inferred)

Approval **creates and submits a Shift Assignment** inside Frappe HR, with
`ignore_permissions` (`shift_request.py:64-76`). Frappe chose that, and it is acceptable
only because SEC-10 has already limited who reaches `submit()`. Declining creates nothing.
Cancelling a submitted request cancels its assignments (`:82-89`). The new shift then
changes which shift future punches are judged against. Inferred risks (not run), and
these touch money:
- **Days already marked are not re-judged.** If the dates are in the past, the old marks
  stay, along with their held, red and overtime results.
- **The new shift's own holiday list beats the employee's** (Shift Type `holiday_list`),
  so weekly offs and Absent marking can move.
- A punch outside the new shift's window has no shift and **is lost on rebuild**.
- An overlapping existing assignment makes the approval fail with Frappe's sentence.

**SEC-15 · State the side effect before the tap, and treat this write as Tier 1.** The row
says what approval does, for example "Approving changes their shift from {date}. Days already
marked are not changed." The engineer's build gets an independent security check, because
pay follows the shift.
*Test:* approve a request with a past from-date on a copy of DTC-shaped data. The
assignment exists, and past Attendance rows are unchanged. Record that as the known
behaviour.

### Questions added

| # | Kind | Question | Blocks | Default meanwhile |
|---|---|---|---|---|
| Q4 | Should know (Surbhi) | Stop `submit_shift_request` taking `company` from the browser (PRIV-6)? | Nothing in the row; it is a filing fix | Read the company from Employee wherever 099 needs one |
| Q5 | Must know (Surbhi) | May HR decide a shift request that does not name them (an HR override)? | SEC-10 | **No.** Named approver only, as for leave |
| Q6 | Should know (Surbhi) | May an approval be back-dated, given that past days are not re-judged? | SEC-15 wording | Allow it, as Frappe does, and say so on the row |

### Residual risk added

| # | Risk | Owner | Accepted? |
|---|---|---|---|
| R4 | Desk still lets any HR User submit any Shift Request (Frappe's own rule). The portal path is narrower; Desk is not | Surbhi | Open |
| R5 | A shift change does not re-judge days already marked (money) | Surbhi | Open, Q6 |

**Subtract pass (addendum):** removed a `decided_as` field, a decline-reason field, an HR
override path and a re-mark job after approval. Each is either already covered (Version
row, Comment, the named-approver rule) or is a new policy that is not mine to add.

## Surbhi's decisions on Addendum A (6 Dec 2026)

- **Q5: named approver only** decides a shift request from the page (no HR override on the page; Desk unchanged — R4 stands).
- **Q6: only today and future** — a shift request that starts in the past cannot be approved from the page; the row says to ask HR. (SEC-15's warning is then only for requests that start today.)
- **Q4: yes** — the server ignores the company the browser sends when an employee files a shift request and takes it from the Employee record (PRIV-6).

## Addendum B · Answers to the spec's Q12 (6 Dec 2026)

**(1) Naming who decided: confirmed, with two conditions.** The BA's rule is sound. Only a
caller who passes the entitlement check (SEC-10: named approver with an Active Employee
record) hears "Already approved by {name}". That person can already read the document
through Frappe HR's approver share, so the decider's name tells them nothing new.
Everyone else gets the one "not yours" sentence, and a name that does not exist gets the
same sentence. This replaces SEC-12's "no decider name" for entitled callers only.
Conditions:
- (a) The entitlement check runs **before** any document state is read into the answer, for
  shift **and** leave. `action_leave`'s "{first name} cancelled this request" must move
  after `_can_action_leave` (`hr_api.py:1100-1102`). Otherwise AC-76's "a stranger gets
  not yours" is false for leave.
- (b) Use the decider's full name from `modified_by`, never their email address or login.

**(2) `past_start`: accepted.** It is one boolean worked out from `from_date`, which is
already on the row, so it shows nothing new. PRIV-5 is amended to allow it. Conditions:
- (a) It uses the server's date (`frappe.utils.nowdate()`, the site's time zone).
- (b) It only changes what the page draws. The refusal in the decide call (AC-78) is the
  control, and it re-checks the date on the server.
- (c) Not a security point: a count that leaves out past-start rows while the list shows
  them breaks the inbox's own "a count equals its list" rule (`inbox_api.py` docstring).
  It is the BA's call, and it needs the pinning test AC-85 already names.
