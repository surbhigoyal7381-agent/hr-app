# 098 - implementation notes, part 1: the ALV-590 guard and permlevel

Worktree `/Users/mac/hr-app/.claude/worktrees/098-joiner-one-page-hr-user`,
branch `slice/098-joiner-one-page-hr-user`, built on `b15b81d2`, commits
`41eb01d7` and `5bf66cd4`. Own stack: containers `alv098-bench/db/redis`,
site `test_site`. Nothing pushed. **Wave A beyond this is NOT started.**

## What was built (rung: customisation of our own app, no new DocType)

| File | Change | Why this rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/joiner_invite.py` `end_the_sign_in` (line ~673) | Leaves the account untouched unless it holds the joiner role: logs the refusal (`log_refusal("ALV-590", ...)` plus an Error Log row) and returns `False`. It does **not** throw (fix round 1, M-1), so the status move that called it (cancel, link, expire, turn down) still completes | Config cannot stop a save that names any account; a guard in the one function that closes accounts can |
| `.../doctype/alvoraa_joiner_submission/alvoraa_joiner_submission.json` | `user` field permlevel 2; permission rows at level 2 for System Manager (r/w), HR Manager (r), HR User (r) | Frappe resets a field the user cannot write at its level, with no error |
| `.../patches/v1_0/joiner_sign_in_field_level_alv590.py` + `patches.txt` | Mirrors the level-2 rows into `Custom DocPerm` only on sites that already hold custom rows for this DocType; `reverse()` undoes it | A Custom DocPerm set replaces shipped rows (`meta.py:640-651`), so without this such a site would lose the level-2 read and HR could not see the field |
| `tests/test_joiner_end_sign_in_alv590.py` (new) | 4 tests | |
| `tests/test_joiner_079.py` | permission assertion reads level-0 rows only | New level-2 rows would overwrite the role dict |

## Why level 2, not level 1

Permlevel is not a scale: a higher number is not "more private" by rule, it is
just a separate group that needs its own permission rows. Level 1 is already
used on this DocType for `legal_hold` (HR Manager and System Manager set it; HR User has
no level-1 row, so it can neither set nor read it - fail closed). Putting `user` at 1 would hand it to everyone who can edit `legal_hold`
and tie two unrelated protections together. A level of its own lets us give
read to HR and write to System Manager only, and change either without moving
the legal-hold rule. (Proven: Frappe code `document.py:1021-1033`,
`base_document.py:1484-1509`. Inferred: the "already used" point is from the
current JSON, read this session.)

## Why `employee` and `erased_on` stay at level 0

- `employee`: our own `link_the_employee` writes it with `doc.save()`. At a
  protected level, a caller without that level (HR Manager) would have the write
  silently reset and joiners would never link to their Employee. I proved the
  same trap on `status` (below): protecting a field that our own code saves
  breaks that flow without an error. It is also not an account-closing risk:
  the guard sits behind `user` only.
- `erased_on`: recommendation is leave at level 0. It is stamped by our purge
  code, not set by a person, and the purge runs as the system. Moving it needs
  a level-1 or level-2 row for HR to still read it for the erasure report, which
  is the same work for no attack closed (an HR user who forges it changes a
  date, not an account). Revisit if the purge is ever done by an HR session.
- `status`: left at level 0 for the same reason as `employee`; proven below.

## Failing-first evidence (real output, `test_site`)

| Run | State | Result |
|---|---|---|
| A | guard removed | `PermissionError not raised` |
| B | permlevel removed | `'...' is not false : a direct save aimed user at another account` and `0 != 2` |
| C | `status` put at level 2 (the trap) | `'Invited' != 'Cancelled'` - cancel silently did nothing |
| restored | shipped code | `Ran 4 tests in 62.921s  OK` (re-run after the site reset, below) |

The four tests (all pass at shipped state):
`test_cancel_leaves_an_account_that_is_not_a_joiners_untouched` (fix round 1: the oracle is now the victim account - enabled, roles, password, sessions - and the cancel still completing; it was "raises PermissionError"),
`test_cancel_still_cancels_and_closes_a_real_joiners_sign_in` (the regression
guard: a real joiner is still cancelled and closed),
`test_hr_manager_cannot_aim_the_field_by_a_save_or_set_value`,
`test_the_field_is_at_level_2_and_a_system_manager_can_still_write_it`.

Tests run as HR Manager, because an HR User has no write yet (wave A).

## Patch both ways (own site; real output summarised)

- No custom rows: `execute()` inserted nothing.
- Custom rows present: `execute()` inserted three level-2 rows.
- `execute()` run twice: trace intact, no duplicate rows.
- `reverse()`: both tables back, `user` permlevel 0, trace `"[]"`; an HR Manager
  could still set `legal_hold` afterwards (value read back `1`).

**Found, unexpected:** after `reverse()` the field goes back to level 0 with
`update_modified=False`, so the stored `modified` equals the JSON's and
`reload-doc` sees nothing to do. The reverse is therefore not re-appliable
without a content change. On my site I restored with
`frappe.reload_doc(..., force=True)` (read back: `user` permlevel 2, six
permission rows). For a real rollback this is the intended direction (back to
level 0); a later migrate re-applies the level only if the JSON hash differs.
**Prove the landing by reading live meta, not the stamp.**

## Seven dimensions, against the code written

| Dimension | Verdict | Why (checked) |
|---|---|---|
| Performance | neutral | one `exists` query on a disabled-rare path; patch runs once |
| Security | improves | the account-closing hole is shut twice (guard and field level); refusal is logged under ALV-590 |
| Reliability | neutral | `cancel_invite` still cancels (test C-guard); the patch is a no-op on sites without custom rows |
| Scalability | neutral | no loops over headcount |
| Maintainability | degrades slightly | one more patch and a level-2 convention to remember; the 079 test now filters by level |
| Data integrity | improves | an invite can no longer repoint to a staff account and destroy its password |
| Compliance / privacy | neutral | no new data shown; HR User read is read of an account name HR already sees |

## Gaps, labelled

- Reverse not re-appliable by reload without a content change: **acceptable simplification**, documented above.
- Tests assume HR Manager: **temporary debt**, removed when HR User write lands in wave A.
- DTC's hand-made rows are `Employee` Property Setters (pay/bank fields), not on this DocType: **checked by coordinator, not by me**.

## Regression run

`alvoraa_portal.tests.test_joiner_079`, alone, on `test_site` with the shipped
state: `Ran 92 tests in 1439.460s  OK`. This covers the edited permissions
assertion. Not run: the other joiner modules and the full suite (not asked).

## Evidence caveat and rollback rule (added at coordinator's request)

- **Recorded, not waived:** failing-first runs (a) to (c) and the patch demo above came from my notes taken before a session break, not from fresh output. The shipped-state run (4 OK) and `test_joiner_079` (92 OK) are fresh. The three failing-first checks are re-run at the end of wave A and the fresh output goes here.
- **Rollback:** prove any landing by reading the live meta, never the `modified` stamp. A reverse that leaves `modified` untouched is skipped by `reload-doc`, so the field does not come back without `force=True`. (For DevOps release steps.)
- **Rule:** never protect a field our own code saves with `doc.save()`.
- **`erased_on`:** left at level 0. Revisit if the purge ever runs as an HR session.
- **DTC rows:** the 18 hand-made rows are Employee Property Setters (`property = "permlevel"`, `is_system_generated = 0`, 18 of DTC's 89, all level 1; salary, CTC, PAN, ESI, PF, bank, IFSC), measured on production 30 Nov 2026 by the coordinator. None is in `COLUMN_FOR_TICK`. Cited as the coordinator's measurement, not mine.

---

# Wave A (built on branch slice/098-joiner-one-page-hr-user, never pushed)

Commits after the ALV-590 pair: ce4ce03c (A1/A2), 3510bded (A3/A4), 8f64cade (the changed security assertion, alone), b1f3e008 (A5 and pins), 99218937 (three photo tests that could not fail). Own stack alv098-*, site test_site.

## A SECURITY ASSERTION WAS DELIBERATELY CHANGED (read this first)

- **Old test:** `test_joiner_to_employee_082.py::test_hr_user_may_prefill_but_hr_user_may_not_link` asserted `PermissionError` when an HR User linked a joiner to an employee.
- **New test:** `test_hr_user_may_prefill_and_link_and_a_plain_employee_may_do_neither`.
- **Authorised by:** Surbhi's ask 1 (HR User may make the employee record and link). The old assertion broke the moment HR User gained write on a submission; that failure is the evidence it had to change. Commit 8f64cade carries only this.
- **Negative case kept:** a user with no HR role is refused on both `details_for_a_new_employee` and `link_the_employee`.
- **Count of OTHER existing assertions changed in wave A: none removed or weakened.** How counted: `git diff b15b81d2..HEAD` on `test_joiner_078`, `_079`, `_words_305`, `_to_employee_082` and `test_portal_security_010`, reading every `-` and `+` line. Three edits exist and nothing else:
  1. `test_joiner_078.py` limits table: `save_draft` 40 to 120 and `upload_invite_file` 20 to 40. A raised ceiling (a loosening), set by Surbhi's numbers (AC-116).
  2. `test_joiner_079.py` permissions test: the dictionary now reads level-0 rows only (ALV-590's level-2 rows would overwrite it). The `assertFalse` calls on `report` and `export` for HR Manager and HR User are untouched. A narrowing of scope, not of the assertion.
  3. The 082 test above.
  `test_joiner_words_305.py` and `test_portal_security_010.py`: no diff.
- **Removed before it was ever committed:** my own first pins file asserted that HR User holds `export` on Employee. That is defect ALV-588 (separate slice, Surbhi 6 Dec); asserting it would say the defect is intended. Replaced by `test_it_touches_no_employee_permission_row`: a before and after snapshot of the Employee DocPerm, Custom DocPerm and permlevel Property Setter rows around the patch's `execute()` and `reverse()`. Observation only, not a test: HR User holds `export` on Employee today (ALV-588).
- ALV-590's tests moved from HR Manager to a real HR User now that HR User holds write (the debt noted above is paid).

## What was built, file by file

| File | Change | Mechanism and why |
|---|---|---|
| `joiner_invite.py` | `HR_ROLES_WIDE`; `_require_hr(endpoint, roles)`; `make_sign_in` and `cancel_invite` on the wide tuple; export and purge on `HR_ROLES`; `_record_joiner_event` (was `_record_purge`) | New code. Config cannot gate one endpoint of five. `_require_hr` in this file has 4 callers; the other `_require_hr` functions elsewhere are different functions. |
| `joiner_housekeeping.py` | `joiner_counts` on the wide tuple | one import line |
| Submission JSON | HR User read/write/create; `legal_hold` permlevel 1 with level-1 rows (read, write) for HR Manager and System Manager only; `bring_on_day_one` `depends_on`; `modified` bumped | Configuration. |
| Access Log JSON | option "Joiner sign-in made" | Configuration. |
| `patches/v1_0/joiner_hr_user_and_legal_hold_098.py` + `patches.txt` | Writes `Custom DocPerm` only where the DocType already has custom rows; one merged trace key; smaller reverse (HR User read-only, `legal_hold` left at level 1 with its rows) | Needed because a first custom row hides every shipped row. |
| `alvoraa_joiner_submission.js` | Export and Purge buttons only for HR Manager and System Manager; the link confirmation carries the pre-link photograph line (spec 13.6) - **added in fix round 1; the first build had only the result lines, and this row wrongly said otherwise** | Display only. The server is the control. |
| `joiner_public.py` | exact file identity, row lock, replace-on-retake, cap 12, limits 120/40, `_LABELS` nine ticks | New code. `_sent_types` now takes the submission name (2 callers, both updated). `_my_files` also returns `file_url` and `creation` (server side only). |
| `www/joining.html`, `portal.js` | second-contact labels; AC-149 photo sentence | `keeps` string untouched (AC-150). |
| `joiner_to_employee.py` | `_copy_the_photograph` before `doc.save()`, all four `employee_photo` steps; docstrings corrected | The one `ignore_permissions` stays inside `employee_photo._store`. 082's `test_the_source_holds_no_bypass` passed unchanged; the guard was not widened. |

## Not done in wave A, and why (ruling 1)

`submit_invite`'s `bringing` argument and `what_is_still_needed`'s "a promise is an answer" rule are untouched, and `test_joiner_079.py:617` is untouched. The old page's "I will bring it" button still sends `bringing`; refusing it before the wave B page would strand a joiner who has a required document and no scan. Checked by reading (not in a browser): every new A3/A4 refusal (type over 40, ambiguous type, cap of 12) still leaves "I will bring it" available, so none strands an old-page joiner.

## Test results (fresh, one module at a time, summary lines read from the whole log)

| Module | Result |
|---|---|
| test_joiner_098_roles | Ran 15 OK |
| test_joiner_098_files | Ran 16 OK |
| test_joiner_098_photo | Ran 7 OK (after the fix below) |
| test_joiner_098_pins | Ran 7 OK |
| test_joiner_end_sign_in_alv590 (as HR User) | Ran 4 OK |
| test_joiner_words_305 | Ran 2 OK |
| test_joiner_078 | Ran 55 OK |
| test_joiner_to_employee_082 (re-run after the rewrite) | Ran 33 OK. The first run, before the rewrite, failed on the old test name; that failure is the evidence the assertion had to change. |
| test_joiner_079 | Ran 92 OK (final run on the finished branch, 6 Dec 2026, 1270.8s, exit 0 - one summary block, read in full). An earlier attempt gave `FAILED (errors=1)`: a `User` row left behind by an interrupted run, created 11:10:40 while the failing insert ran at 12:43:14. The test's own `addCleanup` never ran because that run was killed. Stale row deleted, module re-run, green. Site state, not code. |

## Break-testing: what it found

Method: for each new test, undo the thing it guards, run that test, confirm it fails for the right reason, restore. Python cases by a script; JSON cases with `frappe.reload_doc(..., force=True)` and the live meta read back each time (shipped state read back after every restore: `user` 2, `legal_hold` 1, HR User write+create, level-1 rows for HR Manager and System Manager, `status` 0). 33 cases run, plus (a) to (c).

**It found three tests that could not fail, which would have shipped:**
1. `test_a_desk_save_of_that_employee_afterwards_does_not_raise` PASSED with `_keep_the_login_in_step` skipped. First suspicion (a fixture Employee with no `user_id`) was wrong: the fixture has one. Real reason, proven by reproduction: this stack carries `ALVORAA PATCH 078` in Frappe's `file.py` (lines 140, 810, 961), so the `TypeError` ERPNext would raise cannot be seen here. The same trigger shows as a side effect: the Desk save inserts one extra File on the User (2 to 3 files). The test now asserts the trigger is absent (no new File, `user_image` equal to the image). With the step skipped it fails: `3 != 2 : the Desk save added a File to the User`.
2. `test_the_picture_outlives_the_joiners_own_file` PASSED with `Employee.image` pointing at the joiner's file (a leftover row shared the url). It now asserts the file is owned by the Employee and its bytes are on disk.
3. `test_a_caller_without_write_on_the_employee_is_refused_before_any_file` PASSED with the Employee write check removed: a plain employee is refused one step earlier, on the submission. It now uses an HR Manager tied to one branch and an employee in another branch, so only that check can refuse.
Without break-testing we would have shipped a Desk-save test that could never have caught the crash it was written for. That is the argument for the practice.

**A case failing overall is not evidence that each test in it failed.** My first filter reported the batch, not each test, and missed "Ran 1 test" (singular) and failing test names; that is why the whole run was restarted rather than because of `--test` (which is `multiple=True`, `frappe/commands/testing.py:294`, and a two-test call ran 2 tests). Per-test pass/fail was then recorded. Re-reading all cases: sibling-passes found = 1 (the `outlives` test, case "Employee.image points at the joiner's own file"); the Desk-save test (case "login not kept in step") is the second; one test passed outright (the no-write test). So 3 tests could not fail as written, all fixed. Two cases were skipped by the first run on pattern counts (failed log row, sendBeacon) and re-run.

**Fresh failing-first checks (a) to (c) for ALV-590, at HR User:**
- (a) guard removed: `AssertionError: PermissionError not raised`.
- (b) `user` back to level 0: `'s045.s590victim@example.com' is not false : a direct save aimed user at another account` and `0 != 2`.
- (c) `status` at level 2 (the trap): `'Invited' != 'Cancelled'`.
- Restored: the module ran 4 OK.

## Seven dimensions, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | one lock and one read per upload; a retake deletes one row |
| Security | improves, with a named widening | export and purge stay narrow, refusals logged under the real endpoint, `legal_hold` at level 1, exact file identity. Widened by Surbhi's decision: HR User write/create, and the joiner's photo becomes a staff photo. |
| Reliability | neutral to improves | the swallowed log row and the never-blocking copy; a failed delete leaves the old file and no orphan bytes (proven) |
| Scalability | neutral | no loops over headcount; no job |
| Maintainability | degrades slightly | second tuple, second patch, a file-identity rule to remember. Pins and break-tests offset it. |
| Data integrity | improves | exactly one file per type, bytes follow the row, trace merged |
| Compliance / privacy | mixed, by decision | login creation leaves a durable row; HR User can edit joiner personal data; the photo copy widens who sees the face (agreed) |

## Gaps (accepted by the coordinator, wording kept)

- **AC-104 structural:** the row lock is proved to be taken before the read; a two-thread race is not run.
- **AC-71:** the allow-list key set has no separate test.
- **AC-116:** the 121st save returning 429 over real HTTP has not been run; the decorator tuples are tested.
- **AC-132:** the defaults 180 and 45 are pinned; the ranges (180 to 365, 30 to 60) are not re-proved by me.
- **AC-29:** a manual check with an EMPTY result. Nobody has checked whether a plain HR User can save the prefilled Employee at DTC. No test assumes it.
- **AC-126:** not done.
- **Orphaned photo File row:** if the copy dies between `_store` and `Employee.image`, an Employee-owned File can be left with no pointer (no savepoint, because Frappe says not to use one with file writes). Accepted simplification.
- **Not checked in a browser:** the Desk buttons and the confirmation text; the old joining page after the label and photo-sentence changes.

## What skipping the login step does, in plain words (for the release)

The Desk-save docstring called this a crash. That was only true on an unpatched Frappe. Our own image patches Frappe's `file.py` (`ALVORAA PATCH 078`).

- **On a Frappe carrying the patch** (our own bench, and CI): if `_keep_the_login_in_step` is skipped, nothing crashes. The Desk save of that employee adds one extra `File` to the User, and the login's picture is out of step with the employee's. That is a quiet inconsistency, not an error.
- **On a Frappe without it**: ERPNext's `Employee.update_user()` would hit the upstream `TypeError` and the Desk save would fail.
- **Do dev and production carry the patch?** Proven from the repo only: `deploy/Dockerfile` lines 164-166 run `scripts/patch_frappe_binary_file_content.py` and then its `--check` at image build, so any image built from this Dockerfile has it. Not checked: the files inside the running dev and production containers. I am not allowed to touch them. Slice 078's notes say a tenant on an image built before that patch is covered only by its separate workaround. The release check is to read `file.py` in the live container for the marker.
- Test `test_a_desk_save_of_that_employee_afterwards_does_not_raise` checks the trigger (no new File on the User; `user_image` equal to the image), so it catches the problem with or without the patch.

## Fix round 1 (7 Dec 2026) - corrections to this file

- **Wrong earlier: HR User read on `legal_hold`.** An earlier line said wave A gives HR User read on `legal_hold`. The code gives no level-1 row to HR User. The code is right (fail closed); the line is corrected above.
- **Wrong earlier: the link confirmation photograph line.** The notes said it was built. It was not; only the result lines were. It is now in `alvoraa_joiner_submission.js` (review M-2).
- **SEC-12 item 4 is withdrawn** by the security reviewer. `01c` said the 429 refusal reaches the security log. It does not: `field_app_limits.py:25` imports `field_app_errors.refuse`, which throws and writes no security line. That clause could not be met as written. Nothing in this slice relied on it.
- **Export and purge refusal wording.** An HR User refused on export or purge used to read "Only HR can invite a joiner." It now reads "Only an HR Manager can do this." (spec 13.5). Make, cancel and count keep the invite sentence.

## Fix round 1 - what changed and how it was proven (7 Dec 2026)

Built on rebased HEAD `b7492ba7`; fix commits on top. Nothing pushed.

| Finding | Fix | Where |
|---|---|---|
| B-1 export left on | `"export": 0` on every inserted `Custom DocPerm`: the HR User level-0 insert and the level-1 insert in `joiner_hr_user_and_legal_hold_098.py` (3 rows made by 2 insert statements), the level-2 insert in `joiner_sign_in_field_level_alv590.py` (3 rows, 1 insert statement). 6 rows, 3 insert statements | the two patch files |
| B-1 test | One-run test of the full ten-right vector (`NEVER_FOR_HR_USER`) on every row the patch made; the repeat check is a separate test; a third test for the ALV-590 patch | `test_joiner_098_roles.py` |
| M-1 | `end_the_sign_in` logs the refusal (`log_refusal` plus an Error Log row, row name only) and `return False`. Nothing else read the throw: the only caller, `_close_the_sign_in`, ignores the return value | `joiner_invite.py` |
| M-2 | Pre-link sentence added to the Link dialog in `_()`, pinned by a source test | `alvoraa_joiner_submission.js`, `test_joiner_098_pins.py` |
| M-3 | AC-13 over real HTTP (GET and POST, with an HR Manager control that must get the file); AC-34 Access Log not readable by HR User | `test_joiner_098_roles.py` |

**Tests that ran a patch twice before asserting:** 1 found (`test_a_site_with_custom_rows_gets_exactly_three_and_a_second_run_adds_none`), replaced by the one-run test plus a separate repeat test. The other `patch.execute()` calls in the file run once (the reverse and Employee-snapshot tests also call `reverse()`, which is the thing under test). No other wave A test file imports either patch.

**Break-tests (each undone, test seen failing, restored):**

| Break | Test | Failure text |
|---|---|---|
| remove `"export": 0` from the HR User insert | `test_one_run_on_a_site_with_custom_rows_gives_hr_user_exactly_read_write_create` | `AssertionError: 1 != 0 : HR User was given `export` by one run` |
| same | `test_a_second_run_changes_nothing` | `AssertionError: Tuples differ` (the second run corrects export 1 to 0) |
| remove `"export": 0` from the ALV-590 insert | `test_the_alv590_patch_also_writes_no_stray_right` | `AssertionError: 1 != 0 : System Manager: `export`` |
| remove the ALV-590 guard | `test_cancel_leaves_an_account_that_is_not_a_joiners_untouched` | `AssertionError: {'enabled': 0, 'roles': []} != {'enabled': 1, 'roles': ['System Manager']}` |
| put a throw back in the guard | same | errors with `PermissionError: x` from the cancel |
| `export_submission` gated on `HR_ROLES_WIDE` | `test_an_hr_user_is_refused_on_get_and_on_post_and_gets_no_file` | `AssertionError: 200 != 403` for get and for post, and `2 != 0 : a refused export left an Access Log row` |
| HR User given read on the Access Log (two Custom DocPerm rows, removed after) | `test_an_hr_user_cannot_read_the_access_log_and_an_hr_manager_can` | `AssertionError: True is not false` |
| remove the new sentence from the dialog | `test_the_link_dialog_tells_hr_about_the_photograph_before_they_press_link` | `AssertionError: "Their photograph, if they sent one, becomes {0}'s staff photo." not found in ...` |

Not browser-checked: the Desk dialog text (pinned by source only).

### Fix round 1 - test runs after the rebase (site `test_site`, one module at a time, `alv098-bench`)

| Module | Result |
|---|---|
| `test_joiner_098_roles` | Ran 20, OK |
| `test_joiner_098_pins` | Ran 8, OK |
| `test_joiner_098_photo` | Ran 7, OK |
| `test_joiner_end_sign_in_alv590` | Ran 4, OK |
| `test_joiner_words_305` | Ran 2, OK |
| `test_joiner_to_employee_082` | Ran 33, OK |
| `test_joiner_079` (re-run: the guard and the refusal wording sit on its paths) | Ran 92, 91 OK, 1 error: `test_the_setup_wizard_first_admin_is_made_without_it`, `DuplicateEntryError` on `s345.first.admin@example.com`. That test leaves its User behind on every pass (its cleanup is not committed), so a second run on the same site fails. Cleared the leftover by hand and the test passes alone. A defect in that old test, not in this round. |
| `test_joiner_guard_alv396_399`, `test_joiner_sign_in_alv394` (callers of `end_the_sign_in`) | Ran 15 OK; Ran 29 OK |

# Wave B - the joiner one-page form (branch slice/098b-joiner-page, local only, not pushed)

Built on origin/dev 0d420080. origin/dev was fetched again at the end and had not moved (HEAD..origin/dev is empty), so no rebase and no incoming diff.

## What was built, file by file

| File | What it does |
|---|---|
| `alvoraa_portal/alvoraa_portal/www/joining.html` | The joiner form is now one scrolling page: ten fields, documents and photo on one screen flow. Page size 45,881 bytes by `wc -c` on this branch (the brief said 45,874; 7 bytes apart, not explained), under the 48 KB gate (49,152). |
| `alvoraa_portal/alvoraa_portal/joiner_public.py` | Send checks the format of what was typed (mobile, emergency phone, email, address of 5 or more, names of 2 or more). A draft still stores anything. A required document is answered by a file only; "I will bring it" no longer counts. `submit_invite` has no bringing parameter. |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | HR settings dialog wording: a required document must be sent; a warning when Aadhaar is set to Must send (a warning, never a block). The warning colour is `var(--amber)`. |
| `hrms/hrms/alvoraa_org_structure/settings.py` | One settings comment reworded (old phrase). |
| `alvoraa_portal/alvoraa_portal/tests/test_joiner_098b.py`, `joiner_098b_format_fixture.json`, `alvoraa_portal/tests/joiner_page_098b_test.js`, `scripts/run_dom_tests.js` | New tests. One fixture of accepted and refused values is read by both the Python and the page test, so the two cannot drift. |
| `test_joiner_078.py`, `test_joiner_079.py` | Old tests updated for the one page and the new refusals. |
| `docs/slices/098-joiner-one-page-hr-user/` | 00b impact analysis, spec additions, 07 DevOps section. |

## Test results (site `test_site`, stack alv098b, one module at a time)

- 098b 18 OK (re-run after the test fix below); 078 55 OK; words_305 2 OK; 098_files 17; 098_roles 20; 098_photo 7; 098_pins 8; to_employee_082 33; joiner_079 92 OK. DOM suite 45 run, 0 failed. These were proven by the previous engineer on this stack; only 098b was re-run in this round.
- `test_portal_security_010`: the first run had 13 errors "No module named frappe.core.doctype.individual_goal" because `alvoraa_goals` was not installed on the site. Installed with `bench --site test_site install-app alvoraa_goals` (as ci.yml does). Re-run: 45 OK and 5 OK (bench prints two batch summaries). One intermediate run had 4 errors (timestamp mismatch, deadlock). Cause: two test runs overlapped on the same site; a clean single run is green. No error was caused by wave B.

## Two defects found and fixed in this round

1. `check_design_system.py` FAILED on this branch ("hrms-employee.html: 1 loose_colours") and passes on clean origin/dev. So the earlier belief that it fails only on files wave B did not touch was wrong for this check. Cause: wave B's Aadhaar warning in `portal.js` used `#8a5a00`. Fixed with `var(--amber)`; the check now says OK.
2. `test_an_old_promise_on_a_row_counts_for_nothing` could not fail: with a promise counted, the empty form was still refused for another reason. It now asserts the missing document is named.

