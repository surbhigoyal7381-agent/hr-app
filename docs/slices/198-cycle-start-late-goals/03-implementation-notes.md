# Slice 198: start a cycle, late objectives, the manager's status control

Tickets: ALV-758, ALV-759, ALV-760, and ALV-696 (needed by 760). Built on dev 844dad0b.

**Surbhi's decisions, 21 Dec 2026**
- A late objective waits until HR generates again, and the screen says so.
- The direct manager gets the status control only. For the details, the message says "Ask HR".

## How it works, by example

1. HR makes the October to December cycle. HR Setup shows **Start cycle**. HR presses it, and people's screens move to that cycle.
2. Asha adds two objectives with dates in October to December. HR's list now counts her as ready. HR generates her review.
3. A week later Asha adds a third. It shows "Not in the review yet". HR's list shows "Asha: 1", and the button says "Add 1 late to the reviews".
4. HR presses it. The objective joins if Asha has not sent her review. If she has, it stays out and says so.
5. Asha cannot cancel an objective now. Her manager can, from the objective's panel.

## What changed

| Where | Change |
|---|---|
| performance_api.py | `hr_start_cycle` replaces `hr_set_cycle_status` (which had no caller). `_claimable_items` is one rule for Generate and the ready list. Generate adds late items to opened, unsent reviews. |
| review_items.py | `reviews_taking_late_items`, `goal_badges` |
| kra_scoring.py | The ready report can include items with no cycle yet. Messages name only people who can act. |
| hr_api.py, goals_api.py | `may_set_goal_status`: one rule for the control and for the save. Evidence reads `value`. |
| portal.js, drawers.html, growth.html | Start button, late list, badge, status control |

## Fixed after review

- Generate and the ready list take only the cycle's own company and active people.
- HR's own late work is never added to HR's own review. Another HR person has to generate again. A company with one HR person therefore cannot add that person's late work.
- A cancelled objective brought back, and a measure added later, count as late too.
- One person's failure does not stop the others. The message names the person and the reason.
- An item outside the review's own dates is left out and named. The rest still joins.
- Changing someone else's objective status leaves a note on it: who, from what, to what.

## Limits

- Late objectives: cycles scored by KRA only. Item-weight cycles work as before.
- Completing a cycle stays in Desk, which checks for draft reviews.
- No new field, DocType, patch or setting.
- Slice 192 changes the same three files. The second one to land rebases and re-runs both slices' tests.
