---
slice: 182-joiner-to-employee-handover
ticket: ALV-711
artifact: 05-review
author: hrms-technofunctional-reviewer
date: 2026-12-17
risk_tier: 1
verdict: SHIP WITH FIXES
---

# Slice 182 — senior architect review

**Verdict: SHIP WITH FIXES.** The promotion, the retention guard and the breach button are
well built and genuinely proven — I re-ran both test modules myself and both are green. Four
things must be settled before this goes to dev: one credential can reach an Error Log on a
failure path (R1), HR's own screen still says the joining date will not be filled when it now
is (R2), the link press takes 2.0 s against a 500 ms budget and needs her acceptance (R3), and
none of the 290 lines of new Desk JavaScript has ever been executed, although this repository
already has a CI harness that drives that exact file (R4).

**`SHIP WITH FIXES` is not permission to deploy.** Surbhi decides.

## Where I looked

| What | Value |
|---|---|
| Worktree | `/Users/mac/hr-app/.claude/worktrees/182-joiner-to-employee-handover` |
| Branch / head | `slice/182-joiner-to-employee-handover` · `d80954c85` |
| Diff reviewed | `origin/dev..HEAD` (`193f1c26f..d80954c85`), 15 files, +2,326 / −62 |
| Incoming work from others | **None.** `git log HEAD..origin/dev` is empty; no merge commit, nobody else's file touched. |
| Tests I ran | container `a182-bench`, site `test_site` (the engineer's own stopped stack, restarted read-only by me) |
| Frappe source I read | 16.35.0 and ERPNext 16.x, read-only in the already-running container `a176-bench` |
| Touched | nothing on dev, production or the shared bench. No push, migrate, build, clear-cache, nginx or scp. |

**Files read in full, not just the hunks:** `joiner_login.py` (704 lines), the changed parts of
`auth.py`, `hooks.py`, `joiner_invite.py`, `joiner_to_employee.py`, the submission controller
(including `erase`, `_delete_the_sign_in`, `_close_the_sign_in`, `strip_personal_fields`,
`JOINER_FIELDS`), `joiner_housekeeping.py`'s three erase passes, `end_the_sign_in`, both
doctype JSONs, the whole form script, both test files, and prototype v2.

**Label key:** **Proven** (I ran it, or read the exact line) · **Inferred** · **[ASSUMPTION]** ·
**Not checked**.

## What I ran, and what I saw

| Command | Result |
|---|---|
| `bench --site test_site run-tests --module ...test_joiner_handover_182` | **Ran 57 tests in 625.6 s — OK** (proven, my own run) |
| `bench --site test_site run-tests --module ...test_joiner_http_182_qa` | **Ran 25 tests in 352.6 s — OK** (proven, my own run) |
| `python3 scripts/check_no_demo_passwords.py` | passes, 43 files (proven) |
| `node --check` on the form script | passes (proven) |
| `node alvoraa_portal/tests/joiner_dialog_100_test.js` | 18 passed, 0 failed — **and see R4: it now exercises only the old branch** |

Before running, I compared md5 checksums of `joiner_login.py`, `auth.py` and both test files
**host against container** — all four identical. That closes the stale-bind-mount trap the test
engineer hit. The container mounts this worktree (`docker inspect`), so what ran is this head.

**Not run by me:** the full `alvoraa_portal` suite, `hrms`, `alvoraa_goals`, `ruff`, the 13
neighbour modules. I take the test engineer's neighbour figures as **reported, not verified**.
`check_scope_traps.py` failing is pre-existing — the coordinator verified it fails on clean
`origin/dev` in an `hrms` file nobody touched; **I did not re-run that check myself**.

---

# Findings, worst first

## R1 · P1 if `developer_mode` is on anywhere this is pushed, P2 otherwise — the WhatsApp message, password included, can reach an Error Log

This is the security review's finding F1. **I verified it independently and I rank it higher
than they did**, because the fix is cheaper than the check.

*Inputs / state →* HR presses **Link and make their login**. The login is made and the message —
which contains the live starting password — is built. Then something unexpected happens in the
five lines **after** `login = joiner_login.link(doc, employee)` in
`joiner_to_employee.py:258-301`: `_days(...)` reading a setting, the logger line, or the dict
build. Those lines sit outside every `try` in this slice.

*What actually happens →* the request becomes a 500. `frappe/app.py:448-449` (read by me in
`a176-bench`): `if http_status_code >= 500 or frappe.conf.developer_mode: log_error_snapshot(e)`.
The snapshot is `get_traceback(with_context=True)`, which prints each frame's local variables and
redacts **by variable name only**, against `password|passwd|secret|token|key|pwd|client_secret`
(`frappe/utils/__init__.py:336-348`, read by me). The local named `password` is masked. The
locals that hold the *whole message with the password inside it* are not: `login` in
`link_the_employee`, `made` in `joiner_login.link:376-409`, `out` in `issue_a_new_password`,
`message` in `sent_to_wrong_number`.

*Why that is wrong →* SEC-7 and the module docstring both promise the credential reaches exactly
one response and nothing else. In this state it also reaches Error Log, which every System
Manager can read and which survives. **And on any site with `developer_mode = 1`, every
`ValidationError` is snapshotted too** — which includes the deliberate `_fresh_error` path in
`sent_to_wrong_number`, where `message` is a live new password at the moment of the throw. The
next step for this slice is a push to dev; I **could not read `developer_mode` on
`dev.alvoraa.co`** (no server access from here, and I am not to touch servers).

*Smallest fix →* rename those four locals to contain the word `password` (e.g.
`password_message`), so Frappe's own blocklist masks them. No response key changes, no new
mechanism. Add one test that forces an error after the message is built and asserts no Error Log
row contains the value — the existing AC-92 test only checks the happy path, so nothing today
would catch this.

**Owner:** `hrms-fullstack-engineer`. Four renames and one test.

## R2 · P2 / Major — the joiner form tells HR the joining date will not be filled, and it now is

*Inputs / state →* HR opens a Submitted joiner row. The blue note says, word for word
(`alvoraa_joiner_submission.js:44-46`):

> "It will not fill in the joining date. Type the real first working day — a date in the past
> marks them absent for every day since."

HR presses **Make their employee record**.

*What actually happens →* `details_for_a_new_employee` now returns
`date_of_joining = frappe.utils.today()` (`joiner_to_employee.py:141-146`, proven by test), so the
new Employee form opens **with the date already filled**. The explanation under the field is set
by a 600 ms `setTimeout` on `window.cur_frm` (`alvoraa_joiner_submission.js:251-259`) — if the
Employee form takes longer than 600 ms to open, or `cur_frm` is not yet that form, the line never
appears and nothing else is affected (the engineer says this himself).

*Why that is wrong →* three ways at once. The screen states the opposite of what the code does;
the only field involved is the one that triggers the absence backfill that cost DTC real money;
and **prototype v2, which Surbhi approved on 16 Dec, draws that same blue banner** (`joinForm()`,
`banner`), so the build contradicts the approved drawing as well as itself. The module docstring
at the top of the same file ("nothing fills in a date… NO date of any kind") is now false too.

This is not the engineer going off-spec: `02-functional-spec.md` **AC-6 deliberately keeps the
banner words unchanged** and notes "the prototype banner reads the same", while AC-1 prefills the
date. The spec contradicts itself and nobody put the contradiction to Surbhi.

*Smallest fix →* change the banner to match reality in the same words the field description uses
("The joining date opens as today. Change it to their real first working day — a date in the past
marks them absent for every day since."), update AC-6, and fix the module docstring. **This is a
wording change on a screen, so it needs her yes** under the prototype-parity rule.
Owner: `hrms-business-analyst` for AC-6, then the engineer. Escalate to Surbhi for the words.

## R3 · P2 — the link press takes 2.0 s against a 500 ms budget, and I would accept it rather than fix it

Measured by the test engineer: median **2,011 ms** over 7 runs (1,940–2,465). `nfr-budget.md`
sets **≤ 500 ms p95 for a whitelisted API call**, and ≤ 1.5 s for a core HR action — so it misses
both. "Issue a new password" is ~160 ms and is inside budget. **I did not re-measure this**; I
verified the *cause* instead, by reading the source.

*Where the time is.* ERPNext `Employee.on_update` (read by me in `a176-bench`,
`erpnext/setup/doctype/employee/employee.py:172-179`) does `update_nsm_model()`, then a **global**
`frappe.clear_cache()`, then `update_user()` (which saves the whole User document),
`update_user_permissions()` (two User Permission inserts) and `update_user_status()`. None of it
is ours and none of it can be skipped while saving the Employee through Frappe.

*Recommendation: accept it in writing, do not optimise.* It is once per hire; HR already pays the
same cost whenever they save any Employee; and every alternative is worse — writing `user_id` with
raw SQL would bypass the ORM **and lose the ERPNext User Permission rows that are the promoted
account's entire row scope** (see the security review's F2), and moving the promotion to a
background job would break the one thing the whole design rests on: the password appearing in one
response and nowhere else. I also considered removing the second User save (step 3's role
removal) — it is not where the 2 s is, and a raw `Has Role` delete would risk a stale role cache.
**Not worth it.**

*What the impact analysis claimed, against what shipped:* `00-impact-analysis.md:383` said
"Degrades slightly, bounded… Estimate: 400 to 900 ms". The measurement is more than double the
top of that range. The estimate was wrong; the honesty about it not being measured was right.

**Owner:** Surbhi, one line of written acceptance. If she will not accept it, the only real option
is to stop showing the password in the same response, which reopens counsel's design.

## R4 · P2 — 290 lines of new Desk JavaScript, and the repository's own CI harness for that exact file was not used

Both the engineer and the test engineer report the same gap honestly ("not run in a browser", "the
in-app browser was not available"), and both treat a human browser trace as the only answer. It is
not.

*Proven:* `scripts/run_dom_tests.js` runs **63** headless Desk/portal JS tests in CI
(`.github/workflows/ci.yml:258-260`), and entry `{ file: "joiner_dialog_100_test.js" }` drives
**this very file** — `alvoraa_portal/tests/joiner_dialog_100_test.js:10` reads
`public/js/alvoraa_joiner_submission.js` into a `vm` with a stub `frm` and asserts what the dialog
is given. The slice added ~290 lines to that file and **added no test to that harness**.

*And the existing test now passes for the wrong reason.* I ran it: 18 passed. It drives
`linkItNow`, which slice 182 rewrote — when a login was made it now calls `showTheMessage` instead
of `frappe.msgprint`. The stub's payload has no `login` key, so `made` is false and the test
exercises only the old branch. `showTheLogin(frm)` likewise returns at its first line because the
stub doc has no `__onload`. **Green, and silent about everything new.**

*What a browser trace is still needed for, and what it is not.* I checked the risky wiring myself
against Frappe 16.35.0 source, so these are **not** open questions any more:
`frm.dashboard.set_headline(html, colour, true)` → `layout.show_message`, and `frm.layout.message`
is a real jQuery element (`form/layout.js:106-128`), so the two buttons will bind;
`.btn-modal-primary` and `.btn-modal-secondary` both exist (`frappe/public/js/frappe/dom.js:363-365`),
so "Copied" and the focus-on-**Go back** will work; `dlg.onhide` is called on hide. What remains for
a human is layout, wording, Devanagari rendering and the 600 ms timer of R2.

*Smallest fix →* one new `*_test.js` beside `joiner_dialog_100_test.js` driving the three new
flows with a stub payload: which button appears in each of the four states, what `showTheMessage`
is given for a made login, and the wrong-number result — including that the fourth "what your
company needs to do now" item is present, carries counsel's exact words, and is bold when
`strong` is true. Register it in `RUN` and bump `EXPECTED_BROWSER_TESTS` to 64. That is the
regression net for six months from now; the hand trace proves it once today.

**Owner:** `hrms-test-automation-engineer`.

## R5 · P3 — five username clashes leave a half-promoted account and a dead end, and the words tell HR to do something that cannot work

*Proven by reading* `joiner_login.py:317-327`, and **not exercised by any test** —
`test_five_clashes_make_no_login` asserts only `reason == "username"` and nothing about the state
left behind.

*Inputs / state →* `_write_the_username` returns `None` after five draws (needs five clashes on
one stem; 262,144 values per stem, so this is very unlikely but it is the one path that returns a
reason **after** the account has already been changed).

*What actually happens →* steps 2 and 3 have already run: `Employee.user_id` is set, the joiner
role is gone, the account is a **System User with the Employee role**. Step 5 never runs, so the
account keeps the password HR sent at invite time, `last_login` / `last_password_reset_date` are
untouched, `expires_on` is not refreshed, and the sessions are never cleared. HR is told
(`_words("username")`): *"Press Issue a new password on the joining form to try again."* But
`_issue` now takes the promoted branch, because `_a_joiner_account_waiting` is False (the joiner
role has gone) and `_promoted` is True. A freshly invited joiner has no
`last_password_reset_date` (proven: the invite sets the credential through `new_password` on the
document, and Frappe only stamps that date in the `update_password` API,
`frappe/core/doctype/user/user.py:972`), so it falls through to `_new_message`, which reads a
username that is empty and hands `None` into `"\n".join(lines)` → `TypeError` → caught → "We
could not finish this just now". **Every later press gives the same generic failure.**

*Why that is wrong →* the account carries employee-level access on an older credential, and the
one recovery route the screen names is permanently broken.

*Smallest fix →* make the username failure a **raise, not a return**, so the whole promotion rolls
back the way every other unexpected failure does and the words then tell the truth. One line.

## R6 · P3 — "switch it on and press Issue later" can expire overnight for a joiner who sent no files

*Inputs / state →* a tenant where `allow_login_using_user_name` is off (**the default, and no file
in the repo writes it** — OPS-20), and a joiner who attached no documents and no photograph.

*What actually happens →* the link completes and HR reads "Ask a System Manager to switch it on.
Then press Issue a new password on the joining form." That night `_erase_the_redundant_copies`
finds a *Made an employee* row holding no files (`_still_holds_its_documents` is False), calls
`erase`, and `_delete_the_sign_in` deletes the account — correctly, because it is nobody's
Employee login. Next morning the switch goes on, HR presses the button and gets "There is no
login message for this person", for ever.

*Why that is wrong →* the instruction promises a route the nightly job removes within hours, with
no warning. The spec anticipates the end state (AC-40's "deleted by retention") but not the
promise that leads to it. For a joiner who did attach documents the window is ~30–60 days (the
document clock), because the copy leaves the originals attached — so the exposure is narrow.

*Smallest fix →* one sentence in the `switch_off` words: do it today, because this invite may be
cleared tonight. Her call on wording.

## R7 · P3 — the refusal log line writes nothing on a real tenant

The test engineer's finding 2, **which I verified at source**:
`frappe/utils/logger.py:12` — `default_log_level = logging.WARNING if frappe._dev_server else
logging.ERROR`. `refuse_an_expired_starting_password` logs the refusal with `.warning(...)`
(`auth.py:977`), so on any server that is not a dev server, and with no `log_level` in site
config, **the line is dropped**. The fail-open line is `.error` and does land. The test proving
"one line per refusal" passes only with the level forced in-process, and the test engineer says so
plainly — that is the right way to report it.

Impact is limited: HR is not blind, because the form's state line shows "The starting password
expired on …". What is lost is the operational trace. *Smallest fix:* make the refusal line
`.error` too, consistent with the line beside it. The alternative — setting `log_level` in
`common_site_config.json` — changes every log on the bench and belongs to DevOps, not to this
slice. Same trap already recorded for slice 079.

## R8 · P3 — the lock cannot tell when `force_user_to_reset_password` is *already* on

`keep_the_reset_setting_locked` refuses a change from 0 to a number, and returns early when the
stored value is already greater than 0 (`joiner_login.py:697-700`). On a tenant where somebody
ticked it before this ships, Frappe has already stamped a reset date on every user, so
`_has_chosen_own_password` answers yes for everybody and the first-use lock catches nobody — and
nothing on screen says so. OPS-27 answers this with a by-hand read at every release, which is
Surbhi's recorded choice, so this is **not a defect**. I raise it because the honest version of
"counsel's item 3 is done" is: *three of four mechanisms are structural; this one is a checklist.*

Optional, three lines, her call: have `why_not` return a new reason when the setting is non-zero,
so the link says plainly that the lock will not hold. I am **not** recommending it unasked.

## R9 · P4 — the spec still names the user type the code no longer uses

`02-functional-spec.md` AC-10 requires `user_type == "Employee Self Service"` and roles
`{"Employee Self Service"}`. Surbhi's decision of 17 Dec replaced that with **System User + the
Employee role**, and the code and tests do that. The engineer corrected `00-impact-analysis.md`
but not the spec. Fix the spec text, or a later engineer will "fix" the code back.

## Nits (no action needed)

- `test_joiner_to_employee_082.test_the_joining_date_is_mandatory_on_employee_so_hr_must_type_it`
  now has a false name — HR no longer has to type it.
- `ruff`: 2 unused variables and 1 stale `noqa` in the engineer's test file (CI step is
  `continue-on-error`). The test engineer already lists this.
- `tiger-lamp-maple-74`, a realistic-looking example credential of exactly the generated shape, is
  in a public repository — pre-existing from slice 079 (`joiner_invite.py:394`), one value out of
  ~88 million. The security review raises it as F7/P4. No action from me.
- AC-29 (a username clash differing only in case) has no test. MariaDB's usual collation is
  case-insensitive, the generated username is lowercase, and the unique index is the referee, so
  the redraw covers it. **[ASSUMPTION]** on the collation; the cost of being wrong is one redraw.

---

# Things I checked that are right, and that a future reviewer should not re-open

**The ten-step order and the transaction boundary — proven, and it holds.** I traced every call
in `make_the_login` into Frappe and ERPNext source:

| Step | Commits? | Proof |
|---|---|---|
| 2 `person.save()` (Employee → `update_user`) | no | no `db.commit` anywhere in `erpnext/.../employee.py` (grep, 0 hits) |
| 3 `user.save()` | no | `User.on_update` enqueues `create_contact` with **`enqueue_after_commit=True`** (`user.py:328-334`), so nothing is queued if this rolls back |
| 4 `frappe.db.set_value` (username, savepoint) | no | direct SQL |
| 5 `update_password` | no | one `INSERT … ON DUPLICATE KEY UPDATE` into `__Auth` (`utils/password.py:120-150`) |
| 7 `_write_joiner_row(..., commit=False)` | no | the new parameter; every older caller keeps its commit |
| 8 `clear_sessions` | **yes, and only here** | `delete_session` → `frappe.db.commit(chain=True)` (`sessions.py:98`) |

The engineer's `test_only_one_commit_in_the_whole_link` counts exactly one, with a seeded session
so the count is of a real commit, not of an empty call. The rollback test forces failures at two
points and reads back six values. Both would fail if the order changed. The step-9/10 failure
message is honest about the one case the transaction cannot undo (a failure inside
`clear_sessions` after the first session was already deleted and committed).

**The retention guard covers all four callers — proven by grep and by my own test run.** `erase`
has exactly four callers (`joiner_housekeeping.py:161` nightly redundant copies, `:203` the
not-hired window, `:219` the 90-day backstop, `joiner_invite.py:943` HR's Purge), and all four go
through `_delete_the_sign_in`. The `frappe.db.exists("Employee", {"user_id": name})` lookup sits
**outside** the `try`, so a failed lookup stops the row instead of being read as "not an employee
login" — and there is a test that forces exactly that. There is a negative pin
(`test_an_old_closed_hired_account_is_still_deleted`) so the guard cannot quietly become "never
delete anything". The guard tests compare the *whole* account state before and after, not one
field. **Belt and braces I also confirmed:** `end_the_sign_in` already refuses to close an account
that does not hold the joiner role, so a plain Desk status edit on a promoted row cannot strip the
login either.

**The erased shell keeps what the feature needs.** I checked `JOINER_FIELDS` and
`strip_personal_fields`: `expires_on`, `user`, `employee` and `status` are **not** stripped. So
after the nightly erase the expiry check still finds its row, the state line still works, and HR
can still issue a new password — Surbhi's decision 3, and `test_an_erased_row_with_a_kept_login_still_works`
proves it.

**The username read-back — the brief's question answered.** Frappe's `validate_username` blanks a
clashing username for **every** user type, not only website users (`user.py:753-758`: the System
User branch adds a `msgprint` and a suggestion, and then `self.username = ""` runs regardless).
The build never relies on a document save for the username: `frappe.db.set_value` inside a
savepoint, the database's unique index as the referee, up to five redraws, and a read-back.
`username_exists()` excludes the row itself (`user.py:792-793`), so **every later User save keeps
the username** — I checked, because "HR gets a login id that does not exist" was the risk worth
ruling out. The account-shape tests prove the role and the type survive four different later
saves; they do not assert the username, which is the one thing I would add to `_shape()`.

**No credential can be emailed.** Proven by reading: Frappe only emails about a password when
`new_password` is set on a User **document** (`user.py:386-402`, `:451-473`), and this slice never
does — it writes the hash with the low-level `update_password`, which sends nothing. So AC-95's
"gap" is closable by reading rather than by a test, and even if that mail fired it carries no
password. The joiner account's address is a non-routable `joiner-<hash>@…` anyway.

**No job carries the password** — the test has a positive control (it sees three real jobs and
checks each argument), so "none holds it" is a statement about real calls and not about an empty
list. That is exactly the shape lesson 2 asks for.

**The breach button's evidence is read before anything is cancelled** (`sent_to_wrong_number:618`
before `:624`), and `what_we_found` counts from `expires_on − 7 days`, which is still the *old*
expiry at that moment because `_new_message` refreshes it afterwards. Had those two lines been
swapped the window would have been wrong and the screen would have said "nobody signed in" about
the wrong period. There is a break-test for the order. **"Nobody signed in" is never said when a
read failed** — also break-tested. V2-7 (the grey line shows the latest issue date) falls out of
the same refresh, correctly.

**The rate limits do not starve the breach button.** Frappe's limiter keys on the `cmd` as well as
the identity, so each endpoint has its own 30-an-hour bucket; the QA test proves 30 allowed and
the 31st refused on **both** buttons separately.

**Permissions.** `_the_submission(..., "write")` checks the right on the document, so a User
Permission narrowing HR applies; `make_the_login` additionally calls `person.check_permission("write")`
on the Employee, so HR cannot promote into another company's employee record. One
`ignore_permissions` in the whole new module, with a ceiling row of 1 and a written reason;
`joiner_to_employee.py` stays at 0; `auth.py` gains no bypass. Checked by me, and the ceiling test
ran green in my suite run.

**The narrow fail-closed does very little, and everyone says so.** Inside the new `try` in
`lock_until_password_chosen` there is a translation call and a `raise`. Everything that can
realistically fail — the Redis read, the Employee lookup — is above the line and still fails open,
by Surbhi's decision. The engineer, DevOps and the impact analysis all state this plainly rather
than claiming counsel's item 3 is fully discharged. That is the right way to carry a thin control,
and I am recording it, not reopening it.

---

# Acceptance criteria

Walked one by one against the code. Only the rows where my reading differs from the two reports,
or where the evidence needed judging, are spelled out; the rest I confirm.

| AC | Verdict | Evidence |
|---|---|---|
| AC-1, 2, 4 date of joining | **Met in code, wrong on screen** | payload proven by test; **see R2** — the blue banner contradicts it and the help line hangs on a 600 ms timer |
| AC-3 plain New Employee unaffected | Met | the description is set only on the form opened from the joiner |
| AC-5 no back-dated Attendance | **Not tested, and I accept it** | the date is today, so there are no past days to create. Inferred, low risk |
| AC-6 the blue banner unchanged | **Met as written, and that is the defect** | see R2 |
| AC-7–9 link dialog prefill | Met in code, **never run** | `linkEmployeeRecord` implements OQ-4's rule; see R4 |
| AC-10, 11 promotion, roles not empty | **Met** (against the 17 Dec decision, not AC-10's stale text — R9) | my run: `("System User", 1, ["Employee"])`, joiner role gone; break-tested with `update_user` off |
| AC-12 rollback on any unexpected error | **Met** | two forced break points, six values read back; and I traced that nothing before step 8 commits |
| AC-13, 14, 15 caches, sessions, stamps | Met | all three break-tested |
| AC-16, 17, 19 | Met | one audit row, second link refused, re-save harmless |
| AC-18 mobile sign-in | Met over HTTP | not break-tested, but it asserts concrete statuses |
| AC-20 Left disables the login | **Not tested** | Frappe standard (`update_user_status`, read by me). Accept |
| AC-21 the other endings still close | Met | break-tested with the keep flag removed |
| AC-22 bypass ceiling | **Met** | ceiling row 1, and the promotion test runs as `HR Manager`, not Administrator |
| AC-23–30 username | Met, **AC-29/30 partial** | clash redraw and five clashes proven; case clash untested (Nit) |
| AC-31 old auto username gone | **Not tested** | gap, low risk |
| AC-34, 36, 92, 93, 94 credential handling | Met, **with R1 open** | the happy path is proven in six places; the failure path is not |
| AC-38–42 not-ready causes | Met, **except the `username` cause** | see R5 |
| AC-43–51, 132 the message | Met | order, contents, install steps compared against `field-checkin.html`, three Frappe labels checked |
| AC-52, 53, 55, 59, 62, 73, 75, 76 (screens) | **Not run** | see R4 |
| AC-56 Hindi | **Release gate** — Surbhi has not read it |
| AC-57, 58, 118 Issue a new password | Met | second password differs, first dies, stale read from the database |
| AC-60, 61 | Met | erased row still works; old closed account refused |
| AC-64, 103, 104 reset setting | Met | break-tested, and the first version of that test (which passed for the wrong reason) was found and fixed — see "done well" |
| AC-65–72, 84, 85, 109 over HTTP | **Met and break-tested** | my own run of the 25 HTTP tests is green |
| AC-74 own record only | Met, **Salary Slip untested** | see the security review's F2 for why that gap matters |
| AC-77–80 retention guard | **Met** | break-tested; 5 of 6 failed with the guard removed, the 6th is the negative pin |
| AC-81–83 doors | Met, **AC-82 company scope untested** | the mechanism is `check_permission` on the document, which I read |
| AC-87, 89 audit | Met | one row per press; a failed write refuses the press |
| AC-95 no email | **Met by source reading** (see above), not by test |
| AC-99 HR how-to | **Not written** — temporary debt |
| AC-101 timing | **Not met** — see R3 |
| AC-108–114 wrong number | Met server side; screen not run | evidence-before-cancel break-tested; counsel's wording asserted word for word, with the three banned terms asserted absent |
| AC-126, 127 narrow fail-closed | Met as specified | and it closes very little, by design |

---

# Non-functional verification

| Budget (`nfr-budget.md`) | Measured or reasoned | Pass? |
|---|---|---|
| Whitelisted API call p95 ≤ 500 ms | **2,011 ms** median for the link press (test engineer's measurement, cause verified by me) | **FAIL** — R3 |
| Same, for "Issue a new password" | ~160 ms | pass |
| Core HR action p95 ≤ 1.5 s | 2.0 s | **FAIL** — same cause |
| Query count / N+1 | no loop over a table; the Activity Log read is filtered by user and capped at 1 row | pass (reasoned) |
| Volume at 441 employees | one press per hire; no per-headcount work | pass (reasoned, not run) |

## The seven dimensions — the analysis's claim beside what I found

| Dimension | Impact analysis said | What I found |
|---|---|---|
| Performance | "Degrades slightly, bounded… 400–900 ms" | **Degrades more than claimed: 2.0 s.** Cause is ERPNext's own `Employee.on_update`, including a global `frappe.clear_cache()`. Unavoidable without leaving the ORM |
| Security | "Improves, with two things said plainly" | **Agreed, improves** — unique password, 7-day expiry, deletion guard, locked setting, evidence-first breach record, one argued bypass. **One hole they did not claim and I confirm: R1** |
| Reliability | "Neutral to better" | **Agreed.** One transaction, one commit, every failure has words. **One exception: R5**, where a returned reason leaves a changed account behind |
| Scalability | "Neutral" | Agreed. One press per hire, no job, no growing table |
| Maintainability | "Neutral" | Agreed, with two stale texts now contradicting the code (R2's banner and docstring, R9's spec) |
| Data integrity | "Improves" | **Agreed.** Audit row and change are atomic; read-backs on both silently-resettable fields; the in-memory `doc.expires_on` is set so the later save cannot clobber the written value — a detail that is easy to get wrong |
| Compliance / privacy | "Neutral to improves" | **Agreed**, subject to R1. No new personal-data field; the message carries a first name, username, password, address and HR contact only, and a test proves no other joiner detail appears |

---

# Compliance verification

| Obligation (counsel / `01c`) | Mechanism in the diff | Test that proves it | Verdict |
|---|---|---|---|
| Counsel 1 · a unique random password per worker | `_a_password` → `_new_credential` (3 words + 2 digits, `secrets`, ≈88 M), per press | password differs on a second issue; first stops working | **Discharged** |
| Counsel 2 · unused starting passwords expire after 7 days | `expires_on = now + 7d`; refused at sign-in by `refuse_an_expired_starting_password`; HR re-issues | expired refused over real HTTP, **break-tested** (200 "Logged In" without it) | **Discharged** |
| Counsel 3 · the first-sign-in screen fails closed | the narrow `try` in `lock_until_password_chosen` | forced error in the refusal stage refuses; one before it still passes | **Partial, by her written decision.** The control is near-empty; the weight is carried by items 1, 2 and 4 |
| Counsel 3b · the global reset setting is locked | `System Settings.validate` hook refuses 0 → non-zero | break-tested with the hook off | **Discharged for a change; blind to a tenant where it is already on (R8)** |
| Counsel 4 · "delete this message" in Hindi and English | the pair in `_the_message` | message order and contents test | **Discharged in code; the Hindi is unread by Surbhi (AC-56) — release gate** |
| Counsel · a wrong number is a breach at once | `sent_to_wrong_number`: read evidence → cancel → new password → one record, one transaction | 7 tests incl. order break-test and an HTTP end-to-end | **Discharged** |
| Counsel 17 Dec · the CERT-In six-hour warning | `_the_second_deadline`, fourth item in every state, `strong` where a sign-in was found | wording asserted **word for word**; "CERT-In", "Data Fiduciary", "unauthorised access" asserted absent; "72" absent | **Discharged** (screen never opened — R4) |
| Her 17 Dec decision · the breach button is not gated by the feature switch | `needs_the_feature_on=False` on that one endpoint | feature-off test, **break-tested twice** (gate back → 417; Issue ungated → 200) | **Discharged** |
| DPDP retention · a promoted login is not a joiner record | one early return in `_delete_the_sign_in`, lookup outside the `try` | 6 tests, break-tested, with a negative pin | **Discharged** |
| Auditability · who handed over what, and when | one `Alvoraa Photo Access Log` row per handover / view / wrong-number press, with the old type and roles in `reason`, never a credential | one row per press; a failed write refuses the press; substring search over the reason | **Discharged** |
| Breach record survives a failure | the record is written only inside `if message:` | — | **Partial** — the security review's F3. If five password draws fail, nothing is cancelled and nothing is recorded. The screen tells HR not to wait, which is the mitigation. **Surbhi's design call** |
| No credential in any log, version, job or prompt | hash-only write, `_fresh_error`, no `new_password` on any document | six places checked, plus a job spy with a positive control | **Partial — R1** |

No AI in this slice, so the AI-specific axis is **not engaged**. Time integrity: not engaged.

---

# What to delete

Nothing. I looked for it on purpose and the slice is on the right rung of the ladder: **new code,
one module, no new DocType, no new field, no new job, no new dependency, no feature flag, no
settings page.** The audit rows reuse the existing `Alvoraa Photo Access Log` with three new
`source` options (the `log_an_export` pattern); the password generator reuses `_new_credential`;
the rate limiter, the HR role check and the row reader are all existing functions; the 7 days is a
constant rather than a setting, which is the right answer for a value counsel fixed. The engineer's
own subtract pass removed a `_finish` helper, a duplicate POST check and an `ignore_permissions`
that would have pushed the bypass count to 2.

The only thing I would consider removing is the **600 ms timer** that paints the help line under
Date of Joining (R2). It is a weak mechanism by the engineer's own admission, and if the banner is
corrected to say the date opens as today, the timer earns nothing. Deleting it would cost AC-4.
Her call, with R2.

**My own subtract pass:** I cut a finding about the two buttons sharing one rate-limit bucket
(wrong — Frappe keys the bucket on `cmd` too, so they are separate, and the QA test shows it), a
finding about `Employee.validate_duplicate_user_id` throwing (it rolls back cleanly and gives HR a
plain sentence), and a worry that the nightly erase would wipe `expires_on` and silently kill the
7-day expiry (it does not — `expires_on` is not in `JOINER_FIELDS`). Three maybes deleted. What is
left is nine findings I traced to lines.

---

# What was done well

- **The guard shipped first, in its own commit, with its own break-tested tests.** It fixes a live
  bug that deletes a real employee's login, and it is one early return covering all four callers
  rather than four patched call sites. Putting the lookup outside the `try`, so "cannot tell" can
  never become "delete it", is the right instinct and it is written down beside the code.
- **The decision to raise a fresh error from a clean frame** (`_fresh_error`) instead of letting an
  unexpected exception carry frames that hold the password. R1 shows it does not cover everything,
  but the idea is sound and it is why the main path is safe.
- **Reading back the two fields Frappe resets silently**, and setting `doc.expires_on` in memory so
  the later save cannot write the old value back. Both are the kind of thing that is invisible
  until it bites.
- **A test that was passing for the wrong reason was found and fixed** — the System Settings test
  first passed because the site had no language set and Frappe refused the save for that reason.
  Catching your own false green is the habit that matters most here.
- **The test engineer put the dangerous half on real HTTP** with break-tests, including a fail-open
  test that shows a 500 for the whole tenant without the guard. That answers the project's own
  29 Oct lesson instead of restating it.
- **The job spy has a positive control.** "None of the three queued jobs holds the password" is a
  statement about real calls, not about an empty list.
- **Everyone said the uncomfortable things out loud**: the narrow fail-closed closes little, an open
  session outlives the expiry, the timing is over budget, the screens were never opened, the Hindi
  is a draft. Nothing was dressed up. That is why this review could be short on surprises.

---

# Before this goes anywhere

Ranked by what a real client, or a client's employee, would meet first.

1. **Fix R1** (four renames and one test) — or read `developer_mode` on every tenant it will reach
   first and accept the risk in writing.
2. **Settle R2 with Surbhi** — the screen must not tell HR the opposite of what happens, on the one
   field that back-dates attendance.
3. **Surbhi accepts R3 in writing** (2.0 s, once per hire), or the design reopens.
4. **Gate A — Surbhi reads the Hindi** (AC-56). Release gate, her own action.
5. **Gate B — one hand trace of every screen**, plus R4's harness test so it cannot silently break
   later. Start with H1 and H4 in the test report's own script.
6. **Gate C — `bench migrate` rehearsal** for the three new access-log options; the guard and the
   promotion ship in **one** push, and we roll forward, never back.
7. **Before any tenant switch-on:** read `allow_login_using_user_name`, `force_user_to_reset_password`
   (R8), `allow_consecutive_login_attempts` and `allow_login_after_fail` on that tenant and write the
   values down. Flipping the username switch changes sign-in for **every existing user** there, not
   only new joiners — it is Surbhi's word per tenant, and until it is flipped this feature makes no
   login at all, only an amber line.
8. Track R5, R6, R7, R9 and the nits with an owner.

---

# Confidence

**What I proved myself:** both test modules green on this head with checksum-matched files; the
transaction boundary, by reading every call into Frappe and ERPNext 16.35.0 source; the retention
guard's four callers; the username blanking rule and `username_exists`; that no email can carry a
password; the Frappe log-level default; the error-snapshot and traceback-redaction behaviour behind
R1; the dialog and layout selectors behind R4; the prototype-v2 comparison, string by string, for
the message, the four state lines, both dialogs and the wrong-number result.

**What I did not check, and what it would take:**

- **The 2.0 s measurement is the test engineer's, not mine.** I verified its *cause* at source, not
  the number. Re-measuring needs one timed press on the bench.
- **No screen has been opened in a browser, including by me.** The wiring is proven at source; the
  look, the wording in place, Devanagari rendering and the 600 ms timer are not.
- **No live or dev tenant was touched.** `developer_mode`, `force_user_to_reset_password`,
  `allow_login_using_user_name` and the lockout settings are unread on every real tenant. That
  needs DevOps with site-config access, and it is the one gap that can change R1 from P2 to P1.
- **The neighbour-module figures and the `ruff` run are reported, not verified** by me.
- **AC-82 (company scope) and the unticked "Create User Permission" path** are untested by anyone;
  the mechanism is read, the behaviour is not observed. The security review's F2 covers the second.

**Where I rank differently from the parallel security review:** R1 — they say P2, I say P1 if
`developer_mode` is on anywhere this is pushed, because the fix is cheaper than the check and the
next step is dev. Everything else in `06-security-review.md` I read, independently confirmed the
two mechanisms behind F1 and F2, and do not restate here.
