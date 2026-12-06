---
slice: 099-approvals-page
artifact: 05-review
author: hrms-technofunctional-reviewer
date: 2026-12-06
tier: 1 for review (who may decide; leave, expense and shift decisions that move pay; a permission narrowing)
read_from: worktree /Users/mac/hr-app/.claude/worktrees/099-approvals-page, branch slice/099-approvals-page, HEAD 052acbe1, on origin/dev b8c47e9e (fetched again during this review; nothing newer)
labels: Proven = I read the code or ran the command and saw the result. Inferred = drawn from what I read. Not checked = I did not or could not look.
---

# 099 · Approvals page: senior architect review

## 1 · Verdict

**BLOCK (one fix away from SHIP WITH FIXES).** On the new page, a punch-fix row no longer shows the facts HR needs to decide it: which time is being added, that the employee typed it, who filed it, and whether the employee has confirmed it. The old card showed all of these, the spec (AC-9) says "the same facts the card shows today", and the agreed prototype draws the punch times. Approving adds a punch that is never deleted, and it changes pay. Everything else is sound or small.

`SHIP` would only ever mean "ready to show Surbhi for deploy approval". The decision to ship is hers.

**What I could and could not run.**
- **Proven (ran):** the whole DOM suite, `node scripts/run_dom_tests.js`: "44 run, 0 not run, 0 failed". `portal_approvals_099_test.js` on its own: "116 passed, 0 failed". The static checks `check_tag_balance`, `check_design_system`, `check_api_paths --max 0`, `check_portal_handlers`, `check_undefined_js` and `check_app_integrity`: all "OK", exit 0.
- **Not checked (not re-run by me):** every Python figure. That covers 26, 22, 14 and 9 tests in the four new files, the 57, 327 and 19 statement counts, and about 500 ms. I did not start a bench. Docker already had 22 containers running from other sessions, and the memory note on the 7.75 GB VM says a full run can kill other sessions' containers. I counted the test functions (26, 22, 14, 9: they match the claims) and read the key tests. The numbers themselves are the engineer's and the tester's, not mine.
- **Incoming work:** the newest dev commit, `b8c47e9e` (ALV-592), came in after the re-test. It touches only `payslip_sharing.py` (proven: `git show --stat`). It does not overlap 099. The slice has no merge commits (proven).

## 2 · Blockers

### B-1 (P1) · Punch-fix rows on Approvals drop the facts the decision rests on
- **Where:** `public/js/ess/portal.js:8170-8178` (`apRowHtml`, the `r.punch_fix && c.now` branch).
- **What happens.** HR opens Approvals. Arjun's punch-fix request asks to add 18:05 as OUT. A manager typed it in for him, and Arjun has not confirmed it yet. The row reads "Arjun Rao · Punch fix · Tuesday 1 December 2026 / Now: Held · 0h 00m · If approved: Present · 8h 23m". HR presses Approve.
- **Why it is wrong.**
  - Nothing on the row says which time is being added, or that it was typed and not scanned.
  - Nothing says the manager filed it, so the row reads as Arjun's own claim (the V4 P-15 rule in `acPfCard`).
  - Nothing says "Needs Arjun's confirmation before pay is locked · Not yet".
  - Nothing shows the machine scans, the punch being set aside, the "Replaces the … that X sent" line, or "This person has left".
  - The old card (`acPfCard`, `portal.js:7612-7668`, still in the file) drew all of these. So did the agreed prototype, which shows "Now: In 09:42 · Out missing · Held / If approved: In 09:42 · Out 18:05 · 8h 23m · Present" (`prototype-v3.html:158`, `:208`).
  - **Proven by reading:** the branch never reads `c.asks`, `c.filed`, `c.now.punches`, `c.replaces` or `c.sets_aside_machine` (grep over the `ap` block: no hits). The tester's screen comparison lists the same difference (item 4).
- **Rules it breaks.** AC-9 is only partly met. The brief says "moved as they are (including the punch-fix card)". Surbhi's rule P9(4) is "exactly the facts needed to decide, nothing missing". The prototype-parity rule (memory, 21 Oct) says any change needs her yes, and she did not agree to this one. **Priority rung 3** (what the business asked for) with a **rung-2 edge**: counsel's conditions for HR-recorded punches turn on the reason and on the Confirm state.
- **Smallest fix.** In the punch-fix branch, use the times the server already sends:
  - line 2: "Asks to add 18:05 as OUT (typed, not scanned)", plus "Filed by {name} ({role})" when `c.filed` is set;
  - line 3: "Now: In 09:42 · Out missing · Held" / "If approved: In 09:42 · Out 18:05 · 8h 23m · Present", following the prototype;
  - one quiet line for "Needs {first}'s confirmation before pay is locked · Not yet" when it applies.

  Reuse the expressions `acPfCard` already builds (`asks`, `machine`, `becomes`, `f.state`). This needs no server change. Add one DOM check that fails if the asked time is missing from the row. Then delete `acPfCard` (see section 6).

