---
slice: 201-portal-chrome-push
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-23
revision: 2 (first version 2026-12-22)
status: draft
inputs: [00-decisions.md (to the end, incl. "Scope v2 settled" 23 Dec), 01-product-brief-v2.md, 01b-ux-design.md section 0c, prototype-v4/index.html (lock-screen line only), 02-functional-spec.md section 17, 07-devops-inputs.md (OPS-3, 14, 24, 25, 38, 39, 41, 47 only)]
---

# Slice 201 - Chrome push for the portal: security and privacy requirements

**Risk tier: 1.** It puts words on a lock screen, it stores a new item per person per
browser, it decides who gets what on a shared phone, and (new) it reads every person's bell
and work queue from a background job.

**Requirements only.** No code, no key, no push, no server or tenant change. I recommend;
you decide. I am not a lawyer. Items marked **⚠ COMPLIANCE** need counsel or a named person.
Items marked **⚠ DECISION** are yours.

**Note on who checks this.** I write these requirements and I will also verify them at
review (`06`). Nobody else has checked the requirements themselves. I ask the
technofunctional reviewer to read sections 7 and 8 at spec time, and especially SEC-17 to
SEC-20 (new in this revision).

---

## What changed in revision 2 (23 Dec 2026)

**Why.** You widened the scope (`00-decisions.md`, "Scope v2 settled", 23 Dec): push
**everything in the bell**, not only HR notices. That is (a) the 8 kinds of saved notice the
portal bell shows, (b) work waiting for you, and (c) for people who can open the office
(Desk) screens, every row in their Desk bell. Held-day reminder every morning until fixed.
No daily limit. Quiet hours stay. One lock-screen line: "You have something new".

**Bad news first.**
1. **The work-waiting count cannot simply be "asked for someone else".** `inbox_api.parts(user)`
   takes a user, but inside it several checks use the *session's* rights, not that user's
   (`_may_read` calls `frappe.has_permission(d, "read")` with no user; `frappe.get_list` and
   `_may_review()` use the session). A job running as Administrator would count with
   Administrator's rights. **So the job must run as the person** (SEC-19). Proven by reading
   `inbox_api.py` at `origin/dev` ba9ba4ad.
2. **"Last good send" (PRIV-5) no longer works as I first wrote it.** Most sends are now to one
   person, so the "5 or more" rule would almost never move the time. I now recommend the time
   is shown to Alvora (System Manager) only. **⚠ DECISION D-1, it changes who sees W-37 to W-39.**
3. **Without any per-person bound, one bulk job or one person filing many requests can make
   our server call the push service hundreds of times for one person** (DTC: one login got
   308 rows in a day). I ask for one safety bound that drops nothing (SEC-20). **⚠ DECISION D-6.**

**Counts.** 16 SEC and 8 PRIV kept with the same numbers. **Unchanged 15, changed 9,
withdrawn 0, new 4** (SEC-17 to SEC-20). Threats 4 (the kind leaking) and 5 (timing) are
folded into SEC-4 and SEC-14 and residual risk R7, not new numbers.

| Item | State | What changed |
|---|---|---|
| SEC-1 | changed (test only) | Test uses one row of every pushing kind, not only a notice |
| SEC-2 | **changed** | Was "only HR notices push". Now: only what the person's own bell would show pushes, decided by SEC-17 and SEC-18 |
| SEC-3 | **changed** | Adds: the row is still unread; company rule for rows that are not a notice; office-screen rule for Desk rows |
| SEC-4 | **changed** | Line is now "You have something new" (v4 W-28). Adds: no re-alert flag, constant headers, equal size for every kind |
| SEC-5 | unchanged | Note: a Desk-only item is not on the page the tap opens (section 8 item 7) |
| SEC-6 to SEC-13 | unchanged | |
| SEC-14 | **changed** | Adds: no kind, document type, row name or per-kind count in any log, job argument or error |
| SEC-15 | **changed** | Was "once per notice". Now: at most one push per new or renewed bell row, merged per person; the analyst's "at Sent" trigger is not needed (section 7, conflict 2) |
| SEC-16 | unchanged | |
| PRIV-1, 2, 4, 7, 8 | unchanged | PRIV-2 and PRIV-7 gain a counsel point each (Q-C1, Q-C4) |
| PRIV-3 | **changed** | Adds the key id (OPS-39) and, only if the design needs them, one count and one time per person |
| PRIV-5 | **changed** | New recommendation: "last good send" for Alvora only |
| PRIV-6 | **changed** | Adds: nothing that arrived or was renewed in quiet hours pushes at 7 am, including work-waiting counts that rose overnight |
| **SEC-17** | new | One shared "would your bell show this?" test decides every stored-row push |
| **SEC-18** | new | "Can open the office screens" = the User table's `user_type` is not "Website User", read at send time |
| **SEC-19** | new | Work waiting is counted as the person, at send time, read-only |
| **SEC-20** | new | Flood bound: one waiting push per person; optional minimum gap (**⚠ DECISION D-6**) |

---

## 0. What I read, and where

| What | Where | How |
|---|---|---|
| Code | `origin/dev` at **e6b5af8e** (22 Dec 2026 15:38 IST), read with `git show origin/dev:<path>` after `git fetch origin dev`. The shared checkout was not used for code. | proven |
| Frappe source | container `hrlocal-bench`, Frappe **16.33.1**, read with grep and sed only | proven (local bench only) |
| Web push standards | RFC 8292 (VAPID) and RFC 8030 (push protocol), read on rfc-editor.org on 22 Dec 2026 | proven (read) |
| Slice files | this folder, read only. I relied on the word table W-1 to W-46 in `01b` and spot-checked `prototype-v3/index.html` for the lock-screen line | proven |
| dev, production, any tenant | **not touched, not read** | not checked |
| **Revision 2 code** | `origin/dev` at **ba9ba4ad** (23 Dec 2026 06:20 IST), after `git fetch origin dev`, read with `git show`: `notices.py`, `inbox_api.py`, `held_reminders.py` (grep of write points), `grooming.py` (`_readable`), `field_app_portal_bridge.py` lines 84-102, `portal.js` `NT_SKIP` (grep). C1 to C16 were read at e6b5af8e on 22 Dec and **not re-read** at ba9ba4ad | proven (files named) |
| **Revision 2 Frappe** | `hrlocal-bench`, Frappe 16.33.1: `core/doctype/user/user.py` 404-441, `www/desk.py` 19-27, `auth.py` 185-205, `desk/doctype/notification_log/notification_log.py` (hooks, permission, `get_notification_logs`), `__init__.py` `set_user` 382-395 | proven (local bench only) |
| **DTC row count** | Taken from `00-decisions.md` ("What the count on DTC showed"), run by the coordinator session, not by me | not checked by me |

### Facts from the code that the requirements rest on

| # | Fact | Where (origin/dev e6b5af8e) | Label |
|---|---|---|---|
| C1 | The portal worker is three lines: install, activate, an empty fetch handler. No push listener. Served by `portal_service_worker`, guest, scope `/hrms-employee`, `Cache-Control: no-cache, no-store, must-revalidate`. | `alvoraa_portal/alvoraa_portal/field_app_pwa.py` lines 406-427 | proven |
| C2 | HR notices are the `Announcement` DocType. Only people with the role `Notice Sender` may send. HR Managers got the role at install; others can be given it. | `announcements.py` lines 1-4, 35, 62-71 | proven |
| C3 | Each notice writes one `Notification Log` row per person (`type` "Alert", `document_type` "Announcement", `subject` = the notice text) in `_write_rows`, with `ignore_permissions=True`. | `announcements.py` lines 445-455 | proven |
| C4 | The audience is Active employees with an enabled login, inside the sender's scope, worked out again at send time. A person already holding a row is skipped, so a resumed send gives nobody a second copy. | `announcements.py` `_people` 88-98, `_resolve` 137-165, `_send` loop | proven |
| C5 | Existing caps: 5 notices per sender per day (`PER_DAY`), confirm above 25 people (`CONFIRM_ABOVE`). "Now" to 15 or fewer is written inside the web request (`SEND_IN_REQUEST`). | `announcements.py` lines 38-46, `create_notice` 228-320 | proven |
| C6 | The send wrapper `send_one` catches every error and logs only the notice id and the error's class name, because a Frappe traceback carries local values. | `announcements.py` 472-489 | proven |
| C7 | Frappe's `log_error` stores `get_traceback(with_context=True)`. So an uncaught error stores the values in the failing code. | Frappe `frappe/utils/error.py` (log_error), `frappe/utils/__init__.py` 315-324 | proven (local Frappe) |
| C8 | `frappe.delete_doc` copies the whole row as JSON into `Deleted Document` unless `delete_permanently=True`. | Frappe `frappe/model/delete_doc.py` lines 34, 223-245 | proven (local Frappe) |
| C9 | Frappe's default log level is WARNING on the dev server and **ERROR otherwise**. A logger `.info()` line writes nothing unless `log_level` is set. The notice send log uses `frappe.logger("notices").info(...)`. | Frappe `frappe/utils/logger.py` line 12; `announcements.py` `_log` | proven (code); whether any server sets `log_level`: **not checked** |
| C10 | A System Manager can run Python (sandboxed) and **read-only SQL** in System Console. | Frappe `frappe/desk/doctype/system_console/system_console.py` lines 27-37 | proven (local Frappe) |
| C11 | Per-company switches are Company fields guarded by a Company validate hook: only an HR Manager of that company (`permitted_companies`), a System Manager or Administrator may change them, on every door. | `held_day.py` `guard_company_settings`, `_may_change_settings` 228-292 | proven |
| C12 | A disabled login already stops field phones through a User `on_update` hook, and the punch path re-checks, so a disable made by `db.set_value` is still caught. | `hooks.py` User on_update; `field_app_device.py` `block_phones_for_disabled_login` 140-154 | proven |
| C13 | The portal has two sign-out doors, both plain links to Frappe's `/logout`: the account menu ("Log out") and the phone bar ("Sign out"). Both already clear one browser key on click. | `templates/includes/ess/frame.html` lines 217 and 243 | proven |
| C14 | POST endpoints are CSRF-checked when the session holds a token (Frappe `auth.py` 81-89); session cookies are `SameSite=Lax` (line 403). | Frappe `frappe/auth.py` | proven (local Frappe) |
| C15 | RFC 8292: a subscription made with our public key is "restricted". The push service must reject a push to it that is not signed with our private key. The JWT `exp` must be no more than 24 hours ahead. The `sub` contact claim is optional. | RFC 8292, read 22 Dec 2026 | proven (read) |
| C16 | RFC 8030: knowing a push address is enough to send to it ("act as bearer tokens"); the address must not be disclosed. The sender must set a TTL header. An expired subscription answers 404. | RFC 8030, read 22 Dec 2026 | proven (read) |