## Break-checks (named test, break, fail, restore; `git status` clean each time)

| Break | Test that failed | Failure |
|---|---|---|
| mobile first digit `[6-9]` replaced by any 10 digits | `test_the_server_agrees_with_every_row_of_the_shared_fixture` | `True is not false : ('cell_number', '5123456789')` |
| address minimum 5 changed to 4 | same test | `True is not false : ('current_address', 'Agra')` |
| the send-time wrong-value check removed (`_wrong_looking`) | `test_a_draft_stores_a_wrong_value_and_send_refuses_it_by_label` | `ValidationError not raised` |
| a "bring it" promise counted as an answer | `test_an_old_promise_on_a_row_counts_for_nothing` (after strengthening) | `'S079 Appointment letter' not found in ['Your mobile number']`; before the fix it passed with the break in place |

## Seven dimensions, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Same endpoints. The format check is a few regexes on at most 10 values at Send. Page 45,881 bytes, inside the gate. |
| Security | improves | A required document cannot be skipped by a promise (SEC-6). Format checks run on the server, not only in the page (SEC-9). A draft stores anything, so nothing is lost. `submit_invite` accepts no new parameter. |
| Reliability | improves | Send refusal names both what is missing and what looks wrong, with next steps. Digits are ASCII 0-9, so Devanagari digits are refused. |
| Scalability | neutral | No new query, no new table, no background job. |
| Maintainability | improves | One fixture feeds the Python and the page tests. Cost: `joining.html` is large (677 lines changed). |
| Data integrity | improves | Wrong-looking values cannot be sent. Old "bring" promises stay on rows as history and count for nothing. Not changed: nothing is migrated. |
| Compliance / privacy | neutral | No new field is shown or logged. Refusals name a label, never the value. Aadhaar stays voluntary by warning (counsel, 31 Oct 2026). |

