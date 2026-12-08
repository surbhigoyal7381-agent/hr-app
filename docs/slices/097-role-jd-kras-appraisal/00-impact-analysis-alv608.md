# ALV-608: a late answer must not land on a different review (impact analysis and strategy)

Worktree: `.claude/worktrees/alv608-stale-load`, branch `slice/alv608-stale-load`, built on origin/dev `2b078baa`.
Tier 2 (screen logic, no permission, pay or data-rule change). One file of code, one file of tests.
Labels: PROVEN = read in the code this session. INFERRED = follows from the code, not run. NOT CHECKED = not looked at.
All line numbers are in `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` at `2b078baa`.

## 1. What the code does today

**How a hang ends (PROVEN, `gpFetch` 19350-19378).** A read call that is still waiting after 15 s is rejected with a "timeout" error. Its late answer is thrown away (`call.catch(function(){})`, the late promise is only kept on `e.late`). So a real hang can only produce an ERROR, never a late success. A late success can only come from an answer that takes longer than the user's next click but less than 15 s.

**Case 1: the ticket (PROVEN by reading, INFERRED in a browser).** `prOpenManagerReview` (26104-26164) opens review A. The call hangs. The user goes back and opens review B, which loads and shows. At 15 s A's `.catch` (26161) runs `content.innerHTML = error text`. `content` is the same `#pr-content` box that B uses, and nothing checks that A is still the open review.
- It is not only a message. It REPLACES the whole of B's page. Whatever was typed in B and not yet saved is gone from the screen. A typed word waits up to 2 s for the idle save (`PR_IDLE_MS`) and is saved on leaving the box, so the loss is words typed in the last 2 s, or words in a box when a save has failed. B's nav, title and `_pr.data` stay, so B looks open but its page is an error.
- It cannot write anything to the server. Worst result: lost screen text and a wrong error. Moderate.

**Case 2: a SLOW success (under 15 s) of A after B is open (PROVEN by reading).** The `.then` (26120) sets `_pr.appraisal = A`, `_pr.data = A`, resets the save queue and redraws. It sets the name itself, so the screen, `_pr.appraisal` and `_pr.data` all say A together. Result: the screen flips from B to A with no warning, and B's unsaved typing is dropped. Saves then go to A with A's boxes, so A's words are not written into B. This is not a data mix-up. It is a wrong screen. Moderate.

**Case 3: the serious one, `riReload` (26054-26065; PROVEN by reading, INFERRED in a browser).** `riReload` runs after an edit, a remove or a calibration note in review A (callers 25776, 25836, 25880, 28528). It calls `get_manager_review` for `_pr.appraisal` as it was at call time. Its `.then` does `_pr.data = d; prShowPage(_pr.currentIdx)` and checks nothing.
If A's answer takes a few seconds and the user has already left A and opened B:
1. `_pr.appraisal` is B, but `_pr.data` is now A's data. `_pr.pages` and `viewerRole` still belong to B.
2. `prShowPage` draws the manager feedback form from `_pr.data` (25027, `prRenderManagerFeedbackForm(d,...)`). B's screen now shows A's feedback and private notes, and sets `_pr.mgrSaved` to A's words, so the page looks "saved".
3. The manager types one more word. The autosave (`prSaveManagerText`, 24822-24850) reads the boxes and sends `save_manager_review` with `appraisal: _pr.appraisal`, which is B. The box holds A's text plus the new word. **A's feedback and private notes are written into B's review.** The ratings travel in the same call and come from `_pr._mgr_*` values left from A.
This is the only path I found that can put one review's words into another review's record. It needs a slow reload (under 15 s) plus a fast open of B plus an edit. It is narrow, and it is a real wrong write about two people's appraisals (Tier 1 in effect for this one path; the fix is still small).
Not run in a browser or in jsdom yet: that is the first test below.

**Case 4: the employee's own-review paths (PROVEN by reading).**
- `prOpenReview` (24415-24498): same shape as the manager open. Its success sets `_pr.data` and `_pr.pages` but NOT `_pr.appraisal`, and nothing checks it is still current. Same screen-flip and error-overwrite as cases 1 and 2. It can also leave `viewerRole` as "manager" with employee data, which draws the pages read-only (nothing is written, because both save routes refuse). Affected: wrong screen only.
- `prRefreshCurrentPage` (25673-25688): copies `d.goals`, `d.standalone_kpis` and `d.past_incomplete_goals` into whatever `_pr.data` is now. If the user opened another own review (another cycle) meanwhile, the first review's goals are drawn into it, and the next autosave sends `save_review_page` for the second review with the first one's goal names. INFERRED to be narrow (one person with two reviews); the server's own check on the names is NOT CHECKED. If `_pr.data` is null the line throws and `.catch(function(){})` hides it. Affected.

**Other loads (PROVEN by reading).**

