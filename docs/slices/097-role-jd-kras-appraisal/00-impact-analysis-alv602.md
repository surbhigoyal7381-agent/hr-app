# ALV-602 impact analysis: close two stage leaks (option A)

Worktree `.claude/worktrees/alv602-stage-lock`, branch `slice/alv602-stage-lock`, built on `origin/dev` 0d420080 (fetched 7 Dec 2026). Risk tier 1 (who can see what).

## Verdict first
**Nothing breaks.** No screen calls either function for someone other than the review's own employee during "Not Started" or "Employee Review". portal.js does not need to change.

## Rung of the ladder
Customisation: one guard in each of two existing functions, reusing `refuse(...)` and the PRIV-2 sentence already used by `get_my_review` and `get_manager_review`. Configuration is not enough: the stage rule is code. No new message, helper, DocType, field or setting.

## Callers (grep over the whole worktree, excluding docs and .claude: 2 functions, 3 JS call sites, 0 other Python)
| Function | Caller | Who calls it | Stage when called | Breaks? |
|---|---|---|---|---|
| `get_team_appraisal` | portal.js `pfSubmitReview` | nobody: defined, never wired to a button or onclick (grep finds only the definition and two tests that cut text around it) | n/a | No (dead code) |
| `get_appraisal_extension` | portal.js `pfOpenNarrativeModal` | the employee, from "Write Self-Review" on their own card | own review | No |
| `get_appraisal_extension` | portal.js `pfLoadMyReviewStatus` | the employee; it filters to `is_own` appraisals first | own review | No |
| both | Python tests | see implementation notes | | Checked by running them |

No other Python module, template or hook calls either function.

## Per persona
- **Employee:** unchanged. Own review is allowed at every stage.
- **Manager:** the team list shows "Awaiting employee" with no button and never calls these. The review opens through `get_manager_review`, already refused in these stages. Now the two side doors close too. After a send-back the manager already loses sight until re-sent (her answer 2, unchanged).
- **HR Manager / HR User:** HR lists and the review open through `hr_list_appraisals` and `get_manager_review(view="hr")`, which do not call these. HR was already refused for other people's reviews before HR Review by `_assert_hr_can_view`; HR who is also in the subject's line is now refused too, as in `get_my_review`. HR reading their own review is allowed.
- **CXO:** no CXO role in these code paths. A CXO holding an HR role follows the HR rule.
- **Administrator:** `get_appraisal_extension` needs an Employee record (`_require_employee`), which Administrator does not have, so it is not served today. `get_team_appraisal` is different: `_require_can_review` returns at once for any caller `_is_hr` accepts, and System Manager counts as HR, so Administrator can reach it and, with no Employee record, is not the subject: the new guard would refuse it in the draft stages. (Corrected 7 Dec 2026; the first version said neither call could serve Administrator.) `get_my_review` has no Administrator branch either. Not run as Administrator.
- **Calibration, distribution, Overview card, reports:** none call these two functions. Not checked: other functions that read draft self-ratings (out of scope).

## Seven NFR dimensions
| Dimension | Verdict | Line |
|---|---|---|
| Performance | neutral | `get_team_appraisal` now looks up the appraisal name once, before the branch; `_review_status` is one indexed read. At most one extra query. |
| Security | improves | Two endpoints refuse non-subjects in the draft stages, server side. |
| Reliability | neutral | One more PermissionError path with a readable sentence. |
| Scalability | neutral | No loop, no growth with headcount. |
| Maintainability | improves | Same pattern as `get_my_review`; the now-dead `draft_hidden` branch in `get_appraisal_extension` is removed. |
| Data integrity | neutral | Reads only. No cache. |
| Compliance / privacy | improves | A draft self-review and the manager's entries are no longer returned to anyone but the subject. `refuse` logs rule, endpoint and document name, no personal text. |

## Parallel-work check
Files: `performance_api.py` (two functions), new tests, two docs. ALV-603 is in `portal.js`; I do not touch it. Not checked: whether another worktree edits `performance_api.py`.
