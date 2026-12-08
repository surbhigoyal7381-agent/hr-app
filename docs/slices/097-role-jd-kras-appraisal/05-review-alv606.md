# ALV-606 review: read-only words drawn as plain text

**Verdict: SHIP WITH FIXES.** The code is right and no saved text can be blanked today. But the test that claims to guard against blanking (R606-4) passes on the old code too. I removed the real guard and all 189 tests still passed, while the screen sent empty feedback and notes. Fix that one test before this goes to `dev`.

`SHIP WITH FIXES` means ready for Surbhi's deploy decision once the fix is in. It is not permission to push.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv606-readonly-text`, branch `slice/alv606-readonly-text`, HEAD `08c0ee78`. Diff `f6302374..08c0ee78`: commits `b89295c8` (impact analysis), `b73d2d4b` (code and tests) and `08c0ee78` (notes). I read `portal.js` around every changed site and every autosave function in full, `panels.css`, the test file, and the server's `save_manager_review`, `_require_review_view`, `_assert_hr_rule` and `_flag_answer_mode` in `performance_api.py`. No browser, no bench, no server.

**Tier:** 2, as the brief says. The engineer suggested 2 and I agree: no permission, money or personal-data rule changes. The one permission-looking change (`viewerRole === "manager"`) only narrows the screen. The server already refused (see Security below).

**Incoming work.** The three commits sit on the ALV-603 branch (`f6302374`), which is **not yet in `origin/dev`** (proven: `git merge-base --is-ancestor` says no). There are no merge commits and no other people's commits in the range. `origin/dev` (`389457d9`) is 33 commits ahead with joiner work. The engineer says those commits do not touch the review wizard. I did not re-check that. Rebase before pushing.

---

## 1. Findings

### Major M-1 (P2): R606-4 cannot fail. The blank-text guard is not pinned by any test.

- **What the test claims:** "leaving the no-box page by Next and Back sends no save, so no saved text can be blanked".
- **Why it cannot fail:** it runs only at Employee Final Review, HR Review and Completed. At those stages `prMgrCanSave()` (`portal.js:24799`) is false, so `prFlushManager` returns before it looks at any box. The box check is never reached.
- **Proven, run 1:** I ran the new test file against the old ALV-603 code (`f6302374` with the new test file, in a scratch copy). R606-4 passed in all 3 stages. So did R606-9, R606-12 and R606-13. The other 15 checks failed, as they should.
- **Proven, run 2:** I ran a copy of `08c0ee78` with the guard removed. I changed `portal.js:24806` to `if (!prMgrCanSave()) return Promise.resolve(true);` and line 24809 to read `(fb||{}).value||""`. This is the kind of "defensive" tidy-up someone could make. Result: **189 passed, 0 failed.**
- **The real failure (proven, scratch probe):** with the guard removed, a manager at Manager Review with saved feedback opens the feedback page, goes back to Past Objectives and clicks Next. The screen sends `save_manager_review` with `manager_feedback:""` and `manager_internal_notes:""`. The server writes both fields as given (`performance_api.py:5154-5155`), so the manager's saved feedback and private notes are wiped.
- **Why it matters:** this is the exact trap the brief asked me to check hardest. The impact analysis (§2) says "a new test breaks if it goes". The notes say "blanking risk pinned shut by R606-4". Both claims are false. The code is safe today because the ALV-603 guard is still there. Nothing stops a later change from removing it.
- **Smallest fix:** add one check to the test file. Set `FB`/`NOTES` to non-empty values and `MSTATUS = "Manager Review"`. Open the review, `prShowPage(5)`, then `prShowPage(0)`. Clear `CALLS`, call `prNextPage()`, and assert no `save_manager_review` was sent. I ran exactly this probe:
  - on `08c0ee78` as built: it passes (190/0);
  - with the guard removed: it fails and shows the empty payload.
  Either keep R606-4 under a more honest label ("no save after submit") or replace it.
