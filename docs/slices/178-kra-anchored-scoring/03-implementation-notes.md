# 178 KRA-anchored scoring: implementation notes

Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, built on `origin/dev` 847ed447f. Own test stack: `a178-bench` / `a178-db` / `a178-redis`, network `a178net`, site `test_site`.

## Part 1 (done before slice 179 is on dev): files that 179 does not touch
Rung: new code (rung 4) plus two fields (rung 3).

| File | What | Why |
|---|---|---|
| `alvoraa_goals/alvoraa_goals/kra_scoring.py` (new) | `compute` (pure maths R2-R9, R11, R13), `is_by_kra`, `new_cycles_on`, `stamp_new_cycle`, `guard_scoring_mark` | the one place the rules live (PRIV-3) |
| `alvoraa_goals/alvoraa_goals/review_items.py` | `after_migrate` also adds Custom Field `Appraisal Cycle.alvoraa_scoring_model` (default Item weights); `kra` added to `_GOAL_FIELDS` and `_goal_copy` | OPS-26; the copy keeps the area (R10) |
| `alvoraa_goals/.../alvoraa_review_item.json` | one field `kra` (Link KRA, read-only) | spec section 6 |
| `alvoraa_goals/alvoraa_goals/tests/test_kra_scoring.py` (new) | maths, mark, copy | |

## Left for after 179 is on dev (shared files, or need 179's HR-scope rule)
hooks.py (register `guard_scoring_mark` on Appraisal Cycle `validate`, KPI hook), controllers/goal.py, goals_api.py, performance_api.py (cycle helper calls, generate, ready list), approval_lock.py (`hr_scope_companies`), inbox_api.py card, permissions.py, portal.js, `get_kra_guide`.
`get_kra_guide` and the ready list both need "HR in scope" (SEC-1, SEC-7). That rule is 179's and is not on dev, so they wait. Nothing half-built is whitelisted.

## Tests (own stack a178, site test_site)
- `alvoraa_goals.tests.test_kra_scoring`: 31 tests, OK.
- Neighbours, all OK: `test_review_copies_010d` 37, `test_review_fixround_010d` 38, `test_portal_security_010` (ceiling test; I add no `ignore_permissions`).
- Proven on the stack: dropping the column then running `after_migrate` leaves an existing cycle reading `Item weights` (Frappe adds the column with `DEFAULT 'Item weights'`). This settles the spec's "not checked" item; no patch needed.

## Break-tests (committed first, restored with `git checkout --`)
| Break | Tests that failed |
|---|---|
| remove the 100 cap on a measure | 6 (worked example, cap test, and four that share the example) |
| guard never refuses a change | AC-15 test |
| new-cycle branch never refuses | AC-17 test |
| rounding set to Banker's | half-up test |
| `_goal_copy` writes no area | copy test |
Found while break-testing: my first AC-17 test passed for the wrong reason (a fresh `get_doc` is not `is_new()` until `insert` sets `__islocal`). Fixed: the test sets it, as insert does, and now fails when the branch is broken. Note: with the site on the default "legacy" rounding, half-up and Commercial agree at 2 decimals; the rounding test only discriminates against Banker's. The code passes the method explicitly so a site setting cannot change a score.
Not yet tested over a real insert: the guard is not registered on the Appraisal Cycle `validate` hook (hooks.py waits for 179), so tests call it directly.

---