**New facts for revision 2** (origin/dev **ba9ba4ad**, Frappe 16.33.1 on `hrlocal-bench`):

| # | Fact | Where | Label |
|---|---|---|---|
| C17 | The portal bell's notices half is `notices_feed`. It keeps only rows with `for_user` = the caller and `document_type` in `NOTICE_DOCTYPES` (8 types), then drops rows that are not "ours" by kind (leaver lines, advance sentences, held markers, check-in markers, waiver `type` "Alert"), then gates grooming rows through `grooming._readable(user, rows)`. The filters live inside `notices_feed`; there is no separate function a job could call today | `notices.py` 65, 73-145 | proven |
| C18 | `grooming._readable(user, rows)` takes the user as an argument and answers from the marks', reviews' and Employee tables (own mark, manager, HR scope) | `grooming.py` 1039-1064 | proven for the lines read; `hr_scope` not read |
| C19 | A held-day reminder is **renewed in place**: `frappe.db.set_value(... "read": 0, "creation": now ...)`. No document hook runs on that write. A second renewal the same day with the same words writes nothing | `held_reminders.py` 283-289 | proven (code); "no hook runs" is Frappe's `db.set_value` behaviour, **inferred**, not tested |
| C20 | The Desk bell reads `frappe.db.get_list("Notification Log", ...)`: every row whose `for_user` is the caller, newest first. No other filter | Frappe `notification_log.py` `get_notification_logs` 255-258, permission query 104-111 | proven (local Frappe) |
| C21 | Frappe refuses Desk only to `user_type == "Website User"` (from the session). `user_type` is set on User save from the roles' `desk_access`, or from a non-standard User Type. Our code already uses "`user_type` is not Website User, read from the User table, not a cache" as the Desk test | Frappe `www/desk.py` 26, `user.py` 404-441; `field_app_portal_bridge.py` 91-99 | proven |
| C22 | Our own code changes `user_type` with `frappe.db.set_value` (no hook), for example a joiner becoming a Website User | `joiner_joined.py` 670 (grep line) | proven (one line read) |
| C23 | `inbox_api.parts(user)` accepts a user, but `_may_read` calls `frappe.has_permission(d, "read")` with **no user**, the parts use `frappe.get_list` (session rights), and `_may_review()` takes no user. So counts depend on `frappe.session.user`, not only on the argument | `inbox_api.py` 266-296, 939, 1381-1411, 1480-1482 | proven |
| C24 | `frappe.set_user(name)` swaps the session user and clears the request's cache, role permissions and user permissions. It creates no session and no cookie | Frappe `__init__.py` 382-395 | proven (local Frappe) |
| C25 | The portal bell does not count "my own requests" (`NT_SKIP = {my_requests: 1}`), but `get_nav_counts`' `total` does include it | `portal.js` 9287; `inbox_api.py` 1443 | proven |
| C26 | Notification Log `type` is a Link to "Notification Type" (extensible); Frappe's own `after_insert` already sends a realtime event and, if enabled, an email | Frappe `notification_log.py` 38, 61-66 | proven (local Frappe) |

---

## 1. Threat model in four lines

1. **Who wants what, cheapest way.** Nobody wants a push address for itself. The real risks
   are a colleague on a shared phone seeing that another person got a notice, an HR user
   learning *who* turned push on, a signed-in user using our server to call addresses it
   should not, and anyone who gets our private key sending as us.
2. **Blast radius.** One mistake in the lock-screen text reaches every subscribed person in
   every company at once. A leaked private key reaches every tenant in that environment,
   because the key is shared per environment (decision 5).
3. **What is new.** A stored address per person per browser. A new outbound call from our
   workers to Google's and Apple's push services. A new channel onto a lock screen.
4. **How we would find out.** Today: a person would tell us. The send log and "last good
   send" are the detection, and they only work if someone is named to watch (not decided).

**Revision 2 adds three things to this picture.**
- **Who wants what (new).** The kind is the secret now: a loan step, a grooming mark, a held
  day. A bystander on a shared phone, a household member, or the push service itself could
  learn it from anything that varies by kind (words, tag, size, timing). And a background job
  now reads every opted-in person's bell and work queue, so a mistake in *whose rights it
  uses* would count other people's work.
- **Blast radius (new).** One wrong filter on the shared Notification Log table pushes
  every row every app writes, to everyone opted in, in every company on that site (DTC: 6,762
  rows in 30 days, 371 people). One wrong "as whom" in the work check reveals work to the
  wrong person in every company.
- **What is new.** A push for rows written by Frappe and by every other app (for office
  logins); a daily 7 am push while a held day stays open; a per-person read of work waiting.

### The threats you asked about, and the control for each

| Threat | What could happen | Control |
|---|---|---|
| Stolen or leaked push address | Someone can call the push service for that browser | Useless without our private key (C15). Address never shown, exported or logged: SEC-9, SEC-14 |
| Leaked private key | Anyone holding it **and** an address can push to that browser | The worker shows only fixed words and opens only our page, whatever arrives: SEC-4, SEC-5. Key handling: SEC-13 |
| Push to the wrong person on a shared phone or browser | Ravi sees "You have something new" meant for Anita | Fixed text (SEC-4), sign-out removal (SEC-11), next-person clean-up and one owner per address (SEC-6, SEC-12). Tap shows the *signed-in* person's notices only (SEC-5) |
| Cross-company send | A person in a company with the switch off gets a push | Switch read per recipient at send time: SEC-3 |
| Cross-tenant send | Tenant B pushes to Tenant A's people | Each tenant's rows live in its own database; the worker on A's origin shows fixed words and opens A's page only: SEC-4, SEC-5. Shared key risk: SEC-13 |
| Insider spam | A Notice Sender floods phones | Existing caps C5; one push per person per notice; one collapsed tray entry: SEC-15, SEC-4 |
| Insider learning who is reachable | HR learns whether Anita has push on | Count only, under 5 hidden (PRIV-4); "last good send" leak (PRIV-5, **needs your decision**) |
| Subscribe or remove used for someone else's record, or by a guest | Push turned on for another person | Session user only, never a user argument, never guest: SEC-6, SEC-8 |
| Our server made to call an internal address (SSRF: a request forged through our server) | A user registers `https://10.x.x.x/...` and every notice makes our worker call it | Allow-list of push service hosts at subscribe **and** at send: SEC-6, SEC-7 |
| Replay and flooding | Old pushes replayed; table filled with fake rows | JWT lifetime (C15), TTL (PRIV-6), row cap per person (SEC-6), once per notice (SEC-15) |
| Notification tap as an open redirect | A tap opens a URL chosen by an attacker | Tap target is one fixed path in our worker: SEC-5 |
| Payload on a lock screen | Name, pay or reason shown | No payload at all; the words live in the worker: SEC-4 |
| The count leaking who opted in | Small groups identify people | Server never returns a number under 5: PRIV-4 |
| Logs holding personal data | Address, login, notice text or key in Error Log or job records | SEC-14, SEC-16 |
| A leaver or disabled login still getting pushes | Phone keeps showing notices after exit | Delete on disable or leave, and re-check at send: SEC-10, SEC-3 |
| **(rev 2) A general trigger on Notification Log pushes a row it should not** | A row for another user; a grooming row the portal now hides; a Frappe assignment or energy-point row for a portal-only login; a 3 am bulk job | One shared "would your bell show this?" test at send time, `for_user` only: SEC-17. Quiet hours, no catch-up: PRIV-6 |
| **(rev 2) A portal-only login gets a Desk-only push** | 290 portal-only DTC logins had 693 Desk-only rows in 30 days | Office-screen rule read from the User table at send: SEC-18 |
| **(rev 2) The work check counts with the wrong rights** | A job running as Administrator counts work the person cannot see | Count as the person, at send, read-only: SEC-19 |
| **(rev 2) The kind leaks** | Payload, tag, URL, headers, size, job record or log differs for a loan or a grooming mark | No payload, constants only, no kind in any record: SEC-4, SEC-14 |
| **(rev 2) Timing links events** | A phone lights up the moment a colleague files a request | Accepted residual risk R7 (no guard) |
| **(rev 2) Flood** | A daytime bulk job or someone filing 50 requests to one approver | One waiting push per person; optional minimum gap: SEC-20 |
| **(rev 2) A daily 7 am push tells a household something recurs** | Held day open for a week = 7 mornings in a row | Accepted residual risk R8 (no guard) |

