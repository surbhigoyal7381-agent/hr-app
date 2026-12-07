# Slice 100 - implementation notes (build in progress, local only)

Worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, started from `9f71c6a2`. Nothing pushed. Tests run on the private stack `alv585-*`: image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` (id `112e8e11d146`), `frappe.__version__` printed `16.35.0`, `grep -c "ALVORAA PATCH 078" file.py` printed `3`. Fresh site `test_site`, no published ports.

**This build is PARTIAL. Parts built, parts not built, and gates still shut are listed below. Nothing here is approval to deploy.**

## Built and proven on the private stack (Frappe 16.35.0)

| Item | Where | Proof |
|---|---|---|
| Copy at hire: each document becomes an unattached private File owned by Administrator; checklist row set Received (never Verified); a type not on the checklist gets a row; savepoint per file; no cleanup after a failure (OPS-46) | `hrms/.../employee_documents.py` (`store_a_copy`, `record_received_copy`), `joiner_to_employee.py` (`_copy_the_documents`) | `test_slice_100_documents.py`, 17 tests, all green |
| Bytes survive the invite's 45-day delete, both lanes (shared address; own bytes after NULL hash), via the production `delete_the_documents` (OPS-39 items 1, 2, 4) | same | tests `..._share_an_address`, `..._has_no_hash` |
| A source missing on disk: counted, no copy row, link completes (OPS-39 item 3) | same | `..._source_missing_on_disk...` |
| Employee delete refused: `File` `has_permission` hook, explicit `return True` for every other right, `user` argument used, no broad except (OPS-41) | `employee_documents.file_has_permission`, `alvoraa_portal/hooks.py` | test, plus `frappe.has_permission` through the real registration |
| D12 enforced on the server (`employee_can_act` inside `attach_document`); a renewal clears a past expiry; `verified_*` kept on Expired; replaced file kept in `earlier_copies` | `employee_documents.py`, `Employee Document` JSON (new field) | 5 statuses tested |
| New upload endpoint `send_my_document` (base64, 5 MB, JPEG/PNG/PDF by first bytes, 10 an hour, row lock, no `file_url` argument); `attach_my_document` removed; `get_my_documents` no longer returns the address and `can_upload` uses the predicate | `hr_api.py`, `portal.js` | decoder tested. **The endpoint itself, over HTTP, is not tested** |
| Employee's own reader `open_my_document`; HR set opens any type in scope; `zip_files` System Manager only, both method names | `employee_documents_read.py`, `hooks.py` | tests; both names asserted in `frappe.get_hooks` |
| Expiry job: row `modified` now moves, one counts-only log line, HR notices scoped by `permitted_employees`; **employee's own bell kept** (coordinator call) | `employee_documents.py` | existing `test_expiry_job` still green |
| Part C counting half only (D18). Raw setting, fails closed, deletes nothing | `joiner_housekeeping._count_documents_past_retention` | 2 tests |
| Door test (AC-18), in-process through Frappe's own `find_file_by_url`, twice | `TestTheDoor` | see finding 1 |

**Break-tests, each after a commit, each watched going red then restored:** owner reset removed (1 test red); copy attached to Employee (3 red); delete veto removed (1 red); D12 lock removed (1 red). **Not done:** the NULL-hash-before-delete break (the two lane tests are the shape it needs; I did not run the break), AC-64's replacement break, and breaks for the notice scope and the retention count.

**Hook cost (measured, 1000 calls, private stack):** `read` 3.27 s with hook vs 3.42 s without (noise, about 3.3 ms a call, dominated by other work); `delete` 0.102 s vs 0.076 s, so about 26 microseconds extra on delete. Not a measurable cost.

**Regression runs, all green:** `test_joiner_to_employee_082` (33), `test_joiner_098_photo` (7), `test_employee_documents_078` (21), `test_joiner_098_pins` (8), `test_company_scope_078` (9), `test_mini_profile_078` (12), `hrms ... test_employee_documents` (8), JS: `portal_role_card_097a_test.js` (45), `portal_joiner_079_test.js` (40), `portal_role_card_097a_qa_test.js` (14).

## Findings

1. **HR Manager can also fetch a copy by address while the invite file exists** (not only HR User, as the analysis said). Measured: before the invite's delete, HR Manager and HR User get it, the employee herself and an unrelated employee do not. After the delete, nobody does. Same cause as before: the invite is attached to a record they can read. Not new, recorded.
2. **Inserting a child row with `insert()` re-attaches the copy to the Employee** (Frappe's on_update hook). The test caught it. Both new rows now use `db_insert`.
3. Two existing tests changed on purpose: `test_a_non_ticked_type_is_refused` (HR now opens any type, AC-28; the tick is still tested by taking HR roles off the list, and a new test pins the HR case) and the two JS tests that pinned the old position of the role card.
4. The fresh stack had no Gender rows and `throttle_user_limit` must be an integer (`--parse`); `hrms` tests need `--skip-before-tests` because `before_tests` trips the Alvoraa Joiner role guard. I did not check whether that last one fails on `origin/dev` too.

## Separate item, added after the strategy gate: My profile layout (product owner)

Layout only. `home.html`: "Your role" moved into the existing `.myp-two-up` grid as its first cell, so it sits beside "Your details" when there is room and stacks in source order on a phone. `panels.css`: one rule, `.myp-two-up>:empty{display:none}`, so an empty role cell (a login with no employee) takes no column. **The picture banner stays full width** (her confirmation). No `order:`, `align-items:start` and the 36em cap untouched, no wording changed. Two JS tests updated. **Not done: the 390 px check in a real browser.** The three JS DOM tests pass, which prove order, not width. The reviewer should look at it at 390 px and on a laptop.

## Built since the first hand-back (all on the private stack, Frappe 16.35.0)

| Item | Where | Proof |
|---|---|---|
| **Part A screens.** Confirm read `what_will_be_copied` (name, designation, branch, joining date, document TYPES, no address); the Desk dialog lists them before the press; the result dialog reports copied / not copied counts; HR removal `remove_employee_document` (HR set, in scope, reason required, Comment on the Employee, access-log row, row back to Pending, copy deleted, invite bytes kept); HR "Earlier copy" and "Remove" buttons in the Positions drawer; `open_earlier_copy` does not trust the name in `earlier_copies`; HR list shows every document with a file; the HR bell says the copy is safe (AC-121); new access-log `source` options | `employee_documents_read.py`, `joiner_to_employee.py`, `alvoraa_joiner_submission.js`, `portal.js`, `joiner_housekeeping.py`, access-log JSON | `TestPartAScreensAndHr` (6 tests) |
| **Part D.** Daily chase `chase_documents`, cron `0 9 * * *`, **ships OFF** (`alvoraa_document_chase_on` = 0), one digest per employee naming TYPES only, `last_chased_on` stamp, a commit per employee; "Pending for you" inbox part `documents` (0 with no query while off; derived, nothing stored); both settings keys (`alvoraa_employee_document_years` 5 to 8, `alvoraa_document_chase_on` 0/1) on Org Setup, System Manager only | `employee_documents.py`, `hrms/hooks.py`, `inbox_api.py`, `next-frame.js`, `settings.py` | `TestTheChaseAndTheTask` (4), inbox suites 042 (32) and 034 (17) green |
| **Part B, server side.** Date of birth, personal email and permanent address tickable on BOTH keys; `ctc`, `pan_number`, `bank_ac_no` refused by name with W13's words (D21); a tick that adds a private detail is refused without the current `warning_version`; the Version record carries `audience`, `private_added`, `warning_version`, counted on the server (`manager_audience`, `position_readers` moved into `hrms`); each private read is logged and **withheld if the log row cannot be written** (Q4) | `people_fields.py`, `settings.py`, `positions_profile.py`, `leaver_report.py`, `people_settings.py` | `TestPartBVisibility` (8) |
| **Upload end to end** as the employee herself: refusals store nothing, a good upload is Administrator-owned and undeletable by her, a replacement keeps the earlier file, another person's row is refused | | `TestTheEmployeeUploadEndToEnd` (4) |

**All four break-tests that were open are now done and each went red for the right reason:** NULL hash after the copy (2 red), notices to every HR Manager again (1 red), retention count ignoring the cutoff (1 red), no daily stamp (1 red). **This stretch's break-tests (each after a commit, each watched going red, each restored):** (1) AC-64: `ctc`, `bank_ac_no`, `pan_number` added to `MANAGER_SEES_FIELDS` -> `test_slice100_a_locked_name_written_straight_into_the_setting_reaches_nothing` red with the real pay, bank and PAN values in the answer (I first gave the test employee real values; with none, the break would not have shown). (2) The `File` permission hook commented out -> the new HTTP delete test red. The first HTTP version stayed GREEN with the hook off, because the file was owned by Administrator and Frappe refuses that on its own; the file is now owned by her, so only the hook stands in the way. (3) The `zip_files` override commented out -> the HTTP zip test red (the unprotected call returned a zip). (4) `warning_version` dropped from the Positions Save -> `portal_visibility_100_test.js` "Save posts ... warning_version 100-1" red. Not break-tested: the other 38 JS checks and the strings test.

### Wording status
- **Closed by the owner:** W9 (CTC, D19), W8 (HR Manager and System Manager only, D20), W13 (show the refusal, D21). W1, W2, W3, W5, W6, W7, W10, W11, W12: **approved** (coordinator, 7 Dec). They are signed off; I do not mark them unapproved.
- **W4 is HELD for counsel.** `joining.html` **deliberately still carries today's sentence, "A photograph of an identity card is deleted sooner - after {1} days", which will be untrue once Part A ships** (the document copy is kept after the invite's file goes). This is not an oversight. A test pins that it is still there. The page payload already carries `employee_document_years`. **Release step after counsel replies, one line:** replace the `keeps` string in `www/joining.html` with the AC-32 sentence and pass `D.employee_document_years` as the third `fill` argument. The replacement string is in the first commit of this branch's history only for reference (AC-32 in the spec has the words).
- **CTC label (D19):** the picker and the managers dialog say "Cost to company (CTC)" in the line that explains why it is not offered. The annual example has no home yet because the field is not tickable. **The "HR Manager or System Manager" sheet sentence (D20) is not built** (it belongs to the employee's sheet, which is not built).

## Existing tests I changed on purpose in this stretch (Part B)
`test_leaver_report_089` (2), `test_leaver_report_089_qa` (3 assertions), `test_my_photo_078` (3), `test_alternative_number_080` (2), `test_second_emergency_contact_495` (1): each pinned "date of birth, personal email and permanent address are never offered". They now pin the three locked names instead, and the manager list is eight, not five. One test is renamed to `test_company_email_and_gender_never_appear_even_when_everything_is_ticked`, because personal email may now appear when ticked.

## Part B screens (built, branch commit after `baad18ce`)
Org Setup now draws the two cards to the approved prototype: scope badge, chips with the word "Private", a standing line per card (who chose it, when, the count then and now, "This has grown since it was chosen", "This is not a lock"), a picker grouped Work / Private (Positions) and Everyday / Private (managers), a "Review and save - N new private detail(s)" button, and the warning panel (what each shows, a fixed example marked Sample, the server's audience with roles, "not a lock", the record-keeping line, "Go back" and "Save"). Save sends `warning_version`; a server refusal is shown with its reason (W13, D21). `ctc`, PAN and bank have no tick; the picker says why. The standing line reads each key's own Version row (`_standing` in `people_settings.py`). The Positions drawer (`MPF_FIELDS`) now draws the three private details when ticked. Proof: `portal_visibility_100_test.js` (39 checks, registered in `run_dom_tests.js`, count 44 to 45), plus four existing pins moved on purpose (faces 078: 11 to 14 details; leaver 089: 3 to 6 ticks).

Wording that moved with the screens (say if you want either reverted): `mpfPromise()` no longer says date of birth and personal contact details are never shown (it would now be untrue); the two `LABELS` fallbacks in `settings.py` no longer say "can never be chosen" / "only phone, home address and emergency contact" (AC-68).

## NOT built (honest list)
- **Drawn but left out of the Org Setup screens, each a difference from the prototype that needs your yes:** (1) the "Private documents" group (Aadhaar and PAN image) on the Positions dialog and its "Nothing is masked" paragraph: documents stay on their own picker (D14); (2) the "all {312} people in their company and branch" figure on the Positions panel and scope line: the server has no per-company count to send, and a tenant-wide figure would be wrong, so the line says "everyone in their company and branch" with no number; (3) the HR-Manager view of the cards (no Change button, shorter refusal): the whole Org Setup card is hidden from a non-System-Manager today, as before.
- **The employee's own "Who can open your documents" sheet and My documents card text** ("Kept for 5 years after you leave...", the amber "Your manager can see" lines, W8's role line) and **the team card footer lines** (AC-66, W11): not built. W8 reads from `HR_ROLES` once that sheet exists.
- **AC-51's "recount and refuse once if the browser's figure differs"**: the browser sends no figure, so there is nothing to compare; the server's own count is what is recorded.
- **The 30-a-day limit** (dropped by decision). **The delete branch of Part C** (dropped, D18).
- **Inbox "documents" row**: the route is `#home`, a placeholder; where "Pending for you" should open is **unconfirmed**. Its browser rendering is not tested.
- **Hindi/translation rows:** new strings are wrapped in `drT` but no translation rows were added.
- **`test_joiner_079` (Python):** 92 tests OK, but it took 1840 s (the first batch stopped at 1500 s and printed nothing, which is why I called it unknown). I did not check whether it is that slow without this slice. Also green after the Part B screens: `test_people_settings_078` (22), `test_joiner_words_305` (2), `test_leaver_report_089` (47), `test_admin_call_paths` (13), hrms `test_cover_policy` (25), and the slice's own `test_slice_100_documents` (46 before the last two edits; the strings test and the locked-name test were fixed and the locked-name test re-run green; the strings test was not re-run after its fix) and `test_slice_100_http` (4).
- **The full DOM runner:** 484 checks passed with no failure before it reached the last file; `portal_wall_chart_test.js` is slow (225 checks, passes when run alone). I did not see the runner print its final line.
- **390 px check:** done on a **static mock built from the real `.myp-two-up` rule**, not on the real page, screenshots in the scratchpad at `/private/tmp/claude-501/s/666196354205/scratchpad/wide.png` and `narrow.png`. At 1280 px "Your role" and "Your details" sit side by side and the two stacked cards fall to a second row; at 390 px all four stack in source order. The mock had no `box-sizing`, so its cards overflow slightly on the right; that is the mock, not the page. **A static mock, not the real page. The real page at 390 px is unverified and must not be called done; the test engineer must look at it.** The new warning panel is also unchecked at 390 px (it reuses the picker's phone rules; there is a one-column rule for its rows).

## D17 counts on DTC (run by the coordinator, read only; I did not touch production)
| Question | Result |
|---|---|
| `max_file_size` | 0 |
| `allowed_file_extensions` | empty |
| strip EXIF on upload | 1 (on) |
| AC-102: Received/Verified documents already past their expiry | 0 |
| OQ-1: the three held invites | all `Submitted`, `legal_hold = 1`, 13 files between them, none has made an employee |
| OQ-2: enabled users with read on Employee | **462 - a ceiling, not the exposure** (it counts every role that can read Employee, not people who can reach a copy) |
| HR User without HR Manager | one |

## Release sequencing requirement (Finding 1, said as a requirement)
**At DTC the HR Manager and HR User address window does not close by itself.** Until an invite's own files are deleted, HR Manager and HR User can fetch the copy's bytes by address (measured). The three DTC invites are under legal hold precisely so their files are NOT deleted, so **the window stays open until each hold is lifted, one invite at a time, after its copy has been read back and seen to open** (OPS-28 as amended, OPS-40). Release steps: (1) ship Part A; (2) run the OPS-47 read-only counts; (3) read back each copy; (4) lift one hold; (5) next morning, re-run the counts; (6) next invite. The Aadhaar invites wait for counsel's written confirmation (AC-39). Lifting a hold is one-way.

## Gates

- **Wording:** thirteen undrawn sentences, all approved (D22). W14 was blank and W15 was never written, so there are 13, not 15. **W4 alone is held for counsel**; `joining.html` keeps today's sentence until counsel replies (see the release step above: it is untrue the day Part A ships, and the swap is one line).
- **Named compliance owner:** the founder, Surbhi, interim. Recorded; not acted on until she confirms.
- **Still shut:** W4, counsel's reply on the Aadhaar invites (AC-39), and the lifting of DTC's three holds, which is a release step in sequence (below), not a build step.

## Tidy-up

Stack `alv585-*` is stopped, not removed, so the proof can be re-run. Teardown (`docker rm -f -v alv585-bench alv585-db alv585-redis`, `docker volume rm alv585-sites`, `docker network rm alv585net`) waits until the slice is on dev. One file, `/tmp/hookcost.py`, was copied into the private container with `docker cp` for the timing; the rule forbids `docker cp` as a deploy step and this was not one, but I am naming it.
