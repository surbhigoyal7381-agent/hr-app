---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 04-test-report
author: hrms-test-automation-engineer (independent round)
date: 2026-12-22
risk tier: 1
tested (round 1): worktree .claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions, HEAD 545cf0a9 plus one test added by this round. origin/dev fetched at the start and at the end of the sitting: e6b5af8e, the commit the branch sits on. Dev did not move.
---

# 04 · Test report

## ROUND 4 (final pre-dev run after rebase onto origin/dev 76290e84, HEAD 973c9ddf, 23 Dec 2026): PASS, no defects found

**Good news first.** Every server module is green on a fresh empty site, the DOM run is 78 / 0 / 0, and the three browser items read right. Not run: the six CI parts (too slow here, see below).

### What ran
- **Stack (Ran it):** own `a197-bench` + `a197-redis` on the existing `a194net` network (no new address pool needed), own volume `a197-sites` (worktree `alvoraa_portal`, `alvoraa_goals`, `hrms` mounted; `sites/assets/alvoraa_portal` pointed at the worktree `public/`). Database in `a194-db` (a separate database). New site `ci197.localhost` built the way CI builds one: `new-site`, then install erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, then `allow_tests true`, `throttle_user_limit 1000`. **Empty site: yes** (nothing seeded before the tests). Schema from this branch (which now includes slice 199). All of it removed at the end (site dropped, three containers, volume). `a194-*` left running, untouched (3 containers).
- Command, one module at a time: `bench --site ci197.localhost run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`.

| Module | Tests | Result |
|---|---|---|
| test_absent_197_access / budget / call / footprint / note / report | 4 / 1 / 26 / 4 / 5 / 3 | all OK (43) |
| test_absent_194_access / own_line_and_budget / rules / setting | 14 / 7 / 19 / 6 | all OK (46) |
| test_company_checks_199 | 38 | OK |
| test_leaver_report_089 / _qa | 47 / 10 | OK (57) |
| test_frame_endpoint_registry_034 | 9 | OK |
| test_approvals_099 | 26 | OK |
| test_inbox_counts_034 (two summaries: 17 and 2) / test_inbox_parts_042 | 19 / 32 | OK (51) |
| test_portal_call_paths / test_admin_call_paths | 7 / 13 | OK (20) |
| **Total** | **328** | **328 OK, 0 failed, 0 skipped** |

- **DOM (Ran it):** `NODE_PATH=/Users/mac/hr-app/node_modules node scripts/run_dom_tests.js`: **"DOM tests: 78 run, 0 not run, 0 failed"** (no link made in the repo). The first attempt was moved to the background by the tool and I started a second run; both finished clean, I report the second.
- **CI parts (`scripts/ci_test_part.py`): NOT RUN.** It hard-codes the site name `test_site` and runs a sixth of the 441 test files (about 20+ minutes a part). I did not build a second site under that name. Every module named in the brief was run end to end by hand instead (table above). The other six-part files are **not checked** by this round.
- **Break-tests:** none re-done, no code changed since round 3 except CSS in `panels.css` (commit 67a06cfc) and the DOM test. **Not checked.**

### Browser (Ran it; Chrome on this Mac, real 1440-wide window; made-up people only; seed is the scratch script from round 3, outside the repo)
| Item | Result | Numbers |
|---|---|---|
| Success sheet, single **Done** button (HR, Mark left on UIAnil) | **Seen, as drawn** | Button 528 x 48 px; its container 528 px; sheet 560 px. So it fills the sheet width. Heading "UIAnil Test is marked as left", green "Done" tick, last working day and settlement line. |
| Manager's Left? sheet, **Not now**, light | **Seen** | 261 x 48, dark text on white, 1.5 px border (201,195,185), contrast 14.87:1. |
| Same, dark (`data-theme="dark"` on the page root, measured after the 0.8 s colour change) | **Measured, fixed** | text (240,237,232) on (34,30,27) = **14.17:1** (was 2.12). Button keeps a visible border (70,64,57). |
| 089's own leaver form (Team View, UIHari's scorecard, top-bar exit icon), light | **Seen, looks right** | Two equal buttons side by side, "Not now" 261 x 48 white with a thin grey border and dark text; "Report that UIHari left" 260 x 48 solid near-black with white text. Date box focused. The new rule gives "Not now" a visible grey outline; nothing is cut off or misaligned. |
| Slice 199 HR Analytics tab (HR "UIHr") | **Renders** | Page loads with its tiles (19 active employees, 63 days absent, department and gender panels). A message pops up: "Date 2026-12-23 is not in any active Fiscal Year for S042 Wave Two Company". I take it to be the empty site (the fixture company has no Fiscal Year for today); **inferred, not proven**, and I did not check it against a real tenant. Not 197's code. |