---

## 2. Data inventory

| Item | Class [ASSUMPTION: classes as in compliance-feature-map A1, not yet built] | Why it exists | Who can read it | Kept how long | How it is deleted |
|---|---|---|---|---|---|
| **Subscription row** (new table): login, push address, created time; the two browser keys **only if** the library cannot send without them (PRIV-3) | sensitive (the address is a bearer capability, C16) | To send one push to one browser | Nobody through Desk, REST, report or export. Our own endpoints, for the person's own rows only. Administrator and System Console SQL can still read it (C10): residual R2 | Until turn-off, sign-out, next-person clean-up, the push service says gone, login disabled, leaver, or key rotation | Hard delete, never a `Deleted Document` copy (C8): PRIV-7 |
| **(rev 2) Key id** on each subscription row: a few characters of a hash of the public key (OPS-39) | internal, not personal, not secret | Rows restored from production onto dev, and rows from before a key rotation, are never sent to | Same as the row | Same as the row | With the row |
| **(rev 2) Work-waiting count, only if the chosen design needs it**: one whole number per person (the last total), and at most one "last checked" time per person | internal; it hints at a role (an approver has a number), so treated like the row | To push only when the total goes up | Same as the subscription row (SEC-9) | Until the person's last subscription row goes | With the last row, hard delete |
| **Company switch** (new Company field, default off) | internal | Decision 2 | HR Manager of that company, System Manager (C11) | Life of the company | n/a |
| **Stop-all key** (site config) | internal | Decision 9 | Server only; HR sees the banner W-40 | Until unset | n/a |
| **VAPID key pair** (site config, per environment) | secret (private half); public (public half) | To sign each push (C15) | Server only. The public half goes to the browser | Until rotated | Rotation removes all rows (SEC-13) |
| **"Not now" flag** (browser storage) | internal | Design decision 1 | Anyone using that browser | Until the browser's site data is cleared | By the browser |
| **"Last good send" time** (one per company) | internal, but can identify a person (PRIV-5) | Decision 10 | HR Manager of that company, System Manager | Overwritten each time | n/a |
| **Send log line** (per notice) | internal | Decision 10 | Server operators | Log rotation (DevOps) | Rotation |
| **What the push service sees** (Google, Apple, others) | sensitive metadata | Delivery | The push service | Their terms (**not checked**) | Not ours. ⚠ COMPLIANCE Q-C3 |

**Not stored, on purpose:** no browser name, user agent, IP address, device name, per-row
"last success", delivery history, read receipt, or any notice text in the push path.
**(rev 2)** Also never stored: which kind was pushed, a count per kind or per part of the
work queue, a row name or document name, a list of what was pushed to whom.

---

## 3. Who must NOT see what

