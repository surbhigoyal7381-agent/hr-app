---
slice: 182-joiner-to-employee-handover
artifact: 00-impact-analysis (impact analysis and strategy only — NO CODE WRITTEN)
author: hrms-fullstack-engineer
date: 2026-12-16
risk_tier: 1
status: waiting for Surbhi's approval

> **CORRECTION, 17 Dec 2026 (Surbhi's strategy-gate answers; `00-counsel-answers-2026-12-16.md` is authoritative).**
> The account becomes a **System User with the Employee role**, NOT the "Employee Self Service" user type.
> Wherever this document says "Employee Self Service" for the account (sections 2.2, 4, 5 step 3, 13, 15, 19 A2),
> read "System User, Employee role". Frappe computes the type itself from the Employee role's desk access, so the
> order trap in step 2/3 no longer empties the roles; the one bypass is still needed (HR cannot write `User`).
> Also changed: the sign-in expiry check fails OPEN (DevOps); an erased row KEEPS `row.user` and the first name comes
> from the Employee (AC-60 changed); one sentence is added to the standard sign-in page.

---

# Slice 182 — impact analysis and strategy

**Nothing has been built, run, deployed, pushed, migrated or cleared.** Every site is untouched. The only commands I ran against the bench were reads (`cat`, `grep`, and five `bench execute` reads of settings on `test_site`).

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, HEAD `a92e0cae1b8e50eb591d6dfea848368efffd3cb2`. Frappe source from container `a104t-bench` (Frappe `v16.35.0`), read-only. `origin/dev` fetched today: `6d026a6dc`, seven commits ahead of this worktree. **None of the seven touch a joiner file, `auth.py`, `hooks.py` or the access-log doctype** (proven: the changed-file list filtered for those names is empty). **The code must be built in its own worktree** (`.claude/worktrees/182-joiner-to-employee-handover`, from `origin/dev`), never in `slice-104`, which belongs to the held-days slice.

**Labels.** **PROVEN** = I read it in source or ran a read. **INFERRED** = follows from what I read, not run. **NOT CHECKED** = I did not look. An empty grep is never written as a finding.

---

## 1. What Surbhi sees — a worked example (fake people, fake values)

HR Priya works at a company. **Hemant Bhandari** has sent his joining form.

1. Priya presses **Make their employee record**. The Employee form opens with **Date of Joining already set to today** and a line saying "Today's date. Change it if his first working day is a different day." She saves the Employee.
2. On Hemant's joiner form she presses **Link the employee record**. The Employee she just saved is already chosen. She reads his name back and presses **Link and make their login**.
3. In **one step** the system links the Employee, turns Hemant's temporary sign-in into a real employee login, gives it a login name like `hemant.bhandari` followed by six digits, and makes a **new random starting password for him alone**.
4. A box opens with the Hindi-and-English message and **Copy message**. The message holds his login name, his starting password (shown here once and never stored), the app address, the "delete this message after you set your own password" line, and the install steps. Priya pastes it into WhatsApp.
5. Hemant signs in with the login name and the starting password. **Only the "choose your own password" page opens.** Once he chooses, the portal opens and the starting password stops working.
6. Priya's form shows one line: grey "Login not used yet", amber "Signed in but has not chosen their own password yet", green "Chose their own password", or amber "The starting password expired on 23 Dec" with **Issue a new password**.
7. If Priya sent it to the wrong number, she presses **Sent to wrong number**. The old password stops at once, a new one is made, the screen first says what it found about sign-ins, then what the company must do, and one record is saved for the breach report.

If the company has **not** switched on "log in with a username", step 3 still links the Employee. No login is changed. Priya is told in words what to ask a System Manager to do.

---

## 2. Bad news first

### 2.1 Our own nightly job would delete every promoted login. **PROVEN. The most serious thing in this slice.**

Read in this worktree:

- `joiner_housekeeping._erase_the_redundant_copies` (lines 130-169) calls `erase(name, ...)` for every row in "Made an employee" whose uploaded files are gone.
- `erase` (`alvoraa_joiner_submission.py:203`) calls `_delete_the_sign_in(doc)` (`:310-341`). That runs `frappe.delete_doc("User", name, force=True, ignore_permissions=True, delete_permanently=True)`. If the delete fails, the fallback sets first name "Erased", disables the account and **deletes every role**.
- After this slice `row.user` is the employee's real login. Slice 082's guard (`_still_holds_its_documents`) only waits while the files exist. Once the files go, the guard retires itself and the next run deletes the login.
- HR's **Purge on their request** (`joiner_invite.purge_submission`, line 938, `force=True`) does the same at once.

**Callers, grepped (production code, tests excluded):** `erase(` has **4** callers (`joiner_housekeeping.py:161`, `:203`, `:219`; `joiner_invite.py:938`). `_delete_the_sign_in` has **1** caller (`erase`, line 231). So one guard in one function covers all four.

**The fix: do not delete or strip any account that is some Employee's login.** In `_delete_the_sign_in`, before the `try`:

> if an `Employee` row has `user_id` equal to this account, return "kept" and touch nothing. No delete, no strip, no role removal, no disable.

Why this test and not "does it still hold the joiner role" (the spec's AC-79 wording): **PROVEN** that `end_the_sign_in` already deletes the joiner role from every account closed at hire (`frappe.db.delete("Has Role"…)`, `joiner_invite.py:~761`). So every hired row from before this slice points at a closed account with **no roles at all**. A "must hold the joiner role" guard would stop the job deleting those, and they would stay as named User rows for ever. The Employee-link test leaves the old closed accounts to be deleted exactly as today, and protects only the new ones. It also protects any disabled leaver's login, because Frappe keeps `user_id` on a leaver.

**What about rows already promoted before the fix ships?** None can exist. The promotion and the guard ship in the same release, and the guard is the **first commit** of the slice with its own test (which I will break on purpose to watch it fail). The old hired rows are not promoted, and "Issue a new password" refuses them (AC-61). A release check (read-only, per tenant, before and after): count rows in "Made an employee" whose account is enabled and has an `Employee.user_id` link. Expected before: 0. If it is ever above 0 the guard is missing.

**Blast radius.** Without the guard this breaks the new feature and would also silently delete accounts. With it, nothing about existing hired rows changes. The latent hole it also narrows: `user` on a submission is `read_only` but not enforced on save (ALV-590), so someone who can write a row can name any account and purge it. The Employee-link test saves any account that is an employee's login from that. I am **not** closing the rest of that hole (an account with no Employee row), and I am writing it down rather than widening scope.

### 2.2 "Employee Self Service user type PLUS the Employee role" cannot both be true. **PROVEN. Needs Surbhi's decision. This is the kill criterion.**

- Frappe empties a user's roles when the user type is set, and puts back only the **type's one role**, and only if an Employee row already holds `user_id` (`user.py` `set_roles_and_modules_based_on_user_type`, read in `a104t-bench`; `user_type.py` `user_linked_with_permission_on_doctype`). The brief says the same of the Employee role being stripped on every save. So a user on this type holds exactly **{Employee Self Service}**. Never also "Employee".
- **Every existing staff login on the tenants is a System User with the Employee role** (`tenant_setup.py`, quoted in `auth.py`; I did not re-count it). A promoted employee would be the first of a different kind.
- **7 doctype definition files in our apps name the role "Employee" in their permissions** (grep: `grooming_review`, `grooming_mark`, `employee_document_type`, `attendance_deduction`, `alvoraa_reporting_line`, `policy_document`, `policy_acknowledgement`). A person without that role may be refused on all seven. **INFERRED, not tested.** A grep of five role-test shapes for a bare "Employee" role check in Python found 1 hit; **that is not proof of anything**. The first-paint test (AC-76) is the real check.
- The role `Employee Self Service` has `desk_access = 1` on `test_site` (**PROVEN**, read). A non-standard user type is not "Website User", so Frappe sets the cookie `system_user=yes` and a desk path may open for them (`auth.py` `set_user_info`, read). **INFERRED:** they could reach `/app`, limited by the type's document list. The spike checks this.

**My recommendation: a one-afternoon spike before any other code.** On a throwaway local site (own site, not `test_site`'s data): promote one account both ways and walk the portal's first-paint calls and the seven doctypes.

| | A: the spec — user type "Employee Self Service" | B: fallback — the same shape as every existing employee |
|---|---|---|
| What it is | `Employee.user_id` set, then `user_type = "Employee Self Service"` | `Employee.user_id` set; Frappe's own `Employee.update_user` adds the **Employee** role (`employee.py` `update_user`); we add the **Employee Self Service** role; type stays what Frappe computes |
| Matches "permissions of Employee and Employee Self Service" (her words) | Only the second role | **Both roles**, literally |
| Roles-reset trap | **Yes** (steps must be in order) | **No** |
| Never exercised on this bench | **Yes — 0 users of this type on `test_site`** | No: it is what every staff login is |
| Cost | Higher | Lower |

**Default I will build: A, as specified, because the spec and the 16 Dec brief name it. If the spike fails any first-paint call, I stop and bring B back to Surbhi before building it.** B is not a new approval of mine: it is her own sentence ("permissions of Employee and Employee Self Service") read literally. Either way the steps below are the same except step 4.

### 2.3 Three functions commit in the middle of the transaction. **PROVEN. The order of steps is a hard requirement because of this.**

| Function | Where | What it does |
|---|---|---|
| `clear_sessions` → `delete_session` | `frappe/sessions.py:98` `frappe.db.commit(chain=True)` | **Commits everything written so far** the moment it deletes a live session |
| `_write_joiner_row` | `joiner_invite.py:~903` | Commits after the audit insert |
| `end_the_sign_in` | `joiner_invite.py` (inside `on_update`) | Commits; and runs on every move to "Made an employee" today |

`link_the_employee`'s own docstring says the link "commits nothing of its own" (true: I checked `employee_photo._store`, `store_a_copy`, `record_received_copy` — no commit — the only `db.commit` calls in those modules are in other functions). Frappe commits a POST at the end of the request and rolls back on an error (`app.py:465-468`, **PROVEN**). So today the link is one transaction, apart from `end_the_sign_in`'s commit.

**Consequence for the order (section 5):** audit row written **without** committing; the status save skips the old closer; sessions are cleared **last**, because that call commits.

### 2.4 The nightly job erases a hired row the first night if the joiner uploaded no documents. **PROVEN mechanism. How often: NOT CHECKED.**

`_still_holds_its_documents` is false when there are no files, so `erase` runs at 03:00 the same night. `erase` strips `full_name`, `login_id`, and sets `user` to nothing. Then:

- **Issue a new password** and **Sent to wrong number** would be refused for that row (AC-60: "erased"), the next morning, though the account is live.
- The spec builds the message's first name from the submission's `full_name`, which erase has deleted.

**Recommendation (small, needs her yes because it changes AC-60):** (a) take the first name and the username stem from the **Employee** record, not from the submission; (b) when the account is kept by the 2.1 guard, **leave `row.user` set** on the erased shell. It holds only the opaque `joiner-<hash>@joiner.invalid` address, not a name (`_login_id`, `joiner_invite.py:~403`), and the shell already keeps the Employee link by design. Then the two buttons keep working for as long as the account is on a starting password. If she says no: HR must use a System Manager reset for those people, which the spec already says for a lost password (OQ-6).

### 2.5 "Fail closed" is mostly not delivered by the narrow version. **PROVEN reading; say it plainly.**

`lock_until_password_chosen` (`auth.py:366-430`): everything that can fail is **before** the decision (path check, the Redis read, the database read of `last_password_reset_date`, the Employee lookup). After the decision the only statements left are the two `raise`s. So the spec's narrow rule ("fail closed once we **know** they are on a starting password") has almost nothing to close. The failure counsel is worried about, the lookup erroring, is exactly the stage it leaves open.

The wide version (fail closed when we cannot tell) would lock the whole workforce out on any bug or Redis flush, which is the reason slice 072 chose fail-open (`auth.py:371-376`). I do **not** recommend it.

**What I recommend:** build the narrow version as specified (it is ~10 lines and counsel asked), **and tell Surbhi it closes little**. The protections that actually bite for a promoted account are: unique password; 7-day expiry enforced at sign-in; the four gap-closures in section 11; the locked reset setting. Her risk to accept is written in 11.2.

### 2.6 Setting the password through a normal user save would leave it in a queue job. **INFERRED (code read), to be measured.**

`User.on_update` enqueues `create_contact` with `user=self`, the whole document (`user.py:~328-334`). Frappe keeps a new password on the document in a private attribute while it is being saved (`validate` sets `self.__new_password`, `user.py:~215`). A pickled document carries it. **So the promotion never sets `new_password` on the document at all.** It calls the low-level `frappe.utils.password.update_password(user, pwd)` after the documents are saved. I read that function: it writes only the hashed row in `__Auth` and optionally clears sessions; it creates no document, no email, no job (`password.py:120-160`, **PROVEN**). The measurement (look inside the Redis queue after one real promotion) is a manual step in the build.

### 2.7 Things in the spec that are wrong or stale

| Spec says | What I found |
|---|---|
| AC-22: `auth.py` `ignore_permissions` ceiling "stays 0" | **The ceiling is 1**, since ALV-394 (`test_portal_security_010.py:1041`, **PROVEN**). `joiner_invite.py` is 5 (`:1012`) and `joiner_to_employee.py` is 0 (`:1074`). I will add no bypass in `auth.py`: a plain `frappe.db.get_value` needs none. |
| AC-81 (Issue a new password: row they can **read**) | A credential-changing call should need **write** on the row. HR User and HR Manager both hold write (permission rows read, **PROVEN**), so nobody who should be able loses it. Needs her yes. |
| AC-63: the state is "one form-load read" | The cheapest rung is the controller's `onload` (no new endpoint, same permission as opening the form). I use that. |
| The six causes (AC-42) | **Seven.** Add: the Employee is **not Active**. `Employee.update_user_status` (`employee.py:300-309`, **PROVEN**) disables the linked login on save when the Employee is not Active, so a "login made" message would be false. |
| AC-38 / AC-21: when a login cannot be made, the joiner account is "unchanged" | Today the move to "Made an employee" **closes** the joiner account (`_close_the_sign_in`). To keep the account for a later "Issue a new password", that closer must be skipped for this one path. I do it with a flag set only by `link_the_employee`, so the other three terminal moves and any Desk edit behave exactly as today (section 5). |

---

## 3. Which rung of the ladder, and why nothing cheaper

| Need | Rung | Cheaper rung rejected because |
|---|---|---|
| Date of Joining = today | Extend one key in `details_for_a_new_employee`; JS shows the line | A field default would show on every blank Employee form (spec 0.4 row 4) |
| Login becomes an employee login | **New code**, one new module `joiner_login.py` | Frappe has no "convert a user" action. Employee Self Service is Frappe HR's own bundle, so we use it rather than a hand-built role list |
| Readable login name | Existing `User.username` field. **No new field** | Renaming the email cascades through ownership rows and ends the session (requirement 5) |
| Unique random password | Reuse `_new_credential()` (`joiner_invite.py:~385`) | A new generator. It already uses `secrets`, and already ran at every tenant for joiner passwords |
| Message text | New server function, one template | Email or Notification doctype needs a mailbox, which these tenants lack. A browser-built message cannot read the stored username (SEC-4) |
| State line | `onload` of the existing controller | A new endpoint |
| 7-day expiry | **A check at sign-in. No job** (section 8) | A daily scheduled job: one more thing that can stall, for a rule that must hold at the moment of sign-in |
| Audit | **Existing** `Alvoraa Photo Access Log`, three new `source` options | New doctype or table |
| Lock the reset setting | One `doc_events` entry for System Settings `validate` | A custom field flag of our own (rejected already at `auth.py:118-131`) |
| Keep the login out of retention | One early return in `_delete_the_sign_in` | A flag on the submission |

**No new DocType, no new field, no new job, no new dependency, no new container, no feature flag, no backwards-compatibility path.** One Select list gets three new options (needs `bench migrate`; asked for later, not now).

---

## 4. Technical architecture — what is new, what changes, and where each server-side guard sits

```
BROWSER (HR, Desk)                                   SERVER (Frappe request = one DB transaction)
─────────────────                                    ──────────────────────────────────────────────
Employee form  ── details_for_a_new_employee ───────▶ [CHANGED] + date_of_joining = today   (create on Employee, read on row)
joiner form  ─── link_the_employee ─────────────────▶ [CHANGED] guard 1: _the_submission(write) + Employee write + row lock
  (prefilled,                                          guard 2: _must_be_ready (Submitted, not erased)
   "Link and make their login")                        ┌─ copy photo/documents (unchanged, savepoints) ─────────────┐
                                                       │  promote(row, employee)   ◀── [NEW] joiner_login.py         │
                                                       │    pre-checks: switch on? Employee Active? Employee has no  │
                                                       │      other login? account is the joiner's?  ── else "not    │
                                                       │      made" + words, link still completes                    │
                                                       │    1 Employee.user_id = A (HR's own rights; read it back)   │
                                                       │    2 User A: joiner role removed, System User with the      │
                                                       │      Employee role (Frappe computes it)   [1 bypass]        │
                                                       │    3 username: unique key decides, READ BACK                │
                                                       │    4 clear last_login, last_password_reset_date             │
                                                       │    5 password: frappe.utils.password.update_password        │
                                                       │    6 expires_on = now + 7 days                              │
                                                       └─────────────────────────────────────────────────────────────┘
                                                       status save (flag: do NOT close the joiner account) ── controller
                                                       audit row "Joiner login handed over" (NO commit)  [CHANGED _write_joiner_row]
                                                       clear_sessions(A)  ◀ LAST: this call commits everything
                                                       Redis: hdel alvoraa_password_chosen, alvoraa_is_a_joiner
 ◀──── message + (never stored) ───────────────────────  response: no-store; password in this response only
                                                         
joiner form button: Issue a new password ───────────▶ [NEW] issue_a_new_password(submission)   guard: HR roles, row WRITE, company scope,
                                                         30/h, POST, row lock, refuses once last_password_reset_date is set (DB read)
joiner form button: Sent to wrong number ───────────▶ [NEW] sent_to_wrong_number(submission)   same guards, evidence read FIRST, then
                                                         cancel + new password + ONE record; atomic

form load ── onload (controller) ───────────────────▶ [NEW] login state: 4 lines, read-only, same permission as the form

WORKER (phone)
sign in with username+starting password ────────────▶ Frappe authenticate (unchanged)
                                                       on_login ◀ [NEW] expiry check: only for an account with no own password
                                                          and a submission row: expired ⇒ refuse (AuthenticationError)
                                                       before_request lock_until_password_chosen  [CHANGED: narrow fail-closed, ~10 lines]
 only /update-password opens ───────────────────────▶ Frappe's own update_password (stamps last_password_reset_date)

NIGHTLY (existing)                                    erase → _delete_the_sign_in ◀ [CHANGED] return "kept" when the account is an
                                                         Employee's login. THE FIX FOR 2.1. Covers the job and the Purge button.

SYSTEM SETTINGS save ───────────────────────────────▶ [NEW] validate hook: refuse 0/empty → >0 on force_user_to_reset_password
```

Where the guards sit, in one line each: permission and company scope on the row (`_the_submission`), HR role (`_require_hr`), rate limit 30 an hour per user per endpoint, POST only, row lock for the second press, database read (not cache) of `last_password_reset_date`, the Employee-link guard on deletion, the expiry check at sign-in, the narrow lock, the System Settings refusal.

---

## 5. The promotion: order of steps, and the transaction boundary

**One request, one transaction, with one exception stated plainly: the session clear at the very end commits.**

| # | Step | Why this place |
|---|---|---|
| 0 | **Reads and refusals, no writes.** Username switch on (`frappe.get_system_settings("allow_login_using_user_name")`). Employee is **Active**. `Employee.user_id` empty (or already this account). The row has an account and it holds the joiner role. | A refusal here is one of the "login not made" outcomes: the link still completes, nothing is touched, HR is told in words (section 12). |
| 1 | Make the username candidate and the password. Run the site's password rule on the password **by calling the check directly** (it is skipped inside a User save under test: `user.py:218-219`). Up to 5 redraws. | The password is a local variable from here on. Everything after is wrapped so any unexpected error clears it and re-raises a plain sentence (section 7). |
| 2 | **`Employee.user_id = A`**, `person.save()` in HR's own session. **Read `Employee.user_id` back from the database; if it is not A, refuse in words.** | **Must come before the type change** (AC-11): otherwise Frappe empties A's roles and leaves them empty. The read-back matters because the field is permlevel 2 on tenants (`employee_field_rights.py:56`); a save by a role without level-2 write **resets the field silently** (our own memory trap, "read_only protects nothing; permlevel RESETS"). This also creates the own-record User Permissions (`update_user_permissions`) and runs Frappe's `update_user`, which adds the Employee role (`employee.py:212-215`). |
| 3 | **User A: `user_type = "Employee Self Service"`**, save with the one bypass (`flags.ignore_permissions`). Frappe rebuilds the roles to the type's one role. The joiner role goes with them. | `user_type` is permlevel 1: System Manager only. HR cannot write it. This is the single new bypass (SEC-2). Fresh document, never the one HR's request holds. |
| 4 | **Username**: `frappe.db.set_value("User", A, "username", candidate)` inside a savepoint. The unique index on `username` decides. On a duplicate, redraw (max 5). **Then read it back and compare.** | See section 6. |
| 5 | Clear `last_login` and `last_password_reset_date` on A. | The first would otherwise make a brand-new login read "signed in". The second would otherwise switch the lock off (gap 3, section 11). |
| 6 | **Password**: `frappe.utils.password.update_password(A, pwd)`. Never `new_password` on the document. | Section 7. |
| 7 | `Alvoraa Joiner Submission.expires_on = now + 7 days` (existing field, label "Sign-in works until"). | The 7-day clock. Section 8. |
| 8 | `doc.employee = E`, with `doc.flags` telling `_close_the_sign_in` to leave the account open; `doc.save()`. | Status becomes "Made an employee". The old closer would delete the roles and destroy the password we just set, and it commits. |
| 9 | **Audit row** "Joiner login handed over" in the same transaction, **without** commit. The `reason` carries the old user type and the old role names (for the by-hand undo, OPS-28). Never a credential. | If the row cannot be written, the whole press fails and rolls back (AC-89). |
| 10 | **`clear_sessions(user=A, force=True)` last.** It commits the lot. Then `hdel` the two Redis caches (`alvoraa_password_chosen`, `alvoraa_is_a_joiner`). | A cache hdel before the commit leaves a small window where a request re-caches an old answer. I clear them **both** inside the transaction (step 5) and again after the commit. Cheap, and it closes the window rather than naming it. |

**If a step half-fails:**

| Failure | What happens |
|---|---|
| Steps 0 or 1 refuse (an expected reason) | Nothing was written. The link goes on without a login. HR is told in words. No audit row. |
| Any unexpected error in steps 2 to 9 | Nothing was committed, so Frappe rolls the whole request back: Employee link, type, roles, username, password, status, audit row. HR sees one plain sentence and presses again. **The photo and document copies are also rolled back** (their file bytes on disk are not; that is the existing OPS-46 position). |
| Step 10 fails part-way through the session list | Everything before it is already committed and complete. The only thing left undone is "end the old sessions". Frappe will log the error, HR sees an error, and the next press is safe to run again (it makes a new password and ends the sessions again). |
| A second press, or a second HR user | The row lock plus `_must_be_ready` refuse a second link. A second "Issue" makes a second password: by design, the first stops working. |

**Where is the transaction boundary?** At the end of the request for steps 0 to 9. The commit inside `clear_sessions` at step 10 is the early commit, and it is safe because nothing is left to roll back by then.

**Idempotency.** Link: refused twice. Issue: each press is a new password by design. Wrong number: each press is a separate event with its own record.

---

## 6. The username, and what HR sees when it is empty

- Stem: first and last word of the Employee's name (not the submission, see 2.4), letters a-z only, up to 20 characters; `user` if there are no Latin letters. Then **six digits, each 2 to 9, from `secrets`** (262,144 per stem, spec AC-23).
- **Why not just save it on the document.** On a clash Frappe blanks the username silently for a user who is not a "System User", with no error and no message (`user.py` `validate_username`, **PROVEN**, read: `self.username = ""`), and Employee Self Service is not a System User. So a save can "succeed" with an empty username. I write it with `frappe.db.set_value` inside a savepoint instead, so the database's unique key refuses a clash with a **real exception**, and I redraw. Frappe's exception class for a duplicate key is `frappe.UniqueValidationError` (`exceptions.py:194`, **PROVEN** it exists). **Whether `db.set_value` raises exactly that class on this bench: NOT CHECKED.** It is a one-line spike. If it raises something else, I catch that.
- **Either way I read it back:** `frappe.db.get_value("User", A, "username")` must equal the candidate, or the draw failed. After 5 failed draws, nothing is made.
- **The message is built from the value read back**, never from the candidate. The test seeds a clash, then compares the message's username line with the database value, and I break it once (remove the read-back) and watch it fail.
- **What HR sees when it comes back empty:** the link still completes; the account is untouched; the box says (plain words, in `M-7`'s place) *"The Employee record is linked, but we could not make a login name for them just now. Nothing was changed on their sign-in. Press **Issue a new password** to try again. If it happens again, ask a System Manager."* No message, no credential in the response.
- **Cost of going round `doc.save`:** global search is not updated for this one field, and no `Version` row records the username change. The type change (a `doc.save`) still writes a `Version` row recording user type and roles. **INFERRED:** acceptable.

---

## 7. The unique random password, and handing it over exactly once

- **Format:** reuse `_new_credential()`. Three words from 96, plus two digits: 96³ × 100 = **88,473,600** possibilities (about 26 bits). Online guessing is limited by the nginx 5 a minute per address on `/api/method/login` (read in spec OPS-23; I did not re-read the nginx file), Frappe's per-account lockout (`allow_consecutive_login_attempts` = 10 on `test_site`, **PROVEN**; live tenants **NOT CHECKED**), and the 7-day life. **I recommend keeping it** (it is already read aloud and typed on phones by joiners). If Surbhi wants more entropy, four words costs a longer message line and nothing else.
- **Strength rule:** the site's password policy is skipped for a User save in a test run, and the `__Auth`-only route skips it too, so **I call `test_password_strength` directly** and redraw up to 5 times if the generated one fails. A test draws 50 passwords and checks the rule on each. Whether `_new_credential()` always passes the **live** tenants' minimum score: **NOT CHECKED** on any live tenant; it passed on `make_sign_in` at every tenant so far, which is **INFERRED** evidence only.
- **Where it lives:** in one local variable, then in `__Auth` as a salted hash (Frappe's own store). Never in `new_password` on a document.
- **Handed over once:** the whole message is built in the same request and returned in that one response with `Cache-Control: no-store`. **Not in** a log line, an Error Log row (wrapped: an unexpected error after the password exists is caught, the variable is deleted, and a fresh plain exception is raised so Frappe's error snapshot cannot carry the value), a `throw` or `msgprint` text (so `_server_messages` stays empty), a `Version` row (we never set a field that is versioned), a document field, a comment, an email (no `new_password` means `set_new_password` never runs, so no "password changed" mail), a URL (POST body only), the browser's page data (no setting involved), or an enqueued job we make.
- **The one job Frappe makes itself:** `create_contact`, once per User save (two saves in a link press). It carries the User document **without** a password because we never put one on it. **To be measured:** after one real promotion on the bench, read the Redis queue and search the payload.
- **The proof:** after a promotion and an "Issue", assert no Error Log row, no Email Queue row, no `Version` row and no field holds the value, and that it appears **once** in the response. A static test greps both modules for `logger(`, `log_error(`, `msgprint(`, `throw(` calls that touch the message variable. Break test: add a `log_error` with the message, watch it fail.

---

## 8. The 7-day expiry: judged at sign-in, no scheduled job

**Mechanism.** The clock is the existing `expires_on` on the submission, set to `now + 7 days` at every issue (link, "Issue a new password", "Sent to wrong number"). It already exists, is a Datetime, is labelled "Sign-in works until" in the doctype JSON, and the nightly expire job only reads rows in `Invited` and `Submitted` (`LIVE`, `joiner_housekeeping.py`, **PROVEN**), so it never touches a hired row. Only the doctype's help text ("When the joiner's access ends") needs a new sentence.

**Enforcement.** A new `on_login` hook runs after Frappe has checked the password and **before** the session is made (`frappe/auth.py` `post_login` runs `on_login`, then `make_session`, **PROVEN**). It:
1. reads `last_password_reset_date`; if set, return (settled staff pay one field read that the existing `home_page_for` already makes);
2. otherwise `frappe.db.get_value("Alvoraa Joiner Submission", {"user": A}, [...])` — `user` is **unique**, so indexed (**PROVEN**, doctype JSON);
3. if the row is "Made an employee" and `expires_on < now`: raise `AuthenticationError` with the sentence *"Your starting password has expired. Ask HR for a new one."*

This is narrow by construction: an account with no submission row (all the legacy staff logins) returns from step 2 untouched. It is only reached with a **correct** password, so it tells a guesser nothing (the oracle rule the sign-in page keeps, `alvoraa-login.html` comment).

**Why this and not a daily job.** The check costs one indexed read on a first sign-in. It is exact to the second and has nothing to run twice. A job is one more thing that can stall; this product has had a scheduler stall on a tenant (`grace-draft-slip-job-stalled`, a past incident noted in project memory, not re-read here). The form's amber "expired" line is computed from the same `expires_on` at load, so no job is needed for the display either.

**Two things it does not do, said plainly.**
- It does **not** end a session already open. `session_expiry` is `170:00` (7 days) on `test_site` (**PROVEN**, read), so on that bench a session started on day 6 runs to day 13. A session already open already knows the password, so an expiry cannot help against that person; the wrong-number button ends sessions when it matters. Live tenants' value **NOT CHECKED**.
- On the standard (non-joiner) sign-in page, **every refusal reads "Incorrect email or password"** (`refusalWords`, `alvoraa-login.html`: `if (!JOINER) return 'Incorrect email or password…'`). A worker whose password expired would retype it and risk the lockout. **Recommendation, needs her yes (it is not in the approved prototype):** one pattern match in `refusalWords` so this one sentence shows. It is shown only after a correct password, so it opens no oracle.

---

## 9. "Sent to wrong number": evidence first, then cancel, then one record

One endpoint, `sent_to_wrong_number(submission)`. Same doors as "Issue" (section 10). One transaction, in this order:

1. **Read the evidence first, before anything is changed.** Three sources: `User.last_login` (cleared at every issue, so a value means a sign-in **since the latest issue**), `User.last_password_reset_date`, and `Activity Log` rows (`user`, `operation = "Login"`, `status = "Success"`, `creation` since the latest issue). I verified the fields: `add_authentication_log` writes `user`, `status`, `subject`, `operation` (`activity_log.py:72-83`), and the success row is written by `login_feed` on `on_session_creation` (`feed.py`, **PROVEN**). "Since the latest issue" is `expires_on − 7 days`, so no audit-table read is needed.
2. **Why more than `last_login`.** Frappe's own code calls that update "best-effort" (`sessions.py:463`), so it can miss. The Activity Log is the cross-check. **Cost:** `Activity Log` has an index on `(reference_doctype, reference_name)` and `(timeline_doctype, timeline_name)` only; filtering by user scans it. The press is rare and capped at 30 an hour, but **I will measure it on a table the size of a tenant's**. Frappe also deletes Activity Log rows after 90 days by default; the 7-day horizon is inside that.
3. **If the evidence cannot be read** (any exception, or `expires_on` empty): finding variant 4, "we could not tell… treat it as if someone did, and report it". The code path that says "no sign-in found" is reachable **only** after the reads succeeded. A static test checks the sentence is referenced from one branch.
4. **Then, in one transaction:** new password (`update_password`), clear `last_password_reset_date` and `last_login`, `expires_on = now + 7 days`, **one** audit row `source = "Joiner login sent to wrong number"` with `reason` = the findings and the time the old password was cancelled (no credential), written **without** its own commit; then `clear_sessions` last; then clear both Redis caches. Username, type, roles and `Employee.user_id` are untouched.
5. **If any write fails:** rollback; the old password still works; no audit row; the response says "Nothing was changed… Do not wait for the button" (AC-113). The breach clock starts when HR found out, not when the button works.
6. **Why the record and the cancel are atomic.** A cancel with no record is a breach nobody can report; a record with no cancel says something false. Atomic is the cleaner failure.
7. **The screen order** (findings, what the company must do, the record notice, the short note, the new message) and the unfinished counsel question (V2-5 and the CERT-In clock) are as drawn in prototype v2. **The two sentences on V2-5 are not confirmed by counsel and gate the release, not the build.**
8. **Open fact (the spec marks it unverified):** that a sign-in writes an `Activity Log` success row **on these tenants** is **NOT CHECKED** on any tenant. `login_feed` is a standard hook (`frappe/hooks.py:97 on_session_creation`, **PROVEN** it is listed); a tenant could have it removed.

---

## 10. "Issue a new password" (routine) and the doors

Both buttons share one function `_issue(row, wrong_number: bool)`. The only differences: the wrong-number press reads evidence first and writes the breach record; the routine press writes a "message shown" row.

**Doors (SEC-3, OPS-16, OPS-17, OPS-25):** takes **the submission name and nothing else** (never a user id); `@frappe.whitelist(methods=["POST"])`; `_limited(HR_KEY, "user", limit=30)`; `_require_hr(..., HR_ROLES_WIDE)`; row read through `_the_submission(…)` so Company User Permissions apply (**write**, see 2.7); one refusal sentence for "not found" and "not yours"; refuse when `last_password_reset_date` is set (read from the database, never the Redis key); refuse for an erased row only if the account is not kept (2.4); refuse a pre-slice hired row (AC-61); row lock with `for_update`; `no-store`.

**Rate limit bucket.** `_limited` keys the counter on `frappe.form_dict.cmd` (`field_app_limits.py` `_keep_expiry`: `rl:{cmd}:{hash}:{window}`), so each endpoint has its own bucket (**INFERRED** from that key shape). A busy HR user cannot be starved of the wrong-number button by routine work. A test makes 30 calls to another endpoint and checks the 31st wrong-number call still works.

**Routine "Issue" while the cause of a "not ready" row remains:** a short box says nothing was changed (AC-40), no row written.

---

## 11. The forced-change lock for a promoted account

### 11.1 The four gaps, and where each is closed

| Gap | Closed by |
|---|---|
| 1. The lock returns early unless an Employee row names this login (`auth.py:~405`) | Step 2: `Employee.user_id = A` before the first sign-in |
| 2. Redis caches only a "yes" (`_has_chosen_own_password`, `:315-322`), for ever | Clear `alvoraa_password_chosen` for A at **every** issue (inside the transaction and again after the commit) |
| 3. `last_password_reset_date` set from the joiner stage | Cleared in step 5, at every issue |
| 4. The joiner role pins the new employee to the joining form (`lock_to_the_joining_page`) | The type change in step 3 drops the role; the `User.on_update` hook (`forget_whether_they_are_a_joiner`) clears the joiner cache; I also `hdel` it by name |

**Proven over real HTTP**, never by calling the function (the 29 Oct incident): sign in with the starting password, `GET /hrms-employee` redirects to `/update-password`, an `/api/method/...` call returns 403, Back stays refused, `update_password` works, then the portal and the API open. And a twin test with `Employee.user_id` cleared must **not** redirect, so the test cannot pass for the wrong reason.

### 11.2 The narrow fail-closed (US-23) — what I will build, and what it does not do

Split the existing `try` into two. Stage 1 (who is asking, path allow-list, the cache and database reads) **still fails open**. Stage 2 starts the moment the code **knows** the person has an Employee row and no date, and from there on any error **refuses** (302 for a page, 403 for `/api/`). I will pin both: a forced error in stage 2 is refused; a forced error in stage 1 for an ordinary employee passes (the existing `test_it_fails_open` stays green).

**What Surbhi is accepting, in plain words:** this blocks only newly promoted people if the refusal code itself has a bug. It does **not** protect against the lookup erroring, because that is the part that must keep failing open or one bad release locks out the whole workforce. Section 2.5 says why the benefit is small. The other protections carry the weight.

### 11.3 US-19: the global reset setting

A `doc_events["System Settings"]["validate"]` hook: if `force_user_to_reset_password` is going from empty/0 to a number above 0, refuse with a plain sentence. I read the condition from the database the way Frappe itself does (`system_settings.py:148-152`: `frappe.db.get_single_value(...)`), so the two cannot disagree. Frappe's stamp is `UPDATE tabUser SET last_password_reset_date = today WHERE last_password_reset_date is null` (`system_settings.py:233-241`, **PROVEN**). **The lock stops an accident. A patch or a direct database write can still go round it.** I say that in the how-to, not here as a promise. Release check: read the value on every tenant (AC-105). On `test_site` it is empty (**PROVEN**).

---

## 12. What happens when the username switch is OFF

`frappe.get_system_settings("allow_login_using_user_name")` is read at step 0 (**read-only; this slice never writes it**, a static test greps both modules and the diff for `set_value`, `set_single_value`, `set_default` on it; `bench migrate` writes nothing to it, OPS-21 — **INFERRED**, I did not run a migrate).

| Outcome | What happens |
|---|---|
| Switch off | The Employee is linked, status becomes "Made an employee", photo and documents copy as today. **No login is changed.** The joiner account stays as it was (not closed: the flag from step 8). No audit row, no message, no credential. HR is told in words (M-2): signing in with a username is switched off for this company, ask a System Manager to turn it on, then press **Issue a new password** on the joiner form. |
| A System Manager switches it on later | "Issue a new password" runs the **same function** (step 0 onwards) and makes the login. |
| Switch on for an existing tenant | **Warning, from the brief, proven:** Frappe auto-sets a username on every new user from the first name (`user.py` `validate_username`: `frappe.scrub(self.first_name)`); 176 of 181 users on `test_site` already carry one. So turning the switch on lets existing staff sign in by a short name immediately, with no backfill. That is a per-tenant human decision (OPS-20), not part of this build. Slice 182 (ALV-712) owns the backfill. |

The "joiner account kept, not closed" state is the one new state this slice creates for a login that was never made. It is refused at sign-in by the existing terminal-status fail-closed rule (`JOINER_TERMINAL` includes "Made an employee", `auth.py:32`), and the retention guard in 2.1 does **not** protect it (it has no Employee link), so it is deleted by the nightly job as today. **Cost:** a joiner credential stays enabled for up to the document clock (30 to 60 days), or until the first night if the joiner uploaded nothing. I accept that: it is the same credential the joiner already holds, and the lock refuses it.

---

## 13. Files I would change, with the caller counts

| File | Change | Callers grepped (production, tests excluded) |
|---|---|---|
| `alvoraa_joiner_submission.py` | `_delete_the_sign_in`: early return for an Employee's login. `_close_the_sign_in`: skip when the flag is set. `onload`: the state. | `_delete_the_sign_in`: 1 caller. `_close_the_sign_in`: 1 (`on_update`). |
| `joiner_to_employee.py` | `details_for_a_new_employee`: one more key. `link_the_employee`: call `promote`, return the message or the reason. | `link_the_employee`: **1** JS caller; 26 call sites in 4 test files. `details_for_a_new_employee`: **1** JS caller, 16 test calls. |
| `joiner_invite.py` | `_write_joiner_row(source, submission)`: add `reason=None, commit=True`. Nothing else. | `_write_joiner_row`: **2** production callers (`:868`, `:918`), both keep the old behaviour by default. |
| **NEW** `joiner_login.py` | `promote`, `_issue`, the two endpoints, message builder, the sign-in expiry check, the System Settings refusal | New code; no existing caller |
| `auth.py` | `lock_until_password_chosen`: split the `try` (narrow fail-closed). No new bypass. | The hook is registered once (`hooks.py:38-42`). |
| `hooks.py` | One `on_login` entry, one `doc_events["System Settings"]` entry | **Hot file.** I add two lines and read the file again just before commit. |
| `alvoraa_photo_access_log.json` | Three new `source` options: "Joiner login handed over", "Joiner login message shown", "Joiner login sent to wrong number" | **Hot file (DocType JSON).** Needs `bench migrate` (asked for later). |
| `alvoraa_joiner_submission.js` | Prefilled link dialog; the state box and two buttons; the message box; the wrong-number confirm and result; the Employee form line. As drawn in prototype v2. | — |
| `alvoraa-login.html` | One pattern in `refusalWords` for the expiry sentence (only if she says yes) | — |
| Tests | New `test_joiner_login_181.py`; edits to the ceiling dict (one new row), the 082 "no date" test (narrowed to one key) and any existing test that expects the joiner account to be closed after a link. | — |

Files I do **not** touch: `hrms`, `erpnext`, `frappe`, `alvoraa_goals`, `alvox_compensation` (not present in this checkout: **NOT CHECKED beyond a failed path**). I grepped `alvoraa_goals`, `hrms/hrms` for the joiner function names: only `joiner_public.py` mentions `link_the_employee`, in a comment (line 701).

---

## 14. Cross-module, personas, HRMS domains

**Cross-module reach.**
- `alvoraa_portal`: nearly all of it (above).
- `hrms`: no code change. Behaviour only: Employee Self Service user type (`hrms/setup.py:606-660`), `validate_employee_role` on the User hook (`hrms/hooks.py:209`).
- `erpnext`: no code change. `Employee.on_update` runs `update_user`, `update_user_permissions`, `update_user_status` when `user_id` is set (**PROVEN**, `employee.py:172-179`). The global `frappe.clear_cache()` at the top of that `on_update` is a cost: the same one HR's own Save of the Employee already pays.
- `alvoraa_goals`: not touched.

**Personas.**
- **CXO** (all companies): no new right. Sees nothing new. A CXO who is also an Employee is unaffected: the guard in 2.1 keeps their login.
- **HR Manager / HR User:** the three actions. Scoped to their companies by the existing User Permission on the row. HR User is in `HR_ROLES_WIDE` (default; OQ-7 is hers).
- **Employee (the joiner):** meets one page, then the portal. Sees only their own record (own-record User Permission, created by Frappe at step 2, **PROVEN** `employee.py:197-210`, plus ours at first sign-in).
- **Worker on a phone:** the message, then Frappe's English password page (named follow-up, OQ-5).

**HRMS domains.** Org structure and the employee record: reached. Attendance: joining date today creates no past days, so it cannot trigger the Absent backfill (spec 0.4). Leave and payroll: they read the Employee, not the User; the one thing to pin is that a leaver's login is disabled (AC-20). Appraisals, goals, compensation, learning: not reached.

---

## 15. The seven non-functional dimensions, and the compliance lens

| Dimension | Verdict | Why |
|---|---|---|
| **Performance** | **Degrades slightly, bounded** | A link press adds: one Employee save (with Frappe's global cache clear), two User saves, one `set_value`, one password hash, one audit insert, a session clear. **Estimate: 400 to 900 ms; the budget is 500 ms p95. NOT MEASURED.** I measure it once on the bench (AC-101); if it is over, I report it as a named exception, not hide it. One extra indexed read at first sign-in. Volume: one press per hire, tens a month. No new index; no N+1; nothing loops over a table. |
| **Security** | **Improves, with two things said plainly** | Unique password per person; 7-day expiry; deletion guard; locked reset setting; evidence-first breach button; the single bypass argued in one place. Said plainly: the narrow fail-closed closes little (2.5), and an already-open session outlives the expiry (section 8). |
| **Reliability** | **Neutral to better** | One transaction; the order is fixed by tests; every failure has a defined end state (table in section 5). No external call. No retry loop beyond 5 draws. |
| **Scalability** | **Neutral** | No per-headcount work, no job, no growing table (audit rows grow by 1 to 2 per hire, kept for ever by Surbhi's 19 Nov decision). The Activity Log scan is a rare, capped press. |
| **Maintainability** | **Neutral** | One new module, one function used by three callers, one existing function given two small changes. Cost: the spec's S5 state ("kept joiner account") is one extra state to understand. |
| **Data integrity** | **Improves** | The audit row and the change are atomic; read-backs on the two silent-failure fields (`username`, `Employee.user_id`); the cache clear is stated at each issue. One accepted limit: the file bytes copied on disk are not rolled back (existing OPS-46). |
| **Compliance / privacy** | **Neutral to improves** | No new personal data: the name is already on User; the username is weakly identifying (accepted by her); Frappe's `update_user` copies name, birth date, gender onto the User row for every linked employee (read, existing behaviour, not widened). The message holds the first name and the login only. No credential in any log, version or job we create. |

**Compliance mechanisms (named, not promised):** Minimisation: message holds four values and a first name (PRIV-3). Access rights: server-side roles and company scope on every path; no hidden-button control. Auditability: one row per handover, view and wrong-number press, who and when, never a credential. Retention: the guard in 2.1 and the shell kept by the existing job. Breach readiness: the wrong-number record is the answer to "which messages went to which wrong number, and when", queryable by `source`. The affected-record query for a credential sent to the wrong number runs in seconds on the three source values. **Time integrity and AI duties: not engaged** (no AI in this slice). Counsel's third question (V2-5, CERT-In) is not answered; it gates the release.

---

## 16. SEC, PRIV and OPS items: how each is met

| Item | How it is met |
|---|---|
| SEC-1 (no password in the repository) | **Dissolved by D-B.** No shared value exists. `check_no_demo_passwords.py` extended to scan the new module and this folder (AC-36) |
| SEC-2 (one bypass, HR's rights) | Only `User` type save carries the flag; all else in HR's session. Ceiling row for the new file; the `joiner_invite.py` ceiling stays 5; `auth.py` stays 1. One end-to-end test **as HR Manager, not Administrator** |
| SEC-3 (doors) | Section 10 |
| SEC-4 (username read-back) | Section 6 |
| SEC-5 (switch is a human act) | Section 12; static test; the migrate is checked to leave it alone |
| SEC-6 (the lock catches this account) | Section 11 |
| SEC-7 (credential reaches the response and nothing else) | Section 7 |
| SEC-8 (audit row, state line) | Three `source` values; all four states stay; the state is computed at load, not stored |
| PRIV-1 (username is a name on a global field) | Accepted by Surbhi; a note in the how-to |
| PRIV-2 (message built, shown, forgotten) | Never stored, no GET, no cache |
| PRIV-3 (minimisation) | Message content unchanged from the approved template, plus the two counsel lines |
| PRIV-4 (a credential that leaves the product) | The wrong-number button and the record |
| PRIV-5 (retention) | Section 2.1; `Alvoraa Photo Access Log` rows kept (her 19 Nov decision) |
| OPS-20 / 21 (switch per tenant; migrate leaves it) | Section 12 |
| OPS-22 (a username write cannot fail silently) | Section 6 |
| OPS-23 (login rate limiting) | **Unchanged:** nginx untouched. Not testable on the bench; I do not claim it |
| OPS-24 (suffix) | Six digits kept |
| OPS-25 (Issue endpoint limited and checked) | Section 10 |
| OPS-26 (nothing in logs) | Section 7 |
| OPS-27 (the silent off switch) | The System Settings refusal, plus a by-hand read per tenant at each release |
| OPS-28 (undo is by hand) | The handover row's `reason` holds the old type and roles; the how-to carries the runbook, run once on the bench |
| OPS-29 (audit row per view) | Section 9 and 10 write one each |
| OPS-30 (switch off) | Section 12 |
| OPS-31 (capital letters on the phone) | **NOT CHECKED**: whether the login page lower-cases the typed username. Frappe's match was `utf8mb4_unicode_ci` (case-insensitive) on `test_site`; live tenants **NOT CHECKED**. A test signs in with a capital first letter |
| OPS-32 (cost) | No worker, queue, container, dependency or nginx change |

---

## 17. The tests, and the ones I will break on purpose

(Names are the proposal; commit before each break.)

| Test | Break it by | It must fail because |
|---|---|---|
| `test_the_nightly_erase_keeps_a_promoted_login` and `..._purge_keeps_...` | Remove the Employee-link guard | The account is deleted |
| The same, with a forced delete failure | Remove the guard from the fallback path | The name becomes "Erased" and the roles go |
| `test_old_closed_hired_accounts_are_still_erased` | Use the "holds joiner role" guard instead | The old closed account survives |
| `test_roles_come_back` | Swap steps 2 and 3 | Roles are empty |
| `test_username_read_back` | Delete the read-back | The message names a username that is not stored |
| `test_failed_promotion_rolls_back` | Raise after step 3, then after step 9 | Everything is as before: Employee, type, roles, password, status, audit |
| `test_audit_row_is_atomic` | Use `_write_joiner_row` with commit on | The failed press leaves a row |
| `test_wrong_number_reads_before_cancelling` | Cancel first | The evidence says "never signed in" |
| `test_unreadable_evidence_never_says_nobody` | Let the read raise | The wrong sentence appears |
| `test_expired_password_refused_at_sign_in` (real HTTP) | Remove the hook | The sign-in succeeds |
| `test_legacy_staff_sign_in_unaffected` | — | A staff login with no submission row signs in |
| `test_lock_over_http` + the `user_id` twin | Clear a cache entry | The redirect is missing |
| `test_the_reset_setting_is_refused` | Remove the hook | The users get stamped |
| `test_password_never_in_a_log_or_row` | Add a `log_error` | The value is found |
| `test_only_the_strength_rule_is_called_directly` | Remove the explicit call | A weak password passes |
| Employee not Active, `user_id` silently reset by permlevel, and username switch off | — | Each gives the right words and leaves the account alone |
| Ceiling test | Add a bypass in `auth.py` | It fails |
| The 082 "no date" test | Return `date_of_birth` | It fails (narrowed, never deleted) |

Existing tests that call `link_the_employee` (4 files) and any that expect the joiner account to be **closed after a link** must be run first. I have not read all 26 call sites; I read two of the files' assertions.

---

## 18. The parallel-work check

- **Other developers in these files, today:** none found. I checked **uncommitted** tracked changes to `joiner_invite.py`, `auth.py`, `joiner_housekeeping.py`, `joiner_to_employee.py`, the submission folder and both `hooks.py` paths across all 132 worktrees: empty (**PROVEN** for those paths). The work board (`.claude/work-in-progress.md`) has a stale ALV-318 row for the same files dated 5 Nov, which is already on `dev`. **NOT CHECKED:** unpushed commits on other branches.
- **Hot files:** `hooks.py` (two lines), `alvoraa_photo_access_log.json` (one Select list), `alvoraa_joiner_submission.js`. I will re-read each after a fetch immediately before editing.
- **Slice 182 (ALV-712, shorter logins and backfill)** is documentation only so far. When it runs it will write usernames on existing users (email local part). Our generator's unique-key redraw handles a clash with it. They should not be built in the same release without Surbhi's order.
- **Plan:** new worktree and branch from fresh `origin/dev`; commit order: (1) the deletion guard and its tests; (2) the audit option and the no-commit parameter; (3) the spike result; (4) promotion; (5) the two buttons; (6) the lock and settings hook; (7) the form and the message. Rebase before each push. Nothing is pushed without her word.

---

## 19. What I need from Surbhi (the approvals)

| # | Decision | My recommendation |
|---|---|---|
| **A1** | Approve this strategy | — |
| **A2** | The user type: build the spec's **Employee Self Service** after a spike, and if any first-paint call fails come back with option B (Employee + Employee Self Service roles, the same shape as every staff login) | Yes to the spike first |
| **A3** | Keep `row.user` on an erased shell for a kept account, and take the first name from the Employee (2.4). Changes AC-60 | Yes |
| **A4** | "Issue a new password" and "Sent to wrong number" need **write** on the row, not read (2.7) | Yes |
| **A5** | One sentence on the standard sign-in page for an expired password (8). Not in the approved prototype | Yes, small |
| **A6** | Accept that the narrow fail-closed closes little (2.5, 11.2) | Accept; the other controls carry the weight |
| **A7** | Fixed 7 days (a constant), not read from `alvoraa_joiner_link_days` (OQ-14) | Fixed 7 |
| **A8** | Keep the three-words-plus-two-digits password (about 88 million) | Keep |
| **A9** | The switch-off case keeps the joiner account open until the retention job (12) rather than closing it as today | Accept |

**Still open and gating the RELEASE, not the build** (unchanged from the spec): counsel's third question (V2-5 and CERT-In, **not yet sent**); Surbhi reads the Hindi (V2-6); the per-tenant checks and switch-on (OQ-12, OQ-13).

**The prototype is built as drawn.** The only differences I would make need her yes: A3 (invisible on screen), A4 (invisible), A5 (one login-page sentence).

---

## 20. Subtract pass — what I removed from my own plan

- A **daily expiry job** (the spec's D-C). Replaced by a check at sign-in. One fewer scheduled task and one fewer way to stall.
- A **new endpoint for the state line.** Replaced by the controller's `onload`.
- A **re-read of the audit table** to find "when was the latest issue". Replaced by `expires_on − 7 days`.
- A **marker field** for "which account was promoted". It is derived: `Employee[row.employee].user_id == row.user`.
- A **second code path for the wrong-number press.** It is the "Issue" function with two extras.
- The **spec's "holds the joiner role" guard** for the retention fix. Replaced by the one-line Employee test, which is also the only one that leaves the old closed accounts to be deleted.
- An **extra expiry check inside the before-request lock** for open sessions. Not worth its cost (section 8).
- A **second place to write the 7 days** (a settings key). One constant.
- A **new module for the audit write.** I reuse `_write_joiner_row` with one extra parameter.
- A **retry loop for the Employee save.** One read-back, then words.

**What I did not remove, and why:** the spike (it is the kill criterion), the two read-backs (they catch silent failures Frappe will not report), and the order-of-steps tests.

---

## 21. Proven, inferred, not checked

**PROVEN (read or ran, this session):** the retention chain (2.1) and its callers; `end_the_sign_in` deletes the joiner role; `delete_session` commits; `_write_joiner_row` commits; the link helpers do not commit; Frappe commits a POST and rolls back on error; `update_password` (utils) writes only `__Auth`; username blanking on a clash; role reset on user type change; `Employee.update_user_status`, `update_user`, `update_user_permissions` behaviour; `on_login` runs before `make_session`; the System Settings stamp; `expires_on` is a Datetime labelled "Sign-in works until" and is excluded from the nightly expiry job; `user` is unique; the ceiling values 5, 1 and 0; the three source values do not exist yet; test_site: the user type exists with `is_standard 0`, both roles have `desk_access` 1, `session_expiry` 170:00, lockout 10, the username switch and the reset setting are empty/0.

**INFERRED:** the queue-job exposure (2.6); the 7 doctypes' effect on an ESS-only user; desk reach of an ESS user; per-endpoint rate-limit buckets; the 400 to 900 ms estimate; `bench migrate` not touching the username switch; the Activity Log scan cost.

**NOT CHECKED:** any live tenant (password policy, lockout, session expiry, reset setting, user type, collation); whether `db.set_value` raises `UniqueValidationError`; whether `_new_credential()` always passes a live tenant's minimum score; what an ESS user sees on the desk; how often a joiner uploads no documents; whether the login page lower-cases input; all 26 `link_the_employee` test call sites; unpushed commits on other branches; whether `alvox_compensation` exists anywhere (it does not in this checkout).
