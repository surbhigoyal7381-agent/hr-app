# ALV-608 senior review: a late answer for one review must not land on another

**Verdict: SHIP WITH FIXES.** The fix is right and small, and it closes the wrong write the ticket is about. But the one test line that claims to prove "nothing of A's was saved into B" cannot fail. That needs a one-line change and a break-test before this goes to dev.

`SHIP WITH FIXES` means ready to present for deploy approval once the fix below is in. It is not permission to push.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv608-stale-load`, branch `slice/alv608-stale-load`. I read `git diff 2b078baa..30296a58`: four commits, all by the slice's own agent (`2f4bc61f`, `47ea8c74`, `b50302d9`, `30296a58`). No one else's commits came in. The local `origin/dev` ref is still `2b078baa`. I did not fetch, so a newer dev is **not checked**. I ran the DOM tests on my machine in jsdom (a browser imitation for Node). I did not use a real browser or the bench.

Risk tier: the brief and the plan say Tier 2. The plan itself says case 3 is "Tier 1 in effect": it is a wrong write between two people's appraisals. I reviewed it at Tier 1 strength.

Labels: **proven** = I read the code or ran it and saw the result. **inferred** = follows from what I read, not run. **not checked** = I did not look.

---

## 1. Blockers

None.

## 2. Majors

### M1 (P2): the A608-3 test that checks the save into B cannot fail
`alvoraa_portal/tests/portal_review_wizard_097b1_test.js:831-832`

- **State:** A's slow reload has drawn A's feedback into B's box. That is the bug, with the `riReload` guard removed.
- **What the test does:** `typeKey(box, "one more word")`. `typeKey` (line 492) *replaces* the box's value. It does not add to it. So the save that follows carries only "one more word". A's words were wiped by the test before the save.
- **Result:** the assertion "nothing carrying A's words was saved for B" passes whatever the code does.
- **Proven.** In a scratch copy (`/private/tmp/claude-501/s/491756322270/scratchpad/bt608`, not the worktree), I removed the `riReload` guard (portal.js:26063):
  - The first A608-3 line FAILED, as it should ("A-PRIVATE-WORDS" in B's box).
  - The save line still PASSED. That is a hollow test.
  - I then changed line 831 to *append*: `typeKey(box, box.value + " one more word")`. With the guard removed, the save line FAILED for the right reason. It sent `{"appraisal":"APP-B","manager_feedback":"A-PRIVATE-WORDS one more word",...}`, which is exactly the write in the ticket.
  - With the guard restored and the append kept, all 201 tests in the file passed.
- **Why it matters, and why P2 not P1:** this is the assertion on the actual harm, data written into the wrong person's appraisal. The risk is still covered, because the first A608-3 line fails without the guard, and the wrong draw is the only way to the wrong write (inferred). So the fix is proven. But the test's name claims something it cannot show, and the implementation notes' break-test table says A608-3 "failed for the right reason". That was true of the draw line only.
- **Smallest fix:** make line 831 append, as above. Re-run the break-test for the `riReload` guard and record that **both** A608-3 lines fail.

## 3. Minors

### m1 (P3): two more late answers still write into whatever review is open
Brief question 1 asks whether any other way remains. Yes, there are two. Neither can put words into another review's record.

- **`prSendAllInvites`** (portal.js:26452-26457):
  - **State:** the manager sends invites on A, then opens B before the answer comes back.
  - **What happens:** the `.then` sets B's `_pr.data.invited_reviewers` to A's invited list. Then it redraws the manager feedback form into `#pr-content` (26184, 26254), whatever page of B is showing.
  - **Why it is wrong:** B's screen lists A's reviewers. Any words typed in B in the last 2 s before the redraw are lost.
  - **Proven** by reading. The server returns A's full list (`performance_api.py`, `invite_reviewers_batch` returns `invited`). Not persisted: `save_manager_review` takes no invite field (proven from its signature).
- **`prSubmitManagerReview`** (26612-26618):
  - **What happens:** a late answer sets B's in-memory `review_status` to "Employee Final Review" and switches the panel to the list.
  - **Why it is wrong:** the manager is taken out of B with no warning.
  - Proven by reading. Display only.
