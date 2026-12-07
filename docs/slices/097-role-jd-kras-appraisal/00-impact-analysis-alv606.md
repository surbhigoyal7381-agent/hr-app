# ALV-606 impact analysis: read-only words drawn as plain text

**Worktree:** `/Users/mac/hr-app/.claude/worktrees/alv606-readonly-text`, branch `slice/alv606-readonly-text`, built on `slice/alv603-autosave` head `f6302374` (local only). Nothing pushed, no code changed.
**Design read:** `docs/slices/097-role-jd-kras-appraisal/05u-ux-readonly-not-boxes.md` (untracked in the shared checkout, so it is not in this branch).
**Labels:** proven = read in this branch's code. Inferred = follows from code I read, not run. Not checked = said so.
**Tier:** designer said 3. I recommend 2: the look change is tier 3, but it removes boxes the autosave code reads.

## 0. What moved while I worked
`git fetch origin dev` brought `origin/dev` to `389457d9`. 33 commits are on origin/dev and not in ALV-603 (slice 098 wave B, the joiner page: `6740a9e5` to `389457d9`). Of the files I care about they changed only `portal.js` (+27/-8, joiner code; `git diff --stat 0d420080 origin/dev`) and `scripts/run_dom_tests.js`. None touch the review wizard. I did not rebase. `slice/alv602-stage-lock` changes no line of `portal.js` (empty diff stat), so no clash.

## 1. Where the read-only boxes are drawn (this branch)
All in `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js`. `panels.css` has no `readonly`, `:read-only` or `disabled` rule (proven: grep). The designer's lines moved by about +231 (ALV-603 added code above). The 19 rows and 2 dead ones match.

| Designer rows | Field | Line now | Decided by |
|---|---|---|---|
| 1 | Reflection (textarea) | 25156 | `editable` |
| 2-3 | Hierarchical KPI: comment, self-rating | 25225, 25231 | `editable` |
| 4-5 | List view, KPI in objective | 25282, 25284 | `editable` |
| 6-7 | List view, standalone KPI | 25307, 25309 | `editable` |
| dead | `prKpiRow` (only the definition; no caller: grep) | 25345, 25350 | none |
| 8-10 | Manager comment, rating, potential | 25893, 25898, 25903 | `riCanRateAsManager()` |
| 11 | Past Development, 4 boxes in one loop | 25371 | `editable` |
| 12 | Future Development, 2 boxes | 26017 | `editable` |
| 13 | Carry-forward tick (`disabled`) | 25393 | `editable` |
| 14-15 | Feedback for employee, Internal notes | 26143, 26147 | status is Manager Review |
| 16-17 | Reviewer search (readonly), "+ Add to List" (disabled) | 26155, 26165 | same |
| 18 | Generic page response | 26791 | `editable` |
| 19 | Summary overall comment | 26821 | `editable` |

Not in scope: the Submit button disabled while a rating question is open (26616) is a button. `prAutoEvent` (24914) skips `readOnly` or `disabled` targets: still correct.

## 2. Do ALV-603's autosave readers cope when the box is gone?
Mostly yes already. Nothing needs to change in them; tests must pin it.

- `prSaveManagerText` (24804) returns at once when `fb` or `nt` is missing. Proven. `save_manager_review` blanks feedback and notes when sent without them (performance_api.py 5145-5157, proven), but a missing box sends nothing. This guard must stay; a new test breaks if it goes.
- `prManagerWords` (24559) gives `["","",..]` with no boxes, but is compared only when `_pr.baseline != null`, and baseline is `null` for any non-editable page (24550). Proven. No false "unsaved words" question.
- `prSaveRatingField`, `prRatingDirty`, `prRowsDirty`, `prFlushManager` loop over `[data-ri-row]`, which `riManagerRatingHtml` emits only when `can` (the `track()` helper). No box, no row. Proven. The name `riSaveItemRating` does not exist in this branch; the real function is `prSaveRatingField` (it calls `save_review_item_rating`, 24883).
- `prCollectPageData` (24949) would return empty pieces over text. It is sent only by `prSavePage`, which returns early unless status is Not Started or Employee Review (employee), and sends a manager or HR viewer to `prFlushManager` (24663-24670, proven). In those two statuses the employee's `editable` is true, so boxes are drawn. **Rule I will keep: the plain-text markup carries no `data-pr-*` or `data-ri-*` attribute**, so nothing can read an empty value off it.
- Reviewer search gone: `prFilterReviewerList`, `prSelectReviewer`, `prAddToPending` null-check their elements (26241-26321, proven). `prSendAllInvites` re-renders with `editable = true` (26378), correct because invites only work in Manager Review.

