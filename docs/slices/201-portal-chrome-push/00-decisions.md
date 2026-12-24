# Slice 201 — Chrome push: her decisions

## Brief gate, 22 Dec 2026

Her words: **"build this as recommended"**

She was shown the brief in short, the flowchart page, and 12 numbered decisions with a
recommendation for each. This approves the brief and all 12 recommendations. It is not
approval of the design, the strategy, any key creation, any push to dev or any tenant
change.

| # | Decision | Her answer (as recommended) |
|---|---|---|
| 1 | Which events push | HR announcements only. Not approvals, held days, loans or grooming marks |
| 2 | Opt-in | Each person turns it on for their own phone; a per-company switch; both off by default |
| 3 | Sign-out | Removes that person's push from that browser. A person who never signs out keeps getting the generic line: accepted |
| 4 | Route | Direct web push with our own key pair. Not Frappe's relay, not Firebase |
| 5 | Key pair | One per environment (dev, production). Created only on her word |
| 6 | Quiet hours | Nothing is sent 9 pm to 7 am. The notice stays in the bell |
| 7 | HR view | A count of people who turned it on, hidden for groups under 5. Never who read what |
| 8 | Locked-screen text | One fixed line. No names, pay, reasons or notice title |
| 9 | Stop-all switch | Yes, settable without a deploy, built first |
| 10 | Dead-channel watch | A log line per send (no text) and a "last successful send" line for HR. The person who watches it is NOT yet named by her |
| 11 | Pilot | dev.alvoraa.co with test people, then one company of her choice (not yet chosen) |
| 12 | Counsel | Ask about consent wording, and deleting the push address when someone leaves, before any real company switches on |

Out of scope, confirmed by the brief: push inside the Android app.

## Design gate, 22 Dec 2026

Round 1, her words on prototype-v1: **"it is taking almost 60 percent of the phone screen
it should not expand more htan 10% of the screen"** → prototype-v2: the ask is one strip,
62 px (8.4% of a 360x740 phone), measured in desktop Chrome at phone size.

Round 2, her words on prototype-v2: **"the text is difficult to understand what it means
"get a buzz.." simplify it the rest is fine"**

Recorded from "the rest is fine" (each was shown with a recommendation):

| # | Design question | Her answer (as recommended) |
|---|---|---|
| 1 | Where "Not now" is remembered | In the browser, per person |
| 2 | A notice sent after 9 pm | Not pushed later. No 7 am catch-up |
| 3 | Tell HR at night that phones will not get it | Yes |
| 4 | A second person signs in on a browser that still holds the first person's push | The first person's is removed silently |
| 5 | Who at Alvora watches for a dead channel | NOT answered: a name is still needed before the pilot |
| 6 | Inside the Alvora phone app | No card, nothing said |
| 7 | The words | NOT agreed: "buzz" is hard to understand. To be reworded in plain words (prototype-v3), then shown to her |
| 8 | The explanation sheet before Chrome's box (3 taps) | Kept |

The layout of prototype-v2 is agreed. Only the words change.

Round 3, her words on prototype-v3 (22 Dec 2026): **"yes, agreed, move on to security
requirements and the spec"**

- Question 7 (the words) is now **agreed**: the words of prototype-v3, table W-1 to W-46 in
  `01b-ux-design.md`. No "buzz"; the phone "shows a notification".
- The design gate is passed with prototype-v3. Any later change to a word or to the layout
  needs her yes.
- Still not answered by her: who at Alvora watches for a dead channel (question 5); which
  company pilots after dev; the counsel questions.
- This is approval to write the security, privacy and DevOps requirements and the spec.
  It is not approval to build, to create a key pair, or to push.

## Scope change after the spec, 22 Dec 2026

After the spec report she asked: **"I am assuming that all the notifications which are set
in the system will go through push notifications as well. clarify me"**. Told: no, brief
decision 1 was HR announcements only. Her answer: **"I want that everything that goes to be
the bell goes to the phone, How can we achieve that."**

