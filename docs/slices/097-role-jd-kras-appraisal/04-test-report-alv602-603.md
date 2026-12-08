# Test report: ALV-602 (stage lock) + ALV-603 (autosave), real browser

Tier 2 (new save behaviour) with a permission check (Tier 1 part). Nothing pushed. Run 7 Dec 2026.

**What was tested.** Local branch `test/alv602-603`, from `origin/dev` 0d420080 (nothing new had come in). Both branches already sat on that commit, so both merged with no conflict (docs only overlap: none). HEAD 64f538e3.
**Where.** Own stack `e2e603-*` (image `alvoraa-app:dev-52f54cf`), site `e2e603.localhost`, http://localhost:8603, portal `/hrms-employee`. Schema comes from the merged worktree (apps installed fresh: erpnext, hrms, alvoraa_portal, alvoraa_goals). `bench build --app alvoraa_portal` makes `sites/assets/alvoraa_portal` a link to the worktree, so the portal.js served is the merged one (checked with `cmp`).
**Browser.** Chrome through the Claude browser tools. Window cannot go below ~1787 px wide, so "390 px" was run in a 390 px wide iframe of the same page (real mobile layout and media queries, same page code). Typing was real key presses except where marked "scripted".
**Fixtures.** Made-up people (names Meera, Rohan, Asha, Karan, Tara; `s010.e2e.*@example.com`), made by the repo's own test helpers `_user`/`_employee`/`_cycle`/`_kpi`; the review items were made by the app (`get_my_review` first open) and the sent-back review by the real `return_for_revision`. **Fixture caveat:** KPIs, goals and readings are inserted by test helpers, not through the screens; I also had to add an Alvoraa Cycle Config row per cycle (without it the page says "no page set up", which is correct app behaviour).
Logins: `~/hrlocal-data/alv602-603-e2e/logins.txt`. Screenshots: same folder.

## Results (Ran it, in the browser)

| # | Step | Result |
|---|---|---|
| 1a | Manager, review in Manager Review (11 items: 1 objective, 10 KPIs): no "Save rating" / "Save Draft" on any page; Manager Feedback page has only the two boxes | PASS (page text search, both desktop and 390) |
| 1b | Type feedback: nothing sent while typing, "Saving…" then "Saved just now" about 2 s after typing stopped (log: saving at +2.0 s) | PASS (shot 1) |
| 1c | Reload, reopen: both typed comments are on screen and in the database | PASS |
| 1d | Ratings 4 and 3 (typed, then Tab): saved on leaving the box (`save_review_item_rating`), kept in DB | PASS |
| 1e | Rating 9: row message "Enter a rating from 1 to 5.", no server call. Next: stays on page, footer "Not saved A rating is outside 1 to 5. Your words are still on this screen." After fixing to 3: saved | PASS (shots 2, 3) |
| 1f | Type then Next at once (scripted, same tick): save sent 2 ms after click, page moved to Past Development, words in DB | PASS (shot 4) |
| 1g | Server stopped (stands in for offline): footer "Not saved Your words are still on this screen. We will try again.", words stay. Server back + `online` event: saved, DB holds the words | PASS (shot 5) |
| 1h | Unsaved words, click "← Reviews": question "You have words that are not saved. Leave anyway?" (native confirm; I answered No, stayed) | PASS (shot 6) |
| 2 | Employee Asha, own review in Employee Review: type, "Saved just now" about 1 s after "Saving…"; words in DB | PASS (shot 7). Reload by UI not done, DB checked instead |
| 3 | Direct calls on Asha's Employee Review one. Manager Rohan: get_appraisal_extension, get_team_appraisal, get_appraisal all refused "The self-review has not been sent yet. You can open it once it is sent." Asha herself: extension and get_appraisal open | PASS |
| 3b | List: Reviews list shows no Open Review button for Asha's row (cycle 6be1a7e3) or Tara's (sent back, "Awaiting employee") | PASS (shot 11) |
| 4 | Employee Karan while the manager has typed but not submitted: Reviews card says "With Manager / Awaiting manager review"; `get_my_review` payload holds none of the 5 manager phrases | PASS (shot 8) |
| 5 | 390 px: no sideways scroll, typing saves (Saving then Saved), rating 9 shows row message and footer "Not saved…" above Next | PASS (shots 9, 10) |
| 6 | Calls while typing for 1 minute (scripted input events, 5 bursts of 8 s typing then 4 s pause, 200 chars, 63 s): **5 calls** (`save_manager_review`), one at the end of each pause, none during typing | PASS |

## Findings (none blocks)
1. **HR sentence differs (P4, inform).** HR Manager Meera (not in Asha's line) is refused on all three endpoints with the older sentence "This appraisal is still with the employee and their manager. It reaches HR once their review is finished.", not the new PRIV-2 sentence. The old HR rule fires first. The refusal is correct; the words differ from the brief. An HR Manager who is Asha's own line manager would get the PRIV-2 sentence (covered by the Python test, not run here).
2. **`list_appraisals` blanking of `self_score`: not proven in the browser.** Asha had no self score yet, so the field was null for everyone. Python test `test_alv602_stage_lock.py` covers it; not run in this pass.
3. **At 390 px the "My team's reviews" header is cramped** (narrow title, Refresh button cut at the edge). Looks old, not from these changes. Not checked against `origin/dev`.
4. Footer "Saved just now" disappears after 2 s by design, so a screenshot must be quick (shots 1, 7 caught it).

## Not checked
- Real browser offline switch (devtools): not possible with these tools. Used: server stopped plus a hand-fired `online` event (**Inference**). The "leave" question was tested with unsaved words and a stubbed No; the Yes path not walked.
- Typing speed test used scripted input events, not a person typing.
- Python and node test suites (`test_alv602_stage_lock.py`, `portal_review_wizard_097b1_test.js`): not run here.
- HR Manager in the manager's line, cross-company users, Manager Review stage for an HR reader, other screens that use the changed JS.
- Break-tests (the changes undone to see tests fail): not done in this pass.
