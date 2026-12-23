# Slice 201 - Chrome push for the portal: impact analysis and strategy

Ticket ALV-764. `/slice-build` step 1 and 2. **Analysis only. No code, no worktree, no branch, no key pair, no push, nothing changed on any bench.** I need her approval of the strategy (section 15) before I open a source file for editing.

Read on: `origin/dev` at **ba9ba4ad86316473dccc0d46723e1261a7473574** (after `git -C /Users/mac/hr-app fetch origin dev`, 23 Dec 2026). Code was read with `git show origin/dev:<path>`, never from the shared checkout's working tree (it can be stale). Frappe was read inside the container `198-bench` (image `alvoraa-app:dev-52f54cf`, Frappe v16.35.0, proven by `git describe`). The shared `hrlocal-bench` is Frappe v16.33.1 and mounts stale main, so I used it only for read-only facts about Frappe, never about our code.

Labels: **proven** = I read it or ran a read-only check this session. **inferred** = follows from what I read. **not checked** = I did not look.

---

## 0. Bad news first

1. **The work-waiting half is the expensive and risky half.** `parts(user)` takes a user but counts with the *session's* rights (proven, section 4.4). So the job must switch the session to each person. One missed `finally` and the next person is counted as the wrong person. I propose one small function that does the switch, and a test that breaks it on purpose.
2. **Her decision (e) (one stored count per kind of work) changes the spec.** Eleven acceptance criteria, one data rule, and security's PRIV-3 / SEC-19 sentence "never which part" must be re-read. Table in section 5. Security must re-check at review. I recommend storing the counts as one small JSON text keyed by part name, on the subscription row.
3. **The dependency line in `07` (OPS-31, OPS-33) is wrong on one point and I would drop the package altogether.** `alvoraa_portal/pyproject.toml` has no `dependencies` list and `deploy/Dockerfile` never reads `requirements.txt` for the portal (both proven). So a line in `requirements.txt` would **not** install in the image. And we do not need a new package: `PyJWT`, `cryptography` and `requests` are Frappe's own dependencies (proven in `apps/frappe/pyproject.toml`, lines 19, 39, 70) and are installed in the image (proven by `pip list`). A body-less web push is one signed header and one HTTP POST. Details and the fallback in section 4.9.
4. **Two places where a person can miss a push, both by her own rules:** a row written at about 8:52 to 8:59 pm whose check lands after 9 pm; and work that arrives between 7:00 am and the first check of the day. Both stay in the bell. Section 12.
5. **Two existing paths write an Error Log row while the session is switched** (`inbox_api.py` lines 1240 and 1283: loan reminders and joiners, only when that part fails). SEC-19 says "no writes while switched". I cannot make that fully true without editing `inbox_api.py`, which I do not want to do. Section 4.4.
6. **Nothing can be proven about a real phone, a real push service or a real key until she creates a key pair.** Section 10.

---

## 1. What the slice is, and the rung of the ladder

Everything that reaches a person's bell also reaches their phone (Chrome on Android and desktop, and the portal on a home screen) when the portal is closed. The phone shows one fixed line, "Alvora / You have something new". A tap opens Notifications. Opt-in per person per browser; per-company switch, off by default; quiet hours 9 pm to 7 am; no daily limit; at most one push per person per check.

**Ladder (`no-over-engineering.md`).**

| Rung | Verdict |
|---|---|
| Already there | No. Frappe's own push relay is for the Frappe mobile app (`hrms/frontend/.../pushNotifications.js`); decision 4 says not that route. No push code exists in `alvoraa_portal`, `alvoraa_goals`, `deploy`, `.github`, `scripts` (grep of `origin/dev`: empty for "push subscription", "webpush", "vapid"; **an empty result is not a finding on its own, but the grep covered the whole of those five folders**). |
| Configuration | No. Nothing in Frappe sends a browser push to a portal page. |
| Customisation | **Used for the switch:** one Check custom field on `Company`, same method as `goal_checkins.FIELDS` and `held_day.FIELDS`. |
| New code | **Used for the check, the sender, the shared filter, the endpoints, the worker and the page strip.** |
| New DocType | **One, and closed to every role.** A person has up to 5 browsers and `User` holds one value per field. |
| New app | No. |

**No new package, no new table beyond that one DocType, no hook on the writers, no new queue, no cache that matters for correctness.**

---

## 2. Functional impact

### 2.1 Cross-module reach

| Module | Reach | Label |
|---|---|---|
| `alvoraa_portal` | All the new work. Edits to `notices.py`, `field_app_pwa.py`, `hooks.py`, `translations/en.csv`, `subscription.py`, `held_day.py` (read only, reused), `portal.js`, `notifications.html`, `org-settings.html`, `frame.html`, `hrms-employee.html` (read only, see 2.3) | proven |
| `alvoraa_goals` | Read only, through `inbox_api.parts()` (the `goal_updates` part reads goals scope). Nothing written | proven (inferred for the goals scope) |
| `hrms` | Read only: `Employee`, `permitted_companies()` (`hrms.alvoraa_hr_core.access`, called in `held_day._may_change_settings`). Nothing written. The repo's vendored `hrms/` tree is **not edited** | proven |
| `erpnext` | `Company` gets two custom fields. Nothing else | proven |
| `frappe` | Read only: `Notification Log`, `User.user_type`, `frappe.set_user`, `frappe.config.get_site_config`, `frappe.enqueue`, `frappe.db.set_value`. **No Frappe file edited** | proven |
| `alvox_compensation` | None. The CLAUDE.md name does not exist as a folder in `origin/dev` (the folders are `alvoraa_goals`, `alvoraa_portal`, `hrms`); I did not look for it elsewhere | proven (folder list) |

### 2.2 Every function I change, and every caller (counts)

| Change | Callers found | How I counted |
|---|---|---|
| `notices.notices_feed` loses its middle block into a new module function (same calls, same order). **Signature and return value unchanged.** | **Python outside tests: 0** (only its own definition). **JS: 4 calls** in `portal.js` (`gpFetch(HM_NT + "notices_feed", ...)` at lines 9795, 9855, 9903, 9996 of origin/dev). **Tests: 12 files** (`test_notices_076`, `test_announcements_076`, `test_held_qa_104`, `test_held_reminders_104`, `test_held_statement_ceiling_104`, `test_leaver_report_089`, `test_advance_na_095`, `test_goal_checkins`, `measure_076`, plus the JS tests `portal_home_076_test.js`, `portal_expense_birthdays_076_test.js` and others). | `git grep -n notices_feed origin/dev -- . ':!docs'`. The bare word, not a quoted name, so strings built with `HM_NT +` are caught |
| `field_app_pwa._PORTAL_SERVICE_WORKER` (the string) gets a `push` and a `notificationclick` handler | **3 references** in `field_app_pwa.py`, **4** in `tests/test_portal_pwa_062.py`, **2** in `www/hrms-employee.html` (registers it). The test forbids the words `caches`, `cache.put`, `respondWith`, `CacheStorage` in the body (proven, line 280). **My handlers must not use any of them** | `git grep -c` on the bare names |
| `hooks.py`: one line in `doc_events["Company"]["validate"]` (the guard for the new switch) and one in `scheduler_events["cron"]["*/5 * * * *"]` (the check) | `hooks.py` is a hot file (rule: add at list ends, never reorder). `"*/5 * * * *"` already exists with `ai_leads.intake.sweep` (proven), so I **add a second name to that list**, not a second key | read |
| `inbox_api.parts(user=None)` | **I do not change it.** Callers outside tests: 2 (`get_nav_counts` line 1439, `get_inbox` line 1510). I add a third (the check), read only | `git grep -E "(^|[^_a-z.])parts\("` |
| `subscription.py` `TENANT_DOCTYPES` and `translations/en.csv` | Add one name to each list. Both lists are read by CI (`test_invoicing`; lint brand check) | read; memory note `new-doctype-needs-two-registrations` |