| Load | Line | Affected? |
|---|---|---|
| `riReload` | 26054 | Yes, case 3 (serious) |
| `prOpenManagerReview` | 26104 | Yes, cases 1 and 2 |
| `prOpenReview` | 24415 | Yes, case 4 |
| `prRefreshCurrentPage` | 25673 | Yes, case 4 |
| `pfOpenNarrativeModal` -> `get_appraisal_extension` | 24213 | Yes, narrow. The modal opens only AFTER the answer, so the user can click a second review's button while the first loads. The first answer then fills the boxes and the second `Save Narrative` button saves into `_pfNarrativeAppraisal` (the second). Not a review-form path. Needs her yes to include (decision 2). |
| `pfLoadMyReviewStatus` -> `get_appraisal_extension` | 24266 | No. It reads the person's one open review each time, so any answer is the right review. At worst an older answer draws after a newer one (display only). |
| `pfLoadReviews` -> `get_team_reviews` | 22959 | Display only. Changing the cycle quickly lets the older cycle's team draw last. No write. Different bug, not in this ticket. |
| `prGo`, `prNextPage`, `prPrevPage` (page moves) | 25618 | No. Already checks `_pr.appraisal === appraisal`. |
| `prSavePage`, `prEnqueue`, `prArm`, the `online` listeners | 24650+, 24776 | No. They already check. |

## 2. The existing pattern, and how to reuse it

The save queue keeps a token per review. `prQ()` makes `_pr.q`, `prResetSave()` clears it on every open, and `prEnqueue` captures `q` and `appraisal` and returns early when `_pr.q !== q || _pr.appraisal !== appraisal` (24792). `prArm` and `prSavePage` capture `appraisal` and compare. (PROVEN.)

**Proposed:** the same idea for loads, with no new framework. One field, `_pr.load`, set to a fresh `{}` at the top of `prOpenManagerReview` and `prOpenReview`. Each open captures it, and its `.then` and `.catch` begin with `if (_pr.load !== load) return;`. `riReload` and `prRefreshCurrentPage` capture `_pr.load` when they start (they do not set it) and bail the same way. A token beats comparing names because reopening the SAME review leaves the first call's late error free to overwrite the second's screen, and a name check would let it.

## 3. Tests

All in `alvoraa_portal/tests/portal_review_wizard_097b1_test.js` (the jsdom file that holds SAVE-9, SAVE-14 and the ALV-603 tests). Shorten the limit with `window.CALL_LIMIT_MS = 300` as `portal_bulk_fix_096_qa_test.js` line 127 does. The stub needs a hold for ONE named review (today `MGR_HOLD` holds every `get_manager_review`) and a way to answer a held call later.
- **A608-1** (the ticket; fails on today's code): hold `APP-A`, open `APP-B` (answers), type into B's feedback box, wait past the shortened limit. Expect B's box still on screen with the typed words and no "timeout" text in `#pr-content`. Today `#pr-content` becomes the error.
- **A608-2** (late success; fails today): hold A, open B, answer A after B is shown. Expect `#pr-sub` and `_pr.appraisal` still B's.
- **A608-3** (the serious case; fails today): open A on the manager page, make `riReload` run and hold its answer, open B, answer the held call, type one word, leave the box. Expect no `save_manager_review` carrying A's words for B.
- **A608-4**: a hang that is still the review on screen still shows its error (the fix must not hide real errors).
- **A608-5**: the same review reopened while its first call hangs (token, not name).
- `prRefreshCurrentPage` gets one small test (employee path).
Each is break-tested: the guard is removed, the named test must fail for its own reason, then restored (commit first).

**Order and count.** SAVE-9 and SAVE-14 leave a held call that times out 15 s later. The comment at lines 468-469 explains why ALV-603's tests sit before them. After the fix that ordering is no longer needed. I would keep the order (moving it is churn), and change only that comment to say it is no longer a trap. `EXPECTED_BROWSER_TESTS` (scripts/run_dom_tests.js:207) is 46 and counts FILES, so it stays at 46 because the tests go in an existing file. A new file would need 47 and a new name in the list.

## 4. The seven NFR dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | Neutral | No new calls. One object per open. |
| Security | Improves (slightly) | Closes the one path where review A's text can be sent as review B's. No server or permission change. |
| Reliability | Improves | Removes the wrong-screen, lost-typing and wrong-error cases. |
| Scalability | Neutral | Client only. |
| Maintainability | Neutral to improves | One guard line per load, same shape as the queue's. Slight risk of a forgotten guard on a future load: the tests pin the four current ones. |
| Data integrity | Improves | Stops a wrong write into a review (case 3). |
| Compliance / privacy | Improves (slightly) | One manager's private notes can no longer be drawn onto another person's review screen or saved into their record. |

## 5. Approach and size

Lines changed in `portal.js`: about 12 added, 0 removed, in 4 functions (`prOpenManagerReview`, `prOpenReview`, `riReload`, `prRefreshCurrentPage`). Tests: about 80 lines in one file. No Python, no doctype, no hook, no migrate. Ladder rung: new code in an existing function. Cheaper rungs rejected: configuration cannot cover it, and shortening the 15 s limit would hide the race, not remove it.
Not changed, deliberately: the 15 s limit, the server calls, the other panels' loads, and a "cancel" of the older request (the browser call cannot be cancelled by `gpFetch`; ignoring its answer is enough).

## 6. Decisions for the user
1. Include `prOpenReview` and `prRefreshCurrentPage` (employee side)? Recommended yes. They are the same bug and same small guard.
2. Include the narrative modal (`pfOpenNarrativeModal`, one more guard, a different screen)? Recommended: leave it out and log it as its own ticket.
3. Confirm case 3 in a real browser before and after the fix? It is read from code only so far.

Parallel-work check: origin/dev was fetched at `2b078baa`. `portal.js` is a hot file. `.claude/work-in-progress.md` has no row on the review wizard, the ALV-603 tests or `portal.js` near lines 24415-26164 (checked the 30 rows shown; not checked whether other developers are editing it). I will rebase again before building.
