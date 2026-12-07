---
slice: 098-joiner-one-page-hr-user
artifact: 00-impact-analysis (step 1 of /slice-build; strategy for Surbhi's approval)
author: hrms-fullstack-engineer
date: 2026-12-06
status: PROPOSAL. No code written. Waiting for Surbhi's approval (step 3).
risk tier: 1 (who can see or change what; a login is created; identity documents; deletion; a patch that edits permissions)
read at: /Users/mac/hr-app (shared checkout, read only), branch dev, local HEAD 54218858.
         origin/dev is 19 commits ahead (b15b81d2). I read those diffs: see section 9.
Frappe source read: v16.35.0 inside the container alv097a-bench, read only (cat/grep/sed). Another session's container; I changed nothing in it.
Frappe-facing claims are labelled PROVEN (I read the line), INFERRED, or NOT CHECKED.
---

# 098 - impact analysis and strategy

## 0. Bad news first

1. **The spec's rule for "exact match on the stored file name" is built on a false premise, and it would delete the wrong thing or lose a file.** Q14 assumes Frappe keeps `File.file_name` as we set it. **It does not.** When a path already exists on disk and the bytes differ, Frappe rewrites the name and glues a 6-character hash straight onto the end of the stem, with no separator: `file.py:863-867` calls `generate_file_name(..., suffix=self.content_hash[-6:])`, and `utils.py:210-216` returns `f"{partial}{suffix}{extn}"`. PROVEN. So a retake of "PAN" is stored as `joiner-<row>-PANa1b2c3.jpg`, because the design stores the new file *before* it deletes the old one, and the old file's path still exists at that moment. A plain `stem + ".jpg"` equality check will not recognise any retaken file as sent. Section 6.1 gives the fix.
2. **A second new hole opens when HR User gets `write`.** The `user`, `employee`, `status` and `erased_on` fields are `read_only: 1`. In Frappe that is a display flag. I found no field-level `read_only` check in `model/document.py`, `model/base_document.py`, `client.py` or `desk/form/save.py` (PROVEN for those four files; INFERRED for the rest of Frappe). `end_the_sign_in` (`joiner_invite.py:~660-700`) disables **whatever account is named in `doc.user`**, deletes **all** its roles, clears its sessions and destroys its password. It never checks that the account is a joiner. So an HR User who can write a submission can set `user` to any account (a System Manager, the CXO) and press **Cancel this invite** (HR User is allowed by this very slice). HR Manager has the same hole today; this slice hands it to a lower role. 01c §8 item 4 noted that read-only fields are writable by API but did not follow it to this action. Section 6.2 proposes a 3-line guard. It needs Surbhi's yes because it is a change nobody asked for.
3. **The permission patch, as the spec words it ("write both tables"), can lock out every other role.** Frappe uses `Custom DocPerm` *instead of* the shipped rows as soon as **one** custom row exists for the DocType (`model/meta.py:640-651`, PROVEN). A patch that inserts an HR User row into `Custom DocPerm` on a site that has none would make System Manager and HR Manager lose their shipped rows on that DocType. The existing 079 patch never had this problem because it only *updates* rows that exist. My patch must write `Custom DocPerm` only where that DocType already has custom rows. The shipped rows travel in the DocType JSON. Section 6.3.
4. **A DocType JSON edit is skipped by `bench migrate` unless its `modified` stamp is newer.** `import_file.py:122-128`: if the file's `modified` is not later than the database's, the file is not imported (PROVEN). The Submission JSON says `2026-11-01 19:00:00`. If the engineer edits `legal_hold`'s permlevel and the new HR User rows but forgets to bump `modified`, nothing changes on any site and all the tests that read the JSON still pass. Both DocType JSONs (Submission, Access Log) need a bumped `modified`, and the release reads the live meta back (AC-24 already asks for this for `legal_hold`; I extend it to the Access Log option and the HR User row).
5. **Rolling back the image does not roll back the permissions, and with migrations off it does not roll back the DocType JSON either.** The `DocPerm` rows and the `legal_hold` permlevel live in the database. After an image rollback, HR User still holds `write` and `create`, and the *old* code lets HR User flip `legal_hold` (it was level 0) and still sees the old page. So the reverse step must restore **both** `DocPerm` and `Custom DocPerm` (the forward patch needs only `Custom DocPerm`, see 6.3). The spec says "reverse step" but not why both tables matter on the way back. Section 6.3.
6. **Shipping the server's format check (US-10) without the new page makes the joiner's experience worse, not better.** The old page's last card (`j4`) has no way back; a refusal names a field two cards away (`joining.html:244-249`, no back control; PROVEN by reading the card list). Server format checks belong in the same release as the page lines (US-11). That moves US-10's enforcement out of the spec's wave A. Section 8.
7. **Several existing tests will fail by design, not by accident.** Counted in section 10. The page tests that look for `j1`-`j4` ids and the words "Skip this" (`test_joiner_078.py:988-997`), and `test_bringing_it_on_the_first_day_is_a_real_answer` (`test_joiner_079.py:617`), assert the very behaviour this slice removes.
8. **I could not run anything.** No bench step, no test. This is analysis only. AC-29 (can a real HR User save the prefilled Employee at DTC?) and AC-41 (is the page four screens on a real phone?) are the two kill criteria and neither is checked. I recommend running AC-29 **before any code** (section 8, step A0).

## 1. What I read, and what I did not

Read this session, with the checkout and SHA named above:

- `joiner_public.py` (all 662 lines), `joiner_to_employee.py` (lines 100-218), `joiner_invite.py` (lines 60-160, 500-760, 840-901), `joiner_housekeeping.py` (grep), `employee_photo.py` (lines 40-70, 185-428).
- The Submission DocType JSON and controller (fields, permissions, `validate`, `on_update`, `erase`, `strip_personal_fields`), the Access Log JSON, `field_app_limits._limited`, `patches/v1_0/joiner_sign_in_replaces_the_link.py`, `patches.txt`.
- `www/joining.html` (card ids, `S` and `LABELS`, the Send handler), `www/joining.py` header, `public/js/alvoraa_joiner_submission.js` (refresh), `portal.js` string lines, `settings.py:395-402`.
- The whole of the spec, §15-17.2 of the design, 01c §0, SEC-1 to SEC-8 and §8-9, 07 §3.
- Frappe v16.35.0 and ERPNext, read-only in `alv097a-bench`: `file.py`, `file/utils.py`, `base_document.py:1150-1180`, `document.py:1021-1050`, `meta.py:640-651`, `permissions.py:685-700`, `import_file.py`, `patch_handler.py`, `__init__.py` (`whitelist`, `get_newargs`), ERPNext `employee.json` (fields `image`, `cell_number`, `emergency_phone_number`, `personal_email`), `PHONE_NUMBER_PATTERN`.

**Not read, not checked:** 01c SEC-9 to SEC-12 and PRIV-1 to PRIV-7 in full (I read their titles and the spec's trace to them; the spec's AC rows are my working text for them); the 01a opportunities scan; the prototype; the brief (as instructed); `employee_field_rights.py` (I rely on the spec's reading that HR User writes the prefilled Employee fields); who at DTC holds which role; DTC's Custom DocPerm rows on this DocType; any real phone; the live bench.

## 2. Functional reach

### 2.1 Modules

| Area | Touched? | How (all from the spec's table, spot-checked in source) |
|---|---|---|
| `alvoraa_portal` | Yes, nearly all | `joiner_invite.py`, `joiner_public.py`, `joiner_housekeeping.py` (one import line), `joiner_to_employee.py`, `www/joining.html`, `public/js/alvoraa_joiner_submission.js`, `public/js/ess/portal.js` (settings words), Submission DocType JSON, Access Log JSON (one Select option), one new patch, `patches.txt`, tests. `employee_photo.py` is **reused, not edited**. |
| `hrms` | 2 lines | `alvoraa_org_structure/settings.py:399-400` (label and help words for `alvoraa_joiner_required_documents`). Read: the label is "Documents a joiner must answer for". |
| `erpnext` (Employee) | No schema, permission or hook change | Ask 8 sets the standard `Employee.image` through `db.set_value` plus the 48 px copy and `User.user_image`, the same four steps `upload_my_photo` runs (read: `employee_photo.py:~372-376`). |
| `frappe` | None | No file changed. |
| `alvoraa_goals`, `alvox_compensation` | No | Not touched. |

### 2.2 Personas

| Persona | What changes |
|---|---|
| **The joiner** (no Employee, a temporary sign-in) | Wave B: one page, a bar that says what is missing, quiet saves, format checks, a hard stop on mandatory documents. Wave A: retakes replace a file; 12 files; the photo sentence changes. |
| **HR User** (new) | Can create, edit, invite, cancel, count, make the employee record and link. Cannot export, purge, delete, report, set or clear a legal hold, or read the Access Log. |
| **HR Manager** | Keeps everything. New: sees "Joiner sign-in made" rows in the Access Log; level-1 right to `legal_hold`. |
| **System Manager** | Keeps everything. Only they can tick "Must send" (`people_settings.py`, per the spec; not re-read). |
| **Employee / CXO / line manager** | Nothing changes on a screen they use. **Colleagues** will see a new hire's staff photo from the day HR links (spec 16.3). |

### 2.3 HRMS domains

Onboarding (pre-hire) and org structure (Employee creation) only. No date is written to Employee (the 082 rule: a back-dated joining date marks absence for every day since). Leaves, attendance, payroll, appraisals, goals: **not touched.** The patch edits one DocType's permissions and nothing on Employee.

### 2.4 Callers of what I will change (greps run this session over `alvoraa_portal`, `hrms`, `scripts`; `.js`, `.py`, `.html`; node_modules excluded)

| Thing changed | Callers / readers found | Where |
|---|---|---|
| `joiner_invite.HR_ROLES` (stays unchanged) | **4 lines in 2 files** | `joiner_invite.py:78,154`; `joiner_housekeeping.py:374,376`. No test or JS reads it. (Many *other* modules define their own `HR_ROLES`; not related.) |
| `joiner_invite._require_hr` | **4 call sites, 1 file** | `joiner_invite.py:515` (make_sign_in), `:636` (cancel_invite), `:770` (export_submission), `:895` (purge_submission). Three comment-only mentions in `test_portal_security_010.py:950,955,975`. (`hr_api._require_hr`, `data_review._require_hr`, `performance_api._require_hr` are different functions in other files.) |
| `make_sign_in` | 32 references in 12 files | the Desk JS button, `auth.py` (a comment), tests. |
| `cancel_invite` | 15 refs, 7 files | `alvoraa_joiner_submission.js`, `joiner_invite.py`, `test_joiner_078/079`, plus `alvoraa_app_invite.py`, `field_app_join.py`, `field_checkin.py` (**not checked** whether those three are the same function or a different `cancel_invite`; my guess is different, because they are the field-app invite code). |
| `export_submission`, `purge_submission` | 5 and 6 refs; callers are `alvoraa_joiner_submission.js`, `joiner_invite.py`, `test_joiner_079.py` | |
| `joiner_counts` | 4 refs | `joiner_housekeeping.py` (def), `test_joiner_078`, `test_joiner_079`, and a mention in `expense_evidence.py:818` (a docstring about reuse; not a call). |
| `submit_invite(..., bringing=...)` | **6 in `joining.html`, 7 in `joiner_public.py`, 1 in `joiner_invite.py` (export key), 2 in `test_joiner_079.py`** | the page, the endpoint, the HR export key `bringing_on_the_first_day`, one test that posts it. |
| `what_is_still_needed` | 3 refs, 2 files | `joiner_public.py`, `test_joiner_078.py`. |
| `_sent_types` | 4 refs, 2 files | `joiner_public.py` (3 uses), `tests/fixtures_079.py:105` (a comment naming the file-name format). |
| `_my_files` | 6 refs, 2 files | `joiner_public.py`, `test_portal_security_010.py`. |
| `MAX_FILES_PER_JOINER`, `MAX_BYTES_PER_JOINER` | `joiner_public.py:95,96,571,574,590` | no test reads them (grep: none). |
| `PHOTO_TYPE` (`"__photo__"`) | `joiner_public.py:103,104,564`; `joining.html:342`; `test_joiner_078.py:884,908,935,937,1002` | |
| `_LABELS` / `_label_for` | `joiner_public.py:485,518,529,530`; `growth_api.py:893,905` | `growth_api.py` lines: **not checked** whether they are this `_label_for`; the names collide by grep. |
| `save_draft`, `upload_invite_file`, `open_invite`, `submit_invite` limits | table test `test_joiner_078.py:1187-1206` reads `__alvoraa_limit__` | one test table to update. |
| `details_for_a_new_employee` | 17 refs, 4 files | unchanged in this slice except a docstring ("seven values", AC-125). |
| `link_the_employee` | 25 refs, 4 files (`alvoraa_joiner_submission.js`, `alvoraa_joiner_submission.py`, `joiner_to_employee.py`, `test_joiner_to_employee_082.py`) | **gains the photo copy (wave A).** Its return dict gains one key; the JS reads the result message, so the JS changes in the same commit. |
| Settings words | `portal.js` lines 9600, 9603, 9606-9607, 9630, 9822-9826, 9869, 10076 (at local HEAD); same strings 85 lines later on origin/dev | the picker `OCS_JOINER_READS` at `portal.js:9548`; `test_joiner_words_305.py` ties the page's `LABELS` to it. |

## 3. Non-functional verdicts (seven dimensions; numbers from 07 §3 and `nfr-budget.md` §2, §3)

| Dimension | Verdict | Why, and what I do about the bad half |
|---|---|---|
| **Performance** | **neutral, with one degrade I am fixing** | Per upload: +1 row lock, +1 file read (already done), +1 delete when replacing. Per joiner visit about 11-20 `save_draft` writes (07 §3 A; estimate, not timed). `joining.html` grows from 35,339 bytes to a **48 KB gate** (OPS-26); that is the degrade, and the gate is a stop-and-escalate. Improves: the browser shrink removes a 3-8 MB upload on 3G. First paint estimate on Slow 3G is 2.3-2.8 s (07's own estimate); the pass line is Fast 3G at 2.5 s. **Not measured by me.** |
| **Security** | **degrades the surface, improves the controls** | Surface: HR User gains write/create (the widening Surbhi asked for) and, as I found in 0.2, a lower-trust role can reach `end_the_sign_in` on any account. Controls: export and purge stay narrow, `legal_hold` goes to a level HR User does not hold, the hard stop becomes server-side, file identity is exact. The bad half is handled by the second tuple (SEC-1), the guard in `end_the_sign_in` (6.2, needs her yes), and the patch tests (SEC-3). |
| **Reliability** | **improves, with one narrow window named** | Autosave on blur with a retry ladder; honest failure words; replace is "store, then delete, one commit". **The window:** Frappe deletes a file's *bytes* inside `File.on_trash` (`file.py:259`), before the row's own delete and before our commit. A failure after that line, before commit, brings the row back but not the bytes (`file.py:259-261`; PROVEN by reading, not run). I accept this as an **acceptable simplification** (see 6.4) and say so. A photo copy that fails never blocks the link (AC-146/147). |
| **Scalability** | **neutral** | Tens of submissions a month at DTC (442 staff). 20 joiners at the 120 cap is 2,400 writes an hour, 0.7 a second (07 estimate). No job, no queue, no new query that grows with headcount. HR User widens who can *call* the 30-an-hour HR endpoints, not any person's allowance (OPS-36). |
| **Maintainability** | **degrades slightly; mitigated** | Two implementations of the same format rule (Python at Send, JavaScript on the page) and a 48 KB single-file page with inline script. Mitigation: **one shared fixture file** read by a Python test and a page test (AC-73), so they cannot drift. Improves: the 8 places that carry "bring it" are removed, and the three-place label drift (page, picker, `_LABELS`) gets the missing test (AC-70). |
| **Data integrity** | **improves** | Exact file identity, all-or-nothing replace, row lock, `legal_hold` fail-closed, one patch with a trace and a reverse. Risks I am naming: the DocType JSON `modified` trap (0.4), the Custom DocPerm trap (0.3), hash-suffixed names (0.1). |
| **Compliance / privacy** | **mixed, and each piece is hers to accept** | Improves: login creation gets a durable Access Log row (kept for ever, her 19 Nov decision); the photo purpose is said on the page; both retention clocks (180 and 45) are untouched; nothing new is collected. **Widens visibility, by her decision:** the joiner's face becomes a staff photo colleagues see (D-9 settled). Also: HR User can now edit joiner personal data (it could already read it). Not claimed: that keeping export at HR Manager protects emergency-contact data (HR User can already export the Employee table; ALV-588, out of this slice). |

## 4. How each SEC, PRIV and OPS item is met

Status words: **MET** (the mechanism is in section 5), **MET, my change** (I propose a different shape from the spec; reason in section 7), **NOT ADOPTED**, **WATCH** (a check, not code).

### 4.1 Security (01c; the spec's AC numbers in brackets)

| Item | How | Note |
|---|---|---|
| SEC-1 role split (P1) | A **second tuple** for exactly three endpoints (`make_sign_in`, `cancel_invite`, `joiner_counts`). `HR_ROLES` is not touched. `_require_hr` takes the endpoint name (and the tuple) so a refused export logs `joiner_invite.export_submission`. Tests first: a table over the five endpoint names (AC-9), a static test over `joiner_invite.py` and `joiner_housekeeping.py` (AC-10), and the "revert the split, watch export fail" proof (AC-11). **Counts: 4 call sites of `_require_hr`, 4 lines reading `HR_ROLES`.** | MET. `joiner_counts` today raises a bare `PermissionError` (spec says acceptable to keep). |
| SEC-2 exact flags | JSON: HR User row becomes read, write, create (no export, report, delete, import, share), `permlevel 0`, `if_owner 0`. Extends `test_joiner_079.py:743-762` (adds `delete`), plus a runtime 8-value vector test (AC-1). | MET. **The JSON carries this for new sites** (see 6.3). |
| SEC-3 one idempotent patch | `Custom DocPerm` only where a row for the DocType exists; records what it did; second run changes no `modified`; `frappe.clear_cache(doctype=...)`; per-site read-back printed (AC-8). | MET, my change (6.3). |
| SEC-4 no Export/Purge control for HR User; server is the control | 3 lines in the Desk JS (`frappe.user.has_role`) around the "Their rights" buttons, plus `depends_on` for the legacy field. The server check is SEC-1. | MET. |
| SEC-5 `legal_hold` | Her decision: field to **permlevel 1**; level-1 rows for HR Manager and System Manager in JSON and in Custom DocPerm; HR User gets no level-1 row. PROVEN behaviour: Frappe **silently resets** the value for a user without that level (`document.py:1021-1033`, `base_document.py:1484-1509`), it does not throw, so the test oracle is the stored value (as AC-20 already says). **The reset is skipped when `flags.ignore_permissions` is set** (`document.py:1022`), so the joiner's `_keep` and the daily erase job are unaffected. | MET. Closes Q14 item 1. |
| SEC-6 hard stop | Server: `what_is_still_needed` stops reading `promised`; `submit_invite` drops `bringing` (PROVEN safe: `get_newargs` drops unknown kwargs, `__init__.py:1168-1190`; INFERRED through the `_limited` wrapper because `functools.wraps` keeps the signature; AC-84 proves it over HTTP). Page: third button, `BRING`, summary strings removed. **One release.** The 8 places are in spec 9.1. | MET (wave B). Needs the test fixture row that holds a promise (AC-83). |
| SEC-7 exact file identity | One helper that decides "which asked type owns this file name" and is used by `_sent_types`, `what_is_still_needed`, the replace and the photo find. Rule in 6.1. | MET, **my change** (6.1). |
| SEC-8 replace deletes bytes; failure keeps the earlier file | Order: lock the row, store new, delete old rows for that type, one commit. Delete uses the call the retention clock uses (`frappe.delete_doc("File", ..., force=True, ignore_permissions=True, delete_permanently=True)`, read in `delete_the_documents`). No Access Log row on a replace (security's own judgement, adopted). | MET, with the 6.4 window named. |
| SEC-9 checks at Send only | One Python function called from `submit_invite` after the allow-list write and before `status` changes; one JS mirror. **No `options` on the four Data fields, and no `ignore_validate`.** Static test fails if `options` is set (AC-65). PROVEN why: `base_document.py:1152-1175` validates `Phone`/`Email` only when `options` is set. | MET (wave B). |
| SEC-10 no new public surface | No new endpoint at all. Static test: four joiner endpoints, all POST, none `allow_guest` (AC-128); CSRF test stays (AC-129). | MET. |
| SEC-11 no value in logs | New code writes only row names and counts. Static test over the diff (AC-131) and a marker test through a full flow (AC-130). | MET. |
| SEC-12 the cap is capacity, not security | `save_draft` 120, `upload_invite_file` 40, as constants in the decorator; the release notes say it is capacity (AC-116). | MET. |

### 4.2 Privacy

| Item | How |
|---|---|
| PRIV-1 nothing new collected | Allow-list key set pinned (AC-71). No new field, no new endpoint. MET. |
| PRIV-2 12 files, 20 MB | `MAX_FILES_PER_JOINER = 12` with a comment saying why; `MAX_BYTES_PER_JOINER` stays 20 MB and the check **excludes the file being replaced**. The photograph counts toward both. MET. |
| PRIV-3 durable record | One Select option on the Access Log, one `_write_joiner_row("Joiner sign-in made", ...)` call after the User is created, **swallowing a failure like `_record_purge`** (the invite must not fail because its bookkeeping did). PROVEN pattern: `joiner_invite.py:858-883`. MET. |
| PRIV-4 retention untouched | `keeps` string at `joining.html:279` and both numbers unchanged (AC-132, AC-150). MET. |
| PRIV-5 Aadhaar warning is a warning | Copy and name match only; never called a control (AC-118 to 123). MET (wave B). **Her counsel's wording check (Q11) is still open.** |
| PRIV-6 no dead end | One `help_line` string built on the server and used by the page and the refusals (AC-90). MET (wave B). |
| PRIV-7 second contact | Pins and relabels only; **no Employee change** (AC-30, AC-124). MET. |
| 078-PRIV-1 / 082-SEC-3 (ask 8) | The employee can remove the staff photo (`remove_my_photo`, existing). The caller must hold `write` on that Employee before any file is written (existing order in `link_the_employee`). MET. |

### 4.3 DevOps (OPS-14 to OPS-37)

| Items | How |
|---|---|
| OPS-14, 23, 36 | Constants and a pin on the table test. MET. |
| OPS-15, 16, 27 | Page code in wave B: one save in flight, a dirty flag, 429 is never retried, muted Send makes no call. MET. |
| OPS-17 to 22 | Section 6.1 and 6.4. MET. |
| OPS-24, 25 | Page code in wave B. MET. |
| OPS-26 | 48 KB gate and a throttled run; stop and escalate if over. **Needs the profile confirmed (Fast 3G, as the spec says).** WATCH. |
| OPS-28, 29 | Dev read-backs per wave; **Surbhi names the 14-day owner (Q12)**. WATCH. |
| OPS-30 (no alarm) | **Not built.** Needs her explicit confirmation (Q12). |
| OPS-31, 33, 34, 37 | The four-way landing proof, counted sites, rollback written and timed on dev, empty nginx diff. All are release steps for Surbhi's go, not code. Each wave gets its own. WATCH. |
| OPS-32, 35 | Patch and reverse (6.3). MET, my change. |

### 4.4 Not adopted, her decision

Auto-link; a counts screen; Remind; upload on behalf; OCR; a wizard (spec 17.7 item 6). Also **ask 7** (identity documents onto Employee): out, blocked on counsel, ALV-585, US-22. I do not build it and I do not prepare for it. Also **not in 098 by her word:** any Employee permission change (ALV-588).

## 5. Where I am on the cost ladder (`no-over-engineering.md`)

| Piece | Rung chosen | Why each cheaper rung was rejected |
|---|---|---|
| HR User can run the flow | **Configuration** (DocPerm rows) delivered by one patch plus the JSON | Already there? No: HR User holds read only (JSON, read). A Role Permissions Manager click would not reach other sites. |
| Export/purge stay narrow | **New code**: a second tuple and a parameter | Configuration cannot do it: Frappe 16.35 has no `allow_roles` on `whitelist` (read: `__init__.py:439`), and the spec's own trap is that one tuple gates five endpoints. |
| `legal_hold` | **Configuration** (permlevel in the DocType JSON + rows) | A controller refusal would be a second mechanism for one rule. |
| Login-creation record | **Configuration** (one Select option) plus 1 call | A new log DocType and a rename were both rejected by 01c. |
| Exact file identity | **New code**, about 15 lines, no new field | A field on `File` or a mapping table is a schema change for one lookup. |
| Replace-on-retake | **New code** copying `delete_the_documents`'s call | No Frappe feature replaces a file by type. |
| Format checks | **New code** (one Python function, one JS mirror) | `Data.options` is configuration but runs inside the draft save (rejected: SEC-9). |
| One page, bar, autosave, shrink | **New code** in the one existing file | No new request, no dependency. |
| Staff photo at link | **New code**: one function reusing the four `employee_photo` steps | A "Use their photo" button is the same code plus a click (kept only as the fallback in D-8). |

**Zero new DocTypes, zero new endpoints, zero new apps, zero new settings, zero background jobs.** I agree with the spec on that count (spec section 3).

## 6. The strategy, and where I part from the spec

### 6.1 Exact file identity (disagreement 1: Q14 premise is false)

Facts PROVEN: stored `file_name` = `joiner-{row}-{type[:40]}.{ext}` today (`joiner_public.py:628-631`); Frappe appends `content_hash[-6:]` to the stem when the path exists (`file.py:863-867`, `utils.py:210-216`); when two rows hold identical bytes the second reuses the first's `file_url` and the **name is not changed** (`file.py:846-856`).

**Proposed rule** (one helper, used everywhere):

- A file belongs to an asked type T on this row if its `file_name` is `joiner-{row}-{T}` followed by **either nothing or exactly 6 lowercase hex characters**, then `.jpg`, `.png` or `.pdf`, matched with an escaped full-string pattern (never `in`).
- The photograph uses the reserved stem `__photo__` (the same string as `PHOTO_TYPE`, which already exists and which the page already sends). A **legacy** `joiner-{row}-photo.jpg` is read as the photograph only when no asked type is named `photo` (the spec's AC-95). It costs two lines. **I would drop it if a read-only count on a dev copy shows no file named `-photo.`**; every joiner file is gone after 45 days, so the legacy window is at most 45 days.
- **Refuse at upload (fail closed)** a type whose name is longer than 40 characters (spec AC-94), **and** a type that equals another asked type plus 6 hex characters. That second refusal is one line and closes the only remaining ambiguity (`PAN` and `PANa1b2c3`). Realistically never hit; it is there because SEC-7 is P1 and the cost is one line and one test.
- Replace deletes only files the helper assigns to **that type on that row**, so a file HR attached by hand in Desk is never touched.

Rejected: a fixed-length hash in the name (unambiguous, but HR reads these names in Desk's attachment list and would lose the document name).

### 6.2 `end_the_sign_in` guard (disagreement 2: needs Surbhi's yes)

One condition at the top of `end_the_sign_in`: proceed only if the named account holds the joiner role (`_role()` is read in the file; the make-sign-in code hands it out). One test: an HR User sets `user` to a System Manager through a direct save, calls `cancel_invite`, and the System Manager's account is **unchanged**. Shown failing first. If she says no, the hole stays exactly as wide as it is today for HR Manager, and I write it into the release note as known.

### 6.3 The permission patch (disagreement 3)

- **Forward:** touches `Custom DocPerm` **only if a row for this DocType exists there**; otherwise does nothing, because the JSON (which carries HR User read/write/create, the two level-1 rows and `legal_hold` at level 1) is what Frappe reads on that site. PROVEN: `meta.py:640-651`, and `patches.txt` has no section headers so every line runs **before** the model sync (`patch_handler.py:122-129`), so the patch can never be what sets `DocPerm`; the sync overwrites it from the JSON.
- **Per row:** find an HR User row at permlevel 0; add `write` and `create` if missing; never set export/report/delete/import/share; set `export` back to 0 if a site's hand-made row has it (AC-2). Add the two level-1 rows (HR Manager, System Manager) if absent. Leave every other role's row alone (AC-4). Clear the DocType cache.
- **Trace for the reverse:** the patch writes what it created or changed (row names and which flags) into **one `DefaultValue` key** with `frappe.db.set_default` (the same configuration table this app already reads with `get_default` throughout `joiner_public.py`). I rejected a new DocType and a column on `DocPerm`. A row that existed before is not removed on reverse (AC-7).
- **Reverse:** a function in the same module, **not** listed in `patches.txt`, run by hand (`bench execute ...`) only with Surbhi's word. It restores **both** `DocPerm` and `Custom DocPerm` (0.5): HR User row back to read-only, level-1 rows removed, and it puts `legal_hold` back to level 0 in `DocField`. It is idempotent and its read-back prints the same counts as the forward step.
- **JSON:** HR User read/write/create; two level-1 rows; `legal_hold` permlevel 1; `bring_on_day_one` `depends_on: eval:doc.bring_on_day_one`; **`modified` bumped** on both DocType files (0.4); Access Log gets the option appended after `Register signature photo`.
- **Fresh sites:** a patch never runs on a new site (the 079 patch's own docstring says so). The JSON is therefore the only thing a new tenant gets. AC-1 is worded for exactly that case; I keep it.

### 6.4 Replace-on-retake (SEC-8, OPS-20 to 22)

Order inside `upload_invite_file`: `_mine()` (existing) → **row lock** (`frappe.db.get_value(DOCTYPE, name, "name", for_update=True)`, the pattern `link_the_employee` already uses) → checks (cap counts distinct held files **minus** the ones this upload will replace; bytes likewise) → decode and re-encode (existing) → insert new `File` → delete old rows for that type → one `frappe.db.commit()`.

- Failure in the insert: nothing else happened (AC-99).
- Failure in the delete before Frappe touches the bytes: rollback; Frappe's own `File.on_rollback` deletes the new file's bytes (`file.py:263-271`, PROVEN by reading; AC-100 proves it). 
- **Failure after `File.on_trash` has deleted the old bytes (`file.py:259`) and before our commit:** the old row returns on rollback and its bytes do not. I accept this as an **acceptable simplification**: the window is between one disk delete and a comment insert and a commit; the recovery is the joiner's retake, which replaces the dead row. The page must not say "your earlier file is still held" with more certainty than it has; the spec's AC-108/109 wording (refusal answered vs no answer) already keeps that honest. The alternative (commit the new file, then delete the old in a second transaction) leaves two files for one type after a failure, which breaks the "exactly one" rule more often. **I ask her to accept this, one line.**

### 6.5 Ask 8, the staff photo (D-8 accepted by her)

In `link_the_employee`, **after** `_must_be_ready` (the row lock) and **before** `doc.save()`:

1. Find the joiner's photograph by the helper in 6.1 (latest if more than one). None, or the Employee already has `image`: skip and say which (AC-146/147).
2. Read its bytes undecoded (`employee_photo._raw_bytes`, existing; it exists because `get_content()` decodes lossily).
3. `employee_photo._store(employee, IMAGE_FIELD, jpeg, "photo")`, then `frappe.db.set_value(EMPLOYEE, ..., IMAGE_FIELD, url)`, then `_keep_the_login_in_step`, then `derive_thumbnail`. **All four, in that order.** No new image processing: the joiner's photo is already 512 px, no EXIF (`joiner_public.py:615-617`).
4. Wrap the whole copy in a guard that logs an Error Log row and lets the link proceed: a photo must never block hiring.

Why before `doc.save()`: `doc.save()` fires `end_the_sign_in`, which commits inside `on_update` (read in the `link_the_employee` docstring and the controller). Doing the copy first means the picture and the link land in that one commit; if the save raises, nothing commits and `File.on_rollback` cleans the new bytes. The docstring sentence "It moves no file" must change to "It copies one photograph."

**Consequences I checked, and one I did not:**
- `employee_photo.upload_my_photo` clears **no** cache after it sets the image (read: lines 372-376 and the whole function). So the link step has parity with the existing path. Whether the org chart or people panels cache the 48 px URL: **not checked**.
- The Employee that HR just saved usually has **no** `user_id`, so `_keep_the_login_in_step` does nothing at link time. When a login is made for that Employee later, **I did not check** whether ERPNext's `create_user` copies `image` to `user_image`. AC-144 covers the Employee-that-already-has-a-login case only. I will add one test for the later-login order if the build shows it matters.
- Joiners who sent a photo **before** the release saw the old sentence ("on the organisation chart"). The copy turns it into the staff photo. The same purpose, a wider screen. DTC has no known invites (memory note; not re-checked), so I treat it as an **accepted simplification**.

### 6.6 Other server work, small

- **Format check** in `submit_invite` (wave B): the function reads the stored (trimmed, 500-char) values, only for fields HR asked for, only non-empty, and throws one sentence naming **labels**. Shared fixture in one file (spec 6.6).
- **Raw-length guard on phones (a question, 10.3):** Employee's own `Phone` check is `PHONE_NUMBER_PATTERN = ([0-9\ \+\_\-\,\.\*\#\(\)]){1,20}$` used with `.match` (`utils/__init__.py:45,149`, PROVEN). Our stored value is what the joiner typed. A 15-digit number typed with spaces can pass our 8-15 digit rule and be longer than 20 characters, and then **HR's Save on the Employee form refuses it** with a sentence about "Phone Number". Also `personal_email` on Employee is `options: "Email"`, and Frappe's email check is stricter than our own rule (not read). I recommend one extra rule: raw length at most 20 for the three phone fields. It does not change her numbers.
- **`_LABELS`** gets the three second-contact labels now (the refusal names a raw column today: read `joiner_public.py:518-526`, only 7 entries). Page, picker (`OCS_JOINER_READS`) and `_LABELS` change together, with the missing equality test (AC-70).
- **Settings words:** five strings, four in `portal.js`, one in `settings.py:400`. Wave B (they go false only when the hard stop lands).
- **Docstrings** in `joiner_to_employee.py` (AC-125). 

## 7. Where I disagree with the spec, the design or the security file

| # | Document | What it says | What I found | What I propose |
|---|---|---|---|---|
| 1 | Spec Q14, brief tidy-up, 01c SEC-7 ("match on an exact stem") | Exact stem equality; file-name hash suffix "keeps `File.file_name` unchanged" is listed as a *thing to confirm* | **It does not keep it** (`file.py:863-867`). A retaken file always carries a 6-hex tail. | Section 6.1. |
| 2 | Spec G1/US-1, 01c SEC-3 | Patch writes "both tables"; AC-2 and AC-7 test both | Forward needs `Custom DocPerm` only and only if rows exist; blind insert hides shipped rows (`meta.py:640-651`). Reverse needs both (0.5). | 6.3. AC-2/AC-7 reworded, AC-1 and AC-5 keep the JSON half. |
| 3 | 01c §8 item 4 (worry, "not new") | Read-only fields writable by API; "true of HR Manager today, not new" | The consequence is that a **lower** role can close any account through `end_the_sign_in`. It is new for HR User. | 6.2, her yes. |
| 4 | Spec section 5.3 (wave A) | US-10 (format check at Send) in wave A | Server-only format refusals with the old page create the joiner experience that this slice exists to remove | Move US-10 enforcement to wave B; keep its `_LABELS` part in A (section 8). |
| 5 | Spec 5.3 | US-23 (staff photo) in wave B "because it follows US-13 and US-14" | US-13 and US-14 are in wave A, so US-23 can ride A. It needs one line changed on the old page (the AC-149 sentence) and no page redesign | US-23 into wave A (section 8). |
| 6 | Spec section 12 (migration) | "No `ALTER TABLE` expected `[inferred]`" | Agree (permlevel, `depends_on`, Select option are metadata), but the **sync may skip the DocType** (0.4) and that is the real migration risk | Bump `modified`; read back the live meta. |
| 7 | Spec 6.1 | `legal_hold` permlevel edit applies on migrate `[UNVERIFIED]` | Applies **only if `modified` is newer** (`import_file.py:122-128`) and only if no Property Setter overrides it (grep: no `legal_hold` Property Setter in the app's repo; **fixtures on live sites not checked**) | AC-24 reads the live meta; I add the Property Setter check on a dev copy. |
| 8 | Design 5.5 / spec 13.5 | Rewrite refusals in US-12 (wave B) while the cap goes to 12 in US-14 (wave A) | Inconsistent for the cap sentence | Cap sentence in A (new wording, no "first day"); `_bad_type`, `_too_big`, byte cap in B with the page. |

I agree with the spec on: ask 6 is a relabel; ask 7 is out; the address minimum is 5; `options` stays unset; `ignore_validate` is never passed; `HR_ROLES` stays; the `export_submission` being GET-reachable is a separate minor item (01c §8 item 3), **not** changed here.

## 8. Order of work, and the two-wave recommendation

### 8.1 Do I agree with two waves? **Yes, but with a different line from §5.3.**

**My recommendation, not options.** Ship two releases. Wave A is the HR side plus the hardening and the staff photo. Wave B is the joiner page, the hard stop and the validation. The spec's line moves two things.

| | Stories (spec ids) | Points | What it leaves releasable |
|---|---|---|---|
| **Wave A** | US-1, 2, 3, 4, 5, 6 (HR User, role split, Desk buttons, `legal_hold`, make/link/cancel proven, Access Log row); **US-10 labels only** (`_LABELS` nine ticks, AC-69-71); US-13, US-14 (exact identity, replace-on-retake, 12 files); US-17 (limits 120/40); US-19 (relabel second contact, page + picker + `_LABELS`); US-20 (guards); **US-23** (staff photo + the AC-149 sentence on the existing photo card) | **about 36** (spec's A is 35; minus 5 for US-10, plus about 1 for its labels part, plus 5 for US-23) | An HR User can invite, view, make the employee, link and cancel. Export, purge and legal hold stay with HR Manager. Retakes replace. The staff photo arrives on link. **The joiner's page works exactly as today** (old screens, old buttons, "I will bring it" still works and is still true). |
| **Wave B** | US-7, 8, 9, 11, 12, 15, 16, 18, 21; **US-10 enforcement** (format check at Send) | **about 43** (spec's B is 44; minus 5 for US-23, plus about 4 for US-10 enforcement) | One page; the bar; autosave; validation lines; the hard stop on server and page together; settings words and the Aadhaar warning; the browser shrink; the pilot. |

**Why this line:**
1. **Different failure modes and different rollbacks.** Wave A holds the Tier-1 permission patch; its rollback needs the reverse step (0.5). Wave B holds the big page and both kill criteria (AC-41 four screens; AC-139 48 KB / 2.5 s); its rollback is an image rollback and nothing else. If B's page fails its kill criterion, A is already live and useful.
2. **A is the part that does not depend on the part most likely to fail** (the phone-length measurement). Surbhi's first ask is HR User; A delivers it alone.
3. **The spec's own warning supports it:** the hard stop (server + page) is one release, and so is the format check (server + page lines). Wave B is where "page and server together" lives; A has nothing that needs the page to change in step except the one photo sentence and three label strings, both of which are inert for the old page's logic.
4. **A keeps `bringing` untouched**, so the old server still accepts a promise, and the old page still offers the button, and they agree. Nothing is half-removed.

What each wave does **not** fix: A leaves the crafted-request hole in 0.4 of 01c (a `bringing` POST can still send with no document) open until B. That is today's behaviour, not a regression.

### 8.2 Steps (every step: tests first, shown failing for the right reason, then the code; commit before any break-test)

**A0. Before any code (no change to any system).**
1. Create `.claude/worktrees/098-joiner-one-page-hr-user` on `slice/098-joiner-one-page-hr-user` from `origin/dev`. Add a row to `.claude/work-in-progress.md`. Own containers and site (shared bench cannot test a branch; one test run at a time).
2. **AC-29 on a copy of DTC data: can a real HR User save the prefilled Employee with DTC's 18 hand-made rows?** If no, **stop**: ask 1 is bigger than this slice (the brief's kill criterion). Also read, on the copy only: which role DTC HR holds (Q5/Q7), whether this DocType has any `Custom DocPerm` rows and any Property Setter on `legal_hold`, the count of files named `-photo.`, the count of rows with `bring_on_day_one` set (Q8).
3. Fetch again and read every incoming diff.

**A1. Role split and Access Log** (`joiner_invite.py`, `joiner_housekeeping.py`, Access Log JSON). Test table (AC-9) and static test (AC-10) first; show AC-11. Then the second tuple, the endpoint name passed into `_require_hr`, the `end_the_sign_in` guard (if approved), the Access Log option and the call after the User insert.

**A2. DocType JSON, patch, reverse, Desk JS.** Submission JSON (rows, level-1 rows, `legal_hold` level 1, `depends_on`, `modified`), Desk JS (three role lines), the patch module with `execute()` and `reverse()`, **one line in `patches.txt` at the end**. Tests: AC-1 to AC-8, AC-17 to AC-24. Run the patch twice on a copy with and without Custom DocPerm rows; run the reverse; read both tables each time.

**A3. File identity, replace, cap 12, limits** (`joiner_public.py`). Write the failing tests for AC-92 to AC-105 against today's substring code first (AC-96). Then the helper, the lock, the replace, the constants, the two decorator numbers, the table test.

**A4. Labels and the photo sentence** (`_LABELS`, page `LABELS`, picker, one `S` string; AC-69 to AC-71, AC-39, AC-149, AC-150). Update `test_joiner_words_305.py` expectations only where the relabel demands it.

**A5. Staff photo at link** (`joiner_to_employee.py`, Desk JS confirmation line, result lines; AC-141 to AC-148). The tests include the Desk save after the link (AC-144) shown failing when step 3 is skipped.

**A6. Guards and docstrings** (AC-124 to AC-133). Pin tests.

**A7. Wave A review, then release readiness for wave A** (OPS-31, 33, 34, 35, 37; the four-way landing proof; a timed dev rollback). **Stop. Surbhi decides the push to dev, and later to main.**

**B1. Build the page skeleton and measure** AC-41 (four screens on a real phone with DTC's real tick list) and AC-139 (48 KB). Stop and escalate if either fails (cheapest cut named in the spec: the rights footer behind a link).

**B2. Server half of the hard stop and format check** with tests first (AC-62 to AC-72, AC-81 to AC-91), `help_line`, rewritten refusals, `bringing` removed, `documents_done` fixed.

**B3. The page proper** (bar, jump, muted Send with `aria-disabled`, autosave and retry ladder, 429, leave prompt, held file and swap, browser shrink). One shared fixture read by a Python test and a page test (AC-73, Q13: I propose jsdom, as `ci.yml:248` and `scripts/run_dom_tests.js` already run, unless she prefers Playwright).

**B4. Settings words and the Aadhaar warning** (five strings, one warning).

**B5. Rewrite the page tests** that assert the old screens (section 10). **B6. Review and release readiness. Stop for her.**

## 9. Parallel-work check

- **What came in:** `git fetch origin dev` brought 19 commits in view (local dev 54218858 → origin/dev b15b81d2). I read the file list with `git diff --stat HEAD origin/dev`. They are slices 096 tests, 097a (role card: `hr_api.py`, `kra_api.py`, `my_profile.py`, `panels.css`, `portal.js` +92 lines, `home.html`, tests, `hrms/alvoraa_hr_core/role.py`), ALV-579/586 tests, `.claude/context/verify-before-you-say-it.md`, a release runbook, `scripts/run_dom_tests.js`. **None touches a joiner file.** The only file I will also change is `portal.js`: their hunks are at lines 9217, 9486 (+84), 15447, 15457; my joiner-settings strings are at 9600-10076 (local numbering), so they sit about 114 lines after the nearest hunk. I expect a clean rebase and will read the result rather than trust it. **I did not read the diffs line by line.**
- **Other sessions in my files:** the work board has one old row naming `joiner_invite.py` (ALV-318, 5 Nov, `slice/alv-318`). Whether it ever landed: **not checked.** Worktrees named `alv394-joiner-signin` and `alv396-399-joiner-guard` exist on other branches. Nothing on the board names 098. **Question for Surbhi: is any other developer in the joiner files?**
- **Hot files:** `patches.txt` (add at the end only), `portal.js` (shared; one session at a time), `hooks.py` (I do not change it).
- **Plan:** one worktree, one branch, rebase on `origin/dev` before each commit, stage by path, never in the shared checkout. I wrote only this one file in the shared checkout, as instructed.

## 10. Consequences nobody asked about

1. **Tests that fail by design (listed so they are not "fixed" by weakening):** `test_joiner_079.py:617` (a promise is an answer: invert it, AC-81); `test_joiner_078.py:988-997` (`j1`-`j4` ids and "Skip this" on the page: rewrite in wave B); `test_joiner_078.py:1187-1206` (the limits table: 120 and 40); `test_joiner_words_305.py` (relabel); `test_joiner_079.py:1465-1468` (the `one_page` refusal render; read before B3 because the page's template flag `one_page` at `joining.html:128` is a different thing from "one page"); `test_joiner_078.py:884-937,1002` (`PHOTO_TYPE`, keep). All are in wave B except the limits table and words test (A).
2. **DTC and hand-made rows.** Frappe ignores shipped DocPerm rows on any site that has `Custom DocPerm` rows for the DocType. We do not touch Employee, so DTC's 18 permlevel rows on Employee are not edited; the risk is **AC-29** (HR User cannot save the prefilled Employee because of them), checked in A0. I do not know whether DTC has any Custom DocPerm rows on **this** DocType; the patch is built so both answers are safe.
3. **Cache.** `frappe.clear_cache(doctype=...)` after the patch (same call the 079 patch makes). Frappe caches the meta per site; a migrate that applies the JSON clears it. The DocType JSON's permlevel change reaches a running worker only after the cache clears; I will not run `bench clear-cache` without her word (it is on the never-run list).
4. **Hook side effects.** None added. `Employee.on_update` fires `on_employee_update`, which derives the 48 px copy only when `image` changed; the link step writes with `db.set_value` (no hook) and calls `derive_thumbnail` itself, exactly as `upload_my_photo` does.
5. **A joiner who retakes after Send.** The server accepts uploads after Send (existing). The replace works the same. The page after Send says an Optional document cannot be added (spec 13.2).
6. **Two HR people edit one row.** Last save wins; `track_changes: 1` writes a Version row (read in the JSON). Unchanged.
7. **`make_sign_in` and `cancel_invite` load the row with `frappe.get_doc(DOCTYPE, submission)` and never check the caller's right on that document** (read: `joiner_invite.py:~546, ~637`). Today every caller holds read on all rows, so it makes no difference; with User Permissions on a tenant, it would. I propose **no change** (not asked, and HR Manager already behaves this way) but I note it. A one-line `doc.check_permission("write")` is the fix if she wants it.
8. **Seed and demo scripts:** none needed.
9. **The `bring_on_day_one` column and old values stay**, as history; export and erase still carry them.

## 11. Subtract pass

**Not building, on purpose:**
- Any new endpoint, DocType, setting, background job, alarm (OPS-30), feature flag, shim.
- Any Employee column, `ALTER TABLE`, Employee permission change; ask 7 in any form; any "prepare for ask 7" hook.
- A fixed-length hash for file names; a field on `File`; a mapping table.
- A second transaction for the delete (it leaves two files after a failure).
- A new log DocType, a rename of the Access Log, a log row on a replace.
- A controller refusal for `legal_hold` next to the permlevel.
- A "Use their photo" button (kept only as D-8's fallback).
- Changes to `HR_ROLES`, `export_submission`'s GET reachability, `remove_my_photo`, `employee_photo.py`.
- The `make_sign_in` document-level check (item 10.7) unless she asks.

**Things I considered adding and dropped:** a stored list of created rows in a new table (one `DefaultValue` key does it); retry logic on uploads (07 forbids it); a Redis counter check for the rate limit.

**Subtract pass on my own plan:** I removed (1) a separate `DocPerm` write from the forward patch (the JSON sync does it); (2) a distinct level-1 patch (same function); (3) a new constant for the HR contact (reuse the one `help_line`); (4) a refactor of `_sent_types` callers beyond what identity needs. The legacy `-photo.jpg` fallback and the hex-pair refusal are the two smallest things I would drop first if she wants the diff smaller; each is one condition.

## 12. Decisions and answers I need from Surbhi

| # | Question | My recommendation |
|---|---|---|
| 1 | **Two waves, with my line** (US-10 enforcement to B, US-23 to A)? | Yes. |
| 2 | **The `end_the_sign_in` guard** (6.2): add it now, or leave the hole as wide as HR Manager has it today? | Add it; 3 lines and one test. |
| 3 | **Phones: add a "20 characters at most as typed" rule** so HR's Save never refuses a number the joiner was allowed to send? | Yes. It does not change her 8-15 digits. |
| 4 | **The replace window** (6.4): accept that a failure in one narrow moment can bring back a row without its bytes, and the joiner's next retake fixes it? | Accept. |
| 5 | **Run AC-29 on a DTC copy before I write code?** Who gives me the copy? | Yes; a dev copy only. |
| 6 | **Name the owner of the 14-day pilot check (OPS-29, Q12) and confirm no alarm is built (OPS-30).** | Her call. |
| 7 | Aadhaar warning wording: still needs her or counsel (Q11). Photo sentence "we keep a soft copy only": still hers (Q10). | Blocks wave B copy only. |
| 8 | Is any other developer working in the joiner files? | I found none on the board; the board is stale. |
| 9 | Confirm the throttling profile for OPS-26 (Fast 3G, 2.5 s). | Fast 3G. |

## 13. What I did not check (a complete list, not a shrug)

Real phone length and 3G timing; DTC's tick list, roles, Custom DocPerm rows and photo files; that HR User really writes the prefilled Employee fields (the spec's reading of `employee_field_rights.py`, not re-read by me); the rest of Frappe beyond the files named above for field-level `read_only` enforcement; whether the three other `cancel_invite` and the two `_label_for` references are the same functions; whether the org chart caches the thumbnail URL; ERPNext `create_user` and `user_image`; the full text of 01c SEC-9 to SEC-12 and PRIV-1 to PRIV-7; the prototype; the brief; origin/dev's diffs beyond their file list; whether any Property Setter or fixture on a live site overrides `legal_hold`. No test, bench step or deploy was run. Nothing was changed except this file.

## 14. Corrections after approval (6 Dec 2026) - these override earlier text

- The migrate gate for DocType JSON is `migration_hash`, NOT the `modified` stamp (§0 item 4 and §6.3 are wrong). Prove a landing by reading the live meta.
- Step A0a is dropped. The 18 hand-made rows are `Employee` Property Setters on pay/bank fields, not DocPerm rows on this DocType.
- The wave A patch reverse is smaller: HR User back to read-only, `legal_hold` left at level 1 with its rows, and the trace key merged, never overwritten.
- ALV-590 guard and `user` permlevel 2 are built: see `03-implementation-notes.md`. Own observation: a reverse that keeps `modified` unchanged is not re-applied by `reload-doc` without a content change.
