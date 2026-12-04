---
slice: 096-manager-bulk-attendance-fixes
artifact: 05-review (senior architect review, step 5)
author: hrms-technofunctional-reviewer
date: 2026-12-04
risk tier: 1
---

# 096 · Review

**Verdict: SHIP WITH FIXES.** No P0 or P1. Two P2 (Major) findings need a small fix, or Surbhi's written acceptance, before a push to `dev`: the lock that stops a double send for one person probably does not work (finding 1), and an employee's question to HR can vanish while the screen says "Sent to HR" (finding 2). `SHIP` here would mean "ready to present for push approval". It is never permission to push.

**I could not run anything.** I was told not to start the `alv096-*` containers and not to use the shared bench. Every test figure below comes from `03` and `04`, and is labelled as theirs. The one figure I re-measured myself is the page weight.

## 0 · Where I looked

| Item | Value |
|---|---|
| Worktree | `/Users/mac/hr-app/.claude/worktrees/096-manager-bulk-attendance-fixes` |
| Branch, tip | `slice/096-manager-bulk-attendance-fixes` at `4709b53c` |
| Diff | `git diff origin/dev...HEAD`. Merge base `2e7169c3`. 12 code and test files, the rest docs |
| Incoming work | `origin/dev` has one newer commit, `7de7dcba` (adds `.claude/agents/portal-video-maker.md`, 3 lines of `CLAUDE.md`). It touches no slice file. The branch has 17 commits, 0 merge commits, all by one author. Nothing foreign came in |
| Stock hrms | Read in this worktree: `hrms/hrms/hr/doctype/attendance_request/attendance_request.py` (vendored in the repo) |
| Frappe core | Not in this repo. I read Frappe **16.22.0** from another project on this Mac (`/Users/mac/Recruitment-ai-app/recruitment-AI-automation/frappe`) only to check how a transaction starts. The test stack runs 16.35.0 (per `03`). **The version difference is not checked** |
| Ran | `wc -c` and `gzip -9` on `portal.js` before and after. Nothing else |

Labels: **proven** = I read the code or ran the command. **inferred** = follows from what I read, basis named. **not checked** = I did not, or could not, look.

---

## 1 · Blockers (P0 / P1)

None found.

---

## 2 · Majors (P2: fix or accept in writing before the push)

### M1 · The double-send lock in `send_bulk` probably does not stop a second request for the same person (SEC-7, AC-60/61) — inferred, high confidence

- **Where:** `held_team.py`, `_file_bulk_row`. The plain read of the first Absent day (`frappe.get_all(ATTENDANCE, ... status "Absent" ...)`) runs **before** the lock `punch_fix.day_row(..., for_update=True)`. Then come the plain duplicate read and `raise_for_report`.
- **What 086 relied on:** `_file_one` (`held_team.py:268-271`, comment) does **no** read before its lock. That is on purpose: "`send_held` committed just before this row, so the plain duplicate read below starts a fresh snapshot after the lock and SEES the first one's request." 096 copied the lock but put a read in front of it.
- **Failure scenario:** a manager has two tabs open, or a phone and a laptop, and sends the same person within the same moment. **T1** and **T2** each commit, then each reads the Absent day. Under InnoDB's default REPEATABLE READ, that first plain read fixes each transaction's view of the data. T1 takes the lock, finds no duplicate, files, and commits. T2 then gets the lock, but its duplicate read and stock's `validate_request_overlap` still read the **old** view. They see no request, so T2 files a **second waiting request for the same person and the same days**. Two sends where the first Absent days differ also lock different rows, so they never wait on each other at all.
- **Why it is wrong:** SEC-7 says a replay or double send files nothing new. The impact analysis (section 7, Data integrity) and `03` both list "the day-row lock + a plain read" as the guard.
- **What it rests on:** the code order, which is **proven**. Frappe starts transactions with a plain `START TRANSACTION` (`frappe/database/database.py:1174` in 16.22) and sets no isolation level for MariaDB (`grep -i isolation` finds none), which is **proven for 16.22**. The isolation level on DTC, aahr and the test stack is **not checked**. No test exercises two real connections: `04` lists this as a gap.
- **Harm:** two requests, one person, the same days. HR would decide both. Approving the second rewrites the same status, so pay is not doubled (inferred from stock `create_or_update_attendance`). It does cost a monthly-limit slot, and it is the exact case the lock was built for.
- **Smallest fix:** take a lock before any plain read. For example, lock the Employee row by its name first: `frappe.db.get_value("Employee", employee, "name", for_update=True)` as the first statement of `_file_bulk_row`. That lock is per person, so it also covers two different date ranges. Then prove it with a two-connection test, failing first.

