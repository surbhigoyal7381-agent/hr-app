# ALV-610 and ALV-601: implementation notes

Worktree `.claude/worktrees/alv610-601`, branch `slice/alv610-601`, based on origin/dev 55ed5ed7 (fetch worked, nothing new came in). Build commit 72f1f720. Not pushed.

## What was built
| File | Change | Rung |
|---|---|---|
| `goals_api.py` | `save_self_assessment` refuses unless the review stage is Not Started or Employee Review. `get_appraisal_data` returns `can_self_assess` (false once sent, true again after a send-back). | new code, 7 lines |
| `performance_api.py` | `save_reflections` and the employee branch of `save_forward_planning` get the same stage check. | new code, 7 lines |
| `portal.js` | "Feedback Ready" chip text `var(--green)` (was `var(--green-lt)`, same as its background). No JS change for the button: it already reads `can_self_assess`. | one value |
| `tests/test_alv610_reflections_lock.py`, `tests/test_alv601_chip_colours.py` | 5 + 1 tests | |

Refusal wording: "Your self-review has been sent to your manager, so you cannot change it now. If your manager sends it back to you, you can edit it again."

`set_review_selection` needs no change (proven): `_selection_record` already refuses when the stage is not Employee Review or Not Started ("Your review has been sent...").

## Acceptance
- Words locked after sending, open after a send-back: tests 1 to 4 below. Button hidden: via `can_self_assess` (read in portal.js, not browser-tested, N).
- "Feedback Ready" readable: source test.

## Tests (site e2e603.localhost, stack e2e603-bench)
- `test_alv610_reflections_lock`: 5 of 5 pass. Break-test (fix undone in goals_api and performance_api): the three refusal tests FAILED with "ValidationError not raised"; the two must-still-work tests (send-back, no record) correctly still pass, they guard over-locking.
- `test_alv601_chip_colours`: passes; with the old colour restored it FAILED with `[23801] != []`.
- Neighbour `test_review_outside_010d` (calls `save_self_assessment`): 28 of 28 pass.
- Not run: `can_self_assess` in the payload has no test (needs an active cycle; N). Not browser-tested.

## Static checks (python3 here is 3.9)
api_paths, app_integrity, portal_handlers, undefined_js, brand_spelling, tag_balance: pass. `check_design_system`: fails "4 radii (limit 3)", already on dev from slice 100, not mine. `check_scope_traps`: fails with 1 unsafe `permitted_employee_filters` use, in files I did not touch (it also cannot parse an hrms f-string on Python 3.9); not mine, not investigated.

## NFRs against the code written
Security and data integrity improve; performance, reliability, scalability, maintainability neutral (one single-value read per save, three copies of a one-line check). No personal data logged.

## Known gaps
- Wizard read-only after sending: not checked (acceptable, its saves already refuse).
- Manual browser run of the hidden button: not done.

## Review fix (8 Dec 2026, Surbhi chose option A)

The review (`05-review-alv610-601.md`) found that the Save Self-Assessment button lives on a screen nobody can reach. `_gpLoadAppraisal` has no caller, and no template draws its containers. So the `can_self_assess` line added to `get_appraisal_data` did nothing. It is removed again, so no unused code is shipped. The import of `SELF_REVIEW_DRAFT` stays, because `save_self_assessment` uses it.

The dead screen is logged for removal as its own ticket. The server lock is the real fix and is unchanged.
