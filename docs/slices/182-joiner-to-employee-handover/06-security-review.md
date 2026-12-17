---
slice: 182-joiner-to-employee-handover
ticket: ALV-711
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-17
risk_tier: 1
verdict: no P0. Every finding F1-F5 was fixed in 0ebf21ad7 and re-verified in code; the human gates and the per-tenant checks are still open. Nothing here is an approval - Surbhi decides.
---

# Slice 182 — security and privacy review

**What I reviewed.** The findings were written against head `d80954c85`; the engineer's fixes
landed as `0ebf21ad7` while I was writing, and §2 now records what I re-verified in that
commit. Worktree `/Users/mac/hr-app/.claude/worktrees/182-joiner-to-employee-handover`,
branch `slice/182-joiner-to-employee-handover`, head `d80954c85`, diff `193f1c26f..HEAD`
(8 commits, 15 files, 2,326 added lines). I read the whole of `joiner_login.py`, every diff
hunk in `auth.py`, `hooks.py`, `joiner_invite.py`, `joiner_to_employee.py`, the submission
controller, both doctype JSONs, the form script, and the two test files. I read Frappe
**16.35.0** and ERPNext source **read-only** in the already-running container `a104t-bench`
(`rate_limiter.py`, `auth.py`, `app.py`, `utils/error.py`, `utils/__init__.py`,
`utils/logger.py`, `user.json`, `employee.py`). **I touched no production or dev tenant and
ran no site of my own.**

**I wrote `01c`, so I am marking my own requirements.** That is the builder-approves-its-own-work
trap in reverse: it is fine for marking, and it is why the two P2 items below are written as
findings for someone else to judge, not as things I have quietly closed. If Surbhi wants a
second pair of eyes on anything, make it finding **F1**.

**Label key:** **Proven in code** (file and line) · **Proven by reading Frappe source** (file
and line, container named) · **Proven by someone else's run** (whose, which test) ·
**Inference** · **Not checked**.

---

## 0. Stop-the-line items

**None. No P0.** I found no cross-tenant leak, no permission bypass, no secret in a file, and
no personal data reaching a model.

**Every finding below — F1 to F5 — was fixed in `0ebf21ad7` while this review was being
written, and I have re-verified each one in the code.** F2's original premise was mine and it
was wrong; it is corrected in place, with the mechanism that is actually true. What remains
open is not code: the human gates and the per-tenant checks in §7, and the residual risks in
§9 that only Surbhi can accept.

---

## 1. Every SEC and PRIV requirement from `01c`

Numbered as `01c` numbers them (SEC-1 … SEC-8, PRIV-1 … PRIV-5; written there as `181-SEC-n`).

