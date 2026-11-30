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
