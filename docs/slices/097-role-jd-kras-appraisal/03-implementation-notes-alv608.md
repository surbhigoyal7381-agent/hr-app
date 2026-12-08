# ALV-608 implementation notes: a late review answer no longer lands on another review

Worktree `.claude/worktrees/alv608-stale-load`, branch `slice/alv608-stale-load`, built on origin/dev `2b078baa`.
Fetched `origin/dev` again before building: nothing new came in (0 commits ahead).
Plan: `00-impact-analysis-alv608.md`. Approved by the user on 8 Dec 2026 with all three recommendations (employee side in, narrative modal out, case 3 reproduced in a browser by the coordinator, not by me).

## What was built (rung: new code inside four existing functions)
`alvoraa_portal/alvoraa_portal/public/js/ess/portal.js`, 14 lines changed, no function added. One token, `_pr.load`.
- `prOpenManagerReview` and `prOpenReview` set `_pr.load = {}` first. Their `.then` and `.catch` start with `if (_pr.load !== load) return;`.
- `riReload` and `prRefreshCurrentPage` read `_pr.load` when they start and check it the same way. In `riReload` the failure toast is also skipped for an older load.
- No new framework. Same idea as the save queue's `_pr.q !== q` check; a token (not the review name) so reopening the SAME review is covered.

`alvoraa_portal/tests/portal_review_wizard_097b1_test.js`: stub learns to hold one named review's next load (`MGR_SLOW`, `MY_SLOW`, `HELDM`), and tests A608-1 to A608-7 are added after SAVE-14. The ordering comment before the ALV-603 tests now says the order is no longer needed. `EXPECTED_BROWSER_TESTS` stays 46: no new file.

## Differences from the plan
- Tests: seven, not six. A608-6 covers `prRefreshCurrentPage`. The first run showed no test covered the employee open, so A608-7 (late answer and time-out) was added.
- The first versions of A608-3 and A608-6 passed even with their guard removed. Cause: the test's shortened 15 s limit (300 ms) had already thrown away the late answer before the test released it. Fixed by using 5000 ms for the late-answer tests and 300 ms for the time-out tests. This was found only by break-testing.
- Reaching `riReload` and `prRefreshCurrentPage` in a test: both go through `window.riAnswerFlag("GOAL-1", true, "rater")` (manager view and own view). The `riReload` failure toast line is not break-tested (a toast only).

## Break-tests (guard removed, the named test must fail, then restored)
Committed first (`b50302d9`), run with a trimmed copy of the A608 block (since deleted), restored with `git checkout --` each time.
| Guard removed | Failed for the right reason |
|---|---|
| `prOpenManagerReview` `.then` (26131) | A608-2 (screen showed Person A) |
| `prOpenManagerReview` `.catch` (26177) | A608-1, A608-5 (B's page replaced by "We could not reach the office.") |
| `riReload` `.then` (26063) | A608-3, both lines: B's box held "A-PRIVATE-WORDS", and the save sent was `appraisal: APP-B, manager_feedback: "A-PRIVATE-WORDS one more word"` (review M1: the test first replaced the box text, so its save line could not fail; it now adds to it) |
| `prRefreshCurrentPage` `.then` (25680) | A608-6 (A's goals drawn into the open review) |
| `prOpenReview` `.then` (24438) | A608-7, late answer |
| `prOpenReview` `.catch` (24488) | A608-7, time-out |
Not break-tested: the `riReload` toast guard. A608-4 (a real error on the screen still shows) is the opposite test: it passes with and without guards by design and fails if the guard hides real errors.

## The seven NFR dimensions, against the code written
| Dimension | Verdict | Why |
|---|---|---|
| Performance | Neutral | No new call; one empty object per open. |
| Security | Improves slightly | Closes the path where review A's words could be sent as review B's. No server or permission change. |
| Reliability | Improves | No wrong screen, no wiped typing, no wrong error after a slow or hung load. A real error on the review on screen still shows (A608-4). |
| Scalability | Neutral | Client only. |
| Maintainability | Neutral | Same guard line in six places. A future load added without it has no guard; the tests pin the six current ones. |
| Data integrity | Improves | A's feedback can no longer be drawn into B and then autosaved into B's record. |
| Compliance / privacy | Improves slightly | One manager's private notes cannot be shown on, or saved into, another person's review. |

## Known gaps
- Narrative modal (`pfOpenNarrativeModal`): same class, left out on purpose, the coordinator logs its own ticket (intentional trade-off).
- `get_team_reviews` and `pfLoadMyReviewStatus`: display only, untouched.
- The `riReload` toast guard is untested (acceptable simplification).
- Case 3 was proven in jsdom (A608-3 fails without the guard), not in a real browser by me; the coordinator is doing that on e2e603.

## ALV-618 (added 8 Dec 2026 at the user's request): review m1 and m3
Fetched `origin/dev` again: nothing new came in.
`portal.js`, 6 lines more, same `_pr.load` token:
- **m3:** `_prPendingInvites = []` at the top of `prOpenManagerReview` and `prOpenReview`. The list is the one variable that held people added on another review. Send on review B can no longer invite A's people.
- **m1, invite:** `prSendAllInvites` takes the token when it starts; a late answer for an older review changes nothing on screen.
- **m1, submit:** `prSubmitManagerReview` takes the token when it starts. A late answer for an older review still shows the success toast and marks the team list to reload, but does not write B's status or switch the panel.
- **m2:** left alone, as asked.

Tests A608-8 (two checks plus one for the own-review open), A608-9 and A608-10 in `portal_review_wizard_097b1_test.js`. Break-tests (guard removed, restored each time):
| Removed | Result |
|---|---|
| clear in `prOpenManagerReview` | A608-8 fails: an invite goes out with `appraisal: APP-B` for A's person |
| clear in `prOpenReview` | A608-8 own-review check fails |
| invite guard | A608-9 fails (A's invitee drawn on B's page) |
| submit guard | A608-10 fails (the person is moved off B's review) |
NFR: security and data integrity improve (an invite for the wrong review can no longer be sent); the other five are unchanged.
The M1 fix (A608-3 now adds to the box text) failed both A608-3 lines without the `riReload` guard, and the save showed `appraisal: APP-B` carrying "A-PRIVATE-WORDS one more word".
