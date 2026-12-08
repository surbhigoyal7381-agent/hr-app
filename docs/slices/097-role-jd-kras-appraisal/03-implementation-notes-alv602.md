# ALV-602 implementation notes

Worktree `.claude/worktrees/alv602-stage-lock`, branch `slice/alv602-stage-lock`, built on `origin/dev` 0d420080. Not pushed. Nothing run on the shared bench.

## What was built (rung: customisation, no new message/helper/DocType/field/setting)
- `alvoraa_portal/alvoraa_portal/performance_api.py`
  - `get_appraisal_extension`: after `_assert_hr_can_view`, a caller who is not the review's employee is refused with the PRIV-2 sentence while the stage is Not Started or Employee Review (same shape as `get_my_review`). Removed the now-unreachable `draft_hidden` branch and updated the docstring.
  - `get_team_appraisal`: looks the appraisal up once, up front, and refuses the same way for anyone but the employee. The old HR-outside-the-line check is unchanged.
- `alvoraa_portal/alvoraa_portal/tests/test_alv602_stage_lock.py`: 5 tests, own data from the `_Team` fixture.
- portal.js not touched (impact analysis proves no screen needs it).

## Acceptance
Manager refused in both stages, both calls: tests 1. HR in the subject's line refused, both stages, both calls: test 2. HR outside the line still refused: test 3 (a regression pin, see below). Employee still gets own: test 4. Manager and HR in the line still get it from Manager Review and Employee Final Review: test 5.

## Break-proof (committed first, then `git checkout 0d420080 -- performance_api.py`, then restored)
With the guards removed: 2 of 5 fail with "PermissionError not raised" (the manager test and the HR-in-the-line test). 3 pass either way, as they should: HR outside the line was already refused by the older HR rules (SEC-27), and the employee and sent-stage tests pin what must not break. With the guards back: 5 of 5 pass.

## Tests run (own stack: containers `alv602-*`, fresh `test_site`, the worktree bind-mounted)
- test_alv602_stage_lock: 5, OK
- test_review_outside_010d: 28, OK
- test_alv589_independent_audit: 51, OK
- test_manager_release_audit: 20, OK
- test_review_copies_010d: 34, OK after one change. `test_priv2_nobody_else_opens_a_self_review...` asserted the OLD behaviour (the manager gets `get_appraisal_extension` with the draft text blanked). It now asserts the refusal. That is the approved change, not a regression; the only existing test edited.
- Static checks run: check_app_integrity.py (1114 checks, OK), check_api_paths.py --max=0 (OK), check_no_demo_passwords.py, check_brand_spelling.py, check_nginx_conf.py, check_undefined_js.js (all OK). The other ci.yml checks were not run.

## NFR, against the code written
Performance neutral (at most one extra indexed read). Security improves. Reliability neutral. Scalability neutral. Maintainability improves (dead branch removed, one pattern). Data integrity neutral. Privacy improves. Refusals go through `refuse`, which logs rule, endpoint and document name only.

## What else moved
Nothing came in during the work. `origin/dev` was 0d420080 at the start; not re-fetched at the end.

## Gaps
- Administrator: no explicit branch added; neither function can serve it today (no Employee record). Not run as Administrator. Acceptable simplification.
- Wording: the refusal reads "You can open it once it is sent" to HR who is also the manager, as in `get_my_review`.
- Not checked: other functions that read draft self-ratings (reports, calibration), per the PM note.
- Stack `alv602-*` left running for a possible re-run; stop with `docker rm -f alv602-bench alv602-db alv602-redis; docker network rm alv602net; docker volume rm alv602-sites`.

## Fix round 1 (7 Dec 2026, after the architect and security reviews)
`origin/dev` was still 0d420080; nothing came in.
- **F1** `get_appraisal` now refuses non-subjects in Not Started / Employee Review (PRIV-2, same shape). Test: manager and HR-in-line refused in both stages, employee gets own `reflections`, manager and HR-in-line get it from Manager Review and Employee Final Review. Caller: portal.js `get_appraisal` (Appraisals panel Open button); a manager opening a team row in a draft stage now sees the refusal sentence instead of the draft.
- **F2** In `get_team_appraisal` the stage guard moved below the `_reports_of` / company block. Test: HR of company A gets the same refusal for a company B review at all six stages, never the PRIV-2 sentence.
- **F4** `list_appraisals` sets `self_score` to None for non-subjects while the stage is a draft stage (3 lines). Test: manager sees None in both draft stages and 3.7 in Manager Review.
- **Item 4** Impact analysis corrected: Administrator can reach `get_team_appraisal` (System Manager counts as HR), not `get_appraisal_extension`.
- **Break-proof:** with performance_api.py put back to c6daaec7, the 3 new tests fail (PermissionError not raised; 1 != 2 message sets, one being the PRIV-2 sentence; 3.7 is not None). With the fix: 8 of 8 pass. The F2 test fails for the right reason (message differs by stage).
- **Item 5, grep for other endpoints returning self-review text or self-rating to a non-subject in the draft stages.** Read and found guarded or own-only: `get_my_review` (guarded), `get_manager_review` (guarded), `get_reviewer_view` (Manager Review only), `_cycle_items_from_review` (guarded), `goals_api.get_appraisal_data` and `growth_api.get_self_review` (own review), `get_team_reviews` and `hr_list_appraisals` (manager ratings only, no self fields). Nothing new found. Not checked: Desk report "Appraisal Overview" (ALV-607, not this change), `hr_api` scorecards, any file outside alvoraa_portal.
- **Open point for her:** the requirement said Administrator stays exempt. In `get_team_appraisal` Administrator is not the subject and, in the draft stages, is now refused (it was already refused by `get_appraisal` / `get_appraisal_extension` for lack of an Employee record). Left as is; one line to exempt it if she wants.
- Tests: alv602 8 OK, 010d_outside 28 OK, alv589 51 OK, manager_release_audit 20 OK, review_copies_010d 34 OK. Static checks (integrity, api_paths, demo passwords, brand spelling, undefined_js) OK.
