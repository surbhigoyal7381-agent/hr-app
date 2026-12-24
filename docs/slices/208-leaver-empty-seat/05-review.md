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