| Who | Must not see |
|---|---|
| Any HR user, any manager, any Notice Sender | **Who** turned push on or off; any count under 5; whether a push reached a named person; any per-notice push count (the sender's "reached" stays the bell count) |
| HR Manager of company B | Company A's switch, count or "last good send" |
| A second person on a shared browser (Ravi) | The earlier person's name, login, or whether they had push on; their notices after a tap |
| A guest | Anything except the worker file, which holds no secret and nothing about a person |
| Anyone looking at a locked phone | Name, pay, leave reason, approval, notice title, sender, **and the kind** (notice, loan, grooming, held day, work waiting). Only "Alvora - You have something new" (W-27, v4 W-28). Chrome also shows the site address (residual R4) |
| Google, Apple and other push services | Any words, and the kind. They see only the address, the time and the size, and the size is the same for every kind (SEC-4) |
| (rev 2) A person who cannot open the office screens | That a Desk-only row exists for them (no push for it: SEC-18) |
| (rev 2) Anyone | That a grooming row exists which the portal bell would hide from that person (SEC-17) |
| (rev 2) A server operator reading the send log or job records | Which kind was pushed, to whom, or which row (SEC-14) |
| A tenant's own System Manager | The private key (it is not in the database, so System Console SQL cannot reach it). They **can** read push addresses by SQL (residual R2) |
| Error Log, job records, log files | Push address, private key, login, name, notice text |

---

## 4. Abuse cases

| Who | What they try | What stops it |
|---|---|---|
| **Curious colleague** on a shared phone | Taps Anita's notification to read her notice | The tap opens Notifications for whoever is signed in (SEC-5). Signed out: login page |
| **Curious colleague** | Reads browser storage to learn who used the phone | "Not now" key is a one-way hash, no login or name (PRIV-8) |
| **Over-scoped HR or manager** | Sends a notice to one chosen person, then watches "last good send" to learn if she has push on | PRIV-5 (your decision) |
| **Over-scoped HR** | Asks for the count of a 3-person company | Server returns no number (PRIV-4) |
| **HR of another company** | Turns company A's switch on or reads its count | Company validate hook and scoped reads (PRIV-1, PRIV-4) |
| **Signed-in employee** | Calls subscribe with another person's login | The login is always the session's (SEC-6) |
| **Signed-in employee** | Registers `http://127.0.0.1:8000/...` or a cloud metadata address as their "push address" | Host allow-list at subscribe and at send, HTTPS only, no redirects (SEC-6, SEC-7) |
| **Signed-in employee** | Registers 10,000 fake browsers | At most 5 rows per person (SEC-6) |
| **Notice Sender** | Sends many notices to buzz people | 5 a day (C5), one push per person per notice, one collapsed tray entry, quiet hours (SEC-15, SEC-4, PRIV-6) |
| **Departing employee** | Keeps the phone, keeps getting notices | Not in any audience once not Active (C4); rows deleted on leave or disable (SEC-10) |
| **Guest** | Calls subscribe or remove | Refused: no `allow_guest` (SEC-6, SEC-8) |
| **Attacker with our private key** | Sends fake notices | Worker shows fixed words and opens our page only; rotate key (SEC-4, SEC-5, SEC-13) |
| **Script on any portal page (an XSS bug)** | Subscribes the browser to an attacker's key | Still only fixed words and our page (SEC-4, SEC-5) |
| **(rev 2) Over-scoped manager whose approver role was just removed** | Still gets "something new" for leave filed by a former report | Work counted as the person at send time (SEC-19) |
| **(rev 2) Departing employee demoted to a portal-only login by `db.set_value`** | Keeps getting Desk-only pushes | User table read at send (SEC-18, C22) |
| **(rev 2) Curious colleague who files 50 waive-off requests** (every HR user of the company gets a row per request, brief v2 §1 row 8) | Buzzes every HR phone 50 times | One waiting push per person, optional gap (SEC-20); filing limits of the waiver flow **not checked** |
| **(rev 2) Household member on a shared phone** | Notices a push at 7 am every day for a week | Accepted (R8); the line never says why |

---

## 5. Obligations engaged

| Obligation | Source and date | What it asks of this slice |
|---|---|---|
| **DPDP Act 2023 and Rules 2025:** notice, consent or legitimate use, minimisation, erasure, reasonable security | Baseline section 2, verified 23 Nov 2026 (29 days old, in date). Most duties in force from 13 May 2027 per the baseline's sources | PRIV-2, PRIV-3, PRIV-7. Lawful basis: ⚠ Q-C1 |
| **DPDP notice language** (English or an Eighth Schedule language) | Baseline section 2, verified 23 Nov 2026 | English only in this slice (brief). All users are "en" today (memory note). ⚠ part of Q-C1 |
| **CERT-In Directions, 28 April 2022** (180-day ICT logs held in India) | Baseline section 3, **verified 24 Aug 2026: [stale - re-verify]** | The send log is an ICT log. Logs are in France (baseline 3a, open gap A3). **No new requirement here:** the send log holds no personal content (SEC-14), so it does not widen the gap. I did not re-verify CERT-In because nothing in this slice relies on it |
| **GDPR** | Baseline section 1: EU exposure not confirmed by founder | Not engaged unless the founder says yes |
| **Web push standards** (not law) | RFC 8292 and RFC 8030, read 22 Dec 2026 | SEC-13 (JWT, sub), PRIV-6 (TTL), SEC-9 (address is a bearer token) |

---

## 6. Where each guard sits

Every requirement below names its guard. **Server** means our Python code on the tenant,
which a page cannot skip. **Worker** means the service worker file, which we serve and the
phone runs. **Page** means the portal's own script: a page step is only a clean-up, never
the guarantee, because a page can fail, be closed, or be skipped. Where a page step exists,
the requirement also names the server backstop.

---

## 7. Requirements

Each says what must be true, where the guard sits, and how it is tested. "Captured request"
means the test replaces the HTTP sender and records what would have gone out, so the test
proves what is **sent**, not what is drawn.

### Security

**SEC-1 · Stop-all works first, and a missing key stops sending.** *(decision 9; extends OPS-8, OPS-17)* **[rev 2: changed, test only]**
- Must be true: when the stop-all key is set in site config, the send makes **zero** outbound
  calls. It reads the key fresh, not cached, before each batch of calls. When the private
  key is missing or site config cannot be read, it also makes zero calls. In every case the
  bell rows are still written and the notice does not fail.
- Guard: server, in the push send job.
- Test: set the key; write one bell row of **each pushing kind** (the 8 notice types, one
  Desk-only row for an office login, one rise in work waiting) for a subscribed test person;
  assert the captured request list is empty and the bell rows exist. Unset it; send again; assert one request. Repeat
  with the private key removed. This test is written and passing **before** any other push
  code is merged.

**SEC-2 · Only what your own bell would show pushes.** *(scope v2, 23 Dec; replaces "only HR notices")* **[rev 2: changed]**
- Must be true: a push goes to person X only because of (a) a Notification Log row whose
  `for_user` is X and that X's bell would show **at the moment of sending** (SEC-17, SEC-18),
  or (b) a rise in X's own work-waiting count, counted as X (SEC-19). Nothing else causes a
  push: no other table, no endpoint, no argument naming a person.
- Guard: server, in the send job.
- Test: the SEC-17, SEC-18 and SEC-19 tests together; plus a grep at review that the push
  queue is called from one place for rows and one for work waiting, and from no endpoint.

**SEC-3 · Each person is checked again at the moment of sending.** **[rev 2: changed]**
- Must be true: just before the call for a person, the server confirms: the login is
  enabled; the login has an Active Employee record; the company switch is on; it is not
  quiet hours (PRIV-6); stop-all is off (SEC-1). **(rev 2)** Plus: the row that caused the
  push is **still unread** (a row read in the app before the send makes no push); and for a
  Desk-only row, the office-screen rule holds (SEC-18).
- Which company (rev 2): for an HR notice, the company of the Employee record that put the
  person in that notice's audience (as before). For every other row and for work waiting,
  **every** Active Employee record of that login must be in a company whose switch is on. If
  any is off, or there is none, **no push**. (Fail-closed; reversible.)
- Guard: server, in the send job. Not the page, not the Notification Log insert.
- Test: five cases, each with a subscribed person: login disabled with `frappe.db.set_value`
  (no hook runs); Employee set to Left; company switch off; two Active records in companies
  with different switches; the row marked read before the job runs. Assert no captured
  request in each. (Lesson 3: the check must filter `status = "Active"`.)

**SEC-4 · The lock-screen words cannot change, and nothing varies by kind, by structure.** *(decision 8; scope v2 line)* **[rev 2: changed]**
- Must be true: the server sends **no payload** (an empty body) **for every kind**, so every
  push is the same size. If the chosen library cannot send an empty push, it sends one fixed
  constant, the same for every kind, and the engineer shows why in `03`. The worker never
  reads the push data; it always shows the title W-27 "Alvora" and the text v4 W-28 "You have
  something new" from constants in the worker. **One** fixed tag for everything, so many
  pushes show as one entry, and the "alert again" option (`renotify`) is off, so a
  replacement does not buzz again while the first is still shown. The request headers we
  set (TTL, Urgency, Topic if used) never depend on the kind: Urgency and Topic are constants;
  TTL depends only on the clock (PRIV-6). The worker holds nothing about a person and no
  secret. It adds no cache (OPS trap, `07` section 2). Push code goes only in the portal
  worker, never in the `/checkin` worker.
- Why by structure: a server that sends no words cannot leak words, a push that is the same
  size and the same headers for every kind cannot tell the push service the kind, and a
  worker that ignores the data shows only our words even if a key leaks.
- Guard: server (what is sent) and worker (what is shown).
- Test: for **one row of each of the 8 notice types, one Desk-only row and one work-waiting
  rise**, capture the request; assert the body is empty (or the same constant) and that the
  ten captured requests are identical apart from the address and the TTL. Use a notice text
  "Salary 50000 for Anita Verma" and assert none of those words appear. A static check on
  the text `portal_service_worker` returns: it contains W-27 and v4 W-28, one tag constant,
  no `renotify: true`, and no use of the push event's data. Break it (make the worker show
  the data), watch the check fail, restore.

**SEC-5 · A tap opens one fixed page of ours.** **[rev 2: unchanged]**
- Must be true: on a tap the worker focuses or opens one constant path inside `/hrms-employee`
  (the Notifications page). The path carries no login, no notice id and nothing from the
  push. What the page then shows is the **signed-in** person's own notices.
- Guard: worker (target); server (what the page shows, as today).
- Test: static check that the click handler's target is a constant same-origin path. On a
  phone on dev: Anita subscribes, Ravi is signed in, a notice for Anita arrives, Ravi taps
  it; Ravi sees only Ravi's notices.

**SEC-6 · Turning on can only make a row for yourself, with a real push address.** **[rev 2: unchanged]**
- Must be true, for the subscribe endpoint:
  - POST only; signed-in only (never `allow_guest`); Frappe's CSRF check applies (C14).
  - The login is always the session's. Any login, user or employee value sent by the page
    is refused or ignored.
  - Refused unless the person has an Active Employee record in a company whose switch is on.
    No row is ever stored for a company that has not switched on (PRIV-1).
  - The address must be `https`, on a host in an **allow-list of push services** kept in
    code. For this slice: Chrome's and Apple's push hosts (host names to confirm at build;
    I recall `fcm.googleapis.com` and `web.push.apple.com` **[recall - verify]**). No IP
    address, no port, no user and password in the address, a length limit.
  - One address has one owner. If a second person sends an address that already exists,
    the row moves to the second person; the first person's row for it is gone.
  - At most **5 rows per person**. A sixth replaces the oldest. (My choice; reversible.)
- Guard: server.
- Test: as Guest → refused. GET → refused. As Ravi, with Anita's login in the body → the row
  is Ravi's. Address `https://127.0.0.1/x` and `https://example.com/x` → refused. Company
  switch off → refused, no row. Sixth browser → still 5 rows. Same address from Ravi →
  Anita has 0 rows for it.

**SEC-7 · Our workers only call push services.** **[rev 2: unchanged]**
- Must be true: at send time the server checks each address against the same allow-list
  again (a row can be written by other doors: an import, a script). A failing address gets
  no call and its row is deleted. Calls use HTTPS, do **not** follow redirects, and have a
  short time limit and a bounded number of retries (DevOps OPS-5 sets the numbers).
- Guard: server, send job.
- Test: write a row with a non-allowed host straight into the table; send; assert no captured
  request and the row is gone. Assert the HTTP call is made with redirects off.

**SEC-8 · Turning off and "is this mine?" leak nothing.** **[rev 2: unchanged]**
- Must be true:
  - Remove: POST, signed-in. Deletes the row whose address the caller presents (holding the
    address in the browser is the proof). The answer is the same whether a row existed,
    and never says whose it was.
  - Status ("is this browser's address mine?"): answers only yes or no, for the session's
    own login. Never a name, a login or a time.
  - Every delete is a hard delete (`delete_permanently=True` or a direct delete), so no copy
    lands in `Deleted Document` (C8).
- Guard: server.
- Test: remove an address that does not exist and one that does; the two answers are equal.
  Status for Anita's address while signed in as Ravi: "no", nothing else in the response.
  After any delete, `Deleted Document` has no row for the subscription table.

**SEC-9 · The subscription table cannot be listed, read or exported.** **[rev 2: unchanged]**
- Must be true: the table has **no role permission rows** (so no Desk list, report, export
  or REST read for any role, including HR Manager and System Manager). Change tracking is
  off, so no `Version` row copies an address. It is not in global search. Every read and
  write goes through SEC-6, SEC-8, PRIV-4 and the send job. Those are the only places the
  table's code uses `ignore_permissions`.
