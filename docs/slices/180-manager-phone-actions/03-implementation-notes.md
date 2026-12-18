# 180 - Implementation notes (`/slice-build` step 4 to 6, local build only)

Built in worktree `/Users/mac/hr-app/.claude/worktrees/180-manager-phone-actions`, branch `slice/180-manager-phone-actions`, started from `origin/dev` **f16977dbc**.
Nothing came in from `origin/dev` while I worked (fetched before the build, before the last commit, and at the end: still f16977dbc). So no merge, no conflict, nothing of anyone else's to protect.
Nothing pushed, nothing deployed, nothing touched on dev or production. Rung on the cost ladder: new code, small (no new endpoint, DocType, field, patch, hook, setting, cache, job, flag or shim).
Labels below: **proven** (I ran it and read the result), **inferred**, **not checked**.

## 1. What was built, commit by commit

| # | Commit | What | Files |
|---|---|---|---|
| 0 | 23648b2ed | The slice documents and prototypes (D4) | `docs/slices/180-manager-phone-actions/` |
| 1 | 0e074e4bb | `today()` sends each not-clocked-in person as `{employee, employee_name}`. One line. The one old reader (old Whole-team list) and `test_grooming_066.py` updated in the same commit. New `test_grooming_card_180.py` | `grooming.py:1254`, `test_grooming_066.py`, `test_grooming_card_180.py` |
| 2 | c818f74b7 | The card: placeholder after the stats row (D1), two calls started with the scorecard, id-only match, late-reply guard, escaping, the 16 states and three grey lines, reuse of the existing sheet, `gmReview(g0)`, one guarded line in `switchPanel` (D5) | `portal.js`, `portal_grooming_card_180_test.js` |
| 2b | c68e0a005 | Two more pin tests (late reply keeps `gmState.today` right; newest answer wins) | test |
| 3 | cf4589fb3 | Whole team: the grooming list, its call and its CSS removed; chips before filters. The 066 JS test and the punch-fix test updated to drive the card (the only guard for 12/24-hour "Clocked in" now calls `gcView`) | `policies.html`, `portal.js`, `panels.css`, 2 tests |
| 4 | 12c71a4b3 | Find a person on Team View: browser-only filter, nothing stored, emptied on every redraw, HR capped line and both no-match sentences from `team_total` and the shown count | `team.html`, `portal.js` |
| 4b | 1d164c97a | My storage spy was a no-op (see section 5). Fixed | test |
| 5 | e6119a14d | CSS from the agreed prototype. The `.btn` rule is in `panels.css` after the `.btn` block, inside the phone query, **wrap only** (D2). `.nav-badge` neutral in `frame.css` | `panels.css`, `frame.css` |
| 6 | c698f12ee | New DOM test in `RUN`, `EXPECTED_BROWSER_TESTS` 62 to 63 (OPS-S5) | `scripts/run_dom_tests.js` |

Hard points: `git diff origin/dev -- grooming.py` is the one `not_in.append` line and nothing else (**proven**). No new `@frappe.whitelist`, no `allow_guest`, `ignore_permissions` ceiling for `grooming.py` still 0 (`test_portal_security_010`, 45 tests OK, **proven**). `count` kept in `today()` (D6). No new `console.*`, `log_error`, `logger(` or browser storage in the diff (**proven** by grep of the diff).

## 2. Differences from prototype v3 (need Surbhi's yes, or a decision)

1. **D1** (agreed): card straight after the stats row, before Role and KRAs.
2. **Review blocks sit under the card, not instead of its body.** Spec section 4b and AC-24 say "under the card, in addition to any state". Prototype v3 draws pending and recorded as the whole card body. I followed the spec. A person at the limit with a pending review therefore shows the limit sentence, then the review block under it.
3. **First name of a not-clocked-in person** is the first word of `employee_name`, because the `not_in` key set is pinned to two keys (PRIV-1) and has no `first`. A person whose first name has two words would be greeted by the first word only.
4. **Two spec numbers the real page does not meet, the intent is met.** AC-9: first matching tile top is **416 px** at 360 (limit 400; prototype read 375). The prototype had no real top bar (inferred: its scaffolding sets `margin-top:0`); AC-3 on the same page reads 202 / 585 and matches the prototype's 185-279 / 588. AC-71: the no-match line is as wide as its grid (**286 px = the grid**, scrollWidth = clientWidth) but the oracle said at least 300 px; the grid itself is 286 px on the real page.
5. **D2 consequences, for the designer to accept (AC-57 asks for the list).** Of every button on the 8 pages at 360 and 195 px (same made-up data, before and after), exactly these changed because of the shared `.btn` rule: Team View **Check-in history** (143 to 107 px wide at 360, it used to run out of its tile: 81 clipped elements before, 0 after), Leave apply **Submit Application** at 195 px only (44 to 47 px tall, wraps), Whole team **Fix for several people** at 195 px only (173 to 163 px wide). Home, Approvals, Expenses, Payslips: no button changed at 360 or 195 (proven for my data; **not checked** for real tenant data). I did not narrow the rule.
6. **Existing faults I left alone** (same before and after): at 195 px every page scrolls 90 px sideways because of the top bar's `mob-signout` button; Approvals at 195 has 12 elements past the edge; Home 4; the Expenses and Payslips tab row 1.

