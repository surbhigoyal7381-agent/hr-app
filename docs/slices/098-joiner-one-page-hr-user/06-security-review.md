---
slice: 098-joiner-one-page-hr-user
artifact: 06-security-review
scope: WAVE A ONLY
author: hrms-security-privacy-engineer
date: 2026-12-06
risk tier: 1 (a permission widening; a login can be created; identity documents)
read: worktree `/Users/mac/hr-app/.claude/worktrees/098-joiner-one-page-hr-user`, branch
  `slice/098-joiner-one-page-hr-user`, HEAD `12e5f2cb`, diff `b15b81d2..HEAD`. The slice's
  earlier documents (00, 01, 01a, 01b, 01c, 02, 07) were read in the shared checkout
  `/Users/mac/hr-app/docs/slices/098-joiner-one-page-hr-user/`.
could not run: the three slice containers are stopped. **Nothing in this review was
  executed against a bench.** Every verdict below is "verified in code" (file and line) or
  "verified by reading the test", never "verified by running it". The four static CI checks
  that need no bench were run and are reported in §2.
conflict of interest: **I wrote `01c`, so I am marking my own requirements.** I did not
  write the brief, the design, the spec or any code. Where a requirement of mine turned out
  to rest on a wrong premise, I say so (SEC-12 below). A second pair of eyes on SEC-12 and
  on finding F1 would be worth having.
---

# 098 wave A - security and privacy verification

## 0. Verdict

**No Blocker. Wave A is safe to ship on the security and privacy side, with two P2 items
to fix or accept in writing first.**

The widening does what Surbhi asked and nothing more. The thing I was most afraid of when I
wrote `01c` - that widening `HR_ROLES` would hand Export and Purge to every HR User - did
not happen. `HR_ROLES` is untouched at `joiner_invite.py:78`, the three widened endpoints
carry a second tuple, and export and purge still take the narrow one. I traced all four
`_require_hr` call sites and the one role check in `joiner_housekeeping.py`. The split
holds.

**Bad news, in order.**

1. **P2 · F1 - the ALV-590 guard covers one of the two paths that destroy an account, and
   the docstring claims both.** `end_the_sign_in` now refuses an account that is not a
   joiner's (`joiner_invite.py:690-698`). But `erase()` closes accounts through a different
   helper, `_delete_the_sign_in`
   (`alvoraa_portal/doctype/alvoraa_joiner_submission/alvoraa_joiner_submission.py:284-315`),
   which has **no** joiner-role check and calls
   `frappe.delete_doc("User", ..., force=True, ignore_permissions=True,
   delete_permanently=True)`. The 90-day backstop `_erase_the_untouched`
   (`joiner_housekeeping.py:173-186`) selects on `creation` alone, **whatever the status
   is**, so it reaches a live row. The test file's own docstring
   (`test_joiner_end_sign_in_alv590.py:13-15`) says a row "aimed some other way (a database
   write, a row from before the fix) cannot close a staff account". That sentence is too
   strong: such a row's named account is **permanently deleted** by the backstop. Not
   exploitable by an HR User today, because `user` is at permlevel 2 - the field level, not
   the guard, is what actually closes the hole for HR roles.
2. **P2 · F2 - rollback order matters, and nothing written down says so.** `ALV-590`'s
   `reverse()` puts `user` back to permlevel 0
   (`patches/v1_0/joiner_sign_in_field_level_alv590.py:60-61`). 098's `reverse()` leaves
   HR User read-only. Run ALV-590's reverse **alone**, while wave A's HR User write is
   still live, and a plain HR User can aim `user` at any account again - and then F1's
   unguarded erase path applies. **Rule for the release runbook: never reverse ALV-590
   without reversing 098 in the same step, and in that order.**

Everything else is met, partial with a named gap, or deliberately deferred to wave B.

**ALV-588 (HR User holds `export` on `Employee`) is recorded in §6, not fixed and not
blocking, by Surbhi's decision of 6 December 2026.** It is bigger than anything in this
slice and it is live today.

---

## 1. Requirement by requirement