- Guard: server (DocType definition and endpoints).
- Test: as an HR Manager and as a System Manager (not Administrator) on the test site,
  `frappe.get_list` and `/api/resource/<table>` are refused or empty. After subscribe and
  re-subscribe, `Version` has 0 rows for the table. At review I grep every reader of the
  table for an unscoped sibling (lesson 2).

**SEC-10 · A leaver or a disabled login loses push.** **[rev 2: unchanged]**
- Must be true: when a login is disabled, its rows are deleted (a User `on_update` hook, the
  pattern of C12). When an Employee stops being Active and the login has no other Active
  Employee record, that login's rows are deleted. One failing delete never stops the save.
  SEC-3 catches a disable made without the hook.
- Guard: server (hooks), plus SEC-3 at send.
- Test: disable a subscribed login by save → 0 rows. Set an Employee to Left → 0 rows. Two
  Employee records, one Left, one Active → rows kept. Disable by `db.set_value` → rows stay,
  but SEC-3's test shows no push.

**SEC-11 · Both sign-out doors remove this browser's push.** *(decision 3; W-12)* **[rev 2: unchanged]**
- Must be true: on the two doors found (C13, `frame.html` lines 217 and 243), and on any other
  portal sign-out the spec lists, the page first (a) unsubscribes the browser from the push
  service and (b) asks the server to delete the row (SEC-8), then goes to `/logout`. It waits
  a short, fixed time (for example 2 seconds) at most. **Sign-out always happens, even if
  both steps fail** (the comment at `frame.html` 238-241 already sets that rule).
- Why a page step: the server cannot reach the browser, and `/logout` does not say which
  browser is leaving. Backstops: (a) makes the address itself dead at the push service, so a
  later send gets "gone" and the row is deleted; SEC-12 cleans up at the next sign-in.
- Guard: page, with server delete and send-time "gone" handling as backstops.
- Test: browser test on the local bench: subscribe, click each door, assert the server row is
  gone. On dev with a real Chrome: after sign-out, a send to the old address is answered
  "gone" (404 or 410). This proves (a); it is **inferred** from the Push API until this
  test runs.

**SEC-12 · A second person on the same browser removes the first person's push, and never sees their name.** *(design decision 4)* **[rev 2: unchanged]**
- Must be true: once per signed-in session, on the first portal page load, if the browser
  holds a push subscription, the page asks the status call (SEC-8). If the answer is "not
  yours", the page unsubscribes it in the browser and calls remove. Nothing on screen or in
  any response names the earlier owner. It never blocks or slows the page's first paint.
  The "On for this phone, for {name}" strip (W-8) is drawn only after the server says the
  address is the session user's, and the name is the session user's own first name, sent
  by the server.
- Guard: page (clean-up); server (status answer, one owner per address in SEC-6, and the
  name comes from the session).
- Test: Anita subscribes; without signing out, switch the session to Ravi; load the portal;
  assert Anita's row is gone, Ravi sees the ask strip, and no response or page text holds
  Anita's name or login.

**SEC-13 · The private key stays on the server.** *(decisions 4, 5; extends OPS-6, OPS-12)* **[rev 2: unchanged]**
- Must be true: the private key lives only in site config, as OPS-12 says. In addition:
  - Never in the database, so System Console SQL (C10) cannot reach it; never in a Single,
    a Password field or a DocType.
  - Never a job argument, never in an API reply, never in the worker.
  - The public key reaches the browser only through a signed-in call.
  - The key is held in a form the existing CI key guard (gitleaks, in `ci.yml`) is shown to
    catch: test it with a made-up key in a scratch commit, never a real one.
  - The VAPID `sub` contact, if set, is the product's address or a role mailbox, never a
    person's email and never a tenant's.
  - Each JWT expires within 24 hours (C15).
  - Rotating the key deletes all rows (they cannot work with a new key). DevOps writes the
    rotation step.
- Guard: server and CI.
- Test: the SEC-14 forced-error test also asserts the key is absent; a repo grep in CI finds
  no key; the gitleaks check fails on the made-up key.

**SEC-14 · Errors, logs and jobs hold no address, key, login, text, or kind.** **[rev 2: changed]**
- Must be true: the push send catches every error and records only a run id, the error's
  class name and the push service's status code, the pattern of `send_one` (C6). It never
  lets an error escape, because Frappe would store the failing code's values (C7) and the
  job record would hold the error. **(rev 2)** Job arguments, the send log line, `Error Log`
  and any "last good send" record carry **no** login, address, notice text, **document type,
  row name, document name, or count split by kind or by work part**. The send log keeps
  counts per run only (sent, skipped, gone, failed), as OPS-14 says. A row name is left out
  too: it is a pointer to the kind for anyone with SQL (C10).
- Guard: server.
- Test (feature map D4/I4 pattern): force an error inside the send while the code holds a
  known address, a made-up key and a grooming row. Assert that `Error Log`, the job record
  (arguments and result) and the log line contain neither the address nor the key, nor the
  notice text, nor the login, nor the strings "Grooming", "Employee Advance" or the row name.
  Make the code log the full traceback, watch the test fail, restore.

**SEC-15 · At most one push per new or renewed bell row, never inside a web request.** **[rev 2: changed]**
- Must be true: a stored row causes at most one push, when it is new **or renewed** (the
  held-day reminder moves `creation` and sets `read = 0` in place, C19; that renewal must
  push once, as you decided, and the same row on the same day must not push twice). A
  resumed or repeated notice send never pushes twice. Pushes run from the background queue,
  never inside the web request, including "Now to 15 or fewer" (C5; OPS-25). Several rows for
  one person that arrive together make one push (SEC-20). The notice caps (C5) still apply.
- What the trigger is (hook after insert, explicit calls, or a check every scheduler tick)
  is the engineer's choice at the strategy gate. **Whichever is chosen must also see the
  held-day renewal and any bulk insert that skips document hooks**, and the decision itself
  is always SEC-17 at send time, never the trigger's own idea of who should get it.
- Guard: server.
- Test: start a notice send, stop it after one chunk, resume; assert each person got exactly
  one captured request. Run the held-day job twice on one day for one person; assert one
  request. Run it on the next day; assert one more. Send "Now" to 3 people; assert no
  outbound call ran inside the request.

**SEC-16 · The send log is proven to be written.** *(decision 10; extends OPS-14, OPS-18)* **[rev 2: unchanged]**
- Must be true: OPS-14 sets the content (when, company, outcome, counts; no text, name or
  address). In addition, the line must land somewhere a person can read on the target
  environment. A logger `.info()` line writes **nothing** unless the log level is set (C9).
- Guard: server and deploy.
- Test: on the local bench, and again on dev at the pilot, send one notice and read the line
  back from where it is written. "Logged" is not claimed until that line is seen.

**SEC-17 · One shared test decides whether a stored row pushes: "would this person's bell show it now?"** **[rev 2: new]** *(threat 1)*
- Must be true: at send time, for each candidate row, the server asks one function, the
  **same function the bell itself uses**, never a copy:
  - **Portal half:** the row passes every filter `notices_feed` applies today (C17): `for_user`
    is X, `document_type` is in `NOTICE_DOCTYPES`, the per-kind "ours" test (leaver line,
    advance sentence, held marker, check-in marker, waiver "Alert"), and for a grooming row
    `grooming._readable(X, ...)` still lets X read it. The engineer moves those filters out of
    `notices_feed` into one function that both `notices_feed` and the push call. If a row
    would be hidden on X's Notices page, **no push**, so a push never reveals that a hidden
    row exists.
  - **Desk half:** the row's `for_user` is X **and** X can open the office screens (SEC-18).
    This is what the Desk bell shows (C20): every row for X, from any app, including Frappe's
    own assignment, share, mention and energy-point rows. That is your decision. It reveals
    nothing new: the same person can already read that row in their Desk bell.
  - A row whose `for_user` is not X never pushes to X. Not to a manager, not to HR, not to a
    "watcher".
  - A row for a portal-only login that is not in the portal half (for example DTC's
    "document expired" Employee rows, 693 for 290 portal-only logins) **never pushes**.
- Guard: server, send job. The trigger only says "look at X"; it never decides.
- Test (bench, one subscribed portal-only login P, one subscribed office login O):
  1. One row of each of the 8 types written by our code for P → 8 pushes (one per run; see
     SEC-20 for merging).
  2. A Frappe assignment row (`document_type` Employee Advance, `type` not Alert) for P → no
     push. A ToDo mention row for P → no push. An Employee "document expired" row for P → no
     push. The same three for O → push.
  3. A grooming mark row for P, then make the mark unreadable to P (the condition
     `_readable` checks) before the job runs → no push; the Notices page also hides it.
  4. A row whose `for_user` is O, with P subscribed → P gets nothing.
  5. Parity test: for 20 mixed rows, the set the push would send equals the set
     `notices_feed(see_all=1)` returns unread for P. Change one filter in the shared
     function only, watch both change together; copy the filter into the push instead,
     watch the parity test fail, restore.

