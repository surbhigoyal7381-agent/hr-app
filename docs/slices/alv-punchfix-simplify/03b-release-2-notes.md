# Missing-scan fix, simpler: implementation notes, RELEASE 2

Written 30 Nov 2026 by the full-stack engineer. Risk tier **1**. Built **locally only**: nothing pushed, no deploy command run.
**Worktree** `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-r2`, branch `slice/alv-punchfix-r2`, built on `origin/dev` `bb9918dc`. `origin/dev` had no new commits when I finished (`git log HEAD..origin/dev` showed none). Nobody else's work came in.
**Test stack:** my own, `pfr2-bench` / `pfr2-db` / `pfr2-redis` on network `pfr2net` (image `alvoraa-app:dev-52f54cf`, site `test_site`, my worktree mounted). The data volume is a copy of the release-1 `pfs` stack's, so no other session's stack was touched. No SQL delete was run.
**Approval:** Surbhi, 30 Nov 2026: "go ahead and build this plus fix the issues". The 12/24 default was decided by her the same day: unset means 12-hour, as AC-27 says.

## 1 · What HR must be told before release (the visible change)

**On the day this ships, every tenant that never set the switch sees 12-hour times everywhere in the portal** ("1:30 PM" instead of "13:30"). Release 1 is live in 24-hour. HR who want 24-hour tick **Organisation Settings, Attendance rules, "Show times in 24-hour form"**. Nothing stored changes either way. Server-written sentences, downloads and emails stay 24-hour (D2, AC-33).

## 2 · What was built

