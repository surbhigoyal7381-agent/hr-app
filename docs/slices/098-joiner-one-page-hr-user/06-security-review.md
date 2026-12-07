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