One thing I tripped over, not a defect: the seeded users were forced to the Set Password page at first sign-in; I set `last_password_reset_date` on the two made-up users to get past it. The Mark left form now also needs the "written notices were sent" tick (slice 197's own rule), so a test script must tick it.

### Defects
None new. P2 from round 3 (manager's Not now unreadable in dark) is **fixed and measured**. The P4 notes from round 3 stand unchanged (left menu stays light in forced dark; `.tv-toast` z-index under the form), **not re-checked**.

### Not checked
The six CI part runs; break-tests; screen reader; the dark look of the success sheet's Done button (not measured this round); the HR Analytics warning on a real tenant.

### Verdict
**Pass.** 328 server tests and 78 DOM tests green on an empty site built the CI way; the three browser items measured and seen. Not a release approval; deploy is the user's call.

---

## ROUND 3 (fix round 3, HEAD da16e520, 23 Dec 2026): PASS with two small known defects. The round-2 P1 is fixed.

**Good news first.** From **See all**, **Mark left** (HR) and **Left?** (manager) now open their form on top of the sheet, at 1440, 390 and 360 wide. Dark contrast is fixed on every item that was listed, with one exception on the manager's sheet (P2 below). Nothing in the 089 form or the document viewer broke.

### What ran
- **Stack (Ran it):** my own `a197-bench` + `a197-redis` on the existing `a194net` network, my own volume `a197-sites` (worktree `alvoraa_portal`, `alvoraa_goals`, `hrms` mounted; `sites/assets/alvoraa_portal` linked to the worktree `public/`, so the browser got this branch's JS and CSS). New site `ci197.localhost` built from scratch (erpnext, hrms, alvoraa_portal, alvoraa_goals, crm), database in `a194-db` (a separate database). `a194-bench` and every other stack was left running and untouched. **Removed at the end:** both containers, the volume, and the site (`bench drop-site`). No new docker network, so the address-pool problem did not arise. Schema is from this branch.
- **Python (Ran it)**, `throttle_user_limit 1000` set: `test_absent_197_call` **26 tests OK** (one more than round 2: the engineer's new log-line test); `test_absent_197_note` **5 OK**. The other 197 and 194 modules were not re-run: round 3 changed only the log line in `absent_without_leave.py`. **Not checked.**
- **DOM (Ran it):** `node scripts/run_dom_tests.js` (jsdom via a temporary link to the main checkout's node_modules, removed): **"DOM tests: 77 run, 0 not run, 0 failed"** (the 197 file shows 84 assertions passed, 0 failed).
- **Break-tests:** I did not re-break the new tests. The engineer reports red-first runs. **Not checked by me.**
- **Browser (Chrome on this Mac, one connected browser, macOS):** the real window is 1440 wide, so 1440 is the real window. 390x844 and 360x780 are same-origin iframes (Chrome would not shrink the window), so media queries do see the narrow width. Made-up people only: UIAnil...UIIndu (9, all with a login), HR "UIHr", manager "UIMgr". Dates are the real 23 Dec 2026 (the seed uses days up to yesterday). Date box was filled by script events; every press, sheet and answer is the real page. Real key presses used for Escape and Tab.

### Items
| Item | Result | What I saw (numbers measured) |
|---|---|---|
| **P1: form on top, HR, 1440** | **Seen, fixed** | `elementFromPoint` at the centre of the date box and of both form buttons returns the form's own elements. Form scrim z 1310, See all 1300. Date box 528x48 at x 456. |
| P1, HR, 390 and 360 | **Seen, fixed** | Date box and both buttons are the top element, sheet fills the width, no sideways scroll. |
| P1, manager "Left?", 1440 / 390 / 360 | **Seen, fixed** | Same check, all on top; form title "UIFarid Test left?", buttons "Not now" and "Report that UIFarid left". |
| Escape closes only the form | **Seen** (real key) | Form gone, See all still open, focus on the row's Mark left button. |
| Focus on opening See all | **Seen** | On the sheet's **Close** button (was the page body). |
| Tab trap | **Seen** (22 real Tabs) | Focus never left the See all sheet. Shift+Tab not pressed. |
| Focus return after Done | **Seen** | Done pressed with See all open: sheet redrew to 8 people, focus on its **Close**; See all still open. Escape then closed See all. (Done with See all shut: not re-walked this round; the DOM test covers it.) |
| Dark contrast (data-theme="dark") | **Measured** | Sheet title **14.17:1** (was 1.08). Date value **14.17** empty and filled (was 1.17), native picker `color-scheme: dark`. Cancel **14.17** (was 2.12). Tile Mark left **14.87 / 14.17** (was 2.12). "Done" tick label **7.38**, Done button 7.86, body text 8.97. Same numbers at 390. |
| Buttons as drawn | **Seen** | Tile buttons bordered, 34 px high at 1440, 44 px (79 wide) at 390 and 360. Form: Cancel (bordered) and Mark left compact, right-aligned (right edge at the sheet's right padding), 61 and 71 px wide, 48 high. |
| Success sheet | **Seen** | Heading "UIDev Test is marked as left"; then a green "✓ Done" label, then "Last working day Mon 14 Dec. Final settlement is due within 2 working days."; second paragraph "Marked by you on 23 Dec 2026. Wrong person? ..."; no repeated sentence. Employee list fell 9 to 8. |
| 089 leaver form elsewhere | **Seen** | Manager, Team View, UIHari's scorecard, top-bar exit icon: "UIHari Test left?" opens and is the top element; two equal 260x48 buttons (unchanged, as the engineer said); date focused; title colour is now the text token. |
| Other `.pfx` sheets | **Inferred only** | I made an empty `.pfx` host with a `.pfx-scrim` outside `#lv-host`: computed z-index **1170** (unchanged). I did not open the bulk-confirm or `acPfHost` sheets. **Not checked** visually. |
| Document viewer above everything | **Seen** | `mpfShowDoc` called with a made-up PNG while See all and the Mark left form were both open: viewer z **1400**, and it is the top element over the page centre and over the form's button. (Called the page's own function; I did not go through an employee's document list.) |

### Defects
1. **P2, manager's "Not now" is unreadable in the dark theme: 2.12:1.** The Left? sheet (opened from the manager's tile, and from the 089 scorecard) uses a plain `.btn` with grey text (rgb 82,82,82 on the dark sheet). The fix only re-coloured 197's own `.aw-form` and `.aw-btn`. Selector `.btn.aw-btn,.aw-form .pfx-acts .btn:not(.btn-primary)` at `alvoraa_portal/alvoraa_portal/public/css/ess/panels.css:3960`; the Left? sheet is built at `portal.js:~18014` (`class="btn"`, no `aw-form`). The same fault on 089's own scorecard entry pre-dates this slice, but the manager reaches it from 197's tile, so I count it as 197's. Light theme is fine. Fix is one rule for the 089 sheet's `.btn` (not `.btn-primary`).
2. **P4, dark theme only: the left menu and top bar stay light** when `data-theme` is switched on the live page (grey menu text on a light menu). Not on 197's surfaces; I did not check whether the app's own theme switch behaves the same. Not 197's.
3. **P4, inference:** `.tv-toast` is z 1300, so a toast raised while the Left? form is open (z 1310) would sit under the scrim. I saw no toast in any 197 flow. Not checked.

### Differences from the prototype still left
- Manager's Left? sheet: two equal-width buttons, not compact right-aligned (it is 089's sheet, the engineer left it on purpose).
- Sheet is 560 px at every size (prototype: full width on phone only); at 390/360 it does fill the width.
- Rows and tile still a few px taller than the prototype's (no store line in the seed, so not compared again this round).
- Words: sign-in clause "UIDev can no longer sign in, and phone check-in stops." is not in the prototype; the "Wrong person? In Desk..." sentence differs from the prototype's "Wrong person or date? Ask HR." (the code version is the approved one in the spec).
- The "Done" tick: as drawn now.

### Not checked
Screen reader (tree only in round 2), 200% zoom, Shift+Tab, `.tv-toast` over the form, the other six-part CI files, the break-tests. The seed script is a scratch file outside the repo (`/private/tmp/claude-501/s/491756322270/scratchpad/seed197.py`); it is not committed.

### Verdict
**Pass with known defects:** P2 above (fix before release or accept in writing; owner: engineer), P4 notes. Server tests and DOM tests are green. The round-2 P1 and P2/P3/P4 items are fixed in a real browser.

---

## ROUND 2 (final code, d8cce3c2, 22 Dec 2026): FAIL on one screen defect. Server and tests are green.

**Bad news first.** From the **See all** sheet, **Mark left** (HR) and **Left?** (manager) open their form *behind* the See all sheet. On a phone it is fully hidden; on a laptop only the bottom edge peeks out. The tester sees nothing happen. See all is the only way to reach the 4th person onwards, so most of the list cannot be marked. **P1.** Cause: the form's backdrop `.pfx-scrim` is z-index 1170 (`css/ess/panels.css:3494`); the See all overlay `.hm-ov` is 1300 (`panels.css:704`). Proven in the browser (`elementFromPoint` on the form's button returns the See all sheet) at laptop size, 360 px and as the manager. Not fixed (my brief); needs the engineer.

### What ran (Ran it)
- **Stack:** my own `a197-bench` (image `dev-52f54cf`, this worktree mounted, schema from this branch), `a194-bench` stopped for the sitting and **started again at the end**. New site `ci197.localhost`, built the way CI builds one (erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, `allow_tests`). origin/dev fetched first: e6b5af8e, the commit the branch sits on; it did not move; no rebase.
- **Empty site: yes at the start.** One note: the fixtures reuse any Company already on the site, and an earlier module (089) leaves one; so "no Company at all" held only for the first modules. Same as CI.
- **CI setting I missed first:** CI sets `throttle_user_limit 1000` (ci.yml:665). I forgot it, and `test_absent_197_call` (25 tests, 3+ users each, one class) hit Frappe's "Throttled" on 14 tests. After `set-config -p throttle_user_limit 1000` it passed. **Not a code defect, but the 197 call module only passes where that limit is raised** (CI does).
- Command, one module at a time: `bench --site ci197.localhost run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`.

| Module | Tests | Result |
|---|---|---|
| test_absent_197_access / budget / call / footprint / note / report | 4 / 1 / 25 / 4 / 5 / 3 | all OK (42) |
| test_absent_194_access / own_line_and_budget / rules / setting | 14 / 7 / 19 / 6 | all OK (46) |
| test_leaver_report_089 / _qa | 47 / 10 | OK (57) |
| test_frame_endpoint_registry_034 | 9 | OK |
| test_approvals_099 | 26 | OK |
| **Total** | **180** | **180 OK, 0 failed, 0 skipped** |

- **DOM:** `node scripts/run_dom_tests.js` (jsdom via a temporary symlink to the main checkout's node_modules, removed): **"DOM tests: 77 run, 0 not run, 0 failed"**.
- **Not run this round:** the other six-part CI files; the break-tests (code unchanged since round 1 except the engineer's fix commits, whose own tests pass). Both marked **not checked**.

### Browser pass (Chrome on this Mac, one connected browser, macOS; local site only; made-up people UIAnil...UIIndu, HR "UIHr", manager "UIMgr")
Phone sizes drawn as same-origin iframes 390x844 and 360x780 (Chrome would not shrink the window). The window itself was 1792 px wide, so the laptop size is also an iframe at 1440. Date typing was done with script events (the real date box did not take keystrokes from the tool); every press, sheet and answer is the real page.

| Item | Seen? | What I saw |
|---|---|---|
| See all sheet | **Seen** | Heading "Absent without leave", Close, all 9 names, a Mark left button on every row, reporter line on the reported row. Role `dialog`, aria-modal, labelled by its heading. |
| Success sheet | **Seen** | Heading **"UIChetan Test is marked as left"**; body "UIChetan Test is marked as left. Last working day Fri 11 Dec. Final settlement is due within 2 working days. Marked by you on 22 Dec 2026. Wrong person? In Desk, ..."; focus on **Done**; Done returned focus to the card heading and the count fell 9 to 8 (people). |
| Approved-leave refusal | **Seen** | "UIAnil has leave approved for a day after 11 Dec, so UIAnil is not absent without leave for those days. Cancel that leave first, or check the last day UIAnil worked. Nothing was changed." Red, wraps cleanly, nothing clipped, in a `role=alert` line. Employee still Active. |
| Dark theme (`data-theme="dark"`) | **Seen, defects** | Measured contrast: sheet title **1.08:1** (dark text on dark), the date value **1.17:1** (light text on the browser's white date box), **Cancel 2.12:1**, tile **Mark left 2.12:1**. Mark left (green) 7.86:1 and the red sentence 6.82:1 are fine. |
| 200% text | **Seen (stand-in)** | Chrome's zoom keys are not available to the tool, and the portal sizes in px, so root font-size does nothing. I used a 720x450 iframe (what 200% of a 1440x900 window gives). No sideways scroll, nothing clipped, sheet scrolls and its Mark left button is reachable, buttons 44 px high. **Inferred**, not real browser zoom. |
| Keyboard walk | **Seen, one gap** | Escape closes the See all sheet and focus returns to **See all 9**. Focus is trapped (24 Tabs: never left the sheet, cycled row, Mark left, row ... footer Close, header Close, first row). Mark left form: focus lands on the date box; Cancel returns focus to the row's button; Done returns focus to the card heading. **Gap:** on opening See all, focus is on the page body, not in the sheet (below). |
| Screen reader | **Tree only** | No real reader. Names: tile "Mark left: UIAnil Test", manager "Left? Report that UIAnil Test left", chip "Waiting for HR" is plain text (not a button); both forms are `dialog` + `aria-modal` + labelled by the heading; errors in `role=alert`. No live region on the success sheet (focus moves to Done, which reads the heading). Not heard by a person. |
| Tile height, 1440 | **Seen** | HR with one reported row: **346 px** (prototype 326). Manager: **326 px** (prototype 303). Rows 60 px (prototype 57), reported row 81 (70). Seed has no store text, so rows are two lines. |
| 390x844, 360x780 | **Seen** | Tile 505 and 517 px (HR), no sideways scroll, store text hidden on the tile, buttons 76x44, name button 59 to 111 px. Not comparable with the prototype's 682/704 (its rows carry a store line). |

### Differences from the prototype (none fixed)
1. **Form opens behind See all** (P1, above). The prototype shows it on top.
2. **Mark left / Left? buttons** are plain borderless grey text; the prototype draws bordered buttons.
3. **Sheet buttons:** Cancel and Mark left are two equal wide buttons; the prototype right-aligns two compact ones. The real sheet is a bottom sheet 560 px wide at every size (prototype is full width only on phone).
4. **Mark left sheet words:** "UIAnil can no longer sign in, and phone check-in stops." The prototype says "Anil's phone check-in stops." (The sign-in clause is new.)
5. **Success sheet:** body begins with the bold sentence "X is marked as left." again, under a heading that says the same; the prototype has a "Done" tick label instead and then the last working day.
6. **Approved-leave sentence** is new; the prototype has none.
7. Tile and rows 3 to 11 px taller than the prototype at 1440 (see table).
8. Colour: "See all" and links are the portal's green; the prototype's are its purple theme (the prototype is not the live theme).
9. Name shown in full ("UIMgr Test"): the brief says that is not a difference.

### Defects, ranked
| # | Level | What | Where | Label |
|---|---|---|---|---|
| 1 | **P1** | Mark left / Left? form opens behind the See all sheet and cannot be used from it | `public/css/ess/panels.css:3494` (`.pfx-scrim` 1170) under `panels.css:704` (`.hm-ov` 1300); opened by `awMarkOpen` `public/js/ess/portal.js:13133` and the Left? path | **Proven** (elementFromPoint, 3 cases) |
| 2 | P2 | Dark theme: the date value is invisible (browser white box, light text), the title is dark on dark, Cancel and tile Mark left are 2.12:1 | date box: no `input[type=date]` rule in `panels.css:3500` (only time/textarea); title: `.pfx-sheet h2` no colour (`panels.css:3496`); buttons: `.aw-btn` `panels.css:3955` uses plain `.btn` | **Proven** (computed colours). The title is the shared 089 sheet and was already this way; the date box and the tile button are 197's. |
| 3 | P3 | Opening See all loses focus to the page body, because `awFetch` redraws the sheet body at once and removes the button that was just focused. Escape and the Tab trap still work | `portal.js:13045` and `awSheetDraw` `portal.js:13034`; same code on origin/dev (checked) | **Proven**; pre-existing (194), more visible now that rows hold buttons |
| 4 | P4 | `test_absent_197_call` needs `throttle_user_limit` raised; fine on CI (ci.yml:665), fails on a plain local site | n/a | **Proven** |

Not checked: a real screen reader, real browser zoom, the dark See all sheet, a real finger on a phone, Safari/Firefox.

### Cleaned and put back
`a197-bench`, `a197-web` removed; site `ci197.localhost` dropped (archived inside the removed container); the python server on 8766 stopped; the node_modules symlink removed; Chrome tabs closed; **`a194-bench` started again** (Up). Nothing pushed. `hrlocal-*`, `alv642-*`, `vid100-*`, `e2e603-*`, `a176-*`, `a177-a191*` and `dtc194.localhost` untouched. Seed script (made-up people, a test password) lived only in the session scratchpad.

---

## ROUND 1 (earlier, kept below)

## Verdict: PASS WITH KNOWN GAPS (no defect found in the code)

Nothing I ran found a bug in the slice code. Three things are open and none is a code fault: the 2.5 s press limit (hers, re-timed on dev), the full six-part CI run (not done, see 2), and a few browser checks I could not finish (see 6).

## Bad news first

1. **My first full run was spoiled by me.** A six-part CI run I had started kept running after I thought I had stopped it, and a second run on the same site deadlocked 18 tests of 089. I threw that whole window away and re-ran every module alone, in one chain, after killing the old one. The numbers below are from the clean run only. The 089 module is green in the clean run (47 OK).
2. **I did NOT run the six CI parts end to end.** Part 1 alone ran for 25 minutes and was at its 172nd test when I stopped it (Mac load average 30 to 36 from other sessions). I ran every module from parts 1 to 4 that touches the changed files, by name (list in 3). Parts 5 and 6 hold none of the touched modules. **Not run: the other ~400 test files.** CI's own run is still the proof for those.
3. **The browser went away mid-test.** Half way through, the Chrome connection changed to a remote Windows browser that cannot reach this Mac's localhost. I got the phone and the main HR and manager flows done first (section 6). The See all sheet, the success sheet, dark theme and the prototype side by side were **not checked**.
4. **The press time cannot be judged here.** One real press from the browser took longer than the sheet's own 10 s limit while the Mac load average was about 30. The server had finished the job (Left, one note, login off). Her decision stands: re-time on dev after release.

## 1 · What ran, where

- **Stack:** my own `a197-bench` (image `dev-52f54cf`, the worktree mounted, nothing copied into a shared stack, database `a194-db`, redis `a194-redis`). `a194-bench` was stopped for the sitting and is to be started again at the end. `a197-web` (a web server with the worktree's JS and CSS) was mine, now removed.
- **Empty site, built the way CI builds one:** `ci197.localhost`, new site, then `install-app` for erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, `allow_tests`. **Yes, empty.** The 197 fixtures build their own Company (`ensure_company` through the 194 Kit). I grepped the 197 files and the 194 Kit for a "first Company" lookup: none. Schema came from this branch's code (installed fresh).
- **Run by me, clean, one at a time on `ci197.localhost`:** `bench --site ci197.localhost run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`.

| Module | Tests | Result |
|---|---|---|
| test_absent_197_access | 4 | OK |
| test_absent_197_budget | 1 | OK |
| test_absent_197_call | 20 | OK (19 of the engineer's and 1 I added) |
| test_absent_197_footprint | 4 | OK |
| test_absent_197_note | 5 | OK |
| test_absent_197_report | 3 | OK |
| test_absent_194_access / own_line_and_budget / rules / setting | 14 / 7 / 19 / 6 | OK |
| test_frame_endpoint_registry_034 | 9 | OK |
| test_leaver_report_089 / _qa | 47 / 10 | OK |
| test_portal_call_paths | 7 | OK |
| test_inbox_parts_042 | 32 | OK |
| test_approvals_099 | 26 | OK |
| test_employee_write_fields_alv266 | 23 | OK |
| test_install_hooks_parity / test_admin_call_paths | 4 / 13 | OK |
| **Total** | **254** | **254 OK, 0 failed, 0 skipped** |

- **DOM:** `node scripts/run_dom_tests.js` (jsdom 27.1.0, borrowed through a symlink to the main checkout's node_modules, removed again): **"DOM tests: 77 run, 0 not run, 0 failed"**. The 197 file alone: 71 checks.
- **The "known red" `test_approvals_099` did NOT reproduce.** It passed 26/26 on the empty site at this HEAD, and 26/26 at the base (origin/dev e6b5af8e, run in a throwaway worktree on a second site, since removed). The two failures the engineer saw are therefore specific to the old `test_site`, not to this slice and not to a fresh site. Cause: **not checked**.

## 2 · What I changed in the tests

- **Added `test_lone_hr_marks_directly`** (AC-34, no test existed). A lone confirmer's own report is refused ("Nobody can confirm this yet"), so they hold no open report, and the direct mark then works. Needed one thing the engineer's fixtures do not do: earlier tests in the class leave the confirmer role on their own HR users, so a "lone" confirmer was not alone. The test takes the role from everyone else first (rolled back with the class). Break-test: with `_recipients` forced to find a recipient, the test fails "PermissionError not raised" (right reason). Passes without the break.
- **Tried and deleted `test_manager_cannot_save_left_himself` (AC-60).** I broke the ALV-266 hook in-process and the test stayed green, because stock Frappe permissions refuse a manager's save first. It asserts framework behaviour, so per the no-over-engineering rule it is gone. AC-60 stays covered by the existing ALV-266 tests (266: 23 OK, manager sets Status Inactive is refused).
- Subtract pass: nothing else removed. The engineer's 36 tests all name an AC.

## 3 · Break-tests (watched fail for the right reason, restored)

All done in-process (a script piped on standard input, no file edited). Both numbers each time.

| Rule | How broken | With fix | Without fix |
|---|---|---|---|
| **AC-62 role removed after the page loaded** | `_is_confirmer` made to remember its first answer per user | `test_confirm_role_is_read_each_time` OK | FAILED, "PermissionError not raised" at the press after the role was removed |
| **AC-34 lone HR** | `_recipients` forced to return a recipient | OK | FAILED, "PermissionError not raised" (the report was wrongly accepted) |
| **SEC-7 / AC-47 / AC-44 the lock: two presses at once** | two real database connections (two processes, started on a shared clock, each held 2.5 s inside the call to widen the race); then `for_update` dropped from the Employee load | **A: OK. B: "BREsha is already marked as left."** Final: Left, 1 note | **A: TimestampMismatchError** ("has been modified after you opened it"), B: OK. Final: still one Left, one note |
| AC-60 manager REST save | ALV-266 hook forced to allow | n/a | stayed green, test deleted (above) |

What the lock break shows, plainly: **the lock is not the only thing stopping a double Left.** Without it Frappe's own "modified since you opened it" check still keeps the data right (one Left, one note). What the lock buys is the clean sentence, "already marked as left", instead of a raw system error. So the lock is correct and worth keeping, but a double press could not have written two notes. This is a **scripted run, not a repo test** (it needs two real connections and committed data). Both people were without a login, so the mid-save sign-out commit was not part of it.

The engineer's 15 break-tests (notes, tick, scope, read-back and so on) I did **not** repeat. I read the code each one guards and the in-process breaks I did run work the same way, so I trust the method, but those 15 are **inferred, not re-proven by me**.

## 4 · Traceability

"Auto" = a test in the repo that ran green in 1. "Manual" = in section 6 or the human checklist.

| AC | Proof | Result |
|---|---|---|
| 1, 2, 3, 5, 8, 9, 10, 15 to 29 (screen) | `portal_absent_197_test.js` (71 checks) | pass |
| 1 (44 px), 10 (no `min`), 8, 9 | browser, phone 390 and 360: Mark left and Left? buttons 44 px high, date input `min` null, empty date, "Give the last working day as a date." | **seen live** |
| 4 | `test_manager_row_reported_flag_only`; browser: Bina shows "Waiting for HR", no button | pass, seen live |
| 6 | covered by AC-30 | pass |
| 7 (tile height at 360, 390, 1440) | measured 360: 517 px, 390: 505 px (HR, 3 rows, store hidden, with one reporter line). Prototype figures are for other data, **not comparable**; 1440 height **not measured**; no sideways scroll at 360 and 390 | partial |
| 11, 12, 13, 14 | `test_absent_197_report` (3) + 089 (47, 10) | pass; 11 seen live |
| 15 | `test_button_only_for_confirmers`; browser: HR User (not a confirmer) has no buttons and `can_mark_left` false | pass, seen live |
| 16, 17 | `test_hr_row_reporter_line_and_nobody_else_gets_it` (peer HR User, manager and other-company HR get no key); browser: reporter line on HR row only | pass, seen live |
| 18 | `test_flat` (same statements for 2 and 6 people, HR and manager) | pass |
| 19 | JS test; browser: store text hidden on the tile at 390 and 360, shown at 1512 | pass, seen live (See all sheet not checked) |
| 20 | `test_hr_view_wins` | pass |
| 21 | DOM test (no age, no count) | pass |
| 22 to 29 | DOM test; browser: title, empty date, tick, sentence, the three server refusals, "Marking left…" and disabled, 10 s give-up with the honest sentence | pass; success sheet (26) **not seen live** |
| 30 to 33, 35 to 40, 41, 43, 45, 46 | `test_absent_197_call` (20) | pass |
| 34 | `test_lone_hr_marks_directly` (new) | pass, break-tested |
| 42 | the generic crash path: `test_nothing_personal_in_logs` and the DOM "hostile sentence is text" | pass |
| 44, 47 | the race script (section 3) plus `test_second_press_says_already_left` | **pass, scripted (not a repo test)** |
| 48 to 52, 56 | `test_absent_197_note` (5) | pass. **51 is a proxy** (see below) |
| 53, 58, 64, 66 | `test_absent_197_footprint` (4); 66 also read back on a fresh install: the Company field's description ends with the new sentence | pass |
| 54 | `test_silent_revert_is_caught` | pass |
| 55 | `test_happy_path_and_what_a_left_save_does`; browser: a real press left the login disabled, status Left, one note, and the ui197 count of "Left with an enabled login" was 0 | pass, seen live |
| 57 | existing 089 | pass |
| 59, 63 | `test_who_may_not` (7 callers), `test_confirm_role_is_read_each_time` (broad role) | pass |
| 60 | existing ALV-266 tests | pass (no new test, see 2) |
| 61 | existing 089 | pass |
| 62 | `test_confirm_role_is_read_each_time` | pass, **break-tested now** |
| 65 | measured, **not met on this Mac, not judgeable** | open, hers |
| 67, 68 | release record; `00-impact-analysis.md` section 3 (not re-read by me) | after release / not re-checked |

**AC-51 is still a proxy** (the Left and the note are already written at the moment ERPNext switches the login off). A real mid-save hook failure after a sign-out was not forced. Untested control, labelled.

### SEC, PRIV, OPS

| Item | Proof |
|---|---|
| SEC-1 only confirmers | `test_who_may_not`, `test_button_only_for_confirmers`, `test_confirm_role_is_read_each_time` |
| SEC-2 server decides whose | `test_scope_matrix`, `test_box_off_refused` (company Y, company Z box off, other branch, made-up id: one same sentence) |
| SEC-3 not self, not own report | `test_nobody_marks_themselves`, `test_raiser_cannot_confirm`, `test_lone_hr_marks_directly` |
| SEC-4 still on the list; failed list refuses | `test_on_list_recheck_and_a_failed_list` |
| SEC-5 date and tick | `test_tick_and_date_required`, `test_date_rules`, `test_punch_after_date`, `test_worked_day_after_date`, `test_open_request_after_date` |
| SEC-6 note first | `test_note_*` (4), `test_no_bypass_and_the_order`. Real commit mid-save: proxy only |
| SEC-7 double press | race script (section 3) |
| SEC-8 normal save, read-back | `test_silent_revert_is_caught`, `test_no_bypass_and_the_order` |
| PRIV-1 exact note | `test_exact_text_and_who` |
| PRIV-2 reporter to HR only | the access tests; no key reaches a manager, a non-confirmer or another company |
| PRIV-3 no names in logs and messages | `test_nothing_personal_in_logs`, `test_still_reporting_count_and_the_race` (no HTML, no names) |
| PRIV-4 truth after a failure | DOM test (lost answer never says "Nothing was changed"); seen live at the 10 s give-up |
| OPS-1 timing | see 5 |
| OPS-2 ERPNext read | in `00-impact-analysis.md`; the live press confirms: login disabled, Left saved |
| OPS-3 nothing recalculated | `test_past_date_recalculates_nothing` |
| OPS-4 footprint | `test_adds_only_the_call` |
| OPS-5, OPS-10 no name in the log line | `test_nothing_personal_in_logs`. The row reaching the Error Log list after the scheduler flush: **not checked** (needs dev) |
| OPS-7 | race script |
| OPS-8 10 s limit and button back | DOM test, seen live |
| OPS-9, OPS-11, OPS-12 | after release on dev. OPS-12 partly done: on a fresh install the description already ends with the new sentence |
| OPS-13 | EXPECTED 77 and 77 ran |

## 5 · Timing (one local figure, as asked)

One real press from the browser, as HR on a person with a live login, on `ui197.localhost` through `bench serve` (one process): the browser gave up at its 10 s limit; **server-side the press finished** (status Left, relieving date set, one note, login disabled). Mac load average at the time: about 30. **That figure says nothing about dev.** Not 2.5 s, not comparable. Re-time on dev after release (her decision).

## 6 · Browser checks (Chrome, local, signed in with made-up users; phone sizes drawn as same-origin iframes 390x844 and 360x780 because Chrome would not shrink below 500 px)

Seed: a made-up company, HR (confirmer), an HR User (not a confirmer), a manager, five absent people, one already reported by the manager.

Seen, as HR: **Mark left** on every row, 44 px high; a reporter line only on the reported row; store and company text hidden on phone and present on a 1512 px screen; no sideways scroll at 390 or 360; sheet title "Mark BRAnil Test as left?", empty date, unticked tick, the settlement sentence; reported row says "Reported left by BRMgr Test on 22 Dec. The last working day BRMgr Test gave: Sun 13 Dec. It is a guide only." with the date still empty; empty press says "Choose the last day BRAnil actually worked."; date without tick says "Tick the box…"; a real press saved and the second press said "BRAnil is already marked as left."
Seen, as the manager: **Left?** (44 px) on unreported rows and the grey chip **Waiting for HR** (28 px, not a button) on the reported one; the form opened titled "BRDev Test left?" with the date empty and no `min`; empty send says "Give the last working day as a date."; a date 42 days back says "That day is more than 31 days ago, so it cannot be reported here. Ask HR to mark BRDev as left."; a good date sent and the row turned to the chip with no reload; focus went to the card heading.
Seen, as an HR User who is not a confirmer: rows with the arrow, no buttons, no reporter keys.

**Differences from the prototype that I can state** (none fixed; each needs her yes):
1. The reporter's full name ("BRMgr Test") where the prototype says "Ritu". Engineer already listed it; the spec says the key holds the full name.
2. Before a date is chosen the manager's form says "You are reporting: BRDev Test." (the prototype has the date sentence). Listed by the engineer; unavoidable with an empty date.
3. The sheets use the portal's own dialog class, so shape and button style follow the 089 form, not the prototype's drawing. I saw it is clean at 360 and 390 (title, date, tick, sentence, Cancel and Mark left, nothing cut off). **Not compared by eye against the prototype**, because the browser went away.
4. **Mark left** and **Left?** are the plain grey button (as the prototype's non-primary `.btn`) [inferred from the CSS and screenshots, not from a side-by-side].
5. The prototype heights (580 and 643 at 390 and 360) are not comparable with my 505 and 517 (different rows). The 1440 height was not measured.
**Not checked:** See all sheet, success sheet, dark theme, 200% text, screen reader, a laptop-width manager view, the prototype side by side.

## 7 · Findings

| # | Level | What | Where | Note |
|---|---|---|---|---|
| 1 | P3 | After the 10 s give-up the sheet stays open and the tile behind still lists a person who is already Left. The sentence "Check the list before trying again" is right, but nothing refreshes the list; pressing again gives the clean "already marked as left" | `portal.js` `awMarkSend` timeout branch | By design in the spec (AC-25, AC-28). Worth a look only if slow presses turn out common on dev |
| 2 | P4 | `open_reports_about` shows the reporter's user id (an email) when the user has no full name | `leaver_report.py` (`names.get(...) or r.assigned_by`), seen only by confirmers | Cannot happen for a normal user |
| 3 | P4 | The two tests that use the confirmer role in the engineer's files leave the role on earlier users inside one class, so any new test that needs "only one confirmer" must clear it (as mine does) | `test_absent_197_call.own_confirmers` | Test debt |
| 4 | P3 | The 15 engineer break-tests were not repeated by me | n/a | Inferred only |

No P0, no P1, no P2 code defect.

## 8 · Not automated, for a human (full steps are not written here: the slice's human checklist is `01b` and the spec's section 8; each case below must still be written to the testing team's rule when the release comes)

| Cadence | Check | Where |
|---|---|---|
| Once, on dev after release | AC-65 timing: four presses (two with a live login), then the next Home load, milliseconds written down | ESS portal, Home, Absent without leave tile |
| Once, on dev after release | OPS-9, OPS-11: Left count per company moves by exactly one; that person's phones blocked; open report closed; no Left person with an enabled login | Desk, Employee list; count only |
| Once, on dev after release | OPS-12: read the Company field's help text after migrate | Desk, Company |
| Once, before dev | See all sheet, success sheet, dark theme, 200% text, a screen reader pass on both sheets | ESS portal, phone |
| Once | AC-7 heights at 1440 as manager and HR | ESS portal |
| Once, on dev | OPS-5/10: the Error Log row for a failed save appears after the scheduler runs and has no name | Desk, Error Log |
| Every release | the whole six-part CI run | CI |

## 9 · Leftovers I cleaned

- Containers: `a197-bench`, `a197-web` removed; `a194-bench` started again (see hand-back). Throwaway sites `ci197.localhost` and `ui197.localhost` dropped. Base worktree removed. The `node_modules` symlink in the worktree removed. The `python http.server` on 8765 stopped.
- Nothing pushed, nothing on dev or production, `dtc194.localhost` and every other stack untouched.


## Round 4, 23 Dec 2026: the real-request test and the sheet walk

Code under test: origin/dev 99cfc7eb (the 197 branch equals it). Bench: my own `a194-bench`. Schema: `ci194` and `fresh194` were migrated from this same dev code earlier; `fresh194` has 0 employees (an empty site, as CI builds it). **One caveat:** `fresh194` holds an older Company help text than dev, so `test_absent_194_setting.test_help_text_words` fails there (1 of 6). The same module passes 6 of 6 on `ui194`, which was migrated with the current code. It is the site, not the code. Nothing pushed.

### New test: `alvoraa_portal/tests/test_absent_197_real_request.py` (3 tests)
It closes the debt in `06-security-review.md` section 6. It goes through Frappe's real web app (werkzeug test client, same process so the site date can be pinned): HR signs in with a password, the person signs in with a password (a real `tabSessions` row), HR presses Mark left by POST to the real URL with the real CSRF token. It commits (a web request cannot see uncommitted rows), so it deletes everything it made in `addCleanup` and puts the company switch back. **Checked: after the runs `fresh194` held 0 employees, 0 made-up users and 0 sessions.**

| Test | Proves | SEC |
|---|---|---|
| `test_sec6c_sec7_sec8_real_request_with_live_session` | one press: 200, Left + date, one note, login switched off, **the person's session row is gone**; the identical second press is refused (403) and there is still one note | SEC-6, SEC-8 session part, SEC-7 (repeat press) |
| `test_sec6c_a_later_hook_fails_after_the_sign_out_note_and_left_both_stay` | a hook that fails after the sign-out (`Employee.reset_employee_emails_cache` raises): the call is a 500, yet Left **and** the note both exist | SEC-6 (c) |
| `test_sec7_two_hr_people_at_once_one_left_one_note` | two HR people press at the same moment on two threads: one 200, one 403 whose words are "already marked as left"; one note | SEC-7 (lock) |

### Break-tests (committed first as 17c93539 and 4077acc4; code broken in my container's mounted copy, then restored, `git status` clean afterwards)
| Break | Result |
|---|---|
| Note written after the save | `..._a_later_hook_fails...` **FAILS** ("0 != 1 : SEC-6 (c): the note was kept with it"). The other test still passes, as it should. **Proven** |
| `doc.save()` replaced by a direct database write (no hooks) | both session tests **FAIL** ("1 != 0 : SEC-8: ERPNext switched the login off", and a 200 instead of the 500). **Proven** |
| "Already Left" check removed | the sequential test still **passes**. Reason: a Left person is no longer on the list, so the list check refuses first. That check is not the thing under test, so the sequential repeat only proves "nothing twice", not the lock. This is why the race test exists |
| `for_update=True` removed (3 runs) | the race test **FAILS 3 of 3** with "[200, 417] != [200, 403]". The second press is refused by Frappe's own "document has been modified" check (417) instead of by our lock. **Inferred, not read: the data stays safe either way (one 200, nothing double written)**, because the status codes were asserted first. So the lock is a second guard and the test pins that it is there. With the fix restored it passes |
Not tried: more than two presses at once.

### Counts (Ran it, empty site `fresh194.localhost`, one module at a time)
194: access 14, own_line_and_budget 7, rules 19, setting 5 of 6 (the site caveat above; 6 of 6 on `ui194`). 197: access 4, budget 1, call 26, footprint 4, note 5, real_request 3, report 3. All OK except that one. DOM tests: `node scripts/run_dom_tests.js` with NODE_PATH `/Users/mac/hr-app/node_modules`: **78 run, 0 not run, 0 failed**. Not run this round: the six-part CI.

### The sheet walk (HR "Mark left" and manager "Left?")
Full results are in the slice 194 report, section "Accessibility pass, 23 Dec 2026". For 197: 200% zoom passes on the Mark left sheet (title, date, tick, sentence, error line, Cancel and Mark left all inside the window, no sideways scroll); the keyboard walk passes (focus on the date box on open; Tab order date, tick, Cancel, Mark left, back to date; Escape and Cancel return focus to the button that opened it; after Done focus goes to the card heading). The earlier "focus is on the page body when See all opens" gap (round 2) is **gone**: focus now lands on "Close" inside the sheet. One real refusal seen live: leave request waiting; one real success seen live: "UiFarah Test is marked as left".

### Leftovers
Web server I started in `a194-bench` is stopped; headless Chrome closed. The made-up `ui194` site now has two people marked Left (UiAnil, UiFarah). Nothing else touched.
