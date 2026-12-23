# Slice 201 (ALV-764) - Chrome push: security and privacy review (step 5)

Reviewer: `hrms-security-privacy-engineer`. Risk tier 1. Date: 23 Dec 2026.

> **I wrote the requirements I am checking here (`01c` revision 2).** Lesson 6 applies: I can judge whether the code
> does what `01c` says, but I am a poor judge of whether `01c` asked for the right things. Please have the
> techno-functional reviewer read `01c` §7 against this review, mainly SEC-12, SEC-14 and PRIV-3.

## Verdict: SHIP WITH FIXES (to the dev pilot only)

**No Blocker. Nothing sends words, names or the kind to a phone, and I found no path that pushes one person's row
to another person.** Two Major items need a fix or your written acceptance before the dev pilot. Six Minor items
can be fixed in the same round. A real company still cannot switch on until counsel answers Q-C1 to Q-C4. Nobody
is yet named for the dead-channel watch (R6).

What I read: worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, HEAD
**38c9fcc6**, diff against **99cfc7eb** (25 files). Frappe source: container `alv201-bench` (Frappe 16.3x as
installed there), read-only grep and sed. The stack was already running when I started. I did not start it, and
another session stopped it while I was working. **I ran no test and no probe on the bench.** I ran one probe in
plain local Python 3 (how `urlparse` reads ports and `@`). I committed nothing. I touched no dev or production
system. No key was made, printed or pasted.

Labels: **proven (code)** = I read the line. **proven (run)** = I ran it. **tester** = the test engineer ran it
(`04-test-report.md` round 2). I did not re-run it. **inferred** = follows from what I read. **not checked**.

---

## 1. Findings

No P0 (stop the line). No P1.

### Major

**M1 - The shared-phone clean-up runs only when the Notifications page opens, not on the first portal page load
(SEC-12 partial). P2: fix before the pilot or accept in writing.**
- Where: `portal.js:9979-9983`. `nfOpen()` is the only caller of `wpOpen()`. `wpOpen` is what asks `state` with
  the browser's address, and `state` deletes another person's row (`web_push.py:247-253`). Spec AC-80 and SEC-12
  say "when Ravi loads the portal".
- Scenario: Anita turns push on, on a shared DTC phone. Her session expires, so she never signs out (accepted,
  AC-82). Ravi signs in on that phone and uses Home and Attendance all day, but never opens Notifications. For
  the whole day, Anita's events make the phone show "Alvora - You have something new". Ravi, or anyone holding
  the phone, sees that line. If Ravi taps it, the Notifications page opens as Ravi. He sees only his own items,
  and the clean-up runs then.
- What leaks: no words, no name (proven (code): the worker shows fixed text). Only "someone on this phone got
  something, at this time". It is the same exposure as the accepted AC-82, but it lasts longer than the spec
  allows.
- Smallest fix: call the same `state` check with the endpoint once per session at portal start (not only on the
  Notifications page). If the answer is "not mine", unsubscribe in the browser. Draw nothing. One call, after
  the first paint. Or accept it in writing as part of R12.

**M2 - Work counts are stored per part, in the database, for longer than the check needs (PRIV-3 not met as
written; you chose this in decision (e)). P2: accept in writing, or take the smaller option.**
- What the row holds (proven (code), `web_push.py:435`, `616`; `inbox_api.py:74-90`): `work_counts` is JSON with
  **11 keys** for every subscribed person: `leave_approvals, expense_approvals, goal_updates, attendance_fixes,
  shift_requests, waiver_requests, policies, documents, loan_reminders, checkin_replies, joiners`. Every key is
  present even when 0, because `Part.count()` returns 0 for a part the person does not have. It also holds
  `last_pushed` (one time), `user`, `endpoint` (a bearer address) and `key_id`.
- What it says about a person: their **role** (a count in `loan_reminders` means HR Manager with loans;
  `waiver_requests` means they hold the waive-off approver role; `leave_approvals` means they approve leave), how
  much work is waiting for them by kind, how many **documents they still owe**, and how many **policies they have
  not acknowledged**. It never says whose request or which document (proven (code)).
- Who can read it:

  | Door | Result | Label |
  |---|---|---|
  | Desk list, form, report view, export, REST `/api/resource`, `frappe.client.get_list`, link search | Refused for every role (no permission rows). HR Manager and System Manager were tested | proven (code: `alvoraa_push_subscription.json` `"permissions": []`); tester (test 375) |
  | Global search | Not indexed (no field is marked for it) | proven (code) |
  | `Version` | None (`track_changes: 0`; the check writes with `db.set_value`) | proven (code); test 375 |
  | `Deleted Document` | None (every delete is `frappe.db.delete`, `web_push.py:225-228`) | proven (code); tests 362, qa 585 |
  | Administrator | Can open, list and export it in Desk (Frappe lets Administrator do anything) | inferred (Frappe rule) |
  | A tenant's System Manager | System Console read-only SQL. Can also add themselves a permission row in Role Permission Manager | inferred (C10 in `01c`); the self-grant is not checked |
  | Database backups | Yes. Every backup holds the rows as they were that night | inferred |
