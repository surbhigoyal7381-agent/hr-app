---
slice: 182-joiner-to-employee-handover
ticket: ALV-711
artifact: 03-implementation-notes
author: hrms-fullstack-engineer
date: 2026-12-17
risk_tier: 1
status: built locally, NOT pushed, NOT migrated, no deploy command run
---

# Slice 182: implementation notes

**Worktree** `/Users/mac/hr-app/.claude/worktrees/182-joiner-to-employee-handover`, branch `slice/182-joiner-to-employee-handover`, cut from `origin/dev` at `193f1c26f`. `origin/dev` was fetched before the first commit and again before the second and third: nothing new had come in (`git log HEAD..origin/dev` empty each time). Three commits, all prefixed `ALV-711:` and all on this branch, **the guard first**:

| Commit | What |
|---|---|
| `37c2cea07` | The retention guard, with its own tests |
| `013c2ef43` | The promotion, the two buttons, the expiry, the locks, the audit, all server code and tests |
| `c6bba1d38` | The joiner form screens and the sign-in sentence |

Labels: **PROVEN** = I ran it and saw it. **INFERRED** = read in source, not run. **NOT CHECKED** = not looked at.

**Test bench.** An own stack, `a182-db`, `a182-redis`, `a182-bench` (volume `a182-sites`, network `a182net` on its own subnet because Docker had no address pools left). Site `test_site` was created fresh. It mounts this worktree. Nothing of dev, production or the shared bench was touched. The three containers are stopped, not removed: `docker start a182-db a182-redis a182-bench` brings them back; `docker rm -f` them and the `a182-sites` volume and `a182net` network when finished.

## 1. What I built, file by file

All paths under `alvoraa_portal/alvoraa_portal/`. Rung of the ladder: **new code**, one new module. No new DocType, no new field, no new job, no new dependency, no feature flag.

| File | Change | Why this rung |
|---|---|---|
| `alvoraa_portal/doctype/alvoraa_joiner_submission/alvoraa_joiner_submission.py` | `_delete_the_sign_in`: early return `"kept"` when any Employee has `user_id` = the account. Lookup is **outside** the `try`. `_close_the_sign_in`: skips when `doc.flags.keep_the_sign_in`. New `onload` returns the login state. | One early return covers all four `erase` callers (grepped: 4 callers of `erase`, 1 of `_delete_the_sign_in`) |
| `joiner_login.py` (**new**) | `link`, `make_the_login`, the two endpoints, the message, the evidence read, the state, the System Settings refusal | Frappe has no "turn a joiner into an employee login" |
| `joiner_to_employee.py` | `details_for_a_new_employee` adds `date_of_joining` = today. `link_the_employee` calls `joiner_login.link` and returns `login`. Docstrings corrected (AC-100). | Callers: 1 JS caller each; test call sites in 4 files, all run |
| `joiner_invite.py` | `_write_joiner_row(source, submission, reason=None, commit=True)`. Existing 2 production callers keep the commit. | Reuse of the existing audit writer |
| `auth.py` | New `refuse_an_expired_starting_password` (the `on_login` check). `lock_until_password_chosen` split so a failure after "known to be on a starting password" refuses. No new bypass. | In `auth.py`, not `joiner_login.py`, so a broken import can never block sign-in: `auth` is already loaded on every request |
| `hooks.py` | `on_login` gets the new entry **first** (third entry, same hook point). `doc_events["System Settings"]["validate"]`. | Two lines, as planned |
| `alvoraa_photo_access_log.json` | Three new `source` options | Existing audit doctype (the `log_an_export` pattern) |
| `alvoraa_joiner_submission.json` | One sentence added to the `expires_on` help text | Text only |
| `public/js/alvoraa_joiner_submission.js` | The screens, built from prototype v2 (section 4) | Desk form script |
| `www/alvoraa-login.html` | One sentence for the expired password, recognised by the code `PASS-EXPIRED` | Surbhi's explicit yes, 17 Dec |
| Tests | New `tests/test_joiner_handover_182.py` (56 tests). `test_joiner_to_employee_082.py`: five 082-SEC tests **narrowed to allow exactly `date_of_joining`, not deleted**. `test_portal_security_010.py`: ceiling row for `joiner_login.py` = 1. | |