Marking: **met** · **partial** (met, with a named gap) · **not met** · **wave B** (out of
wave A by the engineer's agreed two-wave line, `00-impact-analysis.md` §8.1).

| # | Verdict | Mechanism I read, and where | Test that proves it |
|---|---|---|---|
| **SEC-1** role split, and a refusal logged as the real endpoint | **met** | `HR_ROLES` unchanged at `joiner_invite.py:78`; `HR_ROLES_WIDE` at `:83`; `_require_hr(endpoint, roles=HR_ROLES)` at `:156`; the four call sites are `make_sign_in` `:523` (wide), `cancel_invite` `:648` (wide), `export_submission` `:795` (narrow, default), `purge_submission` `:924` (narrow, default); `joiner_counts` reads `HR_ROLES_WIDE` at `joiner_housekeeping.py:374-376`. The refusal passes `f"{ENDPOINT}.{endpoint}"` at `:166`, so a refused export is recorded as `joiner_invite.export_submission` and no longer as `make_sign_in` | `test_joiner_098_roles.py:63-103`: HR User gets make/count/cancel, is refused export and purge with the endpoint name asserted, and a plain Employee is refused all five. **Gap:** the refusal is asserted at the **call** (`mock.patch(... log_refusal)`, `:83`), not by reading a log file - so "it is logged" is proven only as far as the call. Per ALV-391 nothing here should rest on `security.log`, and nothing does |
| **SEC-2** exactly read + write + create for HR User | **met** | Shipped JSON, read with `python3 -I`: the HR User level-0 row is `{read, write, create}` and holds no `export`, `report`, `delete`, `import`, `share`, `if_owner`, and `permlevel` 0. System Manager keeps `delete`, `report`, `export`. The 079 patch's narrowing of `report`/`export` is not undone | `test_joiner_098_roles.py:107-115` reads the **live meta** (what Frappe enforces) and asserts the ten flags in `NEVER_FOR_HR_USER` are false. `test_joiner_079.py:753-762` still asserts HR Manager and HR User hold neither `report` nor `export`; the only edit narrows it to level-0 rows (correct - the new level-2 rows would have overwritten the role dict) |
| **SEC-3** one idempotent patch, custom rows only | **met** | `patches/v1_0/joiner_hr_user_and_legal_hold_098.py`. Returns early when `Custom DocPerm` does not exist (`:49-50`) and when the DocType has no custom row (`:51-52`) - so a first custom row is never created, which would have hidden every shipped row. Inserts or repairs **one** HR User level-0 row and puts a hand-made `export` back to 0 (`:55-69`); adds level-1 rows for HR Manager and System Manager only (`:71-79`); merges a `DefaultValue` trace, never overwrites it (`:66`, `:81`); `frappe.clear_cache(doctype=...)` at `:83`. It never touches another role's row. **Deviation from my own 01c, and it is sound:** `execute()` writes only `Custom DocPerm`; the `DocPerm` table comes from the JSON at `bench migrate` | `test_joiner_098_roles.py:197-260`: no custom rows → nothing inserted; custom rows → exactly three and a second run adds none; a hand-made `export: 1` comes out 0 and is restored by the reverse; the trace is merged not overwritten |
| **SEC-4** HR User sees no export or purge control | **met** | `alvoraa_joiner_submission.js:104-114`: `may_export_or_erase` is `has_role("HR Manager") \|\| has_role("System Manager")`, and both buttons are inside it, so the "Their rights" group is not created at all for an HR User. The server check is still the control (SEC-1) | Not browser-tested (the engineer says so). The server half - the one that matters - is `test_joiner_098_roles.py:72-89`. **Gap:** no DOM assertion. Low: the client is honesty, not security |
| **SEC-5** `legal_hold` is not an HR User flag | **met** | `legal_hold` is at `permlevel 1` in the JSON; level-1 rows (read + write) exist for System Manager and HR Manager and for **no** other role. Frappe silently resets a field the caller cannot write at its level, so the stored value is the oracle - and that is what the test reads | `test_joiner_098_roles.py:117-142`: an HR User's `legal_hold = 1` comes back 0 **and** the same save's ordinary edit survives (so the test cannot pass by the save failing); an HR Manager's succeeds. **Note, not a defect:** HR User has no level-1 **read** row either, so an HR User cannot see whether a record is on hold. Fail-closed, and it differs from one line of `03-implementation-notes.md` ("wave A adds HR User read"), which the built code does not do. The later table in the same file is correct |
| **SEC-6** hard stop; `bringing` stops being an answer | **wave B** | Untouched on purpose: `submit_invite` still accepts `bringing`, and `what_is_still_needed` still treats a promise as an answer (`joiner_public.py:536-551`). The three refusals that offer "bring the rest on your first day" are still at `:663-665` and `:739`, and they are still **true**, because the old page still offers that button. Wave A removes no escape, so it strands nobody | n/a. Today's behaviour, not a regression (`00-impact-analysis.md` §8.1 point 4) |
| **SEC-7** exact file identity, never a substring | **met** | `joiner_public.py:238-258`. `_is_the_file_for` is `re.fullmatch(re.escape(f"joiner-{submission}-{type_name}") + r"(?:[0-9a-f]{6})?\.(?:jpg\|png\|pdf)")`, with `len > 40` refused outright; `_sent_types` now takes the submission name (`:265-287`, both callers updated at `:328` and `:539`) and drops any type `_is_ambiguous` flags. The stored name no longer truncates to 40 (`:701`) because the type is length-checked at `:620-626` instead, so name and matcher cannot disagree. The upload refuses an over-long or ambiguous type with the employer's contact line - fail closed on something about a person | `test_joiner_098_files.py:100-198`: "PAN" is not satisfied by "PAN card"; Frappe's hex tail still counts; over-40 refused with no file made; type-plus-six-hex refused; a type literally called "photo" and the reserved photograph never satisfy each other |
| **SEC-8** a replace deletes the old file, bytes included; a failed replace keeps the earlier one | **met** | `joiner_public.py:629-712`. Row locked first (`get_value(..., for_update=True)` at `:629`), the files this upload replaces are excluded from both caps (`:635-648`), the **new** file is inserted and only then the old rows are deleted with the same call the retention clock uses (`frappe.delete_doc("File", ..., force=True, ignore_permissions=True, delete_permanently=True)`, `:707-709`). A file HR attached by hand in Desk matches no stem, so it is never touched | `test_joiner_098_files.py:201-278`, and this is the strongest test set in the slice: the old bytes are checked **on disk**, byte-identical content shared by two types survives for the other one, and a forced failure of the delete leaves the old row, the old bytes, and - asserted by listing the directory - **no new bytes orphaned on disk** |
| **SEC-9** format checks at Send only | **wave B** | No format check added. The three properties I required be kept are intact: the allow-list is still the closed key set (`joiner_public.py:383-406`), `_keep` still saves without `ignore_validate` (`:379`), and no `options` was set on the four `Data` columns (JSON read) | `test_joiner_098_files.py:320-340` pins the label set; the `options` pin is wave B's (AC-65) |
| **SEC-10** no new public surface; ALV-343 stays fixed | **met** | No new endpoint anywhere in the diff. `joiner_public.py` still has exactly four whitelists, all `methods=["POST"]`, none `allow_guest`, and none takes a row-selecting argument. `joining.html` gained only copy and two label strings - no new call, no `sendBeacon` | `test_joiner_098_pins.py:62-80`: zero `sendBeacon`, zero browser storage words, exactly one `fetch(` (inside `post()`), four whitelists all POST, and no `name`/`submission`/`row`/`doctype` parameter on any of the four. The over-HTTP CSRF test from ALV-343 still exists (`tests/test_joining_csrf_343.py`) and is untouched by this diff |
| **SEC-11** no joiner value in a log, an error, a notification or a prompt | **partial** | Read every new output in the diff. The new Access Log row carries the submission name, the HR user and the time, and nothing else (`joiner_invite.py:882-889`). `upload_invite_file`'s line still logs row, **type** and byte count, never the bytes (`:713-716`). The photo-copy failure logs the row and the employee, never the picture (`joiner_to_employee.py:268-270`). The new refusals name **labels**, never values. No model anywhere in the diff | The pre-existing captured-handler tests (`test_joiner_079.py:168-193`, `:775-790`) prove the password and the number reach no line. **Gap: the marker-through-a-whole-flow test (AC-130) and the static over-the-diff test (AC-131) were not written.** This is the one requirement where the proof is my reading plus an older test, not a new test |
| **SEC-12** the cap is capacity, not security | **partial, and one clause of mine was wrong** | **Correction to my own 01c, first:** I wrote that the 429 refusal "keeps going through `refuse(...)`, so it lands in the `security` log". It does not, and it never did. `field_app_limits._limited` imports a **different** `refuse` - `alvoraa_portal.field_app_errors.refuse` (`field_app_limits.py:25`, `:87-89`), which raises through `frappe.throw` and writes no security line (`field_app_errors.py:124-150`). I asserted that without checking which `refuse` it was. Item 4 of SEC-12 was unmeetable as written and is **withdrawn**. Items met: the numbers are single constants in the decorator (`joiner_public.py:367` = 120, `:589` = 40), no new setting, no per-tenant override | `test_joiner_078.py:1195-1205` pins the whole limit table with the new numbers, so a change needs a visible diff. Items 2 and 3 (the page must not retry into a lock-out; one save in flight) are **wave B** page work. The 121st call over real HTTP has not been run (engineer says so) |
| **PRIV-1** nothing new collected | **met** | `COLUMN_FOR_TICK` is nine, unchanged in count by this slice; `_LABELS` gained three **labels** (`joiner_public.py:575-578`); the file cap is a count; no new field, no new endpoint, no browser copy | `test_joiner_098_pins.py:29-41` (nine ticks, the three Employee fields still `Data`, still permlevel 0, still in `SELF_EDITABLE`), `:62-69` (nothing stored in the browser). **The opposite failure, which I said I would look for at review: I looked. The diff builds no cache, no new export, no new public route and no new log of values.** The one new copy of personal data is the staff photograph, which Surbhi approved (D-8) - see below |
| **PRIV-2** 12 files, 20 MB, recomputed after a replace | **met** | `MAX_FILES_PER_JOINER = 12` with the honest reason in the comment (`joiner_public.py:96-99`); `MAX_BYTES_PER_JOINER` unchanged at 20 MB (`:100`); `used` is summed from `kept` - the **surviving** rows - at `:648`, so a retake near the ceiling is accepted and the ceiling cannot drift down | `test_joiner_098_files.py:281-317`: twelve accepted, the thirteenth refused, a retake at twelve still accepted; a retake near the byte ceiling accepted while a new type is refused; both numbers pinned. The count refusal now carries the employer's contact line (`:643-647`) instead of "bring the rest on your first day" |
| **PRIV-3** a durable record of who minted a login | **met** | `_record_joiner_event("Joiner sign-in made", doc.name)` at `joiner_invite.py:617`, **after** the commit, through `_write_joiner_row` (`:869-890`) into `Alvoraa Photo Access Log`, with the failure **swallowed** like the purge (`:894-912`) so bookkeeping can never block an invite. The new `source` option is in the Access Log JSON. No role can write or delete that table - its only permission rows are read/report/export for System Manager and HR Manager (JSON read). Rung 2 beat rung 5: no new DocType, exactly as I asked | `test_joiner_098_roles.py:145-169`: exactly one row, naming the HR User, with neither the password nor the candidate's name in it; and a failed row does not stop the sign-in. **Gap:** nothing asserts the row **survives** `erase()`. I verified by reading that `erase` deletes Files, the `User` row and the `Version` rows and never touches the Access Log (`alvoraa_joiner_submission.py:198-230`), so it does survive - but that is my reading, not a test, and I asked for the test |
| **PRIV-4** retention untouched | **met** | Both defaults unchanged in `settings.py` (180 and 45) and pinned. The `keeps` sentence on `joining.html` is untouched. The copied staff photograph is a **new** retention answer, and it is the right one: a separate `File` owned by the Employee, so the joiner's own file still dies at 45 days and the staff picture lives with the employment record | `test_joiner_098_pins.py:82-84` pins 180 and 45. `test_joiner_098_photo.py:127-143` proves the staff picture outlives the joiner's file **and keeps its own bytes**. The two ranges are not re-proved (engineer says so). **DTC's stored value is still unchecked and must not be changed here** |
| **PRIV-5** the Aadhaar warning is a warning | **wave B** | Nothing in wave A touches it. **No sentence anywhere in this diff calls anything masking.** The honest sentences in `01c` §9 still apply unchanged | n/a |
| **PRIV-6** no dead end | **partial, by wave line** | Wave A's two new refusals (over-long type, ambiguous type) and the 12-file cap all end with `_contact_line()` - the **employer's** phone or email, never ours, built from `hr_contact()` and empty when the tenant set neither (`joiner_public.py:725-731`). The other two refusals keep "bring the rest on your first day", which is still true on the old page | No test on the contact line's four cases (wave B, AC-90) |
| **PRIV-7** the second emergency contact | **met** | Two label strings and the three `_LABELS` entries. No permlevel moved, no field added, no reader widened | `test_joiner_098_pins.py:29-41` pins the three fields' type, permlevel 0 and `SELF_EDITABLE` membership; `test_joiner_098_files.py:320-340` holds the page's `LABELS` and the server's `_LABELS` equal, and proves a missing second contact is now refused **by its label** instead of by its fieldname |

**Count: 12 SEC and 7 PRIV. Met 13 · partial 4 · wave B 2 (SEC-6, PRIV-5; SEC-9 also) ·
not met 0.** (SEC-9 and PRIV-6 are counted once each, as "wave B" and "partial".)

---

## 2. Findings against the code

Each one is *this actor, in this state, calling this path, sees or does this*. Anything I
could not write that way is in §7.

### F1 · P2 · Major - the account-destroying path that the ALV-590 guard does not cover

**Actor:** anyone who can write `Alvoraa Joiner Submission.user` - today a System Manager
(permlevel 2) or a direct database write. **Not** an HR User or HR Manager while the
permlevel stands.

**Path.** Aim `user` at a staff account. Do nothing else. Ninety days after the row was
created, `joiner_housekeeping._erase_the_untouched` (`joiner_housekeeping.py:173-186`)
selects on `creation` alone, **whatever the status is**, and calls `erase()`, which calls
`_delete_the_sign_in`
(`alvoraa_portal/doctype/alvoraa_joiner_submission/alvoraa_joiner_submission.py:284-315`):

```python
frappe.delete_doc("User", name, force=True, ignore_permissions=True,
                  delete_permanently=True)
```

**No joiner-role check anywhere on that path.** The named account is permanently deleted,
and `delete_permanently=True` means no `Deleted Document` copy either.

**Why the guard does not help.** The guard is in `end_the_sign_in`
(`joiner_invite.py:690-698`), which is reached only from `_close_the_sign_in` on a status
change into `TERMINAL` (`alvoraa_joiner_submission.py:112-118`). The backstop erase changes
no status.

**What is actually wrong, as a claim.** `test_joiner_end_sign_in_alv590.py:13-15` says a row
"aimed some other way (a database write, a row from before the fix) cannot close a staff
account". The guard stops it being **closed**; it does not stop it being **deleted**. That
sentence should be narrowed whatever is decided about the code.

**Severity.** Not exploitable by the role this slice widens, so it is not a release
blocker. It is the reason the permlevel - not the guard - is load-bearing, which makes F2
worse.

**Smallest fix if she wants it (my recommendation: yes, in wave B).** The same two-line
`Has Role` check inside `_delete_the_sign_in`, and on failure **leave the account alone,
log, and return `"not a joiner"`** - never throw, because an erasure must not be blocked by
its own safety check. Four lines, one test. Do not put it in wave A: wave A is finished and
tested, and this is not reachable by the widened role.

### F2 · P2 · Major - the rollback order is load-bearing and is written nowhere

**Actor:** us, during a rollback.

**Path.** `joiner_sign_in_field_level_alv590.reverse()` sets `user` back to permlevel 0
(`patches/v1_0/joiner_sign_in_field_level_alv590.py:58-61`) and deletes the level-2 rows
from both tables. `joiner_hr_user_and_legal_hold_098.reverse()` makes HR User read-only
again. Run the first **without** the second, while wave A's code is live, and a plain HR
User can again aim `user` at any account by a plain `doc.save()` - and F1's unguarded erase
path then deletes it ninety days later.

**Why it is easy to get wrong.** Permission rows live in the database, so an image rollback
does not undo them; the reverses are run by hand. The engineer's notes say "a rollback does
not undo permission rows" but do not say **in which order** the two reverses must run.

**Fix.** One line in the release plan: *reverse 098 first, then ALV-590, or neither.* No
code.

**Two more facts for the same runbook, both verified by reading:**

- 098's `reverse()` is **deliberately partial**: `legal_hold` stays at permlevel 1 with its
  level-1 rows, because putting it back to level 0 would let a lower role flip a hold the
  old code still honours. That is the right call and it is documented at
  `joiner_hr_user_and_legal_hold_098.py:23-29`.
- 098's `reverse()` writes `DocPerm` directly (`:101-102`) while the shipped JSON still says
  `write: 1` for HR User. So the reverse is **not durable across a future release that
  changes that JSON**: the next content change re-imports `write: 1`. P3, for the runbook.

### F3 · P3 · Minor - an orphaned private File row can be left on the Employee

**Actor:** HR, linking a joiner. **Path.** `_copy_the_photograph`
(`joiner_to_employee.py:233-270`) stores the File first and then writes `Employee.image`.
A failure in between is caught by the bare `except Exception` and reported as
`could_not_copy`, leaving a private `File` attached to the Employee that nothing points at
and no clock deletes. **Labelled by the engineer as an accepted simplification** (no
savepoint, because Frappe advises against one around file writes), and I agree with the
trade: a photograph must not block a hire. The exposure is one face photo, visible to
whoever can read that Employee's attachments. Worth one sentence in the release note so it
is not a surprise if it ever appears.

### F4 · P4 · Minor - an HR User cannot see a legal hold

`legal_hold` at permlevel 1 with no HR User row means an HR User cannot read the flag, only
fail to set it. Fail-closed and fine; I note it because one line of
`03-implementation-notes.md` says HR User gets read and the code does not. Correct the note,
not the code.

### Static CI checks I ran (no bench needed)

| Check | Result |
|---|---|
| `python3 -I scripts/check_app_integrity.py` | **OK**, 1101 checks, "all consistent" |
| `python3 -I scripts/check_no_demo_passwords.py` | **OK**, 41 files scanned, nothing found |
| `python3 -I scripts/check_scope_traps.py` | **FAIL - and it is my interpreter, not this slice.** The single reported item is `hrms/.../employee_ctc_break_up.py: cannot be parsed`, a PEP 701 nested-quote f-string that Python 3.9.6 (my shell) cannot read. That file is **not** in `b15b81d2..HEAD`. CI's own Python parses it. **Dismissed, not a finding** |
| `bash scripts/check_guest_rows.sh` | **Not run** - it needs a site name and therefore a bench |

**There is no `ignore_permissions` counter gate and no PII-in-logs scanner in
`.github/workflows/ci.yml`** (grepped). Two of the four gates I own still do not exist. Not
a wave A finding; a standing one, and it is why the diff's five new production
`ignore_permissions` uses had to be read by hand. I read all five: one is the replace's
`delete_doc` on the joiner's own File, which copies the retention clock's own call
(`joiner_public.py:707-709`); four are `Custom DocPerm` inserts and deletes inside the two
patches, which run as Administrator. All justified.

---

## 3. The changed assertion in `test_joiner_to_employee_082.py` (`8f64cade`)

**My judgement: the rewrite correctly follows the approved widening and does not weaken the
slice's security proof. Committing it alone was the right call.**

- The old test said an HR User may prefill but may **not** link. That assertion became false
  the moment HR User gained `write` on the submission, which is precisely what Surbhi asked
  for. **A test that asserts the opposite of an approved requirement must change**; the
  alternative - keeping it green by not granting the write - is not shipping the slice.
- The new test keeps a real negative: `self.staff` (a plain employee) is refused on **both**
  `details_for_a_new_employee` and `link_the_employee`. So the endpoint is still proven
  closed to a non-HR login, which is the boundary that still exists.
- **The mechanism behind the new positive is the framework, not a role list.**
  `link_the_employee` resolves the row through `_the_submission(submission, "write")`, which
  calls `frappe.has_permission(..., throw=True)` and then `doc.check_permission(ptype)` with
  the document, so a User Permission still narrows the caller
  (`joiner_to_employee.py:56-80`); and it then calls `person.check_permission("write")` on
  the **Employee** (`:194`). That second check is what stops a branch-scoped HR login
  claiming somebody else's record, and it is separately proven by
  `test_joiner_098_photo.py:172-190`, which refuses an HR Manager tied to one branch linking
  an employee in another - and asserts **no file was written** before the refusal. That test
  is a stronger guard than the assertion that was removed.
- **One thing the diff lost and nothing replaced:** there is no longer any test asserting
  that an HR **role** alone is insufficient for some joiner action - the HR User row now
  passes every joiner-to-employee door. That is the decision, not a defect, and SEC-1's
  table carries the two doors that stayed shut.

**I checked the "nothing else was weakened" claim myself**, by reading every `-` and `+`
line of `git diff b15b81d2..HEAD` on the five files named. **It is true.** Exactly three
edits exist across them:

1. `test_joiner_078.py:1195-1205` - the limits table, 40→120 and 20→40. A raised ceiling,
   i.e. a loosening, and it is Surbhi's number (AC-116). The table is still pinned, so the
   next change is still visible.
2. `test_joiner_079.py:753-762` - the dictionary comprehension now filters to level-0 rows.
   **The `assertFalse` calls on `report` and `export` for HR Manager and HR User are
   untouched**, and the filter is necessary: without it, the new level-2 rows for the same
   roles would overwrite the dict and the test would silently assert the wrong row. A
   narrowing of scope, not of the assertion.
3. The 082 rewrite above.

`test_joiner_words_305.py` and `test_portal_security_010.py` have **no diff at all** - they
do not appear in `git diff --stat b15b81d2..HEAD`, which lists 21 files.

---

## 4. The `read_only` / permlevel design

Both Frappe facts behind it are right, and the design answers them in the right order:
a guard where the damage happens, plus a field level so the dangerous write cannot be aimed
in the first place.

| What I was asked | Answer |
|---|---|
| Can the guard be bypassed? | **Not on the path it sits on.** `refuse()` ends in `frappe.throw` (`hrms/alvoraa_hr_core/access.py:96-98`), so the `try:` block below it is unreachable - the account is never touched. The guard reads the database (`Has Role`), not the submission, so no field value can talk it round; and it uses the `JOINER_ROLE` constant rather than `_role()`, which would throw on a site with no such role. `test_joiner_end_sign_in_alv590.py:102-123` aims the row with `frappe.db.set_value` - bypassing the permlevel entirely - and proves the guard alone saves the account, with `clear_sessions` asserted un-called. **But it is one of two paths: see F1.** |
| Do `status`, `cancel_reason` and `employee` stay at level 0? | **Yes**, and it is the right rule. Only `user` (2) and `legal_hold` (1) carry a level; every other field is 0 (JSON read). Our own code saves `status` and `employee` through `doc.save()`, and Frappe **silently resets** a field the caller cannot write at its level - so protecting them would have broken cancel and link with no error at all. The engineer proved exactly that by putting `status` at level 2 and watching cancel do nothing (`'Invited' != 'Cancelled'`). This is the ALV-590 lesson applied correctly: never permlevel a field your own code saves |
| Does the patch only write `Custom DocPerm` where custom rows already exist? | **Yes.** Both patches return early twice - no `Custom DocPerm` DocType, or no custom row for this DocType (`joiner_sign_in_field_level_alv590.py:33-36`; `joiner_hr_user_and_legal_hold_098.py:49-52`). Proven both ways by `test_joiner_098_roles.py:197-215` |
| Does the reverse undo everything? | **No, and deliberately not.** ALV-590's reverse undoes everything it did, including the field level (`:52-63`). 098's reverse is **smaller by design**: HR User back to read-only, `legal_hold` left at level 1 with its rows. Documented at `:23-29`, tested at `test_joiner_098_roles.py:229-250` including that an HR Manager can still set a hold afterwards. The two things to carry into the runbook are in **F2** |
| Does a permission patch survive an image rollback? | **Yes for `Custom DocPerm` and for the `DefaultValue` traces** - those rows are database state. `DocPerm` is different: it is re-imported from the shipped JSON whenever the migration hash changes, which is why 098's reverse is not durable across a later JSON change (F2's third bullet), and why `00-impact-analysis.md` §14 is right that a landing must be proven by reading the **live meta**, never the `modified` stamp |

