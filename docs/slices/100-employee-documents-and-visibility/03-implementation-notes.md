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
- **W4 is SETTLED (D27, 7 Dec).** The page now carries the approved sentence; the old "deleted sooner" sentence is gone and its pin replaced. Derived from counsel answer 3, not approved by counsel as wording (see D27 above).
- **CTC label (D19):** the picker and the managers dialog say "Cost to company (CTC)" in the line that explains why it is not offered. The annual example has no home yet because the field is not tickable. The "HR Manager or System Manager" sheet sentence (D20) is built on the employee's sheet, read from the server's role list.

## Existing tests I changed on purpose in this stretch (Part B)
`test_leaver_report_089` (2), `test_leaver_report_089_qa` (3 assertions), `test_my_photo_078` (3), `test_alternative_number_080` (2), `test_second_emergency_contact_495` (1): each pinned "date of birth, personal email and permanent address are never offered". They now pin the three locked names instead, and the manager list is eight, not five. One test is renamed to `test_company_email_and_gender_never_appear_even_when_everything_is_ticked`, because personal email may now appear when ticked.

## Part B screens (built, branch commit after `baad18ce`)
Org Setup now draws the two cards to the approved prototype: scope badge, chips with the word "Private", a standing line per card (who chose it, when, the count then and now, "This has grown since it was chosen", "This is not a lock"), a picker grouped Work / Private (Positions) and Everyday / Private (managers), a "Review and save - N new private detail(s)" button, and the warning panel (what each shows, a fixed example marked Sample, the server's audience with roles, "not a lock", the record-keeping line, "Go back" and "Save"). Save sends `warning_version`; a server refusal is shown with its reason (W13, D21). `ctc`, PAN and bank have no tick; the picker says why. The standing line reads each key's own Version row (`_standing` in `people_settings.py`). The Positions drawer (`MPF_FIELDS`) now draws the three private details when ticked. Proof: `portal_visibility_100_test.js` (39 checks, registered in `run_dom_tests.js`, count 44 to 45), plus four existing pins moved on purpose (faces 078: 11 to 14 details; leaver 089: 3 to 6 ticks).

Wording that moved with the screens (say if you want either reverted): `mpfPromise()` no longer says date of birth and personal contact details are never shown (it would now be untrue); the two `LABELS` fallbacks in `settings.py` no longer say "can never be chosen" / "only phone, home address and emergency contact" (AC-68).

## Built in the last stretch (commit c7553232, local only)
- **Employee card and sheet (US-12, W7, W8).** My documents shows "HR added your joining documents on {date}", "Kept for {N} years after you leave. Then deleted." (N from the server), who can open them, and an amber line per ticked audience naming the fields and the date, never a person. The "Who can open these?" sheet takes its role line from the server's `HR_ROLES` ("HR Manager or System Manager"). Data comes from `what_is_shown_about_me`. Proof: `portal_visibility_100_test.js` (55 checks); four break-tests (role list, ask-HR line, "manager: not shown", recorded line) each went red and were restored. While writing the test I found the card said "Your manager: not shown" even when a manager field was ticked; the condition was wrong and is fixed.
- **Behaviour change you should know about (W12):** a failed load now shows "We could not load your documents." with Try again, and an employee with no checklist now sees the card with "HR holds no documents for you yet." instead of no card.
- **Team-card footers (AC-66, W11):** "Opening private details is recorded." only when a private detail is on the card; "Need something not shown here? Ask HR." on every card. They live in the existing personal-details card, which shows only when something is ticked, so a team card with nothing ticked shows neither line.
- **Inbox "documents" row:** opens `/hrms-employee#my-profile`, the only page with Upload. The link allow-list in `next-inbox.js` was widened for that one route. Pinned in `next_panels_test.js` (51), break-tested.
- **AC-51:** the browser sends `audience_shown` (the count it drew) with `warning_version`. On a private add the server recounts and refuses, with its reason, if they differ or the count is missing (fails closed). The panel then redraws with the new count. Proof: Python AC-51 tests, JS redraw test. The AC-51 comparison itself was NOT yet break-tested in Python when I wrote this line; see the result in the hand-back.
- **Per-company figure:** a single "all N" does not exist because readers have different company and branch scopes. The Positions panel says "The widest of them can open up to {N} active people." (maximum over the readers). Cost: one count query per reader, capped at 100 readers; past the cap the number is dropped and the sentence with it. The card scope line carries no number. The figure is an upper bound, not an exact count of one person's audience.
- **Hindi:** 103 rows added to `hi.csv`. **Machine-drafted by me and not reviewed by a native speaker.** All users are `en` today (ALV-462), so it does nothing yet. A test pins that every new sentence has a row.
- **Strings test:** `test_slice100_every_new_sentence...` and the whole `test_slice_100_documents` module: 52 tests, OK (seen this stretch).

## Decided by her and built (D25, D26, D27; 7 December 2026)

**D25: the HR Manager gets the two visibility cards.**
- Server: `people_settings.py` gets `_require_visibility_editor` (HR Manager or System Manager) for `get_people_settings` and for `set_people_setting` on the two visibility keys. `hrms/.../settings.py` gets `may_change_access_key`: a System Manager may change any access key; an HR Manager only `alvoraa_manager_sees_team_details` and `alvoraa_positions_profile_fields`. `get_visibility_warning` uses the same check. `_require_system_manager` still guards `get_document_type_choices`, `who_can_open_positions` and every other key. I had to touch `hrms/.../settings.py` as well as `people_settings.py` because the real gate (and the audit row) is `_set_access_setting` there.
- A System Manager still gets the whole payload. An HR Manager gets `_visibility_cards()` (`visibility_only: 1`): the two cards, and no other setting's value. The screen draws the Positions section and the managers section only, without "See who" and without the leaver-role setting. Two template lines now say "HR Manager or System Manager".
- The audit row is written by the same code as before, so its owner is the HR Manager's own login. Proved over HTTP.
- **Tests I moved on purpose:** `test_people_settings_078.test_an_hr_manager_is_refused_on_every_one_of_them` (the loop now skips the Positions-fields key; the other three are still refused) and `test_people_settings_078.test_an_hr_manager_cannot_even_read_the_card`, renamed `test_an_hr_manager_reads_the_two_visibility_cards_and_nothing_else`. Both are the old AC-93 and AC-96 pins, which D25 reverses. `test_leaver_report_089.test_the_card_payload_is_system_manager_only...` was not moved: its user is a manager, and a manager is still refused.
- New: `test_slice_100_d25.py` (4 tests, real HTTP as HR Manager, HR User, employee). The test engineer's `test_slice_100_proof.py` has its own D25 tests against the cover endpoint.

**D26: the Private documents group on the Positions dialog.**
- **Decision: one stored value, not a second key.** The Aadhaar and PAN images are Employee Document Types in the existing `alvoraa_positions_document_types` key. The Positions dialog group and the document picker are two views of that one list, so they cannot disagree: un-ticking in one place un-ticks it in the other because there is only one place it is stored. I did not invent a second key.
- Which types count as Aadhaar or PAN: **by name** (`aadhaar`, `aadhar`, or the word `pan`), from the tenant's own Employee Document Types. No such type is created for a tenant; if none exists the group says so. **Assumption to confirm:** DTC's type names. I did not look at production.
- Both doors go through one gate: the warning version, the AC-51 recount, the Version row (`private_added` lists the type names) and the standing line. The document picker used to save these with no warning; it now gets the same panel for an Aadhaar or PAN tick. The standing line on the Positions card names the image ("Aadhaar card (whole image)") and reads who chose it from either key's record.
- The "Nothing is masked" paragraph sits inside the group and says a reader sees the whole document image, not a masked number.
- Saving the Positions dialog writes the details key, then (only if the images changed) the document-types key. If the second write fails the screen says the first was saved.
- **Open question for her (my judgment call, I did not widen it):** the document-types key is still **System Manager only**, as D25 says every other key is. So an HR Manager who is not a System Manager does not see the Private documents group at all and cannot tick an image. If she wants the HR Manager to tick the images, the document-types key needs the same two-key treatment as the visibility keys. Trade-off: that lets an HR Manager open identity images to every Positions reader.
- Tests: `test_slice_100_d26.py` (6 tests, including real HTTP: HR Manager, HR User, employee and an approver-role user are refused the image tick and its warning); 13 new DOM checks in `portal_visibility_100_test.js` (now 71).
- "Manager, store manager, supervisor or peer": the server checks roles, not job titles, so the test uses users holding only Employee, or Employee plus Leave Approver and Expense Approver. **Not checked:** a role literally named Store Manager or Supervisor does not exist on this test site.
- Hindi: 9 more rows, machine-drafted, unreviewed.

**D27: W4 is settled.**
- `joining.html` now says the approved sentence, word for word, except that the retention figure prints as a number ("5 years") rather than the word "five", because it is read from `alvoraa_employee_document_years` (5 to 8) and not typed. Her call if she wants the word. All three numbers come from settings and are filled from the reply `open_invite` sends. `{2}` is the new placeholder.
- **Wording provenance, said plainly: the sentence was derived from counsel's written answer 3 and approved by the owner as wording. Counsel did not approve the wording: the owner decided not to send the letter.** The letter stays at `docs/legal/2026-12-07-the-joining-form-sentence.md` as the record of what was derived and when.
- The old pin was replaced (`test_slice100_the_joining_page_carries_the_approved_w4_sentence`). `test_slice_100_w4.py` renders the real template and the real `open_invite` reply with three sets of numbers (5/180/30, 7/90/20, 8/60/10) and checks the sentence each time.
- Hindi row added: machine-drafted, unreviewed, like the others. Count: 103 + 1 + 9 = 113 rows, none reviewed by a native speaker.
- **Found, not changed:** the HR-facing settings card text in `portal.js` (about line 10483) still says "A photograph of an identity card is deleted sooner - after {0} days." after the not-joined sentence. It is not what the joiner reads, but it has the same ambiguity. Say if you want it changed.
- **The HR Manager's other settings tests that the container could not see:** after any `git checkout` the Docker bind mount shows the old file until the container restarts. I lost one break-test run to that and redid it with in-place edits.

## NOT built (honest list)
- **The 30-a-day limit** (dropped by decision). **The delete branch of Part C** (dropped, D18).
- **`test_joiner_079` (Python):** 92 tests OK earlier, 1840 s; I did not check whether it is that slow without this slice.
- **The full DOM runner:** the whole runner's final line was not seen; `portal_wall_chart_test.js` is slow.
- **390 px check:** done on a **static mock built from the real `.myp-two-up` rule**, not on the real page. **A static mock, not the real page. The real page at 390 px is unverified and must not be called done; the test engineer must look at it.** The new warning panel and the employee sheet are also unchecked at 390 px.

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

## Round 1 fixes after the test report (verdict FAIL, 04-test-report.md)

Worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`. Nothing pushed.

| Item | What changed | Proof |
|---|---|---|
| D2 privacy | The removal reason is no longer a Comment (a Comment on an Employee is readable by anyone who can read the Employee). It is a new read-only `reason` field on `Alvoraa Photo Access Log`, which only HR Manager and System Manager can read. **The spec text for AC-114 ("Comment on the Employee") is wrong and needs the business analyst to change it.** A release needs `bench migrate` for the new field. | `test_slice100_priv12_...` reads four URLs as manager, peer and employee over real HTTP, with an HR control |
| D1 | Removal clears number, earlier copies, received and verified stamps, and deletes the current and earlier copy files (own `empdoc-` copies only). The log row is written first, so a failed log removes nothing. | `test_slice100_ac114_...` |
| Stale test 1 (078 AC-65, AC-45) | I trusted the **spec** (AC-28: HR opens any type that has a file). The two 078 tests moved: HR sees every type with a file; a reader who is not HR sees only ticked types. | `test_employee_documents_078` |
| Stale test 2 (089) | I trusted **D25** (HR Manager may set what managers see). The test now asserts an HR Manager may set the manager key, is still refused the leaver role, and both leave a Version row (rule `089-SEC-8` for the confirm key). | `test_leaver_report_089` |
| Her decision: document-types key | Open to HR Manager. Warning panel, `warning_version`, AC-51 recount and Version row kept. A non-System-Manager may change **only** the Aadhaar and PAN image names in that key. The engineer's "every other key refused" test (case2) now excludes the docs key, on purpose. | `test_slice_100_d26` check 4, `test_slice_100_proof` case2 |
| Her decision: HR retention text | The settings card states three facts (employee records: years; not-hired invites: days; document copies on an invite: days), each number read from settings. Numeral "5 years" kept. | `portal_visibility_100_test.js` |
| AC-26/27 | A real out-of-scope row and a made-up row now refuse with the same words and run the same checks. | `test_slice100_ac26_ac27_...` (proof and perf) |
| Performance | `position_reach` uses one bulk scope read (`permitted_employee_filters_many`) and counts once per distinct scope. On `browser_site` (1,000 employees, 93 readers): reach **0.03-0.05 s, 14 queries** (was 0.54-0.72 s steady, 2.23 s cold by the engineer, about 180-365 queries); Positions warning **0.04 s, 18 queries** (was 0.53-0.72 s, 184-187 queries); Managers warning 0.002 s. Measured by me, warm. Not measured cold after a restart. | `test_slice_100_perf` equality pin and query-count pin |
| AC-86 | Added the 20-row truth table and a scan that no other file keeps its own status tuple. | `test_slice_100_ac86` (break-tested: dropping the `collect_from` clause turns the table test red) |

## AC trace for the 34 ACs with no tag (by hand, against the test method names and bodies)

Labels: **covered** (I read the test and it checks the behaviour), **partial**, **untested** (no automated test I can find), **not code** (a release check or a decision).

| AC | Verdict | Where |
|---|---|---|
| 7 | partial | `test_slice100_a_source_missing_on_disk_is_counted_and_leaves_no_copy` covers unreadable bytes. The log-line wording and the unmatched type case are untested. |
| 8 | untested | no test pins the "{x} of {y} copied" text for this slice |
| 14 | untested | the footer and the amber "Nothing is lost yet" note have no test |
| 15 | untested | "No photograph is on this invite" has no test |
| 32 | covered | `test_slice100_the_joining_page_carries_the_approved_w4_sentence`, `test_slice_100_w4` |
| 33 | covered | `test_slice100_zip_files_is_refused_to_hr_under_both_of_frappes_names`, `test_slice100_zip_files_is_for_system_manager_only` |
| 35 | untested | the removal of share and export from Employee Self Service is not pinned here |
| 36 | covered | `test_slice100_the_two_screens_use_none_of_the_words_counsel_would_not` |
| 37 | not code | release check |
| 44 | superseded | D25 opened both cards to HR Manager; replaced by `test_slice100_d25_case1..4` |
| 46, 47, 48, 49 | covered by DOM test | `portal_visibility_100_test.js` (button wording, panel on new private tick only, panel text); the equal-size "Go back" and "Save" check is not measured |
| 50 | partial | `test_slice100_the_manager_audience_is_the_distinct_managers_not_the_rows`; the M1-M5 seeded case (A = 2, R = 7) is untested |
| 52 | covered | `test_slice100_the_private_names_must_be_warned_for_and_the_record_holds_the_audience`; the break-it (Version insert raises, default unchanged) is untested |
| 53 | covered | same test (save refused with no `warning_version`) |
| 54 | untested | removing a private tick, no panel, Version row with empty `private_added` |
| 56 | covered | `test_slice100_the_three_locked_names_are_refused_by_name_and_nothing_is_saved`, `test_slice100_the_locked_names_are_pinned_to_level_1_and_the_private_ones_are_not` |
| 57 | not code | `[IF CHOSEN]`, option not chosen |
| 58 | untested | nothing new ticked at ship, no data migration |
| 59 | covered | `test_slice100_the_card_data_carries_each_keys_own_standing_line`, `test_slice100_the_standing_line_sees_the_audience_grow` |
| 62 | partial | `test_slice100_a_manager_reads_a_ticked_private_detail_and_it_is_recorded` covers the manager side; the Positions reader scope is untested |
| 67 | untested | moving a report to another manager, nothing cached |
| 86 | covered now | `test_slice_100_ac86` |
| 91 | partial | `test_slice100_the_upload_decoder_refuses_before_storing` refuses a GIF, bad base64 and oversize; an mp4 renamed .jpg is not tried |
| 105 | partial | `test_slice100_the_chase_reminds_once_a_day_and_only_for_open_rows` and `..._a_received_or_verified_row_is_never_chased`; the HR-collected, Left and no-login rows are untested |
| 109 | covered | `test_slice100_the_chase_does_nothing_while_switched_off`, `..._the_inbox_part_is_zero_when_off_and_the_list_when_on`, `..._the_chase_switch_accepts_0_or_1_only` |
| 119 | untested | a diff scan, not a test |
| 121 | covered | `test_slice100_hr_bell_says_the_copy_is_safe_when_there_is_one` |
| 122 | untested | the `joiner linked to an employee` counts line |

Untested, plainly: 8, 14, 15, 35, 54, 58, 67, 119, 122. Partial: 7, 50, 62, 91, 105. I did not write tests for these; each is a test-engineer job and I list them rather than guess.

## SEC and PRIV ids to tests (so an auditor can ask by id)

| Id | Test(s) |
|---|---|
| SEC-1 | `test_slice100_sec1_*` (three in `test_slice_100_proof`), `test_slice100_door_while_the_invite_file_exists_and_after_it_is_gone` |
| SEC-2, SEC-3 | `test_slice100_the_three_locked_names_are_refused_by_name_and_nothing_is_saved`, `..._a_locked_name_written_straight_into_the_setting_reaches_nothing` |
| SEC-4 | `test_slice100_the_private_names_must_be_warned_for_and_the_record_holds_the_audience`, `test_slice100_the_two_keys_are_independent`, `test_slice100_d25_case1..4` |
| SEC-5 | `test_slice100_a_manager_reads_a_ticked_private_detail_and_it_is_recorded` |
| SEC-7 | `test_slice100_employee_cannot_delete_a_document_file_but_hr_can`, `test_slice100_ac115_...` |
| SEC-9 | `test_slice100_sec9_*`, `test_slice100_zip_files_*` |
| SEC-10 | `test_slice100_sec1_the_hr_reader_serves_the_bytes_to_hr_logs_it_and_refuses_everyone_else`, `test_slice100_if_the_log_cannot_be_written_the_private_detail_is_withheld` |
| SEC-11 | `test_slice100_only_open_statuses_can_be_replaced_on_the_server`, `test_slice_100_ac86` |
| SEC-12 | `test_slice100_ac95_generic_upload_file_cannot_attach_to_another_employee`, `test_slice100_someone_elses_row_is_refused` |
| SEC-14 | `test_slice_100_d26` |
| PRIV-3 | `test_slice100_the_private_names_must_be_warned_for_and_the_record_holds_the_audience` |
| PRIV-4 | `test_slice100_the_positions_warning_carries_a_reach_and_the_record_holds_no_user_names` |
| PRIV-5 | `test_slice100_counts_leavers_past_the_years_and_deletes_nothing`, `test_slice100_the_retention_years_accept_5_to_8_only` |
| PRIV-7 | `test_slice_100_w4` |
| PRIV-8, PRIV-9 | `test_slice100_a_renewal_clears_the_past_expiry`, `test_slice100_a_replacement_keeps_the_earlier_file_for_hr` |
| PRIV-10 | `test_slice100_an_hr_manager_hears_only_about_people_in_their_scope`, `test_slice100_the_chase_reminds_once_a_day_and_only_for_open_rows` |
| PRIV-12 | `test_slice100_priv12_*` |
| PRIV-13 | `test_slice100_priv13_ac116_*` |
| SEC-6, SEC-8, SEC-13, PRIV-1, PRIV-2, PRIV-6, PRIV-11 | no test carries the id; SEC-6 is `test_slice100_the_confirm_read_names_types_and_returns_no_address` by content. The rest are not tested by id. |

These are mapped by test name and body, not by renaming 70 tests. I did not rename tests, because a rename breaks the engineer's tags.

## Break tests this round (each mutated in place, run, restored; worktree clean after)

| Break | Test that went red |
|---|---|
| AC-92: raise the send limit from 10 to 100000 | `test_slice100_ac92_the_eleventh_send_in_an_hour_is_refused_and_refusals_count` |
| D2: write the reason as a Comment again | `test_slice100_priv12_...` |
| D1: stop clearing `document_number` | `test_slice100_ac114_...` |
| D1: stop deleting the earlier copy files | `test_slice100_ac114_...` |
| AC-26/27: put back the old code (real row and made-up row refuse by different routes) | `test_slice100_ac26_ac27_...` |
| Bulk scope: drop the branch narrowing | `test_slice100_perf_every_kind_of_reader_gets_the_same_scope_in_bulk_as_one_at_a_time` |
| D26: remove the "only the private types" rule | `test_slice100_d26_check4_...` |
| HR retention text: hard-code 5 years | two cases in `portal_visibility_100_test.js` (7 years, 8 years) |
| AC-86: drop the `collect_from` clause | `test_slice100_ac86_the_twenty_row_truth_table` |

My **first** AC-26/27 break (only re-raising `_guard`'s refusal) did **not** turn the test red, because `_guard("-")` gives the same words for a made-up row. That break did not recreate the old behaviour, so it proved nothing. The second break, which restores the old two-route code, did. The test checks that the two refusals are equal, not what the words are.

## Final green runs (restarted the container first; test_site)
`test_slice_100_documents` 52 OK, `test_slice_100_proof` 18 OK, `d25` 4 OK, `d26` 6 OK, `w4` OK, `perf` 3 OK, `http` 4 OK, `ac86` 2 OK, `test_leaver_report_089` 47 OK, `test_employee_documents_078` 21 OK, `test_people_settings_078` 22 OK, hrms `test_cover_policy` 25 OK. JS: visibility_100 76, next_panels 51, next_frame 88, portal_faces_078 185, portal_joiner_079 40, portal_leaver_report_089 37, portal_settings_dialog_310 75, all with 0 failed.

## Stop-the-line: one photo-access-log row opened by name (company scope)

The log had a row filter for lists and **no `has_permission` hook**, so an HR Manager of company A could fetch a company B row by name through `/api/resource/<doctype>/<name>`, `frappe.client.get` and `frappe.desk.form.load.getdoc` (proven by the test engineer; I re-ran it red before the fix). **The gap predates the `reason` field**: on production today a cross-company read of a photo-access row by name is possible. The row carries the employee, the document type and who opened it. Hard to exploit: row names are random and no screen shows another company's name to an out-of-scope user. Both facts are true; neither lowers the urgency.

Fix: `hooks.py` `has_permission["Alvoraa Photo Access Log"] = register_notice.notice_has_permission` (the shape already used for Register Notice and Punch Change; it returns an explicit bool, never None, and a row with no employee is refused). Siblings: every `permission_query_conditions` entry in `alvoraa_portal/hooks.py` now has a `has_permission` entry (11 and 14, none query-only). **Not checked:** in `hrms/hooks.py` three doctypes have a query condition and no `has_permission` entry at top level: PMS Business Goal, PMS Calibration Session, Policy Acknowledgement. This slice does not touch them.

Proof (`test_slice_100_logscope`, plus the engineer's `test_slice100_d2_...` in `test_slice_100_round2`): out-of-scope HR Manager refused by the three routes; in-scope HR Manager and System Manager still read the row by all three; lists still scoped. Break 1 (hook removed): both go red. Break 2 (hook returns None, Frappe reads None as refusal): the engineer's refusal test stays green and **my in-scope test goes red**, which is the trap named in the brief.

**Release plan:** this needs a `hooks.py` change (a normal deploy; hooks load at process start, so restart) and `bench migrate` (the new `reason` field from round 1).

**Open and not mine to fix without a brief:** `test_slice_100_round2.py` (engineer, untracked) has 9 other red tests at `c1861e7c`+: ac105, ac119, ac122, ac50, ac7, d1 (failure after bytes deleted), priv1, priv2, remarks. I did not look into them.

## Round 2 fixes (the test engineer's nine red tests)

**AC-50, what "a manager" now means.** Spec 7.5, which I had not followed: an Active employee with an enabled login whom at least one other Active employee reports to. Reach = the Active people who report to those managers. The old code counted distinct `reports_to` among Active employees, so a Left manager and a disabled-login manager counted. On the seeded case (M1 Active 5 reports, M2 login disabled 2, M3 Left 3, M4 only report Left, M5 Active 2) the old function adds **4 managers and 12 people**; the new one adds **2 managers and 7 people**. Old figure measured by the engineer's run (4, 12); new by `test_slice100_ac50_...` in `test_slice_100_r2fixes`. The Managers dialog line ("about N people") was a second, separate count in `people_settings.py` (two places); both now read `manager_audience()`, as AC-50 says. Reach (`position_reach`) does not have this fault, by reading the code: it counts Active employees inside each reader's scope, and readers come from `position_readers()`, which already keeps only enabled users. Not measured with a seeded disabled reader.

**D1, the half-way case. Choice: the bytes are the last irreversible step.** The log row, the row update and the summary refresh happen first and are committed; only then are the files deleted. A failure before the commit leaves the row, the log row and the bytes as they were. A failure while deleting a file, after the commit, leaves the row cleared and **unreferenced bytes left on disk**; it is logged (Error Log, title "Employee document removal", the File name only). The trade: unreferenced bytes on disk, logged, in exchange for never showing a broken link. A row can no longer point at a missing file. **Nothing cleans those bytes up.** I grepped for `empdoc-` and the only readers are the document reader, the portal's own list and this removal; `expense_evidence.py` sweeps other prefixes. It is a slow disk leak, not a correctness bug, and it is also a retention question: those bytes are a person's document that HR removed. The same kind of leftover is made when a joiner's copy is stored for a type whose row is already Received or Verified ("already there"): `store_a_copy` runs before `record_received_copy` leaves the row alone. Not fixed; it needs a decision on a purge job.

**AC-7 and AC-122.** The failure log line now carries the invite id and the type name (the exception class only, never its text). The `joiner linked to an employee` line now ends with `documents: {copied} copied, {already} already there, {failed} failed`. `record_received_copy` returns True when it wrote and False when it left a Received or Verified row alone; `documents_copied` in the link result no longer counts the "already there" ones.

**PRIV-1.** Code moved, to match the spec: a blank category is now sensitive in both places `people_settings.py` decides it (the Positions card list and the type choices). A type cannot be saved with no category (the Select starts on "Identity", itself sensitive), so the engineer's first version of the test, which expected a mandatory error, could never pass; the test engineer withdrew that and agrees the spec was right. My test sets a blank by direct write.

**PRIV-2. Not changed, needs a decision.** `test_slice100_priv2_...` finds the word "masked" on an Aadhaar line in `www/joining.html`: first an HTML comment in the source (not shown to the joiner), then the shown sentence from slice 079, "Use the masked copy if the issuer offers one. For Aadhaar, download the masked Aadhaar from the UIDAI website." That sentence tells the joiner to send a masked copy; it does not say our copy is masked. AC-17 as written ("masked" only inside "Not masked" or "Nothing is masked") would force removing advice that 079 added on purpose. The sentence of the spec that is stricter than its aim is **AC-17** (and AC-75 in the same words). I did not touch the product text or the test. It is still red.

**AC-105 and AC-119.** The code was right. Both of the engineer's versions fail because they never switch the plan feature on (`employee_documents`), so the plan gate refuses before the code under test. My versions in `test_slice_100_r2fixes.py` switch it on and pass. The engineer's two should add the same setUp.

**remarks.** Marked `@unittest.expectedFailure` with a comment naming ALV-611. Production behaviour untouched.

**Break tests (each mutated in place, run, restored):** AC-50 old distinct count back: `test_slice100_ac50_...` red. PRIV-1 old expression back: `test_slice100_priv1_...` red. D1 bytes deleted first again: `test_slice100_d1_a_failure_after_the_bytes_are_deleted_...` red. AC-122 counts removed from the line: the AC-122 test red. AC-7 type name removed: the AC-7 test red.

**Siblings found and not verified.** In `hrms/hooks.py`, PMS Business Goal, PMS Calibration Session and Policy Acknowledgement have a `permission_query_conditions` entry and no top-level `has_permission` entry. I did not check whether something else covers them and did not touch them. Raised separately by the coordinator.

**Full suite.** Not re-run after the hook fix. I started a full `alvoraa_portal` run and stopped it on the coordinator's instruction before it finished; I quote nothing from it. The full-suite result is the test engineer's.

**Release plan:** `bench migrate` (the `reason` field on `Alvoraa Photo Access Log`) and an app restart (the new `has_permission` entry in `hooks.py`; hooks load at process start).

## Gates

- **Wording:** thirteen undrawn sentences, all approved (D22). W14 was blank and W15 was never written, so there are 13, not 15. W4 is now settled too (D27).
- **Named compliance owner:** the founder, Surbhi, interim. Recorded; not acted on until she confirms.
- **Still shut:** counsel's reply on the Aadhaar invites (AC-39), and the lifting of DTC's three holds, which is a release step in sequence (below), not a build step.

## Tidy-up

Stack `alv585-*` is stopped, not removed, so the proof can be re-run. Teardown (`docker rm -f -v alv585-bench alv585-db alv585-redis`, `docker volume rm alv585-sites`, `docker network rm alv585net`) waits until the slice is on dev. One file, `/tmp/hookcost.py`, was copied into the private container with `docker cp` for the timing; the rule forbids `docker cp` as a deploy step and this was not one, but I am naming it.

## Round 3 (8 Dec 2026): D28, D29, test fixes

Worktree `.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, built on `6b6c25ff`.

**D28, the hire dialog.** `joiner_to_employee.link_the_employee` now also returns `documents_not_copied_types` (type names only), `delete_on` (user-formatted date, from `joiner_housekeeping._days("alvoraa_joiner_document_days", 45)`, today + days because the link closes the row; empty under legal hold), `legal_hold`, `invite_older_than_document_days`, `document_days`. `_copy_the_documents` collects the failed type names. `alvoraa_joiner_submission.js` now prints "Documents: {x} of {y} copied.", the amber `role="alert"` note per failed type ("Nothing is lost yet. The original {type} stays on this invite until {date}. Add it on {first name}'s record before then.") with a link to the Employee, the deletion footer when all copied, and "No photograph is on this invite." (plus the 45-day line only when the invite is older). Under a legal hold the date is not promised; I wrote the "kept while a legal hold is on" wording (AC-10's sentence for the footer; a variant for the amber note, which is new text for the analyst to confirm). Old line "N document(s) could not be copied ... Download them now" removed, because it contradicts "Nothing is lost yet". Hindi rows added (machine-drafted) for all new sentences.
The count is x = documents newly copied, y = copied plus failed. A document already on the record is neither a new copy nor a failure, so it is left out of both; AC-8 says the counts come from what happened (accepted by the coordinator).
The date is today plus the document period, not the row's `closed_on` plus the period. They are the same value today because linking closes the row. If linking ever stops closing the row, this date must be read from `closed_on` instead (accepted by the coordinator).
Node runner: before 6 pass / 5 fail; after 16 pass / 0 fail (I added 5 cases: named type and date, link and alert, footer date, legal hold, old invite).
Break-tests (each restored): count line without "of" -> 2 red; footer text changed -> 2 red; no-photograph text changed -> 1 red; type list emptied -> the named-type case red; "Nothing is lost yet" removed from the fallback note -> red; removed from the named-type note -> first stayed GREEN (no case asserted it), so I added that assertion and re-broke: red; employee link broken -> red.

**D29.** Read `portal.js`: nothing needed to change for the "not a masked number" sentences. AC-60 positive check had no sentence, so on the owner's approval I added "This is not consent. It is a record of your choice." to the one visibility panel (`visPanel`, used by the manager and Positions doors), as a separate drT string, with its Hindi row. Note: AC-60 already carries this wording; the old one survives only in the corrections table as history "This record is not employee consent."; the analyst must change it to this one. `portal_visibility_100_test.js` line 136 now removes that exact sentence before the word check (76 pass).

**Test fixes, NOT RUN.** `test_slice_100_documents` manager-audience test now asserts the 7.5 rule; `test_slice_100_r2fixes` ac50 sets `enabled` after the employee is saved. Both only `py_compile`d. The test engineer must run them.

**Not checked:** the server side of D28 (`link_the_employee` new keys, `formatdate`, `_days`) was not run, because the container is off limits; no Python test asserts the new keys yet. `frappe.utils` names are imported the same way elsewhere in this app.

## CI static checks on the rebased branch (8 Dec 2026)

Built on branch alv585-employee-documents, worktree .claude/worktrees/alv585-employee-documents, head 2291fe74 (origin/dev at 2b078baa, 0 behind).

**check_app_integrity.py: fixed (commit 496d473d).** Section 5 (cross-app imports into hrms) only knew functions and classes, so slice 100's imports of constants and submodules were reported missing. Now a top-level `X = ...` or `X: T = ...` counts, and `from pkg import name` is accepted when `<pkg>/name.py` or `<pkg>/name/__init__.py` exists. The constants rule is used in section 5 only, not for hooks.py or patches.txt handlers. Before: 1143 checks, 17 problems. After: 1143 checks, OK. Break test: a temporary file with a missing constant, a missing submodule and a constant assigned inside a function was reported 3 of 3 (the valid submodule import beside them was not); file removed.

**check_design_system.py: red, and it IS this slice's, not dev's.** At origin/dev 2b078baa the check passes. On our branch it fails with 4 radii and 1 emoji. Cause is commit 86bd9139 (Part B, Org Setup visibility cards): two `border-radius:4px` rules (`.vis-sample` and one other, both in the page's includes) add a fourth radius beside 2px, 999px, 6px; and a literal warning sign U+26A0 in the `vis-h` dialog heading. Not fixed here, awaiting a decision.

**Design-system check fixed, 8 Dec 2026 (commits fe2e3cd8, and the radius commit after it).**
- The warning sign in the visibility dialog (`portal.js`, `vis-h`) is now an inline SVG (same amber via currentColor, still aria-hidden). A close match, not pixel-identical; not seen in a browser.
- **Decision by the product owner, 8 Dec 2026:** the two `border-radius:4px` rules in `panels.css` (the amber badge rule and `.vis-sample`) now use `var(--r-sm)` (6px). Reason: no 4px token exists, and she preferred corners 2px rounder than the approved prototype over loosening the blocking radii limit or adding a fourth shared token. Only these two rules changed.
- Result: `hrms-employee.html` 3 radii, 0 emoji, check OK. Integrity check still 1143 checks, OK.
- Open: one look at the dialog and the badge in a browser.

## Two red tests (8 Dec 2026)
- `test_notices_076.test_the_two_doctype_sets_stay_disjoint`: the pin moved from 7 to 8 because slice 100 added the `documents` inbox part to `ROW_KEYS`; it is not a notice doctype (checked by hand). Run on `proof_site`: passes.
- 098 AC-34 (access log read by an HR Manager): NOT fixed, stopped for a decision. The Alvoraa Joiner Submission carries no company field, and a joiner access-log row names no employee, so there is no company to scope it by (fields read from the doctype JSON). Options are in the report to the coordinator.

## D37: joiner access-log rows scoped by company (8 Dec 2026)
- Fields: `company` (Link Company) on Alvoraa Joiner Submission and on Alvoraa Photo Access Log. The submission fills it on insert from the HR person's company when they look after exactly one; a person with several picks it on the form (the one visible change); a non-System Manager cannot name a company outside their scope.
- Writer: `joiner_invite._write_joiner_row` copies the submission's company. It is the only writer of the log with no employee (all seven insert sites listed by grep; the other six set `employee`).
- Rule: `register_notice.notice_has_permission` and `photo_log_query_conditions`. A log row with no employee is opened by System Manager/Administrator, and by an HR user whose permitted companies include the row's company. A row with an employee: unchanged. A row with no company: System Manager only.
- Patch `joiner_rows_get_a_company_d37` (in patches.txt): fills old submissions from the sole company of the sender, then old log rows from their submission. Rows it cannot place stay empty (System Manager only). Row counts for DTC: not checked.
- Tests (test_joiner_098_roles): AC-34 green; other-company HR Manager refused by name and in the list; System Manager opens by name; no-company row; patch; new-invite company; out-of-scope company refused. Break tests: comparison forced true in the hook, then in the list SQL; each turned the other-company test red.
- Not run: `bench migrate`. On proof_site only, the two doctypes were synced with `frappe.reload_doc` so the new columns exist.
- Known: branch-limited HR is not narrowed for these rows (they have no branch). The list SQL needs the new column, so deploy and migrate go together.

## D37 re-check fixes (8 Dec 2026, commit 7aed460c)
- R13: once an invite has a company, only a System Manager may change it (`_set_the_company`). Empty to set is still allowed within the saver's own companies. The submission still has no row filter (pre-existing, not touched).
- R14: a NEW invite with no company is refused when the saver covers anything but exactly one company. Older rows without a company still save, so housekeeping and expiry are not blocked. The Administrator account is exempt (not a person; bench and test inserts). Not checked: a System Manager at DTC on a live site.
- Patch: no longer guesses from the sender (they may have moved or look after several). Company comes from the invite, else `Employee.company` of the linked employee, else the site's only company. Otherwise the row stays empty and System Manager only. The wrong sentence about a remedy is removed. The single-company-site branch is not covered by a test (the test site has two companies).
- Tests: `test_joiner_098_roles` 30 tests OK, `test_slice_100_logscope` run. Break tests: with each guard disabled its own test went red ("ValidationError not raised").
- Not run: `bench migrate`.

## Round 4 (8 Dec 2026): D39.1 and D40, the retention sentence and the two warnings

Worktree `.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, built on `4e51185e`.

**D40.1, the card sentence.** `portal.js:5243` now says "Kept for at least {0} years after you leave." (`{0}` still `d.years || 5`). Files that quoted the old words and were changed: `portal.js`, `translations/hi.csv` (key and Hindi line replaced; the Hindi is machine-drafted, as before), `tests/portal_visibility_100_test.js` (now also asserts "Then deleted" is absent), `tests/test_slice_100_documents.py` (the Hindi-row test), `02-functional-spec.md` (card text, AC-69, AC-85 note). Left alone on purpose, because they are history and assert nothing: `00-decisions.md`, `01a`, `01b-ux-design.md` (the approved drawing; its line 251 still shows the old words), `00-impact-analysis.md`, `05-review.md`, `05p-pm-final-review.md`. `04-test-report.md` and `www/joining.html` do not quote it (grepped).

**D39.1 and D40.2, two warnings.** Mechanism: configure/extend, no new DocType, field or flag.
- `hrms/hrms/alvoraa_org_structure/settings.py`: new `other_documents_added(key, old, new)` (new types that are not Aadhaar or PAN by name); `_split` hoisted so both functions share it. The setter now asks for the warning when `private_added` **or** `other_documents_added` is non-empty. The `Version` row gets `private_added` (recognised, as before), `other_added` (the rest), `warning_version`, `audience`. `WARNING_VERSION` is `"100-2"`. `_PRIVATE_DOC_NAME` and the D32 refusal are untouched.
- Why a separate `other_added` and not everything in `private_added`: `people_settings.chosen_private` reads the newest row with a non-empty `private_added` to say "Chosen by X on Y" on the standing line. Putting generic ticks there would move that line to the wrong person and date.
- `portal.js` `visPanel`: named rows first, then one generic row naming the rest, then the unchanged consent line. The document picker (`kind === "docs"`) now opens the panel for every newly ticked type. The Positions dialog is unchanged: it only offers Aadhaar and PAN.
- `hi.csv`: Hindi row for the generic sentence.

**Wording.** Her second line is used exactly. In the panel it sits beside the bold type names with no other change. With one type it reads "these ... this"; I kept her words. **One thing for her:** the panel title and Save button still count the ticks as "private details" (`visCount`), so one unrecognised type reads "1 private detail". That claims more than we know.

**Tests.** `test_slice_100_d26.py`: three new D39 tests; the old "an everyday type needs no warning" test was inverted (it asserted the hole). `portal_visibility_100_test.js`: new section for named-only, mixed, generic-only.

## Round 5 (8 Dec 2026): D41 and the CI failures

Built on `66139e23`; commits `ba898c83` (D39/D40), `8fd809f2` and the one after it (D41 and the CI fixes). Worktree `.claude/worktrees/alv585-employee-documents`.

**D41.** `_set_the_company` no longer refuses a blank company on a new invite; the docstring says so (R14 is withdrawn, so the note at line 310 above is history). R13, the scope check, the one-company auto-fill, the form field and the list and by-name rules are untouched. The R14 test is rewritten to assert a blank company saves; break-tested by putting the refusal back (the test went red with the ValidationError).

**Four stale expectations (each read in the CI log first).**
1. SEC-16: `positions_profile.py` ceiling 0 -> 1, reason beside it (an audit row a reader must write but may not read or edit).
2. `test_every_other_way...` and `test_ignore_permissions_is_counted...` (frame registry): `inbox_api.py` now declares 1 `ignore_permissions` and 9 `frappe.get_all` (+2), both from `_part_documents`. The coordinator's note called these "parts" failures; they are three tests, and this is where the other two were.
3. `test_the_part_list_did_not_change`: `documents` is now expected before `my_requests`.
4. `remove_employee_document` is unread by `test_browser_call_args_045` because a regex literal in `mpfOpenDoc` (portal.js ~15267, holds a `"` and `''`) throws that reader's string tracking off for the rest of the file (proven by printing the reader's cleaned text). It is listed in `NO_ARG_CALL` with that reason, and `test_slice_100_documents` reads the call from the source and checks the keys against the signature. Break-tested by renaming `reason` in portal.js.

**Stale test, not a bug.** `hr_removes_a_document...` asserted a Comment on the Employee. The code deliberately writes the reason to the access-log row instead (`employee_documents_read.py` docstring). It passed on sites that still held a Comment from an older run. Now it asserts the log row and that no Comment was added.

**Still open (see the report):** two more SEC-16 ceilings (`employee_documents_read.py` 4 vs 1, `joiner_housekeeping.py` 8 vs 6) are exceeded by slice 100 code; `alv611_a_manager_two_levels_up` fails on a freshly created manager and is not yet explained.