### How the promotion works (as built)

Order, in one request, one transaction:

1. Reads and refusals, no writes (`why_not`): username switch on; account holds the joiner role; Employee Active; Employee has no other login.
2. `Employee.user_id = account`, saved with **HR's own rights**, then **read back**. Frappe's `Employee.update_user` gives the account the Employee role and recomputes the user type.
3. The joiner role is removed from the account. This is the **one** `ignore_permissions` (HR holds no write on `User`). Frappe makes the account a **System User** because the Employee role has desk access (**PROVEN**: test asserts `user_type == "System User"` and roles `== {"Employee"}`).
4. Username written with `frappe.db.set_value` inside a savepoint so the unique key raises on a clash; up to five draws; **read back**.
5. Password hash written with `frappe.utils.password.update_password`. **Never** put on a document. `last_login` and `last_password_reset_date` cleared. `expires_on` = now + 7 days.
6. Submission saved ("Made an employee"), the old closer skipped by the flag.
7. Audit row "Joiner login handed over" written **without** a commit. `reason` = `was Website User; roles: Alvoraa Joiner`.
8. `clear_sessions` **last** (it commits). Both Redis caches cleared inside the transaction and again after.

**One difference from the strategy**: step "type change" is no longer a separate write. Frappe computes it. The "roles come back only if the Employee row already exists" trap belongs to the Employee Self Service type, which we no longer use, so swapping steps 2 and 3 cannot empty the roles any more. I did not write a break test for that swap because it no longer applies.

### Decisions applied exactly as given

1. System User with the Employee role. Strategy and diagram corrected in `00-impact-analysis.md` (a correction block near the top, and the diagram lines).
2. `on_login` fails **open**, uses `login_manager.user`, reuses `_has_chosen_own_password`, is first in the list, and logs one `frappe.logger("alvoraa")` line per refusal. The refusal is outside the `try`.
3. An erased row keeps `row.user`; the first name comes from the Employee. **PROVEN** by `test_an_erased_row_with_a_kept_login_still_works`.
4. The sign-in page sentence. **Written as a phone-call saver, not a lockout protection.** The code comment says so.

Defaults applied: write (not read) on the row for both buttons; 7 days a constant (`DAYS = 7`); three words plus two digits; switch off means the link completes, no login changes, HR is told in words, and the joiner account stays open (the `_close_the_sign_in` change); guard and promotion in one series.

DevOps corrections applied: guard lookup outside the `except`; no inline `log_error` in a failing request (one `frappe.logger("alvoraa").error` line naming the step and the exception class, never a value); step-10 failure message tells HR to reload and press **Issue a new password** (and says what to check first, because a failure inside the first session delete rolls everything back); a test counts `frappe.db.commit` calls and expects exactly one.

### Counsel's CERT-In line (17 Dec)

Added as the **fourth item** of "What your company needs to do now" on the wrong-number result screen. **Wording APPROVED by Surbhi, 17 Dec 2026, word for word, and this is her explicit yes for a change outside prototype v2** (recorded in `00-counsel-answers-2026-12-16.md`). Built exactly:

> **Tell your IT or legal contact now — before you leave this screen.** Two different laws can apply when a password goes astray. One of them can allow as little as six hours from the moment you found out. The notice to the worker and to the Board allows longer. Your IT or legal contact decides which applies to you. Do not wait to find out.