## AC-41 (page length on a phone)

At 360 px wide, with 10 fields, 5 documents and the photo: 3,795 px = 5.0 screens fresh, and 4,257 px = 5.6 screens with every line showing. Surbhi accepted about five screens with no cut on 7 Dec 2026. These figures were measured by the previous engineer; I did not re-measure. Re-check on dev is **not done** (nothing is pushed).

## Static checks

- `check_design_system.py`: failed on this branch because of wave B (see above); fixed; OK now. Clean origin/dev 0d420080 (temporary worktree, removed): OK.
- `check_scope_traps.py`: fails the same way on clean origin/dev and on this branch ("hrms/.../employee_ctc_break_up.py cannot be parsed" and "1 unsafe use(s) of permitted_employee_filters"). Neither file is in wave B's diff. Run with local Python 3.9.6, so the parse error may be the old Python; CI runs it on its own Python. The "unsafe use" line is identical on both, so wave B did not cause it.
- `ruff` is not installed here, so it was not run. CI runs it.

## Gaps

- AC-41 re-check on dev: not done, needs a push (**temporary debt**, done after Surbhi says push to dev).
- Page size differs by 7 bytes from the figure in the brief (**acceptable simplification**, both under the gate).
- Not run: the full suite (**intentional trade-off**, 7.75 GB VM; CI runs it).