---

## 5. The joiner's photograph becoming the staff picture

**Verdict: the privacy shape is right.** This is the one genuinely new flow of personal data
in wave A, and it was approved by Surbhi on 6 December 2026 (D-8).

- **The notice.** `joining.html:233` now reads: *"This becomes your staff photo - the
  picture colleagues see next to your name in the portal once you join. It is not used for
  anything else, and nobody checks your face against it. You can skip it and add one
  later."* It is on the photo screen, **before** the camera opens, it states the purpose, it
  says what it is not used for, and it says it is optional. That is the right sentence in the
  right place for a purpose-limitation notice, and it is the agreed one.
- **The copy is private.** `employee_photo._store` sets `is_private: 1`
  (`employee_photo.py:231-245`), attached to the Employee. So the audience widens from "HR
  who can read the joiner row" to "whoever can read that Employee's picture" - which is the
  point of a staff photo, and it is the agreed widening.
- **Permission order is correct.** `person.check_permission("write")` runs at
  `joiner_to_employee.py:194`, **before** `_copy_the_photograph` at `:211`. Proven by
  `test_joiner_098_photo.py:172-190` with a branch-scoped HR Manager: refused, and **no
  File written**.
- **Retention is answered.** Separate `File`, separate bytes, so the joiner's own file still
  dies at 45 days and the picture survives (`test_joiner_098_photo.py:127-143` checks the
  bytes on disk).