- **Fix:** capture `_pr.load` before the call, and skip the `_pr.data` write and the redraw when it has changed. This is the same one-line guard. Suggest a follow-up ticket rather than widening this slice, because both need a user click during a request that is usually fast.

### m2 (P3): `riReload` takes its token when the reload starts, not when the user acted
portal.js:26060. The callers are `riAnswerFlag` (25885), `riSaveEditItem` (25781) and `riConfirmRemove` (25841). Each calls `riReload()` from inside the answer to the user's action.

- **State:** the manager answers a flag on A, then opens B before `answer_rating_flag` answers.
- **What happens:** when A's action answers, `riReload` reads *B's* token and B's name, so it reloads B.
- **The data is all B's, so nothing crosses over.** That part is proven by reading.
- **What can go wrong:** if this lands while B is still loading, `prOpenManagerReview` has not yet reset `_pr.pages`, `_pr.currentIdx` or `_pr.viewerRole`. Those are only set in its `.then` (26132-26167). So B's data is drawn for a moment on A's page layout, and with A's view ("manager" or "hr"). If the view differs, the server may refuse and a "Could not reload" toast shows on B. B's own open answer then redraws correctly (inferred).
- Display only. The data stays B's.
- **Fix, if wanted:** read the token in the three callers before their call, and pass it to `riReload`. Not required for this ticket.

### m3 (P3), pre-existing and not part of this fix: the pending invite list is never cleared when a review opens
`_prPendingInvites` (26394) is only emptied after a successful send (26455). A list built on A and not sent is still there on B. Pressing Send on B invites those people to B. They are drawn when one more person is added (26411), so the manager can see them before sending (inferred).

Not a late-answer bug. Log it with m1.

## 4. Nits
- A608-4's check (`text !== "" && !/Loading review/ && !mgr-feedback-ta`) would pass for any non-loading content, not only an error. It does its job, which is to catch a guard that hides a real error, so I am leaving it.
- The commit message for `b50302d9` says "An answer or time-out for an older open is ignored". That holds for the four load functions it names. It does not hold for the invite and submit answers (m1).

---

## 5. Answers to the five questions in the brief