## Fix round 1 (7 Dec 2026) - after the tester's FAIL (04-test-report.md)

Built on 57f35c86. origin/dev fetched before commit: still 0d420080, nothing came in. Own stack `alv098b-*` on network `b098net` with explicit subnet 10.222.98.0/24, site `test_site`, apps erpnext, hrms, alvoraa_portal, alvoraa_goals. Removed at the end.

### What changed (4 files plus 2 test files)

| Item | Fix | Where |
|---|---|---|
| D1, US-15 (AC-106 to 112) | The held line reads "Sent: {name}. Sending another one replaces it." The buttons swap to "Choose another file" / "Take a new photo" (documents and photo), on open and at once after a send. {name} is the joiner's own file name in this visit and the document's name after a reload (the photo reads "Your photo", words already on the page). The server's stored `joiner-...` name is never put on the page. A refusal with an earlier file says "That did not reach us. Your earlier file is still held. Try again in a moment."; with none, the old "Nothing is lost" sentence; a server sentence, when there is one, is shown as before. No answer at all (the browser's "Failed to fetch") says "We could not tell whether this arrived. Press the button again. It will replace the file, not add another." A failed Needed document shows HR's contact line under it. One upload at a time, no automatic retry: unchanged, already built. | `www/joining.html` |
| D2, AC-118 | `isAadhaarName` is now `/aa?dhaa?r\|uidai/i`: matches Aadhaar, Aadhar, Adhaar, Adhar, UIDAI. It no longer matches "Radar" (the old pattern did, a false warning). | `public/js/ess/portal.js` |
| D3 | `.alert` is no longer hidden when the bar collapses, so "Not sent yet..." stays readable after a muted Send at 360 px. The alert is cleared at the first keystroke in a field, so it does not sit in the one-line bar while the person types. The bar's look is unchanged. | `www/joining.html` |
| D4 | The spec says a sign-in that has ended shows the single "finished its job" screen (02 line 109). A 403 on a save, an upload or Send now shows that screen, with no retry timer and no "try again". The tester's line that recorded this as a KNOWN GAP was changed to assert the fix (two assertions: zero timers, panel shown). This is the only existing assertion I changed. | `www/joining.html`, `joiner_page_098b_test.js` |