**SEC-18 · "Can open the office screens" is the same rule Frappe uses, read fresh at send time.** **[rev 2: new]** *(threat 2)*
- Must be true: a person "can open the office screens" when their User row's `user_type`
  is **not** "Website User" (C21: that is the one thing Frappe's Desk refuses on; "System
  User", an empty type and a non-standard type such as "Employee Self Service" all get in).
  The value is read from the User table with a plain database read **at each send**, not
  from the session, not from a cache, not from the time they subscribed. So a change of login
  type, including one made by `frappe.db.set_value` with no hook (C22), takes effect on the
  next send. Same rule as `field_app_portal_bridge` (C21), so the product has one answer.
- A portal-only login therefore never gets a Desk-only push. An office login gets the Desk
  half and the portal half (union, one push).
- Guard: server, send job.
- Test: O subscribed, one Desk-only row → push. Set O's `user_type` to "Website User" with
  `frappe.db.set_value` (no save, no hook), write another Desk-only row → no push. Set it to
  an empty value → push (matches Desk). A login whose type is "Website User" but whose roles
  include one with desk access, without a save → no push (we follow the stored type, as Desk
  does).

**SEC-19 · Work waiting is counted as the person, at send time, and the job can do nothing else as them.** **[rev 2: new]** *(threat 3)*
- The fact: `parts(user)` uses the session's rights in several places (C23). Counting for
  X while the job runs as Administrator would count work X cannot see.
- Must be true:
  - X's work-waiting total is computed by the **same** `parts()` the bell uses, with the
    session switched to X (`frappe.set_user(X)`, C24), and switched back in a `finally`,
    for every person, even when the count raises. The parts the portal bell skips
    (`my_requests`, C25) are skipped here too, so a person is never pushed about their own
    request.
  - It runs only inside the push job, only for logins that hold a subscription row and pass
    SEC-3, never for Administrator or Guest, never from an endpoint, and the job takes no
    user from outside (it reads the subscription table).
  - While switched to X the job **only counts**: no `rows()`, no write, no queueing, no log
    line. Any write (the stored total, PRIV-3) happens after switching back.
  - The push is decided from X's count **at send time**. If X lost the right to act between
    the event and the send (role removed, approver changed, X left), X's count does not
    include it and there is no push. The event's own idea of "the approver" never decides.
  - Whatever stays stored between checks is counts only (PRIV-3): never which part, which
    document, or whose request.
- Guard: server, send job.
- Test: (1) X is the leave approver for a new request but X's read on Leave Application is
  removed before the job runs → no push; run the same job as Administrator without the
  switch and show the count would have risen (the test proves the switch matters). (2) X
  files their own leave → no push to X. (3) Force the count to raise for X; assert
  `frappe.session.user` after the job is the job's own user and the next person's count is
  still right. (4) Assert no database write happens between the switch and the switch back
  (count the write queries or wrap in a read-only check).

**SEC-20 · A flood cannot make our server call the push service once per row.** **[rev 2: new]** *(threat 6)* **⚠ DECISION D-6 for the second half**
- Why: you chose no daily limit, and that stands. But DTC shows 308 rows for one login in a
  day and 6,475 rows from one 3 am job; and one person filing many requests makes a row for
  every approver or every HR user. One outbound call per row would load the queue, may get
  our key throttled by the push service (which kills the channel for everyone), and lets
  one person make another person's phone buzz over and over.
- Must be true (the minimum for safety, drops nothing):
  - **One waiting push per person.** If a push for X is already waiting or running, new
    rows for X join it; they do not queue another. Each push still means "you have
    something new", so nothing is lost: the bell holds all of it.
  - `renotify` off (SEC-4), so a replacement while the first is on screen does not buzz.
- **⚠ DECISION D-6 (recommended, not required for safety):** at most one push per person
  per **10 minutes** `[ASSUMPTION: number is mine]`. A row inside the gap is pushed at the end
  of the gap (unless quiet hours start). It is not a daily limit and drops nothing. Without
  it, a steady stream (one row a minute) still means one buzz a minute whenever the person
  has cleared the last one.
- Guard: server, queue.
- Test: write 300 rows for one person within one minute → at most 1 captured request in that
  minute (2 if one was already in flight). With D-6 adopted: rows at minute 0 and minute 3 →
  one request at 0 and one at 10; no row is left without a push unless quiet hours began.

### Privacy
**PRIV-1 · Off by default, and only HR of that company can switch it on.** *(decision 2)* **[rev 2: unchanged]**
- Must be true: the Company switch defaults to off, on new and existing companies. Only an HR
  Manager of that company, a System Manager or Administrator can change it, on every door
  (Desk, REST, import), by the Company validate hook pattern of C11. The card's read lists
  only the caller's companies.
- Guard: server.
- Test: new company → off. HR Manager of company B saving company A's switch through REST →
  refused. HR User → refused.

**PRIV-2 · Only the person can turn it on, and turning off is as easy.** *(decision 2)* **[rev 2: unchanged]**
- Must be true: a row comes only from the person's own taps (Turn on → Continue → Chrome's
  Allow). No HR button, no import, no script, no default creates a row for anyone. The
  ask never appears at load, at sign-in or on Home (`01b` section 3). Turn off is one tap
  and deletes the row (hard delete).
- Guard: server (SEC-6: no endpoint takes a login); page (when the ask shows).
- Test: SEC-6's tests; a browser check that the ask strip is absent on first load and on Home.
- **⚠ COMPLIANCE Q-C1:** whether this is consent or a legitimate use, and whether the
  explanation sheet (v4 W-2, W-3, W-4, W-43) is enough notice now that it covers every kind,
  including Desk rows from other apps. (Nobody has turned push on yet, so there is no old
  consent to redo.) Decides: counsel. Blocks: any real
  company switching on. Not dev.

**PRIV-3 · Store only what a send needs.** **[rev 2: changed]**
- Must be true: a subscription row holds the login, the address, the time it was made and
  **(rev 2) the key id** (OPS-39: a few characters of a hash of the public key; not secret,
  not personal). The two browser keys are stored only if the library cannot send an empty
  push without them; the engineer shows this in `03`. (The standards use them to encrypt
  words; with no words they should not be needed: **inference**, not tested.) No browser
  name, user agent, IP, device name, per-row "last success" or delivery history. One time
  per company is enough for "last good send" (OPS-47; see PRIV-5 for who sees it).
- **(rev 2)** If the chosen design needs to remember state between checks, it may store,
  **per person, not per browser**, at most: **one whole number** (the last work-waiting
  total) and **one time** (when that person was last checked). Never a count per part or per
  kind, never a document or row name, never a list of what was pushed. It goes when the
  person's last subscription row goes (PRIV-7), and it is behind SEC-9's closed table rules.
  A total that stays the same while one kind falls and another rises makes no push; the
  bell still shows it. Accepted, because counts per part would record a person's role.
- Guard: server (DocType fields).
- Test: a test that lists the table's fields (and the per-person fields, if any) and fails
  on any field outside the agreed list.

**PRIV-4 · HR sees a count, never a person, never a small group.** *(decision 7)* **[rev 2: unchanged]**
- Must be true: the count is the number of **distinct people** (not browsers) with a row
  who are Active employees of that company. Only an HR Manager of that company or a System
  Manager may read it (scoped like C11). When the count is under 5, **the server returns no
  number** (hiding it in the page is not enough). No list, no split by branch, department
  or role, no per-notice push count anywhere. The sender's "reached" (`my_sent_notices`)
  stays the bell count.
- Guard: server.
- Test: 4 people subscribed → the response holds no number. One person with 5 browsers →
  counts as 1. HR of company B asking for A → refused. `my_sent_notices` output unchanged
  by push.

**PRIV-5 · "Last good send" must not tell HR whether one named person has push on.** *(decision 10; W-37, W-39)* **[rev 2: changed]** **⚠ DECISION D-1**
- The problem (unchanged): a Notice Sender can send a notice to one chosen person (C2). If
  the "last good send" time then moves, HR knows that person has push on.
- Re-judged for the wider scope: most pushes are now to **one person** (a held day, a
  waive-off, a loan step, a Desk row). So:
  - The "5 or more people in one send" rule would almost never move the time outside HR
    notices and would make W-39 mislead every day. **It is no longer workable.**
  - With many single sends all day, the time still leaks: HR sends a notice to Anita at a
    quiet moment (lunch, a Sunday) and watches it move within a minute. Background traffic
    makes it noisier, not safe. A small company has little background traffic.
- **My recommendation now:** show "last good send" **only to Alvora** (System Manager), who
  is also the natural owner of D-2 (who watches the channel). HR's card keeps the count
  (PRIV-4) and the stop-all banner. W-37 to W-39 move off the HR card or are dropped. This
  changes agreed words and layout, so it needs your yes.
- The other option, if you want HR to keep the line: keep it, and accept the leak in writing
  as residual risk R3b (named, dated).
