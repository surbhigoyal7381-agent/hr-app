# Release 2 review: missing-scan fix, simpler (ALV-490) plus ALV-507 to ALV-511

**Verdict: SHIP WITH FIXES.** The code is right, scoped and tested. But the manager's list does not look like the approved prototype (M1/M3), and three other differences need Surbhi's yes before release.

Reviewed 1 Dec 2026 by the technofunctional reviewer. Risk tier 1. **Advice only: Surbhi decides.**
**Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-r2`, branch `slice/alv-punchfix-r2`. The diff was `bb9918dc..9707876f`. While I was reviewing, HEAD moved to `8c02f698`. That commit is the DevOps agent's, and it changes only `07-devops-inputs.md`, so I read it but did not review it. `origin/dev` is now one commit ahead (`188b4192`, `deploy/nginx.conf` only, not ours), so **rebase before landing**. The spec, the agreed design and the impact analysis exist only as untracked files in the shared checkout `/Users/mac/hr-app/docs/slices/alv-punchfix-simplify/`. I read them there.

## What I ran myself

| Run | Result |
|---|---|
| `node scripts/run_dom_tests.js` (Mac, HEAD) | **35 run, 0 not run, 0 failed** (proven) |
| py `test_punch_fix_release2_alv490` on `pfr2-bench` / `test_site` (mount checked: this worktree) | **6, OK** (proven) |
| py `test_punch_fix_release2_qa` (same) | **8, OK** (proven) |
| Everything else in 03b section 7 and 04b | **not re-run by me**. Those counts are the engineer's and the tester's, not mine |

Not checked: a real browser, a phone, any real tenant.

## Majors

**M1 (P2). The manager's list differs from the approved prototype v10 M1/M3.** This breaks the prototype-parity rule. Proven by comparing `prototype-v4.html` (lines 229-240; it holds the M steps) with `built/r2/manager-list-*.png` and `hdlRow` (portal.js:17889):
- **Desktop.** The prototype draws a table: Person · Day · Scan · Missing · action, with amber "OUT missing" text. The build keeps slice 086's cards. Each card has a timeline strip and a "Punches: … · Shift …" line.
- **Phone.** The prototype row says "20 Nov · IN 9:33 AM only". The build shows the strip and the punches line.
- **Under "Other".** The build shows two help lines the prototype does not have. Spec AC-44 asks for them, but the spec also says the prototype wins.
- **Confirm sheet.** The build uses 086's wording, not the prototype's "Nothing changes until HR says yes."
- **Employee table.** A held row that is open now turns from amber to primary colour (`panels.css:3469`). The agreed design says a held day stands out in yellow.

The behaviour is right: one button, the panel, Ready, Change, one send. The layout differences are not. Smallest fix: get Surbhi's yes to keep the 086 cards (cheapest), or rebuild the rows as drawn.

**M2 (P2). Three spec differences need her yes (raised by the engineer, confirmed in the code):**
- **AC-45 middle state is gone.** Done stays disabled until there is both a time and a reason (`hdlPanelReady`), so "Add a reason to include this day" never shows. This is a fair result of the prototype's panel.
- **ALV-508 leave pill.** It says "Waiting for {manager}" when the server names a manager as approver. Her report asked for "Waiting for HR". This is a business rule only she can set.
- **Picker in a panel, not inline (D10).** This follows the prototype. Agree it in the same yes.

## Minors

**m1 (P3). Notification times ignore the 24-hour switch.** `hmWhen` (portal.js:8204) always draws "1:30 pm" in lower case. It is used in the bell list (8696), the notification card (8743) and the compose screen's "for …" and "Sent / Scheduled for …" (10656, 10866). What happens: HR ticks 24-hour → notifications still say "1:30 pm" → US-13's "the whole portal" is not met. AC-32's literal test passes, because it only checks the listed sites. Fix: build the time part with `ptFmt`.

**m2 (P3). HR's approve message for a set-aside shows a raw time.** portal.js:7587 shows `aside.time + " was set aside."` as "18:00", even in the 12-hour default. Fix: wrap it in `ptStr`.

**m3 (P3). The four round-1 sites have no test.** I confirmed they all use the helper:
- "sent their own time" (7025)
- "arrived from the machine at" and "HR approved the time" (7679-7680)
- "Clocked in" (16812)

One DOM check over all four would protect them.

**m4 (P4, inferred).** Suppose the features reply lands after a manager has opened a row's picker on a 24-hour tenant. The open panel is not redrawn (`loadAvailableFeatures` redraws only Home and My attendance). An hour picked as "1 PM" would then be read as 01:00. The words on screen would show 01:00 before Send, so the user would see it. Rare: deep links already wait for the features reply (`routeWhenReady`).

## Checks the brief asked for

- **12/24 helper.** `ptFmt`, `ptStr`, `ptStamp` and `ptClock` are at portal.js:6526-6547. There is no `toLocaleTimeString` left in `public/js/ess` (proven by grep). My sweep of time fields found only m1 and m2 above. The Confirm block, `pfFit` and the placeholder are fixed (6884-6905, proven). **Payloads stay 24-hour:** `pfHH` is used in `pfxPayload` and `hdlFill`, and the "Not right" box uses `<input type=time>` (proven, plus the DOM tests).
- **`alvoraa_time_24h`.**
  - **Who can write it:** HR Manager or System Manager only. Everyone else is refused and logged as SEC-18 before `_require_hr`; a store's HR is refused and logged as 030-D4 (`hr_api.py:3438-3443`). Proven, and tested by the tester's break test.
  - **Where it is read:** in `get_available_features`, live, outside the cached block (`hr_api.py:1759`). `frappe.db.get_default` goes through Frappe's defaults cache, and `set_default` clears that cache. AC-28's test proves the next read changes with no cache clear.
- **Manager path.**
  - **No server change** except one sentence in `held_team.py:276`.
  - **Direct reports only, and D-B (only the employee can file two times):** proven by the tester's tests, which I re-ran (8 OK).
  - **Limits:** the 50-row and 30-an-hour limits, partial results and the lost-answer recovery are 086 code, unchanged in the diff.
  - **Report's month:** `acHeldForm` builds the panel from the month data the page already has, with no extra call, and sends to `raise_for_report` with the five keys.
- **ALV-511.**
  - `order_by="creation asc"` is a constant (no injection risk), and `_my_requests_between` has one caller (`attendance_correction.py:617`), which keeps the last request per day. Proven.
  - The `day_sheet` guard checks the object, not only the date (6562-6571), so a slow answer for a day that was re-opened is dropped too. Correct.
  - I found no other race in the changed code.
- **NFRs.**
  - **Month view:** no new request.
  - **Manager list:** no new request.
  - **Features call:** one more read of the defaults cache.
  - **No N+1** (one database query per row) added.
  - **`portal.js` size:** 1,426,505 → 1,428,802 bytes, +2.3 KB. That is small, but the file is already 1.43 MB, which is an old debt not caused by this slice.
  - **Seven dimensions:** match the engineer's table in 03b section 8. Data integrity improves (ALV-511, and AC-29 shows no stored time changes).

## Compliance

- **SEC-3:** discharged (`pfHH` plus the AC-41 DOM test).
- **SEC-4/SEC-18:** discharged (the role check plus `test_ac39` and the QA log test). History of changes was dropped under D5 by her decision.
- **SEC-1 (086):** discharged (the QA SEC-1 tests).
- **PRIV:** the refusal log line holds no key and no value (QA test). No new personal data.
- **D3:** the manager's notice line is still with counsel.

## What to delete

- `window.acKind` (portal.js:6502) together with `scripts/087_kind_table_check.js`. No page calls it.
- The `.aco-tbl tr.sel td` and `tr.held.sel td` rules at `panels.css:3466-3467`. The new lines right after them override them, so they do nothing.

## Done well

- The time setting is one allow-list key with no field, patch or migrate, read on the existing call.
- The employee and the manager share one copy of the picker and the words. About 150 lines of gap code were deleted.
- ALV-511 was traced to a real cause (withdraw keeps the old `modified`, so the withdrawn request sorted last and hid the new one) and proven with a test that failed first.

## Before release (not findings)

- **Every tenant that never set the switch goes from 24-hour to 12-hour on the day this ships.** DTC is live. HR must be told first.
- Rebase on `origin/dev` (`188b4192`).
- A real phone and browser look (04b checklist).

## Confidence

- **Proven:** the four runs above, and the code reads with the line numbers given.
- **Inferred:** m4, and that 086's unchanged limits still hold. The diff does not touch them; the 33 tests are the engineer's run, not mine.
- **Not checked:** pages outside `public/js/ess`, Desk, a real browser, a real tenant, and `test_attendance_correction`'s three failures that were there before this slice.

**Subtract pass:** I removed a possible ALV-511 edge case (an approved request followed by a withdrawn one). I could not show that the app allows it.

---

## Round 2 (1 Dec 2026)

**Verdict: SHIP WITH FIXES.** All five round-1 findings and both deletes are done, and Surbhi's 1 Dec decisions are what the code does. One new small fault in the rebuilt manager table (n1, P3) should be fixed or accepted before release.

**Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-r2`, branch `slice/alv-punchfix-r2`, head `a099b26a`. Fix diff `812d5a1d..HEAD` (8 commits, 11 files), read in full. Tests on `pfr2-bench` / `test_site`; its app mounts point at this worktree (checked with `docker inspect`).