### Left alone, with the reason

- **D5 (AC-44, 195 px).** Design not changed. The tester measured 244 px at a true 360 px with a Needed document outstanding (195 px without one; the contact line adds about 50 px). I did not re-measure after this round; the only bar change is that the alert is no longer hidden while typing. Surbhi decides: raise the limit, or drop the contact line from the bar.
- **D6 (address is a textarea; AC-78 says `type="text"`).** Not changed. A textarea cannot carry a type, and an address can run to several lines. Suggest the spec says "a text box". Surbhi or the BA decides.
- **D7 (AC-53 "one more save before Send").** Not built, on purpose: Send carries every value itself (`submit_invite(values=...)`), so nothing is lost without the extra save. Suggest the AC is reworded.

### Tests added (the tester's red tests were not weakened)

Page: in-visit swap and file name, stored name absent from the page, sign-in ended at Send. Settings: "Radar" shows no warning.

### Break-checks (fix undone in the repo, named assertion failed, restored, `git status` clean)

| Fix | Break | Assertion that failed |
|---|---|---|
| held line | words back to "Sent." | AC-106/107 a held document says what is held |
| photo buttons on open | swap removed | AC-106 the held photo's buttons |
| button swap after a send | swap removed | AC-106 after a send the buttons swap at once |
| joiner's own file name | page shows the server's name | AC-106/107 own file name, and AC-107 stored name nowhere |
| no answer | falls back to the old text | AC-109 no answer at all (got "Failed to fetch") |
| earlier file held | sentence not chosen | AC-108 |
| contact line | removed | AC-111 |
| D3 | hide rule put back | AC-46 on a 360 px phone the message is visible |
| 403 on save | check removed | sign-in ended mid-form (two assertions) |
| 403 at Send | check removed | sign-in ended at Send |
| UIDAI | pattern without it | AC-118 dialog and card |
| Radar | old broad pattern | "Radar" shows no false warning |