- **Rung:** 1 (safety of real people's data). This is a regression guard, not a live fault, so it is P2 and not P1. Surbhi may treat it as must-fix before push. I recommend that.

### Minor m-1 (P3, existing before this change): "Use the rating I typed" on a flagged item now points at a box that is not there

- **When it happens:** after Manager Review, the server can still hand the manager an item-level rating question (`_flag_answer_mode` gives `"rater"` at Employee Final Review and HR Review). HR gets one too (`"hr"` at HR Review). The screen draws "Keep the rating" and "Use the rating I typed" (`riFlagNote`, `portal.js` ~25895).
- **What happens:** "Use the rating I typed" reads `#ri-r-<item>`. `riCanRateAsManager()` is false outside Manager Review, so that box is now plain text. `el` is null and the toast says "Choose the new rating first, then say it has changed.", which the person cannot do.
- **Before ALV-606:** the box was readonly. The person could not type either, and the button re-sent the old rating as "changed". So this did not work before either (proven by reading `f6302374`). ALV-606 makes the message point at nothing.
- **Nobody is stuck:** "Keep the rating" still works.
- **What to decide:** should a person with an open rating question get a live rating box at that row? That is a rule question, not a look question. **Owner:** `hrms-business-analyst`. The designer's 19-row inventory did not list this path.

### Nits (P4)

- `prSaveManagerText` still tests `fb.readOnly || nt.readOnly` (`portal.js:24806`). Those boxes are never readonly now. This is harmless but dead.
- `prKpiRow` (`portal.js:25349`) has no caller and still carries two `readonly` strings. It is a candidate for deletion.
- `_pr.mgrSaved` is not cleared in `prResetSave`, so it can carry one review's words into the next. This is harmless while the guard in M-1 stands, because the feedback box only exists after the form redraws and resets it. I found it while building the probe.

---

## 2. The brief's six checks

| # | Question | Answer | Label |
|---|---|---|---|
| 1 | Can a missing box make autosave blank saved text? | **No, today.** `prSaveManagerText` returns unless both boxes exist (24806). `prSaveRatingField`, `prFlushManager` and `prRowsDirty` only touch `[data-ri-row]`, which is drawn only when `can`. `prCollectPageData` is sent only by `prSavePage`, which runs only for the employee at Not Started or Employee Review, exactly when `editable` is true and boxes are drawn (24646-24649 vs 24547-24549). `prAutoEvent` only fires on real elements. The text markup carries no `data-pr-*`/`data-ri-*`. Baseline is `null` on read-only pages, so no false "unsaved" question. `prSubmitManagerReview` falls back to `_pr.data` when the box is absent (26554-26560). **But no test pins the guard (M-1).** | proven by reading and by running the scratch break |
| 2 | Can a person who may edit now get text instead? | **No**, apart from m-1, which was already broken. Employee at Not Started and Employee Review: `editable` true, boxes drawn (alv589 LOCK-3 and R606 guard this). Employee after submit: text (R606-10). Manager at Manager Review: own pages, rating boxes and Add Reviewers drawn (R606-12, 13). Manager before Manager Review: the server refuses `get_manager_review` (`_SELF_REVIEW_DRAFT`). Manager after it: text. HR at HR Review and Completed: text, and the HR finalize page is untouched. The server only returns `viewer_role` "manager" or "hr" (`_require_review_view`), and a no-manager stand-in opens as "manager", so `=== "manager"` locks out nobody. | proven by reading |
| 3 | Escaping | Safe. `prReadText`, `prReadRating`, `prFieldLabel` and the carry words all go through `gpEsc`, which escapes `& < > "` (`portal.js:303`). The text sits in element content, where `pre-wrap` changes only how it looks, not how it is read. `forId` is escaped whole, the same result as before. No test injects markup. | proven by reading; no injection test |
| 4 | 14 sites vs the 19-row inventory | All 19 rows covered. Rows 1, 2-3, 4-5, 6-7, 8-10, 11, 12, 13, 14-15, 18 and 19 are 14 draw sites, plus rows 16-17 hidden. A grep of `readonly`/`disabled`/`<textarea`/`<input`/`<select` over lines 24380-27100 leaves only dead `prKpiRow`, buttons, editable-only boxes and settings outside the wizard. One path was missed: m-1. | proven (grep and reading) |
| 5 | Can the tests fail? | Mostly yes. Run against the old code, 15 checks fail (FRAME-5 x3, R606-1 x3, R606-3 x3, R606-5, 6, 7, 8, 10, 11). R606-12, 13 and 9 pass on old code by design (they guard what must not change). **R606-4 cannot fail (M-1).** | proven, run |
| 6 | Accessibility | Seven `<label for>` become plain `<div>`s when there is no box: reflection, KPI comment, KPI self-rating, manager comment, rating, potential, carry name. R606-9 checks there are no orphan labels, but it passes on old code too, so it guards and does not prove. Contrast, computed from `design_system.html`: empty-state `--text2` on the grey card 6.39 and on white 7.47; body `--text` on the grey card 12.74; dark theme `--text2` on `--surface2` 8.0. All pass AA 4.5. The labels kept `--text3`, which was their colour before (4.38 on `--surface2` was already so, if a label sits on that card; I did not check which background each label sits on). Not checked: screen reader, 200% zoom, 390 px phone. | contrast computed; rest not checked |

## 3. AC check (the user's asks)

| Ask | Status | Evidence |
|---|---|---|
| Non-editable fields drawn as plain text, no box | met | 14 sites changed; R606-1, 6, 10 (fail on old code) |
| "Not written yet" / "Not rated" in `--text2` | met | `panels.css` `.pr-ro-empty`; R606-5, 8 |
| "4.5 out of 5" | met | `prReadRating`; R606-7 |
| Add Reviewers hidden after submit | met | `portal.js` ~26197; R606-3 |
| Manager Feedback `editable` and `prMgrCanSave` need `viewerRole === "manager"` | met | `portal.js:24548`, `24800`; R606-11 (fails on old code) |
| Matches what she approved (05u, "Yes to all three") | met | Difference: empty-state colour `--text2`, not `--text3`. It is in the impact analysis decisions and the brief. I did not see her answer on that decision myself. |

## 4. The seven dimensions: claim vs code

| Dimension | Impact analysis said | I found |
|---|---|---|
| Performance | neutral | neutral: fewer elements drawn, no new calls (read) |
| Security | neutral | neutral, slightly tighter on the screen. The server already refuses HR at Manager Review in both `get_manager_review` and `save_manager_review` (read) |
| Reliability | neutral, one risk | neutral in code. The risk it named is **not pinned** (M-1) |
| Scalability | neutral | neutral (client only) |
| Maintainability | improves | improves. Three small helpers replace hand-written `readonly` strings |
| Data integrity | neutral, "blanking pinned by R606-4" | neutral in code. **The claim about R606-4 is false (M-1)** |
| Compliance / privacy | neutral | neutral. Internal notes are still drawn only in the manager view. The employee view returns "" from `riManagerRatingHtml` (read). No new field, log or export |

**Compliance table:** no compliance obligation is touched (no data, retention, audit or AI change). Not applicable.

## 5. What to delete
- The `fb.readOnly || nt.readOnly` part of the guard at 24806 (keep `!fb || !nt`).
- `prKpiRow` (no caller). This is optional and outside this slice's scope, so put it on the backlog.

Nothing in the change itself is extra. Three helpers, each used several times. Two CSS rules. No new file, setting or dependency.

## 6. What was done well
- Plain-text markup carries no `data-pr-*` or `data-ri-*` attribute, so no save code can read an empty value off it. That rule is written into the code comment.
- The impact analysis checked the designer's suspected HR bug against the server and found the server already fails closed. Then it tightened the screen anyway, in two words.
- Contrast was computed, and the empty-state colour was changed because `--text3` fails on the grey card.
- The break-and-restore run on R606-11, R606-3 and FRAME-5 was real. I reproduced those failures against the old code.

## 7. Test counts (run by me)
- `node scripts/run_dom_tests.js` in the worktree at `08c0ee78`: **DOM tests: 44 run, 0 not run, 0 failed** (exit 0). Within it, `portal_review_wizard_097b1_test.js`: **189 passed, 0 failed**, with 21 R606 PASS lines.
- New test file run against old code `f6302374` (scratch copy): 174 passed, 15 failed.
- `08c0ee78` with the blank guard removed (scratch copy): 189 passed, 0 failed. With my probe added: 189 passed, 1 failed (the probe).
- `08c0ee78` as built, with my probe added: 190 passed, 0 failed.
- Python tests: not run. No server file changed.

## 8. Confidence
- **Proven:** everything in §1 and §2 that names a line or a run.
- **Not checked:**
  - the real look in a browser, phone width, zoom and screen reader;
  - whether the 33 `origin/dev` commits clash on rebase;
  - Surbhi's own words on the `--text2` decision (relayed to me, not seen).
- **Open question (should know, does not hold the verdict):** m-1. Should an open rating question give that row a live rating box after Manager Review?

**Subtract pass:** I removed a paragraph on translation files, because these strings follow the existing `drT` pattern and no catalogue exists. I also removed a duplicate SEC section, because the slice's SEC items are not touched beyond the server check covered under Security.
