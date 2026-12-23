---
slice: 194-absent-without-leave-tile (ALV-750)
status: PARTIAL, paused for rebase onto origin/dev 4424a1ff. Not a verdict.
author: hrms-test-automation-engineer
stack: a194-bench / a194-db / a194-redis, sites test_site (schema from this branch's code), fresh194.localhost (empty site), ui194.localhost (made-up people)
---

# 04 · Test report (partial)

**Bad news first.** (1) The full alvoraa_portal suite was **stopped by me, unfinished**: 3,711 passed, 116 failure lines (114 distinct names) after about 8 hours, 836 test classes reached; I killed it when asked to pause. Failures are **not yet attributed to base**. (2) On an empty site **all 45 of 194's own Python tests errored** (no Company). I fixed the fixture; now 45/45 pass on an empty site. (3) Prototype parity: the live Home differs from the prototype in several measured ways (section 4).

## 1. Commits made by me (tests only, no product code)
- `97fd897e` fixtures: `Kit` now uses `alvoraa_goals.tests.utils.ensure_company()`; the setting test no longer hard-codes `_Test Company`.
- `c65ff876` JS: Back after logout (`pageshow` persisted) asks the server again and leaves no name.
- `72717361` Python: a revoked HR role is refused on the next call.

## 2. Empty-site proof (Ran it, fresh194.localhost: erpnext, hrms, alvoraa_portal; 0 Companies, 0 Fiscal Years, 5 Leave Types)
| Step | Result |
|---|---|
| Before the fix: rules 19, access 13, own_line_and_budget 7, setting 6 | **45 of 45 ERROR** ("Value missing for Employee: Company"; setting: "Could not find Company: _Test Company") |
| After the fix, same four modules, one at a time | rules 19 OK, access 13 OK, own_line 7 OK, setting 6 OK |
| Fiscal Year dependence | None: the tests pass with 0 Fiscal Years. No 194 test deletes or commits shared records (grep for delete_doc, db.delete, Fiscal: none). The one new commit is inside `ensure_company` (existing helper) |
Caveat: the four modules ran in one site in sequence, so only the first (rules) saw a truly empty site. A backup of the empty site is in the sites volume (`fresh194.localhost/private/backups`, 20261221_234952) if a clean re-run is wanted after the rebase. Installed apps differ from CI (no alvoraa_goals, crm on fresh194).
Defect D1 (P2, fixed in tests): 194 tests errored on a CI-style empty site; they only passed in CI if an earlier file created a Company. This is the same order trap as slice 191's Fiscal Year.

## 3. Full suite (test_site, `bench --site test_site run-tests --app alvoraa_portal`)
Not finished (killed by me). 3,711 passed, 116 failing lines. **No failing name contains 194.** Attribution at base (origin/dev 18691441, container `a194-base-bench`, built, stopped, never run) was **not done**. The 114 names are in `/tmp/fails194.txt` inside a194-bench. By group: setUp errors (test_erpnext_integration_178, test_expense_birthdays_076, test_late_minutes_017 x4, daily_rate_alv518, daily_workings_alv358, grooming_066, leave_credit_rows_063, leavers_alv520, notices_076, salary_report); fiscal-year tests (3); the held-day backfill/undo group (6, consistent with the engineer's "no scripts/ folder", **not confirmed**); joiner-invite, advance/loan, document-send and others. `test_approvals_099` had not been reached. Cause of any of them: **not checked**.

## 4. Screens, live Home on ui194 (made-up people, Chrome iframes at the device widths; 2026-12-22)
Tops are pixels from the top of the page; bottom bar on phones is 68 px (fold = height − 68).
| Case | Measured | Prototype | Difference |
|---|---|---|---|
| Manager 1+1, 390x844 | card 312-651 (339); Pending heading 667-687; first row 720-785 | card 220-525; Pending 541; first row 594-655 | card starts 92 px lower, 34 px taller; first row 126 px lower; row starts above fold (776) but its bottom 9 px under the bar |
| Manager 1+1, 360x780 | card 312-662 (350); Pending 678; heading 696-715; first row 731-796 | card 220-552; first row 621-682 | fold 712: heading half under the bar, **first row fully hidden** (AC-47 accepts this at 360) |
| Manager 1+3, 390 | card 312-781; first Pending row 850-915 | n/a | below the fold |
| HR 3+3, 1440x900 | card 391-708 (317); Pending 724; first row 777-838 | card 408-727; first row 796-852 | 19 px higher than drawn; first row above fold |
| Employee own line, 390 / 360 | 312-603 / 312-628; Pending heading 636 / 662 | | Apply leave and "A day wrong?" are two stacked left-aligned buttons, each 44 px; prototype and the compact-right rule put the button on the right. Sentence and second button are from Amendment 1 (not in prototype) |
| Hero, phone | about 138 px | 128 px | +10 |
| Tick off (company switched off), manager, HR, employee, 390 | no card, no own line, no error card; Pending moves to top 312; HR refused with the "switched off" sentence server-side | | as spec |
Other differences: desktop rows show only a chevron; prototype has "See days ›" text. HR rows showed no store because the made-up people have no branch (not a difference). First "Pending for you" row on a 390x844 phone with 1+1 people: top 720, bottom 785.
Note: ui194 initially lacked alvoraa_goals, so Pending showed "Something went wrong at the office" (missing table `Goal Check-In`); I installed alvoraa_goals on ui194 only (my site). Not a slice defect.

## 5. Browser traces (desktop Chrome, made-up people)
- AC-65: Anil taps "A day wrong? Check your attendance": own attendance month (December 2026) opens; an Absent day shows "Nothing to do on this day. Something wrong? Tell HR". Pass. The previous-month case is covered only by the JS test.
- AC-66: with the employee window set to 3 days, an older Absent day shows the sentence "This day is older than your organisation lets you raise yourself... Tell HR which day it was and why." and **no button**; the line still shows the link. Pass. Window default removed afterwards.
- AC-52 desktop: real "Sign out" then Back lands on `/alvoraa-login`, no names in the page. Pass. The bfcache `pageshow persisted` path is only covered by the new JS test. **Real phone: not done, needs a human.**
- 200% zoom: **not checked** (Chrome tool cannot zoom the page). Keyboard/accessible names: buttons carry names ("A day wrong? Check your attendance", "Apply leave"); full keyboard walk of the sheets **not done**.

## 6. Access (all Ran it)
Existing access tests (13) pass on test_site-class runs and on the empty site: manager sees direct reports only, plain employee, Guest, Administrator, System Manager (also with HR Manager), leaver, no-employee refused by direct function call; scope arguments ignored. Added: revoked HR role refused (passes; **not break-tested**, it pins existing behaviour). Direct call on ui194 with the company tick off: manager gets empty answer; HR gets PermissionError "switched off"; employee line None. HR multi-company and branch cut: existing test.

## 7. Performance (ui194, tiny data, load average about 5; not a volume test)
Manager 13 statements, median 33 ms, p95 40 ms. HR 12 / 21 / 27 ms. Own line warm, on a list: 11 statements, 17 ms. Own line, nobody listed: 1 statement. Not done: DTC re-time (machine load 17-21 for hours, so no honest number), 600/1000-person fixture.
Size (AC-59): portal.js raw 1,748,264 to 1,761,809 (+13,545); gzip 473,542 to 477,356 (+3,814).

## 8. AC map (what is proven by a named test, or not)
Covered by existing tests that I re-ran on the empty site (rules 19, access 14, own_line_and_budget 7, setting 6; JS 70 assertions pass, node, host): AC-1 to 29 (rules and access), 33 to 36, 39, 42 to 45, 50 to 51, 53 to 55 (flat statements), 61, 62 to 64, 67 to 70. AC-49/71 footprint: checked by diff against 18691441 (no deploy, Dockerfile, pin, patch, JSON; one hooks entry each as allowed; `.claude/context/ux-learnings.md` also changed, a context file). Gaps: AC-41 Hindi (not shipped; strings go through `drT`, 36 calls in the block), AC-47 measured above, AC-52 phone, AC-56/57/58/60 re-time, AC-38 tap target by trace only. SEC/PRIV/OPS item-by-item table: **not written yet**. Break-tests this session: JS pageshow mutation (3 failed, 67 passed, restored); fixture fix (45 errors before, 0 after). Engineer's earlier mutation claims were not re-done by me.

## 9. Still owed after the rebase
Re-run: the 194 Python modules, the JS test, `run_dom_tests.js` (EXPECTED_BROWSER_TESTS needs recounting with 191, 193, 198), `test_frame_endpoint_registry_034`, `test_inbox_parts_042`, `test_approvals_099`, the full suite with base attribution, the DTC re-time, a clean empty-site run, SEC/PRIV/OPS table, verdict.

## 10. Verdict
None yet. Open P2: D1 above (fixed, needs rerun after rebase). Unattributed: 114 full-suite failures.

---

# Pre-push gate at b278d284 (rebased on origin/dev f6a29226), 22 Dec 2026

**Verdict for the push: NO-GO.** One CI group (part 1) fails because of 194's own test file. Product code is not at fault. Evidence below. Everything else is green or environmental.

## The blocker (P1): `test_absent_194_own_line_and_budget` poisons `test_day_change_088d`
- CI part 1 (cut by `ci_test_part.py`, run by Frappe's ParallelTestRunner): 2,291 tests, 0 failing, **4 errors**, all in `test_day_change_088d` (`test_a_leave_application_cancel_by_run_doc_method_stays_outside`, `test_A06_...`, `test_A06b_...`, `test_A07_...`). Error: "This leave is for a day before 1 November, so it can no longer be approved" (`leave_rules.py:170`).
- Narrowed by runs of two files in one process: own_line + 088d: 4 errors. access + 088d: 86 pass, 0 fail. 088d alone: 72 pass at HEAD and 72 at base f6a29226-era code. The five-file list (all four 194 files + 088d): the same 4 errors.
- **Cause (proven by a small script):** `test_ask_hr_when_the_employee_cannot_file` patches `alvoraa_portal.payroll_rules_apply.rule_set_for`. `leave_rules.py:33` does `from ...payroll_rules_apply import rule_set_for`. If `leave_rules` is first imported while the patch is on, it keeps the mock for good, and every company then "has a rule set". Run: before the patch `leave_rules` was not yet imported; after the patch ends `leave_rules.rule_set_for` is still a Mock and answers True for a company that does not exist. In CI part 1 the 194 files run first, so this is what happens there.
- Not fixed, as instructed. Smallest fix is in the test only: import `alvoraa_portal.leave_rules` (and any other module that does `from ... import rule_set_for`) before the patch, or put the patch on `alvoraa_portal.absent_without_leave`'s own lookup. Re-run part 1 after.

## CI groups, run the CI way (`scripts/ci_test_part.py`, ParallelTestRunner, `CI=true`, mute_emails 1, empty CI-shaped sites with erpnext, hrms, alvoraa_portal, alvoraa_goals, crm; both Frappe patches applied)
| Group | Tests | Failing | Errors | Result and attribution |
|---|---|---|---|---|
| Part 1 (108 files, the four 194 files first) | 2,291 | 0 | 4 | **194 caused it**, see above |
| Part 2 | run 1: 1,480; rerun: 1,480 | run 1: 14; rerun: 0 | 0 | Run 1 failures were environment: 9 need `scripts/alv392_held_backfill_grace.py` (my container has no scripts folder; the same tests pass at base with the folder mounted: 52 of 52); 5 "SEC-17 line" tests (pass alone at HEAD, 9 and 15 OK) failed while three other parts shared the machine. Rerun with the scripts folder copied in and fewer parallel runs: 1,480 pass, exit 0 |
| Part 3 | 596 | 18 | 0 | All 18 in `test_joiner_http_182_qa` (starts its own web server). The same module alone: HEAD 25 tests, 18 fail; base code 25 tests, 19 fail. Environmental, not 194 |
| Part 4 | 2,168 | 0 | 0 | exit 0 |
| Part 5 | 732 | 0 | 0 | exit 0 |
| Part 6 | 1,238 | 0 | 0 | exit 0 |
| payroll (alvoraa_goals + hrms_test_site) | not run | | | 194 changes neither app (`git diff` shows no hrms or alvoraa_goals file) |
Base evidence: dev's own CI for f6a29226 (run 50914178319) finished green, all seven Python jobs. Caveat on my local base runs: my base container run of part 2's file list showed 26 failures of its own (hiring_064, held_team_086_proof), which did not occur at HEAD, so this machine is noisy; that is why I relied on stand-alone re-runs and on CI's green base.
Database: my a194-db is **MariaDB 10.8.8**; CI uses 10.11.20 (ALV-720). I saw no failure that points at the engine. A dump made with a 10.11 client would not restore on 10.8 here (`NOTE_VERBOSITY`), which I worked around by stripping one line. Risk of a difference in CI: not checked.
Order warning: in CI part 1 the 194 files are the first four, so the empty-site Company fixture fix (97fd897e) matters there. Without it all 45 error.

## Step 1 results
- 194 Python modules on an empty CI-shaped site (ci194): rules 19, access 14, own_line_and_budget 7, setting 6 = 46 run, 46 OK. (Used ci194, with all five apps, instead of fresh194, to match CI.)
- JS `portal_absent_194_test.js`: 70 passed, 0 failed.
- `node scripts/run_dom_tests.js`: 76 run, 0 not run, 0 failed.

## Step 4: CI static checks at this HEAD (host and a194-bench's Python 3.14)
check_api_paths, check_app_integrity, check_design_system, check_portal_handlers, check_portal_trays --static, check_undefined_js, check_rating_bands, check_nginx_conf, check_no_demo_passwords, check_preview_flag, check_tag_balance, check_portal_assets_gate, check_min_app_version, check_brand_spelling, check_email_template_overrides, check_tracked_keys: all OK. check_scope_traps: fails on the Mac's Python 3.9 (cannot parse one file) and **passes on Python 3.14** in the bench. check_event_refusals self-test: 4 of 5 on macOS (BSD `date -d`), 5 of 5 on Linux in the bench. Not run: ruff and Semgrep (both `continue-on-error` in CI), gitleaks, the frontend build, `check_*` self-tests other than the ones above.


## Accessibility pass, 23 Dec 2026 (the two checks that were owed: 200% zoom and the keyboard walk)

**Result: both pass. No defect found.** Run in real headless Google Chrome against the made-up site `ui194.localhost` on my own stack `a194-bench` (code = origin/dev 99cfc7eb). People are all made up (UiNeha = HR, UiRitu = manager). Nothing pushed.

**Setup note (not a product defect).** `sites/assets/alvoraa_portal` inside my container was a copy from 21 Dec and did not hold the 197 buttons, so the first screenshots had no "Mark left". I copied the app's `public` folder over it (my container only) and used a fresh Chrome profile, because the page's `?v=` stamp did not change and Chrome kept the old file. I also added absent days up to 22 Dec for a few made-up people so both lists had rows (the earlier seed had aged out).

### 200% zoom. Ran it. Passed.
- Method: Chrome device metrics 640 x 450 CSS px at scale 2 (that is 1280 x 900 at 200%). This is a stand-in for the browser zoom keys, which headless Chrome does not offer. **Inferred equal to real zoom**, because the portal sizes in px.
- Screens: Home tile, "See all" sheet, "Mark left" sheet (HR, with its error line showing), "Left?" form (manager).
- Measured for each: page width equals window width (640 / 640, no sideways scroll); elements sticking out of the window: 0; text cut off by overflow: 0. Buttons: every one is on screen and at least 24 px high; the only small item is the tick box itself (18 x 24 px), inside a label line that is all clickable, as the design says.
- "Close" in See all, "Cancel" and "Mark left" in the sheet: all reachable without leaving the window (the sheet scrolls; Mark left button at top 378 to 426 of 450).
- Screenshots (HR): /private/tmp/claude-501/s/491756322270/scratchpad/a11y/hr-zoom200-1-tile.png, /private/tmp/claude-501/s/491756322270/scratchpad/a11y/hr-zoom200-2-seeall.png, /private/tmp/claude-501/s/491756322270/scratchpad/a11y/hr-zoom200-3-seeall-bottom.png, /private/tmp/claude-501/s/491756322270/scratchpad/a11y/hr-zoom200-4-form.png, /private/tmp/claude-501/s/491756322270/scratchpad/a11y/hr-zoom200-5-form-error.png, /private/tmp/claude-501/s/491756322270/scratchpad/a11y/hr-zoom200-6-form-bottom.png. Manager: same names starting `mgr-`. Numbers: /private/tmp/claude-501/s/491756322270/scratchpad/a11y/zoom-hr.json and /private/tmp/claude-501/s/491756322270/scratchpad/a11y/zoom-mgr.json.
- **Not checked:** the green success sheet at 200% (it needs a real Mark left; I did that only at normal size); 400% zoom; a real phone.

### Keyboard walk. Ran it. Passed. (Tab, Shift+Tab, Enter, Space, Escape only, real key events)
| Step | HR (portal Home) | Manager (portal Home) |
|---|---|---|
| Tab from page top reaches the tile | "How counted", 13 presses | 11 presses |
| Every stop on the tile shows a focus ring | yes, 0 stops without one | yes, 0 |
| Order is name then its button, top to bottom | yes | yes |
| Shift+Tab goes back along the same path | yes (14) | yes (14) |
| Enter on "See all" opens the sheet; focus lands in it | on "Close", inside the sheet | same |
| 40 Tabs inside the sheet | left the sheet 0 times | 0 |
| Enter on a row button opens the form; focus on the first field | date box | date box |
| In the HR sheet: date, tick (Space ticks it), Cancel, Mark left, then wraps back to date | yes, never left the sheet | n/a (form is slice 089's) |
| Enter on Cancel closes it and focus returns to the button that opened it | yes, same button | Escape did the same, yes |
| Escape on the form closes only the form; focus returns to the opener | yes | yes |
| Escape on See all closes it; focus returns to "See all" | yes | yes |
| From a tile row button: fill, tick, Enter on Mark left | "UiFarah Test is marked as left", focus on "Done" | n/a |
| Enter on Done | form gone, focus on the card heading "Absent without leave" | n/a |
| A refusal is shown and focus stays on the button | "UiLata has a leave or attendance request waiting for a day after 8 Dec. Answer it first, then try again. Nothing was changed." | n/a |
Notes: in a date box Tab first walks the day, month and year parts, so it takes 2 presses to reach the tick (the calendar icon is not a stop in this Chrome). That is the browser's way, not a trap. Logs: /private/tmp/claude-501/s/491756322270/scratchpad/a11y/keys-hr.txt, /private/tmp/claude-501/s/491756322270/scratchpad/a11y/keys-hr-success.txt, /private/tmp/claude-501/s/491756322270/scratchpad/a11y/keys-mgr.txt. Screenshots: /private/tmp/claude-501/s/491756322270/scratchpad/a11y/hr-key-*.png and /private/tmp/claude-501/s/491756322270/scratchpad/a11y/mgr-key-*.png.
- **Not checked:** a screen reader (a person must do it), Safari and Firefox, a phone keyboard.