- **Brief decision 1 is replaced.** New rule: everything that goes to the bell also goes to
  the phone. The other 11 brief decisions and the design-gate answers stand until she says
  otherwise.
- What this reopens: the brief (which events, in what order), the agreed words that say
  "HR notices" (W-1, W-2, W-9, W-28, W-30, W-43 and others; any new word needs her yes), the
  lock-screen line, `01c`, `07` §3 and `02-functional-spec.md` (written for announcements only).
- Read on `origin/dev` at e6b5af8e, 22 Dec: the bell's number is two things added in the
  browser (`portal.js`, "the bell's two halves"): unread notices (`notices.notices_feed`,
  stored Notification Log rows of 8 kinds, `NOTICE_DOCTYPES` in `notices.py`) plus work owed
  (`inbox_api.get_inbox`, counted live, no stored row).
- Not yet decided by her: whether the work-owed half is in this slice or the next; the
  lock-screen line for the wider set.

### Brief v2 gate, 22-23 Dec 2026

Shown: `01-product-brief-v2.md`, flowchart v2, seven decisions with a recommendation each
(recommended: notices half in this slice, work-waiting half in the next). Her answer,
23 Dec 2026: **"Both in this cycle"**.

| # | Brief v2 decision | Her answer |
|---|---|---|
| 1 | Order | **Both halves in this slice**: the 8 kinds of saved notice AND work waiting for you. Not the recommended order; her choice |
| 2 | Which bell (portal only recommended) | NOT answered |
| 3 | Sensitive kinds stay in (recommended) | NOT answered |
| 4 | Held day: first day only (recommended) | NOT answered |
| 5 | Daily limit per person (5 proposed, a guess) | NOT answered |
| 6 | Lock-screen line | NOT answered. With both halves in, "You have a new notice" is no longer true for waiting work, so the PM's option L1 falls away; L2 (two fixed lines) or L3 (one general line) remain |
| 7 | Read-only count of bell rows on one production company | NOT answered. **Not run.** |

How the work-waiting half is detected (a hook at each place work is created, or a check
every few minutes) is a build choice for the strategy gate in `/slice-build`, not decided here.

### Her answers on the open points, 23 Dec 2026

Her words: **"1. Both  2. Stay in means? I have to be a pushed notification and bell both.
3. Every morning until fixed.  4. No time limit  5. Run"**

| # | Point | Her answer |
|---|---|---|
| 1 | Which bell | **Both**: the portal bell and the office (Desk) bell |
| 2 | Loans, grooming, waive-offs | **Stay in**: pushed to the phone and in the bell |
| 3 | Held day | **Every morning until it is fixed** (not the recommended first day only) |
| 4 | Daily limit of 5 | "No time limit". **My reading (not confirmed): no daily limit.** It could also mean no quiet hours; asked her to confirm. Until she answers, quiet hours 9 pm-7 am stand (brief decision 6) |
| 5 | Read-only count on one production company | **Run.** Done on dtc.alvoraa.co, below |
| - | Lock-screen line; the version 4 words | NOT answered |

### What the count on DTC showed (read-only, 23 Dec 2026, container `compose-backend-1`)

Site time zone: Asia/Kolkata. Notification Log, last 30 days: 6,762 rows, 371 people.

| Kind (document type) | Rows | People | Days it fired | Hour | In the portal bell? |
|---|---|---|---|---|---|
| Employee: "... document expired: ..." | 6,475 | 300 (10 office logins got 5,782; 290 portal-only logins got 693) | 9 | 3 am | No (Desk only) |
| Attendance: "... day(s) not paid yet ..." (held day) | 183 | 179 | 5 | 7 am | Yes |
| Alvoraa Data Review Item: "... may have stopped sending punches" | 69 | 7 office logins | 9 | daytime | No |
| Report: "... report is ready." | 27 | 4 office logins | 5 | | No |
| Leave Application: "... will be away on ..." | 8 | 8 office logins | 1 | | No |

