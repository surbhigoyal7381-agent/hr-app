# 098 wave A - senior architect review (step 5)

**Verdict: BLOCK.** One line in the permission patch gives an HR User the right to
**export every joiner's details from Desk**, on any tenant that already has custom
permission rows for this DocType - and the test that should have caught it runs the
patch twice, so it never sees the state a real site is left in.

Everything else in wave A is good work. The blocker is one word (`"export": 0`) plus a
changed test. I expect this to be a short fix round, not a rethink.

---

## 0. What I read, and what I could not do

| | |
|---|---|
| Worktree | `/Users/mac/hr-app/.claude/worktrees/098-joiner-one-page-hr-user` |
| Branch / HEAD | `slice/098-joiner-one-page-hr-user` at `12e5f2cb`, nothing pushed |
| Diff read | `git diff b15b81d2..HEAD` - all 21 files, in full, plus the unchanged code each change depends on (`alvoraa_joiner_submission.py`, `employee_photo.py`, `joiner_housekeeping.expire_the_dead_sign_ins`, `hrms/alvoraa_hr_core/access.py`) |
| Frappe source | v16.35.0, read **read-only** inside the running container `alv586-bench` (another session's): `model/document.py`, `model/base_document.py`, `model/meta.py`, `model/create_new.py`, `permissions.py`, `modules/import_file.py`, `core/doctype/custom_docperm/custom_docperm.json` and its controller. I changed nothing in that container. |
| One thing I ran | A three-line in-memory probe (no insert, no commit, no DB write) to settle the blocker: `/private/tmp/claude-501/s/855406635193/scratchpad/probe3.py`. Output quoted in B-1. |
| **Could not do** | **I ran no test.** `alv098-bench` is stopped and starting it risked OOM-killing the two live benches (`alv586`, `alv589f`); the Docker VM is 7.75 GB. Every test figure below is **the engineer's, restated as theirs** - I verified test *quality* by reading, not test *results*. |
| Upstream artifacts | `00-impact-analysis.md`, `02-functional-spec.md`, `01b-ux-design.md` §15-17.2, `03-implementation-notes.md`. **They are not committed on this branch** - they exist only in the shared checkout's working tree (see N-4). I read them there. |

Claims below are labelled **proven** (I read the line or ran the command), **inferred**,
or **not checked**.

---

## 1. Blocker

### B-1 (P1, and P0 if any live tenant has custom rows on this DocType) - the patch grants HR User `export` on the joiner DocType

**File:** `alvoraa_portal/alvoraa_portal/patches/v1_0/joiner_hr_user_and_legal_hold_098.py:58-64`

```python
made = frappe.get_doc({
    "doctype": "Custom DocPerm", "parent": DOCTYPE, "role": "HR User",
    "permlevel": 0, "read": 1, "write": 1, "create": 1,
}).insert(ignore_permissions=True)
```

**Inputs / state.** A tenant that already has at least one `Custom DocPerm` row for
`Alvoraa Joiner Submission` but no HR User row at permlevel 0. `bench migrate` runs the
patch once.

**What actually happens.** The row is created with **`export = 1`**.

The chain, all proven:

1. `Custom DocPerm.export` has `"default": 1` in `custom_docperm.json` (v16.35.0). It is
   the only one of the ten rights that defaults to on.
2. `Document.insert()` sets `__islocal` then calls `_set_defaults()`
   (`document.py:472-474`), which fills every field left unset from `frappe.new_doc()`
   (`document.py:1071-1077`, `base_document.py:309-321`).
3. Probe output, run by me on `alv586-bench`, replaying exactly what `insert()` does to
   exactly this dict:
   `export after insert's own _set_defaults: 1` / `valid_dict export: 1`
   (`report: 0 share: 0 delete: 0` - those defaults are off, so only `export` leaks).
4. `get_role_permissions` collects every permission row for the user's roles **at
   permlevel 0** (`permissions.py:316-329`), so this row's `export` becomes the
   doctype-level right.
5. `can_export` (`permissions.py:648-656`) then returns true, which is the Desk
   list-view / report-view export of the whole table.

**Why that is wrong.** It is the exact right the slice exists to withhold. Spec §8.1
says HR User, level 0, `export = 0`; §8.4 says HR User must not "export the list from
Desk"; AC-1 and AC-5 both assert it false. The data is every joiner's name, mobile,
email, address and two emergency contacts. On the priority order this sits on rung 1-2
(personal data, DPDP security safeguards), not rung 3.

**Why no test caught it.** `test_joiner_098_roles.py:203-215` calls
`patch.execute()` **twice**, then asserts `assertFalse(hu.export)`. The second run takes
the `elif ... or row.export` branch and writes `export: 0` - so the second run cleans up
after the first. A real site runs the patch **once** (Patch Log), and later migrates skip
it. The test is green and proves the opposite of what it reads as. This is the same shape
as the lessons already paid for: a test that could not fail for the fault it guards.

**Smallest fix.** Add `"export": 0` to the insert dict. Then change the test: assert the
full ten-flag vector (`NEVER_FOR_HR_USER` is already defined at the top of the file,
line 28) after **one** `execute()`, and only then call it a second time for the
idempotency assertion.

**Same one-word fix in four more places, lower impact (P3).** The two level-1 rows in
this patch and the three level-2 rows in
`joiner_sign_in_field_level_alv590.py:42-46` are inserted the same way and also get
`export = 1`. Proven harmless **today**, because `get_role_permissions` ignores rows
above permlevel 0 (`permissions.py:317`) - so no right is granted. But it is an
unintended flag sitting in a customer's permission table, and the `exists()` guard means
a re-run never corrects it. Set `"export": 0` on all five inserts in the same change.

**What I could not check, and it decides whether this is P1 or P0.** Whether
`dtc.alvoraa.co` or `aahr.alvoraa.co` has any `Custom DocPerm` row for
`Alvoraa Joiner Submission`. The impact analysis says the same (§13). One read-only
count per site settles the blast radius:
`SELECT role, permlevel, export FROM tabCustom DocPerm WHERE parent='Alvoraa Joiner Submission'`.
If any site has rows but no HR User row, that site is the exposed one.

---

## 2. Majors

### M-1 (P2) - the ALV-590 refusal can block a hire, not just a cancel

**Files:** `joiner_invite.py:683-699` (the guard), `alvoraa_joiner_submission.py:97-118`
(`_close_the_sign_in`), `hrms/alvoraa_hr_core/access.py:96-98` (`refuse` **throws**).

The guard sits in `end_the_sign_in`, which is called from `on_update` for **all four**
status moves into a terminal state - cancelled, expired, **hired (the link)**, turned
down - not only from `cancel_invite`. `refuse()` raises `PermissionError`, and the guard
sits **before** the `try` block, so the exception leaves `end_the_sign_in`, leaves
`on_update`, and fails the caller's `doc.save()`. Proven by reading all three files.

**Inputs / state.** A `Submitted` row whose joiner account no longer holds the joiner
role - for example an admin removed it by hand, a Role Profile was applied (the known
trap that silently undoes `add_roles`), or a bulk role clean-up ran.

**What actually happens.** `link_the_employee` raises. HR cannot complete the hire, and
reads "This invite points at an account that is not a joiner's sign-in ... Ask a System
Manager to check the invite." `_refuse_a_revival` and the "status unchanged" short-circuit
mean there is no second attempt: the row can only be moved on by a System Manager fixing
the account. `cancel_invite` is blocked the same way, so HR cannot even close the row.

**Why that is wrong.** The security property being protected is "never close an account
that is not a joiner's". Returning `False` achieves that completely. Throwing adds a
second effect nobody asked for: it blocks an unrelated business action. Nothing in
ALV-590 or the impact analysis §6.2 asks for the status move to be blocked.

One more consequence, inferred from reading `joiner_housekeeping.expire_the_dead_sign_ins`
(lines 336-352): the nightly job catches the exception per row and then commits the batch,
so such a row is committed as `Expired` with its account untouched and only an Error Log
row to say so, and `done` undercounts. The end state is the same as before this slice
(the old code swallowed everything), so it is not a regression - but it is now reached by
a deliberate refusal rather than a failure, and nobody is told.

**Smallest fix.** In `end_the_sign_in`, log the refusal and `return False` instead of
throwing:

```python
if not frappe.db.exists("Has Role", {...}):
    from hrms.alvoraa_hr_core.access import log_refusal
    log_refusal("ALV-590", f"{ENDPOINT}.end_the_sign_in", DOCTYPE, doc.name)
    return False
```

`cancel_invite` already returns the new status, so HR still sees the invite cancelled;
the staff account is still never touched. The ALV-590 test's oracle changes from "raises
`PermissionError`" to "the victim account is unchanged (`enabled`, roles, password)",
which is the stronger oracle anyway - it asserts the thing that matters instead of the
mechanism. **If you prefer the throw**, that is a legitimate call, but it needs writing
down as an accepted trade-off in the release note, because the first time it fires it
will look like a bug in the Link button.

### M-2 (P2) - HR is never told, before pressing Link, that the face becomes a staff photo

**Files:** `public/js/alvoraa_joiner_submission.js:276-281` (the confirmation),
`:305-314` (the result lines).

Spec §13.6 says the confirmation **gains** "Their photograph, if they sent one, becomes
{name}'s staff photo." It did not. The dialog still reads only "Everything this person
sent becomes part of {0} ({1}), their joiner sign-in is closed, and this cannot be
undone." The photograph is mentioned **after** the fact, in the result message.

This is the single widening in the slice that changes who sees a person's face
(spec §16.3: colleagues, from the day HR links). The one human in the loop should be told
before the irreversible press, not after. Proven by reading both functions.

It is also a claim in the handoff that the source contradicts:
`03-implementation-notes.md` says the Desk JS gained a "photograph line on the link
confirmation". It gained result lines only. Where the brief and the source disagree, the
source wins.

**Smallest fix.** One clause in the `frappe.warn` description string.

### M-3 (P2) - two ACs that guard who sees personal data have no test at all

Read, not assumed - I listed every `def test_` in the five new files and the two edited
ones:

* **AC-13**: HR User calling `export_submission` over **real HTTP**, by GET and by POST,
  returns 403 with no download body and writes no Access Log row. The only test
  (`test_joiner_098_roles.py:72`) calls the Python function directly. `export_submission`
  is `@frappe.whitelist()` with **no `methods=`**, so it is GET-reachable - which is why
  the spec asked for the HTTP half specifically. **Not checked by any test.**
* **AC-34** second half: a user whose only role is HR User cannot read the new Access Log
  rows. I verified structurally that the Access Log JSON has rows for System Manager and
  HR Manager only (proven, no HR User row), so the behaviour is almost certainly right -
  but nothing asserts it, so a future permission patch on that DocType would not go red.

Also missing, lower value: **AC-33** (the sign-in row survives an erasure), **AC-6** (HR
User B reads HR User A's row), **AC-23** (HR User links and cancels a held row and the
hold stays 1), **AC-105** (a replaced-in file is deleted by the 45-day clock).

**Smallest fix.** AC-13 as an HTTP test alongside the existing CSRF test (the pattern
exists in the joiner suite). AC-34 as a two-line `has_permission` assertion in the
Access Log test class. The other three are cheap; AC-23 is the one I would not skip,
because it is the interaction between the two things this wave changed.

---

## 3. Minors

### m-1 (P3) - AC-147 cannot tell "never sent one" from "the clock deleted it"

`joiner_to_employee.py:258-262`. `_copy_the_photograph` returns `none_held` for both
cases, and the JS says "No photograph was held, so no staff picture was added."
AC-147 and §13.6 require the two to read differently ("They sent no photograph" vs
"Their photograph is no longer held"), because the second one tells HR the retention
clock ran and the first does not. Also the four result strings are all paraphrases rather
than §13.6's words. Proven by comparing the JS to §13.6 line by line.

### m-2 (P3) - the "documents left behind" count is wrong in three of the four photo outcomes

`joiner_to_employee.py:230`: `"documents_left_behind": documents - (photograph == "copied")`.

The photograph is **copied, not moved** - the joiner's `File` row stays on the invite. So
the file really is still there, and §13.6 says that line "stays true". Subtracting one
makes the number understate what is on the invite when a copy happened, and **not**
subtracting in the `already_has_one` and `could_not_copy` cases means the same file is
counted as a "document" in those. Pick one rule and apply it to all four outcomes. My
recommendation: delete the subtraction, which is also the smaller code.

### m-3 (P3) - the refusal an HR User gets on export still says "Only HR can invite a joiner."

`joiner_invite.py:160-166`. Spec §13.5 asks for "Only an HR Manager can do this." for
export and purge, and names the current sentence as wrong for them. The endpoint name
passed into `_require_hr` was done properly (AC-12, proven, and the test asserts
`log_refusal`'s second argument); the message was not. Reachable only by a crafted
request today, because the Desk buttons are hidden - so Minor, not Major.

### m-4 (P3) - new wording that wave B will immediately replace

`joiner_public.py:723-728`. `_contact_line()` returns "Please contact {0}." Spec §13.3
defines this sentence as `help_line`: "Cannot find it, or cannot upload it? Ring {phone}
or write to {email}." Wave A now ships a different sentence in two refusals, and wave B
will build `help_line` and have to find and replace it. Either ship §13.3's wording now
(it is the same amount of code) or accept the churn in writing.

### m-5 (P3) - the reverse steps need the release runbook, not just the notes

`joiner_sign_in_field_level_alv590.py:55-65` writes `DocField.permlevel` back to 0 with
`update_modified=False`, so the DocType's `migration_hash` is unchanged and a later
`bench migrate` on the **same image** will not re-apply level 2. The engineer found and
documented this. The consequence worth stating in the runbook: **if a reverse is run by
mistake on a site still running the new code, the ALV-590 hole reopens and nothing goes
red.** Repair is `frappe.reload_doc(..., force=True)`. Also note that a full rollback
needs **two** reverses (098 and ALV-590) and that they are deliberately asymmetric:
ALV-590 puts `user` back to level 0, while 098 leaves `legal_hold` at level 1 on purpose.
The reasoning for the asymmetry is sound and documented.

Related, and good: I verified the engineer's §14 correction is right. The migrate gate for
a DocType **is** `migration_hash`, not the `modified` stamp -
`import_file.py:128-141` skips the timestamp short-circuit for `doctype == "DocType"` and
compares the content hash. So the Access Log JSON's new Select option lands even though
its `modified` was not bumped, and the new "Joiner sign-in made" row will validate.
Proven.

### m-6 (P3) - the branch is 13 commits behind `origin/dev`, including 270 new lines in a file this slice edits

`origin/dev` is now `3a2fb816`; the branch is based on `b15b81d2`. The incoming work is
097b-1 (appraisal frame) and ALV-579, and it changes
`public/js/ess/portal.js` by +270 lines - the same file wave A edits at ~9638. Nothing
incoming touches a joiner file (checked with `git diff --stat`). Rebase, read the
incoming diff rather than trusting it, and **re-run `test_joiner_words_305` afterwards**,
because that test ties the page's `LABELS` to `portal.js`'s `OCS_JOINER_READS`.

### m-7 (P3) - the slice's own artifacts are not on the branch

`docs/slices/098-joiner-one-page-hr-user/` on this branch holds only
`03-implementation-notes.md`. The brief, UX design, security requirements, DevOps inputs,
functional spec and impact analysis exist **only as uncommitted files in the shared
checkout**. Anyone reviewing or releasing from the branch cannot see what was agreed, and
an accident in the shared checkout loses them. Commit them.

### m-8 (P4) - a tenant can configure a document type nobody can ever satisfy

`joiner_public.py:273-278` and `:538-545`. An "ambiguous" type (another asked type plus
six hex characters) is refused at upload **and** excluded from `_sent_types`. If such a
type is also marked required, `what_is_still_needed` names it for ever and `submit_invite`
can never succeed - the joiner's only message is "We cannot take this document through
the form." Fail-closed is the right choice and the spec asked for it (AC-93/94); the
likelihood is close to zero. Worth one sentence in the release note so that nobody debugs
it from scratch.

### Nits (one list, no action expected)

* `document_type` is now interpolated into the stored filename with the `[:40]` truncation
  removed (`joiner_public.py:701`). Correct - truncation would break exact identity - and
  the value is tenant-set, not joiner-set, so this is not a new hole. No character check
  on the type name, as before.
* `kept = [f for f in existing if f not in same]` compares dicts by value; fine at 12
  files, and the rows differ by `name`.
* `documents - (photograph == "copied")` relies on `bool` arithmetic; see m-2.

---

## 4. AC verification (wave A only)

Evidence is **code read by me** plus **test bodies read by me**. I ran nothing; where a
row says a test covers an AC, the pass is the engineer's claim, not mine.

| AC | Verdict | Evidence |
|---|---|---|
| AC-1 | **met** (shipped-row sites only) | `test_joiner_098_roles.py:105` reads the live meta and asserts the ten-flag vector. **It does not cover the state after the patch runs once on a custom-row site - that is B-1.** |
| AC-2 | met | `:217` the hand-made `export=1` path; proven the `elif` sets export 0 |
| AC-3 | met | second `execute()` takes no branch; proven by reading |
| AC-4 | met | `execute()` touches only three row shapes; `:262` snapshots Employee rows |
| AC-5 | met | `test_joiner_079.py:753-762`, narrowed to level 0 correctly; `report`/`export` assertions intact |
| AC-6 | **not met (no test)** | HR User row is `permlevel 0`, `if_owner` absent (proven in the JSON), so the behaviour is right; nothing asserts it |
| AC-7 | met | `:229` reverse leaves the hand-made row and the hold rows |
| AC-8 | **partial** | counts are in `03-implementation-notes.md` prose, not printed per site; a release step |
| AC-9 | met | `:72` and `:90` cover the five endpoints for HR User and a plain Employee |
| AC-10 | met | `:57` pins `HR_ROLES` and `HR_ROLES_WIDE` |
| AC-11 | **claimed, not verifiable by me** | break-testing, 33 cases, engineer's notes |
| AC-12 | met | `:86` asserts `log_refusal`'s endpoint argument; proven correct against `access.refuse` |
| AC-13 | **not met** | see M-3; no HTTP test, and the endpoint is GET-reachable |
| AC-14 | met | `:87` asserts `erased_on` empty after the refusal |
| AC-15 | met | `:150` password returned, not in the row |
| AC-16 | **partial** | `:65` asserts one key (`links_issued`), not all four |
| AC-17, 18 | **partial** | `alvoraa_joiner_submission.js:102-112` gates both buttons on `frappe.user.has_role`; proven in source, **no DOM test, not opened in a browser** |
| AC-19 | **partial** | `depends_on` is in the JSON (proven); no DOM test |
| AC-20, 21 | met | `:121` sets and the stored value stays 0, **and** asserts the HR User's ordinary edit survived. A real test. |
| AC-22 | **partial** | HR Manager proven at `:132`; System Manager not separately asserted |
| AC-23 | **not met (no test)** | held row + HR User link/cancel is untested |
| AC-24 | **partial** | `:114` reads the live meta for `legal_hold.permlevel == 1`; the aged-held-row half is the existing 079 test, not re-asserted here |
| AC-25-28 | met | `test_joiner_to_employee_082.py:358` (rewritten, see below) and the existing 082 suite |
| AC-29 | **open question, deliberately** | nobody has checked whether a plain HR User can save the prefilled Employee at DTC. No test assumes it. Recorded, not guessed. See §8. |
| AC-30 | met | `:262` snapshots `DocPerm`, `Custom DocPerm` and `permlevel` Property Setters on Employee around `execute()`+`reverse()` |
| AC-31 | met | `:148` one row, right `viewed_by`, no password, no name |
| AC-32 | **partial** | `:161` proves the invite survives a failed row; the Error Log half is not asserted |
| AC-33 | **not met (no test)** | survival across erasure |
| AC-34 | **partial** | no HR User row on the Access Log (proven in the JSON); neither half is tested - see M-3 |
| AC-69, 70 | met | `test_joiner_098_files.py:320` ties `_LABELS` to the page's `LABELS`; both read correctly in source |
| AC-71 | **not met** | engineer records this gap; no allow-list key-set test |
| AC-92, 93 | met | `:100`, `:114` |
| AC-94 | met | `:137` refusal plus zero File rows |
| AC-95 | met | `:173`, `:189`; reserved stem `__photo__` proven at `joiner_public.py:701` |
| AC-96 | **claimed, not verifiable by me** | shown failing against the substring code, engineer's notes |
| AC-97, 98 | met | `:201`, `:215`, both check bytes on disk, not row counts |
| AC-99, 100 | met | `:227` mocks `frappe.delete_doc` to fail, rolls back, and asserts the directory listing is unchanged. Strong. |
| AC-101, 102 | met | `:281` twelve, the thirteenth refused, no "first day", a retake still accepted |
| AC-103 | met | `:297` |
| AC-104 | **partial, honestly labelled** | `:253` proves the lock is taken and taken before the count; no two-thread race |
| AC-105 | **not met (no test)** | the replaced-in file against the 45-day clock |
| AC-116 | **partial** | `test_joiner_078.py:1198` pins the tuples (120, 40); the 121st-save-over-HTTP half not run |
| AC-117 | met | same table |
| AC-124, 125 | met | `test_joiner_098_pins.py:29`, `:56` |
| AC-127, 128 | met | `:62`, `:71` |
| AC-129 | met | existing joiner CSRF test, unchanged |
| AC-130, 131 | **partial** | new log lines write only row names, type and byte count (proven by reading `joiner_public.py:716-718`, `joiner_invite.py:617`); the marker-flow test is the existing 078/079 one, not re-asserted for the new lines |
| AC-132 | met | `:82` pins 180 and 45 |
| AC-133 | met (my check) | I read the notes and the diff: no sentence claims HR User cannot export personal data, and the compliance text names ALV-588 explicitly |
| AC-141, 142, 143 | met | `test_joiner_098_photo.py:58` four steps in order |
| AC-144 | met, and this is the best test in the slice | `:89` now asserts the **trigger** (no extra `File` on the User, `user_image == image`), after break-testing proved the old version could not fail on a patched Frappe |
| AC-145 | met | `:127` asserts the Employee owns the file and the bytes are on disk |
| AC-146 | met | `:145` |
| AC-147 | **partial** | `:153` covers "already has one"; the two `none_held` cases are not distinguished - see m-1 |
| AC-148 | met | `person.check_permission("write")` at `joiner_to_employee.py:192`, **before** `_copy_the_photograph` at `:210` (proven); `test_joiner_098_pins.py:86`; the 082 guard `test_the_source_holds_no_bypass` was **not** widened (proven: no `frappe.db.commit` and no `ignore_permissions` in the new code - both live inside `employee_photo`) |
| AC-149 | **met, word for word** | `www/joining.html:233` compared character by character against the spec's sentence |
| AC-150 | met | the `keeps` string is untouched in the diff |

**Prototype parity.** Wave A does not build the one-page form, so parity applies to three
strings only: the photo sentence (AC-149, exact), and the two second-contact labels in
both `joining.html` and `portal.js` (AC-39, exact, and now equal to `_LABELS`). All three
match §15-17.2. Proven by reading the diff against the spec text.

---

## 5. NFR and the seven dimensions

| Budget / dimension | Impact analysis claimed | My finding | Verdict |
|---|---|---|---|
| Performance | neutral, +1 lock and +1 delete per upload | Agreed. One `for_update` read and one `exists` on a rare path. The lock is held across a decode and re-encode, but it is per-submission, so only one joiner's own two parallel uploads can ever contend. | pass (reasoned, not measured) |
| Security | "degrades the surface, improves the controls" | **The degrade is larger than claimed.** The controls are real (second tuple, `legal_hold` at level 1, exact file identity, the ALV-590 guard). But B-1 hands HR User an export right on some sites, which is a widening nobody agreed. | **fail until B-1 is fixed** |
| Reliability | improves, one narrow window named | Agreed, and the window is tested (AC-99/100 with a real disk check). **New, not in the analysis:** the ALV-590 refusal can now fail a `doc.save()` in four status transitions - M-1. | partial |
| Scalability | neutral | Agreed. No new query that grows with headcount, no job, no loop over employees. | pass |
| Maintainability | degrades slightly | Agreed, and it is honest about why (second tuple, second patch, a file-identity rule). Add m-4: one more copy of a sentence wave B will rewrite. | pass with the named debt |
| Data integrity | improves | Agreed and verified: exactly one file per type, bytes follow the row, the trace is merged not overwritten (`t["changed"].setdefault`, proven), the migrate gate correction in §14 is right. | pass |
| Compliance / privacy | mixed, each piece hers | Agreed on the pieces named. **Missing from the analysis:** B-1 is a compliance regression (DPDP security safeguards), and M-2 means the human approving the visibility widening is not told before they approve it. | **fail until B-1 and M-2** |

Nothing in `nfr-budget.md` for wave A is measurable without the page (the 48 KB and 2.5 s
gates are wave B). I measured nothing; the rows above are reasoned from the code.

---

## 6. Compliance verification

| Obligation (spec §16.2) | Mechanism in the diff | Test that proves it | Status |
|---|---|---|---|
| Storage limitation - replaced file deleted at once | `joiner_public.py:706-709`, `delete_permanently=True` | `test_joiner_098_files.py:201`, `:215` (bytes on disk) | **discharged** |
| Storage limitation - both clocks untouched | no change to the settings | `test_joiner_098_pins.py:82` | **discharged** |
| Security safeguards - export and purge stay narrow | `HR_ROLES` untouched; `_require_hr("export_submission")` with no wide tuple | `test_joiner_098_roles.py:72` (Python level) | **partial** - no HTTP test (AC-13, M-3), and **B-1 defeats the Desk half of it** |
| Security safeguards - `legal_hold` fails closed | permlevel 1 in the JSON; no HR User level-1 row | `:114`, `:121` | **discharged** |
| Security safeguards - an invite cannot close a staff account | the ALV-590 guard plus `user` at permlevel 2 | `test_joiner_end_sign_in_alv590.py:83`, `:102`, with a kept regression case at `:125` | **discharged** (see M-1 for the side effect) |
| Accountability - a durable record of login creation | Access Log Select option + `_record_joiner_event` after the commit, failure swallowed | `test_joiner_098_roles.py:148`, `:161` | **partial** - AC-33 (survives erasure) and AC-34 (HR User cannot read it) untested |
| Notice - the photo purpose is stated | `joining.html:233`, exact | the words test (engineer's run) | **discharged** |
| Aadhaar voluntary - warn, never call it a control | wave B | - | not in wave A |
| Data-principal rights - export and purge with HR Manager | as above | as above | **partial**, same reason |
| Visibility delta is agreed and declared | `joining.html:233` tells the joiner | - | **partial** - the joiner is told; **HR is not told before pressing Link** (M-2) |
| No decision automation, no AI | none added; verified by reading the whole diff | - | **discharged** |
| No personal data in a new log or message | `joiner_public.py:716-718` (row, type, byte count), `joiner_invite.py:617`, Access Log row holds submission + HR user only (proven) | AC-130/131 rest on the existing suite | **discharged by reading**, thinly tested |

The spec carried a real compliance sub-analysis (§16), so this axis is reviewable. One
honest sentence to keep: §15 and §16.3 already refuse to claim that keeping joiner export
at HR Manager protects emergency-contact data, and name ALV-588. That is the right call
and the test file repeats it instead of asserting the defect is intended
(`test_joiner_098_roles.py:262`). Do not let B-1's fix quietly become an argument that
ALV-588 is now also handled - it is not.

---

## 7. What to delete

* **The `documents_left_behind` subtraction** (`joiner_to_employee.py:230`). It makes a
  true count untrue in one case and leaves it untrue in two others. Deleting it is less
  code and more honest (m-2).
* **`_contact_line()`** (`joiner_public.py:723-728`), *or* its wave B replacement. Two
  sentences for one job. Pick §13.3's wording now and build it once (m-4).
* Nothing else. I looked for the usual suspects and found none: **no new DocType, no new
  endpoint, no new settings field, no feature flag, no abstraction layer, no compatibility
  shim, no new dependency, no background job, no cache.** The slice is on the right rungs
  of the ladder: configuration (permission rows, permlevels, one Select option) where
  configuration can do it, new code only where Frappe offers nothing (`allow_roles` does
  not exist on `whitelist`; nothing replaces a file by type). The subtract pass in the
  impact analysis §11 was real, and the diff matches it.

**The opposite check.** Things that should have been there and are: the row lock before
the count, the Employee `write` check before any file write, the swallowed Access Log
failure, the never-blocking photo copy, the fail-closed ambiguous type. The two things
genuinely missing are B-1's one word and M-3's two tests.

---

## 8. Open question - it does not change my verdict

**AC-29 is open, and I am not guessing it.** Nobody has checked whether a user whose only
HR role is HR User can save the prefilled Employee on DTC's data. The spec calls it the
brief's kill criterion. The engineer recorded it as "a manual check with an EMPTY result"
and no test assumes the answer - both correct. It does not block wave A's code review: if
the answer turns out to be no, ask 1 is bigger than this slice and that is a scope
decision, not a defect in this diff. **It does block calling wave A done**, because the
whole point of the wave is that an HR User can run the flow end to end.

The one check that settles it: on a dev copy of DTC, sign in as a user holding only
`Employee` + `HR User`, run `details_for_a_new_employee`, fill the four fields HR types,
and press Save on the Employee form. Record the result and the date.

---

## 9. What was done well

Specifically, and these are the decisions I would want copied into other slices:

* **The break-testing, and publishing what it found.** Three tests could not fail and all
  three shipped green in the first draft - including a Desk-save test whose crash was
  invisible because our own image patches Frappe's `file.py`. Finding that by
  experiment rather than by reading is exactly the standard, and writing "without
  break-testing we would have shipped a test that could never have caught the crash it
  was written for" is worth more than the three fixes.
* **The permlevel reasoning.** Putting `user` at level 2 rather than 1, with the proof
  that `status` at a level makes `cancel_invite` silently do nothing, and deriving the
  general rule "never protect a field our own code saves with `doc.save()`". I verified
  the Frappe behaviour independently (`document.py:1021-1033`,
  `base_document.py:1484-1509`): a protected field is reset to the **stored** value, so
  `cancel_invite`'s save of `status` and `cancel_reason` is unaffected, and the joiner's
  own `_keep` passes `ignore_permissions=True` so it bypasses the check entirely. The
  analysis was right and the code matches it.
* **Keeping `HR_ROLES` and adding a second tuple**, rather than widening one tuple that
  gated five endpoints. The cheap change was the dangerous one.
* **The file-identity work.** Catching that Frappe glues six hex characters onto the stem
  with no separator, and matching with an escaped `fullmatch` rather than `in`, is the
  kind of detail that would otherwise have deleted the wrong file in production.
* **`test_an_hr_user_cannot_set_a_hold_and_an_hr_manager_can`** asserts that the HR User's
  *ordinary* edit survived alongside the hold being reset. Without that second assertion
  the test would pass if the whole save had failed. That is how to write a permlevel test.
* **Refusing to assert ALV-588 as intended**, and replacing the assertion with a
  before/after snapshot of Employee permission rows. A test that encodes a known defect as
  correct is how defects become permanent.
* **Not widening the 082 guard.** The photo copy routes its one `ignore_permissions`
  through `employee_photo._store`, so `test_the_source_holds_no_bypass` passed unchanged.
  That is the right direction of travel.
* **Honest gap lists** in `03-implementation-notes.md`, including "AC-29: a manual check
  with an EMPTY result". One claim in that file is wrong (M-2's confirmation line); the
  rest I spot-checked held.

---

## 10. Confidence

**Proven** (I read the line, or ran the command and saw the output):

* B-1's whole chain - the `export` default, `_set_defaults` on insert (probe output
  quoted), permlevel-0 filtering in `get_role_permissions`, `can_export`.
* The shipped JSON path is **not** affected by B-1, because `import_doc` sets
  `frappe.flags.in_import = True` (`import_file.py:211`) and `_set_defaults` returns early
  on that flag (`document.py:1072`).
* `migration_hash`, not `modified`, is the DocType migrate gate - §14's correction is
  right, and the Access Log Select option will land.
* The permlevel reset target is the stored value, and `ignore_permissions` skips the check.
* Every permission row and field permlevel now in `alvoraa_joiner_submission.json`.
* The guard's call path from `cancel_invite`, the expiry job and `link_the_employee`, and
  that `refuse()` throws.
* AC-148's ordering, AC-149's exact wording, AC-39/AC-70's label equality.
* `origin/dev` has moved 13 commits ahead and none of them touches a joiner file.

**Inferred** (stated with what it rests on): that a test whose body I read would fail if
its mechanism were removed; that no live tenant is exposed by B-1 (rests only on nobody
having found Custom DocPerm rows - it is **not** checked); that the expiry job commits a
failed row's status change (rests on reading Frappe's save ordering, not on a run).

**Not checked** (and what it would take):

* **Any test result.** I ran none - `alv098-bench` is stopped and starting it risked
  OOM-killing two live benches. Every figure in `03-implementation-notes.md` is restated
  as the engineer's claim. To verify: start the `alv098-*` stack when no other bench is
  up, or let CI run it.
* **Whether any live site has `Custom DocPerm` rows on this DocType.** This decides
  whether B-1 is P1 or P0. One read-only query per site.
* **AC-29** (see §8) and **AC-126** (the Employee `Phone` format check) - both manual,
  both recorded as open.
* **The Desk form in a browser**: AC-17, AC-18, AC-19 are proven in source and have no
  DOM test. A five-minute click as an HR User would close all three.
* Whether the running dev and production containers carry `ALVORAA PATCH 078` in Frappe's
  `file.py`. The Dockerfile applies it at build (engineer's read of the repo), so any image
  built from it has it; the live files were not read. It matters only for the
  `_keep_the_login_in_step` path, and the test now checks the trigger rather than the
  crash, so the exposure is small. Read the marker in the live container as a release step.

---

## 11. The short version

| | |
|---|---|
| **Blocks the release** | B-1, the patch's `export` default. One word, plus a test that runs `execute()` once. |
| **Wants a decision, then a fix or a written acceptance** | M-1 (the guard blocking a hire), M-2 (tell HR before Link), M-3 (two missing permission tests). |
| **Ship with it, tracked** | m-1 to m-8. |
| **Before wave A can be called done** | AC-29, by hand, on a DTC copy. |
| **Before any push** | rebase on `origin/dev` (13 commits), read the incoming diff, re-run `test_joiner_words_305`, and commit the slice's own artifacts. |

This verdict is advice. The decision to ship is Surbhi's.