- Fail-closed default until you decide: the server returns the time only to a System
  Manager.
- Guard: server.
- Test: as an HR Manager of the company, the card's response holds no time. As a System
  Manager, it does.

**PRIV-6 · No notification between 9 pm and 7 am, including late delivery, and no 7 am catch-up.** *(decision 6; W-10; extends OPS-19)* **[rev 2: changed]**
- Must be true: no call leaves from 9:00 pm up to 7:00 am, by the site's own time zone
  (Frappe's `now_datetime()`, OPS-19). Each push carries a TTL that ends no later than 9:00 pm
  that day, so a phone that comes online at 10 pm does not show it.
- **(rev 2) No catch-up, for every kind:** a row written or renewed during quiet hours never
  pushes later (DTC's 3 am "document expired" job: 6,475 rows, all silent). A work-waiting
  total that rose during the night does **not** push at 7 am: the check keeps the stored
  total up to date through the night without sending, or takes a fresh starting total at
  7:00 without sending. A row written at 7:00 or later (the held-day job is queued by cron
  `0 7 * * *`, `hooks.py` 943-945 at ba9ba4ad; the 06:30 data-review checks at 940 fall in
  quiet hours and stay silent) pushes as normal.
- Guard: server.
- Test: at 8:59 pm, 9:00 pm, 6:59 am and 7:00 am (pinned clock). At 8:50 pm the captured
  TTL is 600 seconds or less. A row created at 3:00 am and a work total that rose at 3:00 am
  → no request at 7:00. A held-day renewal at 7:01 → one request.

**PRIV-7 · Rows are deleted when they are no longer needed.** *(decisions 3, 12)* **[rev 2: unchanged]**
- Must be true: a row is hard-deleted on: turn off; a sign-out door (SEC-11); next-person
  clean-up (SEC-12); the push service answering "gone" (404 or 410), or "not allowed" after a
  key change; login disabled or leaver (SEC-10); key rotation (SEC-13). Rows are kept while a
  company switch is off, because W-34 promises people get notifications again when it is
  switched back on.
- Guard: server.
- Test: one test per path, each asserting 0 rows and no `Deleted Document` copy.
- **⚠ COMPLIANCE Q-C2:** counsel confirms that deleting at leaving is right and nothing more
  is owed. Until then the default is: delete. Blocks: any real company switching on.

**PRIV-8 · "Not now" leaves no name in the browser.** *(design decision 1)* **[rev 2: unchanged]**
- My answer to the designer's question: keeping "Not now" in the browser per person is
  acceptable **if** the stored key is a one-way hash of the login, not the login itself, and
  the value is only a yes. A login here is often an email address, and browser storage
  outlives sign-out, so the next person on a shared phone could read it.
- Guard: page (there is nothing on the server to guard).
- Test: browser check after "Not now": no browser storage key or value contains the login,
  the first name or the email.

---

## 8. Things in the agreed design or decisions I think need your eye

I have not changed any word. Each is for you to decide.

1. **"Last good send" can reveal one person (W-37 to W-39).** See PRIV-5. Under the wider
   scope my first fix no longer works. **The one item I still call unsafe as drawn.**
   Smallest fix: the time for Alvora only (D-1).
2. **W-12 "Sign out removes this" is true only for the portal's two sign-out doors.** It is
   not true when a session expires, on a Desk logout, when an admin ends sessions, or after
   a password change. **(rev 2)** This matters a little more now: office logins get Desk rows
   too, and they are the ones most likely to sign out from Desk. The next person's sign-in
   still cleans it up (SEC-12), and the line is fixed. My recommendation is unchanged: accept
   it as part of decision 3 (D-4).
3. ~~"HR announcements only" means any Notice Sender.~~ **Withdrawn in rev 2:** every kind
   now pushes, so who sent it no longer matters. D-5 falls away.
4. **The sheet does not say that Google's or Apple's push service carries the signal.**
   Unchanged. **(rev 2)** They now see a daily 7 am pattern for anyone with an open held day;
   still no words and no kind (SEC-4). ⚠ Q-C3.
5. **Chrome adds the site address to the lock-screen notification.** Unchanged. Residual R4.
6. **(rev 2) No daily limit is safe only with one bound that drops nothing** (SEC-20, first
   half). That half is not a limit; I treat it as required. The 10-minute gap is your call
   (D-6).
7. **(rev 2) A Desk-only push opens a page that does not list it.** A tap opens the portal's
   Notifications page (SEC-5), which shows the portal bell, not the Desk bell (C17, C20). An
   office login tapped for a "document expired" row finds nothing new there. Not a security
   risk; it may teach people to ignore the line. For the designer, not me. I did not change
   SEC-5, because a second tap target would be a second path to guard.
8. **(rev 2) For office logins "everything in the Desk bell" includes Frappe's own rows**
   (assignments, shares, mentions, energy points: C20, C26) and every other app's. That is
   your decision and it is safe with one fixed line. It is noisy: DTC's five heaviest office
   logins had about 746 rows each in 30 days. Kill criterion 7 in the brief is the guard.

The v4 words: I checked the lock-screen line only ("You have something new", twice in
`prototype-v4/index.html`, plus once inside W-4). It matches SEC-4. I did not reword
anything. W-3 v4 ("It never shows your pay, anyone's name, a reason, or what it is about") is
true under SEC-4.

---

## 9. Questions

### ⚠ COMPLIANCE, for counsel (owner of the question: you; the named compliance owner is still a TODO in `product-context.md`)

| # | Question | Blocks |
|---|---|---|
| Q-C1 | Is a push channel to an employee's own browser a consent matter or a legitimate use (DPDP s.7(i), per baseline section 2)? **(rev 2)** Is the v4 sheet (W-2 to W-4, W-43: "when something new comes to your bell, such as a notice or work waiting for you"; "It never shows your pay, anyone's name, a reason, or what it is about") enough notice for **every** kind, including Desk rows from other apps, in English only? Nobody has opted in yet, so no re-consent is owed for the scope change | Any real company switching on. Not dev |
| Q-C2 | Is the push address personal data that must be deleted when the person leaves, and is anything owed beyond deleting it (PRIV-7)? | Any real company switching on |
| Q-C3 | Must the notice name the browser's push service (Google, Apple), which receives the address and timing (now including a daily 7 am pattern during an open held day), outside India? Is it a processor for us? | Any real company switching on |
| **Q-C4 (new)** | Money (advances and loans) and discipline (grooming marks, waive-offs) now cause a phone notification. The words are one fixed line, never the kind. **Is a generic line on a lock screen, plus the fact and time of it, acceptable for these kinds, or must they be excluded or need their own opt-in?** You chose to keep them in (23 Dec). I am not a lawyer; this is for counsel | Any real company switching on with these kinds in. Not dev |

### Needs your decision

| # | Decision | Blocks | Fail-closed default meanwhile |
|---|---|---|---|
| D-1 | **(rev 2, changed)** PRIV-5: "last good send" shown to Alvora (System Manager) only (recommended), or kept on the HR card with the leak accepted in writing | The HR card; W-37 to W-39 | Time returned to System Manager only |
| D-2 | Who at Alvora watches for a dead channel (decision 10, still open). SEC-16 and W-39 depend on it | The pilot | No real company switches on |
| D-3 | Which company pilots after dev (decision 11). Before it: Q-C1 to Q-C4 answered, and its time zone read (OPS-19) | That company's switch-on | Switch stays off |
| D-4 | Section 8 item 2: accept W-12's limits as part of decision 3 | Nothing, if accepted | Accepted-as-is |
| ~~D-5~~ | Withdrawn in rev 2 (section 8 item 3) | - | - |
| **D-6 (new)** | SEC-20: also cap each person at one push per 10 minutes (nothing dropped, not a daily limit)? | SEC-20 second half | Not built; the first half (one waiting push per person) is built either way |

### Should know (for the engineer, not blocking)

- Can the chosen library send an empty push without the two browser keys? (PRIV-3)
- The exact host names of Chrome's and Apple's push services. (SEC-6, SEC-7)
- Does `/hrms-employee-next` exist on production? Its name starts with `/hrms-employee`, so
  the portal worker covers it (**inference** from how worker scope matching works). I found
  no `/logout` link in `templates/includes/ess/next/frame.html`. If people use that page,
  the spec must list its sign-out door for SEC-11.
- **(rev 2)** Does `grooming.hr_scope(user, people)` use the session anywhere? If it does,
  SEC-17's portal test must also run under `frappe.set_user(X)` (as SEC-19 does). I did not
  read `hr_scope`.
- **(rev 2)** Does any writer insert Notification Log rows with `frappe.db.bulk_insert` or SQL
  (no hook)? SEC-15 needs the trigger to see them. I grepped only `held_reminders.py`.

### The analyst's two conflicts (`02` section 17)

1. **PRIV-3's field list vs OPS-39's key id.** **Include the key id.** It is not personal and
   not secret, and it closes two real holes (production rows restored on dev; rows after a
   rotation). PRIV-3 now lists it. AC-21's field list should include it.
2. **The trigger change for SEC-2 and SEC-15** ("queued once when the notice reaches Sent, to
   the people holding a bell row for it"). For HR notices alone it was safe: same result, one
   push per person per notice, and a notice that ends Failed never pushes (fail-closed). **But
   it is now superseded.** With every kind pushing, there must be **one** path for every
   stored row (SEC-17, SEC-15). A second, notice-only path would push HR notices twice or
   need its own dedupe. My answer: **drop the notice-specific trigger**; HR notice rows go
   through the same path as every other row (they are inserted one at a time, C3). Whatever
   that path is, AC-31 and AC-34 must still hold: one push per person per notice, none
   inside the request, none for a rolled-back chunk (queue after commit).

---

## 10. What I deliberately left out, and why

| Left out | Why |
|---|---|
| A rate limit on subscribe | The 5-row cap bounds what abuse can store. A framework rate limit exists (`frappe/rate_limiter.py`) if a need appears |
| Encrypting push addresses in the table | They are useless without our private key (C15), which is not in the database |
| An audit trail of turn-on and turn-off | No decision rests on it, and it would make a per-person history, which decision 7 avoids |
| Tying a row to a session | Pushes would stop whenever a session expired, which defeats the feature |
| A Desk sign-out hook | Section 8 item 2: small benefit with fixed words; your call |
| A new CI gate or scanner | SEC-13 reuses the existing key guard; SEC-14 reuses the D4/I4 test pattern; SEC-17's parity test is an ordinary test |
| A DPIA | No profiling, no new decision about people, fixed words, opt-in. **(rev 2)** Still no DPIA in my view: the wider scope adds kinds, not a new use. If counsel asks for one (Q-C4), I write it before switch-on |
| Per-tenant keys | Decided by you (decision 5) |
| **(rev 2)** A daily limit | You said no. SEC-20's first half is a merge, not a limit |
| **(rev 2)** A guard for timing (random delay before each push) | Accepted as R7. A delay would make the product worse for a small gain; the line never says what it is |
| **(rev 2)** A guard for the 7 am held-day pattern (for example, a random minute) | Accepted as R8, same reason |
| **(rev 2)** A per-kind or per-part allow-list for office logins | You chose "everything in the Desk bell". SEC-17 keeps `for_user` and SEC-18 the office rule; that is enough for safety |
| **(rev 2)** A separate requirement for the kind leaking | Folded into SEC-4 (what is sent) and SEC-14 (what is recorded) |
| **(rev 2)** Checking the approver at event time | SEC-19 decides at send time only; a check at event time would be a second, weaker copy |

---

## 11. Labels: proven, inferred, not checked

**Proven** (read this session): C1 to C16 (22 Dec, e6b5af8e) and C17 to C26 (23 Dec,
ba9ba4ad and local Frappe 16.33.1), with file and line.

**Inferred:**
- Unsubscribing in the browser kills the address at the push service (from the Push API
  design). SEC-11's dev test settles it.
- An empty push needs no browser keys (from RFC 8291's role as payload encryption). PRIV-3
  settles it at build.
- The tenant System Manager cannot read site config through System Console Python, because
  the sandbox did not expose `frappe.conf` in my grep of `frappe/utils/safe_exec.py`. I did
  not try it.
- The existing `notices` log line (C9) is probably silent on production. Worry W1.
- **(rev 2)** A held-day renewal by `frappe.db.set_value` fires no document hook (C19), so an
  "after insert" trigger alone would miss it.
- **(rev 2)** With one tag and `renotify` off, Chrome replaces a shown notification without a
  second buzz. Needs a real phone (SEC-20 relies on it only for comfort, not safety).

**Not checked:**
- dev, production and every tenant: Frappe version, `log_level`, time zone, outbound access
  to push services, whether any tenant has System Console in use.
- Push service host names and their data terms.
- Any real phone or browser behaviour. Nothing was run in a browser.
- The prototype beyond the lock-screen words.
- **(rev 2)** `grooming.hr_scope`; every Notification Log writer outside `held_reminders.py`;
  how the DTC count classed "office" vs "portal-only" logins (if it did not use `user_type`,
  its 10/290 split may not match SEC-18); whether the waiver and leave flows limit how many
  requests one person can file; whether any job writes Notification Log rows in bulk SQL.
- **(rev 2)** C1 to C16 were not re-read at ba9ba4ad. `07` was read for eight OPS items only.

**What must exist for these controls to be observable:** a company with the switch on, at
least one subscribed test person, a notice sent by day, the dev key pair set, and outbound
access open (OPS-2). The count (PRIV-4) needs at least **5** subscribed test people before
it shows a number. **(rev 2)** SEC-17 needs one row of each of the 8 kinds (DTC had **none**
of HR notice, grooming, loan, waive-off or check-in in 30 days), a portal-only and an office
login, and one held day still open across two mornings. SEC-19 needs a test approver with a
waiting request. Until then "0 sends" on dev means nothing.

### Worries (not findings: I cannot yet write "this actor, this path, sees this data")

- **W1.** Slice 076's own send log, `frappe.logger("notices").info(...)`, likely writes
  nothing outside the dev server (C9). If anyone relies on it today, it is not there. Worth
  a separate ticket.
- **W2.** Writing "last good send" onto Company on every send may trigger Company hooks and
  cache clears. **(rev 2)** Sends are now far more frequent, so this matters more for speed;
  not a privacy risk.
- **W3 (rev 2).** Running `parts()` as each opted-in person every few minutes (if the design is
  a periodic check) is one inbox read per person per tick. A speed and load question for
  DevOps, not a privacy one, but a slow job could overlap the next tick and switch users in
  two jobs at once. Each job's switch is local to its own worker process (C24 sets
  `frappe.local`), so I do not expect a cross-over; not tested.

---

## 12. Residual risk

| # | Risk that remains | Accepted by | Date |
|---|---|---|---|
| R1 | A person who never signs out on a shared phone keeps getting the fixed line there until the next person signs in. **(rev 2)** Now for every kind | **You**, decision 3 | 22 Dec 2026 |
| R2 | Administrator and a tenant's System Manager (System Console SQL, C10) can read push addresses. Without our private key they cannot send. **(rev 2)** They can also read the per-person total (PRIV-3), which they could already work out from the same database | **Not yet accepted.** I recommend you accept | - |
| R3 | HR can learn about one person by watching the count change over time (41 becomes 42 after asking Anita) | **Not yet accepted.** Inherent in any live count. I recommend you accept | - |
| R3b (rev 2) | Only if D-1 keeps "last good send" on the HR card: HR can test whether one person has push on | **Not accepted.** Needs your written yes if you choose it | - |
| R4 | Chrome shows the site address, and so the employer, on the lock screen | **Not yet accepted.** Cannot be removed | - |
| R5 | A leaked private key lets anyone holding addresses show the fixed line under our name on every tenant in that environment, until rotation | **Not yet accepted.** Bounded by SEC-4 and SEC-5 | - |
| R6 | A dead channel is noticed only if someone watches | **Open** until D-2 names a person | - |
| R7 (rev 2) | **Timing.** A phone lights up close to the moment a colleague files a request, a mark is given or HR decides. Someone who sees both can link them. The line never says what it is; anyone near enough to see both usually knows already | **Not yet accepted.** I recommend you accept; no guard | - |
| R8 (rev 2) | **Daily pattern.** An open held day makes a push about 7 am every morning; on a shared phone the household can see something recurs. It never says what | **Not yet accepted.** Follows from your "every morning until fixed". I recommend you accept | - |
| R9 (rev 2) | The push services see when each browser gets a push, including that pattern | **Not yet accepted.** Part of Q-C3 | - |

Labels: R1 and R4 are **intentional trade-offs**; R2, R3, R5, R7, R8 and R9 are
**acceptable simplifications**; R6 is **temporary debt**, removed by D-2; R3b would be an
intentional trade-off only with your written yes. None is dangerous debt.

---

## 13. Subtract pass

I read the list again asking what could go.
- **Revision 1 removed:** a separate CSRF requirement (in SEC-6 and SEC-8); a separate
  requirement for the name on the strip (in SEC-12); a PRIV item on push-service content (it
  is SEC-4); a rate limit, audit trail, Desk hook and field encryption (section 10).
- **Revision 2 removed:** a separate PRIV item for "the kind never leaks" (folded into SEC-4
  and SEC-14); a timing guard and a 7 am jitter (R7, R8); an event-time approver check (SEC-19
  covers it at send); a per-kind allow-list for office logins; D-5 and section 8 item 3 (no
  longer meaningful). I also dropped storing a count per work part, in favour of one total
  (PRIV-3).
- **Kept:** 20 SEC and 8 PRIV. SEC-20's second half is optional and marked as your decision.
  SEC-1 and SEC-16 overlap DevOps items on purpose: each adds the test that proves the
  control.