### 2.3 Personas

| Persona | What changes |
|---|---|
| Employee (portal-only login) | A strip on Notifications. If they turn it on: a push for the 8 saved kinds and their waiting work. **Never** a push for a Desk-only row (DTC: 290 such people, 693 rows in 30 days) |
| Line manager | Same, plus approvals and check-in replies counted as them |
| HR Manager | Switch per company, head-count (hidden under 5), night hint when sending. **No "last good send" on their card** (decision d) |
| Notice Sender | Night hint under "When". Gets no per-notice push count |
| CXO | Same as manager; the bell counts **kinds** (1 to 5), the push follows the part rule (section 5, row AC-147) |
| Office login (can open Desk) | Also pushed for any row in their Desk bell. A tap lands on Notifications, which may not list it (decision f, accepted for the dev pilot) |
| Alvora staff (System Manager) | Stop-all key, "last good send" per company. They can already read addresses by SQL (residual risk R2) |

### 2.4 HRMS domains touched as **sources** (no data in them changes)

Leaves, expense claims, attendance (held days, corrections, waive-offs), appraisals and goals (check-ins, KPI updates), payroll-adjacent loans and advances, org structure (joiners, reporting line, company), policies, documents, grooming. **Nothing is written to any of them. The check reads counts and row ownership only.**

---

## 3. What I read (and did not)

Read: `00-decisions.md` (all), `02-functional-spec-v2.md` sections 1 to 7 (user stories, data model, permission matrix, ACs A to S), 11 (words), 14 to 15 (headings and open decisions); `01c` revision 2 (SEC-17 to SEC-20 and PRIV list in full, the rest by heading and summary), `07` OPS-31 to OPS-33 and OPS-52 to OPS-57 in full and the rest by title; `01b` sections 4 to 6; `.claude/context/parallel-work.md` (headings and bench section), `nfr-budget.md` (head), `CLAUDE.md`.
**Not read in full:** `01-product-brief-v2.md`, `01a`, `handoff-contract.md`, `definition-of-ready-done.md`, `change-process.md`, `frappe-conventions.md`, `verify-before-you-say-it.md`, `no-over-engineering.md` (the last three are quoted in `CLAUDE.md`, which I read in full, so their rules are applied; the files themselves I did not open). **nfr-budget.md numbers:** I read its first section only; budgets I quote below come from the spec and `07`, not from that file. **Not checked.**
Code read at ba9ba4ad: `notices.py` (all), `inbox_api.py` (`PARTS`, `_Who`, `_count_rows`, `_may_read`, `_has_doctype`, `_part_leave_approvals`, `parts`, `get_nav_counts`), `held_reminders.py` (`enqueue_daily`, `_put`, `run_company`), `held_day.py` (settings, guard, `_may_change_settings`), `goal_checkins.py` (`FIELDS`, guard), `field_app_pwa.py` (worker and routes), `field_app_portal_bridge.login_may_open_my_hr`, `hooks.py` (`scheduler_events`, Company events, `after_migrate`), `subscription.py` (`TENANT_DOCTYPES`), `en.csv` (format), `Dockerfile`, portal `pyproject.toml` and `requirements.txt`, `portal.js` (`ntWorkOwed`, notifications block comment), `notifications.html`, `frame.html` sign-out links, `www/hrms-employee.html` worker registration, `test_portal_pwa_062.py`, `test_held_statement_ceiling_104.py`, `test_notices_076.py:187`.
Frappe read in `198-bench`: `set_user`, `get_site_config`, `create_job_id`, `db.set_value` clear-cache lines, `now_datetime`, `DEFAULT_SCHEDULER_TICK`, `enqueue` signature.
**Not read:** `grooming._readable`, `goal_checkins.is_checkin_notice`, `advance_loans.is_notice_text` (the shared filter calls them unchanged); the writers' bodies; `announcements.py`; `org-settings.html` beyond its card ids.

---

## 4. The approach

### 4.1 Files and what each change is

| File | Change | Rung |
|---|---|---|
| NEW `alvoraa_portal/alvoraa_portal/doctype/<push subscription>/` (json, py, `__init__`) | The closed store. Working name "Alvoraa Push Subscription" (a name I propose; no such name exists in the repo, proven by grep) | new DocType |
| NEW `alvoraa_portal/alvoraa_portal/web_push.py` | Everything server-side except the shared filter: the Company fields, the guard, the state/subscribe/unsubscribe endpoints, the HR card read and save, the check, the sender, the log line | new code |
| `alvoraa_portal/alvoraa_portal/notices.py` | Move the filter block out of `notices_feed` into `bell_rows(user, rows, open_alerts)` (name proposed). `notices_feed` calls it | refactor, no behaviour change |
| `alvoraa_portal/alvoraa_portal/field_app_pwa.py` | Add `push` and `notificationclick` handlers to `_PORTAL_SERVICE_WORKER` | edit |
| `alvoraa_portal/alvoraa_portal/hooks.py` | Add the Company validate guard; add the check to the `*/5` cron list; add `after_migrate` call for the Company fields (same pattern as `goal_checkins.FIELDS` and `create_custom_fields`) | hot file, list ends only |
| `alvoraa_portal/alvoraa_portal/subscription.py`, `translations/en.csv` | The two registrations | edit |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | One new block (prefix, e.g. `wp`) at the end of the notifications section: the strip, the explain sheet, On, quiet line, blocked, unsupported, iPhone, off, in-app; first-load clean-up of another person's address; a sign-out call; the HR card paint and the night hint. **portal.js is edited by 3 other worktrees right now** (section 13) | hot file, own block |
| `alvoraa_portal/alvoraa_portal/templates/includes/ess/parts/notifications.html` | One empty `<div id=...>` for the strip (this file holds no Jinja; words come from `drT()`) | edit |
| `alvoraa_portal/alvoraa_portal/templates/includes/ess/parts/org-settings.html` | One card (hidden by default, same shape as `org-held-card`) | edit |
| `alvoraa_portal/alvoraa_portal/templates/includes/ess/frame.html` | Two sign-out links (lines 217 and 243 of origin/dev) call the clean-up before leaving | edit |
| NEW tests | Section 9 | |
| NEW `scripts/` one-file key maker, **only if she says so** | Section 10 | optional |

`hrms-employee.html` is **not** edited: the worker is already registered there (proven, lines 104 to 111). It is the busiest file in the repo, so this saves a hot-file clash.

### 4.2 The DocType (fields, all of them)

Name is the SHA-256 of the address (set in `autoname`), so the address is unique with no second column and "this browser, a different person" is one lookup.

| Field | Type | Note |
|---|---|---|
| user | Link to User | required. Always the session user on write |
| endpoint | Small Text | the push address. A bearer capability, so no role can read it |
| key_id | Data | first 8 characters of a hash of the public key (OPS-39). Not secret |
| last_pushed | Datetime | the creation time of the newest row pushed to this person. Empty means "baseline" |
| work_counts | Small Text | one small JSON: `{part key: count}` for the 11 pushed parts. Decision (e). Empty means baseline |
| (standard) creation | automatic | to drop the oldest of 5 |