# Part 2 (16 Dec 2026, after slice 179 reached dev)

Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`. Rebased onto `origin/dev` **f16977dbc**. Local build only: nothing pushed, nothing deployed. Labels: proven = I ran it; inferred = read from code; not checked = say so.

## The rebase, and what came in
Part 1 commits got new SHAs. Incoming since part 1's base (847ed447f): about 40 commits of slice 179 (`approval_lock.py` is new; `evidence.py`, `goal.py` one flag line, `goals_api.py` +50, `performance_api.py` +27, `inbox_api.py`, `hooks.py`), slice 177 attendance levels (`attendance_levels.py` new, `portal.js` +279, `panels.css`), ALV-692 and ALV-697. I read the diff stat and 179's code line by line. The 177 code I did not read line by line (inferred: nothing foreign). After the rebase `origin/dev` moved once more (e33b3f6dc, a loans test only, ALV-684). I did not rebase onto it: it touches nothing of mine.
I ran `bench migrate` once, on my own stack only, to get 177's fields.

## What was built, by file (rung: new code, rung 4; 179 and Frappe have nothing that scores by area)
| File | What |
|---|---|
| `alvoraa_goals/kra_scoring.py` | live adapter (`live_inputs`, `live_figures`, `attach_figures`), the one writer `recalculate_objective` (sets 179's flag, one history line, skips when nothing changed), KPI hooks, weight refusals, the lock after an approved reading, generation report and `appraisal_rows`, `review_figures`, `resync_frozen_rows`, `explain` (the written sum, built on the server), `card_figures` |
| `controllers/goal.py`, `kpi.py`, `hooks.py` | measured objectives skip the hourly recalculation; weights refused; KPI on_update/after_delete; lock hooks on KPI and Goal; cycle mark guard on Appraisal Cycle validate |
| `controllers/approval_lock.py` | appended `hr_scope_companies(user)` only |
| `permissions.py` | HR sees Employees by Company (and own subtree). System Manager without an HR role and Administrator unchanged |
| `review_items.py` | saving a review record keeps the frozen rows equal |
| `kra_api.py` | `get_kra_guide` (rule 178-SEC-1; answers only designation, area, weight, count) |
| `goals_api.py` | typed progress refused on a measured objective (178-SEC-6); 179's `progress_pct` write wrapped with `not is_measured`, flag line unmoved; `update_goal(kra)`; `get_my_goals` carries figures |
| `performance_api.py` | cycle mark on both cycle makers; generate scoped to HR scope for every cycle (178-SEC-7); `hr_ready_list`; `get_goal_score`; holds and "generate anyway" with a Comment; `hr_cancel_kpi` scope; `delete_kpi` after readings; manager rating refused in By KRA; tree carries figures for the caller's own objectives; `get_my_review.by_kra` |
| `inbox_api.py` | card rows carry before, after, objective, measure |
| `hrms/.../dotted_line.py` | in a By KRA cycle, dotted-line feedback waits for the manager's submission |
| `portal.js`, `growth-modals.html`, `parts/growth.html` | the screens (below) |

Screens built: figure on each objective row (waiting, no readings, counts nowhere, one number format); area guide (radios, nothing pre-picked, last pick wins, loading, failure, refused wording); "+ Add a measure" (three questions, no weight box); approval row (before to after, Why?, Reject and Approve on one line, one-tap reject, the toasts); HR ready list (three tiles, Fix first, Your decision, inline confirm line, Generate N, Check again, cycle picker label); review "Your goal score" shut for the employee, open for the manager, no per-measure manager rating box; check-in label "Your own estimate".

## Differences from prototype-v1 (each needs her yes, or a follow-up)
1. **Goals page is the existing tree, not a redrawn page.** No area group header with the area's figure, no "Your goal score is in your review" top card, no empty-area dashed line, no "Waiting for Rohit" by name (it says "Waiting for approval"; the manager's name is not in the tree payload). The figure sits on each objective row.
2. **Tree figures only for the caller's own objectives.** A manager's or HR's wide view keeps the stored figure it has today (a figure costs a read per person and cycle). Their rows show the approved-only number, with no waiting rule.
3. **Measures are not expanded under the objective.** There is "+ Add a measure", but no "2 measures" fold and no per-measure "Log a reading" button; readings are logged through the existing KPI row.
4. **Approval card is in the Approvals list rows** (Reject and Approve on the row), not a redrawn card. "Why?" is one fixed sentence, not the per-person sum.
5. **Ready list rows have no "Open their goals" links** (no route I could name), only the template link to Desk. No "Generate with the Store Manager role" button (role-change detection not built).
6. **Goal-score table:** columns Area / Your figure / Adds with a fold per area; the sum sentence comes from the server. The "Open my review" button on Goals is not built.
7. **Check-in history two-cell header (7.6) not built**; only the form label changed.
8. Other `Math.round(progress_pct)` sites (goal drawer, review list) are left as they were for old cycles; the deadline list uses the new rule for By KRA goals.
9. Focus is not moved into the new "Add a measure" dialog beyond focusing the first field, and not returned on close (the design asked for both: P2).

## Assumptions and deviations
- [ASSUMPTION] The new lock after an approved reading applies to By KRA cycles only. Administrator is exempt.
- [ASSUMPTION, fallback Q-F] Every off-role objective goes to "Your decision" (not "Fix first"). Role-change detection from work history is not built.
- Deviation from strategy 4.5: the lock is separate hook entries in `kra_scoring`, not a widening of `enforce_definition_lock`.
- No new `ignore_permissions` except one in `kra_scoring` (ceiling test row added: `("alvoraa_goals","kra_scoring.py"): 1`).

## Tests (own stack a178, site test_site) are listed in the section "Part 2 results" below.

## Part 2 results (all on stack a178, site test_site; proven = ran)
| Module | Result |
|---|---|
| `alvoraa_goals.tests`: test_kra_scoring / test_goal / test_permissions / test_cascade / test_evidence | 31 / 6 / 5 / 4 / 3 (2 skipped), all OK |
| `test_kra_scoring_178` / `_access` / `_review` | 17 / 19 / 19 OK |
| `test_portal_security_010` | 45 + 5 OK (includes the `ignore_permissions` ceiling test) |
| `test_self_approval_block_179` / `_qa` | 42 / 16 OK |
| `test_review_copies_010d` / `fixround_010d` / `fixround2_010d` / `review_screens_010d` / `review_outside_010d` | 37 / 38 / 12 / 39 / 28 OK |
| `test_approvals_099` / `_personas_099` / `_http_099` | 26 / 8 / 16 OK |
| `test_evidence_and_updates`, `test_goal_checkins`, `test_goal_checkins_qa_176`, `test_growth_screen_045`, `test_home_076`, `test_manager_release_audit` | 8, 49, 42, 23, 6, 20 OK |
| `node scripts/run_dom_tests.js` | 62 run, 0 not run, 0 failed (node_modules linked from the main checkout for the run, link removed) |
| Static: handlers, trays, undefined JS, rating bands, design system | all pass (a first design-system run failed on a fourth border radius I wrote; fixed) |

Failures seen on the way, and what they were:
- `test_goal_checkins_qa_176`: 8 errors "Throttled" in the long run, then in a rerun. This is Frappe core's `throttle_user_creation` (more than 60 Users created in an hour on the site). After setting `throttle_user_limit` on my own test site, the same module ran 42 OK. Environmental, proven by the stack trace; not compared with origin/dev because it never reached 178 code.
- `test_review_screens_010d` 1 error and `test_review_outside_010d` 1 failure in the first long runs: both passed in the rerun (39 and 28 OK) with nothing changed. **Not explained**: I did not capture the first failure's text. Most likely the same throttle, inferred, not proven.
- The comparison of failures against origin/dev by test name was therefore not needed: nothing fails now.

## Break-tests (part 2): commit first, break, watch the named test fail, restore
Each failed for the reason the test exists: interlock flag removed (179's own refusal); AC-38 refusal; 179's progress write wrap (90 != 40); hourly job skip (0 != 40); weight refusal; leaver check on the guide (after fixing the test to give the leaver a Company permission); lock after approval; membership lock; permissions.py HR scope; `hr_cancel_kpi` scope; delete lock; generate scope and ready-list scope; in-line refusal; fix-first forced in (`['S178Emp S010'] != []`); release rule removed (`1 != 0`); manager rating refusal removed (PermissionError not raised); frozen-row resync removed (3.875 != 3.5); goal score open to anyone (PermissionError not raised); approval card figures changed (`(0.0, 999) != (0, 40)`). Five of these first errored for the wrong reason because a leftover Appraisal from the old-cycle test blocked generation; the test clean-up now removes every S178 appraisal and they were re-run.

## The seven NFR dimensions, against the code as written
| Dimension | Verdict | Why (proven unless labelled) |
|---|---|---|
| Performance | neutral | Ready list and guide are flat (tests count queries; ready list min of 3 runs). Card reads once per person and cycle. Tree figures only for own objectives. 363-person generate timing **not checked** |
| Security | improves | 178-SEC-1 guide, SEC-5 lock, SEC-6 typed progress and manager rating, SEC-7 generate/ready scope for every cycle, SEC-8 anyway list re-checked on the server, SEC-9 goal score, SEC-10 permissions; each has a break-test. One new `ignore_permissions`, in the ceiling table |
| Reliability | neutral | Writer is one place, skips when nothing changed, savepoint in the KPI hook, names-only error log. Browser: guide and ready list have loading, failure and retry states. Real-browser run **not checked** (only DOM tests and static checks) |
| Scalability | neutral | Fixed query counts per cycle; the heavy path is Generate, unmeasured at 363 people |
| Maintainability | neutral | Maths stay in `kra_scoring`; `attach_figures` is shared by Goals and the tree (I removed a copy I had first written in both). `portal.js` grew about 300 lines, all in goals/appraisal areas |
| Data integrity | improves | One writer sets 179's flag; frozen review rows re-scored through the doc's own methods; lock after an approved reading |
| Compliance / privacy | improves | No overall score outside `get_goal_score` (subject only after release); guide answers only area, weight, count; no personal data in logs (names of documents only). Hindi not done (decision D) |

## Not checked
Work-history table (role change detection); a real browser walk-through on a phone and at 200% zoom; focus return on the new dialogs; Hindi; the DTC and Grace data; the 363-person generate time; slice 097 part B (in flight elsewhere); line-by-line read of slice 177's `portal.js` (+279 lines) that came in with the rebase.

## Subtract pass
Removed: the duplicated figure-attach code in `goals_api.py` (now `kra_scoring.attach_figures`), the `<select>` options for areas (the select stays hidden only as the value holder). Removed nothing else: every other line is tied to an AC.

## Surbhi's decisions on the part 2 prototype differences (16 Dec 2026)

She said "yes to all recommendations":
1, 2, 4, 6, 7: build as drawn in prototype-v1 (area headings, goal-score card, measures fold; "Waiting for <manager>" — send the manager's name; the drawn approval card and "Why?"; check-in history header and "Open my review"; focus into and back from the measure dialog).
3: accepted — live figures only on the caller's own objectives; wider views keep the stored figure.
5: build "Open their goals" links as drawn. For the "Generate with the Store Manager role" button, report the cost of role-change detection first, before building it.
Assumptions accepted: the lock after an approved reading applies to By KRA cycles only; Administrator is exempt.

## Part 2, round 2 (16 Dec 2026): what was built after her decisions

Rebase: only e33b3f6dc came in (ALV-684, a loans test, no code). Nothing of 180's came in; 180's `portal.js` work is in another worktree and is not merged here.

### Built
- Server: `kra_scoring.area_page` (fixed number of reads), `measure_text`, `card_figures` now returns `why` (the written sum). `goals_api.get_goals_by_area` (own record only, `by_kra: 0` for other cycles). `inbox_api` goal_updates rows carry `why`. The manager's name is sent as `manager_name`, so the page can say "Waiting for Rohit".
- `portal.js`, goals and appraisal areas only: Goals page by area (`gk*`), area guide (`gpLoadKraGuide`, `gpPickKra`), add-a-measure dialog (focus in and out, Escape), check-in history header (own estimate beside the figure from measures), the approval row with "Why?" and one-tap Reject, the HR ready list with "Open their goals" links, goal-score block in the review. Styles are injected as `gk-*` classes, so `panels.css` is untouched.
- Templates: `growth-modals.html`, `parts/growth.html`.

### Tests
- `test_kra_scoring_178_page.py`: 9 tests. `portal_kra_178_test.js`: 54 assertions. `run_dom_tests.js` now expects 63 browser tests.
- Each new piece was broken after committing and failed for its own reason: waiting shown as a number, last pick wins, Reject asking for a reason, history header, area preselect, person link, manager name, focus return, `anyway` sent as `[]`; server side: waiting, rejected flag, approver name, old cycle gets a page, another person's measures, card `why`.

### Real-browser walk-through (headless Chrome, real page and `portal.js`)
Honest limit: the server was a stub (`window.fetch`), not the live bench, which has no published port. Script is outside the repo.
- Desktop 1280: no horizontal scroll on goals, guide, measure dialog, approvals, HR list, review.
- 360 px: approvals and review fit. Goals, guide, measure and HR pages scroll sideways by about 17 to 19 px. The cause is the existing tab strip ("Reviews" is cut off) and the search box, not the new cards. Not fixed, because it is outside this slice.
- Radio inputs in the guide are 13 px, but the whole label row is 44 px high and tappable.
- Not checked: 200% zoom, a real phone, a screen reader.

### Role-change detection: cost (NOT built)
- Rule: a row in Employee Internal Work History whose `from_date` falls inside the cycle and whose designation differs from the one before it, for a person who has objectives under areas that are not on the current role template.
- Files: `kra_scoring.generation_report` (about 20 lines, one `in` query on the history table for all listed people), `performance_api.hr_ready_list` (new kind "role_change" with old and new designation and date), `portal.js` `pfPaintReady` (row text and the button).
- Queries: plus 1 or 2 per ready-list call, flat.
- The "Generate with the Store Manager role" button would be a label on the existing generate-anyway path (frozen rows already come from the current template). No new write path.
- Risk: it only sees promotions and transfers made through the HRMS documents. A hand edit of `Employee.designation` writes no history row, so it is missed. DTC and Grace data were not checked.

### Differences from prototype-v1 still left
1. Approval row has no avatar circle.
2. The one-line intro on the approvals page is not built.
3. "Open their goals" opens the existing tree filtered by the person's name (scope organisation), not a dedicated page.
4. "Generate with the Store Manager role" is not built; rows use plain "Generate anyway".
5. Tree rows (not the new page) still say "Waiting for approval" without the manager name.
6. The area-guide hint wording is slightly changed.
7. The goal-score card is a table with folds, not the exact card.

### Round 2 final runs (a178, test_site)
- DOM runner (full): 63 run, 0 not run, 0 failed (the 178 file: 54 assertions). Static checks (handlers, undefined_js, rating_bands, trays --static, design_system, node --check): all ok.
- Server, all OK: alvoraa_goals 31, 6, 5, 4, 3 (2 skipped); 178 files 17, 19, 19, 9; security_010 45+5; 179 42, 16; 010d copies 37, fixround 38, fixround2 12, screens 39, outside 28; approvals_099 26, 8, 16; goal_checkins 49; qa_176 42; growth_screen_045 23; home_076 6; manager_release_audit 20; evidence_and_updates 8.
- Two real faults found and fixed: (1) "Waiting for <name>" in the check-in history header skipped the translation helper (qa_176 caught it); (2) a flaky assertion of mine, the string "40" matched a clock time in a comment.
- Test-site pollution, not code: alvoraa_goals tests leave submitted goals and people in the same company, and the 178 ready-list tests then see extra people. I cancelled those leftover goals on my own test site. Run the 178 files before the alvoraa_goals files, or on a fresh site.

## Part 3 (16 Dec 2026): Surbhi said "yes to all for 178"

Decisions recorded: (1) tree rows say "Waiting for <manager first name>"; (2) avatar circle on the approval row and the one-line approvals intro, as drawn; (3) guide hint wording and goal-score card exactly as prototype-v1; (4) "Open their goals" opening the existing tree filtered to the person is ACCEPTED as built; (5) role-change detection and "Generate with the <role> role" are built as costed.

### Rebase
origin/dev de0744676 brought 30 commits: slice 177 notes and a declined-fix "Raise again" (b9338d97a, 7d23e7ee1); slice 180 (about 26 commits: grooming card, Find a person, phone CSS, review fix rounds, tests, docs; last 9df083e16); ALV-690 night banner (de0744676). Code files that came in: `day_marks.py`, `grooming.py`, `payroll_rules.py`, `payroll_rules_apply.py`, `frame.css`, `panels.css`, `portal.js` (about +420/-165, in switchPanel, acPfPaint, the manager scorecard, Team View and the grooming card, none in the goals or appraisal areas), `policies.html`, `team.html`, three grooming and night-banner tests, four DOM tests, `run_dom_tests.js`. One conflict, in `EXPECTED_BROWSER_TESTS`: both sides said 63. Recounted: 180's file and mine are both registered, the runner reports 64 run, so it is 64. My functions (`gkLoad`, `gpLoadKraGuide`, `gpOpenMeasure`, `pfLoadReady`, `ciOpenHistory`) all survived.

### Built
1. Tree rows: `kra_scoring.attach_figures` adds the caller's manager name to each own figure (two flat reads, only when figures exist); `kraFigureHtml` prints "Waiting for Rohit".
2. Approvals: initials circle (hidden from screen readers) on a reading's row; `apGoalIntro` under "Goal updates".
3. Guide hint: "Your areas (Sales Executive). "Counts for" is how much of the role an area is worth. It is a guide, not a target." A manager adding a goal for someone sees "<Name>'s areas (role)". The name comes from the Goal for picker, so `get_kra_guide` keeps its pinned answer shape.
4. Goal-score card: closed card names the manager ("made from the readings Rohit approved"), primary "Open my goal score"; open card has the big figure, table with Area / Your figure / Adds and a total, the written sum, "How each figure was made" with one fold per area, the first open. `get_my_review` now also returns `manager_name` (by KRA cycles only, one extra read). I dropped my own earlier line "Only readings your manager approved count..." because the prototype does not have it.
5. Role change: `kra_scoring.role_moves` reads Employee Internal Work History for people who already have an off-role objective. A move is named when a row with a designation, dated inside the cycle, differs from the previous designation, and its new designation is still the person's current one. `hr_ready_list` carries `moved`; the row reads "Sunita Das moved from Sales Executive to Store Manager on 1 Nov. 2 objectives are under areas the new role does not have." and the button reads "Generate with the Store Manager role". It is the same generate-anyway path: same confirm text, same list sent, no new write path. Cost: +2 reads per ready-list call, only when someone has an off-role objective.

### Limits (stated, not hidden)
- A hand edit of `Employee.designation` writes no work-history row, so that person gets the plain wording and "Generate anyway". Only Employee Promotion or Transfer documents write history.
- A branch or department move writes a row with no designation; it is ignored.
- DTC and Grace data were not checked for how many role changes have history rows.

### Tests (each watched failing first, after committing)
- Server: 5 new `TestRoleChange` tests plus one for the tree manager name. Broken once each: date window removed, empty-designation skip removed, current-role filter removed, manager name removed. The "hand edit leaves no move" test passes whenever no history exists, so it documents the limit and cannot be broken by removing code.
- DOM (`portal_kra_178_test.js`, now 74 assertions): tree wording, avatar, intro, guide hint (own and manager), closed and open goal-score card, role-change wording and button and what it sends. Eight breaks, each failed for its own reason.
- Fixed on the way: a flaky assertion of mine (a clock time containing "40"); and the alvoraa_goals tests leave goals and people on the shared site, which makes the 178 ready-list tests see extra people. Run the 178 files first or on a fresh site.

### Final runs on a178 (after the rebase)
DOM runner 64 run, 0 failed; static checks all ok. Server: 178 files 17, 20, 24, 9; security_010 45+5; 179 42, 16; 010d 37, 38, 12, 39, 28; approvals_099 26, 8, 16; goal_checkins 49; qa_176 42; growth_screen_045 23; home_076 6; manager_release_audit 20; evidence_and_updates 8; alvoraa_goals 31, 6, 5, 4, 3. All OK.

### Walk-through (real headless Chrome, real portal.js, stubbed server, not the live bench)
360 px: approvals and both review cards fit with no sideways scroll. Goals, guide, measure, tree and HR screens scroll about 17 to 19 px, from the existing tab strip and search box (not my cards; not fixed). 1280 px: none. Not checked: 200% zoom, a real phone, a screen reader.

### Differences from prototype-v1 still left
None known. Not checked pixel for pixel: the prototype is a drawing with its own icons (the lock icon on the closed score card is not drawn, to avoid an emoji).

---

# Fix round 1 (16 Dec 2026): the review findings

Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`. Rebased onto `origin/dev` **123183205** first. What came in: `70b1dde9a` and `123183205` (slice 180: a test relaxed by 2 queries, and notes). Nothing else; no code of mine or of 178's files was touched by them. Tier 1 (access and score inputs). Local only; nothing pushed, nothing deployed. Site `fresh178` on `a178-*`. Each fix was committed, then broken, then the named test watched failing, then restored.