### Results

Own stack, `test_site`, one module at a time (proven, summary lines read from the logs):

| Run | Result |
|---|---|
| test_joiner_098b | 23 OK (includes the 48 KB gate) |
| test_joiner_078 | 55 OK |
| test_joiner_079 | 92 OK |
| test_joiner_words_305 | 2 OK |
| test_joiner_098_files | 17 OK |
| test_portal_security_010 | 45 OK and 5 OK (two batches) |
| DOM suite (`scripts/run_dom_tests.js`) | 45 run, 0 not run, 0 failed on the second run. The first run said 1 failed and the output tail did not name it; it did not repeat on an unchanged tree, so I treat it as a load flake (inferred, not proven). `joiner_page_098b_test.js` alone: 141 pass, 0 fail. `portal_settings_dialog_310_test.js` alone: 91 pass, 0 fail. |
| `check_design_system.py` | OK |

Page size: `joining.html` is **47,955 bytes** against the 48 KB gate (49,152). It was 45,881 before this round; US-15 added 2,074 bytes. Margin left: 1,197 bytes. Not run: ruff (not installed here), the full suite.


## Review fix round 1 (8 Dec 2026) - after the architect (SHIP WITH FIXES) and security (two P3s) reviews

Built on 8090bde4. Own stack `alv098b-*`, network `b098net` with explicit subnet 10.222.98.0/24, `test_site` with erpnext, hrms, alvoraa_portal, alvoraa_goals. Removed at the end.

