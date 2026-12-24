---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 01c-security-privacy-requirements
status: WRITTEN AFTER THE BUILD, at the security reviewer's request (06-security-review.md section 3). Copied from that table, not invented.
---

# 208 security and privacy requirements

These are the minimum requirements, one per real threat, as listed by the security reviewer on 24 Dec 2026. Each says how it is tested and where that test is.

| Id | What must be true | How it is tested | State |
|---|---|---|---|
| SEC-1 | `free_seats`, `free_seats_of_leaver` and `_end` are never callable from the client | `test_the_seat_functions_cannot_be_called_from_the_client` asserts none of the three is in `frappe.whitelisted` | met, test added |
| SEC-2 | The joiner route seats only in the joiner's own company, in one exactly matching seat with room, and grants no approvals | the joiner tests in `test_leaver_seat_208.py`, plus an assert in `test_exactly_one_seat_with_room_takes_them` that `delegate_authority` is 0 and no manager or approver was set | met, assert added |
| SEC-3 | No new permission bypass beyond the one delete, which is for a Left person's never-held link only | `test_sec16_ignore_permissions_does_not_grow` at 5; `test_a_person_who_is_not_left_never_loses_a_link_that_began_after_a_stale_last_day` | met |
| PRIV-1 | A last day of today or later is written nowhere: not on the link, and not in a Version, Comment or Error Log row | `test_a_future_last_day_writes_nothing` counts those rows before and after | met, assert added |
| PRIV-2 | Logs carry ids only, never a name or a date | `test_a_fault_in_the_hook_never_stops_the_employee_save` checks the Error Log line holds `Employee <id>: <ErrorClass>` and not the error text | met, assert added |
| PRIV-3 | Script output stays outside the repo, private to its owner (0600 / 0700), bound to one site and company, and deleted on a set date | `test_the_sheets_must_stay_outside_the_repository`; the two site-and-company refusal tests; `test_the_files_are_readable_by_their_owner_only`; `test_undo_is_refused_when_nothing_of_the_run_is_on_this_site`. The deletion date is a proposal (30 days after the run) and is written in `summary.txt`; the owner has not decided it | met in code; date awaits the owner |
| SEC-4 | Every seat change says who made it, when, and from which route (save, script run, nightly job) | `test_ending_a_link_leaves_a_version_row`; `test_handing_approvals_back_is_in_the_version_row`; `test_the_run_id_and_the_operator_are_kept`; `test_a_deleted_link_is_kept_in_deleted_documents` | met for the hook and the script. The nightly job (ALV-791) is not built: it must leave a mark that tells its ends from the script's |