## 3 · Majors

### M-1 (P2) · "See all" cost sits at the edge of the budget, and no number exists for DTC's size or for an HR login
- **Where:** `inbox_api.py:395-439` (`_add_balance_after`), and the test at `tests/test_approvals_099.py:190-209`.
- **What happens.** "See all" on Leave computes up to 50 balances. The engineer measured 327 statements and about 500 ms on a small seeded site (not re-run by me). The whole-call budget is 500 ms (`nfr-budget.md` §2).
- **Why it matters.**
  - The test prints the figure but asserts nothing about statements or time, so a slower version still passes. **Proven by reading:** the only checks are `len(rows) == 50` and `get_nav_counts <= 25`.
  - The 57-statement figure for the first open was measured as a line manager whose leaves all belong to one employee. No HR login was measured. **Proven:** the fixture uses `self.w.boss`.
  - Surbhi chose seeded data only (OPS-31), so no DTC-sized number will exist before release.
- **Fix.** Accept it in writing (07 §5 already asks for a decision), or page "See all" ten at a time (OPS-32(1)). Never a cache. The flatness property is asserted correctly: 40 waiting costs no more than 5 waiting plus 2.

### M-2 (P2, release check) · SEC-6 can empty a real HR queue
- **Where:** `attendance_correction.py:1393-1400`.
- **What happens.** Take an HR Manager login with no Company User Permission and no Active Employee record, for example a shared "hr@" account. Before 099 that login saw the whole queue. After 099 it sees no fixes, and the badge says nothing is waiting.
- **Proven by reading:** `permitted_companies` falls back to the login's own Active Employee company (`access.py:256-260`), so only logins with neither are affected. This is the decided behaviour (AC-52).
- **Risk.** If a real tenant's only HR login is like this, fixes go unseen and pay stays held. Whether such logins exist on any tenant: **not checked**.
- **Fix.** Before the release, run a read-only count per tenant of HR-role users with no Company permission and no Active Employee. The tester raised this as D10.

## 4 · Minors

