---
slice: 100-employee-documents-and-visibility
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-07
status: for approval - no code written
ticket: ALV-585
risk_tier: 1 (who can see or change what, personal data, deletion and retention)
built_on: worktree /Users/mac/hr-app/.claude/worktrees/alv585-employee-documents, branch alv585-employee-documents, SHA 7122de9a (origin/dev tip 0d420080 is its merge base; nothing has come in since)
---

# 100 - Impact analysis and strategy

People used below are invented: **Priya** (new joiner), **Arjun** (her store manager), **Neha** (DTC's System Manager), **Meera** (HR Manager).

**Labels.** **proven** = I read that file and line this session, or I ran a read-only command and name it. **inferred** = follows from what I read. **not checked** = I did not look. "proposed" on a name means I made the name up and it does not exist yet. Nothing was written, committed, pushed or deployed. No test was run.

**What I read.** This worktree at `7122de9a`. Frappe inside container `hrlocal-bench` (**v16.33.1**). Frappe **v16.35.0** from GitHub's public raw files and from a local image (section 3). I did not touch `/Users/mac/hr-app` or any other worktree.

---

## 0 · Read this first

**Bad news first.**

1. **All three live bugs are real. I confirmed each in the source** (section 2). Bug 1 is wider than the spec says: Priya can delete **any file attached to her own Employee record**, not only her own uploads (section 2.1).
2. **One spec assumption is false.** Spec 7.3 says Frappe "keeps a preset `owner` on insert". It does not. `frappe/model/document.py:804-808` overwrites `owner` with the logged-in user on every new document. So every copy Meera makes would be **owned by Meera**, and every employee upload would be **owned by the employee**. The owner must be reset to `Administrator` after the insert, on both paths (section 4).
3. **The private-file gate is wider than the spec says.** Frappe finds a file by its address and lets the request through if **any** `File` row with that address is readable (`file/utils.py:452-465`). A copy shares the invite's address while the invite's file exists. **HR User holds read on the joiner invite** (`alvoraa_joiner_submission.json`, permissions list), so HR User can fetch the bytes by address for up to 45 days, even though DEC-3's default says HR User may not open copies. That is not new, but the door test must be run twice and must say so (section 5).
4. **The production image patches Frappe's `file.py`. The local bench does not.** The image `alvoraa-app:dev-52f54cf` runs Frappe **16.35.0** and differs from the 16.35.0 tag in exactly three places (our `encodings=[]` patch, `scripts/patch_frappe_binary_file_content.py`). The local bench copy is 16.33.1 and unpatched. So a green run on `hrlocal-bench` does not prove anything about production's `File` code (section 3).
5. **The two manager-side readers do bypass field levels, but under D14's default that does not need a reader change.** The allow-list is what keeps `ctc`, `bank_ac_no` and `pan_number` out. Spec AC-64's break-test, as written, would not fail. I say how to fix the test (section 8, Part B).
6. **The 03:00 job's notice also goes to the employee today.** `_notify` mails `[emp.user_id, *hr_users]` (`employee_documents.py:275`). The spec scopes the HR half but also drops the employee's own expiry notice (DEC-21, AC-103). With the chase switched off, **Priya would get nothing when her passport expires, where today she gets a bell and an email.** It is a default I will build under D14, but it is a behaviour change nobody wrote down (section 12, Q3).
7. **The never-delete rule needs one more mechanism than the spec has.** Setting the owner to `Administrator` fixes new files only. A file attached to Priya's Employee stays deletable by Priya because Frappe asks only "can she write the parent?" (`file.py` `has_permission`, final block). The fix is one `has_permission` hook that vetoes delete (section 2.1).

**What I recommend dropping or cutting** is in section 11. In short: I agree with all four of the analyst's drops, and I add one (the 30-a-day upload limit).

**What I need from you before I write code** is in section 14. Short form: approve the strategy; say whether Part C's delete branch stays; confirm the employee's expiry notice; give the read-only go for two DTC counts, or say no.

---

## 1 · Parallel-work check (`.claude/context/parallel-work.md`)

- **Incoming commits.** `git fetch origin`, then `git log HEAD..origin/dev`: **none**. This branch is 12 commits ahead of `origin/dev` (`0d420080`); all 12 are slice 100's own documents. Proven by those two commands.
- **Files I will change, and whether each is hot.** Hot = the parallel-work rule's list or recent churn.

| File | Hot? | Who else was in it in the last 7 days (`git log origin/dev --since`) |
|---|---|---|
| `alvoraa_portal/.../public/js/ess/portal.js` | **Hot** | slices 099, 098, ALV-592 (all already on `origin/dev`) |
| `alvoraa_portal/.../hr_api.py` | **Hot** | 099, 098, ALV-592, ALV-594 (on `origin/dev`) |
| `hrms/hrms/hooks.py`, `alvoraa_portal/.../hooks.py` | **Hot** | 099, 098 |
| `alvoraa_portal/.../inbox_api.py` | Hot-ish | 099 |
| `hrms/hrms/alvoraa_org_structure/settings.py`, `people_fields.py` | warm | not in the 7-day log |
| `joiner_to_employee.py`, `joiner_housekeeping.py`, `employee_documents_read.py`, `leaver_report.py`, `positions_profile.py`, `people_settings.py`, `employee_field_rights.py` | warm | 098 touched the first |
| `hrms/.../employee_documents.py` and the `Employee Document` JSON | warm | none |
| `Alvoraa Photo Access Log` JSON (new `source` options) | DocType JSON | none |

- **Other worktrees and branches.** I compared every checked-out branch (82 of the 84 worktrees have a branch; 2 are detached and **not checked**) against `origin/dev` for the 18 files above. **One branch touches any of them: `release/088-alv436`** (`hooks.py` and `portal.js` in the alvoraa_portal app). I do not know whether it is live. **Question for you: is anyone working on it?**
- **Another developer in these files.** Not known. Asking.
- **Work board.** `.claude/work-in-progress.md` is git-ignored and lives only in the shared checkout. I was told not to touch that checkout, so **not read**. After approval I will ask you to add the row, or add it if you allow.
- **The main checkout's uncommitted changes.** Not checked (same reason).
- **Plan on overlap.** *Sequence and rebase:* I rebase on `origin/dev` at the start of every sitting and before every commit. *Split:* nothing is shared by design, because the only overlap is `release/088-alv436`. *Ask:* if that branch is live and edits the same `portal.js` blocks, I stop and ask. I touch only these blocks of `portal.js`: `loadMyDocuments`, `uploadMyDocument`, `myDocsShown` (lines 5169-5260), the Positions drawer's document opener (around 14801-14860), and the Org Setup people card.
- **Pin tests, so a bad merge cannot drop a feature.** Each part below ends with a test that names it (section 9). Existing tests that pin what I touch: `hrms/.../tests/test_employee_documents.py` (3 calls to `attach_document`, 1 to `expire_documents`), `test_joiner_to_employee_082.py` (23 calls to `link_the_employee`), `test_joiner_098_photo.py` (2), `test_employee_documents_078.py`, `test_company_scope_078.py`, `test_mini_profile_078.py`, `test_people_settings_078.py`, `test_leaver_report_089.py` and `_qa.py`.

---

## 2 · The three live bugs: confirmed, and how each is fixed

### 2.1 An employee can delete a file today - **confirmed (proven by reading; not run)**

- `File` grants role `All` `create, delete, read, write` (`frappe/core/doctype/file/file.json`, read in `hrlocal-bench`; **identical in v16.35.0**, section 3).
- `File.has_permission` (module function in `file.py`, final block) returns True for the file's **owner for every right**, and for a file attached to a document it returns "can you **write** the parent?" for write, create and delete.
- The portal's upload makes the **employee** the owner and attaches the file to her own Employee: `portal.js:5229-5236` posts `doctype=Employee`, `docname=window._empId` to `upload_file`.
- So `DELETE /api/resource/File/<name>` as Priya passes both the doctype check and the document check. Employee is not submittable, so `validate_protected_file` (`file.py`, `protect_attached_files`) returns early.
- **Wider than the spec says.** Because of the "write the parent" branch, an employee with write on her own Employee record can delete **every** file attached to it, HR's offer letter included. **Inferred**: I did not read DTC's Employee Self Service rows to confirm it holds write on the own record. This is the **legacy door** (DEC-22) and I do not widen the slice to cover files that are not checklist documents. I name it so it is not a surprise.

**The fix, two parts (neither is in the spec as written).**

1. **New files are owned by `Administrator`** (section 4). Fixes new uploads and all copies.
2. **One `has_permission` hook on `File`**, in `alvoraa_portal/hooks.py` (a `has_permission = {...}` dict already exists at line 703 and has no `File` key; proven). Frappe's hook can only **deny** (`frappe/permissions.py:491`, `has_controller_permissions`: "Controllers can only deny permission"), and `delete_doc` reaches it through `check_permission("delete")` (`model/delete_doc.py:96, 297`). The function returns False for `delete` when (a) the caller is not `Administrator`, a System Manager or in the HR set (the one constant, AC-25) **and** (b) some `Employee Document.attachment` equals this file's address, or the file name starts with the copy prefix. It is a no-op for every other `ptype`, so the cost on the many other `File` checks is one string comparison.
   - **Why a hook and not `on_trash`.** `File.on_trash` calls `_delete_file_on_disk` **before** hooks run (controller first, then hooks), so a veto raised there would leave the row and lose the bytes. The permission hook fires before anything is touched.
   - **Why this closes legacy uploads too.** It tests the **row that references the file**, not who owns it. The legacy shape (employee-owned, attached to Employee, referenced by a row) is exactly what the portal made until today.
   - **Internal deletes are unaffected.** The joiner purge, the 081 sweeps and my HR removal pass `force=True` / `ignore_permissions=True`.
- **Test (AC-23, widened).** Priya sends `DELETE /api/resource/File/<name>` and `frappe.client.delete`, over real HTTP, in all five statuses, for (i) a new copy, (ii) her own upload from the new endpoint, (iii) **a legacy employee-owned file attached to Employee and referenced by a row**. All refused; the `File` row still exists. **Break-it:** remove the hook entry; (iii) must go red.

### 2.2 D12 is not enforced on the server - **confirmed (proven)**

`attach_document` (`employee_documents.py:160-178`) checks the row belongs to the employee and `collect_from == "Employee"`, and nothing about status. Line 169 sets `attachment` for **every** status. Line 172 only changes the status when it is already open. Lines 174-175 clear `verified_on` and `verified_by` for every status. So a crafted POST on a `Verified` row **swaps the file, keeps the word "Verified" and erases who verified it.** `validate_documents` (line 112) does not restore it. The one caller is `hr_api.attach_my_document` (`hr_api.py:4199-4210`), which also takes any `file_url` from the caller and checks nothing about whose file it is.

**The fix.** Put `employee_can_act(...)` (proposed name; the one predicate, spec section 4) **inside `attach_document`**, so the rule holds for any caller. `attach_document`'s signature does not change, so its 3 existing test calls still pass. The new upload endpoint also re-reads the row under a lock before it writes a byte (AC-88). `attach_my_document` is **removed** (its one caller, `portal.js:5242`, is replaced). Break-it per AC-86 and AC-87.

### 2.3 A refused upload still writes the bytes - **confirmed (proven)**

`portal.js:5229-5243`: the browser posts to Frappe's generic `upload_file` first (`handler.py:129` onward: it checks write on the Employee, then stores and attaches the file), and only then calls `attach_my_document`. A refusal after that point leaves a stored file **attached to Priya's Employee**, which managers can read. The fix is the same as 2.2: **the bytes arrive in our own endpoint**, which checks owner, status, size, type and rate, in that order, and only then writes a `File` (AC-89). The `File` count must be the same before and after every refusal.

**What stays open and I cannot close without touching upstream.** Priya can still POST Frappe's generic `upload_file` with her own Employee as the target, because Employee Self Service holds write on her own record. Our endpoint stops the **product** path; AC-95 only records the generic one. Wrapping `upload_file` with `override_whitelisted_methods` is possible (the pattern exists) but is not asked for and is not in this plan.

---

## 3 · Production runs Frappe 16.35.0. What I checked, and what is left

**What I did (read-only).**

1. Fetched 18 Frappe source files at tag `v16.35.0` from GitHub's public raw URLs and diffed each against the same file in `hrlocal-bench` (16.33.1). The local frappe clone is shallow (`git rev-parse --is-shallow-repository` = true, 1 commit), so a tag diff was not possible locally.
2. Found a local image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` (built 21 Nov; `deploy/Dockerfile` last changed 5 Nov, so the pin is unchanged). `docker run --rm --entrypoint ...` printed `__version__ = "16.35.0"`. I diffed six of its files against the tag.

**Result, v16.33.1 against v16.35.0.**

| File | Differs? | Does it matter here? |
|---|---|---|
| `core/doctype/file/file.json` (role `All` holds delete) | no | confirms 2.1 on 16.35.0 |
| `core/doctype/file/utils.py` (`find_file_by_url`, `attach_files_to_document`) | no | confirms the "any row opens it" gate and the Attach hook (section 5) |
| `core/api/file.py` (`zip_files`) | no | confirms AC-33 |
| `database/query.py` (`ignore_permissions: bool = True`, line 233) | 17 lines, none near that default (a casefold fix, a User field filter, an information_schema filter) | the readers' bypass is the same on 16.35.0 |
| `database/database.py`, `model/document.py` | small, unrelated (`_validate_length` order, schema filter). **`set_user_and_timestamp` is unchanged**, so the owner overwrite stands | |
| `permissions.py`, `app.py`, `handler.py`, `share.py`, `client.py`, `model/db_query.py`, `desk/form/load.py`, `utils/response.py`, `core/doctype/version/version.py`, `utils/__init__.py` | no | |
| `utils/file_manager.py` | 6 lines (a path check on upload) | no |
| **`core/doctype/file/file.py`** | **176 lines** | See below |

**What changed in `file.py` between 16.33.1 and 16.35.0.** `get_permission_query_conditions` (the **list** filter) was rewritten to add User Permission scoping. The branch that matters to us is unchanged: `attached_to_doctype IS NULL AND owner = user`, so an unattached file is still listed only to its owner. `has_permission` (the **per-file** check), `before_insert`, `save_file`, `validate_duplicate_entry` and `_delete_file_on_disk` are **unchanged**. New: a `..` check on `file_url`, and the extension check now reads the extension from `file_name` (only when `allowed_file_extensions` is set in System Settings; **not checked** on DTC). So our copy's `file_name` must carry a real `.jpg`, `.png` or `.pdf` extension.

**What changed in the production image on top of the tag.** Three of our own patches in `file.py` (`get_content(encodings=[])` at three places). The local bench is unpatched. Lesson for the plan: **read the invite's bytes with `encodings=[]` ourselves and insert with `content=`**, so we do not depend on which `file.py` is running.

**What is left, and how I close it before anything that depends on it ships.** The diff proves the source is the same on the lines we rely on. It does not prove behaviour. **AC-124 is the proof**: the door test, the copy-survives-delete test, the delete refusal and the reader test, run **once on the production image on a fresh site** (section 6, Stage 0). I will run them there first and use `hrlocal-bench` only for quick feedback. If any differs, I stop and report. Nothing that depends on the field-lock finding ships until that run is green.

---

## 4 · The file-copy mechanism, settled

**The call:**

```
frappe.get_doc({"doctype": "File", "file_name": <ours>, "is_private": 1, "content": <bytes>}).insert(ignore_permissions=True)
```

then `frappe.db.set_value("File", <new name>, "owner", "Administrator", update_modified=False)`. That is `employee_photo._store` (`employee_photo.py:231-245`, read) **minus** `attached_to_doctype`, `attached_to_name` and `attached_to_field`. It is **not** `create_attachment_copy`.

**Why not `create_attachment_copy`.** Its signature requires `attached_to_doctype` and `attached_to_name` and sets both (`file.py` `create_attachment_copy`, read). That puts the copy on `Employee` - the exact thing the door must avoid. It also sets `copy_from_existing_file`, and `before_insert` then returns **before** `save_file` and `validate_duplicate_entry` (`file.py`, `before_insert`, read), so the new row's hash is whatever the source row held. If the source hash is empty the copy has none. That is the silent-loss shape OPS-1 warns about.

**Why `content=` is safe.** `before_insert` calls `save_file(content=...)`, which computes `content_hash = get_content_hash(bytes)` on every path (`file.py:~822-842`, read) and looks for another row with the same hash and `is_private`. If one exists and its file is on disk, the new row reuses its `file_url` and **writes no new bytes**. If none exists (an old invite row with no hash, or a hash that differs), the new row **writes its own bytes**. Both ends are safe. The only unsafe shapes are a copy with an empty hash, which a `content=` insert cannot produce, and `ignore_duplicate_entry_error`, which I will not set.

**Why the 45-day delete keeps the bytes.** `_delete_file_on_disk` removes bytes only if the row being deleted has a hash **and** no other `File` row holds the same hash (`file.py:~609-622`, read). The joiner purge deletes through `frappe.delete_doc("File", ..., delete_permanently=True)` (`alvoraa_joiner_submission.py:249`, read), which reaches it. Our copy's row holds the hash, so the bytes stay. A test proves it (below).

**The details that bite, each proven by reading:**

| Detail | What I do |
|---|---|
| `get_content()` with no argument decodes binary files lossily (`file.py:697-731`; `employee_photo._raw_bytes` documents a live bug from it) | Read with `.get_content(encodings=[])` |
| `frappe.get_doc("File", {"file_url": url})` picks an arbitrary row when two rows share an address (081 found this: `expense_evidence.upload_evidence` comment) | Read the invite's file **by its `File` name**, taken from `joiner_public._my_files(submission)`. Never by address |
| The invite's file name is `joiner-<row>-<type>[hex6].<ext>` and `joiner_public._is_the_file_for` already matches it exactly | Reuse `_my_files`, `_document_types`, `_is_the_file_for`, `_is_ambiguous`. Add no second parser |
| `owner` is overwritten on insert (`document.py:804-808`) | Reset to `Administrator` after insert. The test asserts the stored owner |
| `validate_private_file_access` (new in 16.33) refuses an insert that carries a `file_url` of a private file the caller may not read (`file.py:212-240`) | A `content=` insert has no `file_url` at that point, so it passes. Another reason not to insert by address |
| `strip_exif_data` runs on JPEG content (`utils/image.py:25-45`) but returns the bytes unchanged when there is no EXIF; the joiner page already re-encodes and strips images (`joiner_public.py:~685`) | The copy's hash should equal the invite's. **Inferred.** The test oracle is "hash not empty **and** the bytes survive the invite's deletion". Equality is asserted only on a fixture with no EXIF |
| The 081 sweep deletes unattached private files whose name starts `bill-`, `dayfix-` or `register-` (`expense_evidence.py:956`) | Our name prefix is `empdoc-` (proposed). A test asserts it matches none of the three. I found **no other sweep**: nothing in `frappe/hooks.py` `scheduler_events`, and a grep of `delete_doc("File"` in `frappe`, `hrms`, `alvoraa_portal`, `alvoraa_goals`, `erpnext` finds only attached-file deletes. OQ-5 is answered, with those places named |
| A failed insert must not leave a half-copied row | `frappe.db.savepoint(...)` per file and `frappe.db.rollback(save_point=...)` on failure. `frappe.db.savepoint` exists (`database.py:1219`) and `punch_fix.py:1594` uses it. A failed file reports "Could not copy" and the link still completes (AC-7) |

**How the test proves it (AC-3 and OPS-1).** Build an invite with three files the real way (a `File` insert with `content=` attached to the submission, as `joiner_public.py:~699` does). Link it. Run `delete_the_documents(<invite>)`. Assert, for each copy: the row exists, `content_hash` is not empty, the file is on disk (`os.path.exists(f.get_full_path())`), and `get_content(encodings=[])` equals the original bytes. **Break-it:** set one copy's `content_hash` to NULL with `frappe.db.set_value` **before** the delete. The test must go red because the bytes are gone. I commit before I break, as the rules say. Then run the same test on the production image.

---

## 5 · Where the copies live, and the door

**The home.** A private `File` with **no parent** and owner `Administrator`. No new DocType, no new app. The spec's choice (7.3) stands. What I verified:

- **Per-file check.** For a non-owner with no share, `File.has_permission` ends at `return False` when the file has no parent (`file.py` `has_permission`, read; unchanged in 16.35.0). Priya, Arjun and a peer fall through to that line once the owner is `Administrator`.
- **List check.** `get_permission_query_conditions` shows an unparented private file only to its owner (read; the branch is the same in 16.35.0). Arjun's `/api/resource/File` list will not include it.
- **Employee save does not re-attach it.** I looked for this because Frappe has an `on_update` hook, `attach_files_to_document`, that **creates an attachment** for any Attach field whose value is a private address (`file/utils.py:312-372`). It reads only the saved document's own top-level Attach fields (`doc.meta.get("fields", ...)`, line 319), not child-table rows. `Employee Document.attachment` is a child field, so the hook skips it. **Proven by reading; the test saves the Employee after the copy and asserts no `File` has `attached_to_name` = that Employee for the address.**
- **No timeline comment.** An attached file adds an "Attachment" comment holding the file's address to the Employee's timeline (`file.py` `create_attachment_record`). An unparented file adds none. A small gain.

**What the spec missed (section 0, item 3).** A request for `/private/files/<name>` is allowed if **any** `File` row with that address passes (`find_file_by_url`, `file/utils.py:452-465`). While the invite's file exists, that row is attached to `Alvoraa Joiner Submission`, which **HR User, HR Manager and System Manager** can read (permissions in `alvoraa_joiner_submission.json`). So the address stays open to HR User for the invite's 45 days (longer under a legal hold).
- Not a new exposure: HR User can open the invite's files today.
- It means DEC-3's "HR User may not open copies" is true of the **portal** from day one and of the **address** only after the invite's files go.
- **The door test therefore runs twice**, with an HR User session added as a recorded finding: (a) with the invite's file still present, (b) after `delete_the_documents`. Arjun, a line manager, a peer and an employee of another branch are refused in both. HR User is expected to be allowed on the address in (a) and refused in (b). The finding goes in the notes. It is not a defect to fix here.

**Same bytes elsewhere (E18).** If a legacy Desk attachment already holds identical bytes, the copy shares that file's address and that other row's door applies to those bytes. No new exposure; the test uses distinct bytes so a shared hash cannot hide a refusal.

**Building the door first.** Stage 0 below. I write only the core: `store_a_copy(content, file_name)` (insert plus owner reset), the `has_permission` veto, and the real-HTTP test with four sessions and three routes. I run it on a fresh site on the production image. **If any of the 12 refusals fails, I stop and ask before proposing any DocType.** The spec's fallback is a new DocType; I will not build it without your yes.

**What HR sees.** The Desk Attach link on a copied row is refused for every HR user, because the owner is `Administrator` (AC-26). The portal reader is the way in. The release note says so (AC-85).

---

## 6 · Sequencing and stages

The spec's order is right: **A, then D, then B, then C**. Part A is load-bearing: the three DTC legal holds do not come off until the copy has been read back.

| Stage | What | Gate to leave it |
|---|---|---|
| **0 - proof, on my own stack, nothing shipped** | Own Docker stack from this worktree on the 16.35.0 image (`shared-bench-cannot-test-a-branch` memory: `hrlocal-bench` mounts the stale main checkout, so it cannot test this branch). Fresh site. Door test (AC-18, 19, 22). Copy-survives-delete (AC-3). Delete veto (AC-23). **Time the 6-file copy.** | All green, and the break-it for each seen red. If the door fails: **stop and ask** |
| **1 - Part A** | The copy at hire; the confirm and result screens; the HR reader path; the employee reader; the joiner-page sentence; `zip_files` closed; the HR bell wording (AC-121). Includes the D12 server rule and the delete veto, because they share the safe home | Local tests green; reviewer and security verification; **you say push to dev** |
| **1b - the three DTC invites** | A procedure, not code: one at a time, read back before each hold is lifted (AC-38 to AC-42). Aadhaar invites stay held until counsel's letter is on file (AC-39) | **Your go** to read DTC (OQ-1: are any already "Made an employee"?). Counsel's written confirmation |
| **2 - Part D** | Employee upload endpoint; expiry-job fixes (AC-96, 100, 101, 104); chase **built and switched off**; the "Pending for you" part | Same gates. The chase counts only until a System Manager sets the switch (AC-109, 113) |
| **3 - Part B** | Two settings, two panels, the record, the readers, the private-read log | **Does not ship to a tenant** until C2 (counsel), C3 (the accountable person), C4 (DPIA) and the 5-person test (AC-123) are done. I can build it locally before then. `product-context.md:177` still reads `TODO` for the named owner |
| **4 - Part C** | Count-only retention pass. The delete branch only if you keep it (section 11) | Last, because it needs the rest |

**D14's two hard gates at the end of the build** (`00-decisions.md`): the fifteen undrawn sentences (W1 to W15) need your reading before any screen carrying them ships, and the named compliance owner is still `TODO`. I treat both as stop signs, not notes.

---

## 7 · Every caller I grepped

Searched `*.py`, `*.js`, `*.html`, `*.json`, `*.txt` under the worktree, minus `node_modules`, `docs/` and other worktrees. Counts are of files, then lines where it helps.

| What changes | Production callers | Other references (tests, scripts) | Effect |
|---|---|---|---|
| `attach_document` (`employee_documents.py:160`) | **1**: `hr_api.py:4206` | tests: `test_employee_documents.py` lines 150, 153, 155 (3 calls) | Signature unchanged; one new refusal for `Received`/`Verified`. Existing 3 calls use a `Pending` row and still pass |
| `attach_my_document` (`hr_api.py:4199`) | **1**: `portal.js:5242` | none | **Removed**; replaced by the new endpoint |
| `get_my_documents` (`hr_api.py:4157`) | **1**: `portal.js:5174` | `tests/measure_076.py` (2 lines), `scripts/browser_check_home_076.js:137` (a stub) | Adds `has_file`, drops `attachment`, `can_upload` becomes the predicate. The two non-product references are measurement scripts. The browser stub returns a fixed object and needs the new keys |
| `can_upload` (`hr_api.py:4192`, `portal.js:5189`) | 1 + 1 | none | Replaced by the predicate |
| `link_the_employee` (`joiner_to_employee.py:145`) | **1**: `alvoraa_joiner_submission.js:291` | `test_joiner_to_employee_082.py` (23 calls), `test_joiner_098_photo.py` (2) | Return dict gains per-file outcomes; **`documents_left_behind` stays** so the 25 test calls keep their keys. Spec AC-13 says the screen shows counts from what happened |
| `expire_documents` (`employee_documents.py:224`) | **1**: `hrms/hooks.py:353` (cron `0 3 * * *`) | `test_employee_documents.py:139` | Adds the child-row `modified`, the one log line, scoped notices. **The existing test at lines 137-143 asserts the employee gets a `Notification Log` row** - see Q3 |
| `_notify` (`employee_documents.py:261`) | **1** (inside `expire_documents`) | via the test above | Recipients narrowed to HR in scope |
| `validate_documents` (`employee_documents.py:~87-117`) | **1** hook: `hrms/hooks.py:257` (Employee `validate`) | `test_employee_documents.py` | One change: keep `verified_on/by` on `Expired` (AC-100). Runs on every Employee save |
| `open_employee_document` (`employee_documents_read.py:137`) | **1**: `portal.js:14857` | 6 test files, `portal_faces_078_test.js` stub | HR set skips the "ticked" check; the five checks keep their order |
| `get_employee_documents` (`employee_documents_read.py:90`) | **1**: `portal.js:14801` | `test_company_scope_078.py`, `test_employee_documents_078.py`, JS test | HR set lists every row with a file |
| `personal_details` (`leaver_report.py:77`) | **2**: `hr_api.py:1391`, `hr_api.py:1663` | `test_leaver_report_089_qa.py:201` | Writes the private-read log row when a private field is returned |
| `get_positions_profile` (`positions_profile.py:~95`) | **1**: `portal.js` | `test_company_scope_078.py` (6), `test_mini_profile_078.py` (12), `test_leaver_report_089_qa.py` (1), `portal_faces_078_test.js` (8) | Same log row |
| `set_cover_setting` (`settings.py:444`) | `people_settings.set_people_setting`, `portal.js` (1), `settings.py` itself | `test_joiner_079.py` (6), `test_leaver_report_089.py` (9), `_qa.py` (5), `test_org_access_settings_012f1.py` (6), `hrms/.../test_cover_policy.py` (1) | I add **optional keyword arguments** only, so the ~27 test calls and both product callers are unaffected |
| `position_readers` (`people_settings.py`) | **3** uses in `people_settings.py` | `test_people_settings_078.py` (1) | **Moves** to `hrms` (section 8, Part B) so the setter can count the audience itself. I update 3 + 1 references. No shim |
| `MANAGER_SEES_FIELDS` / `POSITIONS_PROFILE_FIELDS` / `NEVER` / `is_denied` (`people_fields.py`) | `people_settings.py`, `positions_profile.py`, `portal.js` | 5 test files for the two lists; **3 test files call `is_denied`** (`test_alternative_number_080`, `test_my_photo_078`, `test_second_emergency_contact_495`) | Moving three names out of `NEVER`. **Not read yet:** whether those 3 files assert that `date_of_birth`, `personal_email` or `permanent_address` are denied. If so I update them, with a note |
| `joiner_housekeeping.run_daily` | `alvoraa_portal/hooks.py:~750` (daily) | `test_joiner_098_pins.py` and others | A sixth key, last, with its own try/except |
| `override_whitelisted_methods` dict (`alvoraa_portal/hooks.py:1043`) | n/a | n/a | Two new entries. **Both** `frappe.core.api.file.zip_files` **and** the legacy `frappe.core.doctype.file.file.zip_files` (Frappe's own hook maps the second to the first, but `override_whitelisted_method` looks up one name once, `frappe/__init__.py:1577-1580`; our entry is the last, so it wins). The spec says "an entry". **A test calls both names over HTTP** |

**Not found / limits of the search.** I searched file types listed above. I did not search `.md` or generated assets for these names, and I did not read the Desk-side JS test fixtures beyond the names above.

---

## 8 · Strategy by part - rung of the cost ladder, and why each cheaper rung was rejected

**Ladder (`no-over-engineering.md`): already there, configuration, customisation, new code, new DocType, new app.** No part needs a new DocType or a new app (SEC-13). Everything below is **new code** unless I say otherwise; configuration was rejected because nothing in Frappe copies a file between records, emails by child-row status, or narrows `File` deletion.

### Part A - the copy at hire (US-1 to US-7, AC-1 to AC-42, AC-121, AC-122)

| Change | File | Rung and why |
|---|---|---|
| `store_a_copy`, then per-file copy inside `link_the_employee`, before `doc.save()`, with a savepoint per file; checklist row set `Received` (never `Verified`); extra row appended for a type not on the checklist | `joiner_to_employee.py` | Extend the existing function. It already copies the photograph this way and must "not block a hire" |
| One read-only whitelisted endpoint for the confirm dialog: the person's designation, branch, joining date and every file by checklist name | `joiner_to_employee.py` | **New, small.** The Desk dialog (`alvoraa_joiner_submission.js:~265`) is a `frappe.warn`; it today reads only `employee_name`. AC-10 needs the file list **before** the write. A client-side parse of file names would be a second copy of `_is_the_file_for`. POST, rate limited like its two neighbours |
| Dialog and result text | `alvoraa_joiner_submission.js` | Extend. Replaces the sentence "documents are still on this invite and have NOT moved" (lines 311-315), which becomes false |
| The delete veto | `alvoraa_portal/hooks.py` + a function | Section 2.1 |
| HR set opens any copy; the ticked-type check applies only to non-HR readers | `employee_documents_read.py` | Extend. One module constant for the role set (AC-25), tested with a table over every endpoint |
| Employee reader `open_my_document(row)` (proposed) | `employee_documents_read.py` | **New, 15 lines**, separate from `open_employee_document`. I keep the Positions function's five ordered checks free of an "own row" branch. Never writes an access-log row for her own (AC-20) |
| `get_my_documents` stops returning `attachment` | `hr_api.py` | Extend. 2 reads |
| `zip_files` refusal | `alvoraa_portal/hooks.py` + a function | Existing pattern, two keys |
| HR removal `remove_employee_document(row, reason)` (proposed) | `employee_documents_read.py` or a sibling | **New, small** (DEC-8). **[Corrected 8 Dec 2026]** The reason goes in a read-only `reason` field on the access log, readable by HR Manager and System Manager only. It was first specified as a Comment on the Employee — that is an unscoped store, so the manager, a peer and the employee could all read it. A test found it; review did not. See the corrections table in `02-functional-spec.md` |
| `joining.html` sentence; HR bell wording for hired invites | `joining.html`, `joiner_housekeeping.py` | Configure (copy) |
| New `source` options on the access log (`Employee document removed`, `Private detail`, and `Employee documents purge` only if kept) | `Alvoraa Photo Access Log` JSON | Edit an existing Select. Needs `bench migrate` (your approval) |

**Time to copy.** The spec's "5 s for 6 files of 3 MB" is a proposal with no budget row. I will **measure it at Stage 0** before I say it. `[ASSUMPTION]` it is dominated by reading 18 MB and by up to 6 hash lookups.

### Part D - the employee's upload, the expiry fixes, the chase (US-14 to US-19, AC-86 to AC-116)

| Change | File | Rung and why |
|---|---|---|
| `employee_can_act(...)`, the one predicate; `attach_document` calls it | `employee_documents.py` | Extend (`OPEN_STATUSES` is already exactly D12's three states, line 18) |
| New upload endpoint `send_my_document(row, file)` (proposed). Order: caller's own row, lock the row `for_update`, `employee_can_act`, decode and size and type by first bytes, then write the `File`, then `attach_document` | `hr_api.py` | Extend, modelled on `expense_evidence.upload_evidence` (base64 string in a normal POST; magic bytes; no `frappe.db.commit()` inside, with the reason written there). **I write a small decoder here and do not import `expense_evidence`'s**, whose caps (1 to 3 MB) are tuned for bills. It is the third copy of "magic bytes then size" (photo, evidence, this). I am **not extracting** it: that would edit two other slices' files. Said so, so the owner can ask |
| 5 MB, JPEG, PNG, PDF | same | nginx allows 50 MB (`deploy/nginx.conf:176`), so a 5 MB file as a 6.7 MB base64 string fits. Site ceiling is 25 MB, not changed (slice 081 learned a site value breaks other uploads) |
| Rate limit | same | `field_app_limits._limited`. **It takes one window per decoration** (`field_app_limits.py:59`). 10 an hour is one decorator. The 30-a-day half needs a second decorator and a new key constant in that shared file. I recommend dropping it (section 11) |
| Store the upload with owner `Administrator`, private, unparented | same | Section 4 |
| Replace keeps `earlier_copies` | `Employee Document` JSON (2 new fields) + `attach_document` | **New field, 1 (JSON text).** Rejected cheaper rung: `remarks` (the employee reads it). **Trap:** `read_only` and `hidden` do not stop a save from changing a field (memory note `frappe-read-only-not-enforced-on-save`; **not re-read this session**). A person with Employee write could point an entry at another employee's copy. So **the reader never trusts a name in `earlier_copies`**: it opens the entry only if the `File` is private, unparented, owned by `Administrator`, and its `file_name` starts `empdoc-<this employee>-`. Our code sets that name; HR cannot rename an `Administrator`-owned file. Test: a forged entry naming another employee's copy is refused |
| Upload clears a past `expiry_date`, so 03:00 cannot flip the row back | `attach_document` | AC-96. The loop is proven by reading lines 169-176 and 230-236: `attach_document` leaves `expiry_date`, and `expire_documents` selects `expiry_date < today AND status in (Received, Verified)` |
| Keep `verified_on` and `verified_by` on `Expired` | `validate_documents` | AC-100 |
| 03:00 job: stop `update_modified=False` on the child row, one log line of counts, HR notices scoped | `employee_documents.py` | Extend. Scope by `access.permitted_employees(hr_user)` **once per HR user** (`access.py:347`, one query each), then a set intersection. That is M queries for M HR users, not E x M |
| The chase: own cron `0 9 * * *`, one digest per employee, `last_chased_on` stamp, a commit per employee, **off** until `alvoraa_document_chase_on` is 1 | `employee_documents.py`, `hrms/hooks.py` | New code. Rejected cheaper rungs: `Notification` doctype rules (cannot filter on a child row's status per employee, cannot stamp); a `ToDo` (a Desk object; `leaver_report.py:5-19` explains why it is wrong for this) |
| "Pending for you" | `inbox_api.py` | Extend: one new `Part`, derived on every call, **no stored task**, nothing to invalidate. `PARTS`, `ROW_KEYS`, `parts()` and the nav total (`get_nav_counts`, which today sums approvals, policies and my requests) all change together, and `parts()` raises `PartDefinitionError` if they disagree (line 1187), so a mismatch cannot ship quietly. With the switch off it counts 0 with **no query** |
| New settings keys: `alvoraa_employee_document_years`, `alvoraa_document_chase_on` (names are the spec's proposals) | `settings.py` | Configuration. Each goes into `DEFAULTS`, `ACCESS_GRANTING`, `RULE_FOR_KEY`, `LABELS`; the setter range-checks. The Org Setup page lists every key in `DEFAULTS` (`get_cover_settings`, `settings.py:~430`, read), so **no screen is built**; the System Manager sets the chase switch there. Also added to `people_settings.set_people_setting`'s allowed tuple only if it must be set from the People card (not needed) |

**One new thing nobody asked, which I will build:** `get()` in `settings.py` calls `float(raw)` on a stored value and **raises** on garbage, which would break the whole Org Setup list. The retention pass reads the raw `DefaultValue` itself and fails closed (AC-79), never through `get()`.

### Part B - the two visibility settings (US-8 to US-12, AC-43 to AC-75)

**The strategy is shaped by the finding in the brief.** Both readers use `frappe.db.get_value`, which reaches the query builder with `ignore_permissions=True` as default (`leaver_report.py:88`, `positions_profile.py:115`; `database.py:660-676` passes no override; `query.py:233` default; **same on 16.35.0**). The lock they bypass is ours: `employee_field_rights.py` `LEVEL_1` (line 66, 13 names) is re-applied on every migrate.

**What I plan, and where I differ from the spec.**

1. **Under D14's default the readers do not change their database call.** The control is the allow-list: `ctc`, `bank_ac_no`, `pan_number` are not on it, and both readers intersect with it again (`leaver_report.py:85`, `positions_profile.py:104`), so a value written straight into `DefaultValue` still returns nothing. **SEC-2 is met by exclusion, not by changing the reader**, and SEC-3 (fail closed on a level-1 tick) is met by the setter's refusal by name (AC-56). I read the spec's AC-64 break-test ("put the readers back on `db.get_value` with no filter") and it **would not go red**, because they already are. I will break a different thing: add `ctc` to the allow-list and the test must fail. `people_fields.py` has a stale docstring ("a permlevel cannot refuse a READ ... ticking `bank_ac_no` ... would simply work") that was true before ALV-215 and is false for level 1 and 3 now. I will correct it in the same change, because AC-68 already requires false sentences to go.
   - **If you answer "P" later** (a tick overrides the lock), reader changes **are** required, they are a separate piece of work, and they must be proven on 16.35.0 first.
2. **The six names.** `PRIVATE_FIELDS = (personal_email, permanent_address, date_of_birth)` under D14. The three level-1 names stay refused. A pinning test ties the withheld set to `employee_field_rights.LEVEL_1`, because `hrms` must not import `alvoraa_portal` for a rule (`settings.py` comment on `LEAVER_WRITERS`).
3. **Where the audience count must live.** Spec 7.6 says the `audience` is read "on the server at Save". But `position_readers()` is in `alvoraa_portal/people_settings.py`, and the setter that writes the `Version` row is in `hrms` (`settings.py:628-639`), which must not import the portal. If the portal wrapper computes the count and passes it in, then `set_cover_setting` is whitelisted and a System Manager could post any number into **her own audit record**. So **both counts move into `hrms`**, next to `eligible_confirmers` (`settings.py`), which already exists for exactly this reason ("Three reads, whatever the headcount"). `people_settings` imports them back (portal to hrms is the allowed direction). Callers of `position_readers`: 3 uses plus 1 test, updated, no shim.
4. **Setter gets optional arguments.** `warning_version`; it recounts, refuses once on a mismatch (AC-51), and writes `audience`, `private_added`, `warning_version` into the same `Version.data` JSON **before** `set_default` (the order already there, `settings.py:628-639`). No new table. A tick with no current `warning_version` is refused with nothing written (AC-53).
5. **The private-read log fails closed.** The spec says a failed log insert does not stop the read (AC-65, copied from the photo log). For a private **field** that makes the card's promise "each time someone opens one, it is recorded" silently false. **I propose:** if the row cannot be written, the response still carries everything **except** the private fields. About 3 lines. This follows the rule "fail closed on anything about a person". It is a difference from AC-65; **Q4**.
6. **Reader reach.** `date_of_birth` (level 2) and `personal_email`, `permanent_address` (level 0) are readable by every role that reads Employee. At DTC the Positions readers named in the spec are `HR Manager` and `System Manager`, which both read Employee, so I agree the Positions tick "moves an exposure" rather than creating one. **Inferred**; it stops being true the day a tenant gives Positions read to a role without Employee read. The panel already shows the roles and the count, so the wording stays honest.
7. Warning wording is **fixed strings, version-stamped** (`warning_version`), and the panel never reads an Employee for its examples.

### Part C - the clock (US-13, AC-76 to AC-85)

- **Count only**: a sixth step in `joiner_housekeeping.run_daily` (it keeps its own try/except; `run_daily` has none per pass, so a bug here must not stop the 45-day pass), one log line of counts, no names. `relieving_date` is read from `Employee` (a level-2 field the readers already use). An Employee with no `relieving_date` is never counted. A garbage or missing setting makes it do nothing and say so (opposite of `_days`, which falls back to 45 - right for 45 and wrong here).
- **The delete branch, its switch and the Employee hold (`[IF KEPT]`)**: built last, only if you say keep. See section 11.

---

## 9 · How I will prove it (tests that can fail)

Every test is shown red once, with the fix undone, **after a commit** (the rule: `git checkout --` takes the fix with it otherwise). Tests run on an empty site (ALV-470). The door and copy tests run over **real HTTP** and on the **production image**. Tests are named so a bad merge that drops the feature fails CI.

| Feature | Test (new file `test_slice_100_*.py`, one per part) | Break-it |
|---|---|---|
| Door, 3 routes x 4 people, twice (invite present; invite deleted) | AC-18 | attach the copy to `Employee` instead: Arjun must get through on 2 routes (AC-19) |
| Copy keeps its bytes | AC-3 | NULL the hash |
| Owner is `Administrator`, no `attached_to_*`, private | AC-4, 93 | leave the owner as the session user |
| Never delete (new, upload, legacy shape) | AC-23 | remove the hook |
| D12 on the server, 5 statuses x `collect_from` x active/left | AC-86 to 88 | a sixth status; a copy of the old `attach_document` |
| Refused upload writes nothing | AC-89: `File` count before = after, for 4 refusal kinds | put the write before the check |
| 03:00 does not flip a renewed row | AC-96 | restore old `attach_document` |
| `verified_*` kept on `Expired` | AC-100 | restore old lines |
| Scoped notices | AC-104 | restore `_notify` |
| Chase filter and idempotence (kill at 10 of 30) | AC-105, 110 | drop the stamp |
| Inbox part count equals list length; nothing stored | AC-106 | |
| Visibility: two keys independent; allow-list; level-1 name refused | AC-43, 55, 56, 61 to 64 | add `ctc` to the allow-list (**not** AC-64's wording; section 8) |
| Version row before `set_default`, same transaction | AC-52 | make the Version insert raise |
| Audience count definition (5 seeded managers, A=2, R=7) | AC-50 | `count(distinct reports_to)` |
| Retention count | AC-76 to 80 | |
| `zip_files`, both method names | AC-33 | remove one entry: the other name must still be refused |
| String tests (no "hidden", "protected", "secure", "consent") | AC-17, 36, 60, 75 | |
| No new guest route, no new role | AC-117 | |

**Then:** the reviewer (strong model) and a separate security verification, because this is Tier 1. A test engineer writes the full permission matrix; I write the pins for my own changes.

---

## 10 · Impact across modules, personas, HRMS domains

**Cross-module (searched; counts above).**

| App | Touched | How |
|---|---|---|
| `hrms` | **Yes** | `employee_documents.py`, `Employee Document` JSON (2 fields), `settings.py` (3 new keys, audience counts moved in), `people_fields.py`, `hooks.py` (cron + nothing else) |
| `alvoraa_portal` | **Yes** | the files in sections 7 and 8, `hooks.py` (File `has_permission`, two `zip_files` entries), `Alvoraa Photo Access Log` JSON, `joining.html`, `portal.js`, `alvoraa_joiner_submission.js` |
| `erpnext` | No source change | `Employee` fields read only |
| `frappe` | **No source change** | read only. If a change to upstream ever looks needed I stop and escalate |
| `alvoraa_goals` | **No** | `ctc` is never shown by default (D14), nothing in goals or compensation is read or written |
| New app / DocType | **No** | |

**Personas.**

| Persona | What changes |
|---|---|
| **CXO** | Nothing visible. A CXO-style System Manager opens any copy in scope (logged) |
| **System Manager (Neha)** | Chooses managers' and Positions readers' views (two settings, two panels, a record); sets retention years and the chase switch; may still bulk-download (DEC-10) |
| **HR Manager (Meera)** | Links with a named, file-by-file confirm; opens any copy in scope, one at a time, logged; removes a wrong or extra document with a reason; stops getting every company's expiry notice; **cannot** change either visibility setting; cannot open a copy in Desk |
| **HR User** | Unchanged in the portal (still refused by `_require_hr`). **Can still fetch an invite's file by address for up to 45 days** (section 5) |
| **Line / store manager (Arjun)** | Sees only ticked fields of direct reports; **never** a document image (D11); each private read is logged; no new bulk access |
| **Positions reader** | Sees ticked fields and ticked document types in scope |
| **Employee (Priya)** | Sees what is held, for how long, who can see it; may send a document only in the three open statuses; cannot delete; leavers get nothing |

**HRMS domains.** Onboarding (joiner to Employee), Employee documents, org structure (`reports_to` for the manager count), the leaver clock (`relieving_date`). **Not touched:** leave, attendance, payroll, appraisals, goals. Nothing posts to payroll.

---

## 11 · What I would drop, and my own subtract pass

**I agree with all four drops in `02-functional-spec.md` section 0:**

1. **The delete branch of Part C, its second switch and the Employee hold.** Agreed, with this reasoning. DTC went live in October 2026, so nobody can be five years past exit before 2031 (the spec's date; DTC's live date is a **memory note, not re-read**). The branch would sit untested for four years and could delete identity documents on its first real night. A hold with no job reading it is a status nothing reads. **DEC-11's default says "kept", and D14 says defaults.** So: I build **C1 (count only) first and stop**, then C2 (delete, hold, switch) in its own commit, last, easy to revert, **only if you say keep**. I would not.
2. **The per-employee cap of 10 files** (DEC-19). Agreed. After an upload the row is `Received` and locked.
3. **A `Notification Log` bell row for the chase** (OPS-35). Agreed: the derived item cannot linger.
4. **The employee's pre-expiry email** (DEC-21). Agreed in principle, **but see Q3**: it is not the only employee notice that disappears.

**My own subtract pass. What I would also cut:**

| Cut | Why | Your call |
|---|---|---|
| **The 30-a-day upload limit** (half of DEC-23) | Needs a second decorator and a new key constant in the shared `field_app_limits.py`. 10 an hour, 5 MB, the status lock and "a refused call writes nothing" already bound abuse; a successful upload locks the row | Say yes and I build 10 an hour only. Default under D14 is both |
| **Two new keys' UI** | Not built. They appear on Org Setup through `DEFAULTS` and `LABELS` | already cut |
| **A `portal.js` thumbnail or preview of documents** | not asked | not built |

**What I kept after challenge:** `earlier_copies` (without it "HR sees both" has no source; it needs the file-name guard in section 8), `last_chased_on` (a re-run double-sends), the private-read log (the panel promises it), HR removal (the card says "ask HR to remove it"), the one read-only endpoint for the confirm dialog (AC-10 cannot be met without it).

**Removed from my own first idea:** a copy-retry button for HR, a background job for the copy, a cache for the audience counts, a second `File` per upload, and an `on_trash` hook for delete (section 2.1: wrong event). **Removed nothing else; I added nothing the spec did not ask for except the delete veto, the two `zip_files` keys, the file-name guard on `earlier_copies`, and the fail-closed private-read log, each argued above.**

---

## 12 · Disagreements and corrections to the spec (so none is a surprise)

| # | Spec says | I found | What I do |
|---|---|---|---|
| 1 | 7.3: a preset `owner` is kept on insert `[ASSUMPTION]` | **False**: `document.py:804-808` | Reset owner after insert, on both paths |
| 2 | 7.3: the gate ends at the parent's read | It also **ORs across every `File` row sharing the address** (`file/utils.py:459-465`) | Door test twice; HR User recorded as a finding |
| 3 | AC-1: copy's hash equals the invite's | True when there is no EXIF (inferred); otherwise the copy owns its own bytes, which is also safe | Oracle: hash not empty and bytes survive; equality only on a clean fixture |
| 4 | AC-23: Priya cannot delete, owner `Administrator` | Does not cover legacy files or any file attached to her Employee | One `has_permission` hook (2.1) |
| 5 | AC-64: break-test puts readers back on `db.get_value` | Readers already use it; the allow-list is what refuses | Different break (section 8) |
| 6 | AC-65: a failed log row does not stop the read | For a private field that makes the panel's promise false | Fail closed (3 lines); Q4 |
| 7 | Spec 4: "`_notify` emails every HR Manager" | It also mails and bells **the employee** (`employee_documents.py:275`), and a test pins the employee's bell (`test_employee_documents.py:~143`) | Q3 |
| 8 | G15: "an entry" in `override_whitelisted_methods` for `zip_files` | Two names reach it | Two entries, tested over HTTP |
| 9 | 7.6: the count is "read on the server at Save" | The code that counts is in the portal, the setter is in `hrms` | Move the counts into `hrms` |
| 10 | 7.1: `earlier_copies` is `hidden` and `read_only` | That does not stop a save changing it (memory note) | The reader verifies the file name |
| 11 | `people_fields.py` docstring (078) | Stale since ALV-215 for levels 1 and 3 | Corrected in the same change |
| 12 | OPS-7: typed details erased "the night after" the copy | The hired row is kept while the invite still holds files (`joiner_housekeeping.py:143-158`); they go after the invite's **own 45-day clock** | **I agree with the spec's correction.** Release note |
| 13 | spec 10.2 / `joiner_to_employee.py` docstring | The comment in `_erase_the_redundant_copies` says "30-day document clock"; the code default is 45 | Left alone; named, not fixed |

---

## 13 · Verdict on the seven non-functional dimensions

| Dimension | Verdict | Reason |
|---|---|---|
| **Performance** | **Neutral, slightly worse when the chase is on** | The hire copy is a rare HR action: up to 6 reads and 6 inserts in one request, **not measured yet** (target in the spec: 5 s, a proposal). `get_nav_counts` runs on **every** portal load; the new inbox part adds **2 reads** per load **only when the chase switch is on**, and **0 queries** when off. The delete veto adds one string comparison to every `File` permission check. Audience counts: 845 ms cold, 6 ms warm for the Positions count on 411 users, 1.1 ms for the manager count (`07` section 2, measured on the local bench; not re-measured); read only when the card opens and at Save, **not cached** (a cached count would make the legal record wrong) |
| **Security** | **Improves, then widens by choice** | Closes: employee delete (2.1), employee overwrite of a verified document (2.2), orphan bytes on refusal (2.3), `file_url` of someone else's file (AC-94), bulk zip, unscoped expiry mail. Opens, by decision D5 to D10 and counsel's recorded disagreement: date of birth, personal email and permanent address become tickable; employees can upload; Aadhaar is copied unmasked. Every new endpoint checks the caller on the specific row server-side |
| **Reliability** | **Improves** | A savepoint per copied file; the link never fails because a file did; the expiry loop is fixed; the chase commits per employee, stamps `last_chased_on`, runs on its own cron line, and is off until a person turns it on; the retention pass has its own try/except. New risk: one more daily job and one more mail path (`mute_emails` is 1 at DTC: **memory note, not re-read**) |
| **Scalability** | **Neutral** | Every new query is bounded by one employee, one invite, or one HR user. The chase reads all rows once and groups in Python, so no N+1. Digest: one mail per employee a day, 9 at DTC today (the lead's figure, not re-queried), at most about 585. The delete branch, if kept, is batches of 100 |
| **Maintainability** | **Slightly worse** | Better: one predicate used four times; one role constant; counts in one place. Worse: the private-field subset is copied into `hrms` with a pinning test; three new settings keys; the third copy of the upload decoder; two stale comments to fix. The module name `joiner_housekeeping` is now wrong for retention (named; not renamed) |
| **Data integrity** | **Improves** | Bytes proven to survive the 45-day delete; hash never empty on a copy; D12 holds on the server; `verified_*` are no longer wiped; a renewed document no longer snaps back to `Expired`; every setting change has its record before it takes effect. **Risk:** restoring a backup brings deleted documents back (AC-85; backup facts are the owner's, DEC-13) |
| **Compliance / privacy** | **Improves in the parts counsel asked for; worsens where the owner decided otherwise** | Better: the 5-year clock exists as a count; the notice at collection changes in the same release; the chase is a nudge with no personal content; access to private fields is recorded. Worse, and recorded: managers may see tickable private fields; employees may upload; Aadhaar is unmasked. **Both counsel's advice and the owner's decision are on file and neither is to be quoted without the other** (`00-decisions.md`) |

**NFR numbers I will measure and report (`.claude/context/nfr-budget.md`, as quoted in the spec):** employee self-service action p95 under 1.5 s after the bytes arrive; the card on 3G p95 under 2.5 s with a skeleton in 300 ms; whitelisted call p95 under 500 ms (file streaming excluded). Worst-case volume designed for: 6 files per hire; 585 employees; first chase 226 documents and 9 people at DTC (the lead's figure, not re-queried).

---

## 14 · How each `SEC`, `PRIV` and `OPS` item is met (or why not)

"Met by" names the mechanism. "AC" is the spec's number. A row marked **not adopted** says why.

### SEC (01c)

| ID | Met by |
|---|---|
| SEC-1 one door | Unparented private `File`, owner `Administrator`, delete veto; the door test twice on the production image (sections 4, 5). **If it fails I stop** |
| SEC-2 reader honours levels | **Not adopted as a reader change under D14.** Met by exclusion: the allow-list; pinning test against `LEVEL_1`; stale docstring corrected (section 8) |
| SEC-3 fail closed on level-1 ticks | Setter refuses by name; pickers do not offer them (AC-56) |
| SEC-4 two keys, two records | Two existing keys stay separate; one `Version` row per key; `Version.docname` is the key |
| SEC-5 intersect again | Both readers keep their second `people_fields.allowed` call; the two sentences that go false are replaced (AC-55, 68) |
| SEC-6 confirm names person and files | The new read-only endpoint plus the dialog (AC-10); HR removal as recovery (AC-114) |
| SEC-7 one role set | One module constant, a table test over every endpoint (AC-25) |
| SEC-8 no payroll claim | String test (AC-36). A3 (payroll hold HR Manager at DTC) is a **memory note, not re-read**; no text claims otherwise |
| SEC-9 export routes | `zip_files` both names; File export is System Manager only already; `Employee Document.attachment` exports as an address that is refused (AC-34). **Release check:** read-only look at DTC's export rows (AC-37) needs your go |
| SEC-10 log every portal read | Existing log row per viewer per document per day; Desk and address routes closed or recorded as a finding, not logged |
| SEC-11 D12 on the server | Predicate inside `attach_document`; row lock in the endpoint (2.2) |
| SEC-12 only to one's own record | New endpoint takes bytes only, resolves the row from the caller's own Employee; generic `upload_file` stays open and is recorded (AC-95) |
| SEC-13 no new surface | **3 new whitelisted functions** (employee reader, HR removal, confirm preview), **1 removed** (`attach_my_document`), **1 replaced** (`zip_files`). No guest route, no role, no app. Counts of what actually exists are checked by AC-117 at review |
| SEC-14 five checks keep order | HR set skips only the ticked-type check, after scope (AC-28) |

### PRIV (01c)

| ID | Met by |
|---|---|
| PRIV-1 class, purpose, retention | The table in spec 18; the blank-category rule: a type with no category is treated as sensitive (`SENSITIVE_CATEGORIES` has no blank today, `people_settings.py:73`; AC-118 test fails first) |
| PRIV-2 Aadhaar unmasked, said plainly | Words on every screen; no masker; string tests. **Lifting a hold on an Aadhaar invite waits for counsel's letter (AC-39)** |
| PRIV-3 the record | `Version.data` extended, not a new table (DEC-4 default) |
| PRIV-4 own audience, own number | Two panels (spec 10.4); the count code in `hrms` |
| PRIV-5 5 years, count only | Setting 5 to 8; count pass |
| PRIV-6 hold on Employee | `[IF KEPT]`, last; custom field also added to `LEVEL_1` (spec 7.1) |
| PRIV-7 joiner notice | `joining.html` sentence (AC-32); counsel sees it (C6) |
| PRIV-8 filed documents added alongside | `earlier_copies`, unconditional (DEC-1 B) |
| PRIV-9 unlock recorded | Child-row `modified/modified_by`, one log line |
| PRIV-10 chase is a nudge | Digest names the **type** only; employee only; `_notify` not used; scoped HR notices |
| PRIV-11 no second copy, cache, export, AI | The diff is checked for each (AC-120); no cache of anything |
| PRIV-12 answer to a deletion request | Card words; HR removal with reason |
| PRIV-13 nothing promised to a leaver | `_get_employee` already refuses `Left` (`hr_api.py:305-313`); no "due to be deleted" line |

### OPS (07)

| ID | Met by |
|---|---|
| OPS-1 copy by `content=` | Section 4. Test with break-it |
| OPS-2, 18, 19, 20, 21, 22 retention job | Count first; garbage setting does nothing; own try/except, last; never touches audit rows. Delete, hold and the second switch are `[IF KEPT]` and last |
| OPS-3 hold on Employee | As PRIV-6 |
| OPS-4, 23, 24 backups | **Not mine to build.** Three numbers the owner writes down (DEC-13). The words "Then deleted." do not reach `main` until she has |
| OPS-5, 6, 9, 10, 11 the record | Same transaction, before `set_default`; never purged; `Log Settings` on each stack read before sign-off (AC-124b: **not checked**) |
| OPS-7 hired-but-kept | Agreed and corrected: the typed details go after the invite's own 45 days; release note |
| OPS-8 re-read on 16.35.0 | Section 3 done as far as reading goes; AC-124 run on the image at Stage 0 |
| OPS-12 own endpoint, status first | 2.3, AC-89 |
| OPS-13 5 MB and type by first bytes | Own decoder, JPEG, PNG, PDF |
| OPS-14 rate limit | 10 an hour; **the 30 a day is the cut in section 11** |
| OPS-15 where the file lands | Same safe home. **The cap of 10 files is not adopted** (DEC-19) |
| OPS-16 scanner | FYI only; none |
| OPS-17 disk | One `File` row and, when the invite's hash matches, no new bytes. "Keep the earlier file" adds about 3 MB per replacement (estimate, not measured) |
| OPS-25, 26, 27 export | Two `zip_files` entries; DTC rows read **only with your go**; the claim in AC-36's exact words |
| OPS-28, 29, 30 the three holds | One at a time, read-back first; Aadhaar holds wait for counsel; every hold that stays carries a review date |
| OPS-31 to 36 the chase | Filter by `employee_can_act`; digest; switch off by default; `last_chased_on`; derived task; own cron line; one log line |
| OPS-37 cap | DEC-6 default: **no cap, not built.** The count-only first run and the off switch are the brake |

---

## 15 · Risks and things nobody asked yet

1. **If the door fails on the production image I stop.** The only fallback is a new DocType and that is your call.
2. **A copy's address equals the invite's while the invite exists.** If anyone ever "tidies" the invite's file by hand, only the copy's row keeps the bytes. That is the design, but it means **no code may delete an Employee copy while treating the invite's as the master.** The HR removal text says that bytes stay until the invite's own clock when the invite still exists (section 4).
3. **The Desk Attach link on a copied row is refused for HR.** The release note says so.
4. **Existing files HR attached in Desk stay as they are** (DEC-22, about 995 at DTC: the lead's figure). The card's words say "recorded through this portal", never "only HR".
5. **The release needs `bench migrate`** (two JSON edits; a custom field only if Part C2 is kept). **Your approval first**, plus `bench clear-cache` after, plus `bench build` for `portal.js`. I run none of these myself.
6. **The first night after release, 03:00 will flip every `Received`/`Verified` row already past its `expiry_date`.** At DTC the count is unknown to me; the 7 December correction of 996 rows is already done (lead's note). AC-102's read-only count at DTC needs your go before the first run.
7. **Any test that sets `mute_emails` or sends mail** must not run against dev or DTC.
8. **A cached old `portal.js` page** will call the removed `attach_my_document` until reload; the new text for that error is in the spec's AC-94.
9. **`strip_exif_metadata_from_uploaded_images` on DTC and `allowed_file_extensions` in System Settings: not checked.** If the first is off, an employee's phone photo of a passport keeps its GPS tags (the setting's default is on in v16.33.1, `system_settings.json`).

---

## 16 · What I need from you

| # | Question | If you do not answer |
|---|---|---|
| **Q1** | **Approve this strategy** (including the delete veto, the two `zip_files` keys, the counts moving into `hrms`, and the AC-64 break-test change) | I write no code |
| **Q2** | **Part C's delete branch, hold and switch: keep or drop?** I recommend drop | Built last, off, easy to revert (DEC-11 default) |
| **Q3** | **Priya's expiry notice.** Today she gets a bell and an email when her passport expires; the spec drops it (DEC-21). Keep her bell row and narrow only HR's half, or accept that with the chase off she hears nothing? I recommend keeping her bell row; it is one line and today's behaviour | The spec's default: dropped; the existing test at `test_employee_documents.py:~143` changes with your word |
| **Q4** | **Private-field read log: fail closed** (withhold the private fields if the row cannot be written), or keep AC-65's "never stop the read"? | Fail closed |
| **Q5** | **Drop the 30-a-day upload limit?** | Build both |
| **Q6** | **Read-only look at DTC** for: any of the three invites already "Made an employee" (OQ-1), who holds `export` on Employee (OQ-2/AC-37), the count of past-expiry `Received`/`Verified` rows (AC-102). None blocks the build. All block release | Release waits |
| **Q7** | **Is anyone working in `release/088-alv436`?** It is the only branch that touches `hooks.py` and `portal.js` | I rebase and watch |
| **Q8** | May I create my own Docker stack from this worktree and the 16.35.0 image for Stage 0? (It is local, uses its own containers and site, and I stop and remove them when done) | Stage 0 waits |

**Not asked, because D14 already answered:** salary, PAN and bank are not tickable; the chase ships off.

**Gates I will not pass without you** (`CLAUDE.md` section 2): approval of this document before code; your word before any push to `dev`; your word before `docker cp`, `bench migrate`, `bench clear-cache`, `bench build`, any `scp` or any push.