Settings: **no permission rows** (no Desk list, report, export, REST read), change tracking off, not in global search, hard delete only (no `Deleted Document` row). State per person lives on the person's rows: one `UPDATE ... WHERE user = X` writes the same value to all of up to 5 rows; the check reads the first non-empty one, so a new browser inherits. When the last row goes, the state goes (AC-159). **No browser keys are stored** (the push has no body). **Not checked:** that `autoname` by hash works with Frappe's `name` length limit (SHA-256 hex is 64 characters, the limit is 140: inferred).

### 4.3 `Company` fields and config keys

| Item | Where | Notes |
|---|---|---|
| Push switch (Check, default 0) | Company custom field | Guard = a copy of `goal_checkins.guard_company_settings` (proven shape): only HR Manager of that company, System Manager or Administrator, via `held_day._may_change_settings`. Added in `hooks.py` validate list |
| Last good send (Datetime, read-only) | Company custom field | Written by `frappe.db.set_value(..., update_modified=False)`. **Proven** (Frappe `database.py` lines 993 and 996): `set_value` clears that one Company's document cache, nothing else. No `validate` hook, no `on_update`, no site-wide cache wipe. Written at most once per 30 minutes per company (OPS-61). Read by the System Manager line |
| Private key, public key, contact (`sub`), stop-all | `site_config.json` or `common_site_config.json` | Names to be chosen by me; not typed here because they do not exist yet. **Read with `frappe.config.get_site_config()`** (re-reads the files; `cached=False` is the default, proven at `config.py:14`), because `frappe.conf` is fixed when a job starts and could not see stop-all set mid-run |
| Time zone | System Settings (site) | `frappe.utils.now_datetime()` is "system timezone" (proven, `data.py:372`). Both quiet-hour clocks use it. Release check AC-R4 reads it on dev and the pilot tenant |

Custom fields are made the way `goal_checkins.py` line 89 does it (`create_custom_fields(FIELDS)`), called from `after_migrate`, so existing tenants get them. **Not checked:** which of the two precedents (`held_day.FIELDS` is applied from a different place) runs on a *new* tenant; I will read `baseline` and the call sites of `held_day.FIELDS` before I write the line.

### 4.4 The scheduled check and the job

**Entry.** One name added to the existing `"*/5 * * * *"` cron list (proven to exist). It only queues; it takes no arguments.

```
enqueue_check():     # cron entry, default queue
  if stop-all set or private key missing: log one "stopped" line; return
  if no subscriber in a switched-on company (Redis flag, 10 min):  return   # zero SQL
  frappe.enqueue(RUN, queue="long", timeout=300, job_id="web-push-check", deduplicate=True)
```

`job_id` is site-namespaced by Frappe (`create_job_id`: `f"{site}||{job_id}"`, proven), so three tenants on one bench do not block each other, and one site cannot run two checks at once. The flag is deleted on subscribe, unsubscribe, sign-out, and a Company switch change; if the cache is flushed, one query rebuilds it and **nothing is sent** (a flush only costs one query).

**The run** (job on queue `long`, as the announcements job does; the `long` worker runs one job at a time and also carries provisioning, so I bound it: normal run at most 60 s, hard stop 240 s, job timeout 300 s):

1. Re-read stop-all and the clock. Night (21:00:00 to 06:59:59) -> end. Nothing is counted at night.
2. Load subscribers in switched-on companies, 200 people per chunk. Between chunks: re-read stop-all and the clock.
3. For each person, **re-check at send time** (SEC-3): login enabled; every Active Employee record of the login is in a switched-on company; key id equals the current key's; endpoint host is on the allow-list. Fail -> skip (a bad address row is deleted).
4. **Stored half.** One grouped read per chunk of unread `Notification Log` rows with `creation` in the last 10 minutes (hard cap 30), `creation` from 07:00:00 to 20:59:59 and newer than the person's `last_pushed`. Portal-only logins: only the 8 `NOTICE_DOCTYPES`, then the shared filter (4.5). Office logins (SEC-18: `User.user_type` != "Website User", read from the table at each send): every row for them, plus the shared filter result for the portal kinds. Indexes on `for_user` and `creation` exist (proven by `show index` on the local bench).
5. **Work half.** Count as the person (4.6). Compare each part with `work_counts`. A part that is higher -> a rise. A fall is stored silently. A part missing from the JSON -> baseline for that part, no push.
6. If either half has something new: **one** push for the person, one request to each of up to 5 browsers. Same body (none), same headers, same tag for every kind. TTL = min(2 hours, time left before 21:00). Batches of 50, serial, connect timeout 3 s, read 5 s, redirects off.
7. Results: 2xx counted sent; 404 or 410 delete that row; 429 end this run's sends; 5xx or timeout one retry after min(Retry-After, 10 s) then counted failed; 400/401/403 keep the row, counted rejected. 10 attempts and no 2xx -> stop and write one warning line.
8. After switching back, write `last_pushed` and `work_counts` (one `UPDATE` per person, `update_modified=False`), and `Company.last good send` at most once per 30 minutes per company.
9. One log line per check (counts only: companies, people, pushed, skipped for night, skipped for key id, gone, failed, rejected, 2xx, seconds, "stopped" or "ran out of time"). **No address, login, text, document type, row name or per-kind count.** A check that looked at nobody writes no line. I keep the per-batch line off (section 14, subtract pass). The logger must be raised to INFO the way `held_reminders` does (proven in its first lines: Frappe starts loggers at ERROR in our images, so a bare `.info()` is dropped).

**First run for a new subscriber:** empty `last_pushed` and empty `work_counts` -> set both to now / current counts, push nothing (AC-109). A cache flush, a restore or a subscribe therefore never pushes old things.

### 4.5 The shared "would your bell show this?" function (SEC-17)

Today the filter is **inside** `notices_feed` (proven, `notices.py` lines 118 to 150): a list of per-kind tests and **one** `grooming._readable(user, rows)` call. The two reads before it use `frappe.get_list` with `for_user` named explicitly, so they are correct whoever the session is.

Proposed cut (no behaviour change):

```
def bell_rows(user, rows, open_alerts):
    # exactly the lines now between "capped = ..." and "shown = ...":
    #   leaver = _leaver_lines(user)
    #   the five per-kind list filters (LEAVER, ADVANCE, HELD, CHECKIN, WAIVER)
    #   alerts / gate / allowed = grooming._readable(user, gate)
    #   shown = [...]
    return shown, leaver, allowed
```

`notices_feed` becomes: the two reads, `shown, leaver, allowed = bell_rows(...)`, then everything after, untouched. The push calls the same `bell_rows(person, candidate_rows, open_alerts)` with rows read by `frappe.get_all` and an explicit `for_user`. **One filter, two callers.**

**Proof the page does not change:**
1. Measure `notices_feed` statements **before** the move (seed from `test_notices_076._more_notices`, spy `_Spy`) and **after**; they must be equal. The page's own ceiling is **14** (`test_notices_076.py:187`, proven). I expect the count to be identical because the calls and their order do not change; I will not claim it until measured.
2. Run the 12 test files that call `notices_feed` (2.2), plus `test_held_statement_ceiling_104` (5 and 6), **before** the refactor to record green, **after** to compare.
3. Parity test (AC-131): for 20 mixed unread rows the pushable set equals `notices_feed(see_all=1)` unread for that person. Then **break it on purpose**: copy one filter into the push instead of the shared function, change the shared one, watch the parity test fail, restore.
4. Commit the refactor **on its own, first**, with no push code, so a revert is one commit.

Known limit (inferred): `notices_feed` reads at most `READ_CAP = 100` rows; the push does not need that cap. A person with more than 100 rows is still pushed for a new one. The bell would show the new one too (newest first). Not tested.

### 4.6 Counting waiting work as the person (SEC-19)

