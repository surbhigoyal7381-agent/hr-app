---
slice: 099-approvals-page
artifact: 03-implementation-notes
author: hrms-fullstack-engineer
date: 2026-12-06
step: /slice-build step 3 (build on the local instance only; nothing pushed, nothing deployed)
---

# 099 · Approvals page: implementation notes

**Built in:** worktree `/Users/mac/hr-app/.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`, on `origin/dev` `324fc6eb` (fetched again before the last commit; nothing new had come in).
**Tested on:** my own stack (`alv099-bench`, `alv099-db`, `alv099-redis`, site `test_site`). The shared bench was not used.
**Labels:** **Proven** = I ran it. **Inferred** = reasoned, not run. **Not checked** = said so.

## 1 · Bad news first

1. **The header number on the Approvals page is a floor when more than 100 attendance fixes wait.** To remove one whole-queue attendance read (OPS-34), the page counts fixes from the 100 rows `to_review` returns. The menu badge (from the bell's count) stays the true number. I added no "100+" text. Surbhi may want one.
2. **A name clash was found and fixed during testing.** The portal already had `window.apOpen` (the appraisals page, line ~20318). My first version used the same name and was silently replaced. The page now calls `apLoad()` directly. I grepped every `ap*` name in my block against the file: only that one clashed (proven).
3. **Several old tests pinned the old Attendance cards and the old "shift is skipped" rule.** They are changed on purpose and listed in section 5. Three of them (`portal_correction_test.js`, `portal_bulk_fix_096_test.js`, `portal_punchfix_release2_test.js`) were not in the spec's F3 table (AC-103). The table named the JS shift tests as a gap, and the fix cards moving off Attendance (AC-8) breaks every test that drew them there. Surbhi should see this list.
4. **A real HTTP GET on `decide_shift_request` was not run.** Only the registry check (`allowed_http_methods_for_whitelisted_func` = POST). Not checked over HTTP.

## 2 · Rung on the ladder

Rung 4, customisation: one new panel, two hidden menu items, one new row key on two parts, one optional argument on `get_inbox`, one boolean in both replies, one narrowing, and one new whitelisted write (`decide_shift_request`). No new DocType, field, patch, hook or migration. `git diff origin/dev -- '*.json' '*/patches.txt'` is empty (proven).

## 3 · What was built, file by file

| File | What | Why this mechanism |
|---|---|---|
| `alvoraa_portal/hr_api.py` | New `decide_shift_request` (POST only, lock, approver and raiser checks, past start refused, decline reason, escaped comment, company from the Employee). New `already_decided_sentence`. `action_leave` and `decide_expense` say who got there first (name only when reliable). `submit_shift_request` sets `company` | Shift Request has no own-decision rule, so an explicit guard is needed |
| `alvoraa_portal/inbox_api.py` | `balance_after` on leave rows and `past_start` on shift rows (page mode only). `rows_per_part` clamps 1..50. `may_review` in both replies. Shift count is pressable-only. Page mode skips the attendance count | One call serves the page (F2) |
| `alvoraa_portal/attendance_correction.py` | HR with no company sees nothing (SEC-6). Late reviewer gets the "Already approved/declined" sentence | Narrowing, no new endpoint |
| `parts/approvals.html` (new), `frame.html`, `drawers.html`, `hrms-employee.html`, `policies.html` | Panel, hidden menu item and badge (laptop and phone bar), the old "Waiting for you" heading removed, `ac-review-wrap` kept as the pointer's home | Hidden until the server says yes |
| `public/js/ess/portal.js` | Approvals block (`ap*`), router fix for a cold reload, Home and bell count shift rows, `HM_KIND` shift entry, Attendance pointer line. **Removed:** dead `window.acDecide` (subtract pass) | One delegated click handler, `data-` attributes, no ids in inline handlers |
| `public/css/ess/panels.css` | `.ap-*` rows, buttons right on one line, phone wrap under 420 px, tokens only | Matches `prototype-v3.html` |
| `scripts/check_tag_balance.py`, `scripts/run_dom_tests.js` | New part pinned at depth 0. New test registered; `EXPECTED_BROWSER_TESTS` 43 to 44 | CI gates |

## 4 · Acceptance criteria and the gate changes

- **Gate 1 (one whole-queue attendance read):** done. Page mode skips it (test `test_the_page_call_skips_the_attendance_read`). The cold reload adds no call: Home's `get_inbox` (or the bell's `get_nav_counts`) opens the gate (test: `get_nav_counts` 0 calls on a cold `#approvals`). `BUDGET = 25` kept for old callers.
- **Gate 2:** past-start row text is exactly "Starts in the past - ask HR to decide this in Desk", no buttons, never hidden. Decider name is shown only when it is reliable. No "20+" cap.
- **Gate 3/4:** buttons right on one line, wrap right-aligned on phones under 420 px, pill token used. `check_design_system.py` passes.
- **AC-96 oracle:** Home is `.active` in the markup by default, so "Home never drawn" is read as: the address never becomes `#home` and `switchPanel("home")` is never called. Test fails if `_routeNeeded` waits for two answers (proven, see 7).
- Every story's ACs are covered by the three new test files (`test_approvals_099.py` 26 tests, `test_shift_decide_099.py` 22 tests, `portal_approvals_099_test.js` 89 checks). **Not satisfied or not checked:** a real GET over HTTP (above); pixel-level match to the prototype (I did not compare screenshots to the prototype; the layout is checked by CSS rules and DOM only).