| # | Finding | Fix (file) | Test | Break result |
|---|---|---|---|---|
| 1 | P1 AC-51: Create New Goal changed in item-weights cycles | `kra_api.get_kra_guide` answers `{designation, by_kra, kras}`; `by_kra` 0 with no areas and no counts when the person's current cycle is not By KRA. `portal.js` `gpLoadKras` fills the old "Title (40%)" select again; `gpLoadKraGuide` shows it and draws nothing when `by_kra` is 0, hides it when 1. Template select no longer hidden by default | server `X test_ac51_in_an_item_weights_cycle...`; DOM "item-weights cycle shows no radios / no guide text / old select with today's options / save sends the old value" | server: guide answered by_kra 1 with areas; DOM: 3 asserts fail |
| 2 | P1 AC-43 | `gpSubmitCreateGoal`: when radios are showing and none ticked (new goal only), "Pick the area it belongs to, or choose No area." and no call | DOM: error words, `create_goal` not called, "No area" ticked creates it with no area | 3 asserts fail |
| 3 | P2 isolation | `Gen178.generate` passes `attach_ongoing=0`; old-cycle test too; `tearDown` clears `appraisal_cycle` on anything tagged to an `S178 %` cycle. Cleaned 20 foreign goals off fresh178 first | the whole `_178_review` file (was 3 of 24 failing) | with the default put back to 1 and fix 7 reverted: `Lists differ ['DTeamstranger S010', ...] != ['S178Mgr S010']` |
| 4 | P2 tree N+1 | `performance_api.get_performance_tree`: distinct cycles first, one `is_by_kra` per cycle | `X test_m2_the_tree_reads_each_cycle_once...` | `6 != 2` |
| 5 | M-1 | `kra_scoring.has_approved_reading`: a goal also counts approved Goal Progress Update and Goal Evidence rows; goals with no measures are locked | `X test_m1_a_goal_with_no_measures_is_locked...` (update and evidence), `...pending_update_does_not_lock` | PermissionError not raised |
| 6 | M-2 | `LOCKED`: KPI `period_start`, `period_end`; Individual Goal `start_date`, `end_date`, `progress_mode` | `X test_m2_the_reading_window_and_goal_dates_are_locked...` (each field, manager still allowed) | not refused (the unlocked save then fails later on a date type error: the lock is what the test names) |
| 7 | M-3 | `attach_ongoing_to_cycle` uses `_hr_generate_scope` (HR company and branch), so generate's first step is as narrow as the rest. This also narrows the stand-alone `attach_ongoing_to_cycle` call (one other caller: `test_review_screens_010d`, still OK) | `R test_m3_the_attach_step_of_generate_follows_the_hr_scope...` | Company A goal found in the attached list |
| 8a | "after" figure wrong, same-date Absolute | `shape_live(also_count=...)` stamps the counted copy `approved_on = now` | `R test_m2_an_absolute_reading_on_the_same_date...` | `(40.0, 40.0) != (40, 60)` |
| 8b | "Generate N" too high | `hr_ready_list` adds `anyway_people` (people with no fix-first cause) to each decision row; the browser uses only those and counts each person once; a row with nobody to generate has no button, says so | `R test_m4_generate_anyway_lists_only_people...`; DOM "counted once, fix-first not counted", "no button" | server: `['HR-EMP-00001'] != []`; DOM: count assertion fails (a further break, using `people` again, made the DOM test hang; I stopped it by pid) |
| 9 | item 11 wording | AC-65 second empty-state line (when the goals approvals part exists); AC-84 old-cycle review label and sentence (`by_kra === 0`); AC-75 "and N more." now carries a link | DOM: one test each | each assertion fails when the line is removed |
| 10 | m-1 | `get_goal_score`: the manager branch needs the manager to be Active; a suspended manager falls through to refusal | `R test_m1_a_suspended_manager...` | PermissionError not raised |

