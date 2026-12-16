# 180 - Impact analysis and strategy (`/slice-build` step 1)

Author: `hrms-fullstack-engineer` · Date: 15 Dec 2026 · Risk tier: **2 for the build, with a separate security review (06)**, as Surbhi decided (spec OQ-2). I am not proposing a change.
**Status: waiting for Surbhi's approval. No code written. No code worktree made. No bench, dev site or production touched.**

**What I read, and where.**
- The code: `origin/dev` at **`2ac7825a4663c2763e6ef2efde56de7355bc1c47`**, after a fresh `git fetch origin` on 15 Dec. I read it with `git show origin/dev:<path>` and `git grep` only.
- The slice documents: the main checkout `/Users/mac/hr-app`. The folder `docs/slices/180-manager-phone-actions/` is **not on `origin/dev`** (`git ls-tree origin/dev docs/slices/180-manager-phone-actions/` printed nothing). It is untracked in the main checkout.
- The main checkout's local `dev` is at `d009a17a6`, **606 commits behind `origin/dev`** (`git rev-list --count dev..origin/dev`). I did not read code from it. The build must start from `origin/dev`, not from local `dev`.

Labels: **proven** = I read it in the source or ran a read-only command · **inferred** = my reading, not run · **not checked** = I did not look.

---

## 0. Bad news first

1. **Two lines in the spec are wrong against the code.** (a) AC-42 and §6b say the `ignore_permissions` count in `grooming.py` "stays 1 (the docstring)". The real gate is **0**: `test_portal_security_010.py:897` holds the ceiling at 0 and the counter blanks docstrings before counting (lines 1123-1131). **Proven.** The AC must read 0. (b) AC-53 and OPS-R11 prove "the new code landed" by finding the string "Find a person" in the served `portal.js`. **That string is already in `portal.js` today** (line 12021, the notice composer), so the check would pass on the old bundle. **Proven.** Use a string only the new code has, for example "Nobody in your team has that name" (0 hits today, proven) or "Could not load grooming for" (0 hits).
2. **The card cannot sit "after Pending Requests and before Role and KRAs" as 01b §6 says.** The real scorecard builds its body in the order stats row, **Role and KRAs, then Pending Requests** (`portal.js:17341-17345`). **Proven.** The prototype does not draw those two cards, so the drawing hid this. I propose the card goes **straight after the stats row, before Role and KRAs**. That keeps the rule "before Role and KRAs" and the "top inside 800 px" target. It is a small difference from the drawing. Surbhi must say yes (D1).
3. **A shared button rule written the obvious way would not work.** `frame.css` loads **before** `panels.css` (`hrms-employee.html:46-47`), and `.btn{white-space:nowrap}` is in `panels.css:226`. A phone rule `.btn{white-space:normal}` placed in `frame.css` loses on file order. It has to go in `panels.css` after line 233, or be written `body .btn`. **Proven.** Also, the rule as drawn adds `justify-content:center`, which would re-align every full-width phone button, not only wrap long ones (D2).
4. **Real-browser measures cannot be done in the DOM tests.** The ACs about pixels (AC-3, 5, 6, 60, 71) need layout. The repo's DOM tests run in jsdom, which has no layout. **Inferred** (jsdom does no layout; I did not run it here). They need a real-browser run, like the existing `scripts/browser_check_*.js` scripts (not in CI, they need `puppeteer-core` installed outside the repo; **proven** from the header of `browser_check_home_076.js`).
5. **The slice documents are not under version control.** If the machine is lost, so are 6 documents and 3 prototypes. A fresh worktree from `origin/dev` will not contain them either. Surbhi should decide where they are committed (D4). Committing locally is allowed; pushing is her word.

---

## 1. What came in since the other documents were written

The other slice documents read `11035b63e`. `origin/dev` is now `2ac7825a4`.

- 15 commits came in (`git rev-list --count 11035b63e..origin/dev`). **All are slice 179** (ALV-692, the KPI self-approval lock): `goals_api.py`, `performance_api.py`, `alvoraa_goals/*`, tests, demo seeds, docs.
- **One of them touches `portal.js`: 4 lines at about line 21877** (the goal drawer, `can_edit` becomes `can_set_progress`). It does not overlap anything this slice touches. **Proven** (`git diff 11035b63e origin/dev -- portal.js`).
- **Not touched since `11035b63e`:** `panels.css`, `frame.css`, `policies.html`, `team.html`, `grooming.py`. **Proven** (`git diff --stat` lists none of them).
- **Slice 177 (attendance levels) was already inside `11035b63e`.** Its `portal.js` edits are before the commit the documents read. Line numbers in the spec still match: `gmToday` is at 18793, `trOpen` at 19471, `gmConfirm` at 19329. **Proven.**
- `portal.js` is now **1,662,326 bytes raw and 455,264 bytes at `gzip -5`**, measured today from `origin/dev`. This is the baseline for OPS-R5. The spec's 1,662,278 / 455,235 was the older commit.
- The Whole team grooming block (`gmToday` to `gmUndo`, lines 18791-18923) is **6,276 bytes raw, 2,309 bytes gzipped**. **Proven.** This is what can be deleted.

---

## 2. Parallel-work check

| Question | Answer |
|---|---|
| Files I will change | `grooming.py` (1 line) · `portal.js` (**hot, the busiest file**) · `panels.css` (hot) · `frame.css` · `policies.html` · `team.html` · `scripts/run_dom_tests.js` (one list entry and one number) · tests (section 9) |
| Hot files among them | `portal.js`, `panels.css`, `scripts/run_dom_tests.js`. Rules in `parallel-work.md` §6 |
| Work board | `.claude/work-in-progress.md` has **no row for slice 180**. Rows that name `portal.js` or `panels.css` are all dated 6 Nov to 12 Dec. I checked each one's branch. **Proven** below |
| Other sessions' unmerged commits | I scanned **379 local branches** with `git log --cherry-pick --right-only origin/dev...<branch> -- <the six app files>`. **0** have an unmerged commit in those files. (`slice/095-loans` shows 10 commits but `git cherry` marks all 10 as already on `origin/dev`. `slice/104-held-days-month-end` is now ALV-676 bank-file work, in other files.) **Proven** |
| Other sessions' uncommitted edits | I ran `git status --porcelain` on the six files in **all 130 worktrees** (including the main checkout). **0** have an edit. **Proven** |
| Not checked | Remote-only branches, developers on other machines, anything pushed after my fetch. **Ask Surbhi** whether anyone else is in these files (the rule asks me to). |
| Plan | **Sequence.** Cut `.claude/worktrees/180-manager-phone-actions` on `slice/180-manager-phone-actions` from `origin/dev` **after approval**. Rebase on `origin/dev` before every commit. `scripts/run_dom_tests.js` holds `EXPECTED_BROWSER_TESTS = 62` (line 243). Two slices adding a test at once will clash on that number, so I edit it last, then rebase |
| The tests that pin what I touch | Section 9. Every change has a test that names it, so a bad merge that drops it fails CI |
| Board row (to add on approval) | `180 manager phone actions` · `.claude/worktrees/180-manager-phone-actions` · `slice/180-manager-phone-actions` · `grooming.py (not_in line), portal.js (trOpen, grooming block, openEmpScorecard/renderScorecard, renderTeamData, switchPanel one line), panels.css, frame.css, policies.html, team.html, run_dom_tests.js, new tests` · own stack, not `hrlocal-bench` |