## 3. The suspected bug, rows 14-15: HR sees live boxes the server refuses?
**Result: it cannot happen today. Proven by reading, not run.** The page test is loose, but the server never lets HR reach that state.

- Client (24547): on the two manager pages `editable = status === "Manager Review"`, no viewer check. `prMgrCanSave` (24800) is `viewerRole && status === "Manager Review"`, so it also accepts `"hr"`.
- Server `get_manager_review` calls `_require_review_view` (performance_api.py 143-167). The `hr` view calls `_assert_hr_rule`, which refuses unless the review is at HR Review or Completed (lines 124-136). The `manager` view needs the line-manager test. So `viewer_role === "hr"` with status Manager Review never occurs.
- A forged `save_manager_review` by HR would go through `_manager_review_record` (3041-3064): for a non-line-manager it runs `_assert_hr_can_view`, which refuses HR unless the review is at HR Review (proven). Both ends fail closed.
- So the designer's inference (HR sees boxes the server refuses) is wrong. The true state: HR sees read-only boxes at HR Review and Completed.

Fix I would make (optional): `_pr.viewerRole === "manager" && status === "Manager Review"` for the manager-page `editable`, and the same in `prMgrCanSave`. Two words in two places. No visible change today.

## 4. The plain-text pattern I will reuse
Already there (proven): the grey panel for the employee's comment (26212-26214: `surface2`, `--text2`, empty state in italic `--text3`), and `color:var(--text);white-space:pre-wrap` at 26608 and 26697.
New, tiny, no component:
- `prReadText(value)` returns `<div class="pr-ro">escaped text</div>`, or `<div class="pr-ro pr-ro-empty">Not written yet</div>`.
- `prReadRating(value)` returns "4.5 out of 5", or "Not rated" when blank or 0 (ratings start at 1).
- `gpEsc` for escaping, `drT` for the new words.
- CSS, 2 rules beside `panels.css` line 1685: `.pr-ro{font-size:var(--fs-base);color:var(--text);white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.6}` and `.pr-ro-empty{color:var(--text2);font-style:italic}`.
- Each site becomes `editable ? "<textarea ...>" : prReadText(value)`. Editable boxes stay exactly as now.
- Carry tick: the words "Carried forward" or "Not carried forward".
- Rows 16-17: when `!editable`, do not draw the whole "Add Reviewers" block. The invited-reviewers list stays.
- `.pr-stmt-wrap` is a grey bordered card (panels.css 1684). The textarea goes; the card stays, as in the "Keep" panel at 26212.

Cost ladder: customisation. Configuration and "already there" rejected: no existing style turns a box into text.

## 5. Accessibility
- **Labels whose box is gone:** `<label for>` at Reflection (~25152), the three in `riManagerRatingHtml` (`ri-c-`, `ri-r-`, `ri-p-`, 25891-25901) and the carry label (`pr-carry-`, ~25398). When read-only they become a plain `<div>` or `<span>`. The labels on the Development, Feedback and Summary pages have no `for` today and are not touched.
- Reading order: label, then text.
- **Contrast, computed by me (WCAG formula, colours from `templates/includes/design_system.html`):** `--text3` #736D65 on page #F8F6F3 = 4.74 (passes), on white 5.12, **on the grey card `--surface2` #F0EDE8 = 4.38 (fails AA 4.5)**. The empty-state words sit on that card. So I use `--text2` #5A544E = 6.39 there, not `--text3`. Dark theme `--text3` on `--surface2` = 5.78.
- Colour is never the only signal; "Not rated" and "Not written yet" are words.
- Phone: text wraps; nothing to tap. 200% zoom: not checked until built.