### M2 · An employee's question to HR is lost when no HR user has that employee in scope, but the screen says "Sent to HR" — proven by reading

- **Where:** `punch_fix.py`, `ask_hr`. The loop is `for user in _hr_in_scope(...)`, and the function returns `{"ok": True}` whatever happens. `bkAskSend` in `portal.js` then shows "Sent to HR. Your day stays as it is until HR decides."
- **Failure scenario:** one of these is true:
  - the employee has no branch while every HR user is limited to a branch (`access.permitted_employees`: "An employee with no branch is outside it", `access.py:350-358`);
  - or the company's HR work is done by a System Manager only (System Manager is left out of the recipients, by spec).
  
  Then `_hr_in_scope` returns `[]`. No ToDo is written and no bell rings. The words are stored **nowhere**, yet the employee is told they reached HR. Because no ToDo exists, the link comes back on the next load, which reads as a fault.
- **Why it is wrong:** the slice's whole promise to an employee who did not file the change is "tell HR". A false "Sent" on the one channel for an objection is a privacy and trust failure, and it bears on pay (rung 1-3 of the priority order).
- **How often:** not checked on any tenant. It needs a read of HR users and their User Permissions on DTC and aahr.
- **Smallest fix:** when `_hr_in_scope` is empty, refuse in words before writing anything ("Nobody in HR can receive this in the app. Please speak to HR directly."), and add a test for it. Falling back to System Manager is the other option, and it needs Surbhi's yes, because the spec names HR Manager and HR User only.

---

## 3 · Minors (P3: can ship if written down with an owner)

| # | Finding | Label | Smallest fix |
|---|---|---|---|
| m1 | **Anyone with ToDo create rights can block an employee's question.** `_query_todos` (`punch_fix.py`) treats **any** ToDo with `assigned_by` set and a description starting "`<request name> `" as "already asked", with no check on who made it. Scenario: the filing manager knows the request name and creates such a ToDo for himself through Desk or REST. The employee's link then disappears, and `ask_hr` refuses with "You have already sent HR a message". Rests on stock ToDo permissions letting any desk user create their own ToDo: **not checked** for portal managers | inferred | Also filter on `owner` (or `assigned_by`) = the request employee's `user_id` |
| m2 | **Wrong words on the several-people screen.** `bkRender` always prints "The day would be marked Present." For **Work From Home** the day becomes Work From Home (`status_cards` says so itself). The prototype (`prototype-v8.html:333`) prints the reason's own result | proven | Use the chosen reason's result, as the prototype does |
| m3 | **Raw ISO dates on the employee's block.** "Sunita Rao sent this on 2026-11-17", and "HR approved this on 2026-11-17". The prototype says "12 Nov 2026". The DOM test pins the ISO form (`portal_bulk_fix_096_test.js`, AC-79 and AC-83 checks), so it would stay | proven | Format with `bkDay` / `acNiceDay` and update the two checks |
| m4 | **The privacy hint was dropped from the several-people screen.** The prototype's `s_each_h` and `s_share_h` say "HR and the person can read it. No health or family details." The build keeps only "No health or family details." (placeholder) and shortens the copy help. The manager is no longer told **the employee reads the reason** | proven | Restore the two prototype lines |
| m5 | **Other drift from prototype v8** (not agreed by Surbhi): no "← Back to the whole team" link on the several-people screen; no "Go to the first one" button on a partly refused banner; the one-person form does not switch to "HR decides once, for all {n} days"; the month page shows "Covers N days" without "4 Absent, 1 weekly off" (AC-4 partial, already listed in `03`); the employee block has no heading "Your manager asked HR to change your attendance", no "If this is not right, tell HR now" line, and no Back button on the question box. The link text "Anything not right? Tell your HR." is the agreed polish, **not** drift | proven | Show Surbhi the list; build what she keeps |
| m6 | **The override now runs a different path on every Attendance Request, which the approved strategy said it would not.** `00` section 4 said "Not touched, on purpose: `overrides/attendance_request.py`". Fix round 1 changed it for all four doors (employee, manager, 086, HR Desk). Outcomes match stock: I compared it line by line with stock `validate_no_attendance_to_create` (`attendance_request.py:57-77`), and the refusal condition is identical. The one visible change is that a run of 2 or more days that are all off is refused in words, not stock's table, for an employee's and HR's own filings too. Upgrade risk: the override now **re-implements** stock's refusal test instead of calling it for multi-day requests. A future hrms change to that method would be silently skipped. `test_punch_fix_087` pins only that it is the sole override | proven (equivalence by reading); the 3-door tests are theirs | Record Surbhi's yes to the wider reach. Add one line to the docstring naming the stock lines it mirrors |
| m7 | **The lost-answer recheck miscounts people ticked on page 2.** `bkLost` re-reads only `start: 0` (50 rows). A ticked person beyond row 50 is missing from `still`, so they are counted as "now waiting with HR", and their typed reason is wiped, even if nothing was filed. Needs a manager with more than 50 Absent reports in the range, plus a lost answer | proven (code), rare | Re-read every page, or count only people present in the re-read |

