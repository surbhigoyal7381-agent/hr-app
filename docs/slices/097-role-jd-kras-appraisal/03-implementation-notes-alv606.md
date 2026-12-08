# ALV-606 implementation notes: read-only words are plain text

**Worktree:** `/Users/mac/hr-app/.claude/worktrees/alv606-readonly-text`, branch `slice/alv606-readonly-text`, on top of `slice/alv603-autosave` (`f6302374`) and the impact analysis commit `b89295c8`. Code commit `b73d2d4b`. Not pushed. Plan: `00-impact-analysis-alv606.md`. Design: `05u-ux-readonly-not-boxes.md` (copied into this branch from the shared checkout; the original was not moved).
**Labels:** proven = a test or the code read this session. Inferred = follows from that. Not checked = said so.
**Approval:** the strategy and the four decisions reached me from the coordinator's message, which relays Surbhi's yes. I did not see her message myself.

## What I built
| File | Change | Rung |
|---|---|---|
| `portal.js` | Three small helpers `prReadText`, `prReadRating`, `prFieldLabel` (about 25 lines). 14 live draw sites now draw `editable ? box : text`: reflection; hierarchical KPI comment and self-rating; list-view KPI rating and comment (two places); manager comment, rating, potential; Past Development; Future Development; carry-forward tick (the words "Carried forward" / "Not carried forward"); Feedback for employee and Internal notes; generic page; Summary overall comment. Add Reviewers block is not drawn when not editable. Manager-page `editable` and `prMgrCanSave` now need `viewerRole === "manager"`. | customisation |
| `panels.css` | `.pr-ro` and `.pr-ro-empty` (empty words use `--text2`), and `.pr-ro-lbl` joins the reflection label rule. | customisation |
| `portal_review_wizard_097b1_test.js` | FRAME-5 changed; 13 new R606 checks added; the mock gained `FB`, `NOTES`, `FILLED`. No new test file, so `EXPECTED_BROWSER_TESTS` stays 44. | |

Not touched: `prSaveManagerText`, `prSaveRatingField`, `prCollectPageData`, `prAutoEvent`, any server file. The dead `prKpiRow` still has two `readonly` strings (no caller). `prSaveManagerText` still tests `fb.readOnly || nt.readOnly`; it is now unreachable for a missing box and harmless, left alone.

## Differences from the plan
- **Seven labels, not five.** The plan said five. The hierarchical KPI row also has two (`pr-kc-`, `pr-kr-`). All seven now become plain lines when there is no box. Proven by test R606-9 and R606-10 (no `label[for]` points at a missing id).
- Labels are drawn by one helper `prFieldLabel` rather than seven inline conditions (three helpers instead of two). It is used seven times.

## Acceptance
| Ask | How met | Proof |
|---|---|---|
| Plain text, no border, wherever a field cannot be edited | `.pr-ro` text inside the existing grey card | R606-1, 6, 10: no `textarea`, `input`, `select` or `data-pr-*`/`data-ri-*` on read-only pages (jsdom, proven) |
| "Not written yet", "Not rated" | helpers | R606-5, 8 |
| "4.5 out of 5" | `prReadRating` | R606-7 |
| Add Reviewers and search hidden after submit | block left out | R606-3 |
| Nothing blank is sent by a page with no boxes | existing early return, now pinned | R606-4: Next and Back send no `save_manager_review`, `save_review_item_rating` or `save_review_page` |
| Viewer must be the manager | two-word change | R606-11 |
| Editable pages still draw boxes | unchanged branch | R606-12, 13, and the existing alv589 LOCK-3 |
| Contrast | empty words `--text2` (6.39 on the grey card, computed) | not measured in a browser |

## Tests
- `portal_review_wizard_097b1_test.js` alone: **189 passed, 0 failed**. The R606 checks print 21 PASS lines (some run once per status).
- Full DOM suite (`node scripts/run_dom_tests.js`, after the restore): **44 run, 0 not run, 0 failed** (proven; the runner printed it, exit 0).
- **Break and restore (proven):** I committed first, then (1) removed the viewer check from the manager-page `editable` and (2) turned off the Add Reviewers hide. Result: **10 failed, 179 passed**. The failing tests were R606-11 (viewer gets boxes), R606-3 x3 (Add Reviewers drawn), R606-1 x3 and FRAME-5 x3 (the search box is a box). Each failed for the reason it exists. Restored with `git checkout`; the file matches the commit.
- Python tests: no server file changed, so none run (ALV-603 and ALV-602 Python tests not run: not needed).

## The seven dimensions, against the code written
| Dimension | Verdict | Check |
|---|---|---|
| Performance | neutral | Fewer inputs drawn. No new call. Not measured. |
| Security | neutral, slightly tighter | Same data to the same people. The manager-page check now requires the manager. Server untouched. |
| Reliability | neutral | A page with no box sends nothing (R606-4). |
| Scalability | neutral | Client only. |
| Maintainability | improves | One reading helper replaces about 14 hand-written `readonly` strings. |
| Data integrity | neutral | No new write path; blanking risk pinned shut by R606-4. |
| Compliance / privacy | neutral; accessibility improves | Nobody sees a field they did not see before. Internal notes are still drawn only on the manager's page. |

## Known gaps
- Not looked at in a browser, at 200% zoom or on a 390 px phone. jsdom proves the markup, not the look. (not checked)
- Past Development / Future Development / Summary labels still have no `for` (they never did). Left alone. (intentional trade-off)
- The `fb.readOnly || nt.readOnly` test in `prSaveManagerText` is now dead weight. (acceptable simplification; remove later if wanted)

## Review fix round 1 (review `05-review-alv606.md`, SHIP WITH FIXES)
- **M-1 fixed.** The earlier claim "blanking risk pinned shut by R606-4" was false: R606-4 runs only after submit, where `prMgrCanSave` stops the save before the missing-box guard, so it could not fail. New test **R606-14** runs the real flow: Manager Review with saved feedback and notes, open Manager Feedback, back to Past Objectives, click Next, and assert no `save_manager_review` goes out with empty feedback or notes. R606-4 stays, with an honest label: it guards "no save after submit", not the missing-box check.
- **Break and restore (proven):** committed the fix, then removed the `!fb || !nt` guard (and made the read tolerant of a missing box, as the reviewer did). R606-14 failed with the payload `manager_feedback:""`, `manager_internal_notes:""`: 190 passed, 1 failed, and only R606-14 failed. Restored with `git checkout`.
- **Nit 1 fixed:** the dead `fb.readOnly || nt.readOnly` part of the check in `prSaveManagerText` is removed. The `!fb || !nt` guard stays. Test file after the change: 191 passed, 0 failed.
- Left alone as asked: m-1 ("Use the rating I typed" on a rating now plain text, own ticket), `prKpiRow`, `_pr.mgrSaved`.
- Correction to the Known gaps above: the `fb.readOnly || nt.readOnly` gap no longer applies.