- **It never overwrites** an existing picture, and a failure never stops the hire
  (`:153-170`).
- **The orphan case** is F3: accepted, worth one line in the release note.
- `ignore_permissions` appears **only** inside `employee_photo._store`, never on the
  Employee, and `joiner_to_employee.py` still contains no `ignore_permissions` at all -
  pinned by `test_joiner_098_pins.py:86-91`. **082's guard
  `test_the_source_holds_no_bypass` was not widened and did not need to be.**

---

## 6. ALV-588 - what an HR User can export today, plainly

**This is live on production now, it is not created by wave A, and Surbhi deferred it to its
own slice on 6 December 2026. Nothing below blocks wave A.**

**What it is.** ERPNext ships the `HR User` role with `export: 1` on `Employee` at
permlevel 0, and nothing in our apps takes it away. I re-checked our side this session:
`employee_field_rights.py:174-179` removes `share` and `export` from **`Employee Self
Service` only** (`ESS_ROLE`, defined at `:124`). A repository-wide read of that module found
no other `export` handling. **Honest labelling:** the ERPNext default itself was verified in
`01c` by reading ERPNext's shipped `employee.json` inside the throwaway container
`alv097a-bench`; **I could not re-verify it this session**, because ERPNext is not checked
out in this worktree and the containers are stopped. Our half - that we never remove it from
HR User - is verified in code today.

**What it means in practice.** A plain HR User at DTC, in Desk, can list `Employee` and
press Export, and get a file containing every employee's personal details at permlevel 0 -
which includes **both** emergency contacts, i.e. the names and phone numbers of third parties
who are not our customer's employees and have never heard of us (`SELF_EDITABLE`, so level 0,
`employee_field_rights.py:77-85`). The only record left is Frappe's own `Access Log` row, with
no masked flag. Pay, bank and statutory fields are **not** in that file at DTC, because DTC's
18 hand-made Property Setters put them at permlevel 1 (the coordinator's measurement of
30 November 2026, cited as theirs, not mine).

**What it does not affect.** A **candidate's** pre-hire record. Wave A keeps
`export_submission` on HR Manager and System Manager, and that is now proven by a test.

**The one sentence that must not be written** in any questionnaire answer while ALV-588 is
open: *"An HR User cannot export personal data."* The true sentence is: *"An HR User cannot
export a candidate's pre-hire record."*

**Risk of shipping wave A before ALV-588 is fixed - my read.** Low **additional** risk, for
one reason: wave A gives HR User no new read of personal data at all. HR User already held
`read` on the joiner submission and on `Employee`. What wave A adds is **write**, **create**,
**mint a login**, **cancel** and **link**. So the export exposure is exactly as large the day
after wave A ships as the day before. What does change is the population: if a tenant gives
HR User to more people because this slice makes the role useful, the ALV-588 exposure travels
with them. **That is the one sentence I would want her to weigh**, and it is an argument for
ALV-588 soon, not for holding wave A.

**On the pin test.** `test_joiner_098_roles.py:262-282` snapshots `DocPerm`, `Custom DocPerm`
and the `permlevel` Property Setters for `Employee`, before and after `execute()` **and**
`reverse()`, and asserts they are byte-identical. It does **not** assert that HR User holds
`export`. **That is the right line to draw**, for the reason the engineer gives: a test that
asserts a defect is intended makes the defect harder to remove, and the assertion belongs in
ALV-588's own slice - where it should assert `export` is **gone**. One limitation worth
naming: the snapshot proves *this patch* changes no Employee permission; it would not catch an
Employee change made by the DocType JSON or by `employee_field_rights.apply()` at migrate.
I checked the diff for that directly - wave A touches only the two `alvoraa_portal` DocType
JSONs and no `Employee` field or permission anywhere - so the gap is theoretical here.