## 4 · Nits and P4 (backlog)

- `portal.js` grew by **+26,093 bytes raw, +6,499 gzipped** (my measurement: `wc -c` and `gzip -9`, `2e7169c3` against `4709b53c`). The budget (OPS-8 / AC-103) was about 25 KB raw and 8 KB gzipped, so raw is about 0.5 KB over and gzipped is under. `03` said +25,542 before the later commits. **proven**
- `bkAskSend` has no guard against a double press. Two fast calls can both pass the `_query_todos` check, which gives two ToDos and two bells for each HR user. **inferred**
- `my_requests`: `frappe._dict(r, alvoraa_missing_time=r.get(...), alvoraa_set_aside=r.get(...))` re-sets keys `r` already has (`request_fields()` includes both). It can be deleted. **proven**
- `status_cards` says "Absent to Present / Work From Home" for any manager-filed status request, including an older one-day "Other" or half-day request, where the start state or result differs. **proven**, low reach.
- `to_review` and `status_cards` run `description LIKE 'name %'` across all ToDos (up to 50 OR'd) on every HR queue load and every employee list load that holds a manager-filed request. `description` has no index. Fine today (small ToDo tables, **not checked**). Watch it.

---

## 5 · AC verification (grouped; I walked the code for the rows marked "me")

| AC | Status | Evidence |
|---|---|---|
| 1-3, 5, 9, 12 Last day box, payload | met | me: `bkLastBox`/`bkLastToSend`, shown only when `is_self === false`; DOM checks (theirs) |
| 4 "Covers N days. 4 Absent, 1 weekly off" | **partial** | month page shows only "Covers N days" (`03` known gap) |
| 13-18, 20-22 server range rules | met | me: `_range_rules` (future day, 7 days, six reasons, no half day, final slip, Held, overlap in words); `TestRangeRules` (theirs, break-tested per `03`) |
| 19 approval writes nothing on a day off, and an all-off run is refused in words | met (one tenant shape) | me: override equals stock; QA `TestApprovingARange` and `TestTheOverrideOnEveryOtherPath`. **Gap kept:** the DTC case where the weekly off comes from the shift's list |
| 23, 55 scope per row | met | me: `_team()` plus a per-row `team` check, then `raise_for_report`'s own direct-report check; tests (theirs) |
| 25-32 list | met | me: `bulk_days` keys (id, name, kind, dates); 4 queries (their measurement) |
| 39, 43, 53 cap 20 | met | me: `BULK_MAX_ROWS = 20`, `BK_MAX = 20`; Surbhi's decision |
| 48 lost answer | met as re-decided (15 s shared) | me: `{lostAnswerHandled: true}`; see m7 |
| 52, 68 ten sends an hour | met | me: `_limited(SELF_KEY,"user",10,3600)`; QA HTTP 11th-send test (theirs) |
| 60, 61 lock and replay | **partial** | sequential replay is tested (theirs). Concurrent: see **M1** |
| 62 "One of N" = rows in the send | met (Q8) | me: `ac.batch_line(len(clean))` |
| 65 budget | missed, **accepted by Surbhi** | 20 people = 2,349 queries / 3.02 s (theirs) |
| 74-77 D-2 | met | me: `manager_status` term in `_own_the_confirm_fields` (not the employee, not HR, no time, no cut, no half day, one of six); break-tested (theirs) |
| 79-87 employee block | met, wording drift | me: `status_cards`, `day_sheet` spanning read; m3, m5 |
| 80 batch line hidden from employee | met | me: `_without_batch_line` in `my_requests` and `_my_requests_between`; `_reason_of` takes text before the first blank line, and `send_bulk` collapses blank lines in the reason |
| 91-94 HR card | met | me: day count, `query_in_todo` for HR only |
| 109-117 ask HR | met except the empty-recipient case | me; **M2**, m1 |
| 118 private to HR | met for the filing manager (form load, REST, timeline, Notification Log) | `TestQ13QueryIsPrivate` (theirs; break-tested per `03`) |
| 119 audit from the request alone | **partial, accepted debt** (Q13 = B) | the words are in a ToDo, which HR or the employee can delete |
| 120 no counts per manager | met by reading | no test (`04` gap) |
| 121 HR count this month | met | me: `_manager_waiting`; `TestHrCount` (theirs) |

I did not walk all 121 ACs one by one in the code. The rows above are the ones I checked myself, plus `04`'s mapping for the rest.

## 6 · NFR, the seven dimensions: before → after

| Dimension | Impact analysis said | What the code does (measured where possible) |
|---|---|---|
| Performance | degrades slightly; 50 people about 300 queries, 2 s | **Degrades.** 20 people = 2,349 queries / 3.02 s (theirs, local stack), **accepted by Surbhi**. The list = 4 queries. Every single filing got cheaper: one pass over the days instead of two (10 people 1,441 → 991 queries, theirs). Page +26,093 raw / +6,499 gz (mine). New reads: `day_sheet` +1 query always; `my_requests` +4 only when a manager-filed request is listed; `to_review` +1 unindexed LIKE on ToDo |
| Security | improves, Q13 open | **Improves.** Server-side range rules on every door; scope per row; POST, rate limit, no cache. Q13 closed (manager reads none). New: m1 (forged "asked") |
| Reliability | improves | **Mixed.** Per-row commit and rollback are correct (`_undo_row` falls back after a deadlock). **M2** (lost question) and **M1** (lock) are new holes |
| Scalability | neutral | Neutral. At most 20 × 10 = 200 requests an hour per manager, one worker held about 3 s |
| Maintainability | degrades slightly | Degrades slightly. +~270 lines of JS in one `bk*` block; `send_bulk` is a deliberate copy of `send_held`; the override now mirrors stock logic (m6). The span check is written 3 times (`_range_rules`, `_bulk_dates`, JS) |
| Data integrity | neutral | **Neutral at best**: a duplicate request is possible under concurrency (M1). No cache, so nothing to invalidate |
| Compliance / privacy | improves, with residuals | Improves (the employee sees what was filed; the batch size is hidden; the query stays with HR). Residuals: M2, m4, the ToDo-based audit (accepted) |

## 7 · Compliance (spec section 15)

| Obligation | Mechanism | Test | Result |
|---|---|---|---|
| A reason on every request filed for someone else (ALV-418) | `raise_for_report` refuses blank; `send_bulk` passes each row's own words | `test_each_kind_of_bad_row...` (theirs) | discharged |
| Confirm (ALV-419) not applied to a manager's status fix | D-2 term | `TestNoConfirmForAManagersStatusFix` | discharged as Surbhi decided (C1, counsel not asked) |
| Pay accuracy: no change over a paid day | final-slip query in `_range_rules` | `test_a_day_on_a_final_salary_slip...` | discharged for ranges and bulk (single day unchanged, by decision) |
| The employee sees changes made in their name (PRIV-4) | `status_cards`, `day_sheet` spanning | `test_every_covered_day...` | discharged (no-login staff excluded, accepted) |
| Batch size never shown to the employee (PRIV-3) | `_without_batch_line`, `_reason_of` | break-tested (theirs) | discharged |
| Query private to HR (AC-118) | ToDo with no reference; bell carries no words | `TestQ13QueryIsPrivate`, QA peer test | discharged for the manager; **partial** for delivery (M2) |
| Free text goes nowhere new (PRIV-2) | Error Log holds counts and ids only | `test_the_reason_goes_nowhere_new` | discharged (the `logs/*.log` scan is a gap, `04`) |
| Retention of the query text | ToDo, no purge | none | partial: no retention answer for the new store; same as requests (kept). Accepted debt under Q13 = B |

## 8 · What to delete

- The `frappe._dict(...)` re-wrap in `my_requests` (nit).
- Nothing else I can name. `bulk_row()` looked like a candidate. It stays, because a keyword argument on the whitelisted `raise_for_report` would let a client choose the rules. `_bulk_dates` repeats checks that `_range_rules` makes, but `bulk_days` needs it for the read, so it stays.

## 9 · What was done well

- **Option B for the query was built with care.** The engineer found by testing that a ToDo **with** a reference writes the words into the request's timeline, and dropped the reference. That is exactly the kind of leak AC-118 exists for.
- **The batch line is cut where it is read, not stored twice.** One regex in two employee-facing readers. HR keeps the original. No new field.
- **The override fix gives the same outcomes as stock and halves the reads**, and it is pinned on three doors (manager, employee, HR Desk) for one day and for two days.
- **Separate caps** (`BULK_MAX_ROWS` 20 against `MAX_ROWS` 50) with a test that they differ. 086 was left untouched.
- **The D-2 condition is one expression, decided from the session, never the client.** It has break-tested controls for HR, System Manager, "Other" and half day.

## 10 · Confidence

- **Proven (read):** every hunk of the 7 code files; stock `validate_no_attendance_to_create` and `get_attendance_warnings`; `held_team` 086 helpers; `access.employee_in_scope`; prototype v8 screens 3-5 text; the DOM and Python tests named above.
- **Proven (ran):** the page-weight figures.
- **Inferred:** M1, which rests on InnoDB REPEATABLE READ being in force (Frappe 16.22 read, sites not checked); m1, which rests on ToDo create permission for portal managers (not checked).
- **Not checked:** any test run (all counts are `03` / `04`'s: 38 + 21 for 096, neighbours green after site clean-up); concurrency; how often M2 happens on DTC or aahr (needs an HR-user and User Permission read); a phone browser; Hindi; live nginx timeouts.
- **Subtract pass on this review:** I removed three items I could not turn into a failure scenario: realtime publish volume, the `bulk_days` GET having no rate limit, and `security.log` being empty (ALV-391, out of scope). I merged the prototype-drift items into one row (m5).

---

## Re-review after the review fix round (4 Dec 2026)

**Final verdict: SHIP.** That means ready to show Surbhi for her push decision. It is not permission to push. Both Majors are fixed in the code. Every Minor and P4 I raised is fixed, except two that were left on purpose (m6 and the page weight). The fixes broke nothing I could find. Two items stay open for Surbhi: the page weight (now over budget raw) and "One of N" being readable over REST (security F4, left for her on instruction).

**Where I looked:** the same worktree, `git diff 0d6f5ad3..c390216c` (commits `b0dcf3e9` code and tests, `c390216c` notes). I read the diff myself and did not rely on the builder's table. **I ran no tests.** The builder's numbers (096 44 OK, 096_qa 21 OK, 086 33, 087 134, DOM 37/0, integrity OK) are theirs, not mine.

| My finding | Status | Evidence (label) |
|---|---|---|
| M1 lock before any read | **fixed** | `held_team.py:467`: `frappe.db.get_value("Employee", employee, "name", for_update=True)` is now the first database statement in `_file_bulk_row`. Before it there is only `_bulk_dates` and a length check, neither of which reads the database. `send_bulk` commits just before each row. **Proven by reading.** The new `TestTwoSendsAtOnce` uses two real connections, and the second thread must still be waiting after 5 s. That is the right shape of test, one that could have failed; the builder says it failed first. **Not run by me** |
| M1: is dropping the day-row lock safe with 086? | **safe, inferred** | The old lock was on the first Absent day, which the single-person form and 086 never took either, so no protection was lost. A 096 range cannot hold a Held day (`_range_rules` reads Attendance status Held, and an 086 filing does not change that status), so a 086 send and a 096 send do not file over the same day unless the day's status changes at that moment. Lock order: the only other Employee-row locks in the app (`field_checkin.py:474`, `leaver_report.py:143`, `grooming.py:1585`) also take Employee first, and nothing in the `raise_for_report` insert path takes a second row lock (grep for `for_update`). So I see no new deadlock order. **Inferred** |
| M2 nobody in HR | **fixed** | `ask_hr` now gets the recipients before writing anything. With none, it throws "Nobody in HR can receive this message here. Please tell HR in person. Your day stays as it is." and writes no ToDo. `bkAskSend` shows the server's words, not "Sent". Test patches `_hr_in_scope` to `[]` and checks 0 ToDos and that the link stays. **Proven by reading.** The sentence needs Surbhi's read |
| m1 forged "asked" | **fixed** | `_query_todos` counts a ToDo only when its `owner` is the request employee's own `user_id`. Frappe forces `owner` to the session user on insert (`frappe/model/document.py:783-787`, Frappe 16.22), so a manager cannot fake it through REST. HR's flag reads the same, consistent rule. **Proven** for 16.22; 16.35 not checked |
| m2 Work From Home words | **fixed** | `bkReasonHelp` reads `help` and `becomes` from `reasons()` (`attendance_correction.py:491`, both keys exist). **Proven** |
| m3 dates | **fixed** | `bkNice` gives "17 Nov 2026" from `isoParts`/`MON3` (`portal.js:235-240`). A missing `decided_on` gives "" (`isoParts(null)` returns null). DOM check updated. **Proven** |
| m4 privacy lines | **fixed** | both v8 strings restored word for word (`s_each_h`, `s_share_h`). **Proven** |
| m5 v8 drift | **fixed** | Back link, "Go to the first one", "HR decides once, for all N days" on both forms, the month-page Absent/weekly-off counts and the "is a weekly off" line (AC-4), the heading, the "tell HR now" line, and Back on the question box. All present. **Proven** |
| m6 override re-implements stock | **left as is, noted** | Unchanged. Recorded in `03`. Still P3 for Surbhi's awareness |
| m7 lost answer, page 2 | **fixed** | `bkLost` now loops over every page until an empty page or `total` is reached. The loop always ends. **Proven** |
| P4 double press, `frappe._dict` | **fixed** | `bk.asking[name]` guard plus a disabled button. The wrapper is removed, and `status_cards` reads `.owner`/`.name` from `get_list` rows (which are `frappe._dict`). **Proven** |

**New things in this round:**

- **D-2 now applies only through `raise_for_report`** (`ac.portal_filing()` sets a flag around `doc.insert()`). This was security F1, not one of my findings. It narrows D-2 and does not widen it. A manager posting straight to the document keeps the Confirm, and there is a test for it. The flag is per request and reset in `finally`. **Proven.**
- **`send_bulk` logs a refusal for a manager who has left** (security F5). It names nobody. **Proven.**
- **Page weight, P3 (was P4).** +30,903 raw / +7,643 gzipped (my `gzip -9`, `2e7169c3` to `c390216c`; the coordinator's 7,653 is the same figure at a different gzip level). Raw is about 6 KB over the ~25 KB line. Gzipped is just under 8 KB. **Proven.** Surbhi to accept in writing, or trim.
- **The weekly-off counts come from the month page's own rows** (the `weekly_off` key, `attendance_correction.py:838`). AC-4 asks that this line agree with what approval writes, and approval uses stock `is_holiday`. Whether the two agree where a shift's holiday list gives the weekly off (DTC Ambala) is **not checked**. P3. The builder's comment says the same.
- **The two-thread test commits to the site.** I did not check that `_wipe` removes the request the threads commit. **Not checked.** CI builds a fresh site.

**Still open for Surbhi (not mine to close):** "One of N" can be read by the employee over REST (security F4; needs a field at a higher permission level). The page weight. The new "Nobody in HR" sentence.