## 5 · Existing tests changed on purpose (F3 / AC-102, AC-103)

| Test | Old | New | Why |
|---|---|---|---|
| `test_nav_consolidation_060.py` | order[2] = attendance | order[2] = approvals, order[3] = attendance | D2: Approvals third |
| `test_home_076.py` (row keys) | old keys | + `balance_after` (leave), + `past_start` (shift) | the two new keys |
| `test_expense_birthdays_076.py`, `test_punch_fix_087.py` | "already been decided" | "Already approved" | Q10: a late reviewer is told |
| `portal_notifications_083_test.js` | Notifications at index 3; badge 7, heading "4 waiting", falls to 4 | index 4; badge 10, "7 waiting", falls to 7 | Approvals third; shift requests now counted (AC-89) |
| `portal_home_076_test.js` | shift row left out; CXO has 4 kinds; chip 4, badge 7 | shift row in; 5 kinds; chip 7, badge 10 | AC-89, AC-104 |
| `portal_correction_test.js` | fix cards on Attendance, `acDecide` prompts | same checks on the Approvals page rows (refusal text, table refusals, wordless refusal, markup stays text) | AC-8: cards moved |
| `portal_bulk_fix_096_test.js` | day count, batch line, query line on the Attendance card | same checks on the Approvals row | AC-8 |
| `portal_punchfix_release2_test.js` | ordinary card starts with the day | row carries the day in full | prototype puts the person first |

The old values failed against the new code before I edited them (proven for the JS files: 5 and 13 and 2 and 1 failures in the first full run). For the Python files the old value would fail on the changed sentence or key list (inferred, not re-run).
Two behaviours were kept on the new page so those tests could move without losing a rule: ALV-434 (refusal shown as plain text, with a fallback sentence) and the "N days" count on multi-day rows.

## 6 · The seven non-functional dimensions, on the code I wrote

| Dimension | Verdict | Evidence |
|---|---|---|
| Performance | neutral for old callers, degrades slightly for the page by design | `get_inbox(rows_per_part=5)` = **57** statements, flat from 5 to 40 waiting (proven). **See all (50 rows) = 327 statements, ~500 ms** on seeded data (proven, separate figure, OPS-30c). `get_nav_counts` = **19** (proven; old-caller test holds at 25 or below). Cold reload adds **0** calls |
| Security | improves | POST only; lock read; approver and Active Employee check; raiser refused; past start refused; HR with no company sees nothing; no `decided_as` from the page; no ids in inline handlers; hostile text stays text |
| Reliability | improves | A lost answer says it may have gone through; "already decided" drops the row with no second call; fail-soft balance lookup logs the document name only |
| Scalability | neutral | page is capped at 5 rows a group, See all at 50; balance cost is one lookup per distinct employee, type, date |
| Maintainability | neutral | one block with its own prefix; dead `acDecide` removed; the one name clash found by grep |
| Data integrity | improves | `select for update` on leave and shift; company set from the Employee; no cache added, so nothing to invalidate |
| Compliance / privacy | improves | decider name only when reliable; no personal data in logs; shift decline reason stored as an escaped Comment |