- Why it is more than needed: the gap rule throws the stored figures away after 15 minutes with no check
  (`web_push.py:452`, `533`, `614`), and always after the night. Even so, they are kept in the database all
  night and copied into every nightly backup.
- Options: (a) accept, as new residual risk R10 (named, dated); or (b) the smaller version: keep the per-part
  figures in Redis for 20 minutes under the person's login, not in the table. Nothing changes for the phone: the
  gap rule already starts again after 15 minutes. The `work_counts` column goes. My recommendation is (b). It is
  your call. You chose (e) on the engineer's advice, and security was asked to re-check it.

### Minor

**m1 - A server error in `state`, `subscribe` or `unsubscribe` writes the push address into the Error Log
(SEC-14 partial). P3.**
- Proven (code, Frappe): any error with status 500 or more in a web request runs `log_error_snapshot`
  (`frappe/app.py:449`). That stores the traceback **with local variables** and the form data
  (`utils/__init__.py:315-347`, `error.py:140-160`). Frappe hides only names that contain password, secret,
  token, key or pwd (`logger.py:121-128`). `endpoint` is not on that list. So `endpoint` (the address) and the
  login are stored.
- How it can happen: two `subscribe` calls for the same address at once (duplicate key on `db_insert`,
  `web_push.py:286`). Or a lock-wait timeout while the check holds the person's rows (it updates by `user` and
  commits only per chunk, `web_push.py:540`, `661`). Or a bad port (m2). Not run by me.
- Who sees it: System Manager (the Error Log). Telemetry to Sentry only if `enable_telemetry` is on (not checked).
  The control-plane health record reads titles only, never the text (`health.py:68-90`, proven (code)).
- Smallest fix: in the three endpoints, catch anything that is not a Frappe validation or permission error, call
  `_withhold`, then refuse with the existing generic sentence.

**m2 - `address_ok` can raise instead of saying no. P3.**
- Proven (run, local Python): `urlparse("https://fcm.googleapis.com:99999/x").port` and `":abc"` raise
  `ValueError`. `":0"` gives port 0, which counts as "no port", so it passes. The code is at
  `web_push.py:113`.
