# 180 - PM final review (`/slice-build` step 5c)

Date: 16 Dec 2026 · Mode: final review · Risk tier: 2 · Verdict: **ready with listed gaps**

**Bad news first.**
1. **The "staff with no phone, or who cannot read well" half of Surbhi's job is not solved by this slice.** It only makes the branch head's screen faster. The fix path for those people is the old one (Whole team, day row, Ask HR to fix). The brief and spec said this in advance ("later, I5"). It is still the biggest part of her 15 Dec words, so say it to her plainly. [proven: brief section 6, spec 17e]
2. **Nothing has been seen on a phone with real data.** All pixel numbers come from made-up data with the server stubbed. [proven: 03 section 8, 04 section 7]
3. **I have no shell this session, so I committed nothing.** I read the files in the worktree `/Users/mac/hr-app/.claude/worktrees/180-manager-phone-actions`. I read `03` to `07` and the code by `grep` of `portal.js` (`gcView` line 18918, `gcPaint` line 18988, the carried-review line 19016, the no-match sentence line 17631) and `grooming.py` (the one `not_in` line, 1254). I did not run `git rev-list` and I did not read the full `git diff`. The reports say the tests ran. I did not re-run them.

## 1. Persona needs

| Persona | Need promised | State | Evidence |
|---|---|---|---|
| Branch head (50-100 reports, phone) | First screen shows what needs me, not everyone | **Met** (measured, made-up data) | AC-3: counts line at 202 px, first flagged day at 585 px, same at 50, 80 and 100 reports (03 section 3). Was 9,676 px at 80. Target was 800 px |
| Branch head | No pay mark beside every name, every day | **Met** | Old Whole-team grooming list deleted; `gmPaintToday` has 0 hits (07 section 5) |
| Branch head | Mark, Undo, Raise still reachable after the move | **Met after the fix round** | Review BLOCK B-1 found the buttons vanished at the limit. Fixed in `6dcd647a2`. Re-review SHIP. The "third mark today plus pending review" case has no test (05 re-review, P3) |
| Branch head | Phone-sized targets, no red on counts | **Met** | Day buttons 44 px at 360, badges contrast 7.47:1 (03). Screen reader **not checked** |
| Branch head | Help staff with no phone | **Not met** (by design) | No "Acting for Ravi" page. Path is unchanged and slow. Q9 (present but never punches cannot be marked) never answered |
| Branch head | Help staff who cannot read well | **Partly met** | Only through the manager's screen. Strings wrapped for Hindi, no Hindi text (needs a native reader, Q7). No "uneducated" label anywhere (AC-65) |
| Branch head | Grooming found when wanted | **Partly met** | It now takes 7 taps, not 3 (she accepted 7). Opens only inside one person's Team View card; Find a person helps. "Not clocked in" people show words only |
| HR Manager who also manages | Manager wording only, no money, no HR buttons on their own reports | **Met** (AC-66, EC-9, in the DOM test). Not seen in a browser | 04 |
| HR Manager, not the person's manager | No card; marks from the person's month as before | **Met** (unchanged). HR sees no new count; I12 cut | spec 7a |
| Plain employee | Still told at once, with the manager's name and reason | **Met** | Server path untouched; `test_grooming_card_180.py` (13) and 066 suites; AC-44 |
| Plain employee | Gets no new screen | **Met** | AC: no `today` or `month` call on portal load for a person with no team (04) |

## 2. Spec followed

- **Her decisions, each traced:** build with grooming as one line plus search (15 Dec) was **overtaken by her next message**: grooming leaves Whole team and sits only inside one person's Team View card. Built that way. **Followed.**
- Filters not folded (OQ-1), Tier 2 with separate security review (OQ-2), whole-team reply reaches the browser (OQ-3), no release 30 Dec to 2 Jan (OQ-9), keep the shared `.btn` wrap rule (OQ-16), accept the cold-start wait: all recorded and followed. The release blackout is a plan item, not code.
- 16 Dec: accept 416 px (AC-9) and the full-row no-match line (AC-71); accept the three button width changes; ALV-703 logged for the old 195 px sideways scroll. **Followed.**
- 16 Dec: "review replaces the card body" was built, then the review found it hid Raise and Undo. She said yes to the correction: buttons always stay; the review replaces only the limit sentence; a carried review is one note line. **Followed in the code** (`gcView(g, rv)`, `gcPaint` split). The 03 file records both her words and the correction.
- **Built differently from prototype v3, with her yes:** the review message now sits where the limit sentence was, not as the whole body. **Differences without a recorded yes:** (a) a person with a two-word first name is greeted by the first word only (05 m-2: "accept in writing" is still open); (b) the "Fix for several people" and "Submit Application" width changes at 195 px only, which she accepted as a group.
- **Not done and not asked for:** the timed test with two branch heads (E1/E2), the Kano survey, the AC-61 side-by-side look at the prototype.