| # | P | Where | Failure scenario | Smallest fix |
|---|---|---|---|---|
| m-1 | P3 | `portal.js:8134` `apUnseen`, `:8271` | With 130 fixes waiting: the badge reads 131 and the header reads 101 (**a floor; brief's WOW says badge = rows you can press**). HR approves one row: `AP.review.length` drops to 99, so `apUnseen()` returns 0 and **the badge falls from 131 to 100 after one approval**. The fix-round claim "badge stays exact" holds only until the first decision (proven by reading; no test decides a row in the 100+ case). | Remember "the first read was cut at 100" as a flag set at load time. Take one off `AP.att` on each attendance removal. Use `apTotal() + apUnseen()` for the header too, so header and badge always agree. About three lines |
| m-2 | P3 | `hr_api.py:2653-2656` (`decide_expense`) | A signed-in stranger POSTs a made-up expense claim name. The reply carries Frappe's "Expense Claim X not found" as well as the refusal, while a real name gets only the refusal. So claim names can be walked to see which exist. Fix round 1 closed this for leave and shift (`clear_messages`), but not for expense. AC-108 says "one case per kind", and the tester says expense was matched by reading only. **Inferred** from the identical shift case the tester proved over HTTP (D1). | `frappe.clear_messages()` before the `refuse` call, as at `:1117` and in `decide_shift_request`. Add expense to the byte-for-byte HTTP walk |
| m-3 | P3 | `hr_api.py:1128-1141` | Any HR User, in any company, who guesses a leave id they are not entitled to is told "Leave Without Pay for {full name} is decided by HR…" or "No leave approver is set for {full name}". So HR of company A can learn names, and the LWP fact, for company B. This is narrower than before 099, which also gave the approver's email, so it did not get worse. But "every HR" is wider than "HR who look after this person". | Show the two HR sentences only when `employee_in_scope(doc.employee)`. Everyone else gets the single sentence. Or Surbhi accepts it in writing |
| m-4 | P3 | `inbox_api.py:430-435` | A named approver whom Frappe refuses (`validate_leave_access`, `leave_application.py:1596-1605`) gets one Error Log row **per row per page open**, for a refusal that is expected. That makes the 7-day Error Log watch (OPS-24) noisy. Frappe's "Not permitted" also stays in `message_log`, so it travels in `_server_messages` on a successful reply. The page ignores it (`gpFetch` resolves on success), so nothing shows (proven by reading `portal.js:19415-19417`). | Catch `frappe.PermissionError` separately: no Error Log row, and `frappe.clear_messages()`. Keep `log_error` for real failures |
| m-5 | P3 | `portal_punchfix_release2_test.js` (D7) | The ALV-509 check "the card starts with the day" became "the row carries the day". On a laptop the row now leads with the person (as the prototype draws it); on a phone the day starts line 2 (Chrome-measured by the tester). **My reading:** Surbhi agreed prototype v3, and it puts the person first, so the change is **inferred** to be within what she approved. But nobody showed her that it reverses ALV-509. | One yes or no from Surbhi. Ranked P3 meanwhile (provisional) |
| m-6 | P3 | untested ACs | **AC-18** (not-yours cap 5): built (`apGroupHtml` uses `AP_CAP` for `ny`), no test. **AC-39** (feature off, so group absent): server `available=false` gives rows `[]` and the group is not drawn. **Inferred** from reading; this is the area of ALV-577. **AC-32** (View bill): reuses the existing `data-evopen` handler, low risk. **AC-35** (two taps): blocked twice, by the client `AP.sending` and the server's row lock (`hr_api.py:2654`), low risk. **AC-44** (skeleton in 300 ms): drawn synchronously before the calls (`apLoad` calls `apPaint` first), low risk. | Add DOM checks for AC-18 and AC-39 (cheap). AC-32, 35 and 44: write them down and accept them |

## 5 · Nits

- `tests/test_approvals_099.py:232-240`: the hollow test (D5) is still there. It patches `inbox_api._with_decide_flag` with `create=True`, but `_with_decide_flag` is imported inside a function (`inbox_api.py:890`), so `call_count` is always 0. **Proven by reading.** The tester's replacement in the personas file guards the rule. Delete this one.
- `inbox_api.py:974` `count_fn` repeats `_count_rows` with one extra filter. `_count_rows("Shift Request")(dict(filters, from_date=[">=", today()]))` says the same thing in one line.
- `portal.js:8210`: the "changes their shift from today" line compares against the browser's date (`localToday()`). The server decides; this is wording only. A `starts_today` flag beside `past_start` would keep the browser from ever comparing dates, if Surbhi wants that.
- D8 (420 px is already the phone layout) and D9 (desktop "Send decline" 28 px, "Cancel" 20 px). Carried, P4.
- On a lost answer (`mayHaveGone`) the row's buttons stay disabled, while AC-46 says they come back. The existing product pattern ("look before you send again") is safer for a decision. Fix the AC wording, not the code.

## 6 · What to delete

1. **`window.acPfCard`, `window.acPfDecide`, `window.acPfNote`, `pfNoteBox`, `acPfCards`** (`portal.js:7564-7668`). No production path calls them any more: the only caller was removed with the old queue (proven: grep). Three existing DOM test files (`portal_punchfix_release2_test.js`, `portal_punchfix_simplify_test.js`, `portal_punchfix_release2_qa_test.js`) still exercise them. **Those tests now prove behaviour no user can reach.** Fix B-1 by moving the facts onto the row, then delete the card and point those checks at the row.
2. The hollow D5 test (section 5).
3. Nothing else. I looked for over-building on purpose:
   - No new DocType, field, patch, setting, cache, timer or dependency (proven: the diff touches no `*.json` and no `patches.txt`).
   - `already_decided_sentence` has four real callers.
   - `may_review` and `rows_per_part` are each the smallest switch that makes a decided requirement possible.
   - The doubled day span (`ap-dl1` and `ap-dl2`) is how the phone layout moves the day without script.
   - No `frappe.db.sql` and no new `ignore_permissions` (proven: grep over the server diff; the one hit is a docstring).

## 7 · Acceptance criteria

Source: my reading of the code, plus the tester's traceability (C/P/N), plus the DOM run I did myself. Where I differ from the tester, I say so.

| ACs | Result | Evidence |
|---|---|---|
| AC-1 to AC-7 (item, gate, badge, employee refused, order) | met | `apGate` (`portal.js` ap block); `frame.html` item after `att-record`; `test_nav_consolidation_060` edit; DOM checks pass (ran) |
| AC-8 (HR cards still draw; `ac-review-wrap` kept) | met | `policies.html` keeps the element; DOM test |
| **AC-9** (same facts as the card) | **partial** | ordinary fixes: met; **punch fixes: not met (B-1)** |
| AC-10 to AC-15 (decide, decline box, raiser, wait, `seen` token, whole team) | met | `AP_DECIDE.att` sends `seen`; reason box; server rules unchanged; DOM wire checks (ran) |
| AC-16, AC-17 | met | `to_review` only if `AP.may`; quiet group from `can_decide === false`, server sentence |
| AC-18 | met, **no test** | m-6 |
| AC-19 to AC-30 (leave row, balance, fail-soft, POST) | met | `_add_balance_after`; `action_leave` POST (ALV-594); HTTP tests (tester) |
| AC-31, 33, 34 | met | inline expense row and wire |
| AC-32, AC-35 | met by existing code, **no test** | m-6 |
| AC-36, 38, 40 | met | B3 fixed; See all reads the heading id (DOM checks pass, ran) |
| AC-39 | inferred met, **no test** | m-6 |
| AC-41 to AC-43, 45, 46 | met (AC-46: wording gap, Nit) | `apHeader`, empty and fail states, `apGone` |
| AC-44 | met by structure, **no test** | m-6 |
| AC-47 to AC-51 | met | pointer line; `HM_SCREEN.attendance_fix = "approvals"`; no storage or title |
| AC-52 to AC-54 | met | SEC-6 line plus the personas tests (the tester's break-checks); release check M-2 |
| AC-55 to AC-61 | met | personas and HTTP tests; diff grep for SQL and `ignore_permissions` (ran) |
| AC-62 to AC-65 | met (D8, D9 carried) | Chrome measurement by the tester; `bnav` item is a `div` like its neighbours (AC-65 asks for a button: Nit) |
| AC-66 | met | two calls on open, no timer (diff grep, ran) |
| AC-67, AC-68, AC-69, AC-71 | release steps, **not done** | M-1; 07 §5 |
| AC-70 | met | no JSON or patch in the diff (proven) |
| AC-72 to AC-82 (shift decide) | met | `decide_shift_request` read in full; HTTP and server tests (tester) |
| AC-83 to AC-89 | met | shift row, `past_start`, `HM_KIND` entry, skip removed |
| AC-90 to AC-92 | met | `emp.company`; company written before submit |
| AC-93 to AC-95 | met for leave | fix round 1; byte-for-byte HTTP walk (tester) |
| AC-96 to AC-98 | met | `_routeNeeded`/`routeGate`, adds no call; break-checked by the engineer |
| AC-99 to AC-101 | met | `balances=page`; Home's key set minus `balance_after` |
| AC-102, AC-103 | met | nine changed tests listed in 03 §5 and §10 |
| AC-104, AC-105 | met; badge counts rows, the CXO bell counts kinds (R2, accepted) | |
| AC-106, AC-107 | met | shift `rows_fn` puts pressable rows first; `capped = n > shown` |
| AC-108 | **partial** | leave and shift: met over HTTP; **expense: m-2** |
| AC-109 to AC-115 | met | `already_decided_sentence`; lock on leave; 087 and 076 edits |
| AC-116 | not built (correct; only if forced) | |

**The known open items, ruled:**
- **D7 (person first replaces ALV-509 day first):** needs Surbhi's yes. P3 meanwhile (m-5).
- **Header is a floor above 100:** a P3 trade-off, but the badge part is a defect (m-1).
- **Shift requests now count in the bell, Home chip and badge:** correct. Surbhi decided it (Q1, AC-89, AC-104), and only pressable rows count. Production has 0 Shift Requests on all 7 sites (07, OPS-33 read-only count), so no number moves there on day one.
- **The hollow test (D5) was replaced:** the replacement exists, but the hollow one is still in the file. Delete it.
- **AC-18, 32, 35, 39, 44 have no test:** see m-6. Add tests for 18 and 39; accept the other three.

## 8 · NFR verification

| Budget | Figure | Source | Result |
|---|---|---|---|
| Old callers ≤ 25 statements (`get_inbox()`, `get_nav_counts`) | 19 for nav counts; old callers at 25 or below | engineer's test (not re-run) | pass, not checked by me |
| Page open: flat, not growing with the queue | 57, same with 5 and 40 waiting | test asserts `forty <= five + 2` (read) | pass; measured for one manager persona only (M-1) |
| Whitelisted call ≤ 500 ms | See all: 327 statements, about 500 ms, small seeded site | printed, not asserted | **at the limit; needs written acceptance (M-1)** |
| Skeleton within 300 ms | drawn before the calls start | read `apLoad` | pass by structure |
| No timer, no cache, no polling | none in the diff | grep (ran) | pass |
| One whole-queue attendance read removed on open (strategy gate) | page mode skips the attendance count | `inbox_api.py` `get_inbox`; tester's replacement test | pass |
| Cold reload adds no call | reuses Home's or the bell's answer | `routeGate`; DOM test | pass |

**The seven dimensions: impact analysis's claim, then what the code shows**

| Dimension | 00 said | 03 said | What I found in the code |
|---|---|---|---|
| Performance | degrades, bounded, gated | neutral for old callers; page slightly dearer | Agree. "See all" is at the budget edge, with no DTC or HR number (M-1). The balance is never computed for Home or the bell (proven: `balances=page`) |
| Security | improves, one new write | improves | Agree. The new write has POST only, a row lock, approver plus Active Employee, raiser and owner refused, past dates refused, and no `ignore_permissions`. Residuals: m-2 (expense names can be walked), m-3 (HR sentences across companies) |
| Reliability | neutral | improves | Mostly agree. The balance fails soft. "Already decided" drops the row. A lost answer is handled. But m-4 makes the Error Log noisy |
| Scalability | neutral | neutral | Agree, except above 100 fixes, where the badge goes wrong after one decision (m-1) |
| Maintainability | degrades slightly | neutral | **Degrades slightly**, as 00 said: dead `acPfCard` code is kept alive by three test files (section 6), and leave and expense can now be decided in two places (D4, accepted) |
| Data integrity | improves | improves | Agree. Row lock added on leave; shift company taken from the Employee; nothing cached |
| Compliance / privacy | neutral, 3 small authorised changes | improves | **Partly degraded, not by a leak but by missing decision facts (B-1).** HR approves a typed punch without seeing that it was typed, who filed it, or whether it was confirmed |

## 9 · Compliance verification (spec §10)

| Obligation | Mechanism in the diff | Test | Status |
|---|---|---|---|
| Server scope on every list and decide | existing scopes; SEC-6 narrowing; shift approver check | personas, HTTP, shift tests (tester) | discharged |
| A trace of refusals | `refuse` → `log_refusal` on the new shift and leave paths | the shift test reads the real `security.log` (tester) | **partial**: leave and expense rely on old tests; production log files are 0 bytes (ALV-391), not checked |
| Data minimisation: one number, no description, no file name | `ROW_KEYS`; `balance_after` only on page calls | key-set tests; the reason is never in a reply | discharged |
| No state change on a GET | `methods=["POST"]` on `action_leave` and `decide_shift_request` | real-HTTP GET tests (tester) | discharged |
| Output encoding | `esc()` everywhere in the `ap` block; shift decline reason escaped | DOM hostile-text checks (ran); stored-escape test | discharged |
| The decider named only to the entitled person | entitlement check before state, on all four kinds | byte-for-byte walk for leave and shift | **partial: expense (m-2)** |
| No automated decision | a person presses every button | wire checks | discharged |
| Nothing new stored; retention unchanged | memory only; no storage or title | DOM checks | discharged |
| Counsel's conditions on HR-recorded punches (reason and Confirm visible to the approver) | **was on the old card; missing on the new row** | none | **not discharged (B-1)** |

## 10 · What was done well

- **The balance is switched on only by the page's own argument.** Home and Notifications cost exactly what they did, and a key-set test pins it (F2). This is the right way to add a cost to a shared call.
- **One "already decided" helper, with the entitlement check first.** It names the decider only when the stamp is reliably the named approver, and otherwise says "Already approved." with no name. That is honest about what the data can prove.
- **The cold-reload fix waits for an answer that is already on its way** instead of adding a call, and the engineer made its test fail before trusting it (by slowing the stub).
- **The test step was strong:** real HTTP with a real CSRF token, byte-for-byte comparison of refusals, persona logins without mocks, and every new test break-checked. It found three real blockers and one hollow test.
- **The subtract discipline held.** No new DocType, field, cache or timer. `acDecide` and its `window.prompt` were removed.

## 11 · Confidence

- **Proven by me:** the server diff, read in full (`hr_api.py`, `inbox_api.py`, `attendance_correction.py`), plus the whole `ap` block, templates and CSS. DOM suite 44 of 44 and the 099 file 116 of 116 (ran). Six static checks pass (ran). Test function counts match the claims. No incoming overlap.
- **Not checked:** every Python test result and every statement count and timing (not re-run; no bench started, for the reason in section 1). The real browser screens: I compared the tester's screenshots with the prototype, not a live page. Whether any tenant has an HR login affected by M-2. Whether `security.log` receives lines on dev or production (ALV-391).
- **Inferred:** m-2 (from the identical shift case the tester proved over HTTP). AC-39. D7 being covered by her prototype approval.

## Questions

| Kind | Question | My reading | Ranked meanwhile |
|---|---|---|---|
| Must know | B-1: do the punch-fix rows need the asked time, the filer and the Confirm state (as the old card and the prototype showed), or is the short row acceptable? | Needed. Her P9 rule says "nothing missing", and the prototype draws the times | P1, BLOCK |
| Should know | D7: does "person first" (prototype v3) replace ALV-509's "day first"? | Yes, by her design approval, but never asked directly | P3 |
| Should know | M-1: accept "See all" at about 500 ms, with no DTC-sized number, in writing? | Yes, with the "page it by 10" fallback named | P2 |
| Should know | m-3: may any HR user learn an employee's name from a guessed leave id, or only HR who look after that person? | Only HR in scope | P3 |

## Subtract pass on this review

Removed from my draft:
- A worry about Error Log rows being lost on GET requests (the page POSTs; proven, `gpSend`).
- A worry about module-locked companies breaking the page (`_may_review` and `to_review` use the same `has_permission`, so they agree).
- A finding about the final-slip toast lost from the old `acDecide`. The held-day row still shows the final-slip line before the tap (`acHeldHrLines`), and a punch fix on a final slip is decline-only.
- A long per-AC prose walk, now the table above.

---

# Round 2 · re-review after review fix round 1 (7 Dec 2026)

**Read from:** worktree `/Users/mac/hr-app/.claude/worktrees/099-approvals-page`, branch `slice/099-approvals-page`, HEAD `58e6f5e9`. Fix diff read in full: `git diff 618f7ac9..HEAD` (12 files: `portal.js`, `hr_api.py`, `inbox_api.py`, `attendance_correction.py`, four Python test files' worth of changes in three files, four JS test files, notes). No merge commits; nothing incoming from others in this range (proven: `git log 618f7ac9..HEAD` is the engineer's three commits).

## R2-1 · Verdict

**SHIP WITH FIXES.** The blocker is fixed in substance: the punch-fix row now shows the time being added, that it was typed, who filed it, the confirm state, the machine times, what it replaces and why it cannot be approved. One fact the old card showed and AC-9 names is still missing: the employee's own reason on a punch fix they sent themselves. That is a one-line fix and a P2, not a blocker, because the prototype Surbhi agreed draws no note on that row either. The decision to ship is hers.

**What I ran:** `node scripts/run_dom_tests.js`: "44 run, 0 not run, 0 failed". On their own: `portal_approvals_099_test.js` 130 passed, 0 failed (116 in round 1); `portal_punchfix_release2_test.js` 60/0; `portal_punchfix_simplify_test.js` 61/0; `portal_punchfix_release2_qa_test.js` 9/0.

**What I did not run:** any Python test. ~20 Docker containers from other sessions were up and the VM is 7.75 GB; I did not build a stack. Every Python figure below is the engineer's, **not checked** by me.

## R2-2 · Round 1 findings, one by one

| R1 item | Status | Evidence |
|---|---|---|
| **B-1** punch-fix row facts | **Fixed, one gap left (see R2-3 F-1)** | Proven by reading `apPunchFacts` (`portal.js:8037-8071`): reads `c.asks`, `c.filed` (name, role, reason, `needs_confirm`, `state`, `confirmed_on`), `c.now.punches` with set-aside struck, `c.after` pairs, `c.replaces`, `c.sets_aside_machine`, `c.own_day`, `c.blocked` including "has left". Own day now hides Approve and Decline (`:8097`), as the old card did. The approve toast says which time was added and what the day is now (`apToast`, `:8234-8246`). New DOM block checks each fact by name, plus the unfiled-request case |
| M-1 See all cost | Not a code fix; still needs her written acceptance | Engineer's new figure is worse than round 1: 329 statements, **about 740 ms** (03 §11, not re-run). That is over the 500 ms budget, not "at the edge". Still no assertion in the test |
| M-2 SEC-6 can empty an HR queue | Release check, unchanged | Not checked (no tenant count run) |
| m-1 badge over 100 | **Fixed** | `AP.hidden` frozen at load (`:7997`), header uses `apTotal() + apUnseen()` (`:8180`), group foot uses `review.length + hidden`. DOM test now approves one row and expects 131 → 130 for badge and header (proven by reading; passes in my run) |
| m-2 expense not-found tell | **Fixed** | `clear_messages()` before `refuse` (`hr_api.py:2659`); byte-for-byte HTTP test added (`test_approvals_http_099.py`, read; not run by me) |
| m-3 HR sentences across companies | **Fixed** | `hr = ... and employee_in_scope(doc.employee)` (`hr_api.py:1129`); `employee_in_scope` fails closed (`access.py:334-344`, read). HTTP test has a control (in-scope HR still hears "No leave approver is set"), so it can fail both ways |
| m-4 balance refusal in Error Log | **Fixed** | `except frappe.PermissionError` with `clear_messages()` before the catch-all (`inbox_api.py:433`). Test asserts zero Error Log rows on `PermissionError` and still runs the `ValueError` path |
| m-5 D7 person first | Left for Surbhi, as instructed | Not re-opened |
| m-6 AC-18, AC-39 untested | **Fixed** | AC-18 DOM block (5 drawn, "See all 7", then 7). AC-39 Python test uses a statement recorder with an unlocked control, so it can fail (read) |
| Nit: hollow test `test_approvals_099.py:232` | **Deleted** | Proven: diff removes it |
| Section 6: dead `acPfCard` and helpers | **Deleted** | Proven: `grep` for `acPfCard`, `acPfDecide`, `acPfNote`, `pfNoteBox`, `acPfCards`, `acSayRefused` over `*.js`, `*.html`, `*.py` finds no caller left |
| Attendance not-found tell (security item) | **Fixed for strangers, see F-3** | `attendance_correction.py:2146-2154` |

## R2-3 · New and remaining findings, worst first

### F-1 (P2, Major) · The employee's own reason is not on their punch-fix row
- **Where:** `portal.js:8084-8088`. The `r.punch_fix && c.now` branch replaces the `else if (r.explanation)` branch, and `apPunchFacts` prints a reason only from `c.filed.reason`.
- **Scenario:** Arjun sends a punch fix himself: "Add 18:05 OUT", note "Reader at the back door was off". `punch_fix.py:803` stores the note in `explanation`; `to_review` sends it. HR's row shows the time, Now and If approved, but **not** "Reader at the back door was off". The old card showed it as "Reason" (`acPfCard`, `quote = r.explanation`, deleted in `83aa1eed`).
- **Why it is wrong:** AC-9 lists "explanation" among the facts every row shows. The employee's words are the only reason HR has for an unfiled request, and `punch_fix.py:646` treats them as the employee's own evidence (counsel, 27 Nov). Rung 3 with a rung-2 edge.
- **Why not a blocker:** prototype-v3's punch-fix row (`prototype-v3.html:158`, `:208`) draws no note either, so Surbhi's approved screen has the same gap. The spec and the prototype disagree; the old card sided with the spec.
- **Fix (one line):** in `apPunchFacts`, `if (!f && r.explanation) line(esc(r.explanation));`, plus one DOM check that the note text appears. No test caught this: the moved tests carry `explanation: "Forgot"` and `"Machine was dead"` in their fixtures but never assert them.

### F-2 (P3) · "Typed by the employee" is said when someone else typed it
- **Where:** `portal.js:8048`.
- **Scenario:** a manager files a fix for Arjun. The row reads "Meera Joshi (Manager) asked to add 18:05 as OUT." and then "Asks to add 18:05 as OUT · typed by the employee, not scanned". Two lines, one contradiction: the manager typed it.
- **Note:** inherited word for word from the old card, so not a regression; the new DOM test asserts both sentences together. Fix: say "typed, not scanned" when `c.filed` is set.

### F-3 (P3) · The attendance decide door can still tell real names from made-up ones, for a reviewer narrowed by User Permissions
- **Where:** `attendance_correction.py:2184-2188` vs the new branch at `:2146-2154`.
- **Scenario:** a reviewer whose Frappe User Permissions stop them submitting a real request gets "You cannot decide that request. Ask HR…"; a made-up name gets "That employee is outside the companies and branches you look after." Different sentences, so names can be walked, but only by a logged-in reviewer, on a tenant that uses User Permissions (DTC does).
- **Smaller than before** (round 1: Frappe's own "not found"). Inferred from reading; no test covers this path. Fix: use one sentence for both, or accept in writing.

### F-4 (P3) · Two old-card facts quietly dropped: the shift times and the "never deleted" legend
- The old card showed "Shift 09:00 to 18:00" and "Approving adds 18:05 as OUT, marked 'added by HR'. It is never deleted." Neither is on the row (proven: not in `apPunchFacts`). The prototype shows neither, so this is within her approved design. Write it down; no fix needed unless she wants them.

### F-5 (P4) · Two moved assertions are a little looser
- `portal_punchfix_simplify_test.js`: "Now Half Day · 3h 01m" and "If approved Present · 9h 31m · paid" became `/Half Day · 3h 01m/` and `/Present · 9h 31m · paid/`, no longer tied to their label. Still meaningful (each figure appears once on the row). "Machine scans … Say no … !Decline" became "Now: 10:00, 13:01" plus both buttons present: the Say no → Decline change is the prototype's, as noted in 03 §11.
- Every other moved assertion is kept or tighter: the ALV-509 check is now exact first-line text; the approve toast is now reached by a real click on the row instead of calling a function no user could reach. **No assertion lost its point.**

### Carried, unchanged
- **M-1 (P2):** See all at about 740 ms (engineer's figure) is over the 500 ms budget. Needs her written acceptance or "page it by 10".
- **M-2 (P2, release check):** count HR logins with no company and no Active Employee per tenant before release.
- D7 (person first), See all design, Company User Permissions: hers, not re-opened.

## R2-4 · The two loose ends

1. **"Ran 134 tests OK".** `test_punch_fix_087.py` has exactly 134 `def test` functions; `test_attendance_correction.py` has 167 (proven by `grep -c`). So the summary is **inferred** to be `test_punch_fix_087`, and `test_attendance_correction` is **not checked**: nobody has seen it finish. Risk, inferred low: the only Python change in that module is the new `DoesNotExistError` branch in `decide`, and no test expects `DoesNotExistError` from `decide` (proven: grep). It must still run once (CI is the right place, not the shared VM).
2. **`test_leave_063_rules` error in parallel, 43/43 alone.** **Not checked** by me. The fix round's only change near it is the `employee_in_scope` condition in `action_leave`; a scope fault would fail every time, not once, and no test in that file asserts the HR sentences (proven: grep for "decided by HR" and "No leave approver" finds only `test_leave_permissions.py` and the 099 HTTP test). So the one-off error is **inferred** to be the shared-site clash, not this diff. Treat it as unexplained until CI runs it green.

## R2-5 · What to delete

Nothing new. The fix round deleted what round 1 asked (six dead functions, the hollow test). `apPunchFacts` adds no server call, no setting, no state.

## R2-6 · What was done well

- **Each punch-fix fact has its own named DOM check**, so dropping one fails by name, and the unfiled case is tested separately. That is the shape that would have caught B-1 the first time.
- **The moved tests now press the real button on the row**, so the toast and the `seen` token are proven through the path a user takes, not by calling a function directly.
- **Fail-closed scope on the HR sentences, with a control case** that proves in-scope HR still gets the helpful sentence.

## R2-7 · Confidence

- **Proven (read or ran):** the whole fix diff; the round 1 items above; no remaining caller of the deleted functions; DOM suite 44/44 and the four touched DOM files pass (ran, figures above). I did not break-check the new DOM checks myself; the engineer says each was break-checked.
- **Inferred:** origin of the 134-test summary; `test_leave_063_rules` flake unrelated; F-3.
- **Not checked:** every Python test result and every timing (engineer's figures); `test_attendance_correction` completing; any tenant data for M-2; the real browser screen of the new row.

## Subtract pass (round 2)
Removed from my draft: a worry that `AP.hidden` drifts when the bell refreshes the count mid-session (it only drifts until the next page load, and never below the true number; not worth a line); a worry that `clear_messages()` in `_add_balance_after` wipes other messages from the same request (`get_inbox` is read-only and puts none there before it; inferred harmless).
