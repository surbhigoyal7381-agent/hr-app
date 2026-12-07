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

## NOT built (honest list)

- **Part A screens:** the confirm dialog and result text in `alvoraa_joiner_submission.js`, the read-only endpoint that lists an invite's files for it, HR removal of a copy (`remove_employee_document`), the HR portal opener UI, the `joining.html` sentence, HR bell wording, new access-log `source` options.
- **Part D:** the daily chase, the System Manager switch, `last_chased_on`, the "Pending for you" inbox part, the retention-years setting registered on Org Setup (the count reads the raw key `alvoraa_employee_document_years`, default 5, so it is not yet settable from a screen). The 10-an-hour limit is built; the 30-a-day is dropped as decided.
- **Part B in full:** the two visibility settings, panels, version record, reader changes, fail-closed private-read log, hrms-side audience counts.
- **Tests not written:** `send_my_document` end to end, the AC-23 matrix over real HTTP, `zip_files` over HTTP, scoped-notice test, retention-setting range tests.
- **D17 read-only counts on DTC** (OQ-1, OQ-2, AC-102, the three System Settings values, the HR User count): not run. I have no read-only route to DTC from here and did not look for one.
- Release steps that need the product owner: `bench migrate` is needed for the new `earlier_copies` field. **I ran `bench migrate` on my own private stack only** (it was needed to test the field). Nothing was run on the shared bench, dev or production.

## Gates still shut

The undrawn wording W1 to W15 is unapproved; no screen carrying it ships. The named compliance owner is still `TODO`. Neither is worked around.

## Tidy-up

Stack `alv585-*` is stopped, not removed, so the proof can be re-run. Teardown (`docker rm -f -v alv585-bench alv585-db alv585-redis`, `docker volume rm alv585-sites`, `docker network rm alv585net`) waits until the slice is on dev. One file, `/tmp/hookcost.py`, was copied into the private container with `docker cp` for the timing; the rule forbids `docker cp` as a deploy step and this was not one, but I am naming it.