1. **Any other late write?** Here is what I checked by grep: every assignment to `_pr.data` and `_pr.appraisal` (only 24417/24418/24439, 26064, 26117/26118/26132/26133), and every call to `get_manager_review`, `get_my_review` and `get_appraisal`. `get_appraisal` at 20447 is the Performance tab, not `_pr`.
   - **Guarded:** the four load paths (this fix).
   - **Already guarded before the fix:** `prGo` (24642-24645 compares the review name), the save queue (`prEnqueue`, 24797-24818, `_pr.q !== q`, and `prResetSave` nulls `_pr.q` on every open), `prSavePage` (24715, 24734), `prArm` (24779), both `online` listeners (24747, 24967), and the calibration note (28516, 28537).
   - **No cross-over, by reasoning:** `riSuggestRatings` (25852). It fills boxes by id `ri-r-<row>`. Row ids belong to one review, so another review's rows cannot match (inferred).
   - **Reloads the right review:** `riAnswerFlag`, edit and remove all go through `riReload` (see m2).
   - **Not guarded:** invite and submit (m1).
   - **Not checked:** the objective/KPI picker (`get_available_for_review`, 25587/25599). Its modal covers the screen while it loads, so reaching B meanwhile needs navigation I did not trace. The narrative modal is left out on purpose (the user's decision 2 in the plan).
2. **Can the token block a right answer?**
   - **No for reopening:** reopening the same review makes a new token, so the second open's answer passes and the first's is dropped. A608-5 proves this (it passed).
   - **No for a reload right after open:** `riReload` reads the current token, which matches (proven by reading).
   - **No for a page refresh:** it re-runs the script and builds a new `_pr` (inferred).
   - **A608-4 proves** that a real error on the review that *is* open still shows.
3. **Gap between setting `_pr.appraisal` and the token?** None.
   - Both open functions set the token on their first line, before `_pr.appraisal` (24416-24417, 26114-26117).
   - `prResetSave()` clears timers and the queue in the same block.
   - JavaScript runs that block to the end before any timer, event or answer can run.
   - Proven by reading.
4. **Should the server also refuse?** I do not recommend a change in this slice.
   - The server cannot tell which review the words "came from". `save_manager_review` (`performance_api.py`) takes the review name and the words, checks the caller's right through `_manager_review_record`, and has nothing else to compare against.
   - The only server-side guard that would work is a version check: the client sends the `modified` time of the record it loaded, and the server refuses if it has changed. That would also catch two tabs overwriting each other.
   - But it is a new contract. It touches `save_manager_review`, `save_review_item_rating` and `save_review_page`, and the client must refresh the stamp after every save.
   - Recommendation: a separate ticket, only if two-tab overwrites are a real complaint. The client fix removes the cause found in the ticket.
5. **Can the tests fail?**
   - A608-3's draw line: yes. I broke the `riReload` guard myself and saw it fail (proven).
   - A608-3's save line: no, until M1 is fixed (proven).
   - The other guards: break-tested by the engineer according to `03-implementation-notes-alv608.md`. I did not repeat those (not checked by me).

## 6. AC verification
There is no separate spec for ALV-608. The acceptance points come from the ticket and the plan.

| Point | Result | Evidence |
|---|---|---|
| A late answer for A never draws A on B's screen (manager open) | Met | A608-2 passed. Guard at 26131 (proven) |
| A's time-out never wipes B (manager open) | Met | A608-1 passed. Guard at 26177 |
| A slow reload of A never draws or saves A's words into B | Partial | Draw: met, A608-3 line 1 fails without the guard (proven by me). Save: met in the code, but its test is hollow (M1) |
| Reopening the same review is covered | Met | A608-5 passed |
| A real error on the open review still shows | Met | A608-4 passed |
| Employee refresh and own open | Met | A608-6 and A608-7 passed. Break-tests by the engineer (not repeated by me) |
| Proven in a real browser | Not checked | The brief says the bug was reproduced in a browser on 8 Dec. A browser run *after* the fix is not recorded in the notes ("the coordinator is doing that on e2e603") |

## 7. NFR and the seven dimensions: the plan's claim against the code

| Dimension | Plan said | Code shows | Agree? |
|---|---|---|---|
| Performance | Neutral | One empty object per open, no new calls (proven) | Yes |
| Security | Improves slightly | Closes the A-into-B write. No server change (proven) | Yes |
| Reliability | Improves | Yes for the four loads. Invite and submit still can redraw over B (m1) | Mostly |
| Scalability | Neutral | Client only | Yes |
| Maintainability | Neutral | Six identical guard lines, the same shape as the queue's. A future load without one has no guard | Yes |
| Data integrity | Improves | Yes, see section 5, question 1 | Yes |
| Compliance / privacy | Improves slightly | One manager's private feedback is no longer drawn on or saved into another person's review. A's *invitee list* can still be drawn on B (m1, display only) | Mostly |

Neither the plan nor the notes say "neutral" for anything the diff makes worse. Nothing got worse.

## 7b. Compliance
There is no compliance sub-analysis for this ticket. The privacy obligation here is that one person's appraisal words do not reach another person's record.

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| A's feedback is not shown on B | `_pr.load` guard in `riReload` and the two opens | A608-2, A608-3 line 1 | Discharged |
| A's feedback is not saved into B | Same guard (the wrong draw is the only path to the wrong write, inferred) | A608-3 line 2 | Partial: the mechanism is there, the test cannot fail (M1) |

## 8. What to delete
Nothing. Fourteen lines in four existing functions, reusing the queue's token pattern. This is the cheapest rung that removes the cause. A shorter time-out would hide the race, not remove it, as the plan says. No new function, flag, file or server change.

## 9. What was done well
- **A token, not the review name.** This covers reopening the same review, which a name check would miss. A608-5 pins it.
- **Every guard was break-tested, and two hollow first versions were caught.** The shortened time-out had been dropping the late answer before the test released it. The notes say so plainly. M1 is the same kind of trap one line further on.
- **The plan names the exact write path with line numbers** before any code was written. It also scoped out the narrative modal with the user's decision recorded.

## 10. Confidence
- **Test run (proven):** `node scripts/run_dom_tests.js` in the worktree printed "DOM tests: 46 run, 0 not run, 0 failed" (7 min 12 s). `portal_review_wizard_097b1_test.js` alone: 201 passed, 0 failed. All 10 A608 lines passed.
- **My break-test (proven):** with the `riReload` guard removed, the file showed 200 passed and 1 failed. That 1 was the A608-3 draw line. With the append fix as well: 199 passed, 2 failed.
- **Not checked:**
  - a real-browser run after the fix
  - whether `origin/dev` has moved past `2b078baa`
  - the picker modal path
  - the engineer's break-tests of the other five guards (I repeated only the `riReload` one)

**Subtract pass:** I removed a draft finding about `riReload` and a reload right after open overwriting with older data. I could not state a realistic case where it shows another review's data. I also removed a note on the comment change at test line 481, which is accurate.

---

## Re-review, round 2 (8 Dec 2026)

**Verdict: SHIP.** M1 is fixed, and its save check now fails without the guard. m1 and m3 are fixed, each with a test that I watched fail. No new finding above P4. `SHIP` means ready to present for the push decision. It is not permission to push.

**Where I looked.** Same worktree and branch. I read `git diff c9baa76c..7489fcbb`. Four commits came in, all from the slice's own agent: `ee9d7a41` and `d462350f` (M1), and `0a304b2a` and `7489fcbb` (ALV-618, which the coordinator says the user approved). The code change is 6 lines in `portal.js`, plus 43 test lines and the notes.

**Test run (proven).**
- `node scripts/run_dom_tests.js` at `7489fcbb`: "DOM tests: 46 run, 0 not run, 0 failed" (6 min 50 s).
- `portal_review_wizard_097b1_test.js`: 208 passed, 0 failed.

**My break-tests (proven).** I ran these in a scratch copy, not the worktree. Each time I removed one line, ran the file, then restored it.

| Line removed | What failed |
|---|---|
| `riReload` guard (26064) | Both A608-3 lines. The save line showed `appraisal: APP-B, manager_feedback: "A-PRIVATE-WORDS one more word"` |
| Clear in `prOpenManagerReview` (26116) | A608-8, both checks. An invite went out for `APP-B` |
| Clear in `prOpenReview` (24417) | The A608-8 own-review check, plus A608-9's setup (the left-over person was sent too) |
| Invite guard (26457) | A608-9. B's page was redrawn as the feedback form |
| Submit guard (26618) | A608-10. The person was moved to "goals" |

### The questions

- **M1: does the A608-3 save line fail now? Yes (proven, see the table).** Closed.
- **m3: is the clear in the right place?** Yes. It runs first, before anything is loaded or drawn. The form is drawn later, inside the load's answer. Clearing can only drop a list the screen is not showing:
  - **Reopening the same review:** the form never redraws the pending list. `#mgr-pending-list` is drawn empty (26248), and the Send button is hidden (26251). Only adding or removing a person redraws the list (26413, 26444). So after a reopen, the old list was already invisible, and before this fix Send would still have sent it. Clearing it matches what the manager sees (proven by reading).
  - **Moving between pages of the same open review** does not clear it. Only the two open functions do (proven by grep).
  - **A page refresh** starts the variable empty anyway (26394).
  - Closed.
- **m1: is it right that a late submit still shows the toast and marks the team list to reload?** Yes, with one wording nit.
  - The submit really succeeded on the server. Telling the manager is correct.
  - `_mrLoaded = false` is needed. Otherwise the team list keeps showing A as "Manager Review" (23139 only reloads when the flag is false).
  - It no longer writes B's status or leaves B's screen.
  - **Nit (P4):** the toast says "Review submitted to employee successfully." with no name. A manager looking at B could read it as B. Suggest naming the person, for example "Person A's review was submitted." The `.catch` "Submission failed" toast also carries no name.
- **Anything new?**
  - **P4, inferred, not run:** a manager reopens the same review while its submit is still on the way. If the reopen answers first, the review draws as still editable. The late submit then does not update it, because the token changed. Any autosave would then meet the server's stage check, and I did not check what that refusal says. It needs a reopen in a window of under a second. Backlog.
  - Nothing else. The notes' "Send on review B can no longer invite A's people" holds for both open paths, which are the only two (proven by grep).

### Still open
- **m2 (P3):** untouched, as agreed. `riReload` reads the token when the reload starts, not when the user acted.
- **Not checked:** a real-browser run after the fix, and whether `origin/dev` has moved past `2b078baa`.

**Subtract pass:** I cut a repeat of the m2 description. It stands above.