## 7 · Tests run, and break-checks

- **Python (my stack):** `test_inbox_parts_042` 32 OK (175 s, before the last edits); `test_approvals_099` 26 OK and `test_shift_decide_099` 22 OK (final run); `test_notices_076` 30 OK; `test_attendance_correction`: the whole module (167 tests) did not finish inside 25 minutes (timed out, no result), so I ran the 17 review and HR tests in it one by one: all OK (the other 150 are **not checked**); `test_nav_consolidation_060` 20 OK; `test_expense_birthdays_076` 35 OK; the two single edited tests OK.
- **JS:** `node scripts/run_dom_tests.js` ran 44 files; the final full run on the committed code: **44 run, 0 failed** (the second run had one failing file, `portal_notifications_083_test.js`, fixed). The other files that changed were re-run one by one and pass: `portal_correction_test` 81, `portal_bulk_fix_096_test` 66, `portal_punchfix_release2_test` 59, `portal_home_076_test` 90, `portal_approvals_099_test` 89.
- **Break-checks (proven, each restored by rewriting the file and `git status` clean):** server: POST only, approver, owner, past date, lock, company, clear_messages, escape, decided-name, stranger decided, SEC-6, balance gating, shift order, fail-soft, not-yours-before-cancelled. JS: empty reason, "already approved" keeps the row, past-start buttons, unescaped text, leave payload word, missing `seen` token, pointer text, timer added, balance text, and the cold reload (**the first version of that test did not fail; the inbox stub answered too fast. I made the stub answer 250 ms late and it now fails with `#home`**).
- **OPS-33 (proven, recorded as a test):** approving a shift that starts today leaves an existing punch and an already-marked Present day unchanged. The punch keeps no shift. This matches the warning line on the row. (Existing trap, not new: a shiftless punch is not re-stamped later. Memory note ALV-571.)
- **Static checks (all run):** `check_api_paths --max 0`, `check_app_integrity`, `check_design_system`, `check_portal_handlers`, `check_portal_trays --static`, `check_undefined_js`, `check_rating_bands`, `check_tag_balance`, `check_no_demo_passwords`, `check_tracked_keys`, `check_portal_assets_gate`, `check_brand_spelling`: all pass. `check_scope_traps.py` reports one file it cannot parse (`hrms/.../employee_ctc_break_up.py`, an f-string, because my local Python is older than the one CI uses). Not a finding in my files; CI uses the pinned Python (not checked there).
- Ruff: not re-run on the final tree; CI ruff for these apps is non-blocking.

## 8 · What else moved

Nothing came in from other sessions: `git fetch origin dev` showed no new commits at the start of this step or before the last commit. The slice's own documents carry two small edits to `.claude/context/` files (committed earlier in `f71ba69f`, not by this step).

## 9 · Known gaps

- Header floor above 100 attendance fixes (section 1). **Intentional trade-off**; Surbhi decides if it needs words.
- Real GET over HTTP not run. **Temporary debt**: add a bench HTTP test, or Surbhi's browser check.
- "See all" for attendance and not-yet rows is in memory from the one `to_review` call, so it is capped at the 100 that call returns. **Acceptable simplification**, same as the old Attendance block.
- Python old-value break-check for the four edited Python tests was inferred, not run.

## 10 · Fix round 1 (after the test report `04-test-report.md`)

Built on origin/dev `360175ed` (rebase was already clean). Own stack rebuilt (`alv099-*`), removed afterwards.

