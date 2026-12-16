# 180 - Test report (`/slice-build` step 4)

Tester: test automation engineer, 16 Dec 2026. Local only. Nothing pushed, nothing deployed, nothing touched on dev or production.
Code under test: worktree `/Users/mac/hr-app/.claude/worktrees/180-manager-phone-actions`, branch `slice/180-manager-phone-actions`, started at `6c8f594e2` (the engineer's last commit), now plus my four test-only commits. Based on `origin/dev` f16977dbc. **One commit has come into `origin/dev` since** (`e33b3f6dc`, ALV-684, one loans test file `test_advance_opening_174.py`). It touches nothing in this slice. I did not rebase onto it.
Python stack: containers `a180-bench`, `a180-db`, `a180-redis`, site `a180.local`. The bench mounts an export of this branch from the scratchpad. I checked it is byte-identical to the worktree (`diff -rq`, no differences) before running. The site schema was built by the engineer from `origin/dev` code with `install-app` (no schema change in this slice). Containers were started by me and are stopped again at the end.
Labels: **Ran it** (I ran it and read the output), **Proven** (watched red without the guard, green with it), **Inferred**, **Not checked**.

## 0. Verdict: **PASS**

- No P0 or P1 defect found. No AC fails in the tests I ran.
- Two things are **not proven by me** and stay open: the three after-release ACs (53, 56, 64) and the timing on dev (OPS-R1c). Both need a release or Surbhi's word. See section 5.
- Two small gaps in the engineer's tests (AC-58, AC-14/48) are closed, plus four I found (AC-13 at draw, employee on load, AC-31, AC-37). Section 3.
- The machine was busy when the first full DOM run started (load average about 12). It passed anyway. Runs 2 and 3 are in section 2.

## 1. What I ran (all **Ran it**)

| Run | Command | Result |
|---|---|---|
| Python, new server tests | `bench --site a180.local run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_grooming_card_180` | Ran 13, OK |
| Python, 066 | `... test_grooming_066` | Ran 65, OK (plus 1 test from the helper it imports, OK) |
| Python, 066 cap | `... test_grooming_cap_066` | Ran 42, OK |
| Python, security ceiling | `... test_portal_security_010` | OK (45 + 5, as the engineer saw) |
| Python, menus | `... test_nav_consolidation_060` | Ran 20, OK |
| DOM test for this slice | `node alvoraa_portal/tests/portal_grooming_card_180_test.js` | **96 checks, 0 failed** (the engineer left 84; I added 12) |
| Full DOM runner, 1st | `node scripts/run_dom_tests.js`, load average 12.6 at start | **63 run, 0 not run, 0 failed** |
| Full DOM runner, 2nd and 3rd | same, load about 4 | see section 2 |
| Count gate | set `EXPECTED_BROWSER_TESTS` to 62, run the runner | stops at once: "There are 63 DOM tests and this script expects 62" (OPS-S5, **Proven**), then restored |
| Static checks | `check_undefined_js.js`, `check_portal_handlers.js`, `check_tag_balance.py`, `check_design_system.py` | all clean |
| Real Chrome pixel pass | `b180.js` with `MODE=ac` (the engineer's script, kept outside the repo, D7) | **25 PASS, 0 FAIL**, including AC-9 416 px (limit 420) and AC-71 286 = 286 |
| Page sweep at 360 and 195 px | `b180.js` default mode | 360 px: no overflow on any of the 8 pages except the Team View table in the stub (see note below); 195 px shows the sideways scroll the engineer logged as ALV-703 (scrollW 285) |

Note on the Team View `TABLE right=497` at 360 px: it is a Team View table in the sweep's stub page, not the tile page the AC-57/60 checks measure (those PASS with 0 overflow). **Inferred** to be the same pre-existing table the engineer saw before his change. **Not checked** against `origin/dev`.

Python is one run at a time, one container, nobody else on `a180`. DOM runs need no database.

## 2. DOM runner repeats (the engineer saw `portal_review_wizard_097b1_test.js` hang once under load)

Run 1 (busy machine) passed, 63/0/0, and `portal_review_wizard_097b1_test.js` ran and passed in it. Run 2 passed, 63/0/0. Run 3 (after my last test change, nothing else of mine running): see the last line of this section.

Run 3 (after my last test change; no other session's Python or DOM run of mine running, machine load average about 4 to 5, so not fully idle): **63 run, 0 not run, 0 failed**, and the 097b1 test did not hang. Run 2 started before my last two test additions, so run 3 is the one that counts. Answer to the question asked: the 097b1 hang did not repeat in any of three full runs. **Inferred:** it is load-sensitive, not a fault of this slice. **Not proven.**

## 3. Tests I added or strengthened, each watched failing for the right reason

All are in `alvoraa_portal/tests/portal_grooming_card_180_test.js`. Each was committed first, the guard undone in the code, the test run, the code restored with `git checkout -- <that one file>`, and run again green. No file edited on any other path.

| Test | What it proves | Break (guard undone) | Red | Green |
|---|---|---|---|---|
| **AC-58, every state** (engineer left this unbroken and thin: only the heading and the button) | A translator that records what it is asked. The sentences of 6 states (can mark, marked by you, marked by HR, not clocked in, load failed, Find a person no-match) must each have gone through `window.__`. | Four strings typed raw: `Undo`, the not-clocked-in sentence, `Try again`, the Find-a-person no-match | 5 fails, each naming the sentence not translated. The engineer's old heading test **still passed** under the same break, so it could not have caught these (that is the gap) | 91/0 |
| **AC-14 / AC-48** (card calls; engineer left unbroken) | One scorecard, one today, one month call per card | `gcOpen(empId)` called twice | 1 fail, `got [1,2,2] want [1,1,1]` | green |
| **AC-13 / AC-48 at draw** (new) | Drawing Team View itself asks for no grooming. The old test reset its call list before typing, so a call at draw time went unseen | A `grooming.today` call put in `renderTeamData` | Under the old test: **0 fails (the break passed)**. Under the new check: `got 1 want 0` | green |
| **Employee persona on load** (new) | A person with no team: portal load makes no `today` or `month` call, no card, no old grooming list, no Find box | A `today` call added at page load; `tv-find` forced visible | 1 fail (`got 1 want 0`); and AC-12 fails for the Find box | 94/0 |
| **AC-31** (new, no test existed) | Choosing Other with no words: "Write what was wrong first.", focus on the words box, counter "0 of 100 characters", nothing sent | The Other-needs-words check switched off | 1 fail | green |
| **AC-37** (new, no test existed) | A server refusal shows the server's own sentence in the sheet, the sheet stays open, no marked state | The refusal sentence replaced by the offline sentence | 1 fail | 96/0 |

## 4. Traceability

"E" is the engineer's own test; **Proven (E)** means the engineer's break-test table in `03-implementation-notes.md` section 5 shows it going red; I read that table but did not repeat those breaks. "Ran" means I ran the test green. Files: `PY` = `test_grooming_card_180.py`, `JS` = `portal_grooming_card_180_test.js`, `066` = `test_grooming_066.py`, `066js` = `portal_grooming_066_test.js`, `CH` = real Chrome script.

### Acceptance criteria

| AC | Proof | State |
|---|---|---|
| 1, 2 | JS (AC-1, 2 checks: no `gm-today`, no `today` call on Whole team) | Ran. Break `gm-today` back: Proven (E) |
| 3 | JS (chips before bar) + CH (202 / 585 px at 50, 80, 100 reports) | Ran; Proven (E) for order |
| 4 | **No direct test in this slice.** Chip words and red/amber classes are old code, not edited by the diff apart from order. Covered only by older held-team tests (`portal_held_team_086_test.js` ran green in the runner) | **Gap, P3.** Inferred fine because `trChips` is untouched; not checked line by line |
| 5, 6, 7 | CH: 44 px, 24 px at 1280, Back 44 px, three badges 7.47 and 8.97:1 | Ran (25 PASS). Not in CI (D7) |
| 8 to 12 | JS Find a person checks; CH for AC-8, 9 | Ran; Proven (E) for case, chips, box emptying |
| 13 | JS (words, no `today` call while typing and **now at draw**) | Ran; Proven by me (section 3) |
| 14 | JS | Ran; **Proven by me** |
| 15 to 25 | JS, one check per state, plus review blocks replace the body (AC-24/25) | Ran. Placement test Proven (E) |
| 26, 38 | PY (4 tests: direct only, leaver, no manager, other manager) + JS (no card unless this person's id is named) | Ran; Proven (E): bare-name, id-less card, loosened `show` |
| 27, 28, 29 | JS (loading, load failed + retry, month lost) | Ran. Not break-tested by anyone: **Inferred** |
| 30, 32, 33, 34, 35, 36 | JS (sheet path, focus, payload with id, undo, midnight, offline) | Ran. Not each break-tested: **Inferred** from the payload equality checks |
| 31, 37 | JS, new | Ran; **Proven by me** |
| 39 | PY + JS (two Rohit Khans) | Ran; Proven (E) |
| 40 | JS (late reply) | Ran; Proven (E) |
| 41 | JS (escaping, 2 cases) | Ran; Proven (E) |
| 42 | `066` 65, `cap_066` 42, `test_portal_security_010` 45+5; `git diff origin/dev -- grooming.py` is the one `not_in.append` line; no new `@whitelist`/`allow_guest`/`ignore_permissions` in the non-test diff (grep, nothing found) | Ran; the 066 shape change is Proven (E) |
| 43 | PY (key set, `not_in` shape) | Ran; Proven (E) |
| 44 | PY (mark tells the person, undo keeps the record, no-login needs the tick) | Ran. No break-test: **Inferred** (existing 066 behaviour) |
| 45 | JS (storage, history, console spies) | Ran; Proven (E) after the spy fix |
| 46 | PY (Guest refused on the three calls) | Ran; Proven (E) |
| 47 | JS (old reply, strings) | Ran; Proven (E) with the name-match break |
| 48 | JS | Ran; Proven by me |
| 49 | PY (query counts equal at 13 and 93 reports) | Ran; Proven (E) (113 vs 33) |
| 50 | Engineer's numbers: pair p95 136.9 ms, `today` 116.4, `month` 134.1, 100 reports, 30 runs | **Not re-measured by me.** Not checked. OPS-R1c on dev needs Surbhi's word |
| 51 | **Ran it** `gzip -5`: before 1,662,326 raw / 455,254 gz; after 1,669,651 / 457,691. **+7,325 raw, +2,437 gz** (limit about 10 KB) | Ran |
| 52 | `git grep` for `gmToday(`, `gmCard(`, `gmRow(`, `gmOpenRaise(`, `gmOpenToday(`, `gm-today`: none in `.js .html .css`; both check scripts clean | Ran |
| 53 | Needs a release. Local file check: new strings 1 and 1, `gmPaintToday` 0 | **Not automated, after release.** Local string check only |
| 54 | Cache header read by the engineer with curl; JS spy for storage | Header **Not checked by me** (no login on the stack). Storage: Ran |
| 55 | `git diff origin/dev --stat -- deploy` empty | Ran |
| 56 | Needs a release | **Not automated** |
| 57, 60 | CH: 8 pages and the card, 0 overflow, taps 44 px (team @195 smallest 62) | Ran (25 PASS). `check_contrast_rendered.py` needs Playwright, which is not installed here: **not run**. Check `check_design_system.py`: Ran, OK |
| 58 | JS | Ran; **Proven by me** |
| 59 | Regression, old code not edited. No 180 test. The 097b/096 held-send tests ran in the runner | **Inferred**, gap P4 |
| 61 | Designer check against prototype | **Not automated.** See section 6 |
| 62 | PY (move to new manager) | Ran. No break: **Inferred** |
| 63 | No test. Same code path as every card (the rule has no team-size input) | **Inferred**, gap P4 |
| 64 | Needs a release (a watch count) | **Not automated** |
| 65 | `git diff` of added non-test lines grepped for "of 3", "remaining", "target", "uneducated", "illiterate", "cannot read": none. JS also asserts no "of 3/left/remaining" on the card | Ran |
| 66 | JS: hr-viewer month still draws manager words, no rupee, no Record button | Ran |
| 67 | Server refusal for a leaver: PY `test_ac38_a_manager_who_left_gets_show_false`; the card draws only on `show === true` (JS) | Ran (by test names; **Inferred** for the Team View half, no separate test) |
| 68 | PY `test_ac38_sec1_only_a_direct_active_report_in_a_company_with_the_rule_on` (name read, body not re-read) + JS (`show:false` draws nothing, Find still works) | Ran. No single test for both halves: **Inferred** |
| 69, 70, 71 | JS + CH (286 = 286) | Ran. The 300 px oracle is gone, spec changed |
| 72 | JS (server sentence, quiet grey, no button) | Ran |

### Security, privacy, operations

| Item | Test | State |
|---|---|---|
| SEC-1 | PY AC-38 tests; JS AC-26/38, `show === true` | Ran; Proven (E) |
| SEC-2 | `066`, `cap_066`, `test_portal_security_010`; one-line diff | Ran |
| SEC-3 | PY and JS two-Rohit tests | Ran; Proven (E) |
| SEC-4 | JS late reply, older answer | Ran; Proven (E) |
| SEC-5 | JS escaping | Ran; Proven (E) |
| PRIV-1 | PY key set; `₹` absent | Ran; Proven (E) |
| PRIV-2 | JS: no `today` on Whole team, Team View draw, typing, **employee load** | Ran; Proven by me |
| PRIV-3 | PY mark and undo notices | Ran |
| PRIV-4 | JS storage, history, title, URL spies | Ran; Proven (E) |
| PRIV-5 | JS console spy; diff grep for `console.`, `log_error`, `logger(`, `localStorage`, `sessionStorage` in added non-test lines: none | Ran |
| 01c Q1, Q2 (no card for HR or effective manager) | AC-38 tests | Ran |
| OPS-R1 / R1c | Engineer's numbers only | **Not re-measured; dev timing needs Surbhi's word** |
| OPS-R2, R4 | AC-38, AC-39, AC-43 | Ran |
| OPS-R3 | AC-49 | Ran; Proven (E) |
| OPS-R5 | AC-51 numbers above | Ran |
| OPS-R6 | AC-52 | Ran |
| OPS-R7 | AC-57 (CH) | Ran. The three accepted button changes are Surbhi's decision (16 Dec) |
| OPS-R8 | AC-54 | Header: engineer only. Storage: Ran |
| OPS-R9 | Guest test; no deploy file changed | Ran |
| OPS-R10 | AC-29 | Ran |
| OPS-R11 | AC-53 | After release |
| OPS-R12, R13 | AC-56 | After release |
| OPS-R14, S10 | AC-47 | Ran; Proven (E) |
| OPS-R15, S1, S1a, S2, S11, S12 | Release-plan rules (order on dev, blackout, rollback tag, migrate output) | **Not automated: for the release step.** Note: `e33b3f6dc` is now on `origin/dev` ahead of this branch; rebase before any push |
| OPS-S3, S4 | After release, on dev | **Not automated** |
| OPS-S5 | Count gate shown to fail at 62 (section 1) | Proven by me |
| OPS-S6 | One-line diff; ceiling 0; `066` test updated | Ran |
| OPS-S7 | CH, 8 pages, 360 and 195 | Ran |
| OPS-S8 | Browser script kept outside the repo, by decision; I re-ran it and it passes | Accepted trade-off |
| OPS-S9 | Own containers; base image not checked against the dev tag | Not checked |

## 5. Persona journeys against prototype v3

| Persona | What I traced | Result |
|---|---|---|
| **Branch head (manager)** | Team View: Find a person, no-match words, tile; card for a direct report in each of 16 states (clock-in, marked by you, by HR, limit, raised, review pending and recorded, contract, no login, not clocked in, loading, failed); mark, undo, raise paths with focus | Matches the spec and the v3 words in the DOM tests; the layout figures come from real Chrome (25 PASS). I did not open the visual prototype side by side (AC-61): **not automated** |
| **HR Manager who also manages** | Month reply says `hr`: card still gets the manager wording, no rupee, no Record button (AC-66); a tile that is not her direct report: no card (AC-38); the HR capped line and its no-match words (AC-69, 70) | Ran |
| **Employee (must see nothing new)** | Portal load: no grooming call, no card, no old list, Find box hidden (new test). Server: a person who is nobody's report gets nothing (PY). The neutral badge colour and the wrap on `.btn` are the only changes that reach an employee, covered by AC-7 and AC-57 | Ran |

## 6. Not automated, and why (human checklist)

1. **After release** (AC-53, 56, 64, OPS-R11/R12/R13, S3, S4): need a release. Owner: Surbhi, at the dev step.
2. **Timing on dev** (AC-50 / OPS-R1c): the engineer measured 136.9 ms pair p95 on his own stack. I did not repeat it. Dev is Surbhi's word.
3. **Cache-Control header** (AC-54): engineer's curl only. I had no login on the stack to repeat it. A short Python test could pin it; I did not add one (acceptable simplification for now, P4).
4. **Screen reader** (AC-33 "announced"): the status line is one persistent `role="status"` element (asserted). Whether a real screen reader speaks it is not checked.
5. **Prototype side by side** (AC-61), **contrast tool** (`check_contrast_rendered.py` needs Playwright, not installed): a human or designer pass.
6. **Old browser tab against a new server** (EC-15) in a real tab. The DOM test covers the new tab against an old server only.
7. **Real tenant data** in the browser: the Chrome pass used made-up data with the server stubbed. Button width changes may differ on real names. Not checked.
8. **Pre-existing 195 px sideways scroll** (ALV-703): logged, outside this slice.

## 7. Defects found

None open at P0 or P1. Test gaps found and closed: AC-58 (thin), AC-14/48 (unbroken), AC-13 at draw (could not fail), AC-31 and AC-37 (no test), employee persona on load. Gaps left: AC-4 chip classes (P3), AC-59 and AC-63 (P4), no pin for the AC-54 header (P4).

**Fixtures:** the engineer's DOM fixtures are stubs for the server by design (the DOM test proves the screen). The Python fixtures create employees the way `test_grooming_066.py` does. I found no fixture that differs from what the real tenant has. The note in `03` about 41 leftover marks on `a180.local` was a leak from the engineer's timing seed, not from the tests.

## 8. Subtract pass

I looked at my six additions for anything the existing tests already say. The AC-58 per-state checks are one helper called six times (no new framework). I removed nothing from the engineer's tests; the old heading-and-button AC-58 check stays as the visible-text check, which the recording test does not do. I added no helper file and no fixture factory.