| Item | Fix | Where |
|---|---|---|
| M1 (P2) Send races a blur save | Test first: `test_m1_...` lets another save commit right after `_mine()` reads the row. With the fix removed it fails with `TimestampMismatchError`; with it, Send works. Fix: at the top of `submit_invite`, lock the row (`for_update`) and `doc.reload()`, the same lock `upload_invite_file` uses. | `joiner_public.py` |
| F-B1 (security P3) wrong 429 wait | The server did not put the wait in the body. The four joiner endpoints now sit under the existing `desk_request` wrapper, which puts `code` and `values.retry_after_s` in the body. The page reads `body.values.retry_after_s`. Spec AC-57 wants a number ("Wait 30 minutes"), so the number is kept, not dropped. Test `test_fb1_...` uses real HTTP, sends 11 Sends, and reads the real 429 body (`code` TOO_MANY_TRIES, `retry_after_s` above 0). The page test's 429 stubs now use that real shape. | `joiner_public.py`, `www/joining.html` |
| m2 (P3) 403 mid-form wording | `ended(err)` copies the server's sentence into the card, as `begin()` already did. A lapsed session now reads "Please sign in."; a real ending still reads the spec's words (the server's `_gone()` sentence is the same text). | `www/joining.html` |
| m1 (P3) prototype parity | The open "+ N more" list has a Hide button (the same button, reading "Hide" while open), and tapping a name closes the list and jumps (01b 5.1). A Needed document gets "! Needed - add this to send" under it after a jump or a muted Send, not on a fresh page, like the fields. The prototype file itself is not in the repo; I built from 01b section 5.1 and the review's note of prototype lines 323 and 353 (not checked against the drawing). | `www/joining.html` |
| Nit | Unused `S.sent_one` deleted. | `www/joining.html` |
| m3 (P3) shrink test | Possible without canvas: the test gives jsdom a stand-in canvas that records what the page asks of it. It proves a big photo is drawn at 1600 px, saved as JPEG at 0.82, and the smaller copy is what is sent; a PDF is never drawn; a photo the browser cannot read goes as it is, with no error. It does not prove real image quality or phone orientation: human case H2 stays. | `joiner_page_098b_test.js` |

Page size: `joining.html` is **48,646 bytes** against the 49,152 gate (up from 47,955; 506 bytes of room left).

### Break-checks (fix undone, named assertion failed, restored, `git status` clean)

| Fix | Assertion that failed |
|---|---|
| M1 lock and reload | `test_m1_...` errors with TimestampMismatchError |
| F-B1 `desk_request` | `test_fb1_...`: `None != 'TOO_MANY_TRIES'` |
| F-B1 page reads the old place | AC-57 exact 429 sentence (said "1 minutes") |
| 403 sentence | lapsed session shows the server's sentence |
| Hide text | the open list's button reads Hide |
| close on jump | tapping a name closes the list (3 assertions) |
| Needed line | after a muted Send the Needed document says so |
| shrink size / PDF rule | AC-113 and AC-114 |

One guard I added first (`t.required &&` on the Needed line) could not be made to fail, because the line only shows for items the bar listed, and the bar lists only required ones. I deleted it (subtract pass).

### Results

Own stack, one module at a time (proven, summary lines read from the logs): test_joiner_098b 25 OK (23 plus the two new), test_joiner_078 55 OK, test_joiner_words_305 2 OK, test_joiner_098_files 17 OK, test_portal_security_010 45 OK and 5 OK (two batches), test_joiner_079 92 OK. DOM suite 45 run, 0 not run, 0 failed (`joiner_page_098b_test.js` alone: 155 pass). `check_design_system.py` OK. Not run: ruff (not installed), the full suite.

Not changed: F-B2 (an over-HTTP test that a token-less POST is refused) and wave A's F1 stay open as the security review says; m5 (the pre-main count) and m4 (write 49,152 into AC-139) are paper items for Surbhi and the BA.
