---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 05-review, round 2 (re-review of the final code)
reviewer: hrms-technofunctional-reviewer
date: 2026-12-25
read: worktree /Users/mac/hr-app/.claude/worktrees/alv-793-leaver-empty-seat, branch slice/alv-793-leaver-empty-seat, head 0af936a0, on origin/dev f8ad2925 (confirmed: ancestor; 20 commits ahead; branch on no remote). Diff `git diff origin/dev...HEAD`, 15 files.
frappe source read: container a194-bench (image dev-52f54cf, Frappe 16.35.0), read only. No container started.
replaces: the round-1 review (BLOCK, 24 Dec), which is kept in git history at e1068a10
---

# Round 3 (25 Dec 2026): the script seats people into manager seats

**Read:** worktree `alv-793-leaver-empty-seat`, branch `slice/alv-793-leaver-empty-seat`, head `dec023cc`. I read `git diff 8a8c6000..dec023cc` (5 commits, 4 files) and the new sections of `03`. I ran no tests, started no container and read inside no container. For the counts I read the 24 Dec DTC extract, `~/hrlocal-data/dtc-positions-2026-12-24/raw.json`, and took totals only.

**Verdict: SHIP WITH FIXES. The owner's two rules are built as she said them, with the right boundary at 3.** Nothing blocks the slice. One finding (M1) needs one more line of owner awareness before the DTC run. The rest is small. The release conditions from round 2 still hold: test on this head, and ALV-791 must reach DTC production first.

## The outcome, in one example (made-up people)

Four Clerks (Asha, Ben, Chitra, Dev) have no seat. The only Clerk seat that fits has 2 places. 1 place is held. A Store seat reports to it, so it is a manager's seat.

1. The run counts who wants this seat: 4 people. Free places: 1. Short by 3.
2. 3 is the owner's limit, so the run raises the seat from 2 to 5 places and seats all four. The seat appears on sheet 5.
3. If a fifth Clerk (Esha) also waited, it would be short by 4. Nobody would be seated and the seat would not be raised. All five would go on sheet 7, with "HR must raise the seat by 4".
4. After the run, all five people in the seat count as the Store team's manager on the chart (see M1).

| Who | Before 25 Dec | Now |
|---|---|---|
| Asha, Ben, Chitra, Dev | sheet 7, HR seats them by hand | seated by the run |
| Esha's case (short by more than 3) | sheet 7 | sheet 7, the same |
| Store team | one seat above them | the same seat, now with 4 or 5 holders |
| A new joiner who fits only this seat | tray | tray, unchanged (`hiring.py` untouched; proven, not in the diff) |

## 1. Is the rule built as she said it?

**Yes. Proven by reading `scripts/alv793_seat_the_unseated.py`.**
- **Judged once per seat.** People are first spread over seats, in the per-person loop (`:171-191`). Only then is each seat judged, once (`:232-245`). `short = ceil(filled + planned - seats - 0.01)`. When the shortfall is over 3, every person planned for that seat is moved to sheet 7, and the seat leaves `planned`, so it is not raised (`:241-245`). The seat raises are worked out after that (`:256-261`). Nobody is half-seated.
- **The boundary.** `short > MANAGER_SEAT_TOP_UP` means "by hand", so a seat short by exactly 3 is raised. Both sides are tested: short by 3 (raised and seated) and short by 4 (nobody seated).
- **Who counts as waiting.** Only people this run would place in that seat: Active, with no live seat, not on the skip list (`:153-191`). People already seated are counted once, as `filled`, from links live on the run day (`:75`, `:113-118`). The leavers' links this run ends are left out (`ending`, `:111`). No one is counted twice.
- **Inferred gap:** a link that starts after the run day is left out of `filled`. See N1. It cannot happen on DTC today: the extract has 0 such links (counted from `raw.json`).
- **A seat that becomes a manager's seat in this run** counts too (`:237`, `parents.values()`). This answers security point R2-1. Dotted-line seats still go to sheet 7, and they take priority when a seat is both (`:179-186`).
- **Part shares:** free places are counted in fractions, but the shortfall is rounded up. So a seat with half a place free counts as having no free place. This is the safe side, and it is untested.