---

## 3. Cross-module reach, with every caller counted

### 3.1 Modules

| Module | Touched? | How | Label |
|---|---|---|---|
| `alvoraa_portal` | **Yes**, all of it | The files above | proven |
| `alvoraa_goals` | **Read only** | `get_effective_manager` (`permissions.py:64`) decides who may open a scorecard. Returns `reports_to`, else the HR Manager employee. Called from `hr_api.py:349` and `:1210` | proven |
| `hrms`, `erpnext`, `frappe` | No code change | `git grep -il grooming origin/dev -- hrms alvoraa_goals` finds **0 files**. The doctype `Grooming Mark` is ours. Nothing standard to reuse | proven for the repo copy; the installed HRMS in the image: not checked |
| `alvox_compensation` | No | The folder is **not on `origin/dev`** (0 matches in `git ls-tree`) | proven |
| The "next" portal shell (`hrms-employee-next.html`, `next-*.css`, `next-*.js`) | No | It loads its own CSS and JS. `git grep -il grooming` over `public`, `templates`, `www` lists only `panels.css`, `portal.js`, `policies.html`. It uses none of `.sc-back-btn`, `.tr-open`, `.nav-badge`, `.sc-stat` | proven |
| New app / DocType / endpoint / patch / hook / setting | **None** | `hooks.py`, `patches.txt`, DocType JSON, `hi.csv` and `en.csv` stay untouched | proven by plan |

### 3.2 Every caller of everything I change