---

## 7. Worries - not findings

Written separately because I cannot state any of them as *this actor, calling this path, sees
this data*.

1. **AC-29 is open.** Nobody has checked whether a plain HR User can **save** the prefilled
   `Employee` at DTC, with DTC's own 18 hand-made Property Setters in place. The engineer
   says no test assumes it. **I am not guessing.** If the answer turns out to be "no", wave A
   still delivers invite, cancel, count and link, but the headline job - one HR person doing
   the whole joiner flow - stops at the Employee save. **This is a question for the dev copy,
   not for production.**
2. **Which role DTC's HR staff actually hold** is still unknown, so the need for the widening
   itself is still unproven. Unchanged from `01c`.
3. **`security.log` is 0 bytes everywhere, production included (ALV-391).** Nothing in this
   review rests on it. `access.py:30-67` does raise the `security` logger's level, so new
   refusals should write - but "should" is not evidence, and I could not read a file.
4. **`export_submission` is still GET-reachable and unrated** (`joiner_invite.py:780`, no
   `methods`, no `@_limited`), and it writes an Access Log row - a state change on a GET.
   Unchanged by this slice, still a Minor for a separate look.
5. **Nobody reads any production log**, so "we would find out" for this feature still rests
   on a customer telling us.

---

## 8. Compliance verification

| Obligation | Wave A state | How I checked |
|---|---|---|
| **Counsel, 31 Oct 2026** - *"log every export"* | **Held, narrowly.** Export still refuses if its audit row cannot be written (`joiner_invite.py:795-800`), and the row is now joined by a sign-in row. The honest sentence remains Surbhi's own: *"each export **through the product** writes an immutable row…"* - never "every export is logged", because ALV-383 (a System Manager's Desk export) is still open and accepted | Read the code; read the Access Log permission rows (no write, no delete for any role) |
| **Counsel, 31 Oct 2026** - Aadhaar masked to 8 digits | **Still not met, and wave A claims nothing.** No sentence in this diff uses the word mask of an uploaded image. ALV-215 | Grepped the diff |
| **Counsel, 31 Oct 2026** - two retention clocks | **Unchanged**: 180 and 45, pinned by test. DTC's stored value still unchecked and untouched | `test_joiner_098_pins.py:82-84` |
| **DPDP 2023 - purpose limitation and notice** (baseline §2, verified 24 Aug 2026, phase dates re-checked 23 Nov 2026) | The one new purpose - the photograph as a staff picture - carries an on-screen notice before collection, is optional, and is stated in plain words (`joining.html:233`) | Read the page |
| **DPDP - storage limitation** | The new copy has a defined life (the employment record) and the joiner's own file keeps its 45-day clock | `test_joiner_098_photo.py:127-143` |
| **CERT-In, 28 Apr 2022** - 6-hour report, 180-day log retention | **Unchanged, and still the weak point.** The baseline row was stale (104 days) when I wrote `01c`; I re-checked the window and the logging duty on 6 Dec 2026 against reputable secondary sources and found no amendment. **I have not read the CERT-In primary page and I am not a lawyer.** C-4 stands: counsel to confirm, then the baseline date moves | Unchanged from `01c` |
| **Feature map B3 / B4 / C1 / C3** | Unchanged; every Status cell in `compliance-feature-map.md` is still `?`. Wave A does not change that, and the two missing CI gates (§2) are part of why | Read the file |

---

## 9. What I could not verify, and what I would need

| Could not check | Why | What would settle it |
|---|---|---|
| **Any test actually passing** | The three slice containers are stopped. Every "proves it" above is me reading the test's assertions and judging whether they *can* fail | One run of the five modules on the engineer's own stack, or CI |
| The three failing-first re-runs, the patch demo and the 92-test 079 run | Reported in `03-implementation-notes.md` as fresh. I did not reproduce them. **Their quality is good evidence of good practice** - the break-testing found three tests that could not fail and fixed them - but it is the engineer's evidence, not mine | Same |
| ERPNext's shipped `export: 1` for HR User on `Employee` | No `erpnext/` in this worktree; containers stopped | `grep export erpnext/.../employee.json` in any bench |
| **AC-29** - can a plain HR User save the prefilled Employee at DTC | Needs a dev copy of DTC's tenant. I will not probe production | The engineer, on a dev copy, signed in as a real HR User |
| DTC's stored joiner retention values, and whether any DTC row holds a `bring_on_day_one` promise | Same | Same |
| Whether `security.log` has written anything since the ALV-391 fix | I may not read production | DevOps, on their next look |
| The Desk buttons and the confirmation text in a browser | No bench | A browser pass before release |

---

## 10. Residual risk

| # | Risk | Level | Owner | Date | Status |
|---|---|---|---|---|---|
| **R1** | **Closed.** Creating a joiner login now leaves a durable row in a table no role can edit or delete (PRIV-3) | - | - | 6 Dec 2026 | **closed by wave A** |
| **R2** | **An HR User can export every employee's personal details and both emergency contacts** from `Employee` (ALV-588). Live today, not created here. Wave A adds no new read, but may put the role on more people | **P2** | Surbhi | 6 Dec 2026 | **open, deferred to its own slice by her decision** |
| **R9** | **The 90-day backstop erase can permanently delete any account named on a submission** (F1). Needs permlevel-2 write or a database write to set up | **P2** | Surbhi · fix proposed for wave B | 6 Dec 2026 | **open** |
| **R10** | **Reversing ALV-590 without reversing 098 re-opens the aim-the-field hole** (F2). A runbook line, not code | **P2** | Surbhi / DevOps | 6 Dec 2026 | **open** |
| **R11** | An orphaned private `File` can be left on an Employee if the photo copy dies mid-way (F3) | **P3** | engineer, accepted simplification | 6 Dec 2026 | **accepted** |
| **R3** | **Aadhaar is not masked on the uploaded image**, and the warning cannot detect a differently-named type | **P2 · ⚠ COMPLIANCE** | Surbhi, option A chosen 6 Dec 2026; counsel question outstanding | 6 Dec 2026 | **accepted by her, gap recorded; wave B** |
| **R4** | Joiner audit rows are kept for ever, against counsel's 18 Sep 2026 position. Wave A **adds a row type** to that table | **P3** | Surbhi | **19 Nov 2026** | **accepted, named, dated. Not re-opened** |
| **R5** | The Desk export gap (ALV-383) | **P3** | Surbhi | **19 Nov 2026** | **accepted, ticketed** |
| **R6** | DTC's stored document-retention value may still be 30 days | **P3** | Surbhi | 6 Dec 2026 | **open, out of scope here** |
| **R7** | Nobody reads any production log | **P3** | Surbhi / DevOps | 6 Dec 2026 | **open** |
| **R8** | Which role DTC's HR staff hold is unknown, so the need for the widening is unproven | **P2** | Surbhi | 6 Dec 2026 | **open** - a brief question, not a control |
| **R12** | **AC-29 unchecked**: whether a plain HR User can save the prefilled Employee at DTC | **P2** | Surbhi / engineer on a dev copy | 6 Dec 2026 | **open** |
| **R13** | Two of the four CI gates I own do not exist (`ignore_permissions` counter, PII-in-logs scanner), so new bypasses are caught only by human reading | **P3** | me | 6 Dec 2026 | **open, standing** |

**Debt left behind, labelled:**

- **Intentional trade-off:** `legal_hold` stays at level 1 through 098's reverse; the photo
  copy swallows its own failures so a hire is never blocked; the sign-in audit row is
  swallowed for the same reason.
- **Temporary debt:** SEC-11's marker test and PRIV-3's survives-erasure test (both removed
  by writing one test each); the 429-over-HTTP check.
- **Acceptable simplification:** F3's orphan File row; the two refusals that still say
  "first day", which are still true until wave B.
- **Dangerous debt - escalate now:** none in wave A's own code. **F1 and F2 are the two
  items I want her to see before the push**, and neither is in a table quietly: F1 is an
  unguarded permanent deletion on a second path, and F2 is a rollback that can re-open the
  hole it was meant to close.

---

## 11. Subtract pass

What I cut from this review before sending:

- A separate finding about orphaned **bytes on disk** after a failed replace. I went looking
  for it and `test_joiner_098_files.py:227-251` already asserts the directory listing is
  unchanged. Deleted - the test is better than my worry.
- A finding that the patch does not write `DocPerm`. It does not need to: the JSON carries
  that table, the content changed so the migration hash changes, and §14 of the impact
  analysis already corrects the `modified`-stamp mistake. Folded into SEC-3 as a sound
  deviation.
- A finding that the SEC-1 static test only pins the tuples and not the call sites. The
  runtime table would catch the regression anyway. Reduced to one clause inside SEC-1.
- A requirement that the Desk buttons be DOM-tested. The server refuses; the client is
  honesty. One clause in SEC-4.
- A proposal to add the joiner-role check to `_delete_the_sign_in` **in wave A**. Wave A is
  finished and the path is not reachable by the widened role. It is F1, for wave B.
- My own SEC-12 item 4. **Withdrawn, because it was wrong** - the limiter uses a different
  `refuse`. Said plainly in the table rather than quietly dropped.

**Nothing was softened for the release date.**

---
---

# 098 wave B - security and privacy verification (the joiner's one-page form)

```
author: hrms-security-privacy-engineer
date: 2026-12-08
risk tier: 1 (a hard stop on identity documents; personal data on a page a temporary
  joiner sign-in uses; server refusals on that sign-in's endpoints)
read: worktree /Users/mac/hr-app/.claude/worktrees/098b-joiner-page, branch
  slice/098b-joiner-page, HEAD c6b5231b, diff `git diff origin/dev...HEAD` (16 files).
  Also read: 00b, 02 (Surbhi's decisions of 7 Dec at the end), 03, 04 (both rounds), 07 OPS-24.
Frappe source read: inside container alv095-bench, Frappe 16.35.0 (012667b). [ASSUMPTION]
  this is the version CI and the slice stack use; I did not compare pins.
ran: `node scripts/run_dom_tests.js` on the host (result in §B7). No bench, no Python
  test, no browser, nothing on dev or production. Python results below are the test
  engineer's (04), not mine, and are labelled so.
conflict of interest: I wrote 01c. I am marking my own requirements again. No SEC/PRIV
  item was re-worded to fit the build.
labels: PROVEN (read the line, or ran it) · INFERRED (from what I read) · NOT CHECKED.
```

## B0. Verdict

**No Blocker. Wave B is safe to ship on the security and privacy side.** Two Minor
findings (P3) and two P4 notes. None needs to hold the release; each needs an owner.

**Bad news, first:**

1. **The hard stop makes Aadhaar compulsory wherever a tenant ticks it "Must send".**
   That is the design, it was Surbhi's decision (brief §4, 6 Dec 2026; warning wording
   Q11 closed 7 Dec 2026), and it is still in tension with counsel's 31 Oct 2026 words
   *"Aadhaar. Must be voluntary, alternative IDs must be accepted."* The settings warning
   informs HR. It does not give the joiner a choice and it is **not a control**. This
   residual risk needs her name on it again at release, because wave B is the change that
   makes it real (before wave B, "I will bring it" was an escape).
2. **The page tells a rate-limited joiner the wrong wait** (F-B1). The server never sends
   the number the page reads, so the page always says "wait 1 minute". Not a security
   hole; a false sentence to the person the data is about.
3. **Wave A's F1 is still open** (PROVEN: `alvoraa_joiner_submission.py:284-315`,
   `_delete_the_sign_in` has no joiner-role check; this diff does not touch the file). Wave
   A's review marked it "for wave B"; 00b did not take it. Not reachable by an HR User
   (permlevel 2 on `user`). It needs a ticket and an owner, not this slice.

## B1. Requirement by requirement (the items 00b §5 gives wave B)