- Per person per day (993 person-days with at least one row): median 1, 90th percentile 1,
  99th percentile 277, most 308. 59 person-days were above 5; the five heaviest people are
  all office logins with about 746 rows each in 30 days.
- No HR notice, grooming, loan, waive-off or check-in rows on DTC in these 30 days.
- Not checked: any other company; which job writes the "document expired" rows; whether a
  portal-only login can see a Desk-only row anywhere (inferred: no, it is not in
  `NOTICE_DOCTYPES`).

### Scope v2 settled, 23 Dec 2026

Asked three questions with the DTC count in front of her. Her words: **"yes to all three,
keep quiet hours, no daily limit"**

| # | Question | Her answer |
|---|---|---|
| 1 | "No time limit" means no daily limit, quiet hours kept | **Yes.** No daily limit per person. Quiet hours 9 pm-7 am stay, no catch-up |
| 2 | An office (Desk) bell message pushes only to a person who can open the office screens; portal-only people get pushes for what their portal bell shows | **Yes** |
| 3 | The version 4 words, with one lock-screen line "You have something new" | **Agreed.** Design gate passed with prototype-v4 (option L3; the daily-limit line W-50 and the two-line option W-47 to W-49 are NOT adopted) |

**Scope of slice 201 as it now stands**
- Pushed: every kind in the portal bell's notices half (8 kinds), work waiting for you, and,
  for people who can open the office screens, what lands in their office (Desk) bell.
- Loans, grooming and waive-offs stay in. Held day: a push every morning until fixed.
- One fixed lock-screen line for everything: "You have something new". Never the kind.
- A tap opens the Notifications page.
- Unchanged: opt-in per person per browser; per-company switch off by default; own key pair
  per environment, created only on her word; stop-all switch; sign-out rules; HR count hidden
  under 5; counsel before any real company; push inside the Android app out of scope.
- Superseded: brief decision 1 (announcements only); the v3 words where v4 changed them;
  the "5 or more people" fix for "last good send" must be re-judged for the wider scope.
- This is approval to redo the requirements and the spec. Not to build, create a key or push.

### Spec v2 decisions, 23 Dec 2026

Shown: the spec v2 report with six decisions (a to f) and a recommendation on each. Her
words: **"yes, accept all as recommended, start slice-build 201"**