| Thing | Callers (count) | Where | What I do |
|---|---|---|---|
| `grooming.today()` (server) | **Browser: 1** (`portal.js:18799`, `GM + "today"`). **Python: 11**, all tests: `test_grooming_066.py` lines 815, 831, 840, 842, 853 (5); `test_grooming_cap_066.py` lines 417, 421, 513, 525, 639, 714 (6). No hook or other module calls it | proven by `git grep` | Change only the `not_in` line |
| `not_in` (the key) | Producer 1 (`grooming.py:1254`). Browser reader **1** (`portal.js:18829-18831`, inside `gmPaintToday`, which I delete). Python reader **1** (`test_grooming_066.py:819`, `assertIn("Asha G066", d["not_in"])`). JS test sets it to `[]` (1, `portal_grooming_066_test.js:56`). Word-bounded grep (`git grep -w`) over `alvoraa_portal`, `alvoraa_goals`, `alvox_compensation`, `hrms` finds nothing else | proven | New shape is objects `{employee, employee_name}`. The one Python test line changes |
| `gmToday` | **4 sites** in `portal.js`: `trOpen` (19481), `gmUndo` (18912), `gmConfirm` (19394), and its own `failBox` retry (18802). **Tests: 2** (`portal_grooming_066_test.js:93, 100`) | proven | The 4 sites go or become the card's reload. The 2 test lines are rewritten |
| `gmUndo(i)` | `onclick` in `gmRow` (18864) **1**; test `:57` **1**. `gmUndoDay` (month page, `onclick` 19016, def 19118) is a different function and stays | proven | Replaced by the card's own Undo |
| `gmConfirm` | **1** `onclick` (19264) and it serves **every** sheet kind (mark, remove, keep, raise, ask, review). Only the branch `s.from === "today"` (19393) is Whole-team-specific | proven | Rename that branch to `"card"` and make it reload the card. **The month-page branch stays as it is** |
| `gmRow` | **1** in code (`d.rows.map(gmRow)`, 18828); **1** in a test (`portal_punchfix_release2_test.js:264`, to check "Clocked in" shows the person's 12 or 24 hour setting) | proven | Deleted. The test calls the card's clock-in line instead |
| `gmOpenToday`, `gmOpenRaise` | 1 `onclick` each, both inside `gmRow` | proven | Deleted. Card buttons call card handlers |
| `gmIsNet` | **9 lines** in `portal.js`. **4 are outside the grooming block**: 8879 (Home notices), 9610, 28842, 28942 (goal check-ins, slice 176). Also pinned by `portal_grooming_066_test.js:68-69` | proven | **Keep, unchanged.** The card uses it too |
| `gmReview()` | **1** caller (`portal.js:6039`, the month page's banner). Reads the page-global `gmData()` | proven | Add one optional argument: `gmReview(g)` uses `g` when given. The old call is unchanged. The card passes its own data |
| `gmBox`, `gmTag`, `gmData`, `gmName`, `gmRateWords`, `gmState` | `gmBox` 1 caller (6452), `gmTag` 1 (6107), `gmTile` 1 (6042). `scripts/check_attendance_strip.js:41` pulls `gmState, gmData, gmName, gmTag, gmRateWords, gmBox` out of the page **by name, at the start of a line**. That script's own comment says it is **not in CI** | proven | **Not changed.** Do not rename or re-indent them |
| `GM_WORDS` | `test_grooming_066.py:1141` cuts the JS from `var GM_WORDS = {` to the next `};` and asserts nine sentences are in it. The same test cuts the text between `function gmIsNet(` and `var TR_FLAGS = [` and asserts it never says "Your reason" | proven | New card code goes **between those two anchors**, uses no "Your reason", and `GM_WORDS` keeps its shape. New words go in the same table |
| `trOpen` | **1** caller (`portal.js:5741`). No test calls it | proven | Remove one line: `gmToday();` |
| `#gm-today` | Template `policies.html:36`; JS 3 lookups (all in the deleted block); 2 test lines (`portal_grooming_066_test.js:94`). Docs only otherwise | proven | Remove the `<div>` |
| **`#tr-bar` / `#tr-chips` / the chips template** | Template lines 37-38. JS id lookups: `trBar` (19530), `trChips` (19610), `trDlShown` (19696), the download live region (19755), the Held view (20137). `git grep` for `sibling`, `insertBefore`, `insertAdjacent`, `parentNode`, `children` on these ids finds **nothing**, so **no code depends on their order**. Tests: five DOM tests create the ids if missing (`portal_attendance_export_test.js:79`, `_verify_test.js:54`, `portal_bulk_fix_096_test.js:56`, `_096_qa_test.js:73`, `portal_held_team_086_test.js:66`); `test_nav_consolidation_060.py:124` checks only that each id is inside the Attendance panel | proven | Swap the two lines. Pure order change. It applies to the normal view, the **Held view** and the **Fix for several people view**, because all three use the same two hosts (drawn: the first only; the other two are **not drawn** in v3 and will change too, see risk R9) |
| `openEmpScorecard` | `portal.js`: **2** callers (17405 the comparison chart, 17617 the tile). Tests that call or load it: `portal_leaver_report_089_test.js` (4 calls), `portal_role_card_097a_test.js`, `portal_role_card_097a_qa_test.js`, plus `portal_goal_checkins_176_test.js`, `portal_visibility_100_test.js`, `portal_leaver_report_089_layout_chrome.js` (these touch the scorecard markup) | proven | Adds 2 calls and a placeholder. **I run all six** (they exercise the new code through their fetch stubs; the 097a test also asserts no call whose name matches `/role/i`, which `today` and `month` do not) |
| `renderScorecard` | **1** caller (17183). It builds `#sc-body` in one string: `lvNote(d)`, `statsHtml`, `roleHtml`, `pendHtml`, then the grid | proven | Insert a placeholder after `statsHtml` |
| `renderTeamData` | **1** caller (17572, `loadTeamPanel`) | proven | Keep `team_total` and the shown count for the capped line. Clear the search box on each draw |
| `gpFetch` | **170** call sites in `portal.js`. Not changed | proven | The card is two more callers. It handles `err.late` itself (section 6) |
| `gpEsc` / `esc` | `esc` (`portal.js:303`) escapes `& < > "` and **not** `'`. `gpEsc` is `esc` (`:21097`) | proven | All card attributes use double quotes. No value goes inside a single-quoted JS string. Handlers take no arguments (they read the open card's state) |
| `drT(text, args)` | 2,109 calls. It puts its arguments in **raw** (`:17838-17842`) | proven | Escape first, then `drT` |
| `.btn` (CSS) | `portal.js`: **309** `class` attributes that include `btn` (by one grep pattern; the spec's "about 323" used another). Templates and `www`: **129** in **15** files. The other shell has 1 (`next-home.js`, which uses its own CSS). Phone rules already exist: `frame.css:344` (44 px min height, 18 px padding), `panels.css:431, 2457, 2554, 2653` set `width:100%` on some `.btn` groups | proven (grep counts, not renders) | Section 6 and R6 |
| `.nav-badge` | **8 elements**: 7 in `frame.html` (lines 45, 49, 76, 83, 88, 97, 112) and 1 in `drawers.html:81` (`nav-badge bnav-badge`, id `bnav-approvals-badge`). One of the seven is `sb-notif-badge` (`nf-count`, already purple). No test asserts its colour (`git grep nav-badge` in tests: none) | proven | 7 badges go neutral; the notification badge is unchanged |
| `.tr-open`, `.sc-back-btn`, `.sc-stat` | `.tr-open`: `panels.css:2618` (no min height). `.sc-back-btn`: `panels.css:1785` and the markup in `appraisals.html:123` (not edited). `.sc-stat` at `panels.css:393` is inside `@media(max-width:640px)` and **loses to `.sc-stat{flex:1}` at 1795**, because the later one wins at equal specificity | proven | CSS only |

---

## 4. Personas and HRMS domains

| Persona | What changes | Label |
|---|---|---|
| **Branch head (a Manager)** | Whole team opens on chips, then filters, then the days. No grooming on it. Team View gets "Find a person". A person's card gets a grooming card, **only for a direct, Active report in a company with grooming on** | design + proven server rule |
| **HR Manager** | No new screen for people who are not their direct reports. **If HR is also the direct manager** they get the same manager card (no rupees, no HR buttons, manager wording; ⚠11, decided). HR still marks from the person's month, as today. HR's capped Team View (50 of N) gets the "searches the 50 shown" line | proven for the rule; `month_lines` calls her "hr" and returns rupee figures, the card must not draw them (`grooming.py:1366` for the viewer, `:1373` for `rate_words`, `:1477-1478` for `limit` and `base`) |
| **CXO** | Nothing new. The card follows `today()`, which reads no role: only their own direct reports. A CXO with no reports sees no card | inferred (I did not trace a separate CXO path) |
| **Employee (the one who may be marked)** | **Nothing hidden from them.** A mark still tells them at once with the manager's name and reason. The server path is untouched | proven (same endpoints) |
| **Report with no login or phone** | Unchanged: the "I told them in person" tick still blocks the mark; "Ask HR to fix" is still on each held day | proven (existing sheet reused) |

HRMS domains: **attendance** (Whole team page, Team View), **org structure** (the reporting line decides who gets a card), **payroll** (a mark takes money off pay; the rules do not change). Not touched: leave, appraisals, goals, learning.

---

## 5. Verdict on the seven non-functional dimensions

| Dimension | Verdict | Reasoning | Label |
|---|---|---|---|
| **Performance** | **Improves** on the daily page, **small cost** on a rare page. Net: improves | Whole team stops calling `grooming.today` on every open (about 19 queries warm, a reply of 17 KB raw / 1.8 KB gzipped for 70 rows). Opening a person's card adds 2 calls beside the scorecard's own. Measured on a Mac, one worker, 100 reports: `today` p95 71 ms and `month` p95 113 ms warm; **first `today` on a fresh worker 551-599 ms (5 of 5)**. Surbhi accepted that cold cost. New JS should be about net zero: delete 2.3 KB gzipped, add an estimated 1.5-2.5 KB. Cap is 10 KB | measured by DevOps (07 §3a), not by me; bytes of the deleted block proven; new size **estimate** |
| **Security** | **Neutral**, with three new risks I guard | No new endpoint, no `ignore_permissions` (ceiling stays 0), the server guards for mark, undo and raise are untouched. The new risks are all browser side: a wrong person on a slow reply (SEC-4), matching by name (SEC-3), unescaped typed words (SEC-5). Each has a test that must fail first | proven for the server; the guards are plans |
| **Reliability** | **Neutral** | The card is isolated: if `today` fails the scorecard still draws and the card says "Could not load grooming" with Try again; if `month` fails the card still works. The one fragile place is the **race of three calls** (R3). An old tab with a new server draws no card (AC-47) | inferred |
| **Scalability** | **Neutral** | `today()` is per card open, not per page open, and it is flat in queries (existing test `test_the_card_is_flat_in_queries` adds 5 reports and asserts equal; I will add 20 vs 100 and the month call). The HR-who-also-manages case runs the heavier month path (it loops the month's days) and was **not timed** | flat claim proven for `today` at +5 by an existing test (not run by me); month and HR: **not checked** |
| **Maintainability** | **Improves, modestly** | One card replaces a 130-line list block; the sheet, the words (`GM_WORDS`) and the review wording are reused, not copied. Costs: three edits in hot files and a tie between the card and `gmState.today` (the sheet reads its reason lists from there) | inferred |
| **Data integrity** | **Neutral** | No data is added or changed. The browser keeps one reply for the open card only, never a cache. The server re-checks every write, so a stale button is refused, not obeyed. After a write the card re-reads both calls | proven for the write path |
| **Compliance / privacy** | **Improves** | 70 names no longer sit beside a pay button on every open of Whole team. No new data. One new field (an employee id, internal class) goes to the same manager who already gets the name. Grooming rules (3 a month, 3% limit, told at once, one reason, undo until midnight) do not change, so no counsel step. Nothing is stored in the browser: the portal's service worker handles no fetches (`field_app_pwa.py:408`, `fetch` handler just returns), and the calls are POST | proven for the worker and POST; counsel: not asked |

---

## 6. Strategy

### 6.1 Which rung, and why the cheaper ones fail

| Rung | Verdict |
|---|---|
| 1 Already there | **No.** Nothing in Frappe HR or ERPNext has a grooming mark (0 hits in `hrms/` and `alvoraa_goals/`). The reason sheet, the words and the server calls already exist in our app and **are reused** |
| 2 Configuration | **No.** No setting moves a card, collapses a list or adds a search box |
| 3 Customisation | This is the closest. It is our own app's JS, CSS and templates. Not Frappe's |
| 4 New code | **Yes, small.** One card renderer, one browser-only filter, one server line. **No new endpoint, DocType, app, field, patch, hook, setting, cache, job, flag or shim** |

### 6.2 What I build, in this order (each step is a small commit; marking is never missing between commits)

1. **Server, one line.** `grooming.py:1254`: `not_in.append({"employee": t.name, "employee_name": t.employee_name})`. The key names match the `rows` entries (`:1256`). Update the one Python reader (`test_grooming_066.py:819`). Add the key-set pin test (PRIV-1) and the same-name test (SEC-3). **First, because it is the only change that touches who-sees-what, and the smallest.**
2. **The card.** In `portal.js` between the `gmIsNet` and `TR_FLAGS` anchors:
   - A **placeholder** `<div id="sc-grooming" data-emp="…">` written by `renderScorecard` right after `statsHtml`, **only when `d.employee.name` equals the card state's person** (R4).
   - `openEmpScorecard` starts the two grooming calls **at once with** the scorecard call: `gpFetch(GM + "today", {})` and `acApi("month", {employee: id})`. Neither waits for the other.
   - **State:** one small object for the open card: the person's id, a token, the held `today` reply, the held month reply. A paint function that is safe to call twice, called from `renderScorecard` **and** from each reply. (R3: the replies can arrive before the placeholder exists.)
   - **Rule that decides the card (SEC-1, fail closed):** draw only if the reply says `show === true` **and** the opened person's id is an entry's `employee` in `rows` or `not_in` (an entry that is a plain string, from an old server, counts as no card). Anything else: draw nothing, no grey box.
   - **Late-reply guard (SEC-4):** every handler (today reply, month reply, the `err.late` answer of a 15-second timeout, and the reload after a write) checks that the open card's token and person are still the ones it was started for. If not, it throws the reply away. Mark, Undo and Raise read the person from the card state at the click, never from the DOM.
   - **Words and escaping (SEC-5):** every dynamic value goes through `gpEsc` before it reaches `drT` or a string. Attribute values use double quotes only.
   - **The 16 states and the three grey "other refusal" lines** as v3 draws them. The server's `why_not` is printed as sent for refusals (AC-72). The status line is a persistent `role="status"` element **outside** the area that is repainted, so it is announced (AC-33).
   - **The sheet is reused unchanged.** The card stores the `today` reply in the existing `gmState.today`, which `gmPaintSheet` already reads for the reason lists. Sheet kinds: mark and raise, `from: "card"`.
   - `gmConfirm`: the `s.from === "today"` branch becomes `"card"`: reload both calls, then put focus on Undo after a mark, on the Mark button after an undo, on the "Raised with HR" line after a raise. The month-page branch is untouched.
   - Card Undo: its own small function (same server call `undo`, same words, same "locked at midnight" handling as the old one).
   - Review blocks: `gmReview(g)` with the optional argument; the card passes the month reply's `grooming` object with `viewer` forced to `"manager"`, so an HR person who is also the manager gets manager wording and no rupee figure (AC-66). **Proven by reading `gmReview`:** every manager branch prints no amount.
   - **Drop on leaving:** one line in `switchPanel`: `if (name !== "scorecard") <drop the card state>`. `switchPanel` is "the one door every screen change goes through" (its own comment, ALV-288). Without it, leaving by the sidebar keeps the reply in page memory until the next card (D5).
3. **Whole team.** `policies.html`: delete `<div id="gm-today">`, put `#tr-chips` before `#tr-bar`. `trOpen`: delete `gmToday();`. Delete `gmToday`, `gmCard` (or fold it into the card shell), `gmPaintToday`, `gmRow`, `gmOpenRaise`, `gmOpenToday`, `gmUndo`. Delete the now-unused CSS (`.gm-row`, `.gm-who`, `.gm-nm`, `.gm-count`, and `.gm-row .gm-btn` at `panels.css:2772`). Keep `.gm-card*`, `.gm-skel`, `.gm-help`, `.gm-muted`, `.gm-msg`, `.gm-sub`, `.gm-full`, `.gm-btn` if the card uses them (they have uses outside the deleted block; `.gm-row`, `.gm-who`, `.gm-nm`, `.gm-count` have none, proven by grep).
4. **Find a person.** `team.html`: a labelled box (16 px text on a phone, `autocomplete="off"`, `aria-describedby` on the capped line) above `.stat-chips`. In `portal.js`: a filter over the tiles already on the page, case-insensitive on the name; hide `.stat-chips` while the box has text; clear the box and show them on every `renderTeamData`. For a capped HR list, the always-visible line and the no-match sentence take the numbers from `d.team_total` and the shown count (never typed into the string). No network call, nothing stored. `.team-grid > .empty-state{grid-column:1/-1}` so the no-match message spans the row.
5. **CSS.** The drawn list: `.nav-badge` neutral (7 badges), `.tr-open` and `.sc-back-btn` 44 px on a phone, the `.sc-stat` row wraps two per row on a phone, `.tr-pager` and `.team-view-tabs` wrap, card text wraps, `.tv-find` for the box. And the shared phone `.btn` wrap rule (D2).
6. **Tests and measurements** (section 9), then the subtract pass and notes.

### 6.3 Subtract pass: what I will not build, and what I cut from the spec's reach

- **No `employee` argument on `grooming.today`** (07 OPS-D8, "do not build"; the measured warm time is 68 ms).
- **No cache, no job, no flag, no shim, no new endpoint, no `get_employee_scorecard` change.** The month key and `today` are two existing calls.
- **No separate "stale reply" module.** It is a token and an id check in the card's three reply handlers.
- **No copy of `gmRow` markup and no second words table.** The card builds from `GM_WORDS` and the existing sentences.
- **`count` stays in the `today()` reply.** No screen reads it now, and it costs one query per card open. Removing it would be a second server line and would change a tested shape (`test_grooming_066.py` asserts `d["count"]`). I leave it; Surbhi may say drop it (D6).
- **No new browser-check script is committed.** The pixel ACs need a real browser. I run one throwaway script and keep its output as evidence in `04`; if Surbhi wants it kept like `browser_check_home_076.js`, it is one extra file (D7).
- **No Hindi text, no `hi.csv` row** (decided).
- Not touched on purpose, and noted for Surbhi (separate decisions): the folded filter bar; the grey-on-grey group header (A1); the 11 px laptop text; the scorecard error path, which writes `e.message` straight into `innerHTML` (`portal.js:17185`, existing, inferred risk, not run).

---

## 7. How each requirement is met

### 7.1 Security, privacy and DevOps items

| Item | How it is met | Test that must fail first |
|---|---|---|
| **SEC-1** card only for a direct Active report, by id | The rule in 6.2 step 2. No other signal (not scorecard access, not the tile, not a name) | AC-38: Python (nothing in `today()` for another manager's report, a deep report, no `reports_to`, a leaver, a grooming-off company; `{"show": False}` for a leaver manager) and JS (no card element for those). **Break it:** draw "if the scorecard opened"; the test goes red |
| **SEC-2** server still refuses | The card calls only `mark`, `undo`, `raise_with_hr` (decorators at `grooming.py:1133`, `1146`, `820`; all `methods=["POST"]`). The 066 suites stay. `git diff` of `grooming.py` must show the `not_in` line only. No new `@frappe.whitelist`. `test_portal_security_010.py` ceiling for `grooming.py` stays **0** | The 066 suites (`test_grooming_066.py`, `test_grooming_cap_066.py`, `grooming_race_066.py`) and the ceiling test |
| **SEC-3** id in `not_in` | Step 1, plus: the card never matches by name | AC-39 same-name test; AC-47 an old reply (strings) draws no card and does not throw |
| **SEC-4** late reply | Token and id check, section 6.2 | AC-40 (hold A's reply, open B, release A's). **Break it:** remove the guard |
| **SEC-5** escaping | `gpEsc` before `drT`; double-quoted attributes only; no handler argument | AC-41: a report named `<img src=x onerror=window.__x=1>`, an "Other" reason `<b>x</b>`, in every state that shows them. **Break it:** remove one `gpEsc` |
| **PRIV-1** reply shape | Pin the exact key set of both row shapes, of a `not_in` entry, and of the top level. Keep `assertNotIn("₹")` | AC-43 |
| **PRIV-2** one person at a time | No `today` call on Whole team or Team View; one on opening a card | AC-1, AC-13, AC-48: count calls |
| **PRIV-3** person still told; undo is a cancel | Same endpoints, no change | AC-44 over the same Python path the card calls |
| **PRIV-4** nothing stored | State in page memory only; dropped by `switchPanel`; search text never stored | AC-11, AC-45, AC-54: spy on `localStorage`, `sessionStorage`, `history`, `console` |
| **PRIV-5** no personal data in logs | No new `console.log`, `frappe.log_error` or `logger(` | `git diff` review plus a console spy |
| **OPS-R1 / R1a-c** timing | Met for warm calls (07 §3a). **R1c: re-time with the real card calling both at once.** I can do it on my own local stack. Dev needs Surbhi's word | A table in `03` |
| **OPS-R2** scope tests | As SEC-1 | as SEC-1 |
| **OPS-R3** flat queries | Extend the existing pattern (`test_the_card_is_flat_in_queries` compares an empty team with +5): compare **20 vs 100** reports, for both `today()` and `month(employee=)`, and assert the count does not move when clocked-in people grow. Write the measured number into the test | AC-49 |
| **OPS-R4** `not_in` readers listed | Table in 3.2 (1 producer, 1 browser reader, 1 Python reader, 1 JS test stub) | review |
| **OPS-R5** bytes | Baseline today: **1,662,326 raw / 455,264 at `gzip -5`**. Report before and after in `03` | AC-51 |
| **OPS-R6** no dead code | `git grep` after the change for each deleted name; run `scripts/check_undefined_js.js` and `scripts/check_portal_handlers.js`. **Both run in CI** (`ci.yml` lines 143 and 161, proven) | AC-52 |
| **OPS-R7** shared `.btn` rule | 6.4 below | AC-57 |
| **OPS-R8** no cache | Section 5 (service worker, POST). Read the two reply headers once on my own stack. `Cache-Control` value: **not checked** | AC-54 |
| **OPS-R9** routes | `deploy/nginx.conf` untouched. Guest refusal test for the three methods. They are plain `@frappe.whitelist()` (proven by reading each decorator: `today` 1213, `month` 560, `get_employee_scorecard` 1198). That Frappe refuses Guest for these is the framework default; I did not read Frappe's source here, so a test must prove it | AC-46, AC-55 |
| **OPS-R10** card works on `today` alone | The month call is read only for the "You marked…" line and the review blocks; its failure draws nothing and no error | AC-29 |
| **OPS-R11** assets landed | **Use a feature-only string** ("Nobody in your team has that name"), not "Find a person" (already in the file). Read-only `curl` on the stack Surbhi names | AC-53 |
| **OPS-R12, R13, R15** | Release plan: DevOps §5. No release 30 Dec to 2 Jan (decided) | - |
| **OPS-R14** old tab / new server | Done as AC-47, not as a name fallback (I follow SEC-3; the spec did too) | AC-47 |

### 7.2 Acceptance-criteria groups

| Group | ACs | Where it lands | How it is proven |
|---|---|---|---|
| Whole team | 1-7 | `policies.html`, `trOpen`, block deletion, CSS | AC-1, 2, 4: DOM test (no `gm-today`, no grooming text, 0 `today` calls). **AC-3, 5, 6: real browser at 360 x 800 with 50, 80, 100 reports** on my stack. AC-7: computed colour and contrast in a real browser |
| Find a person | 8-13, 69-71 | `team.html`, `renderTeamData`, filter | DOM test for words, hidden tiles, zero calls, nothing stored, `aria-describedby`; layout of AC-71 in a real browser |
| The card | 14-37, 72 | step 2 | One DOM test file, one test per state (the 16 plus the 3 grey lines), the focus rules, the write payloads, the offline and refusal paths |
| Must-not | 38-47 | server one line, guards | Python (new file) and DOM |
| Speed, size, release | 48-56 | measurement | AC-48: call counts; AC-49 Python; AC-50 met; AC-51 numbers; AC-52 greps and CI scripts; AC-53, 56: after release |
| Layout and words | 57-61 | CSS | Real browser before and after; `scripts/check_design_system.py` (CI) |
| Edge cases | 62-68 | existing server rules | Python AC-62; DOM AC-63, 66, 67, 68; AC-64 is a count I read once, read-only, on the stack Surbhi names |

### 7.3 The shared phone button rule (OPS-R7, OQ-16)

- Surbhi said keep the shared rule and narrow it only if the screenshots show other buttons change. I follow that.
- **Placement:** `panels.css` after the `.btn` block (line 233), so it wins over `.btn{nowrap}` at the same specificity, and the class-level rules that follow it still win (`.tr-ask` at 2613, `.ac-show, .ac-again` at 2088). **Not** `body .btn`, which would also beat those on-purpose `nowrap` rules.
- **I propose `white-space:normal; max-width:100%` only.** The drawn `justify-content:center; text-align:center` would also re-align every full-width phone button (`panels.css:431, 2457, 2554, 2653` already set `width:100%` and some already centre). Add centring only if the screenshots show a wrapped button that needs it.
- `frame.css:344` gives phone buttons `padding-top:0` and `min-height:44px`. A wrapped two-line button will sit tight against its border. This is one thing to check in the screenshots.
- A button in a table cell: table cells are `nowrap` in `.ac-tbl td`; `white-space:normal` on the button changes how a column can shrink. **Not checked**; the before and after pages (Home, Leave apply, Approvals, Expenses, Payslips, Team View, a person's card, Whole team) are what will show it.

---

## 8. Files to change

| File | Change | Hot? |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/grooming.py` | line 1254 only | no |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | `trOpen` (1 line); delete the block 18791-18923 and replace with the card; `gmConfirm` branch; `gmReview` one optional argument; `openEmpScorecard` and `renderScorecard`; `renderTeamData` and the new filter; `switchPanel` one line | **yes** |
| `.../public/css/ess/panels.css` | card and search CSS, `.btn` rule, `.tr-open`, `.sc-back-btn`, `.sc-stat`, pager and tabs wrap, delete dead `.gm-row` family | **yes** |
| `.../public/css/ess/frame.css` | `.nav-badge` | no |
| `.../templates/includes/ess/parts/policies.html` | delete `gm-today`, swap two lines | no |
| `.../templates/includes/ess/parts/team.html` | the box | no |
| `scripts/run_dom_tests.js` | one `RUN` entry and `EXPECTED_BROWSER_TESTS` 62 to 63 | **yes** (shared) |

**Not touched:** `hooks.py`, `patches.txt`, any DocType JSON, `hi.csv`, `en.csv`, `deploy/nginx.conf`, `get_employee_scorecard`, `attendance_correction.py`, `appraisals.html`.

---

## 9. Tests to update and to add

**Update (they would fail or lie after the change):**

| File | Why |
|---|---|
| `alvoraa_portal/alvoraa_portal/tests/test_grooming_066.py:819` | `not_in` becomes objects. Read ids and names |
| `alvoraa_portal/tests/portal_grooming_066_test.js` | Lines 56-58 (`gmUndo(0)` on `gmState.today.rows`) and 93-100 (`gmToday()`, `#gm-today`) test code that is deleted. **Keep** the `gmIsNet` kinds (68-69) and the rule "a refusal locks the undo", and move the "a lost load says try again" and "a lost undo says try again" cases onto the card's functions. Stays on the `scripts/run_dom_tests.js:120` list |
| `alvoraa_portal/tests/portal_punchfix_release2_test.js:264` | Calls `window.gmRow(...)` to prove "Clocked in" follows the 12 or 24 hour setting. Call the card's clock-in line instead, and keep both modes. This is the only guard for that site |
| `scripts/run_dom_tests.js` | Register the new test; 62 to 63 |

**Add:**

| File | Covers |
|---|---|
| `alvoraa_portal/alvoraa_portal/tests/test_grooming_card_180.py` (new; imports `Case`, `_mark`, `as_user`, `P` from `test_grooming_066`, the way `test_grooming_cap_066.py:24`, `test_held_statement_ceiling_104.py:27` and `test_notices_076.py:18` already do) | AC-38, 39, 43, 44, 49, 62, 46. Needs the standing setup of 01c section 9 / spec section 8 (same-name pair with one punch, deep report, leaver, no `reports_to`, grooming-off company, no-login report, a mark by HR, someone at 3 marks). **Without a punch today `today()` has no rows and SEC-1, 3, 4 cannot show anything** |
| `alvoraa_portal/tests/portal_grooming_card_180_test.js` (new, JSDOM, same pattern as the 066 test) | AC-1, 2, 4, 8-13, 14-37, 40, 41, 45, 47, 48, 54, 58, 63, 66-72 (the DOM-testable parts) |
| A scratch real-browser script (puppeteer-core outside the repo) | AC-3, 5, 6, 7, 57, 60, 71, and AC-61 for the designer |

**Run (and what each guards):** `bench run-tests` on my own stack for `test_grooming_066`, `test_grooming_cap_066`, `test_grooming_card_180`, `test_portal_security_010` (the ceiling), `test_nav_consolidation_060`, and `grooming_race_066`. `node scripts/run_dom_tests.js` (CI runs it, `ci.yml:260`), plus `check_undefined_js.js`, `check_portal_handlers.js`, `check_portal_trays.js --static`, `check_design_system.py`, `check_tag_balance.py` (all in CI, proven by `ci.yml`). **A fresh worktree has no `node_modules`:** the DOM tests fail in a way that looks like 52 of 54 broken (memory: "a test run that never ran"). I will install the repo's one dependency (`jsdom`, already in `package.json`) before the first run and say so. **Break-test every new test:** commit first, undo the guard, watch that test fail, restore.

---

## 10. Risks nobody has asked about yet

| # | Risk | Size | What I do |
|---|---|---|---|
| R1 | **Docs untracked, local `dev` stale** (section 0) | High if the machine is lost | D4 |
| R2 | **AC-53's check passes on the old bundle** (string already exists) | Medium: a green deploy that shipped old code is the exact failure it exists to catch | Use a feature-only string. Fix the AC text |
| R3 | **The three calls race.** `today` (about 70 ms) can land before the scorecard has written `#sc-body`. A paint that looks for a missing placeholder would lose the reply and the card would never appear | Medium, intermittent | The paint function is safe to call twice and is called from both places; a test delays the scorecard reply and asserts the card still draws |
| R4 | **The scorecard has its own late-reply race** (existing): `api()` calls `renderScorecard` with no token. A slow reply for person A can overwrite person B's body. **Inferred, not run** | Medium, existing | The card can never show the wrong person: the placeholder is only written when `d.employee.name` is the open card's person. I do **not** fix the scorecard's own race (out of scope). I will say it in the report |
| R5 | **Duplicate element ids.** `gmReview` writes `id="gm-rv-0"`. The Attendance month page may already hold one, hidden, in `#panel-att-record`. `aria-labelledby` would then resolve to the first one in the page | Low to medium (screen readers) | Give the card's review blocks their own id prefix (one argument). A test asserts no duplicate id in the page |
| R6 | **The shared `.btn` rule reaches about 440 places** (309 + 129 by grep) and the rule as drawn also centres | Medium | 7.3. Before and after screenshots of 8 pages at 360, 195 and 1280 px |
| R7 | **`scripts/run_dom_tests.js` number** collides with any other slice that adds a test | Low | Edit it last; rebase; `git diff` the number |
| R8 | **Pins by text.** `test_grooming_066.py:1141` cuts `portal.js` between named anchors. A careless move of the card code outside `gmIsNet` ... `TR_FLAGS` would silently skip the "Your reason" check | Low | Code goes inside the anchors |
| R9 | **Chips-above-filters changes two views the design never drew:** the **Held view** (the "Show" day box takes the bar's place, `portal.js:20137`) and **Fix for several people** (`bkRender`, line 20551). Both put the same two hosts on screen | Medium for parity | The designer checks both against the real page (AC-61). If the order looks wrong in either, Surbhi decides before we push |
| R10 | **HR who is also the direct manager** gets rupee figures in the month reply (`grooming.py:1373` `rate_words`; `:1477-1478` `limit` and `base` in the review rows) and the heavier month path (loops the whole month with `_decide`) | Low volume | The card never draws money (test); the call is **not timed** for HR. Say so |
| R11 | **A manager at a branch with grooming off for the company** has people in `team` with no row and no `not_in`: no card, no grey box (AC-26, 68) | Low | covered |
| R12 | **Old browser tab, new server** (EC-15): the old Whole team card prints "[object Object]" for the first person not clocked in until the page is reloaded | Low, cosmetic, a few hours | Accept; named in the release note |
| R13 | **Cold start after deploy** about 0.55 s for the first `today` per worker | Low | Accepted by Surbhi on 15 Dec |
| R14 | **Slice 177 and 179 touched `portal.js` hours ago.** Another slice can land in the same hot file before I finish | Low to medium | Rebase before each commit; read every incoming diff; `git diff` my own hunks against the line list in section 8 |
| R15 | **Month-end:** a deploy in the last two working days could drop a mark that must stay undoable until midnight (OPS-R15) | Low | Decided: no release 30 Dec to 2 Jan |
| R16 | **Verifying the build needs a stack.** I may not touch any bench in this step. For the build I need my own containers and site, not `hrlocal-bench` | Needs her yes | See D8. The earlier `a180-*` stack is stopped and holds code exported at `11035b63e`, so it needs the new code mounted, not reused as is |

---

## 11. Architecture: what is new or changed, and where each server guard sits

```mermaid
flowchart LR
  subgraph B["Browser - portal.js (one file) and the page templates"]
    WT["Whole team page<br/>trOpen CHANGED: chips above filters,<br/>no grooming call"]
    TV["Team View<br/>renderTeamData CHANGED: keeps total and shown"]
    FIND["Find a person box<br/>NEW: browser only,<br/>no call, nothing stored"]
    SC["openEmpScorecard and renderScorecard<br/>CHANGED: starts 2 more calls,<br/>writes a placeholder after the stats row"]
    CARD["Grooming card<br/>NEW: id rule, late-reply guard,<br/>escaping, 16 states"]
    SHEET["Reason sheet and gmConfirm<br/>REUSED: one branch renamed to card"]
    DEAD["gmToday, gmRow, gmUndo and the Whole team card<br/>DELETED"]
    SW["switchPanel<br/>CHANGED: one line drops card state"]
  end

  subgraph S["Server - alvoraa_portal, all existing endpoints"]
    G1["G1 hr_api.get_employee_scorecard<br/>needs an active employee record SEC-16;<br/>effective manager, or HR in scope<br/>UNCHANGED"]
    G2["G2 grooming.today<br/>caller must be an Active employee;<br/>team is reports_to me and Active;<br/>company rule set must be on;<br/>CHANGED: not_in carries the employee id"]
    G3["G3 attendance_correction.month<br/>_subject: deep reports or HR in scope"]
    G4["G4 month_lines<br/>grooming key only for self, direct manager,<br/>HR in scope or the marker; no money to a manager<br/>UNCHANGED"]
    G5["G5 grooming.mark, undo, raise_with_hr<br/>whitelisted POST; may_mark rules R1 to R13;<br/>row lock; mark_has_permission hook<br/>UNCHANGED"]
    N["Notices to the person,<br/>HR bell at the limit<br/>UNCHANGED"]
  end

  TV --> FIND
  TV -- "tap a tile" --> SC
  WT -. "no longer calls" .-> G2
  SC -- "1 scorecard" --> G1
  SC -- "2 today" --> G2
  SC -- "3 month with employee id" --> G3
  G3 --> G4
  G1 --> CARD
  G2 --> CARD
  G4 --> CARD
  CARD -- "Mark, Undo, Raise" --> SHEET
  SHEET -- "mark, undo, raise_with_hr" --> G5
  G5 --> N
  G5 -. "after a write: re-read 2 and 3" .-> CARD
  SC --> SW

  classDef new fill:#d6f5d6,stroke:#2e7d32
  classDef changed fill:#fff3c4,stroke:#b58900
  classDef gone fill:#f8d0d0,stroke:#b00020
  class FIND,CARD new
  class WT,TV,SC,SW,G2 changed
  class DEAD gone
```

Reading the diagram: the browser never decides who may be marked. The card draws only if **G2** lists the person by id. **G5** refuses a mark outside the reporting line again on the save, whatever the card shows. A hidden or missing button is not a permission; the server is.

---

## 12. Decisions I need from Surbhi

| # | Decision | My recommendation |
|---|---|---|
| **D1** | Card position: the drawing says "after Pending Requests". The real page has Role and KRAs **before** Pending Requests | Put it **straight after the stats row**. Do not reorder Role and Pending |
| **D2** | The shared phone `.btn` rule: where, and with or without centring | `panels.css` after `.btn`; `white-space:normal; max-width:100%`; add centring only if the screenshots need it |
| **D3** | Fix the spec text: AC-42 and §6b "ignore_permissions stays 1" to **0**; AC-53 and OPS-R11 use a feature-only string | Yes. The BA edits the spec; I do not edit it |
| **D4** | The slice 180 documents are untracked. May I commit them (locally, on the slice branch) as the first commit? | Yes. Pushing stays her word |
| **D5** | Drop the card state on every screen change with one line in `switchPanel` (a hot, shared function) | Yes, one guarded line |
| **D6** | Keep the unused `count` key in `grooming.today()` | Keep (smaller change, tested shape) |
| **D7** | Keep the real-browser measuring script in the repo (like `browser_check_home_076.js`) or only the results | Results only, unless she wants it kept |
| **D8** | May I build and test on my **own** containers and site (not `hrlocal-bench`), then re-time on that stack? Anything on dev or main stays her word | Yes |

**Where I disagree, in writing:** (1) with the spec's AC-42 and AC-53 (D3). (2) With the drawn `.btn` rule (D2). (3) I follow SEC-3 over 07 OPS-R14: no id means no card, no name fallback (the spec did too). (4) I would run the build as Tier 2 as decided, but I would not accept "reviewer-only" for SEC-1, 3, 4, 5. The break-then-restore proof is part of the work, not of the review.

**§4 for the DevOps engineer:** left open for `hrms-devops-engineer`'s view on this strategy (07 §4). I did not write it.

---

## 13. What I did not check

- Any bench, dev site, production or the Desk. Nothing was run.
- Whether `Cache-Control` on the two grooming replies is acceptable (to be read once on my own stack).
- Timing for the HR-also-manager month call, month-end volumes, concurrent managers, the real server.
- A screen reader (the status line after Undo; Tab inside the sheet).
- Remote branches and other machines for edits in the six files.
- The controller `grooming_mark.py` (I rely on `grooming.py`'s docstring and 01c's line references for the row lock and the cancel rules).
- `compliance-feature-map.md` and `security-compliance-baseline.md` (the spec's section 16 has the sub-analysis; I did not re-read the baseline).
- Whether a table-cell `.btn` changes badly under the wrap rule (R6).

## 14. What I ran (all read-only)

`git fetch origin`; `git rev-parse`, `git rev-list --count`, `git diff --stat`, `git diff` and `git log` between `11035b63e` and `origin/dev`; `git show origin/dev:<path>` into the session scratch folder; `git grep` (counts above); `git log --cherry-pick --right-only` over 379 local branches; `git status --porcelain` over 130 worktrees; `wc -c` and `gzip -5` on `portal.js`. No file in the repository was edited, and no worktree was created. The one file written is this document.

---

## 15. Strategy gate — Surbhi's decisions (16 Dec 2026)

She said: "yes to all recommendations, start building slice 180".

- D1 yes: the card goes straight after the stats row, before Role and KRAs.
- D2 yes: the phone `.btn` rule goes in `panels.css` after line 233, inside the phone media query, wrap only (`white-space:normal; max-width:100%`), no centring. Screenshots at 360 and 195 px of 8 pages, Approvals and Team View included.
- D3 yes: the business analyst corrects AC-42 and §6b (ceiling 0) and AC-53 / OPS-R11 (a string only the new code has).
- D4 yes: the slice 180 documents are committed locally as the first commit on the slice branch. Pushing stays her word.
- D5 yes: one guarded line in `switchPanel` drops the card state.
- D6 keep: the `count` key stays in `grooming.today()`.
- D7 yes: the browser script stays out of the repo; results only, in `04`.
- D8 yes: the engineer builds on its own containers and site, not `hrlocal-bench`.
- DevOps OPS-S1..S12 accepted. 180 is not in Release A; it rides B if tested on dev in time, else alone after B. No main push or night window into 30 Dec–2 Jan.

Approval covers the local build only. No push, no deploy.