It names six hours, does not name 72 hours, and does not use "CERT-In", "Data Fiduciary" or "unauthorised access" (a test asserts all three bans). English only. Shown in every finding; the list item is bold and amber where a sign-in was recorded or the check could not be read. (Counsel's earlier note suggested a longer draft that named CERT-In; I replaced it with the approved text.) The mechanism did not change: evidence is read before cancelling, one record is written, letters are out of scope.

## 2. Acceptance criteria, short form

PROVEN by a passing test unless marked. "Broke it" means I committed, undid the fix, saw that exact test fail, and restored.

| AC | Result |
|---|---|
| AC-1, 2, 4 date of joining = today | PROVEN (payload test; the line under the field is JS, NOT run in a browser) |
| AC-3, 5, 6 | AC-5 (no Attendance back-dated) NOT tested; AC-3 and AC-6 are JS, NOT run |
| AC-7, 8, 9 link dialog prefilled | Written in JS, **NOT run in a browser** |
| AC-10, 11 promotion; roles not empty | PROVEN (AC-11's swap-break no longer applies, see above) |
| AC-12 rollback on any unexpected error | PROVEN, two break points (password step and username step), each rolled back and compared |
| AC-13 caches cleared | PROVEN |
| AC-14 sessions ended | PROVEN (a session row is seeded and gone afterwards) |
| AC-15 stamps cleared | PROVEN (via the wrong-number test; **broke it**: skip the clear, test failed) |
| AC-16 another login on the Employee | PROVEN |
| AC-17 second link refused, one audit row | existing "second link refused" test passes; one-row count PROVEN |
| AC-18 mobile number untouched | NOT tested over HTTP |
| AC-19 re-save is harmless | PROVEN |
| AC-20 Left disables the login | NOT tested (Frappe standard) |
| AC-21 other endings still close | PROVEN for Cancelled; **broke it**: removing the keep flag fails the switch-off test |
| AC-22 bypass ceiling | `joiner_login.py` = 1, `auth.py` unchanged at 1. PROVEN by the existing ceiling test, **run as part of the neighbour run (section 3)**. The "whole promotion as HR Manager" test runs as `HR Manager` (`hr_wide_user`), not Administrator. |
| AC-23 to 25 username shape, stems | PROVEN |
| AC-26 digits from `secrets` | static test PROVEN |
| AC-27 to 30 clash, five clashes | PROVEN (clash redraw, five clashes). AC-29 case clash and AC-30 NOT separately tested. |
| AC-31 old auto username gone | NOT tested |
| AC-34 password rule called directly | PROVEN (a failing rule gives reason `weak`). `ignore_password_policy` absent, asserted. |
| AC-36 repo check | `scripts/check_no_demo_passwords.py` passes; **I did not extend its `SCAN_DIRS`** to the new module or this folder. NOT done. |
| AC-38 to 42 not-ready causes | switch off, another login, not Active, no account, username (five clashes), weak: PROVEN. Not parametrised in one test. |
| AC-43 to 51 the message | order, no joiner details, steps equal `field-checkin.html`, the three Frappe labels exist: PROVEN. AC-49 (no "expire" words) was **withdrawn** by D-C. |
| AC-52, 53, 55 copy and dialog | JS, **NOT run in a browser** |
| AC-56 Hindi gate | **Gates the release.** Surbhi has not written that she has read the Hindi. All Hindi is the draft from prototype v2. |
| AC-57, 58, 118 Issue a new password | PROVEN: second password differs, first stops working; stale refused from the database, not the cache |
| AC-59, 62 state line, four states | `the_state` logic runs; the rendering is JS, **NOT run in a browser**. No unit test for the four texts. |
| AC-60 (changed) | PROVEN: erased row with a kept login still works |
| AC-61 old hired row refused | PROVEN (closed account with no roles gives `none`). Note: a hired row whose joiner account is still OPEN is treated as a kept joiner account and Issue will promote it; that is the S5 design. |
| AC-64, 103, 104 reset setting | PROVEN, **broke it**: with the hook off the save went through. (The first version of this test passed for the wrong reason: the site has no language set and Frappe refused the save for that. Fixed, and the test now matches on our sentence.) |
| AC-65 to 69 lock over real HTTP | **NOT CHECKED.** No web server was run. The lock is tested by calling the function with a request object, which the project's own history warns is weaker. This is the largest test gap. |
| AC-71, 72, 73 | NOT checked over HTTP |
| AC-74 own record only | NOT checked |
| AC-75, 76 first paint as a System User | NOT checked in a browser. The account is the same shape as every existing staff login, which is the evidence for it. |
| AC-77 to 80 retention | PROVEN, **broke it** (guard removed: 5 of 6 tests failed for the right reason; the sixth is the pin that old accounts are still deleted) |
| AC-81, 83 doors | Guest, plain staff, the joiner account refused; HR Manager allowed; missing row and not-yours give one sentence: PROVEN. HR User and a line manager NOT separately tested. Company User Permission (AC-82) NOT tested. 31st-call limit (AC-84) NOT tested. |
| AC-85 `no-store` | Header is set; no test |
| AC-87, 89 audit | one row per press PROVEN; failed write refuses the press PROVEN |
| AC-92 nothing else holds the password | PROVEN (Error Log, Email Queue, Version counts; substring search over Version, Comment, access-log reason; response holds it once; message log empty) |
| AC-93 job argument | NOT tested directly. Argued: the password is never on a document, and `update_password` creates no job (read). |
| AC-94 static check | PROVEN (AST walk; **not** break-tested) |
| AC-95 no Email Queue row with a default outgoing account | NOT tested with an account present |
| AC-101 timing | **NOT MEASURED.** See section 5. |
| AC-108 to 114 wrong number | PROVEN: evidence read first (**broke it**: cancel first, test failed), unreadable evidence never says nobody signed in, one record, old password dead, lock re-armed, failure changes nothing and writes no row (message tells HR not to wait). The screen order and the focus on Go back are JS, NOT run. |
| AC-126, 127 narrow fail-closed | PROVEN (a forced error in the refusal stage refuses; one before it still passes) |
| Counsel's expiry | PROVEN at the function level: expired refused, live and chosen pass, ordinary staff pass, a failing look-up lets the person through. **Not run through a real sign-in.** |

## 3. Test runs

All on the own bench `a182`, `test_site`.

- `test_joiner_handover_182`: 56 tests, all green after fixes. Fixes were to my own tests (details in section 7): a dangling Employee link left by one test; an over-broad mock; a message-log assertion that caught the fixture's own messages; the System Settings test above.
- `test_first_use_lock_242`: 31 tests, **OK**.
- Neighbour modules (the four files that call `link_the_employee`, the lock, the access-log writer, the ceiling test): run in one batch; results are in section 3a, filled in from the real log.

### 3a. Neighbour run result

Run on the own bench, one module at a time, 13 modules:

| Module | Result |
|---|---|
| test_first_use_lock_242 | 31 OK |
| test_joiner_079 | 92 OK |
| test_joiner_098_photo | 7 OK |
| test_joiner_098_roles | 30 OK |
| test_joiner_to_employee_082 | 33 OK |
| test_slice_100_documents | 52 OK |
| test_slice_100_round4 | **1 failure in the batch, then 9 OK on a plain re-run, and the single test alone OK.** Not reproducible; I believe it was left over from an earlier module in the same run. NOT proven which. |
| test_own_record_permission_alv249 | 32 OK |
| test_portal_security_010 | 45 run, **13 errors**, all "No module named frappe.core.doctype.individual_goal / kpi": the `alvoraa_goals` app is not installed on my own stack. Not caused by my change. The ceiling test (the one that matters here) is not among the errors, so it passed. |
| test_joiner_end_sign_in_alv590 | 4 OK |
| test_joiner_sign_in_alv394 | 29 OK |
| test_joiner_guard_alv396_399 | 15 OK |
| test_joiner_078 | 55 OK |

Not run: test_home_page_024, test_request_guard_alv249, test_advance_qa_095.

**Static checks** (the `ci.yml` list, run locally): `check_app_integrity`, `check_no_demo_passwords`, `check_brand_spelling`, `check_api_paths`, `check_tag_balance`, `check_design_system`, `check_undefined_js`, `check_portal_handlers`, `check_min_app_version` all pass. `check_scope_traps` fails locally: it cannot parse an `hrms` file with this machine's old Python and reports "1 unsafe use of permitted_employee_filters" in `hrms`. I did not touch `hrms`, so I take this as the machine, not the change, but **I did not prove it on a clean `origin/dev`**. **`ruff` is not installed on this machine, so the lint step of CI was NOT run.** `node --check` passes on the JS.

## 4. Prototype parity (the screens)

Built from prototype v2 by reading its source: link dialog with the Employee filled in, Next, then **Link and make their login**; the state line in four states with the button right-aligned; the quiet **Sent to wrong number** row; the built-in confirm (focus on Go back, no typed word); the result in the order findings, what the company must do, record notice, short note, message; the failure box **Nothing was changed** with Try again; the not-ready line; the stale box; the two sentences in the Issue box. Differences from the drawing, each small and none of them a new screen element:

- The Desk help line under Date of Joining is set by a short timer after the new form opens (600 ms), because the Employee form has no script of ours. It is a weak mechanism: if the form is slow, the line is missing and nothing else is affected.
- The "Link the employee record" prefill is a client-side search (Employee created by this HR user today, same name, no login, not on another joiner row; exactly one). OQ-4's rule, as defaulted.
- The Hindi/English switch is review scaffolding in the prototype and is not built (AC-48).
- Added with Surbhi's yes: the sign-in page sentence, and the CERT-In line.

**None of this JS has been run in a browser.** I checked it with `node --check` and the repository's JS static checks only. Every screen needs a hand trace before Surbhi sees it. The in-app browser tools were not available to me in this run.

## 5. The seven non-functional dimensions, against the code I wrote

| Dimension | Before to after | Why |
|---|---|---|
| Performance | **Degrades slightly, not measured** | The link now does an Employee save (with Frappe's global cache clear), two User saves, a `set_value`, one password hash and an audit insert. The test bench timed a whole link-and-assert test at about 4 to 13 seconds including fixture setup, which says nothing about the call. **The 500 ms budget (AC-101) is NOT MEASURED**; I expect it to be over because of the password hash and the saves. First sign-in adds one indexed read (`user` is unique) for an account with no own password; a person past first use costs one Redis read. |
| Security | **Improves** | One password per person, shown once, never stored or logged (checked in six places); 7-day expiry; the deletion guard; the locked reset setting; evidence read before the cancel; write (not read) on the row; one refusal sentence for missing and not-yours; one bypass, argued in the ceiling test. **Said plainly: the narrow fail-closed closes very little** (there is almost nothing left to fail after the point of knowing). The first-use lock is still proven only by direct calls, not over HTTP. An open session outlives the 7 days (the expiry is checked at sign-in only). |
| Reliability | **Neutral to better** | One transaction, a single commit at the end (counted by a test), every failure has an end state in words. The `on_login` look-up fails open. A failure inside `clear_sessions` can roll back the whole link, and the message tells HR what to check before pressing again. |
| Scalability | **Neutral** | One press per hire. No job, no growing table beyond one or two audit rows per hire. The Activity Log read in the wrong-number press filters by user and is NOT measured on a large table. |
| Maintainability | **Neutral** | One new module. The state "joiner account kept, login not made" is one more state to understand. `on_login` and the lock stay in `auth.py` on purpose. |
| Data integrity | **Improves** | Audit row and change are atomic; two read-backs for fields Frappe can change silently (`username`, `Employee.user_id`); caches cleared inside and after. Accepted: the photograph and document file bytes copied on disk are not rolled back (existing). |
| Compliance and privacy | **Improves** | Counsel's four items 1 to 3 plus the wrong-number mechanism and its second deadline line are in. The message holds the first name, login, password, address and HR contact only (a test checks none of the joiner's other details appear). The username is weakly identifying (accepted by Surbhi). Frappe's `update_user` copies name, date of birth, gender and image onto the User row for every linked employee (existing behaviour, not widened). |

## 6. Permission enforcement and sensitive fields

- Both endpoints: POST only (`methods=["POST"]`), `_limited(HR_KEY, "user", limit=30)`, `_require_hr(..., HR_ROLES_WIDE)`, **`require_form_on()` on Issue only — see below**, row read through `_the_submission(..., "write")` (so a Company User Permission applies; **AC-82 not tested**), row lock, `Cache-Control: no-store`, the submission name the only argument.
- **RESOLVED 17 Dec 2026: `require_form_on()` applies to Issue a new password ONLY.**
  Surbhi took this recommendation. Her reason: **the duty to report a leak outlives the
  feature switch.** If a tenant switches pre-onboarding off, every login the feature
  already handed out still exists, and counsel's ruling of 17 Dec still applies to each
  one, so a switched-off feature must not be able to stop HR reporting a breach.
  Built in `8e9836db2`: `_the_row_for_a_login_button(..., needs_the_feature_on=True)`
  skips the check only when False, and only `sent_to_wrong_number` passes False. Every
  other guard on both buttons is untouched. Proven by a break-test: putting the gate back
  made the new test fail with "Asking new joiners for their details before day one is
  switched off", raised at the breach call.
- Sensitive: the starting password (handled as above); the username and first name (weakly identifying). The access-log `reason` holds findings and the old role names, never a credential.

## 7. Known gaps and shortcuts

| Gap | Label |
|---|---|
| No test ran over real HTTP (lock, expiry at a real sign-in, rate limit, mobile login, case-insensitive username) | **dangerous debt if not done before a tenant switch-on**: the project's own 29 Oct incident says a function-level lock test can pass while the real lock fails. Needs a web server on the own bench. |
| JS never run in a browser | **temporary debt**: needs one hand trace |
| Timing (AC-101) not measured | **temporary debt** |
| `require_form_on()` on the wrong-number press | **SETTLED 17 Dec 2026** — gate removed from that button only (section 6) |
| `scripts/check_no_demo_passwords.py` not extended to the new module and folder (AC-36) | **temporary debt** |
| HR how-to (AC-99) not written | **temporary debt**; the by-hand undo is not written or run (OPS-28). The audit `reason` carries the old state for it. |
| The queue-job measurement (does `create_contact` carry the password?) not done | **NOT CHECKED.** Argued safe because the password is never on a document. |
| Username `db.set_value` raising on a duplicate: the code catches `is_duplicate_entry` and `UniqueValidationError`; the test proves the redraw by seeding a clash | PROVEN for the clash path |
| Activity Log success row on a live tenant | **NOT CHECKED** (tenants could drop `login_feed`) |
| Employee Self Service user type never exercised | no longer relevant |
| No `bench migrate` was run. The three new `source` options were loaded into the own site with `reload-doc` only. On any other site they need the migrate (asked for later). | process |
| An Employee fixture left in the test site by a failed first run was repaired by hand SQL on my own site | own site only |
| An unrelated pre-existing issue I noticed and did not touch: a login with `Employee.user_id` pointing at a deleted User breaks the shared test fixture for every later class | noted, not fixed |

## 8. What else moved while I worked

Nothing came in from `origin/dev` (checked three times). No conflict. No file of anyone else's was touched. `hooks.py` and the access-log JSON are hot files; I re-read `hooks.py` before editing and the diff is the two additions above.

## 9. Subtract pass

Removed from my own draft: a `_finish` helper nobody called; a redundant POST check (the decorator already does it); two stray lines in `the_state`; `ignore_permissions=True` on a `get_all` (it is already the default, and it would have raised the bypass count to 2). Kept: the two read-backs and the commit-count test.

## 10. Before anything goes to dev

1. ~~The wrong-number button and `require_form_on()`~~ — **settled 17 Dec 2026, built in `8e9836db2`** (section 6).
2. Real-HTTP tests of the lock and the expiry.
3. A browser trace of every screen.
4. Surbhi reads the Hindi (AC-56).
5. `bench migrate` on a rehearsal copy for the three new access-log options.
6. The guard and the promotion ship in **one** push.

---

## Fix round, 17 Dec 2026 (after the architect, security and DevOps reviews)

Worktree `.claude/worktrees/182-joiner-to-employee-handover`, branch `slice/182-joiner-to-employee-handover`, built on `d80954c85`, committed as `0ebf21ad7` (code) plus this file and the spec (the `docs/slices` folder is not tracked). `origin/dev` was still `193f1c26f`.

| Item | What changed | Proof (broken first, then restored) |
|---|---|---|
| R1 / F1 | Every local that holds the WhatsApp message now has "password" in its name (`password_login`, `password_made`, `password_out`, `password_message`, `password_lines`), so Frappe's snapshot hides it. The matcher is a regex search (`traceback_with_variables/core.py:315-316`), so any name that contains the word is hidden. | Two new tests force an error after the message is built, one on the link and one on "Sent to wrong number", and look for the password in `get_traceback(with_context=True)`. With the rename undone, both fail: the password appears in the snapshot. |
| R5 | A username clash after five tries now raises, so the promotion rolls back. The dead "username" words and the dead FIXABLE entry are deleted. | The strengthened test (`test_five_clashes_make_no_login_and_roll_everything_back`) now commits when the link returns and rolls back when it raises, as a real request would, then checks user, type, roles, username, expiry and status. **Redone properly, 17 Dec:** with the `return` put back and the words entry left intact, it fails with `AssertionError: 's045.s182join@example.com' is not false` on `Employee.user_id`: the account was left linked, i.e. half-promoted. Restored, it passes. (The first break-test failed on a missing words key and proved nothing; the test also used a bare rollback, which would have hidden the state.) |
| F2 | After the Employee link, the promotion reads the User Permission row back and refuses with a new reason `no_scope`. **What it really guards.** The security review said the row depends on a box HR can untick. On this codebase that is not so: `own_record_permission.py` (hooks on Employee and User update) writes the same row whatever "Create User Permission" says, and I proved it with the box off. So the read-back guards against that hook going missing or failing, which is the real risk. | The test switches off our hook as well as the box to reach the refusal. With the read-back deleted it fails (`made != not_made`). |
| F3 | "Sent to wrong number" now cancels the old password (replaced by a random one nobody sees), writes the breach record, and only then tries for a new password. If none can be made, the answer carries `words` and no `message`; the form shows those words instead of an empty box and no Copy button. | New test with `_a_password` returning None: old password dead, one record, then Issue works. With the old order put back it fails (`AuthenticationError not raised`). The JS harness fails when the empty-box branch is disabled. |
| R7 / F4 | The expired-password refusal line goes through `security_logger()` inside a try/except. The test no longer forces the level; it sets the logger to ERROR, the real-tenant default, and the helper must lift it. | With the old `frappe.logger("alvoraa")` put back, the test fails: 0 lines instead of 1. |
| R6 | The "switch it on" words now say to do it today, because with no documents uploaded the joining form can be cleared tonight. | A test on the words; fails with the sentence removed. |
| R4 | New `alvoraa_portal/tests/joiner_login_182_test.js` (43 checks): banner, the four state lines (plus not ready, no login, no write right), the Issue dialog, the wrong-number confirm, result, no-new-password and failure screens. Added to `scripts/run_dom_tests.js` (count 63 to 64). Full DOM run: 64 run, 0 failed. | Banner reverted: 3 checks fail. Empty-box branch disabled: 1 check fails. |
| R2 | Banner now reads, word for word as Surbhi approved: "The joining date is filled in with today's date. Change it to their real first working day — a date in the past marks them absent for every day since." The module docstring that said "NO date of any kind" is corrected. The 600 ms help-line timer under Date of Joining is removed. | Harness test above. |
| R9 / spec | AC-10 now says System User with the Employee role. AC-6 carries the new banner words. AC-4 (the help line) is withdrawn with the timer. US-3's title corrected. | Reading. |
| F5 and nits | `_the_row_for_a_login_button` takes the endpoint name, so a refused breach press is logged as `sent_to_wrong_number` (2 callers, both in `joiner_login.py`). The 082 test is renamed `test_the_joining_date_stays_mandatory_on_employee`. Three ruff findings cleared (two unused variables, one stale noqa). | Test on the logged name fails with the name hard-coded again. Ruff on the touched files now shows only the old import-order notes (3 I001), none of them new. |

**What removing the 600 ms timer loses.** Nothing the banner does not already say. The Employee form no longer shows a line under the field. The one loss: a person who opens the Employee form from a bookmark of the draft, not from the joiner form, never sees the banner. That path does not carry the date either, so I think it does not matter.

**Left alone, as instructed.** The 2.0 s link press (accepted by Surbhi in writing). No progress indicator.

**Post-push check - DONE 18 Dec 2026, and it failed.** Dev measured 7.9-9.1 s against the 2.5 s limit. Surbhi accepted it for now and asked for a loading indicator, which is built. The speed must be fixed before username login is switched on for any tenant. See `08-dev-checks.md`.

**Known side effect of F3.** After the breach press the old password is replaced by a random one even when a new one is made. That is the intent. If the database fails part way, everything rolls back and the old password still works, and HR is told so in words.

**Known gap (temporary debt, read this).** When the link stops at `no_scope`, the employee is already linked and the account still holds the joiner role. After a reload the form's state line reads "Login not used yet", not the reason; the reason is shown in the box at the moment of the press, and on every later press of Issue a new password. Removing it needs a new state kind in `the_state`; not done.

## Second fix round, 17 Dec 2026 (PM final review decisions)

Built on `cf0544ce0` (the coordinator's comment fix). Commit `945b283ab` plus the how-to commit.

- **Save HR's number.** One Hindi and English line, right after the "delete this message" line, in the message. Said only when HR has a phone number set (the number sits at the foot of the message; with only an email the line would be false). **The Hindi is a draft until Surbhi reads it.** Tests: present and in order; absent with no phone; the message still never mentions the 7 days. Broken: line removed, line forced on, "7 days" added: each failed on its own assertion.
- **Banner.** Now: "The joining date is filled in with today's date. Change it to their real first working day, earlier or later — any day before their real start marks them absent for every day since." Spec AC-6 and the spec's edge-case row updated. DOM test compares the full sentence; with the old wording put back it fails on that sentence. The forward-date case is reasoned, not observed.
- **How-to (AC-99).** `docs/runbooks/joiner-login-how-to.md`. The forgotten-password route is written with the real screens: Employee, User Details, User ID; User form, Change Password, Set New Password, Logout From All Devices After Changing Password, Save. It warns off the "Reset Password" button (emails) and the joiner form button (refuses, on purpose). **Not written: the by-hand undo (AC-99 point 6, OPS-49).** I did not invent steps I have not run. **Not checked:** whether a worker is asked to choose again after a hand reset.
- **Not built, by her decision:** telling the worker about the 7 days; HR's number on the expired screen; HR reissuing after the worker chose a password.