**What `parts()` really does (proven by reading).** `parts(user)` builds `_Who(user)` (the Employee is found for that user) and the filters name `who.user`. But the counters call `frappe.get_list(...)` (`_count_rows`, line 422), `frappe.has_permission(d, "read")` (`_may_read`, line 296) and `_may_review()` (line 1482), and these use the **session** user. So `parts("ravi")` run as Administrator counts with Administrator's permissions. `parts()` has 2 callers outside tests (both in the person's own session).

**How the session is switched and restored.**

```
def count_as(person):
    original = frappe.session.user          # e.g. Administrator, the job's user
    frappe.set_user(person)
    try:
        built, _ = inbox_api.parts()        # the same call the bell makes, no argument
        return {p.key: p.count() for p in built if p.key != "my_requests"}
    finally:
        frappe.set_user(original)
```

Proven about `set_user` (Frappe 16.35): it sets `session.user` and `session.sid`, empties `local.cache`, `form_dict`, `session.data`, `role_permissions`, `user_perms`. It **does not** touch `frappe.db`, locks or flags. After restore, `session.sid` is the user name, not the old sid: harmless in a job (no session). The cache reset also means each person's counts do not inherit the last person's request-local cache (good; costs some repeated lookups).

**Never while switched:** any write; any `frappe.enqueue`; any outbound call; any log line; any `frappe.db.set_value` (it would stamp `modified_by` with the person). Only the one function above runs switched; the rest runs as the job's user. Never for `Administrator` or `Guest`; never from an endpoint; the job takes no argument. A test stubs `parts` to raise for one person and asserts the session is restored and the next person's count is right (AC-150).

**The exception I cannot remove:** `inbox_api.py` lines 1240 and 1283 call `frappe.log_error(...)` when the loan-reminder or joiner part fails. Run switched, that writes an Error Log row owned by the person. It happens only on a failure that today already writes the same row from the person's own bell. I recommend **leaving it** and writing AC-150 as "no write except those two existing error paths". Editing `inbox_api.py` to pass a flag would touch a file I need not touch. **Needs her / security's yes.**

**What `parts()` costs.** `07` measured 11 to 25 statements and 14 to 88 ms per person on the *old* 7-part local bench and estimated 20 to 45 statements for 12 parts. **Not measured on `origin/dev`.** I will measure on my own stack (section 10) before any pilot. Budget: 300 people about 30 s per check (OPS-57); acceptable to 300 per site, review at 500, not beyond 1,000.