| Item | Verdict | Mechanism in the diff (PROVEN unless marked) | Test that proves it |
|---|---|---|---|
| **SEC-6** hard stop; `bringing` is not an answer | **Met** | `submit_invite(values=None)` - the parameter is gone (`joiner_public.py:529`), the `bring_on_day_one` write is gone. `what_is_still_needed` counts a file only (`:599-604`). `open_invite`'s `documents_done` counts `sent` only (`:350`). `promised` survives in `open_invite` (`:326`, `:333`) only for the legacy thank-you line - history, not a decision. **Old page across the deploy:** Frappe's `get_newargs` keeps only parameters in `inspect.signature(fn)` (`frappe/__init__.py:1151-1183`, 16.35.0), and `inspect.signature` follows `functools.wraps` through `_limited` to `(values=None)`. So a posted `bringing` is dropped, not a `TypeError`. | `test_joiner_098b.py`: `test_an_old_pages_bringing_is_refused_cleanly_and_never_stored` (**real HTTP**, asserts 417, names the document, no `TypeError`, row still `Invited`, column empty); `..._optional_document_changes_nothing`; `test_an_old_promise_on_a_row_counts_for_nothing` (the fixture row with a promise exists - the slice-028 lesson is met, and its comment says why the assertion on the named document was needed); `test_a_required_document_with_no_file_refuses_and_with_a_file_sends`; `test_ac82_..._real_upload_endpoint...`. 04 reports 23/23 OK on a fresh site (**the tester's run, not mine**). |
| **SEC-9** format checks at Send only; no `options`; no `ignore_validate` | **Met** | `_wrong_looking` is called only inside `submit_invite` (`:551`). `save_draft` unchanged. `ignore_validate`: **0** hits in `joiner_public.py` (grep). The checks are pure regex on a value already capped at 500 chars by `_write_the_allow_list` - no SQL, no new key. Digits are ASCII `[0-9]`, not `\d` (Devanagari digits do not pass). | `test_the_four_data_fields_carry_no_options` (reads the DocType JSON); `test_a_draft_stores_a_wrong_value_and_send_refuses_it_by_label` (draft keeps `98100`, Send refuses, row stays `Invited`). The shared fixture is checked against `_looks_right` row by row. **Gap (P4):** 01c test (a) asked for *every* refused row to be draft-saved; the Python test drafts one value. The property is structural (draft path has no check at all), so one is enough to show it, but not what 01c asked. |
| **SEC-10** no new surface; ALV-343 stays fixed | **Partial** | No new endpoint, no `allow_guest`, no new argument (diff). One `fetch(` in the page, inside `post()`, which always sends `X-Frappe-CSRF-Token` (`joining.html:427-429`). `sendBeacon`, `localStorage`, `sessionStorage`, `indexedDB`, `serviceWorker`: **0** code hits (two `localStorage` hits are comments, lines 13 and 22). | `test_joiner_098_pins.py:65-75` pins beacon=0, storage=0, `fetch(`=1, no `allow_guest`. `test_joining_csrf_343` (5 OK per 04) proves the page carries the real token and a token-less session gets one. **Not met: 01c test (c)** - an over-HTTP POST with **no** CSRF header that asserts a refusal. Still missing (pre-existing since ALV-343; F-B2). |
| **SEC-11** no joiner value in a log, error, notification or prompt | **Met** | Refusals name **labels** (`_label_for`), never values (`:551-565`). No new `logger` or `log_error` call in the diff. `help_line()` carries the **employer's** phone/email from `hr_contact()` (`joiner_invite.py:210-236`), no person's name. No model anywhere. | `test_sec11_ac130_...` types a marker in all nine ticks, drafts, is refused at Send, and asserts the marker is in no `alvoraa` log record, no new Error Log row and no refusal text. 04 shows it **failing for the right reason** when `_looks_right` was made to log the value. |
| **SEC-12** the cap is capacity; page stops on 429; one save in flight | **Partial** | No limit number changed in wave B (decorators at `:303` 40, `:370` 120, `:528` 10, `:646` 40). One save in flight with one follow-up (`doSave`, `joining.html:727-752`). A 429 sets `blocked` and schedules no retry. Item 4 stays withdrawn (wave A §1). **But** the wait is read from `body.retry_after_s` (`:440`) and the server does not put it there - F-B1. | Page test `joiner_page_098b_test.js:196-201`, `:388-400`: one call, no 5/15/30 s timer, dead Try again. **The stub supplies `retry_after_s: 1800` at the top of the body, a shape the server does not send** - the test proves the handler, not the real response. |
| **PRIV-1** nothing new collected | **Met** | Allow-list unchanged; no browser storage (above). | `test_the_allow_list_is_the_nine_ticks_and_the_name` pins the key set. |
| **PRIV-5** Aadhaar warning is a warning, not a control | **Met, as a warning** | `isAadhaarName` = `/aa?dhaa?r|uidai/i` in `portal.js`; warning text on the card and in the dialog; **no server code** checks Aadhaar (the only server change in settings is label text, `settings.py:206, 400-401`). Save is not blocked. Wording claims no control and does not say "mask". | `portal_settings_dialog_310_test.js` §12: five spellings warn; "Radar" does not; **"ID proof" does not - the documented gap is pinned**; Save still sends the setting with Aadhaar on Must send (AC-120). **Limits, unchanged from 01c:** a type named "ID proof", "UID", "Govt ID" or "आधार" gets no warning; the product does **not** mask the uploaded image (ALV-215). Test (b) "Save never blocked" is proven client-side; server-side it is INFERRED from the absence of any server check. |
| **PRIV-6** no dead end | **Met** (one untested support) | Every refusal that used to say "bring it" now ends with `help_line()` (`:684`, `:702`, `:721`, `:776`, `_bad_type`, `_too_big`). A refused Send that names a required document appends it (`:563-564`). The bar shows `D.help_line` while a Needed document is outstanding, and under a failed Needed upload (`joining.html:678-679`, `:816`). `open_invite` refuses to render without a contact (`:315-322`), so the "neither" sentence never reaches a live page. | `test_help_line_in_four_cases`; `test_the_upload_refusals_end_with_the_help_line_and_never_say_bring`; `test_ac87_the_name_over_forty_characters...`; page tests for the contact line (04 re-test, D1 closed). **Untested:** the browser shrink (OPS-25) that keeps a big camera photo under 5 MB - jsdom has no canvas; it is human case H2. The phone/email route still exists, so it is not a dead end. |
| **OPS-24** stored file name never shown | **Met** | After an upload the line uses the joiner's own `file.name` (`joining.html:805`); after a reload, the document's name (`:508`). The stored `joiner-...` name is never written to the DOM. | `joiner_page_098b_test.js:490-494`: server replies `joiner-a1b2c3.pdf`, page HTML does not contain it; 04 shows the break (show the stored name) failing 2 assertions. P4: the upload response still carries `file_name` to the browser (`joiner_public.py:783-784`); harmless (the joiner's own row), but nothing reads it. |

## B2. The specific checks I was asked for

| Check | Result |
|---|---|
| **XSS through the joiner's own file name in "Sent: {name}"** | **Not exploitable. PROVEN in code.** After an upload the name goes in through `.textContent` (`joining.html:806`). On a redraw it goes through `esc()` (`:404-408`, escapes `& < > "`) into **element content**, not an attribute (`:605`), so the unescaped `'` does not matter. Even if it did, it is the joiner's own file name shown only to the same joiner (self only). **No test feeds markup as a file name** - P4 note. |
| **CSRF** | **Unchanged and holding, with the known gap.** One `fetch`, always with the header (PROVEN). Frappe skips the check when the session has no token (`frappe/auth.py:87`, PROVEN in 16.35.0); `joining.py` gives every session a token on render (ALV-343, tested). A joiner session that never rendered the page would carry no token; the backstop then is the `sid` cookie's `SameSite=Lax` (`frappe/auth.py:403`, read) - INFERRED that a modern browser will not send it on a cross-site POST. No over-HTTP refusal test exists (F-B2). |
| **403 handling** | **Fail-closed. PROVEN in code and page tests.** `err.refused = status === 403` (`:438`). Open → "gone" panel (`:518-521`); save → `ended()`, no retry timer (`:737`); Send → `ended()` (`:915`); upload → `ended()` (`:811`). 04 re-test closed D4 and added the upload-403 test after finding it hollow. |
| **429 handling** | **No retry storm. PROVEN.** A save 429 schedules no retry; uploads and Send never auto-retry. **The wait shown is wrong** (F-B1). |
| **What personal data reaches the page** | Only the caller's own row through `_mine()` (unchanged), the HR-authored document names, and the employer's contact. Wave B adds `help_line` (employer contact only) and stops returning `bringing`. No other person's data. PROVEN by reading `open_invite` and `submit_invite`. |
| **What personal data reaches the logs** | **Nothing new.** The diff adds no log call. Refusal text carries labels and the employer's contact. PROVEN by diff; the marker test is the behavioural proof. Whether the `alvoraa` logger writes anywhere at all is NOT CHECKED here (the 01c-era note says it does not). |
| **Can an old page's `bringing` still satisfy a mandatory document?** | **No. PROVEN** twice: the server never reads it (parameter removed; `get_newargs` drops it, Frappe source read) and nothing derives "done" from `bring_on_day_one` (`what_is_still_needed`, `documents_done`). The real-HTTP test asserts it (tester's run). |

## B3. Findings

### F-B1 · P3 · Minor - the page reads the wait from a place the server never fills
- **Scenario.** A joiner on a bad line hits the save cap (120 an hour). `_limited`
  calls `field_app_errors.refuse("TOO_MANY_TRIES", ..., retry_after_s=...)`
  (`field_app_limits.py:86-90`). The value travels **on the exception only**; it is
  copied into the body only by `desk_request` or the field-check-in wrapper
  (`field_app_errors.py:333-346`, `field_checkin.py:219`), and **neither wraps a joiner
  endpoint** (`joiner_public.py:302-303, 366-370, 527-528, 645-646`). The page reads
  `body.retry_after_s` (`joining.html:440`), finds nothing, and falls back to 60 s:
  "Wait 1 minute", Try again comes back after a minute, and the next press is refused
  again.
- **Evidence level.** INFERRED from code. **Not run over HTTP.** The page test stubs
  the field in, so it cannot catch this (memory: *test what it sends*).
- **Harm.** A false sentence to the joiner and a few wasted calls. No disclosure, no
  bypass.
- **Fix, smallest:** read the value where it really is (or drop the number from the
  sentence), and make one test take its 429 body from a real server response.
  **Owner:** `hrms-fullstack-engineer`. Label: **temporary debt**.

### F-B2 · P3 · Minor - SEC-10 (c) is still not built: no automated proof that a token-less POST is refused
- **Scenario this guards against.** A later change to `joining.py` stops putting a
  token in the session. Frappe then **skips** the CSRF check (`frappe/auth.py:87`) and
  `save_draft` / `submit_invite` accept a POST with no header. Today's tests would stay
  green because they check that the token is rendered, not that a request without it
  fails.
- **Not a wave B regression** (wave B adds no `fetch` target), and today the token is set.
- **Owner:** `hrms-test-automation-engineer`, one over-HTTP test. **Temporary debt.**

### P4 notes
- No test feeds an HTML-looking file name to the "Sent:" line. The code is safe (B2).
- SEC-9 test (a) drafts one refused value, not every fixture row.
- The upload response still returns the stored `file_name`; nothing reads it.
- `joining.html:221-228` is an HTML comment **served to the browser** that calls the
  masking advice "the ONLY Aadhaar control there is". Its words are honest ("we do not
  mask, we do not check"), but by PRIV-5's own rule advice is not a control. Pre-dates
  wave B (slice 079). Rewording is cheap; not required.

## B4. Unneeded surface (the opposite failure)

Checked and **none found**: no new endpoint, route, setting, DocType, job, cache, export,
browser copy, log line or flag (diff, PROVEN). The `help_line` function replaces
`_contact_line` - one function, used by the page and every refusal. The browser shrink
**reduces** what is sent (photos only, 1600 px), and the server still re-encodes.

## B5. Compliance verification

| Obligation | Source and date | State after wave B |
|---|---|---|
| Aadhaar voluntary, alternative IDs accepted | Counsel, 31 Oct 2026, as recorded in `memory/legal-joiner-form-rules-2026-10.md` (quoted in 01c PRIV-5). **I am not a lawyer.** | **Not met where a tenant ticks Aadhaar "Must send".** Surbhi's decision (6 Dec 2026, option A, warning only). The counsel question in 01c PRIV-5 (does the duty sit with the employer alone?) - whether it was asked: NOT CHECKED. |
| Aadhaar first 8 digits masked on the uploaded image | Same record, 31 Oct 2026 | **Not met by the product** (ALV-215). The page gives advice only. No questionnaire answer may say we mask. |
| Minimisation (DPDP) | Baseline; not re-verified this session | Unchanged: nothing new collected (PRIV-1). |

## B6. Residual risk - each needs a named person

| # | Risk | Who must accept it | State |
|---|---|---|---|
| R-B1 | A joiner at a tenant that ticks Aadhaar "Must send" has no path except Aadhaar or ringing HR. The warning does not fire for types named "ID proof", "UID", "Govt ID" or "आधार". | **Surbhi** (and counsel's answer, if she asks) | Accepted 6 Dec 2026 (brief §4) and 7 Dec 2026 (Q11). **Ask her to re-confirm at the release gate**, because wave B is the change that removes the escape. |
| R-B2 | Joiners who already said "I will bring it" and have not sent (DTC has the feature on; count NOT CHECKED, needs a read of tenant data) meet a changed rule mid-way. Mitigation: the bar names the document and gives the employer's contact. | **Surbhi** | Approved with the strategy, 7 Dec 2026 ("one release, page and server together"). |
| R-B3 | Rolling back wave B by image brings the "bring it" escape back on the server too (the old server accepts `bringing`). | **Surbhi**, at release | Must be in the release note (00b §10 item 1 already says so). |
| R-B4 | Wave A F1 (`_delete_the_sign_in` has no joiner-role check) still open. | **Surbhi** to name an owner and a date | Open since 6 Dec 2026. Not wave B's, but it is still live. |
| R-B5 | F-B1 and F-B2 shipped as temporary debt. | **Surbhi** | Needs her yes and a ticket each. |

## B7. What I ran, and what I could not verify

- **Ran:** `node scripts/run_dom_tests.js` on the host at HEAD `c6b5231b` - result:
  **45 files run, 0 not run, 0 failed** (exit code 0, 8 Dec 2026). This includes `joiner_page_098b_test.js` and `portal_settings_dialog_310_test.js`. I did not break any test myself; the break-checks are the test engineer's (04).
- **Read, not run:** every Python test cited above. The "23 OK", "5 OK", "8 OK" and the
  break-checks are the test engineer's, 7 Dec 2026 (04).
- **Not checked:** 078, 079, 098_files (the file-count and byte-cap refusals' help line)
  - not run by me or by the tester, CI will; the real 429 body over HTTP (F-B1); whether
  the CI Frappe pin equals 16.35.0; the browser shrink on a real phone (H2); whether the
  `alvoraa` logger writes anywhere on this branch's stack; DTC's count of promise rows.
- **Access I would need:** my own bench stack on this branch to run one over-HTTP 429 and
  one token-less POST; a read-only DTC copy for the promise count.

## B8. Subtract pass

Removed from this section while writing it: a finding about the 47,955-byte page sitting
45 bytes under 48,000 (DevOps' and the BA's, not security); a finding on the leave-page
prompt (no beacon, so no CSRF exposure - nothing to report); a request to re-run 078/079
myself (CI runs them, and the usage rule says once); a demand for a server-side Aadhaar
check (overrules Surbhi's dated decision). Kept: two Minors and four P4 lines, because each
names a file, a line and an owner.

---

## Wave B - Round 2 (re-review after review fix round 1, 8 Dec 2026)

```
read: same worktree, HEAD e4f47845, fix diff `git diff 8090bde4..HEAD` (5 files).
ran: nothing myself this round. Python and DOM results are the engineer's (03, "Review
  fix round 1", own stack, fresh test_site), with break-checks listed there.
labels: PROVEN (read the line) · INFERRED · NOT CHECKED.
```

### R2.0 Verdict

**No Blocker. F-B1 is closed. Wrapping the four joiner endpoints in `desk_request` adds no
new exposure.** F-B2 stays open (P3). One P4 note, below.

### R2.1 Does `desk_request` change anything that matters? (`field_app_errors.py:314-347`)

| Concern | Answer |
|---|---|
| **CSRF** | **No change. PROVEN.** Frappe checks the token in `frappe/auth.py:81-97` while it handles the request, before the method runs. A decorator on the method cannot skip or weaken that check. |
| **Permission checks** | **No change. PROVEN.** `@frappe.whitelist(methods=["POST"])` is still the outermost decorator on all four (`joiner_public.py:303, 368, 530, 654`), and every endpoint still starts at `_mine()`. `desk_request` catches **only** `FieldAppRefusal`. `_mine()`'s "Please sign in." and `_gone()` both raise `frappe.PermissionError` (`:114-127`, `:137-138`), so they pass through untouched. |
| **Rate limiting** | **Same numbers, same buckets. PROVEN.** `_limited` sits inside `desk_request` (40/120/10/40 unchanged). The refusal used to reach Frappe's handler. Now it is caught, rolled back and answered with `http_status_code` 429. Nothing has been written by then: the limiter refuses before the function body runs. |
| **What a refusal reveals** | **Only `code: TOO_MANY_TRIES` and `values.retry_after_s`**, the seconds left in the joiner's **own** window. `refuse()` keeps only the value names a code declares (`field_app_errors.py:73`, `:139`). **INFERRED, from a grep:** no other `FieldAppRefusal` can be raised inside these endpoints. `joiner_public.py` has no `refuse(` call. `joiner_invite.py:169` uses a different `refuse` (from `hrms.alvoraa_hr_core.access`), and only `_require_hr` reaches it, which no joiner endpoint calls. `employee_photo.py` has none. |
| **What is logged** | **Nothing new. PROVEN.** The wrapper writes no log line. `code_and_values` logs only when a refusal has a 401/403/404/409/410/422/426 status and **no** code (`:192-197`). The 429 here always carries a code. |
| **SEC-6 with one more wrapper layer** | **Still holds.** `inspect.signature` follows `__wrapped__` through `whitelist → desk_request → _limited` (all use `functools.wraps`), so `get_newargs` still sees `(values=None)` and drops `bringing`. PROVEN in code. The real-HTTP test and the signature test are among the 25 OK in 03 (**the engineer's run, not mine**). |

### R2.2 F-B1 - **met**

The page now reads `body.values.retry_after_s` (`joining.html:440`). Test
`test_fb1_the_real_429_carries_the_wait_where_the_page_reads_it` makes 11 real HTTP Sends.
It asserts that the 11th gets status 429, `code == "TOO_MANY_TRIES"`,
`values.retry_after_s > 0` and `_server_messages`, so the body comes from the server and
not from a stub. 03 records the test failing with `None != 'TOO_MANY_TRIES'` when the
wrapper was removed, and the page assertion failing ("1 minutes") when the page read the
old place. **PROVEN by reading the test. The run is the engineer's.**

### R2.3 The 403 sentence on the "gone" panel

`ended(err)` copies `err.message` into `#gone-view` with `.textContent`
(`joining.html` `ended`), so no HTML is built from it. **What it can say, by reading the
code:**
- `_gone()`'s fixed sentence: no person, no reason, no employer detail (079-SEC-5).
- "Please sign in." from `_mine()` for a lapsed session.
- Frappe's own permission text if Frappe refuses before our code runs (NOT CHECKED word
  for word; Frappe's generic "Not permitted" family, no data).

None of these carries a value, a name or a row id. **No leak.** The difference between
"Please sign in" and "finished its job" tells the joiner only about their own session.

### R2.4 M1 - the row lock in `submit_invite`

**Present. PROVEN at `joiner_public.py:547-551`:** `get_value(..., for_update=True)`, then
`doc.reload()`, then the `submitted_at` check. This is the same pattern as the upload. Two
Sends now take turns on the lock, and the second sees `submitted_at` and is refused.
**INFERRED:** if HR cancels the invite in the milliseconds between `_mine()` and the lock,
the reloaded row is saved through `_keep` → `validate()` → `_refuse_a_revival`, which
refuses it. That path was read in round 1 (01c SEC-9) and not re-read now.

### R2.5 F-B2 - **still open (P3)**

No test was added in this round (diff). There is still no over-HTTP proof that a POST with
no CSRF header is refused. Owner: `hrms-test-automation-engineer`. Wave A's F1 is also
still open (03 says so; the file was not touched).

### R2.6 P4 note

`desk_request`'s docstring still says it is "for the HR desk endpoints". It now also
wraps four endpoints used by a temporary joiner sign-in. Worth one line, so the next
person does not add an HR-only assumption to it.

### R2.7 Residual risk

Unchanged from B6: R-B1 to R-B4 still need Surbhi's name. R-B5 now covers **F-B2
only**, because F-B1 is closed.

### R2.8 Subtract pass

Removed: a check on the new "Hide" button and the "Needed" line, which are UX with no data
path; and a call to re-run the suite myself, because the engineer ran each module on a
fresh site with break-checks, and the usage rule says not to repeat a run on unchanged
code.