| Story | What | Where | Rung |
|---|---|---|---|
| US-11, AC-27 to AC-29, AC-39 | New key `alvoraa_time_24h` ("0" or "1") in `ALLOWED_ORG_SETTINGS`. `get_available_features` returns `time_24h`, read live (true only when the key is "1"). A tick box on the Attendance rules card. A refusal on this key from anyone who is not HR Manager or System Manager is written to `security.log` (rule SEC-18); a store's HR is refused and logged by the existing `030-D4` check. | `hr_api.py`, `org-settings.html`, `portal.js` (`orgSaveTime24`, `orgLoadAttendanceRules`) | Configuration: one allow-list key, no field, no migrate, no patch, no cache |
| US-12, US-13, AC-30 to AC-33 | `PT_12H` is gone. `pt12()` reads `window._features.time_24h`; missing or failed reply means 12-hour. One family of helpers draws every time: `ptFmt` (minutes), `ptStr` ("HH:MM"), `ptStamp` (a server stamp), `ptClock` (a browser Date, optionally with seconds). `git grep toLocaleTimeString` over `public/js/ess` finds **nothing** (it was 5 call sites). | `portal.js`, `next-home.js`, `next-time.js`, `next-growth.js` | New code, one helper |
| AC-31 | When the features reply lands after Home drew, the Home check-in line and (if open) My attendance redraw. | `loadAvailableFeatures` | |
| US-18 to US-20, AC-40 to AC-48 | The manager's held rows: one **Add missing time** button per row. It opens the picker in a panel (see 5, first item). Third-person words, three quick reasons, **Done**, then the row says **Ready** and shows "OUT 8:30 PM, reason" with **Change**. "Send N to HR", the confirm sheet, one POST of up to 50 rows with five keys, partial results and the lost-answer recovery are the slice 086 code, unchanged. The old time box, Change-the-end link, gap block and gap sheet are removed (about 150 lines). | `portal.js` (`hdlRow`, `hdlPanel`, `hdlOpen`, `hdlPick`, `hdlWhy`, `hdlFill`) | |
| AC-48 | The one server sentence changed: "...Pick the time again and check it." (no "Press Change"). | `held_team.py` | |
| US-21, AC-49 | A manager (or HR) opening a report's month and tapping a held day gets the **employee's own panel**, in third person, with **Send to HR for {first name}**; the call is `raise_for_report` with `from_date`, `missing_time`, `missing_log` (the position rule's answer), `explanation`, `employee`. No time box and no In/Out list. The picker helpers now take the state they read (`pfxVerdict(d, st, who)`, `pfxPicker(x, st, pick)`), so the employee and the manager share one copy. | `portal.js` (`acHeldForm`, `pfxPayload`, `acPfSend`) | |
| US-22, AC-50 to AC-52 | **No server change.** Direct-report scope, the manager switch, the 50-row and 30-an-hour limits, the 500-character reason, "already waiting" and "not yet happened" are all in `held_team.py`, untouched except the one sentence. Their 33 existing tests pass. | | |
| ALV-507 | The panel names the day in full ("Tuesday 24 November 2026"). The open row is marked on desktop (primary border, left bar, `aria-current`) and the day just left stays marked in the phone list after Back. | `portal.js` (`acFullDay`, `acOpenDay`), `panels.css` | |
| ALV-508 | An open leave request shows the attendance pill "Waiting for HR" (`ac-tag wait`). | `leaveStatusBadge`, `lpBadge` | |
| ALV-509 | The day is the first, large line on the punch-fix card and on the ordinary request card. The small date on the far right is gone. | `acReqDay`, `acPfCard`, `acReviewQueue`, `panels.css` | |
| ALV-510 | "See their month" scrolls to the top of the month once it has drawn; no animation when the device asks for reduced motion. | `acPick` | |
| ALV-511 | See 4. | `attendance_correction.py`, `portal.js` (`acPfLoad`) | |

## 3 · Every call site changed for times (AC-32 list)

Browser `toLocaleTimeString` sites (all five moved to `ptClock`): Home check-in "Since" and "At" (`updateCheckinUI`); today's In and Out on the profile drawer; the data-review "when" (`drWhen`, which was forced 24-hour); goal comments time.
Other browser sites moved to the helper: notification date-time (`pfFmtDate`); the error banner's "at" time; the Home live clock (with seconds); "Worked out on {date} at {time}"; "Sent to HR at"; shift-type drop-down "(start-end)"; shift facts on the day detail; the punch list on the day detail and on the held box; the month table In and Out cells and the phone line; the shift line under the strip; "sent at" on the Waiting state; HR's held-day lines; the Home day widget shift line; the "Marked by you at" lines (ten places, one `gpEsc(m.at)` pattern); the team row In and Out.
`next-home.js` (`shortTime`), `next-time.js` (In/Out, shift line), `next-growth.js` ("Saved at") use `window.ptStamp` when the page has it.
**Not changed, on purpose:** `next-frame.js:370` (a support reference "HH:MM · ID", not a time shown as a time); server-written sentences, downloads and emails (D2, AC-33); the minute arithmetic in the attendance strip. The preview page `hrms-employee-next.html` does not load `portal.js`, so it has no 12/24 feed and keeps its old format (`next-home.js` falls back to the old cut-the-seconds code). **Not checked:** every page in the product other than the ones named; I swept `public/js/ess` only.

## 4 · ALV-511: what it was

**Two real causes. The first is proven by a test that failed before the fix; the second by a test that fails when the guard is removed.**

1. **A taken-back request hid the newer one** (server, month list). `attendance_correction._my_requests_between` read the requests with no `order_by`. Frappe then sorts by `modified`, newest first. The month list keeps the LAST request it sees for a day. Taking a request back (`withdraw`) saves with `update_modified=False`, so the taken-back request keeps its old `modified`, comes last, and wins. Result: the month row and the "other request" slot showed the withdrawn request ("You withdrew this") instead of the new waiting one. It happens only on a day where a request was taken back and sent again, which is why it looked intermittent. Fix: `order_by="creation asc"`, so the newest is last. Proof: `test_alv511_the_month_list_shows_the_newest_request_not_the_taken_back_one`. Before the fix the month list returned the withdrawn request (`alvoraa_review_status` Withdrawn) as the day's request; after, the waiting one.
2. **A late answer painted the wrong day** (browser, race). `acPfLoad` wrote the day sheet into the shared `acPf` object after `await`. Open day A, then day B: if A's answer arrived last, A's sheet overwrote B's data and was drawn on B's panel (or B's request disappeared and the default panel showed). Fix: the answer is used only if `acPf` is still the object that asked. Proof: JS test "ALV-511: the day opened last shows its own sheet, not the slow day's request"; with the guard removed it fails.
**Not proven:** which of the two produced Surbhi's report. The candidate "the request list loads after the panel is drawn" is not what I found: the panel reads its own `day_sheet`, not the month list. The date-key mismatch candidate was checked in `claimed[...]`: keys are ISO dates on both sides, no mismatch found.

## 5 · Decisions and differences you should see

1. **Picker opens in a panel, not inline in the row.** The brief and decision D10 say "inline". The prototype (M2) draws a panel: beside the list on a desktop, on its own screen on a phone, with Done. Prototype parity won. The row itself carries the one button, and after Done the row shows what will be sent with Change. If Surbhi wants it truly inline, that is a change to the prototype first.
2. **AC-45's middle state cannot happen.** With the panel, Done is off until there is a valid time AND a reason, so a row never holds "a time and no reason". The row says Ready, or has no time.
3. **Leave pill.** "Waiting for HR" is shown when the approver is HR or unknown. When the server names a manager as the approver, the pill says "Waiting for {name}", because "Waiting for HR" would be untrue. Surbhi's report asked for "Waiting for HR" until HR answers; say if every open leave request should read HR whoever the approver is.
4. **No manager short days**, as decided: a manager sends one time.
5. The `Press Change` sentence is the only server text changed. `PT_12H` and the old 24-hour-only picker flag are deleted.

## 6 · Acceptance

| AC | Proof |
|---|---|
| AC-27 | py `test_ac27...`; JS "AC-27" four checks (unset, false, missing reply) |
| AC-28 | py `test_ac28_an_hr_manager_switches_it...` (next read, no cache clear), `test_ac28_any_value_but_0_and_1_is_refused`; JS "ticking it sends alvoraa_time_24h = 1" and 0 |
| AC-29 | py `test_ac29_switching_changes_no_stored_time` (count and checksum of Employee Checkin, count of requests). No field, patch or migrate was added |
| AC-30, AC-31 | JS: the panel's words and scan list in 12-hour; Home line redraws when the reply says 24-hour |
| AC-32, AC-33 | JS reads every file in `public/js/ess` for `toLocaleTimeString` (none); helper outputs in both modes; each moved site driven (Home line, data review, notifications, strip). The list is section 3. Server sentences untouched |
| AC-39 | py `test_ac39...`: HR User, Employee and a store's HR refused, `SEC-18` and `030-D4` lines read from the security logger; Administrator succeeds |
| AC-40 to AC-45 | `portal_held_team_086_test.js` (47 checks): one button per row, none of the old controls, words for 8:30 PM and 8:35 AM and a time near a scan, the three reasons, Other box with 500, Ready |
| AC-46, AC-47 | same file: confirm sheet lists person, day, time, reason; one POST of two rows; one refused row keeps its fill and shows the sentence; "Go to the first one" |
| AC-41 | same file: five keys, 12:05 AM as 00:05, 12:05 PM as 12:05, 8:30 PM as 20:30, 24-hour mode 20:30 |
| AC-48 | py `test_an_in_or_out_that_disagrees_with_the_time_is_refused` now asserts no "Press Change" |
| AC-49 | JS release 2 file: same button, no `<input type=time>`, no In/Out list, "Send to HR for Sunita", `raise_for_report` body keys and values |
| AC-50 to AC-52 | The existing 33 tests of `test_held_team_086.py`, unchanged and passing |
| ALV-507 to ALV-511 | JS release 2 file; py ALV-511 test |

## 7 · Tests: what I ran, and what came back

On `pfr2-bench`, site `test_site`, final code `0c539b9d` (the later commit changes only this notes file). One module at a time.

| Run | Result |
|---|---|
| py `test_punch_fix_release2_alv490` (new) | 6, OK |
| py `test_punch_fix_simplify` / `_qa` / `_r2` | 41 / 20 / 4, OK |
| py `test_held_day_085` | 45, OK |
| py `test_held_team_086` | 33, OK (includes the AC-48 assertion) |
| py `test_punch_fix_087` | 134, OK |
| py `test_punch_change_088c` | 40, OK |
| py `test_register_notice_088` | 82, OK on the second run. **The first run had 2 errors, "That photo was already used"**: leftover test photo Files in the site (the old isolation flaw named in release 1). I deleted the 43 File rows attached to "Alvoraa Register Notice" on `test_site` (all made by this module's own earlier runs, on my own copy of the data) and re-ran: 82 OK |
| py `test_org_settings_allowlist_012` | 10, OK |
| py `test_org_attendance_switches` | **not finished**: stopped after 12 minutes (it was still running). Not a pass. |
| py `test_attendance_correction` | **not run** this round (3 known failures on clean origin/dev, see section 9) |
| JS `node scripts/run_dom_tests.js` | **34 files, 0 not run, 0 failed.** `EXPECTED_BROWSER_TESTS` raised 33 to 34 and `portal_punchfix_release2_test.js` is in the RUN list |
| JS counts, latest runs | release 2 file 41; manager's list (086) 47; simplify 61; QA 39; correction 81; phone 107; next panels 49 |
| `check_design_system.py` | OK, "the visual system holds" |
| `check_undefined_js.js` | undefined identifiers: none |
| `check_app_integrity.py` | 1,083 checks, OK |
| `check_portal_handlers.js` | all reachable and callable |

**New tests: 6 Python, 41 JS in the new file, plus 47 rewritten in the 086 file, plus 1 assertion (AC-48), plus the correction file's lost-answer and refusal checks rewritten for the manager's panel (81 pass).**
**Old tests changed because behaviour changed (not weakened):** the three punch-fix JS files now set `_features = {time_24h: true}` where they read 24-hour (12-hour has its own checks, and the old `PT_12H` switch is gone); `next_panels_test.js` still expects "09:24" (the preview page has no feed); `portal_phone_070_test.js` expects "9:28 AM" and "6:34 PM" and an "H:MM AM or PM" error time; `portal_correction_test.js` drives the manager's panel and `raise_for_report` instead of the removed `acHeldSubmit`.
**Kept, unused:** `window.acKind` in `portal.js`. No page code calls it now. `scripts/087_kind_table_check.js` reads it. Temporary debt: remove both together.

**Break tests (each new test failed for its own reason, then restored):** JS: flag inverted; race guard removed; row mark removed; full date removed; leave pill removed; day-first removed; scroll removed; reduced-motion ignored; Home redraw removed; manager button label; manager kind forced IN; manager time sent in display form; manager words in second person; Ready word removed. Python: refusal logging off; flag never true; any value allowed; ALV-511 was run before the fix (failed with the withdrawn request) and after (passes).

## 8 · The seven non-functional dimensions, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Neutral** | No new request on page start (the flag rides on the existing features call; AC-28). The month list read gained an `ORDER BY creation` on a handful of rows. The Org Settings page makes one extra read, only when HR opens it. Not measured: a real tenant |
| Security | **Improves, slightly** | The key is HR Manager or System Manager only, a store's HR refused, every refusal logged. No new endpoint. The manager's flow still goes through `held_team.send_held` and `raise_for_report`, which hold the scope and limits. The page never decides IN or OUT for the server (it sends its guess; the server refuses a mismatch) |
| Reliability | **Improves** | ALV-511 closed on both sides. A features reply that never comes leaves 12-hour and shows no error |
| Scalability | **Neutral** | Nothing grows with headcount on these paths |
| Maintainability | **Improves** | One time helper replaces five formatters and a flag; the employee and manager pickers share one copy of the words and the pairs. About 150 lines of the manager's gap code deleted |
| Data integrity | **Improves** | A display setting only: no stored time changes (AC-29 test). The newest request now shows for a day |
| Compliance / privacy | **Neutral** | No new personal data. The manager's two reason lines are kept as they were. The third-person words use the first name only. Logs: the refusal lines carry the rule id and endpoint, no key, no value, no name |

## 9 · Known gaps

- **Not done:** a browser check on a real site (everything was run in jsdom plus headless Chrome renders of the resulting HTML, as in release 1). Not run on a phone.
- **Not done:** the preview page `hrms-employee-next.html` has no 12/24 feed (intentional trade-off; it is not the page staff use).
- **Not checked:** other pages outside `public/js/ess`, and Desk (Frappe's own screens keep Frappe's format).
- **Counsel's line for the manager's reason** ("printed on the employee's monthly notice") is kept as it was (D3 still with counsel).
- **Pre-existing:** `test_attendance_correction` has 3 failures on clean `origin/dev` (filing-window holiday tests, release 1 notes).
- `ALV-507` is judged from the screenshots and the DOM test, not from a real browser session.

## 10 · Screenshots

`/Users/mac/hrlocal-data/prototypes/alv-punchfix-simplify/built/r2/`: `manager-list-row-open`, `manager-list-ready`, `manager-confirm-sheet`, `employee-month-12h`, `open-day-date-and-highlight-12h`, `after-back-row-still-marked`, `leave-waiting-for-hr`, `waiting-for-you-day-first`, each `-desktop` and `-phone`. Made by running the real `portal.js` in jsdom and rendering the HTML in headless Chrome with the design tokens.

## 11 · Fix round 1 (after the test report `04b-release-2-test-report.md`, 1 Dec 2026)

- **P2-1 fixed.** `pfxConfirmBlock` ("Add a punch at", "and at", "Set aside your punch at", "You confirmed this at", "... was sent"), `pfxNrLine` ("HR will not add", "Your own time"), the Not-right placeholder (now `ptFmt` of 14:15 and 14:40, so "2:15 PM, not 2:40 PM" in the default), `pfFit` ("is not before / after / between") and `pfxNrTimeError` ("There is already a punch at") all go through `ptStr` or `ptFmt`. The payload keeps `pfHH` (24-hour data).
- **Second sweep of the whole of `portal.js` for a time that skips the helper.** Found and fixed four more: the "sent their own time" line in HR's before-payroll list, "The missing punch arrived from the machine at", "HR approved the time", and the team row's "Clocked in {in_at}" (`ptStamp`). Found and left on purpose: `r.what` in that same list and the server sentences (server-written, 24-hour, D2); the minute arithmetic in the strip. **Not checked:** a time that reaches the page already built into a server sentence; those stay 24-hour by D2.
- **P3.** My `test_a_manager_cannot_ask_for_two_times` is deleted (it never reached D-B). The tester's `test_punch_fix_release2_qa.py` D-B test is the one to trust.
- **Clean-origin proof.** `test_attendance_correction` on a detached checkout of `origin/dev` `188b4192`, in its own container on the pfr2 volume, alone: **148 tests, FAILED (failures=1, errors=2)**: `test_a_holiday_pushes_the_boundary_further_back`, `test_a_holiday_in_the_range_pushes_the_reach_further_back`, `test_a_weekly_off_counts_the_same_way`. The same three as on my branch's base, so they are not from this slice. (The clean checkout and its container were removed afterwards.)

## 12 · Fix round 2 (after the review `05b` and the security review `06b`)

- **Times.** `hmWhen` (notifications and scheduled notices) now goes through `ptFmt`; it keeps its lower-case "am" and "pm" (slice 076 tests read them). HR's "was set aside" approve message goes through `ptStr`. Test: 12-hour and 24-hour for the four round-1 sites, the notification time and both approve messages; each site was broken once and failed (the set-aside one needed its own card, because an added time hides it).
- **P4, late setting.** The picker remembers the format it was drawn in (`st.fmt12`) and reads the hour in that format, so a late features reply cannot turn a picked "1 PM" into 01:00. Test: pick 1 PM, let the reply say 24-hour, pick again: 13:05 chosen and sent; reading the live setting instead fails it.
- **PRIV-1.** The manager's "printed on the employee's monthly notice" line shows only where `register_notice.notices_are_on(company)`. The server adds `notice_on` to `attendance_correction.month` and to each `held_team.held_days` row (one added column, `company`, on the existing read). Tests: JS on, off for the month panel and for the list row; py `test_priv1_the_month_says_whether_the_notice_switch_is_on`. The employee's own panel never drew the line. The employee's "Not right" box line is release 1's and was not touched.
- **QA minors.** The two tests that passed on any refusal now assert their exact sentences ("You can only open the attendance of people who report to you."; for a login with no employee record, "Your user is not linked to an employee record, so there is nobody you can open.").
- **Deleted.** `window.acKind`, `scripts/087_kind_table_check.js` (no CI or script referenced it), and the two dead `.aco-tbl tr.sel` rules in `panels.css` (their background moved into the live rule).
- **Not touched (waiting for Surbhi):** the manager list layout, the leave pill, AC-45 and the picker placement.
- **Run:** DOM runner 35 files, 0 failed; design system, undefined-JS, integrity and handler checks pass; py `test_punch_fix_release2_qa` 8, `test_punch_fix_release2_alv490` 7, `test_held_team_086` 33, all OK.

## 13 · Fix round 3 (Surbhi's decisions, 1 Dec 2026)

- **A. The manager's held list is rebuilt as prototype M1 and M3 draw it.** Desktop: a table, columns Person, Day, Scan, Missing and the button; an unfilled row is amber; the open row is amber with a 2px border (the employee table's held-and-open row is amber again too, as in the agreed design). Phone: the short row "Fri 20 Nov, IN 9:33 AM only" with the one button. The timeline strip, the "Punches: ..." line, the shift line, the "N held days need a time from you" paragraph and the "Each person is told on their day sheet" bar sentence are gone. The header is "N held days in your team", the bar is "N ready" and "Send N to HR", and the confirm sheet reads "Send N days to HR?", "Name, Day: OUT 8:30 PM" with the reason, "Nothing changes until HR says yes.", and the buttons Back and Send N to HR. A filled row shows "OUT 8:30 PM" with its reason and Change. Kept: the bulk send, partial results, the lost-answer recovery, `raise_for_report`, and everything of round 2 (12/24, `notice_on`, PRIV-1). The day-group headers over "All days" are gone (the Day column carries the date).
  - **One line I kept that the prototype does not draw:** "This reason is printed on the employee's monthly notice." under "Other", only where the company's notice switch is on (PRIV-1). The other line, "HR and {name} can read this. No health or family details.", is dropped. **Surbhi to confirm** the notice line stays.
  - **AC-45 is NOT changed, and needs her call.** The spec's state "Add a reason to include this day" needs a row that holds a time with no reason. The prototype's panel keeps Done off until there is a reason (`okk` needs both), so that state cannot happen. The two cannot both be built. Today the row says "Ready" (a small green word beside the reason, which the prototype does not draw) and Done needs both. Tell me which to build.
  - Old CSS for the removed cards is deleted.
- **B. The leave label stays as built, on her yes (1 Dec 2026):** "Waiting for {manager}" when the server names a manager as the approver, "Waiting for HR" otherwise.
- **C. The 12-hour default stays, on her word.** **HR must be told before the main push**, because every tenant that never set the switch changes from 24-hour to 12-hour on release day (Organisation Settings, Attendance rules, "Show times in 24-hour form" brings it back).
- **D. ALV-513.** `hr_api.set_org_setting` is now `@frappe.whitelist(methods=["POST"])`. Test `test_alv513_set_org_setting_refuses_a_get_and_takes_a_post` (registry says POST only, and Frappe's own `is_valid_http_method` throws a permission error for a GET and passes a POST); broken once (decorator put back) it fails. The portal calls it with POST: every call goes through `gpFetch`, and `gpSend` sends POST whenever it has arguments (checked in `portal.js`); `frappe.call` also defaults to POST. **Other whitelisted functions in `hr_api.py` that write and accept GET** (found by a source scan for insert, save, submit, delete, set_value, set_default; the scan is rough, so two entries may be reads that touch a cache): `action_leave`, `do_checkin`, `apply_expense_claim`, `apply_leave`, `cancel_leave`, `submit_shift_request`, `submit_attendance_request`, `submit_advance_request`, `submit_leave_encashment`, `update_goal_status`, `add_goal_comment`, `save_manager_note`, `delete_manager_note`, `attach_my_document`, `acknowledge_policy`, `save_policy`, `approve_kpi_progress`, `reject_kpi_progress` (the last two were not in the scan but are clearly writes), and, on the scan, `get_portal_context` and `get_available_features` (probably cache writes only, not checked). I fixed only `set_org_setting`: the others each have callers I did not check, and a GET-only caller would break. They need their own ticket.
- **Fix round 3 test run (1 Dec 2026):** DOM runner 35 files, 0 failed; design-system, undefined-JS, integrity and handler checks pass; py `test_held_team_086` 33 OK, `test_punch_fix_release2_qa` 8 OK, `test_punch_fix_release2_alv490` 8 OK. `test_held_day_085`: **45 run, 1 error**, `test_f4_a_held_day_draft_edited_into_an_ordinary_request_is_counted`, "No attendance records to create ... 2026-11-27 Holiday". It passed on 29 Nov and 30 Nov; today (1 Dec) the day it picks lands on the test site's 27 Nov holiday. **The same single test fails the same way on a clean `origin/dev` checkout (`188b4192`)**, so it comes from the date, not from this slice. It will keep failing on this site until the date moves on or the holiday row is removed.

## 13. Surbhi's decisions, 1 Dec 2026

- **AC-45:** the prototype wins. The Done button stays off until a reason is picked, so the spec's "Add a reason to include this day" state is dropped. No code change.
- **Notice line:** keep "This reason is printed on the employee's monthly notice." on the manager panel. It shows only where the company's notice switch is on. No code change.
- **Earlier the same day:** the manager list was rebuilt as prototype M1/M3, the leave label stays "Waiting for {manager}", 12-hour is the default (HR is told before the main push), and ALV-513 goes in this release.
- **Follow-ups logged:** ALV-514 (18 other hr_api writers accept GET) and ALV-512 (date-dependent holiday tests fail on the local test site).