## 2. Does the order of processing change the answer?

**For a single fitting seat, no. With two matching seats ("twins"), yes, a little. Proven by reading; the effect is inferred.**
- The final check runs after everybody is placed, and nothing the check does changes another seat's count. Raises are computed afterwards. A new team position still reports to its manager's seat even when the manager is moved to sheet 7 (`seat_of` falls back to `by_hand_seat`, `:220`).
- **N2 (P3).** Two twin seats, A (a manager's seat) and B (an ordinary one). People are spread between them by free places, one at a time, in Employee-ID order (`:173-178`). If A then turns out short by more than 3, A's people go to sheet 7. They are not offered to B, even if B now has room. And anyone sent to the "needs a look" sheet earlier because both twins looked full is not looked at again.
  - The result is the same on every run, and it errs toward HR placing people by hand.
  - DTC has 2 such twin keys (from `00`). Whether either twin is a manager's seat: not checked.

## 3. The chart with a manager's seat that now has several places

**M1 (P3, owner awareness).** Everybody seated in a manager's seat is a manager on the chart. Proven by reading.
- `_leads_a_position` (`api.py:962-967`) treats every holder of a seat with seats under it as "manages people".
- When the setting "managers see all" (`alvoraa_org_managers_see_all`) is on, each of them sees the **whole chart** (`api.py:930-931`). They also see the team view of the seats under theirs (`_team_under`).
- In the example, Asha, Ben, Chitra and Dev all become "managers" of the Store team on the chart. They get no approvals: the run's links have delegation off, and only cover links move approvals.
- This follows the owner's decision. Her sentence did not say it, though.
- **Fix:** add one line to the owner message. Count how many people go into manager's seats on the DTC dry-run sheets. Check whether that setting is on at DTC (not checked).

**N3 (P3).** The "where am I" trail shows one holder per seat.
- It names only the first holder of each seat (`api.py:1324`, `holders[0]`). `_running` sorts nothing (`api.py:202`), so the name is whichever row the database returns first.
- A Store worker under the raised Clerk seat may see "Ben" named as their manager while their real `reports_to` is Asha.
- This is old behaviour for any seat with more than one place. The run now makes more of them. The fix is outside this slice; raise a ticket.

**Fine (proven by reading):**
- The reporting-mismatch report checks "reports to any of the seat's holders" (`api.py:497-505`).
- Delegation counts the holders of the seats *under* a seat, so it does not care how many hold this one.
- `free_seats` works per person, so a raised seat count stays and shows a vacant place after a leaver goes. That is what decision 4 intends.
- A joiner who fits only a manager's seat still waits in the tray.

**Not checked:** the metrics "Key seat empty" flag; the wall-chart print.

## 4. Do the tests prove the rule, and can they fail?

**Yes, for the main rule. Proven by reading the diff.**

| Test (`test_seat_script_alv793.py`) | What it shows | Would it fail if the rule broke? |
|---|---|---|
| `..._with_room_is_filled_by_the_run_and_a_dotted_line_seat_is_not` (`:392`) | short by 0: seated, not raised; the dotted-line seat stays by hand | yes, if manager seats go back to sheet 7 |
| `..._short_by_the_limit_is_raised_and_all_are_seated_and_undo_is_exact` (`:404`) | short by 3: raised from 1 to 4, all 4 seated; undo restores the rows and seat counts | yes, if `>` became `>=` |
| `..._short_by_more_than_the_limit_seats_nobody_and_is_not_raised` (`:421`) | short by 4: none of the 5 seated, not raised, sheet 7 says raise by 4 | yes, if the first 3 were seated |
| `..._becomes_a_manager_seat_in_this_run_...` (`:434`) | a seat a new position reports to is judged the same way, plus a control | yes, if `:237` were deleted (the seat would be raised like an ordinary one) |

**Missing:** the twin case in N2; a part-share seat; a seat that is both a manager's seat and a dotted-line seat. None of the three is needed before the dry run.

**Not checked:** whether any of these tests pass on `dec023cc`. No test run on this head is recorded in `03`.

## 5. Sheets, summary and undo

**True (proven by reading):**
- The sheet 7 reason is "the only fitting seat is a manager's seat that is short by more than 3 places", or the twin wording (`:241-244`).
- Sheet 7's "HR must raise the seat by" equals people waiting minus free places, so it is the same shortfall the rule uses (`:249-255`). The short-by-4 test checks it.
- The summary line says "a dotted-line seat, or a manager's seat short by more than 3 places" (`:370`).

**Undo is sound.** A raised manager's seat goes through the same `raises` list as any other raised seat (`:403`, `:411`), and undo never lowers a seat below the people in it (`:516-527`). The short-by-3 test checks an exact undo.

**Fix in the docs (N4, P4).** `03` is out of step with the code in three places:
- `03:192-193` still lists security R2-1 as "open, the script logic is unchanged".
- The "Sheets" paragraph quotes wording ("with too few free places") that the code no longer uses.
- It names a test, `..._too_few_places_is_never_over_filled_and_is_not_raised`, that does not exist.

**Unverified figures.** The rehearsal figures you gave me (116 seated, 35 by hand, 18 raised) are **in no slice doc**. `03:91` still shows the older run (108 seated, 43 by hand). I have not seen the new figures.

**Nice to have (N5, P4).** Sheet 5 does not mark which raised seats are manager's seats. The owner approved "add places" for exactly those, so one column ("manager's seat? yes / no") would let her see them.

**Nit.** The operator help at the top of the script (`:3-16`) does not mention the manager and dotted-line rules.

## 6. Subtract pass

Nothing to delete in the new code.
- `MANAGER_SEAT_TOP_UP` is the owner's number, kept in one named place. It is not a switch.
- `fitted` exists only for the sheet wording, and it is 2 lines.
- The old by-hand block was moved, not duplicated.

From my own draft I removed a note about seats with no limit (0 places) being given a limit by the raise. DTC has 0 such positions (counted from `raw.json`), so it changes nothing here. It applies to Grace later, if Grace uses 0.

## 7. Still open from round 2

- **R1:** ALV-791 must reach DTC production first. Still true.
- **R2:** run the slice's tests on this head. Not recorded for `dec023cc`.
- R3 to R5 were fixed in `8defb563`, which I read only as far as the seat-count undo (`:516-527`). The rest of that commit is not re-reviewed here.

**N1 (P4, inferred).** A link that starts after the run day does not count as filling a seat (`:75`). The script can then seat a person into a place that is already promised to someone starting later. The joiner door was fixed for this (D1); the script was not. Unreachable on DTC today (0 future links in the 24 Dec extract). Fix it before any run on another tenant.

---

# 208 review, round 2: a leaver's seat shows as empty

**Verdict: SHIP WITH FIXES. This means ready to push to `dev` once the slice's tests have run once on this exact head. It is not ready for DTC production until the nightly job (ALV-791) ships on the same build.**

**I ran no tests.** I was told not to start containers. **Nobody has recorded a test run on this head.**
- The tester's round 2 ran on 3645a8b7, which no longer exists after the rebase. On that head 3 of the tester's script tests failed (D5, D6, D7).
- The fixes for those three are in 97e6c013. That commit also edits one of the tester's tests (3 lines).
- The engineer's test table in `03` §Test runs was written before both 97e6c013 and the rebase onto f8ad2925.
- So "the slice's tests pass" is **not checked**, by anyone, on the code that would be pushed.

What I did run myself:
- `py_compile` on the 7 changed Python files: all compile.
- `scripts/check_app_integrity.py`: "OK - all consistent".
- A scan of the whole slice history for real names. The history (`git log -p origin/dev..HEAD`, 5,842 lines) was checked against 369 names and ids from the two DTC sheets and 1,647 values from `raw.json`. Result: **0 people matched**. The only hits were job titles ("Cashier"). The one full name in the docs, "Anil Sharma", is not in the extract, so it is made up.

**Another session is working in this worktree.** `06-security-review.md` has uncommitted changes and `07-devops-inputs.md` is untracked. I did not touch either.

## The outcome, in one example (made-up people)

**The example:** Zoya in HR marks Anil (Store Manager, Ambala) as Left on 26 Dec. His last day was 20 Dec. Sunita joins as Cashier, Ambala, on 2 Jan.

**After this slice:**
1. Zoya saves Anil as Left. In the same save, his seat ends on 20 Dec. The save took about 83 ms instead of 55 ms, and 37 queries instead of 26 (the tester measured this on round 1; it was not measured again). No site cache is cleared.
2. From 21 Dec the seat shows as Vacant. A chart for 15 Dec still shows Anil.
3. Sunita joins. There is exactly one Cashier seat at Ambala with room, and it is not a manager's seat, so she is put in it.
4. If the only fitting seat is Anil's (other seats report to it), Sunita waits in the "In no seat" tray and HR places her by hand. This is the owner's rule from 24 Dec.

**If Zoya types a last day of today or later:** nothing is written. Anil stays in the seat until a nightly job frees it, and that job does not exist yet (see R1).

| Who | Before | After |
|---|---|---|
| Zoya (HR, no right on positions) | leaver stays seated | seat ends on the save (last day in the past) |
| Anil | stays on the chart | gone from the day after his last day; history kept |
| Sunita | waits in the tray | seated when exactly one ordinary seat fits; manager or dotted-line seats wait for HR |
| Colleagues who cannot see notices | nothing early | nothing early: no future date is stored anywhere |

## 1. Blockers

None. Round 1's B1 (a real employee's name in a doc) is **fixed and gone from the history**. Proven by the scan above.