| Item | Result | What changed |
|---|---|---|
| B1 | **Fixed, the test was wrong** | Home's reply does not carry `balance_after` (AC-101, code is right). `test_home_076 ..._carries_when_it_was_filed` now expects the row keys minus `balance_after`. Added to the F3 list (a 9th changed test) |
| B2 | **Fixed (code)** | `hr_api.action_leave`: the lock read of a missing id and the "is this yours" check now come first. A missing id, a decided leave, a cancelled leave and a wrong approver all get one sentence, "Only the approver named on this request can decide it.", with no email, no name and no state. Frappe's own "not found" message is cleared. The two HR-only sentences (leave without pay, no approver set) are now shown only to someone holding an HR or System Manager role; anyone else gets the one sentence. The reason checks moved after the permission check. My in-process test now compares the whole sentence for decided, cancelled and unknown ids |
| D1 | **Fixed (code)** | `decide_shift_request`: Frappe's extra "not found" message is cleared, so an unknown name reads like a real one over HTTP. The tester's two expected failures (B2, D1) are now plain passing tests; the marks are removed |
| B3 | **Fixed** | "See all" read `section.id`; the id is on the heading. It now reads the heading's id (one line). 3 DOM checks pass |
| D3 | **Fixed** | `.ap-l2 .ap-lk{min-height:0}` beat the phone rule. A phone rule of the same strength, `.ap-l2 .ap-lk{min-height:44px}`, now follows it. Checked by a CSS rule test only, not re-measured in Chrome |
| D4 | **Fixed, and the spec asked for it** (spec 8.3: "Showing the first 100 of N") | The page remembers the server's own attendance count from Home or the bell (`AP.att`). When `to_review` returned all 100 and the true count is larger, the menu badge adds the difference, so it stays **exact (131)** when the page opens. The header stays a floor (101). The attendance group says "Showing the first 100 of 130" |
| D7 | **Strengthened, but the old check cannot hold** | "The card starts with the day" cannot be true on a row: the approved prototype puts the person first. This needs Surbhi's yes. The check is now exact where it can be: the first line reads exactly "Mohit Jain · Missed Punch · Tuesday 24 November 2026", and on a phone the second line starts with the day |

Break-checks (each undone, test fails, restored; `git status` clean): B2 old sentence back (2 tests fail), unknown leave id keeps Frappe's message (1), D1 shift message (1), B3 `grp.id` (3 DOM checks), D4 badge without the unseen count (1), D4 note removed (1), D3 phone rule removed (1).

Tests run: `test_approvals_099` 26, `test_shift_decide_099` 22, `test_approvals_http_099` 13 (no expected failures left), `test_approvals_personas_099` 9, `test_security_alv594`, `test_leave_permissions` 12, `test_leave_063_rules` 43, `test_portal_security_010` 50, `test_browser_call_args_045` 6, `test_home_076` 24, `test_nav_consolidation_060` 20: all OK. DOM suite: 44 run, 0 failed. Not run this round: the full alvoraa_portal suite, `test_attendance_correction`, `test_punch_fix_087` (not touched this round; they passed in the test step on the same server code except `action_leave`).

## 11 · Review fix round 1 (after the architect, security and DevOps reviews)

Worktree `.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`. Fixes are in commits `83aa1eed` and `8f29f8ef`.

| Item | Result | What changed |
|---|---|---|
| Architect BLOCK: punch-fix row facts | **Fixed (JS only, no server change)** | `apPunchFacts` in `portal.js` puts back, one line each: who filed it, "Asks to add 18:05 as OUT · typed by the employee, not scanned" (or the punch set aside), the day now and if approved, what it replaces, whether the employee has confirmed (and when), signed on the register, own-day and blocked lines. The employee's own unfiled request also names the time. Buttons stay right-aligned on one line and wrap below 420 px. The approve toast says which time was added and what the day is now. |
| Security P2: HR sentences | **Fixed** | `hr_api.action_leave`: the leave-without-pay and no-approver sentences need an HR role **and** `employee_in_scope(doc.employee)`. Out-of-scope HR gets the single "not yours" sentence. Real-HTTP test: HR of company A against a company-B leave. |
| Not-found tell, expense and attendance | **Fixed** | `decide_expense` and `attendance_correction.decide` clear Frappe's own "not found" message and refuse with the same sentence for a missing id and a not-yours id. Compared byte for byte over HTTP. |
| Badge over 100 | **Fixed** | `AP.hidden` is fixed at load, so 131 becomes 130 after one approval (it was 100). |
| Balance refusal logged as an error | **Fixed** | `_add_balance_after`: a `PermissionError` writes no Error Log. Any other error still logs the leave id. |
| Hollow test at `test_approvals_099.py:232` | **Deleted** | |
| Old card `acPfCard` and helpers | **Deleted** | `acPfCard`, `acPfCards`, `acPfDecide`, `acPfNote`, `pfNoteBox`, `acSayRefused`. |
| AC-18, AC-39 | **Tests added** | AC-39 uses a statement recorder: no Expense Claim query when locked off, and one when on (so it can fail). |
| Threads lock test (optional) | **Skipped**, not cheap | |
| D7 (person first) | **Not touched** | Surbhi's decision. |