### What I ran myself

| Run | Result |
|---|---|
| `node scripts/run_dom_tests.js` (Mac, `a099b26a`) | **35 run, 0 not run, 0 failed** (proven) |
| py `test_held_team_086` | **33, OK** (proven) |
| py `test_punch_fix_release2_qa` | **8, OK** (proven; Frappe printed 8113 s for this run, which is not wall-clock time; I did not look into it) |
| py `test_punch_fix_release2_alv490` | **8, OK** (proven) |

Not checked: a real browser or phone (I compared the engineer's screenshots), `test_held_day_085` (the engineer reports a date-dependent error, ALV-512; I did not re-run it).

### New finding

**n1 (P3). A lone OUT scan is labelled "IN" in the manager's table.** `hdlScans` (portal.js:17879) labels scans by position only, so the first is always "IN". `hdlMissing` (17883) does read `single_is_out`. Scenario: one held day whose only scan has `log_type = "OUT"` (`held_team.py:136`) → desktop row says Scan "IN 6:00 PM", Missing "IN missing"; the phone row says "IN 6:00 PM only". Two parts of one row contradict each other. The panel words and the payload are not affected (the server works the kind out from the time). DTC punches carry no log type, so DTC will not see it; a tenant with phone punches can (inferred). The DOM fixture has no `single_is_out: true` row, so no test could have shown it. Smallest fix: in `hdlScans`, use "OUT" for a lone scan when `r.single_is_out`, plus one fixture row.

### Round-1 findings

| Finding | Now | Evidence |
|---|---|---|
| M1 manager list vs prototype M1/M3 | **Resolved** | `hdlRender`/`hdlRow`/`hdlPhoneRow` (portal.js:17829-17913) draw Person · Day · Scan · Missing · button, amber unfilled rows, phone row "Fri 20 Nov · IN 9:33 AM only", header "N held days in your team", bar "N ready / Send N to HR", sheet "Send N days to HR?", "Name, Day: OUT time", "Nothing changes until HR says yes.", Back. Matches `prototype-v4.html` `mRows`/`mList` (lines 229-240) and `built/r2/manager-list-m1-*`, `-ready-*`, `manager-confirm-sheet-*` (dated 1 Dec 05:57). Strip, punches line and help text are gone. Employee table held+open row is amber again (`panels.css:3467`). Proven. Two small extras the prototype does not draw: the green "Ready" word beside a filled row, and "N scans" / "1 missing" for a multi-scan day (the prototype only has one-scan days). Both acceptable; Ready was named by the engineer. |
| M2 AC-45, leave pill, picker panel | **Decided by Surbhi 1 Dec** | AC-45 dropped: Done still needs time and reason (`hdlPanelReady`, unchanged). Leave label unchanged (no diff in that code). Proven. |
| m1 notification times | **Resolved** | `hmWhen` uses `ptFmt`, keeps lower-case am/pm; DOM test checks both modes. Proven. |
| m2 set-aside raw time | **Resolved** | `ptStr(aside.time)` at portal.js:7580; test R9 in both modes. Proven. |
| m3 four round-1 sites untested | **Resolved** | ZONES loop in `portal_punchfix_release2_test.js` checks all four in 12 and 24-hour. Proven by reading. |
| m4 late setting | **Resolved** | `st.fmt12` stored at draw (6668), read in `ptChosen` (6546); test present. Proven by reading. |
| Deletes | **Done** | `window.acKind`, `scripts/087_kind_table_check.js`, the two dead `.aco-tbl` rules, plus the CSS of the removed cards. Proven. |

### Surbhi's 1 Dec decisions

- **AC-45 dropped:** code unchanged, Done waits for a reason. Proven.
- **Notice line only when `notice_on`:** manager table panel (portal.js:17933, `r.notice_on`) and the month panel (6798, `acPf.notice` set from `d.notice_on` at 7690). The "HR and {name} can read this" line is gone from the table panel, as the prototype draws. DOM tests check on (Sunita) and off (Mohit). Proven. Note: the month panel (`acPfPaint`) still shows "HR and {0} can read this" for a manager; that was not in the round-3 scope and the brief did not ask, so I raise it only as a question for Surbhi, not a finding.
- **Leave label unchanged:** no diff in that code. Proven.

### ALV-513

- `set_org_setting` is `@frappe.whitelist(methods=["POST"])` (`hr_api.py:3438`). Proven.
- **The test can fail for the right reason** (proven by reading Frappe on `pfr2-bench`, not by a break run, because I may not edit source): Frappe's `whitelist()` with no `methods` registers `["GET","POST","PUT","DELETE"]` (`frappe/__init__.py:454-455`), so the old decorator fails the test's first `assertEqual`, and `is_valid_http_method` (`frappe/handler.py:99-110`) would not throw on a GET. The engineer reports a break run too.
- **No GET caller:** all six portal callers (portal.js:25885, 26033, 26078, 26121, 26139, 26156) pass arguments to `gpFetch`, and `gpSend` sends POST whenever there are arguments (18531). No other JS or Python caller in the repo (grep, only comments and DOM tests). Proven.
- ALV-514 (18 other writers that accept GET) is correctly a separate ticket.

### `notice_on`

- **No per-row query.** `month()` calls `notices_are_on` once, for the employee whose month it is (`me.company`, the same as `hold_on`). `held_team._shaped` adds `company` to the existing Attendance read and calls `notices_are_on` once per distinct company on the page (a page is at most 50 rows), not once per row. Proven.
- **No leak.** It is a boolean for the record's own company; it tells the caller only whether that company prints notices, which the caller's screen already implies. No personal data. Proven by reading.
- Test `test_priv1_the_month_says_whether_the_notice_switch_is_on` flips the switch both ways and uses `assertIs`, so it fails if the flag is missing or wrong. There is no Python test for the `held_days` row flag; the DOM test covers the screen side only. Acceptable (P4).

### Delete

Nothing new to delete. The round-3 CSS is two lines.

### Done well

- The rebuild kept every behaviour of 086 (bulk send, partial results, lost-answer recovery) and changed only the drawing, with tests rewritten to read the prototype's own words.
- ALV-513's test checks Frappe's real gate, with a POST control, instead of mocking it.

### Before release

- Fix or accept n1.
- Rebase on `origin/dev`, and tell HR about the 12-hour default before the main push (unchanged from round 1).

### Confidence

Proven: the four runs above and the code reads with line numbers given. Inferred: which tenants can hit n1. Not checked: a real browser or phone, `test_held_day_085`, a live break run of the ALV-513 test.