## 6. Tests that need changing or adding
From grep of `readonly|readOnly|disabled` over `alvoraa_portal/tests/*.js` and the two review Python tests:
1. **`portal_review_wizard_097b1_test.js` FRAME-5 (lines 349-355) must change.** It asserts `$("mgr-feedback-ta").readOnly`, `mgr-notes-ta`, `mgr-invite-search` at Employee Final Review, HR Review, Completed. After the change those elements do not exist and `.readOnly` on null throws. New assertion: boxes absent, saved words shown as text, search and "Add to List" absent.
2. `portal_review_wizard_alv589_buttons_test.js` line 73 asserts `input.pr-kpi-rating:not([readonly])` in the employee's editable view. Stays true; no change; it guards that editable boxes stay boxes.
3. `portal_review_wizard_097b1_char_test.js` and `_qa_test.js` type into boxes in editable states only. No change expected; not checked beyond the grep.
4. `test_alv603_autosave_pin.py` and `test_review_fixround2_010d.py` do not mention `readonly` (grep).

New tests (each break-tested, commit first): a read-only page draws no `textarea`/`input` and no `data-pr-*`/`data-ri-*`; empty text shows "Not written yet" and empty rating "Not rated"; leaving the no-box feedback page by Next or Back sends no `save_manager_review`; after submit "Add to List" and search are absent; editable pages still draw boxes. A new test file means registering it in `scripts/run_dom_tests.js` and bumping `EXPECTED_BROWSER_TESTS` (44 now).

## 7. The seven NFR dimensions
| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Fewer inputs drawn, no new calls. Not measured. |
| Security | neutral | Same people see the same data. Server checks unchanged and already refuse (section 3). No `ignore_permissions` change. |
| Reliability | neutral, one risk | A missing box must never send blank text (section 2). Guarded by the existing return and a new test. |
| Scalability | neutral | Client side only. |
| Maintainability | improves | One reading helper replaces about 14 hand-written `readonly` strings; the loose manager-page test can be tightened. |
| Data integrity | neutral | No new write path. The blanking trap is the thing to prove closed. |
| Compliance / privacy | neutral | Nobody sees a field they did not see before. Internal notes are not drawn for employees (proven: `riManagerRatingHtml` returns "" without `viewerRole`; the employee's Manager's Feedback page is a placeholder). Accessibility improves. |

## 8. Proposed approach and size
1. Add `prReadText`, `prReadRating`, the 2 CSS rules.
2. Change the 14 live draw sites (section 1) to `editable ? box : text`. Leave dead `prKpiRow` alone. Turn the 5 `<label for>` into plain labels when read-only. Drop the Add Reviewers block when `!editable`.
3. Leave `prSaveManagerText`, `prSaveRatingField`, `prCollectPageData`, `prAutoEvent` unchanged.
4. Update FRAME-5; add the new tests.
Size: about 60 lines added and 25 changed in `portal.js`, 2 CSS rules, one test file changed, 5 to 7 new cases. No server file, no migration, no setting. Subtract pass: no icon, badge, prototype or component.

## 9. Decisions for you
1. Tighten the manager-page test to "viewer is the manager" (two words, two places)? Recommended: yes.
2. Empty-state colour `--text2` (passes AA) instead of the designer's `--text3` (fails on the grey card)? Recommended: yes.
3. Keep the grey card around the text, or remove it too? Recommended: keep.
4. Tier 2 (one independent review of the autosave paths) rather than tier 3? Recommended: yes.