| # | Requirement | Verdict | The mechanism in the diff, and the proof |
|---|---|---|---|
| **SEC-1** | The starting password is never published | **Met**, in a changed form | Counsel's ruling of 16 Dec made the shared value moot: `_a_password()` (`joiner_login.py:182-196`) draws a fresh one per person from `_new_credential()` (`joiner_invite.py:385-400`, `secrets`). **Proven by running it:** `python3 scripts/check_no_demo_passwords.py` passes, 43 files, and the file list now includes `joiner_login.py` (`scripts/check_no_demo_passwords.py:62`). **Proven by running it, and re-checked after the folder was committed:** when I first looked (at `d80954c85`) the slice folder was untracked, with `git ls-files` **0** and `git log --all` **0 commits**. It has since been committed on this branch as `23d3e5814`, so that sentence no longer holds — **the scrub does**: `git grep` over `HEAD` finds no three-word-plus-two-digit literal anywhere in the committed folder, and the only password line in the brief is the withheld placeholder. No `password = "…"` literal in the diff. Clauses 2 and 3 (one configured value, refuse when unset) fell away with the decision, correctly. |
| **SEC-2** | HR's own rights, at most one new bypass | **Met** | Exactly **one** `ignore_permissions` in the new module (`joiner_login.py:320`, removing the joiner role), argued in the ceiling test with the reason beside it (`test_portal_security_010.py:1080-1086`, `joiner_login.py: 1`). `joiner_to_employee.py` stays **0**; `auth.py` gains none (`test_no_new_bypass_in_auth`). The Employee link is saved with HR's own rights and **read back** (`joiner_login.py:311-315`). The promotion test runs as `HR Manager`, not Administrator. |
| **SEC-3** | Submission name only; five gates; no cache | **Met, with one clause proven only in code** | **The oracle is closed.** Both endpoints take one argument: `issue_a_new_password(submission: str \| None = None)` (`joiner_login.py:455-457`) and `sent_to_wrong_number(submission: str \| None = None)` (`:601-603`). No user id, no email, no username anywhere in either signature or body. Gates, all in `_the_row_for_a_login_button` (`:414-435`): `Cache-Control: no-store`; `_require_hr(…, HR_ROLES_WIDE)`; `require_form_on()` (Issue only — see §3); `_the_submission(submission, "write")`, which calls `doc.check_permission` with the document so a Company User Permission applies (`joiner_to_employee.py:59-83`); a row lock (`for_update=True`); `methods=["POST"]` and `_limited(HR_KEY, "user", limit=30)` on each endpoint. One sentence for "no such row" and "not yours" (`:430-432`, test `test_missing_and_not_yours_get_the_same_sentence`). Staleness is read from the **database** on every call (`:497`), not from the Redis "chosen" key. **Rate-limit buckets are per endpoint, not shared** — **proven by reading Frappe source**: the key is `rl:{form_dict.cmd}:{identity}` (`frappe/rate_limiter.py:148`, `a104t-bench`), and the test engineer measured 30-allowed/31st-429 on **both** buttons. **The clause proven only in code:** the company scope (AC-82) has no test on either side; an HR User narrowed by a Company User Permission asking for another company's row was never run. |
| **SEC-4** | Username read back, or no login handed over | **Met** | `_write_the_username` writes with `set_value` inside a savepoint so the database's unique key raises, redraws on a duplicate, and **reads the stored value back** before returning (`joiner_login.py:156-177`); five failed draws return `None` and the promotion refuses with words (`:325-327`, `_words["username"]`). Tests: clash redrawn and read back, five clashes make no login. Frappe's silent blanking for a non-System-User is the reason, and it is written in the docstring. |
| **SEC-5** | The site-wide username switch is a human act, with a count taken first | **Partly met** | Clauses 1, 3 and 4 **met**: the code never writes System Settings (`grep`: the only reference is a read, `joiner_login.py:127`; plus a static test banning `set_single_value`/`set_default`), and with the switch off the link completes, changes no login, and tells HR which setting and who turns it on. **Clause 2 is not done:** the per-tenant read-only count of accounts that already carry a username — the reason being §0.2 of `01c`, that stock Frappe has already filled most usernames from the first name. That is a release step, not code, and it is still open. |
| **SEC-6** | The lock catches this account, proven over real HTTP | **Met** | `lock_until_password_chosen` is a deny-by-default path allow-list (`auth.py:379-383`), so `/app` — which a System User can now reach — is **not** in it and is redirected like any other page (**proven in code**; the desk path itself was not opened in a browser). Counsel's "fail closed" is built narrowly: from the line where the code knows the person is on a starting password, an error refuses instead of letting them in (`auth.py:410-436`); everything above still fails open, which is Surbhi's decision of 17 Dec. **Proven by someone else's run:** the test engineer's `test_joiner_http_182_qa.py` runs a real Werkzeug server and asserts the six steps of AC-65, with a break-test (lock off → no redirect). The honest sentence stays the honest sentence: *the portal is unusable until they choose a password, unless the lock itself breaks*, and the code comment says in plain words that the narrow fail-closed closes very little. |
| **SEC-7** | The credential reaches the response and nothing else | **Met after the fix in `0ebf21ad7`** (it was partly met at `d80954c85` — finding F1) | Met for the password **variable**: it is never put on a document (`update_password` writes the hash only, `joiner_login.py:199-208`), never in a job argument (**proven by someone else's run**, `TestNoJobCarriesThePassword182`, break-tested), never in a log, `throw`, `msgprint` or the audit `reason` (AST test `test_no_log_or_throw_takes_the_password` bans `password`, `pwd`, `message`, `made` as arguments to those calls), and appears exactly once in the response. `_fresh_error` (`:353-363`) raises a clean exception from a frame that holds nothing, which is the right instinct. **Not met for the built message.** Frappe's Error Log snapshot prints frame variables and redacts them **by variable name** — `password`, `passwd`, `secret`, `token`, `key`, `pwd`, matched with `re.search` (**proven by reading Frappe source**: `frappe/utils/error.py:68` uses `get_traceback(with_context=True)`; the blocklist is `frappe/utils/__init__.py:336-372`; the matcher is `traceback_with_variables/core.py:316`). At `d80954c85` the locals holding the whole WhatsApp message were named `message`, `made`, `out` and `login`, none of which matches; `0ebf21ad7` renames them all to contain `password`, which closes it. Detail in §2, F1. |
| **SEC-8** | One audit row per handover; the state line is the detection | **Met for the rows; the state line is unproven on screen** | Rows are rows, not log lines: `_write_joiner_row` inserts an `Alvoraa Photo Access Log` with `reference_name`, `company`, `source`, `viewed_by`, `viewed_at`, `viewed_on_date` and `reason` (`joiner_invite.py:879-908`), with `commit=False` so the row and the change are atomic. Three new `source` values added to the existing Select — no new doctype, no new pipeline. No per-day dedupe. `reason` is **Small Text**, so the breach sentence is not truncated (**proven**, the doctype JSON). Read is System Manager and HR Manager only, narrowed by company through the existing hook. Tests: one row per press; a failed audit write refuses the press. **Unproven:** the four state-line texts have no unit test and no browser trace (test report gate B). |
| **PRIV-1** | The username: a name on a unique, globally searchable field | **Met, and my own open question is now closed** | No new surface carries it: `the_state` returns `first_name`, `kind`, `date`, `days` and words — **no username** (`joiner_login.py:648-683`); the form script stores nothing. The open clause-3 question in `01c` is answered: **`User.search_fields` is `full_name` only** (**proven by reading Frappe source**, `user.json`, `a104t-bench`), so a Link lookup does not expose `username`; `in_global_search` was already 1 and global search applies the reader's own permissions, and read on `User` is System Manager only. The correction to 079-SEC-1 clause 4 stands: the username carries the person's name, and the docs must not claim otherwise. |
| **PRIV-2** | The message is built, shown and forgotten | **Met, subject to F1** | Built in the response (`_the_message`, `:222-278`), rebuilt on each issue, stored on no document, no Comment, no Version, no File, no cache (`no-store`), no browser storage (**proven in code**: the form script holds it only in a dialog `textarea`; no `localStorage`, no `console.log`). The engineer's test searches `Version.data`, `Comment.content`, `Comment.subject` and the access-log `reason` for the value and asserts `message_log` is empty. The only stored thing is `expires_on`, a datetime. |
| **PRIV-3** | Minimisation: four values and a name | **Met** | `_the_message` substitutes **first name, username, password, site address, HR contact** and nothing else (`:222-278`). No employee id, designation, branch, department, joining date, mobile number, personal email, salary or document detail. Test: order and contents, plus "no joiner details". |
| **PRIV-4** | A credential that leaves the product, and what we do when it goes wrong | **Met in the product; the human drill is still owed** | The breach button does what counsel asked, in the order that matters: **the evidence is read before anything is cancelled** (`sent_to_wrong_number:618` calls `what_we_found` before `_new_message` at `:624`), and the engineer break-tested that order. `what_we_found` (`:530-560`) swallows nothing silently — any failed read returns `unknown`, and `_the_finding_words` then says "treat it as if someone did" rather than "nobody signed in" (test `test_unreadable_evidence_never_says_nobody_signed_in`). The record holds the time, who pressed it and what was found, and **never a password** (§3). Counsel's CERT-In line is built **word for word** as Surbhi approved it on 17 Dec, as item 4 of "What your company needs to do now", in every state, bolded where a sign-in was recorded or could not be read (`joiner_login.py:580-598`, form script 589-597); a test asserts "CERT-In", "Data Fiduciary", "unauthorised access" and "72" do not appear. **Still owed:** the tabletop run. A runbook nobody has exercised is a document, not a capability. |
| **PRIV-5** | Retention: what outlives what | **Met** | The guard is one early return, **outside** the `try`, so "cannot tell" never becomes "delete it" (`alvoraa_joiner_submission.py:338-346`), and it covers all four callers of `erase`. Break-tested by the engineer: with the guard removed, 5 of 6 tests fail for the right reason. `_close_the_sign_in` skips only under the link flag, and a terminal row cannot be moved to another status (`_refuse_a_revival`), so a promoted login cannot be closed by a later status edit. Nothing is deleted or purged by this slice; legal hold is untouched. |

---

## 2. Findings against the code

Each one is *this actor, in this state, calling this path, sees this data*. Worries that I
could not write that way are in §5.

### F1 · P2 / Major — the built message is not covered by Frappe's traceback redaction

**Actor and state:** a System Manager at the tenant, reading **Error Log** after a promotion
in which anything unexpected happened **after** the message was built.

**Path and data.** Frappe writes an error snapshot when the HTTP status is 500, **or whenever
`developer_mode` is on, for any exception except four** (`frappe/app.py:448-449`;
`EXCLUDE_EXCEPTIONS` is only `AuthenticationError`, `CSRFTokenError`, `SecurityException`,
`InReadOnlyMode` — `frappe/utils/error.py:20-25`). The snapshot is
`get_traceback(with_context=True)`, which prints each frame's variables and redacts them
**by variable name only**, matched with `re.search` against
`password|passwd|secret|token|key|pwd|client_secret`
(`frappe/utils/error.py:68`; `frappe/utils/__init__.py:336-372`;
`traceback_with_variables/core.py:316` — all read in `a104t-bench`, Frappe 16.35.0).

The variable **`password` is redacted**. The variables that hold the **whole WhatsApp message,
password included**, are not:

| Frame | Local |
|---|---|
| `joiner_to_employee.link_the_employee` (`:262`) | `login` |
| `joiner_login.link` (`:376-409`) | `made` |
| `joiner_login.issue_a_new_password` (`:465-474`) | `out` |
| `joiner_login.sent_to_wrong_number` (`:622-643`) | `message` |

Two concrete ways there: (a) an unexpected error in the five lines **after**
`login = joiner_login.link(...)` — `_days(...)`, the logger line, the dict build
(`joiner_to_employee.py:264-301`) — is outside every `try` in this slice, so it becomes a 500
and the snapshot carries `login`; (b) on any tenant with `developer_mode = 1`, the
`_fresh_error` path in `sent_to_wrong_number` throws a `ValidationError` while `message` is
set, and that is snapshotted too.

**Why it matters more than it looks.** Error Log is readable by System Managers, survives
rotation, and this is a live credential for a named new joiner next to their first name and
username. The engineer's own test asserts Error Log count is unchanged **on the happy path
only**, so no test would catch this.

**Fixed in `0ebf21ad7`, verified in code by me.** The rename is exactly the smallest fix: the
four locals are now `password_login` (`joiner_to_employee.py:262`), `password_made`
(`joiner_login.py:386`, `:493`), `password_out` (`:477`) and `password_message` (`:515`, `:637`),
plus `password_lines` inside the builder — so Frappe's own blocklist redacts every frame. Two
tests force an error after the message is built and assert the value is absent from
`get_traceback(with_context=True)` (`test_joiner_handover_182.py:420`, `:704`). The response
keys did not change. **Verdict: fixed.**

**Still worth one read, whatever the fix:** whether `developer_mode` is 1 on `dev.alvoraa.co`
or any tenant. It is what decided this finding's severity, and it widens what *any* future
exception in this app prints. **Not checked** by me — DevOps, one read of the site config.

### F2 · P2 / Major — nothing read back the row that carries the promoted account's whole scope

**Corrected 17 Dec 2026, after the engineer disproved my first premise. My earlier version of
this finding said the scope rests on ERPNext's `create_user_permission` checkbox, which HR can
untick. That was wrong.** The finding and the fix both stand; the risk is a different one. The
wrong version is replaced rather than kept, with this note in its place so nobody quotes the
wrong mechanism back.

**What is actually true.** Our own `own_record_permission.sync` writes the same User Permission
row whenever an Employee is linked, **whatever the checkbox says** — **verified in code by me,
independently**: `on_employee_update` is wired on `Employee.on_update`
(`alvoraa_portal/hooks.py:409`) and calls `sync(doc.user_id, doc.name)` on any change of
`user_id` (`own_record_permission.py:103-114`); `_due` asks only that the login is enabled and
holds no excluded role (`:60-65`), and a promoted account holds `Employee` alone. There is a
second net at sign-in (`on_login`, `hooks.py:35`). The module exists for exactly this reason
and says so in its own docstring: ERPNext writes the row only when the box is ticked, our
account script linked logins with `set_value` and ran no hook, and **no login at DTC had one**
(ALV-249 / ALV-261). **The engineer proved it by running it:** with the box off, the row was
still created. So the checkbox alone cannot strip a promoted account's scope.

**The real risk, which is why the fix stays in.** Nothing in the promotion read back the row
that carries the entire row scope of the account it had just made. If **our own hook goes
missing** — unregistered in `hooks.py`, an exception swallowed, a role added to
`excluded_roles()` — and the checkbox is off as well, there is no row, and the Employee role
has `read` and `report` on `Employee` and **plain `read` on `Salary Slip` with no `if_owner`
and no row filter** (**proven**: `hrms/hrms/payroll/doctype/salary_slip/salary_slip.json` in
this worktree; and `hrms/hooks.py:155-170` has **no** `permission_query_conditions` for
`Employee` or `Salary Slip`). The promoted joiner would then list every employee record and
every payslip at that tenant.

**How narrow the real gap is, said plainly:** the engineer's test has to switch off **both**
the checkbox **and** our own hook to reach the refusal (`test_joiner_handover_182.py:401-413` —
`create_user_permission` is cleared *and* `own_record_permission.sync` is patched to return
`None`). Two independent mechanisms have to fail together.

**What ships (commit `0ebf21ad7`).** The promotion now reads the row back after the Employee
save and refuses with a new reason `no_scope` when it is absent: no login made, no password
drawn, the joiner role kept so HR can press **Issue a new password** once it is put right
(`joiner_login.py:320-325`; `_words["no_scope"]` at `:107-112`; `FIXABLE` at `:122`). Two
tests: the refusal path, and `test_the_default_gives_the_row_scope`, which asserts the row
exists on the ordinary path. **Verdict: fixed.**

**Unchanged by the correction:** this was never a hole for the 114 existing employee logins
either — but the reason is **our hook**, not the default value of the checkbox.

**One small thing left, P4.** The new code comment (`joiner_login.py:321-322`) still says
ERPNext writes the row "only when Create User Permission is ticked", which is the premise I got
wrong, and `_words["no_scope"]` sends HR to that checkbox. **The words to HR are fine** —
ticking the box and re-saving does make ERPNext write the row, so the advice works — but the
comment should name our own hook as the usual writer, or the next reader inherits my mistake.

### F3 · P3 — the breach record used to depend on a successful password draw. **Fixed**

At `d80954c85` the record was written only inside `if message:`, so if `_a_password` failed
five times against a strict site password rule, nothing was cancelled and nothing was recorded,
and the leaked password stayed live. Counsel's duty — report from the moment of discovery —
survives a feature switch, so it must also survive a failed draw.

**Fixed in `0ebf21ad7`, verified in code by me, and built the way I would have asked for.** The
order is now: read the evidence, **replace the old password with `secrets.token_urlsafe(32)`
that nobody is told**, write the record, and only then try for a new password HR can send
(`joiner_login.py:636-646`). When no new password can be made, HR is told the old one is dead,
the record is saved, and to press **Issue a new password**. The test asserts all four facts
and then that HR can indeed issue one
(`test_the_breach_is_recorded_and_the_old_password_dies_even_if_no_new_one_can_be_made`).
**Verdict: fixed.**

### F4 · P3 — a refused expired starting password leaves no trace anywhere on a real tenant

`refuse_an_expired_starting_password` runs in `on_login`, which Frappe calls **before**
`make_session` (`frappe/auth.py:171-178`, **proven by reading source**) — so the refusal
correctly leaves no session, and also **no `last_login` and no login-feed Activity Log row**
(both written at session creation, `frappe/sessions.py:292`). The only record is
`frappe.logger("alvoraa").warning(...)` (`auth.py:973`), and a Frappe logger's level is ERROR
on anything that is not a dev server (`frappe/utils/logger.py:12`; no `log_level` in the bench
config I read). The test engineer measured this and calls it finding 2. **Nothing in my `01c`
depends on that line** — SEC-8 deliberately says the audit is the row and forbids calling a
log line an audit trail — so no requirement moves. What is lost is **detection**: repeated
attempts with a stale credential are invisible. The expiry *refusal* is real; the *noticing*
is not. **Fixed in `0ebf21ad7`, verified in code by me:** the line now goes through
`hrms.alvoraa_hr_core.access.security_logger()`, which raises its own level to INFO and so does
reach `security.log` (`access.py:29-67`, ALV-391's fix — I re-read it rather than trusting my
own earlier worry), wrapped in a `try` so a log line can never stop the refusal
(`auth.py:973-984`). **Verdict: fixed.** The 2 MB rotation limit still applies, so this is
recent-misuse evidence, not a year-later record.

### F5 · P3 — a refused breach press was logged as the other button. **Fixed**

At `d80954c85` the helper hardcoded `_require_hr("issue_a_new_password", …)`, so an
unauthorised attempt on **Sent to wrong number** was attributed to **Issue a new password** in
the one record an investigation would read. **Fixed in `0ebf21ad7`, verified in code by me:**
the helper now takes the endpoint name and each button passes its own
(`joiner_login.py:426`, `:475`, `:625`), with a test asserting the recorded endpoint ends in
`.sent_to_wrong_number`. **Verdict: fixed.**

### F6 · P4 — one more security-log line per promoted joiner

After promotion the row is terminal and the account is open, so a joiner who types their old
mobile number hits branch 4 of `_the_sign_in_hr_made_for` — refuse and log
(`auth.py:793-800`, `:848-849`). **It fails closed, which is right:** the old mobile number
does not become a second working login (**proven in code**). But the handler keeps about
100 KB × 20 files, so a benign line per hire competes with real refusals for that window.
Tidiness, not a hole. This is worry 1 of `01c`, now observable.

### F7 · P4 — a realistic-looking example credential in a public repository

`tiger-lamp-maple-74` appears in `joiner_invite.py:394`, `www/alvoraa-login.html:524` and
`docs/slices/079-…/03-implementation-notes.md:196`. It is **pre-existing, not in this diff**,
and it is nobody's password — every password is drawn per person. Noting it because the review
brief asks about realistic-looking examples, and because it sits in a public repo beside the
generator's own word list.

---

## 3. The four things the brief asked me to look at hardest

**The oracle risk I raised myself (abuse case A4).** **Closed, proven in code.** Both
endpoints take `submission` and nothing else (`joiner_login.py:455-457`, `:601-603`); the
account is found from the saved row (`doc.user`). Nobody can ask "is this account still on the
starting password?" about an account they cannot already read, because there is no way to name
an account. There is no test that passing an extra user id is ignored — none is needed, the
signature is the proof, and Frappe passes only arguments that match it.

**The breach button's missing gate.** **Exactly as Surbhi decided on 17 Dec, and nothing else
moved.** `needs_the_feature_on=False` is passed by `sent_to_wrong_number` alone
(`joiner_login.py:612`); `issue_a_new_password` keeps `require_form_on()` (`:463`, via the
default). The other guards sit **above** the switch in the same helper and are untouched: HR
role, write permission on the row through `_the_submission(submission, "write")`, company
scope through that same document check, the row lock, `no-store`, and — on the endpoint
itself — POST only and the 30-an-hour limit. The test engineer break-tested it **both ways**:
put the gate back and the breach test fails with 417; take the gate off Issue and the Issue
test fails with 200. The one flaw I found was not in the gating but in the refusal label (F5),
and it is fixed. Line numbers in this paragraph are `d80954c85`; the helper now also takes the
endpoint name, so they shift by a line or two at `0ebf21ad7`.

**The breach record.** Holds the time (`viewed_at`), who pressed it (`viewed_by`), what was
found (`reason` = the finding sentence plus "Cancelled at <time>"), the submission, the day and
the company; it is a **row**, not a log line; `reason` is Small Text so nothing truncates; and
it carries **no password** — the finding sentence is built from `_the_finding_words`, which
substitutes a date and a first name only (**proven in code**, `:563-577`, `:626-627`). The
evidence is read **before** the cancel (`:618` before `:624`), break-tested by the engineer.
It is written in the same transaction as the cancel, so a cancel with no record cannot happen
(`commit=False`), and since `0ebf21ad7` neither the cancel nor the record waits on a new
password being made (F3).

**The audit trail for a promotion, and the log-line question.** The promotion's audit is a row
(`HANDED`, with `reason = "was Website User; roles: Alvoraa Joiner"` for the by-hand undo), not
a `frappe.logger` line. I checked every logger call added by this slice: two are `.error`
(`_fresh_error` at `:362`, and the expiry look-up failure at `auth.py:966`) and therefore do
reach a file at Frappe's ERROR default; **one is `.warning` and therefore does not**
(`auth.py:973`, F4). **No SEC or PRIV requirement rests on a line that does not exist in
production.** The refusal lines that `_require_hr` writes **do** land, because
`security_logger()` raises its own level to INFO (`access.py:62-66`) — ALV-391's fix, which I
re-verified rather than repeating my own earlier worry.

---

## 4. The account is now a System User — what that widens

Surbhi's decision of 17 Dec, taken on facts that were stated: all 114 accounts holding the
**Employee** role on the test bench are System Users, and the "Employee Self Service" user type
has never been used here. Frappe derives the type from the role having desk access, so the
promotion no longer writes `user_type` at all — one fewer write.

**What a System User with the Employee role can reach, measured.** 82 `DocPerm` rows grant that
role `read` at permlevel 0 (**proven by running it**: one read-only query of `tabDocPerm` on
`test_site` in `a104t-bench`, 17 Dec 2026), many with `report` and some with `export`. The
widening against the originally specified lighter type is real: **desk access (`/app`), report
view and export flags on things like Attendance and Employee Advance, and plain read on Salary
Slip.** The widening against **every other employee login at the tenant is zero** — this is the
same bundle they already carry, which is the honest framing and the one Surbhi was given.

**Two things I checked rather than assumed:**

1. **The first-use lock still catches a System User.** `lock_until_password_chosen` works from
   a path **allow-list**, so `/app` is not exempt (`auth.py:379-383`). A promoted joiner on the
   starting password is redirected from the desk as from anywhere else. Proven in code; the
   desk path was not opened in a browser.
2. **Row scoping comes from ERPNext's automatic User Permission, not from our code** — which is
   finding **F2** — which I got wrong first time and corrected: the row is written by our own
   `own_record_permission` hook whatever ERPNext's checkbox says, and the promotion now reads
   it back and refuses when it is missing.

No report, list view, export column or notification in this diff carries the username or the
message.

---

## 5. Worries — not findings

1. **`developer_mode` on a real tenant** turns F1 from unlikely into ordinary. I will not read
   a tenant's config; DevOps should.
2. **An open session outlives the 7 days.** The expiry is judged at sign-in only. A joiner who
   signs in on day 6 and never closes the tab is not cut off on day 8. `clear_sessions` runs at
   every issue, so the window is bounded by HR's own actions. Nobody asked for more.
3. **The kept-but-not-promoted account** (the username switch is off) stays open until
   retention, by Surbhi's default A9. The joiner cannot actually sign into it — the mobile-number
   route refuses a terminal row with an open account (branch 4) — so the account is alive but
   unreachable by its owner. That is safe and slightly surprising; it is worth one sentence in
   the HR how-to.
4. **Error Log readers.** Everything above about Error Log assumes System Managers at a tenant
   are trusted with it. They are, today. It is still the widest audience of any store in this
   slice.

---

## 6. Compliance verification

| Obligation | Source | Verified | Where it stands after this slice |
|---|---|---|---|
| Reasonable security safeguards | DPDP Act 2023, s.8(5) | Counsel answered **16 Dec 2026**; baseline rows 24 Aug / 23 Nov 2026 | **Improved, and the improvement is counsel's own list:** unique password per person, 7-day expiry, the global reset setting locked by a `validate` hook (`joiner_login.py:688-704`, break-tested), and the delete-this-message line in Hindi and English (`:252-253`). All four built. |
| Breach: intimation to the Data Principal and the Board; detailed report in 72 hours | DPDP Act 2023 / Rules 2025, as **counsel answered 16 and 17 Dec 2026** | Counsel's words, dated, in `00-counsel-answers-2026-12-16.md` | **Supported, not performed.** The screen says plainly that the **employer** notifies the Board, not Alvora, and that the clock runs from **discovery**, not from the button — both confirmed by counsel on 17 Dec. The product gives HR the three things a report needs: what was found, when, and who. It sends no notice, and says so on screen. |
| CERT-In's shorter clock | Counsel, **17 Dec 2026**, in their own terms: accidental disclosure of live login credentials can count as a reportable breach or unauthorised access, especially if someone signed in before the password was cancelled | Counsel's answer, 17 Dec 2026 | **Built, word for word as Surbhi approved it on 17 Dec**, as item 4 on the wrong-number screen, in every state, with extra prominence where a sign-in was recorded or could not be checked. It names six hours, does not name 72, and avoids the three acronyms — all three choices are deliberate and a test holds them. I have **not** independently re-verified the six-hour figure against the CERT-In text; I am quoting counsel and Surbhi, with their dates, and I am not a lawyer. |
| Logs for 180 days in Indian jurisdiction | CERT-In Directions, 28 Apr 2022 | Baseline, stale (24 Aug 2026); partially re-checked 16 Dec against secondary sources | Unchanged. This slice adds no log pipeline. F4 narrows what is there. |
| Data minimisation | DPDP Act 2023 | 24 Aug / 23 Nov 2026 | **Improved.** Five values in the message and nothing else; the message is stored nowhere. |

**Does anything we now store create an obligation nobody planned for?** One thing, and it is
small: the breach record's `reason` holds a short narrative with the worker's **first name**
and a date, kept **indefinitely** under Surbhi's decision of 19 Nov 2026 and against counsel's
18 Sep 2026 position. This slice adds rows of the same kind to the same table and inherits that
decision rather than making a new one. It is worth putting in front of counsel the next time
anything else goes to them (it was `01c` Q3 and it blocks nothing).

---

## 7. What I could not check, and what it would take

| Not checked | What would settle it |
|---|---|
| Company scope on either endpoint (AC-82) | One test: a second Company, a Company User Permission on an HR User, a submission on each. **An empty result with no User Permission set is not a pass** — it means the wrong fixture. |
| `developer_mode`, `minimum_password_score`, `force_user_to_reset_password`, `allow_login_using_user_name` on any real tenant | One read-only query per tenant, in the switch-on dry run (SEC-5 clause 2) |
| Any screen, in any browser | Gate B of the test report. No test has opened one. |
| Any permission behaviour as any role on any site, by me | I ran no site. Every access sentence here is read from code, permission rows or Frappe source, or is credited to the test engineer's run. |
| Production's log level and config | I will not read production. The claim stands as "proven in a bench, inferred for production". |

**What must exist for each control to be observable** — so "0 findings" means something: a
tenant with pre-onboarding on **and** the username switch on; a joiner row at Submitted with an
Employee record; the Employee **Active** with `user_id` set, or the lock returns early and every
lock test passes for the wrong reason; a second Company with a User Permission for the scope
test; and, for the breach screen, an account whose `last_login` is set, or the "a sign-in was
recorded" state — the exact state counsel says makes the six-hour rule bite — is never seen.

---

## 8. Subtract pass

I removed from my own draft: a proposed audit row for each expired-password refusal (no
obligation names it, and F4's one-line logger change is cheaper); a request for a second
permission-query hook on the joiner submission (that is R4, inherited, and a per-tenant count
answers it without code); a suggestion to record the new username on the handover audit row
(the submission reference already reaches it); and a fourth P3 about session lifetime (it is
worry 2, not a finding). **Nothing else could go without losing a requirement.**

---

## 9. Residual risk

| # | Risk | Severity | Owner | Accepted on |
|---|---|---|---|---|
| **R1** | The window between HR pressing the button and first sign-in. **Now bounded:** a unique password and a 7-day expiry replace the shared value and the endless window. | **Medium** (was High) | Surbhi | Closed in substance by her decisions of 16 Dec 2026 |
| **R2** | The sign-in look-up and the first part of the lock fail **open** by design. A broken check lets a new joiner in. | Medium | Surbhi | **Accepted 17 Dec 2026**, knowing it is a hole, because a raise in `on_login` stops every sign-in at the tenant |
| **R3** | "Force user to reset password" silently ending the lock | Low (was Medium) | — | **Closed by code** (`keep_the_reset_setting_locked`, break-tested). A patch or a direct database write still goes round it; that is in the docstring. |
| **R4** | At a tenant with no Company User Permissions, any HR login can read every joiner row, and a row now yields a live credential. Predates this slice; **AC-82 untested**. | Medium | **Surbhi**, per tenant, after the dry-run count | Open |
| **R5** | The credential leaves over WhatsApp. We cannot evidence delivery; a wrong number is known only when somebody says so. | Medium | Surbhi | Open — and the breach button is the mitigation counsel asked for |
| **R6** | The shared password published in a public repo | — | — | **Moot.** No shared value exists; nothing was ever committed (verified at this head) |
| **R7** | **F1** — the built message reaching an Error Log snapshot. **Closed in code** (`0ebf21ad7`): every message-carrying local is renamed to contain `password`, so Frappe's own redaction hides it, and two tests force an error after the message is built and assert the value is absent from `get_traceback(with_context=True)`. | Low (was Medium / High) | — | **Closed**, 17 Dec 2026 |
| **R8** | **F2** — the promoted account's row scope was never read back. **Closed in code** (`no_scope` refusal, `0ebf21ad7`). The row itself comes from our own `own_record_permission` hook, not from ERPNext's checkbox, so two mechanisms must fail together for it to be missing. | Low (was Medium) | — | **Closed**, 17 Dec 2026 |
| **R9** | **F3** — the breach record depending on a successful password draw. **Closed in code** (`0ebf21ad7`): the cancel and the record now come first and do not wait on a new password. | Low | — | **Closed**, 17 Dec 2026 |
| **R10** | PRIV-4's tabletop drill has never been run | Medium | Surbhi, before this reaches a second tenant | Open |

**Debt labels.** R2 is an **intentional trade-off**, named and dated. R7, R8 and R9 were
**temporary debt** and are all closed in code (`0ebf21ad7`). R4 and R10 are **temporary debt**
removed by a human step, not by code. **Nothing here is dangerous debt sitting quietly.**

---

**Date of this review: 17 December 2026.** It marks requirements and reports findings. It
approves nothing: the two P2 items are Surbhi's to fix or to accept in writing, with a name and
a date.