| # | Decision | Her answer (as recommended) |
|---|---|---|
| a | Delay | A push 5 to 8 minutes after the event is accepted, "Send now" notices included |
| b | Bound per person | At most one push per person per check. Not a daily limit. The optional 10-minute gap (security D-6) was not recommended and is NOT adopted |
| c | Own open requests (`my_requests`) | Do not push |
| d | "Last good send" on the HR card (W-37 to W-39) | Shown to Alvora's System Manager only, not to HR. The HR card needs a small redraw, and she has not seen that redraw yet |
| e | Stored work figure | One count per kind of work (my recommendation, shown to her as mine and not security's; security preferred one total). Security must re-check its requirement against this at review |
| f | Office user taps a push about an office-bell message | Accepted for the dev pilot. To be decided after it is seen on a phone |

- This starts `/slice-build 201-portal-chrome-push`. It is not approval of a strategy (that
  gate comes next), not approval to create a key pair, and not approval to push.
- Still open: the two smaller gaps (8:52-8:59 pm rows; "your bell" for office users), the
  watcher's name, pilot company, key contact address, counsel Q-C1 to Q-C4, residual risks.

## Strategy gate (`/slice-build` step 2), 23 Dec 2026

Shown: the approach in plain steps (artifact "Slice 201 - how the push is sent"), what
changes, the trade-off, what degrades, the four faults DevOps found in the plan, and six
decisions with a recommendation each. Her words: **"yes, approved as recommended, start the
build locally"**

| # | Decision | Her answer (as recommended) |
|---|---|---|
| 1 | Sign the push with software already installed (own code, about 40 lines), no new package | Yes |
| 2 | The HR card loses the three "last good send" lines (W-37 to W-39); nothing else on it changes. Those lines are for System Manager only | Yes |
| 3 | A CXO gets a push when any kind of waiting work grows, even if the bell number does not move | Yes |
| 4 | The two existing error-record writes in `inbox_api.py` while counting as the person | Accepted; that code is not changed. Security re-checks at review |
| 5 | Push lifetime: at most 2 hours, never past 9 pm | Yes |
| 6 | A throwaway key pair for the engineer's own LOCAL test bench only | Yes, on DevOps's conditions (OPS-72): kept on a named volume and never under the worktree; never printed or pasted; never in any dev or production config; the stack's volumes removed at the end and the worktree searched for the key text |

The four faults DevOps found are to be fixed in the build: the Company fields on fresh
sites too (`after_install` as well as `after_migrate`); "last good send" not readable by HR;
save progress per chunk so a stopped check cannot push twice; test the subscriber flag
before any log line.

**This approves building on the local bench only.** It does not approve a commit to dev, a
push, a dev or production key pair, or any server or tenant change.

## Test round 1 (23 Dec 2026) - verdict FAIL

Source: `04-test-report.md` (test engineer's report; not re-run by me). Branch
`slice/201-chrome-push`, 12 commits above origin/dev `99cfc7eb`, not pushed.

- Sent back to the engineer (fix round 1 of at most 2): D-2 (error record can hold push
  address, login, signed header, notice subjects), D-1 (night work pushed at 07:05),
  D-4 and D-5 (two CI checks red), D-13 (one dropped-host row halts the run), D-6
  (OPS-69 not built), D-9 (night hint uses browser clock), D-12, D-10 (shrink or document).
- NOT sent back, waiting for her decision: D-3 - AC-152 says Frappe assignment / share /
  mention rows reach an office login's phone; the build does not push them when the row
  sits on one of the eight notice doctypes.
- Spec to align, no code change: D-11 - AC-115 says 30 minutes look-back, section 8 and
  the build say 10.
- Test engineer's to close after the fix: D-8 (per-kind tests use hand-made rows).
- No approval of any kind was given in this round. Nothing pushed.

## D-3 decided (23 Dec 2026) - her answer: "B"

Asked: A = leave the build and change AC-152; B = push every row the office bell shows.
She chose **B**. For a login that can open office screens, every Notification Log row
the Desk bell shows counts for a push - including assignment, share and mention rows on
the eight notice doctypes. AC-152 stays as written. All other rules stay: quiet hours,
one push per person per check, the fixed lock-screen line, Website Users still follow
the portal page filter only. Sent to the engineer as part of fix round 1.

## Test round 2 (23 Dec 2026) - verdict PASS WITH KNOWN DEFECTS

Source: `04-test-report.md` round 2 (test engineer's report; not re-run by me).
Round-1 defects D-1..D-13 reported fixed and break-tested. Open: D-14 (P2, no per-person
catch: one person's bad data stops the run for everyone after them), D-15 (P3, a typo in
`web_push_hosts` deletes subscriptions - her call), D-16 (P3, OPS-69 looks only per chunk
of 200), D-17 (P3, a 20-minute daytime stop silently drops the work rise - her call),
D-18 (P4), D-11 (spec line). Full portal suite NOT finished. No real push seen.
Step 5 reviews started on this state. No approval of any kind was given. Nothing pushed.

## Review round 1 (23 Dec 2026)

Agents' reports; not re-run by me.
- Architect review (`05-review.md`): **BLOCK**. B1: on a shared phone the earlier person's
  push is cleared only when the Notifications page opens, not when the portal opens
  (AC-80, SEC-12). Smallest set to lift the block: B1, M1 (look-back 10 -> 30 minutes),
  M2 (per-person catch = D-14, plus rotate the start), m1 (save before break).
- Security review (`06-security-review.md`): **SHIP WITH FIXES, dev pilot only**.
  21 met, 6 partly, 1 not met (PRIV-3, because of her decision e). Same shared-phone
  finding; work counts on the row (new risk R10 unless moved to Redis); six minor fixes.
- DevOps section 5: still running when this was written.
- Waiting for her: D-17 rule; work counts on the row or in Redis; keep or drop
  "last good send"; the extra sentences; W-39.
- Correction to what I told her: I said the 30-minute line in the spec would be corrected
  to 10. The reviewer says 10 loses the morning held-day push when the check runs late,
  and 30 is the safe number. Not settled yet.

## Review round 2 (23 Dec 2026) - block lifted

Agents' reports; not re-run by me. Branch rebased by me onto origin/dev `9c4ceb5b`
(slice 197 came in; no shared files, no conflict), HEAD `dfce3121`, not pushed.
- Architect re-review: **SHIP WITH FIXES, dev only, every company switch off**. B1 closed.
  New: N1 (P3, the 240 s stop is checked only every 50 sends, so slow sends still starve
  the tail), N2-N5 small. Says "last good send" must be settled BEFORE dev, because the
  first dev migrate writes its permission row on every dev tenant.
- Security re-check: **fit for the dev pilot on two conditions** - her answer on work
  counts (row vs Redis), and developer_mode checked on the dev site (n2: with it on,
  a refused request stores the push address in the Error Log). 23 met, 4 partly, 1 waiting.
- Test round 3: running when this was written.
- Still waiting for her: gap rule, work counts, "last good send", look-back 10 vs 30,
  two refusal sentences, the failed turn-off sentence, W-39, misspelt-host delete.

## "Last good send" dropped (23 Dec 2026) - her answer: "ok go ahead"

Asked: "Do you want it dropped before the dev push?" after a plain explanation.
She said go ahead. So: remove the "last good send" Company field, the add_permission
row on Company (permlevel 1, System Manager), the per-check write, and the System
Manager-only lines on the HR card (W-37..W-39 area) that show it. A dead channel is
spotted from web_push.log. This is NOT approval to push to dev.

## Step 6 state (23 Dec 2026) - reported to her, waiting

Branch `slice/201-chrome-push` HEAD `7d775cd3` on origin/dev `9c4ceb5b`, NOT pushed.
Agents' verdicts (not re-run by me): tests round 3 PASS WITH KNOWN DEFECTS; architect
final check SHIP WITH FIXES, dev only (F1 login kept in the endpoint-failure record,
F2 SKIP_STOP=3 can make 1 run in 4 reach nobody when 4+ people have bad data, F3-F6
small); security re-check fit for a dev pilot on two conditions; DevOps READY WITH FIXES;
PM ready for a dev pilot with conditions, not for any real company.
Built differently from her decision and not yet approved by her: "Not now" is stored on
the server per login (was: in the browser) - changed to keep the older no-browser-storage
test green.
Open for her: Not now (server vs browser); work counts (row vs Redis); gap rule; look-back
10 vs 30; two refusal sentences; failed turn-off sentence; misspelt-host / wrong-key delete;
F1 and F2 fixes; named watcher; developer_mode read on dev; CI parts not run.
No approval to push was given.

## Seven decisions (23 Dec 2026) - her answer: "yes, accept all seven as recommended, run the last fix round"

1. "Not now" is kept on the server per login - accepted.
2. Work counts leave the phone's record and live in short-lived memory (Redis), never in
   the database or backups.
3. Fix F1 (no login in the endpoint-failure record) and F2 (a skip counts toward the stop
   only when a push already left).
4. Look-back is 30 minutes.
5. Work is dropped only across the night, not after a daytime stop.
6. A misspelt hosts list or a wrong key: refuse and delete nothing.
7. The two refusal sentences are accepted, plus "Could not turn off. Nothing changed."
   for a failed turn-off.

My reading where 2 and 5 meet (mine, to tell her): she was offered "20 minutes" for the
memory. A 20-minute life would drop work after any daytime stop over 20 minutes, which
decision 5 forbids. So the counts live until that day's quiet hours start, and are gone
overnight. Still never in the database or a backup.
This approves a LOCAL fix round only. No push.

## Work counts live until 9 pm each day (23 Dec 2026) - her answer: "yes, until 9 pm each day works"

Confirms my reading where decisions 2 and 5 meet: the per-person work figures are kept in
Redis until that day's quiet hours start (21:00 site time), then gone. Daytime stops never
drop a rise; overnight work is not caught up at 07:00. Not approval to push.

## Test round 4 and the state at step 6 (24 Dec 2026)

- Tester round 4 verdict: PASS WITH KNOWN DEFECTS. No P0, no P1. Report: `04-test-report.md` (rounds 1-3 kept in `04-test-report-rounds-1-3.md`).
- Reviewer round 4 check: SHIP WITH FIXES, dev only (`05-review.md`).
- Branch `slice/201-chrome-push`, HEAD `d39b55be` (tester's two test commits on top of `712796ce`). Not pushed.
- New defects, none fixed yet, all waiting for her decision:
  - D-25 (P2), same as reviewer R4-1: after a key change, a row with an unchanged phone address stays under the old key; strip says "On", nothing arrives. Tester suggests one line in `subscribe`; reviewer says that line is in the wrong place and recommends a runbook line instead. The two disagree. Not decided.
  - D-26 (P3), same as R4-4: one Error Log row per bad person per check (about 170 a day for one bad person).
  - D-28 (P4), same as R4-2: the employee's own "Turn off" shows "off" when the server call failed. Needs her yes for a new sentence on the employee screen.
- Not run on this branch: CI Python part 1 to the end (stopped at module 14 of 115, 132 passed, 0 failed), parts 2-6, payroll part, alvoraa_goals step, Semgrep, gitleaks, ruff. No real push on a real phone.
- origin/dev moved again after the tests (see git log at the time of the push); the branch must be rebased and the incoming diff read before any push.
- No push to dev, no key creation, no tenant change has been approved.

## Her answers on the last three points (24 Dec 2026)

She said "Yes, yes" to: "Do you approve items 1 and 2 as recommended, and do you want me to fix item 3 now or after the pilot?"

1. Key change (D-25 / R4-1): **runbook line, no code.** Written at the end of `07-devops-inputs.md`.
2. Employee's own Turn off (D-28 / R4-2): **built.** The commit is titled "the employee's own Turn off says ..." on the slice branch (its id changes with each rebase). "Could not turn off. Nothing changed." and the strip stays "On" only when both steps failed. Break-test run: with the rule disabled, the two new checks fail.
3. Error records (D-26 / R4-4): she did not pick "now" or "after". My reading (mine, not her words): after the pilot, as I had recommended. Logged as a ticket.

F5 closed: a corrections table now sits at the top of `02-functional-spec-v2.md`, and a correction note at the top of `01b-ux-design.md`.

After the change: full screen-test run, 81 files run, 0 failed (run by me, 24 Dec). Branch rebased onto origin/dev `d283f62a`; what came in was documents only (slices 194 and 197). ALV-786 logged for the error-records point. Not pushed.

## Pushed to dev, and the dev key pair (24 Dec 2026)

- Her words: "push to dev"; then "yes, push the fixes when CI finishes"; "yes" to "Shall I create the dev key pair now?"; contact address given by her: allabouthr.support@gmail.com.
- Dev is at `e1848b43`. First CI run was red on two checks (Key guard: a made-up public key in the screen test; Python part 6: a test that counted its own log line twice). Both fixed. Second run: every check green. Deploy to dev: success.
- Dev key pair created inside `devstack-backend-1`, in `sites/common_site_config.json` (shared by every dev tenant). The private half was never printed. Backup of the file from before: `sites/common_site_config.json.before-push`. Hosts list: `["fcm.googleapis.com"]`.
- Read back on site `dev.alvoraa.co`: sending ready = true, key id `1b9be86c`, stop-all off, 0 companies switched on, 0 sign-up rows.
- Not done: no company switched on, no egress check from the dev worker, no real phone.