## 2. Should fix

**R1 (P2, release condition, needs a written yes). On this build, a leaver whose last day is today or later is never freed.**
- `register.py` `free_seats` returns without writing when `last >= today`, and the hook does not run again on later saves unless the status or the last day changes.
- **No caller of `free_seats` exists** apart from the hook (grep over this worktree and every worktree's `hrms` and `alvoraa_portal` code).
- Example: on 26 Dec HR marks Ravi Left with last day 26 Dec. Ravi stays in the seat indefinitely, and the seat never reads Vacant.
- This matches the owner's decision, and `03` says so. The risk is the release order: 208 must not reach DTC production before ALV-791.
- **Fix:** write that condition into the release plan (`07`). Push to `dev` is fine.

**R2 (P2). Run the slice's tests on this head before the push.**
- Files: `test_leaver_seat_208`, `test_leaver_seat_208_qa`, `test_seat_script_alv793`, `test_seat_script_alv793_qa`, plus `test_portal_security_010` (its ceiling changed).
- Then record the figures in `03`. The tester's round 2 said CI would be red with 3 failures. The fix exists, but nobody has seen it pass.

**R3 (P3). No test proves that undo removes the run's notes.**
- `script:513` deletes the tagged notes with `frappe.db.delete("Comment", ...)`.
- That line matters. Without it, the newer run's notes stay after it is undone, `_has_marks(later)` stays true, and undoing the older run is then refused for good (`script:486-489`).
- `test_undo_puts_every_row_back` checks seat links, seat counts and positions only. It would pass with the line deleted.
- **Fix:** one assert, that the count of Comments carrying the run tag is 0 after undo.

**R4 (P3). The script changes the permissions of every file in the folder it is given.**
- `script:530-533` sets the folder to 0700 and **every** file in it to 0600, not only the files the script writes.
- Example: an operator types `--out-dir ~/hrlocal-data` by mistake. `chain1.sh` and the other files there lose their execute and group bits.
- **Fix:** chmod only the script's own file names (the sheets, `plan.json`, `undo*.json`, `summary.txt`), or refuse a folder that already holds other files.

**R5 (P3). Undo can leave a seat over full when HR seated someone by hand after the run.**
- `script:505-506` puts the old seat counts back without checking who sits in the seat now. The later-run check (`:486-489`) covers runs, not hand edits.
- Example: the run raises a seat from 6 to 8. HR places a 9th person by hand. Undo sets the count back to 6, with 7 people seated.
- **Fix:** before lowering a count, compare it with today's filled weight. If the seat would be over full, list that seat and keep its count.

## 3. Nice to have

- **N1. Subtract: one run per folder.** Refuse `--apply` when `undo*.json` is already in the folder. That deletes `undo-<run>.json`, `--run`, the newest-file choice and the later-run refusal (about 20 lines in `script:388-391`, `:463-489`, `:595`), and a second run simply uses a new folder. D3 and D6 cannot happen at all then.
- **N2. Note wording.** The mark on an ended link reads "Seated from the reporting structure (ALV-793 run x) ended" (`script:50`, `:402`). HR sees that line in the link's timeline, and it says "Seated" on a link that was ended. A neutral prefix such as "ALV-793 seat clean-up run x" would read correctly. The undo match would need the same prefix.
- **N3. Stale comment at `register.py` `_end`.** It still says "Keep the before copy and write the row by hand", but that line is gone. `db_set` loads the before copy itself.
- **N4. After an undo, the site keeps no record that the run happened.** Its notes are deleted, and the Version rows for the ended links remain with no row for the reopening. `undo.json` (on disk, 0600) is the only record. Security accepted this. Keep `undo.json` with the run's audit evidence.

## 4. The questions I was asked

**Is the tagged note (Comment) sound, and is it cleaned up?**
- **Sound** (proven by reading):
  - Each note is committed in the same chunk as the change it marks (`script:398-403`, `:409-412`, `:420-429`). A crash loses both or neither.
  - Comment type "Info" never touches the parent's `_comments` cache (`frappe/core/doctype/comment/comment.py:133-134`), so deleting it with raw SQL leaves nothing stale.
  - `sanitize_html` leaves plain text as it is.
  - The tag ends in ")" and run ids are 8 characters long, so one run's tag cannot match another's.
  - A copy restored from before the run has no notes, so undo is refused there. A copy restored from after the run has them, so undo is allowed there, which is correct.
  - The notes hold no personal data. Only HR Manager and System Manager can read them, the same as the link and the position.
- **Cleaned up on undo:** yes (`script:513`), but no test proves it (R3).
- The check is a full scan of the Comment table with a LIKE on its text. That is fine for a one-time script.

**Joiner capacity counts links that start later; the old hole was left in the opening route and the doctype check. Is leaving it right?**
- **Yes.** The new count (`hiring.py` `_place_by_designation`) leans to the safe side. Two future links that do not overlap both count, so the worst case is that a joiner waits in the tray.
- The old hole is reachable today by HR by hand and through the opening route. This slice does not make it worse.
- Fixing the doctype check would change every assignment save on every tenant, which is outside this slice. It should get its own ticket, and `03` open item 4 records it.

**Manager and dotted-line seats.**
- Built as decided, in both places: `hiring.py` (two `exists` reads, only when one seat fits) and `script:81-87`.
- The rule is wide on purpose. A Closed child seat or an ended reporting line keeps a seat manual for good. This is the safe side, not a defect.
- It also discharges the security reviewer's condition on the joiner auto-seat: their stated alternative is what was built.

**Callers of the changed functions** (grep, proven):
- `end_assignment`: `_let_go_of`, portal.js, and tests. Same signature. It now always writes one Version row, after the hand-back.
- `_end`: called by `end_assignment`, `free_seats` and the script. Its `leaving` argument is gone, and no caller passes it.
- `free_seats`: called by the hook only.
- `place_hire`: the Employee `after_insert` hook only.
- `_seat`: called by `_place` and `_place_by_designation`.
- The `_end` in `people_trends.py` is an unrelated function with the same name.

**Round-1 findings:**
- B1 fixed; proven by the history scan.
- S2 (relieving date used when no last day is given), S3 (no future date from the script), S4 (exact undo), S5 (site and company check), S6 (savepoint), S7 (not a permanent delete), N1, N3 and N5 are in the code; proven by reading. N2 is done, but its comment was left behind (N3 above).
- S1 was decided by the owner; it is now R1.
- S8 was decided by the owner (manager and dotted-line seats go to the tray).

## 5. The seven dimensions

| Dimension | Analysis claimed | Final code |
|---|---|---|
| Performance | neutral | neutral. Ordinary Employee save: 19/19 queries. Mark Left with 1 seat: +11 queries, about +28 ms. No cache clears. These are the tester's round-1 figures; I did not measure them |
| Security | neutral | neutral. No new endpoint, and SEC-1 is tested. One more `ignore_permissions` (a delete that is no longer permanent), with the ceiling raised to 5 and accepted by security. The joiner route now skips manager and dotted-line seats |
| Reliability | improves | improves. The hook runs in a savepoint and cannot fail the save. A future or same-day last day depends on ALV-791 (R1) |
| Scalability | neutral | neutral. The script at DTC size took 3.9 s for apply and 2.9 s for undo (tester's figures, made-up people in the DTC shape) |
| Maintainability | neutral | the hook and the joiner door are small. The script is 602 lines for a one-time job; N1 would remove about 20 |
| Data integrity | improves | improves. Exact undo of one run, but see R5 for hand edits made after the run |
| Compliance / privacy | improves | improves. No future date stored, no names in the repo or its history, files private. The 30-day deletion of the sheets is still only a proposal |

## 6. Owner decisions still open (from `03`), and whether shipping them undecided is risky

| Decision | Risk if shipped undecided |
|---|---|
| Who sees the "Vacant" tag (managers within reach are sent it, as before) | low. It is the existing rule, and it shows only once the day has passed |
| A joiner with a department never goes into a seat with no department | low. They go to the tray |
| The old over-fill hole (opening route, doctype check) | low. It exists today and is not made worse |
| D8: when the roomiest of two seats is a manager's seat, the person goes to the HR sheet | low. It is the safe side |
| Deleting the sheets 30 days after the run (a proposal) | **settle it before the production run.** The sheets hold real names on whichever machine runs the script |
| "Today" counts as not yet passed (the engineer's reading of a relayed rule) | low. It costs at most one day once ALV-791 exists |

## 7. What to delete

- N1: the multiple-runs-per-folder machinery. Nothing else. The joiner door, the hook and `free_seats` are each about as small as they can be.

## 8. What was done well

- **The owner's "by hand" rule was built as two `exists` reads**, reusing the tree field and the reporting-line link that already exist. No new field.
- **The undo mark is a native Frappe note**, committed in the same chunk as the change it marks, and removed on undo.
- **The history was rewritten to remove the real name**, not only edited going forward.
- **Every tester defect got a test that was seen to fail first**, and the old over-fill hole was named and left alone rather than widened.

## 9. Confidence

- **Proven:** everything given with a file and line; the Frappe Comment and sanitise reads; the history scan; the compile and integrity checks; the caller greps.
- **Not checked:**
  - Every test result on this head (R2).
  - Which CI part each test file falls in.
  - ruff, which is not installed here.
  - A browser check.
  - The tester's DTC-size measurements and query counts, which are quoted here and not re-measured.
  - Whether the Grace site has the org-structure feature switched on.
- **Inferred:** a Frappe commit cannot happen between the hook's savepoint and its rollback, because nothing that `free_seats` calls commits.