## 3. Acceptance criteria and proof

| Area | ACs | Proof |
|---|---|---|
| Server | 38, 39, 43, 44, 46, 49, 62 | `test_grooming_card_180.py`, 13 tests, **proven** |
| Card states, flows, guards | 14-41, 45, 47, 48, 58, 66, 72 | `portal_grooming_card_180_test.js`, 83 checks, **proven** |
| Whole team | 1-3 | same file; AC-3 and AC-5 also in a real browser |
| Find a person | 8-13, 69, 70 | same file; AC-8, 9, 71 also in a real browser |
| Real browser (Chrome, real page, CSS and `portal.js`; server is data) | 3, 5, 6, 7, 8, 9, 15 (44 px), 57, 60, 71 | AC-3: chips top 202 px, first flagged day 585 px, same at 50, 80 and 100 reports. AC-5: smallest day button 44 px at 360, 24 px at 1280. AC-6: Back 44 px. AC-7: three badges 7.47:1 light, 8.97:1 dark, notice badge unchanged. AC-57 strip two per row. AC-60: Team View and card at 360, 390, 195, 1280: 0 px overflow in the page area, buttons 44 px or more on a phone. **Fails: AC-9 (416) and AC-71 (286): see section 2** |
| Speed, size | 48, 49, 50, 51, 54 | below |
| After release | 53, 56, 64 | **not checked**, they need a release |

- **AC-48/49/OPS-R3**: opening a card makes one `today`, one `month`, one scorecard call (DOM test). Query counts are equal for the fixture team (13 direct reports) and with 80 more added: **21 for `today()`, 39 for `month(employee=)`** (printed by the test). A deliberate per-row query made it 113 vs 33, so the test can fail.
- **AC-50/OPS-R1c**: both calls at the same moment, 100 reports (70 clocked in), 2 gunicorn workers on my own stack `a180-bench`, 30 warm runs: pair p95 **136.9 ms** (max 144.6), `today` p95 116.4, `month` p95 134.1. Under 500 ms. Cold first call not re-measured (07 s 3a stands).
- **AC-51/OPS-R5** `portal.js`: before 1,662,326 raw / 455,264 gzip -5; after 1,669,546 / 457,650. **+7,220 raw, +2,386 gzipped** (limit about 10 KB).
- **AC-54/OPS-R8**: `Cache-Control: no-store,no-cache,must-revalidate,max-age=0` on both calls (read with curl on my stack). Browser storage: spied in the DOM test.
- **PRIV-1** on the real HTTP reply: `not_in` entries have exactly `employee`, `employee_name`.

## 4. Tests run, exactly (stack `a180-*`, site `a180.local`, code = this branch)

| Run | Result |
|---|---|
| `test_grooming_066` | 65 tests OK |
| `test_grooming_cap_066` (calls the `grooming_race_066` helper) | 42 tests OK |
| `test_grooming_card_180` (new) | 13 tests OK |
| `test_portal_security_010` | 45 + 5 tests OK |
| `test_nav_consolidation_060` | 20 tests OK |
| `node scripts/run_dom_tests.js` | "63 run, 0 not run, 0 failed" (the new file: 83 checks) |
| `check_undefined_js.js`, `check_portal_handlers.js`, `check_tag_balance.py`, `check_design_system.py` | all clean |