- Effect: at subscribe, a 500 (which then triggers m1, but with the caller's own made-up string). In the check,
  a stored row like this (only possible through SQL or a script) stops the whole run for everyone at every check.
  That is the D-14 shape.
- Fix: wrap the port read in try/except and return False. Test `parts.port is not None` instead of its truth.

**m3 - D-15: a bad `web_push_hosts` value deletes subscriptions for good. P3. The availability side is your call;
the security side is sound.**
- Proven (code, `web_push.py:120-121`, `669-677`): an empty list stops the run and deletes nothing (tested). A
  value typed as a **string** instead of a list is read letter by letter, so nothing matches. A misspelt host
  does the same. Then every row with news at the next check is hard-deleted. People are not told. Their strip
  shows the ask again the next time they open Notifications.
- SSRF (our server being tricked into calling other servers): **the host check is strict**. It needs https and a
  name, not an IP (v4 or v6). It refuses a port, a user and a password, and anything over 1,000 characters. The
  host is compared lower-case, exact or as a `"." + host` suffix (proven (run): `https://evil.com\@fcm...` is
  caught as a user name). Redirects are off (`web_push.py:127-128`, test 180). Timeouts are 3 and 5 seconds.
  Private addresses: names are not resolved and checked, so safety rests on the allow-list holding only the push
  services' own domains (inferred). A broad entry such as `googleapis.com` or `com` would widen it. Write the
  list from the real pilot rows, as `03` says.
- Smallest fix: treat a `web_push_hosts` that is not a list as "not set up" (the same as empty). It is one line.
  A misspelt host inside a list stays your decision (D-15).

**m4 - The two accepted error writes in `inbox_api.py` now store the subscribed person's login, every 5 minutes
(SEC-14 / SEC-19; you accepted these writes in strategy decision 4). P3. Name it in R2.**
- Proven (code): `inbox_api.py:1240` and `1283` call `frappe.log_error(..., message=frappe.get_traceback())`.
  That is the traceback text without variables, but **with the error's own message**. They run inside `parts()`,
  so inside `count_as`, while the session is the person (`web_push.py:432-437`). Frappe stamps
  `metadata.user = frappe.session.user` (`error.py:158`) and the row's owner. So each row names the **subscribed
  person's login** next to "Loan reminders could not be read" or "New joiners could not be read". The error
  message may hold a borrower's or joiner's detail if the failing code puts one there (not checked; it depends
  on the error).
- Volume: OPS-69 looks only after each chunk of 200 (D-16). So one run can write up to 2 rows for each of 200
  people, and the next run writes them again.
- Nothing is committed while switched: the rows are committed after the switch back (`web_push.py:540`, `592`;
  tester's D-10 commit watcher). That is proven for commits, not for inserts.
- Fix if you want one: the D-16 fix (look every 10 people). Otherwise accept it under R2.

**m5 - Rows are kept for good when a login stops qualifying without a hook (PRIV-7 partial). P3.**
- Proven (code): rows are deleted on turn off, sign-out, next person, 404 or 410, off-list host, a disabled login
  saved through the User form, and the last Active Employee record saved as not Active (`web_push.py:727-744`,
  hooks 436 and 510). The check skips, but **never deletes**, a login that is disabled by `db.set_value`, has
  its `user_id` moved to another record, whose Employee was set to Left by a direct write or deleted, or whose
  rows were made under an old key (`web_push.py:191-199`, `571`). Those addresses stay until someone runs SQL.
  Key rotation clean-up is a hand procedure (`07` OPS-38), not code.
- Smallest fix: in `_chunk`, delete the rows of people in the chunk whose login is disabled or who have no Active
  Employee record. Keep the rows of people whose company switch is off (W-34 promises they come back).

**m6 - Two small leftovers. P4.**
- The "Not now" default (`alvoraa_web_push_quiet`, a `DefaultValue` row holding "1") is not removed for a leaver
  or a disabled login (`web_push.py:163`, `244`, `727-744`). It is trivial data, but it is never cleared.
- `web_push_contact` (the VAPID `sub`) is read as typed (`web_push.py:84`, `147`). Nothing stops a person's own
  email from being used. The contact address is still to be chosen (`00-decisions` "Still open"). Set it to a
  role mailbox.

### Worries (I cannot yet write "this actor, on this path, sees this data")
- **WR1.** Decision B makes a colleague able to buzz an office login's phone on purpose, by @mention, assign or
  share, about once per 5-minute check (`web_push.py:625-626`). It carries no words. This widens R7. It is
  bounded by "one push per check" and quiet hours.
- **WR2.** A login with a non-standard User Type counts as an office login (`!= "Website User"`, as Frappe Desk
  does). Whether such a user's Desk bell can list Notification Log is not checked. The row is still their own,
  so no other person is involved.
- **WR3.** A subscription row has a Link to User. Deleting a User (an erasure request) may be refused while a row
  exists, if the login was never disabled through the form first. Not checked.
- **WR4.** `frappe.set_user` does not clear `frappe.local.request_cache` (Frappe `__init__.py:382-395`). The
  request-cached functions I found on the counting path are site-wide, not per person: `grooming.is_on`,
  Frappe's `get_installed_apps` and `is_setup_complete` (proven (code), grep). Redis caches on the path are
  either keyed by login (roles, user permissions) or site-wide (`inbox_api._has_doctype`). So I found no cache
  that carries one person's answer to the next person. That is not proven for every function `parts()` reaches.

---

## 2. The eleven re-checks you promised her

| # | Question | Answer | Label |
|---|---|---|---|
| 1 | Decision (e): what the row reveals, who reads it | See M2. Role, workload per kind, documents owed, policies not acknowledged. No permission rows. Administrator, System Console SQL and backups can read it. No Deleted Document, no Version. **Not within PRIV-3 as written**: your decision overrides it, so it needs your written yes (R10) or option (b) | proven (code); Administrator and backup doors inferred |
| 2 | SEC-19 switching | Put back in a `finally` on every exception (`web_push.py:432-437`). A kill ends the process; uncommitted work is rolled back, and the switch lives only in that worker's memory. Never for Administrator or Guest (`427`, test 959). Commits happen only after the switch back (tester D-10). **Written while switched: the accepted Error Log inserts only (m4)**. No queueing and no log line while switched (proven (code)). Caches: WR4 | proven (code); kill: inferred |
| 3 | Decision B | Nothing new in content: the push has no body, and the worker shows fixed text (proven (code)). New: more timing signal (R7, R9), and WR1. Website User classed as office: only if `user_type` is not exactly "Website User", read fresh from the User table at every chunk (`191-192`, `576`). That matches Frappe's own Desk rule. Cross-person: rows are grouped by `for_user` and pushes go only to that login's own rows (`556-567`, `571`). **No path found** | proven (code) |
| 4 | D-2: no address, login, header, key or subject in logs | **The check: met.** Its catch stores only the error name (`489-497`, `506-510`). Log lines hold counts only (`500-502`, `546`, `638`, `697`). The job has no arguments (`477-478`). Frappe's job wrapper never sees an `Exception` (`run_check` catches it). RQ keeps only a traceback without variables, and only for a kill. Redis holds a 0/1 flag, a time and hashed rate-limit keys. **Not met in two places:** the endpoints on a server error (m1) and the accepted inbox paths (m4) | proven (code); RQ: inferred |
| 5 | D-4 "Not now" on the server | POST only (`231`). A signed-in session is needed (`166-169`). CSRF: Frappe checks it whenever the session holds a token (`auth.py:81-94`). Always the session's own login: nothing in the request names a login (`242-244`). Rate limit 120 an hour per login | proven (code); tester (Ravi cannot set Rahul's) |
| 6 | D-13 / D-15 and SSRF | See m3. The SSRF check is strict. A string or misspelt `web_push_hosts` hard-deletes rows. Fail-closed for privacy, bad for availability | proven (code, run) |
| 7 | The five endpoints | Guest: refused (`166`; tester). Wrong person: the login is always the session's. Another company's HR: `hr_card` lists only companies the caller may change; `hr_save` checks `permitted_companies` and the Company validate guard (`343-358`, `404-415`; tests 444-467). Leaver or disabled: `eligible` needs `enabled = 1` and an Active record (`183-199`). Rate limits: 120, 10, 10, 120 and 30 an hour per login. Address size: 1,000 at subscribe. `state` hashes any size (the Frappe request limit applies). Takeover: B can take or delete A's row only by holding A's address, which is a secret held in A's browser. Shared phone: M1 | proven (code) |
| 8 | VAPID | The private key is read only from site config (`84`). It is never returned: `state` returns only the public half, and only to an eligible person (`258`). Never in the worker or in a log (m1 does not apply: no function holding the key runs inside a web request except `signing_key`, and its likely errors are caught at `91`). Tests make keys in memory (`test_web_push_201.py:28-43`). JWT 12 hours (`39`). Key id = 8 characters of a hash of the public key, and only matching rows are sent (`95`, `571`, test 738). Gitleaks with a made-up key: **not checked by me** (the tester ran `check_tracked_keys.py`) | proven (code) |
| 9 | Service worker | One fixed title and line, one tag `alvora-new`, `renotify` not set, push data never read. A tap goes to the constant same-origin path `/hrms-employee#notifications`. **No open redirect.** A crafted push payload is ignored (field_app_pwa.py diff; tests 1112, 1125). A real phone: not seen | proven (code) |
| 10 | D-14, D-16, D-17 | D-14: one person's bad data halts pushes for everyone sorted after them. That is fail-closed, but it is a denial a user could cause, if their own rows can be made to throw (not checked). m2 is the same shape. D-16: Error Log volume, plus the logins in m4. D-17: no privacy angle (it drops pushes) | proven (code) / inferred |
| 11 | Retention | Hard delete on every coded path, with no Deleted Document copy. Gaps: m5, backups (Q-C2). Send log: counts only, in `web_push.log`. The tester read 59 real lines locally. On dev: not checked | proven (code); tester |

---

## 3. SEC and PRIV table

| Req | Result | Mechanism (file:line) | Proof |
|---|---|---|---|
| SEC-1 stop-all, missing key | **met** | `send` checks stop-all and the key at the last step (`web_push.py:138-142`). Re-checked every 50 sends (`513-521`, `579-582`). Config re-read from files (`47-48`) | tests 65-96, 642 |
| SEC-2 only your own bell | **met** | The only trigger is `enqueue_check` (hooks.py:961). The only sources are `Notification Log.for_user` and `count_as` (`556-567`) | grep: no endpoint queues anything |
| SEC-3 checked at send | **met** | `eligible` (`183-199`), `read = 0` (`562`), quiet hours (`517`, `607`), stop-all, office rule (`576`) | tests 1092, 853, 660 |
| SEC-4 fixed line, nothing by kind | **met** (code) | Body `b""` (`127`). Headers do not depend on the kind (`148-150`). Worker uses constants | tests 618, 1112. Real phone: not seen |
| SEC-5 tap target | **met** (code) | Constant path in `notificationclick` | Phone check on dev: pending |
| SEC-6 subscribe for yourself | **met** (m2 to fix) | `subscribe` (`263-292`) | tests 277-362, 395 |
| SEC-7 only push services | **met** | `address_ok` at send (`669`, `141`). No redirects (`127-128`). One retry (`702-710`) | tests 128, 180, 706, D-13 |
| SEC-8 off and "is it mine" | **met** | `unsubscribe` (`297-302`), `state` (`246-257`), `frappe.db.delete` | tests 336, 362 |
| SEC-9 table closed | **met** (Administrator remains, R2) | `"permissions": []`, `track_changes: 0` | test 375 |
| SEC-10 leaver, disabled | **met** (m5 for direct writes) | hooks 436, 510; `727-744`; `eligible` at send | tests 1056-1092 |
| SEC-11 both sign-out doors | **met** (code) | `frame.html` 218 and 244 call `wpSignOut`. The 2-second race always signs out (portal.js `wpSignOut`) | A real subscription at sign-out: not seen |
| SEC-12 next person cleans up | **partial** | Only when the Notifications page opens (M1) | test 336 (server half) |
| SEC-13 key on the server | **partial** | Code met (item 8). Open: gitleaks proof by me, contact address not chosen (m6), rotation delete is by hand (m5) | tests 86-96, 138; `check_tracked_keys.py` (tester) |
| SEC-14 no data in errors and logs | **partial** | The check: met. The endpoints on a 500: not met (m1). Inbox paths: login stored (m4, accepted) | test 1192 + four tester probes |
| SEC-15 one push per row, never in a request | **met** | Cron only. Job de-duplicated (`477-478`). State saved per person pushed (`591-592`) | tests 841, 1151, 747 |
| SEC-16 send log is written | **partial** | `_log` turns the level up to INFO (`51-56`) | Local: 59 lines (tester). Dev: at the pilot |
| SEC-17 one shared bell test | **met** | `notices.bell_rows` is used by both the page and the push (`630`) | parity test 822; 807, 815 |
| SEC-18 office rule read fresh | **met** | `user_type` read from the User table at every chunk (`191`, `576`) | tester D-3 tests |
| SEC-19 counted as the person | **partial** (accepted, decision 4) | `count_as` (`420-437`). Error Log inserts while switched (m4) | tests 942-978, qa 368-394, D-10 |
| SEC-20 no flood | **met** | One push per person per check (`578-590`). Tag; `renotify` off | tester: 308 rows give 1 push |
| PRIV-1 off by default, HR of that company | **met** | Field default 0 (`314`). `guard_company_settings` (`343-358`) | tests 426-467 |
| PRIV-2 only the person turns it on | **met** (Q-C1 open) | No endpoint takes a login. The ask shows only on Notifications | test 290; DOM tests |
| PRIV-3 store only what a send needs | **not met as written** (your decision e overrides it) | 11 per-part counts kept in the DB (M2) | test 389 pins the fields |
| PRIV-4 count only, hidden under 5 | **met** | `_people_count` (`365-373`) | tests 515, 494 |
| PRIV-5 last good send for Alvora only | **met** | permlevel 1 (`308`, `319-320`, `337-339`), `see_time` (`391-397`) | test 477 |
| PRIV-6 quiet hours, no catch-up | **met** | `daytime`, `ttl_for`, the row's own time, the gap rule (`457-466`, `533`, `607`) | tests 660, 677; tester gap tests (D-17 is fail-closed) |
| PRIV-7 deleted when no longer needed | **partial** | Hard delete on every coded path. Gaps in m5. Backups (Q-C2) | tests 362, 1056-1082, qa 585 |
| PRIV-8 "Not now" leaves no name in the browser | **met** (better than asked: kept on the server) | `state(quiet)` (`243-244`) | DOM AC-59, tester in a browser |

**Counts: 28 requirements. Met 21, partial 6 (SEC-12, 13, 14, 16, 19, PRIV-7), not met 1 (PRIV-3, overridden by your
decision e).**

---

## 4. Residual risk (none is accepted yet; each needs your name and a date)

| # | Risk | Change since `01c` | Needs |
|---|---|---|---|
| R2 | Administrator, System Console SQL and backups can read addresses | **Wider:** now also the per-part work counts (M2), Error Log rows naming subscribed logins (m4), and possibly addresses after a server error (m1, until fixed) | Your acceptance |
| R3 | HR can learn about one person by watching the count move | unchanged | Your acceptance |
| R4 | The lock screen shows the site address | unchanged | Your acceptance |
| R5 | A leaked key can show the fixed line under our name | unchanged; proven bounded by the worker | Your acceptance |
| R6 | A dead channel is noticed only if someone watches | Still **open**: no watcher named. "Last good send" is for System Manager only | A name before the pilot |
| R7 | Timing links events | **Wider by decision B:** Desk events too, and a colleague can cause a buzz (WR1) | Your acceptance |
| R8 | A held day pushes every morning | unchanged | Your acceptance |
| R9 | The push services see timing | unchanged in kind; more often under B | Part of Q-C3 |
| **R10 (new)** | Per-part work counts kept in the database and backups | new (M2) | Your acceptance, or option (b) |
| **R11 (new)** | A bad `web_push_hosts` value deletes subscriptions for good | new (m3, D-15) | Your acceptance after the one-line fix |
| **R12 (new)** | Shared phone: the previous person's line shows until Notifications is opened | new (M1) | Fix, or your acceptance |

Debt labels: M1 is **temporary debt** (the fix removes it). M2 is an **intentional trade-off** if you accept it.
m1, m2 and m5 are **temporary debt**. m3 is an **acceptable simplification** after its one-line fix. No item is
dangerous debt.

## 5. Counsel questions (I am not a lawyer)

Q-C1 to Q-C4 are still the right questions after decision B and the build. Two small additions, both blocking only
a real company's switch-on:
- **Q-C1:** add "including Desk rows that other people cause (mentions, assignments, shares)" (WR1).
- **Q-C2:** add "the address and the per-part work counts stay in database backups after deletion. How long is
  acceptable, and does the work-count record need its own notice?" (M2, m5).

## 6. What a DPDP-minded auditor would stop on

1. A record of each person's role and workload by kind, kept longer than its purpose needs, and in backups (M2).
2. Erasure with gaps: rows left for people who left through a direct write, and backups (m5, Q-C2).
3. Notice and lawful basis not yet confirmed by counsel (Q-C1). Push services as processors outside India not
   settled (Q-C3).
4. No named owner for the dead-channel watch (R6), and the compliance owner is still a TODO in
   `product-context.md`.
5. What must exist for the controls to be visible on dev: at least 5 opted-in people in one switched-on company
   (otherwise the HR count is always hidden), one office login, one held day, and the real host list. Otherwise
   "0 problems found" proves nothing.

## 7. What I could not check

- A real subscription, a real push, the lock screen, a tap, or sign-out on a phone. This needs the dev pilot, a
  dev key pair (your word) and a phone.
- Any test run by me. The stack was in use and then stopped by another session. Every test result here is the
  tester's.
- Gitleaks against a made-up key. Whether `enable_telemetry` is on anywhere. Error Log's own permission rows.
  Notification Log create rights on the installed Frappe (I read 16.22 elsewhere: All has read only).
- Whether any tenant gives a role other than System Manager level-1 read on Company. Standard ERPNext gives none
  (proven (code), `company.json`). Tenants: not checked.

## 8. Subtract pass

Removed from my draft: a finding on the Notification Log read limit (it is speed, not security, and the tester's
D-14 family covers it), a separate finding on `state` accepting an address of any size (the rate limit and
Frappe's request limit bound it), and a request for a DPIA (no new use; my `01c` §10 reasoning stands).

---

# Re-check (23 Dec 2026)

## Verdict: SHIP TO THE DEV PILOT, on two conditions

**Every finding from my first review that was sent for fixing is fixed in the code. I found no Blocker and no new
Major.** The two conditions before the dev pilot:
1. **Your written answer on M2 (R10):** work counts kept on the row, or moved to Redis.
2. **Check `developer_mode` on the dev site** before the pilot (new finding n2). If it is 1, Frappe stores the push
   address in the Error Log on any refusal from these endpoints.

A real company still cannot switch on until counsel answers Q-C1 to Q-C4. Nobody is named yet for the dead-channel
watch (R6).

**Correction to my first review, stated first.** In m1 I wrote that Frappe makes its error record only "with status
500 or more". That is wrong. Frappe also makes it for **every** error when `developer_mode` is on
(`frappe/app.py:448`: `if http_status_code >= 500 or frappe.conf.developer_mode`). That is new finding n2 below.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`,
HEAD **dfce3121**. Fix diff `git diff 19b1b98d..HEAD` (8 files). Frappe source: container `a770-bench`, Frappe
**16.35.0**, read-only `grep`/`sed`. I used that container, not `alv201-bench`, because another agent is using the
alv201 stack. **Lesson 5 applies:** I did not confirm that alv201 runs the same Frappe version. I started and
stopped no container. I ran no test. I ran one probe in plain local Python 3.9.6: a copy of the new `address_ok`
body. I committed nothing. I touched no server. I made, printed and pasted no key.

Labels: **proven (code)** = I read the line. **proven (run)** = I ran it. **inferred** = follows from what I read.
**not checked**.

## 1. My findings, one by one

| # | Result | What I checked | Label |
|---|---|---|---|
| **M1** (SEC-12, AC-80) | **Fixed** | `wpStart` (`portal.js:10283`) is called once from the portal's start-up (`portal.js:33032`). It reads this browser's subscription, which is a local call. It asks `state` once with the address only. If the answer is "not mine", it unsubscribes. It draws nothing. `state` deletes another person's row whether or not the caller is eligible (`web_push.py:279-285`). That check comes before eligibility is used. | proven (code) |
| M1: does it reveal anything to the next person? | **No** | For an address held by someone else, `state` gives the same answer as for an address nobody holds: `mine` false, `name` empty. `on`, `key` and `quiet` are all about the caller (`web_push.py:286-292`). | proven (code) |
| M1: routes where it still does not run | **Four, all narrower than before** | (a) `portal.js` loads only on `/hrms-employee` (grep). A person on a shared phone who uses only another page (`/field-checkin`, `/goals-portal`, `/joining`) never runs it. (b) A person who uses only Desk (`/app`) never runs it. (c) The My HR app is a separate browser on the phone, and `wpStart` returns early inside it. The earlier person's Chrome push stays until someone opens the portal in Chrome. (d) If `state` fails or is rate limited, nothing happens until the next load. | proven (code) for a, c, d; b inferred |
| **m1** (SEC-14) | **Fixed, and better than the engineer says** | `_no_trace` (`web_push.py:237-253`) removes `endpoint` from `form_dict` and writes the error name only. **The scrub covers everything an honest browser sends.** The portal sends only `{endpoint: ...}` to all three endpoints. It never sends `p256dh`, `auth` or the whole subscription, because the push body is empty, so no browser keys are needed (proven (code), portal.js `wpTurnOn`, `wpTurnOff`, `wpStart`). | proven (code) |
| m1: does the row survive? | **No, in a real web request** | `_no_trace` writes the row, then raises PermissionError. Frappe rolls back the whole transaction on any exception (`frappe/app.py:181-183`, `db.rollback(chain=True)`). `log_error` uses a normal insert, not a deferred one (`error.py:95-98`). So in production **the row is rolled back**: no address and no login are kept, but nothing about the failure is kept either (n1). The engineer's test calls the function directly, with no request rollback. It proves what the row would hold, not that the row is kept. | proven (code); not run |
| m1: the login stamp | **Acceptable** | Frappe puts `metadata.user` and the row owner on the row (`error.py:161`). It is the caller's own login, next to "an endpoint failed" and an error name. A System Manager can already read that this login uses push in the subscription table. If n1 is fixed so the row is kept, I would accept this stamp. | proven (code) |
| **m2** | **Fixed** | `urlparse`, `.hostname` and `.port` are read inside try/except; then `port is not None` (`web_push.py:115-133`). Probe on a copy of the body: `:99999`, `:abc`, `:0` and `:443` all give False. `https://fcm.googleapis.com:/x` (empty port) gives True. That is harmless: the call goes to the normal port. The backslash-`@` trick, `[::1]` and a trailing dot all give False. A stored bad row is deleted at the next send and is not an error. The tester's test pins this (`test_sec_m2_...`, Ravi is still pushed). | proven (run, local Python 3.9.6, copied body); test read, not run |
| **m3** | **Fixed** | `_hosts()` (`web_push.py:108-112`) gives the list only when it is a non-empty list or tuple. A string, a dict, an empty value or a missing value means "not set up". `address_ok` refuses. `_deliver` stops the run and deletes nothing (`if not _hosts()`). `_drop_unqualified` does not read the host list. | proven (code) |
| m3: still open | Part of R11 | A real list that is wrong still deletes (D-15, your call). One more shape of the same thing: `[""]` is a non-empty list, so every address looks off-list and is deleted. `[123]` throws inside `address_ok`, so the run stops and deletes nothing. | inferred from code |
| **m5** (PRIV-7) | **Fixed** | `_drop_unqualified` (`web_push.py:672-684`) runs on the chunk's people who are not eligible. It hard-deletes their rows only if the login is disabled or missing, or if no Active Employee record points at the login. Rows of a person with an Active record in a company that is switched off are kept. Rows made under an old key are now deleted too (`:633-637`). | proven (code); `test_sec_m5_...` read, not run |
| m5: can it delete valid rows by mistake? | **No, for the three cases you asked about** | **A read error:** `get_all` raises. The exception leaves `_chunk` before the delete, and `run_check` catches it. Nothing is deleted. **Two Employee records:** "kept" means *any* Active record on the login (a set over all records), so one Left plus one Active keeps the rows. **A company rename:** the delete rule does not look at the company at all. All three are proven (code). Narrow cases left, all of them fail closed: an Employee set to Inactive or Suspended loses the rows for good, the same as the existing leaver hook. All rows go after a key change, including a mistaken one (availability only). Worry WR5 below. | proven (code) |
| **m6** | **Fixed for the two hooks** | `clear_user_default(QUIET, login)` is called in both leaver hooks (`web_push.py:840`, `852`). Frappe's `clear_user_default(key, user)` clears the default for that user (`frappe/defaults.py:121-122`). **Not cleared:** a leaver removed by a direct write. `_drop_unqualified` deletes their rows but leaves the "Not now" value. That value is "1" and nothing else. P4. | proven (code) |
| **D-14** (per-person catch) | **Fixed; no personal data in what it writes** | `_withhold("web_push: one person skipped", e)` stores the error class name only (`:649`, `:545-549`). The run's log line uses named fields only, so the new `base` and `next` fields are never printed (`:539-541`). `total` holds positions, not logins. | proven (code) |
| D-14: the resume key | **It holds a login. Acceptable.** | `alvoraa_web_push_resume` holds **the login** where a stopped run halted (`:591`, `people[total["next"]]`). It lasts 24 hours and is deleted when a run finishes (`:593`). It is limited to the site: Frappe adds the site's `db_name` in front of the key (`redis_wrapper.py:62`). So the engineer's "a number, not a login" is true for `total`, but **not for this cache value**. The engineer's own notes say "starts from that login", so nothing was hidden. What it tells a reader: that one login has push on. The subscription table already says that. It is in Redis, not in backups. P4, an acceptable simplification. | proven (code) |
| **m4 / D-16** | **Fixed** | `_watch_errors` (`:596-603`) counts `Error Log` rows since the run began, filtered on `method` in `ERROR_TITLES` (`:489-491`). It runs every 20 people (`:641`). Frappe stores the title in `method` (`error.py:87`). The two inbox titles match `inbox_api.py:1240` and `:1283` exactly. The only other `log_error` in `inbox_api.py` (`:473`) runs only when the Approvals page asks for balances. It is not on the counting path (`:372-374`). The endpoint title is left out of the list, which is right. m4 itself (the login on those two inbox rows) is unchanged and still sits under your decision 4. | proven (code) |

## 2. New findings from the fix diff (no Blocker, no Major)

**n1 - An endpoint failure now leaves no record at all in production. P3, temporary debt.** Proven (code), not run:
see the m1 row above. The leak is closed, but a System Manager cannot see that turning on, turning off or the
shared-phone clean-up failed. The smallest fix is `frappe.log_error(..., defer_insert=True)` in the `_no_trace` path
only. That row is written later, so the rollback does not remove it, and it still holds the error name only.

**n2 - With `developer_mode` on, every refusal from `state`, `subscribe` and `unsubscribe` stores the push address
in the Error Log. P3. This was there in round 1, and I missed it.**
- Proven (code): `frappe/app.py:448-449` makes an error record for any status when `developer_mode` is on.
  PermissionError is not on the exclusion list (`error.py:20-25`). That record is written later
  (`defer_insert=True`), so the rollback does not remove it. It keeps `form_dict`, which holds `endpoint` on every
  normal refusal: only the 500 path removes it. It also keeps the traceback with the values of every variable in
  each step. Frappe hides only names such as key, token and password (`utils/__init__.py:339-347`).
- Inferred: the wrappers' `kwargs`, which hold `endpoint`, are printed in that traceback.
- Scenario: Ravi's company is switched off between his page load and his press of Turn on. `subscribe` refuses.
  On a developer-mode site, a System Manager can open the Error Log and read Ravi's push address next to his login.
- `deploy/envs/dev.env.example:40` says `DEVELOPER_MODE=1`. Production and test examples say 0.
- **Not checked:** what the real dev site runs. That needs a read of the dev site's config, by you or DevOps.
- The address alone cannot be used to send a push. Our signing key is also needed. So it is a stable per-browser
  label, not a way in.
- **Fix:** run the pilot site with `developer_mode` 0, or accept it in writing for the pilot.

**n3 - The rate limiter sits outside `_no_trace`. P4.** `_limited` (`field_app_limits.py:59-93`) wraps the scrubbed
function. If Redis fails inside Frappe's `rate_limit`, the 500 skips the scrub, and `form_dict` plus the tracebacks
hold the address. This is the round-1 m1 shape, but it needs a Redis failure in the middle of a request. Note only.

**n4 - `wpStart` runs before the Back/Forward listener is added. P4, reliability, for the reviewer.**
`portal.js:33032-33036`. Inferred: if a browser throws straight away on `navigator.serviceWorker.getRegistration()`,
`addEventListener("hashchange", ...)` never runs. Some browsers do this when storage is blocked. Moving the call to
the last line of the start-up, or wrapping it in try, removes this. Not security.

**Worry WR5.** A rehired person's Employee is set to Active and they turn push on during a running check. If that
check read the Employee table just before the change, its delete by `user` can remove the new row. The cause is
the REPEATABLE READ snapshot (lesson 5): the delete sees the newest rows, but the reads used an older snapshot. This
loses a subscription, never data. The next portal load quietly unsubscribes the browser. Not tested.

No security control was weakened to make a test pass. The tester's tests changed in three ways: the `ttl`
argument went from `_deliver`, D-14 became a normal pass, and the D-15 test now uses a misspelt list. I read
those diffs.

## 3. Still waiting for you (not failures of this round)

- **M2 / R10, work counts:** I still recommend option (b). Keep the per-part figures in Redis for 20 minutes, not on
  the row and not in backups.
- **D-15 / R11, a misspelt host in a real list:** accept it in writing, or have it refuse and delete nothing, as an
  empty list does. I lean to "refuse and delete nothing". `[""]` belongs to the same decision.
- **"Last good send" and its Company permission row:** I agree with the reviewer. Delete it. The log line's `sent=`
  already does the job, and the permission row costs something on every tenant.
- **`LOOK_BACK_MINUTES`:** no privacy angle either way. `last_pushed` and the quiet-hours check stop repeats and
  night pushes. Take the reviewer's 30.
- **D-17 gap rule:** no privacy angle; it drops pushes, which fails closed. This is a product call.

## 4. SEC and PRIV, updated

Changed from round 1:

| Req | Now | Why |
|---|---|---|
| SEC-6 | met | m2 fixed |
| SEC-10 | met | m5 fixed (direct writes) |
| SEC-12 | **met** | runs on every `/hrms-employee` load. The four routes left are in R12 |
| SEC-13 | partial | key rotation clean-up is now in code. Still open: the contact address (round-1 m6), and gitleaks with a made-up key, not run by me |
| SEC-14 | partial | endpoints: met with `developer_mode` 0. Not met with it on (n2). The accepted inbox rows (m4) remain |
| SEC-16 | partial | unchanged: the send log on dev is seen only at the pilot |
| SEC-19 | partial | unchanged (your decision 4) |
| PRIV-3 | not met | unchanged: waiting for your M2 answer |
| PRIV-7 | **met** | m5 fixed. Backups are a counsel question (Q-C2) |

**Counts: 28 requirements. Met 23, partial 4 (SEC-13, 14, 16, 19), not met 1 (PRIV-3, waiting for your M2 answer).**

## 5. Residual risk: each needs your name and a date (none is accepted yet)

| # | Risk | Change this round |
|---|---|---|
| R2 | Administrator, SQL and backups can read addresses and counts | m1 is closed. **n2 adds developer-mode sites.** m4 logins remain |
| R3, R4, R5, R7, R8, R9 | as in round 1 | unchanged |
| R6 | Nobody watches for a dead channel | **still no name. Needed before the pilot** |
| R10 | Work counts in the database and in backups | waiting for your M2 answer |
| R11 | A wrong host list deletes subscriptions for good | narrower: a string is now safe. A misspelt list and `[""]` still delete |
| R12 | Shared phone: the earlier person's line still shows | **narrower:** only for someone who never opens the portal in Chrome (other pages, Desk only, the My HR app) |

Debt labels: n1 is **temporary debt** (`defer_insert` removes it). n2 is **temporary debt** (removed by a config
check, or by your acceptance for the pilot). n3, n4 and m6's leftover are **acceptable simplifications**. Nothing
is dangerous debt.

## 6. What I could not check

- Any test, any real request with its rollback, any phone. The stack was in use by another agent.
- The dev site's `developer_mode`, and whether `FRAPPE_SENTRY_DSN` or `enable_telemetry` is set anywhere. If both are
  set, Frappe sends the raw request body to Sentry on a 500 (`frappe/utils/sentry.py:118-124`). The `form_dict`
  scrub does not reach that body. Not checked.
- That `alv201-bench` runs Frappe 16.35.0, like the copy I read.

## 7. Subtract pass

Removed from my draft: a note on the volume of "one person skipped" rows (that is reliability, and the tester's
area), and a case-sensitivity note on `user_id`. `eligible()` already has the same behaviour, so it adds no new
exposure.