`documents` part: counts 0 with no query unless the daily chase is on (read in `PARTS` comment, spec AC-140). `my_requests` is excluded (decision c, and the bell's own `NT_SKIP`).

### 4.7 Held-day renewal

`held_reminders._put` renews a returning person's row by `frappe.db.set_value("Notification Log", ..., {"read": 0, "creation": now, "modified": now}, update_modified=False)` (proven, lines 288 to 299). It is a direct database write, so **no document event fires** and a hook on `Notification Log` would never see it. That is the reason for a check instead of a hook. Because the check reads `creation` (not `modified`) and the renewal moves `creation` to now and `read` to 0, the row is new again each morning. The 07:00 job commits per chunk of 200; the first check after 07:00:00 (about 07:05 to 07:08 on production) pushes it once. A second run of the 07:00 job the same day writes nothing (`"kept"` branch, proven). On the morning after the day is fixed the row is deleted/read, so nothing. Test over 3 pinned days (AC-130).

**Shape of the DTC morning:** 179 people with an open held day -> at most 179 pushes, each one request per browser; ~7 minutes at 0.3 s per send if all were opted in (an estimate from `07`, not measured).

### 4.8 Quiet hours, 07:00 and 21:00

Both clocks are site time. A push is possible only if **the row's creation** and **the check's time** are each from 07:00:00 to 20:59:59 (inclusive start, exclusive end). Tested at 06:59:59, 07:00:00, 20:59:59, 21:00:00 for each clock (AC-53). A row at 20:58 swept at 21:03 sends nothing. TTL caps at the time left before 21:00 so a phone that comes online at 8 am does not get an 8:50 pm push (AC-55). **No catch-up for rows or work.** For the work half: nothing is counted at night; the first check after 07:00 stores starting counts and pushes nothing for them. This absorbs real arrivals from 07:00 to that first check (section 12, gap 2).

### 4.9 The sender and the dependency

**Recommendation: no new package.** A push with no body needs: a JWT (ES256) signed with our private key with claims `aud` (the push service's origin), `exp` (at most 24 h), `sub` (the contact); and the headers `Authorization: vapid t=<jwt>, k=<public key>`, `TTL`, `Content-Length: 0` (`Urgency` and `Topic` optional). PyJWT with `cryptography` signs ES256 (`has_crypto` is **True** on both benches: proven). `requests` posts. About 40 lines, one function, one unit test that verifies the signature with the public key and the claims.

| Option | Adds | Verdict |
|---|---|---|
| **Own ~40 lines on PyJWT + cryptography + requests** | Nothing to install. All three are Frappe's own dependencies (proven) | **Recommended** (rung: already there) |
| `py-vapid==1.9.6` (OPS-31) | 1 package, needs `cryptography>=46`; and **the install route does not exist** (proven: portal `pyproject.toml` has no `dependencies`; Dockerfile has no `-r requirements.txt`). I would have to edit the Dockerfile and CI. How `anthropic` (listed in `requirements.txt`) got into the dev image: **not checked** | Reject unless the real phone test fails |
| `pywebpush==2.5.0` (OPS-32) | 11 packages incl. `aiohttp`, which we do not use | Fallback only |

**Risk of my choice:** we own a small piece of crypto glue and it cannot be fully proven without a real push service. **Mitigation:** the signature test; the claim test; and AC-R5 on a real Chrome. If the real service refuses our header, the fallback is a one-file swap behind the same function. **I ask for her yes on this** because `07` OPS-31 recommended `py-vapid` and security accepted that.

The key pair is made with the same `cryptography` library in a six-line script; I will not run it (section 10).

### 4.10 Endpoints (all `@frappe.whitelist(methods=["POST"])` except state)

`state`, `subscribe`, `unsubscribe`, `hr_card`, `hr_save` (names proposed). Each: refuse Guest; use `frappe.session.user` only (the body never names a person); rate-limit through the repo's wrapper `_limited(SELF_KEY, "user", limit=...)` (proven in `field_app_limits.py` and used by `notices.mark_all_seen`); `subscribe` refuses http, IP hosts, ports, userinfo, long values and hosts not on the allow-list (hosts read from the first real dev rows, never from memory, AC-15), refuses a person with no Active Employee in a switched-on company, drops the oldest of 5, takes over an address held by another login (AC-16). `unsubscribe` answers the same for "exists" and "does not". `state` answers "mine" only for the caller's own address, with first name only, the company switch and the **public** key. HR card: count of distinct people for companies in `permitted_companies()`, returns **no number under 5**; last good send **only if the caller is System Manager or Administrator** (decision d; AC-160).

### 4.11 The service worker

Add to `_PORTAL_SERVICE_WORKER` two listeners: `push` (always calls `showNotification("Alvora", {body: "You have something new", tag: <one constant>, renotify: false})`, never reads `event.data`) and `notificationclick` (closes the notification, focuses an open `/hrms-employee` tab or opens `/hrms-employee#notifications`, a constant). **Scope and headers unchanged**: `Service-Worker-Allowed: /hrms-employee`; `Cache-Control: no-cache, no-store, must-revalidate` (proven at `field_app_pwa.py:426-427`). No `caches`, `respondWith`, `CacheStorage` (the existing test forbids them). The `/checkin` worker is untouched (AC-29). The old worker already calls `skipWaiting()` and `clients.claim()` (proven), so a phone gets the new worker on its next visit (AC-30; checked on a real phone, not proven).

### 4.12 The portal page

- **Strip** (62 px on a 360 x 740 phone, her limit of 10 %), explain sheet, On, quiet line, blocked, unsupported, iPhone, off, in-app: all from `prototype-v4`, every word from table W-1 to W-46 through `drT()`. No change to a word or layout without her yes (decision, design gate).
- **State in the browser:** "Not now" flag, named by a one-way hash of the login (PRIV-8). **Conflict I must flag:** the notifications block comment in `portal.js` says "Nothing on this page is written to localStorage ... 441 DTC staff logins share factory handsets" (proven). The "Not now" flag is a new localStorage write. It holds only a hash and a flag, and the design (decision 1) and PRIV-8 allow it. I will update that comment in the same change and check no test pins the old sentence (the tests that mention `localStorage` are joiner tests, proven by grep; none is about this page).
- **First load:** if this browser holds an address that is not the signed-in person's (state says "not mine"), delete it silently (decision 4).
- **Sign-out:** both links (`frame.html` lines 217 and 243) call unsubscribe (fire-and-forget, `keepalive`) and then go to `/logout`. A failure never blocks sign-out (the file's own comment says sign-out must not be the thing that fails).
- **HR card** in Org Settings: switch, count (W-35, W-36), stop-all banner (W-40), night hint in Send a notice (W-41, W-42). **System Manager line** for "last good send" (W-37 to W-39): **this is the small redraw she has not seen** (decision d). I will build the line for System Manager only and **not** draw it for HR; the redraw needs her yes before I build that part.
- In the Alvora phone app (`mobile/field-app`) nothing is drawn (decision 6). Push inside that app is out of scope.

---

## 5. What decision (e) changes in the spec

Her decision (e): **one stored count per kind of work.** Spec v2 default was one whole number, security's preference. I build to hers: `work_counts` JSON on the subscription row, keys are the part names in `PARTS`.

| Where | Spec v2 says | Becomes |
|---|---|---|
| §5.2 / AC-21 field list | "one whole number (or per-part if D e picks it)" | field list includes **`work_counts` (one JSON text)** and **no** other counter. The test fails on any other new field |
| AC-145 (default) | Ravi: 1 leave + 1 expense, leave decided, shift request arrives -> figure 2 again, **no push** | **Flips.** Shift part rose 0 to 1 -> **one push**. AC-145 is deleted |
| AC-146 (optional) | "only if she picks per part" | **Becomes the rule**: a fall in one part never cancels a rise in another |
| AC-147 CXO | "one figure the rows total" | The check uses the same rule as everyone: **any part's count up -> one push**. This means a CXO is pushed when a 4th leave request arrives even though the bell's badge (kinds, 1 to 5) did not change. I recommend that (one rule, nothing missed); the other option is "push when a kind turns on". **She may want to choose; default is one rule** |
| AC-109, AC-151, AC-158 (baselines) | one starting figure | a starting count **per part**; a part missing from the JSON is a baseline for that part |
| AC-159 | state goes with the person's last row | unchanged; the JSON goes with it |
| §6 negative case, §14 data table, §5.1 "never stored" | "no count per kind or per part" | **Now stored** (closed table). **Still never in a log, job argument, Error Log or reply** (AC-49, AC-50 unchanged) |
| 01c PRIV-3, SEC-19 last bullet, section 2 inventory | "never which part" | **security must re-check.** What it reveals: a stored `waiver_requests` or `loan_reminders` count above 0 hints the person holds that approver or HR role. A database reader can already read `Has Role` and the requests themselves, so the stored counts add nothing they cannot already derive (inferred; R2 already accepts that they can read the per-person total). Stored with part names, not positions, so a new part cannot silently shift a count |
| OPS-63 (9), OPS-41 | already says per part | unchanged |

Eleven ACs affected: 21, 109, 145, 146, 147, 151, 158, plus the data rows above. I will rewrite them in `03-implementation-notes.md` and mark them in the test file; **I will not edit the spec.**

---

## 6. Verdict on the seven non-functional dimensions

Numbers are targets or estimates; **none is measured on `origin/dev` yet.**

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **neutral for the portal, degrades the `long` worker (bounded)** | Page: unchanged (the filter move adds no statement; to be measured, ceiling 14). Two new small portal calls (`state`, strip paint) on the Notifications page only. Worker: a check costs 0 statements with no subscribers; about 30 statements per opted-in person per check (estimate), 30 s at 300 people, 60 s normal run, 240 s hard stop. **Degrades:** `worker-long` is one job at a time and also carries provisioning (OPS-26). Mitigation: dedupe, the 240 s stop, the 300-person ceiling, the timed run AC-R14 |
| Security | **improves the channel's safety only by what is built; adds a new outbound path** | New outbound call to push hosts only (allow-list, redirects off, timeouts). Closed DocType. Session switch is the sharpest edge (4.6). Key only in config. Fixed line never varies by kind |
| Reliability | **neutral** | A failed push never breaks the action that caused it (nothing is called inside a request). Stop-all and per-company switch are the rollback. Bounded retry once; 429 ends the run; a dead channel is logged. The check is safe to run twice (dedupe by job id and `last_pushed`) |
| Scalability | **neutral to slightly degrades** | Cost grows with opted-in people, not with employees or with rows. Ceiling stated: about 300 per site comfortable, review 500, no more than 1,000. The 6,475-row bulk shape costs one grouped read and 0 pushes at night |
| Maintainability | **improves one thing, adds one thing** | **Improves:** one filter used by the page and the push (no copy to drift). **Adds:** about 40 lines of VAPID glue we own; one DocType; one module. Fewer moving parts than a hook on 15 writers (OPS-52 counted 15) |
| Data integrity | **neutral** | Two per-person values written after the work, `UPDATE` by user so all browsers agree. Stale-cache risk only in the "any subscriber?" flag, which can only cause a skipped check or one extra query, never a wrong push. The same-person two-rows commit-lag case can miss one push (section 12, gap 3) |
| Compliance / privacy | **degrades in one named way, controlled** | New data: an address, a key id, a time and a count JSON per person (closed table). Timing leak R7 and daily pattern R8 are inherent and need her written yes. The line never carries a kind. Counsel questions Q-C1 to Q-C4 are open and must be answered before any real company |

---

## 7. Consequences nobody asked about

- **Cache keys.** One: the "any subscriber in a switched-on company" flag (Redis, 10 minutes). **Invalidation:** deleted on subscribe, unsubscribe, sign-out clean-up and a Company switch change (the guard hook). A flush costs one query and sends nothing. **No cache holds a person's counts or `last_pushed`; they live in the database**, so a deploy's `clear-cache` changes nothing (OPS-56 (4)).
- **Company hooks.** Writing "last good send" with `db.set_value` clears only that Company's document cache (proven), fires no document hook, and is written at most once per 30 minutes per company. It does **not** go through `Company.save()`, so it cannot trigger the Employee-style site-wide cache wipe the memory note describes (that wipe came from an `Employee` save). **Not checked on a Company:** what else reads the Company document cache on the portal frame (ALV-592 cached the company read); the change is one field on a cache that is rebuilt on the next read, so I expect no effect and will measure the frame's statement count before and after on my stack.
- **`Company` is a shared DocType for every tenant.** Two fields. `after_migrate` creates them on every tenant, so the migration rehearsal per `REHEARSAL.md` is required before any real company (AC-R10).
- **A restore.** Rows made with another environment's key carry another key id and are never sent to (AC-39). A restore onto dev must not bring production's site config; the runbook gets two lines (AC-R7). Counts and `last_pushed` restored from an old backup may be old: a *restored* `last_pushed` older than 30 minutes only means the 30-minute look-back decides, so nothing old is pushed (AC-115).
- **A tenant with the switch off must cost almost nothing.** The cron entry reads the config, then the Redis flag. No flag, no SQL. If the flag is cold, one query. Tested with a statement counter (AC-108).
- **Three tenants on one bench share workers and one key pair per environment** (decision 5, OPS-7). A subscription made on one tenant is tied to the key, not the site; the DocType is per site. Dedupe is per site. A 429 from the push service for one tenant's burst can slow the others' pushes for a few minutes, because they share our key and our server address: accepted by design (one key per environment).
- **Scheduler timing.** `*/5` on production runs every 4 to 8 minutes (the production tick is 4 minutes by default, per the memory note of Sep; **production not re-checked**); dev ticks every 60 s. Accepted by her (decision a).
- **Time zone drift.** If a tenant's System Settings time zone differs from the container's, "07:00" moves. AC-R4 reads both on dev and the pilot tenant.
- **nginx.** No change (OPS-44). The worker URL, scope and headers stay. The 07:05 morning peak may push `/api/` calls into the 120 per minute per IP zone for shared Wi-Fi; watch point AC-R16.
- **The 3 am "document expired" rows** (96 % of DTC's bell volume) are never pushed at night (quiet hours), and portal-only logins never get them. Moved to daytime they would push each opted-in **office** login once per check. Out of scope; DevOps wants its own ticket.
- **The 8 stored kinds' writers are not touched.** Their bodies were not read. If one of them starts writing a row with a changed `document_type` or text, the shared filter decides, the same as the page.
- **A person with two Active Employee records in companies with different switches** is skipped (fail closed).

---

## 8. How each SEC, PRIV and OPS item will be met

Grouped where one mechanism covers several. "Cannot as written" is flagged in bold.

| Mechanism | Items | Where it sits | Note |
|---|---|---|---|
| Stop-all key, read from the files at the start of each check, before each batch of 50 and between chunks of 200; private key missing = same | SEC-1, OPS-8, OPS-17, OPS-24, OPS-49 | `web_push.py` | **Built and tested first (US-1).** Measure seconds to take effect on dev (AC-6) |
| Company switch (Check field, default 0, guard hook), read fresh from the database, never the cached doc | PRIV-1, OPS-16, SEC-3 | Company custom field + `hooks.py` validate | |
| Closed DocType (no permission rows, no tracking, hard delete), key id, `state` answers only for own address | SEC-6, SEC-8, SEC-9, PRIV-2, PRIV-3, OPS-13, OPS-15, OPS-39, OPS-41 to OPS-43 | DocType + endpoints | PRIV-3 re-checked for (e), section 5 |
| Send-time re-checks (login, Active Employee, every record's company, key id, host allow-list, no redirects, timeouts) | SEC-3, SEC-7, SEC-10, PRIV-7, OPS-27 | the check | Leaver/disabled: also delete rows on disable, `on_update` of User and Employee Left **(two hooks, small: spec US-13). Not looked at yet which hooks exist for these; to read before I write**. A `db.set_value` disable is still caught at send time |
| Fixed lock-screen line; worker ignores `event.data`; one tag; no `renotify`; same body/headers for every kind | SEC-4, SEC-5, OPS-9, OPS-30, OPS-45, OPS-55 | service worker + sender | `Topic` header: see subtract pass |
| Tap opens one constant page; marks nothing read | SEC-5, AC-27, AC-163 | worker | |
| Sign-out and next-person removal | SEC-11, SEC-12, PRIV-7, PRIV-8, OPS-21 | `frame.html` + `wp` block | A person who never signs out keeps getting the fixed line: accepted (R1) |
| Key only in config; never in git, job args, logs, replies; public half only to browsers | SEC-13, OPS-6, OPS-12, OPS-35 to OPS-38 | config + CI static check | **Needs her word for the key and the contact (section 10)** |
| No personal text, address, key, kind or per-kind count in any log, job record or Error Log; one line per check; log proven written | SEC-14, SEC-16, PRIV-5, OPS-14, OPS-46, OPS-61 | `web_push.py` | AC-50 tests with a forced error. **Exception:** the two existing `log_error` paths (4.6) write while switched |
| Never inside a web request; one job; at most one push per person per check; no daily counter | SEC-15, SEC-20, OPS-5, OPS-25, OPS-52 to OPS-55, OPS-60 | cron + job | **SEC-20 D-6 (10-minute gap) not built**, her decision (b) |
| One shared filter for the bell and the push | SEC-2, SEC-17 | `notices.bell_rows` | Section 4.5 |
| Office-screen rule read from `User.user_type` at each send | SEC-18, OPS-63 (8) | the check | Same rule as `login_may_open_my_hr` (proven, line 97 of the bridge) |
| Counted as the person; read-only; restore in `finally` | SEC-19, OPS-56 | `count_as` | **Cannot be met in full as written** because of the two existing `log_error` paths (4.6) |
| Quiet hours on two clocks; TTL cap; no catch-up | PRIV-6, OPS-19, OPS-22, OPS-28, OPS-29, OPS-53, OPS-59 | the check | Gaps in section 12 |
| HR count hidden under 5; no person; no "last good send" for HR | PRIV-4, PRIV-5, OPS-18, OPS-47, OPS-61 | `hr_card` | **Last good send shown to System Manager only** (decision d). PRIV-5's "5 or more" floor is not needed once HR cannot see the time (spec AC-48 default) |
| Backup, restore and rotation lines in the runbook; migration rehearsal; time zone read | OPS-2, OPS-34, OPS-37, OPS-38, OPS-40, OPS-50, AC-R1 to R17 | release checks | Mine to write, hers to approve; none runs without her word |
| Dependency pinned; key guard; nginx untouched; CI tests seen to fail first | OPS-1, OPS-10, OPS-11, OPS-33, OPS-44, OPS-51, OPS-63, SEC-13 | tests + this analysis | **OPS-1, OPS-31, OPS-33: disagree.** No package; see 4.9 |
| Watcher named, counsel answered, usability test | OPS-48, AC-R11 to R13, Q-C1 to Q-C4 | hers | Open |
| Dead-channel line for HR | OPS-18 / AC-52 | none | Not built until words are agreed (v1 item 12) |

---

## 9. Build order and test plan

**Order** (the spec says stop-all first). Each step is its own commit in my worktree.

1. **Refactor only:** extract `bell_rows`. Prove the page unchanged (4.5). Commit alone.
2. **US-1** stop-all and the missing-key rule, with AC-1 to AC-6, **before any send code merges**.
3. **US-3** DocType, two registrations, endpoints, closed-store test (AC-12 to AC-24). Run lint brand check and `test_invoicing` explicitly (AC-23).
4. **US-2** the Company switch and guard (AC-7 to AC-11).
5. **US-4** the worker (AC-25 to AC-30, AC-163).
6. **US-5, US-6, US-7** the check, results, quiet hours, with a fake sender that records requests. Then **US-23** (stored half), **US-24** (work half), **US-25** (office half).
7. **US-8 to US-13** the screens, HR card, night hint, leaver cleanup.
8. **US-14** build guards, key static check, CI tests.

**Each test is seen failing first** (commit, break, watch that test fail for its reason, restore). The ones I will break on purpose: AC-1 (remove the stop-all read), AC-25 (let the worker show `event.data`), AC-33 (drop the Active filter), AC-50 (log the traceback), AC-53 (move the edge by one second), AC-110 (remove the one-per-person rule), AC-131 (copy a filter), AC-148 (remove `set_user`), AC-150 (remove the `finally`), AC-155 (drop the office test), AC-120 (vary the body by kind). **Statement-count tests:** AC-108 (0 with no subscriber), the notices page (<=14 and unchanged), the frame's Company read (before and after).

**Whole-suite rule.** Before any push I run **every CI group on an empty site in CI's order** (`scripts/ci_test_part.py`; memory note after slice 188): new files move the group cuts, a new DocType trips pinned lists (Desk sidebar, static files, bypass registry), and the integrity check (`scripts/check_app_integrity.py`) and the DOM tests (`scripts/run_dom_tests.js`) are separate. `mute_emails 1` on the local site. No claim "all green" without having run all of them.

**A bench that carries the slice.** The shared `hrlocal-bench` mounts the stale shared checkout (from the repo's memory note and `parallel-work.md` line 22; I did not read `hrlocal-bench`'s own mount list, I read `a189-bench`'s, which binds worktree folders: proven). I will build **my own stack**, the pattern `a189-bench` uses: containers `alv201-db` (mariadb:10.8), `alv201-redis`, `alv201-bench` on image `alvoraa-app:dev-52f54cf` with `alvoraa_portal`, `alvoraa_goals`, `hrms` bind-mounted from `.claude/worktrees/201-portal-chrome-push`, and a fresh site. That image carries Frappe v16.35.0 which equals the CI pin (proven by `git describe`). **I will create none of this until she approves the strategy**, and will mark "Bench in use" on the work board (the board is stale from November; its rows cannot tell me who is working now).

---

## 10. What I can prove, and what I cannot

| Proof | Needs | When |
|---|---|---|
| All server logic with a **fake sender** (a stub that records the request) | Nothing. A throwaway test key made **inside the test** | before any key |
| Signed request is well formed (JWT verifies with the public key; `aud`, `exp`, headers) | A test key in the test, in memory | before any key |
| Real Chrome, local: strip, explain sheet, states (unsupported, blocked, off, in-app), worker registered, tap path, sign-out clean-up, Notifications page unchanged | A browser on the local stack (`localhost` is a secure context for service workers). I can use the real-Chrome tool on the user's Mac or Playwright. **Not checked:** whether automated Chrome can obtain a push subscription at all (I expect it cannot without a Google-connected profile; inferred) | before any key |
| **Turn on** end to end (Chrome's own box, a real subscription, a real send) | **A key pair.** My proposal, not created: a **throwaway local pair**, made on the local stack only, stored only in that stack's site config, never in git, chat or a log, deleted with the stack. She says yes first. It proves nothing about dev or production keys | after her word on a local pair |
| Dev pilot on `dev.alvoraa.co`: egress, time zone, real timings, tick, real allow-list hosts | **A dev key pair, her word, and her key-contact address** (decision 5; AC-R1, AC-R2). Production pair is a second word | after dev is approved separately |
| Body-less push shows exactly one notification on **Android Chrome**; one tag replaces without a second buzz; blocked-steps wording W-18; iPhone steps W-23/W-24; worker update within a visit; lock-screen screenshot | **A real Android phone** (and an iPhone for W-23/24). Not provable on a Mac | pilot |
| 429s at 07:05; real count of opted-in people; queue effect | Real tenant | pilot |

**What I need from her, and when:** (1) **now:** approve or change the strategy, including no new package and the System Manager-only line; (2) **before the build reaches a local browser test of Turn on:** a yes to a **throwaway local key pair** (I do not need a real one for anything before dev); (3) **before the dev pilot:** a real dev key pair and a contact address (a mailbox she chooses, not a tenant login domain, not a person), the watcher's name, the pilot company, a real Android phone and a person to hold it; (4) **before any real company:** counsel Q-C1 to Q-C4, written acceptance of R3 to R9, her word for the production key.

---

## 11. Architecture

### 11.1 Technical (Mermaid)

```mermaid
flowchart LR
  subgraph Browser["Phone or computer (Chrome)"]
    PG["Notifications page: strip, sheet (portal.js, 'wp' block)"]
    SW["Service worker: push + click handlers (constants only)"]
  end
  subgraph Server["Frappe site (per tenant)"]
    EP["state / subscribe / unsubscribe / hr_card / hr_save  [G1 session user only, G2 rate limit, G3 host allow-list]"]
    ST[("Push Subscription (closed): user, address, key id, last_pushed, work_counts")]
    CO[("Company: push switch, last good send")]
    CR["cron */5: enqueue_check  [G4 stop-all, G5 key present, G6 'any subscriber?' flag]"]
    JOB["Job on queue long, one per site: run_check  [G7 clock 07-21, G8 re-check each person, G9 one push per person]"]
    BR["notices.bell_rows (shared with the page)  [G10 same filter as the bell]"]
    CNT["count_as(person): set_user -> inbox_api.parts() -> restore  [G11 read only, finally]"]
    NL[("Notification Log")]
    SND["sender: VAPID header + empty POST  [G12 allow-listed hosts, no redirects, timeouts]"]
  end
  PS["Push service (Google / Mozilla / Apple)"]
  PG -->|"Turn on / off / state"| EP
  EP --> ST
  EP --> CO
  CR --> JOB
  JOB --> ST
  JOB --> CO
  JOB --> NL
  JOB --> BR
  JOB --> CNT
  JOB --> SND
  SND --> PS
  PS --> SW
  SW -->|"tap"| PG
  JOB -.->|"one log line per check, counts only"| LOG[("log file")]
```

Guards (every one is server side): **G1** every endpoint uses `frappe.session.user`, never an argument; **G2** the repo's hashed rate-limit wrapper; **G3** subscribe refuses non-https, IPs, ports, other hosts; **G4** stop-all read from the files before the check, each batch of 50, each chunk of 200; **G5** a missing private key sends nothing; **G6** no subscriber -> zero SQL; **G7** both clocks 07:00:00 to 20:59:59; **G8** login enabled, every Active Employee in a switched-on company, key id current, `user_type` read fresh; **G9** one push per person per check; **G10** one filter for the page and the push; **G11** the switch is undone in `finally` and nothing is written while switched; **G12** only allow-listed hosts, redirects off, 3 s / 5 s timeouts.

### 11.2 Plain words, with an example (for the user)

**Example.** Anita Verma packs orders. Last week she tapped "Turn on" on her phone. Today at 11:02 HR sends "Holiday on Friday". At 11:03 her goal check-in falls due. Her phone is in her pocket, the portal is closed.

1. **Every few minutes the server asks one question:** "Is anyone's phone switched on in a company that allows it?" If nobody, it stops. It does no other work.
2. **It checks the big red button first.** If Alvora has pressed the stop-all button, it stops.
3. **It checks the clock.** Before 7 am or from 9 pm, it stops. Nothing is saved up for the morning.
4. **For each person who turned it on, it checks again that they may be told:** the login still works, the person still works at a company that allows it, the phone address is still ours.
5. **It looks at what is new in Anita's bell** since the last time, using **the same rule the bell page itself uses**. If the bell page would hide something from her, the phone is not told about it either. A person who cannot open the office screens is never told about office-only messages.
6. **It counts the work waiting for Anita, as Anita.** It briefly "becomes" Anita, exactly the way her own screen does, counts, then goes back to being the server. If counting fails halfway, it still goes back.
7. **If anything is new, her phone gets one message, only once per check.** The message carries no words at all. The phone itself shows "Alvora - You have something new". Nobody on the way (Google, Apple) can see what it is about.
8. **Anita taps it.** The portal opens on Notifications. Nothing is marked read by the tap.
9. **If her phone is gone or the message is refused,** the server drops that phone address, or notes it in a plain log line with numbers only, no names.

Example outcome: both the notice and the check-in reach Anita's phone as **one** "You have something new" at about 11:05 to 11:10. If she had been working at 9:30 pm, she would have heard nothing until the morning, and the notice would have been waiting in the bell.

---

## 12. Open points, disagreements, the subtract pass

### Gaps the analyst raised

| Gap | What I found | Proposal (needs her yes where it is a word) |
|---|---|---|
| Rows written 8:52 to 8:59 pm | A row is pushed only if the check that sees it also runs before 9:00 pm. With checks 4 to 8 minutes apart, a row written in the last minutes before 9 pm may be swept at 9:01 or later and never pushed. Maximum window = one check interval (up to 8 minutes) | Accept and write it down; it is her rule ("a notice sent after 9 pm is not pushed later"). The bell holds it. If she wants less: make W-41/W-42 say "after about 8:50 pm" (a word change, needs her yes). Not a code fix |
| "Your bell" for office users | For an office login the push can come from the Desk bell, but "bell" in the strip's words (W-2, W-9) means the portal bell. A tap lands on Notifications, which may not list the row | Accepted for the dev pilot (decision f). Words for this wait for the phone test. No code now |
| Gap 2 (mine): work arriving 7:00 to the first check | Absorbed into the starting counts. In the bell, not pushed | Accept; at most one check interval |
| Gap 3 (mine): same person, two rows, one committed late | `last_pushed` moves to the newest row seen, so an older row that commits after a newer one was pushed can be missed. Both rows stay in the bell | Accept (rare). Alternative: push on any row newer than the check's own start minus 2 minutes, which may double a push. I prefer the miss |

### Where I disagree with the spec, 01c or 07

1. **No new package** (OPS-1, OPS-31, OPS-33). Reasons in 4.9.
2. **OPS-33 is wrong that `requirements.txt` needs no Dockerfile edit** (proven: no `dependencies` in the pyproject and no `-r` in the Dockerfile). Moot if you accept item 1.
3. **Per-batch log line (OPS-61):** I would write one line per check only.
4. **`Topic` header (OPS-55):** I would not send it in version one. One fixed tag already replaces the lock-screen entry; `Topic` only matters for a phone that was offline. Add it only if the real-phone test shows stacked pushes. Subtracts one unproven header.
5. **The optional "last checked time" per person (PRIV-3, §5.2):** delete. Not needed.
6. **The 10-minute gap (D-6):** not built (her decision b).
7. **AC count (178):** I will not write 178 separate tests; I will write about 40 test methods that cover them in groups (a test can loop over the 8 kinds and the 11 parts). Each group lists the AC numbers it covers.

### Subtract pass (what I would delete and still meet the requirement)

Deleted from my plan: the per-batch log line; the `Topic` header (first version); the "last checked" field; any second queue call for "Send now" (not needed at 5 to 8 minutes); an Org-card "channel failing" line (not built; no words); a copy of the part list in the push (it uses `PARTS` through `parts()`); a separate "state" store (it rides on the subscription row); an `address` unique column (the hash is the name); a package. **Kept though it looks optional:** the key id column (stops a restored production row from being sent with the dev key; one short field); the 10-attempt circuit breaker (a wrong key would otherwise fail 300 sends every 5 minutes, about 50,000 calls a day on one tenant, an estimate); the site-config re-read between batches (stop-all must act in seconds).
I removed nothing from her scope.

### Effort (my estimate, not measured; plus or minus 30 %)

| Part | Working days |
|---|---|
| Refactor + proof, stop-all, DocType, endpoints, switch | 3 |
| The worker and sender (own VAPID code, tests) | 2 |
| The check: stored half, work half, office half, quiet hours, results, log | 5 |
| Portal screens, HR card, night hint, sign-out, DOM tests | 4 |
| Own stack, full CI groups on an empty site, fix-ups, notes | 2 |
| **Total build and local test** | **about 16** (spec: 75 points) |
| Pilot steps (key, egress, real phone, usability test, counsel) | elapsed time, mostly hers; about 3 days of my time |

---

## 13. Parallel-work check

- **Fetched** `origin/dev` = ba9ba4ad86316473dccc0d46723e1261a7473574. I did not rebase or merge anything (no worktree yet).
- **Files I will change and who else is in them** (checked the 30 most recently modified worktrees by `git status` and `git diff origin/dev...HEAD`, **not all 173**):

| File | Others touching it now | Plan |
|---|---|---|
| `portal.js` | `alv-770-no-time-request`, `199-goal-review-company-checks`, `192-goal-score-scope`, `main-release`, `191-acting-for-a-report`, `187-frozen` | One new block with its own prefix, appended at the end of the notifications section; no existing line edited except one comment; rebase before every commit; re-run DOM tests after each rebase |
| `hooks.py` | `191-acting-for-a-report`, `187-frozen`, `main-release` | Add at list ends only; read the diff on every rebase |
| `notices.py`, `field_app_pwa.py`, `inbox_api.py` (read only), `held_reminders.py` (read only), `subscription.py`, `en.csv`, `frame.html`, `notifications.html`, `org-settings.html` | None found in the 30 worktrees | Fetch before each commit |
| New files | None | |

- **The work board `.claude/work-in-progress.md` is stale** (its newest rows are from early December; November rows are still listed). It cannot tell me who is working today. **Ask her whether another developer is in `portal.js` or `hooks.py` this week** (open point 4 below).
- **Bench:** my own stack, never the shared one; one test run at a time; "Bench in use" row on the board while I run.
- **Commands I will not run in the main checkout:** `git stash`, `reset --hard`, `checkout .`, `restore .`, `clean`, `add -A`, `add .`, `commit -a`.
- **Rebase on `origin/dev`** before every commit and before the push; list every commit that would go and mark mine.

---

## 14. Not checked (said plainly)

- Anything on `dev.alvoraa.co` or production: egress to push hosts, time zone, scheduler tick, pip packages, whether `BACKUP_BUCKET` is set.
- Whether Chrome accepts the body-less push exactly as built, the single tag without a second buzz, the real allow-list hosts, Android's lock screen, iPhone steps.
- `nfr-budget.md` beyond its first section; `change-process.md`, `frappe-conventions.md`, `no-over-engineering.md`, `verify-before-you-say-it.md`, `handoff-contract.md`, `definition-of-ready-done.md` (rules applied from `CLAUDE.md`, which I read in full).
- The bodies of `grooming._readable`, `goal_checkins.is_checkin_notice`, `advance_loans.is_notice_text`, and of the writers.
- Real statement counts and times of `parts()` and of the check on `origin/dev` (estimates are from `07`).
- Which hooks already fire on User disable and Employee Left (needed for US-13).
- Where the `anthropic` package in the dev image came from.
- The Org Settings JS that paints the existing cards, and who may see that screen as a System Manager.
- How many worktrees (of 173) touch my files: I checked the 30 newest.

---

## 15. Open points that need her answer

1. **Approve the strategy**, or change it. Two things in it she has not seen: **no new package** (own VAPID code), and **the System Manager line for "last good send" with HR's card redrawn without it**.
2. **Two existing error paths write while the session is switched** (4.6): accept, or let me add a flag to `inbox_api.py` (I advise accept).
3. **CXO rule:** push on any rise in any kind of work (my default) or only when a kind turns on.
4. **Is another developer working in `portal.js` or `hooks.py` this week?** The board cannot say.
5. A **throwaway local key pair** on my own stack only, to see Turn on end to end. Her word first.
6. Still open from before: the watcher's name, the pilot company, the key contact address, counsel Q-C1 to Q-C4, written acceptance of residual risks R3 to R9.