**A trap I hit:** the first 066 run showed 1 and 4 failures. Cause: 41 leftover marks from my earlier timing seed on `a180.local` (the 066 tests count every mark HR can read). Deleting the marks gave 0 failures. Not a code fault (**proven**: failures went when the marks went, code unchanged). `grooming_race_066` is a helper, not a test: it has no tests of its own.
`npm ci` was needed in the worktree first (no `node_modules`), as the repo's own notes say.

## 5. Break-tests (committed first, guard undone, that test watched failing, guard restored; the tree was clean afterwards)

| Guard undone | Tests that went red |
|---|---|
| `not_in` back to a bare name | 5 Python tests (shape, same-name, who-is-listed, manager-moved) |
| Draw a card without the id (SEC-1) | AC-26/38, AC-47 |
| Match by name (SEC-3) | AC-26/38, AC-39 |
| Today reply guard off (SEC-4) | AC-40 (sheet reads Asha's reply), older-answer test |
| Newest-answer-wins guard off | the older-answer test |
| `esc` off in `gcT`; `esc` off on a reason (SEC-5) | AC-41 (2 and 1 cases) |
| `show === true` loosened | SEC-1 test |
| Drop-on-leave line off (D5) | D5 test |
| `gm-today` back / chips after bar | AC-1, AC-3 |
| Find: case-sensitive; chips not hidden; box not emptied | AC-9, AC-9, AC-11 |
| Typed text to `sessionStorage` / `history`; a name to `console`; a mark to `localStorage` | AC-11 and AC-45 (2, 2, 1, 1) |
| `today` made `allow_guest` | Guest test |
| A query per report added to `today()` | AC-49 test (113 vs 33) |

**Found while break-testing:** my first storage spy replaced `setItem` on the Storage object, which jsdom stores as an item, so it spied on nothing and AC-45 could not fail. Fixed by wrapping `Storage.prototype` and re-proven. Not break-tested: the translator test (AC-58) and the call-count test (AC-14/48). Inferred to be sound, not shown to fail.

## 6. The seven NFR dimensions, against the code actually written

| Dimension | Before / after | Why |
|---|---|---|
| Performance | neutral | Same two server calls as before, now only when a card opens. Whole team makes one call fewer. +2.4 KB gzipped. Find a person is a filter over tiles already drawn |
| Security | neutral to improves | Server untouched except the id key. The card fails closed: draws only on `show === true` and this person's id; no name match; late and older replies dropped; every value escaped; writes only through the three existing POST calls |
| Reliability | neutral | A lost load says so and offers Try again; a lost month call draws no error; an undo lost offline keeps the card as it was; a refusal after midnight shows the locked line |
| Scalability | neutral | Query count flat for the fixture team and with 80 more reports; one person per call to the browser; 100 reports measured |
| Maintainability | improves | The old Whole-team list, its helpers and its CSS are deleted (no live caller, `check_undefined_js` clean). The card reuses the sheet and the existing words. Cost: `gmState.today` and `gcState.today` hold the same reply (the sheet reads reasons from `gmState.today`) |
| Data integrity | neutral | No new stored data. Card state is page memory, dropped when the scorecard closes. Mark, Undo and Raise read the person from card state, not the page |
| Compliance / privacy | improves | Names and a disciplinary mark appear only after the manager picks one person (PRIV-2); nothing in browser storage, URL, title or console; no personal data in any log line the change writes; employee is still told (server path unchanged, tested) |

## 7. Subtract pass

Removed from my own first drafts: a `failBox` use (its words differ from the drawing), a second "stale reply" module (a token and a counter do it), a name fallback for old replies (SEC-3 says never), an `employee` argument on `today()`, any cache. Deleted old code: `gmToday`, `gmCard`, `gmPaintToday`, `gmRow`, `gmOpenRaise`, `gmOpenToday`, `gmUndo`, `gmState.flash`, the `from === "today"` branch, `.gm-row`, `.gm-who`, `.gm-nm`, `.gm-count`, `.gm-full`, `.gm-row .gm-btn` (all greps clean).

## 8. Not checked

- A screen reader (AC-33 says "announced": the status line is one persistent `role="status"` element, inferred to work).
- Anything on dev or production; AC-53, 56, 64 and the Release B timing (OPS-R1c on dev needs Surbhi's word).
- Real tenant data in the browser pass: pages ran on made-up data with the server as a stub. Pages at 390 and 1280 px were measured for Team View and the card only; the other six pages at 360 and 195 only.
- `scripts/check_contrast_rendered.py` (needs a rendered site); dark theme beyond the three badges.
- An old browser tab against the new server (EC-15) in a real tab; the DOM test covers the new tab against an old server only.
- The browser script is kept out of the repo (D7): `/private/tmp/claude-501/s/474549855806/scratchpad/browser/b180.js` (screenshots of the 8 pages, before and after, 360 and 195, are in its `out/` folder).

## Surbhi's decisions on the build findings (16 Dec 2026)

She said: "yes to all recommendations".
1. AC-9: accept 416 px for the first matching tile (the real top bar is the difference). The BA changes the limit in the spec.
2. AC-71: accept. The message fills the grid row, which is the rule; the 300 px oracle was wrong. The BA fixes the oracle.
3. Review blocks: build as drawn in prototype v3 — the review message replaces the card body, not below it.
4. The three button width changes from the D2 wrap rule: accepted.
Pre-existing 195 px sideways scroll: logged as ALV-703, outside this slice.


## Rebuild 16 Dec 2026 (after Surbhi's decisions)

Review blocks now replace the card body inside the card (`#gc-r` is inside `.gm-card-b`; `#gc-a`, `#gc-b` and the flash are emptied while a review shows). Break-test: put `v.a` back under a review, the placement check in `portal_grooming_card_180_test.js` failed (83 pass, 1 fail), restored (84 pass). Browser oracles updated: AC-9 at most 420 (measured 416), AC-71 width equals grid width within 1 px (286 and 286). Real Chrome: 25 pass, 0 fail. Python on a180.local: 066 65, cap 42, card 13, security 45+5, nav 20, all OK.

## Code review BLOCK and Surbhi's decision (16 Dec 2026)

Review P1: the review block replaced the whole card body, and the server sends a review together with the limit state and carries an open review into the next month, so Mark, Undo and "Raise it with HR" disappeared. The drawing showed each state alone. My earlier recommendation ("build as drawn") caused this; corrected to her.
She said "yes to all recommendations": the buttons always stay; the review message replaces only the limit sentence ("has had 3 grooming reds this month, the most allowed"); a review carried from last month shows as a short note and never hides the card. Tests must feed the real server replies (limit + review together; carried review).

## Fix round 1 (16 Dec 2026)

`gcView(g, rv)` takes this month's review block and puts it in place of the limit sentence only; Mark, Undo and Raise are never removed. `gcPaint` splits the month call's `review` list: this month's goes through `gmReview` (manager words); carried ones become one note line "A grooming review from {month} is still open with HR." in `#gc-r`. Spec change: AC-24, AC-25 and the review paragraph under the state diagram now say "replaces the limit sentence, buttons stay" and describe the carried note. Tests: AC-22..25 rewritten to feed limit + review together, raised + review, recorded review and carried reviews; they check Mark/Undo/Raise are present. Against the old code: 6 failed (98 pass); fixed code: 104 pass. F1 added: the evil name as `m.by` (Marked by ... (HR)) and as the raised line; broken (gcT to drT, esc dropped) both failed, restored. The placement-replaces-body check is gone.

## Dev CI failure, 16 Dec 2026 (flat-query test)

`test_ac49` failed once in dev CI shard 2: month call 39 queries at 13 reports, 41 after +80. Not reproduced on a180q.local in 13 runs (always 21/39). Measured: on the same site the month call takes 42 queries on a fresh site's first run and 39 afterwards; the 3 extra were all Frappe's own `tabDocShare` permission lookups (4 vs 1), which depend on cache state, not on team size. The old test counted them. Small and +80 SQL lists were identical apart from the length of the IN lists. The new test counts DocShare lookups apart (held to at most 6), counts everything else at 13, 93 and 173 reports, and must be equal. Proven: with 2 extra DocShare lookups added once 80 reports exist, the old test fails (24 vs 22) and the new one passes; with 2 extra Employee queries the new test fails. Not proven: that CI's 2 extra were DocShare lookups (inferred).

## Dev CI failure, second time (16 Dec 2026)

The query that comes and goes is ``SELECT `perm_type`,`doc_type` FROM `tabPermission Type` ORDER BY `perm_type` ASC`` (Frappe's custom-permission lookup). Proven: in 30 logged runs one run (the 10th) had it once at +80 (month 37 vs 36) and nothing else differed. The test now counts it with the DocShare lookups, and lets every other count differ by at most 2 between 13, 93 and 173 reports. One query per person adds 80 and 160, so 2 hides nothing per person.