Tests changed on purpose (not weakened):
- `portal_punchfix_release2_test.js`, `portal_punchfix_release2_qa_test.js`, `portal_punchfix_simplify_test.js` now drive the Approvals row (stubs for `get_inbox` and `to_review`, click `[data-ap="ok"]`). Every assertion kept, with two exceptions: "Say no" is now Decline (the prototype), and the ALV-509 "starts with the day" is exact first-line text, as in D7.
- `test_approvals_099.py` fail-soft test split in two: a `PermissionError` logs nothing, a `ValueError` logs the leave id.

Break-checks (fix undone, that test fails, fix restored): the six punch-fix facts (each removed, the matching DOM check fails; the unfiled-row check fails when the "Asks to add" line is removed), out-of-scope HR sentence, expense and attendance not-found tells, badge 130, balance refusal log, AC-39 (lock removed fails it).

Measured on my own stack with `alvoraa_goals` installed: page call 59 statements (flat from 5 to 40 waiting), See all 329 statements (about 740 ms), `get_nav_counts` 21.

Tests run: `test_approvals_099` 26, `test_approvals_http_099` 16, `test_approvals_personas_099` 8, `test_shift_decide_099` 22, `test_security_alv594`, `test_leave_permissions` 12, `test_leave_063_rules` 43, `test_portal_security_010` 45, `test_expense_birthdays_076` 35, `test_home_076` 24, `test_notices_076` 30, `test_nav_consolidation_060` 20, `test_inbox_parts_042` 32, `test_decline_scope` 11: all OK. `test_leave_063_rules` showed one error on the first run, while the DOM suite ran beside it; on its own it passed (43, OK). The cause was not found, so it is **not explained**. DOM suite: 44 run, 0 failed. Static checks: `check_app_integrity` (1114), api paths, design system, portal handlers, trays, undefined JS, rating bands, demo passwords, preview flag, tag balance, assets gate, brand spelling, tracked keys, nginx all OK. `check_scope_traps.py` fails on this Mac only because Python 3.9 cannot parse an `hrms` file written for a newer Python; no file in my diff is named.
`test_attendance_correction` and `test_punch_fix_087`: I asked for the decide classes and the punch-fix module. The log shows one summary only, `Ran 134 tests ... OK` (1,428 s), so I cannot say which module it was, and the other runs printed nothing. **Not fully proven**: the attendance decide change is covered by `test_approvals_personas_099` (missing vs outside scope) and the real-HTTP tests.

## 12 · Fix F-1 / F-2 (review round 2)

Both in `apPunchFacts` (`portal.js`), JavaScript only, no server change.
- **F-1:** a punch fix the employee sent themselves now shows their own reason on the row, as "Reason: ..." (escaped like every other value, one line). It is shown only when nobody else filed it; a filed request already carries the filer's reason.
- **F-2:** the row no longer says "typed by the employee" when someone else typed it. A filed request says "typed by {name} ({role}), not scanned"; the employee's own request keeps "typed by the employee, not scanned".
- DOM checks in `portal_approvals_099_test.js`: the reason is on the own row; the filed row names the filer and does not say "the employee"; the own row says "typed by the employee". Break-checked: each line removed, its check fails, restored.