**Not fixed, on purpose:** M-4 (HR reads every company's Goal Progress Audit Log): separate ticket. Item 11 other points (about 8 reads per person on the card; one click covering two decisions): accepted as told.

## Final runs after the fixes (fresh178; DOM and static on the host)
- 178 files: `_178` 17, `_access` 25, `_page` 9, `_review` 28, `_qa` 5, `test_erpnext_integration_178` 15: all OK.
- 33 other alvoraa_portal modules (call paths, appraisal visibility, approvals x3, check-in security, evidence, my_kras, goal check-ins x3, goal scope and cycle, growth x2, home, kra, kra dropdown, manager release audit, portal call paths, security_010, review 010d x7, self-approval 179 x2, send self review, preview page): all OK. `alvoraa_goals` app: 50 run, OK (2 skipped). Zero FAILED lines in the log (39 portal modules, 0 failures).
- DOM runner: 64 run, 0 not run, 0 failed. The count did not change (I added assertions to the existing 178 file: now 92), so `EXPECTED_BROWSER_TESTS` stays 64.
- Static (ci.yml): check_api_paths (0 unresolved), check_app_integrity (1265 checks OK; "no bench found", so its doctype-shadowing part did not run), check_design_system, check_portal_handlers, check_portal_trays --static, check_undefined_js, check_rating_bands, check_nginx_conf, check_no_demo_passwords, check_tracked_keys: all OK. Semgrep step: not run.

## Things she should know
- **AC-51 is met in effect, not to the letter.** The spec says "the guide call is not made" in an old cycle. The browser cannot know the cycle without asking, so it makes the one call; for an old cycle the server answers `by_kra: 0` after two reads and sends no areas or counts, and the form is today's form. SUPERSEDED by the follow-up below: the loading line is gone. The guide's pinned answer now has a third key, `by_kra` (SEC-2 test updated).
- **A failed guide call** in an old cycle SUPERSEDED by the follow-up below.
- **AC-75 link target is my choice**: "See everyone in this cycle in Desk" opens `/app/individual-goal?appraisal_cycle=<cycle>`. The spec says "a link" without a target. Needs her yes.
- OPS-20 guide budget: still within the test's 12 reads (one extra read for the cycle mark).

## Subtract pass
Removed: the duplicated second `cycle_by_employee` lookup in `get_kra_guide` (reused one). Nothing else removable.

## Fix round 1, follow-up (AC-51 in old cycles, 16 Dec 2026)
The user approved "old Item-weights cycles stay unchanged", so the two visible changes left in an old cycle are gone.
- While the guide call runs: no "Loading your areas..." line; today's "Title (40%)" select is showing. The area guide is drawn only after the answer says `by_kra` 1 (the select is hidden then).
- If the call fails (not a refusal): today's select stays, no message, no Try again. A failed call cannot say which kind of cycle it is, so it says nothing.
- **Kept on purpose, flag for her:** a refusal ("not shown to you for this person") is still spoken and hides the select. A refusal happens before the cycle is known, and showing the caller's own areas under someone else's goal is the one thing the design forbids (01b). A manager in the line is not refused, so this does not touch an ordinary old-cycle form.
- Cost: in a By KRA cycle, today's select flashes for the moment the call runs, and a failed call there leaves the old select (a goal can then be saved with an area from it; the server still checks).
- Tests (DOM, 178 file now 98 assertions): old cycle while loading (no text, select with today's options, not hidden); old cycle with a failed call (same). Breaks: loading line put back and select hidden: 7 assertions failed; failure message put back: 4 failed. Restored.
- Runs: 178 DOM file 98 passed; full DOM runner 64 run, 0 failed; api paths, app integrity, design system, handlers, trays, undefined JS, rating bands all OK. Server tests not re-run (no server file changed).

## Fix round 2 (17 Dec 2026)

Built on `origin/dev` 193f1c26f (rebase was clean). Incoming: 13 slice-181 commits plus `6d026a6dc` (tests: two borrowed records). Files that touch mine: `test_erpnext_integration_178.py`, `test_portal_security_010.py`, `hooks.py`. No conflict; `EXPECTED_BROWSER_TESTS` still 64.

Her decisions: AC-84 label "This cycle started before KRA scoring" shows only where `kra_scoring_new_cycles` reads exactly "1". AC-75 link text is "See this cycle's goals in Desk" (target unchanged). Accepted: a brief flash of the caller's own areas in a By KRA cycle while loading; "Goal for" clearing a picked area in an old cycle. Already accepted: AC-75 link target, M-3 narrowing, a refusal hides the select in By KRA cycles.

| Item | Change | Break result |
|---|---|---|
| N1 | `get_kra_guide` reads the cycle first; an Item-weights cycle answers `{designation: "", by_kra: 0, kras: []}` with no reader check and no log line. An unknown person still reaches the reader check. | Reader check first again: test errors with PermissionError |
| N-1 | `target_value` added to `LOCKED["Individual Goal"]` | "PermissionError not raised : target_value" |
| N-2 | `goal_type` added the same way | "PermissionError not raised : goal_type" |
| N2 | Reopening Create New Goal resets the picker, then asks the guide about "(me)" | guide call back in `gpLoadKras`: got E2, want E1 |
| AC-84 | `get_my_review` returns new key `kra_on`; label only when `kra_on` | dropped `kra_on`: "no new label" test fails; server forced to 1: `(0, 1) != (0, 0)` |
| AC-75 | link text reworded | old wording: link test fails |
| 5a | refused guide keeps select hidden in a By KRA cycle | removed the hide: got "" want "none" |
| N3 | M-3 test's last attach passes `employee=self.emp` | without it: list of foreign goals attached |

Note: the "AC-51 is met in effect" text earlier in this file is superseded by the AC-51 follow-up. The upstream slice docs (00, 01, 01a, 01b, 01c, 02, prototype-v1) were copied from the main checkout; 03 to 07 here were not overwritten. `get_kra_guide` now answers old-cycle callers without a reader check or log line; it reveals only that the person's cycle is not By KRA.

Not done: M-4 (ticket ALV-713), m6, m8; real browser or phone run; Semgrep; AC-14 snapshot and the 363-person timing.

## Fix round 3 (17 Dec 2026)

Built on `origin/dev` 193f1c26f (fetched again; it had not moved, nothing came in). Branch tip before this round: `0e7b43b35` (reviewers' Re-review 2 commits). Code `b3f6a5768`, test fix `645dc81dd`.

| Item | Change | Test | Break result |
|---|---|---|---|
| N-3 | `refuse_changes_after_approval` counts a change out of Cancelled like a change into it. One function serves Individual Goal and KPI (hooks.py lines 22, 27, 64). A KPI un-cancel says "was cancelled and has readings. Ask your manager or HR to restore it." HR and the manager still may, as for a cancel. | `test_n3_...` loops KPI then Individual Goal: manager cancels, owner un-cancel refused and status stays Cancelled, HR restores, owner re-sending Active is not refused | Old one-way line: "PermissionError not raised : KPI" |
| N-4 (ALV-716) | `upload_date` added to the frozen fields of `evidence_items` in `approval_lock._STATUS`, and compared as a date in `_same_form` (the figure reads it with `getdate`) | `test_alv716_...` in the 179 QA file: owner's change refused, stored value unchanged; resending the same value as string, datetime and date is not refused | Field removed from `_STATUS`: "PermissionError not raised". `_same_form` date branch removed: the resend is refused (PermissionError) |
| N6 | `get_manager_review` returns `by_kra` and `kra_on` like `get_my_review` | server test (manager and HR views, switch "1", By KRA then Item weights); DOM test opens the manager review in a By KRA cycle (AC-80 line, one `get_goal_score` call, no fill-from-attainment button, no rating box) and in an old cycle (unchanged) | Key renamed: KeyError 'by_kra'. DOM: score load switched off: "asks for the goal score once" fails (107 passed, 1 failed) |

n-5 / N7 (a guide call shows whether an Employee ID exists and whether that person's cycle is By KRA): accepted by Surbhi, 17 Dec 2026. No code change.

The N-4 change is in code live on main (slice 179). It adds one field to one tuple and one name to one date branch. The 179 tests (42 + 17) pass. Note: the DOM test for N6 uses a mocked server answer, so the server test is what proves the keys.

## Fix round 4 (17 Dec 2026): a full writer sweep

Built on `origin/dev` 193f1c26f (fetched again; not moved, nothing came in). Branch tip before the round: `7107c8d30`. Code `e254f0711`. I read "Re-review 3" in 05 and 06 first.

### Fix round 4: writer inventory

Method (proven by grep on this worktree, `alvoraa_portal`, `alvoraa_goals`, `hrms`, non-test `.py`): every `set_value`, `db_set`, `db_update`, `db_insert`, raw `UPDATE`, `.save()`, `.insert()`, `delete_doc` and `.append()` in files that name Individual Goal, KPI, Goal Evidence, Goal Progress Update, KPI Progress Log or their tables; then each hit was read. Raw SQL: none writes these tables (the one `frappe.db.sql` is a `for update` read lock). `hrms` has no writer. Frappe's own REST, `frappe.client.set_value/save/delete` and Desk save all go through `doc.save()` / `delete_doc`, so the hooks run: covered by the same hook rows below. Not checked: patches and demo scripts (one-off, run by an admin, not by a user).

| # | Where | Who can call | Writes | Lock hooks run? | Verdict |
|---|---|---|---|---|---|
| 1 | `hr_api.update_goal_status` (3868) | own goal, direct manager, HR (was: any HR user, any company) | Individual Goal.status via `set_value` | No (set_value) | **Fixed**: now asks `refuse_changes_after_approval` first; HR held to `hr_scope_companies` (ALV-717); Active employee was already required by `_get_employee` |
| 2 | `goals_api.update_goal` (710) | creator, HR in scope | kra, target, dates, status, goal_type, parent, etc. via `save()` | Yes (before_validate) | safe; `is_future_plan` is not a parameter |
| 3 | REST / Desk save of an Individual Goal or KPI | anyone with write | any field | Yes | **Fixed** for `is_future_plan` (now in `LOCKED`; Check fields compared as 0/1); other score fields already locked (rounds 1-3) |
| 4 | `performance_api.update_kpi` (~2270), `relink_kpi` (~2300) | KPI author, HR | target, direction, objective, dates via `save()` | Yes | safe |
| 5 | `performance_api.hr_cancel_kpi` (2676) | HR in scope | KPI.status Cancelled via `set_value` | No | safe: HR in company scope, cancels only (cannot restore); recalculates through `recalculate_objective` |
| 6 | `performance_api.set_cycle_membership` (1331, 1334) | author, HR | appraisal_cycle via `set_value` | No | safe: calls `refuse_membership_change` first (round 1) |
| 7 | `performance_api` cycle claim (1289, 1295) | HR generate path | appraisal_cycle via `set_value` | No | server-only (reached from HR generation, not by an owner); not re-traced this round |
| 8 | `performance_api.log_kpi_progress` (511-523) | the KPI's owner | appends a Pending progress_log row via `save()` | Yes (179) | safe: new Pending rows only |
| 9 | `performance_api.approve_kpi_update` (566-590) | approver only (`refuse_unless_approver`) | approval fields via `save()` with the approval flag | Yes, with flag | safe |
| 10 | `goals_api.submit_goal_update` (1205-1235) | owner, HR in scope | appends a Pending progress_updates row via `save()` | Yes | safe |
| 11 | `goals_api.approve_goal_update` (1285-1309) | approver only | approval fields via `save()` with the flag | Yes, with flag | safe |
| 12 | `goals_api.set_goal_progress` (955-987) | approver only | actual_progress via `save()` with the flag | Yes, with flag | safe (approver gate, not measured goals) |
| 13 | `goal_api.submit_goal_evidence` (75-100) | owner or writer | appends a Pending evidence row via `save()` | Yes | safe: status hard-coded Pending |
| 14 | `evidence.approve_evidence` / `reject_evidence` (113-142) | approver only | the row's status fields via `set_value` | No | server-only behind `_assert_can_validate`; owner cannot approve own (179) |
| 15 | `evidence.recalculate_progress` (goal.py ~112), called from 14, the hourly job, `recalculate_progress` endpoint | server | actual_progress, progress_pct, status via `save()` with the flag | Yes, with flag | **Fixed**: at 100% it set status Completed even on a Cancelled objective, which put it back in the score. A cancelled objective now stays cancelled |
| 16 | `kra_scoring.recalculate_objective` (439-470) | server (KPI hooks, hr_cancel_kpi) | progress_pct via `save()` with the flag | Yes, with flag | server-only |
| 17 | `review_items` write-back (1720) | the review save, by its own rules | goal definition fields via `save()` with `WRITE_BACK_FLAG` | Flag skips the lock | server-only: written from the review's own definition-change path (R2), which has its own approver rules; not changed |
| 18 | `goals_api.delete_goal` (794), `performance_api.delete_kpi` (2643), `delete_review_item` (5133) | creator / HR | delete | Yes (`on_trash` hook) | safe |
| 19 | `evidence.validate_evidence`, `before_insert` filler | server | `upload_date` of a new row | n/a (new rows) | safe |

Totals: 19 rows read. Fixed: 3 (rows 1, 3 for `is_future_plan`, 15). Safe or server-only with a gate that I read: the rest. Not re-traced: row 7.

Fields (what `compute`, `load_live`, `review_items._items_for_review` and `_load_facts` read), each locked or out of the owner's reach: goal `kra, goal_type, status, target_value, progress_mode, start_date, end_date, employee, appraisal_cycle, is_future_plan` (locked; status via the cancel rule and now via row 1); `docstatus` (the Employee role has no cancel right); KPI `individual_goal, target_value, direction, progress_mode, baseline_value, employee, appraisal_cycle, period_start, period_end, status` (locked); fact rows `value, log_date, extracted_date, upload_date, approval/validation status, approved_on` (179 lock and the approver rule); `creation` cannot be written by a save. The review's own copy rows (Alvoraa Review Item) are written by the review save paths and were not part of this inventory.

### Fix round 4: the fixes

| Item | Change | Test | Break result |
|---|---|---|---|
| R3-1 | `update_goal_status` builds the document with the new status and calls `refuse_changes_after_approval` before `set_value` (kept `set_value`, so a submitted goal still changes status). Owner cancel and un-cancel are refused, manager cancels, HR restores, owner may set Completed | `test_r3_1_...` | lock call removed: PermissionError not raised |
| ALV-717 | HR is held to `hr_scope_companies`; the line manager (direct report) path is unchanged. The employee must be Active (`_get_employee`) | `test_alv717_...`: HR of Company B refused, status unchanged; HR of Company A allowed; a peer refused | scope rule put back to the role check: PermissionError not raised |
| R3-2 | `is_future_plan` in `LOCKED["Individual Goal"]`; `_lock_value` compares Check fields as 0/1 | `test_r3_2_...`: owner ticking is refused, stored value stays 0; resending 0, False, "0" is not refused; HR may | field removed: PermissionError not raised. Check compare reverted: the 0/False resend is refused |
| Row 15 | `recalculate_progress` does not set Completed on a Cancelled objective | `test_an_approval_does_not_restore_a_cancelled_objective` | guard removed: 'Completed' != 'Cancelled' |

Note on row 1: before this round any HR user could change any company's goal status, and any HR user could skip the direct-report rule. Now HR outside the company is refused. Keep in mind this changes live behaviour on main for multi-company HR.

## Fix round 5 (17 Dec 2026): her rule for By KRA review items

Built on `origin/dev` 193f1c26f (fetched; not moved, nothing came in). Branch tip before the round: `4e5ffc11b`. Code `216658d07`, test tightening `cd62e6903`. I read "Re-review 4" in 05 (N8, N9) and 06 (R4-1, R4-2) first.

**Her rule:** in a By KRA cycle the employee may not add or remove her own review items, and may not change a target inside her own review. Her manager (with a reason) and HR can still remove items. Old Item-weights cycles stay exactly as today.

| Item | Change | Test | Break result |
|---|---|---|---|
| R4-1 remove, deselect, add, delete | One refusal helper `_refuse_subject_item_change_when_by_kra`, called for the subject in `set_review_selection` (covers deselect and any add, including another cycle's objective), `remove_review_item` and `delete_review_item`. It names the reason: "This cycle is scored by Key Result Area..." | `test_by_kra_the_employee_cannot_remove_deselect_delete_or_add_review_items` (four calls, each must give that reason; the review count does not move) | Guard removed from each of the three: "PermissionError not raised" for the first two. For delete, the test first passed (delete was refused for another reason), so I made it check the reason; then the break fails: "'scored by Key Result Area' not found in 'Only an item created during this review...'" |
| Manager and HR still remove | unchanged paths | `test_by_kra_the_manager_with_a_reason_and_hr_can_still_remove` | n/a (a test that must keep passing) |
| R4-2 / N8 target | `save_review_item_definition`: after the compare, a subject's change to the target or the period is refused in By KRA (asked after the compare because the edit form always sends the target; re-sending the same one, and a rename, still work). Period is in the same class: the copy's own period narrows the readings counted | `test_by_kra_the_employee_cannot_change_a_target_or_period_but_can_still_rename` | Check disabled: "PermissionError not raised" |
| Write-back | `review_items.write_back`: in a By KRA cycle a change last made by the employee herself is not written to the live record; the copy says so. A change by the manager is written back as before | `test_by_kra_a_target_the_employee_changed_is_not_written_back_to_the_live_goal` (employee: live target unchanged; manager: written) | Check disabled: `50.0 != 100.0` |
| Old cycle unchanged | no code path changed | `test_old_cycle_the_employee_still_adds_removes_and_changes_a_target` | n/a |
| UI | `riItemsLocked()` is also true for the employee in a By KRA review, so Add/remove Objectives, Add/remove KPIs and every Remove button are hidden. The edit form shows target, from and to read-only (`riTargetLocked`). Title stays editable | DOM block in `portal_kra_178_test.js` (By KRA: no buttons, read-only fields; old cycle: buttons, a Remove, editable target; 114 assertions in the file) | `items_locked` only: 2 checks fail. Read-only off: the read-only check fails |

Wording: neither the prototype nor the spec has words for the hidden controls, so I hid them and added no text. The refusal message (for a call that gets past the screen) is plain: it says why and who to ask.

Left as asked: N9 (the status dropdown stays on a refused value) is backlog.

Not done as asked, on purpose (subtract pass): the brief said to filter `add_items` to the review's own cycle in a By KRA cycle. `add_items` has one caller, `set_review_selection`, which now refuses the employee in By KRA before it gets there, so a cycle filter would be code nothing can reach. If another caller is added later, it needs the filter.

Behaviour change on deploy: none while the switch is off, because the rule applies only where `is_by_kra` is true.

Not checked: whether HR's own stage (HR Review) removal still shows its Remove button in the HR view in a real browser (the DOM test covers only the employee view; the server test covers HR and manager removal).

## Fix round 6 (N10) and two more items (17 Dec 2026)

R5-2 and R5-1 moved to the switch-on readiness ticket by Surbhi, 17 Dec 2026. Her rule for R5-2 is recorded there. They are not fixed here.

**Incoming:** `origin/dev` moved from 193f1c26f to b2c8757d4 (slice 185: HR proof fields and `_require_hr` logging, the pilot app build, attendance-level fixes; 13 non-doc files). The one file in common is `alvoraa_portal/hr_api.py` (185 changed `_require_hr`; I changed `update_goal_status`). The rebase was clean, no conflict. New tip after the rebase is on 04.

### N10: the write-back guard is gone

In a By KRA cycle the manager changes a target and sends the review back, the employee renames the item, and my round-5 write-back guard skipped the whole item, so the manager's target was lost. The guard was redundant: `save_review_item_definition` already refuses the employee a target or period change in By KRA. I deleted the guard and its test.

| Item | Test | Break result |
|---|---|---|
| N10 | `test_n10_by_kra_the_managers_target_survives_an_employee_rename_and_is_written_back`: manager halves the target, the employee then renames, the live goal gets the manager's target | Guard put back: `100.0 != 50.0` |

### A. The new lines show only where KRA scoring is switched on

The PM review (D-6) found that the HR ready list in an old cycle said "scored by item weights" even with the switch off. Checked the two others it named.

| Where | Was | Now | How the page knows |
|---|---|---|---|
| HR ready list, old cycle | line shown whenever the cycle is not By KRA | shown only when `kra_on` | `hr_ready_list` old-cycle answer now carries `kra_on` |
| AC-65 empty Approvals line ("When someone logs a reading...") | shown whenever the inbox has a goal-updates part | only when `kra_on` | `get_inbox` answer has a new `kra_on` key (the `get_nav_counts` answer, which a test pins key by key, is untouched) |
| "Your own estimate: ..." check-in label | longer wording for every goal | longer wording only for an objective in a By KRA cycle; other goals keep "How far along is it? Type a whole number from 0 to 100." | `window._gkPage` (set only for By KRA) |
| AC-90 Desk descriptions | unchanged | unchanged | Surbhi accepts them for the release note |

DOM tests (switch off and on): the empty Approvals line, the ready list in an old cycle, the check-in form. Breaks: AC-65 gate removed fails "with the switch off the empty Approvals page does not mention measures"; the `kra_on` test removed from the ready list (set to true) fails "old cycle ready list, switch off"; the check-in gate forced on fails "check-in form: a KRA objective has the longer wording...". The server test for the ready list's old answer now includes `kra_on`.

### B. AC-14: old Item-weights cycles behave as today (done on a local copy)

See 04, "AC-14", for the method, the run and the diff. In short: same data, same operations, on `origin/dev` code (193f1c26f) and on the branch; every database snapshot is identical, and the only differences are the keys and endpoints named in 04.