## 3. Scenarios not covered

**Cross-functional impact**
- **Manager changes mid-month:** marks belong to whoever marked. Spec OQ-6 asks Surbhi to confirm "no change"; I found no recorded answer. Effect medium, **log a ticket**. [inferred: I did not find her answer in the documents]
- **A held-day send cap of 50 against a branch of 100:** the chip can show a count above the cap. Words are existing; unchanged. **Accept.** [inferred]
- **Old browser tab against the new server during release:** "[object Object] and N others have not clocked in" on old Whole team until reload (05 m-1). Small. **Put "reload the portal" in the release note.** [proven by reading, not run in a real tab]
- **Slice 178 part 2 edits the same `portal.js`:** whoever pushes second rebases; the DOM test count needs recounting (07 section 5). **Fix at push time.** Not a slice fault.
- **Real tenant data for the shared `.btn` rule:** on made-up data only. **Look once on dev.** [not checked]

**Persona usage bias**
- **DTC staff who never punch (no phone, no card):** not on the "clocked in" list, so the branch head cannot mark them, and the held-day path needs a scan. This is the person Surbhi named. Effect: the branch head is still the slow human bridge for them. **Ask Surbhi to choose I5 as the next slice.** [proven: Q9 open, 17e "later"]
- **Branch head who used the daily list as a checklist:** marks may fall. The slice built **no watch count**; the brief called it "a watch line", and 04 AC-64 needs "her eyes and a watch count" after release. **Log a ticket for a monthly Grooming count, before and after.** [proven: no instrument in the diff list]
- **Manager of 5:** one rule for all; one tap more. **Accept.**
- **A manager with a tile list of 100 on a 3G phone:** two extra calls per opened card, p95 136.9 ms local. Cold first call about 0.6 s, accepted. **Re-time on dev with her word.** [proven locally; not checked on dev]
- **200% text:** claimed for the card and Team View only, not for the Whole team first-day target. **Accept; later slice.**

**Persona psychology**
- **"Grooming: N marked this month" as a quota:** the one-line count was dropped with Whole team grooming. The card shows the person's own count only, in manager words (AC-16, AC-65). **Accept.** [proven in the DOM test; wording not read on a phone]
- **Fewer marks make HR feel blamed when a real case is missed:** accepted by Surbhi (9) with a watch. The watch is not built. **Same ticket as above.**
- **The employee over the shoulder:** names show only after the manager opens one person. Good. But a colleague seeing "Mark grooming red" on a screen in a shop is still possible. **Accept.** [inferred]
- **Not-clocked-in person on the card gets words only:** a manager may read this as "cannot be marked, so no case". **Accept.**
- **A branch head sees no "Needs you" on Home:** the pain now is smaller but "where did the grooming list go?" will still be asked. **Release note, one line.** [inferred]

## 4. Thriving-workplace lens

- Engagement: small, the manager gets momentum. Collaboration: none. Inclusiveness: only indirect (no-phone and low-literacy people still wait on the manager). Transparency: fewer names beside a pay mark by default; nothing newly visible to anyone else.

## 5. Verdict

**Ready with listed gaps.** The branch head's screen does what the brief promised, the employee is still told, and both reviewers cleared it. I would not call it done for her real problem: the staff with no phone. **Recommend** pushing to dev on her word after the rebase, then a phone test on real data, then deciding the "Acting for Ravi" slice before anything is said to DTC as solved. You decide.

## Open questions
- Surbhi: confirm "no change" for a manager changed mid-month (OQ-6). Blocks nothing now.
- Surbhi: should a branch head mark a present report who never punches (Q9)? Blocks the next slice.
- Surbhi: is the two-word first-name greeting acceptable (05 m-2)?
- Surbhi: who reads Hindi (Q7)? Blocks any Hindi text.

## Assumptions
- `[ASSUMPTION]` The test reports ran what they say; I did not re-run them.
- `[ASSUMPTION]` DTC branch heads have 50-100 reports (Q6, never checked).

## Subtract pass
I removed a note on keyboard focus after a closed sheet (no real failure). I removed nothing else.

## Her decisions, 18 Dec 2026
- **OQ-6 (manager changes mid-month): "no change" confirmed.** The new manager sees only the marks they made, plus today's. AC-62 stands as written.
- **Review m-2 (two-word first names in the greeting): accepted** as a known limit. "Mohd Imran" is greeted as "Mohd". No fix.
